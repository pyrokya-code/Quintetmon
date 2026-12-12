"""Random ranked battles through the real PvP turn code (RankedBattleView: run_turn, apply_replacements, after_action,
conclude), to catch a battle that crashes, stops moving on (a turn that never resolves, a replacement nobody can make)
or ends without its rating lines. Both sides pick random moves, switch 15% of the time, Mega Evolve / Terastallize
sometimes; the Activity scene is built for both trainers every turn.

    python3 dev/tools/fuzz_pvp.py [battles] [seed]
"""
import sys, random, asyncio, traceback
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuzz_battles as fz
from pokebot import pvp
from pokebot.activity_scene import scene_json
from pokebot.engine.restrictions import move_blocker

class U:
    def __init__(s, i, n): s.id, s.display_name, s.name, s.mention = i, n, n, n
from pokebot.views.ranked_battle import RankedBattleView
class V(RankedBattleView):
    async def refresh(s): s.build_components()
    async def update_status(s): pass
    def arm_timer(s): pass
    def cancel_timer(s): pass
class Msg:
    def __init__(s, v): s.battle = v

async def battle(seed):
    rng = random.Random(seed); random.seed(seed)
    a = [await fz.random_mon(rng, "player") for _ in range(3)]
    b = [await fz.random_mon(rng, "player") for _ in range(3)]
    if not all(a) or not all(b): return None
    for m in a + b: m.pop("label", None)
    v = V(U(1, "Ash"), U(2, "Gary"), a, b, (1000, 1000))
    v.preview = False
    v.field["active"] = {"player": a[0], "opp": b[0]}
    msg = Msg(v)
    for t in range(80):
        if v.over:
            if not any("rating:" in l for l in v.log): return f"over without rating lines: {v.log[-4:]}"
            return v.turn
        before = v.turn
        try:
            if v.awaiting:
                for s in v.awaiting:
                    opts = [i for i, x in enumerate(v.parties[s]) if i != v.active[s] and x["current_hp"] > 0]
                    if not opts:
                        return f"stuck: {s} must replace but has nobody (log {v.log[-6:]})"
                    v.pending_choice[s] = rng.choice(opts)
                await v.apply_replacements()
            else:
                for s in pvp.SIDES:
                    m = v.mon(s)
                    bench = [i for i, x in enumerate(v.parties[s]) if i != v.active[s] and x["current_hp"] > 0]
                    usable = [mv for mv in m["moves"] if mv.get("pp", 1) and move_blocker(m, mv) is None] or m["moves"]
                    if bench and rng.random() < 0.15:
                        v.actions[s] = {"kind": "switch", "idx": rng.choice(bench)}
                    else:
                        v.actions[s] = {"kind": "move", "move": rng.choice(usable),
                                        "mega": rng.random() < 0.3 and v.mega_available(s), "tera": rng.random() < 0.2 and v.tera_available(s)}
                await v.run_turn()
            for side in (1, 2):
                scene_json(msg, side, "en")
        except Exception:
            return "CRASH " + traceback.format_exc(limit=6)
        if v.turn == before and not v.over:
            return f"no progress at turn {v.turn} (awaiting {v.awaiting}, events {v.field['events']})"
    return v.turn

async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    s0 = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    bad = 0; done = []
    for s in range(s0, s0 + n):
        r = await battle(s)
        if r is not None and not isinstance(r, str): done.append(r)
        if isinstance(r, str):
            bad += 1; print(f"[seed {s}] {r}")
    print(f"{n} pvp battles from {s0}: {bad} problems; finished {len(done)}, turns {sorted(done)[:3]}..{sorted(done)[-3:]}")
if __name__ == "__main__":
    asyncio.run(main())
