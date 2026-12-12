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

# Chilan Berry: any Normal-type hit; the other resist berries only super-effective ones
from pokebot.battle_items import resist_berry_works
assert resist_berry_works({"held_item": "chilan-berry"}, "Normal", 1.0)
assert not resist_berry_works({"held_item": "chilan-berry"}, "Normal", 0)
assert not resist_berry_works({"held_item": "occa-berry"}, "Fire", 1.0)
assert resist_berry_works({"held_item": "occa-berry"}, "Fire", 2.0)

# a Mega Stone is stuck only on its own species (Knock Off / Trick can take it from anyone else)
from pokebot.engine.status_moves import _locked_item
assert _locked_item({"held_item": "charizardite-x", "species": "charizard"})
assert _locked_item({"held_item": "charizardite-x", "species": "charizard-mega-x"})
assert not _locked_item({"held_item": "charizardite-x", "species": "pikachu"})
assert _locked_item({"held_item": "red-orb", "species": "groudon"})
assert not _locked_item({"held_item": "red-orb", "species": "kyogre"})
assert not _locked_item({"held_item": "leftovers", "species": "charizard"})

# Quark Drive / Protosynthesis: the highest stat counting stat changes, fixed once it turned on
mon = {"ability": "Quark Drive", "attack": 66, "defense": 69, "special-attack": 36, "special-defense": 50,
       "speed": 51, "stat_stages": {"atk": 1, "def": 0, "spa": 0, "spd": 0, "spe": 0}, "current_hp": 10,
       "booster_active": False, "paradox_announced": False, "paradox_stat": None, "label": "X"}
fld = {"terrain": "electric"}
assert core.boosted_stat(mon, fld) == "atk"
log = []
core.announce_paradox_boost(mon, fld, log)
assert mon["paradox_stat"] == "atk" and log
mon["stat_stages"]["atk"] = -2                        # dropped later: the boost stays on Attack
assert core.boosted_stat(mon, fld) == "atk"
print("ok")

# log text: "X fell asleep!" (never "was fell asleep"), Synchronize names the Pokemon it hits first, moves as the games
# spell them (U-turn, Will-O-Wisp, King's Shield)
from pokebot.engine.core import status_line
from pokebot.api import move_title
from pokebot.i18n import tr
assert status_line("Abra", "slp") == "Abra fell asleep!" and status_line("Abra", "brn") == "Abra was burned!"
assert tr("Abra was burned!", "es") == "¡Abra quedó quemado!" and tr("Abra fell asleep!", "es") == "¡Abra se durmió!"
assert move_title("u-turn") == "U-turn" and move_title("will-o-wisp") == "Will-O-Wisp" and move_title("kings-shield") == "King's Shield"
assert move_title("thunderbolt") == "Thunderbolt" and move_title("made-up-move") == "Made Up Move"
print("log text ok")
