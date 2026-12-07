"""Measures the casino's blackjack house edge (pokebot/casino.py's rules) by simulating basic strategy.

    python3 dev/tools/bj_edge.py [hands] [--no-split]

6 decks shuffled every hand, the dealer hits soft 17 and peeks, blackjack 3:2, double on two cards (after a split too),
one split (split aces: one card each, a 21 after a split is not a blackjack). Prints the edge in % of the first bet.
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pokebot.casino import DECKS, RANKS, SUITS, card_value, dealer_plays, hand_total, is_blackjack, settle  # noqa: E402

DECK = [r + s for r in RANKS for s in SUITS] * DECKS


def hard(total, up):
    if total >= 17: return "S"
    if total >= 13: return "S" if up <= 6 else "H"
    if total == 12: return "S" if 4 <= up <= 6 else "H"
    if total == 11: return "D"
    if total == 10: return "D" if up <= 9 else "H"
    if total == 9: return "D" if 3 <= up <= 6 else "H"
    return "H"


def soft(total, up):
    if total >= 20: return "S"
    if total == 19: return "D" if up == 6 else "S"
    if total == 18: return "D" if up <= 6 else "S" if up <= 8 else "H"
    if total == 17: return "D" if 3 <= up <= 6 else "H"
    if total in (15, 16): return "D" if 4 <= up <= 6 else "H"
    return "D" if 5 <= up <= 6 and total >= 13 else "H"


def split_it(v, up):
    return {11: True, 8: True, 10: False, 5: False, 9: up in (2, 3, 4, 5, 6, 8, 9), 7: up <= 7, 6: up <= 6,
            4: up in (5, 6), 3: up <= 7, 2: up <= 7}[v]


def play(cards, up, deck, can_double):
    """Plays one hand; returns doubled."""
    while True:
        total, is_soft = hand_total(cards)
        if total >= 21:
            return False
        act = (soft if is_soft else hard)(total, up)
        if act == "D" and not (can_double and len(cards) == 2):
            act = "S" if (is_soft and total >= 18) else "H"
        if act == "S":
            return False
        cards.append(deck.pop())
        if act == "D":
            return True


def one(rng, splits=True):
    deck = rng.sample(DECK, 30)
    player, dealer = [deck.pop(), deck.pop()], [deck.pop(), deck.pop()]
    up = card_value(dealer[0])
    if is_blackjack(player) or is_blackjack(dealer):
        return (settle(player, dealer, 2)[1] - 2) / 2          # a stake of 2: 3:2 stays exact in whole coins
    hands = [[player, False]]
    if splits and card_value(player[0]) == card_value(player[1]) and split_it(card_value(player[0]), up):
        aces = player[0][:-1] == "A"
        hands = [[[player[0], deck.pop()], False], [[player[1], deck.pop()], False]]
        if not aces:
            for h in hands:
                h[1] = play(h[0], up, deck, True)
    else:
        hands[0][1] = play(player, up, deck, True)
    if any(hand_total(h[0])[0] <= 21 for h in hands):
        dealer_plays(dealer, deck)
    split = len(hands) > 1
    return sum(settle(h[0], dealer, 2, h[1], split)[1] - (4 if h[1] else 2) for h in hands) / 2


if __name__ == "__main__":
    n = int(next((a for a in sys.argv[1:] if a.isdigit()), 2_000_000))
    rng = random.Random(7)
    net = sum(one(rng, "--no-split" not in sys.argv) for _ in range(n))
    print(f"{n} hands: house edge {-100 * net / n:.2f}%")
