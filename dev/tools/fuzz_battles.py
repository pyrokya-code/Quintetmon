"""Random battles with real Pokemon data, to find engine crashes and impossible states.

    python3 dev/tools/fuzz_battles.py [battles] [seed]

Builds random Pokemon (any species, random level, ability from its own, a random held item, four random moves it can
learn) through PokeAPI (cached in its own database next to this file: fuzz.db), and plays 1v1 battles with random
moves until one faints or 60 turns pass. After every turn it checks: no exception, HP within 0..max, stat stages
within -6..+6, the log is text, and the Activity's scene builds from the turn's lines. Every problem is printed with
the seed of its battle, so it can be played again: `fuzz_battles.py 1 <seed>`.
"""
from __future__ import annotations

import asyncio
import os
import random
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("POKEMON_DB", os.path.join(HERE, "fuzz.db"))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

import aiohttp  # noqa: E402

_orig_init = aiohttp.ClientSession.__init__


def _init(self, *a, **k):                     # behind a proxy: let aiohttp read it from the environment
    k.setdefault("trust_env", True)
    _orig_init(self, *a, **k)


aiohttp.ClientSession.__init__ = _init

from pokebot.database import init_db  # noqa: E402

init_db()
from pokebot.api import get_pokemon_base  # noqa: E402
from pokebot.builder import build_pokemon  # noqa: E402
from pokebot.config import MAX_POKEDEX_ID  # noqa: E402
from pokebot.engine.ai import new_field  # noqa: E402
from pokebot.engine.turn import play_turn, resume_turn, continue_after_force  # noqa: E402
from pokebot.items import HELD_ITEMS  # noqa: E402

STAGES = ("atk", "def", "spa", "spd", "spe", "accuracy", "evasion")
problems = []


def problem(seed, what, log=None):
    problems.append((seed, what))
    print(f"[seed {seed}] {what}")
    if log:
        print("    " + "\n    ".join(str(x) for x in log[-12:]))


async def random_mon(rng, side):
    for _ in range(8):
        dex = rng.randint(1, MAX_POKEDEX_ID)
        base = await get_pokemon_base(dex)
        if not base:
            continue
        pool = sorted(set(base.get("levelup") or {}) | set(base.get("other") or []))
        if not pool:
            continue
        abilities = (base.get("std_abilities") or []) + (base.get("hidden_abilities") or [])
        moves = rng.sample(pool, min(4, len(pool)))
        mon = await build_pokemon(dex, level=rng.randint(30, 100), moves=moves,
                                  ability=rng.choice(abilities) if abilities else None,
                                  held_item=rng.choice(sorted(HELD_ITEMS)) if rng.random() < 0.8 else None)
        if mon and mon.get("moves"):
            mon["side"] = side
            if side == "opp":
                mon["label"] = f"{mon['name']} (rival)"
            return mon
    return None


def check(seed, mons, log, turn):
    for p in mons:
        if not (0 <= p["current_hp"] <= p["max_hp"]):
            problem(seed, f"turn {turn}: {p['label']} HP {p['current_hp']}/{p['max_hp']}", log)
        for k in STAGES:
            v = (p.get("stat_stages") or {}).get(k, 0)
            if not -6 <= v <= 6:
                problem(seed, f"turn {turn}: {p['label']} {k} stage {v}", log)
    bad = [x for x in log if not isinstance(x, str)]
    if bad:
        problem(seed, f"turn {turn}: log has non-text {bad[:2]}", log)


def scene_check(seed, me, foe, log, turn, before):
    """The scene builds, and played forwards from the turn's start its HP bars end where the battle really is (a
    line it attributes to the wrong Pokemon, or HP no line reports, ends somewhere else)."""
    from pokebot.activity_scene import animation
    try:
        anim = animation(list(log), me, foe, "player", False, "en", before=before,
                         tags_json=lambda side, m, stages: {"status": m.get("status") or None,
                                                            "stages": {k: v for k, v in stages.items() if v}})
    except Exception:
        problem(seed, f"turn {turn}: scene failed\n{traceback.format_exc(limit=4)}", log)
        return
    want = {"me": me["current_hp"], "foe": round(100 * foe["current_hp"] / max(1, foe["max_hp"]), 1)}
    for side in ("me", "foe"):
        got = [st[side] for st in anim["steps"] if st.get(side) is not None]
        end = got[-1] if got else anim["start"].get(side)
        if end is not None and abs(end - want[side]) > (0 if side == "me" else 1):
            problem(seed, f"turn {turn}: scene ends {side} at {end}, battle has {want[side]}", log)
    # statuses and stat changes too: the HUD's tags after the last line that changed them
    for side, mon in (("me", me), ("foe", foe)):
        if mon["current_hp"] <= 0:
            continue
        tags = [st["tags"][side] for st in anim["steps"] if side in st.get("tags", {})]
        end = tags[-1] if tags else anim.get("start_tags", {}).get(side)
        real = {"status": mon.get("status") or None,
                "stages": {k: v for k, v in (mon.get("stat_stages") or {}).items() if v and k in STAGES}}
        end = end and {"status": end["status"], "stages": {k: v for k, v in end["stages"].items() if k in STAGES}}
        if end is not None and end != real:
            problem(seed, f"turn {turn}: scene ends {side} tags {end}, battle has {real}", log)


async def battle(seed):
    rng = random.Random(seed)
    random.seed(seed)                          # the engine's own rolls too
    me, foe = await random_mon(rng, "player"), await random_mon(rng, "opp")
    if not me or not foe:
        return
    field = new_field([me], foe)
    for turn in range(1, 61):
        log = []
        before = {k: {**p, "stat_stages": dict(p.get("stat_stages") or {})} for k, p in (("me", me), ("foe", foe))}
        try:
            pm, om = rng.choice(me["moves"]), rng.choice(foe["moves"])
            play_turn(me, foe, pm, om, log, field)
            for _ in range(4):                 # 1v1: a pivot / drag with nobody to switch to just goes on
                if field.get("turn_open"):
                    resume_turn(me, foe, log, field)
                elif "after_force" in field:
                    continue_after_force(me, foe, log, field)
                else:
                    break
            field["events"].clear()
        except Exception:
            problem(seed, f"turn {turn}: {me['name']} ({pm['name']}) vs {foe['name']} ({om['name']}) crashed\n"
                          f"{traceback.format_exc(limit=6)}", log)
            return
        check(seed, (me, foe), log, turn)
        scene_check(seed, me, foe, log, turn, before)
        if me["current_hp"] <= 0 or foe["current_hp"] <= 0:
            return


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    first = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(10 ** 6)
    for seed in range(first, first + n):
        await battle(seed)
    print(f"{n} battles from seed {first}: {len(problems)} problems")


if __name__ == "__main__":
    asyncio.run(main())
