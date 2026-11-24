"""Missions and the weekly lottery.

Each trainer gets their own missions:
  weekly   catch one specific legendary (a different one for each trainer) - it shows up while exploring a trail of
           one of its types (LEGEND_CHANCE per encounter) until it is caught - plus, for each wild rarity, N Pokemon
           of one specific evolution line of that rarity (WEEKLY_LINES). All of it done: a ticket for that week's
           lottery (one ticket a week) and WEEKLY_ITEMS item rolls, each epic or legendary (loot.py, "weekly").
  daily    N Pokemon of one specific common line and of one uncommon line (DAILY_LINES). Each goal pays DAILY_COINS
           and DAILY_BALLS Poke Balls; finishing both gives a bonus item roll (loot.py, source "daily").
A line mission names a species: any stage of its evolution line counts. Players never see rarities (they are the
bot's hidden wild rarity, wild.rarity_of, of the line's first stage): they only pick the line and how many to catch.

The lottery: the market's tax goes to the pool (market.py); every Saturday at 20:00 Argentina time (UTC-3, no DST) one
ticket of the week is drawn and its trainer takes the whole pool (a DM tells them). With no tickets the pool carries
over. Days start at 00:00 Argentina time; weeks run from one draw to the next.
"""

from __future__ import annotations

import json
import random
import time

from pokebot.config import LOGGER
from pokebot.database import db

ARG = -3 * 3600                          # Argentina: UTC-3 all year
DRAW_WEEKDAY, DRAW_HOUR = 5, 20          # Saturday (Monday = 0), 20:00 Argentina time
LEGEND_CHANCE = 0.03                     # the weekly legendary, per encounter on a trail of one of its types
WEEKLY_LINES = {"common": 15, "uncommon": 8, "rare": 4, "very_rare": 2}      # plus the legendary
DAILY_LINES = {"common": 5, "uncommon": 2}
MAX_DEX = 1025
DAILY_COINS, DAILY_BALLS = 1500, 3
WEEKLY_ITEMS = 3                         # the weekly mission also gives 3 items, each epic or legendary (50 / 50)
PICK_TRIES = 80
PREPARE_TIMEOUT = 120


# ---- time ----------------------------------------------------------------------------------------------------------
def day_key(now=None):
    """'2026-11-24': the day in Argentina."""
    return time.strftime("%Y-%m-%d", time.gmtime(int(now if now is not None else time.time()) + ARG))


def next_draw(now=None):
    """The unix time of the next Saturday 20:00 in Argentina (strictly after `now`)."""
    now = int(now if now is not None else time.time())
    local = now + ARG
    days = (DRAW_WEEKDAY - time.gmtime(local).tm_wday) % 7
    midnight = local - local % 86400
    draw_local = midnight + days * 86400 + DRAW_HOUR * 3600
    if draw_local <= local:
        draw_local += 7 * 86400
    return draw_local - ARG


def next_day(now=None):
    """When today's dailies end: the next 00:00 in Argentina."""
    local = int(now if now is not None else time.time()) + ARG
    return local - local % 86400 + 86400 - ARG


def week_key(now=None):
    """A week is named by the draw that ends it (its unix time)."""
    return next_draw(now)


# ---- the trainer's missions ---------------------------------------------------------------------------------------
def _rows(user_id, period):
    with db() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM missions WHERE user_id = ? AND period = ? ORDER BY slot", (user_id, period))]


async def ensure(user_id, now=None):
    """Makes sure the trainer has today's dailies and this week's missions. Returns (daily rows, weekly rows):
    the weekly legendary is slot 0, then one row per rarity."""
    now = int(now if now is not None else time.time())
    day, week = f"d:{day_key(now)}", f"w:{week_key(now)}"
    _drop_rarity_rows(user_id, day, week)
    daily, weekly = _rows(user_id, day), _rows(user_id, week)
    if len(daily) < len(DAILY_LINES):
        await _fill_lines(user_id, day, DAILY_LINES, daily, first_slot=0)
        daily = _rows(user_id, day)
    if not weekly:
        info = await pick_legend()
        if info is not None:
            _store(user_id, week, 0, info, 1, kind="catch_legend")
        weekly = _rows(user_id, week)
    if weekly and len(weekly) < 1 + len(WEEKLY_LINES):
        await _fill_lines(user_id, week, WEEKLY_LINES, weekly, first_slot=1)
        weekly = _rows(user_id, week)
    return daily, weekly


def current(user_id, now=None):
    """The trainer's missions that exist right now (never waits for new ones: see prepare)."""
    now = int(now if now is not None else time.time())
    _drop_rarity_rows(user_id, f"d:{day_key(now)}", f"w:{week_key(now)}")
    return _rows(user_id, f"d:{day_key(now)}"), _rows(user_id, f"w:{week_key(now)}")


def complete_set(daily, weekly):
    return len(daily) >= len(DAILY_LINES) and len(weekly) >= 1 + len(WEEKLY_LINES)


_PREPARING = {}


