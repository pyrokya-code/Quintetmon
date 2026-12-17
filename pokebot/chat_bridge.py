"""The global chat <-> the official Discord's chat channels: one channel per language room (chat.CHAT_LANGS).

The dev panel's "Official Discord" card picks them like any other post (announce kinds "chat_en" / "chat_es").

Game -> Discord: every global line goes to its room's channel through a webhook the bot makes there ("Quintetmon chat"),
under the trainer's name and guild tag (with their Discord picture when they verified), so it reads like a member's
message; without Manage Webhooks the bot posts it itself as "**Name**: text". Quick phrases are written in the
channel's room language, shown Pokemon as their names. Nothing in it pings anyone.

Discord -> game: only verified members (verify.py's `discord_links`) who have a trainer are relayed, as their trainer
(same name, tag, sid: a player who muted them in the game doesn't see their Discord lines either). The game's own
rules apply: `chat.clean` (one line, MAX_LEN) and the per-player rate limit (a refused line gets a 🐢 reaction, so the
member knows it didn't reach the game). Bots and webhooks (our own posts) are skipped, so nothing loops.

Guild chats the same way, each with its guild's private channel (guild_channels.py): only that guild's verified
members are relayed in (`from_discord_guild`), pairs in `chat_bridge_guild` (guilds are never wiped).

Moderation both ways: a developer's ✕ in the game deletes the Discord message; a message deleted in Discord (by its
author, a moderator or a purge) leaves the game too; an edit in Discord edits the game line. `chat_bridge` keeps the
pairs (wiped at point zero with the chat).
Never raises and never makes the game wait: everything runs in the background on the bot's loop.
"""

from __future__ import annotations

import asyncio
import re

import discord

from pokebot.config import LOGGER
from pokebot.database import db

KIND_OF = {"en": "chat_en", "es": "chat_es"}
WEBHOOK_NAME = "Quintetmon chat"
QUICK_TEXT = {
    "en": {"hi": "Hi!", "gl": "Good luck!", "gg": "Good game!", "wp": "Well played!", "nice": "Nice move!", "wow": "Wow!",
           "oops": "Oops!", "thanks": "Thanks!", "sorry": "Sorry!", "go": "Let's go!"},
    "es": {"hi": "¡Hola!", "gl": "¡Suerte!", "gg": "¡Buena partida!", "wp": "¡Bien jugado!", "nice": "¡Buena jugada!",
           "wow": "¡Wow!", "oops": "¡Ups!", "thanks": "¡Gracias!", "sorry": "¡Perdón!", "go": "¡Vamos!"},
}
INVITE_TEXT = {                    # chat.py's guild boss invitation lines ({0}: the invited guild mate)
    "en": {"guild_invite": "📨 Invited **{0}** to fight the guild boss! (join from the game)"},
    "es": {"guild_invite": "📨 ¡Invitó a **{0}** a pelear contra el jefe de la guild! (se une desde el juego)"},
}
ATTACHMENT = "📎"
SLOW = "🐢"
TEST_TEXT = {"en": "✅ This channel is now linked to the game's English chat.",
             "es": "✅ Este canal quedó conectado al chat en español del juego."}

_WEBHOOKS = {}                     # channel id -> discord.Webhook
_LOCKS = {}                        # channel id -> asyncio.Lock (keeps the lines in order)
_TASKS = set()


# ---- which channel is which room --------------------------------------------------------------------------------------
def channel_for(lang):
    from pokebot.announce import wanted
    return wanted(KIND_OF.get(lang, ""))


def lang_for(channel_id):
    """The room a Discord channel is linked to, or None."""
    from pokebot.announce import routes
    try:
        picked = routes()
    except Exception:
        return None
    for lang, kind in KIND_OF.items():
        if picked.get(kind) == channel_id:
            return lang
    return None


ROOMS = {"global": ("chat_bridge", "chat_global"), "guild": ("chat_bridge_guild", "chat_guild")}   # pairs, lines


