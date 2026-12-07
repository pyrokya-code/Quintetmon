"""Battles survive a bot restart (an update, a crash, the host restarting the server).

After every turn a battle view saves its state (both parties with HP / PP / status, the field, the turn...) in the
open_battles table, and deletes it when the battle ends. When the bot starts again, `resume_battles` posts every saved
battle again in its channel, exactly where it was, and the old message loses its dead buttons.

The state is a graph: the field points at the same Pokemon dicts as the parties, so the encoder keeps shared objects
shared ({"$ref": n}) instead of copying them, and keeps sets and tuples ({"$set": [...]}, {"$tuple": [...]}) and dicts
keyed by numbers ({"$kdict": [[key, value], ...]}).
Saving never breaks a battle: anything that cannot be stored is logged and the battle simply goes on unsaved.
"""

from __future__ import annotations

import asyncio
import json
import time

import discord

from pokebot.config import LOGGER
from pokebot.database import db

RESUME_MAX_AGE = 2 * 3600          # Discord battles idle for longer than this when the bot comes back are dropped
WEB_RESUME_MAX_AGE = 24 * 3600     # an Activity battle waits a day for its player
RESUME_PAUSE = 0.5                 # seconds between re-posted battles: gentle on Discord's rate limits
VIEW_KINDS = {}                     # kind -> view class, filled by @resumable
LIVE_BATTLES = {}                   # battle key -> the view playing it in this process (for !battles cancel)

# the open_battles table is created by database.init_db



def resumable(kind):
    """Class decorator: registers a battle view class under `kind` for resume_battles."""
    def deco(cls):
        cls.PERSIST_KIND = kind
        if not hasattr(cls, "RESUME_NEEDS_CHANNEL"):
            cls.RESUME_NEEDS_CHANNEL = True     # most battles are posted in their channel again; PvP goes to DMs
        VIEW_KINDS[kind] = cls
        return cls
    return deco


# ---------------------------------------------------------------------------------------------- encoding
class _Unstorable(TypeError):
    pass


def encode(root):
    """JSON-ready copy of `root` that keeps shared dicts / lists shared."""
    seen = {}

    def enc(obj):
        if obj is None or isinstance(obj, (bool, int, float, str)):
            return obj
        if isinstance(obj, (dict, list, set, tuple)):
            key = id(obj)
            if key in seen:
                return {"$ref": seen[key]}
            seen[key] = len(seen)
            ref = seen[key]
            if isinstance(obj, dict):
                if all(isinstance(k, str) for k in obj):
                    return {"$id": ref, "$dict": {k: enc(v) for k, v in obj.items()}}
                if not all(isinstance(k, (str, int)) and not isinstance(k, bool) for k in obj):
                    raise _Unstorable("dict with keys that aren't text or numbers")
                return {"$id": ref, "$kdict": [[k, enc(v)] for k, v in obj.items()]}     # user ids as keys (raids)
            tag = "$list" if isinstance(obj, list) else "$set" if isinstance(obj, set) else "$tuple"
            return {"$id": ref, tag: [enc(v) for v in obj]}
        raise _Unstorable(type(obj).__name__)

    return enc(root)


def decode(data):
    made = {}

    def dec(obj):
        if not isinstance(obj, dict):
            return obj
        if "$ref" in obj:
            return made[obj["$ref"]]
        ref = obj["$id"]
        if "$dict" in obj:
            out = made[ref] = {}
            out.update((k, dec(v)) for k, v in obj["$dict"].items())
            return out
        if "$kdict" in obj:
            out = made[ref] = {}
            out.update((k, dec(v)) for k, v in obj["$kdict"])
            return out
        if "$list" in obj:
            out = made[ref] = []
            out.extend(dec(v) for v in obj["$list"])
            return out
        items = [dec(v) for v in obj.get("$set", obj.get("$tuple", []))]
        out = made[ref] = set(items) if "$set" in obj else tuple(items)
        return out

    return dec(data)


# ---------------------------------------------------------------------------------------------- storage
def save_battle(view):
    """Stores the view's state. Called after every turn; never raises."""
    try:
        LIVE_BATTLES[view.persist_key()] = view
        state = {name: getattr(view, name) for name in view.PERSIST}
        data = json.dumps(encode(state), separators=(",", ":"))
        message = getattr(view, "message", None)
        channel_id = getattr(getattr(message, "channel", None), "id", None) or getattr(view, "channel_id", None)
        web = web_players(view)
        meta = {}
        for user in web.values():                      # the Activity's explore loop goes on after the battle comes back
            hunt = getattr(getattr(user, "screen", None), "hunt", None)
            if hunt:
                meta["hunt"] = hunt
        with db() as conn:
            conn.execute("INSERT OR REPLACE INTO open_battles (battle_key, kind, channel_id, message_id, user_ids, data, "
                         "updated_at, web_users, meta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (view.persist_key(), view.PERSIST_KIND, channel_id or None, getattr(message, "id", None),
                          json.dumps(view.persist_users()), data, int(time.time()),
                          json.dumps(sorted(web)) if web else None, json.dumps(meta) if meta else None))
    except Exception as e:
        LOGGER.warning("Could not save the %s battle: %s", getattr(view, "PERSIST_KIND", "?"), e)


def battle_users(view):
    """The trainer objects of a battle view (one owner, or a trainer battle's two)."""
    if getattr(view, "users", None):
        return list(view.users.values())
    return [view.owner] if getattr(view, "owner", None) is not None else []


def web_players(view):
    """{user id: user} of the trainers playing this battle in the Activity (activity_play.WebUser: they have a screen)."""
    return {u.id: u for u in battle_users(view) if getattr(u, "screen", None) is not None}


