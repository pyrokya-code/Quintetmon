"""The Discord Activity's API (activity_api.py): sessions (none without login, dev login off by default), the trainer's
profile, party (with !set battle levels), Storage Box filters and pages, one Pokemon (only your own), badges, and the
sprite pass-through limited to PokeAPI's sprites."""
import asyncio, json, os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import activity_api as A
from pokebot.gyms import give_badge

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class Req:
    def __init__(self, session=None, query=None, match=None, body=None):
        self.headers = {"Authorization": f"Bearer {session}"} if session else {}
        self.query, self.match_info, self._body = query or {}, match or {}, body
    async def json(self): return self._body


def call(handler, **kw):
    r = run(handler(Req(**kw)))
    return r.status, (json.loads(r.text) if r.text else None)


IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, pvp_wins, pvp_losses) VALUES (80, 'Ari', 4321, 3, 1)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (81, 'Bo', 0)")
    rows = [(1, 25, "Pikachu", 50, 1, None, 0), (2, 297, "Hariyama", 100, 2, None, 0), (3, 94, "Gengar", 30, None, 1, 1),
            (4, 25, "Pikachu", 12, None, 2, 0), (5, 297, "Hariyama", 40, None, 3, 0)]
    for mid, pid, name, lvl, slot, box, shiny in rows:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, "
                  "exp, shiny, ability, is_hidden_ability, gender) VALUES (80,?,?,?,?,?,?,'Hardy',?,'{}',?,0,?,'Static',0,'M')",
                  (mid, pid, name, lvl, slot, box, IVS, json.dumps(["tackle"]), shiny))
    c.execute("UPDATE pokedex SET battle_level = 60 WHERE user_id = 80 AND id = 2")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, shiny, "
              "ability, is_hidden_ability, gender) VALUES (81, 9, 25, 'Pikachu', 5, 1, 'Hardy', ?, '{}', ?, 0, 0, 'Static', 0, 'M')",
              (IVS, json.dumps(["tackle"])))
give_badge(80, "brock")

# ---- sessions: nothing without one; the dev login is off unless WEB_DEV_LOGIN=1 ----
assert call(A.me)[0] == 401 and call(A.party, session="nope")[0] == 401
os.environ.pop("WEB_DEV_LOGIN", None)
assert call(A.dev_login, query={"user": "80"})[0] == 404
os.environ["WEB_DEV_LOGIN"] = "1"
status, data = call(A.dev_login, query={"user": "80"}); assert status == 200
ses = data["session"]
os.environ["WEB_DEV_LOGIN"] = "0"
assert call(A.token, body={})[0] == 400                                                # no code: refused
print("sessions ok")

# ---- profile ----
status, me = call(A.me, session=ses)
assert status == 200 and me["registered"] and me["name"] == "Ari" and me["coins"] == 4321
assert me["counts"] == {"party": 2, "box": 3, "species": 3} and me["badges"] == 1 and me["wild_ceiling"] == 64
assert me["pvp"] == {"wins": 3, "losses": 1} and me["rank"]["rating"] == 1000
print("profile ok")

# ---- party: real levels, with the !set battle level alongside ----
_, party = call(A.party, session=ses)
names = [(p["name"], p["level"], p["battle_level"]) for p in party["party"]]
assert names == [("Pikachu", 50, None), ("Hariyama", 100, 60)], names
assert party["party"][1]["stats"]["max_hp"] > 0 and party["party"][0]["moves"][0]["name"] == "Tackle"
print("party ok")

# ---- the box: filters, sort and pages ----
_, box = call(A.box, session=ses)
assert box["total"] == 3 and [i["name"] for i in box["items"]] == ["Gengar", "Pikachu", "Hariyama"]
_, shiny = call(A.box, session=ses, query={"q": "shiny"})
assert [i["name"] for i in shiny["items"]] == ["Gengar"] and shiny["items"][0]["sprite"].startswith("/api/sprite?u=")
_, by_level = call(A.box, session=ses, query={"q": "sort:level"})
assert [i["level"] for i in by_level["items"]] == [40, 30, 12]
_, page9 = call(A.box, session=ses, query={"page": "9"}); assert page9["page"] == 1 == page9["pages"]
print("box ok")

# ---- one Pokemon: only your own ----
status, mon = call(A.pokemon, session=ses, match={"id": "3"})
assert status == 200 and mon["name"] == "Gengar" and mon["box_slot"] == 1 and mon["shiny"]
assert call(A.pokemon, session=ses, match={"id": "9"})[0] == 404                       # Bo's Pikachu
assert call(A.pokemon, session=ses, match={"id": "abc"})[0] == 404
print("pokemon ok")

_, b = call(A.badges, session=ses)
assert [x["key"] for x in b["badges"] if x["won"]] == ["brock"] and len(b["badges"]) == 8
assert run(A.sprite(Req(query={"u": "https://evil.example/x.png"}))).status == 404
assert run(A.sprite(Req(query={"u": A.SPRITE_PREFIX + "../../x"}))).status == 404
print("ACTIVITY TESTS PASSED")
