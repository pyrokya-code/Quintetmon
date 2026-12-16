"""One private channel per in-game guild on the official Discord, under its guilds category ("🏰 GUILDS / GREMIOS").

Who sees it: only the guild's members who verified (verify.py's `discord_links`), plus the bot (and whoever Discord
lets see everything: admins). @everyone is denied View Channel; each member gets a member overwrite. Nothing else is
touched: other channels in the category, roles, other overwrites someone added by hand stay.

Kept in step by `sync()` (from boards.board_loop, every TICK): it compares what should be with what is and only calls
Discord where they differ, so joins, leaves, kicks, a verification or an unlink, a rename (name + tag + topic) and a
closed guild (its channel deleted) show within seconds, with no hooks in the guild code. A channel deleted by hand
comes back. At most WRITES_PER_SYNC Discord changes per run (Discord's rate limits; the rest follow on the next runs).
The chat in it is linked both ways to the guild's chat in the app (chat_bridge.py).

Category: the one picked in the dev panel's "Official Discord" card (`announce_settings` "guild_category": a category
id, or "off"), else found by name (CATEGORY_WORDS) in the servers the bot is in. `guild_channels` (guild id ->
channel id, the name / topic last set) is never wiped, like the guilds.
"""

from __future__ import annotations

import re
import time

import discord

from pokebot.config import LOGGER
from pokebot.database import db

CATEGORY_KEY = "guild_category"
CATEGORY_WORDS = ("guilds", "gremios", "guild", "gremio")
WRITES_PER_SYNC = 6
MEMBER_TTL = 600                   # a member looked up on Discord (there or not) is trusted this long
TOPIC = "{tag} {name} · Quintetmon guild chat, linked with the app / chat del gremio, conectado con la app"
_MEMBERS = {}                      # (server id, discord id) -> (in the server?, when looked up)


def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS guild_channels (guild_id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL, "
                 "name TEXT, topic TEXT)")


def channel_of(guild_id):
    with db() as conn:
        _table(conn)
        row = conn.execute("SELECT channel_id FROM guild_channels WHERE guild_id = ?", (guild_id,)).fetchone()
    return row["channel_id"] if row else None


def guild_of(channel_id):
    if channel_id is None:
        return None
    with db() as conn:
        _table(conn)
        row = conn.execute("SELECT guild_id FROM guild_channels WHERE channel_id = ?", (channel_id,)).fetchone()
    return row["guild_id"] if row else None


def guild_lang(channel_id):
    """The language quick phrases are written in there: the server's."""
    try:
        from pokebot.announce import channel_lang
        from pokebot.bot import bot
        return channel_lang(bot.get_channel(channel_id))
    except Exception:
        return "es"


def channel_name(tag, name):
    """A Discord channel name: "tag-name", lowercase, words joined by "-" (letters of any language stay)."""
    out = re.sub(r"[^\w]+", "-", f"{tag} {name}".lower()).strip("-_")
    return out[:90] or "guild"


# ---- the category -----------------------------------------------------------------------------------------------------
def _setting():
    from pokebot.announce import _get, _table as an_table
    with db() as conn:
        an_table(conn)
        return _get(conn, CATEGORY_KEY)


def set_category(value):
    """The panel's pick: a category id, "off", or "" (find it by name)."""
    from pokebot.announce import _set, _table as an_table
    value = str(value or "").strip()
    with db() as conn:
        an_table(conn)
        _set(conn, CATEGORY_KEY, value if value.isdigit() or value == "off" else None)


def _bot():
    from pokebot.bot import bot
    return bot


def find_category(guild):
    for cat in getattr(guild, "categories", None) or []:
        words = re.findall(r"\w+", cat.name.lower())
        if any(w in CATEGORY_WORDS for w in words):
            return cat
    return None


def category():
    """The category guild channels live in, or None (off, or none found)."""
    picked = _setting()
    if picked == "off":
        return None
    bot = _bot()
    for guild in getattr(bot, "guilds", None) or []:
        for cat in getattr(guild, "categories", None) or []:
            if picked and str(cat.id) == picked:
                return cat
    if picked:
        return None                                       # the picked one is gone: nothing, rather than a guess
    for guild in getattr(bot, "guilds", None) or []:
        cat = find_category(guild)
        if cat is not None:
            return cat
    return None


# ---- what should be ---------------------------------------------------------------------------------------------------
def wanted():
    """{guild id: {"name", "tag", "discord": {discord ids of its verified members}}} for every guild."""
    from pokebot import guilds
    from pokebot.verify import _tables as v_tables
    with db() as conn:
        guilds.tables(conn)
        v_tables(conn)
        out = {r["id"]: {"name": r["name"], "tag": r["tag"], "discord": set()}
               for r in conn.execute("SELECT id, name, tag FROM guilds").fetchall()}
        for r in conn.execute("SELECT m.guild_id, l.discord_id FROM guild_members m JOIN discord_links l "
                              "ON l.user_id = m.user_id").fetchall():
            if r["guild_id"] in out:
                out[r["guild_id"]]["discord"].add(r["discord_id"])
    return out


