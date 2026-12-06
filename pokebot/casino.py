"""The casino: roulette, slots, blackjack and Texas Hold'em for coins, against the casino's own bank.

The bank (table casino, one row):
    The casino opens with a LOAN of 1,000,000 coins from the server: that's its whole bank. Every bet lost goes into it,
    every prize is paid from it: nothing is printed. When the bank doubles (REPAY_AT: 2,000,000) it pays the loan back
    (those coins leave the game) and from then on keeps everything it makes to pay future prizes.
    A bet is only taken if the bank can pay its worst case (`reserved` holds what open blackjack hands could still cost),
    so the bank never goes below zero; bets are capped by MAX_BET too.
The odds (the house edge, shown in the Activity):
    roulette   European, one zero: 37 pockets, a number pays 35:1, dozens / columns 2:1, red / black / odd / even /
               1-18 / 19-36 1:1. The zero beats every outside bet: the house keeps 1/37 = 2.70%.
    slots      3 reels of weighted symbols (REEL), three of a kind pays PAY3, two cherries 3x: pays back 95.3%.
    blackjack  6 decks shuffled for every hand, the dealer hits soft 17 and peeks for blackjack, blackjack pays 3:2,
               double on the first two cards, no split, no insurance: the house keeps about 1.2% against perfect play
               (measured: 600,000 simulated hands of basic strategy).
    poker      Casino Hold'em: an ante, two cards each and the flop; the player folds (loses the ante) or calls (2x the
               ante); turn and river, best five of seven. The dealer qualifies with a pair of 4s or better: if not, the
               ante pays its bonus (POKER_PAYS: 1:1 up to a straight, flush 2:1, full house 3:1, quads 10:1, straight
               flush 20:1, royal flush 100:1) and the call comes back; if it does, the better hand wins (ante bonus +
               call 1:1), a tie gives everything back. The house keeps about 2.2% of the ante with good play.
Every roll comes from the system's secure random generator. Coins move inside one database write per bet (two devices
at once can't spend the same coins twice).
"""

from __future__ import annotations

import json
import secrets
import time

from pokebot.database import db

LOAN = 1_000_000
REPAY_AT = 2 * LOAN
MIN_BET, MAX_BET = 10, 10_000
RNG = secrets.SystemRandom()


def _track(user_id, **counts):
    """Casino counters for titles (titles.track never raises)."""
    from pokebot.titles import track
    for key, n in counts.items():
        if n:
            track(user_id, key, n)


def _played(user_id, bet, won):
    _track(user_id, casino_game=1, casino_bet=bet, casino_won=max(0, won - bet))


class CasinoError(Exception):
    """A refused bet; the message is shown to the player."""


# ---- the bank ---------------------------------------------------------------------------------------------------------
def _table(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS casino (id INTEGER PRIMARY KEY CHECK (id = 1), bank INTEGER NOT NULL, "
                 "debt INTEGER NOT NULL, reserved INTEGER NOT NULL DEFAULT 0, repaid_at INTEGER, wagered INTEGER NOT NULL "
                 "DEFAULT 0, paid INTEGER NOT NULL DEFAULT 0, games INTEGER NOT NULL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS casino_hands (user_id INTEGER PRIMARY KEY, bet INTEGER NOT NULL, "
                 "doubled INTEGER NOT NULL DEFAULT 0, deck TEXT NOT NULL, player TEXT NOT NULL, dealer TEXT NOT NULL, "
                 "at INTEGER NOT NULL)")
    conn.execute("INSERT OR IGNORE INTO casino (id, bank, debt) VALUES (1, ?, ?)", (LOAN, LOAN))
    return conn.execute("SELECT * FROM casino WHERE id = 1").fetchone()


def bank_info():
    with db() as conn:
        r = _table(conn)
    return {"bank": r["bank"], "debt": r["debt"], "repay_at": REPAY_AT, "repaid_at": r["repaid_at"],
            "wagered": r["wagered"], "paid": r["paid"], "games": r["games"], "min_bet": MIN_BET, "max_bet": MAX_BET}


def _free(conn):
    r = _table(conn)
    return r["bank"] - r["reserved"]


def _take(conn, user_id, amount, worst):
    """The player's stake into the bank, if they have it and the bank can still pay `worst` (its largest possible net
    loss on this bet) on top of what's already reserved."""
    if _free(conn) < worst:
        raise CasinoError("The casino can't cover that bet right now. Try a smaller one.")
    if not conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                        (amount, user_id, amount)).rowcount:
        raise CasinoError("You don't have enough coins.")
    conn.execute("UPDATE casino SET bank = bank + ?, wagered = wagered + ?, games = games + 1 WHERE id = 1", (amount, amount))


