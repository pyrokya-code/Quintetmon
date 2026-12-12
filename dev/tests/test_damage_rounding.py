"""Damage rounding the games' way (checked against Smogon's calculator with dev/tools/calc_diff.py), Shedinja's HP
and Secret Power's effect."""
from fakes import *  # noqa: F401,F403
from pokebot.engine.damage import poke_mod
from pokebot.engine.stats import calc_stats
from pokebot.engine import core
from pokebot import api
import random

# pokeRound: nearest, an exact half down; the multiplier counted in 4096ths
assert poke_mod(10, 1.5) == 15 and poke_mod(11, 1.5) == 16  # 16.5 -> 16
assert poke_mod(7, 1.5) == 10                                # 10.5 -> 10
assert poke_mod(13, 1.5) == 19                               # 19.5 -> 19
assert poke_mod(38, 5324 / 4096) == 49                       # Life Orb: 49.39 -> 49 (int() also 49)
assert poke_mod(33, 5324 / 4096) == 43                       # 42.89 -> 43 (int() gave 42)
assert poke_mod(5, 1) == 5

# Shedinja: always 1 HP
base = {"hp": 1, "attack": 90, "defense": 45, "special-attack": 30, "special-defense": 30, "speed": 40}
assert calc_stats(base, 50)["max_hp"] == 1
assert calc_stats({**base, "hp": 2}, 50)["max_hp"] > 1

# Secret Power: a 30% secondary effect (so Sheer Force boosts it), picked by the terrain
sp = api._with_fixes("secret-power", {"slug": "secret-power", "class": "physical", "power": 70})
assert sp["status_effect"] == "par" and sp["effect_chance"] == 30 and core.has_secondary(sp)
