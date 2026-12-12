"""Type chart, stat / EXP formulas and stage multipliers."""

from __future__ import annotations

import math
import random

from pokebot.config import MAX_LEVEL
from pokebot.gamedata import NATURES, STAT_KEYS


TYPE_CHART = {
    "Normal": {"Rock": 0.5, "Ghost": 0.0, "Steel": 0.5},
    "Fire": {"Fire": 0.5, "Water": 0.5, "Grass": 2.0, "Ice": 2.0, "Bug": 2.0, "Rock": 0.5, "Dragon": 0.5, "Steel": 2.0},
    "Water": {"Fire": 2.0, "Water": 0.5, "Grass": 0.5, "Ground": 2.0, "Rock": 2.0, "Dragon": 0.5},
    "Grass": {"Fire": 0.5, "Water": 2.0, "Grass": 0.5, "Poison": 0.5, "Ground": 2.0, "Flying": 0.5, "Bug": 0.5, "Rock": 2.0, "Dragon": 0.5, "Steel": 0.5},
    "Electric": {"Water": 2.0, "Grass": 0.5, "Electric": 0.5, "Ground": 0.0, "Flying": 2.0, "Dragon": 0.5},
    "Ice": {"Fire": 0.5, "Water": 0.5, "Grass": 2.0, "Ice": 0.5, "Ground": 2.0, "Flying": 2.0, "Dragon": 2.0, "Steel": 0.5},
    "Fighting": {"Normal": 2.0, "Ice": 2.0, "Poison": 0.5, "Flying": 0.5, "Psychic": 0.5, "Bug": 0.5, "Rock": 2.0, "Ghost": 0.0, "Dark": 2.0, "Steel": 2.0, "Fairy": 0.5},
    "Poison": {"Grass": 2.0, "Poison": 0.5, "Ground": 0.5, "Rock": 0.5, "Ghost": 0.5, "Steel": 0.0, "Fairy": 2.0},
    "Ground": {"Fire": 2.0, "Grass": 0.5, "Electric": 2.0, "Poison": 2.0, "Flying": 0.0, "Bug": 0.5, "Rock": 2.0, "Steel": 2.0},
    "Flying": {"Grass": 2.0, "Electric": 0.5, "Fighting": 2.0, "Bug": 2.0, "Rock": 0.5, "Steel": 0.5},
    "Psychic": {"Fighting": 2.0, "Poison": 2.0, "Psychic": 0.5, "Dark": 0.0, "Steel": 0.5},
    "Bug": {"Fire": 0.5, "Grass": 2.0, "Fighting": 0.5, "Poison": 0.5, "Flying": 0.5, "Psychic": 2.0, "Ghost": 0.5, "Dark": 2.0, "Steel": 0.5, "Fairy": 0.5},
    "Rock": {"Fire": 2.0, "Ice": 2.0, "Fighting": 0.5, "Ground": 0.5, "Flying": 2.0, "Bug": 2.0, "Steel": 0.5},
    "Ghost": {"Normal": 0.0, "Psychic": 2.0, "Ghost": 2.0, "Dark": 0.5},
    "Dragon": {"Dragon": 2.0, "Steel": 0.5, "Fairy": 0.0},
    "Dark": {"Fighting": 0.5, "Psychic": 2.0, "Ghost": 2.0, "Dark": 0.5, "Fairy": 0.5},
    "Steel": {"Fire": 0.5, "Water": 0.5, "Electric": 0.5, "Ice": 2.0, "Rock": 2.0, "Steel": 0.5, "Fairy": 2.0},
    "Fairy": {"Fire": 0.5, "Fighting": 2.0, "Poison": 0.5, "Dragon": 2.0, "Dark": 2.0, "Steel": 0.5},
}


def get_type_multiplier(atk_type, def_types, ignore_immunity=False):
    row = TYPE_CHART.get(atk_type, {})          # "Typeless" (Struggle) -> empty row -> x1
    mult = 1.0
    for dt in def_types:
        m = row.get(dt, 1.0)
        if m == 0.0 and ignore_immunity:
            m = 1.0                             # neutro (como Scrappy). Pon 0.5 si lo quieres resistido
        mult *= m
    return mult


def generate_random_ivs(perfect=0):
    """Random IVs (0-31). `perfect` random stats are forced to 31 (legendaries get 3)."""
    ivs = {k: random.randint(0, 31) for k in STAT_KEYS}
    for k in random.sample(list(STAT_KEYS), min(perfect, len(STAT_KEYS))):
        ivs[k] = 31
    return ivs


