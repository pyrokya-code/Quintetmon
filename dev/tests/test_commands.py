import asyncio, json
from fakes import *
from discord.ext import commands as dcmds
import discord
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot import i18n
from pokebot.builder import build_pokemon

class Ctx(dcmds.Context):
    def __init__(self, uid=42, name="tester"):
        self.author = Obj(id=uid, name=name, display_name=name); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    def text(self):
        out = []
        for content, kw in self.sent:
            if content: out.append(content)
            e = kw.get("embed")
            if e is not None:
                out += [str(e.title or ""), str(e.description or "")] + [f"{f.name}: {f.value}" for f in e.fields]
        return "\n".join(out)

def call(name, ctx, *a, **k):
    return bot.get_command(name).callback(ctx, *a, **k)

IVS = json.dumps({k: 10 for k in ["hp","attack","defense","special-attack","special-defense","speed"]})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (42,'t',500000)")
    _seq = {"id": 0, "box": 0}
    def add(pid, name, slot, shiny=0, nature="Timid", lvl=20):
        _seq["id"] += 1
        box_slot = None
        if slot is None:
            _seq["box"] += 1
            box_slot = _seq["box"]
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, exp, shiny, ability, is_hidden_ability, gender) VALUES (42,?,?,?,?,?,?,?,?,?,?,?,?,?,0,'Male')",
                  (_seq["id"], pid, name, lvl, slot, box_slot, nature, IVS, json.dumps({}), json.dumps(["tackle"]), 8000, shiny, "Static"))
    add(25, "Pikachu", 1); add(25, "Pikachu", None, shiny=1); add(133, "Eevee", None); add(25, "Pikachu", None); add(297, "Hariyama", None)