def _pay(conn, user_id, amount):
    if amount > 0:
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (amount, user_id))
        conn.execute("UPDATE casino SET bank = bank - ?, paid = paid + ? WHERE id = 1", (amount, amount))
    _repay(conn)


def _repay(conn):
    """The bank doubled: the server's loan goes back (those coins leave the game)."""
    r = _table(conn)
    if r["debt"] > 0 and r["bank"] - r["reserved"] >= REPAY_AT:
        conn.execute("UPDATE casino SET bank = bank - debt, debt = 0, repaid_at = ? WHERE id = 1", (int(time.time()),))


def _coins(conn, user_id):
    row = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return row["coins"] if row else 0


def _amount(value):
    try:
        amount = int(value)
    except (TypeError, ValueError):
        raise CasinoError("That doesn't look right. Check the values and try again.")
    if not MIN_BET <= amount <= MAX_BET:
        raise CasinoError(f"Bets go from {MIN_BET} to {MAX_BET:,} coins.")
    return amount


# ---- roulette ---------------------------------------------------------------------------------------------------------
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
WHEEL = (0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18,
         29, 7, 28, 12, 35, 3, 26)                     # the European wheel's order (for the animation)
OUTSIDE = {"red": lambda n: n in RED, "black": lambda n: n and n not in RED, "odd": lambda n: n and n % 2,
           "even": lambda n: n and not n % 2, "low": lambda n: 1 <= n <= 18, "high": lambda n: 19 <= n <= 36,
           "dozen1": lambda n: 1 <= n <= 12, "dozen2": lambda n: 13 <= n <= 24, "dozen3": lambda n: 25 <= n <= 36,
           "col1": lambda n: n and n % 3 == 1, "col2": lambda n: n and n % 3 == 2, "col3": lambda n: n and n % 3 == 0}
MAX_ROULETTE_BETS = 20


def roulette_pays(kind):
    """What a winning bet returns per coin staked (the stake included): a number 36, dozens / columns 3, the rest 2."""
    if kind.startswith("n"):
        return 36
    return 3 if kind.startswith(("dozen", "col")) else 2


def roulette_wins(kind, n):
    if kind.startswith("n"):
        return int(kind[1:]) == n
    return bool(OUTSIDE[kind](n))


def _roulette_bets(bets):
    if not isinstance(bets, list) or not bets or len(bets) > MAX_ROULETTE_BETS:
        raise CasinoError("Place at least one bet on the table.")
    out = {}
    for b in bets:
        kind = str((b or {}).get("kind") or "")
        if not (kind in OUTSIDE or (kind.startswith("n") and kind[1:].isdigit() and 0 <= int(kind[1:]) <= 36
                                    and kind == f"n{int(kind[1:])}")):
            raise CasinoError("That doesn't look right. Check the values and try again.")
        try:
            out[kind] = out.get(kind, 0) + int((b or {}).get("amount"))
        except (TypeError, ValueError):
            raise CasinoError("That doesn't look right. Check the values and try again.")
    if any(a <= 0 for a in out.values()):
        raise CasinoError("That doesn't look right. Check the values and try again.")
    _amount(sum(out.values()))                            # the whole spin within the limits
    return out


def roulette(user_id, bets, rng=RNG):
    """One spin with several bets ([{"kind": "n17" | "red" | "dozen2" | "col1"..., "amount"}]). Returns the number, the
    color, what each bet paid and the player's coins after."""
    bets = _roulette_bets(bets)
    total = sum(bets.values())
    worst = max(sum(a * roulette_pays(k) for k, a in bets.items() if roulette_wins(k, n)) for n in range(37)) - total
    n = rng.randrange(37)
    won = {k: a * roulette_pays(k) for k, a in bets.items() if roulette_wins(k, n)}
    with db() as conn:
        _take(conn, user_id, total, max(0, worst))
        _pay(conn, user_id, sum(won.values()))
        coins = _coins(conn, user_id)
    _played(user_id, total, sum(won.values()))
    _track(user_id, roulette_straight=int(any(k.startswith("n") for k in won)))
    return {"number": n, "color": "green" if n == 0 else "red" if n in RED else "black", "bet": total,
            "won": sum(won.values()), "wins": won, "coins": coins}


