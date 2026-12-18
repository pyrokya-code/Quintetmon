"""Item drops (loot.py) and the market (market.py): every droppable item has one rarity, the sources' tables, bad-luck
protection; listing, buying with the tax going to the lottery pool, cancelling, expiring."""
import json, random
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import loot as L, market as M
from pokebot.items import ITEMS, add_item, get_inventory

# ---- every item but the custom Mega Stone has exactly one rarity -------------------------------------------------------
all_slugs = [s for pool in L.POOLS.values() for s in pool]
assert len(all_slugs) == 299 and len(set(all_slugs)) == 279, (len(all_slugs), len(set(all_slugs)))   # (21x "quintetos-1": the Mints' odds)
assert all_slugs.count("quintetos-1") == 21 and len(set(all_slugs) - {"quintetos-1"}) == len(all_slugs) - 21
BUILT_IN = {s for s, d in ITEMS.items() if d.get("built_in")}                 # Arceus' plates, Silvally's memories
assert len(BUILT_IN) == 34 and "flame-plate" in BUILT_IN and "fire-memory" in BUILT_IN
assert set(all_slugs) == set(ITEMS) - {"zuper-ampharosite"} - BUILT_IN - set(L.PRIZE_RARITY), set(ITEMS) ^ set(all_slugs)
assert {t: len(p) for t, p in L.POOLS.items()} == {"common": 45, "uncommon": 78, "rare": 112, "epic": 45, "legendary": 19}
assert L.RARITY["leftovers"] == "epic" and L.RARITY["gengarite"] == "legendary" and L.RARITY["audinite"] == "uncommon"
assert L.RARITY["quintetos-1"] == "rare" and L.RARITY["quintetos-3"] == "epic" and L.RARITY["quintetos-5"] == "legendary" and L.RARITY["charcoal"] == "uncommon" and "quintetos-15" not in L.RARITY and "quintetos-12" not in L.RARITY
assert not M.sellable("quintetos-5") and M.sellable("charcoal")             # Quintetos are never sold
assert L.RARITY["rusted-sword"] == "legendary" and L.RARITY["rusted-shield"] == "epic" and L.RARITY["firium-z"] == "rare"
for source, (_, weights) in L.SOURCES.items():
    assert abs(sum(weights.values()) - 100) < 1e-6, source
assert "common" not in L.SOURCES["gym"][1] and L.SOURCES["boss"][1] == {"rare": 50, "epic": 45, "legendary": 5}
print("rarities ok")

# ---- berries already in the bag drop less (weight / (1 + how many)) ----------------------------------------------------
class Grab:
    def choices(self, pool, weights):
        self.w = dict(zip(pool, weights)); return [pool[0]]
g = Grab()
L.pick_item("common", g)
assert g.w["sitrus-berry"] == 1 and g.w["poke-ball"] == L.BALL_WEIGHT
L.pick_item("common", g, {"sitrus-berry": 3, "oran-berry": 1})
assert g.w["sitrus-berry"] == 0.25 and g.w["oran-berry"] == 0.5 and g.w["lum-berry"] == 1 and g.w["poke-ball"] == L.BALL_WEIGHT
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (99, 'Berry', 0)")
    add_item(c, 99, "sitrus-berry", 4); add_item(c, 99, "charcoal", 2)
    assert L.owned_items(c, 99) == {"sitrus-berry": 4, "charcoal": 2}
    add_item(c, 99, "gengarite", 1); add_item(c, 99, "firium-z", 2)
    c.execute("INSERT INTO pokedex (id, user_id, pokemon_id, pokemon_name, level, slot, held_item) VALUES (9901, 99, 115, 'Kangaskhan', 50, 1, 'kangaskhanite')")
    c.execute("INSERT INTO pokedex (id, user_id, pokemon_id, pokemon_name, level, slot, held_item) VALUES (9902, 99, 143, 'Snorlax', 50, 2, 'leftovers')")
    assert L.owned_items(c, 99) == {"sitrus-berry": 4, "charcoal": 2, "gengarite": 1, "firium-z": 2,
                                    "kangaskhanite": 1, "leftovers": 1}
    c.execute("DELETE FROM pokedex WHERE user_id = 99")
    c.execute("DELETE FROM items WHERE user_id = 99"); c.execute("DELETE FROM trainers WHERE user_id = 99")
import random as _random
_r = _random.Random(1)                                     # (its own generator: the rest of the file keeps its seed)
counts = {}
for _ in range(3000):
    s_ = L.pick_item("common", _r, {"sitrus-berry": 9})
    counts[s_] = counts.get(s_, 0) + 1
