"""Future Sight / Doom Desire: nothing on the turn it is used; it lands at the end of the turn two turns later on
whoever is in on that side; only one at a time per side; a Dark-type is immune to Future Sight."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.movedata import make_move
from pokebot.engine.ai import new_field
from pokebot.engine.execution import use_attack
from pokebot.engine.turn import field_end_of_turn

def run(c): return asyncio.new_event_loop().run_until_complete(c)
fs = make_move(slug="future-sight", name="Future Sight", power=120, accuracy=100, type="Psychic", **{"class": "special"})
me = run(build_pokemon("pikachu", level=50)); foe = run(build_pokemon("hariyama", level=50)); foe["side"] = "opp"
f = new_field([me], foe)
log = []
assert use_attack(me, foe, fs, log, f) and log[-1] == "Pikachu foresaw an attack!"
hp = foe["current_hp"]
assert not use_attack(me, foe, fs, log, f) and log[-1].endswith("But it failed!")      # one at a time
field_end_of_turn(f, log); field_end_of_turn(f, log)
assert foe["current_hp"] == hp                                                          # not yet
field_end_of_turn(f, log)
assert foe["current_hp"] < hp and "took the Future Sight attack!" in log[-1] and not f["sides"]["opp"]["future"]
log = []
assert use_attack(me, foe, fs, log, f)                                                  # can be used again
dark = run(build_pokemon("hariyama", level=50)); dark.update(side="opp", types=["Dark"], label="Umbreon"); f["active"]["opp"] = dark; hp = dark["current_hp"]
for _ in range(3):
    field_end_of_turn(f, log)
assert dark["current_hp"] == hp and log[-1] == "It doesn't affect Umbreon...", log
print("FUTURE SIGHT TESTS PASSED")
