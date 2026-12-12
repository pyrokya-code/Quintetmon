"""Our damage formula against Smogon's damage calculator (@smogon/calc, the one Showdown uses), on random matchups.

    python3 dev/tools/calc_diff.py [cases] [seed]        # writes cases to calc_cases.jsonl next to this file
    node dev/tools/calc_diff.js                           # compares them (needs `npm i @smogon/calc` somewhere on
                                                          # NODE_PATH)

Each case: two random real Pokemon (random level, nature, IVs, EVs, ability of their own, held item, stat stages,
burn), a random damaging move of the attacker's, random weather / terrain / screens. For every damage roll (85..100)
it records the damage calc_damage gives, plus both Pokemon's stats. The node side builds the same case in Smogon's
calc and prints every mismatch: stats first (the formula's inputs), then damage. Moves whose power is rolled or that
deal fixed damage are left out. Expected differences: Pokemon Champions patch (Toxic Boost x2...), Return /
Frustration (friendship), Protean / Libero (our type change happens before the damage), a forced crit into Shell
Armor, and forms the calc names differently (Minior-Meteor).
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("POKEMON_DB", os.path.join(HERE, "fuzz.db"))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

import aiohttp  # noqa: E402

_orig_init = aiohttp.ClientSession.__init__


def _init(self, *a, **k):
    k.setdefault("trust_env", True)
    _orig_init(self, *a, **k)


aiohttp.ClientSession.__init__ = _init

from pokebot.database import init_db  # noqa: E402

init_db()
import pokebot.engine.damage as D  # noqa: E402
from pokebot.activity_api import showdown_id  # noqa: E402
from pokebot.api import get_pokemon_base  # noqa: E402
from pokebot.builder import build_pokemon  # noqa: E402
from pokebot.config import MAX_POKEDEX_ID  # noqa: E402
from pokebot.engine.ai import new_field  # noqa: E402
from pokebot.items import HELD_ITEMS  # noqa: E402

NATURES = ["hardy", "lonely", "brave", "adamant", "naughty", "bold", "docile", "relaxed", "impish", "lax", "timid",
           "hasty", "serious", "jolly", "naive", "modest", "mild", "quiet", "bashful", "rash", "calm", "gentle", "sassy",
           "careful", "quirky"]
STATS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]
SKIP_MOVES = {"magnitude", "present", "fling", "natural-gift", "spit-up", "seismic-toss", "night-shade", "dragon-rage",
              "sonic-boom", "super-fang", "endeavor", "final-gambit", "psywave", "counter", "mirror-coat",
              "metal-burst", "bide", "comeuppance", "ruination", "natures-madness", "guardian-of-alola", "fissure",
              "guillotine", "horn-drill", "sheer-cold", "beat-up", "triple-kick", "triple-axel", "pain-split",
              "future-sight", "doom-desire", "struggle", "belch", "last-respects", "rage-fist", "stomping-tantrum",
              "temper-flare", "fury-cutter", "echoed-voice", "round", "retaliate", "assurance", "avalanche",
              "revenge", "payback", "trump-card", "pursuit", "spit-up", "electro-shot", "hidden-power"}


def toid(s):
    return "".join(ch for ch in str(s or "").lower() if ch.isalnum())


async def mon(rng, dex, moves=None):
    base = await get_pokemon_base(dex)
    if not base:
        return None, None
    abilities = (base.get("std_abilities") or []) + (base.get("hidden_abilities") or [])
    spec = {"level": rng.randint(20, 100), "nature": rng.choice(NATURES),
            "ivs": {s: rng.randint(0, 31) for s in STATS}, "ability": rng.choice(abilities) if abilities else None,
            "item": rng.choice(sorted(HELD_ITEMS)) if rng.random() < 0.6 else None}
    left, evs = 510, {}
    for s in rng.sample(STATS, 6):
        evs[s] = min(252, rng.randint(0, left)) // 4 * 4
        left -= evs[s]
    spec["evs"] = evs
    p = await build_pokemon(dex, level=spec["level"], ivs=spec["ivs"], evs=evs, nature=spec["nature"].title(),
                            ability=spec["ability"], held_item=spec["item"], moves=moves)
    if not p:
        return None, None
    spec["species"] = showdown_id(base.get("species"), base.get("name"))
    spec["name"] = base.get("name")
    spec["ability"] = toid(p.get("ability"))
    spec["item"] = toid(p.get("held_item") or "")
    spec["stats"] = {s: p[s] if s != "hp" else p["max_hp"] for s in STATS}
    spec["nature"] = str(p.get("nature") or spec["nature"]).lower()
    return p, spec


async def case(rng):
    for _ in range(10):
        a_dex, d_dex = rng.randint(1, MAX_POKEDEX_ID), rng.randint(1, MAX_POKEDEX_ID)
        base = await get_pokemon_base(a_dex)
        if not base:
            continue
        pool = sorted(set(base.get("levelup") or {}) | set(base.get("other") or []))
        rng.shuffle(pool)
        att, a_spec = await mon(rng, a_dex, moves=[m for m in pool if m not in SKIP_MOVES][:12])
        dfn, d_spec = await mon(rng, d_dex)
        if not att or not dfn:
            continue
        damaging = [m for m in att["moves"] if m.get("class") in ("physical", "special") and (m.get("power") or 0) > 1
                    and m.get("slug") not in SKIP_MOVES and (m.get("max_hits") or 1) == 1 and not m.get("fixed")]
        if not damaging:
            continue
        move = rng.choice(damaging)
        att["side"], dfn["side"] = "player", "opp"
        field = new_field([att], dfn)
        f = {"weather": rng.choice([None, None, "rain", "sun", "sand", "snow"]),
             "terrain": rng.choice([None, None, "electric", "grassy", "psychic", "misty"]),
             "reflect": rng.random() < 0.15, "light_screen": rng.random() < 0.15}
        field["weather"], field["weather_turns"] = f["weather"], 5 if f["weather"] else 0
        field["terrain"], field["terrain_turns"] = f["terrain"], 5 if f["terrain"] else 0
        field["sides"]["opp"]["reflect"] = 5 if f["reflect"] else 0
        field["sides"]["opp"]["light-screen"] = 5 if f["light_screen"] else 0
        a_spec["boosts"] = {k: rng.choice([0, 0, 0, 1, 2, -1]) for k in ("atk", "spa")}
        d_spec["boosts"] = {k: rng.choice([0, 0, 0, 1, -1]) for k in ("def", "spd")}
        att["stat_stages"].update(a_spec["boosts"])
        dfn["stat_stages"].update(d_spec["boosts"])
        if rng.random() < 0.1:
            att["status"], a_spec["status"] = "brn", "brn"
        crit = rng.random() < 0.1
        rolls, real = [], random.randint
        try:
            for r in range(85, 101):
                random.randint = lambda lo, hi, r=r: r if (lo, hi) == (85, 100) else real(lo, hi)
                rolls.append(D.calc_damage(att, dfn, move, is_crit=crit, field=field)[0])
        finally:
            random.randint = real
        return {"att": a_spec, "dfn": d_spec, "move": toid(move["slug"]), "move_name": move["name"], "crit": crit,
                "field": f, "ours": rolls}
    return None


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    with open(os.path.join(HERE, "calc_cases.jsonl"), "w") as out:
        for _ in range(n):
            c = await case(rng)
            if c:
                out.write(json.dumps(c) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
