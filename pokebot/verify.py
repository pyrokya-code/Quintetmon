"""Verification in the official Discord: who each member is in the game.

Setup (the dev panel's "Official Discord" card, `setup_server`): the bot makes (or reuses) a "Verified" role and a
verification channel (the one picked in the panel, else one whose name says "verification", e.g. "✅・verification", else
a new one). Everyone sees that channel and can write in it. Everywhere else @everyone is denied View Channel: in the
server's base permissions and, the owner's ask, in every other channel's own overwrite, where the role gets an allow
(a channel deny on @everyone beats a server-wide role allow, so the role needs it there too). A channel that already
denied @everyone (staff only) is private: left alone, the role isn't let in. Other roles are never touched. Nothing changes without the bot having every permission it needs (`NEEDED`).

Each trainer gets a one-time code when they ask for it in the app (Home > "Verify on Discord" > Show code: `code_for`,
8 digits, kept in `verify_codes`); it lasts `CODE_TTL` seconds and asking again replaces it. A member who types it in the verification channel gets the role and the trainer's
name as their nickname; the message is deleted and the Discord account is linked to the game account
(`discord_links`, one each way: a newer link replaces an older one, whose member loses the role). The code is used up:
the app shows a new one next time. Staff can unlink a member from the dev panel (role taken away).

Wrong codes: `MAX_FAILS` a member per `FAIL_WINDOW`, then they wait (no guessing 8 digits). Every message typed in
the channel is deleted (the owner: only the guide stays), staff's too (theirs with no answer). The answer (verified or
why not) goes by DM; only when the member's DMs are closed it is posted in the channel, gone after `REPLY_SECONDS`.
"""

from __future__ import annotations

import re
import secrets
import time

import discord

from pokebot.config import LOGGER
from pokebot.database import db

CODE_DIGITS = 8
CODE_TTL = 60                         # seconds a shown code works (the owner: made on the spot, lasts a few seconds)
MAX_FAILS, FAIL_WINDOW = 5, 3600
REPLY_SECONDS = 15                    # the bot's answers in the channel go away after this
ROLE_NAMES = {"es": "Verificado", "en": "Verified"}
CHANNEL_NAMES = {"es": "verificación", "en": "verification"}
KNOWN_ROLE_NAMES = {"verificado", "verified"}
KNOWN_CHANNEL_WORDS = ("verificación", "verificacion", "verification", "verificar", "verify")
NEEDED = ("manage_roles", "manage_channels", "manage_nicknames", "manage_messages", "view_channel",
          "send_messages", "embed_links", "read_message_history")
NEEDED_LABELS = {"manage_roles": "Manage Roles", "manage_channels": "Manage Channels",
                 "manage_nicknames": "Manage Nicknames", "manage_messages": "Manage Messages",
                 "view_channel": "View Channels", "send_messages": "Send Messages", "embed_links": "Embed Links",
                 "read_message_history": "Read Message History"}
FAILS = {}                            # discord id -> [times of wrong codes]

REPLIES = {
    "ok": {"en": "✅ {mention} you're verified as **{name}**. Welcome!",
           "es": "✅ {mention} ya estás verificado como **{name}**. ¡Bienvenido!"},
    "wrong": "❌ {mention} Wrong, used or expired code: open Quintetmon, Home > Verify on Discord > Show code, and type it "
             "here within " + str(CODE_TTL) + " seconds.\n"
             "❌ {mention} Código incorrecto, usado o vencido: abrí Quintetmon, Inicio > Verificarte en Discord > Mostrar código, "
             "y escribilo acá antes de " + str(CODE_TTL) + " segundos.",
    "slow": "⏳ {mention} Too many wrong codes: try again in a while.\n"
            "⏳ {mention} Demasiados códigos incorrectos: probá de nuevo en un rato.",
    "error": "⚠️ {mention} Something went wrong, the team has been told. Try again later.\n"
             "⚠️ {mention} Algo falló, el equipo ya lo sabe. Probá de nuevo más tarde.",
}
GUIDE = {
    "title": "✅ Verification · Verificación",
    "en": ("**English** · To see the rest of the server, link your Quintetmon account:\n"
           "1. Open Quintetmon (the Activity with /play, the Android or Windows app).\n"
           "2. On Home, tap **Verify on Discord** and then **Show code**.\n"
           "3. Type that code here, as a plain message, within " + str(CODE_TTL) + " seconds.\n"
           "Your message is deleted and the bot tells you by DM how it went. Your nickname here becomes your trainer's "
           "name. Each code works once."),
    "es": ("**Español** · Para ver el resto del servidor, vinculá tu cuenta de Quintetmon:\n"
           "1. Abrí Quintetmon (la Actividad con /play, o la app de Android o Windows).\n"
           "2. En Inicio, tocá **Verificarte en Discord** y después **Mostrar código**.\n"
           "3. Escribí ese código acá, como un mensaje normal, antes de " + str(CODE_TTL) + " segundos.\n"
           "Tu mensaje se borra y el bot te avisa por MD cómo salió. Tu apodo acá pasa a ser el nombre de tu "
           "entrenador. Cada código sirve una sola vez."),
}


