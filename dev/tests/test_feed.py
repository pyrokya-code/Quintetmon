"""Home's global feed (feed.py): legendary / shiny catches, shiny hatches, new Champions, epic / legendary titles."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import feed as F, titles as T, elite as E
from pokebot import activity_api as A

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0), (2, 'Misty', 0)")

# ---- what goes in -----------------------------------------------------------------------------------------------------
F.caught(1, {"species": "rattata", "shiny": False, "is_legendary": False}, 19)         # a plain one: nothing
F.caught(1, {"species": "rayquaza", "shiny": False, "is_legendary": True}, 384, mon={"name": "Rayquaza", "ivs": {"hp": 31}})
F.caught(2, {"species": "pikachu", "shiny": True, "is_legendary": False}, 25)
F.hatched(2, {"species": "eevee", "id": 133, "shiny": False})                          # not shiny: nothing
F.hatched(2, {"species": "eevee", "id": 133, "shiny": True})
F.titles(1, ["kanto-ace"])                                                             # epic: in
common = next(k for k, t in T.TITLES.items() if t["tier"] == "common")
F.titles(1, [common])                                                                  # common: out
lines = F.recent(viewer=1)
assert [l["kind"] for l in lines] == ["title", "hatch", "catch", "catch"], lines
title, hatch, shiny, ray = lines
assert ray["species"] == "Rayquaza" and ray["legendary"] and not ray["shiny"] and ray["who"] == "Ash" and ray["me"]
assert "384.png" in ray["sprite"] and "shiny/25.png" in shiny["sprite"] and shiny["who"] == "Misty" and not shiny["me"]
assert hatch["shiny"] and hatch["species"] == "Eevee" and title["title"]["key"] == "kanto-ace"
assert ray["mon"]["ivs"]["hp"] == 31 and "mon" not in shiny            # a tap opens the snapshot (none: not tappable)
assert F.worth({"shiny": True}) and F.worth({"is_legendary": True}) and not F.worth({})
print("posts ok")

# ---- the Elite Four's Champion, titles unlocked by check() ------------------------------------------------------------
from pokebot.gyms import elite_keys; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
ELITE_KEYS = elite_keys("kanto")
E.start(2, False, [])
for k in ELITE_KEYS:
    E.won_member(2, k, [])
assert F.recent()[0]["kind"] == "champion" and F.recent()[0]["who"] == "Misty" and not F.recent()[0]["rematch"]
T.stats = lambda uid: {"badges:kanto": 8}                            # Kanto Ace's rule met
assert "kanto-ace" in T.check(2)
assert F.recent()[0]["kind"] == "title" and F.recent()[0]["who"] == "Misty"
print("hooks ok")

# ---- only the newest KEEP stay; the API ---------------------------------------------------------------------------------
for n in range(F.KEEP + 20):
    F.post(1, "champion")
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM feed").fetchone()[0] == F.KEEP
class Req:
    def __init__(self, session):
        self.headers = {"Authorization": f"Bearer {session}"}
        self.query, self.match_info = {}, {}
r = asyncio.new_event_loop().run_until_complete(A.feed_view(Req(A.new_session(1, "Ash"))))
body = json.loads(r.text)
assert len(body["lines"]) == F.SHOWN and body["lines"][0]["me"] and "user_id" not in body["lines"][0]
print("FEED TESTS PASSED")
