"""Chat (chat.py): friends' private chats, battle rooms (trainer and ranked battles, a ranked bot answering like a
person now and then, typed lines included) and raid rooms; unread counts, the rate limit and the API."""
import asyncio
import random
import time
from types import SimpleNamespace as NS
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import chat as C
from pokebot import friends as F
from pokebot.activity_play import SCREENS
from pokebot.activity_versus import LOBBY

with db() as c:
    for uid, name in ((701, "Red"), (702, "Leaf"), (703, "Gold")):
        c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 1)", (uid, name))
        c.execute("DELETE FROM friends WHERE user_id = ? OR friend_id = ?", (uid, uid))
    c.execute("DELETE FROM chat_messages")
    c.execute("DELETE FROM chat_reads")


def refused(fn):
    try:
        fn()
    except C.ChatError:
        return True
    raise AssertionError("should be refused")


def calm():
    C._RATE.clear()


# ---- friends only
assert refused(lambda: C.send(701, "Red", "f:702", "hi"))
assert refused(lambda: C.fetch(701, "f:702"))
F.request(701, 702); F.accept(702, 701)
m = C.send(701, "Red", "f:702", "  hola\n\x00 Leaf  ")
assert m["text"] == "hola Leaf" and m["me"] and m["sid"] == C.sid(701) and "701" not in str({k: v for k, v in m.items() if k != "at"})
assert C.send(701, "Red", "f:702", quick="gg")["quick"] == "gg"
assert refused(lambda: C.send(701, "Red", "f:702", quick="nope"))
assert refused(lambda: C.send(701, "Red", "f:702", "   "))
assert len(C.send(701, "Red", "f:702", "x" * 999)["text"]) == C.MAX_LEN
calm()
# unread for Leaf, none for Red (their own lines)
assert C.summary(702)["friends"] == {"701": 3} and C.summary(702)["unread"] == 3
assert C.summary(701)["friends"] == {}
got = C.fetch(702, "f:701")
assert [x["text"] for x in got["messages"]][:1] == ["hola Leaf"] and got["title"] == "Red" and not got["messages"][0]["me"]
assert C.summary(702)["unread"] == 0
last = got["messages"][-1]["id"]
C.send(702, "Leaf", "f:701", "hey")
assert [x["text"] for x in C.fetch(701, "f:702", after=last)["messages"]] == ["hey"]
# rate limit
calm()
for i in range(C.RATE_COUNT):
    C.send(701, "Red", "f:702", f"m{i}", now=1000 + i * 0.1)
assert refused(lambda: C.send(701, "Red", "f:702", "spam", now=1001))
C.send(701, "Red", "f:702", "later", now=1000 + C.RATE_WINDOW + 1)
calm()
# not friends anymore: the chat goes too
F.remove(701, 702)
assert refused(lambda: C.fetch(701, "f:702"))
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0] == 0

# ---- battle rooms
class PvPBattleView:
    def __init__(self, a, b):
        self.users = {"player": NS(id=a[0], display_name=a[1]), "opp": NS(id=b[0], display_name=b[1])}
        self.over = False


class RankedBattleView(PvPBattleView):
    pass


def show(uid, view):
    SCREENS[uid] = NS(main=NS(deleted=False, battle=view))


C.ROOMS.clear()
assert C.summary(701)["rooms"] == [] and C.fetch(701, "battle").get("gone")
assert refused(lambda: C.send(701, "Red", "battle", "hi"))
duel = PvPBattleView((701, "Red"), (702, "Leaf"))
show(701, duel); show(702, duel)
s = C.summary(701)["rooms"]
assert s == [{"room": "battle", "kind": "pvp", "title": "Leaf", "unread": 0}], s
C.send(701, "Red", "battle", "good luck!")
assert C.summary(702)["rooms"][0]["unread"] == 1 and C.summary(702)["rooms"][0]["title"] == "Red"
assert [x["text"] for x in C.fetch(702, "battle")["messages"]] == ["good luck!"]
# someone else's battle: not theirs to read
show(703, duel)
assert C.fetch(703, "battle").get("gone")
calm()
# ranked: free text and quick messages
ranked = RankedBattleView((701, "Red"), (703, "Gold"))
show(701, ranked); show(703, ranked)
C.send(701, "Red", "battle", "suerte!")
C.send(701, "Red", "battle", quick="gl")
r = C.fetch(703, "battle")
assert r["kind"] == "ranked" and [(m["text"], m["quick"]) for m in r["messages"]] == [("suerte!", None), (None, "gl")]
calm()

