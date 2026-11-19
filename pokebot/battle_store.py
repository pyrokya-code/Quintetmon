"""Battles survive a bot restart (an update, a crash, the host restarting the server).

After every turn a battle view saves its state (both parties with HP / PP / status, the field, the turn...) in the
open_battles table, and deletes it when the battle ends. When the bot starts again, `resume_battles` posts every saved
battle again in its channel, exactly where it was, and the old message loses its dead buttons.

The state is a graph: the field points at the same Pokemon dicts as the parties, so the encoder keeps shared objects
shared ({"$ref": n}) instead of copying them, and keeps sets and tuples ({"$set": [...]}, {"$tuple": [...]}).
Saving never breaks a battle: anything that cannot be stored is logged and the battle simply goes on unsaved.
"""

from __future__ import annotations

import asyncio
import json
import time

import discord

from pokebot.config import LOGGER
from pokebot.database import db

RESUME_MAX_AGE = 2 * 3600          # battles idle for longer than this when the bot comes back are dropped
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
                if not all(isinstance(k, str) for k in obj):
                    raise _Unstorable("dict with non-text keys")
                return {"$id": ref, "$dict": {k: enc(v) for k, v in obj.items()}}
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
        with db() as conn:
            conn.execute("INSERT OR REPLACE INTO open_battles (battle_key, kind, channel_id, message_id, user_ids, data, updated_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (view.persist_key(), view.PERSIST_KIND, channel_id, getattr(message, "id", None),
                          json.dumps(view.persist_users()), data, int(time.time())))
    except Exception as e:
        LOGGER.warning("Could not save the %s battle: %s", getattr(view, "PERSIST_KIND", "?"), e)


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


async def resume_battles(bot):
    """Posts every saved battle again. Returns how many came back."""
    from pokebot.checks import ACTIVE_BATTLES
    from pokebot.i18n import use_user
    try:
        rows = saved_battles()
    except Exception as e:
        LOGGER.warning("Could not read the saved battles: %s", e)
        return 0
    resumed = 0
    for row in rows:
        key = row["battle_key"]
        try:
            cls = VIEW_KINDS.get(row["kind"])
            user_ids = json.loads(row["user_ids"])
            if cls is None or time.time() - row["updated_at"] > RESUME_MAX_AGE:
                raise LookupError("unknown kind or too old")
            channel = await _fetch_channel(bot, row["channel_id"])
            users = [await _fetch_user(bot, uid) for uid in user_ids]
            if not all(users) or (channel is None and cls.RESUME_NEEDS_CHANNEL):
                raise LookupError("channel or trainer not found")
            if any(uid in ACTIVE_BATTLES for uid in user_ids):
                raise LookupError("trainer already in another battle")
            state = decode(json.loads(row["data"]))
            view = cls.restore(users, state)
            ACTIVE_BATTLES.update(user_ids)
            use_user(user_ids[0], getattr(channel, "guild", None))
            if channel is not None and row["message_id"]:   # the old message's buttons are dead: remove them
                try:
                    await channel.get_partial_message(row["message_id"]).edit(view=None)
                except (discord.HTTPException, AttributeError):
                    pass
            await view.send_resumed(channel)
            save_battle(view)                           # now pointing at the new message
            resumed += 1
        except Exception as e:
            LOGGER.info("Dropped saved battle %s: %s", key, e)
            with db() as conn:
                conn.execute("DELETE FROM open_battles WHERE battle_key = ?", (key,))
        await asyncio.sleep(RESUME_PAUSE)
    if resumed:
        LOGGER.info("Resumed %d battle(s) after the restart", resumed)
    return resumed
