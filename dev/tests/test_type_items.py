"""Arceus' and Silvally's type, chosen on the Pokemon's page: built-in plates / memories (never in a bag), the battle
effects (type, Judgment, Multi-Attack, can't be knocked off), the API and the one-time plate conversion."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import type_items as T
from pokebot.activity_api import pokemon_json, type_choice
from pokebot.battle_items import TYPE_BOOST_ITEMS
from pokebot.builder import arceus_sprite
from pokebot.checks import ACTIVE_BATTLES
from pokebot.engine.core import move_type_for
from pokebot.engine.status_moves import _locked_item
from pokebot.gamedata import MEMORIES, PLATES
from pokebot.items import ITEMS, add_item
from pokebot.loot import RARITY
from pokebot.zmoves import multitype_type

# ---- data ---------------------------------------------------------------------------------------------------------
assert len(PLATES) == 17 and len(MEMORIES) == 17 and "normal-memory" not in MEMORIES
for slug in (*PLATES, *MEMORIES):
    assert ITEMS[slug].get("built_in"), slug
    assert slug not in RARITY, slug                              # no loot, no market
assert multitype_type("fire-memory", "rks-system") == "Fire"
assert multitype_type("fire-memory", "multitype") is None        # a memory means nothing to Arceus
assert multitype_type("flame-plate", "multitype") == "Fire"
silv = {"held_item": "water-memory", "ability": "rks-system", "types": ["Water"]}
assert move_type_for(silv, {"slug": "multi-attack", "type": "Normal"}) == "Water"
assert move_type_for({**silv, "ability": "intimidate"}, {"slug": "multi-attack", "type": "Normal"}) == "Normal"
assert _locked_item({"held_item": "water-memory"}) and _locked_item({"held_item": "flame-plate"})
assert arceus_sprite("https://x/showdown/773.gif", "Fire", 773) == "https://x/showdown/773-fire.gif"
assert arceus_sprite("https://x/showdown/493.gif", "Normal") == "https://x/showdown/493.gif"
print("data ok")

# ---- never in a bag -----------------------------------------------------------------------------------------------
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 1000)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (2, 'Gary', 1000)")
    add_item(c, 1, "flame-plate", 1)
    add_item(c, 1, "fire-memory", 1)
    assert not c.execute("SELECT 1 FROM items WHERE user_id = 1").fetchone()
    def mon(uid, mid, dex, name, item=None, slot=None, box=None):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, held_item) "
                  "VALUES (?, ?, ?, ?, 50, ?, ?, ?)", (uid, mid, dex, name, slot, box, item))
    mon(1, 1, 493, "arceus", slot=1)
    mon(1, 2, 773, "silvally", "leftovers", slot=2)
    mon(1, 3, 25, "pikachu", slot=3)
    mon(1, 4, 493, "arceus", box=1)
print("bag ok")

def held(mid, uid=1):
    with db() as c:
        return c.execute("SELECT held_item FROM pokedex WHERE user_id = ? AND id = ?", (uid, mid)).fetchone()[0]

def bag(slug, uid=1):
    with db() as c:
        r = c.execute("SELECT quantity FROM items WHERE user_id = ? AND item_slug = ?", (uid, slug)).fetchone()
        return r[0] if r else 0

def refused(fn, text):
    try:
        fn()
    except T.TypeError_ as e:
        assert str(e) == text, e
        return
    raise AssertionError("not refused")

# ---- choosing -----------------------------------------------------------------------------------------------------
with db() as c:
    rows = {r["id"]: dict(r) for r in c.execute("SELECT * FROM pokedex WHERE user_id = 1")}
assert T.choice(rows[3]) is None and type_choice(rows[3]) is None
ch = T.choice(rows[1])
assert ch["current"] == "Normal" and len(ch["types"]) == 18 and "Fairy" in ch["types"]
assert T.choice(rows[2])["current"] == "Normal"                  # Leftovers: no memory

assert T.set_type(1, 1, "Fire") == ["Arceus is Fire type now."] and held(1) == "flame-plate"
assert T.set_type(1, 1, "Dragon") == ["Arceus is Dragon type now."] and held(1) == "draco-plate"
assert not bag("flame-plate") and not bag("draco-plate")         # the old plate just goes away
refused(lambda: T.set_type(1, 1, "Dragon"), "Nothing to change.")
assert T.set_type(1, 1, "Normal") == ["Arceus is Normal type now."] and held(1) is None
refused(lambda: T.set_type(1, 1, "Normal"), "Nothing to change.")
# a real item makes room for the memory and goes back to the bag; Normal then leaves nothing on it
assert T.set_type(1, 2, "Ghost") == ["Silvally is Ghost type now.", "Leftovers went back to your bag."]
assert held(2) == "ghost-memory" and bag("leftovers") == 1
assert T.set_type(1, 2, "Normal") == ["Silvally is Normal type now."] and held(2) is None and bag("leftovers") == 1
# Normal with a real item: nothing to change, the item stays
with db() as c:
    c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = 1 AND id = 2")
refused(lambda: T.set_type(1, 2, "Normal"), "Nothing to change.")
assert held(2) == "leftovers"
assert T.set_type(1, 4, "Fairy") and held(4) == "pixie-plate"     # boxed ones too
refused(lambda: T.set_type(1, 3, "Fire"), "Only Arceus and Silvally choose their type.")
refused(lambda: T.set_type(1, 1, "Sound"), "That type doesn't exist.")
refused(lambda: T.set_type(2, 1, "Fire"), "That Pokemon isn't yours.")
ACTIVE_BATTLES.add(1)
refused(lambda: T.set_type(1, 1, "Fire"), "Finish your current battle or trade first!")
ACTIVE_BATTLES.discard(1)
print("choosing ok")

# ---- the API ------------------------------------------------------------------------------------------------------
from pokebot import activity_api as A
from pokebot.i18n import tr
assert tr("Arceus is Fire type now.", "es").startswith("Arceus ahora es de tipo"), tr("Arceus is Fire type now.", "es")
assert tr("Leftovers went back to your bag.", "es").endswith("volvió a tu mochila."), tr("Leftovers went back to your bag.", "es")
assert tr("Only Arceus and Silvally choose their type.", "es") == "Solo Arceus y Silvally eligen su tipo."

class Req:
    def __init__(self, session, body):
        self.headers = {"Authorization": f"Bearer {session}"}
        self.query, self.match_info, self._body = {}, {}, body
    async def json(self): return self._body

LOOP = asyncio.new_event_loop()
ses = A.new_session(1, "Ash")
def post(body):
    r = LOOP.run_until_complete(A.set_type_item(Req(ses, body)))
    return r.status, json.loads(r.text)
assert post({"id": 1, "type": "Steel"}) == (200, {"ok": True, "messages": ["Arceus ahora es de tipo Steel."]}) and held(1) == "iron-plate"
assert post({"id": 3, "type": "Steel"}) == (400, {"ok": False, "messages": ["Solo Arceus y Silvally eligen su tipo."]})
print("api ok")

# ---- the one-time conversion ----------------------------------------------------------------------------------------
booster = {t: s for s, t in TYPE_BOOST_ITEMS.items()}
assert all(t in booster for t in PLATES.values()), set(PLATES.values()) - set(booster)
with db() as c:
    for slug, q in (("flame-plate", 2), ("splash-plate", 1)):
        c.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (2, ?, ?)", (slug, q))
    c.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (2, ?, 1)", (booster["Fire"],))
    c.execute("INSERT INTO market_listings (seller_id, item_slug, quantity, price, created_at, expires_at) "
              "VALUES (2, 'zap-plate', 1, 500, 0, 9999999999)")
    c.execute("UPDATE pokedex SET held_item = 'toxic-plate' WHERE user_id = 1 AND id = 3")       # Pikachu with a plate
    c.execute("UPDATE pokedex SET held_item = 'earth-plate' WHERE user_id = 1 AND id = 1")       # Arceus keeps its own
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, held_item) "
              "VALUES (2, 9, 1, 'bulbasaur', 5, 1, 'fire-memory')")
assert T.convert_plates_once() == 2 + 1 + 1 + 1
assert T.convert_plates_once() is None
assert bag("flame-plate", 2) == 0 and bag(booster["Fire"], 2) == 3 and bag(booster["Water"], 2) == 1
with db() as c:
    assert c.execute("SELECT item_slug FROM market_listings").fetchone()[0] == booster["Electric"]
assert held(3) == booster["Poison"] and held(1) == "earth-plate" and held(9, 2) is None
print("conversion ok")

# ---- the page -------------------------------------------------------------------------------------------------------
poke = {"id": 493, "name": "Arceus", "level": 50, "types": ["Ground"], "nature": "Hardy", "held_item": "earth-plate",
        "moves": [], "max_hp": 1}
with db() as c:
    row = dict(c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND id = 1").fetchone())
out = pokemon_json(poke, row)
assert out["type_choice"] == {"types": out["type_choice"]["types"], "current": "Ground"}
# ---- a plate / memory is the Pokemon's type: taking items off never removes it, and it goes wherever the Pokemon goes
from types import SimpleNamespace as NS
from pokebot.cmds import shop
with db() as c:
    c.execute("DELETE FROM items WHERE user_id IN (1, 2)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, held_item) VALUES (1, 20, 493, 'arceus', 50, 20, 'flame-plate')")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, held_item) VALUES (1, 21, 25, 'pikachu', 50, 21, 'leftovers')")
    c.execute("UPDATE pokedex SET held_item = 'splash-plate' WHERE user_id = 1 AND id = 1")
    c.execute("UPDATE trainers SET next_poke_id = 100, coins = 100000 WHERE user_id IN (1, 2)")   # (fixed ids above)
class Ctx:
    def __init__(self, uid=1): self.author = NS(id=uid, name="Ash", display_name="Ash"); self.guild = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append(content)
ctx = Ctx()
LOOP.run_until_complete(shop.unhold_box(ctx, ["all"]))             # the box's "take all": Leftovers only
assert held(20) == "flame-plate" and held(21) is None and bag("leftovers") == 1, ctx.sent
LOOP.run_until_complete(shop.unhold_box(ctx, ["20"]))              # just the Arceus: nothing to take
assert held(20) == "flame-plate" and ctx.sent[-1] == "None of those Pokemon is holding an item.", ctx.sent
LOOP.run_until_complete(shop.unhold_box(ctx, ["all"]))
assert ctx.sent[-1] == "No Pokemon in your Storage Box is holding an item."
LOOP.run_until_complete(shop.unhold.callback(ctx, slot="1"))      # the party one: refused, it keeps its type
assert held(1) == "splash-plate" and "type comes with it" in ctx.sent[-1], ctx.sent
assert tr(ctx.sent[-1], "es").startswith("El tipo de **"), tr(ctx.sent[-1], "es")
with db() as c:
    assert pokemon_json(poke, dict(c.execute("SELECT * FROM pokedex WHERE user_id = 1 AND id = 20").fetchone()))["item_built_in"]
# boxing keeps it (ownership.strip_item), a gift / the market / a trade carry it to the new trainer
from pokebot import ownership as O, friends as F, market as M
from pokebot.trading import TradeView
with db() as c:
    assert O.strip_item(c, 1, 1) is None
    c.execute("INSERT OR IGNORE INTO friends (user_id, friend_id, status, since) VALUES (1, 2, 'friends', 0), (2, 1, 'friends', 0)")
assert held(1) == "splash-plate"
F.gift(1, 2, 20)
with db() as c:
    got = c.execute("SELECT id, held_item FROM pokedex WHERE user_id = 2 AND pokemon_id = 493").fetchone()
assert got["held_item"] == "flame-plate" and not bag("flame-plate"), dict(got)
lid = M.list_pokemon(2, got["id"], 100)
with db() as c:
    assert json.loads(c.execute("SELECT data FROM market_pokemon WHERE id = ?", (lid,)).fetchone()[0])["held_item"] == "flame-plate"
M.buy_pokemon(1, lid)
with db() as c:
    back = c.execute("SELECT id, held_item, slot, box_slot FROM pokedex WHERE user_id = 1 AND pokemon_id = 493 "
                     "ORDER BY id DESC").fetchone()                  # (the one just bought: the newest id)
assert back["held_item"] == "flame-plate", dict(back)
with db() as c:                                                     # a trade: Arceus (plate) for a Bulbasaur (Leftovers)
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, held_item) VALUES (2, 30, 1, 'bulbasaur', 5, 30, 'leftovers')")
view = NS(session=NS(starter_id=1, partner_id=2, offers={1: {"db_id": back["id"], "name": "Arceus"}, 2: {"db_id": 30, "name": "Bulbasaur"}}))
ok, _ = TradeView.execute(view)
with db() as c:
    arc = c.execute("SELECT held_item FROM pokedex WHERE user_id = 2 AND pokemon_id = 493").fetchone()
    bul = c.execute("SELECT held_item FROM pokedex WHERE user_id = 1 AND pokemon_id = 1").fetchone()
assert ok and arc["held_item"] == "flame-plate" and bul["held_item"] is None and bag("leftovers", 2) == 1
print("built-in stays ok")
print("TYPE ITEM TESTS PASSED")
