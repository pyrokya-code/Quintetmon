"""Market requests (market_requests.py): the reward is held when posted, item requests fill in parts, a Pokemon
request takes one that has every asked-for trait (IVs at least, nature, ability, gender, shiny), the market's rules on
what can change hands, the tax to the lottery pool, refunds on cancel / expiry; the page's routes."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import market as M, market_requests as R
from pokebot.items import add_item, get_inventory

with db() as c:
    for uid, name in ((1, "Ash"), (2, "Gary"), (3, "Misty")):
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 100000)", (uid, name))


def coins(uid):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()[0]


def refused(fn, why=""):
    try:
        fn()
    except M.MarketError as e:
        return str(e)
    raise AssertionError(f"should be refused: {why}")


# ---- item requests: held at once, filled in parts by several trainers, the rest back on cancel ------------------------
assert refused(lambda: R.create_item_request(1, "quintetos-5", 1, 100))          # never traded
assert refused(lambda: R.create_item_request(1, "poke-ball", 1, 100))            # quick-sell balls aren't on the market
assert refused(lambda: R.create_item_request(1, "leftovers", 0, 100))
assert refused(lambda: R.create_item_request(1, "leftovers", 1, 0))
assert refused(lambda: R.create_item_request(1, "leftovers", 99, 10_000))       # 990,000: more than Ash has
rid = R.create_item_request(1, "leftovers", 3, 2000, now=1000)
assert coins(1) == 94000                                                          # 3 x 2,000 held
assert [r["id"] for r in R.requests(exclude_user=2, now=1001)] == [rid] and not R.requests(exclude_user=1, now=1001)
with db() as c:
    add_item(c, 2, "leftovers", 2); add_item(c, 3, "leftovers", 5)
assert "own" in refused(lambda: R.fill_item(1, rid, 1, now=1001))
assert refused(lambda: R.fill_item(2, rid, 3, now=1001))                          # Gary has only 2
pool0 = M.pool()
done = R.fill_item(2, rid, 2, now=1002)
assert done == {"slug": "leftovers", "quantity": 2, "total": 4000, "tax": 200, "requester_id": 1}, done
assert coins(2) == 103800 and get_inventory(1).get("leftovers") == 2 and "leftovers" not in get_inventory(2)
assert M.pool() == pool0 + 200
assert R.requests(user_id=1, now=1003)[0]["filled"] == 2
assert "1 more" in refused(lambda: R.fill_item(3, rid, 2, now=1003))
R.fill_item(3, rid, 1, now=1003)
assert not R.requests(now=1004) and coins(3) == 101900 and coins(1) == 94000      # filled: gone, nothing to refund
rid = R.create_item_request(1, "life-orb", 4, 500, now=1100)
R.fill_item(3, rid, 1, now=1101) if get_inventory(3).get("life-orb") else None
assert R.cancel(1, rid) == 2000 and coins(1) == 94000
assert refused(lambda: R.cancel(1, rid)) and refused(lambda: R.cancel(2, 999))
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM market_sales WHERE listing_id IS NULL").fetchone()[0] == 2
# expiry gives back what is left
rid = R.create_item_request(1, "charcoal", 2, 300, now=2000)
assert coins(1) == 93400
assert R.expire(now=2000 + R.REQUEST_HOURS * 3600) == 1 and coins(1) == 94000
assert refused(lambda: R.fill_item(2, rid, 1, now=2000 + R.REQUEST_HOURS * 3600))
# at most MAX_OPEN open at once
ids = [R.create_item_request(1, "charcoal", 1, 1, now=3000) for _ in range(R.MAX_OPEN)]
assert "at most" in refused(lambda: R.create_item_request(1, "charcoal", 1, 1, now=3000))
for i in ids:
    R.cancel(1, i)
assert coins(1) == 94000
print("item requests ok")

# ---- Pokemon requests: the traits are checked against the species, then against the delivered Pokemon ---------------
BASE = {"id": 25, "name": "pikachu", "std_abilities": ["Static"], "hidden_abilities": ["Lightning Rod"]}
assert "ability" in refused(lambda: R.create_pokemon_request(1, BASE, {"ability": "Levitate"}, 100))
assert refused(lambda: R.create_pokemon_request(1, BASE, {"ivs": {"speed": 32}}, 100))
assert refused(lambda: R.create_pokemon_request(1, BASE, {"nature": "Grumpy"}, 100))
assert refused(lambda: R.create_pokemon_request(1, BASE, {"gender": "X"}, 100))
assert refused(lambda: R.create_pokemon_request(1, {"id": 90001, "name": "zuper-ampharos"}, {}, 100))
wants = {"ivs": {"hp": 31, "speed": 31, "attack": 0}, "nature": "timid", "ability": "lightning rod", "gender": "f"}
rid = R.create_pokemon_request(1, BASE, wants, 50_000, now=4000)
req = R.requests(user_id=1, now=4001)[0]
assert req["wants"] == {"ivs": {"hp": 31, "speed": 31}, "nature": "Timid", "ability": "Lightning Rod", "hidden": True,
                        "gender": "F"}, req["wants"]
assert coins(1) == 44000
IV = lambda **kw: json.dumps({**{k: 20 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}, **kw})
with db() as c:
    rows = [  # id, pokemon_id, ivs, nature, ability, gender, slot, box, favorite, no_breed, held
        (201, 25, IV(hp=31, speed=31), "Timid", "lightning-rod", "F", 1, None, 0, 0, "light-ball"),   # fits (party)
        (202, 25, IV(hp=31, speed=30), "Timid", "Lightning Rod", "F", None, 1, 0, 0, None),          # speed 30
        (203, 25, IV(hp=31, speed=31), "Modest", "Lightning Rod", "F", None, 2, 0, 0, None),         # nature
        (204, 25, IV(hp=31, speed=31), "Timid", "Static", "F", None, 3, 0, 0, None),                 # ability
        (205, 25, IV(hp=31, speed=31), "Timid", "Lightning Rod", "M", None, 4, 0, 0, None),          # gender
        (206, 25, IV(hp=31, speed=31), "Timid", "Lightning Rod", "F", None, 5, 1, 0, None),          # fits, favorite
        (207, 25, IV(hp=31, speed=31), "Timid", "Lightning Rod", "F", None, 6, 0, 1, None),          # fits, reward mon
        (208, 26, IV(hp=31, speed=31), "Timid", "Lightning Rod", "F", None, 7, 0, 0, None),          # Raichu
        (209, 25, IV(hp=31, speed=31, attack=31), "Timid", "Lightning Rod", "F", None, 8, 0, 0, None),  # fits (box)
    ]
    for (i, dex, ivs, nat, ab, g, slot, box, fav, nb, held) in rows:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, ivs, evs, moves, nature, "
                  "ability, gender, favorite, no_breed, held_item) VALUES (2, ?, ?, ?, 50, ?, ?, ?, '{}', '[\"tackle\"]', ?, ?, ?, ?, ?, ?)",
                  (i, dex, "raichu" if dex == 26 else "pikachu", slot, box, ivs, nat, ab, g, fav, nb, held))
found = {r["id"]: why for r, why in R.candidates(2, rid, now=4002)}
assert set(found) == {201, 206, 207, 209}, found
assert found[201] is None and found[209] is None and "Favorites" in found[206] and "Reward" in found[207]
assert "own" in refused(lambda: R.fill_pokemon(1, rid, 201, now=4002))
assert "asks for" in refused(lambda: R.fill_pokemon(2, rid, 202, now=4002))
assert "Favorites" in refused(lambda: R.fill_pokemon(2, rid, 206, now=4002))
assert "last Pokemon" in refused(lambda: R.fill_pokemon(2, rid, 201, now=4002))   # Gary's only party member
assert "isn't yours" in refused(lambda: R.fill_pokemon(3, rid, 209, now=4002))
before = coins(2)
done = R.fill_pokemon(2, rid, 209, now=4003)
assert done == {"name": "pikachu", "total": 50000, "tax": 2500, "requester_id": 1}, done
assert coins(2) == before + 47500
with db() as c:
    got = c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND pokemon_name = 'pikachu'").fetchone()
    assert got and got["box_slot"] is not None and got["nature"] == "Timid" and json.loads(got["ivs"])["attack"] == 31
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 2 AND id = 209").fetchone()[0] == 0
assert not R.requests(now=4004) and refused(lambda: R.fill_pokemon(2, rid, 201, now=4004))
# a delivered party Pokemon leaves its held item with the giver
rid = R.create_pokemon_request(3, BASE, {"ivs": {"hp": 31}}, 1000, now=5000)
with db() as c:
    c.execute("UPDATE pokedex SET slot = 2, box_slot = NULL WHERE user_id = 2 AND id = 202")
R.fill_pokemon(2, rid, 201, now=5001)
assert get_inventory(2).get("light-ball") == 1
with db() as c:
    got = c.execute("SELECT held_item FROM pokedex WHERE user_id = 3 AND pokemon_name = 'pikachu'").fetchone()
    assert got and got["held_item"] is None
    assert c.execute("SELECT slot FROM pokedex WHERE user_id = 2 AND id = 202").fetchone()[0] == 1   # the gap closed
# no traits at all: any of the species
rid = R.create_pokemon_request(3, BASE, {}, 10, now=6000)
assert {r["id"] for r, _ in R.candidates(2, rid, now=6001)} >= {202, 203, 204, 205}
R.cancel(3, rid)
print("pokemon requests ok")

# ---- the page: /api/market carries the requests, the POST actions answer in the player's language -------------------
from pokebot import activity_api as A


class Req:
    def __init__(self, uid, query=None, body=None, what=None):
        self.uid, self.query, self._body, self.match_info = uid, query or {}, body or {}, {"what": what}
        self.headers = {}

    async def json(self):
        return self._body


async def call(handler, uid, **kw):
    real = A.session_user
    A.session_user = lambda request: request.uid
    try:
        res = await handler(Req(uid, **kw))
    finally:
        A.session_user = real
    return res.status, json.loads(res.text)

st, data = asyncio.run(call(A.market_view, 2))
assert st == 200 and data["request_hours"] == R.REQUEST_HOURS and data["request_max"] == R.MAX_OPEN
assert any(i["slug"] == "leftovers" for i in data["request_items"]) and not any(i["slug"] == "poke-ball" for i in data["request_items"])
st, res = asyncio.run(call(A.market_act, 2, what="request_item", body={"item": "choice-scarf", "qty": 2, "reward": 700}))
assert st == 200 and res["ok"], res
st, data = asyncio.run(call(A.market_view, 3))
mine = [r for r in data["requests"] if r["kind"] == "item" and r["item"]["slug"] == "choice-scarf"]
assert mine and mine[0]["reward"] == 700 and mine[0]["quantity"] == 2 and mine[0]["requester"] == "Gary"
st, res = asyncio.run(call(A.market_act, 3, what="fill_item", body={"request": mine[0]["id"], "qty": 1}))
assert st == 400 and not res.get("ok") and res["messages"], res                     # Misty has no Choice Scarf
st, res = asyncio.run(call(A.market_act, 2, what="cancel_request", body={"request": mine[0]["id"]}))
assert st == 200 and "1,400" in res["messages"][0], res
print("api ok")