assert counts.get("sitrus-berry", 0) < counts.get("lum-berry", 0) / 4, counts   # 1/10 of the weight
# items a team only uses one of: each copy owned x DUP_FACTOR (a second Gengarite: 0.15, a third: 0.0225)
assert {"gengarite", "red-orb", "firium-z", "pikanium-z", "light-ball", "damp-rock", "light-clay"} <= L.SINGLE_COPY
assert "leftovers" not in L.SINGLE_COPY and "choice-scarf" not in L.SINGLE_COPY
L.pick_item("legendary", g, {"gengarite": 1, "kangaskhanite": 2, "master-ball": 3})
assert g.w["gengarite"] == L.DUP_FACTOR and abs(g.w["kangaskhanite"] - L.DUP_FACTOR ** 2) < 1e-12
assert g.w["master-ball"] == 1 and g.w["salamencite"] == 1
L.pick_item("epic", g, {"leftovers": 5})
assert g.w["leftovers"] == 1                                # useful on several members: free up to 5
L.pick_item("epic", g, {"leftovers": 6, "life-orb": 7, "quintetos-3": 40})
assert g.w["leftovers"] == L.DUP_FACTOR and abs(g.w["life-orb"] - L.DUP_FACTOR ** 2) < 1e-12   # a 7th is useless
assert g.w["quintetos-3"] == 1
L.pick_item("common", g, {"air-balloon": 6, "poke-ball": 500, "great-ball": 90, "sitrus-berry": 6})
assert g.w["air-balloon"] == L.DUP_FACTOR and g.w["poke-ball"] == L.BALL_WEIGHT and g.w["great-ball"] == 1
assert abs(g.w["sitrus-berry"] - L.DUP_FACTOR / 7) < 1e-12
_counts = {}
for _ in range(4000):
    s_ = L.pick_item("legendary", _r, {"gengarite": 1})
    _counts[s_] = _counts.get(s_, 0) + 1
assert _counts.get("gengarite", 0) < _counts.get("salamencite", 0) / 3, _counts
print("berry damping ok")

# ---- rolls: chance, pity -------------------------------------------------------------------------------------------
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100000)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (2, 'Gary', 100000)")
rng = random.Random(1)
drops = [L.roll(1, "wild", rng=rng) for _ in range(2000)]
got = [d for d in drops if d]
assert 430 < len(got) < 570, len(got)                                 # about a quarter of the wins (25%)
from pokebot.quintetos import balance as _qt
assert sum(get_inventory(1).values()) == sum(q for s, _, q in got if not s.startswith("quintetos-"))
assert _qt(1) == 0 and not any(s.startswith("quintetos-") or s == "master-ball" for s, _, _q in got)   # wild: neither (Dec 16)
# bad luck: never 20 rolls in a row without a rare or better
streak, worst = 0, 0
for slug, tier, _qty in got:
    streak = 0 if L.RARITIES.index(tier) >= 2 else streak + 1
    worst = max(worst, streak)
assert worst < L.PITY_RARE, worst
assert L.pick_rarity({"common": 100}, since_rare=19) == "rare" and L.pick_rarity({"common": 100}, since_epic=59) == "epic"
assert L.pick_rarity({"common": 100}, since_rare=3) == "common"
# a gym rematch always drops, a rare at least; no item type is favoured anywhere
gym = [L.roll(2, "gym", rng=rng) for _ in range(300)]
assert all(gym) and all(L.RARITIES.index(t) >= 2 for _, t, _ in gym)
assert L.SOURCES["gym"][1] == {"rare": 60, "epic": 39, "legendary": 1}
assert not hasattr(L, "trail_type") and not hasattr(L, "THEMED_SHARE")
# the Poke Ball: much likelier than the other common items (the other balls: like any item)
import random as _r
_g = _r.Random(1)
picks = [L.pick_item("common", _g) for _ in range(20000)]
share = picks.count("poke-ball") / len(picks)
n = len(L.POOLS["common"])
assert abs(share - L.BALL_WEIGHT / (n + L.BALL_WEIGHT - 1)) < 0.006 and share > 1 / n, share
great = picks.count("great-ball") / len(picks)
assert abs(great - 1 / (n + L.BALL_WEIGHT - 1)) < 0.006, great
assert all(t in ("rare", "epic", "legendary") for _, t, _ in (L.roll(2, "boss", rng=rng) for _ in range(50)))
assert L.drop_line(("leftovers", "epic", 1)) == "Item found: **Leftovers** (Epic)!"
assert L.drop_line(("ultra-ball", "uncommon", 7)) == "Item found: **Ultra Ball x7** (Uncommon)!"
# balls come in packs: Poke / Great 5, Quick 20, Ultra 10, the Master Ball alone; Poke / Great Balls: shop only
for _ in range(200):
    d = L.roll(2, "wild", rng=rng)
    if d and d[0] in L.BALL_PACKS:
        assert d[2] == L.BALL_PACKS[d[0]] and L.BALL_PACKS["poke-ball"] == L.BALL_PACKS["great-ball"] == 5, d
    elif d:
        assert d[2] == 1, d
