import json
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
            [{"kind": "red", "amount": 5}], "x"):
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
# split: a pair becomes two hands (each with the bet), played one after the other; doubling after a split is fine
def reserved():
    with db() as c:
        return c.execute("SELECT reserved FROM casino").fetchone()["reserved"]
c0 = coins(901)
h = CA.blackjack(901, "deal", 100, rng=stacked(["8S", "8H", "10D", "7C", "3C", "10H", "10S"]))
assert h["can_split"] and reserved() == 200, h
h = CA.blackjack(901, "split")
assert not h["over"] and h["split"] and h["active"] == 0 and [x["cards"] for x in h["hands"]] == [["8S", "3C"], ["8H", "10H"]], h
assert h["bet"] == 200 and coins(901) == c0 - 200 and reserved() == 400 and h["can_double"] and not h["can_split"]
assert CA.blackjack_state(901)["active"] == 0                                         # survives a restart
try: CA.blackjack(901, "split"); raise AssertionError("split twice")
except CA.CasinoError: pass
h = CA.blackjack(901, "double")                                                       # 8+3 doubles: draws the 10 -> 21
assert not h["over"] and h["active"] == 1 and h["hands"][0]["cards"] == ["8S", "3C", "10S"], h
h = CA.blackjack(901, "stand")                                                        # 18 stands; the dealer has 17
assert h["over"] and [(x["result"], x["won"]) for x in h["hands"]] == [("win", 400), ("win", 200)], h
assert h["result"] == "win" and h["won"] == 600 and h["bet"] == 300 and coins(901) == c0 + 300 and reserved() == 0
# split aces take one card each, and a 21 there is no blackjack (1:1)
c0 = coins(901)
h = CA.blackjack(901, "deal", 100, rng=stacked(["AS", "AH", "9D", "8C", "KC", "5C"]))
assert h["can_split"] and not h["over"]
h = CA.blackjack(901, "split")
assert h["over"] and [(x["result"], x["won"]) for x in h["hands"]] == [("win", 200), ("lose", 0)], h
assert h["result"] == "push" and coins(901) == c0 and reserved() == 0
h = CA.blackjack(901, "deal", 100, rng=stacked(["10S", "7H", "9D", "8C"]))
assert not h["can_split"]
try: CA.blackjack(901, "split"); raise AssertionError("not a pair")
except CA.CasinoError: pass
CA.blackjack(901, "stand")
# a hand saved before splits existed (player: a plain list) still plays
with db() as c:
    c.execute("INSERT INTO casino_hands (user_id, bet, doubled, deck, player, dealer, at) VALUES (901, 100, 0, ?, ?, ?, 0)",
              (json.dumps(["2C"] * 20), json.dumps(["10S", "6H"]), json.dumps(["10D", "9C"])))
    c.execute("UPDATE casino SET reserved = reserved + 200, bank = bank + 100 WHERE id = 1")
    c.execute("UPDATE trainers SET coins = coins - 100 WHERE user_id = 901")
assert CA.blackjack_state(901)["player"] == ["10S", "6H"]
h = CA.blackjack(901, "hit")
assert h["hands"][0]["cards"] == ["10S", "6H", "2C"] and not h["over"]
assert CA.blackjack(901, "stand")["result"] == "lose" and reserved() == 0
assert coins(901) + bank()["bank"] == before
print("blackjack ok")

# ---- Texas Hold'em: hands, the dealer's qualifying pair, the payouts
R = CA.rank5
assert R(["AS", "KS", "QS", "JS", "10S"]) > R(["9H", "KH", "QH", "JH", "10H"]) > R(["2C", "2D", "2H", "2S", "AS"])
assert R(["AS", "2D", "3H", "4S", "5C"]) == (4, 5) and R(["AS", "2D", "3H", "4S", "5C"]) < R(["2D", "3H", "4S", "5C", "6D"])
assert R(["KS", "KH", "3C", "3D", "9S"]) > R(["KS", "KH", "2C", "2D", "AS"])                    # two pair: kings and threes
assert CA.hand_name(CA.best_hand(["AS", "KS", "QS", "JS", "10S", "2D", "3C"])[0]) == "royal_flush"
assert CA.hand_name(CA.best_hand(["2S", "2H", "9D", "9C", "9S", "KD", "3C"])[0]) == "full_house"
assert CA.dealer_qualifies(R(["4S", "4H", "9D", "JC", "2S"])) and not CA.dealer_qualifies(R(["3S", "3H", "9D", "JC", "AS"]))
board = ["KD", "8C", "5H", "2S", "JD"]
assert CA.poker_settle(["AS", "AH"], ["3C", "7D"], board, 100) == ("no_qualify", 200 + 200)    # ante 1:1, the call back
assert CA.poker_settle(["AS", "AH"], ["KC", "7D"], board, 100) == ("win", 200 + 400)           # aces beat kings
assert CA.poker_settle(["KC", "7D"], ["AS", "AH"], board, 100) == ("lose", 0)
assert CA.poker_settle(["9S", "9H"], ["9C", "9D"], board, 100) == ("push", 300)
assert CA.poker_settle(["KS", "KH"], ["5C", "5D"], ["KD", "5H", "2S", "2C", "9D"], 100) == ("win", 400 + 400)  # full: 3:1
c0, b0 = coins(901), bank()["bank"]
deal = ["AS", "AH", "3C", "7D", "KD", "8C", "5H", "2S", "JD"]          # player, dealer, then the five on the board


