"""Stat changes of damaging moves go to the right side: an attack that only raises stats raises its user's (Diamond
Storm, Meteor Mash, Ancient Power...), Ice Hammer lowers its user's Speed, a plain Tera Blast lowers nobody's stats."""
from fakes import *  # noqa: F401,F403
from pokebot.api import parse_move

def move(name, cls, changes, category="damage+raise", power=80, mtype="rock"):
    return {"name": name, "damage_class": {"name": cls}, "power": power, "accuracy": 100, "priority": 0, "pp": 10,
            "type": {"name": mtype}, "target": {"name": "selected-pokemon"}, "effect_chance": 50,
            "meta": {"category": {"name": category}, "stat_chance": 50},
            "stat_changes": [{"stat": {"name": s}, "change": c} for s, c in changes]}

m = parse_move(move("diamond-storm", "physical", [("defense", 2)], category="damage"))
assert m["stat_target"] == "user" and m["stat_changes"] == [{"stat": "def", "change": 2}], m
m = parse_move(move("meteor-mash", "physical", [("attack", 1)], category="damage"))
assert m["stat_target"] == "user"
m = parse_move(move("crunch", "physical", [("defense", -1)], category="damage+lower"))
assert m["stat_target"] == "target"                                      # lowering the target stays on the target
m = parse_move(move("ice-hammer", "physical", [("speed", -1)], category="damage+lower"))
assert m["stat_target"] == "user" and m["stat_changes"] == [{"stat": "spe", "change": -1}]
m = parse_move(move("tera-blast", "special", [("attack", -1), ("special-attack", -1)], category="damage+lower"))
assert m["stat_changes"] == []                                           # only a Stellar one, done by the engine
print("MOVE STATS TESTS PASSED")
