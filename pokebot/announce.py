"""Posts to the official Discord server: new market listings and requests, rare catches, shiny hatches, new Champions,
epic / legendary titles, world bosses and new raids, each kind in the channel the developers picked for it.

No commands: the dev panel's "Official Discord" card lists the text channels the bot can post in (every server it is
in, by category) and has one picker per kind (KINDS): a channel or "off" (`GET /api/dev/announce`, `POST` saves /
tests). Posts go only to the picked channels, in that server's language (Discord's server language, like welcome.py).
notify() never raises and never waits: a post must never break a sale or a catch, and it does nothing for a kind with
no channel (tests, other hosts).
"""

from __future__ import annotations

import asyncio
import time

import discord
from discord.ext import tasks

from pokebot.config import LOGGER
from pokebot.database import db

KINDS = ("market", "request", "legend", "shiny", "hatch", "champion", "title", "boss", "raid",
         "guilds", "leaders", "calendar", "ticket", "chat_en", "chat_es", "updates")
CHAT = ("chat_en", "chat_es")                 # the global chat's rooms, linked both ways (chat_bridge.py), not posts
LIVE = ("guilds", "leaders", "calendar")     # one message kept up to date in the channel (boards.py)
KIND_LABELS = {"guilds": "guild directory (kept up to date)", "leaders": "leaderboards (kept up to date)",
               "calendar": "event calendar with countdowns (kept up to date)", "ticket": "players' tickets (from the app)",
               "market": "market listings", "request": "market requests", "legend": "legendary catches", "shiny": "shiny catches",
               "hatch": "lucky shiny hatches (not one kept from a shiny parent)", "champion": "new Champions", "title": "epic / legendary titles",
               "boss": "world bosses", "raid": "new raids",
               "chat_en": "game chat, English room (both ways)", "chat_es": "game chat, Spanish room (both ways)",
               "updates": "game updates (changelog.py: new entries go out after a reload)"}
SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{shiny}{dex}.png"
STATS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
STAT_SHORT = {"en": ("HP", "Atk", "Def", "SpA", "SpD", "Spe"), "es": ("PS", "Ata", "Def", "AtE", "DfE", "Vel")}
COLORS = {"market": 0x3BA55D, "request": 0x5865F2, "legend": 0xF1C40F, "shiny": 0xF1C40F, "hatch": 0xF1C40F, "champion": 0xE67E22,
          "title": 0x9B59B6, "boss": 0xED4245, "raid": 0xEB459E, "ticket": 0x95A5A6}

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
        "raid_boss": ("🛡️ A new raid is open: {boss}!", "A **{stars}★** raid with {floors} floors. Final boss: **{boss}**. Open until <t:{ends}:t>."),
        "raid_floors": "Floors", "raid_floor": "Floor {n}",
        "test": ("✅ Quintetmon", "The game's news will be posted in this channel."),
        "ticket": ("🎫 Ticket #{id} · {category}", "{text}"), "trainer": "Trainer",
        "cats": {"bug": "Bug", "question": "Question", "report": "Player report", "idea": "Idea", "other": "Other"},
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
        "raid_boss": ("🛡️ ¡Nueva incursión abierta: {boss}!", "Una incursión de **{stars}★** con {floors} pisos. Jefe final: **{boss}**. Abierta hasta las <t:{ends}:t>."),
        "raid_floors": "Pisos", "raid_floor": "Piso {n}",
        "test": ("✅ Quintetmon", "Las novedades del juego se publicarán en este canal."),
        "ticket": ("🎫 Ticket #{id} · {category}", "{text}"), "trainer": "Entrenador",
        "cats": {"bug": "Error", "question": "Pregunta", "report": "Reporte de jugador", "idea": "Idea", "other": "Otro"},
        "ivs": "IVs", "nature": "Naturaleza", "ability": "Habilidad", "hidden": "oculta", "gender": "Género",
        "lv": "Nv.", "shiny": "shiny", "male": "macho", "female": "hembra", "min": "mínimo",
        "footer": "Juega a Quintetmon con /jugar",
    },
}


