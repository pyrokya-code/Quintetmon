"""Species hunt (hunt.py): a caught species, picked more often when its rarity tier comes up on a route that has it."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import hunt as H, wild as W
from pokebot import activity_api as A

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0)")
    c.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught) VALUES (1, 297, 1), (1, 94, 0), (1, 150, 1), (1, 25, 1), (1, 144, 1)")

# ---- choosing ---------------------------------------------------------------------------------------------------------
assert H.get(1) == []
for dex in (94, 65):                                             # only seen / never seen: no
    try:
        H.set_hunt(1, dex)
        raise AssertionError("hunted")
    except H.HuntError as e:
        assert str(e) == "Catch that species first to hunt it."
H.set_hunt(1, 297)
assert H.get(1) == [297]
H.set_hunt(1, 297)                                               # again: still one
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM user_settings WHERE user_id = 1 AND key = 'hunt'").fetchone()[0] == 1
# a legendary takes its own slot: one normal and one legendary hunt at a time; each replaces only its own slot
H.set_hunt(1, 150)
assert H.get(1) == [297, 150] and H.slot_of(150) == "hunt_legend"
H.set_hunt(1, 25)
assert H.get(1) == [25, 150]
H.set_hunt(1, 144)
assert H.get(1) == [25, 144]
H.stop(1, 25)
assert H.get(1) == [144]
H.stop(1, 150)                                                   # not the hunted legend: nothing changes
assert H.get(1) == [144]
H.set_hunt(1, 297)
H.set_hunt(1, None)                                              # no id: both stop
assert H.get(1) == []
print("choosing ok")

# ---- exploring --------------------------------------------------------------------------------------------------------
pool = [25, 297, 94, 65]                                         # (all the same tier in the test data)
async def the_pool(route): return list(pool)
W.route_pool = the_pool
NAMES = {25: "pikachu", 297: "hariyama", 94: "gengar", 65: "alakazam"}
_get_species = W.get_species
async def species_by_id(key): return await _get_species(NAMES.get(key, key))
W.get_species = species_by_id                                   # (the real one takes a number too)
assert {W.rarity_of(i, run(W.get_species(i))) for i in NAMES} == {"uncommon"}
UNC = {"common": 0, "uncommon": 1, "rare": 0, "very_rare": 0, "legendary": 0}   # (the test species' tier)
H.HUNT_CHANCE = 1.0
assert all(run(W.generate_wild(hunt=297, weights=UNC))["id"] == 297 for _ in range(10))
H.HUNT_CHANCE = 0.0
assert len({run(W.generate_wild(hunt=297, weights=UNC))["id"] for _ in range(40)}) > 1
H.HUNT_CHANCE = 1.0
pool = [25, 94, 65]                                              # not on this route: nothing changes
assert all(run(W.generate_wild(hunt=297, weights=UNC))["id"] != 297 for _ in range(10))
pool = [25, 297, 94, 65]
real = W.rarity_of
W.rarity_of = lambda i, sp: "rare" if i == 297 else real(i, sp)  # another tier than the one rolled: nothing
assert all(run(W.generate_wild(hunt=297, weights=UNC))["id"] != 297
           for _ in range(10))
W.rarity_of = real
# two hunts: a normal family and a legendary one, each picked when its own tier comes up
species(150, "mewtwo", ["Psychic"], [106, 110, 90, 154, 90, 130])            # (a legend for the test data)
NAMES[150] = "mewtwo"
pool = [25, 297, 94, 65, 150]
LEG = {"common": 0, "uncommon": 0, "rare": 0, "very_rare": 0, "legendary": 1}
assert all(run(W.generate_wild(hunt=[297, 150], weights=UNC))["id"] == 297 for _ in range(10))
assert all(run(W.generate_wild(hunt=[297, 150], weights=LEG))["id"] == 150 for _ in range(5))
H.HUNT_CHANCE, H.LEGEND_HUNT_CHANCE = 0.0, 1.0                   # the legendary slot has its own chance
assert all(run(W.generate_wild(hunt=[297, 150], weights=LEG))["id"] == 150 for _ in range(5))
H.HUNT_CHANCE, H.LEGEND_HUNT_CHANCE = 1.0, 0.0
assert all(run(W.generate_wild(hunt=[297, 150], weights=UNC))["id"] == 297 for _ in range(10))
H.HUNT_CHANCE, H.LEGEND_HUNT_CHANCE = 1.0, 0.5
assert all(run(W.generate_wild(hunt=[], weights=UNC))["id"] != 150 for _ in range(10))
pool = [25, 297, 94, 65]
# the family: every stage counts, each in its own tier (Pidgey common, Pidgeot very rare)
U = "https://pokeapi.co/api/v2/pokemon-species/{}/"
FAMILY = {"species": {"name": "pidgey", "url": U.format(16)}, "evolves_to": [
    {"species": {"name": "pidgeotto", "url": U.format(17)}, "evolves_to": [
        {"species": {"name": "pidgeot", "url": U.format(18)}, "evolves_to": []}]}]}
assert sorted(W.chain_ids(FAMILY)) == [16, 17, 18]
real_sp, real_chain = W.get_species, W.get_evolution_chain
async def fam_species(key): return {"capture_rate": {16: 255, 17: 120, 18: 45}.get(key, 120), "evolution_chain": "fam"}
async def fam_chain(url): return FAMILY if url == "fam" else None
W.get_species, W.get_evolution_chain = fam_species, fam_chain
pool = [16, 17, 18, 25]
tiers = run(W.hunt_by_tier(16, pool))
assert tiers == {"common": [16], "uncommon": [17], "very_rare": [18]}, tiers
assert run(W.hunt_by_tier(16, [17, 25])) == {"uncommon": [17]}                 # Pidgey not here: Pidgeotto still is
assert run(W.hunt_by_tier(16, [25])) == {}
W.get_species, W.get_evolution_chain = real_sp, real_chain
H.HUNT_CHANCE = 0.25
assert H.LEGEND_HUNT_CHANCE == 0.5
print("family ok")
# mission lines work like a hunt inside the rolled tier, and stack with it (missions.MISSION_CHANCE)
from pokebot import missions as MS
pool = [25, 297, 94, 65]
async def lines_94(p): return [i for i in [94] if i in p]
H.HUNT_CHANCE, MS.MISSION_CHANCE = 0.0, 1.0
assert all(run(W.generate_wild(missions=lines_94, weights=UNC))["id"] == 94 for _ in range(10))
MS.MISSION_CHANCE = 0.0
assert len({run(W.generate_wild(missions=lines_94, weights=UNC))["id"] for _ in range(40)}) > 1
H.HUNT_CHANCE, MS.MISSION_CHANCE = 0.5, 0.5                      # 50% hunt + 50% mission: always one of the two
seen = {run(W.generate_wild(hunt=297, missions=lines_94, weights=UNC))["id"] for _ in range(60)}
assert seen == {297, 94}, seen
async def lines_297(p): return [297]
assert all(run(W.generate_wild(hunt=297, missions=lines_297, weights=UNC))["id"] == 297 for _ in range(20))   # same: adds up
MS.MISSION_CHANCE = 1.0
W.rarity_of = lambda i, sp: "rare" if i == 94 else real(i, sp)  # its tier isn't the one rolled: nothing
assert all(run(W.generate_wild(missions=lines_94, weights=UNC))["id"] != 94 for _ in range(10))
W.rarity_of = real
H.HUNT_CHANCE, MS.MISSION_CHANCE = 0.25, 0.25
print("missions ok")
print("exploring ok")

# ---- the API ----------------------------------------------------------------------------------------------------------
class Req:
    def __init__(self, session, body=None, query=None):
        self.headers = {"Authorization": f"Bearer {session}"}
        self.query, self.match_info, self._body = query or {}, {}, body
    async def json(self): return self._body
ses = A.new_session(1, "Ash")
def call(handler, **kw):
    r = run(handler(Req(ses, **kw)))
    return r.status, json.loads(r.text)
st, out = call(A.set_hunt, body={"id": 297})
assert st == 200 and out["hunt"] == [{"id": 297, "name": "Hariyama", "sprite": out["hunt"][0]["sprite"], "legend": False}], out
st, out = call(A.set_hunt, body={"id": 94})
assert st == 400 and out["messages"] == ["Primero atrapá esa especie para poder cazarla."], out
assert H.get(1) == [297]
st, out = call(A.dex, query={"q": "hariyama"})
assert out["hunting"] is True and out["hunt_legend"] is False, out
st, out = call(A.set_hunt, body={"id": 150})
assert st == 200 and [(h["id"], h["legend"]) for h in out["hunt"]] == [(297, False), (150, True)], out
st, out = call(A.set_hunt, body={"stop": 297})
assert st == 200 and [h["id"] for h in out["hunt"]] == [150] and H.get(1) == [150]
st, out = call(A.set_hunt, body={"id": None})
assert st == 200 and out["hunt"] == [] and H.get(1) == []
print("HUNT TESTS PASSED")
