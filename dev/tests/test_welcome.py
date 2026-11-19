"""The first message in a new server (welcome.py): it goes to the system channel, or else the first text channel the
bot can write in (with embeds), in the server's language, and tells admins to set up the announcements channel and
everyone about the Activity. A server where it can't write anywhere is fine too."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import welcome as W
from pokebot.bot import bot


class Perms:
    def __init__(self, ok): self.send_messages = self.embed_links = ok


class Channel:
    def __init__(self, name, position, ok):
        self.name, self.position, self.ok, self.sent = name, position, ok, []
    def permissions_for(self, me): return Perms(self.ok)
    async def send(self, **kw): self.sent.append(kw)


class Guild:
    def __init__(self, system, channels, locale="en-US"):
        self.name, self.me, self.system_channel, self.text_channels, self.preferred_locale = "G", object(), system, channels, locale


def run(guild): asyncio.run(W.say_hello(guild))

assert W.say_hello in bot.listeners["on_guild_join"]

# the system channel when the bot can write there
general, rules = Channel("general", 1, True), Channel("rules", 0, False)
run(Guild(general, [rules, general]))
embed = general.sent[0]["embed"]
fields = {f.name: f.value for f in embed.fields}
assert embed.title == "Thanks for adding Quintetmon!" and "`!legendchannel #channel`" in fields["1. Set up a channel (admins)"]
assert "Activities" in fields["3. Play from the Activity"] and "`!register`" in fields["2. Start playing"]

# otherwise the first channel (by position) it can write in
system, a, b = Channel("sys", 5, False), Channel("a", 2, True), Channel("b", 1, True)
run(Guild(system, [a, b]))
assert b.sent and not a.sent and not system.sent

# a Spanish server gets it in Spanish, with the Spanish command names
es = Channel("general", 0, True)
run(Guild(es, [es], locale="es-ES"))
embed = es.sent[0]["embed"]
fields = {f.name: f.value for f in embed.fields}
assert embed.title == "¡Gracias por agregar Quintetmon!" and "`!canallegendario #canal`" in fields["1. Configura un canal (administradores)"]
assert "`!registrar`" in fields["2. Empieza a jugar"] and "Actividades" in fields["3. Juega desde la Actividad"]

# every command it mentions exists
for name in ("legendchannel", "canallegendario", "register", "registrar", "starter", "inicial", "battle", "batalla",
             "explore", "explorar", "language", "idioma"):   # (!help / !ayuda is Discord's help command)
    assert bot.get_command(name) is not None, name

# nowhere to write: nothing breaks
run(Guild(None, [Channel("x", 0, False)]))
# leaving a server forgets its announcement channel
from pokebot.database import db
with db() as c:
    c.execute("INSERT INTO legend_channels (guild_id, channel_id, last_window) VALUES (77, 5, 0)")
    c.execute("INSERT INTO legend_channels (guild_id, channel_id, last_window) VALUES (78, 6, 0)")
asyncio.run(W.forget_guild(type("G", (), {"id": 77})()))
with db() as c:
    assert [r[0] for r in c.execute("SELECT guild_id FROM legend_channels")] == [78]
print("WELCOME TESTS PASSED")