# ---- storage ----------------------------------------------------------------------------------------------------------
def _tables(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS verify_codes (user_id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, "
                 "at REAL NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS discord_links (discord_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL "
                 "UNIQUE, discord_name TEXT, at REAL NOT NULL)")


def settings():
    """{"guild", "role", "channel"} once the server was set up, else None."""
    from pokebot.announce import _get, _table
    with db() as conn:
        _table(conn)
        vals = {k: _get(conn, f"verify:{k}") for k in ("guild", "role", "channel", "message")}
    if not all(str(vals[k] or "").isdigit() for k in ("guild", "role", "channel")):
        return None
    return {k: int(v) for k, v in vals.items() if str(v or "").isdigit()}


def _save_settings(**vals):
    from pokebot.announce import _set, _table
    with db() as conn:
        _table(conn)
        for k, v in vals.items():
            _set(conn, f"verify:{k}", v)


def is_open():
    return settings() is not None


def _new_code():
    return str(10 ** (CODE_DIGITS - 1) + secrets.randbelow(9 * 10 ** (CODE_DIGITS - 1)))


def code_for(user_id, now=None):
    """A fresh code for the trainer, made now and good for CODE_TTL seconds (replaces any earlier one)."""
    now = time.time() if now is None else now
    with db() as conn:
        _tables(conn)
        conn.execute("DELETE FROM verify_codes WHERE at < ?", (now - CODE_TTL,))
        while True:
            code = _new_code()
            if not conn.execute("SELECT 1 FROM verify_codes WHERE code = ?", (code,)).fetchone():
                break
        conn.execute("INSERT OR REPLACE INTO verify_codes (user_id, code, at) VALUES (?, ?, ?)", (user_id, code, now))
    return code


def link_of(user_id):
    """{"discord_id", "name", "at"} for the Discord account linked to this trainer, or None."""
    with db() as conn:
        _tables(conn)
        row = conn.execute("SELECT * FROM discord_links WHERE user_id = ?", (user_id,)).fetchone()
    return {"discord_id": str(row["discord_id"]), "name": row["discord_name"], "at": row["at"]} if row else None


def trainer_of(discord_id):
    """The game account linked to this Discord member, or None."""
    with db() as conn:
        _tables(conn)
        row = conn.execute("SELECT user_id FROM discord_links WHERE discord_id = ?", (discord_id,)).fetchone()
    return row["user_id"] if row else None


def links():
    """Every link, newest first, with the trainer's name: for the dev panel."""
    with db() as conn:
        _tables(conn)
        rows = conn.execute("SELECT l.*, t.name AS trainer FROM discord_links l LEFT JOIN trainers t "
                            "ON t.user_id = l.user_id ORDER BY l.at DESC").fetchall()
    return [{"discord_id": str(r["discord_id"]), "discord_name": r["discord_name"], "user_id": str(r["user_id"]),
             "trainer": r["trainer"], "at": r["at"]} for r in rows]


def status_json(user_id):
    """What the app's verification sheet shows (no code: that one is asked for apart)."""
    cfg = settings()
    if cfg is None:
        return None
    return {"linked": link_of(user_id), "url": f"https://discord.com/channels/{cfg['guild']}/{cfg['channel']}"}


def use_code(code, discord_id, discord_name, now=None):
    """A code typed by a member: (trainer id, earlier discord ids that lose the role) or (None, reason).
    reason: "slow" (too many wrong ones lately) or "wrong". Uses the code up and links the accounts."""
    now = time.time() if now is None else now
    recent = [t for t in FAILS.get(discord_id, []) if now - t < FAIL_WINDOW]
    FAILS[discord_id] = recent
    if len(recent) >= MAX_FAILS:
        return None, "slow"
    code = re.sub(r"[\s\-.]", "", str(code or ""))
    with db() as conn:
        _tables(conn)
        row = conn.execute("SELECT user_id FROM verify_codes WHERE code = ? AND at >= ?", (code, now - CODE_TTL)).fetchone() \
            if code.isdigit() and len(code) == CODE_DIGITS else None
        if row is None:
            recent.append(now)
            return None, "wrong"
        user_id = row["user_id"]
        conn.execute("DELETE FROM verify_codes WHERE user_id = ?", (user_id,))
        old = [r["discord_id"] for r in conn.execute("SELECT discord_id FROM discord_links WHERE user_id = ? "
                                                    "AND discord_id != ?", (user_id, discord_id))]
        conn.execute("DELETE FROM discord_links WHERE user_id = ? OR discord_id = ?", (user_id, discord_id))
        conn.execute("INSERT INTO discord_links (discord_id, user_id, discord_name, at) VALUES (?, ?, ?, ?)",
                     (discord_id, user_id, str(discord_name or "")[:64], now))
    FAILS.pop(discord_id, None)
    return user_id, old


def unlink(discord_id):
    with db() as conn:
        _tables(conn)
        return conn.execute("DELETE FROM discord_links WHERE discord_id = ?", (discord_id,)).rowcount > 0


def trainer_name(user_id):
    with db() as conn:
        row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return row["name"] if row else None


# ---- Discord side -----------------------------------------------------------------------------------------------------
def _bot():
    from pokebot.bot import bot
    return bot


def missing_perms(guild):
    """The permissions the bot lacks in this server for verification (labels), [] when it has them all."""
    me = getattr(guild, "me", None)
    if me is None:
        return [NEEDED_LABELS[p] for p in NEEDED]
    perms = me.guild_permissions
    if perms.administrator:
        return []
    return [NEEDED_LABELS[p] for p in NEEDED if not getattr(perms, p, False)]


def _own_view(guild):
    """True when the bot still sees the server once @everyone can't: one of its own roles gives View Channel."""
    me = guild.me
    return any(r.permissions.administrator or r.permissions.view_channel for r in me.roles if r != guild.default_role)


def find_channel(guild):
    """An existing verification channel, by its name ("✅・verification", "verificación"...), or None."""
    return next((c for c in guild.text_channels if any(w in c.name.lower() for w in KNOWN_CHANNEL_WORDS)), None)


async def setup_server(guild_id, channel_id=None):
    """Makes / reuses the role and the channel and sets the permissions. Returns a report:
    {"ok", "error"?, "missing"?, "role", "channel", "hidden": [channels now for the role only],
    "private": [channels that already denied @everyone: left alone], "failed": [names]}."""
    bot = _bot()
    guild = bot.get_guild(int(guild_id))
    if guild is None:
        return {"ok": False, "error": "guild"}
    missing = missing_perms(guild)
    if missing:
        return {"ok": False, "error": "perms", "missing": missing}
    if not _own_view(guild):
        return {"ok": False, "error": "own_view"}
    from pokebot.i18n import lang_from_locale
    lang = lang_from_locale(guild.preferred_locale)
    cfg = settings() or {}
    reason = "Quintetmon verification"
    everyone = guild.default_role
    # the role
    role = guild.get_role(cfg.get("role", 0)) if cfg.get("guild") == guild.id else None
    role = role or next((r for r in guild.roles if r.name.lower() in KNOWN_ROLE_NAMES and not r.managed), None)
    if role is None:
        role = await guild.create_role(name=ROLE_NAMES[lang], permissions=discord.Permissions(view_channel=True),
                                       reason=reason)
    elif not role.permissions.view_channel:
        perms = role.permissions
        perms.view_channel = True
        await role.edit(permissions=perms, reason=reason)
    # the channel: everyone in, the verified out (they don't need it any more), the bot can clean it
    open_ow = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True,
                                          add_reactions=False, attach_files=False, embed_links=False,
                                          create_public_threads=False, create_private_threads=False,
                                          mention_everyone=False, use_application_commands=False)
    bot_ow = discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True,
                                         read_message_history=True, manage_messages=True)
    channel = guild.get_channel(int(channel_id)) if str(channel_id or "").isdigit() else None
    if channel is None and cfg.get("guild") == guild.id:
        channel = guild.get_channel(cfg.get("channel", 0))
    channel = channel or find_channel(guild)
    if channel is None:
        channel = await guild.create_text_channel(CHANNEL_NAMES[lang], position=0, reason=reason, overwrites={
            everyone: open_ow, role: discord.PermissionOverwrite(view_channel=False), guild.me: bot_ow})
    else:
        await channel.set_permissions(everyone, overwrite=open_ow, reason=reason)
        await channel.set_permissions(role, overwrite=discord.PermissionOverwrite(view_channel=False), reason=reason)
        await channel.set_permissions(guild.me, overwrite=bot_ow, reason=reason)
    # every other channel: @everyone denied by its own overwrite, the role allowed (private ones left alone)
    hidden, private, failed = [], [], []
    for ch in guild.channels:
        if ch.id == channel.id:
            continue
        ow, role_ow = ch.overwrites_for(everyone), ch.overwrites_for(role)
        if ow.view_channel is False and role_ow.view_channel is not True:
            private.append(ch.name)
            continue
        try:
            if ow.view_channel is not False:
                ow.view_channel = False
                await ch.set_permissions(everyone, overwrite=ow, reason=reason)
            if role_ow.view_channel is not True:
                role_ow.view_channel = True
                await ch.set_permissions(role, overwrite=role_ow, reason=reason)
            hidden.append(ch.name)
        except discord.HTTPException as e:
            LOGGER.warning("verification: channel %s not changed: %s", ch.name, e)
            failed.append(ch.name)
    if everyone.permissions.view_channel:
        perms = everyone.permissions
        perms.view_channel = False
        await everyone.edit(permissions=perms, reason=reason)
    # the guide at the top of the channel (edited when it is already there)
    embed = guide_embed()
    message_id = cfg.get("message") if cfg.get("channel") == channel.id else None
    msg = None
    if message_id:
        try:
            msg = await channel.get_partial_message(message_id).edit(embed=embed)
        except discord.HTTPException:
            msg = None
    if msg is None:
        msg = await channel.send(embed=embed)
    _save_settings(guild=guild.id, role=role.id, channel=channel.id, message=msg.id)
    LOGGER.info("Verification set up in %s: role %s, channel #%s", guild.name, role.name, channel.name)
    return {"ok": True, "role": role.name, "channel": channel.name, "hidden": hidden, "private": private,
            "failed": failed}


