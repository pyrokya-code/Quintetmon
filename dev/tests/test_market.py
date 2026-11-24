"""Item drops (loot.py) and the market (market.py): every droppable item has one rarity, the sources' tables, bad-luck
protection, themed rolls; listing, buying with the tax going to the lottery pool, cancelling, expiring."""
import random
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import loot as L, market as M
from pokebot.items import ITEMS, add_item, get_inventory

# ---- every item but the custom Mega Stone has exactly one rarity -------------------------------------------------------
all_slugs = [s for pool in L.POOLS.values() for s in pool]
assert len(all_slugs) == len(set(all_slugs)) == 227, (len(all_slugs), len(set(all_slugs)))
assert set(all_slugs) == set(ITEMS) - {"zuper-ampharosite"}, set(ITEMS) ^ set(all_slugs)
assert {t: len(p) for t, p in L.POOLS.items()} == {"common": 33, "uncommon": 70, "rare": 79, "epic": 28, "legendary": 17}
assert L.RARITY["leftovers"] == "epic" and L.RARITY["gengarite"] == "legendary" and L.RARITY["audinite"] == "uncommon"
assert L.RARITY["jolly-mint"] == "uncommon" and L.RARITY["charcoal"] == "uncommon" and L.RARITY["gold-bottle-cap"] == "legendary"
assert L.RARITY["rusted-sword"] == "legendary" and L.RARITY["rusted-shield"] == "epic" and L.RARITY["firium-z"] == "rare"
for source, (_, weights) in L.SOURCES.items():
    assert abs(sum(weights.values()) - 100) < 1e-6, source
assert "common" not in L.SOURCES["gym"][1] and L.SOURCES["boss"][1] == {"epic": 80, "legendary": 20}
print("rarities ok")

# ---- rolls: chance, pity, themes ------------------------------------------------------------------------------------
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100000)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (2, 'Gary', 100000)")
rng = random.Random(1)
drops = [L.roll(1, "wild", rng=rng) for _ in range(2000)]
got = [d for d in drops if d]
assert 900 < len(got) < 1100, len(got)                                # about half of the wins
assert sum(get_inventory(1).values()) == sum(q for _, _, q in got)
# bad luck: never 15 rolls in a row without a rare or better
streak, worst = 0, 0
for slug, tier, _qty in got:
    streak = 0 if L.RARITIES.index(tier) >= 2 else streak + 1
    worst = max(worst, streak)
assert worst < L.PITY_RARE, worst
assert L.pick_rarity({"common": 100}, since_rare=14) == "rare" and L.pick_rarity({"common": 100}, since_epic=39) == "epic"
assert L.pick_rarity({"common": 100}, since_rare=3) == "common"
# a gym always drops, never common; a themed roll favours its type
gym = [L.roll(2, "gym", theme="Fire", rng=rng) for _ in range(300)]
assert all(gym) and all(t != "common" for _, t, _ in gym)
fire = sum(1 for s, _, _ in gym if L.ITEM_TYPES.get(s) == "Fire")
assert fire > 60, fire
assert all(t in ("epic", "legendary") for _, t, _ in (L.roll(2, "boss", rng=rng) for _ in range(50)))
assert L.trail_type("Fire Trail") == "Fire" and L.trail_type("Wild Area") is None and L.trail_type(None) is None
assert L.drop_line(("leftovers", "epic", 1)) == "Item found: **Leftovers** (Epic)!"
assert L.drop_line(("ultra-ball", "uncommon", 7)) == "Item found: **Ultra Ball x7** (Uncommon)!"
# balls come in packs of 5-10, the Master Ball alone; Poke Balls can be sold
for _ in range(200):
    d = L.roll(2, "wild", rng=rng)
    if d and d[0] in L.BALL_PACKS:
        assert 5 <= d[2] <= 10, d
    elif d:
        assert d[2] == 1, d
with db() as c: add_item(c, 2, "poke-ball", 5)
assert M.sellable("poke-ball") and M.sellable("master-ball")
print("rolls ok")

# ---- the market ------------------------------------------------------------------------------------------------------
with db() as c:
    c.execute("DELETE FROM items")
    add_item(c, 1, "leftovers", 3)
    add_item(c, 1, "jolly-mint", 1)
for bad in (lambda: M.create_listing(1, "leftovers", 5, 100),            # more than owned
            lambda: M.create_listing(1, "leftovers", 1, 0),              # free
            lambda: M.create_listing(1, "zuper-ampharosite", 1, 10)):     # not sellable
    try:
        bad(); raise AssertionError("should be refused")
    except M.MarketError:
        pass
lid = M.create_listing(1, "leftovers", 2, 10_000, now=1000)
assert get_inventory(1)["leftovers"] == 1                            # out of the bag while listed
try:
    M.buy(1, lid, 1, now=1001); raise AssertionError("own listing")
except M.MarketError:
    pass
try:
    M.buy(2, lid, 3, now=1001); raise AssertionError("more than listed")
except M.MarketError:
    pass
sale = M.buy(2, lid, 1, now=1001)
assert sale == {"slug": "leftovers", "quantity": 1, "total": 10_000, "tax": 500, "seller_id": 1}
with db() as c:
    coins = {r["user_id"]: r["coins"] for r in c.execute("SELECT user_id, coins FROM trainers")}
assert coins == {1: 109_500, 2: 90_000} and M.pool() == 500 and get_inventory(2)["leftovers"] == 1
assert [l["quantity"] for l in M.listings(now=1002)] == [1] and M.last_prices() == {"leftovers": 10_000}
with db() as c: c.execute("UPDATE trainers SET coins = 5 WHERE user_id = 2")
try:
    M.buy(2, lid, 1, now=1002); raise AssertionError("too poor")
except M.MarketError:
    pass
# cancel gives the rest back; nobody else can cancel it
lid2 = M.create_listing(1, "jolly-mint", 1, 300, now=1000)
try:
    M.cancel_listing(2, lid2); raise AssertionError("not theirs")
except M.MarketError:
    pass
assert M.cancel_listing(1, lid2) == ("jolly-mint", 1) and get_inventory(1)["jolly-mint"] == 1
# search and rarity filters, and expiry gives the items back
assert [l["item_slug"] for l in M.listings(search="left", now=1002)] == ["leftovers"]
assert M.listings(rarity="common", now=1002) == [] and len(M.listings(rarity="epic", now=1002)) == 1
assert M.expire(now=1000 + M.LISTING_HOURS * 3600) == 1 and get_inventory(1)["leftovers"] == 2
try:
    M.buy(2, lid, 1, now=1000 + M.LISTING_HOURS * 3600); raise AssertionError("expired")
except M.MarketError:
    pass
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM market_sales").fetchone()[0] == 1          # every sale is recorded
print("MARKET TESTS PASSED")
