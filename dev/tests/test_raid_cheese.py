"""Raid bosses follow Scarlet / Violet's Tera Raid rules against cheese: OHKO moves do nothing, Super Fang-like moves,
Endeavor, Perish Song, Destiny Bond and the split moves fail, percentage damage takes a share of the boss's real HP
(not its big HP pool) and Toxic only poisons it regularly."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import inflict_status, pct_hp
from pokebot.engine.execution import hit_damage
from pokebot.engine.status_moves import execute_status_move
from pokebot.engine import turn as T
from pokebot.movedata import make_move

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name): return run(build_pokemon(name, level=50))
def boss_pair():
    me, boss = mon("pikachu"), mon("hariyama")
    boss["side"] = "opp"
    base = boss["max_hp"]
    boss["raid_base_hp"] = base
    boss["max_hp"] = boss["current_hp"] = base * 20
    return me, boss, new_field([me], boss), base

# ---- fixed damage ----
me, boss, f, base = boss_pair()
for fx in ("half", "three-quarters", "endeavor"):
    mv = make_move(slug=fx, name=fx, power=None, type="Normal", fixed=fx, **{"class": "physical"})
    assert hit_damage(me, boss, mv, False, f)[0] == -1, fx                 # fails
ohko = make_move(slug="horn-drill", name="Horn Drill", power=None, type="Normal", fixed="ohko", **{"class": "physical"})
assert hit_damage(me, boss, ohko, False, f)[:2] == (0, 0.0)               # no damage
plain = mon("hariyama"); plain["side"] = "opp"                             # a normal Pokemon still takes them
assert hit_damage(me, plain, make_move(slug="super-fang", name="Super Fang", power=None, type="Normal", fixed="half", **{"class": "physical"}), False, f)[0] == plain["current_hp"] // 2
print("fixed damage ok")

# ---- moves that fail ----
for slug, effect in (("perish-song", "perish"), ("pain-split", "pain-split"), ("destiny-bond", "destiny-bond"),
                     ("power-split", "power-split"), ("guard-split", "guard-split")):
    me, boss, f, base = boss_pair()
    log = []
    execute_status_move(me, boss, {"slug": slug, "name": slug, "effect": effect, "target": "user", "class": "status",
                                   "type": "Normal", "accuracy": None}, log, f)
    assert log and log[-1].endswith("But it failed!"), (slug, log)
    assert boss["current_hp"] == boss["max_hp"] and not boss.get("perish") and not me.get("destiny_bond"), slug
print("failing moves ok")

# ---- percentage damage on the real HP; Toxic is regular poison ----
assert pct_hp(boss) == base and pct_hp(me) == me["max_hp"]
me, boss, f, base = boss_pair()
inflict_status(boss, "tox", [], me)
assert boss["status"] == "psn"
log = []; T._eot_poison(boss, me, log, f)
assert boss["current_hp"] == boss["max_hp"] - base // 8, log
me, boss, f, base = boss_pair()
boss["seeded"] = True
me["current_hp"] = 1
log = []; T._eot_leech_seed(boss, me, log, f)
assert boss["current_hp"] == boss["max_hp"] - max(1, base // 8) and me["current_hp"] > 1, log
me, boss, f, base = boss_pair()
boss["status"] = "brn"
T._eot_burn(boss, me, [], f)
assert boss["current_hp"] == boss["max_hp"] - base // 16
inflict_status(me, "tox", [], boss)
assert me["status"] == "tox"                                              # players still get badly poisoned
print("RAID CHEESE TESTS PASSED")
