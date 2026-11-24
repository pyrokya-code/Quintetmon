"""Round 3: EXP for catching, Ability Patch, !lowerevs, shop/bag order, merged evolution menu, refund of removed items."""
import asyncio, json
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot import api
from pokebot.builder import build_pokemon
from pokebot.views import wild_battle as WB
from pokebot.items import (ITEMS, ITEM_CATEGORIES, CATEGORY_ALIASES, add_item, get_inventory, shop_items, refund_removed_items,
                           REMOVED_ITEM_PRICES, MINT_POPULARITY)
from pokebot.training import use_ability_patch
from pokebot.ownership import find_owned
from pokebot.cmds.shop import chunk_lines, ShopView

async def render_file(self): return None
WB.BattleView.render_file = render_file

species(25, "pikachu", ["Electric"], [35, 55, 40, 50, 50, 90], abil=("Static", "Lightning Rod"))
api.POKEMON_CACHE["pikachu"]["hidden_abilities"] = ["Lightning Rod"]
api.POKEMON_CACHE["pikachu"]["std_abilities"] = ["Static"]
species(297, "hariyama", ["Fighting"], [144, 120, 60, 40, 60, 50], ev={"hp": 3}, abil=("Thick Fat", "Guts"))   # no hidden ability

class Ctx(dcmds.Context):
    def __init__(self, uid=55, name="tester3"):
        self.author = Obj(id=uid, name=name, display_name=name); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw))
    def text(self):
        out = []
        for content, kw in self.sent:
            if content: out.append(str(content))
            e = kw.get("embed")
            if e is not None:
                out += [str(e.title or ""), str(e.description or "")] + [f"{f.name}: {f.value}" for f in e.fields]
        return "\n".join(out)

def call(name, ctx, *a, **k): return bot.get_command(name).callback(ctx, *a, **k)

user = Obj(id=55, name="tester3")
IVS = json.dumps({k: 10 for k in ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]})
EVS = json.dumps({"hp": 100, "attack": 50, "defense": 0, "special-attack": 0, "special-defense": 0, "speed": 30})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (55, 't', 1000000)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, ability, is_hidden_ability, gender) "
              "VALUES (55,1,25,'pikachu',20,1,'Timid',?,?,?,8000,'Static',0,'Male')", (IVS, EVS, json.dumps(["tackle"])))
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, ability, is_hidden_ability, gender) "
              "VALUES (55,2,297,'hariyama',20,2,'Timid',?,'{}',?,8000,'Guts',0,'Male')", (IVS, json.dumps(["tackle"])))

