"""One private channel per guild on the official Discord (guild_channels.py): found category, made with @everyone
denied and the guild's verified members allowed, kept in step on join / leave / verification / rename, deleted when
the guild closes, recreated when deleted by hand, members who left the server skipped; the guild chat bridged both
ways (chat_bridge.py: only that guild's members come in)."""
import asyncio
from types import SimpleNamespace as NS
from fakes import *  # noqa: F401,F403
import discord
from pokebot.database import db, init_db
init_db()
from pokebot import guilds as G, guild_channels as GC, chat as C, chat_bridge as B, verify as V


class Chan:
    ids = 800
    def __init__(self, guild, name, category=None, topic=None, overwrites=None):
        Chan.ids += 1
        self.id, self.guild, self.name, self.category, self.topic = Chan.ids, guild, name, category, topic
        self.overwrites, self.deleted, self.edits, self.made = dict(overwrites or {}), False, 0, []

    async def edit(self, name=None, topic=None, overwrites=None, reason=None):
        self.edits += 1
        if name is not None:
            self.name, self.topic = name, topic
        if overwrites is not None:
            self.overwrites = dict(overwrites)

    async def delete(self, reason=None):
        self.deleted = True
        self.guild.chans.pop(self.id, None)

    def permissions_for(self, me):
        return NS(manage_webhooks=True)

    async def webhooks(self):
        return list(self.made)

    async def create_webhook(self, name=None, reason=None):
        h = NS(name=name, token="t", user=NS(id=99), sent=[])
        async def send(content, username=None, avatar_url=None, allowed_mentions=None, wait=False):
            h.sent.append((content, username))
            return NS(id=6000 + len(h.sent))
        h.send = send
        self.made.append(h)
        return h


class Server:
    def __init__(self):
        self.id, self.preferred_locale = 4242, "es-ES"
        self.default_role = discord.Role(4242, "@everyone")
        self.me = discord.Object(99, type=discord.Member)
        self.chans = {}
        self.in_server = {900, 901}
        self.categories = [NS(id=1, name="📢 INFO", guild=self), NS(id=2, name="🏰 GUILDS / GREMIOS", guild=self)]

    def get_channel(self, cid):
        return self.chans.get(cid)

    def get_member(self, mid):
        return None

    async def fetch_member(self, mid):
        if mid not in self.in_server:
            raise discord.NotFound("gone")
        return NS(id=mid)

    async def create_text_channel(self, name, category=None, topic=None, overwrites=None, reason=None):
        ch = Chan(self, name, category, topic, overwrites)
        self.chans[ch.id] = ch
        return ch


S = Server()
from pokebot.bot import bot
bot.guilds = [S]
bot.get_channel = lambda cid: S.chans.get(cid)
bot.get_user = lambda i: None
LOOP = asyncio.new_event_loop()
run = LOOP.run_until_complete


def sync():
    GC._MEMBERS.clear()
    return run(GC.sync(now=0))


def viewers(ch):
    return {t.id for t, o in ch.overwrites.items() if not isinstance(t, discord.Role) and o.view_channel} - {99}


with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100000), (2, 'Misty', 100000), "
              "(3, 'Brock', 100000)")
    V._tables(c)
    c.execute("INSERT INTO discord_links (discord_id, user_id, discord_name, at) VALUES (900, 1, 'ash', 0), (902, 3, 'brock', 0)")

assert GC.category().id == 2 and GC.channel_name("QTM", "Los Pros!") == "qtm-los-pros"
assert sync() == {"made": 0, "renamed": 0, "members": 0, "deleted": 0}          # no guilds yet

gid = G.found(1, "Los Pros", "QTM")
G.settings(1, open_=True)
assert sync()["made"] == 1
ch = S.chans[GC.channel_of(gid)]
assert ch.name == "qtm-los-pros" and ch.category.id == 2 and "[QTM] Los Pros" in ch.topic
assert ch.overwrites[S.default_role].view_channel is False and viewers(ch) == {900}
assert sync() == {"made": 0, "renamed": 0, "members": 0, "deleted": 0} and ch.edits == 0     # nothing changed: no calls

G.request(2, gid)                                    # joins, not verified: nothing
assert sync()["members"] == 0
with db() as c:
    c.execute("INSERT INTO discord_links (discord_id, user_id, discord_name, at) VALUES (901, 2, 'misty', 0)")
assert sync()["members"] == 1 and viewers(ch) == {900, 901}
G.request(3, gid)                                    # verified but not in the server any more: skipped
assert sync()["members"] == 0 and viewers(ch) == {900, 901}
G.kick(1, 2)
assert sync()["members"] == 1 and viewers(ch) == {900}

G.rename(1, "Los Mejores", "TOP")
assert sync()["renamed"] == 1 and ch.name == "top-los-mejores" and "[TOP] Los Mejores" in ch.topic

# ---- the guild chat, both ways
async def game_line():
    C._RATE.clear()
    C.send(1, "Ash", "guild", "hola gremio")
    for _ in range(5):
        await asyncio.sleep(0)
    await asyncio.gather(*list(B._TASKS))
run(game_line())
assert ch.made[0].sent == [("hola gremio", "Ash")]


def dmsg(mid, author, content):
    async def react(e): pass
    return NS(id=mid, channel=ch, guild=S, author=NS(id=author, bot=False), content=content, webhook_id=None,
              attachments=[], stickers=[], type=discord.MessageType.default, add_reaction=react)
S.get_role = lambda i: None
C._RATE.clear()
assert run(B.handle_message(dmsg(1, 900, "desde discord"))) == "ok"
lines = C.fetch(1, "guild")["messages"]
assert lines[-1]["text"] == "desde discord" and lines[-1]["discord"] and lines[-1]["name"] == "Ash"
assert run(B.handle_message(dmsg(2, 901, "ya no soy del gremio"))) == "outsider"
assert run(B.handle_delete([1])) == 1
assert C.fetch(1, "guild")["messages"][-1]["text"] == "hola gremio"

# ---- deleted by hand: made again; the guild closes: its channel goes
run(ch.delete())
assert sync()["made"] == 1
ch2 = S.chans[GC.channel_of(gid)]
G.kick(1, 3)
G.leave(1)
assert sync()["deleted"] == 1 and ch2.deleted and GC.channel_of(gid) is None

GC.set_category("off")
assert GC.category() is None
GC.set_category("")
print("guild channels ok")
