"""Quintetos: the training currency that replaced Mints, Bottle Caps and the Ability Capsule / Patch."""
import asyncio, json, math
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import quintetos as QT
from pokebot.items import ITEMS, add_item, get_inventory
from pokebot.gamedata import STAT_KEYS

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (701, 'Q', 0), (702, 'R', 0), (703, 'S', 0)")

# ---- prizes: a pseudo item that becomes balance, never a bag item, never sellable ----
assert [ITEMS[QT.prize_slug(n)]["amount"] for n in QT.PRIZES] == [1, 3, 5, 10, 12, 15]
assert all(ITEMS[QT.prize_slug(n)]["category"] == "currency" for n in QT.PRIZES)
with db() as c:
    add_item(c, 701, "quintetos-12", 2)
assert QT.balance(701) == 24 and not get_inventory(701)
from pokebot.market import sellable
assert not any(sellable(QT.prize_slug(n)) for n in QT.PRIZES)
assert QT.retired_value("jolly-mint") == 1 and QT.retired_value("gold-bottle-cap") == 15 and QT.retired_value("leftovers") == 0
print("prizes ok")

# ---- prices: a perfect Pokemon from a fresh catch costs ~220; a month of daily + 1 vote buys 2-3 ----
row = {"pokemon_id": 25, "ivs": json.dumps({k: 15 for k in STAT_KEYS}), "nature": "Hardy", "ability": "Static", "is_hidden_ability": 0, "gender": "M"}
base = {"std_abilities": ["Static"], "hidden_abilities": ["Lightning Rod"]}
perfect = {"ivs": {k: 31 for k in STAT_KEYS}, "nature": "Timid", "ability": "Lightning Rod", "gender": "F"}
cost, up, lines = QT.plan(row, base, 4, perfect)
assert cost == math.ceil(96 * 1.5) + 30 + 40 + 10 == 224, cost
assert json.loads(up["ivs"]) == {k: 31 for k in STAT_KEYS} and up["nature"] == "Timid" and up["gender"] == "F", up
assert 2 <= 530 / cost <= 3
# nothing changes when nothing would change; the same nature / ability / gender isn't charged
try: QT.plan(row, base, 4, {"nature": "Hardy", "ability": "Static", "gender": "M"}); raise AssertionError("no-op")
except QT.EditError: pass
# Ditto (it stays after breeding): no IV changes, up or down; its nature still can
ditto = {**row, "pokemon_id": 132}
for ivs in ({"speed": 31}, {"attack": 0}):
    try: QT.plan(ditto, base, -1, {"ivs": ivs}); raise AssertionError("ditto ivs")
    except QT.EditError as e: assert "Ditto" in str(e)
assert QT.plan(ditto, base, -1, {"nature": "Timid", "ivs": {k: 15 for k in STAT_KEYS}})[0] == 30
print("prices ok")

# ---- edit: paid inside the write, from the row as it is then (two devices at once pay only once) ----
async def fake_species(r):
    await asyncio.sleep(0.02)
    return base, 4
QT._species = fake_species
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves, nature, ability, gender) "
              "VALUES (702, 1, 25, 'Pikachu', 10, 1, ?, '{}', '[]', 'Hardy', 'Static', 'M')", (row["ivs"],))
    QT.add(c, 702, 60)
async def both(): return await asyncio.gather(QT.edit(702, 1, {"ability": "Lightning Rod"}), QT.edit(702, 1, {"ability": "Lightning Rod"}),
                                              return_exceptions=True)
res = run(both())
assert sum(isinstance(r, dict) for r in res) == 1 and sum(isinstance(r, QT.EditError) for r in res) == 1, res
assert QT.balance(702) == 20
with db() as c:
    r = c.execute("SELECT ability, is_hidden_ability FROM pokedex WHERE user_id = 702 AND id = 1").fetchone()
    assert (r["ability"], r["is_hidden_ability"]) == ("Lightning Rod", 1), dict(r)
try: run(QT.edit(702, 1, {"nature": "Bold"})); raise AssertionError("broke")       # 30 > 20
except QT.EditError as e: assert "enough" in str(e)
try: run(QT.edit(703, 1, {"nature": "Bold"})); raise AssertionError("not yours")
except QT.EditError as e: assert "isn't yours" in str(e)
from pokebot.checks import ACTIVE_BATTLES
ACTIVE_BATTLES.add(702)
try: run(QT.edit(702, 1, {"gender": "F"})); raise AssertionError("in battle")
except QT.EditError: pass
ACTIVE_BATTLES.discard(702)
assert run(QT.edit(702, 1, {"gender": "F"}))["balance"] == 10
print("edit ok")

# ---- once: retired items in bags and on the market become Quintetos ----
with db() as c:
    c.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (703, 'adamant-mint', 3), (703, 'ability-patch', 1), (703, 'leftovers', 1)")
    c.execute("INSERT INTO market_listings (seller_id, item_slug, quantity, price, created_at, expires_at) VALUES (703, 'gold-bottle-cap', 2, 99, 0, 9)")
assert QT.convert_retired_once() == {703: 3 + 12 + 30}
assert QT.balance(703) == 45 and get_inventory(703) == {"leftovers": 1}
with db() as c:
    assert not c.execute("SELECT 1 FROM market_listings WHERE seller_id = 703").fetchone()
assert QT.convert_retired_once() is None and QT.balance(703) == 45
print("QUINTETOS TESTS PASSED")

# ---- free natures: neutral + Lax / Gentle cost nothing on the Training page and are never rolled -------------------
from pokebot.gamedata import FREE_NATURES, ROLLED_NATURES, NATURES as _NAT
assert set(FREE_NATURES) == {n for n, v in _NAT.items() if not v["plus"]} | {"Lax", "Gentle"}
assert len(ROLLED_NATURES) == 18 and not set(ROLLED_NATURES) & set(FREE_NATURES)
_adamant = {**row, "nature": "Adamant"}
for _n in FREE_NATURES:
    assert QT.plan(_adamant, base, 4, {"nature": _n})[0] == 0, _n
assert QT.plan(_adamant, base, 4, {"nature": "Jolly"})[0] == 30
from pokebot.builder import build_pokemon as _bp
async def _rolled():
    return {p["nature"] for p in [await _bp(25, level=5) for _ in range(300)] if p}
_seen = asyncio.run(_rolled())
assert len(_seen) == 18 and not _seen & set(FREE_NATURES), _seen       # new Pokemon: only the 18 others
print("free natures ok")
