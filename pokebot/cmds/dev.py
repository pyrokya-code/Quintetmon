"""Developer commands for testing and keeping an eye on the bot. Prefix only, hidden from the help and from /slash, and
only for config.DEV_IDS (like !give, !backup and !spawnboss). `!devhelp` lists them.

A @player mention anywhere in the command targets that trainer instead of yourself.
"""

from __future__ import annotations

import asyncio
import os
import re
import time

import discord

from pokebot.api import normalize_name
from pokebot.battle_store import LIVE_BATTLES, drop_key, saved_battles
from pokebot.bosses import BOSSES
from pokebot.bot import bot
from pokebot.builder import OWNED_COLS, build_pokemon, pokemon_from_row
from pokebot.checks import ACTIVE_BATTLES, TRADES, is_dev
from pokebot.cmds.boss import active_spawn, next_spawn_time
from pokebot.config import DB_NAME, LOGGER
from pokebot.database import db
from pokebot.engine.stats import exp_for_level
from pokebot.gamedata import NATURES, STAT_KEYS
from pokebot.i18n import LocalizedView
from pokebot.items import ITEMS, add_item, find_item_slug, item_name, remove_item
from pokebot.legendary import legend_window
from pokebot.ranked import RANKED_LEVEL, get_rating, tier_of
from pokebot.views.wild_battle import start_wild_battle

STARTED = time.time()
MENTION = re.compile(r"^<@!?\d+>$")
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DEV_HELP = """**Developer commands** (a @mention targets that player instead of you)
`!abuselog [n]` - the last gifts, sales far under the usual price and other odd transfers (security.py)
**Battles**
`!devmon <pokemon> [level] [item] [shiny] [nature] [ivs:31] [evs:252/0/0/0/4/252] [ability:<name>] [tera:<type>] [moves...]` - a Pokemon exactly as you want it
`!devitem <item> [amount]` - give items (a negative amount takes them away)
`!devcoins <amount>` - add (or remove) coins
`!devquintetos <amount>` - add (or remove) Quintetos
`!devmission <kind> [amount]` - count battle pass mission progress for a player (raid, boss, catch, wild_win, trainer_win, daily...)
`!devlevel <party slot> <level>` - set a party Pokemon's level
`!devbattle <pokemon> [level]` - a wild battle against that Pokemon
`!testgym <leader> [rematch]` - a gym battle without rewards (no badge, coins, items or rematch used)
`!testraid [stars]` - a test raid straight into floor 1 with your lead and bots (no rewards; nobody's raid spent)
`!spawnraid [stars]` - a new raid for this window right now, open 2 h 50 min, everyone can do it again
**Bosses, legendaries, ranked**
`!spawnboss [boss]` / `!spawnboss end` - make a boss appear now / remove the current one
`!resetboss` - give back the try against the current boss
`!spawnlegend` - a fresh legendary for this window
`!devrank <rating>` - set a ranked rating
`!rankreset` - wipe every ranked rating, match and season (asks first)
**The bot**
`!status` - uptime, servers, battles, queue, next boss, version
`!players [page | name]` - every trainer: who's playing now, last seen (kept through restarts), Pokemon, coins, Quintetos (20 a page; a name searches)
`!battles` / `!battles cancel <n>` - battles in progress / end a stuck one
`!reload` - get the latest code from GitHub (git pull, or a download on hosts without git) and restart (battles come back by themselves)
`!backup` - the database by DM now
`!appcheck` - where Discord lets the Activity and /play be used (servers, DMs) and for which installs
`!clearinvites [n|all]` - delete the last n Activity invitations in this channel (`all`, or nothing: every one), except open ones
`!announce here|<channel id>|off|test` / `!announce <kind> on|off` - the official server's channel for market listings, requests, rare catches, bosses, raids... (announce.py)"""


def split_target(ctx, args):
    """(target member/user, args without mentions): the first @mention, or the author."""
    mentions = getattr(getattr(ctx, "message", None), "mentions", None)
    target = mentions[0] if mentions else ctx.author
    return target, [a for a in args if not MENTION.match(a)]


def registered(user_id):
    with db() as conn:
        return conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone() is not None


