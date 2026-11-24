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
assert parse_move(raw("sketch")) is None                                # still unknown: still left out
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
print("UNIQUE MOVES TESTS PASSED")