def _pair_of(msg_id=None, discord_id=None, room="global"):
    """The pair row (with its "room") of a game line, or of a Discord message in any room."""
    with db() as conn:
        if msg_id is not None:
            row = conn.execute(f"SELECT * FROM {ROOMS[room][0]} WHERE msg_id = ?", (msg_id,)).fetchone()
            return {**dict(row), "room": room} if row else None
        for name, (pairs, _lines) in ROOMS.items():
            row = conn.execute(f"SELECT * FROM {pairs} WHERE discord_id = ?", (discord_id,)).fetchone()
            if row:
                return {**dict(row), "room": name}
    return None


def _remember(msg_id, discord_id, channel_id, origin, room="global"):
    pairs, lines = ROOMS[room]
    with db() as conn:
        if room == "guild":
            conn.execute("CREATE TABLE IF NOT EXISTS chat_guild (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
                         "sender INTEGER NOT NULL, at INTEGER NOT NULL, text TEXT, quick TEXT, mon TEXT)")
        conn.execute(f"INSERT OR REPLACE INTO {pairs} (msg_id, discord_id, channel_id, origin) VALUES (?, ?, ?, ?)",
                     (msg_id, discord_id, channel_id, origin))
        conn.execute(f"DELETE FROM {pairs} WHERE msg_id NOT IN (SELECT id FROM {lines})")        # lines the chat let go


def origins(msg_ids, room="global"):
    """{line id: "discord"} for the lines written in Discord (the chat marks them)."""
    ids = [int(i) for i in msg_ids]
    if not ids:
        return {}
    with db() as conn:
        rows = conn.execute(f"SELECT msg_id FROM {ROOMS[room][0]} WHERE origin = 'discord' AND msg_id IN ({','.join('?' * len(ids))})",
                            ids).fetchall()
    return {r["msg_id"]: "discord" for r in rows}


def _spawn(coro):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:                       # no loop (a plain script): nothing is sent
        coro.close()
        return None
    task = loop.create_task(coro)
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return task


def _bot():
    from pokebot.bot import bot
    return bot


async def _channel(channel_id):
    bot = _bot()
    return bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)


# ---- game -> Discord --------------------------------------------------------------------------------------------------
def discord_text(text, quick, mons, lang):
    """What a game line says in the channel: quick phrases in the room's language, {m0}... as the Pokemon's names."""
    if quick in INVITE_TEXT["en"]:
        return INVITE_TEXT.get(lang, INVITE_TEXT["en"])[quick].replace("{0}", _md(_no_pings(text or "?")))
    if quick:
        return QUICK_TEXT.get(lang, QUICK_TEXT["en"]).get(quick, quick)
    mons = mons or []
    names = [f"**{_md(str((p or {}).get('name') or '?'))}{' ★' if (p or {}).get('shiny') else ''}**"
             for p in mons]
    used = set()

    def put(m):
        n = int(m.group(1))
        if n < len(names):
            used.add(n)
            return names[n]
        return m.group(0)
    out = re.sub(r"\{m(\d)\}", put, _no_pings(text or ""))
    rest = [names[n] for n in range(len(names)) if n not in used]
    return " ".join(x for x in [out.strip(), *rest] if x) or "…"


def _no_pings(text):
    """@everyone / @here / <@id> written as plain text (allowed_mentions already stops pings; this keeps them from
    even looking like one)."""
    return re.sub(r"@(everyone|here|[!&]?\d+>)", "@\u200b\\1", text)


def _md(text):
    return re.sub(r"([\\*_~`|>])", r"\\\1", text)


def webhook_name(name, tag=None):
    """A webhook's username: "Name [TAG]", 1-80 characters, and Discord refuses "discord" / "clyde" in it."""
    out = f"{name or '?'}{f' [{tag}]' if tag else ''}"
    out = re.sub(r"(?i)discord", "Disc0rd", re.sub(r"(?i)clyde", "Clyd3", out)).strip()
    return out[:80] or "?"