# ---- raid rooms: the group's members
from pokebot import raids
C.ROOMS.clear(); SCREENS.clear()
g = NS(id=77, members=[701, 703], state="floor")
raids.GROUPS[77] = g
raids.MEMBER_OF.update({701: 77, 703: 77})
C.send(703, "Gold", "raid", "focus the boss")
assert C.summary(701)["rooms"] == [{"room": "raid", "kind": "raid", "title": "", "unread": 1}]
g.members.remove(703); raids.MEMBER_OF.pop(703)
assert refused(lambda: C.send(703, "Gold", "raid", "still here?"))
raids.GROUPS.pop(77); raids.MEMBER_OF.clear()
# ---- raid bots take orders in the raid chat
import asyncio as _a
from pokebot.builder import build_pokemon
from pokebot.raid_combat import RaidCombat, Seat
_run = lambda c: _a.new_event_loop().run_until_complete(c)
raid = {"window": 0, "stars": 1, "floors": [{"level": 50, "tier": "common", "stars": 1}]}
g = R_ = raids.Group(701, "Red", raid)
g.members.append(703); g.names[703] = "Gold"; g.bots = 2
raids.GROUPS[g.id] = g; raids.MEMBER_OF.update({701: g.id, 703: g.id})
assert C.raid_order(g, 701, "Ace earthquake") == [("Bot Ace", "We're not fighting yet.")]
mons = [_run(build_pokemon(n, level=50)) for n in ("pikachu", "hariyama", "pikachu", "hariyama", "hariyama")]
boss = mons.pop()
g.pool = g.pool_max = boss["max_hp"] * 5
g.state = "floor"
seats = [Seat("a0", mons[0], "Red", 701), Seat("a1", mons[1], "Gold", 703), Seat("a2", mons[2], "Bot Ace"), Seat("a3", mons[3], "Bot Rex")]
g.combat = c = RaidCombat(g, boss, seats)
ace, rex = seats[2], seats[3]
ace_moves = [m["name"] for m in ace.mon["moves"]]
first = ace.mon["moves"][0]
# a move order, typo included; the bot answers in the chat (in the reader's language)
assert C.raid_order(g, 701, f"Ace {first['name'].lower()}") == [("Bot Ace", f"On it! I'll use {first['name']}.")]
assert g.orders["Bot Ace"]["move"] == first["slug"]
got = c.bot_order(ace)
assert got["move"]["slug"] == first["slug"] and c.bot_order(ace)["move"]["slug"] == first["slug"]   # it stands
assert c.bot_order(rex) is None and c.bot_order(seats[0]) is None
assert C.raid_order(g, 701, "Ace moves") == [("Bot Ace", "My moves: " + ", ".join(ace_moves))]
assert C.raid_order(g, 701, "Ace splash dance")[0][1].startswith("I don't know splash dance.")
assert C.raid_order(g, 701, "hello everyone") == []
# a cheer: once, then back to the standing move; bots have their own cheers
assert C.raid_order(g, 703, "bot rex cheer heal") == [("Bot Rex", "Next turn I'll cheer: Heal up!")]
assert c.bot_order(rex) == {"cheer": "heal"} and c.bot_order(rex) is None
C.raid_order(g, 701, "Ace cheer defensa")
assert c.bot_order(ace) == {"cheer": "defense"} and c.bot_order(ace)["move"]["slug"] == first["slug"]
# everyone at once, and back to deciding by themselves
replies = C.raid_order(g, 701, "bots libre")
assert sorted(replies) == [("Bot Ace", "Okay, I'll decide myself."), ("Bot Rex", "Okay, I'll decide myself.")]
assert not g.orders and c.bot_order(ace) is None
# a turn with an order plays it; the cheer uses the bot's own cheers
C.raid_order(g, 701, "Rex cheer attack")
c.choices = {"a0": c.auto_pick(seats[0]), "a1": c.auto_pick(seats[1])}
events = c.play_turn()
assert any("Bot Rex cheered" in l for e in events for l in e["lines"]), [l for e in events for l in e["lines"]]
assert g.cheers.get("a3") == raids.CHEERS - 1 and None not in g.cheers
# through the chat: the order and the bot's answer show up (Spanish for a Spanish reader)
C.ROOMS.clear(); calm()
C.send(701, "Red", "raid", f"Ace {first['name']}", now=9500, rng=random.Random(2))
lines = C.fetch(703, "raid", now=9505)["messages"]
assert [l["name"] for l in lines] == ["Red", "Bot Ace"] and lines[1]["text"] == f"¡Dale! Uso {first['name']}.", lines
# ---- with the assistant's model on, the bots read every typed line (a fake model here)
from pokebot import assistant as AS
ASKED = []