# ---- slots ------------------------------------------------------------------------------------------------------------
REEL = {"cherry": 8, "lemon": 7, "grape": 6, "bell": 4, "star": 3, "gem": 2, "seven": 1}     # weights, the same each reel
PAY3 = {"cherry": 8, "lemon": 10, "grape": 15, "bell": 30, "star": 50, "gem": 100, "seven": 300}
TWO_CHERRIES = 3


def slots_pays(reels):
    """The multiplier of a line of three symbols (the stake included)."""
    a, b, c = reels
    if a == b == c:
        return PAY3[a]
    return TWO_CHERRIES if list(reels).count("cherry") == 2 else 0


def slots_rtp():
    """The exact share of every coin bet that slots pay back (0.953)."""
    total = sum(REEL.values()) ** 3
    return sum(REEL[a] * REEL[b] * REEL[c] * slots_pays((a, b, c)) for a in REEL for b in REEL for c in REEL) / total


def slots(user_id, bet, rng=RNG):
    bet = _amount(bet)
    symbols, weights = list(REEL), list(REEL.values())
    reels = [rng.choices(symbols, weights)[0] for _ in range(3)]
    won = bet * slots_pays(reels)
    with db() as conn:
        _take(conn, user_id, bet, bet * (max(PAY3.values()) - 1))
        _pay(conn, user_id, won)
        coins = _coins(conn, user_id)
    _played(user_id, bet, won)
    _track(user_id, slots_jackpot=int(reels == ["seven"] * 3))
    return {"reels": reels, "bet": bet, "won": won, "coins": coins}


# ---- blackjack --------------------------------------------------------------------------------------------------------
DECKS = 6
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("S", "H", "D", "C")
BJ_WORST = 2                    # the most the bank can lose on a hand, per coin staked (a doubled win)


def card_value(card):
    rank = card[:-1]
    return 11 if rank == "A" else 10 if rank in ("J", "Q", "K") else int(rank)


def hand_total(cards):
    """(best total, soft): aces count 11 while that doesn't bust."""
    total = sum(card_value(c) for c in cards)
    aces = sum(1 for c in cards if c[:-1] == "A")
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0


def is_blackjack(cards):
    return len(cards) == 2 and hand_total(cards)[0] == 21


def new_deck(rng=RNG, decks=DECKS):
    deck = [r + s for r in RANKS for s in SUITS] * decks
    rng.shuffle(deck)
    return deck


def dealer_plays(dealer, deck):
    """The dealer draws to 17, and hits a soft 17."""
    while True:
        total, soft = hand_total(dealer)
        if total > 17 or (total == 17 and not soft):
            return dealer
        dealer.append(deck.pop())