async def main():
    # ---- catching pays EXP (and only EXP) -------------------------------------------------------------------
    me = await build_pokemon("pikachu", level=20, moves=["tackle"], db_id=1, exp=8000)
    me["evs"] = json.loads(EVS)
    wild = await build_pokemon("hariyama", level=10, moves=["tackle"], db_id=None)
    wild["capture_rate"] = 255
    view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None
    view.build_components()
    labels = [i.label for i in view.children]
    assert "Bag" not in labels and "Catch" in labels, labels
    inter = FakeInteraction(user); await view.catch_callback(inter)
    assert view.over and any("Gotcha" in l for l in view.log), view.log
    assert any("gained" in l and "EXP" in l for l in view.log), view.log
    assert not any("EVs gained" in l for l in view.log), view.log
    with db() as c: row = c.execute("SELECT exp, evs, friendship FROM pokedex WHERE user_id=55 AND id=1").fetchone()
    assert row["exp"] > 8000 and json.loads(row["evs"]) == json.loads(EVS), dict(row)
    assert row["friendship"] == 70, row["friendship"]
    # with the Exp. Share on, the rest of the party (still standing) gets its share too
    with db() as c: c.execute("UPDATE trainers SET exp_share = 1 WHERE user_id = 55")
    me = await build_pokemon("pikachu", level=20, moves=["tackle"], db_id=1, exp=8000)
    me["evs"] = json.loads(EVS)
    buddy = await build_pokemon("hariyama", level=20, moves=["tackle"], db_id=2, exp=8000)
    wild = await build_pokemon("hariyama", level=10, moves=["tackle"], db_id=None); wild["capture_rate"] = 255
    view = WB.BattleView(user, [me, buddy], wild, route_name="x"); view.message = None; view.build_components()
    await view.catch_callback(FakeInteraction(user))
    assert any("Exp. Share EXP" in l for l in view.log), view.log
    with db() as c: assert c.execute("SELECT exp FROM pokedex WHERE user_id=55 AND id=2").fetchone()["exp"] > 8000
    with db() as c: c.execute("UPDATE trainers SET exp_share = 0 WHERE user_id = 55")
    # a failed throw gives nothing
    me = await build_pokemon("pikachu", level=20, moves=["tackle"], db_id=1, exp=8000)
    wild = await build_pokemon("hariyama", level=10, moves=["tackle"], db_id=None); wild["capture_rate"] = 3
    import pokebot.views.wild_battle as W; real = W.attempt_catch; W.attempt_catch = lambda *a, **k: (0, False)
    view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None; view.build_components()
    exp_before = me["exp"]; await view.catch_callback(FakeInteraction(user)); W.attempt_catch = real
    assert me["exp"] == exp_before and not view.over, view.log
    print("catch exp ok")

    # ---- the shop: categories, order, no medicine / battle / EV berries ----------------------------------------
    assert list(ITEM_CATEGORIES) == ["ball", "held", "evolution", "training", "mega", "z"], list(ITEM_CATEGORIES)
    for gone in list(REMOVED_ITEM_PRICES) + ["pomeg-berry"]:
        assert gone not in ITEMS, gone
    assert not any(m["category"] in ("medicine", "battle", "ev", "stone") for m in ITEMS.values())
    assert CATEGORY_ALIASES["stone"] == "evolution" and CATEGORY_ALIASES["piedras"] == "evolution"
    evo = [m["slug"] for m in shop_items("evolution")]
    assert evo[:10] == ["fire-stone", "water-stone", "thunder-stone", "leaf-stone", "moon-stone", "sun-stone", "shiny-stone",
                        "dusk-stone", "dawn-stone", "ice-stone"], evo[:12]
    held = [m["slug"] for m in shop_items("held")]
    assert held[:4] == ["leftovers", "life-orb", "choice-scarf", "choice-band"], held[:6]
    assert held.index("sitrus-berry") < held.index("oran-berry") < held.index("charcoal") < held.index("yache-berry")
    train = [m["slug"] for m in shop_items("training")]
    mints = [s for s in train if s.endswith("-mint")]
    assert train[:4] == ["ability-capsule", "ability-patch", "gold-bottle-cap", "silver-bottle-cap"], train[:5]
    shards = [s for s in train if s.endswith("-tera-shard")]
    assert train[4:4 + len(mints)] == mints and mints[0] == "jolly-mint" and mints[1] == "adamant-mint" and mints[-1] == "serious-mint", mints
    assert train[4 + len(mints):] == shards and len(shards) == 19 and shards[0] == "normal-tera-shard" and shards[-1] == "stellar-tera-shard", shards
    assert [s[:-5].title() for s in mints] == list(MINT_POPULARITY), mints
    for cat in ITEM_CATEGORIES:                                        # every item is listed in its category, nothing twice
        slugs = [m["slug"] for m in shop_items(cat)]
        assert len(slugs) == len(set(slugs)) and slugs, cat
    ctx = Ctx(); await call("shop", ctx, category="stone"); t = ctx.text()
    assert "Evolution Items" in t and "Fire Stone" in t and t.index("Fire Stone") < t.index("Water Stone"), t
    ctx = Ctx(); await call("shop", ctx, category="medicine"); assert "Unknown category" in ctx.text()
    ctx = Ctx(); await call("shop", ctx); t = ctx.text(); assert "Medicine" not in t and "EV Berries" not in t and "Evolution Stones" not in t, t
    v = ShopView(55, "training"); assert v.make_embed().fields[0].name.startswith("Ability Capsule")
    print("shop order ok")

    # ---- Ability Patch (pure rules) --------------------------------------------------------------------------------
    base = {"hidden_abilities": ["Lightning Rod"], "std_abilities": ["Static"]}
    ok, msg, ch = use_ability_patch(base, "Static", False, "Pikachu")
    assert ok and ch == {"ability": "Lightning Rod", "is_hidden_ability": 1} and "Hidden Ability" in msg, (msg, ch)
    assert not use_ability_patch(base, "Lightning Rod", True, "Pikachu")[0]
    assert not use_ability_patch({"hidden_abilities": []}, "Guts", False, "Hariyama")[0]
    assert not use_ability_patch(None, "Guts", False, "Hariyama")[0]
    print("patch rules ok")

    # ---- Ability Patch (command) ------------------------------------------------------------------------------------
    ctx = Ctx(); await call("buy", ctx, order="ability patch 2"); assert "Bought **2x Ability Patch** for 150000" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("use", ctx, item="ability-patch", options="2"); assert "no Hidden Ability" in ctx.text(), ctx.text()
    assert get_inventory(55)["ability-patch"] == 2, "a refused patch must not be spent"
    ctx = Ctx(); await call("use", ctx, item="ability", options="patch"); assert "Hidden Ability, **Lightning Rod**" in ctx.text(), ctx.text()
    r = find_owned(55, "1"); assert r["ability"] == "Lightning Rod" and r["is_hidden_ability"] == 1, dict(r)
    assert get_inventory(55)["ability-patch"] == 1
    ctx = Ctx(); await call("use", ctx, item="ability-patch"); assert "already has its Hidden Ability" in ctx.text(), ctx.text()
    assert get_inventory(55)["ability-patch"] == 1
    ctx = Ctx(); await call("use", ctx, item="pomeg-berry"); assert "can't be used here" in ctx.text(), ctx.text()
    print("patch command ok")

    # ---- !lowerevs - ----------------------------------------------------------------------------------------------------
    def evs(slot="1"): return json.loads(find_owned(55, slot)["evs"])
    ctx = Ctx(); await call("lowerevs", ctx, args=""); assert "Usage" in ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="banana"); assert "Usage" in ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="attack 20"); assert "lost 20 Atk EVs (30 left)" in ctx.text(), ctx.text()
    assert evs()["attack"] == 30
    ctx = Ctx(); await call("lowerevs", ctx, args="atk 0"); assert "at least 1" in ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="speed all 1"); assert "lost 30 Spe EVs (0 left)" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="speed"); assert "has no Spe EVs to remove" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="hp 9999"); assert "lost 100 HP EVs (0 left)" in ctx.text(), ctx.text()     # never below 0
    ctx = Ctx(); await call("lowerevs", ctx, args="all"); assert "lost all of its EVs (-30)" in ctx.text(), ctx.text()
    assert all(v == 0 for v in evs().values())
    ctx = Ctx(); await call("lowerevs", ctx, args="all"); assert "has no EVs to remove" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="speed all 3"); assert "Party Slot 1" not in ctx.text()                  # slot 3 is empty
    ctx = Ctx(); await call("lowerevs", ctx, args="all nobody"); assert "**nobody** isn't a party slot" in ctx.text(), ctx.text()
    with db() as c: c.execute("UPDATE pokedex SET evs = ? WHERE user_id = 55 AND id = 2", (json.dumps({"hp": 4, "attack": 8}),))
    ctx = Ctx(); await call("lowerevs", ctx, args="special attack 5 2"); assert "no SpA EVs" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="atk all 2"); assert "lost 8 Atk EVs (0 left)" in ctx.text(), ctx.text()
    assert evs("2")["hp"] == 4 and evs("2")["attack"] == 0
    print("lowerevs ok")

    # ---- evolution stones now live in the evolution menu and still work --------------------------------------------------
    assert ITEMS["fire-stone"]["category"] == "evolution"
    with db() as c: add_item(c, 55, "fire-stone", 1); add_item(c, 55, "potion", 3)
    ctx = Ctx(); await call("bag", ctx); t = ctx.text()
    assert "Evolution Items" in t and "Fire Stone" in t and "Potion" not in t and "Evolution Stones" not in t, t

    # ---- refund of removed items ----------------------------------------------------------------------------------------
    with db() as c:
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (56, 'x', 10)")
        add_item(c, 56, "potion", 3); add_item(c, 56, "x-attack", 2); add_item(c, 56, "pomeg-berry", 1); add_item(c, 56, "leftovers", 1)
        add_item(c, 56, "macho-brace", 1)                          # EV items are gone too, held ones included
        c.execute("UPDATE pokedex SET held_item = 'power-anklet' WHERE user_id = 55 AND id = 2")
        coins_55 = c.execute("SELECT coins FROM trainers WHERE user_id = 55").fetchone()["coins"]
    refunds = refund_removed_items()
    assert refunds == {55: 300 + 3000, 56: 3 * 100 + 2 * 500 + 600 + 3000}, refunds
    with db() as c:
        assert c.execute("SELECT coins FROM trainers WHERE user_id = 56").fetchone()["coins"] == 10 + 4900
        assert c.execute("SELECT coins FROM trainers WHERE user_id = 55").fetchone()["coins"] == coins_55 + 3300
        assert c.execute("SELECT held_item FROM pokedex WHERE user_id = 55 AND id = 2").fetchone()["held_item"] is None
        left = {r["item_slug"] for r in c.execute("SELECT item_slug FROM items WHERE user_id IN (55, 56)")}
    assert "potion" not in left and "x-attack" not in left and "leftovers" in left and "fire-stone" in left, left
    assert refund_removed_items() == {}, "running it twice must not pay twice"
    print("refund ok")

    # ---- the bag never overflows an embed field ----------------------------------------------------------------------------
    chunks = chunk_lines([f"- **Item number {i}** x1" for i in range(200)])
    assert len(chunks) > 1 and all(len(c) <= 1000 for c in chunks) and sum(c.count("\n") + 1 for c in chunks) == 200
    assert chunk_lines([]) == []
    with db() as c:
        for slug, m in ITEMS.items():
            if m["category"] == "mega": add_item(c, 55, slug, 1)
    ctx = Ctx(); await call("bag", ctx)
    embed = next(kw["embed"] for _, kw in ctx.sent if kw.get("embed"))
    assert all(len(f.value) <= 1024 for f in embed.fields), [len(f.value) for f in embed.fields]
    print([ (f.name, len(f.value)) for f in embed.fields])
    print("bag fields ok")

    # ---- an evolution item is only spent when the evolution really happens ------------------------------------------------
    api.POKEMON_CACHE["raichu"] = None
    import pokebot.cmds.evolution as CE
    async def fake_node(name): return {"evolves_to": [{"species": {"name": "raichu"}, "evolution_details": []}]}
    async def fake_info(uid, row): return {}
    CE.evolution_node, CE.evolution_info = fake_node, fake_info
    CE.evolution_options_from_node = lambda node, info: [{"target": "raichu", "item": "fire-stone"}]
    before = get_inventory(55)["fire-stone"]
    ctx = Ctx(); await call("evolve", ctx, args="1")
    assert "Error fetching evolved Pokemon data." in ctx.text(), ctx.text()
    assert get_inventory(55)["fire-stone"] == before, "the stone must not be used up when the evolution fails"
    print("evolve item ok")

asyncio.run(main())
print("ROUND3 TESTS PASSED")