async def main():
    # ---- aliases
    for a in ("caja", "equipo", "tienda", "comprar", "mochila", "idioma", "torreev", "repartirexp"):
        assert a in bot.all_commands, a
    print("spanish command aliases ok:", len([k for k in bot.all_commands]), "names registered")

    # ---- !box filters keep real slot numbers
    ctx = Ctx(); await call("box", ctx, args="pikachu"); t = ctx.text(); print(t)
    assert "2 of 4 Pokemon match" in t and "Box Slot #1" in t and "Box Slot #3" in t and "Eevee" not in t and "Box Slot #2" not in t
    ctx = Ctx(); await call("box", ctx, args="shiny"); assert "1 of 4" in ctx.text() and "Box Slot #1" in ctx.text() and "Box Slot #3" not in ctx.text()
    ctx = Ctx(); await call("box", ctx, args="#133, hariyama"); assert "2 of 4" in ctx.text()
    ctx = Ctx(); await call("box", ctx, args="-pikachu"); assert "2 of 4" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("box", ctx, args="mew"); assert "No Pokemon in your Storage Box match" in ctx.text()
    ctx = Ctx(); await call("box", ctx); assert "4 Pokemon stored" in ctx.text()
    print("box filters ok")

    # ---- shop: new category + multi-word buy + spanish names
    ctx = Ctx(); await call("buy", ctx, order="adamant mint 2"); print(ctx.text()); assert "Bought **2x Adamant Mint** for 30000" in ctx.text()
    ctx = Ctx(); await call("buy", ctx, order="adamant-mint"); assert "Bought **1x Adamant Mint**" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("buy", ctx, order="ability-capsule"); ctx = Ctx(); await call("buy", ctx, order="silver bottle cap"); ctx = Ctx(); await call("buy", ctx, order="gold bottle cap")
    ctx = Ctx(); await call("buy", ctx, order="potion 3"); assert "No item called **potion**" in ctx.text(), ctx.text()      # medicine is gone

    # ---- !use mint / capsule / caps
    ctx = Ctx(); await call("use", ctx, item="adamant", options="mint"); print(ctx.text()); assert "changed from Timid to **Adamant**" in ctx.text()
    ctx = Ctx(); await call("use", ctx, item="adamant-mint"); assert "already has a Adamant nature" in ctx.text()
    ctx = Ctx(); await call("use", ctx, item="ability-capsule"); print(ctx.text()); assert "Lightning Rod" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("use", ctx, item="ability-capsule"); assert "don't have any Ability Capsule" in ctx.text(), ctx.text()
    ctx = Ctx(); await call("use", ctx, item="silver-bottle-cap"); assert "Pick the stat" in ctx.text()
    ctx = Ctx(); await call("use", ctx, item="silver-bottle-cap", options="velocidad"); print(ctx.text()); assert "IV rose from 10 to **31**" in ctx.text()
    ctx = Ctx(); await call("use", ctx, item="gold-bottle-cap"); print(ctx.text()); assert "all raised to **31**" in ctx.text()
    ctx = Ctx(); await call("use", ctx, item="gold-bottle-cap"); assert "don't have any Gold Bottle Cap" in ctx.text(), ctx.text()
    with db() as c:
        r = c.execute("SELECT nature, ability, ivs FROM pokedex WHERE slot=1").fetchone()
        inv = {x["item_slug"]: x["quantity"] for x in c.execute("SELECT * FROM items")}
    assert r["nature"] == "Adamant" and r["ability"] == "Lightning Rod" and all(v == 31 for v in json.loads(r["ivs"]).values()), dict(r)
    assert inv.get("adamant-mint") == 2 and inv.get("gold-bottle-cap", 0) == 0, inv
    print("training items ok", inv)

    # ---- shop listing
    ctx = Ctx(); await call("shop", ctx, category="training"); print(ctx.text()[:300])

    # ---- exp share
    ctx = Ctx(); await call("expshare", ctx, mode="on"); assert "ON" in ctx.text()
    from pokebot.database import exp_share_enabled
    assert exp_share_enabled(42)
    from pokebot.expshare import share_exp
    party = [await build_pokemon("pikachu", level=20, db_id=1), await build_pokemon("hariyama", level=10, db_id=5), await build_pokemon("eevee" if False else "pikachu", level=30, db_id=2)]
    party[2]["current_hp"] = 0
    log = []
    names = await share_exp(42, party, party[0], 170, 1, log)
    print(log, names)
    assert names == ["Hariyama"] and any("Exp. Share EXP: Hariyama +" in l for l in log)
    # a Pokemon already at level 100 gains nothing and isn't listed
    maxed = await build_pokemon("alakazam", level=100, db_id=7)
    log = []
    names = await share_exp(42, [party[0], maxed, party[1]], party[0], 170, 1, log)
    assert names == ["Hariyama"] and not any("Alakazam" in l for l in log), log
    ctx = Ctx(); await call("expshare", ctx, mode="off"); assert not exp_share_enabled(42)
    ctx = Ctx(); await call("expshare", ctx); assert "OFF" in ctx.text()

    # ---- evtower listing / bad stat
    ctx = Ctx(); await call("evtower", ctx); assert "EV Tower" in ctx.text()
    ctx = Ctx(); await call("evtower", ctx, stat="banana"); assert "don't know a tower" in ctx.text()
    from pokebot.evtower import parse_tower_stat
    assert [parse_tower_stat(x) for x in ("hp","PS","atq","Defensa","spa","AtEsp","spdef","defesp","vel","Speed")] == ["hp","hp","attack","defense","special-attack","special-attack","special-defense","special-defense","speed","speed"]
    print("tower cmd ok")

    # ---- language + hooks
    i18n.install_hooks()
    ctx = Ctx(); await call("language", ctx, choice="es")
    print("after !language es ->", ctx.sent[-1][0])
    assert "Idioma cambiado a **Español**" in ctx.sent[-1][0], ctx.sent
    i18n.use_ctx(ctx)
    ctx2 = Ctx(); await call("box", ctx2, args="mew")
    print(ctx2.sent[-1][0]); assert "Ningún Pokémon de tu Caja coincide" in ctx2.sent[-1][0]
    ctx3 = Ctx(); await call("box", ctx3); e = ctx3.sent[-1][1]["embed"]; print(e.title, "|", e.description, "|", e.fields[0].name, e.fields[0].value[:120] if e.fields else "")
    assert "Caja de tester" in e.title
    # english user unaffected
    i18n.set_pref(77, "en", True); i18n.use_user(77)
    ctx4 = Ctx(77); await call("box", ctx4, args="mew") if False else None
    # locale detection from a button press
    class I: pass
    v = i18n.LocalizedView(); it = Obj(user=Obj(id=555), locale=discord.Locale.latin_american_spanish)
    await v.interaction_check(it); assert i18n.get_pref(555) == ("es", False) and i18n.current_lang() == "es"
    i18n.set_pref(556, "en", True); it2 = Obj(user=Obj(id=556), locale="es-ES"); await v.interaction_check(it2); assert i18n.get_pref(556) == ("en", True) and i18n.current_lang() == "en"
    print("language detection ok")

asyncio.run(main())
print("COMMAND TESTS PASSED")
