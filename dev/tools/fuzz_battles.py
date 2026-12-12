"""Random battles with real Pokemon data, to find engine crashes and impossible states.

    python3 dev/tools/fuzz_battles.py [battles] [seed] [--party]      # --party: 3 v 3 against a trainer, switching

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

DEBUG = bool(os.environ.get("FUZZ_DEBUG"))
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
        if mon and mon.get("moves") and str(mon.get("ability")).lower() != "illusion":   # (the views disguise it)
            mon["side"] = side
            if side == "opp":
                mon["label"] = f"{mon['name']} (rival)"
            else:
                mon["label"] = mon["name"]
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
        return
    for p in mons:
        if p.get("status") not in (None, "brn", "par", "psn", "tox", "slp", "frz"):
            problem(seed, f"turn {turn}: {p['label']} status {p.get('status')!r}", log)
        low = {k: v for k, v in (p.get("pp") or {}).items() if v < 0}
        if low:
            problem(seed, f"turn {turn}: {p['label']} PP below 0 {low}", log)
    # a Pokemon that fainted does nothing more this turn (unless it comes back: Revival Blessing), and says it once
    for p in mons:
        lab = p["label"]
        faints = [i for i, x in enumerate(log) if x == f"{lab} fainted!"]
        if len(faints) > 1 and not any("revived" in x for x in log):
            problem(seed, f"turn {turn}: {lab} fainted {len(faints)} times", log)
        if faints and not any("revived" in x or x.startswith(f"Go, {p['name']}") or f"sent out {lab}!" in x
                              for x in log[faints[0]:]):
            acted = [x for x in log[faints[0] + 1:] if x.startswith(f"{lab} used ")]
            if acted:
                problem(seed, f"turn {turn}: {lab} acted after fainting: {acted[0]}", log)


def scene_check(seed, me, foe, log, turn, before, party=None):
    """The scene builds, and played forwards from the turn's start its HP bars end where the battle really is (a
    line it attributes to the wrong Pokemon, or HP no line reports, ends somewhere else)."""
    from pokebot.activity_scene import animation
    try:
        tj = lambda side, m, stages: {"status": m.get("status") or None,                      # noqa: E731
                                      "stages": {k: v for k, v in stages.items() if v}}
        anim = animation(list(log), me, foe, "player", False, "en", before={k: before[k] for k in ("me", "foe")},
                         party=party, tags_json=tj,
                         mon_json=lambda side, m: {"tags": tj(side, m, m.get("stat_stages") or {})})
    except Exception:
        problem(seed, f"turn {turn}: scene failed\n{traceback.format_exc(limit=4)}", log)
        return
    # the other trainer's screen (PvP): the same lines with the sides swapped
    try:
        flip = animation(list(log), foe, me, "opp", True, "en", before={"me": before["foe"], "foe": before["me"]},
                         party={"me": party["foe"], "foe": party["me"]} if party else None)
        got = [st["me"] for st in flip["steps"] if st.get("me") is not None]
        end = got[-1] if got else flip["start"].get("me")
        if end is not None and end != foe["current_hp"]:
            problem(seed, f"turn {turn}: the rival's scene ends its HP at {end}, battle has {foe['current_hp']}", log)
    except Exception:
        problem(seed, f"turn {turn}: the rival's scene failed\n{traceback.format_exc(limit=4)}", log)
    want = {"me": me["current_hp"], "foe": round(100 * foe["current_hp"] / max(1, foe["max_hp"]), 1)}
    for side in ("me", "foe"):
        got = [st[side] for st in anim["steps"] if st.get(side) is not None]
        end = got[-1] if got else anim["start"].get(side)
        if end is not None and abs(end - want[side]) > (0 if side == "me" else 1):
            problem(seed, f"turn {turn}: scene ends {side} at {end}, battle has {want[side]}", log)
    # weather / terrain: when the battle's changed during the turn, the last line that changes it names where it ends
    from pokebot.activity_scene import terrain_change, weather_change
    for what, read, was, now in (("weather", weather_change, before.get("_weather"), before.get("_weather_now")),
                                 ("terrain", terrain_change, before.get("_terrain"), before.get("_terrain_now"))):
        if was == now:
            continue
        changes = [c for c in (read(x) for x in log) if c is not None]
        if not changes or (changes[-1] or None) != now:
            problem(seed, f"turn {turn}: {what} went {was} -> {now}, the lines say {changes}", log)
    # statuses and stat changes too: the HUD's tags after the last line that changed them
    for side, mon in (("me", me), ("foe", foe)):
        if mon["current_hp"] <= 0:
            continue
        # (a switch-in without its own tags shows the Pokemon's: the client's show(side, step.mon, ...))
        tags = [st["tags"][side] if side in st.get("tags", {}) else st["mon"]["tags"] for st in anim["steps"]
                if side in st.get("tags", {}) or (st.get("mon") and st.get("target") == side)]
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
        before.update(_weather=field.get("weather"), _terrain=field.get("terrain"))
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
        before.update(_weather_now=field.get("weather"), _terrain_now=field.get("terrain"))
        scene_check(seed, me, foe, log, turn, before)
        if me["current_hp"] <= 0 or foe["current_hp"] <= 0:
            return


TRAINER = "Brock"


def send_in(field, key, target, log, dragged=False):
    """A switch the way the views write it: Come back / Go (yours), withdrew / sent out (the trainer's)."""
    from pokebot.engine.core import apply_on_entry_abilities, on_switch_out, refresh_gas, reset_volatile
    from pokebot.engine.restrictions import apply_hazards
    from pokebot.battle_items import apply_on_entry_item
    old = field["active"][key]
    if old["current_hp"] > 0 and not dragged:
        log.append(f"Come back, {old['name']}!" if key == "player" else f"{TRAINER} withdrew {old['label']}!")
    on_switch_out(old)
    reset_volatile(old)
    field["active"][key] = target
    reset_volatile(target)
    name = target["name"] if key == "player" else target["label"]
    log.append(f"{name} was dragged out!" if dragged else f"Go, {name}!" if key == "player"
               else f"{TRAINER} sent out {name}!")
    refresh_gas(field)
    apply_hazards(target, field, log)
    if target["current_hp"] > 0:
        apply_on_entry_abilities(target, field["active"]["opp" if key == "player" else "player"], log, field)
        apply_on_entry_item(target, field, log)


def bench(field, key):
    return [m for m in field["parties"][key] if m is not field["active"][key] and m["current_hp"] > 0]


class FakeBattle:
    """What activity_scene reads off a view: the active Pokemon, the field and the parties."""
    def __init__(self, field, party):
        self.field, self.party = field, party

    @property
    def player(self):
        return self.field["active"]["player"]

    @property
    def opp(self):
        return self.field["active"]["opp"]


def timeline_check(seed, fb, snap, log, turn, mine, theirs):
    """The real scene (_anim, _timeline): hazards / screens, each side's chips, the field's chips and the party balls
    end the turn as the battle does; anything else means it changed without a line saying so (it shows late)."""
    import re
    from pokebot.activity_scene import _anim, _balls, field_fx
    from pokebot.engine.core import wx
    from pokebot.rendering import field_items, side_lines
    field = fb.field
    sides = field["sides"]
    try:
        out = _anim((turn, log, snap), fb.player, fb.opp, "player", False, "en", {"player": mine, "opp": theirs},
                    None, fx={"me": field_fx(sides.get("player")), "foe": field_fx(sides.get("opp"))},
                    weather=wx(field), field=field)
    except Exception:
        problem(seed, f"turn {turn}: _anim failed\n{traceback.format_exc(limit=4)}", log)
        return
    # timers tick without a line, and Cloud Nine / Air Lock leaving un-suppresses the weather silently (as in the games)
    plain = lambda xs: sorted(re.sub(r" \((?:\d+|suppressed)\)", "", x) for x in xs)      # noqa: E731
    steps = out["steps"]
    for side, key in (("me", "player"), ("foe", "opp")):
        last = lambda name, start: next((st[name][side] for st in reversed(steps) if side in st.get(name, {})),  # noqa
                                        (out.get(start) or {}).get(side))
        want = field_fx(sides.get(key))
        got = last("fx", "start_fx")
        if got is not None and got != want:
            problem(seed, f"turn {turn}: {side} hazards / screens end {got}, battle has {want}", log)
        got = last("chips", "start_chips")
        if got is not None and plain(got) != plain(side_lines(sides.get(key) or {})):
            problem(seed, f"turn {turn}: {side} chips end {got}, battle has {side_lines(sides.get(key) or {})}", log)
        got = last("balls", "start_balls")
        want = _balls(mine if key == "player" else theirs)
        if got is not None and got != want:
            problem(seed, f"turn {turn}: {side} balls end {got}, battle has {want} {[(st.get('kind'), st.get('target'), st.get('balls')) for st in steps] if DEBUG else ''}", log)
    got = next((st["field"] for st in reversed(steps) if "field" in st), out.get("start_field"))
    if got is not None and plain(got) != plain(field_items(field).values()):
        problem(seed, f"turn {turn}: field chips end {got}, battle has {field_items(field)}", log)


async def party_battle(seed):
    """3 against 3 against a trainer: random switches (15%), pivots, drags and replacements, the scene checked on
    every turn with both parties' labels (a species on both sides is "X (rival)")."""
    from pokebot.engine.core import announce_faints
    from pokebot.engine.planner import one_sided_turn
    from pokebot.engine.turn import begin_turn, end_turn
    rng = random.Random(seed)
    random.seed(seed)
    mine = [await random_mon(rng, "player") for _ in range(3)]
    theirs = [await random_mon(rng, "opp") for _ in range(3)]
    if not all(mine) or not all(theirs) or len({m["name"] for m in mine}) < 3 or len({m["name"] for m in theirs}) < 3:
        return                                   # (one species twice on a side: two Pokemon with one label)
    names = {m["name"] for m in mine}
    for m in theirs:                                     # (views/wild_battle.mark_rivals)
        m["label"] = f"{m['name']} (rival)" if m["name"] in names else m["name"]
    field = new_field(mine, theirs[0])
    field["parties"]["opp"], field["trainer"] = theirs, True
    fb = FakeBattle(field, mine)
    from pokebot.activity_scene import _snapshot
    for turn in range(1, 81):
        log = []
        snap = _snapshot(fb)
        act = field["active"]
        before = {k: {**p, "stat_stages": dict(p.get("stat_stages") or {})}
                  for k, p in (("me", act["player"]), ("foe", act["opp"]))}
        before.update(_weather=field.get("weather"), _terrain=field.get("terrain"))
        try:
            sw = {k: (rng.choice(bench(field, k)) if bench(field, k) and rng.random() < 0.15 else None)
                  for k in ("player", "opp")}
            for k in ("player", "opp"):
                if sw[k]:
                    send_in(field, k, sw[k], log)
            me, foe = act["player"], act["opp"]
            pm, om = rng.choice(me["moves"]), rng.choice(foe["moves"])
            if not sw["player"] and not sw["opp"]:
                play_turn(me, foe, pm, om, log, field)
            elif sw["player"] and not sw["opp"]:
                one_sided_turn(foe, me, om, log, field)
            elif sw["opp"] and not sw["player"]:
                one_sided_turn(me, foe, pm, log, field)
            else:
                begin_turn(me, foe, field)
                end_turn(me, foe, log, field)
            ev = field["events"]
            for _ in range(8):
                for k, flag in (("player", "force_player_switch"), ("opp", "force_opp_switch")):
                    if flag in ev:
                        ev.discard(flag)
                        if act["player"]["current_hp"] > 0 and act["opp"]["current_hp"] > 0 and bench(field, k):
                            send_in(field, k, rng.choice(bench(field, k)), log, dragged=True)
                if field.get("turn_open"):
                    for k, flag in (("player", "pivot"), ("opp", "pivot_opp")):
                        if flag in ev:
                            ev.discard(flag)
                            if bench(field, k) and act[k]["current_hp"] > 0:
                                send_in(field, k, rng.choice(bench(field, k)), log)
                    resume_turn(act["player"], act["opp"], log, field)
                elif "after_force" in field:
                    continue_after_force(act["player"], act["opp"], log, field)
                else:
                    break
            ev.clear()
            announce_faints(log, act["player"], act["opp"])
            for k in ("player", "opp"):                  # a fainted one is replaced on the same screen
                if act[k]["current_hp"] <= 0 and bench(field, k):
                    send_in(field, k, rng.choice(bench(field, k)), log)
            announce_faints(log, act["player"], act["opp"])
        except Exception:
            problem(seed, f"turn {turn}: party battle crashed\n{traceback.format_exc(limit=6)}", log)
            return
        check(seed, mine + theirs, log, turn)
        before.update(_weather_now=field.get("weather"), _terrain_now=field.get("terrain"))
        scene_check(seed, act["player"], act["opp"], log, turn, before, party={"me": mine, "foe": theirs})
        timeline_check(seed, fb, snap, log, turn, mine, theirs)
        if not any(m["current_hp"] > 0 for m in mine) or not any(m["current_hp"] > 0 for m in theirs):
            return


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    first = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(10 ** 6)
    party = "--party" in sys.argv
    for seed in range(first, first + n):
        await (party_battle(seed) if party else battle(seed))
    print(f"{n} battles from seed {first}: {len(problems)} problems")


if __name__ == "__main__":
    asyncio.run(main())
