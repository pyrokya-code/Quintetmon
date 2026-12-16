"""Shiny hunting (shiny_hunt.py): the chain grows on one route, another route starts a new one, every STEP encounters
add a shiny roll (up to MAX_EXTRA), a shiny ends the hunt; point zero wipes the chains."""
import asyncio
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import shiny_hunt as SH
from pokebot.config import SHINY_ODDS

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

class Never:                              # a roll that never hits
    def randint(self, a, b): return b
class Always:
    def __init__(self): self.calls = 0
    def randint(self, a, b): self.calls += 1; return a

assert SH.chain(1) is None and SH.odds(0) == SHINY_ODDS and SH.extra_rolls(19) == 0 and SH.extra_rolls(20) == 1
assert SH.odds(SH.STEP * SH.MAX_EXTRA) == round(SHINY_ODDS / (1 + SH.MAX_EXTRA)) and SH.extra_rolls(10_000) == SH.MAX_EXTRA
for i in range(25):
    assert run(SH.encounter(1, "fire", {"id": 4, "shiny": False}, rng=Never())) == i + 1
c = SH.chain(1)
assert c["route"] == "fire" and c["n"] == 25 and c["odds"] == SHINY_ODDS // 2 and c["next"] == 15
assert run(SH.encounter(1, "water", {"id": 7}, rng=Never())) == 1                 # another route: a new chain
assert SH.chain(1)["route"] == "water" and SH.chain(1)["n"] == 1
# no extra rolls under STEP: a roll that would always hit is never asked
r = Always(); poke = {"id": 7, "shiny": False}
run(SH.encounter(1, "water", poke, rng=r)); assert r.calls == 0 and not poke["shiny"]
# at STEP the extra roll comes, hits, and the hunt ends
with db() as c:
    c.execute("UPDATE shiny_chains SET n = 19 WHERE user_id = 1")
r = Always(); poke = {"id": 7, "shiny": False, "front_sprite": "a"}
assert run(SH.encounter(1, "water", poke, rng=r)) == 20 and r.calls == 1 and poke["shiny"]
assert SH.chain(1) is None                                                         # over: the next one starts from 1
assert run(SH.encounter(1, "water", {"id": 7}, rng=Never())) == 1
# a shiny from elsewhere (the base roll, missions) ends the hunt too; no route: nothing counted
assert run(SH.encounter(1, "water", {"id": 7, "shiny": True})) == 2 and SH.chain(1) is None
assert run(SH.encounter(2, None, {"id": 7})) == 0 and SH.chain(2) is None
# bad-luck protection: the PITY-th encounter is always shiny, even with rolls that never hit; then a new chain
assert SH.odds(SH.PITY) == 1 and SH.odds(SH.PITY - 1) > 1
with db() as c:
    c.execute("UPDATE shiny_chains SET route = 'water', n = ? WHERE user_id = 1", (SH.PITY - 2,))
assert SH.chain(1)["pity"] == 2 and SH.chain(1)["next"] == 0
poke = {"id": 7, "shiny": False}
assert run(SH.encounter(1, "water", poke, rng=Never())) == SH.PITY - 1 and not poke["shiny"]
assert SH.chain(1)["pity"] == 1
poke = {"id": 7, "shiny": False}
assert run(SH.encounter(1, "water", poke, rng=Never())) == SH.PITY and poke["shiny"] and SH.chain(1) is None
with db() as c:                                      # a chain already past it (before the rule): the next one is shiny
    c.execute("UPDATE shiny_chains SET n = 1817 WHERE user_id = 1")
assert SH.chain(1)["pity"] == 1
poke = {"id": 7, "shiny": False}
assert run(SH.encounter(1, "water", poke, rng=Never())) == 1818 and poke["shiny"] and SH.chain(1) is None
print("chain ok")

# the beta testers' Shiny Charm (the Beta Tester title): one more roll on every wild Pokemon, with or without a route
with db() as c:
    c.execute("INSERT INTO cosmetics (user_id, key) VALUES (5, 'title:beta')")
assert SH.charm(5) and not SH.charm(1)
assert SH.chain(5) == {"route": None, "n": 0, "odds": SHINY_ODDS // 2, "next": SH.STEP, "pity": SH.PITY, "charm": True}
r = Always(); poke = {"id": 7, "shiny": False}
assert run(SH.encounter(5, None, poke, rng=r)) == 0 and r.calls == 1 and poke["shiny"]           # no route: still rolls
r = Always(); poke = {"id": 7, "shiny": False}
run(SH.encounter(1, None, poke, rng=r)); assert r.calls == 0 and not poke["shiny"]                # no charm: no roll
for _ in range(20):
    run(SH.encounter(5, "fire", {"id": 4}, rng=Never()))
assert SH.chain(5)["odds"] == round(SHINY_ODDS / 3) and SH.chain(5)["charm"]                      # chain roll + charm
run(SH.encounter(1, "fire", {"id": 4}, rng=Never())); assert SH.chain(1)["charm"] is False
print("charm ok")

from pokebot import point_zero as PZ
assert "shiny_chains" in PZ.WIPED
from pokebot import activity_api as API
assert API.shiny_chain_of is SH.chain
print("SHINY HUNT TESTS PASSED")
