"""Verification in the official Discord (verify.py): the server setup (role, channel, permissions), one-time codes,
a code typed in the channel (role, nickname, deleted message, link), wrong codes and their limit, a newer link
replacing an older one, staff talk, unlinking, the app's /api/verify and the nickname following a rename."""
import asyncio
from fakes import *  # noqa: F401,F403
import discord
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import verify as V, activity_actions as AA


class Role:
    def __init__(self, rid, name, perms=None, managed=False):
        self.id, self.name, self.managed = rid, name, managed
        self._perms = perms or discord.Permissions()

    @property
    def permissions(self):
        return discord.Permissions(**{k: v for k, v in self._perms.__dict__.items()})

    async def edit(self, permissions=None, reason=None):
        self._perms = permissions


class Chan:
    def __init__(self, cid, name, overwrites=None):
        self.id, self.name, self.ow, self.sent, self.deleted = cid, name, dict(overwrites or {}), [], []
        self.category, self.position = None, cid

    def permissions_for(self, me):
        return discord.Permissions(send_messages=True, embed_links=True)

    def overwrites_for(self, target):
        return discord.PermissionOverwrite(**dict(self.ow.get(target.id, {})))

    async def set_permissions(self, target, overwrite=None, reason=None):
        if overwrite is None:
            self.ow.pop(target.id, None)
        else:
            self.ow[target.id] = {k: v for k, v in overwrite.__dict__.items() if v is not None}

    async def send(self, content=None, embed=None, **kw):
        self.sent.append((content, embed, kw))
        return type("M", (), {"id": 9000 + len(self.sent)})()

    def get_partial_message(self, mid):
        chan = self
        class P:
            async def edit(self, embed=None):
                chan.sent.append(("edit", embed, {}))
                return type("M", (), {"id": mid})()
        return P()


class Member(discord.Member):
    def __init__(self, mid, name, perms=None, roles=()):
        self.id, self.name, self.nick, self.roles_ = mid, name, None, list(roles)
        self.guild_permissions = perms or discord.Permissions()
        self.mention = f"<@{mid}>"
        self.fail_nick = False
        self.dms, self.dm_closed = [], False

    async def send(self, content=None, **kw):
        if self.dm_closed:
            raise discord.Forbidden("DMs closed")
        self.dms.append(content)

    @property
    def roles(self):
        return self.roles_

    def __str__(self):
        return self.name

    async def add_roles(self, role, reason=None):
        self.roles_.append(role)

    async def remove_roles(self, role, reason=None):
        self.roles_ = [r for r in self.roles_ if r is not role]

    async def edit(self, nick=None, reason=None):
        if self.fail_nick:
            raise discord.Forbidden("above the bot")
        self.nick = nick


class Guild:
    def __init__(self):
        self.id, self.name, self.preferred_locale = 4242, "Quintetmon Reload", "es-ES"
        self.default_role = Role(4242, "@everyone", discord.Permissions(view_channel=True, send_messages=True))
        bot_role = Role(1, "Quintetmon", discord.Permissions(view_channel=True), managed=True)
        self.roles = [self.default_role, bot_role]
        self.me = Member(99, "bot", discord.Permissions(**{p: True for p in V.NEEDED}), [self.default_role, bot_role])
        self.members = {}
        self.text_channels = [Chan(10, "general"), Chan(11, "reglas", {4242: {"view_channel": True, "send_messages": False}}),
                              Chan(12, "staff", {4242: {"view_channel": False}}),
                              Chan(600, "✅・verification")]

    @property
    def channels(self):
        return self.text_channels

    def get_role(self, rid):
        return next((r for r in self.roles if r.id == rid), None)

    def get_channel(self, cid):
        return next((c for c in self.text_channels if c.id == cid), None)

    def get_member(self, mid):
        return self.members.get(mid)

    async def fetch_member(self, mid):
        raise discord.NotFound("gone")

    async def create_role(self, name=None, permissions=None, reason=None):
        role = Role(500, name, permissions)
        self.roles.append(role)
        return role

    async def create_text_channel(self, name, position=None, reason=None, overwrites=None):
        chan = Chan(600, name, {t.id: {k: v for k, v in o.__dict__.items() if v is not None} for t, o in overwrites.items()})
        self.text_channels.insert(0, chan)
        return chan


G = Guild()
from pokebot.bot import bot
bot.get_guild = lambda gid: G if gid == G.id else None
bot.guilds = [G]


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 100), (2, 'Misty', 100)")

# ---- nothing before the setup
assert V.settings() is None and V.status_json(1) is None
assert not run(V.handle_message(type("Msg", (), {"channel": G.text_channels[0], "author": Member(5, "x")})()))