DEV_NAMES = set()                       # every command made with dev_command (the Activity's console runs these)


def dev_command(name, **kw):
    """A prefix-only, hidden, developer-only command."""
    DEV_NAMES.add(name)

    def wrap(fn):
        return bot.command(name=name, hidden=True, **kw)(is_dev()(fn))
    return wrap


# ---------------------------------------------------------------------------------------------- battles
@dev_command("devhelp")
async def devhelp(ctx):
    await ctx.send(DEV_HELP)


@dev_command("abuselog")
async def abuselog(ctx, count: str = "20"):
    from pokebot.security import recent
    count = int(count) if str(count).isdigit() else 20          # (the Activity's panel passes text)
    rows = recent(max(1, min(50, count)))
    if not rows:
        await ctx.send("Nothing in the abuse log.")
        return
    lines = [f"<t:{r['at']}:R> **{r['kind']}** <@{r['user_id']}>" + (f" -> <@{r['other_id']}>" if r["other_id"] else "")
             + (f": {r['detail']}" if r["detail"] else "") for r in rows]
    await ctx.send("\n".join(lines)[:1900], allowed_mentions=discord.AllowedMentions.none())


@dev_command("devmon")
async def devmon(ctx, *args):
    """`!devmon necrozma-dusk 100 ultranecrozium-z photon-geyser sunsteel-strike`"""
    from pokebot.custom.tools import give_pokemon
    target, args = split_target(ctx, args)
    if not args:
        await ctx.send("Usage: `!devmon <pokemon> [level] [item] [shiny] [nature] [ivs:31] [evs:252/0/0/0/4/252] [ability:<name>] [tera:<type>] [moves...]`")
        return
    species, level, item, shiny, tera, moves = normalize_name(args[0]), 50, None, False, None, []
    nature = ability = ivs = evs = None
    natures = {n.lower(): n for n in NATURES}
    for raw in args[1:]:
        token = normalize_name(raw)
        value = raw.split(":", 1)[-1].split("=", 1)[-1] if (":" in raw or "=" in raw) else None
        if raw.isdigit():
            level = max(1, min(100, int(raw)))
        elif token == "shiny":
            shiny = True
        elif token.startswith("tera"):
            tera = value
        elif token.startswith(("ivs", "evs")) and value:
            stats = stat_spread(value, 31 if token.startswith("ivs") else 252)
            if stats is None:
                await ctx.send(f"Couldn't read `{raw}`: use one number for all six or six of them, "
                               "HP/Atk/Def/SpA/SpD/Spe (e.g. `ivs:31/0/31/31/31/31`).")
                return
            if token.startswith("ivs"):
                ivs = stats
            else:
                evs = stats
        elif token.startswith("ability") and value:
            ability = value.replace("-", " ").title()
        elif token in natures:
            nature = natures[token]
        elif token in ITEMS:
            item = token
        else:
            moves.append(token)
    if not registered(target.id):
        await ctx.send(f"**{target.display_name}** isn't registered yet.")
        return
    async with ctx.typing():
        try:
            poke, slot, box_slot = await give_pokemon(target.id, species, level, moves=moves or None, held_item=item,
                                                      shiny=shiny, tera_type=tera, nature=nature, ivs=ivs, evs=evs,
                                                      ability=ability)
        except ValueError as err:
            await ctx.send(f"Could not create it: {err}")
            return
    place = f"party slot {slot}" if slot else f"box slot {box_slot}"
    extra = f" holding **{item_name(item)}**" if item else ""
    spread = lambda d: "/".join(str(d.get(k, 0)) for k in STAT_KEYS)
    await ctx.send(f"Gave **{poke['name']}** Lv.{poke['level']}{' (shiny)' if shiny else ''}{extra} to "
                   f"{target.display_name} ({place}). Ability: **{poke['ability']}**. Nature: {poke.get('nature')}. "
                   f"IVs: {spread(poke.get('ivs') or {})}. EVs: {spread(poke.get('evs') or {})}. "
                   f"Tera: {poke.get('tera_type')}. Moves: {', '.join(m['name'] for m in poke['moves'])}.")


