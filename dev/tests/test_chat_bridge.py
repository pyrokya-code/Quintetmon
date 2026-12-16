"""The global chat <-> the official Discord's chat channels (chat_bridge.py): game lines go out through a webhook under
the trainer's name and tag (quick phrases in the room's language, Pokemon by name, no pings), only verified members'
Discord messages come in as their trainer, bots / webhooks / unlinked members are skipped, the rate limit holds (🐢),
deletes go both ways, edits follow, the dev panel lists the two chat kinds and tests them."""
import asyncio
from types import SimpleNamespace as NS
from fakes import *  # noqa: F401,F403
import discord
from pokebot.database import db, init_db
init_db()
from pokebot import chat as C, chat_bridge as B, announce as AN, verify as V


class Hook:
    def __init__(self):
        self.name, self.token, self.user, self.sent, self.deleted = B.WEBHOOK_NAME, "tok", NS(id=99), [], []

    async def send(self, content, username=None, avatar_url=None, allowed_mentions=None, wait=False):
        self.sent.append((content, username, allowed_mentions))
        return NS(id=5000 + len(self.sent))

    async def delete_message(self, mid):
        self.deleted.append(mid)


class Chan:
    def __init__(self, cid, hooks=True):
        self.id, self.name, self.hooks, self.made, self.sent, self.deleted = cid, f"c{cid}", hooks, [], [], []
        self.guild = NS(me=object(), get_member=lambda i: NS(display_name="Brock") if i == 77 else None,
                        get_role=lambda i: None, get_channel=lambda i: None)

    def permissions_for(self, me):
        return NS(manage_webhooks=self.hooks)

    async def webhooks(self):
        return list(self.made)

    async def create_webhook(self, name=None, reason=None):
        h = Hook()
        self.made.append(h)
        return h

    async def send(self, content=None, **kw):
        self.sent.append(content)
        return NS(id=7000 + len(self.sent))

    def get_partial_message(self, mid):
        chan = self
        class P:
            async def delete(self):
                chan.deleted.append(mid)
        return P()


EN, ES = Chan(301), Chan(302, hooks=False)
from pokebot.bot import bot
bot.get_channel = lambda cid: {301: EN, 302: ES}.get(cid)
bot.get_user = lambda i: None
LOOP = asyncio.new_event_loop()


def run(coro):
    return LOOP.run_until_complete(coro)


async def settle():
    for _ in range(5):
        await asyncio.sleep(0)
    if B._TASKS:
        await asyncio.gather(*list(B._TASKS))


with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0), (2, 'Misty', 0)")
    V._tables(c)
    c.execute("INSERT INTO discord_links (discord_id, user_id, discord_name, at) VALUES (900, 2, 'misty#0', 0)")
    c.execute("INSERT OR REPLACE INTO user_settings (user_id, key, value) VALUES (1, 'chat_lang', 'en'), (2, 'chat_lang', 'en')")

# ---- nothing linked: nothing sent, the chat works as before
m = C.send(1, "Ash", "global", "hello")
assert m["text"] == "hello" and not B._TASKS

AN.set_routes({"chat_en": "301", "chat_es": "302"})
assert {"chat_en", "chat_es"} <= {k["key"] for k in AN.panel_json()["kinds"]}
assert B.lang_for(301) == "en" and B.lang_for(302) == "es" and B.lang_for(10) is None


# ---- game -> Discord
async def game_lines():
    C._RATE.clear()
    a = C.send(1, "Ash", "global", "look @everyone {m0}", mon=[{"name": "Pikachu", "shiny": True}])
    b = C.send(1, "Ash", "global", quick="gg")
    await settle()
    return a, b
a, b = run(game_lines())
hook = EN.made[0]
assert hook.sent[0][0] == "look @​everyone **Pikachu ★**", hook.sent[0]
assert hook.sent[0][1] == "Ash" and hook.sent[0][2].everyone is False
assert hook.sent[1][0] == "Good game!"
assert B._pair_of(msg_id=a["id"])["origin"] == "game"
assert B.webhook_name("Discord Clyde", "QTM") == "Disc0rd Clyd3 [QTM]"