async def fake_json(system, prompt, schema, max_tokens=2000):
    ASKED.append((system, prompt))
    await _a.sleep(0.01)
    if system is C.RAID_SYSTEM:
        if "how's it going" in prompt.split("Newest message")[-1]:
            return {"orders": [], "replies": []}                               # small talk: the bots stay quiet
        return {"orders": [{"bot": "Bot Ace", "action": "move", "move": first["slug"], "cheer": "", "target": ""},
                           {"bot": "Bot Rex", "action": "cheer", "move": "", "cheer": "heal", "target": ""},
                           {"bot": "Bot Rex", "action": "move", "move": "not-a-move", "cheer": "", "target": ""},
                           {"bot": "Nobody", "action": "free", "move": "", "cheer": "", "target": ""}],
                "replies": [{"bot": "Bot Ace", "text": "dale, voy con todo"}, {"bot": "Ghost", "text": "boo"}]}
    return None

AS.complete_json, AS.llm_ready = fake_json, lambda: True
g.orders = {}
C.ROOMS.clear(); calm()


async def chat_then_wait(*args, **kw):
    C.send(*args, **kw)
    while C._TASKS:
        await _a.gather(*list(C._TASKS))

_run(chat_then_wait(701, "Red", "raid", "ace pegale fuerte al jefe y rex curanos"))
system, prompt = ASKED[-1]
assert "Newest message, from Red: ace pegale fuerte al jefe y rex curanos" in prompt
assert first["slug"] in prompt and "Bot Ace (bot)" in prompt and "Gold (player)" in prompt and "% HP" in prompt
assert g.orders["Bot Ace"]["move"] == first["slug"] and g.orders["Bot Rex"]["cheer"] == "heal"   # the bad one is ignored
room = C.ROOMS[f"raid:{g.id}"]
assert [(p[3], p[4], p[6]) for p in room.pending] == [("Bot Ace", "dale, voy con todo", False)]
got = [m for m in C.fetch(703, "raid", now=time.time() + 20)["messages"] if m["name"] == "Bot Ace"]
assert got and got[0]["text"] == "dale, voy con todo"                     # as written, not translated
# no plain-keyword handling on top of the model
assert not [m for m in C.fetch(703, "raid", now=time.time() + 20)["messages"] if (m["text"] or "").startswith("¡Dale!")]
n = len(ASKED)
_run(chat_then_wait(703, "Gold", "raid", "how's it going everyone"))
assert len(ASKED) == n + 1 and not room.pending
# lines that arrive while the model is reading are read right after (one call at a time per room)
calm(); n = len(ASKED)


async def two_quick():
    C.send(701, "Red", "raid", "ace protect")
    C.send(703, "Gold", "raid", "rex cheer attack")
    assert room.thinking and room.again == (703, "Gold")
    while C._TASKS:
        await _a.gather(*list(C._TASKS))