# ---- missing permissions: nothing changes
G.me.guild_permissions = discord.Permissions(view_channel=True, send_messages=True)
r = run(V.setup_server(G.id))
assert not r["ok"] and r["error"] == "perms" and "Manage Roles" in r["missing"], r
assert V.settings() is None and len(G.roles) == 2
G.me.guild_permissions = discord.Permissions(**{p: True for p in V.NEEDED})

# ---- the setup: role (Spanish server), channel, permissions
r = run(V.setup_server(G.id))
assert r["ok"], r
assert r["role"] == "Verificado" and r["channel"] == "✅・verification", r   # the server's own channel, found by name
assert len(G.text_channels) == 4                                      # none created
role = G.get_role(500)
assert role.permissions.view_channel
assert not G.default_role.permissions.view_channel and G.default_role.permissions.send_messages
chan = G.get_channel(600)
assert chan.ow[4242]["view_channel"] and chan.ow[4242]["send_messages"] and chan.ow[500] == {"view_channel": False}
assert chan.ow[99]["manage_messages"]
# every other channel: @everyone denied by its own overwrite, the role allowed; a private one left alone
assert r["hidden"] == ["general", "reglas"] and r["private"] == ["staff"] and not r["failed"], r
assert G.get_channel(10).ow == {4242: {"view_channel": False}, 500: {"view_channel": True}}
assert G.get_channel(11).ow == {4242: {"view_channel": False, "send_messages": False}, 500: {"view_channel": True}}
assert G.get_channel(12).ow == {4242: {"view_channel": False}}
assert chan.sent and chan.sent[0][1].title.startswith("✅")
cfg = V.settings()
assert cfg == {"guild": G.id, "role": 500, "channel": 600, "message": 9001}, cfg
# again: reuses everything, edits the guide
r = run(V.setup_server(G.id, "600"))
assert r["hidden"] == ["general", "reglas"] and r["private"] == ["staff"], r    # the same on a rerun
assert r["ok"] and len([x for x in G.roles if x.name == "Verificado"]) == 1 and chan.sent[-1][0] == "edit"
assert V.settings()["channel"] == 600

# ---- codes: made on the spot, CODE_TTL seconds, a new one replaces the last
import time as _time
c1 = V.code_for(1)
assert len(c1) == 8 and c1.isdigit()
c1b = V.code_for(1)
assert c1b != c1
c2 = V.code_for(2)
assert c2 != c1b
assert V.use_code(c1, 50, "x") == (None, "wrong")                    # replaced by c1b
old = V.code_for(2, now=_time.time() - V.CODE_TTL - 1)
assert V.use_code(old, 50, "x") == (None, "wrong")                   # expired
c2 = V.code_for(2)
V.FAILS.clear()


class Msg:
    def __init__(self, author, content, channel=None):
        self.author, self.content, self.channel, self.guild = author, content, channel or chan, G
        self.deleted = False

    async def delete(self):
        self.deleted = True


# a wrong code: deleted, answered, nothing given
m5 = Member(5, "ash#1")
G.members[5] = m5
msg = Msg(m5, "12345678")
sent_before = len(chan.sent)
assert run(V.handle_message(msg)) == "wrong" and msg.deleted and role not in m5.roles
assert len(chan.sent) == sent_before and m5.dms[-1].startswith("❌ Wrong")     # by DM, no mention, nothing in the channel
m5.dm_closed = True                                                  # DMs closed: in the channel for a while
assert run(V.handle_message(Msg(m5, "12345679"))) == "wrong"
assert chan.sent[-1][2]["delete_after"] == V.REPLY_SECONDS and "<@5>" in chan.sent[-1][0]
m5.dm_closed = False
# the right one, with spaces: role, nickname, link, code used up
msg = Msg(m5, f"{c1b[:4]} {c1b[4:]}")
assert run(V.handle_message(msg)) == "ok" and msg.deleted
assert role in m5.roles and m5.nick == "Ash"
assert "Ash" in m5.dms[-1] and "verificado" in m5.dms[-1] and "<@5>" not in m5.dms[-1]
assert V.trainer_of(5) == 1 and V.link_of(1)["discord_id"] == "5"
msg = Msg(Member(6, "other"), c1b)
assert run(V.handle_message(msg)) == "wrong"                         # used up

# the same account from another Discord member: the link moves, the old member loses the role
m7 = Member(7, "ash-alt")
G.members[7] = m7
assert run(V.handle_message(Msg(m7, V.code_for(1)))) == "ok"
assert V.trainer_of(7) == 1 and V.trainer_of(5) is None and role not in m5.roles and role in m7.roles

# a nickname Discord refuses (the server owner): still verified
m8 = Member(8, "owner")
m8.fail_nick = True
G.members[8] = m8
assert run(V.handle_message(Msg(m8, c2))) == "ok" and role in m8.roles and V.trainer_of(8) == 2

# too many wrong codes: waits, even with a right one
m9 = Member(9, "guesser")
for i in range(V.MAX_FAILS):
    assert run(V.handle_message(Msg(m9, f"1000000{i}"))) == "wrong"