def prepare(user_id):
    """Rolls the trainer's missions in the background when they're missing (picking a line can take many PokeAPI
    lookups: a battle never waits for it). Returns the task, or None when nothing was missing."""
    import asyncio
    if complete_set(*current(user_id)):
        return None
    task = _PREPARING.get(user_id)
    if task is None or task.done():
        async def run():
            try:
                await asyncio.wait_for(ensure(user_id), PREPARE_TIMEOUT)
            except Exception as e:
                LOGGER.warning("Missions for %s not ready yet: %s", user_id, e)
        task = _PREPARING[user_id] = asyncio.get_event_loop().create_task(run())
    return task


async def _fill_lines(user_id, period, goals, rows, first_slot):
    """One line mission per rarity of `goals` that the period doesn't have yet (different lines)."""
    have = {r["slot"] for r in rows}
    used = {json.loads(r["params"]).get("chain") for r in rows}
    for slot, (tier, goal) in enumerate(goals.items(), start=first_slot):
        if slot in have:
            continue
        info = await pick_line(tier, avoid=used)
        if info is None:
            continue
        used.add(info["chain"])
        _store(user_id, period, slot, info, goal, kind="catch_line")


def _drop_rarity_rows(user_id, *periods):
    """Missions made before line missions ("catch N common Pokemon") are rolled again as lines."""
    with db() as conn:
        for period in periods:
            conn.execute("DELETE FROM missions WHERE user_id = ? AND period = ? AND kind = 'catch_tier'", (user_id, period))


async def _line_info(dex):
    """{"chain", "base", "dex", "types", "tier"} of the evolution line a species belongs to (its first stage), or
    None (unknown, or a legendary)."""
    from pokebot.api import get_pokemon_base, get_species
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    from pokebot.wild import rarity_of
    sp = await get_species(str(dex))
    if not sp or not sp.get("evolution_chain"):
        return None
    while sp.get("evolves_from"):                      # down to the first stage of the line
        sp = await get_species(sp["evolves_from"])
        if not sp:
            return None
    base = await get_pokemon_base(sp["name"])
    if not base or base.get("id") in ALL_LEGENDARY_MYTHICAL_SET:
        return None
    return {"chain": sp["evolution_chain"], "base": base.get("species") or sp["name"], "dex": base.get("id"),
            "types": list(base.get("types") or []), "tier": rarity_of(base.get("id"), sp)}


async def pick_line(tier, avoid=(), rng=random):
    """A random evolution line whose first stage has this hidden rarity (never a legendary)."""
    for _ in range(PICK_TRIES):
        info = await _line_info(rng.randint(1, MAX_DEX))
        if info and info["tier"] == tier and info["chain"] not in avoid:
            return info
    return None


async def pick_legend(rng=random):
    """The weekly legendary: {"dex", "base" (its name), "types"}."""
    from pokebot.api import get_pokemon_base
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    pool = sorted(ALL_LEGENDARY_MYTHICAL_SET)
    for _ in range(PICK_TRIES):
        dex = rng.choice(pool)
        base = await get_pokemon_base(dex)
        if base and base.get("types"):
            return {"dex": dex, "base": base.get("species") or base.get("name"), "types": list(base["types"])}
    return None


def _store(user_id, period, slot, info, goal, kind="catch_line"):
    with db() as conn:
        conn.execute("INSERT OR IGNORE INTO missions (user_id, period, slot, kind, params, goal, progress, done) "
                     "VALUES (?, ?, ?, ?, ?, ?, 0, 0)", (user_id, period, slot, kind, json.dumps(info), goal))


def mission_text(row):
    info = json.loads(row["params"])
    from pokebot.api import species_label
    if row["kind"] == "catch_legend":
        return f"Catch the legendary {species_label(info['base'])} (it shows up while exploring its type's trail)"
    return f"Catch {row['goal']} Pokemon of the {species_label(info['base'])} line (any stage counts)"


async def weekly_legend_for(user_id, route, now=None, rng=random):
    """Exploring a trail: the trainer's weekly legendary (its dex id) when it shows up this time, else None."""
    try:
        types = (route or {}).get("types") or []
        if not types:
            return None
        daily, weekly = current(user_id, now)
        if not complete_set(daily, weekly):
            prepare(user_id)
        legend = next((r for r in weekly if r["kind"] == "catch_legend"), None)
        if not legend or legend["done"]:
            return None
        info = json.loads(legend["params"])
        if not set(info["types"]) & set(types) or rng.random() >= LEGEND_CHANCE:
            return None
        return info["dex"]
    except Exception as e:
        LOGGER.error("Weekly legendary check failed", exc_info=e)
        return None


async def record_catch(user_id, species_name, dex=None, now=None):
    """A trainer caught a Pokemon: progress on every open mission it counts for. Returns the log lines (completions)."""
    try:
        return await _record_catch(user_id, species_name, dex, now)
    except Exception as e:                    # missions must never break a catch
        LOGGER.error("Mission progress failed", exc_info=e)
        return []


