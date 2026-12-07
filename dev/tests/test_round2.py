"""Move-engine fixes (rampage, recharge list, No Guard, thaw), !loweriv, !form (free forms + fusions), public messages."""
import asyncio, json, re, os
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot import api
from pokebot.builder import build_pokemon, pokemon_from_row
from pokebot.movedata import make_move, RECHARGE_MOVES
from pokebot.engine.turn import play_turn
from pokebot.engine.ai import new_field
from pokebot.engine import execution as EX, restrictions as R

class Ctx(dcmds.Context):
    def __init__(self, uid=88, name="tester2"):
        self.author = Obj(id=uid, name=name, display_name=name); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw))
    def text(self): return "\n".join(str(c) for c, _ in self.sent if c)

def mv(slug, typ, power=90, cls="physical", acc=100, **kw):
    return make_move(slug=slug, name=slug.title(), power=power, accuracy=acc, type=typ, **{"class": cls}, **kw)

species(386, "deoxys-test", ["Psychic"], [50, 150, 50, 150, 50, 150])      # unused filler
species(479, "rotom", ["Electric", "Ghost"], [50, 50, 77, 95, 77, 91], abil=("Levitate",))
species(10008, "rotom-heat", ["Electric", "Fire"], [50, 65, 107, 105, 107, 86], abil=("Levitate",))
api.POKEMON_CACHE["rotom-heat"]["species"] = "rotom"
species(646, "kyurem", ["Dragon", "Ice"], [125, 130, 90, 130, 90, 95], abil=("Pressure",))
species(10022, "kyurem-black", ["Dragon", "Ice"], [125, 170, 100, 120, 90, 95], abil=("Teravolt",))
api.POKEMON_CACHE["kyurem-black"]["species"] = "kyurem"

IVS = json.dumps({k: 10 for k in ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (88, 't', 1000)")
    for rid, pid, name, slot, box, moves, ab in [(1, 25, "pikachu", 1, None, ["tackle", "ember"], "Static"),
                                                  (2, 479, "rotom", 2, None, ["tackle", "thunderbolt"], "Levitate"),
                                                  (3, 646, "kyurem", 3, None, ["tackle"], "Pressure")]:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, exp, ability, gender) "
                  "VALUES (88,?,?,?,30,?,?,'Timid',?,'{}',?,8000,?,'M')", (rid, pid, name, slot, box, IVS, json.dumps(moves), ab))

