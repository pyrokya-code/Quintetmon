"""!ability and the ability line of the summary card: custom abilities (desc / desc_es) and PokeAPI ones."""
import asyncio
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
import custom_fixture  # noqa: F401  (test-only custom content: the game ships none)                                        # registers custom/content.py (Zuperbia Blessing)
from pokebot import api
from pokebot.bot import bot
from pokebot.i18n import set_pref, tr, use_user


def run(coro): return asyncio.new_event_loop().run_until_complete(coro)


# PokeAPI is offline in tests: one real ability in PokeAPI's shape, nothing else exists
STATIC = {"name": "static",
          "names": [{"language": {"name": "en"}, "name": "Static"}, {"language": {"name": "es"}, "name": "Elec. Estática"}],
          "effect_entries": [{"language": {"name": "en"}, "short_effect": "Has a 30% chance of paralyzing attacking Pokemon on contact.",
                              "effect": "long text"}],
          "flavor_text_entries": [{"language": {"name": "es"}, "flavor_text": "Puede paralizar\nal contacto."},
                                  {"language": {"name": "en"}, "flavor_text": "May paralyze on contact."},
                                  {"language": {"name": "es"}, "flavor_text": "Puede paralizar al\fRival si lo toca."}]}


async def fake_fetch(url):
    return STATIC if url.endswith("/ability/static") else None
api.fetch_json = fake_fetch

# ---- the info: custom first, PokeAPI otherwise ----
info = run(api.get_ability_info("Zuperbia Blessing"))
assert info["custom"] and info["name"] == "Zuperbia Blessing" and "Electric Terrain" in info["desc"]
assert api.ability_text(info, "es").startswith("Al entrar en combate activa un Electric Terrain permanente")
real = run(api.get_ability_info("static"))
assert real == {"name": "Static", "desc": "Has a 30% chance of paralyzing attacking Pokemon on contact.",
                "desc_es": "", "custom": False}, real         # real abilities: English only (Spanish game texts use Spanish names)
assert run(api.get_ability_info("made up")) is None
assert api.ability_text({"desc": "Only English", "desc_es": ""}, "es") == "Only English"        # Spanish falls back
print("info ok")


class Ctx:
    def __init__(self, uid=71): self.author = Obj(id=uid, name="a", display_name="a"); self.guild = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append((content, kw))
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()


cmd = bot.get_command("ability").callback
ctx = Ctx(); run(cmd(ctx, ability_name="zuperbia blessing"))
e = ctx.sent[0][1]["embed"]
assert e.title == "Zuperbia Blessing" and e.description.startswith("When it enters battle it sets a permanent Electric Terrain") and e.footer.text == "Custom ability of this bot"
ctx = Ctx(); run(cmd(ctx, ability_name="Static"))
assert ctx.sent[0][1]["embed"].description.startswith("Has a 30% chance")
ctx = Ctx(); run(cmd(ctx, ability_name="made up"))
assert ctx.sent[0][0] == "I don't know an ability called **made up**."
set_pref(71, "es", True); use_user(71)
ctx = Ctx(); run(cmd(ctx, ability_name="static"))
assert ctx.sent[0][1]["embed"].description.startswith("Has a 30% chance")                   # English for everyone
ctx = Ctx(); run(cmd(ctx, ability_name="zuperbia blessing"))
assert ctx.sent[0][1]["embed"].description.startswith("Al entrar en combate activa un Electric Terrain permanente")          # custom: its desc_es
assert tr("Custom ability of this bot", "es") == "Habilidad personalizada de este bot"
set_pref(71, "en", True); use_user(71)
print("command ok")

# ---- the !info card says what the ability does ----
from pokebot.builder import build_pokemon
from pokebot.views import summary


async def card(ability):
    poke = await build_pokemon("pikachu", level=20, ability=ability, db_id=1)
    async def fake_from_row(row): return poke
    summary.pokemon_from_row = fake_from_row
    ctx = Ctx()
    await summary.render_pokemon_summary(ctx, {"slot": 1, "pokemon_name": "Pikachu", "nickname": None})
    return ctx.sent[0][1]["embed"].description


desc = run(card("Zuperbia Blessing"))
assert "**Ability:** **Zuperbia Blessing**\n*When it enters battle it sets a permanent Electric Terrain" in desc, desc
desc = run(card("Static"))
assert "*Has a 30% chance of paralyzing" in desc, desc
print("ABILITY TESTS PASSED")
