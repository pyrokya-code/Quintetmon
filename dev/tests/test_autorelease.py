"""Auto-release (autorelease.py): a new wild catch that matches every condition the trainer turned on goes back at once;
shinies, legends and the first of a species never do."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import autorelease as AR
from pokebot import activity_api as A

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

UID = 1
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, ability) "
              "VALUES (1, 1, 16, 'pidgey', 5, 1, '{}', '{}', '[]', 'Keen Eye')")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves, ability, "
              "is_hidden_ability) VALUES (1, 2, 16, 'pidgey', 5, 1, '{}', '{}', '[]', 'big-pecks', 1)")

STATS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
def mon(pid=16, ivs=20, hidden=False, shiny=False, nature="Hardy", level=5):
    return {"id": pid, "name": "Pidgey", "species": "pidgey", "label": "Pidgey", "ivs": {s: ivs for s in STATS},
            "is_hidden_ability": hidden, "ability": "Big Pecks" if hidden else "Keen Eye", "shiny": shiny,
            "nature": nature, "level": level, "gender": "M"}
rel = lambda o, first=False: run(AR.should_release(UID, o, first))

# off by default; turning it on with no condition is refused (it would release everything)
assert AR.get(UID) == {"on": False, "rules": [], "query": ""}
assert not rel(mon())
assert AR.save(UID, True, [], "")["on"] is False
# 0x31 and no HA together: both must match
AR.save(UID, True, ["0iv", "noha", "nonsense"], "")
assert AR.get(UID) == {"on": True, "rules": ["0iv", "noha"], "query": ""}
assert rel(mon())                                   # no 31, no HA
assert not rel(mon(hidden=True))                    # has its HA
assert not rel(mon(ivs=31))                         # has 31s
# never: shinies, legends, the first of a species
assert not rel(mon(shiny=True)) and not rel(mon(pid=150)) and not rel(mon(), first=True)
# the extra filter in the Box's syntax joins the conditions
AR.save(UID, True, ["0iv"], "!nature:jolly lv<20")
assert rel(mon()) and not rel(mon(nature="Jolly")) and not rel(mon(level=30))
# "dup": only a species already in the party / box
AR.save(UID, True, ["dup"], "")
assert rel(mon(pid=16, ivs=31)) and not rel(mon(pid=19))
# why a catch was kept (one battle log line per reason)
kr = lambda o, first=False: run(AR.keep_reasons(UID, o, first))
AR.save(UID, True, ["0iv", "noha", "dup"], "lv<20")
assert kr(mon(shiny=True)) == ["Kept Pidgey: it's shiny."] and kr(mon(), first=True) == ["Kept Pidgey: the first of its species you've caught."]
o = mon(hidden=True, level=30); o["ivs"]["attack"] = o["ivs"]["speed"] = 31
assert kr(o) == ["Kept Pidgey: it has 2x31 (Atk, Spe).", "Kept Pidgey: it has its Hidden Ability.",
                 "Kept Pidgey: it doesn't match your extra filter."], kr(o)
assert kr(mon(pid=19)) == ["Kept Pidgey: you don't have its species in your party or box."]
# one of each species + ability is always kept, whatever the conditions
AR.save(UID, True, ["0iv"], "")
t = mon(); t["ability"] = "Tangled Feet"
assert not rel(t) and rel(mon())
assert kr(t) == ["Kept Pidgey: you don't have one with Tangled Feet in your party or box."], kr(t)
t["original_ability"] = "keen-eye"                  # the stored ability counts, spelled either way
assert rel(t)
# switched off: nothing
AR.save(UID, False, ["0iv"], "")
assert not rel(mon())
print("rules ok")

# ---- the API ----
class Req:
    def __init__(self, session, body=None, query=None):
        self.headers = {"Authorization": f"Bearer {session}"}
        self.query, self.match_info, self._body = query or {}, {}, body
    async def json(self): return self._body
ses = A.new_session(1, "Ash")
def call(handler, **kw):
    r = run(handler(Req(ses, **kw)))
    return r.status, json.loads(r.text)
st, out = call(A.set_autorelease, body={"on": True, "rules": [], "query": ""})
assert st == 400 and out["autorelease"]["on"] is False, out
st, out = call(A.set_autorelease, body={"on": True, "rules": ["0iv", "noha"], "query": "iv<100"})
assert st == 200 and out["autorelease"] == {"on": True, "rules": ["0iv", "noha"], "query": "iv<100"}, out
assert call(A.me)[1]["autorelease"]["on"] is True
# shinies and legends come in as favorites (so they can't be released by mistake)
from pokebot.ownership import add_pokemon
def full(pid, shiny=False):
    return {**mon(pid, shiny=shiny), "exp": 0, "moves": [], "evs": {s: 0 for s in STATS}, "tera_type": "Normal"}
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (2, 'Misty', 0)")
    ids = [add_pokemon(c, 2, full(16))[0], add_pokemon(c, 2, full(16, shiny=True))[0], add_pokemon(c, 2, full(150))[0]]
    favs = [c.execute("SELECT favorite FROM pokedex WHERE user_id = 2 AND id = ?", (i,)).fetchone()[0] for i in ids]
assert favs == [0, 1, 1], favs
print("auto favorites ok")
print("AUTORELEASE TESTS PASSED")
