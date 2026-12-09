"""The moves a Pokemon can learn are sorted by what they're worth on it: power with its ability / item, x STAB."""
import asyncio, sys
sys.path.insert(0, ".")
from fakes import *
from pokebot.database import init_db; init_db()
from pokebot.builder import build_pokemon
from pokebot.movedata import make_move
from pokebot.activity_api import effective_power

p = asyncio.new_event_loop().run_until_complete(build_pokemon("pikachu", 50))
p["ability"] = "Static"
tb = make_move(slug="thunderbolt", name="Thunderbolt", power=90, type="Electric", **{"class": "special"})
qa = make_move(slug="quick-attack", name="Quick Attack", power=40, type="Normal", priority=1, **{"class": "physical"})
tw = make_move(slug="thunder-wave", name="Thunder Wave", power=None, type="Electric", **{"class": "status"})
assert effective_power(p, tb) == 135                    # STAB
assert effective_power(p, qa) == 40
assert effective_power(p, tw) is None                   # status: sorted A-Z apart
p["ability"] = "Technician"
assert effective_power(p, qa) == 60                     # the ability counts
p["ability"] = "Adaptability"
assert effective_power(p, tb) == 180
print("MOVE POWER SORT TESTS PASSED")
