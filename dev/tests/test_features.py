"""PP, nickname, ball picker / last move / last ball, always-working flee, legendary IVs, no !reveal."""
import asyncio, json
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot import api
from pokebot.builder import build_pokemon, move_label, move_line, pokemon_from_row
from pokebot.movedata import make_move, max_pp, pp_left
from pokebot.engine.restrictions import usable_moves
from pokebot.engine.core import STRUGGLE
from pokebot.engine.turn import play_turn
from pokebot.engine.ai import new_field
from pokebot.views import wild_battle as WB
from pokebot.items import add_item, get_inventory, ball_choices, ITEMS
from pokebot.ownership import find_owned

async def render_file(self): return None
WB.BattleView.render_file = render_file

species(150, "mewtwo", ["Psychic"], [106, 110, 90, 154, 90, 130])
api.SPECIES_CACHE["mewtwo"]["legendary"] = True
api.MOVE_CACHE["roost"] = make_move(slug="roost", name="Roost", class_="status", pp=5, **{"class": "status"}) if False else make_move(slug="roost", name="Roost", pp=5, type="Flying", **{"class": "status"})
api.MOVE_CACHE["thunderbolt"]["pp"] = 15

class Ctx(dcmds.Context):
    def __init__(self, uid=77, name="tester"):
        self.author = Obj(id=uid, name=name, display_name=name); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw))
    def text(self): return "\n".join(str(c) for c, _ in self.sent if c)

user = Obj(id=77, name="tester")
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (77, 't', 100000)")
    ivs = json.dumps({k: 10 for k in ["hp","attack","defense","special-attack","special-defense","speed"]})
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, ability, gender) "
              "VALUES (77,1,25,'pikachu',20,1,'Timid',?,'{}',?,8000,'Static','Male')", (ivs, json.dumps(["thunderbolt", "roost", "tackle", "ember"])))

async def main():
    # ---- PP numbers
    assert max_pp(api.MOVE_CACHE["roost"]) == 8 and max_pp(api.MOVE_CACHE["thunderbolt"]) == 24
    me = await build_pokemon("pikachu", level=20, moves=["thunderbolt", "roost"], db_id=None)
    assert me["pp"] == {"thunderbolt": 24, "roost": 8}, me["pp"]
    assert "8/8" in move_label(api.MOVE_CACHE["roost"], me) and "PP 8" in move_line(api.MOVE_CACHE["roost"])
    foe = await build_pokemon("hariyama", level=20, moves=["tackle"], db_id=None)
    log = []
    play_turn(me, foe, me["moves"][1], foe["moves"][0], log, new_field([me], foe))        # roost
    assert me["pp"]["roost"] == 7, me["pp"]
    me["pp"]["roost"] = 0; me["pp"]["thunderbolt"] = 0
    assert usable_moves(me) == [STRUGGLE] or usable_moves(me)[0]["slug"] == "struggle"
    me["pp"]["thunderbolt"] = 1
    assert [m["slug"] for m in usable_moves(me)] == ["thunderbolt"]
    print("pp ok")

    # ---- legendary IVs
    for _ in range(40):
        l = await build_pokemon("mewtwo", level=70, moves=["tackle"], db_id=None)
        assert sum(1 for v in l["ivs"].values() if v == 31) >= 3, l["ivs"]
    n = await build_pokemon("pikachu", level=5, moves=["tackle"], db_id=None)
    assert n["ivs"] and True
    print("legendary ivs ok")

    # ---- nickname
    ctx = Ctx()
    await bot.get_command("nickname").callback(ctx, args="1 Sparky")
    assert "Sparky" in ctx.text(), ctx.text()
    assert find_owned(77, "sparky")["nickname"] == "Sparky"
    row = find_owned(77, "1"); poke = await pokemon_from_row(row)
    assert poke["name"] == "Sparky" and poke["label"] == "Sparky"
    ctx = Ctx(); await bot.get_command("nickname").callback(ctx, args="1 @everyone"); assert "isn't allowed" in ctx.text()
    ctx = Ctx(); await bot.get_command("nickname").callback(ctx, args="1 " + "x" * 30); assert "isn't allowed" in ctx.text()
    ctx = Ctx(); await bot.get_command("info").callback(ctx, 1); assert "Sparky (Pikachu)" in ctx.sent[0][1]["embed"].title, ctx.sent[0][1]["embed"].title
    field_names = [f.name for f in ctx.sent[0][1]["embed"].fields]
    assert "Individual Values (IVs)" in field_names and "Moveset" in field_names     # all public again
    ctx = Ctx(); await bot.get_command("nickname").callback(ctx, args="1 reset")
    assert find_owned(77, "1")["nickname"] is None
    assert bot.get_command("reveal") is None
    print("nickname + public info ok")

    # ---- shop: no Poke Ball
    assert "poke-ball" not in ITEMS
    ctx = Ctx(); await bot.get_command("buy").callback(ctx, order="poke ball"); assert "infinite" in ctx.text(), ctx.text()
    add_item_ok = True
    with db() as c: add_item(c, 77, "great-ball", 2)
    assert ball_choices(77) == [("poke-ball", None), ("great-ball", 2)]

    # ---- the wild battle view
    me = await build_pokemon("pikachu", level=20, moves=["thunderbolt", "roost", "tackle", "ember"], db_id=1)
    wild = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    view = WB.BattleView(user, [me], wild, route_name="x")
    view.message = None
    view.build_components()
    labels = [i.label for i in view.children]
    assert any("Roost" in l and "8/8" in l for l in labels) and "Catch" in labels and "Flee" in labels, labels
    assert not any(l.startswith("Last") for l in labels)
    assert all(i.row <= 4 for i in view.children)
    # using a move spends PP and leaves no "Last Move" button behind
    mv = next(i for i in view.children if i.label.startswith("Roost"))
    inter = FakeInteraction(user); await mv.callback(inter)
    assert me["pp"]["roost"] == 7, me["pp"]
    labels = [i.label for i in view.children]
    assert not any(l.startswith("Last") for l in labels), labels
    # Catch = one tap, plain Poke Ball (infinite); More Pokeballs lists only the other balls
    assert "More Pokeballs" in labels
    cb = next(i for i in view.children if i.label == "Catch")
    inter = FakeInteraction(user); await cb.callback(inter)
    assert get_inventory(77)["great-ball"] == 2, "the Catch button must not use up a Great Ball"
    if not view.over:
        more = next(i for i in view.children if i.label == "More Pokeballs")
        inter = FakeInteraction(user); await more.callback(inter)
        assert "ephemeral" not in inter.response.sent[1], inter.response.sent[1]      # the picker is a public message
        content, panel = view.build_ball_panel()
        select = panel.children[0]
        assert [o.value for o in select.options] == ["great-ball"], [o.value for o in select.options]
        inter = FakeInteraction(user); inter.data = {"values": ["great-ball"]}
        await select.callback(inter)
        assert get_inventory(77)["great-ball"] == 1
    print("wild view ok")

    # ---- flee always works, even when trapped
    wild2 = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    me2 = await build_pokemon("pikachu", level=20, moves=["thunderbolt"], db_id=1)
    me2["trapped"] = True; me2["trap_turns"] = 5
    v2 = WB.BattleView(user, [me2], wild2, route_name="x"); v2.message = None
    for _ in range(5):
        v2.over = False
        fl = next(i for i in (v2.children if v2.children else (v2.build_components() or v2.children)) if i.label == "Flee")
        await fl.callback(FakeInteraction(user)); assert v2.over and "You got away safely!" in v2.log, v2.log
    print("flee ok")

asyncio.run(main())
print("FEATURE TESTS PASSED")