def guide_embed():
    embed = discord.Embed(title=GUIDE["title"], description=f"{GUIDE['es']}\n\n{GUIDE['en']}", color=0x3BA55D)
    embed.set_footer(text="Quintetmon")
    return embed


def nickname(name):
    return str(name or "")[:32] or None


async def _set_member(guild, member, user_id, role):
    """Role + nickname for a member that was just linked. Returns True when the nickname could be set."""
    await member.add_roles(role, reason=f"Quintetmon verification (trainer {user_id})")
    try:
        await member.edit(nick=nickname(trainer_name(user_id)), reason="Quintetmon trainer name")
        return True
    except discord.HTTPException as e:                  # the owner, or a member above the bot's role
        LOGGER.info("verification: nickname of %s not changed: %s", member, e)
        return False


async def _drop_role(guild, discord_id, role):
    member = guild.get_member(discord_id)
    if member is None:
        try:
            member = await guild.fetch_member(discord_id)
        except discord.HTTPException:
            return
    try:
        await member.remove_roles(role, reason="Quintetmon account linked to another member")
    except discord.HTTPException as e:
        LOGGER.info("verification: role of %s not removed: %s", discord_id, e)


def _trainer_lang(user_id):
    from pokebot.i18n import get_pref
    return get_pref(user_id)[0] or "es"


