"""The Pokedex: seen / caught species (dex_registry), the one-time import of every owned species at startup, the
Activity's Pokedex tab (/api/dex/all: every species with the trainer's mark, types, legendaries, regions) and the wild
battle box's Poke Ball (caught / new)."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import dex_registry as D

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
def own(uid, mid, pid, name):
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, "
                  "shiny, ability, is_hidden_ability, gender) VALUES (?,?,?,?,5,1,'Hardy',?,'{}','[]',0,0,'Static',0,'M')",
                  (uid, mid, pid, name, IVS))

# ---- the first start imports every owned species, once ----
own(50, 1, 25, "Pikachu"); own(51, 2, 94, "Gengar")
with db() as c:
    c.execute("DELETE FROM dex_entries")
init_db()
with db() as c:
    rows = {(r["user_id"], r["pokemon_id"], r["caught"]) for r in c.execute("SELECT * FROM dex_entries")}
assert rows == {(50, 25, 1), (51, 94, 1)}, rows
print("import ok")

# ---- seen / caught; a caught species stays caught after it's gone; one owned later counts too ----
D.mark_seen(50, 297); D.mark_seen(50, 25); D.mark_seen(50, 99999)
assert D.dex_state(50) == {25: True, 297: False}
D.mark_caught(50, 297)
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = 50")         # released
assert D.dex_state(50) == {25: True, 297: True} and D.has_caught(50, 297)
own(50, 3, 65, "Alakazam")                                     # a trade / market buy: owned now
assert D.has_caught(50, 65) and D.dex_state(50)[65] is True
assert not D.has_caught(50, 1) and D.region_of(906) == "paldea" and D.region_of(151) == "kanto"
print("registry ok")

# ---- the Activity's Pokedex tab ----
from pokebot import activity_api as A
async def names(): return [[1, "bulbasaur"], [25, "pikachu"], [65, "alakazam"], [297, "hariyama"], [150, "mewtwo"]]
async def types(): return {"Electric": [25], "Psychic": [65, 150]}
D.national_dex, D.type_lists = names, types
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (50, 'Dex', 0)")
sid = A.new_session(50, "Dex")
class Req:
    def __init__(self, query=None):
        self.headers, self.query, self.match_info = {"Authorization": f"Bearer {sid}"}, query or {}, {}
r = run(A.dex_all(Req()))
d = json.loads(r.text)
marks = {e[0]: e[2] for e in d["entries"]}
assert marks == {1: 0, 25: 2, 65: 2, 297: 2, 150: 0}, marks
names_sent = {e[0]: e[1] for e in d["entries"]}
assert names_sent[1] is None and names_sent[150] is None and names_sent[25] == "Pikachu"     # never seen: number only
assert d["caught"] == 3 and d["total"] == 5 and d["legendary"] == [] and d["types"]["Psychic"] == [65]
# a species' page: everything once caught, name / picture / types when seen, the number when never seen
from fakes import species
species(1, "bulbasaur", ["Grass", "Poison"], [45, 49, 49, 65, 65, 45])
D.mark_seen(50, 297)
with db() as c:
    c.execute("UPDATE dex_entries SET caught = 0 WHERE user_id = 50 AND pokemon_id = 297")
page = lambda q: json.loads(run(A.dex(Req({"q": q}))).text)
full, seen, hidden = page("pikachu"), page("hariyama"), page("bulbasaur")
assert full["dex"] == "caught" and "stats" in full and "abilities" in full
assert seen["dex"] == "seen" and seen["types"] == ["Fighting"] and "stats" not in seen and seen["name"] == "Hariyama"
assert hidden == {"found": True, "id": 1, "dex": None, "hidden": True}, hidden
assert d["regions"][0] == {"key": "kanto", "name": "Kanto", "from": 1, "to": 151} and "{id}" in d["sprite"]
print("dex tab ok")

# ---- the wild battle's box: a coloured ball when caught, grey when new; nothing in other battles ----
from pokebot.activity_scene import _dex_mark
from pokebot.views.wild_battle import BattleView
class Owner: id = 50
v = BattleView.__new__(BattleView); v.owner = Owner()
assert _dex_mark(v, {"id": 25}) == "caught" and _dex_mark(v, {"id": 1}) == "new"
class Other: owner = Owner()
assert _dex_mark(Other(), {"id": 25}) is None
print("battle mark ok")

# a form counts by its species' National Dex number (Alolan Raichu is 10100 in PokeAPI)
import asyncio as _a
import pokebot.api as _api
from pokebot import dex_registry as _D
async def _fake_base(name):
    return {"raichu": {"id": 26}}.get(name)
_real_base, _api.get_pokemon_base = _api.get_pokemon_base, _fake_base
_L = _a.new_event_loop()
assert _L.run_until_complete(_D.dex_number({"id": 25, "species": "pikachu"})) == 25
assert _L.run_until_complete(_D.dex_number({"id": 10100, "species": "raichu", "name": "Raichu"})) == 26
assert _L.run_until_complete(_D.dex_number({"id": 10998, "species": "nothing"})) is None
_api.get_pokemon_base = _real_base
print("form dex number ok")

# forms owned by trade / market / gift count through sync_owned, by the species number the cache knows
from pokebot.database import db as _db, disk_set as _ds
_ds("pokemon3:10100", {"id": 10100, "species": "raichu"}); _ds("pokemon3:raichu", {"id": 26, "species": "raichu"})
assert _D.species_number(10100) == 26 and _D.species_number(25) == 25 and _D.species_number(10999) is None
with _db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, shiny) "
              "VALUES (9191, 1, 10100, 'raichu-alola', 30, 1, '{}', '{}', '[]', 1)")
assert _D.dex_marks(9191).get(26) == (True, True)
assert _D.has_caught(9191, 10100) and _D.has_caught(9191, 26)
_D.mark_caught(9192, 10100); assert _D.dex_marks(9192).get(26) == (True, False)
print("owned forms ok")

print("DEX TESTS PASSED")
