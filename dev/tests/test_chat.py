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
assert m["text"] == "hola Leaf" and m["me"] and m["sid"] == C.sid(701) and "701" not in str(m)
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


class RankedBotBattleView:
    def __init__(self, owner):
        self.owner, self.bot, self.over = NS(id=owner), 0, False
        self.boss = {"name": "xXmiloXx"}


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

# ---- a ranked bot: answers with quick phrases, after a human-like pause, never right away
for seed in range(40):
    C.ROOMS.clear()
    view = RankedBotBattleView(701)
    show(701, view)
    rng = random.Random(seed)
    room = C.battle_room(701, now=5000)
    room.pending, room.bot["last"] = [], 0                  # (whatever greeting it chose)
    C.send(701, "Red", "battle", quick="gg", now=5000, rng=rng)
    assert not [m for m in C.fetch(701, "battle", now=5000.5)["messages"] if not m["me"]]
    later_ = C.fetch(701, "battle", now=5000 + C.BOT_DELAY[1] + 0.1)["messages"]
    bot_lines = [m for m in later_ if not m["me"]]
    assert all(m["quick"] in ("gg", "wp") and m["name"] == "xXmiloXx" for m in bot_lines)
    if bot_lines:
        break
    calm()
else:
    raise AssertionError("the bot never answered")
calm()
# typed lines: the bot hears the ones that mean a quick phrase, and answers only with quick phrases
assert C.heard("GG!") == "gg" and C.heard("ggs bro") is None and C.heard("bien jugado") == "wp"
assert C.heard("hola, suerte") == "gl" and C.heard("Buenas!") == "hi" and C.heard("jajaja") == "oops"
assert C.heard("are you a bot?") is None and C.heard("what is this") is None
answered = set()
for seed in range(60):
    C.ROOMS.clear(); calm()
    view = RankedBotBattleView(701); show(701, view)
    room = C.battle_room(701, now=8000)
    room.pending, room.bot["last"] = [], 0
    for line in ("are you a bot?", "hola"):
        C.ROOMS[room.key].bot["last"] = 0
        C.send(701, "Red", "battle", line, now=8000, rng=random.Random(seed))
        got = [m for m in C.fetch(701, "battle", now=8000 + C.BOT_DELAY[1] + 0.1)["messages"] if not m["me"]]
        assert all(m["text"] is None and m["quick"] in C.QUICK for m in got)
        if got:
            answered.add(line)
        room.pending = []
        C.ROOMS[room.key].msgs = [m for m in C.ROOMS[room.key].msgs if m[1] == 701]
assert answered == {"hola"}, answered
# the end of the battle: maybe a gg, decided once
view.over = True
C.battle_room(701, now=6000)
C.battle_room(701, now=6001)
assert len(C.ROOMS[room.key].pending) <= 1
# a bot line due later keeps a higher id than everything already read
C.ROOMS.clear()
view = RankedBotBattleView(701); show(701, view)
room = C.battle_room(701, now=7000)
room.pending = [(7005, "xXmiloXx", "hi")]
C.send(701, "Red", "battle", quick="hi", now=7001, rng=random.Random(1))
seen = C.fetch(701, "battle", now=7002)["messages"][-1]["id"]
assert [m["quick"] for m in C.fetch(701, "battle", after=seen, now=7006)["messages"]] == ["hi"]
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
# old rooms are forgotten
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
print("ok")
