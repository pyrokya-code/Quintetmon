"""A Pokemon that pivots out (Teleport, U-turn) leaves before the end of the turn: Leech Seed, poison... don't hit it,
also on the turns where only one side moves (the gym / boss AI switched, or the player switched)."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field, opponent_turn
from pokebot.engine.core import reset_volatile
from pokebot.engine.planner import one_sided_turn
from pokebot.engine.turn import resume_turn
from pokebot.movedata import make_move

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name): return run(build_pokemon(name, level=50))
teleport = make_move(slug="teleport", name="Teleport", type="Psychic", priority=-6, effect="teleport", pivot=True,
                     target="user", **{"class": "status"})

# ---- the player's Teleport while the leader switched (Erika): no Leech Seed before the switch ----------------------
me, buddy, foe, foe2 = mon("pikachu"), mon("gengar"), mon("hariyama"), mon("alakazam")
f = new_field([me, buddy], foe)
f["parties"]["opp"], f["trainer"] = [foe, foe2], True
foe["side"] = foe2["side"] = "opp"
me["seeded"] = True
log = []
one_sided_turn(me, foe, teleport, log, f)
assert me["current_hp"] == me["max_hp"] and f["turn_open"] and "pivot" in f["events"], log
assert not any("Leech Seed" in l for l in log), log
reset_volatile(me)                                     # the view switches it out (do_switch)...
f["active"]["player"] = buddy
f["events"].discard("pivot")
log = []
resume_turn(buddy, foe, log, f)                        # ...then the end of the turn: nothing on the newcomer
assert me["current_hp"] == me["max_hp"] and buddy["current_hp"] == buddy["max_hp"] and not f["turn_open"], log
print("player pivot ok")

# ---- the mirror: the player switched, the leader's seeded Pokemon U-turns -----------------------------------------
uturn = make_move(slug="u-turn", name="U-turn", type="Bug", power=70, pivot=True, **{"class": "physical"})
me, foe, foe2 = mon("hariyama"), mon("gengar"), mon("alakazam")
f = new_field([me], foe)
f["parties"]["opp"], f["trainer"] = [foe, foe2], True
foe["side"] = foe2["side"] = "opp"                      # (the battle views mark the other side)
foe["seeded"] = True
hp = foe["current_hp"]
log = []
opponent_turn(me, foe, log, f, move=uturn)
assert foe["current_hp"] == hp and f["turn_open"] and "pivot_opp" in f["events"], log
assert not any("Leech Seed" in l for l in log), log
print("opponent pivot ok")

# ---- no pivot: the end of the turn still comes at once --------------------------------------------------------------
tackle = make_move(slug="tackle", name="Tackle", type="Normal", power=40, **{"class": "physical"})
me, foe = mon("pikachu"), mon("hariyama")
f = new_field([me], foe)
me["seeded"] = True
log = []
one_sided_turn(me, foe, tackle, log, f)
assert any("Leech Seed" in l for l in log) and not f["turn_open"], log
print("PIVOT EOT TESTS PASSED")
