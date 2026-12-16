"""Shiny hunting: staying on one Explore route builds a chain that makes shinies likelier.

Every wild Pokemon met on the same route adds 1 to the trainer's chain; exploring another route starts a new one, and
finding a shiny (caught or not) ends the hunt. Every STEP encounters add one extra shiny roll (SHINY_ODDS each), up to
MAX_EXTRA: from 1 in 4096 to about 1 in 205 at 380 encounters. Bad-luck protection (Dec 16, a friend's 1817-long chain
with none): the PITY-th encounter of a chain is always shiny. It stacks with the missions' extra rolls. Only regular
wild Pokemon count (not legendaries or other special opponents). Kept in shiny_chains; point zero wipes it.

Beta testers (the Beta Tester title, kept through point zero) carry a Shiny Charm for good: one more roll on every wild
Pokemon, chain or not (1 in 2048 with no chain).
"""

from __future__ import annotations

import random
import time

from pokebot.config import SHINY_ODDS
from pokebot.database import db

STEP = 20            # encounters per extra roll
MAX_EXTRA = 19       # extra rolls at most (20 rolls in all)
PITY = 800           # the chain's 800th encounter is always shiny (bad-luck protection)


def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS shiny_chains (user_id INTEGER PRIMARY KEY, route TEXT NOT NULL, "
                 "n INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL)")


def charm(user_id):
    """The beta testers' Shiny Charm: the Beta Tester title."""
    with db() as conn:
        return bool(conn.execute("SELECT 1 FROM cosmetics WHERE user_id = ? AND key = 'title:beta'", (user_id,)).fetchone())


def extra_rolls(n):
    return min(MAX_EXTRA, max(0, n) // STEP)


def odds(n, charmed=False):
    """The chance as "1 in X" for a chain of n (X rounded), with the Shiny Charm's roll; 1 at the PITY-th encounter."""
    if n >= PITY:
        return 1
    return round(SHINY_ODDS / (1 + extra_rolls(n) + (1 if charmed else 0)))


def chain(user_id):
    """{"route", "n", "odds", "next", "pity", "charm"}: the trainer's chain ("next": encounters until the odds improve
    again, 0 at the top; "pity": encounters until the guaranteed shiny). With no chain: None, or {"n": 0, "odds", "charm": True} for a Shiny Charm."""
    with db() as conn:
        _table(conn)
        row = conn.execute("SELECT route, n FROM shiny_chains WHERE user_id = ?", (user_id,)).fetchone()
    charmed = charm(user_id)
    if not row or row["n"] <= 0:
        return {"route": None, "n": 0, "odds": odds(0, True), "next": STEP, "pity": PITY, "charm": True} if charmed else None
    n = row["n"]
    nxt = 0 if extra_rolls(n) >= MAX_EXTRA else STEP - n % STEP
    return {"route": row["route"], "n": n, "odds": odds(n, charmed), "next": nxt, "pity": max(1, PITY - n),
            "charm": charmed}


async def encounter(user_id, route_key, poke, rng=random, now=None):
    """Counts a wild Pokemon met on `route_key` and gives it the chain's extra shiny rolls (and the Shiny Charm's). A
    shiny ends the chain. Returns the chain length it was met at (0 with no route: only the charm rolls)."""
    if not poke:
        return 0
    n = 0
    if route_key:
        with db() as conn:
            _table(conn)
            row = conn.execute("SELECT route, n FROM shiny_chains WHERE user_id = ?", (user_id,)).fetchone()
            n = (row["n"] if row and row["route"] == route_key else 0) + 1
            conn.execute("INSERT INTO shiny_chains (user_id, route, n, updated) VALUES (?, ?, ?, ?) ON CONFLICT(user_id) "
                         "DO UPDATE SET route = excluded.route, n = excluded.n, updated = excluded.updated",
                         (user_id, route_key, n, int(now or time.time())))
    rolls = extra_rolls(n) + (1 if charm(user_id) else 0)
    if not poke.get("shiny") and (n >= PITY or any(rng.randint(1, SHINY_ODDS) == 1 for _ in range(rolls))):
        from pokebot.api import get_pokemon_base
        base = await get_pokemon_base(poke.get("id") or poke.get("species")) or {}
        poke["shiny"] = True
        poke["front_sprite"] = base.get("front_shiny") or poke.get("front_sprite")
        poke["back_sprite"] = base.get("back_shiny") or poke.get("back_sprite")
    if poke.get("shiny") and route_key:                    # the hunt is over: a new one starts
        with db() as conn:
            conn.execute("UPDATE shiny_chains SET n = 0 WHERE user_id = ?", (user_id,))
    return n