with db() as c: add_item(c, 2, "poke-ball", 5)
assert not M.sellable("poke-ball") and not M.sellable("great-ball") and M.sellable("master-ball") and M.sellable("ultra-ball")
assert M.tradable("poke-ball")                                       # (guild storage still takes them)
try:
    M.create_listing(2, "poke-ball", 5, 10); raise SystemExit("listed Poke Balls")
except M.MarketError:
    pass
# the beaten Pokemon's rarity: rare / epic / legendary weights up, out of common, the total unchanged
w = L.SOURCES["wild"][1]
for tier, mult in L.SPECIES_BOOST.items():
    b = L.boosted(w, tier)
    assert abs(sum(b.values()) - 100) < 1e-9 and b["uncommon"] == 22
    assert abs(b["legendary"] - w["legendary"] * mult) < 1e-9 and b["common"] <= w["common"]
assert {k: round(v, 3) for k, v in L.boosted(w, "legendary").items()} == {"common": 72.0, "uncommon": 22, "rare": 4.6, "epic": 1.2, "legendary": 0.2}
print("rolls ok")

# ---- the market ------------------------------------------------------------------------------------------------------
with db() as c:
    c.execute("DELETE FROM items")
    add_item(c, 1, "leftovers", 3)
    add_item(c, 1, "mystic-water", 1)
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
lid2 = M.create_listing(1, "mystic-water", 1, 300, now=1000)
try:
    M.cancel_listing(2, lid2); raise AssertionError("not theirs")
except M.MarketError:
    pass
assert M.cancel_listing(1, lid2) == ("mystic-water", 1) and get_inventory(1)["mystic-water"] == 1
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

# ---- Pokemon on the market: out of the seller's hands while listed, to the buyer's box, back when cancelled / expired
IV = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
with db() as c:
    c.execute("UPDATE trainers SET coins = 100000 WHERE user_id IN (1, 2)")
    for i, (dex, name, slot, box) in enumerate(((25, "pikachu", 1, None), (94, "gengar", 2, None), (297, "hariyama", None, 1),
                                                 (90001, "zuper-ampharos", None, 2)), start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, ivs, evs, moves, "
                  "held_item) VALUES (1, ?, ?, ?, 50, ?, ?, ?, '{}', '[\"tackle\"]', ?)",
                  (100 + i, dex, name, slot, box, IV, "life-orb" if name == "gengar" else None))
def party(uid):
    with db() as c:
        return {r["slot"]: r["pokemon_name"] for r in c.execute("SELECT slot, pokemon_name FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (uid,))}
for bad in (lambda: M.list_pokemon(1, 104, 500),        # custom
            lambda: M.list_pokemon(2, 101, 500),        # not theirs
            lambda: M.list_pokemon(1, 101, 0)):         # free
    try:
        bad(); raise AssertionError("should be refused")
    except M.MarketError:
        pass
before_orb = get_inventory(1).get("life-orb", 0)
lid = M.list_pokemon(1, 101, 5000, now=2000)               # Pikachu, party slot 1
assert party(1) == {1: "gengar"}                           # the party closed the gap
try:
    M.list_pokemon(1, 102, 5000); raise AssertionError("the last one in the party")
except M.MarketError:
    pass
lid2 = M.list_pokemon(1, 103, 7000, now=2000)              # Hariyama from the box
assert [l["pokemon_name"] for l in M.pokemon_listings(exclude_seller=2, now=2001)] == ["pikachu", "hariyama"] or \
       {l["pokemon_name"] for l in M.pokemon_listings(now=2001)} == {"pikachu", "hariyama"}
sale = M.buy_pokemon(2, lid, now=2001)
assert sale["total"] == 5000 and sale["tax"] == 250
with db() as c:
    got = c.execute("SELECT * FROM pokedex WHERE user_id = 2 AND pokemon_name = 'pikachu'").fetchone()
    assert got and got["box_slot"] is not None and got["slot"] is None and json.loads(got["ivs"])["speed"] == 31
    coins = {r["user_id"]: r["coins"] for r in c.execute("SELECT user_id, coins FROM trainers WHERE user_id IN (1, 2)")}
assert coins == {1: 104750, 2: 95000}, coins
try:
    M.buy_pokemon(2, lid, now=2002); raise AssertionError("already sold")
except M.MarketError:
    pass
assert M.cancel_pokemon(1, lid2) == "hariyama"
with db() as c:
    assert c.execute("SELECT box_slot FROM pokedex WHERE user_id = 1 AND pokemon_name = 'hariyama'").fetchone()[0] is not None
# the held item stays with the seller; an unsold Pokemon comes back when its time is up
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, held_item) "
              "VALUES (1, 120, 65, 'alakazam', 40, 3, ?, '{}', '[\"tackle\"]', 'choice-specs')", (IV,))
