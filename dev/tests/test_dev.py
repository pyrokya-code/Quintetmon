"""Developer commands (cmds/dev.py): !devmon, !devitem, !devcoins, !devlevel, !devbattle, !spawnboss end, !resetboss,
!spawnlegend, !devrank, !rankreset, !status, !battles (cancel) and !reload."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES
from pokebot.cmds import boss as C
from pokebot.cmds import dev as D
from pokebot import battle_store as BS

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)


class Ctx:
    def __init__(self, uid=10, mentions=()):
        self.author = Obj(id=uid, name="dev", display_name="Dev", mention=f"<@{uid}>")
        self.message = Obj(mentions=list(mentions))
        self.guild = Obj(id=77); self.channel = Obj(id=5); self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw)); return Obj(id=1)
    def last(self): return self.sent[-1][0]


def cmd(name): return bot.get_command(name).callback


with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (10, 'Dev', 100)")
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (20, 'Ana', 0)")
ana = Obj(id=20, name="ana", display_name="Ana", mention="<@20>")

# ---- every dev command is hidden and prefix only ----
for name in ("devhelp", "devmon", "devitem", "devcoins", "devlevel", "devbattle", "resetboss", "spawnlegend", "devrank",
             "rankreset", "status", "battles", "reload"):
    assert bot.get_command(name).hidden, name
ctx = Ctx(); run(cmd("devhelp")(ctx)); assert "!devmon" in ctx.last() and "!reload" in ctx.last()

# ---- !devmon: a Pokemon exactly as asked, for you or a mentioned player ----
ctx = Ctx(); run(cmd("devmon")(ctx, "pikachu", "77", "electrium-z", "shiny", "tera:water", "thunderbolt", "tackle"))
assert "Gave **Pikachu** Lv.77 (shiny) holding **Electrium Z**" in ctx.last() and "Tera: Water" in ctx.last(), ctx.last()
with db() as c:
    row = c.execute("SELECT level, held_item, shiny, tera_type, moves FROM pokedex WHERE user_id = 10").fetchone()
assert (row["level"], row["held_item"], row["shiny"], row["tera_type"]) == (77, "electrium-z", 1, "Water")
assert json.loads(row["moves"]) == ["thunderbolt", "tackle"]
ctx = Ctx(mentions=[ana]); run(cmd("devmon")(ctx, "<@20>", "hariyama"))
assert "to Ana (party slot 1)" in ctx.last(), ctx.last()
ctx = Ctx(); run(cmd("devmon")(ctx, "notamon")); assert ctx.last().startswith("Could not create it"), ctx.last()
# nature, IVs (one number or six), EVs, ability - in any order after the Pokemon
ctx = Ctx(); run(cmd("devmon")(ctx, "pikachu", "ivs:31/0/31/31/31/31", "Timid", "evs:0/0/0/252/4/252", "ability:lightning-rod", "50"))
assert "Nature: Timid" in ctx.last() and "IVs: 31/0/31/31/31/31" in ctx.last() and "EVs: 0/0/0/252/4/252" in ctx.last(), ctx.last()
assert "Ability: **Lightning Rod**" in ctx.last(), ctx.last()
with db() as c:
    row = c.execute("SELECT nature, ivs, evs FROM pokedex WHERE user_id = 10 ORDER BY id DESC LIMIT 1").fetchone()
assert row["nature"] == "Timid" and json.loads(row["ivs"])["attack"] == 0 and json.loads(row["evs"])["speed"] == 252
ctx = Ctx(); run(cmd("devmon")(ctx, "pikachu", "ivs:31"))
assert "IVs: 31/31/31/31/31/31" in ctx.last(), ctx.last()
ctx = Ctx(); run(cmd("devmon")(ctx, "pikachu", "ivs:31/0")); assert ctx.last().startswith("Couldn't read"), ctx.last()
print("devmon ok")

# ---- !devitem / !devcoins ----
ctx = Ctx(); run(cmd("devitem")(ctx, "firium", "z", "3")); assert "Gave 3x **Firium Z** to Dev (now 3)" in ctx.last(), ctx.last()
ctx = Ctx(); run(cmd("devitem")(ctx, "firium-z", "-2")); assert "Took 2x **Firium Z** from Dev (now 1)" in ctx.last()
ctx = Ctx(); run(cmd("devitem")(ctx, "firium-z", "-5")); assert "doesn't have 5x" in ctx.last()
ctx = Ctx(mentions=[ana]); run(cmd("devcoins")(ctx, "<@20>", "5000")); assert "Ana now has **5,000** coins." == ctx.last()
ctx = Ctx(); run(cmd("devcoins")(ctx, "-999999")); assert "Dev now has **0** coins." == ctx.last()
ctx = Ctx(mentions=[ana]); run(cmd("devquintetos")(ctx, "<@20>", "250")); assert "Ana now has **250** Quintetos." == ctx.last(), ctx.last()
ctx = Ctx(mentions=[ana]); run(cmd("devquintetos")(ctx, "<@20>", "-1000")); assert "Ana now has **0** Quintetos." == ctx.last()
ctx = Ctx(); run(cmd("devquintetos")(ctx, "x")); assert ctx.last().startswith("Usage: `!devquintetos")
assert bot.get_command("devquintetos").hidden
print("items and coins ok")

# ---- !devlevel ----
ctx = Ctx(); run(cmd("devlevel")(ctx, "1", "100"))
with db() as c: assert c.execute("SELECT level, exp FROM pokedex WHERE user_id = 10 AND slot = 1").fetchone()["level"] == 100
assert "is now Lv.100" in ctx.last()
ctx = Ctx(); run(cmd("devlevel")(ctx, "5", "10")); assert "slot 5 is empty" in ctx.last()
print("devlevel ok")

# ---- !devbattle: a wild battle against the chosen Pokemon ----
seen = {}
async def fake_start(ctx, route, slot, opp_factory=None, view_factory=None):
    seen["opp"] = await opp_factory(); seen["route"] = route["name"]; return True
D.start_wild_battle = fake_start
run(cmd("devbattle")(Ctx(), "hariyama", "42"))
assert seen["route"] == "Dev Battle" and seen["opp"]["name"] == "Hariyama" and seen["opp"]["level"] == 42
print("devbattle ok")

# ---- bosses: !spawnboss end, !resetboss ----
from pokebot.bosses import BOSSES
key = sorted(BOSSES)[0]
spawn = C.spawn_boss(key=key)
with db() as c: c.execute("INSERT INTO boss_attempts (spawn_id, user_id, status) VALUES (?, 20, 'fought')", (spawn["id"],))
ctx = Ctx(mentions=[ana]); run(cmd("resetboss")(ctx, "<@20>"))
assert "Ana can fight" in ctx.last() and C.attempt_status(spawn["id"], 20) is None
ctx = Ctx(); run(cmd("spawnboss")(ctx, "end")); assert "left" in ctx.last() and C.active_spawn() is None
ctx = Ctx(); run(cmd("resetboss")(ctx)); assert "no boss up" in ctx.last()
print("boss ok")

# ---- !spawnlegend: a fresh legendary for this window ----
from pokebot.legendary import assign_legend, legend_window
w = legend_window()
with db() as c:
    c.execute("INSERT INTO legend_spawns (window, user_id, pokemon_id, status) VALUES (?, 10, 150, 'fought')", (w,))
ctx = Ctx(); run(cmd("spawnlegend")(ctx))
assert assign_legend(10, w)["status"] == "assigned" and "fresh legendary" in ctx.last()
print("legend ok")

# ---- ranked: !devrank, !rankreset (asks first) ----
from pokebot.ranked import get_rating
ctx = Ctx(); run(cmd("devrank")(ctx, "1400")); assert get_rating(10)["rating"] == 1400 and "Ultra Ball" in ctx.last()
ctx = Ctx(); run(cmd("rankreset")(ctx)); view = ctx.sent[-1][1]["view"]
assert get_rating(10)["rating"] == 1400                                      # nothing happens before confirming
class Inter:
    def __init__(self, uid): self.user = Obj(id=uid); self.response = self; self.said = None
    async def edit_message(self, **k): self.said = k
    async def send_message(self, *a, **k): self.said = a
other = Inter(20); run(view.confirm(other)); assert other.said == ("This isn't yours.",)
me = Inter(10); run(view.confirm(me)); assert me.said["content"].startswith("Ranked wiped: 1 ratings")
with db() as c: assert c.execute("SELECT COUNT(*) FROM ranked").fetchone()[0] == 0
print("ranked ok")

# ---- !status ----
async def fake_git(*args): return 0, "abc1234 Some commit (2 hours ago)"
D.git = fake_git
ctx = Ctx(); run(cmd("status")(ctx)); text = ctx.last()
assert "**Uptime:**" in text and "**Ranked queue:** 0" in text and "abc1234" in text and "next one <t:" in text, text
print("status ok")

# ---- !players: every trainer, playing now first, paged, searchable ----
from pokebot.activity_versus import LOBBY
import time as _time
LOBBY[20] = {"name": "Ana", "instance": "x", "seen": _time.time()}
ctx = Ctx(); run(cmd("players")(ctx)); text = ctx.last()
assert text.startswith("**2 trainers** - 1 playing now - page 1/1"), text
assert text.index("**Ana** `20` - 🟢 now") < text.index("**Dev** `10`"), text
ctx = Ctx(); run(cmd("players")(ctx, "an")); assert "**1 trainer** matching `an`" in ctx.last() and "Dev" not in ctx.last()
ctx = Ctx(); run(cmd("players")(ctx, "zzz")); assert ctx.last() == "No trainer matches `zzz`."
LOBBY.clear()
# last seen survives a restart: saved in trainers.last_seen (at most once a minute per player)
from pokebot import activity_api as AA
AA.mark_seen(20, now=_time.time() - 7200)
AA.LAST_SEEN.clear()                                                   # (a restart)
ctx = Ctx(); run(cmd("players")(ctx)); assert "**Ana** `20` - seen 2h 0m ago - ⏱️ 0 min - 1 Pokemon, 5,000 coins, 0 Quintetos" in ctx.last(), ctx.last()
assert abs(AA.last_seen(20) - (_time.time() - 7200)) < 2 and AA.last_seen(10) is None
AA.mark_seen(20, now=_time.time() - 7190)                              # 10 s later: memory only
AA.LAST_SEEN.clear(); assert abs(AA.last_seen(20) - (_time.time() - 7200)) < 2
assert bot.get_command("players").hidden
print("players ok")

# ---- !battles and !battles cancel: a stuck battle is ended and its trainers freed ----
class FakeView:
    PERSIST, PERSIST_KIND = ("over",), "pvp"
    def __init__(self): self.over, self.stopped, self.message = False, False, None
    def persist_key(self): return "pvp:10:20"
    def persist_users(self): return [10, 20]
    def stop(self): self.stopped = True
stuck = FakeView(); BS.save_battle(stuck); ACTIVE_BATTLES.update({10, 20})
ctx = Ctx(); run(cmd("battles")(ctx)); assert "**pvp** 10 vs 20" in ctx.last() and "(live)" in ctx.last(), ctx.last()
ctx = Ctx(); run(cmd("battles")(ctx, "cancel", "1"))
assert stuck.over and stuck.stopped and not ({10, 20} & ACTIVE_BATTLES) and BS.saved_battles() == [], ctx.last()
ctx = Ctx(); run(cmd("battles")(ctx)); assert ctx.last() == "No battles in progress."
print("battles ok")

# ---- !reload: updates, and restarts only when something changed (or forced) ----
from pokebot import updater as U
execs, results = [], []
async def fake_update(force=False):
    r = results.pop(0)
    if isinstance(r, Exception): raise r
    return r
U.update = fake_update
U.restart = lambda: execs.append(1)
installs = []
async def fake_install(): installs.append(1)
U.install_requirements = fake_install
async def no_sleep(_): pass
D.asyncio.sleep = no_sleep
results[:] = [("aaa", "aaa", [])]
ctx = Ctx(); run(cmd("reload")(ctx)); assert ctx.last().startswith("Already up to date") and not execs
import pokebot.activity_api as _AAPI
assert _AAPI.NOTICE["key"] is None                  # nothing to restart: no warning
results[:] = [("aaa", "bbb", ["pokebot/pvp.py"])]
ctx = Ctx(); run(cmd("reload")(ctx)); assert "Updated aaa -> bbb" in ctx.last() and execs and not installs, ctx.sent
import pokebot.activity_api as _AAPI                 # every open page is warned before the restart (lobby ping)
assert _AAPI.NOTICE["key"] == "restart" and _AAPI.NOTICE["until"] > __import__("time").time() and _AAPI.BOOT
results[:] = [("aaa", "bbb", ["requirements.txt"])]; execs.clear()
ctx = Ctx(); run(cmd("reload")(ctx)); assert installs and execs
results[:] = [U.UpdateError("`git pull` failed, nothing restarted")]; execs.clear()
ctx = Ctx(); run(cmd("reload")(ctx)); assert "`git pull` failed" in ctx.last() and not execs
import asyncio as _aio
results[:] = [_aio.TimeoutError()]
ctx = Ctx(); run(cmd("reload")(ctx)); assert "more than 4 minutes" in ctx.last() and not execs
results[:] = [OSError("disk full")]
ctx = Ctx(); run(cmd("reload")(ctx)); assert "Update failed, nothing restarted" in ctx.last() and not execs

# ---- after a !reload restart: "ready again" where it was asked (channel, or DMs from the Activity's dev panel) ----
import time as _t
from pokebot.database import disk_get, disk_set
results[:] = [("aaa", "ccc", ["pokebot/pvp.py"])]; execs.clear()
ctx = Ctx(); run(cmd("reload")(ctx))
assert execs and disk_get(D.RELOAD_KEY)[1]["channel_id"] == 5 and "ready again" in ctx.last()
said = []
class Place:
    def __init__(self, kind): self.kind = kind
    async def send(self, text): said.append((self.kind, text))
class FakeBot:
    def get_channel(self, cid): return Place(f"channel {cid}")
    def get_user(self, uid): return Place(f"user {uid}")
assert run(D.announce_back(FakeBot())) and said[0][0] == "channel 5" and "Back online and ready" in said[0][1]
assert not run(D.announce_back(FakeBot()))                                   # said once
disk_set(D.RELOAD_KEY, {"channel_id": None, "user_id": 10, "version": "ccc", "at": _t.time()})   # from the dev panel
said.clear(); assert run(D.announce_back(FakeBot())) and said[0][0] == "user 10"
disk_set(D.RELOAD_KEY, {"channel_id": 5, "user_id": 10, "version": "ccc", "at": _t.time() - D.RELOAD_NOTICE_MAX_AGE - 5})
said.clear(); assert not run(D.announce_back(FakeBot())) and not said     # a stale one is dropped

# ---- !testraid: straight into floor 1 with the lead (party slot 1), bots in the other seats ----
from pokebot import raids as RDX
async def _fake_make(window, rng=None, previous=None, stars=None):
    return {"window": window, "stars": stars or 3, "floors": [{"dex": 25, "tier": "common", "level": 30, "tera": "Fire", "stars": 1}]}
opened = []
async def _fake_open(self, now=None):
    opened.append(self.picks.copy()); self.state = "floor"
RDX.make_raid, RDX.Group.open_floor = _fake_make, _fake_open
with db() as c:
    lead_id = c.execute("SELECT id FROM pokedex WHERE user_id = 10 AND slot = 1").fetchone()["id"]
ctx = Ctx(); run(cmd("testraid")(ctx, "5"))
g = RDX.group_of(10)
assert g and g.test and g.picks == {10: lead_id} and g.bots == RDX.GROUP_SIZE - 1 and opened, ctx.last()
assert "started with your lead" in ctx.last() and "5 stars" in ctx.last(), ctx.last()
ctx = Ctx(); run(cmd("testraid")(ctx)); assert RDX.group_of(10) is not g and len(opened) == 2    # again: a fresh one
ctx = Ctx(uid=20); run(cmd("testraid")(ctx)); assert "party slot 1" in ctx.last() or "started" in ctx.last()

print("DEV TESTS PASSED")
