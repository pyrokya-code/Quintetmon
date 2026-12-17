"""The custom content helpers (custom/tools.py: moves / abilities / Mega / !give) end to end, offline. The game ships
no custom content: custom_fixture.py registers a sample set for this test."""
import asyncio
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
import custom_fixture  # noqa: F401  (test-only custom content: the game ships none)                                   # imports custom/content.py
from pokebot.bot import bot
from pokebot import api
from pokebot.builder import attach_forms, build_pokemon, pokemon_from_row
from pokebot.custom.content import GIFTS
from pokebot.custom import content as _content
assert _content.GIFTS is GIFTS and set(GIFTS) == {"zuper-ampharos"}   # only the fixture's preset
from pokebot.custom.registry import ABILITIES
from pokebot.engine.ai import new_field
from pokebot.engine.core import apply_on_entry_abilities, can_mega, mega_evolve, ab
from pokebot.engine.turn import play_turn
from pokebot.items import ITEMS
from pokebot.loot import RARITY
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

# ---- registration (custom/content.py: Zuper Ampharos) ----
assert "zuperbia-blessing" in ABILITIES
assert "static-lance" in api.MOVE_CACHE and api.MOVE_CACHE["static-lance"]["status_effect"] == "par"
assert api.MOVE_CACHE["sucker-bolt"]["priority"] == 3
assert ITEMS["zuper-ampharosite"]["not_for_sale"] and "zuper-ampharosite" not in RARITY      # never drops, can't be sold
print("registration ok")

# ---- !give ----
ctx, member = Ctx(), Obj(id=500, display_name="Ash")
run(bot.get_command("give").callback(ctx, member, "zuper-ampharos"))
print(ctx.text())
assert "Gave **" in ctx.text() and "Static" in ctx.text(), ctx.text()
row = find_owned(500)
assert row["held_item"] == "zuper-ampharosite" and row["nickname"] == "Zuper" and row["slot"] == 1
run(bot.get_command("give").callback(ctx := Ctx(), member, "nope"))
assert "Presets" in ctx.text()
run(bot.get_command("give").callback(ctx := Ctx(), Obj(id=999, display_name="Ghost"), "zuper-ampharos"))
assert "not registered" in ctx.text(), ctx.text()
print("give ok")

# ---- the stored Pokemon loads back with everything ----
me = run(pokemon_from_row(row)); run(attach_forms(me))
assert [m["slug"] for m in me["moves"]] == GIFTS["zuper-ampharos"]["moves"]
assert me["nature"] == "Timid" and me["held_item"] == "zuper-ampharosite" and me["label"] == "Zuper"
assert can_mega(me), me.get("mega_info")
print("load ok")

# ---- Mega Evolution into the custom form with the custom ability ----
foe = run(build_pokemon("pichu", level=50, nature="Hardy"))
field = new_field([me], foe); log = []
assert mega_evolve(me, foe, field, log), log
print("\n".join(log))
assert ab(me) == "zuperbia-blessing" and me["types"] == ["Electric", "Dragon"]
assert me["base_stats"]["speed"] == 152
assert field.get("terrain") == "electric", "Zuperbia Blessing should set Electric Terrain on entry"
print("mega ok")

# ---- custom moves: Draco Planet raises the user's Sp. Atk by 2 ----
foe = run(build_pokemon("pichu", level=50, nature="Hardy")); foe["types"] = ["Normal"]; foe["current_hp"] = foe["max_hp"] = 9999
log = []; s0 = me["stat_stages"]["spa"]
play_turn(me, foe, api.MOVE_CACHE["draco-planet"], api.MOVE_CACHE["tackle"], log, new_field([me], foe))
assert me["stat_stages"]["spa"] == min(6, s0 + 2), (me["stat_stages"], log)
print("moves ok")

# ---- Zuperbia Blessing: Electric hits Ground types, but Volt Absorb still blocks it (what its description says) ----
z = run(build_pokemon("ampharos", level=50, ability="Zuperbia Blessing", nature="Hardy"))
for case, ability in (("ground", "Overgrow"), ("volt absorb", "Volt Absorb")):
    target = run(build_pokemon("hariyama", level=50, ability=ability, nature="Hardy"))
    target["types"] = ["Ground"]; target["current_hp"] = target["max_hp"] = 9999
    hp = target["current_hp"]; log = []
    play_turn(z, target, api.MOVE_CACHE["thunderbolt"], api.MOVE_CACHE["tackle"], log, new_field([z], target))
    if case == "ground":
        assert target["current_hp"] < hp, log                         # the Ground immunity is ignored
    else:
        assert target["current_hp"] >= hp, log                        # Volt Absorb still absorbs it
plain = run(build_pokemon("ampharos", level=50, ability="Static", nature="Hardy"))
target = run(build_pokemon("hariyama", level=50, ability="Overgrow", nature="Hardy")); target["types"] = ["Ground"]
target["current_hp"] = target["max_hp"] = 9999
play_turn(plain, target, api.MOVE_CACHE["thunderbolt"], api.MOVE_CACHE["tackle"], [], new_field([plain], target))
assert target["current_hp"] == 9999                                     # without the ability Ground is immune
print("zuperbia immunity ok")

# ---- the custom stone can't go on the market ----
from pokebot import market
assert not market.sellable("zuper-ampharosite")
# a custom Mega Stone's icon: the stone of the Mega it is based on, else the bot's own drawing
from pokebot.items import ITEMS as _IT, item_icon_url as _icon, CUSTOM_MEGA_ICON
assert _icon("zuper-ampharosite").endswith("/ampharosite.png"), _icon("zuper-ampharosite")
_saved = _IT["zuper-ampharosite"]["icon_of"]; _IT["zuper-ampharosite"]["icon_of"] = None
assert _icon("zuper-ampharosite") == CUSTOM_MEGA_ICON
_IT["zuper-ampharosite"]["icon_of"] = _saved
from pokebot.activity_scene import art_png
assert art_png("custom-mega-stone")[:4] == b"\x89PNG"
print("CUSTOM TESTS PASSED")