async def _webhook(channel):
    hook = _WEBHOOKS.get(channel.id)
    if hook is not None:
        return hook
    me = getattr(_bot(), "user", None)
    perms = channel.permissions_for(channel.guild.me) if getattr(channel, "guild", None) is not None else None
    if perms is not None and not perms.manage_webhooks:
        return None
    try:
        for h in await channel.webhooks():
            if h.name == WEBHOOK_NAME and getattr(h, "token", None) and (me is None or getattr(h.user, "id", None) == me.id):
                hook = h
                break
        if hook is None:
            hook = await channel.create_webhook(name=WEBHOOK_NAME, reason="Quintetmon: the game's chat")
    except discord.HTTPException as e:
        LOGGER.info("chat bridge: no webhook in #%s: %s", getattr(channel, "name", channel.id), e)
        return None
    _WEBHOOKS[channel.id] = hook
    return hook


def _avatar(user_id):
    """The verified member's Discord picture, else None (the webhook's own)."""
    try:
        from pokebot.verify import link_of
        link = link_of(user_id)
        user = link and _bot().get_user(int(link["discord_id"]))
        return str(user.display_avatar.url) if user is not None else None
    except Exception:
        return None


async def _post(msg_id, user_id, name, tag, lang, content, channel_id, room="global"):
    lock = _LOCKS.setdefault(channel_id, asyncio.Lock())
    async with lock:                           # (asyncio locks are first come, first served: lines keep their order)
        try:
            channel = await _channel(channel_id)
            none = discord.AllowedMentions.none()
            sent = None
            for _try in range(2):
                hook = await _webhook(channel)
                if hook is None:
                    break
                try:
                    sent = await hook.send(content, username=webhook_name(name, tag), avatar_url=_avatar(user_id),
                                           allowed_mentions=none, wait=True)
                    break
                except discord.NotFound:       # someone deleted the webhook: make it again once
                    _WEBHOOKS.pop(channel_id, None)
            if sent is None:
                who = _md(webhook_name(name, tag))
                sent = await channel.send(f"**{who}**: {content}", allowed_mentions=none)
            with db() as conn:
                gone = not conn.execute(f"SELECT 1 FROM {ROOMS[room][1]} WHERE id = ?", (msg_id,)).fetchone()
            if gone:                           # the line went while it was being posted (an invitation accepted at once)
                await _delete_discord({"channel_id": channel_id, "discord_id": sent.id, "origin": "game"})
                return None
            _remember(msg_id, sent.id, channel_id, "game", room)
            return sent
        except Exception as e:
            LOGGER.warning("chat bridge: line %s not posted: %s", msg_id, e)
            return None


def to_discord(msg_id, user_id, name, lang, text=None, quick=None, mons=None):
    """A new global line: posted in its room's channel when one is linked (background). Never raises."""
    try:
        channel_id = channel_for(lang)
        if channel_id is None:
            return None
        from pokebot.chat import _tags
        tag = _tags(user_id).get(user_id)
        if isinstance(mons, dict):
            mons = [mons]
        return _spawn(_post(msg_id, user_id, name, tag, lang, discord_text(text, quick, mons, lang), channel_id))
    except Exception as e:
        LOGGER.warning("chat bridge: %s", e)
        return None


def to_discord_guild(msg_id, user_id, name, guild_id, text=None, quick=None, mons=None):
    """A new guild chat line: posted in the guild's own channel when it has one (guild_channels.py). Never raises."""
    try:
        from pokebot.guild_channels import channel_of, guild_lang
        channel_id = channel_of(guild_id)
        if channel_id is None:
            return None
        lang = guild_lang(channel_id)
        if isinstance(mons, dict):
            mons = [mons]
        return _spawn(_post(msg_id, user_id, name, None, lang, discord_text(text, quick, mons, lang), channel_id, "guild"))
    except Exception as e:
        LOGGER.warning("chat bridge (guild): %s", e)
        return None