async def handle_message(message):
    """A message in the verification channel. Returns what happened ("ok", "wrong", "slow", "error"), or None when the
    message isn't for verification."""
    cfg = settings()
    if cfg is None or getattr(message.channel, "id", None) != cfg["channel"] or getattr(message.author, "bot", False):
        return None
    member, guild = message.author, message.guild
    if guild is None or not isinstance(member, discord.Member):
        return None
    text = (message.content or "").strip()
    staff = member.guild_permissions.manage_messages or member.guild_permissions.administrator
    try:
        await message.delete()                           # nothing stays under the guide
    except discord.HTTPException:
        pass
    if staff and not re.fullmatch(r"[\d\s\-.]+", text):
        return None                                      # staff's notes: gone, no answer
    try:
        user_id, extra = use_code(text, member.id, str(member))
        if user_id is None:
            outcome, line = extra, REPLIES[extra].format(mention=member.mention)
        else:
            role = guild.get_role(cfg["role"])
            if role is None:
                raise LookupError("the verification role is gone")
            await _set_member(guild, member, user_id, role)
            for old in extra:
                await _drop_role(guild, old, role)
            outcome = "ok"
            line = REPLIES["ok"][_trainer_lang(user_id)].format(mention=member.mention,
                                                                name=discord.utils.escape_markdown(trainer_name(user_id) or "?"))
    except Exception as e:
        LOGGER.warning("verification of %s failed: %s", member, e)
        outcome, line = "error", REPLIES["error"].format(mention=member.mention)
    await _answer(member, message.channel, line)
    return outcome


