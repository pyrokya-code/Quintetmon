"""Battle pass Pokemon: 6x31, a favorite, and bound to their trainer (no breeding, trading, gifting or selling); the
ones given before the rule are fixed once."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import battlepass as BP, breeding as BR, friends as F, market as M
import pokebot.custom.tools as T

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

PERFECT = {k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}
with db() as c:
    for uid, name in ((1, "Ash"), (2, "Gary")):
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 1000)", (uid, name))
    def mon(uid, mid, dex, name, slot=None, box=None, **cols):
        base = {"user_id": uid, "id": mid, "pokemon_id": dex, "pokemon_name": name, "level": 50, "slot": slot,
                "box_slot": box, "ivs": json.dumps({k: 10 for k in PERFECT}), "evs": "{}", "moves": "[]", "gender": "F"}
        base.update(cols)
        c.execute(f"INSERT INTO pokedex ({', '.join(base)}) VALUES ({', '.join('?' * len(base))})", list(base.values()))
    mon(1, 1, 25, "pikachu", slot=1)
    mon(1, 2, 815, "cinderace", slot=2, skin="messi")                         # given before the rule
    mon(1, 3, 730, "primarina", slot=3, extra_moves='["boomburst"]')
    mon(1, 4, 730, "primarina", box=1)                                         # a caught one: untouched
    mon(1, 5, 25, "pikachu", box=2, extra_moves="[]")
    c.execute("INSERT INTO friends (user_id, friend_id, status, since) VALUES (1, 2, 'friends', 0), (2, 1, 'friends', 0)")

def row(mid, uid=1):
    with db() as c:
        return c.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (uid, mid)).fetchone()

# ---- the ones already given: fixed once -------------------------------------------------------------------------------
assert BP.fix_pass_pokemon_once() == 2 and BP.fix_pass_pokemon_once() is None
for mid in (2, 3):
    r = row(mid)
    assert json.loads(r["ivs"]) == PERFECT and r["no_breed"] == 1 and r["favorite"] == 1, mid
for mid in (1, 4, 5):
    r = row(mid)
    assert json.loads(r["ivs"]) != PERFECT and not r["no_breed"] and not r["favorite"], mid
print("backfill ok")

# ---- a new one: 6x31, bound (a 🎁 gift, not a ♥) ----------------------------------------------------------------------------------
made = []
async def fake_give(uid, species, level=50, **kw):
    made.append(kw)
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) "
                  "VALUES (?, 9, 823, 'corviknight', ?, 9, ?, '{}', '[]')", (uid, level, json.dumps(kw["ivs"])))
    return {"db_id": 9}, None, 9
T.give_pokemon = fake_give
lines, _ = run(BP._give(1, 30, None, "argentina"))
assert made[0]["ivs"] == PERFECT and lines == ["Level 30: **Corviknight Gaucho (Parting Shot)** joined your box!"], lines
r = row(9)
assert r["no_breed"] == 1 and r["favorite"] == 0 and r["skin"] == "gaucho" and json.loads(r["ivs"]) == PERFECT
print("new ok")

# ---- bound: even once the ♥ is taken off ------------------------------------------------------------------------------
with db() as c:
    c.execute("UPDATE pokedex SET favorite = 0 WHERE user_id = 1")
BOUND = "Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold."
assert run(BR.egg_facts(row(3))) is None                     # never breeds
try:
    run(BR.breed(1, 3, 4))
    raise AssertionError("bred")
except BR.BreedError as e:
    assert str(e) == "That Pokemon can't breed.", e
for fn, err in ((lambda: M.list_pokemon(1, 3, 100), M.MarketError), (lambda: F.gift(1, 2, 3), F.FriendError)):
    try:
        fn()
        raise AssertionError("allowed")
    except err as e:
        assert str(e) == BOUND, e
assert row(3)["user_id"] == 1
# a normal one still goes
F.gift(1, 2, 5)
assert row(5) is None
print("bound ok")

# ---- trades: refused at the offer and, if it got there anyway, at the swap ---------------------------------------------
from pokebot import trading as TR
assert TR.PASS_BOUND == BOUND
sent = []
class Ctx:
    class author: id = 1; display_name = "Ash"
    async def send(self, text, **kw): sent.append(text)
class Sess:
    offers = {}
    confirmed = set()
    done, accepted = False, True
TR.TRADES[1] = Sess()
cb = getattr(TR.offer, "callback", TR.offer)
run(cb(Ctx(), pokemon_ref="3"))
assert sent == [BOUND] and 1 not in Sess.offers, sent
TR.TRADES.pop(1)
from pokebot.activity_api import pokemon_json
assert pokemon_json({"id": 730, "name": "Primarina", "level": 50, "types": ["Water"], "nature": "Hardy", "moves": []},
                    dict(row(3)))["pass_bound"] is True

# ---- every reward Pokemon comes with a set ability; the Gauchos already given become Pressure, once ----------------------
from pokebot.bosses import BOSSES
from pokebot.custom.content import GIFTS
assert all(s.get("ability") for s in BP.PASS_POKEMON.values())
assert all(b["first_win"].get("ability") for b in BOSSES.values() if b.get("first_win"))
assert all(g.get("ability") for g in GIFTS.values())
assert BP.PASS_POKEMON["corviknight-gaucho"]["ability"] == "Pressure"
with db() as c:
    mon(1, 40, 823, "corviknight", box=40, skin="gaucho", ability="Mirror Armor", is_hidden_ability=1)
    mon(1, 41, 823, "corviknight", box=41, ability="Mirror Armor", is_hidden_ability=1)     # a caught one: untouched
assert BP.fix_pass_abilities_once() >= 1 and BP.fix_pass_abilities_once() is None
assert row(40)["ability"] == "Pressure" and row(40)["is_hidden_ability"] == 0
assert row(41)["ability"] == "Mirror Armor"
print("PASS POKEMON TESTS PASSED")
