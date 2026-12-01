"""Status moves PokeAPI files as "unique": Shell Smash / Victory Dance (stat data the bot already had), Curse (a Ghost
curses the foe, anyone else boosts), Memento (the user faints, the foe's Attack and Sp. Atk drop) - and a move aimed at
a Pokemon that fainted by itself finds no target."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot import api
from pokebot.api import parse_move
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.turn import field_end_of_turn, play_turn

def raw(name, target="user", changes=()):
    return {"name": name, "damage_class": {"name": "status"}, "power": None, "accuracy": None, "priority": 0, "pp": 10,
            "type": {"name": "normal"}, "target": {"name": target}, "effect_chance": None,
            "meta": {"category": {"name": "unique"}}, "stat_changes": [{"stat": {"name": s}, "change": c} for s, c in changes]}

smash = parse_move(raw("shell-smash", changes=[("attack", 2), ("defense", -1)]))
assert smash["effect"] == "stats" and smash["target"] == "user" and len(smash["stat_changes"]) == 5, smash
assert parse_move(raw("victory-dance"))["effect"] == "stats"
curse = parse_move(raw("curse", target="specific-move"))
memento = parse_move(raw("memento", target="selected-pokemon", changes=[("attack", -2), ("special-attack", -2)]))
assert curse["effect"] == "curse" and memento["effect"] == "memento" and memento["target"] == "target"
assert parse_move(raw("sketch"))["effect"] == "sketch"                  # Sketch works now (test_doubles.py)
for m in (smash, curse, memento):
    api.MOVE_CACHE[m["slug"]] = m

def run(c): return asyncio.new_event_loop().run_until_complete(c)
async def mon(name, moves, side, level=50):
    p = await build_pokemon(name, level=level, moves=moves); p["side"] = side; return p

# Shell Smash
a, b = run(mon("pikachu", ["shell-smash"], "player")), run(mon("hariyama", ["tackle"], "opp"))
a["stat_stages"]  # fresh
f = new_field([a], b); log = []
play_turn(a, b, a["moves"][0], b["moves"][0], log, f)
assert a["stat_stages"]["atk"] == 2 and a["stat_stages"]["spe"] == 2 and a["stat_stages"]["def"] == -1, a["stat_stages"]
# Curse, not a Ghost: +1 Atk, +1 Def, -1 Spe
a, b = run(mon("hariyama", ["curse"], "player")), run(mon("pikachu", ["tackle"], "opp"))
f = new_field([a], b); log = []
play_turn(a, b, a["moves"][0], b["moves"][0], log, f)
assert (a["stat_stages"]["atk"], a["stat_stages"]["def"], a["stat_stages"]["spe"]) == (1, 1, -1) and not b["cursed"]
# Curse, a Ghost: half its HP, the foe loses 1/4 of its max HP every turn
a, b = run(mon("gengar", ["curse"], "player")), run(mon("hariyama", ["tackle"], "opp"))
f = new_field([a], b); log = []
play_turn(a, b, a["moves"][0], b["moves"][0], log, f)
assert a["current_hp"] == a["max_hp"] - a["max_hp"] // 2 and b["cursed"], log
assert any("laid a curse" in l for l in log) and any("afflicted by the curse" in l for l in log), log
assert b["current_hp"] == b["max_hp"] - b["max_hp"] // 4, (b["current_hp"], b["max_hp"])
log = []; play_turn(a, b, a["moves"][0], b["moves"][0], log, f)                  # can't curse it twice
assert a["current_hp"] == a["max_hp"] - a["max_hp"] // 2
# Memento: the user faints, -2 Atk / -2 SpA on the foe, whose attack then finds no target
a, b = run(mon("pikachu", ["memento"], "player", level=100)), run(mon("hariyama", ["tackle"], "opp", level=5))
f = new_field([a, run(mon("gengar", ["tackle"], "player"))], b); log = []
play_turn(a, b, a["moves"][0], b["moves"][0], log, f)
assert a["current_hp"] == 0 and b["stat_stages"]["atk"] == -2 and b["stat_stages"]["spa"] == -2, log
assert log[-1].endswith("but there was no target!") or any("no target" in l for l in log), log

# ---- the rest of the "unique" moves (engine/extra_moves.py, execution.SPECIAL_SETUP) ----
from pokebot.engine.core import ab, is_grounded, it, reset_volatile
from pokebot.engine.extra_moves import EXTRA_HANDLERS as H
from pokebot.movedata import SLUG_EFFECTS
for slug in ("sleep-talk", "skill-swap", "magnet-rise", "heal-block", "metronome", "fairy-lock", "foresight", "mind-reader"):
    kind = SLUG_EFFECTS[slug][0]
    assert kind in H, slug
def fresh(a_name="pikachu", b_name="hariyama"):
    a, b = run(mon(a_name, ["tackle"], "player")), run(mon(b_name, ["tackle"], "opp"))
    return a, b, new_field([a], b)
M = {"name": "X", "slug": "x", "target": "target"}
# Skill Swap / Gastro Acid: only while it stays in; the original comes back when it leaves
a, b, f = fresh(); log = []
a["ability"], b["ability"] = "Static", "Guts"
assert H["skill-swap"](a, b, M, log, f) and ab(a) == "guts" and ab(b) == "static"
reset_volatile(a); reset_volatile(b)
assert ab(a) == "static" and ab(b) == "guts"
assert H["gastro-acid"](a, b, M, log, f) and ab(b) == "" and not H["gastro-acid"](a, b, M, log, f)
# Magnet Rise: not grounded; Heal Block: no healing; Embargo / Magic Room: items off
a, b, f = fresh()
assert is_grounded(a) and H["magnet-rise"](a, b, M, log, f) and not is_grounded(a)
assert H["heal-block"](a, b, M, log, f) and b["heal_block"] == 5
b["current_hp"] -= 10; from pokebot.engine.core import heal_hp
assert heal_hp(b, 10, log) == 0
b["held_item"] = "leftovers"; assert it(b) == "leftovers"
assert H["embargo"](a, b, M, log, f) and it(b) == ""
# Power Trick / Power Split / Psych Up / Topsy-Turvy
a, b, f = fresh()
atk, df = a["attack"], a["defense"]
H["power-trick"](a, b, M, log, f); assert (a["attack"], a["defense"]) == (df, atk)
reset_volatile(a); assert (a["attack"], a["defense"]) == (atk, df)
b["stat_stages"]["atk"] = 2; H["psych-up"](a, b, M, log, f); assert a["stat_stages"]["atk"] == 2
H["topsy-turvy"](a, b, M, log, f); assert b["stat_stages"]["atk"] == -2
# Soak, Trick-or-Treat; Recycle brings back an eaten berry
a, b, f = fresh()
H["soak"](a, b, M, log, f); assert b["types"] == ["Water"]
H["trick-or-treat"](a, b, M, log, f); assert b["types"] == ["Water", "Ghost"]
a["consumed_item"], a["held_item"] = "sitrus-berry", None
assert H["recycle"](a, b, M, log, f) and a["held_item"] == "sitrus-berry" and not H["recycle"](a, b, M, log, f)
# Destiny Bond: the Pokemon that knocks it out goes down too
a, b, f = fresh("pikachu", "hariyama")
api.MOVE_CACHE["destiny-bond"] = parse_move(raw("destiny-bond"))
a["moves"] = [api.MOVE_CACHE["destiny-bond"]]; a["current_hp"] = 1
a["speed"], b["speed"] = 999, 1
log = []; play_turn(a, b, a["moves"][0], b["moves"][0], log, f)
assert a["current_hp"] == 0 and b["current_hp"] == 0 and any("took its attacker down" in l for l in log), log
# Final Gambit: as much damage as its HP, then it faints
gambit = parse_move({**raw("final-gambit"), "damage_class": {"name": "special"}, "type": {"name": "fighting"},
                     "target": {"name": "selected-pokemon"}, "meta": {"category": {"name": "damage"}}, "accuracy": 100})
a, b, f = fresh("pikachu", "gengar")            # (Fighting doesn't affect Ghost: try Hariyama instead)
a, b, f = fresh("pikachu", "hariyama"); a["speed"], b["speed"] = 999, 1
hp_a, hp_b = a["current_hp"], b["current_hp"]
log = []; play_turn(a, b, gambit, b["moves"][0], log, f)
assert a["current_hp"] == 0 and b["current_hp"] == max(0, hp_b - hp_a), log
# Fling: its item goes, at the item's power
fling = parse_move({**raw("fling"), "damage_class": {"name": "physical"}, "type": {"name": "dark"},
                    "target": {"name": "selected-pokemon"}, "meta": {"category": {"name": "damage"}}, "accuracy": 100})
a, b, f = fresh(); a["held_item"] = "hard-stone"; a["speed"], b["speed"] = 999, 1
log = []; play_turn(a, b, fling, b["moves"][0], log, f)
assert a["held_item"] is None and a["consumed_item"] == "hard-stone" and any("flung its Hard Stone" in l for l in log), log
a, b, f = fresh(); log = []; play_turn(a, b, fling, b["moves"][0], log, f)
assert any("But it failed" in l for l in log)                           # nothing to fling
# Wonder Room swaps the raw Defense and Sp. Def; Fairy Lock traps everyone for a turn
from pokebot.engine.core import is_trapped
a, b, f = fresh()
H["wonder-room"](a, b, M, log, f); assert f["wonder_room"] == 5
H["fairy-lock"](a, b, M, log, f); assert is_trapped(a) and is_trapped(b)

# ---- Beat Up: one hit per healthy party member; Poltergeist shows the target's item (fails without one) ----
def attack(slug, mtype, cls="physical", power=None, hits=None):
    meta = {"category": {"name": "damage"}}
    if hits:
        meta.update(min_hits=hits[0], max_hits=hits[1])
    return parse_move({**raw(slug), "damage_class": {"name": cls}, "type": {"name": mtype}, "power": power,
                       "target": {"name": "selected-pokemon"}, "meta": meta, "accuracy": 100})
beat = attack("beat-up", "dark")
a, b = run(mon("pikachu", ["tackle"], "player")), run(mon("hariyama", ["tackle"], "opp"))
c, d = run(mon("gengar", ["tackle"], "player")), run(mon("pikachu", ["tackle"], "player"))
d["status"] = "par"                                  # a statused member doesn't join in
f = new_field([a, c, d], b); a["speed"], b["speed"] = 999, 1
log = []; play_turn(a, b, beat, b["moves"][0], log, f)
assert any("Beat Up for" in l and "(hit 2)" in l for l in log) and "Hit 2 times!" in log, log
polter = attack("poltergeist", "ghost", power=110)
a, b = run(mon("gengar", ["tackle"], "player")), run(mon("pikachu", ["tackle"], "opp"))
b["held_item"] = "leftovers"; f = new_field([a], b); a["speed"], b["speed"] = 999, 1
log = []; play_turn(a, b, polter, b["moves"][0], log, f)
assert "Pikachu is about to be attacked by its Leftovers!" in log, log
from pokebot.rendering import reveal_abilities
reveal_abilities([b], log); assert b["item_revealed"] == "leftovers"
b["held_item"] = None
log = []; play_turn(a, b, polter, b["moves"][0], log, f)
assert any("Poltergeist... But it failed!" in l for l in log), log
# ---- Revival Blessing: the trainer picks who comes back; the AI picks by itself ----
from pokebot.engine.extra_moves import fainted_allies, revive
a, b = run(mon("pikachu", ["tackle"], "player")), run(mon("hariyama", ["tackle"], "opp"))
c, d = run(mon("gengar", ["tackle"], "player")), run(mon("hariyama", ["tackle"], "player"))
c["current_hp"] = d["current_hp"] = 0
f = new_field([a, c, d], b); log = []
assert H["revival-blessing"](a, b, M, log, f) and f["sides"]["player"]["revive_pending"] and c["current_hp"] == 0
assert [i for i, _ in fainted_allies(f, "player")] == [1, 2]
assert revive(f, "player", 2, log) and d["current_hp"] == d["max_hp"] // 2 and not f["sides"]["player"].get("revive_pending")
assert not revive(f, "player", 2, log)                                  # already standing
e = run(mon("gengar", ["tackle"], "opp")); e["current_hp"] = 0
f2 = new_field([a], b); f2["parties"]["opp"] = [b, e]; log = []
assert H["revival-blessing"](b, a, M, log, f2) and e["current_hp"] > 0 and not f2["sides"]["opp"].get("revive_pending")

# ---- regressions found by the real-data battle fuzz ----
# the AI weighing Bide before it is used (fixed damage "bide" as a number, never a string)
from pokebot.engine.ai import ai_score
bide = parse_move({**raw("bide"), "damage_class": {"name": "physical"}, "type": {"name": "normal"},
                   "target": {"name": "user"}, "meta": {"category": {"name": "damage"}}, "accuracy": None})
a, b, f = fresh()
assert ai_score(a, b, bide, f) == 0
# a second ability change after the Pokemon came back in (its backup was restored and emptied)
a, b, f = fresh(); a["ability"], b["ability"] = "Static", "Guts"
H["skill-swap"](a, b, M, log, f); reset_volatile(a); reset_volatile(b)
assert H["skill-swap"](a, b, M, log, f) and ab(a) == "guts"
reset_volatile(a); assert ab(a) == "static"
# Leech Seed: the seeder gets the HP (with its own line), Liquid Ooze hurts it instead, nothing when nobody is across
from pokebot.engine.turn import apply_end_of_turn_effects
a, b = run(mon("pikachu", ["tackle"], "player")), run(mon("hariyama", ["tackle"], "opp"))
b["seeded"], a["current_hp"] = True, 50
f = new_field([a], b); log = []
apply_end_of_turn_effects(b, a, log, f)
gain = max(1, b["max_hp"] // 8)
assert b["current_hp"] == b["max_hp"] - gain and a["current_hp"] == 50 + gain, log
assert any("absorbed the sapped HP" in l for l in log), log
b["current_hp"], a["current_hp"], b["ability"], log = b["max_hp"], 0, b["ability"], []
apply_end_of_turn_effects(b, a, log, f)
assert b["current_hp"] == b["max_hp"] and not any("Leech" in l for l in log), log   # the seeder fainted: no drain
a["current_hp"], b["ability"], log = 100, "liquid-ooze", []
apply_end_of_turn_effects(b, a, log, f)
assert a["current_hp"] == 100 - gain and any("liquid ooze" in l for l in log), log
print("UNIQUE MOVES TESTS PASSED")