def settle(player, dealer, bet, doubled=False):
    """(result, coins paid back): "blackjack" 2.5x, "win" 2x, "push" 1x, "lose" / "bust" 0 (of the whole stake)."""
    stake = bet * (2 if doubled else 1)
    p, d = hand_total(player)[0], hand_total(dealer)[0]
    if p > 21:
        return "bust", 0
    if is_blackjack(player) and not doubled:
        return ("push", stake) if is_blackjack(dealer) else ("blackjack", bet + bet * 3 // 2)
    if is_blackjack(dealer):
        return "lose", 0
    if d > 21 or p > d:
        return "win", 2 * stake
    return ("push", stake) if p == d else ("lose", 0)


def _hand(conn, user_id):
    row = conn.execute("SELECT * FROM casino_hands WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return {"bet": row["bet"], "doubled": bool(row["doubled"]), "deck": json.loads(row["deck"]),
            "player": json.loads(row["player"]), "dealer": json.loads(row["dealer"])}


def _view(hand, over=False, result=None, won=0, coins=None):
    """What the player sees: the dealer's hole card stays hidden until the hand is over."""
    dealer = hand["dealer"] if over else hand["dealer"][:1] + ["??"]
    out = {"player": hand["player"], "dealer": dealer, "bet": hand["bet"] * (2 if hand["doubled"] else 1),
           "total": hand_total(hand["player"])[0], "dealer_total": hand_total(hand["dealer"] if over else hand["dealer"][:1])[0],
           "over": over, "can_double": not over and len(hand["player"]) == 2 and not hand["doubled"]}
    if over:
        out.update(result=result, won=won, _tracked=hand.get("tracked"))
    if coins is not None:
        out["coins"] = coins
    return out


def _finish(conn, user_id, hand):
    """Ends the hand: the dealer plays (unless the player busted), the bank pays and frees what it held."""
    if hand_total(hand["player"])[0] <= 21:
        dealer_plays(hand["dealer"], hand["deck"])
    result, won = settle(hand["player"], hand["dealer"], hand["bet"], hand["doubled"])
    conn.execute("DELETE FROM casino_hands WHERE user_id = ?", (user_id,))
    conn.execute("UPDATE casino SET reserved = MAX(0, reserved - ?) WHERE id = 1", (hand["bet"] * BJ_WORST,))
    _pay(conn, user_id, won)
    hand["tracked"] = (hand["bet"] * (2 if hand["doubled"] else 1), won, result == "blackjack")
    return _view(hand, True, result, won, _coins(conn, user_id))


def _save(conn, user_id, hand):
    conn.execute("UPDATE casino_hands SET doubled = ?, deck = ?, player = ?, dealer = ? WHERE user_id = ?",
                 (int(hand["doubled"]), json.dumps(hand["deck"]), json.dumps(hand["player"]), json.dumps(hand["dealer"]),
                  user_id))


def blackjack_state(user_id):
    with db() as conn:
        _table(conn)
        hand = _hand(conn, user_id)
    return _view(hand) if hand else None


def blackjack(user_id, action, bet=None, rng=RNG):
    """deal (with `bet`), hit, stand or double. The hand is kept in the database (it survives a restart)."""
    out = _blackjack(user_id, action, bet, rng)
    if out.get("over") and out.get("_tracked"):
        stake, won, natural = out.pop("_tracked")
        _played(user_id, stake, won)
        _track(user_id, bj_natural=int(natural))
    out.pop("_tracked", None)
    return out


def _blackjack(user_id, action, bet, rng):
    with db() as conn:
        _table(conn)
        hand = _hand(conn, user_id)
        if action == "deal":
            if hand is not None:
                raise CasinoError("Finish this hand first.")
            bet = _amount(bet)
            _take(conn, user_id, bet, bet * BJ_WORST)
            conn.execute("UPDATE casino SET reserved = reserved + ? WHERE id = 1", (bet * BJ_WORST,))
            deck = new_deck(rng)
            hand = {"bet": bet, "doubled": False, "deck": deck, "player": [deck.pop(), deck.pop()],
                    "dealer": [deck.pop(), deck.pop()]}
            conn.execute("INSERT INTO casino_hands (user_id, bet, deck, player, dealer, at) VALUES (?, ?, ?, ?, ?, ?)",
                         (user_id, bet, json.dumps(hand["deck"]), json.dumps(hand["player"]), json.dumps(hand["dealer"]),
                          int(time.time())))
            if is_blackjack(hand["player"]) or is_blackjack(hand["dealer"]):     # the dealer peeks: over at once
                return _finish(conn, user_id, hand)
            return _view(hand, coins=_coins(conn, user_id))
        if hand is None:
            raise CasinoError("Deal a new hand first.")
        if action == "hit":
            hand["player"].append(hand["deck"].pop())
            if hand_total(hand["player"])[0] >= 21:
                return _finish(conn, user_id, hand)
            _save(conn, user_id, hand)
            return _view(hand, coins=_coins(conn, user_id))
        if action == "double":
            if len(hand["player"]) != 2 or hand["doubled"]:
                raise CasinoError("You can only double on your first two cards.")
            if not conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                                (hand["bet"], user_id, hand["bet"])).rowcount:
                raise CasinoError("You don't have enough coins.")
            conn.execute("UPDATE casino SET bank = bank + ?, wagered = wagered + ? WHERE id = 1", (hand["bet"], hand["bet"]))
            hand["doubled"] = True
            hand["player"].append(hand["deck"].pop())
            return _finish(conn, user_id, hand)
        if action == "stand":
            return _finish(conn, user_id, hand)
    raise CasinoError("That doesn't look right. Check the values and try again.")