# Spanish room without Manage Webhooks: the bot writes it
async def es_line():
    with db() as c:
        c.execute("UPDATE user_settings SET value = 'es' WHERE user_id = 1 AND key = 'chat_lang'")
    C._RATE.clear()
    C.send(1, "Ash", "global", quick="gg")
    await settle()
run(es_line())
assert ES.sent == ["**Ash**: ¡Buena partida!"], ES.sent


# ---- Discord -> game
def msg(mid, author, content, chan=EN, bot_=False, webhook=None, attachments=()):
    async def react(e):
        msg.reacted.append((mid, e))
    return NS(id=mid, channel=chan, guild=chan.guild, author=NS(id=author, bot=bot_), content=content, webhook_id=webhook,
              attachments=list(attachments), stickers=[], type=NS(name='default'), add_reaction=react)
msg.reacted = []

C._RATE.clear()
assert run(B.handle_message(msg(1, 900, "hi <@77> <:pika:123>"))) == "ok"
with db() as c:
    line = c.execute("SELECT * FROM chat_global ORDER BY id DESC LIMIT 1").fetchone()
assert line["sender"] == 2 and line["lang"] == "en" and line["text"] == "hi @Brock :pika:", dict(line)
with db() as c:
    c.execute("UPDATE user_settings SET value = 'en' WHERE user_id = 1 AND key = 'chat_lang'")
seen = C.fetch(1, "global")["messages"]
mine = next(x for x in seen if x["id"] == line["id"])
assert mine["discord"] and mine["name"] == "Misty" and mine["sid"] == C.sid(2)
assert not any(x.get("discord") for x in seen if x["id"] != line["id"])
assert run(B.handle_message(msg(2, 555, "who am i"))) == "unlinked"                 # not verified
assert run(B.handle_message(msg(3, 900, "echo", webhook=1))) is None                # our own webhook post
assert run(B.handle_message(msg(4, 900, "beep", bot_=True))) is None
assert run(B.handle_message(msg(5, 900, "", attachments=[1]))) == "ok"
assert run(B.handle_message(msg(6, 900, "x" * 400))) == "ok"
with db() as c:
    last = c.execute("SELECT text FROM chat_global ORDER BY id DESC LIMIT 2").fetchall()
assert last[1]["text"] == B.ATTACHMENT and len(last[0]["text"]) == C.MAX_LEN and last[0]["text"].endswith("…")
for i in range(10):
    run(B.handle_message(msg(100 + i, 900, f"spam {i}")))
assert msg.reacted and msg.reacted[0][1] == B.SLOW                                  # the game's rate limit


# ---- edits and deletes, both ways
assert run(B.handle_edit(1, "hi again"))
with db() as c:
    assert c.execute("SELECT text FROM chat_global WHERE id = ?", (line["id"],)).fetchone()["text"] == "hi again"
assert not run(B.handle_edit(5001, "not theirs"))                                    # a game line isn't edited from Discord
assert run(B.handle_delete([1])) == 1
with db() as c:
    assert not c.execute("SELECT 1 FROM chat_global WHERE id = ?", (line["id"],)).fetchone()
assert run(B.handle_delete([5001])) == 1                                             # a moderator deleted a game line's post
with db() as c:
    assert not c.execute("SELECT 1 FROM chat_global WHERE id = ?", (a["id"],)).fetchone()


async def dev_delete():
    import pokebot.config as cfg
    cfg.DEV_IDS.add(1) if isinstance(cfg.DEV_IDS, set) else None
    C._is_dev = lambda uid: uid == 1
    assert C.delete_global(1, b["id"])
    await settle()
run(dev_delete())
assert hook.deleted == [5002], hook.deleted


# ---- the panel's test
async def tests():
    return await AN.test_posts()
out = run(tests())
assert out == {"301": True, "302": True}, out
assert "English" in hook.sent[-1][0] and "español" in ES.sent[-1]

AN.set_routes({"chat_en": "", "chat_es": ""})
print("chat bridge ok")
