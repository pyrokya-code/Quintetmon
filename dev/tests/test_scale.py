"""Things that matter with many players: bounded memory caches, sharding, slash commands, battles across restarts."""
import io
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from PIL import Image

from pokebot.api import LRUCache
from pokebot import rendering

# ---- LRU cache forgets the least recently used entry ----
c = LRUCache(2)
c.put("a", 1); c.put("b", 2); assert c.get("a") == 1      # "a" is now the most recent
c.put("c", 3)
assert "b" not in c and c.get("a") == 1 and c.get("c") == 3 and len(c) == 2
print("lru ok")

# ---- an animated sprite keeps at most MAX_GIF_FRAMES frames, and the frame cache is bounded ----
def gif(n, color):
    frames = [Image.new("RGBA", (40, 40), (color, i * 4 % 255, 0, 255)) for i in range(n)]
    buf = io.BytesIO(); frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:], duration=50, loop=0)
    buf.seek(0); return Image.open(buf)

big = gif(60, 10)
frames = rendering.extract_sprite_frames(big, 200)
assert len(frames) == rendering.MAX_GIF_FRAMES == 24, len(frames)
assert frames[0].size == (200, 200)
assert rendering.extract_sprite_frames(big, 200) is frames                     # cached
rendering._FRAME_CACHE.clear()
for i in range(rendering._FRAME_CACHE.maxsize + 10):
    rendering.extract_sprite_frames(gif(2, i % 255), 50)
assert len(rendering._FRAME_CACHE) == rendering._FRAME_CACHE.maxsize
print("frame cache ok")

# ---- slash commands: descriptions within Discord's 100 characters, Spanish names / texts from the translator ----
import asyncio
from discord import app_commands
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.slash import PokeTranslator, shorten, slash_description

assert shorten("Browse your Storage Box: `!box [page]`. More text.") == "Browse your Storage Box"
assert shorten("Pick your starter Pokemon, e.g. `!starter bulbasaur`. Run it") == "Pick your starter Pokemon"
assert len(shorten("x" * 300)) == 100
for c in bot.commands:
    for lang in ("en", "es"):
        d = slash_description(c, lang)
        assert 1 <= len(d) <= 100 and "`" not in d, (c.name, lang, d)
assert slash_description(bot.get_command("box"), "es") == "Explora tu Caja"

class Ctx:                      # stand-in for discord's TranslationContext
    def __init__(self, where, data=None): self.location, self.data = where, data
L = app_commands.TranslationContextLocation
t = PokeTranslator()
def run(coro): return asyncio.get_event_loop().run_until_complete(coro)
box = bot.get_command("box")
assert run(t.translate(app_commands.locale_str("box"), "es-ES", Ctx(L.command_name, box))) == "caja"
assert run(t.translate(app_commands.locale_str("box"), "es-419", Ctx(L.command_name, box))) == "caja"
assert run(t.translate(app_commands.locale_str("box"), "en-US", Ctx(L.command_name, box))) is None
assert run(t.translate(app_commands.locale_str("evs"), "es-ES", Ctx(L.command_name, bot.get_command("evs")))) is None   # same name
assert run(t.translate(app_commands.locale_str("slot"), "es-ES", Ctx(L.parameter_name))) == "espacio"
assert run(t.translate(app_commands.locale_str("Party slot 1-6 (empty = your lead)"), "es-ES", Ctx(L.parameter_description))) \
    == "Espacio del equipo 1-6 (vacío = tu líder)"
print("slash ok")

# ---- !release takes its slots as text now (slash commands can't take a variable number of options) ----
class C:
    def __init__(self): self.author = Obj(id=31, name="r", display_name="r"); self.guild = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append(content)
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (31, 'r', 0)")
    for i, (slot, box_slot) in enumerate([(1, None), (None, 1), (None, 2)], start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, friendship, "
                  "slot, box_slot, shiny, ability, gender) VALUES (31, ?, 25, 'Pikachu', 5, 0, '[]', '{}', '{}', 'Hardy', 70, ?, ?, 0, 'x', '-')",
                  (i, slot, box_slot))
release = bot.get_command("release").callback
ctx = C(); run(release(ctx, "box", slots="1 x")); assert "Usage" in ctx.sent[0], ctx.sent
ctx = C(); run(release(ctx, "box", slots="")); assert "Usage" in ctx.sent[0], ctx.sent
ctx = C(); run(release(ctx, "box", slots="1, 2")); assert ctx.sent and "Usage" not in ctx.sent[0], ctx.sent
print("release ok")

# ---- dev commands: only the developer in config.DEV_IDS, and never shown to players ----
from pokebot.config import DEV_IDS
assert DEV_IDS == frozenset({348211542979903499})
for name in ("give", "backup"):
    cmd = bot.get_command(name)
    assert cmd.hidden and len(cmd.checks) >= 1, name
    dev_check = cmd.checks[-1]
    assert dev_check(Obj(author=Obj(id=348211542979903499))) and not dev_check(Obj(author=Obj(id=1))), name
print("dev ok")
print("SCALE TESTS PASSED")
