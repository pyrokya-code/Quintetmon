"""Posts to the official Discord server: new market listings and requests, rare catches, shiny hatches, new Champions,
epic / legendary titles, world bosses and new raids, each as an embed in one channel the developers pick.

    !announce here          this channel (in the official server) gets the posts
    !announce <channel id>  that channel
    !announce off           no more posts
    !announce test          a sample post, to check the bot can write there
    !announce <kind> on|off one kind of post (KINDS); all of them are on by default

The dev panel (Server > Official Discord) runs the same command. The language is the server's (Discord's server
language, like welcome.py). notify() never raises and never waits: a post must never break a sale or a catch, and it
does nothing when no channel is set (tests, other hosts).
"""

from __future__ import annotations

import asyncio
import time

import discord
from discord.ext import tasks

from pokebot.config import LOGGER
from pokebot.database import db

KINDS = ("market", "request", "catch", "hatch", "champion", "title", "boss", "raid")
KIND_LABELS = {"market": "market listings", "request": "market requests", "catch": "legendary / shiny catches",
               "hatch": "shiny hatches", "champion": "new Champions", "title": "epic / legendary titles",
               "boss": "world bosses", "raid": "new raids"}
SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{shiny}{dex}.png"
STATS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
STAT_SHORT = {"en": ("HP", "Atk", "Def", "SpA", "SpD", "Spe"), "es": ("PS", "Ata", "Def", "AtE", "DfE", "Vel")}
COLORS = {"market": 0x3BA55D, "request": 0x5865F2, "catch": 0xF1C40F, "hatch": 0xF1C40F, "champion": 0xE67E22,
          "title": 0x9B59B6, "boss": 0xED4245, "raid": 0xEB459E}

TEXT = {
    "en": {
        "market_item": ("🛒 New on the market", "**{who}** is selling **{qty}× {item}** for **{price}** coins each."),
        "market_mon": ("🛒 New on the market", "**{who}** is selling **{mon}** for **{price}** coins."),
        "request_item": ("📜 New request", "**{who}** wants **{qty}× {item}** and pays **{reward}** coins each."),
        "request_mon": ("📜 New request", "**{who}** wants **{mon}** and pays **{reward}** coins."),
        "catch_shiny": ("✨ Shiny catch!", "**{who}** caught a shiny **{species}**!"),
        "catch_legend": ("🌟 Legendary catch!", "**{who}** caught **{species}**!"),
        "catch_both": ("🌟 Shiny legendary!", "**{who}** caught a shiny **{species}**!"),
        "hatch": ("🥚 Shiny hatch!", "**{who}** hatched a shiny **{species}**!"),
        "champion": ("🏆 New Champion!", "**{who}** beat the Elite Four and the Champion!"),
        "champion_again": ("🏆 Champion again!", "**{who}** beat the Champion once more."),
        "title": ("🎖️ New title", "**{who}** unlocked the title **{title}**."),
        "boss": ("👹 A world boss appeared!", "**{name}** is here, team level {level}. One try each: it leaves <t:{ends}:R>."),
        "raid": ("🛡️ A new raid is open!", "A **{stars}★** raid with {floors} floors. Open until <t:{ends}:t>."),
        "test": ("✅ Quintetmon", "The game's news will be posted in this channel."),
        "ivs": "IVs", "nature": "Nature", "ability": "Ability", "hidden": "hidden", "gender": "Gender",
        "lv": "Lv.", "shiny": "shiny", "male": "male", "female": "female", "min": "at least",
        "footer": "Play Quintetmon with /play",
    },
    "es": {
        "market_item": ("🛒 Nuevo en el mercado", "**{who}** vende **{qty}× {item}** a **{price}** monedas cada uno."),
        "market_mon": ("🛒 Nuevo en el mercado", "**{who}** vende **{mon}** por **{price}** monedas."),
        "request_item": ("📜 Nueva petición", "**{who}** busca **{qty}× {item}** y paga **{reward}** monedas cada uno."),
        "request_mon": ("📜 Nueva petición", "**{who}** busca **{mon}** y paga **{reward}** monedas."),
        "catch_shiny": ("✨ ¡Captura shiny!", "¡**{who}** capturó un **{species}** shiny!"),
        "catch_legend": ("🌟 ¡Captura legendaria!", "¡**{who}** capturó a **{species}**!"),
        "catch_both": ("🌟 ¡Legendario shiny!", "¡**{who}** capturó un **{species}** shiny!"),
        "hatch": ("🥚 ¡Eclosión shiny!", "¡A **{who}** le nació un **{species}** shiny!"),
        "champion": ("🏆 ¡Nuevo Campeón!", "¡**{who}** venció al Alto Mando y al Campeón!"),
        "champion_again": ("🏆 ¡Campeón otra vez!", "**{who}** volvió a vencer al Campeón."),
        "title": ("🎖️ Nuevo título", "**{who}** consiguió el título **{title}**."),
        "boss": ("👹 ¡Apareció un jefe mundial!", "**{name}** está aquí, equipo de nivel {level}. Un intento cada uno: se va <t:{ends}:R>."),
        "raid": ("🛡️ ¡Nueva incursión abierta!", "Una incursión de **{stars}★** con {floors} pisos. Abierta hasta las <t:{ends}:t>."),
        "test": ("✅ Quintetmon", "Las novedades del juego se publicarán en este canal."),
        "ivs": "IVs", "nature": "Naturaleza", "ability": "Habilidad", "hidden": "oculta", "gender": "Género",
        "lv": "Nv.", "shiny": "shiny", "male": "macho", "female": "hembra", "min": "mínimo",
        "footer": "Juega a Quintetmon con /jugar",
    },
}


