"""Legendary helpers. The personal timed legendary (one per trainer every 12 hours) was removed on Dec 17 (the
owner's ask): legendaries now only come from exploring (route odds, the weekly mission's legendary, hunts), raids and
bosses. `build_legend` stays for the weekly mission's legendary (views/wild_battle.py)."""

from __future__ import annotations

import random

from pokebot.builder import build_pokemon
from pokebot.config import LEGENDARY_LEVEL, SHINY_ODDS


LEGEND_ROUTE = {"name": "Legendary Encounter"}      # met.py still labels Pokemon caught there before the removal


async def build_legend(pokemon_id, hidden_odds=None, user_id=None):
    """A wild legendary at LEGENDARY_LEVEL: Hidden Ability 1 in `hidden_odds` (the caller passes the wild legendary
    odds; LEGEND_SPAWN_HIDDEN_ODDS otherwise). `user_id`: the trainer's shiny odds (shiny.py)."""
    from pokebot.config import LEGEND_SPAWN_HIDDEN_ODDS
    from pokebot.shiny import odds
    return await build_pokemon(pokemon_id, level=LEGENDARY_LEVEL, shiny=random.randint(1, odds(user_id) if user_id else SHINY_ODDS) == 1,
                               wild=True, hidden_odds=hidden_odds or LEGEND_SPAWN_HIDDEN_ODDS)