# ---- Texas Hold'em (Casino Hold'em: the player against the dealer) ---------------------------------------------------
POKER_PAYS = {"royal_flush": 100, "straight_flush": 20, "four_kind": 10, "full_house": 3, "flush": 2}   # the rest 1:1
POKER_MAX_ANTE = MAX_BET // 10             # the whole stake with the call is 3x the ante
POKER_WORST = 102                          # the most the bank can lose per coin of ante: a royal flush (100) + the call
HAND_NAMES = ("high_card", "pair", "two_pair", "three_kind", "straight", "flush", "full_house", "four_kind",
              "straight_flush", "royal_flush")
RANK_VALUE = {r: i for i, r in enumerate(RANKS[1:] + ("A",), start=2)}          # 2..10, J 11, Q 12, K 13, A 14


def rank5(cards):
    """The strength of five cards as a tuple (category 0-8, then the tie-breakers), higher is better."""
    values = sorted((RANK_VALUE[c[:-1]] for c in cards), reverse=True)
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    groups = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)    # by count, then value
    flush = len({c[-1] for c in cards}) == 1
    distinct = sorted(set(values), reverse=True)
    straight_high = None
    if len(distinct) == 5 and distinct[0] - distinct[4] == 4:
        straight_high = distinct[0]
    elif distinct == [14, 5, 4, 3, 2]:                       # the wheel: A-2-3-4-5
        straight_high = 5
    if straight_high and flush:
        return (8, straight_high)
    if groups[0][1] == 4:
        return (7, groups[0][0], groups[1][0])
    if groups[0][1] == 3 and groups[1][1] == 2:
        return (6, groups[0][0], groups[1][0])
    if flush:
        return (5, *values)
    if straight_high:
        return (4, straight_high)
    if groups[0][1] == 3:
        return (3, groups[0][0], *[v for v, _ in groups[1:]])
    if groups[0][1] == 2 and groups[1][1] == 2:
        return (2, groups[0][0], groups[1][0], groups[2][0])
    if groups[0][1] == 2:
        return (1, groups[0][0], *[v for v, _ in groups[1:]])
    return (0, *values)


def best_hand(cards):
    """(strength, the five cards) of the best five of up to seven cards."""
    from itertools import combinations
    return max(((rank5(five), list(five)) for five in combinations(cards, 5)), key=lambda x: x[0])


def hand_name(strength):
    if strength[0] == 8 and strength[1] == 14:
        return "royal_flush"
    return HAND_NAMES[strength[0]]


def dealer_qualifies(strength):
    """A pair of 4s or better."""
    return strength[0] >= 2 or (strength[0] == 1 and strength[1] >= 4)


def poker_settle(player, dealer, board, ante):
    """(result, coins paid back) after a call: "no_qualify" (ante bonus + the call back), "win" (ante bonus + the call
    1:1), "push" (everything back) or "lose"."""
    mine, theirs = best_hand(player + board)[0], best_hand(dealer + board)[0]
    bonus = ante * (1 + POKER_PAYS.get(hand_name(mine), 1))
    if not dealer_qualifies(theirs):
        return "no_qualify", bonus + 2 * ante
    if mine > theirs:
        return "win", bonus + 4 * ante
    if mine == theirs:
        return "push", 3 * ante
    return "lose", 0


def _poker_table(conn):
    _table(conn)
    conn.execute("CREATE TABLE IF NOT EXISTS casino_poker (user_id INTEGER PRIMARY KEY, ante INTEGER NOT NULL, "
                 "deck TEXT NOT NULL, player TEXT NOT NULL, dealer TEXT NOT NULL, board TEXT NOT NULL, at INTEGER NOT NULL)")


def _poker_hand(conn, user_id):
    row = conn.execute("SELECT * FROM casino_poker WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return {"ante": row["ante"], "player": json.loads(row["player"]), "dealer": json.loads(row["dealer"]),
            "board": json.loads(row["board"])}