async def main():
    # ---- engine fixes
    assert "meteor-assault" in RECHARGE_MOVES
    outrage = mv("outrage", "Dragon", 120, is_trapping=False)
    tackle = api.MOVE_CACHE["tackle"]
    orig_hit = EX.hit_check
    me = await build_pokemon("pikachu", level=50, moves=["tackle"]); me["moves"] = [outrage]; me["pp"] = {"outrage": 16}
    foe = await build_pokemon("hariyama", level=100, moves=["tackle"])
    EX.hit_check = lambda *a, **k: False
    play_turn(me, foe, outrage, tackle, [], new_field([me], foe))
    assert me["rampage"] is None and not me["confused"], (me["rampage"], me["confused"])
    EX.hit_check = lambda *a, **k: True
    foe["current_hp"] = foe["max_hp"] = 9999
    me["current_hp"] = me["max_hp"] = 9999
    log2 = []
    play_turn(me, foe, outrage, tackle, log2, new_field([me], foe))
    assert me["rampage"] is not None and me["rampage"][0] == "outrage"
    # thaw by a Fire hit
    me2 = await build_pokemon("pikachu", level=50, moves=["ember"]); foe2 = await build_pokemon("hariyama", level=100, moves=["tackle"])
    foe2["status"] = "frz"; foe2["current_hp"] = foe2["max_hp"] = 9999; me2["current_hp"] = me2["max_hp"] = 9999
    me2["ability"] = "Lightning Rod"          # not Static: its contact paralysis would replace the thaw at random
    play_turn(me2, foe2, api.MOVE_CACHE["ember"], tackle, [], new_field([me2], foe2))
    assert foe2["status"] is None, foe2["status"]
    EX.hit_check = orig_hit
    # No Guard hits a Fly user
    ng = await build_pokemon("pikachu", level=50, moves=["tackle"]); ng["ability"] = "No Guard"
    fl = await build_pokemon("hariyama", level=50, moves=["tackle"]); fl["invulnerable"] = "fly"
    assert R.hit_check(ng, fl, mv("tackle2", "Normal", 40, acc=1), {}) is True
    fl["ability"] = "Guts"; ng["ability"] = "Static"
    assert R.hit_check(ng, fl, mv("tackle2", "Normal", 40, acc=1), {}) is False
    print("engine fixes ok")

    # ---- !loweriv
    call = lambda name, ctx, **kw: bot.get_command(name).callback(ctx, **kw)
    ctx = Ctx(); await call("loweriv", ctx, args="speed 5"); assert "lowered from 10 to **5**" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("loweriv", ctx, args="speed 7"); assert "only accepts a lower value" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("loweriv", ctx, args="speed 5"); assert "only accepts" in ctx.text()
    ctx = Ctx(); await call("loweriv", ctx, args="attack 0 1"); assert "to **0**" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("loweriv", ctx, args="attack 0"); assert "already 0" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("loweriv", ctx, args="nonsense"); assert "Pick a stat" in ctx.text()
    with db() as c: ivs = json.loads(c.execute("SELECT ivs FROM pokedex WHERE user_id=88 AND id=1").fetchone()["ivs"])
    assert ivs["speed"] == 5 and ivs["attack"] == 0 and ivs["hp"] == 10, ivs
    print("loweriv ok")

    # ---- !form
    assert bot.get_command("form") is not None
    ctx = Ctx(); await call("form", ctx, args="heat 1"); assert "no other forms" in ctx.text()
    ctx = Ctx(); await call("form", ctx, args="2"); assert "Which form?" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("form", ctx, args="heat 2"); assert "Heat" in ctx.text(), ctx.text()
    with db() as c: row = c.execute("SELECT * FROM pokedex WHERE user_id=88 AND id=2").fetchone()
    assert row["form"] == "heat" and row["pokemon_id"] == 479 and json.loads(row["moves"]) == ["tackle"], dict(row)
    poke = await pokemon_from_row(row)
    assert poke["id"] == 479 and poke["types"] == ["Electric", "Fire"] and poke["form_label"] == "Heat", poke["types"]
    ctx = Ctx(); await call("form", ctx, args="heat 2"); assert "already" in ctx.text()
    ctx = Ctx(); await call("form", ctx, args="normal 2"); assert "normal form" in ctx.text()
    with db() as c: assert c.execute("SELECT form FROM pokedex WHERE user_id=88 AND id=2").fetchone()["form"] is None
    # fusion needs the partner
    ctx = Ctx(); await call("form", ctx, args="black 3"); assert "fusing with **Zekrom**" in ctx.text(), ctx.text()
    with db() as c:
        assert c.execute("SELECT form FROM pokedex WHERE user_id=88 AND id=3").fetchone()["form"] is None
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) VALUES (88,4,644,'zekrom',50,2,?,'{}','[\"tackle\"]')", (IVS,))
    ctx = Ctx(); await call("form", ctx, args="black 3"); assert "fused with Zekrom" in ctx.text(), ctx.text()
    with db() as c: row = c.execute("SELECT * FROM pokedex WHERE user_id=88 AND id=3").fetchone()
    assert row["form"] == "black" and row["ability"] == "Teravolt", dict(row)
    ctx = Ctx(); await call("form", ctx, args="white 3"); assert "Reshiram" in ctx.text()
    print("form ok")

    # ---- every wild/menu message is public: only the PvP choice menu may be ephemeral
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pokebot")
    hits = []
    for dp, _, files in os.walk(root):
        for f in files:
            if f.endswith(".py") and "locales" not in dp:
                for n, line in enumerate(open(os.path.join(dp, f), encoding="utf-8"), 1):
                    if "ephemeral" in line and not (f == "pvp.py" and 'kwargs = {"ephemeral": True}' in line) and not line.strip().startswith(('"""', "#")) and "ONLY hidden" not in line and "(ephemeral)" not in line and "cache_control" not in line:
                        hits.append((f, n))
    assert not hits, hits
    print("public messages ok")

asyncio.run(main())
print("ROUND2 TESTS PASSED")

# ---- !moves page must stay under Discord's 1024-character field limit, also after translating to Spanish
async def moves_page_test():
    from pokebot.views.collection import MovesView
    from pokebot.i18n import tr_embed
    poke = await build_pokemon("pikachu", level=50, moves=["tackle"])
    entries = [{"slug": f"move-{i}", "name": f"Move Number {i}", "type": "Electric", "class": "physical", "power": 90, "accuracy": 100, "pp": 15}
               for i in range(60)]
    view = MovesView(1, poke, entries)
    assert view.pages > 4
    for page in range(view.pages):
        view.page = page
        emb = view.make_embed()
        assert all(len(f.value) <= 1024 for f in emb.fields), (page, [len(f.value) for f in emb.fields])
        es = tr_embed(emb, "es")
        assert all(len(f.value) <= 1024 for f in es.fields)
    print("moves pages ok")
asyncio.run(moves_page_test())