# ---- settings: kind -> channel id ---------------------------------------------------------------------------------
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


def routes():
    """{kind: channel id} for the kinds that are posted."""
    with db() as conn:
        _table(conn)
        rows = conn.execute("SELECT key, value FROM announce_settings WHERE key LIKE 'route:%'").fetchall()
    out = {}
    old_catch = None
    for r in rows:
        kind = r["key"][6:]
        if kind == "catch" and str(r["value"]).isdigit():         # before legendary / shiny catches were split (Dec 16)
            old_catch = int(r["value"])
        elif kind in KINDS and str(r["value"]).isdigit():
            out[kind] = int(r["value"])
    if old_catch is not None:
        for kind in ("legend", "shiny"):
            out.setdefault(kind, old_catch)
    return out


def set_routes(new):
    """Saves {kind: channel id or None/""}; kinds left out stay as they were."""
    with db() as conn:
        _table(conn)
        if any(k in (new or {}) for k in ("legend", "shiny")):
            _set(conn, "route:catch", None)                      # (the old combined route, see routes())
        for kind, cid in (new or {}).items():
            if kind in KINDS:
                cid = str(cid or "").strip()
                _set(conn, f"route:{kind}", int(cid) if cid.isdigit() else None)


def wanted(kind):
    """The channel id when posts of this kind go out, else None."""
    try:
        return routes().get(kind)
    except Exception as e:
        LOGGER.warning("announce settings: %s", e)
        return None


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


def _mon_fields(fields, data, t, lang):
    """IVs, nature and ability of a listed / caught / hatched Pokemon, when known."""
    from pokebot.i18n import tr
    if isinstance(data.get("ivs"), dict) and data["ivs"]:
        fields.append((t["ivs"], _ivs(data["ivs"], lang)))
    if data.get("nature"):
        fields.append((t["nature"], tr(str(data["nature"]), lang)))
    if data.get("ability"):
        fields.append((t["ability"], tr(str(data["ability"]).replace("-", " ").title(), lang)
                       + (f" ({t['hidden']})" if data.get("hidden") else "")))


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
            _mon_fields(fields, data, t, lang)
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
    elif kind in ("legend", "shiny", "hatch"):
        shiny, legend = bool(data.get("shiny")), bool(data.get("legendary"))
        key = "hatch" if kind == "hatch" else ("catch_both" if shiny and legend else "catch_legend" if legend else "catch_shiny")
        fmt = {"who": _name(data["user"]), "species": _species(data.get("species"), lang)}
        thumb = _sprite(data.get("dex"), shiny)
        _mon_fields(fields, data, t, lang)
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
        fmt = {"stars": data.get("stars", "?"), "floors": data.get("floors", "?"), "ends": int(data.get("ends") or 0)}
        lineup = [f for f in (data.get("lineup") or []) if f.get("species")]
        key = "raid"
        if lineup:                                       # the boss = the last floor's Pokemon; every floor listed
            boss = lineup[-1]
            key, fmt["boss"] = "raid_boss", _species(boss["species"], lang)
            thumb = _sprite(boss.get("dex"))
            if len(lineup) > 1:
                fields.append((t["raid_floors"], "\n".join(
                    f"{t['raid_floor'].format(n=i + 1)}: {_species(f['species'], lang)}" for i, f in enumerate(lineup))))
    elif kind == "ticket":
        key = "ticket"
        fmt = {"id": data.get("id", "?"), "category": t["cats"].get(data.get("category"), "?"),
               "text": str(data.get("text") or "")[:3500]}
        fields.append((t["trainer"], f"{_name(data['user'])} (<@{int(data['user'])}>)"))
    elif kind == "test":
        key, fmt = "test", {}
    else:
        return None
    title, desc = t[key]
    embed = discord.Embed(title=title.format(**fmt), description=desc.format(**fmt), color=COLORS.get(kind, 0x5865F2))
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
    mon = data.get("mon") or {}
    data = {k: v for k, v in data.items() if k != "mon"}
    if mon:                                              # the catch / hatch's summary: IVs, nature, ability in the post
        data.update(ivs=mon.get("ivs"), nature=mon.get("nature"), ability=mon.get("ability"),
                    hidden=bool(mon.get("hidden_ability")))
    if kind == "catch":                                  # a legendary and a shiny each go to their own channel;
        legend = notify("legend", user=user_id, **data) if data.get("legendary") else None   # a shiny legend to both,
        if data.get("shiny") and not (legend and wanted("legend") == wanted("shiny")):      # once if it's the same one
            notify("shiny", user=user_id, **data)
    elif kind in ("hatch", "champion", "title"):
        notify(kind, user=user_id, **data)


