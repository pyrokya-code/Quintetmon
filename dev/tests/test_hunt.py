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

# ---- the hunt's shiny chain (Dec 18) ----------------------------------------------------------------------------------
from pokebot import shiny as S
assert (S.CHAIN_CAP, S.LEGEND_CHAIN_CAP, S.BETA_BOOST) == (500, 10, 1.25)
assert S.CHAIN_STEPS == {"common": 120, "uncommon": 80, "rare": 50, "very_rare": 30, "legendary": 10}
ch = lambda tier, n, uid=9: round(1 / S.chain_chance(uid, tier, n))
assert ch("common", 0) == 8192 and ch("common", 120) == 500 and ch("common", 999) == 500
assert ch("common", 60) == round(1 / ((1 / 8192 + 1 / 500) / 2))                # a straight line in between
assert ch("very_rare", 30) == 500 and ch("very_rare", 15) < ch("common", 15)     # rarer: climbs faster
assert ch("legendary", 0) == 8192 and ch("legendary", 5) == round(1 / ((1 / 8192 + 1 / 10) / 2)) and ch("legendary", 10) == 10
with db() as c:
    c.execute("INSERT INTO cosmetics (user_id, key) VALUES (8, 'title:beta')")
assert ch("common", 500, 8) == 400 and ch("legendary", 10, 8) == 8 and ch("common", 0, 8) == round(8192 / 1.25)
S_rolls = []
async def fake_top_up(uid, poke, rng=None, want=None):
    S_rolls.append(want)
    poke["shiny"] = bool(poke.get("make_shiny"))
    return poke
real_top_up = S.top_up
S.top_up = fake_top_up
H.set_hunt(1, 297)
H.set_hunt(1, 150)
assert H.chain(1, H.KEY) == 0
for _ in range(3):
    assert run(H.encounter(1, {"id": 297}, 297)) is True
assert H.chain(1, H.KEY) == 3 and H.chain(1, H.LEGEND_KEY) == 0
assert S_rolls == [S.chain_chance(1, "uncommon", n) for n in range(3)], S_rolls   # each one at the chain it was met at
assert run(H.encounter(1, {"id": 25}, 25)) is False and H.chain(1, H.KEY) == 3          # not the family: no count
assert run(H.encounter(1, {"id": 150}, 150)) is True and H.chain(1, H.LEGEND_KEY) == 1   # the legendary slot: its own
assert S_rolls[-1] == S.chain_chance(1, "legendary", 0)
assert run(H.encounter(1, {"id": 297, "make_shiny": True}, 297)) and H.chain(1, H.KEY) == 0   # a shiny: over
run(H.encounter(1, {"id": 297}, 297))
H.set_hunt(1, 297)                                               # the same species again: kept
assert H.chain(1, H.KEY) == 1
H.set_hunt(1, 25)                                                # another one in the slot: starts over
assert H.chain(1, H.KEY) == 0 and H.chain(1, H.LEGEND_KEY) == 1
run(H.encounter(1, {"id": 25}, 25))
H.set_hunt(1, 297)
assert H.chain(1, H.KEY) == 0
H.stop(1, 150)                                                   # stopping: starts over too
H.set_hunt(1, 150)
assert H.chain(1, H.LEGEND_KEY) == 0
assert run(H.odds_of(1, H.KEY, 297, 80)) == 500
from pokebot import activity_scene as SC                         # the battle's chain chip
assert SC._hunt_chain({"hunt_chain": 41, "hunt_odds": 205}) == {"n": 42, "odds": 205, "shiny": False}
assert SC._hunt_chain({"hunt_chain": 42, "hunt_odds": 198, "shiny": True}) == {"n": 42, "odds": 198, "shiny": True}
assert SC._hunt_chain({"id": 25}) is None
S.top_up = real_top_up
mon = {"id": 297}
async def no_base(x): return {}
import pokebot.api as API
API.get_pokemon_base, real_gpb = no_base, API.get_pokemon_base
run(H.encounter(1, mon, 297))
API.get_pokemon_base = real_gpb
assert mon["hunt_chain"] == 0 and mon["hunt_odds"] == round(1 / S.chain_chance(1, "uncommon", 0)), mon
S.top_up = fake_top_up
H.set_hunt(1, None)
with db() as c:
    assert not c.execute("SELECT 1 FROM user_settings WHERE user_id = 1 AND key LIKE 'hunt%'").fetchone()
S.top_up = real_top_up
src = open("../../pokebot/views/wild_battle.py").read()
assert "if not await hunt_encounter(uid, opp):" in src
print("chain ok")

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
assert st == 200 and out["hunt"] == [{"id": 297, "name": "Hariyama", "sprite": out["hunt"][0]["sprite"], "legend": False,
                                      "chain": 0, "odds": 8192}], out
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