async def _delete_discord(pair):
    try:
        channel = await _channel(pair["channel_id"])
        hook = _WEBHOOKS.get(pair["channel_id"])
        if hook is not None and pair["origin"] == "game":
            try:
                await hook.delete_message(pair["discord_id"])
                return True
            except discord.HTTPException:
                pass
        await channel.get_partial_message(pair["discord_id"]).delete()
        return True
    except discord.NotFound:
        return True
    except Exception as e:
        LOGGER.info("chat bridge: Discord message %s not deleted: %s", pair["discord_id"], e)
        return False


def deleted_in_game(msg_id, room="global"):
    """A game line went (a developer removed a global line, a raid invitation in a guild's chat ended): its Discord
    message goes too (background)."""
    try:
        pair = _pair_of(msg_id=int(msg_id), room=room)
        if pair is None:
            return None
        with db() as conn:
            conn.execute(f"DELETE FROM {ROOMS[room][0]} WHERE msg_id = ?", (int(msg_id),))
        return _spawn(_delete_discord(pair))
    except Exception as e:
        LOGGER.warning("chat bridge: %s", e)
        return None


# ---- Discord -> game --------------------------------------------------------------------------------------------------
def game_text(content, guild=None, attachments=False):
    """A Discord message as one game line: mentions as @names, custom emoji as :name:, an attachment as 📎."""
    def member(m):
        mem = guild.get_member(int(m.group(1))) if guild is not None else None
        return f"@{mem.display_name}" if mem is not None else "@?"

    def role(m):
        r = guild.get_role(int(m.group(1))) if guild is not None else None
        return f"@{r.name}" if r is not None else "@?"

    def chan(m):
        c = guild.get_channel(int(m.group(1))) if guild is not None else None
        return f"#{c.name}" if c is not None else "#?"
    text = str(content or "")
    text = re.sub(r"<@!?(\d+)>", member, text)
    text = re.sub(r"<@&(\d+)>", role, text)
    text = re.sub(r"<#(\d+)>", chan, text)
    text = re.sub(r"<a?:(\w+):\d+>", r":\1:", text)
    if attachments:
        text = f"{text} {ATTACHMENT}".strip()
    from pokebot.chat import MAX_LEN, clean
    out = clean(text)
    if len(re.sub(r"\s+", " ", text).strip()) > MAX_LEN:
        out = out[:MAX_LEN - 1].rstrip() + "…"
    return out


def from_discord(discord_user_id, lang, text, now=None):
    """Stores a verified member's line in the room as their trainer. Returns (line id, None) or (None, reason):
    "unlinked", "empty", "slow"."""
    import time
    from pokebot import chat
    from pokebot.verify import trainer_of
    user_id = trainer_of(discord_user_id)
    if user_id is None:
        return None, "unlinked"
    try:
        chat._registered_check(user_id)
    except chat.ChatError:
        return None, "unlinked"
    if not text:
        return None, "empty"
    now = now or time.time()
    if not chat._rate_ok(user_id, now):
        return None, "slow"
    return chat.store_global(user_id, lang, text, None, None, now), None


def from_discord_guild(discord_user_id, guild_id, text, now=None):
    """A verified member's line in their guild's channel, stored in the guild chat as their trainer. Only members of
    that guild (anyone else who can see the channel, staff, isn't relayed). (line id, None) or (None, reason)."""
    import time
    from pokebot import chat, guilds
    from pokebot.verify import trainer_of
    user_id = trainer_of(discord_user_id)
    if user_id is None:
        return None, "unlinked"
    with db() as conn:
        guilds.tables(conn)
        row = conn.execute("SELECT guild_id FROM guild_members WHERE user_id = ?", (user_id,)).fetchone()
    if not row or row["guild_id"] != guild_id:
        return None, "outsider"
    if not text:
        return None, "empty"
    now = now or time.time()
    if not chat._rate_ok(user_id, now):
        return None, "slow"
    return chat.store_guild(user_id, guild_id, text, None, None, now), None