# ---- catch / hatch posts made before they carried IVs / nature / ability: edited once --------------------------------
BACKFILL_MARK = "backfill_mon_fields"
BACKFILL_SCAN = 300                  # the newest messages looked at in each channel
_backfill_tried = [False]


def _feed_rows(kind):
    """Home's feed lines a post of `kind` came from, with their summary: [(at, user_id, data)]."""
    import json as _json
    from pokebot.feed import _table as feed_table
    source = "hatch" if kind == "hatch" else "catch"
    with db() as conn:
        feed_table(conn)
        rows = conn.execute("SELECT at, user_id, data FROM feed WHERE kind = ? ORDER BY id", (source,)).fetchall()
    out = []
    for r in rows:
        data = _json.loads(r["data"])
        if not data.get("mon") or (kind == "legend" and not data.get("legendary")) or (kind == "shiny" and not data.get("shiny")):
            continue
        out.append((r["at"], r["user_id"], data))
    return out


async def _backfill_channel(bot, kind, channel_id, rows):
    edited = 0
    channel = await _channel(channel_id)
    lang = channel_lang(channel)
    me = getattr(bot, "user", None)
    async for message in channel.history(limit=BACKFILL_SCAN):
        if me is not None and getattr(message, "author", None) != me:
            continue
        embed = (message.embeds or [None])[0]
        thumb = getattr(getattr(embed, "thumbnail", None), "url", None) or ""
        if embed is None or embed.fields or not thumb:
            continue
        at = message.created_at.timestamp()
        match = min((r for r in rows if thumb == _sprite(r[2].get("dex"), r[2].get("shiny")) and abs(r[0] - at) < MATCH_SECONDS),
                    key=lambda r: abs(r[0] - at), default=None)
        if match is None:
            continue
        at_, user_id, data = match
        mon = data["mon"]
        full = {k: v for k, v in data.items() if k != "mon"}
        full.update(user=user_id, ivs=mon.get("ivs"), nature=mon.get("nature"), ability=mon.get("ability"),
                    hidden=bool(mon.get("hidden_ability")))
        new = embed_for(kind, full, lang)
        if new is not None and new.fields:
            await message.edit(embed=new)
            edited += 1
    return edited


async def backfill_once():
    """Once: the legendary / shiny / hatch posts already in their channels that have no IVs / nature / ability get
    them, from the feed line they came from (same Pokemon picture, posted within MATCH_SECONDS). Returns how many
    were edited, or None when already done. A channel it can't read (no Read Message History) is left alone."""
    from pokebot.bot import bot
    with db() as conn:
        _table(conn)
        if _get(conn, BACKFILL_MARK):
            return None
    picked = routes()
    edited = 0
    failed = False
    for kind in ("legend", "shiny", "hatch"):
        channel_id = picked.get(kind)
        rows = _feed_rows(kind) if channel_id else []
        if not rows:
            continue
        try:
            edited += await _backfill_channel(bot, kind, channel_id, rows)
        except Exception as e:                           # (no Read Message History...): tried again on the next start
            LOGGER.warning("Backfill of the %s channel failed: %s", kind, e)
            failed = True
    if failed:
        return edited
    with db() as conn:
        _table(conn)
        _set(conn, BACKFILL_MARK, int(time.time()))
    LOGGER.info("Official channel: %d old catch / hatch post(s) got their IVs / nature / ability", edited)
    return edited


MATCH_SECONDS = 120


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
    return notify("raid", **await raid_post(raid, now))