_run(two_quick())
assert len(ASKED) == n + 2 and "from Gold: rex cheer attack" in ASKED[-1][1] and not room.thinking
# apply_raid_order checks what the model says
assert not C.apply_raid_order(g, c, {"bot": "Bot Ace", "action": "move", "move": "fly-to-the-moon"}, 701)
assert C.apply_raid_order(g, c, {"bot": "bot ace", "action": "free"}, 701) and "Bot Ace" not in g.orders
raids.GROUPS.pop(g.id); raids.MEMBER_OF.clear()
calm()

# the local model (Ollama) doesn't chat in battles: the raid bots take keyword orders, the assistant gives no advice
AS.PROVIDER = "ollama"
assert not AS.chat_model_on() and "Never suggest" in AS.rules("en")
AS.PROVIDER = "anthropic"
assert AS.chat_model_on() and "Never suggest" not in AS.rules("en") and "{advice}" not in AS.rules("en")
AS.PROVIDER = ""
AS.llm_ready = lambda: False
SCREENS.clear()
calm()

# old rooms are forgotten (once their bots' lines are out)
for _room in C.ROOMS.values(): _room.pending = []
C.cleanup(now=time.time() + C.ROOM_TTL + 5)
assert not C.ROOMS
calm()

# ---- the API
from pokebot import activity_api as A
F.request(701, 703); F.accept(703, 701)
tok = A.new_session(701, "Red")


class Req:
    def __init__(self, body=None, query=None):
        self.headers = {"Authorization": f"Bearer {tok}"}
        self.query = query or {}
        self._body = body or {}
        self.match_info = {}

    async def json(self):
        return self._body


import json
run = asyncio.get_event_loop().run_until_complete
res = run(A.chat_send(Req({"room": "f:703", "text": "hi Gold"})))
assert res.status == 200 and json.loads(res.text)["message"]["text"] == "hi Gold"
res = run(A.chat_send(Req({"room": "f:702", "text": "hi"})))
assert res.status == 400
res = run(A.chat_view(Req(query={"room": "f:703", "after": "0"})))
assert [m["text"] for m in json.loads(res.text)["messages"]] == ["hi Gold"]
LOBBY.clear()
res = run(A.lobby(Req({"instance": "x"})))
assert json.loads(res.text)["chat"]["unread"] == 0

# ---- the global chat: everyone registered, a Pokemon shown in it, its own unread count, developers remove lines ----
from pokebot.builder import build_pokemon
from pokebot.ownership import add_pokemon
with db() as c:
    c.execute("DELETE FROM chat_global")
    pid, _, _ = add_pokemon(c, 701, run(build_pokemon("pikachu", level=12)))
res = run(A.chat_send(Req({"room": "global", "mon": pid, "text": "look"})))
line = json.loads(res.text)["message"]
assert res.status == 200 and line["text"] == "look" and line["mon"]["level"] == 12 and line["mon"]["ot"] == "Red", line
assert "id" not in line["mon"] and line["mon"]["moves"]
res = run(A.chat_send(Req({"room": "global", "mon": 9999})))
assert res.status == 400                                          # not theirs
res = run(A.chat_send(Req({"room": "f:703", "mon": pid})))        # to a friend too
assert res.status == 200 and json.loads(res.text)["message"]["mon"]["name"]
refused(lambda: C.send(701, "Red", "raid", mon={"name": "x"}))    # not in battle / raid rooms
C.send(702, "Leaf", "global", text="hello all")
refused(lambda: C.send(99999, "Nobody", "global", text="hi"))     # registered trainers only
assert C.summary(703)["global"] == 2 and C.summary(701)["global"] == 1
got = C.fetch(703, "global")
assert [m["text"] for m in got["messages"]] == ["look", "hello all"] and got["messages"][0]["mon"]["level"] == 12
assert C.summary(703)["global"] == 0 and not got["dev"]
refused(lambda: C.delete_global(703, got["messages"][1]["id"]))
from pokebot.config import DEV_IDS
dev = next(iter(DEV_IDS))
assert C.delete_global(dev, got["messages"][1]["id"]) and [m["text"] for m in C.fetch(703, "global")["messages"]] == ["look"]
# several Pokemon in one line, placed in the text ({m0}, {m1}); at most MAX_MONS; an old one-Pokemon line reads as a list
with db() as c:
    pid2, _, _ = add_pokemon(c, 701, run(build_pokemon("pikachu", level=30)))
