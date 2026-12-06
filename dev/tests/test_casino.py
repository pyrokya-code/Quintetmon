"""The casino: its bank (a 1,000,000 loan from the server, paid back when it doubles), roulette, slots, blackjack."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import casino as CA


def coins(uid):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()["coins"]


def bank():
    return CA.bank_info()


with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Gambler', 50000), (902, 'Broke', 5)")

# ---- the bank opens with the loan
b = bank()
assert (b["bank"], b["debt"], b["repay_at"]) == (1_000_000, 1_000_000, 2_000_000), b


class Fixed:                                       # a "random" source that gives what the test wants
    def __init__(self, n=0, picks=None): self.n, self.picks = n, list(picks or [])
    def randrange(self, k): return self.n
    def choices(self, pop, weights): return [self.picks.pop(0)]
    def shuffle(self, x): pass


# ---- roulette: what wins, what it pays, coins conserved between player and bank
assert CA.roulette_wins("red", 1) and not CA.roulette_wins("red", 0) and not CA.roulette_wins("even", 0)
assert CA.roulette_wins("col1", 34) and CA.roulette_wins("dozen3", 36) and CA.roulette_wins("n0", 0)
assert sorted(CA.WHEEL) == list(range(37)) and len(CA.RED) == 18
# the house edge is 1/37 on every bet: the expected return per coin is 36/37
for kind in ["n7", "red", "black", "odd", "even", "low", "high", "dozen1", "dozen2", "dozen3", "col1", "col2", "col3"]:
    ret = sum(CA.roulette_pays(kind) for n in range(37) if CA.roulette_wins(kind, n)) / 37
    assert abs(ret - 36 / 37) < 1e-9, (kind, ret)
before = coins(901) + bank()["bank"]
r = CA.roulette(901, [{"kind": "n17", "amount": 100}, {"kind": "red", "amount": 50}], rng=Fixed(17))   # 17 is black
assert (r["number"], r["color"], r["won"], r["wins"]) == (17, "black", 3600, {"n17": 3600}), r
assert coins(901) == 50000 - 150 + 3600 and coins(901) + bank()["bank"] == before
r = CA.roulette(901, [{"kind": "red", "amount": 100}, {"kind": "odd", "amount": 100}], rng=Fixed(0))     # zero: both lose
assert r["won"] == 0 and coins(901) + bank()["bank"] == before
for bad in ([], [{"kind": "n37", "amount": 10}], [{"kind": "n07", "amount": 10}], [{"kind": "red", "amount": -5}],
            [{"kind": "red", "amount": 5}], [{"kind": "red", "amount": CA.MAX_BET + 1}], "x"):
    try: CA.roulette(901, bad); raise AssertionError(bad)
    except CA.CasinoError: pass
try: CA.roulette(902, [{"kind": "red", "amount": 10}]); raise AssertionError("broke")
except CA.CasinoError as e: assert "enough coins" in str(e)
print("roulette ok")

# ---- slots: the exact payback and a jackpot
assert abs(CA.slots_rtp() - 0.9528) < 0.001, CA.slots_rtp()
assert CA.slots_pays(("seven",) * 3) == 300 and CA.slots_pays(("cherry", "bell", "cherry")) == 3 and CA.slots_pays(("cherry", "bell", "star")) == 0
c0 = coins(901)
r = CA.slots(901, 100, rng=Fixed(picks=["seven", "seven", "seven"]))
assert r["won"] == 30000 and coins(901) == c0 - 100 + 30000 and coins(901) + bank()["bank"] == before
print("slots ok")

# ---- blackjack: rules, then a hand kept in the database
assert CA.hand_total(["AS", "KH"]) == (21, True) and CA.is_blackjack(["AS", "KH"])
assert CA.hand_total(["AS", "AH", "9C"]) == (21, True) and CA.hand_total(["AS", "9H", "5C"]) == (15, False)
assert CA.dealer_plays(["AS", "6H"], ["2C", "10D"]) == ["AS", "6H", "10D"]        # soft 17: hits (then 17 hard)
assert CA.settle(["AS", "KH"], ["10S", "9H"], 100) == ("blackjack", 250)
assert CA.settle(["AS", "KH"], ["AD", "QH"], 100) == ("push", 100)
assert CA.settle(["10S", "9H"], ["AD", "QH"], 100) == ("lose", 0)
assert CA.settle(["10S", "9H", "5C"], ["10D", "7H"], 100) == ("bust", 0)
assert CA.settle(["6S", "5H", "10C"], ["10D", "7H"], 100, doubled=True) == ("win", 400)
assert CA.settle(["10S", "7H"], ["10D", "6H", "KC"], 100) == ("win", 200)


def stacked(cards):                               # a shoe that deals these cards first (deck.pop() takes from the end)
    deck = ["2C"] * 300 + list(reversed(cards))
    class R(Fixed):
        def shuffle(self, x): x[:] = deck
    return R()


c0 = coins(901); b0 = bank()["bank"]
h = CA.blackjack(901, "deal", 200, rng=stacked(["10S", "7H", "9D", "9C"]))     # me 10+7, dealer 9+9 (hole card hidden)
assert not h["over"] and h["dealer"] == ["9D", "??"] and h["total"] == 17 and h["can_double"], h
assert bank()["bank"] == b0 + 200 and coins(901) == c0 - 200
with db() as c:
    assert c.execute("SELECT reserved FROM casino").fetchone()["reserved"] == 400
assert CA.blackjack_state(901)["player"] == ["10S", "7H"]                          # survives (it's in the database)
try: CA.blackjack(901, "deal", 200); raise AssertionError("two hands")
except CA.CasinoError: pass
h = CA.blackjack(901, "stand")
assert h["over"] and h["result"] == "lose" and h["dealer"] == ["9D", "9C"] and CA.blackjack_state(901) is None, h
with db() as c:
    assert c.execute("SELECT reserved FROM casino").fetchone()["reserved"] == 0
h = CA.blackjack(901, "deal", 100, rng=stacked(["6S", "5H", "10D", "7C", "10C"]))   # 11: double, draws the 10 -> 21
h = CA.blackjack(901, "double")
assert h["over"] and h["result"] == "win" and h["won"] == 400 and h["bet"] == 200, h
h = CA.blackjack(901, "deal", 100, rng=stacked(["AS", "KH", "9D", "8C"]))       # blackjack: over at once, 3:2
assert h["over"] and h["result"] == "blackjack" and h["won"] == 250
try: CA.blackjack(901, "hit"); raise AssertionError("no hand")
except CA.CasinoError: pass
assert coins(901) + bank()["bank"] == before
print("blackjack ok")

# ---- the bank can't be overdrawn, and it repays the loan when it doubles
with db() as c:
    c.execute("UPDATE casino SET bank = 5000")
try: CA.roulette(901, [{"kind": "n1", "amount": 200}]); raise AssertionError("over the bank")     # could cost 7000
except CA.CasinoError as e: assert "can't cover" in str(e)
c0 = coins(901)
CA.roulette(901, [{"kind": "red", "amount": 1000}], rng=Fixed(2))           # 2 is black: the bank wins 1000
assert coins(901) == c0 - 1000 and bank()["bank"] == 6000
with db() as c:
    c.execute("UPDATE casino SET bank = ?", (CA.REPAY_AT - 50,))
CA.roulette(901, [{"kind": "red", "amount": 100}], rng=Fixed(0))
b = bank()
assert b["debt"] == 0 and b["bank"] == CA.REPAY_AT + 50 - CA.LOAN and b["repaid_at"], b
CA.roulette(901, [{"kind": "red", "amount": 100}], rng=Fixed(0))
assert bank()["bank"] == CA.REPAY_AT + 150 - CA.LOAN and bank()["debt"] == 0                 # it keeps everything now
print("bank ok")

# ---- point zero starts the casino again (with the loan)
from pokebot import point_zero as PZ
assert "casino" in PZ.WIPED and "casino_hands" in PZ.WIPED
with db() as c:
    c.execute("DELETE FROM casino")
assert bank()["bank"] == CA.LOAN and bank()["debt"] == CA.LOAN

# ---- the API
from pokebot import activity_api as AA


class Req:
    def __init__(self, uid, game=None, body=None):
        self.headers = {"Authorization": f"Bearer {AA.new_session(uid, 'G')}"}
        self.match_info, self._body = {"game": game}, body or {}
        self.remote, self.host, self.scheme = "127.0.0.1", "x", "https"
    async def json(self): return self._body
    async def text(self): return json.dumps(self._body)
    async def read(self): return json.dumps(self._body).encode()


run = asyncio.new_event_loop().run_until_complete
d = json.loads(run(AA.casino_view(Req(901))).text)
assert d["odds"]["roulette"]["edge"] == 2.7 and len(d["wheel"]) == 37 and d["hand"] is None
assert "dev" not in d and "bank" not in d and "debt" not in d and "1000000" not in run(AA.casino_view(Req(901))).text   # private
import pokebot.activity_dev as AD
_is_dev, AD.is_dev = AD.is_dev, (lambda uid: uid == 901)
assert json.loads(run(AA.casino_view(Req(901))).text)["dev"]["bank"] == CA.LOAN                  # developers see the bank
AD.is_dev = _is_dev
r = run(AA.casino_play(Req(901, "slots", {"bet": 50})))
assert r.status == 200 and "reels" in json.loads(r.text) and "bank" not in json.loads(r.text)
r = run(AA.casino_play(Req(902, "slots", {"bet": 50})))
assert r.status == 400 and json.loads(r.text)["messages"] == ["No tenés suficientes monedas."]     # in the player's language
print("CASINO TESTS PASSED")