assert run(V.handle_message(Msg(m9, V.code_for(2)))) == "slow"
V.FAILS.clear()

# everything typed there is deleted: staff's lines with no answer, a player's chat line answered
staff = Member(10, "mod", discord.Permissions(manage_messages=True))
msg = Msg(staff, "Hola, escriban su código acá")
assert run(V.handle_message(msg)) is None and msg.deleted            # gone too, with no answer
msg = Msg(Member(11, "chatty"), "hola!!")
assert run(V.handle_message(msg)) == "wrong" and msg.deleted
V.FAILS.clear()
# other channels and bots are left alone
assert run(V.handle_message(Msg(m5, "12345678", G.get_channel(10)))) is None
botmsg = Msg(Member(12, "b"), "x")
botmsg.author.bot = True
assert run(V.handle_message(botmsg)) is None

# ---- a rename in the game moves the nickname
async def rename():
    code, _ = AA.rename(1, "Ash Ketchum", "en")
    assert code == 200
    pending = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    await asyncio.gather(*pending)
run(rename())
assert m7.nick == "Ash Ketchum", m7.nick

# ---- staff unlink
assert any(l["discord_id"] == "7" and l["trainer"] == "Ash Ketchum" for l in V.links())
assert run(V.unverify(7)) and V.trainer_of(7) is None and role not in m7.roles

# ---- links follow Discord: role removed by hand, member gone
async def fetch_member(mid):
    if mid in G.members:
        return G.members[mid]
    raise discord.NotFound("gone")
G.fetch_member = fetch_member
G.get_member = lambda mid: None                                     # no member cache (no members intent)
m20, m21, m22 = Member(20, "keep", roles=[role]), Member(21, "lost-role"), Member(22, "left")
G.members.update({20: m20, 21: m21})
for did, uid in ((20, 1), (21, 2), (22, 777)):
    V.use_code(V.code_for(uid), did, "x")
V._cursor[0] = 0
gone = run(V.sync_links())
assert sorted(gone) == [21, 22] and V.trainer_of(20) == 1 and V.trainer_of(21) is None and V.trainer_of(22) is None, gone
assert run(V.sync_links()) == []
V.unlink(20)
G.get_member = lambda mid: G.members.get(mid)
async def gone_member(mid):
    raise discord.NotFound("gone")
G.fetch_member = gone_member
m8.roles_.append(role)
V.use_code(V.code_for(2), 8, "owner")                                # back as before for the checks below

import pokebot.activity_api as A
st = V.status_json(1)
assert st["linked"] is None and st["url"].endswith("/4242/600")
assert V.panel_json()["set"] == {"guild": "4242", "role": "Verificado", "channel": "✅・verification", "channel_id": "600"}
assert V.panel_json()["found"] == {"4242": "600"}
assert V.panel_json()["missing"] == {"4242": []}


import json
from pokebot.config import DEV_IDS


class Req:
    def __init__(self, uid, method="POST", body=None, query=None):
        self.headers = {"Authorization": f"Bearer {A.new_session(uid, 'X')}"}
        self.query, self.match_info, self.method, self._body = query or {}, {}, method, body or {}

    async def json(self):
        return self._body

    async def read(self):
        return json.dumps(self._body).encode()

    async def text(self):
        return json.dumps(self._body)


async def api_checks():
    r = await A.verify_code(Req(2))
    body = json.loads(r.text)
    assert body["ttl"] == V.CODE_TTL and len(body["code"]) == 8 and body["linked"]["discord_id"] == "8", body
    assert V.use_code(body["code"], 8, "owner")[0] == 2                 # the code the page shows works
    assert (await A.verify_code(Req(777))).status == 400                # not registered
    dev = next(iter(DEV_IDS))
    assert (await A.dev_announce(Req(1, "GET"))).status == 403
    r = json.loads((await A.dev_announce(Req(dev, "GET"))).text)
    assert r["verify"]["set"]["role"] == "Verificado" and r["verify"]["count"] == 1
    r = json.loads((await A.dev_announce(Req(dev, "GET", query={"links": "1"}))).text)
    assert r["links"][0]["trainer"] == "Misty"
    r = json.loads((await A.dev_announce(Req(dev, "POST", {"verify_setup": str(G.id)}))).text)
    assert r["setup"]["ok"], r
    r = json.loads((await A.dev_announce(Req(dev, "POST", {"unverify": "8"}))).text)
    assert r["links"] == [] and role not in m8.roles
run(api_checks())

# no !commands in what players read
import re
for text in [V.GUIDE["en"], V.GUIDE["es"]] + [v if isinstance(v, str) else " ".join(v.values()) for v in V.REPLIES.values()]:
    assert not re.search(r"(^|\s)![a-z]", text), text
print("test_verify OK")
