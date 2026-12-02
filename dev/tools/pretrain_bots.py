"""Pre-trains the ranked bots before they meet anyone: thousands of bot-vs-bot battles with the brain (bot_brain.play),
learning and scouting exactly as the live league does (ranked_bots.learn / observe rules), in several processes whose
memories are merged at the end. Writes pokebot/data/bot_seed.json, which the bot loads once into an empty memory
(ranked_bots.apply_seed): every bot starts the season already knowing its team.

    python dev/tools/pretrain_bots.py <games per process> <processes> [seed]

Needs the Pokemon data (PokeAPI, or the bot's cache). Each battle takes ~2-4 s of CPU.
"""
import asyncio
import copy
import json
import multiprocessing
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "pokebot" / "data" / "bot_seed.json"
MIN_TRIES = 2              # lessons seen fewer times than this are left out of the seed (noise)


def _proxy_aware_http():
    """Behind an HTTPS proxy (dev containers), let aiohttp use it."""
    import aiohttp
    base = aiohttp.ClientSession

    class Session(base):
        def __init__(self, *a, **k):
            k.setdefault("trust_env", True)
            super().__init__(*a, **k)
    aiohttp.ClientSession = Session


def worker(args):
    games, seed, db_path = args
    os.environ["POKEMON_DB"] = db_path
    _proxy_aware_http()
    from pokebot.database import init_db
    init_db()
    from pokebot import bot_brain as BB
    from pokebot import ranked_bots as RB
    loop = asyncio.new_event_loop()
    rng = random.Random(seed)
    teams = {}
    for i in range(len(RB.teams())):
        t = loop.run_until_complete(RB.build_team(i))
        if t:
            teams[i] = t
    mem = {i: {} for i in teams}
    scout = {}
    t0 = time.time()
    for g in range(games):
        i, j = rng.sample(sorted(teams), 2)
        try:
            r = BB.play(copy.deepcopy(teams[i]), copy.deepcopy(teams[j]), mem[i], mem[j], scout.get(j, {}),
                        scout.get(i, {}), random.Random(rng.randrange(1 << 30)), RB.SIM_TURNS, RB.BRAIN_SAMPLES, True)
        except Exception as e:
            print(f"[{seed}] game {g} failed: {e}", flush=True)
            continue
        for who, side in ((i, "a"), (j, "b")):
            m = mem[who]
            for key, value in r["lessons"][side]:
                n, v = m.get(key, (0, 0.0))
                m[key] = (n + 1, v + (value - v) * max(1 / (n + 1), RB.MIN_RATE))
            rep = scout.setdefault(who, {})
            for key in r["seen"][side]:
                rep[key] = rep.get(key, 0) + 1
        if g % 20 == 0:
            print(f"[{seed}] {g}/{games} games, {time.time() - t0:.0f} s", flush=True)
    return mem, scout


def merge(results, teams):
    memory, scout = {}, {}
    for mem, rep in results:
        for i, m in mem.items():
            into = memory.setdefault(teams[i]["bot"], {})
            for key, (n, v) in m.items():
                n0, v0 = into.get(key, (0, 0.0))
                into[key] = (n0 + n, (v0 * n0 + v * n) / (n0 + n))
        for i, r in rep.items():
            into = scout.setdefault(teams[i]["bot"], {})
            for key, n in r.items():
                into[key] = into.get(key, 0) + n
    memory = {bot: {k: [n, round(v, 3)] for k, (n, v) in m.items() if n >= MIN_TRIES} for bot, m in memory.items()}
    return memory, scout


def main():
    games, procs = int(sys.argv[1]), int(sys.argv[2])
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    tmp = Path(os.getenv("PRETRAIN_DIR", "/tmp"))
    jobs = [(games, seed * 100 + k, str(tmp / f"pretrain_{k}.db")) for k in range(procs)]
    with multiprocessing.get_context("spawn").Pool(procs) as pool:
        results = pool.map(worker, jobs)
    os.environ["POKEMON_DB"] = jobs[0][2]
    from pokebot import ranked_bots as RB
    memory, scout = merge(results, RB.teams())
    OUT.write_text(json.dumps({"version": int(time.time()), "games": games * procs, "memory": memory, "scout": scout},
                              separators=(",", ":")))
    print(f"{games * procs} games -> {OUT} ({OUT.stat().st_size // 1024} KB, {len(memory)} bots)")


if __name__ == "__main__":
    main()
