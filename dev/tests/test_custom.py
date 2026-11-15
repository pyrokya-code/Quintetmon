"""Custom moves / abilities / Mega / !give (pokebot/custom/content.py) end to end, offline."""
import asyncio
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()                                   # imports custom/content.py
from pokebot.bot import bot
from pokebot import api
from pokebot.builder import attach_forms, build_pokemon, pokemon_from_row
from pokebot.custom.content import GIFTS
from pokebot.custom.registry import ABILITIES, MEGA_LABELS
from pokebot.engine.ai import new_field
from pokebot.engine.core import apply_on_entry_abilities, can_mega, mega_evolve, ab
from pokebot.engine.turn import play_turn
from pokebot.items import ITEMS, shop_items
from pokebot.ownership import find_owned

species(181, "ampharos", ["Electric"], [90, 75, 85, 115, 90, 55], abil=("Static",))
species(10045, "ampharos-mega", ["Electric", "Dragon"], [90, 95, 105, 165, 110, 45], abil=("Mold Breaker",))
api.POKEMON_CACHE["ampharos-mega"]["species"] = "ampharos"
species(172, "pichu", ["Electric"], [20, 40, 15, 35, 35, 60], abil=("Static",))

class Ctx(dcmds.Context):
    def __init__(self, uid=77):
        self.author = Obj(id=uid, name="admin", display_name="admin"); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw))
    def text(self): return "\n".join(str(c) for c, _ in self.sent if c)

def run(coro): return asyncio.get_event_loop().run_until_complete(coro)

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (500, 'Ash', 100)")

# ---- registration ----
assert {"static-reservoir", "beacon-surge", "lamp-shell"} <= set(ABILITIES)
assert "static-lance" in api.MOVE_CACHE and api.MOVE_CACHE["static-lance"]["status_effect"] == "par"
assert ITEMS["ampharosite-z"]["not_for_sale"] and ITEMS["ampharosite-z"] not in shop_items("mega")
patched = api.apply_patch({"name": "ampharos", "species": "ampharos", "levelup": {"tackle": 1}, "other": [],
                           "std_abilities": ["Static"], "hidden_abilities": []})
assert patched["levelup"]["static-lance"] == 1 and patched["hidden_abilities"] == ["Static Reservoir"]
print("registration ok")

# ---- !give ----
ctx, member = Ctx(), Obj(id=500, display_name="Ash")
run(bot.get_command("give").callback(ctx, member, "ampharos-z"))
print(ctx.text())
assert "Gave **Ampharos**" in ctx.text() and "Static Reservoir" in ctx.text(), ctx.text()
row = find_owned(500)
assert row["held_item"] == "ampharosite-z" and row["nickname"] == "Beacon" and row["slot"] == 1
run(bot.get_command("give").callback(ctx := Ctx(), member, "nope"))
assert "Presets" in ctx.text()
run(bot.get_command("give").callback(ctx := Ctx(), Obj(id=999, display_name="Ghost"), "ampharos-z"))
assert "not registered" in ctx.text(), ctx.text()
print("give ok")

# ---- the stored Pokemon loads back with everything ----
me = run(pokemon_from_row(row)); run(attach_forms(me))
assert me["ability"] == "Static Reservoir" and [m["slug"] for m in me["moves"]] == GIFTS["ampharos-z"]["moves"]
assert me["nature"] == "Modest" and me["held_item"] == "ampharosite-z" and me["label"] == "Beacon"
assert can_mega(me) and me["mega_info"]["label"] == "Mega Ampharos Z", me["mega_info"]
print("load ok")

# ---- Mega Evolution into the custom form with the custom ability ----
foe = run(build_pokemon("pichu", level=50, nature="Hardy"))
field = new_field([me], foe); log = []
before_spa = me["special-attack"]
assert mega_evolve(me, foe, field, log), log
print("\n".join(log))
assert me["ability"] == "Beacon Surge" and me["types"] == ["Electric", "Dragon"] and me["special-attack"] > before_spa
assert me["base_stats"]["special-attack"] == 175
assert field.get("terrain") == "electric", "Beacon Surge entry hook should have set Electric Terrain"
assert "Mega Ampharos Z" in "\n".join(log)