M.list_pokemon(1, 120, 900, now=3000)
assert get_inventory(1).get("choice-specs") == 1
assert M.expire(now=3000 + M.LISTING_HOURS * 3600) >= 1 and not M.pokemon_listings(now=3000 + M.LISTING_HOURS * 3600)
with db() as c:
    back = c.execute("SELECT held_item, box_slot FROM pokedex WHERE user_id = 1 AND pokemon_name = 'alakazam'").fetchone()
assert back and back["held_item"] is None and back["box_slot"] is not None
# a fused Pokemon sells as one: its partner travels inside it and comes out (for the new owner) when unfused
partner = json.dumps({"pokemon_id": 644, "pokemon_name": "zekrom", "level": 70, "moves": "[]", "ivs": IV, "evs": "{}"})
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves, form, fused_with) "
              "VALUES (1, 130, 646, 'kyurem', 70, 9, ?, '{}', '[\"tackle\"]', 'black', ?)", (IV, partner))
lf = M.list_pokemon(1, 130, 1000, now=4000)
M.buy_pokemon(2, lf, now=4001)
with db() as c:
    k = c.execute("SELECT form, fused_with FROM pokedex WHERE user_id = 2 AND pokemon_name = 'kyurem'").fetchone()
assert k["form"] == "black" and json.loads(k["fused_with"])["pokemon_name"] == "zekrom"
# the seller's DM names the buyer
import asyncio as _aio
import pokebot.alerts as AL
from pokebot import activity_api as AA
sent = []
async def fake_alert(uid, title, text, kind=None): sent.append((uid, title, text))
AL.send_alert = fake_alert
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (555, 'Gary', 0)")
_aio.new_event_loop().run_until_complete(AA._tell_seller({"slug": "leftovers", "quantity": 2, "total": 1000, "tax": 50, "seller_id": 1}, 555))
assert sent[-1] == (1, "Market sale", "Gary bought 2x Leftovers from you for 950 coins (after the 50 coin tax)."), sent

# the box's filters on the market's Pokemon (Activity: /api/market?mq=...), favorites and items left out
def lst(i, name, dex, ivs, level, shiny=0, nature="Jolly", gender="M"):
    return {"id": i, "data": {"pokemon_id": dex, "pokemon_name": name, "level": level, "shiny": shiny, "nature": nature,
                              "gender": gender, "ability": "static", "is_hidden_ability": 0,
                              "ivs": json.dumps(dict(zip(["hp", "attack", "defense", "special-attack", "special-defense", "speed"], ivs)))}}
L3 = [lst(1, "pikachu", 25, [31] * 6, 10), lst(2, "eevee", 133, [0] * 6, 50, shiny=1, gender="F"),
      lst(3, "pikachu", 25, [20] * 6, 30, nature="Timid")]
F = lambda q: [l["id"] for l in _aio.new_event_loop().run_until_complete(AA._filter_mon_listings(L3, q))]
assert F("") == [1, 2, 3] and F("pikachu") == [1, 3] and F("shiny") == [2] and F("6iv") == [1]
assert F("nature:timid") == [3] and F("hembra") == [2] and F("sort:iv") == [1, 3, 2] and F("sort:level:asc") == [1, 3, 2]
assert F("fav") == [1, 2, 3] and F("item") == [1, 2, 3]                  # not market filters: ignored
assert F("pikachu sort:recent:asc") == [3, 1] and F("lv>=30 sort:level") == [2, 3]
print("market filters ok")
print("MARKET TESTS PASSED")

# ---- quick sell to the shop: Poke Ball 5, Great Ball 10, nothing else ---------------------------------------------
from pokebot.market import quick_sell, QUICK_SELL, MarketError
assert QUICK_SELL == {"poke-ball": 5, "great-ball": 10}
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (77, 'Shop', 0)")
    add_item(c, 77, "poke-ball", 30); add_item(c, 77, "great-ball", 4); add_item(c, 77, "ultra-ball", 2)
assert quick_sell(77, "poke-ball", 20) == 100 and quick_sell(77, "great-ball", 4) == 40
for args in (("ultra-ball", 1), ("poke-ball", 11), ("poke-ball", 0)):
    try:
        quick_sell(77, *args); raise SystemExit(f"sold {args}")
    except MarketError:
        pass
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 77").fetchone()["coins"] == 140
assert get_inventory(77).get("poke-ball") == 10 and not get_inventory(77).get("great-ball")
print("quick sell ok")
