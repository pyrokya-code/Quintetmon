"""Two devices (or a double tap) sending the same request at once: the unfuse that gave the partner back twice, the
starter given twice, and the Activity's requests that change something running one at a time per player."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import ownership
from pokebot import activity_api as A

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)
IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})

# ---- unfusing twice from the same (stale) row: the partner comes back once ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (60, 'Fu', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, shiny, "
              "ability, is_hidden_ability, gender, form, fused_with) VALUES (60, 99, 646, 'Kyurem', 70, 1, 'Hardy', ?, '{}', "
              "'[]', 0, 0, 'Pressure', 0, NULL, 'white', ?)",
              (IVS, json.dumps({"pokemon_id": 643, "pokemon_name": "Reshiram", "level": 70, "nature": "Hardy", "ivs": IVS,
                                "evs": "{}", "moves": "[]", "exp": 0, "shiny": 0, "ability": "Turboblaze",
                                "is_hidden_ability": 0})))
    stale = c.execute("SELECT * FROM pokedex WHERE user_id = 60 AND id = 99").fetchone()
with db() as c:
    assert ownership.release_partner(c, 60, stale) == "Reshiram"
with db() as c:
    assert ownership.release_partner(c, 60, stale) is None           # the second one (read before the first) gets nothing
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 60 AND pokemon_name = 'Reshiram'").fetchone()[0] == 1

# ---- !starter twice at once: one starter ----
from pokebot.cmds import trainer as T
from pokebot.activity_actions import CapturedCtx
async def slow_build(slug, **kw):
    await asyncio.sleep(0.01)                                        # both pass the first check meanwhile
    return {"id": 1, "name": "Bulbasaur", "shiny": False, "nature": "Hardy", "front_sprite": None, "types": ["Grass"],
            "max_hp": 20, "level": 5, "ivs": {}, "evs": {}, "moves": [], "ability": "Overgrow", "is_hidden_ability": False}
T.build_pokemon = slow_build
added = []
T.add_pokemon = lambda conn, uid, p, **kw: added.append(uid) or conn.execute(
    "INSERT INTO pokedex (user_id, id, slot, pokemon_id, pokemon_name, level, nature, ivs, evs, moves, exp, shiny, ability, "
    "is_hidden_ability) VALUES (?, 1, 1, 1, 'Bulbasaur', 5, 'Hardy', '{}', '{}', '[]', 0, 0, 'Overgrow', 0)", (uid,))
a, b = CapturedCtx(61, "S"), CapturedCtx(61, "S")
async def both():
    await asyncio.gather(T.starter.callback(a, starter_name="bulbasaur"), T.starter.callback(b, starter_name="bulbasaur"))
run(both())
assert added == [61], added
assert any("already chosen" in r for r in a.replies + b.replies), (a.replies, b.replies)

# ---- the Activity: one player's POSTs run one at a time; GETs, chat and other players don't wait ----
order = []
async def slow(request, user_id):
    order.append(("in", request.tag)); await asyncio.sleep(0.02); order.append(("out", request.tag))
    from aiohttp import web
    return web.json_response({})
h = A.need_user(slow)
s1, s2 = A.new_session(62, "a"), A.new_session(63, "b")
class R:
    def __init__(self, s, tag, method="POST", path="/api/action"):
        self.headers, self.tag, self.method, self.path = {"Authorization": f"Bearer {s}"}, tag, method, path
async def go(*reqs): await asyncio.gather(*(h(r) for r in reqs))
run(go(R(s1, 1), R(s1, 2)))                                          # same player, two devices: one after the other
assert order == [("in", 1), ("out", 1), ("in", 2), ("out", 2)], order
order.clear(); run(go(R(s1, 1), R(s2, 2)))                           # two players: side by side
assert order[:2] == [("in", 1), ("in", 2)], order
order.clear(); run(go(R(s1, 1), R(s1, 2, path="/api/chat")))          # chat never waits behind an action
assert order[:2] == [("in", 1), ("in", 2)], order
order.clear(); run(go(R(s1, 1), R(s1, 2, method="GET")))
assert order[:2] == [("in", 1), ("in", 2)], order
assert A.serialized(R(s1, 0, path="/api/market/buy")) and not A.serialized(R(s1, 0, path="/api/assistant/x"))
print("MULTI-DEVICE TESTS PASSED")