async def raid_lineup(raid):
    """Each floor's Pokemon, in order: [{"dex", "species"}] (species None when its data can't be read)."""
    from pokebot.api import get_pokemon_base
    out = []
    for floor in raid.get("floors") or []:
        dex, name = floor.get("dex"), None
        if dex:
            try:
                base = await get_pokemon_base(dex) or {}
                name = base.get("species") or base.get("name")
            except Exception as e:
                LOGGER.warning("raid post: floor %s: %s", dex, e)
        out.append({"dex": dex, "species": name})
    return out


async def raid_post(raid, now=None):
    from pokebot import raids as R
    return {"stars": raid["stars"], "floors": len(raid["floors"]), "ends": int(R.closes_at(now)),
            "lineup": await raid_lineup(raid)}


def raid_spawned(raid, now=None):
    """A developer's spawnraid: a fresh raid in this window."""
    if wanted("raid") is None:
        return None
    async def post():
        notify("raid", **await raid_post(raid, now))
    try:
        return asyncio.get_running_loop().create_task(post())
    except RuntimeError:
        return None


@tasks.loop(seconds=60)
async def raid_announcer():
    try:                                               # (an error must never stop the loop: tasks.loop ends on one)
        await check_raid()
    except Exception as e:
        LOGGER.warning("Raid post check failed: %s", e)


@raid_announcer.error
async def _raid_announcer_error(error):
    LOGGER.error("Raid announcer crashed", exc_info=error)


@raid_announcer.before_loop
async def _before_raid_announcer():
    from pokebot.bot import bot
    await bot.wait_until_ready()


# ---- the dev panel ----------------------------------------------------------------------------------------------
def channels_json():
    """Every text channel the bot can post in, server by server, in Discord's order:
    [{"id", "name", "channels": [{"id", "name", "category"}]}]."""
    from pokebot.bot import bot
    out = []
    for guild in getattr(bot, "guilds", None) or []:
        me = guild.me
        chans = []
        for channel in sorted(guild.text_channels, key=lambda c: (getattr(c.category, "position", -1), c.position)):
            perms = channel.permissions_for(me) if me is not None else None
            if perms is not None and not (perms.send_messages and perms.embed_links):
                continue
            chans.append({"id": str(channel.id), "name": channel.name,
                          "category": getattr(channel.category, "name", None) or ""})
        out.append({"id": str(guild.id), "name": guild.name, "channels": chans})
    return out


# Send Messages, Embed Links, View Channel, Read Message History; for verification (verify.py) also Manage Roles,
# Manage Channels, Manage Nicknames and Manage Messages; for the chat's channels (chat_bridge.py) Manage Webhooks and
# Add Reactions
INVITE_PERMS = 2048 | 16384 | 1024 | 65536 | 268435456 | 16 | 134217728 | 8192 | 536870912 | 64


def invite_url():
    """The link that adds the bot to a server (for one it isn't in yet), or None without an application id."""
    from pokebot.activity_api import client_id
    cid = client_id()
    return (f"https://discord.com/oauth2/authorize?client_id={cid}&scope=bot+applications.commands"
            f"&permissions={INVITE_PERMS}") if cid else None


def panel_json():
    from pokebot.guild_channels import panel_json as guild_panel
    return {"kinds": [{"key": k, "label": KIND_LABELS[k]} for k in KINDS], "guild_channels": guild_panel(),
            "routes": {k: str(v) for k, v in routes().items()}, "servers": channels_json(), "invite": invite_url()}


async def test_posts():
    """A test post in every picked channel. Returns {channel id: sent?}."""
    out = {}
    picked = routes()
    chat = {picked[k]: k[-2:] for k in CHAT if k in picked}
    for cid in sorted(set(picked.values())):
        if cid in chat:                                  # a chat room's channel: a line through its webhook instead
            from pokebot.chat_bridge import test_post
            out[str(cid)] = await test_post(chat[cid], cid)
            continue
        out[str(cid)] = bool(await asyncio.ensure_future(send("test", {}, cid)))   # (own task: its language stays there)
    return out