async def _record_catch(user_id, species_name, dex, now):
    from pokebot.api import get_species
    now = int(now if now is not None else time.time())
    daily, weekly = current(user_id, now)              # the ones that exist: a catch never waits for new ones
    if not complete_set(daily, weekly):
        prepare(user_id)
    sp = await get_species(species_name)
    chain = (sp or {}).get("evolution_chain")
    lines = []
    for row in [*daily, *weekly]:
        info = json.loads(row["params"])
        if row["kind"] == "catch_legend":
            hit = dex is not None and info.get("dex") == dex
        else:                                        # any stage of the line counts
            hit = chain is not None and info.get("chain") == chain
        if row["done"] or not hit:
            continue
        progress = row["progress"] + 1
        done = progress >= row["goal"]
        with db() as conn:
            conn.execute("UPDATE missions SET progress = ?, done = ? WHERE user_id = ? AND period = ? AND slot = ?",
                         (progress, int(done), user_id, row["period"], row["slot"]))
        if done:
            lines += _complete(user_id, row, now)
    return lines


def _complete(user_id, row, now):
    from pokebot import loot
    from pokebot.items import BASIC_BALL, add_item
    if row["period"].startswith("w:"):
        if not all(r["done"] for r in _rows(user_id, row["period"])):
            return ["Weekly goal done!", mission_text(row)]
        with db() as conn:
            conn.execute("INSERT OR IGNORE INTO lottery_tickets (week, user_id) VALUES (?, ?)",
                         (int(row["period"][2:]), user_id))
        lines = ["Weekly mission complete! You got a ticket for Saturday's lottery."]
        for _ in range(WEEKLY_ITEMS):                       # and WEEKLY_ITEMS items, each epic or legendary (50 / 50)
            drop = loot.roll(user_id, "weekly")
            if drop:
                lines.append(loot.drop_line(drop))
        return lines
    with db() as conn:
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (DAILY_COINS, user_id))
        add_item(conn, user_id, BASIC_BALL, DAILY_BALLS)
    lines = [f"Daily mission complete! +{DAILY_COINS:,} coins and {DAILY_BALLS} Poke Balls."]
    if all(r["done"] for r in _rows(user_id, row["period"])):
        drop = loot.roll(user_id, "daily")
        lines.append("All daily missions done!")
        if drop:
            lines.append(loot.drop_line(drop))
    return lines


# ---- the lottery -----------------------------------------------------------------------------------------------
def tickets(week):
    with db() as conn:
        return [r["user_id"] for r in conn.execute("SELECT user_id FROM lottery_tickets WHERE week = ? ORDER BY user_id",
                                                   (week,))]


def has_ticket(user_id, week):
    with db() as conn:
        return conn.execute("SELECT 1 FROM lottery_tickets WHERE week = ? AND user_id = ?", (week, user_id)).fetchone() is not None


def last_draw():
    with db() as conn:
        row = conn.execute("SELECT * FROM lottery_draws ORDER BY week DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def draw(week, now=None, rng=random):
    """Draws `week`'s lottery once: one ticket wins the whole pool (the market's tax). Returns the draw row, or None
    when it was already drawn. With no tickets the pool stays for next week."""
    from pokebot.market import POOL_KEY
    now = int(now if now is not None else time.time())
    with db() as conn:
        if conn.execute("SELECT 1 FROM lottery_draws WHERE week = ?", (week,)).fetchone():
            return None
        holders = [r["user_id"] for r in conn.execute("SELECT user_id FROM lottery_tickets WHERE week = ? ORDER BY user_id",
                                                      (week,))]
        row = conn.execute("SELECT value FROM market_meta WHERE key = ?", (POOL_KEY,)).fetchone()
        pool = row["value"] if row else 0
        winner = rng.choice(holders) if holders else None
        amount = pool if winner is not None else 0
        if winner is not None:
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (amount, winner))
            conn.execute("UPDATE market_meta SET value = 0 WHERE key = ?", (POOL_KEY,))
        conn.execute("INSERT INTO lottery_draws (week, winner_id, amount, tickets, drawn_at) VALUES (?, ?, ?, ?, ?)",
                     (week, winner, amount, len(holders), now))
    return {"week": week, "winner_id": winner, "amount": amount, "tickets": len(holders)}


def due_draws(now=None):
    """Weeks whose draw time has passed and that weren't drawn yet (the bot may have been off at 20:00)."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        weeks = {r["week"] for r in conn.execute("SELECT DISTINCT week FROM lottery_tickets WHERE week <= ?", (now,))}
        done = {r["week"] for r in conn.execute("SELECT week FROM lottery_draws")}
    last = next_draw(now) - 7 * 86400           # the latest draw time that has passed
    weeks.add(last)
    return sorted(w for w in weeks if w <= now and w not in done)


async def run_due_draws(now=None):
    """Draws every week that is due and DMs each winner. Returns the draws made."""
    made = []
    for week in due_draws(now):
        result = draw(week, now)
        if result is None:
            continue
        made.append(result)
        if result["winner_id"] is not None:
            LOGGER.info("Lottery %s: %s won %s coins (%s tickets)", week, result["winner_id"], result["amount"],
                        result["tickets"])
            from pokebot.alerts import send_alert
            await send_alert(result["winner_id"], "You won the weekly lottery!",
                             f"Your ticket won the whole pool: **{result['amount']:,} coins**! "
                             "Congratulations - they are already in your account.")
    return made
