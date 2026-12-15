"""Round 3: EXP for catching, Ability Patch, !lowerevs, bag order, refund of removed items."""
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
from pokebot.items import (ITEMS, ITEM_CATEGORIES, add_item, get_inventory, shop_sort_key, refund_removed_items,
                           REMOVED_ITEM_PRICES)
from pokebot import quintetos as QT
from pokebot.ownership import find_owned
from pokebot.cmds.shop import chunk_lines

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
    c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (55, 't', 1000000, 1000)")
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
    from pokebot.items import add_item
    inter = FakeInteraction(user); await view.catch_callback(inter)
    assert not view.over, "no Poke Balls: nothing is thrown"
    with db() as c: add_item(c, 55, "poke-ball", 3)
    real_catch = WB.attempt_catch
    WB.attempt_catch = lambda *a, **k: (3, True, False)      # (the odds are the games' now: this checks the flow)
    inter = FakeInteraction(user); await view.catch_callback(inter)
    WB.attempt_catch = real_catch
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
    WB.attempt_catch = lambda *a, **k: (3, True, False)
    await view.catch_callback(FakeInteraction(user))
    WB.attempt_catch = real_catch
    assert any("Exp. Share EXP" in l for l in view.log), view.log
    with db() as c: assert c.execute("SELECT exp FROM pokedex WHERE user_id=55 AND id=2").fetchone()["exp"] > 8000
    with db() as c: c.execute("UPDATE trainers SET exp_share = 0 WHERE user_id = 55")
    # exploring (the Activity's loop): the catch is kept at once, no Keep / Release, with its IVs / nature in the log
    import pokebot.activity_play as AP
    AP.SCREENS[55] = Obj(hunt={"command": "explore", "params": {}})
    me = await build_pokemon("pikachu", level=20, moves=["tackle"], db_id=1, exp=8000)
    wild = await build_pokemon("hariyama", level=10, moves=["tackle"], db_id=None); wild["capture_rate"] = 255
    view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None; view.build_components()
    with db() as c: before = c.execute("SELECT COUNT(*) n FROM pokedex WHERE user_id=55").fetchone()["n"]
    WB.attempt_catch = lambda *a, **k: (3, True, False)
    inter = FakeInteraction(user); await view.catch_callback(inter)
    WB.attempt_catch = real_catch
    del AP.SCREENS[55]
    assert view.over and not any("Choose whether to keep it" in l for l in view.log), view.log
    assert view.catch_note and view.catch_note in view.log and "x31 IVs" in view.catch_note, view.log
    with db() as c: assert c.execute("SELECT COUNT(*) n FROM pokedex WHERE user_id=55").fetchone()["n"] == before + 1
    # a failed throw gives nothing
    me = await build_pokemon("pikachu", level=20, moves=["tackle"], db_id=1, exp=8000)
    wild = await build_pokemon("hariyama", level=10, moves=["tackle"], db_id=None); wild["capture_rate"] = 3
    import pokebot.views.wild_battle as W; real = W.attempt_catch; W.attempt_catch = lambda *a, **k: (0, False)
    view = WB.BattleView(user, [me], wild, route_name="x"); view.message = None; view.build_components()
    exp_before = me["exp"]; await view.catch_callback(FakeInteraction(user)); W.attempt_catch = real
    assert me["exp"] == exp_before and not view.over, view.log
    print("catch exp ok")

    # ---- the bag's categories and order (most used first); no medicine / battle / EV berries / stones ------------------
    def shop_items(cat):
        return sorted((m for m in ITEMS.values() if m["category"] == cat and not m.get("not_for_sale")), key=shop_sort_key)
    assert list(ITEM_CATEGORIES) == ["ball", "held", "mega", "z"], list(ITEM_CATEGORIES)
    for gone in list(REMOVED_ITEM_PRICES) + ["pomeg-berry"]:
        assert gone not in ITEMS, gone
    assert not any(m["category"] in ("medicine", "battle", "ev", "stone", "evolution") for m in ITEMS.values())
    assert "fire-stone" not in ITEMS and "dawn-stone" not in ITEMS
    assert ITEMS["metal-coat"]["category"] == "held"                   # still a held item (Steel moves +20%)
    held = [m["slug"] for m in shop_items("held")]
    assert held[:4] == ["leftovers", "life-orb", "choice-scarf", "choice-band"], held[:6]
    assert held.index("sitrus-berry") < held.index("oran-berry") < held.index("charcoal") < held.index("yache-berry")
    assert not any(s.endswith("-tera-shard") for s in ITEMS) and "training" not in ITEM_CATEGORIES      # Tera Shards: gone
    assert not set(ITEMS) & {"ability-capsule", "ability-patch", "bottle-cap", "gold-bottle-cap", "jolly-mint", "adamant-mint"}
    for cat in ITEM_CATEGORIES:                                        # every item is listed in its category, nothing twice
        slugs = [m["slug"] for m in shop_items(cat)]
        assert len(slugs) == len(set(slugs)) and slugs, cat
    print("bag order ok")

    # ---- Quintetos: ability rules (what the Ability Capsule / Patch used to do) ------------------------------------
    base = {"hidden_abilities": ["Lightning Rod"], "std_abilities": ["Static"]}
    row = {"ivs": "{}", "nature": "Hardy", "ability": "Static", "is_hidden_ability": 0, "gender": "M"}
    cost, up, _ = QT.plan(row, base, 4, {"ability": "Lightning Rod"})
    assert cost == QT.HIDDEN_ABILITY_COST and up == {"ability": "Lightning Rod", "is_hidden_ability": 1}, (cost, up)
    cost, up, _ = QT.plan({**row, "ability": "Lightning Rod", "is_hidden_ability": 1}, base, 4, {"ability": "Static"})
    assert cost == QT.ABILITY_COST and up == {"ability": "Static", "is_hidden_ability": 0}     # back from the hidden one
    for bad in ({"ability": "Guts"}, {"gender": "F"}, {"nature": "Nope"}, {"ivs": {"speed": 32}}, {}):
        try:
            QT.plan(row, base, 0 if "gender" in bad else 4, bad); raise AssertionError(bad)
        except QT.EditError:
            pass
    assert QT.plan(row, base, 4, {"gender": "F"})[0] == QT.GENDER_COST
    assert QT.plan(row, base, -1, {"nature": "Adamant", "ivs": {"speed": 10}})[0] == QT.NATURE_COST + 15   # 10 points x 1.5
    assert QT.plan({**row, "ivs": json.dumps({"speed": 31})}, base, -1, {"ivs": {"speed": 0}})[0] == 0      # lowering is free (Trick Room)
    ctx = Ctx(); await call("use", ctx, item="ability-patch"); assert "can't be used here" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("use", ctx, item="pomeg-berry"); assert "can't be used here" in ctx.text(), ctx.text()
    print("quinteto ability rules ok")

    # ---- !lowerevs - ----------------------------------------------------------------------------------------------------
    def evs(slot="1"): return json.loads(find_owned(55, slot)["evs"])
    ctx = Ctx(); await call("lowerevs", ctx, args=""); assert "Pick a stat" in ctx.text()
    ctx = Ctx(); await call("lowerevs", ctx, args="banana"); assert "Pick a stat" in ctx.text()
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

    # ---- refund of removed items ----------------------------------------------------------------------------------------
    with db() as c:
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (56, 'x', 10)")
        add_item(c, 56, "potion", 3); add_item(c, 56, "x-attack", 2); add_item(c, 56, "pomeg-berry", 1); add_item(c, 56, "leftovers", 1)
        add_item(c, 56, "macho-brace", 1)                          # EV items are gone too, held ones included
        add_item(c, 56, "fire-stone", 2); add_item(c, 56, "metal-coat", 1)     # stones / evolution items too (not Metal Coat)
        c.execute("UPDATE pokedex SET held_item = 'power-anklet' WHERE user_id = 55 AND id = 2")
        coins_55 = c.execute("SELECT coins FROM trainers WHERE user_id = 55").fetchone()["coins"]
    refunds = refund_removed_items()
    assert refunds == {55: 3000, 56: 3 * 100 + 2 * 500 + 600 + 3000 + 2 * 2000}, refunds
    with db() as c:
        assert c.execute("SELECT coins FROM trainers WHERE user_id = 56").fetchone()["coins"] == 10 + 8900
        assert c.execute("SELECT coins FROM trainers WHERE user_id = 55").fetchone()["coins"] == coins_55 + 3000
        assert c.execute("SELECT held_item FROM pokedex WHERE user_id = 55 AND id = 2").fetchone()["held_item"] is None
        left = {r["item_slug"] for r in c.execute("SELECT item_slug FROM items WHERE user_id IN (55, 56)")}
    assert "potion" not in left and "x-attack" not in left and "leftovers" in left and "fire-stone" not in left, left
    assert "metal-coat" in left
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

asyncio.run(main())
print("ROUND3 TESTS PASSED")