def stat_spread(text, cap):
    """"31" -> all six at 31; "31/0/31/31/31/31" (or with commas) -> HP/Atk/Def/SpA/SpD/Spe. None if unreadable."""
    parts = [p for p in re.split(r"[/,]", text) if p != ""]
    if not parts or not all(p.isdigit() for p in parts) or len(parts) not in (1, 6):
        return None
    values = [min(cap, int(p)) for p in parts] * (6 if len(parts) == 1 else 1)
    return dict(zip(STAT_KEYS, values))


@dev_command("devitem")
async def devitem(ctx, *args):
    target, args = split_target(ctx, args)
    amount = 1
    if args and re.fullmatch(r"-?\d+", args[-1]):
        amount, args = int(args[-1]), args[:-1]
    slug = find_item_slug(" ".join(args)) if args else None
    if not slug or not amount:
        await ctx.send("Usage: `!devitem <item> [amount]` (a negative amount takes items away).")
        return
    with db() as conn:
        if amount > 0:
            add_item(conn, target.id, slug, amount)
        elif not remove_item(conn, target.id, slug, -amount):
            await ctx.send(f"{target.display_name} doesn't have {-amount}x {item_name(slug)}.")
            return
        have = conn.execute("SELECT quantity FROM items WHERE user_id = ? AND item_slug = ?", (target.id, slug)).fetchone()
    await ctx.send(f"{'Gave' if amount > 0 else 'Took'} {abs(amount)}x **{item_name(slug)}** "
                   f"{'to' if amount > 0 else 'from'} {target.display_name} (now {have['quantity'] if have else 0}).")


@dev_command("devcoins")
async def devcoins(ctx, *args):
    target, args = split_target(ctx, args)
    if not args or not re.fullmatch(r"-?\d+", args[0]):
        await ctx.send("Usage: `!devcoins <amount>` (negative to remove).")
        return
    with db() as conn:
        cur = conn.execute("UPDATE trainers SET coins = MAX(0, coins + ?) WHERE user_id = ?", (int(args[0]), target.id))
        row = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (target.id,)).fetchone()
    if not cur.rowcount:
        await ctx.send(f"**{target.display_name}** isn't registered yet.")
        return
    await ctx.send(f"{target.display_name} now has **{row['coins']:,}** coins.")


@dev_command("devquintetos")
async def devquintetos(ctx, *args):
    target, args = split_target(ctx, args)
    if not args or not re.fullmatch(r"-?\d+", args[0]):
        await ctx.send("Usage: `!devquintetos <amount>` (negative to remove).")
        return
    with db() as conn:
        cur = conn.execute("UPDATE trainers SET quintetos = MAX(0, COALESCE(quintetos, 0) + ?) WHERE user_id = ?",
                           (int(args[0]), target.id))
        row = conn.execute("SELECT quintetos FROM trainers WHERE user_id = ?", (target.id,)).fetchone()
    if not cur.rowcount:
        await ctx.send(f"**{target.display_name}** isn't registered yet.")
        return
    await ctx.send(f"{target.display_name} now has **{row['quintetos']:,}** Quintetos.")


@dev_command("devmission")
async def devmission(ctx, *args):
    """Progress on a player's battle pass missions, as if it happened in the game (to make up for something that didn't
    count)."""
    from pokebot import battlepass
    target, args = split_target(ctx, args)
    kinds = sorted(set(battlepass.MISSION_TEXT) | set(battlepass.COUNTS_AS))
    if not args or args[0] not in kinds or (len(args) > 1 and not args[1].isdigit()):
        await ctx.send("Usage: `!devmission <kind> [amount]`. Kinds: " + ", ".join(kinds))
        return
    lines = battlepass.event(target.id, args[0], int(args[1]) if len(args) > 1 else 1)
    await ctx.send(f"{target.display_name}: **{args[0]}** counted." + ("\n" + "\n".join(lines) if lines else
                                                                         " (no open mission of that kind moved)"))


