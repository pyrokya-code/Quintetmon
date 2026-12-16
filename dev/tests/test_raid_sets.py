"""5-star raid bosses come with competitive sets (data/raid_sets.json): no healing, spread attacks where they keep the
power, the set's nature and EVs, every IV at 31, no item. A catch keeps the moves; the rest is rolled as usual."""
import asyncio, json, os
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot import raids as R
import pokebot.builder as B

def run(c): return asyncio.new_event_loop().run_until_complete(c)

path = os.path.join(os.path.dirname(R.__file__), "data", "raid_sets.json")
sets = json.load(open(path))["sets"]
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
assert set(map(int, sets)) == ALL_LEGENDARY_MYTHICAL_SET - R.RAID_NO_BABIES      # every raid legendary, no babies
HEAL = {"recover", "roost", "slack-off", "soft-boiled", "moonlight", "synthesis", "morning-sun", "wish", "rest",
        "strength-sap", "shore-up", "milk-drink", "giga-drain", "drain-punch", "horn-leech", "leech-seed", "protect",
        "draining-kiss", "leech-life", "substitute", "belly-drum", "pain-split", "perish-song", "explosion"}
STALL = {"protect", "detect", "endure", "kings-shield", "spiky-shield", "baneful-bunker", "obstruct", "silk-trap",
         "burning-bulwark", "quick-guard", "wide-guard", "mat-block", "crafty-shield", "max-guard"}
for dex, s in sets.items():
    assert not STALL & set(s["moves"]), (dex, s["moves"])
    assert 1 <= len(s["moves"]) <= 4 and len(set(s["moves"])) == len(s["moves"]), (dex, s)
    assert not HEAL & set(s["moves"]), (dex, s["moves"])
    assert sum(s["evs"].values()) <= 510 and all(0 <= v <= 252 for v in s["evs"].values()), dex
    assert s["nature"] and s["ability"], dex
# spread attacks replace single-target ones that keep the power
assert "heat-wave" in sets["485"]["moves"]                 # Heatran
assert "discharge" in sets["785"]["moves"]                 # Tapu Koko
assert "regieleki" not in json.dumps(sets["894"]["moves"]) and "reflect" not in sets["894"]["moves"]   # attacks, not screens
print("sets ok")

seen = []
async def fake_build(key, **kw):
    seen.append(kw)
    return {"name": "X", "moves": [], "types": ["Normal"], "max_hp": 100, "current_hp": 100}
async def fake_forms(p): return None
B.build_pokemon, B.attach_forms = fake_build, fake_forms
floor = {"dex": 485, "tier": "rare", "level": 100, "tera": "Rock"}
boss = run(R.build_floor_boss(floor, 5))
kw = seen[-1]
assert kw["moves"] == sets["485"]["moves"] and kw["nature"] == sets["485"]["nature"] and kw["evs"] == sets["485"]["evs"]
assert kw["ivs"] == {k: 31 for k in R.STAT_KEYS} and "held_item" not in kw and boss["tera_type"] == "Rock"
run(R.build_floor_boss(floor, 4))
assert "moves" not in seen[-1] and seen[-1]["no_stall"]   # 4 stars and lower: its own moves, no Protect-like ones
print("RAID SET TESTS PASSED")

# ---- each floor plays as its own stars: floor 1 a 1-star raid ... floor 5 (the legendary) a 5-star one ----
raid = {"window": 1, "stars": 5, "floors": [{"dex": 10 + i, "tier": "x", "level": 90, "tera": "Fire", "stars": i + 1}
                                            for i in range(5)]}
g = R.Group(1, "A", raid)
for i in range(5):
    g.floor = i
    assert g.floor_stars == i + 1
del raid["floors"][0]["stars"]
g.floor = 0
assert g.floor_stars == 1                                   # a raid stored before floors had stars
print("FLOOR STARS OK")

# ---- no baby legendaries (Type: Null, Cosmog, Cosmoem, Poipole, Meltan, Kubfu) as a raid's legendary ----
import random as _random
async def any_base(dex): return {"id": dex}
import pokebot.api as A
A.get_pokemon_base = any_base
picked = {run(R._species_of_tier("legendary", _random.Random(i))) for i in range(600)}
assert picked and not picked & R.RAID_NO_BABIES and 150 in picked
print("NO BABIES OK")

# raid floors are the line's last evolution (raids.final_stage, Dec 16): Pidgey / Pidgeotto -> Pidgeot, Eevee -> one
# of its evolutions, a species that doesn't evolve stays
import pokebot.api as _api
def _n(i, *kids):
    return {"species": {"url": f"https://pokeapi.co/api/v2/pokemon-species/{i}/"}, "evolves_to": list(kids)}
_CH = {"pidgey": _n(16, _n(17, _n(18))), "eevee": _n(133, _n(134), _n(135), _n(136))}
async def _chain(url):
    return _CH.get(url)
_old_chain = _api.get_evolution_chain
_api.get_evolution_chain = _chain
try:
    assert run(R.final_stage(16, {"evolution_chain": "pidgey"})) == 18
    assert run(R.final_stage(17, {"evolution_chain": "pidgey"})) == 18
    assert run(R.final_stage(18, {"evolution_chain": "pidgey"})) == 18
    assert {run(R.final_stage(133, {"evolution_chain": "eevee"}, _random.Random(i))) for i in range(40)} == {134, 135, 136}
    assert run(R.final_stage(128, {"evolution_chain": None})) == 128
finally:
    _api.get_evolution_chain = _old_chain
print("raid final stage ok")
