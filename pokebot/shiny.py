"""Shiny odds per trainer (Dec 17, the owner's ask): no chains, no mission boosts.

1 in SHINY_ODDS (8192) for everyone; 1 in CHAMPION_ODDS (4096) once the trainer has beaten this season's Champion (a new
season's gym region starts it over, like every gym progress buff); beta testers (the kept Beta Tester title) get BETA_BOOST times the chance on top (1 in 6554, or 1 in 3277
as a Champion). Used for wild Pokemon (Explore, the weekly mission's legendary, legendary spawns) and eggs.

The hunt's shiny chain (Dec 18, the owner's ask; hunt.encounter): each hunt slot counts the non-shiny Pokemon of its
family met while exploring; the chance climbs in a straight line from 1 in SHINY_ODDS to 1 in CHAIN_CAP (a legendary
hunt: LEGEND_CHAIN_CAP) over CHAIN_STEPS[tier] of them (rarer tiers climb faster), then stays. A Champion keeps at
least CHAMPION_ODDS; beta testers get BETA_BOOST on top (cap included: 1 in 400, legendary 1 in 8). A shiny of the
family or a new hunt in that slot starts it over.
"""

from __future__ import annotations

import random

from pokebot.config import SHINY_ODDS
from pokebot.database import db

CHAMPION_ODDS = 4096
BETA_BOOST = 1.25
CHAIN_CAP = 500                     # the hunt chain's best odds, 1 in X (normal hunts)
LEGEND_CHAIN_CAP = 10               # ... a legendary hunt's (about 2,000 battles as a beta tester Champion, full chain)
CHAIN_STEPS = {"common": 120, "uncommon": 80, "rare": 50, "very_rare": 30, "legendary": 10}   # hunted ones to the cap


def champion(user_id):
    """This season's region's Champion beaten (gyms.progress): a new season's region starts it over, like the badges'
    wild buffs."""
    from pokebot.gyms import progress
    return progress(user_id)[1]


def beta(user_id):
    with db() as conn:
        return bool(conn.execute("SELECT 1 FROM cosmetics WHERE user_id = ? AND key = 'title:beta'", (user_id,)).fetchone())


def odds(user_id):
    """The trainer's shiny odds as X in "1 in X" (rounded)."""
    base = CHAMPION_ODDS if user_id and champion(user_id) else SHINY_ODDS
    return round(base / BETA_BOOST) if user_id and beta(user_id) else base


def chain_chance(user_id, tier, n):
    """The shiny chance (0..1) of a hunted family's Pokemon met with a chain of n (see the docstring)."""
    cap = 1 / (LEGEND_CHAIN_CAP if tier == "legendary" else CHAIN_CAP)
    base = 1 / SHINY_ODDS
    p = min(cap, base + max(0, n) * (cap - base) / CHAIN_STEPS.get(tier, CHAIN_STEPS["common"]))
    if user_id and champion(user_id):
        p = max(p, 1 / CHAMPION_ODDS)
    return p * BETA_BOOST if user_id and beta(user_id) else p


def roll(user_id, rng=random):
    return rng.randint(1, odds(user_id)) == 1


async def top_up(user_id, poke, rng=random, want=None):
    """A wild Pokemon already rolled at the base SHINY_ODDS: one more roll that brings its chance up to the trainer's
    odds (no change at the base odds), or to `want` (a chance, the hunt chain's)."""
    if not poke or poke.get("shiny"):
        return poke
    want, base = want or 1 / odds(user_id), 1 / SHINY_ODDS
    if want > base and rng.random() < (want - base) / (1 - base):
        from pokebot.api import get_pokemon_base
        data = await get_pokemon_base(poke.get("id") or poke.get("species")) or {}
        poke["shiny"] = True
        poke["front_sprite"] = data.get("front_shiny") or poke.get("front_sprite")
        poke["back_sprite"] = data.get("back_shiny") or poke.get("back_sprite")
    return poke