@dev_command("devlevel")
async def devlevel(ctx, *args):
    target, args = split_target(ctx, args)
    if len(args) < 2 or not args[0].isdigit() or not args[1].isdigit() or not 1 <= int(args[0]) <= 6:
        await ctx.send("Usage: `!devlevel <party slot 1-6> <level 1-100>`")
        return
    slot, level = int(args[0]), max(1, min(100, int(args[1])))
    with db() as conn:
        row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = ?", (target.id, slot)).fetchone()
    if not row:
        await ctx.send(f"{target.display_name}'s party slot {slot} is empty.")
        return
    poke = await pokemon_from_row(row)
    if not poke:
        await ctx.send("Couldn't load that Pokemon right now.")
        return
    with db() as conn:
        conn.execute("UPDATE pokedex SET level = ?, exp = ? WHERE user_id = ? AND id = ?",
                     (level, exp_for_level(poke["growth"], level), target.id, row["id"]))
    await ctx.send(f"{poke['name']} (slot {slot}) is now Lv.{level}. Its moves stay the same: use `!moves` to change them.")


@dev_command("devbattle")
async def devbattle(ctx, *args):
    _, args = split_target(ctx, args)
    if not args:
        await ctx.send("Usage: `!devbattle <pokemon> [level]`")
        return
    species = normalize_name(args[0])
    level = max(1, min(100, int(args[1]))) if len(args) > 1 and args[1].isdigit() else 50
    await start_wild_battle(ctx, {"name": "Dev Battle"}, None,
                            opp_factory=lambda: build_pokemon(species, level=level))


@dev_command("testgym")
async def testgym(ctx, *args):
    """`!testgym <leader> [rematch]`: that gym battle as a test - no badge, coins or items, no rematch used."""
    from pokebot.cmds.gyms import GymView
    from pokebot.gyms import GYMS, find_gym, gym_level, ready
    _, args = split_target(ctx, args)
    key = find_gym(args[0]) if args else None
    if key is None:
        await ctx.send("Usage: `!testgym <leader> [rematch]` (leaders: " + ", ".join(g["name"] for g in GYMS.values()) + ").")
        return
    rematch = any(normalize_name(a) in ("rematch", "r", "revancha") for a in args[1:])
    if not ready(key, rematch):
        await ctx.send(f"{GYMS[key]['name']}'s {'rematch ' if rematch else ''}team isn't ready yet.")
        return
    g = GYMS[key]
    embed = discord.Embed(title=f"Test: {'Rematch: ' if rematch else ''}Gym Leader {g['name']}",
                          description=f"{g['type']} type, level {gym_level(key, rematch)} team. A test battle: no badge, "
                                      "coins or items, and no rematch is used.")
    await ctx.send(embed=embed, view=GymView(ctx.author.id, key, rematch, None, test=True))


@dev_command("testraid")
async def testraid(ctx, *args):
    """`!testraid [stars]`: a test raid of your own, straight into floor 1 with your lead Pokemon (party slot 1) and bots
    in the other seats (a fresh roll, any time; no rewards, your raid not spent)."""
    from pokebot import raids as R
    _, args = split_target(ctx, args)
    stars = int(args[0]) if args and args[0].isdigit() and int(args[0]) in R.HP_MULT else 0
    with db() as conn:
        lead = conn.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot = 1", (ctx.author.id,)).fetchone()
    if not lead:
        await ctx.send("You need a Pokemon in party slot 1 (your lead) for a test raid.")
        return
    try:
        old = R.group_of(ctx.author.id)
        if old is not None and old.test:             # another test raid: it starts over
            R.leave(ctx.author.id)
        g = await R.create(ctx.author.id, ctx.author.display_name, test_stars=stars)
        R.pick(ctx.author.id, lead["id"])
        R.start(ctx.author.id)
        async with g.lock:
            await g.open_floor()
    except R.RaidError as e:
        await ctx.send(str(e))
        return
    await ctx.send(f"Test raid ({g.raid['stars']} stars, {len(g.raid['floors'])} floors) started with your lead and "
                   f"{g.bots} bot(s): open the Raid tab, floor 1 is on. No items or Pokemon are given, and nobody's raid "
                   "for this window is spent.")