def calc_stats(base_stats, level, ivs=None, nature="Hardy", evs=None):
    ivs = ivs or {k: 31 for k in STAT_KEYS}
    evs = evs or {}
    nat = NATURES.get(nature, NATURES["Hardy"])
    out = {}
    for k in STAT_KEYS:
        b, iv, ev = base_stats[k], ivs.get(k, 31), evs.get(k, 0) // 4
        if k == "hp":
            # Shedinja (the only base 1 HP) always has 1 HP
            out["max_hp"] = 1 if b == 1 else math.floor((2 * b + iv + ev) * level / 100) + level + 10
        else:
            raw = math.floor((2 * b + iv + ev) * level / 100) + 5
            mult = 1.1 if nat["plus"] == k else (0.9 if nat["minus"] == k else 1.0)
            out[k] = math.floor(raw * mult)
    return out


def apply_stats(poke, heal_to_full=False):
    poke.update(calc_stats(poke["base_stats"], poke["level"], poke["ivs"], poke["nature"], poke.get("evs")))
    if heal_to_full or "current_hp" not in poke:
        poke["current_hp"] = poke["max_hp"]
    else:
        poke["current_hp"] = min(poke["current_hp"], poke["max_hp"])


# PokeAPI calls the two irregular curves "slow-then-very-fast" (erratic) and "fast-then-very-slow" (fluctuating)
GROWTH_ALIASES = {"slow-then-very-fast": "erratic", "fast-then-very-slow": "fluctuating", "medium": "medium-fast"}


def exp_for_level(growth, level):
    growth = GROWTH_ALIASES.get(growth, growth)
    if level <= 1:
        return 0
    n3 = level ** 3
    if growth == "erratic":
        if level <= 50:
            return math.floor(n3 * (100 - level) / 50)
        if level <= 68:
            return math.floor(n3 * (150 - level) / 100)
        if level <= 98:
            return math.floor(n3 * math.floor((1911 - 10 * level) / 3) / 500)
        return math.floor(n3 * (160 - level) / 100)
    if growth == "fast":
        return math.floor(4 * n3 / 5)
    if growth == "medium-slow":
        return math.floor(6 / 5 * n3 - 15 * level ** 2 + 100 * level - 140)
    if growth == "slow":
        return math.floor(5 * n3 / 4)
    if growth == "fluctuating":
        if level <= 15:
            return math.floor(n3 * (math.floor((level + 1) / 3) + 24) / 50)
        if level <= 36:
            return math.floor(n3 * (level + 14) / 50)
        return math.floor(n3 * (math.floor(level / 2) + 32) / 50)
    return n3


def level_from_exp(growth, exp, current_level=1):
    for lvl in range(current_level, MAX_LEVEL + 1):
        if lvl >= MAX_LEVEL or exp < exp_for_level(growth, lvl + 1):
            return lvl
    return MAX_LEVEL


# This bot's pace: about one level per battle won, from level 1 to 100. The EXP of a win is a share of the EXP the
# Pokemon's current level takes (its growth curve's step), so the pace is the same at any level and on any curve:
# LEVELS_PER_WIN of a level against a foe of its own level, more against stronger ones (up to MOST_PER_WIN), less
# against much weaker ones (but never under LEAST_PER_WIN: weak foes still move it on).
LEVELS_PER_WIN, LEAST_PER_WIN, MOST_PER_WIN = 1.15, 0.6, 1.6


def calc_exp_yield(base_exp, wild_level, player_level, growth="medium-fast"):
    """EXP for fainting a Pokemon (base_exp is no longer used: every species is worth the same)."""
    if player_level >= MAX_LEVEL:
        return 1
    step = exp_for_level(growth, player_level + 1) - exp_for_level(growth, player_level)
    ratio = (2 * wild_level + 10) / (wild_level + player_level + 10)        # 1 at the same level, ~2 far above, ~0 far below
    share = min(MOST_PER_WIN, max(LEAST_PER_WIN, LEVELS_PER_WIN * ratio))
    return max(1, math.ceil(step * share))


def get_stage_multiplier(stage):
    return (2 + stage) / 2 if stage >= 0 else 2 / (2 - stage)


def accuracy_stage_mult(stage):
    return (3 + stage) / 3 if stage >= 0 else 3 / (3 - stage)