async def _in_server(guild, discord_id, now):
    """Is this Discord account in the server? (A member overwrite for someone who isn't is refused.)"""
    if guild.get_member(discord_id) is not None:
        return True
    hit = _MEMBERS.get((guild.id, discord_id))
    if hit and now - hit[1] < MEMBER_TTL:
        return hit[0]
    try:
        await guild.fetch_member(discord_id)
        there = True
    except discord.NotFound:
        there = False
    except discord.HTTPException:
        return False
    _MEMBERS[(guild.id, discord_id)] = (there, now)
    return there


def _member_ids(channel):
    """Discord ids with a member overwrite that lets them see the channel."""
    out = set()
    for target, ow in (getattr(channel, "overwrites", None) or {}).items():
        if isinstance(target, discord.Role) or getattr(target, "type", None) is discord.Role:
            continue
        if ow.view_channel:
            out.add(target.id)
    return out


def _overwrites(channel, guild, members):
    """The channel's overwrites with its member ones replaced by `members` (roles and the bot's kept / set)."""
    keep = {}
    for target, ow in (getattr(channel, "overwrites", None) or {}).items() if channel is not None else ():
        is_role = isinstance(target, discord.Role) or getattr(target, "type", None) is discord.Role
        if is_role or target.id == guild.me.id:
            keep[target] = ow
    keep[guild.default_role] = discord.PermissionOverwrite(view_channel=False)
    keep[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True,
                                                 manage_webhooks=True, manage_messages=True, embed_links=True)
    for did in members:
        keep[discord.Object(id=did, type=discord.Member)] = discord.PermissionOverwrite(
            view_channel=True, send_messages=True, read_message_history=True)
    return keep


async def sync(now=None):
    """Brings every guild's channel in step. Returns what it did: {"made", "renamed", "members", "deleted"} counts.
    Never raises."""
    now = time.time() if now is None else now
    done = {"made": 0, "renamed": 0, "members": 0, "deleted": 0}
    try:
        cat = category()
        if cat is None:
            return done
        guild = cat.guild
        want = wanted()
        with db() as conn:
            _table(conn)
            rows = {r["guild_id"]: dict(r) for r in conn.execute("SELECT * FROM guild_channels").fetchall()}
        writes = 0
        for gid, row in rows.items():                     # closed guilds: their channel goes
            if gid in want or writes >= WRITES_PER_SYNC:
                continue
            channel = guild.get_channel(row["channel_id"])
            try:
                if channel is not None:
                    await channel.delete(reason="Quintetmon: the guild closed")
                    writes += 1
            except discord.NotFound:
                pass
            except discord.HTTPException as e:
                LOGGER.warning("guild channel %s not deleted: %s", row["channel_id"], e)
                continue
            with db() as conn:
                conn.execute("DELETE FROM guild_channels WHERE guild_id = ?", (gid,))
            done["deleted"] += 1
        for gid, g in sorted(want.items()):
            if writes >= WRITES_PER_SYNC:
                break
            members = {d for d in g["discord"] if await _in_server(guild, d, now)}
            name, topic = channel_name(g["tag"], g["name"]), TOPIC.format(tag=f"[{g['tag']}]", name=g["name"])
            row = rows.get(gid)
            channel = guild.get_channel(row["channel_id"]) if row else None
            try:
                if channel is None:
                    channel = await guild.create_text_channel(name, category=cat, topic=topic,
                                                              overwrites=_overwrites(None, guild, members),
                                                              reason="Quintetmon: guild chat")
                    writes += 1
                    with db() as conn:
                        conn.execute("INSERT OR REPLACE INTO guild_channels (guild_id, channel_id, name, topic) "
                                     "VALUES (?, ?, ?, ?)", (gid, channel.id, name, topic))
                    done["made"] += 1
                    continue
                if (row["name"], row["topic"]) != (name, topic):
                    await channel.edit(name=name, topic=topic, reason="Quintetmon: the guild was renamed")
                    writes += 1
                    with db() as conn:
                        conn.execute("UPDATE guild_channels SET name = ?, topic = ? WHERE guild_id = ?", (name, topic, gid))
                    done["renamed"] += 1
                me_ow = (getattr(channel, "overwrites", None) or {}).get(guild.me)
                if _member_ids(channel) - {guild.me.id} != members or me_ow is None or not me_ow.view_channel:
                    await channel.edit(overwrites=_overwrites(channel, guild, members), reason="Quintetmon: guild members")
                    writes += 1
                    done["members"] += 1
            except discord.HTTPException as e:
                LOGGER.warning("guild channel for guild %s: %s", gid, e)
        return done
    except Exception as e:
        LOGGER.warning("guild channels sync failed: %s", e)
        return done


def panel_json():
    """The dev panel: the categories of each server, the one in use and the saved pick."""
    out = {"picked": _setting() or "", "categories": {}, "using": None, "count": 0}
    try:
        for guild in getattr(_bot(), "guilds", None) or []:
            out["categories"][str(guild.id)] = [{"id": str(c.id), "name": c.name} for c in getattr(guild, "categories", []) or []]
        cat = category()
        out["using"] = {"id": str(cat.id), "name": cat.name, "guild": str(cat.guild.id)} if cat is not None else None
        with db() as conn:
            _table(conn)
            out["count"] = conn.execute("SELECT COUNT(*) FROM guild_channels").fetchone()[0]
    except Exception as e:
        LOGGER.warning("guild channels panel: %s", e)
    return out