async def handle_message(message):
    """A message in a linked channel. Returns what happened, or None when it isn't one."""
    channel_id = getattr(message.channel, "id", None)
    if getattr(message, "webhook_id", None) or getattr(message.author, "bot", False):
        return None
    lang = lang_for(channel_id)
    guild_id = None
    if lang is None:
        from pokebot.guild_channels import guild_of
        guild_id = guild_of(channel_id)
        if guild_id is None:
            return None
    if getattr(getattr(message, "type", None), "name", "default") not in ("default", "reply"):
        return None                                      # joins, pins, boosts... aren't chat
    text = game_text(message.content, message.guild, bool(getattr(message, "attachments", None) or getattr(message, "stickers", None)))
    if guild_id is None:
        mid, why = from_discord(message.author.id, lang, text)
    else:
        mid, why = from_discord_guild(message.author.id, guild_id, text)
    if mid is None:
        if why == "slow":
            try:
                await message.add_reaction(SLOW)
            except discord.HTTPException:
                pass
        return why
    _remember(mid, message.id, channel_id, "discord", "global" if guild_id is None else "guild")
    return "ok"


async def handle_delete(message_ids):
    """Messages deleted in Discord: their game lines go too."""
    gone = 0
    for discord_id in message_ids:
        pair = _pair_of(discord_id=discord_id)
        if pair is None:
            continue
        pairs, lines = ROOMS[pair["room"]]
        with db() as conn:
            gone += conn.execute(f"DELETE FROM {lines} WHERE id = ?", (pair["msg_id"],)).rowcount
            conn.execute(f"DELETE FROM {pairs} WHERE msg_id = ?", (pair["msg_id"],))
    return gone


async def handle_edit(discord_id, content, guild=None):
    """A member edited their message in Discord: the game line follows (only lines written in Discord)."""
    pair = _pair_of(discord_id=discord_id)
    if pair is None or pair["origin"] != "discord" or content is None:
        return False
    text = game_text(content, guild)
    if not text:
        return False
    with db() as conn:
        return conn.execute(f"UPDATE {ROOMS[pair['room']][1]} SET text = ? WHERE id = ?", (text, pair["msg_id"])).rowcount > 0


async def test_post(lang, channel_id):
    """The dev panel's test: one line through the webhook (proves Manage Webhooks). True when it went out."""
    try:
        channel = await _channel(channel_id)
        hook = await _webhook(channel)
        if hook is not None:
            await hook.send(TEST_TEXT[lang], username="Quintetmon", allowed_mentions=discord.AllowedMentions.none(), wait=True)
        else:
            await channel.send(TEST_TEXT[lang] + " (no Manage Webhooks: lines are posted by the bot)",
                               allowed_mentions=discord.AllowedMentions.none())
        return True
    except Exception as e:
        LOGGER.warning("chat bridge test in %s: %s", channel_id, e)
        return False


def setup_listener():
    """Hooks the bridge to the bot's events (once)."""
    bot = _bot()
    if getattr(bot, "_chat_bridge_listening", False):
        return
    bot._chat_bridge_listening = True

    async def on_bridge_message(message):
        try:
            await handle_message(message)
        except Exception as e:
            LOGGER.warning("chat bridge listener: %s", e)

    async def on_bridge_delete(payload):
        try:
            await handle_delete([payload.message_id])
        except Exception as e:
            LOGGER.warning("chat bridge delete: %s", e)

    async def on_bridge_bulk_delete(payload):
        try:
            await handle_delete(list(payload.message_ids))
        except Exception as e:
            LOGGER.warning("chat bridge purge: %s", e)

    async def on_bridge_edit(payload):
        try:
            data = getattr(payload, "data", None) or {}
            guild = bot.get_guild(payload.guild_id) if getattr(payload, "guild_id", None) else None
            await handle_edit(payload.message_id, data.get("content"), guild)
        except Exception as e:
            LOGGER.warning("chat bridge edit: %s", e)
    bot.add_listener(on_bridge_message, "on_message")
    bot.add_listener(on_bridge_delete, "on_raw_message_delete")
    bot.add_listener(on_bridge_bulk_delete, "on_raw_bulk_message_delete")
    bot.add_listener(on_bridge_edit, "on_raw_message_edit")