@dev_command("spawnraid")
async def spawnraid(ctx, *args):
    """`!spawnraid [stars]`: a new raid for this window right now (open for 2 h 50 min; everyone can do it again)."""
    from pokebot import raids as R
    _, args = split_target(ctx, args)
    stars = int(args[0]) if args and args[0].isdigit() and int(args[0]) in R.HP_MULT else None
    try:
        raid = await R.spawn_raid(stars)
    except R.RaidError as e:
        await ctx.send(str(e))
        return
    await ctx.send(f"A new {raid['stars']}-star raid is up ({len(raid['floors'])} floors), open until "
                   f"<t:{int(R.OPEN_UNTIL[0])}:t>. Everyone can do it, even if they already did this window's.")


# ---------------------------------------------------------------------------------------------- bosses, legendaries, ranked
@dev_command("resetboss")
async def resetboss(ctx, *args):
    target, _ = split_target(ctx, args)
    spawn = active_spawn()
    if spawn is None:
        await ctx.send("There is no boss up right now (`!spawnboss` makes one appear).")
        return
    with db() as conn:
        cur = conn.execute("DELETE FROM boss_attempts WHERE spawn_id = ? AND user_id = ?", (spawn["id"], target.id))
    await ctx.send(f"{target.display_name} can fight {BOSSES[spawn['boss_key']]['name']} again." if cur.rowcount
                   else f"{target.display_name} hadn't used their try yet.")


@dev_command("spawnlegend")
async def spawnlegend(ctx, *args):
    target, _ = split_target(ctx, args)
    window = legend_window()
    with db() as conn:
        conn.execute("DELETE FROM legend_spawns WHERE window = ? AND user_id = ?", (window, target.id))
    await ctx.send(f"{target.display_name} gets a fresh legendary for this window (Activity: Battle > Legendary).")


@dev_command("devrank")
async def devrank(ctx, *args):
    target, args = split_target(ctx, args)
    if not args or not args[0].isdigit():
        await ctx.send("Usage: `!devrank <rating>`")
        return
    rating = int(args[0])
    get_rating(target.id)                                 # creates the row if needed
    with db() as conn:
        conn.execute("UPDATE ranked SET rating = ?, peak = MAX(peak, ?) WHERE user_id = ?", (rating, rating, target.id))
    await ctx.send(f"{target.display_name}'s rating is now **{rating}** ({tier_of(rating)}). Ranked battles are Lv.{RANKED_LEVEL}.")