# ---- custom moves ----
foe = run(build_pokemon("pichu", level=50, nature="Hardy")); foe["types"] = ["Normal"]
field = new_field([me], foe)
lance, drain, focus, rest = me["moves"]
log = []; me["current_hp"] = me["max_hp"] // 2; hp0 = me["current_hp"]
play_turn(me, foe, drain, api.MOVE_CACHE["tackle"], log, field)
assert foe["current_hp"] < foe["max_hp"] and me["current_hp"] > hp0 - 50, log              # Dynamo Drain healed the user
log = []; s0 = me["stat_stages"]["spa"]
play_turn(me, foe, focus, api.MOVE_CACHE["tackle"], log, field)
assert me["stat_stages"]["spa"] == s0 + 1 and me["stat_stages"]["spe"] == 1, (me["stat_stages"], log)   # Flux Focus
log = []; me["current_hp"] = 10
play_turn(me, foe, rest, api.MOVE_CACHE["tackle"], log, field)
assert me["current_hp"] > 10 + me["max_hp"] // 3, (me["current_hp"], me["max_hp"], log)   # Lighthouse Rest healed ~50%
import random
random.seed(1); hits = 0
for _ in range(60):
    f = run(build_pokemon("pichu", level=50)); f["types"] = ["Normal"]; f["current_hp"] = f["max_hp"] = 9999
    play_turn(me, f, lance, api.MOVE_CACHE["tackle"], [], new_field([me], f)); hits += f["status"] == "par"
assert 5 <= hits <= 35, hits                                                                # ~30% paralysis from Static Lance
print("moves ok")

# ---- Static Reservoir (immune + absorb) ----
base = run(build_pokemon("ampharos", level=50, ability="Static Reservoir", nature="Hardy"))
zap = run(build_pokemon("pikachu", level=50, nature="Hardy"))
log = []; hp = base["current_hp"]
play_turn(zap, base, api.MOVE_CACHE["thunderbolt"], api.MOVE_CACHE["tackle"], log, new_field([zap], base))
assert base["current_hp"] <= hp and base["stat_stages"]["spa"] == 1 and "Static Reservoir" in "\n".join(log), log
print("immunity ok")

# ---- Lamp Shell (incoming_mult + after_hit) ----
shell = run(build_pokemon("ampharos", level=50, ability="Lamp Shell", nature="Hardy"))
plain = run(build_pokemon("ampharos", level=50, ability="Static", nature="Hardy"))
atk = run(build_pokemon("hariyama", level=50, nature="Hardy")); atk["types"] = ["Normal"]
from pokebot.engine.damage import calc_damage
random.seed(5); a = calc_damage(atk, shell, api.MOVE_CACHE["ember"])[0]; random.seed(5); b = calc_damage(atk, plain, api.MOVE_CACHE["ember"])[0]
assert a < b, (a, b)                                                                        # special damage reduced
log = []; hp = atk["current_hp"]
play_turn(atk, shell, api.MOVE_CACHE["tackle"], api.MOVE_CACHE["tackle"], log, new_field([atk], shell))
assert "scorched" in "\n".join(log), log
print("lamp shell ok")

# ---- non-custom abilities untouched ----
assert ab(plain) == "static"

# ---- new species ----
pk = run(api.get_pokemon_base("90100"))
assert pk["name"] == "sparklet" and pk["species"] == "sparklet" and pk["types"] == ["Electric", "Fairy"]
sp = run(build_pokemon("sparklet", level=10, dex_id=90100))
assert sp["name"] == "Sparklet" and sp["ability"] == "Static Reservoir"
ctx = Ctx(); run(bot.get_command("give").callback(ctx, member, "sparklet")); assert "Gave **Sparklet**" in ctx.text(), ctx.text()
row2 = [r for r in [find_owned(500, "sparklet")]][0]
back = run(pokemon_from_row(row2)); assert back["name"] == "Sparklet" and back["id"] == 90100
print("new species ok")

# ---- buying the stone is refused ----
ctx = Ctx(500); run(bot.get_command("buy").callback(ctx, order="ampharosite z")); assert "can't be bought" in ctx.text(), ctx.text()
print("CUSTOM TESTS PASSED")