def _poker_view(hand, over=False, result=None, won=0, stake=None, coins=None):
    """Before the call: the player's cards and the flop; at the end, everything (the dealer's cards and both hands)."""
    board = hand["board"] if over else hand["board"][:3]
    mine = best_hand(hand["player"] + board)
    out = {"ante": hand["ante"], "player": hand["player"], "board": board, "dealer": hand["dealer"] if over else ["??", "??"],
           "hand": hand_name(mine[0]), "best": mine[1], "over": over}
    if over:
        theirs = best_hand(hand["dealer"] + hand["board"])
        out.update(result=result, won=won, bet=stake, dealer_hand=hand_name(theirs[0]), dealer_best=theirs[1],
                   qualifies=dealer_qualifies(theirs[0]))
    if coins is not None:
        out["coins"] = coins
    return out


def poker_state(user_id):
    with db() as conn:
        _poker_table(conn)
        hand = _poker_hand(conn, user_id)
    return _poker_view(hand) if hand else None


def poker(user_id, action, ante=None, rng=RNG):
    """deal (with `ante`), call or fold. The hand is kept in the database (it survives a restart)."""
    tracked = None
    with db() as conn:
        _poker_table(conn)
        hand = _poker_hand(conn, user_id)
        if action == "deal":
            if hand is not None:
                raise CasinoError("Finish this hand first.")
            ante = _amount(ante)
            if ante > POKER_MAX_ANTE:
                raise CasinoError(f"The ante goes up to {POKER_MAX_ANTE:,} coins (calling costs twice the ante).")
            _take(conn, user_id, ante, ante * POKER_WORST)
            conn.execute("UPDATE casino SET reserved = reserved + ? WHERE id = 1", (ante * POKER_WORST,))
            deck = new_deck(rng, decks=1)                 # poker: one deck (no card twice)
            hand = {"ante": ante, "player": [deck.pop(), deck.pop()], "dealer": [deck.pop(), deck.pop()],
                    "board": [deck.pop() for _ in range(5)]}
            conn.execute("INSERT INTO casino_poker (user_id, ante, deck, player, dealer, board, at) VALUES (?, ?, '[]', ?, ?, ?, ?)",
                         (user_id, ante, json.dumps(hand["player"]), json.dumps(hand["dealer"]), json.dumps(hand["board"]),
                          int(time.time())))
            return _poker_view(hand, coins=_coins(conn, user_id))
        if hand is None:
            raise CasinoError("Deal a new hand first.")
        ante = hand["ante"]
        if action == "fold":
            result, won, stake = "fold", 0, ante
        elif action == "call":
            if not conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ? AND coins >= ?",
                                (2 * ante, user_id, 2 * ante)).rowcount:
                raise CasinoError("You don't have enough coins to call (twice the ante). You can fold.")
            conn.execute("UPDATE casino SET bank = bank + ?, wagered = wagered + ? WHERE id = 1", (2 * ante, 2 * ante))
            result, won = poker_settle(hand["player"], hand["dealer"], hand["board"], ante)
            stake = 3 * ante
        else:
            raise CasinoError("That doesn't look right. Check the values and try again.")
        conn.execute("DELETE FROM casino_poker WHERE user_id = ?", (user_id,))
        conn.execute("UPDATE casino SET reserved = MAX(0, reserved - ?) WHERE id = 1", (ante * POKER_WORST,))
        _pay(conn, user_id, won)
        out = _poker_view(hand, True, result, won, stake, _coins(conn, user_id))
    _played(user_id, stake, won)
    _track(user_id, poker_win=int(result in ("win", "no_qualify")), poker_royal=int(result != "fold" and out["hand"] == "royal_flush"))
    return out


def odds():
    """The odds the Activity shows, per game."""
    return {"roulette": {"edge": round(100 / 37, 2), "pockets": 37},
            "slots": {"rtp": round(100 * slots_rtp(), 1), "reel": REEL, "pay3": PAY3, "two_cherries": TWO_CHERRIES},
            "blackjack": {"edge": 1.2, "decks": DECKS},
            "poker": {"edge": 2.2, "pays": POKER_PAYS, "max_ante": POKER_MAX_ANTE}}