class ConfirmView(LocalizedView):
    def __init__(self, owner_id, action):
        super().__init__(timeout=60)
        self.owner_id, self.action = owner_id, action
        btn = discord.ui.Button(label="Yes, wipe it", style=discord.ButtonStyle.danger)
        btn.callback = self.confirm
        self.add_item(btn)

    async def confirm(self, interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("This isn't yours.")
            return
        self.stop()
        text = self.action()
        await interaction.response.edit_message(content=text, view=None)


def wipe_ranked():
    with db() as conn:
        counts = [conn.execute(f"DELETE FROM {t}").rowcount for t in ("ranked", "ranked_matches", "ranked_history")]
    return f"Ranked wiped: {counts[0]} ratings, {counts[1]} matches and {counts[2]} season records deleted."


@dev_command("rankreset")
async def rankreset(ctx):
    await ctx.send("This deletes **every** ranked rating, match and past season. Sure?",
                   view=ConfirmView(ctx.author.id, wipe_ranked))


# ---------------------------------------------------------------------------------------------- the bot itself
async def git(*args):
    proc = await asyncio.create_subprocess_exec("git", *args, cwd=REPO_DIR, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.STDOUT)
    out, _ = await proc.communicate()
    return proc.returncode, out.decode(errors="replace").strip()


def ago(seconds):
    seconds = int(seconds)
    d, rest = divmod(seconds, 86400)
    h, rest = divmod(rest, 3600)
    m = rest // 60
    return (f"{d}d " if d else "") + (f"{h}h " if d or h else "") + f"{m}m"


@dev_command("status")
async def status(ctx):
    from pokebot.cmds.ranked import QUEUE
    from pokebot import updater
    if updater.uses_git():
        code, version = await git("log", "-1", "--format=%h %s (%cr)")
    else:
        version = (updater.installed_version() or "")[:7]
        code = 0 if version else 1
    spawn = active_spawn()
    boss = (f"{BOSSES[spawn['boss_key']]['name']} is up until <t:{spawn['ends_at']}:t>" if spawn
            else f"next one <t:{next_spawn_time()}:R>")
    size = os.path.getsize(DB_NAME) / 1_048_576 if os.path.exists(DB_NAME) else 0
    latency = getattr(bot, "latency", None)
    ping = f"{round(latency * 1000)} ms" if isinstance(latency, float) and latency == latency else "-"      # NaN before ready
    lines = [
        f"**Uptime:** {ago(time.time() - STARTED)}  |  **Latency:** {ping}",
        f"**Servers:** {len(getattr(bot, 'guilds', []))}  |  **Shards:** {getattr(bot, 'shard_count', None) or 1}",
        f"**Battles:** {len(saved_battles())} saved, {len(ACTIVE_BATTLES)} trainers in a battle, {len(TRADES)} in a trade",
        f"**Ranked queue:** {len(QUEUE)}",
        f"**World boss:** {boss}",
        f"**Database:** {size:.1f} MB",
        f"**Version:** {version if code == 0 else 'unknown'}",
    ]
    await ctx.send("\n".join(lines))


PLAYERS_PAGE = 20


def player_rows(search=None):
    """Every trainer, playing now first, then by when they were last seen (kept through restarts) and newest first."""
    from pokebot.activity_api import last_seen
    from pokebot.activity_versus import LOBBY, LOBBY_TTL
    now = time.time()
    with db() as conn:
        rows = conn.execute(
            "SELECT t.user_id, t.name, t.coins, t.quintetos, t.last_seen, t.registration_date, "
            "(SELECT COUNT(*) FROM pokedex p WHERE p.user_id = t.user_id) AS mons FROM trainers t WHERE t.user_id > 0"
            + (" AND LOWER(t.name) LIKE ?" if search else ""), ((f"%{search.lower()}%",) if search else ())).fetchall()
    from pokebot.playtime import all_played
    played = all_played()
    out = []
    for r in rows:
        here = LOBBY.get(r["user_id"])
        out.append({"id": r["user_id"], "name": r["name"], "coins": r["coins"] or 0, "mons": r["mons"],
                    "since": str(r["registration_date"] or "")[:10], "online": bool(here and now - here["seen"] <= LOBBY_TTL),
                    "seen": last_seen(r["user_id"], r["last_seen"]), "quintetos": r["quintetos"] or 0,
                    "played": played.get(r["user_id"], 0)})
    out.sort(key=lambda p: (not p["online"], -(p["seen"] or 0), p["since"] == "", [-ord(c) for c in p["since"]]))
    return out


@dev_command("players")
async def players(ctx, *args):
    from pokebot.playtime import hours_text
    arg = " ".join(args).strip()
    page = int(arg) if arg.isdigit() else 1
    rows = player_rows(None if arg.isdigit() or not arg else arg[:40])
    if not rows:
        await ctx.send(f"No trainer matches `{arg}`." if arg and not arg.isdigit() else "No trainers yet.")
        return
    pages = (len(rows) + PLAYERS_PAGE - 1) // PLAYERS_PAGE
    page = max(1, min(page, pages))
    online = sum(p["online"] for p in rows)
    lines = [f"**{len(rows)} trainer{'s' if len(rows) != 1 else ''}**" + (f" matching `{arg}`" if arg and not arg.isdigit() else "")
             + f" - {online} playing now - page {page}/{pages}"]
    for i, p in enumerate(rows[(page - 1) * PLAYERS_PAGE: page * PLAYERS_PAGE], start=(page - 1) * PLAYERS_PAGE + 1):
        when = "🟢 now" if p["online"] else (f"seen {ago(time.time() - p['seen'])} ago" if p["seen"] else f"since {p['since'] or '?'}")
        lines.append(f"`{i}.` **{plain(p['name'])}** `{p['id']}` - {when} - ⏱️ {hours_text(p['played'])} - "
                     f"{p['mons']} Pokemon, {p['coins']:,} coins, {p['quintetos']:,} Quintetos")
    if pages > 1:
        lines.append("`!players <page>` for more, `!players <name>` to search.")
    await ctx.send("\n".join(lines)[:1990], **no_pings())


def plain(name):
    """A player's name with Discord's markdown characters escaped."""
    return re.sub(r"([*_`~|>\\])", r"\\\1", str(name))


def no_pings():
    quiet = getattr(discord, "AllowedMentions", None)
    return {"allowed_mentions": quiet.none()} if quiet else {}


def who(user_id):
    """A trainer's name for dev listings (no @mention, so nobody gets pinged)."""
    user = bot.get_user(user_id) if hasattr(bot, "get_user") else None
    return f"{user.display_name} ({user_id})" if user else str(user_id)


def battle_rows():
    return list(saved_battles())


@dev_command("battles")
async def battles(ctx, action: str = None, number: str = None):
    rows = battle_rows()
    if action in ("cancel", "end", "stop"):
        if not number or not number.isdigit() or not 1 <= int(number) <= len(rows):
            await ctx.send("Usage: `!battles cancel <number from !battles>`")
            return
        row = rows[int(number) - 1]
        users = cancel_battle(row["battle_key"], row["user_ids"])
        await ctx.send(f"Battle {number} ({row['kind']}) ended. Freed: {', '.join(who(u) for u in users) or 'nobody'}.")
        return
    if not rows:
        await ctx.send("No battles in progress.")
        return
    import json
    out = []
    for i, row in enumerate(rows, start=1):
        users = " vs ".join(who(u) for u in json.loads(row["user_ids"] or "[]"))
        live = "live" if row["battle_key"] in LIVE_BATTLES else "saved only"
        out.append(f"`{i}.` **{row['kind']}** {users} - last turn {ago(time.time() - row['updated_at'])} ago ({live})")
    await ctx.send("\n".join(out[:25]) + "\n`!battles cancel <n>` ends one.")


def cancel_battle(key, user_ids_json):
    """Ends a battle for good: the live view stops, the save is deleted and its trainers are free again."""
    import json
    view = LIVE_BATTLES.pop(key, None)
    if view is not None:
        view.over = True
        for stop in (getattr(view, "cancel_timer", None), view.stop):
            try:
                if stop:
                    stop()
            except Exception as e:
                LOGGER.warning("Stopping a battle view: %s", e)
        for panel in getattr(view, "__dict__", {}).get("panels", {}).values():
            panel.stop()
    drop_key(key)
    users = json.loads(user_ids_json or "[]")
    ACTIVE_BATTLES.difference_update(users)
    return users


@dev_command("clearinvites")
async def clearinvites(ctx, amount: str = "all"):
    """`!clearinvites 10`: the last 10 "Game invitation" messages of this channel, newest first; `!clearinvites` /
    `!clearinvites all`: every one in the channel's whole history."""
    amount = int(amount) if amount.isdigit() else 0
    from pokebot.gateway import LAST_INVITE, is_invite, still_open
    me = bot.user.id
    found, newest = [], True
    async for m in ctx.channel.history(limit=None):         # (newest first)
        if not is_invite(m, me):
            continue
        if still_open(m, newest):                            # people still inside that Activity: it stays
            newest = False
            continue
        newest = False
        found.append(m)
        if amount > 0 and len(found) >= amount:
            break
    gone = 0
    for m in found:
        try:
            await m.delete()
            gone += 1
        except discord.HTTPException:
            pass
    LAST_INVITE.pop(ctx.channel.id, None)
    try:
        await ctx.message.delete()                        # (the command itself too, where the bot can)
    except (discord.HTTPException, AttributeError):
        pass
    await ctx.send(f"Deleted {gone} Activity invitation(s).", delete_after=8)


@dev_command("appcheck")
async def appcheck(ctx):
    """What Discord has registered for this app: every global command with where it can be used (contexts) and how
    the app must be installed for it (integration_types). The Activity's launcher is the Entry Point command (type 4)."""
    from pokebot.bot import bot as bot_
    try:
        commands_ = await bot_.http.get_global_commands(bot_.application_id)
    except discord.HTTPException as e:
        await ctx.send(f"Discord refused to list the commands: {e}")
        return
    names = {0: "server", 1: "bot DM", 2: "DMs / group DMs"}
    installs = {0: "server install", 1: "user install"}
    lines = []
    for c in commands_:
        kind = "ACTIVITY LAUNCHER" if c.get("type") == 4 else f"/{c.get('name')}"
        where = ", ".join(names.get(x, str(x)) for x in (c.get("contexts") or [])) or "not set (servers only)"
        how = ", ".join(installs.get(x, str(x)) for x in (c.get("integration_types") or [])) or "not set (server install)"
        lines.append(f"**{kind}** ({c.get('name')}): usable in {where}; needs {how}")
    await ctx.send("\n".join(lines) or "No global commands registered.")


@dev_command("announce")
async def announce_cmd(ctx, *args):
    """The official Discord's news channel (announce.py): `!announce here` in that channel, then it posts by itself."""
    from pokebot.announce import command
    await ctx.send(await command(ctx, *args), allowed_mentions=discord.AllowedMentions.none())


@dev_command("reload")
async def reload(ctx, mode: str = None):
    """Gets the latest code (git pull, or a download from GitHub when the host has plain files) and restarts."""
    from pokebot import updater
    await ctx.send("Looking for updates...")
    try:
        before, after, changed = await asyncio.wait_for(updater.update(force=mode == "force"), 240)
    except asyncio.TimeoutError:
        await ctx.send("The update took more than 4 minutes and was stopped; nothing restarted. The console log says "
                       "which step got stuck (lines starting with `Update:`).")
        return
    except updater.UpdateError as e:
        await ctx.send(str(e))
        return
    except Exception as e:
        LOGGER.error("!reload failed", exc_info=e)
        await ctx.send(f"Update failed, nothing restarted: `{type(e).__name__}: {str(e)[:300]}`")
        return
    if before == after and mode != "force":
        await ctx.send(f"Already up to date ({after}) - nothing to reload (`!reload force` restarts anyway).")
        return
    if "requirements.txt" in changed:
        await updater.install_requirements()
    await ctx.send(f"Updated {before} -> {after}. Restarting now; battles in progress come back in a moment. "
                   f"I'll say here when I'm ready again.")
    LOGGER.info("Restarting after !reload (%s -> %s)", before, after)
    remember_reload(ctx, after)
    from pokebot.activity_api import RESTART_NOTICE_WAIT, announce_restart
    announce_restart()                          # every open Activity: "updating", then it reloads itself
    await asyncio.sleep(RESTART_NOTICE_WAIT)
    updater.restart()


RELOAD_KEY = "reload:notify"
RELOAD_NOTICE_MAX_AGE = 30 * 60              # a notice older than this (the restart failed and someone restarted later) is dropped


def remember_reload(ctx, version):
    """Where to say "ready again" after the restart: the channel !reload was used in, or the developer's DMs (the
    Activity's dev panel has no channel)."""
    from pokebot.database import disk_set
    channel = getattr(ctx, "channel", None)
    disk_set(RELOAD_KEY, {"channel_id": getattr(channel, "id", None) or None, "user_id": ctx.author.id,
                          "version": version, "at": time.time()})


async def announce_back(bot_):
    """Called once the bot is connected and ready after a start: if it was a !reload, says so where it was asked."""
    from pokebot.database import db, disk_get
    from pokebot.i18n import use_user
    from pokebot.updater import installed_version
    hit, notice = disk_get(RELOAD_KEY)
    if not hit or not notice:
        return False
    with db() as conn:
        conn.execute("DELETE FROM api_cache WHERE key = ?", (RELOAD_KEY,))
    took = time.time() - float(notice.get("at") or 0)
    if took > RELOAD_NOTICE_MAX_AGE:
        return False
    version = (installed_version() or notice.get("version") or "?")[:7]
    text = f"Back online and ready (version {version}, the restart took {int(took)}s)."
    use_user(notice.get("user_id"))
    target = None
    if notice.get("channel_id"):
        target = bot_.get_channel(notice["channel_id"])
        if target is None:
            try:
                target = await bot_.fetch_channel(notice["channel_id"])
            except discord.HTTPException:
                target = None
    try:
        if target is None:
            target = bot_.get_user(notice["user_id"]) or await bot_.fetch_user(notice["user_id"])
        await target.send(text)
        return True
    except (discord.HTTPException, AttributeError) as e:
        LOGGER.warning("Couldn't say the reload is done: %s", e)
        return False