def drop_battle(view):
    try:
        drop_key(view.persist_key())
    except Exception as e:
        LOGGER.warning("Could not delete a finished battle: %s", e)


def drop_key(key):
    LIVE_BATTLES.pop(key, None)
    with db() as conn:
        conn.execute("DELETE FROM open_battles WHERE battle_key = ?", (key,))


def saved_battles():
    with db() as conn:
        return conn.execute("SELECT * FROM open_battles ORDER BY updated_at").fetchall()


# ---------------------------------------------------------------------------------------------- resuming
async def _fetch_user(bot, user_id):
    user = bot.get_user(user_id)
    if user is None:
        try:
            user = await bot.fetch_user(user_id)
        except discord.HTTPException:
            return None
    return user


async def _fetch_channel(bot, channel_id):
    channel = bot.get_channel(channel_id) if channel_id else None
    if channel is None and channel_id:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.HTTPException:
            return None
    return channel


async def _trainers(bot, user_ids, web_ids):
    """The battle's trainers: an Activity player gets their screen's stand-in (the battle shows there, never in Discord),
    anyone else their Discord user."""
    from pokebot.activity_actions import trainer_name
    from pokebot.activity_play import screen_for
    return [screen_for(uid, trainer_name(uid)).user if uid in web_ids else await _fetch_user(bot, uid)
            for uid in user_ids]


async def restore_row(bot, row):
    """Brings one saved battle back: in its Discord channel, or on the Activity screen of whoever played it there.
    Raises LookupError when it can't (too old, a trainer or the channel is gone, a trainer is busy)."""
    from pokebot.checks import ACTIVE_BATTLES
    from pokebot.i18n import use_user
    cls = VIEW_KINDS.get(row["kind"])
    user_ids = json.loads(row["user_ids"])
    web_ids = set(json.loads(_col(row, "web_users") or "[]"))
    meta = json.loads(_col(row, "meta") or "{}")
    if cls is None or time.time() - row["updated_at"] > (WEB_RESUME_MAX_AGE if web_ids else RESUME_MAX_AGE):
        raise LookupError("unknown kind or too old")
    users = await _trainers(bot, user_ids, web_ids)
    on_screen = bool(web_ids) and set(user_ids) <= web_ids          # one Activity player (or two): no Discord at all
    channel = users[0].screen.channel if on_screen else await _fetch_channel(bot, row["channel_id"])
    if not all(users) or (channel is None and cls.RESUME_NEEDS_CHANNEL):
        raise LookupError("channel or trainer not found")
    if any(uid in ACTIVE_BATTLES for uid in user_ids):
        raise LookupError("trainer already in another battle")
    view = cls.restore(users, decode(json.loads(row["data"])))
    ACTIVE_BATTLES.update(user_ids)
    use_user(user_ids[0], getattr(channel, "guild", None))
    if channel is not None and row["message_id"] and not web_ids:   # the old Discord message's buttons are dead
        try:
            await channel.get_partial_message(row["message_id"]).edit(view=None)
        except (discord.HTTPException, AttributeError):
            pass
    await view.send_resumed(channel)
    for user in users:
        screen = getattr(user, "screen", None)
        if screen is None:
            continue
        if screen.main is not None and screen.main.battle is not None:
            screen.main.content = None                 # (no "the bot restarted" line: it may just be a disconnect)
        if meta.get("hunt") and len(user_ids) == 1:
            screen.hunt = meta["hunt"]                 # exploring goes on after this battle
        screen.touch()
    save_battle(view)                                  # now pointing at the new message
    return view


def _col(row, name):
    try:
        return row[name]
    except (IndexError, KeyError):
        return None


async def resume_battles(bot):
    """Posts every saved battle again (Activity ones on their players' screens). Returns how many came back."""
    try:
        rows = saved_battles()
    except Exception as e:
        LOGGER.warning("Could not read the saved battles: %s", e)
        return 0
    resumed = 0
    for row in rows:
        key = row["battle_key"]
        try:
            await restore_row(bot, row)
            resumed += 1
        except Exception as e:
            LOGGER.info("Dropped saved battle %s: %s", key, e)
            with db() as conn:
                conn.execute("DELETE FROM open_battles WHERE battle_key = ?", (key,))
        await asyncio.sleep(RESUME_PAUSE)
    if resumed:
        LOGGER.info("Resumed %d battle(s) after the restart", resumed)
    return resumed


async def resume_for(user_id):
    """An Activity player is back: their battle that was put away (idle, or not brought back at the start) returns to
    their screen. Returns the view, or None."""
    with db() as conn:
        rows = conn.execute("SELECT * FROM open_battles WHERE web_users LIKE ? ORDER BY updated_at DESC",
                            (f"%{user_id}%",)).fetchall()
    for row in rows:
        if user_id not in json.loads(row["web_users"] or "[]") or row["battle_key"] in LIVE_BATTLES:
            continue
        try:
            from pokebot.bot import bot
            return await restore_row(bot, row)
        except Exception as e:
            LOGGER.info("Dropped saved battle %s: %s", row["battle_key"], e)
            drop_key(row["battle_key"])
    return None


def park(view):
    """Takes an Activity battle out of memory but keeps it saved (resume_for brings it back): a player who closed the
    app or lost the connection finds it again."""
    from pokebot.checks import ACTIVE_BATTLES
    save_battle(view)
    LIVE_BATTLES.pop(view.persist_key(), None)
    for user in battle_users(view):
        ACTIVE_BATTLES.discard(user.id)
    view.stop()
