"""Raid invitations in the chat (chat.py post_invite / drop_invites / sweep_invites): a friend gets a private line from
the leader with a Join button (fetch "invite"), a guild boss invitation is a line in the guild's chat (and its Discord
channel); the line goes when the invitation is accepted, the group starts or closes, or after INVITE_TTL; an open chat
learns which lines went ("drop"), and the guild line's Discord message is deleted too (also one still being posted)."""
import asyncio
import json
import time
from types import SimpleNamespace as NS

from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import chat as C, chat_bridge as B, raids as R, friends as F, guilds as G, guild_weekly as W


def run(co): return asyncio.new_event_loop().run_until_complete(co)


RAID = {"window": R.raid_window(), "stars": 4, "floors": [{"dex": 25, "tier": "common", "level": 75, "tera": "Electric", "stars": 4}]}
async def fixed(now=None): return dict(RAID)
R.current_raid = fixed
R.RAID_OPEN, R.CLOSE_BEFORE = R.RAID_INTERVAL, 0
G.WEEKLY_START = int(time.time()) - 3600
with db() as c:
    for uid, name in ((1, "Ash"), (2, "Misty"), (3, "Brock"), (4, "Gary")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 100000, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 297, 'hariyama', 100, 1, ?, '{}', '[\"tackle\"]')", (uid, json.dumps({k: 31 for k in R.STAT_KEYS})))
F.request(1, 2); F.accept(2, 1)


def dm_lines(a, b):
    return C.fetch(a, f"f:{b}")["messages"]


# ---- a friend: a private line with Join; accepting deletes it ---------------------------------------------------------
g = run(R.create(1, "Ash"))
R.invite(1, 2)
R.invite(1, 3)                                                   # not a friend: the raid screen only, no private line
assert C.summary(2)["friends"] == {"1": 1}                       # an unread line for Misty
seen = dm_lines(2, 1)
assert len(seen) == 1 and seen[0]["quick"] == "raid_invite" and seen[0]["invite"] == g.id and not seen[0]["me"]
assert "invite" not in dm_lines(1, 2)[0]                         # the leader sees the line, without a Join button
R.invite(1, 2)                                                   # invited again: still one line, the newest
again = dm_lines(2, 1)
assert len(again) == 1 and again[0]["id"] != seen[0]["id"]
R.join(2, "Misty", g.id)
assert dm_lines(2, 1) == [] and dm_lines(1, 2) == []
drop = C.fetch(2, "f:1")["drop"]
assert seen[0]["id"] in drop and again[0]["id"] in drop
print("dm join ok")

# ---- ignored: gone after INVITE_TTL; a disbanded group / a started one takes them too ---------------------------------
R.leave(2)
R.invite(1, 2)
assert len(dm_lines(2, 1)) == 1
C.sweep_invites(time.time() + C.INVITE_TTL - 5)
assert len(dm_lines(2, 1)) == 1
C.summary(2, now=time.time() + C.INVITE_TTL + 1)                # (the lobby ping's summary sweeps them)
assert dm_lines(2, 1) == []
R.invite(1, 2)
assert len(dm_lines(2, 1)) == 1
R.leave(1)                                                       # the leader leaves the lobby: the group closes
assert dm_lines(2, 1) == []
g = run(R.create(1, "Ash"))
R.invite(1, 2)
R.pick(1, 1)
R.start(1)
assert dm_lines(2, 1) == []
R.disband(g); R.MEMBER_OF.clear()
R.GROUPS.clear()
with db() as c:
    c.execute("DELETE FROM raid_runs")
g = run(R.create(1, "Ash"))
R.invite(1, 2)
R.GROUPS.pop(g.id)                                               # a group that's gone some other way: the sweep notices
assert dm_lines(2, 1) == []
R.MEMBER_OF.clear()
print("dm expiry ok")

# ---- the guild boss: a line in the guild's chat, and in its Discord channel -------------------------------------------
gid = G.found(1, "Quintet", "QTM", "🔥", now=G.WEEKLY_START - 30 * 86400)
G.settings(1, open_=True)
G.request(2, gid, now=G.WEEKLY_START - 30 * 86400)
G.request(4, gid, now=G.WEEKLY_START - 30 * 86400)
W.boss_dex = lambda week: 25


class Hook:
    def __init__(self):
        self.name, self.token, self.user, self.sent, self.deleted = B.WEBHOOK_NAME, "tok", NS(id=99), [], []

    async def send(self, content, username=None, avatar_url=None, allowed_mentions=None, wait=False):
        self.sent.append(content)
        return NS(id=5000 + len(self.sent))

    async def delete_message(self, mid):
        self.deleted.append(mid)


HOOK = Hook()


class Chan:
    id, name = 401, "quintet"
    guild = NS(me=object())

    def permissions_for(self, me): return NS(manage_webhooks=True)
    async def webhooks(self): return [HOOK]


from pokebot.bot import bot
from pokebot import guild_channels as GC
bot.get_channel = lambda cid: Chan() if cid == 401 else None
bot.get_user = lambda i: None
GC.channel_of = lambda g_: 401 if g_ == gid else None
GC.guild_lang = lambda cid: "es"


async def scenario():
    grp = await R.create_guild_boss(1, "Ash")
    R.invite(1, 2)
    await asyncio.sleep(0.05)
    lines = [m for m in C.fetch(2, "guild")["messages"] if m["quick"] == "guild_invite"]
    assert len(lines) == 1 and lines[0]["text"] == "Misty" and lines[0]["invite"] == grp.id
    assert "invite" not in C.fetch(4, "guild")["messages"][-1]   # only Misty gets the Join button
    assert HOOK.sent and "Misty" in HOOK.sent[-1] and "jefe de la guild" in HOOK.sent[-1]
    R.join(2, "Misty", grp.id)
    await asyncio.sleep(0.05)
    assert not [m for m in C.fetch(4, "guild")["messages"] if m["quick"] == "guild_invite"]
    assert HOOK.deleted == [5000 + len(HOOK.sent)]
    assert lines[0]["id"] in C.fetch(4, "guild")["drop"]
    # accepted while its Discord message is still being posted: deleted as soon as it's out
    R.invite(1, 4)
    R.join(4, "Gary", grp.id)
    await asyncio.sleep(0.05)
    assert len(HOOK.deleted) == 2 and HOOK.deleted[-1] == 5000 + len(HOOK.sent)
    with db() as c:
        assert not c.execute("SELECT COUNT(*) FROM chat_bridge_guild").fetchone()[0]
        assert not c.execute("SELECT COUNT(*) FROM chat_invites").fetchone()[0]
asyncio.new_event_loop().run_until_complete(scenario())
assert B.discord_text("Mi*sty @everyone", "guild_invite", None, "en").startswith("📨 Invited **Mi\\*sty @\u200beveryone**")
print("guild ok")
print("ALL OK")
