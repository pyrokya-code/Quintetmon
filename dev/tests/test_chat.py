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
        self.owner, self.bot, self.over, self.won = NS(id=owner), 0, False, False
        self.boss = {"name": "xXmiloXx"}
        self.party = [{"label": "Gengar", "current_hp": 100}, {"label": "Snorlax", "current_hp": 100}]
        self.team = [{"label": "Gengar (rival)", "current_hp": 100}, {"label": "Mew", "current_hp": 100}]
        self.log = []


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
room.pending = []; room.later(7005, room.bot["id"], "xXmiloXx", quick="hi")
C.send(701, "Red", "battle", quick="hi", now=7001, rng=random.Random(1))
seen = C.fetch(701, "battle", now=7002)["messages"][-1]["id"]
assert [m["quick"] for m in C.fetch(701, "battle", after=seen, now=7006)["messages"]] == ["hi"]
calm()

# ---- a ranked bot talks about the battle: KOs, crits, its last Pokemon, the end (in the reader's language)
ev = C.battle_events(["Gengar used Shadow Ball for 80 DMG! A critical hit!", "Gengar (rival) fainted!",
                      "Gengar (rival) used Hex for 50 DMG! A critical hit! It's super effective!", "Snorlax fainted!",
                      "The sun is shining."], ["Gengar (rival)", "Mew"], ["Gengar", "Snorlax"])
assert ev == ["crit_me", "ko_me", "crit_them", "ko_them"], ev
C.ROOMS.clear(); calm()
view = RankedBotBattleView(701); show(701, view)
rng = random.Random(3)
room = C.battle_room(701, now=9000)
room.pending, room.bot["chatty"], room.bot["last"] = [], 1.0, 0
view.team[0]["current_hp"] = 0
view.log = ["Gengar used Shadow Ball for 80 DMG!", "Gengar (rival) fainted!"]
C._bot_watch(room, view, 9001, rng)
said = [m for m in C.fetch(701, "battle", now=9001 + C.BOT_DELAY[1] + 0.1)["messages"] if not m["me"]]
es_lines = {"¡Siguiente!", "Auch.", "Bueno, esa dolió", "Qué suerte...", "No lo vi venir", "Tranqui, tengo más",
            "Último, a ver", "Me queda uno solo...", "Todavía no terminó"}
assert len(said) == 1 and said[0]["text"] in es_lines and said[0]["name"] == "xXmiloXx", said
C._bot_watch(room, view, 9100, rng)                    # the same log again: nothing new to say
assert not room.pending
view.over = True                                       # it won (view.won False): a gg of some kind
room.bot["chatty"] = 1.0
C._bot_watch(room, view, 9200, rng)
end = [m for m in C.fetch(701, "battle", now=9220)["messages"] if not m["me"]][-1]
assert end["quick"] in ("gg", "wp") or end["text"] in ("gg, estuvo parejo", "gg wp", "gg! buena batalla"), end
assert 0.15 <= C.chattiness(3) <= 0.7 and C.chattiness(3) == C.chattiness(3)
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
    return {"reply": "jaja no, soy de carne y hueso"}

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

# a ranked bot answers what its opponent types, in character
C.ROOMS.clear()
view = RankedBotBattleView(701); show(701, view)
room = C.battle_room(701, now=time.time())
room.pending = []
_run(chat_then_wait(701, "Red", "battle", "sos un bot?"))
system, prompt = ASKED[-1]
assert system is C.RANKED_SYSTEM and "You are xXmiloXx" in prompt and "Their newest message: sos un bot?" in prompt
assert "Your Pokemon left: 2/2" in prompt
assert [(p[4], p[6]) for p in room.pending] == [("jaja no, soy de carne y hueso", False)]
# quick messages still get the quick answers, without the model
n = len(ASKED); room.pending = []
C.send(701, "Red", "battle", quick="gg", rng=random.Random(1))
assert len(ASKED) == n
assert C.persona(3) in C.PERSONAS and C.persona(3) == C.persona(3)
AS.llm_ready = lambda: False
SCREENS.clear()
calm()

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
