"""Shiny odds per trainer (shiny.py): 1/8192, 1/4096 after beating a Champion, beta testers x1.25; no chains."""
import asyncio, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import shiny as S
from pokebot import gyms as G
from pokebot.config import SHINY_ODDS
LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

assert SHINY_ODDS == 8192 and S.CHAMPION_ODDS == 4096
assert S.odds(1) == 8192 and not S.champion(1)
region = G.current_region()
other = next(r for r in G.REGIONS if r != region)
for key in G.elite_keys(other):                          # another season's Champion: no buff (it resets each season)
    G.give_badge(1, key)
assert not S.champion(1) and S.odds(1) == 8192
for key in G.elite_keys(region):
    G.give_badge(1, key)
assert S.champion(1) and S.odds(1) == 4096
with db() as c:
    c.execute("INSERT INTO cosmetics (user_id, key) VALUES (2, 'title:beta')")
    c.execute("INSERT INTO cosmetics (user_id, key) VALUES (1, 'title:beta')")
assert S.odds(2) == 6554 and S.odds(1) == 3277

class Hit:
    def random(self): return 0.0
    def randint(self, a, b): return a
class Miss:
    def random(self): return 0.999
    def randint(self, a, b): return b
async def base(x): return {"front_shiny": "fs", "back_shiny": "bs"}
import pokebot.api as API
API.get_pokemon_base = base
p = run(S.top_up(3, {"id": 1, "shiny": False}, Hit()))
assert not p["shiny"]                                   # base odds: the base roll was all there is
p = run(S.top_up(1, {"id": 1, "shiny": False}, Hit()))
assert p["shiny"] and p["front_sprite"] == "fs"
assert not run(S.top_up(1, {"id": 1, "shiny": False}, Miss()))["shiny"]
assert S.roll(1, Hit()) and not S.roll(1, Miss())
assert not os.path.exists("../../pokebot/shiny_hunt.py")
src = open("../../pokebot/views/wild_battle.py").read()
assert "await top_up(uid, opp)" in src and "user_id=ctx.author.id" in src
print("SHINY TESTS PASSED")