res = run(A.chat_send(Req({"room": "global", "mons": [pid, pid2], "text": "my {m0} beat your {m1}"})))
line = json.loads(res.text)["message"]
assert res.status == 200 and line["text"] == "my {m0} beat your {m1}" and [m["level"] for m in line["mons"]] == [12, 30], line
assert line["mon"]["level"] == 12                                 # (the first one, for older screens)
res = run(A.chat_send(Req({"room": "global", "mons": [pid, pid2, pid, pid2], "text": "x"})))
assert len(json.loads(res.text)["message"]["mons"]) == C.MAX_MONS
assert run(A.chat_send(Req({"room": "global", "mons": [pid, "nope"]}))).status == 400
old = C._msg(1, 701, "Red", 0, "hi", None, mon=json.dumps({"name": "Pikachu"}))
assert old["mons"] == [{"name": "Pikachu"}] and old["mon"]["name"] == "Pikachu"
# ---- the global chat's two language rooms (English / Spanish): each player reads and writes only in theirs ----
from pokebot import i18n as _i18n
with db() as c:
    c.execute("DELETE FROM chat_global")
    c.execute("DELETE FROM user_settings WHERE key = 'chat_lang'")
for uid, lg in ((701, "es"), (702, "en"), (703, "es")):
    _i18n.set_pref(uid, lg, True); _i18n._prefs.pop(uid, None)
assert C.chat_lang(702) == "en" and C.chat_lang(703) == "es"        # by default the game language
C.send(702, "Leaf", "global", text="hello")
C.send(703, "Blue", "global", text="hola")
got = C.fetch(702, "global")
assert [m["text"] for m in got["messages"]] == ["hello"] and got["lang"] == "en"
assert [m["text"] for m in C.fetch(703, "global")["messages"]] == ["hola"]
C.send(702, "Leaf", "global", text="hi again")
assert C.summary(703)["global"] == 0                                # the other room's lines aren't counted
res = run(A.chat_send(Req({"room": "global", "lang": "en"})))       # 701 flips the switch
assert res.status == 200 and json.loads(res.text)["lang"] == "en" and C.summary(701)["global"] == 2
assert [m["text"] for m in json.loads(run(A.chat_view(Req(query={"room": "global"}))).text)["messages"]] == ["hello", "hi again"]
C._RATE.clear()
res = run(A.chat_send(Req({"room": "global", "text": "now in English"})))
assert res.status == 200, res.text
with db() as c:
    assert [r[0] for r in c.execute("SELECT lang FROM chat_global ORDER BY id")] == ["en", "es", "en", "en"]
assert run(A.chat_send(Req({"room": "global", "lang": "fr"}))).status == 400
print("global chat ok")
print("ok")

# ---- a name tapped in the chat (chat.who): the trainer behind the sender key, friendship as the viewer sees it
with db() as c:
    for uid, name in ((704, "Ethan"), (705, "Lyra"), (706, "Kris")):
        c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 1)", (uid, name))
        c.execute("DELETE FROM friends WHERE user_id = ? OR friend_id = ?", (uid, uid))
w = C.who(706, C.sid(704))
assert w["trainer"] and w["id"] == "704" and w["name"] == "Ethan" and w["friend"] is None and not w["me"], w
F.request(704, 705)
assert C.who(705, C.sid(704))["friend"] == "received" and C.who(704, C.sid(705))["friend"] == "sent"
F.accept(705, 704)
assert C.who(704, C.sid(705))["friend"] == "friends"
assert C.who(704, C.sid(704))["me"] and C.who(704, C.sid(704))["friend"] is None
assert C.who(704, "nobody") == {"trainer": False} and C.who(704, C.sid(-5)) == {"trainer": False}
calm()
C.send(704, "Ethan", "f:705", "hey")
got = C.fetch(705, "f:704")
assert "av" in got["messages"][-1] and got["peer"] == C.sid(704) and "704" not in str(got["messages"])
print("chat who ok")