# ---- settings ---------------------------------------------------------------------------------------------------------
def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS announce_settings (key TEXT PRIMARY KEY, value TEXT)")


def _get(conn, key):
    row = conn.execute("SELECT value FROM announce_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def _set(conn, key, value):
    if value is None:
        conn.execute("DELETE FROM announce_settings WHERE key = ?", (key,))
    else:
        conn.execute("INSERT OR REPLACE INTO announce_settings (key, value) VALUES (?, ?)", (key, str(value)))


def settings():
    """{"channel": id or None, "off": {kinds switched off}}."""
    with db() as conn:
        _table(conn)
        channel, off = _get(conn, "channel"), _get(conn, "off")
    return {"channel": int(channel) if channel and channel.isdigit() else None,
            "off": {k for k in (off or "").split(",") if k in KINDS}}


def set_channel(channel_id):
    with db() as conn:
        _table(conn)
        _set(conn, "channel", int(channel_id) if channel_id else None)


def set_kind(kind, on):
    off = settings()["off"]
    off = off - {kind} if on else off | {kind}
    with db() as conn:
        _table(conn)
        _set(conn, "off", ",".join(k for k in KINDS if k in off))


def wanted(kind):
    """The channel id when posts of this kind go out, else None."""
    try:
        s = settings()
    except Exception as e:
        LOGGER.warning("announce settings: %s", e)
        return None
    return s["channel"] if s["channel"] and kind in KINDS and kind not in s["off"] else None


# ---- what a post says -------------------------------------------------------------------------------------------------
def _name(user_id):
    with db() as conn:
        row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return discord.utils.escape_markdown((row["name"] if row else None) or "?")


def _species(name, lang):
    from pokebot.api import species_label
    from pokebot.i18n import tr
    return tr(species_label(name or "?"), lang)


def _item(slug, lang):
    from pokebot.i18n import tr
    from pokebot.items import item_name
    return tr(item_name(slug), lang)


def _sprite(dex, shiny=False):
    try:
        dex = int(dex)
    except (TypeError, ValueError):
        return None
    return SPRITE.format(shiny="shiny/" if shiny else "", dex=dex) if 0 < dex < 90000 else None


def _ivs(ivs, lang, floor=False):
    """'31/31/31/0/31/31 (5×31)'; with floor (a request's minimums) only the asked ones: 'Atk 31, Spe 31'."""
    ivs = ivs or {}
    if floor:
        return ", ".join(f"{STAT_SHORT[lang][i]} {ivs[s]}" for i, s in enumerate(STATS) if ivs.get(s))
    vals = [int(ivs.get(s) or 0) for s in STATS]
    return "/".join(map(str, vals)) + f" ({sum(v == 31 for v in vals)}×31)"


def embed_for(kind, data, lang):
    """The post's embed (None for a kind it can't draw)."""
    from pokebot.i18n import tr
    t = TEXT[lang if lang in TEXT else "en"]
    fields, thumb = [], None
    if kind == "market":
        if data.get("item"):
            key, fmt = "market_item", {"item": _item(data["item"], lang), "qty": data.get("qty", 1)}
        else:
            mon = f"{'★ ' if data.get('shiny') else ''}{_species(data.get('species'), lang)} {t['lv']} {data.get('level', '?')}"
            key, fmt = "market_mon", {"mon": mon}
            thumb = _sprite(data.get("dex"), data.get("shiny"))
            if data.get("ivs"):
                fields.append((t["ivs"], _ivs(data["ivs"], lang)))
            if data.get("nature"):
                fields.append((t["nature"], tr(data["nature"], lang)))
            if data.get("ability"):
                fields.append((t["ability"], tr(str(data["ability"]).replace("-", " ").title(), lang)
                               + (f" ({t['hidden']})" if data.get("hidden") else "")))
        fmt.update(who=_name(data["user"]), price=f"{int(data.get('price') or 0):,}")
    elif kind == "request":
        if data.get("item"):
            key, fmt = "request_item", {"item": _item(data["item"], lang), "qty": data.get("qty", 1)}
        else:
            wants = data.get("wants") or {}
            key = "request_mon"
            fmt = {"mon": f"{'★ ' if wants.get('shiny') else ''}{_species(data.get('species'), lang)}"}
            thumb = _sprite(data.get("dex"), wants.get("shiny"))
            if wants.get("ivs"):
                fields.append((f"{t['ivs']} ({t['min']})", _ivs(wants["ivs"], lang, floor=True)))
            if wants.get("nature"):
                fields.append((t["nature"], tr(wants["nature"], lang)))
            if wants.get("ability"):
                fields.append((t["ability"], tr(wants["ability"].replace("-", " ").title(), lang)
                               + (f" ({t['hidden']})" if wants.get("hidden") else "")))
            if wants.get("gender") in ("M", "F"):
                fields.append((t["gender"], t["male"] if wants["gender"] == "M" else t["female"]))
        fmt.update(who=_name(data["user"]), reward=f"{int(data.get('reward') or 0):,}")
    elif kind in ("catch", "hatch"):
        shiny, legend = bool(data.get("shiny")), bool(data.get("legendary"))
        key = "hatch" if kind == "hatch" else ("catch_both" if shiny and legend else "catch_legend" if legend else "catch_shiny")
        fmt = {"who": _name(data["user"]), "species": _species(data.get("species"), lang)}
        thumb = _sprite(data.get("dex"), shiny)
    elif kind == "champion":
        key, fmt = ("champion_again" if data.get("rematch") else "champion"), {"who": _name(data["user"])}
    elif kind == "title":
        from pokebot.titles import TITLES
        title = TITLES.get(data.get("key"))
        if not title:
            return None
        key, fmt = "title", {"who": _name(data["user"]), "title": title["name_es" if lang == "es" else "name"]}
    elif kind == "boss":
        key, fmt = "boss", {"name": data.get("name", "?"), "level": data.get("level", "?"), "ends": int(data.get("ends") or 0)}
    elif kind == "raid":
        key, fmt = "raid", {"stars": data.get("stars", "?"), "floors": data.get("floors", "?"), "ends": int(data.get("ends") or 0)}
    elif kind == "test":
        key, fmt = "test", {}
    else:
        return None
    title, desc = t[key]
    embed = discord.Embed(title=title, description=desc.format(**fmt), color=COLORS.get(kind, 0x5865F2))
    for name, value in fields:
        embed.add_field(name=name, value=value, inline=True)
    if thumb:
        embed.set_thumbnail(url=thumb)
    embed.set_footer(text=t["footer"])
    return embed


# ---- sending ----------------------------------------------------------------------------------------------------------
async def _channel(channel_id):
    from pokebot.bot import bot
    channel = bot.get_channel(channel_id)
    if channel is None:
        channel = await bot.fetch_channel(channel_id)
    return channel


def channel_lang(channel):
    from pokebot.i18n import lang_from_locale
    return lang_from_locale(getattr(getattr(channel, "guild", None), "preferred_locale", None))


async def send(kind, data, channel_id):
    """Posts one embed. Returns the message, or None when it couldn't."""
    from pokebot.i18n import _current
    try:
        channel = await _channel(channel_id)
        lang = channel_lang(channel)
        _current.set(lang)                       # the send hook translates for this task's reader: the server's language
        embed = embed_for(kind, data, lang)
        if embed is None:
            return None
        return await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
    except Exception as e:
        LOGGER.warning("Official channel post (%s) failed: %s", kind, e)
        return None


def notify(kind, **data):
    """A post of this kind, when one is wanted: sent in the background on the bot's loop. Never raises."""
    try:
        channel_id = wanted(kind)
        if channel_id is None:
            return None
        loop = asyncio.get_running_loop()
    except RuntimeError:                         # no loop running (a plain script): nothing is sent
        return None
    except Exception as e:
        LOGGER.warning("announce %s: %s", kind, e)
        return None
    return loop.create_task(send(kind, data, channel_id))


def from_feed(user_id, kind, data):
    """Home's feed lines (feed.post) go to the channel too."""
    if kind in ("catch", "hatch", "champion", "title"):
        notify(kind, user=user_id, **{k: v for k, v in data.items() if k != "mon"})


# ---- new raids: one post per raid window ------------------------------------------------------------------------------
async def check_raid(now=None):
    """Posts this window's raid once (the window is remembered, so a restart doesn't post it again)."""
    from pokebot import raids as R
    now = time.time() if now is None else now
    if wanted("raid") is None or not R.is_open(now):
        return None
    window = R.raid_window(now)
    with db() as conn:
        _table(conn)
        last = _get(conn, "raid_window")
        if last is not None and last.lstrip("-").isdigit() and int(last) >= window:
            return None
        _set(conn, "raid_window", window)
    raid = await R.current_raid(now)
    return notify("raid", stars=raid["stars"], floors=len(raid["floors"]), ends=int(R.closes_at(now)))


def raid_spawned(raid, now=None):
    """A developer's spawnraid: a fresh raid in this window."""
    from pokebot import raids as R
    notify("raid", stars=raid["stars"], floors=len(raid["floors"]), ends=int(R.closes_at(now)))


@tasks.loop(seconds=60)
async def raid_announcer():
    await check_raid()


@raid_announcer.error
async def _raid_announcer_error(error):
    LOGGER.error("Raid announcer crashed", exc_info=error)


@raid_announcer.before_loop
async def _before_raid_announcer():
    from pokebot.bot import bot
    await bot.wait_until_ready()


# ---- the developers' command ------------------------------------------------------------------------------------------
def status_text():
    s = settings()
    where = f"<#{s['channel']}> (`{s['channel']}`)" if s["channel"] else "no channel (posts are off)"
    kinds = ", ".join(f"{'✅' if k not in s['off'] else '❌'} `{k}` {KIND_LABELS[k]}" for k in KINDS)
    return (f"**Official channel:** {where}\n{kinds}\n"
            "`!announce here` / `!announce <channel id>` / `!announce off` / `!announce test` / `!announce <kind> on|off`")


async def command(ctx, *args):
    """`!announce ...` (see the module's doc). Returns the reply."""
    args = [a.strip().lower() for a in args if a and a.strip()]
    if not args:
        return status_text()
    first = args[0]
    if first == "off":
        set_channel(None)
        return "Posts to the official channel are off."
    if first == "here":
        channel = getattr(ctx, "channel", None)
        if channel is None or getattr(channel, "guild", None) is None:
            return "Use `!announce here` in a channel of the official server (or give the channel's id)."
        first = str(channel.id)
    first = first.strip("<#>")
    if first.isdigit():
        try:
            channel = await _channel(int(first))
        except Exception:
            return "I can't see that channel: is the bot in that server, and can it read the channel?"
        me = getattr(getattr(channel, "guild", None), "me", None)
        perms = channel.permissions_for(me) if me is not None and hasattr(channel, "permissions_for") else None
        if perms is not None and not (perms.send_messages and perms.embed_links):
            return "The bot can't post there: it needs Send Messages and Embed Links in that channel."
        set_channel(channel.id)
        await asyncio.ensure_future(send("test", {}, channel.id))      # (its own task: the language it sets stays there)
        return f"The game's news now goes to <#{channel.id}> ({channel_lang(channel)}). A test post was sent there."
    if first == "test":
        s = settings()
        if not s["channel"]:
            return "No channel set yet: `!announce here` in the official server first."
        message = await asyncio.ensure_future(send("test", {}, s["channel"]))
        return "Test post sent." if message else "The test post failed: check the bot's permissions in that channel."
    if first in KINDS and len(args) > 1 and args[1] in ("on", "off"):
        set_kind(first, args[1] == "on")
        return status_text()
    return status_text()