def poker_deck():
    class R(Fixed):
        def shuffle(self, x): x[:] = ["2C"] * 40 + list(reversed(deal))
    return R()


h = CA.poker(901, "deal", 100, rng=poker_deck())
assert h["player"] == ["AS", "AH"] and h["board"] == ["KD", "8C", "5H"] and h["dealer"] == ["??", "??"] and h["hand"] == "pair", h
assert CA.poker_state(901)["board"] == ["KD", "8C", "5H"]                           # kept (survives a restart)
try: CA.poker(901, "deal", 100); raise AssertionError("two hands")
except CA.CasinoError: pass
h = CA.poker(901, "call")
assert h["over"] and h["result"] == "no_qualify" and h["won"] == 400 and h["bet"] == 300 and not h["qualifies"], h
assert coins(901) == c0 + 100 and coins(901) + bank()["bank"] == c0 + b0
h = CA.poker(901, "deal", 100, rng=poker_deck()); h = CA.poker(901, "fold")
assert h["result"] == "fold" and h["won"] == 0 and coins(901) == c0
with db() as c:
    c.execute("UPDATE casino SET bank = 1000 WHERE id = 1")                    # far below a royal flush's 1,020,000
c2 = coins(901); h = CA.poker(901, "deal", 10_000, rng=poker_deck()); h = CA.poker(901, "fold")   # taken anyway
assert h["result"] == "fold" and coins(901) == c2 - 10_000
with db() as c:
    c.execute("UPDATE casino SET bank = 1_000_000 WHERE id = 1")
c1 = coins(901); r = CA.roulette(901, [{"kind": "red", "amount": 20_000}], rng=Fixed(0))     # over the old 10,000 cap
assert r["won"] == 0 and coins(901) == c1 - 20_000
with db() as c:
    assert c.execute("SELECT reserved FROM casino").fetchone()["reserved"] == 0
print("poker ok")

# ---- titles: casino counters unlock them
from pokebot import titles as TT
st = TT.stats(901)
assert st["casino_game"] >= 8 and st["slots_jackpot"] == 1 and st["bj_natural"] == 1 and st["roulette_straight"] == 1, st
assert st["poker_win"] == 1 and st["casino_bet"] > 0 and st["casino_won"] > 0
new = TT.check(901)
assert {"jackpot", "natural", "on-the-number"} <= set(new) and "royal-flush" not in new, new
assert all(TT.TITLES[k]["category"] == "casino" for k in ("jackpot", "royal-flush", "high-roller", "card-shark"))
print("titles ok")

# ---- the bank goes into debt rather than refuse a bet, and it repays the loan when it doubles
with db() as c:
    c.execute("UPDATE casino SET bank = 5000")
c0 = coins(901)
r = CA.roulette(901, [{"kind": "n1", "amount": 200}], rng=Fixed(1))         # pays 7200 out of a 5000 bank
assert r["won"] == 7200 and coins(901) == c0 + 7000 and bank()["bank"] == -2000, (r, bank())
with db() as c:
    c.execute("UPDATE casino SET bank = 0, reserved = 0")
c0 = coins(901)
h = CA.blackjack(901, "deal", 500)                                          # an empty bank still deals
assert coins(901) == c0 - 500
while not h.get("over"):
    h = CA.blackjack(901, "stand")
with db() as c:
    c.execute("UPDATE casino SET bank = 5000")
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
assert {"casino", "casino_hands", "casino_poker"} <= set(PZ.WIPED)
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
assert d["odds"]["roulette"]["edge"] == 2.7 and len(d["wheel"]) == 37 and d["hand"] is None and d["poker"] is None
assert d["me"]["game"] >= 8 and {x["key"] for x in d["titles"]} >= {"jackpot", "royal-flush"}
assert "dev" not in d and "bank" not in d and "debt" not in d   # private
import pokebot.activity_dev as AD
_is_dev, AD.is_dev = AD.is_dev, (lambda uid: uid == 901)
assert json.loads(run(AA.casino_view(Req(901))).text)["dev"]["bank"] == CA.LOAN                  # developers see the bank
AD.is_dev = _is_dev
r = run(AA.casino_play(Req(901, "slots", {"bet": 50})))
assert r.status == 200 and "reels" in json.loads(r.text) and "bank" not in json.loads(r.text)
r = run(AA.casino_play(Req(902, "slots", {"bet": 50})))
assert r.status == 400 and json.loads(r.text)["messages"] == ["No tenés suficientes monedas."]     # in the player's language
print("CASINO TESTS PASSED")
