"""The official Discord's live boards: one message per board, kept up to date in the channel the dev panel picked for it
(announce.py routes "guilds", "leaders", "calendar").

    guilds    the guild directory: every guild (biggest level first), its tag, level, members, open or by request
    leaders   the leaderboards: the current season's top 10 of each board (Elo, Pokedex, coins, pass XP; Home's)
    calendar  what's on and what's next (raid, legendary, world boss, battle pass season, guild week, gym region),
              with Discord's own countdowns (<t:..:R> ticks by itself in the reader's client)

board_loop runs refresh() every TICK seconds: a board is edited as soon as its text changed, at most once every
EDIT_EVERY[board] seconds (the leaderboards: live, about every 15 s; Discord allows far more edits than that). Its message id is kept (announce_settings "msg:<board>" = "<channel>:<message>"); a deleted
message, or a board moved to another channel, gets a new one. Never raises.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import time

import discord
from discord.ext import tasks

from pokebot.config import LOGGER
from pokebot.database import db

TICK = 15                        # how often the boards are looked at
EDIT_EVERY = {"leaders": 15, "guilds": 60, "calendar": 60}    # a changed board is edited at most this often (the
                                                             # calendar's countdowns tick by themselves in Discord)
SHOWN_GUILDS = 25
_last = {}                       # board -> (hash of what was posted, when)

TEXT = {
    "en": {
        "guilds": "🏰 Guild directory", "guilds_desc": "Join one in the app: **Guild** section. {n} guilds.",
        "guilds_none": "No guilds yet: found the first one in the app (**Guild** section).",
        "guild_line": "Level {level} · {members}/{cap} members · {how}", "open": "🟢 open", "request": "✉️ by request",
        "leaders": "🏆 Leaderboards", "leaders_desc": "This season, live.",
        "boards": {"ranked": "⚔️ Ranked (Elo)", "dex": "📖 Pokédex", "coins": "💰 Coins", "pass": "🎟️ Battle pass XP"},
        "empty": "Nobody yet.",
        "calendar": "📅 Event calendar", "calendar_desc": "Times show in your own time zone.",
        "raid": "🛡️ Raid", "raid_open": "Open now: closes {end}.", "raid_next": "Next one opens {start}.",
        "legend": "⭐ Legendary", "legend_now": "Your own legendary is out: it leaves {end}. Next one {next}.",
        "boss": "👹 World boss", "boss_now": "**{name}** (level {level}) is here: it leaves {end}.", "boss_next": "Next one {start}.",
        "season": "🎟️ Battle pass", "season_now": "Season **{name}** ends {end}.", "season_next": "Season **{name}** starts {start}.",
        "season_none": "No season right now.",
        "gweek": "🏰 Guild week", "gweek_now": "This week's missions and boss end {end}.", "gweek_first": "The first guild week starts {start}.",
        "gyms": "🏟️ Gyms", "gyms_now": "Region open: **{region}**.",
        "updated": "Updated",
    },
    "es": {
        "guilds": "🏰 Directorio de gremios", "guilds_desc": "Unite desde la app: sección **Gremio**. {n} gremios.",
        "guilds_none": "Todavía no hay gremios: fundá el primero en la app (sección **Gremio**).",
        "guild_line": "Nivel {level} · {members}/{cap} miembros · {how}", "open": "🟢 abierto", "request": "✉️ con solicitud",
        "leaders": "🏆 Rankings", "leaders_desc": "Esta temporada, en vivo.",
        "boards": {"ranked": "⚔️ Clasificatoria (Elo)", "dex": "📖 Pokédex", "coins": "💰 Monedas", "pass": "🎟️ XP del pase"},
        "empty": "Nadie todavía.",
        "calendar": "📅 Calendario de eventos", "calendar_desc": "Las horas se muestran en tu zona horaria.",
        "raid": "🛡️ Incursión", "raid_open": "Abierta ahora: cierra {end}.", "raid_next": "La próxima abre {start}.",
        "legend": "⭐ Legendario", "legend_now": "Tu legendario está suelto: se va {end}. El próximo {next}.",
        "boss": "👹 Jefe mundial", "boss_now": "**{name}** (nivel {level}) está aquí: se va {end}.", "boss_next": "El próximo {start}.",
        "season": "🎟️ Pase de batalla", "season_now": "La temporada **{name}** termina {end}.",
        "season_next": "La temporada **{name}** empieza {start}.", "season_none": "No hay temporada ahora.",
        "gweek": "🏰 Semana de gremios", "gweek_now": "Las misiones y el jefe de esta semana terminan {end}.",
        "gweek_first": "La primera semana de gremios empieza {start}.",
        "gyms": "🏟️ Gimnasios", "gyms_now": "Región abierta: **{region}**.",
        "updated": "Actualizado",
    },
}
SEASON_ES = {"Holidays": "Fiestas"}
REGION_ES = {}


def _rel(ts):
    return f"<t:{int(ts)}:R> (<t:{int(ts)}:f>)"


def _t(lang):
    return TEXT[lang if lang in TEXT else "en"]


# ---- what each board shows ------------------------------------------------------------------------------------------
def guilds_embeds(lang, now=None):
    from pokebot import guilds as G
    from pokebot.activity_api import site_url
    t = _t(lang)
    with db() as conn:
        G.tables(conn)
        rows = conn.execute("SELECT * FROM guilds ORDER BY xp DESC, id").fetchall()
        cards = [G._guild_card(conn, g) for g in rows]
    if not cards:
        return [discord.Embed(title=t["guilds"], description=t["guilds_none"], color=0x5865F2)]
    head = discord.Embed(title=t["guilds"], description=t["guilds_desc"].format(n=len(cards)), color=0x5865F2)
    for c in cards[:SHOWN_GUILDS]:
        head.add_field(name=f"[{discord.utils.escape_markdown(c['tag'])}] {discord.utils.escape_markdown(c['name'])}",
                       value=t["guild_line"].format(level=c["level"], members=c["members"], cap=c["cap"],
                                                    how=t["open"] if c["open"] else t["request"]), inline=False)
    top = next((c for c in cards if c.get("logo")), None)
    if top:                                                         # the biggest guild with an emblem
        head.set_thumbnail(url=f"{site_url()}api/guild/logo/{top['id']}?v={top['logo']}")
    return [head]


def leaders_embeds(lang, now=None):
    from pokebot.point_zero import current_hall
    t = _t(lang)
    hall = current_hall()
    embed = discord.Embed(title=t["leaders"], description=t["leaders_desc"], color=0xF1C40F)
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    for board, label in t["boards"].items():
        rows = hall.get(board) or []
        lines = []
        for r in rows[:10]:
            mark = medals.get(r["place"]) or "`%d.`" % r["place"]
            lines.append(f"{mark} {discord.utils.escape_markdown(r['name'])} · **{r['value']:,}**")
        embed.add_field(name=label, value="\n".join(lines) or t["empty"], inline=True)
    return [embed]


def calendar_embeds(lang, now=None):
    from pokebot import raids as R, schedule
    from pokebot.battlepass import SEASONS
    from pokebot.guilds import WEEKLY_START, week_of
    from pokebot.legendary import legend_window, legend_window_end
    now = time.time() if now is None else now
    t = _t(lang)
    embed = discord.Embed(title=t["calendar"], description=t["calendar_desc"], color=0xEB459E)
    # raid
    if R.is_open(now):
        raid = t["raid_open"].format(end=_rel(R.closes_at(now))) + " " + t["raid_next"].format(start=_rel(R.opens_at(now)))
    else:
        raid = t["raid_next"].format(start=_rel(R.opens_at(now)))
    embed.add_field(name=t["raid"], value=raid, inline=False)
    # legendary window
    w = legend_window(now)
    embed.add_field(name=t["legend"], value=t["legend_now"].format(end=_rel(legend_window_end(w)),
                                                                   next=_rel(schedule.start("legend", w + 1))), inline=False)
    # world boss
    try:
        from pokebot.bosses import BOSSES
        from pokebot.cmds.boss import active_spawn, next_spawn_time
        spawn = active_spawn(now)
        if spawn is not None and spawn["boss_key"] in BOSSES:
            boss = BOSSES[spawn["boss_key"]]
            value = (t["boss_now"].format(name=boss["name"], level=boss["level"], end=_rel(spawn["ends_at"])) + " "
                     + t["boss_next"].format(start=_rel(spawn["ends_at"])))
        else:
            value = t["boss_next"].format(start=_rel(next_spawn_time(now)))
        embed.add_field(name=t["boss"], value=value, inline=False)
    except Exception as e:
        LOGGER.warning("calendar boss: %s", e)
    # battle pass season
    name = (lambda s: SEASON_ES.get(s["name"], s["name"]) if lang == "es" else s["name"])
    current = next((s for s in SEASONS if s["start"] <= now < s["end"]), None)
    upcoming = sorted((s for s in SEASONS if s["start"] > now), key=lambda s: s["start"])
    lines = []
    if current:
        lines.append(t["season_now"].format(name=name(current), end=_rel(current["end"])))
    if upcoming:
        lines.append(t["season_next"].format(name=name(upcoming[0]), start=_rel(upcoming[0]["start"])))
    embed.add_field(name=t["season"], value=" ".join(lines) or t["season_none"], inline=False)
    # guild week
    n, ends = week_of(now)
    embed.add_field(name=t["gweek"], value=(t["gweek_first"].format(start=_rel(WEEKLY_START)) if n < 0
                                            else t["gweek_now"].format(end=_rel(ends))), inline=False)
    # gyms
    try:
        from pokebot.gyms import current_region
        region = current_region(now).title()
        embed.add_field(name=t["gyms"], value=t["gyms_now"].format(region=REGION_ES.get(region, region) if lang == "es" else region),
                        inline=False)
    except Exception as e:
        LOGGER.warning("calendar gyms: %s", e)
    return [embed]


BUILDERS = {"guilds": guilds_embeds, "leaders": leaders_embeds, "calendar": calendar_embeds}


def _signature(embeds):
    """What a board says (no timestamps of its own), to edit only when it changed."""
    parts = [[e.title, e.description, [(f.name, f.value) for f in e.fields]] for e in embeds]
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False, default=str).encode()).hexdigest()


# ---- keeping the message ------------------------------------------------------------------------------------------
def _stored(board):
    from pokebot.announce import _get, _table
    with db() as conn:
        _table(conn)
        value = _get(conn, f"msg:{board}") or ""
    channel, _, message = value.partition(":")
    return (int(channel), int(message)) if channel.isdigit() and message.isdigit() else (None, None)


def _store(board, channel_id, message_id):
    from pokebot.announce import _set, _table
    with db() as conn:
        _table(conn)
        _set(conn, f"msg:{board}", f"{channel_id}:{message_id}" if message_id else None)


async def update(board, channel_id, force=False, now=None):
    """Posts or edits one board. Returns "posted", "edited", "same" or None (failed)."""
    from pokebot.announce import _channel, channel_lang
    from pokebot.i18n import _current
    channel = await _channel(channel_id)
    lang = channel_lang(channel)
    _current.set(lang)                                   # (own task: the send hook translates for the server's language)
    embeds = BUILDERS[board](lang, now)
    _t_ = _t(lang)
    for e in embeds[-1:]:
        e.set_footer(text=f"Quintetmon · {_t_['updated']}")
        e.timestamp = datetime.datetime.now(datetime.timezone.utc)
    sig = _signature(embeds)
    old_sig, at = _last.get(board, (None, 0))
    now_t = time.time()
    stored_channel, message_id = _stored(board)
    if message_id and stored_channel == channel_id:
        if not force and (sig == old_sig or now_t - at < EDIT_EVERY.get(board, 60)):
            return "same"
        try:
            await channel.get_partial_message(message_id).edit(embeds=embeds)
            _last[board] = (sig, now_t)
            return "edited"
        except discord.NotFound:
            pass                                         # deleted by hand: post it again
    message = await channel.send(embeds=embeds, allowed_mentions=discord.AllowedMentions.none())
    _store(board, channel_id, message.id)
    _last[board] = (sig, now_t)
    return "posted"


async def refresh(force=False, now=None):
    """Every live board with a channel. Returns {board: result}. Never raises."""
    from pokebot.announce import LIVE, routes
    out = {}
    try:
        picked = routes()
    except Exception as e:
        LOGGER.warning("boards: %s", e)
        return out
    for board in LIVE:
        if board not in picked:
            continue
        try:
            out[board] = await update(board, picked[board], force=force, now=now)
        except Exception as e:
            LOGGER.warning("Board %s failed: %s", board, e)
            out[board] = None
    return out


@tasks.loop(seconds=TICK)
async def board_loop():
    from pokebot.announce import _backfill_tried, backfill_once
    if not _backfill_tried[0]:                         # once a run: old catch posts get their IVs / nature / ability
        _backfill_tried[0] = True
        try:
            await backfill_once()
        except Exception as e:
            LOGGER.warning("Catch posts backfill failed: %s", e)
    try:                                               # (an error must never stop the loop: tasks.loop ends on one)
        await refresh()
    except Exception as e:
        LOGGER.warning("Boards refresh failed: %s", e)
    try:
        from pokebot.guild_channels import sync
        await sync()                                   # each guild's private channel (guild_channels.py)
    except Exception as e:
        LOGGER.warning("Guild channels sync failed: %s", e)
    try:
        from pokebot.updates import post_new
        await post_new()                               # new / changed changelog entries (changelog.py)
    except Exception as e:
        LOGGER.warning("Updates post failed: %s", e)
    try:
        from pokebot.verify import sync_links
        await sync_links()                             # a Verified role taken away / a member gone: unlinked
    except Exception as e:
        LOGGER.warning("Verification sync failed: %s", e)


@board_loop.before_loop
async def _before_board_loop():
    from pokebot.bot import bot
    await bot.wait_until_ready()