async def _answer(member, channel, line):
    """By DM (the owner's ask); in the channel for a while when the member's DMs are closed."""
    try:
        await member.send(line.replace(f"{member.mention} ", ""))
        return "dm"
    except Exception:
        pass
    try:
        await channel.send(line, delete_after=REPLY_SECONDS, allowed_mentions=discord.AllowedMentions(users=[member]))
        return "channel"
    except discord.HTTPException:
        return None


async def unverify(discord_id):
    """Staff: takes the link and the role away from a member. True when there was a link."""
    discord_id = int(discord_id)
    had = unlink(discord_id)
    cfg = settings()
    if cfg is not None:
        guild = _bot().get_guild(cfg["guild"])
        role = guild.get_role(cfg["role"]) if guild is not None else None
        if role is not None:
            await _drop_role(guild, discord_id, role)
    return had


def renamed(user_id, name):
    """The trainer changed their name in the game: their nickname follows (in the background, never raises)."""
    try:
        import asyncio
        link = link_of(user_id)
        cfg = settings()
        if link is None or cfg is None:
            return None
        loop = asyncio.get_running_loop()
    except Exception:
        return None

    async def go():
        try:
            guild = _bot().get_guild(cfg["guild"])
            member = guild and (guild.get_member(int(link["discord_id"])) or await guild.fetch_member(int(link["discord_id"])))
            if member is not None:
                await member.edit(nick=nickname(name), reason="Quintetmon trainer name")
        except Exception as e:
            LOGGER.info("verification: nickname not updated: %s", e)
    return loop.create_task(go())


def panel_json():
    """The dev panel's verification part: where it is set up, how many are linked, the permissions the bot lacks."""
    cfg = settings()
    out = {"set": None, "count": len(links()), "missing": {}}
    try:
        bot = _bot()
        for guild in getattr(bot, "guilds", None) or []:
            out["missing"][str(guild.id)] = missing_perms(guild)
        if cfg is not None:
            guild = bot.get_guild(cfg["guild"])
            role = guild.get_role(cfg["role"]) if guild is not None else None
            channel = guild.get_channel(cfg["channel"]) if guild is not None else None
            out["set"] = {"guild": str(cfg["guild"]), "role": getattr(role, "name", None),
                          "channel": getattr(channel, "name", None), "channel_id": str(cfg["channel"])}
        out["found"] = {str(g.id): str(c.id) for g in getattr(bot, "guilds", None) or [] for c in [find_channel(g)] if c}
    except Exception as e:
        LOGGER.warning("verification panel: %s", e)
    return out


# ---- keeping links in step with Discord ---------------------------------------------------------------------------
# The bot runs without the privileged Server Members intent, so Discord sends no event when a member loses the role or
# leaves. Instead `sync_links` (each `boards.board_loop` tick, 15 s) looks at CHECK_PER_TICK linked members in turn
# (one REST call each): left the server or no longer has the role -> the link goes, Home shows "Verify on Discord"
# again. A role given by hand to someone with no link can't be tied to an account: left as it is.
CHECK_PER_TICK = 10
_cursor = [0]


async def sync_links():
    """Checks the next CHECK_PER_TICK links. Returns the Discord ids unlinked."""
    cfg = settings()
    if cfg is None:
        return []
    guild = _bot().get_guild(cfg["guild"])
    role = guild.get_role(cfg["role"]) if guild is not None else None
    if role is None:
        return []
    every = [int(l["discord_id"]) for l in reversed(links())]          # oldest first: a stable order
    if not every:
        return []
    start = _cursor[0] % len(every)
    batch = (every[start:] + every[:start])[:CHECK_PER_TICK]
    _cursor[0] = start + len(batch)
    gone = []
    for discord_id in batch:
        member = guild.get_member(discord_id)
        if member is None:
            try:
                member = await guild.fetch_member(discord_id)
            except discord.NotFound:
                member = None                                         # left (or was kicked / banned)
            except discord.HTTPException as e:
                LOGGER.info("verification check of %s skipped: %s", discord_id, e)
                continue
        if member is None or all(getattr(r, "id", None) != role.id for r in member.roles):
            unlink(discord_id)
            gone.append(discord_id)
            LOGGER.info("verification: %s unlinked (%s)", discord_id, "left" if member is None else "role removed")
    return gone


def setup_listener():
    """Hooks handle_message to the bot's messages (once)."""
    bot = _bot()
    if getattr(bot, "_verify_listening", False):
        return
    bot._verify_listening = True

    async def on_verify_message(message):
        try:
            await handle_message(message)
        except Exception as e:
            LOGGER.warning("verification listener: %s", e)
    bot.add_listener(on_verify_message, "on_message")
