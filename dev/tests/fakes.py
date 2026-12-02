"""Fake PokeAPI data + fake Discord objects so the bot can run end to end offline."""
import asyncio, os, sys, json
import os as _os; _here = _os.path.dirname(_os.path.abspath(__file__)); sys.path.insert(0, _os.path.join(_here, "..", "stubs")); sys.path.insert(0, _os.path.join(_here, "..", ".."))
os.environ.setdefault("NEW_ACCOUNT_DAYS", "0")      # test trainers are brand new: no new-account rule (test_security sets it)
os.environ["BOT_WORKER"] = "0"                       # ranked bot battles in a thread (no worker process in the tests)
os.environ["POKEMON_DB"] = _os.path.join(__import__("tempfile").gettempdir(), "test_pokebot.db")
if os.path.exists(_os.path.join(__import__("tempfile").gettempdir(), "test_pokebot.db")): os.remove(_os.path.join(__import__("tempfile").gettempdir(), "test_pokebot.db"))

from pokebot import api
from pokebot.movedata import make_move

def species(id_, name, types, stats, ev=None, abil=("Overgrow",), base_exp=170):
    keys = ["hp","attack","defense","special-attack","special-defense","speed"]
    api.POKEMON_CACHE[name] = {
        "id": id_, "name": name, "species": name, "types": types, "weight": 100, "base_exp": base_exp,
        "stats": dict(zip(keys, stats)), "ev_yield": ev or {}, "front": None, "back": None, "front_shiny": None,
        "back_shiny": None, "levelup": {"tackle": 1, "ember": 1}, "other": [], "std_abilities": list(abil), "hidden_abilities": []}
    api.POKEMON_CACHE[str(id_)] = api.POKEMON_CACHE[name]
    api.SPECIES_CACHE[name] = {"capture_rate": 100, "legendary": False, "growth": "medium", "evolution_chain": None,
                               "base_stage": True, "gender_rate": 4, "evolves_from": None, "name": name}

species(25, "pikachu", ["Electric"], [35,55,40,50,50,90], abil=("Static","Lightning Rod"))
species(297, "hariyama", ["Fighting"], [144,120,60,40,60,50], ev={"hp": 3})
species(94, "gengar", ["Ghost","Poison"], [60,65,60,130,75,110], ev={"special-attack": 3})
species(65, "alakazam", ["Psychic"], [55,50,45,135,95,120], ev={"special-attack": 3})
for slug, typ, power in (("tackle","Normal",40), ("ember","Fire",40), ("thunderbolt","Electric",90)):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.title(), power=power, type=typ, **{"class": "special" if slug!="tackle" else "physical"})

class Obj:
    def __init__(self, **kw): self.__dict__.update(kw)
class FakeResponse:
    async def defer(self, **k): pass
    async def send_message(self, *a, **k): self.sent = (a, k)
class FakeFollowup:
    def __init__(self): self.sent = []
    async def send(self, *a, **k): self.sent.append((a, k))
class FakeInteraction:
    _n = 0
    def __init__(self, user):
        FakeInteraction._n += 1
        self.id, self.user, self.data = FakeInteraction._n, user, {}
        self.response, self.followup = FakeResponse(), FakeFollowup()
        self.edits = []
    async def edit_original_response(self, **k): self.edits.append(k)
    async def delete_original_response(self): pass
    async def original_response(self): return None


# The battle pass runs on the real clock (Argentina opens 2026-12-01): the tests move every season 20 years ahead, so
# a catch or a win in another test doesn't move pass missions. test_battlepass passes its own times (from SEASONS).
import pokebot.battlepass as _bp
_LATER = 20 * 365 * 86400
_bp.SEASONS = tuple({**s, **{k: s[k] + _LATER for k in ("open", "start", "end") if k in s}} for s in _bp.SEASONS)
