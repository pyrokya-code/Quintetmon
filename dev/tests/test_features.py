"""PP, nickname, ball picker / last move / last ball, always-working flee, legendary IVs, no !reveal."""
import asyncio
import json
from fakes import *
import discord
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
    c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (77, 't', 100000, 1000)")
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
    assert find_owned(77, "1")["nickname"] == "Sparky"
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

    # ---- the Poke Ball is a normal ball: used up, owned like any item
    assert "poke-ball" in ITEMS
    with db() as c: add_item(c, 77, "great-ball", 2); add_item(c, 77, "poke-ball", 3)
    assert ball_choices(77) == [("poke-ball", 3), ("great-ball", 2)]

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
    # Catch = one tap, a plain Poke Ball (used up); More Pokeballs lists every ball owned
    assert "More Pokeballs" in labels
    cb = next(i for i in view.children if i.label == "Catch")
    inter = FakeInteraction(user); await cb.callback(inter)
    import re as _re                                     # (a catch can also drop balls as loot)
    loot = lambda ball: sum(int(n) for n in _re.findall(rf"Item found: \*\*{ball} x(\d+)\*\*", "\n".join(view.log)))
    assert get_inventory(77)["great-ball"] == 2 + loot("Great Ball"), "the Catch button must not use up a Great Ball"
    found = loot("Poke Ball")
    assert get_inventory(77)["poke-ball"] == 2 + found, "the Catch button throws (and uses up) a Poke Ball"
    if not view.over:
        more = next(i for i in view.children if i.label == "More Pokeballs")
        inter = FakeInteraction(user); await more.callback(inter)
        assert "ephemeral" not in inter.response.sent[1], inter.response.sent[1]      # the picker is a public message
        content, panel = view.build_ball_panel()
        select = panel.children[0]
        assert [o.value for o in select.options] == ["poke-ball", "great-ball"], [o.value for o in select.options]
        inter = FakeInteraction(user); inter.data = {"values": ["great-ball"]}
        await select.callback(inter)
        assert get_inventory(77)["great-ball"] == 1
        # the ball thrown last time gets its own button (a Great Ball here); a Quick Ball is x5 on the first turn only
        from pokebot.items import ball_bonus, last_ball
        assert last_ball(77) == ("great-ball", 1)
        if not view.over:
            view.build_components()
            assert "Great Ball x1" in [i.label for i in view.children], [i.label for i in view.children]
        assert ball_bonus("quick-ball", {"turns_out": 0}) == 5.0 and ball_bonus("quick-ball", {"turns_out": 2}) == 1.0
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

    # ---- the 2nd turn of a two-turn move (Fly...): only that move (or fleeing); no Poke Balls / switching while immune
    from pokebot.movedata import make_move
    api.MOVE_CACHE["fly"] = make_move(slug="fly", name="Fly", power=90, type="Flying", two_turn=True, **{"class": "physical"})
    me3 = await build_pokemon("pikachu", level=50, moves=["fly", "tackle"], db_id=1)
    buddy = await build_pokemon("gengar", level=50, moves=["tackle"], db_id=2)
    wild3 = await build_pokemon("hariyama", level=70, moves=["tackle"], db_id=None)
    me3["max_hp"] = me3["current_hp"] = 9999                  # never knocked out (a critical hit) before taking off
    v3 = WB.BattleView(user, [me3, buddy], wild3, route_name="x"); v3.message = None; v3.build_components()
    fly = next(i for i in v3.children if i.label.startswith("Fly"))
    await fly.callback(FakeInteraction(user))
    assert me3["charging"] == "fly" and me3["invulnerable"], (me3["charging"], v3.log)
    labels = [i.label for i in v3.children]
    assert not any(l in ("Catch", "More Pokeballs", "Pokemon") for l in labels) and "Flee" in labels, labels
    assert [i.label.split(" (")[0] for i in v3.children if i.label != "Flee" and not i.disabled] == ["Fly"], labels
    hp_before = wild3["current_hp"]
    inter = FakeInteraction(user); await v3.catch_callback(inter)                   # an old Catch button still pressed
    assert not v3.over and wild3["current_hp"] == hp_before and me3["charging"] == "fly"
    assert "in the middle of its move" in str(inter.followup.sent), inter.followup.sent
    content, panel = v3.build_ball_panel(); assert panel is None and "in the middle of its move" in content
    sw = v3.make_switch_callback(v3.turn); inter = FakeInteraction(user); inter.data = {"values": ["1"]}
    await sw(inter); assert v3.active == 0 and "in the middle of its move" in str(inter.followup.sent)
    await next(i for i in v3.children if i.label.startswith("Fly")).callback(FakeInteraction(user))   # the attack lands
    assert not me3["charging"] and (v3.over or v3.must_switch or "Catch" in [i.label for i in v3.children])   # (unless a KO)
    # ... and in trainer battles: no switching, Mega or Tera while it is up in the air
    from pokebot.pvp import PvPBattleView
    a_mon = await build_pokemon("pikachu", level=50, moves=["fly", "tackle"], db_id=1)
    a_two = await build_pokemon("gengar", level=50, moves=["tackle"], db_id=2)
    b_mon = await build_pokemon("hariyama", level=50, moves=["tackle"], db_id=3)
    rival = Obj(id=78, name="Rival", display_name="Rival", mention="<@78>")
    pv = PvPBattleView(user, rival, [a_mon, a_two], [b_mon]); pv.preview = False
    pv.build_components()
    assert any(isinstance(c, discord.ui.Select) for c in pv.panel("player").children)
    a_mon["charging"], a_mon["invulnerable"] = "fly", "fly"
    pv.build_components()
    assert not any(isinstance(c, discord.ui.Select) for c in pv.panel("player").children)
    assert not pv.tera_available("player") and not pv.mega_available("player")
    inter = FakeInteraction(user); inter.data = {"values": ["1"]}
    await pv.make_switch_callback("player", pv.turn)(inter)
    assert pv.active["player"] == 0 and "in the middle of its move" in str(inter.response.sent), inter.response.sent
    print("two-turn lock ok")

    # ---- a level 100 Pokemon gains nothing: no "gained EXP" line, and battles never give EVs
    top = await build_pokemon("pikachu", level=100, moves=["thunderbolt"], db_id=1)
    foe = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    v4 = WB.BattleView(user, [top], foe, route_name="x"); v4.message = None
    exp_before, log, evs_before = top["exp"], [], dict(top["evs"])
    await v4.grant_kill_rewards(log)
    assert top["exp"] == exp_before and not any("EXP" in l for l in log) and not any("EVs" in l for l in log), log
    assert top["evs"] == evs_before
    print("level 100 exp ok")

    # ---- Revival Blessing in a wild battle: a menu of the fainted Pokemon comes first, then the battle goes on
    a = await build_pokemon("pikachu", level=50, moves=["tackle"], db_id=1)
    gone = await build_pokemon("gengar", level=50, moves=["tackle"], db_id=2); gone["current_hp"] = 0
    wild = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    v5 = WB.BattleView(user, [a, gone], wild, route_name="x"); v5.message = None
    v5.field["sides"]["player"]["revive_pending"] = True
    v5.build_components()
    menu = v5.children[0]
    assert len(v5.children) == 1 and menu.placeholder == "Choose a Pokemon to revive!" and [o.value for o in menu.options] == ["1"]
    inter = FakeInteraction(user); inter.data = {"values": ["1"]}
    await menu.callback(inter)
    assert gone["current_hp"] == gone["max_hp"] // 2 and not v5.field["sides"]["player"].get("revive_pending")
    assert any("Gengar was revived" in l for l in v5.log), v5.log
    assert any(getattr(c, "label", "") == "Catch" for c in v5.children)            # back to the normal buttons
    print("revival blessing menu ok")

    # ---- two Pokemon out at once (both replaced after a double faint): both are in before either ability acts, and
    #      the faster one's goes first; a speed tie is a coin flip
    rival2 = Obj(id=78, name="Rival", display_name="Rival", mention="<@78>")
    user.display_name = getattr(user, "display_name", "tester")
    fast = await build_pokemon("pikachu", level=50, moves=["tackle"]); fast["ability"] = "Intimidate"
    slow = await build_pokemon("hariyama", level=50, moves=["tackle"]); slow["ability"] = "Intimidate"
    gone_a = await build_pokemon("gengar", level=50, moves=["tackle"]); gone_b = await build_pokemon("gengar", level=50, moves=["tackle"])
    gone_a["current_hp"] = gone_b["current_hp"] = 0
    pv2 = PvPBattleView(user, rival2, [gone_a, fast], [gone_b, slow]); pv2.preview = False
    fast["speed"], slow["speed"] = 300, 10
    log = []
    pv2.do_switch("player", 1, log, entry=False); pv2.do_switch("opp", 1, log, entry=False)
    pv2.entry_effects(["player", "opp"], log)
    lines = [l for l in log if "Intimidate" in l]
    assert lines[0].startswith(fast["label"]) and lines[1].startswith(slow["label"]), log
    assert fast["stat_stages"]["atk"] == -1 and slow["stat_stages"]["atk"] == -1      # each one hit the other, now out
    print("simultaneous entry order ok")

asyncio.run(main())
print("FEATURE TESTS PASSED")
