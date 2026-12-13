"""DM alerts (alerts.py): off by default, switched per kind (`!alerts`, the Activity's toggles), sent only to who asked,
the legendary one once per window, the daily one once per claim, never to a player whose reward was already waiting
when they switched it on."""
import asyncio, time
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import alerts as AL
from pokebot.activity_actions import CapturedCtx, run_action

def run(c): return asyncio.new_event_loop().run_until_complete(c)
sent = []
async def fake_send(uid, title, text, kind=None): sent.append((uid, title)); return True
AL.send_alert, AL.DM_PAUSE = fake_send, 0

assert AL.prefs(1) == {"legendary": False, "boss": False, "daily": False, "rematch": False, "raid": False, "friends": False}          # off by default
ctx = CapturedCtx(1, "A"); run(AL.alerts_cmd.callback(ctx, "legendary", "on"))
assert AL.prefs(1)["legendary"] and "now **on**" in ctx.replies[0]
assert run(run_action(2, "alerts", {"kind": "boss", "on": True}, "en"))[0] == 200   # the Activity's toggle
assert AL.prefs(2) == {"legendary": False, "boss": True, "daily": False, "rematch": False, "raid": False, "friends": False}
ctx = CapturedCtx(1, "A"); run(AL.alerts_cmd.callback(ctx, "nonsense", "on")); assert "Profile" in ctx.replies[0]

# legendary: once per window, only to who asked
loop = asyncio.new_event_loop()
async def legend():
    t = AL.legendary_window_opened(100, 200); await t
    assert AL.legendary_window_opened(100, 200) is None                       # same window: nothing again
    await AL.boss_appeared("Test Boss", 100, 300)
loop.run_until_complete(legend())
assert sent == [(1, "A legendary presence stirs..."), (2, "A world boss appeared: Test Boss!")], sent

# daily: once per claim; a reward already waiting when it was switched on isn't announced
now = int(time.time())
with db() as c:
    c.execute("INSERT INTO daily_claims (user_id, last_claim) VALUES (3, ?)", (now - 90000,))
AL.set_pref(3, "daily", True)
sent.clear(); assert run(AL.check_daily(now)) == 0                             # it was waiting already
with db() as c:
    c.execute("UPDATE daily_claims SET last_claim = ? WHERE user_id = 3", (now - 3600,))   # claimed again
assert run(AL.check_daily(now)) == 0                                           # not ready yet
assert run(AL.check_daily(now + 23 * 3600)) == 1 and sent == [(3, "Your daily reward is ready!")]
assert run(AL.check_daily(now + 24 * 3600)) == 0                               # once per claim
ctx = CapturedCtx(3, "C"); run(AL.alerts_cmd.callback(ctx, "all", "off"))
assert AL.prefs(3) == {"legendary": False, "boss": False, "daily": False, "rematch": False, "raid": False, "friends": False}

# rematch: one DM per player listing the leaders ready again, once per rematch fought; ones already waiting when it
# was switched on aren't announced; giving a rematch back (the fight never started) doesn't announce it again
from pokebot import gyms as G; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
with db() as c:
    c.execute("INSERT INTO gym_badges (user_id, gym_key, earned_at) VALUES (4, 'brock', 0), (4, 'misty', 0), (4, 'erika', 0)")
    c.execute("INSERT INTO gym_rematches (user_id, gym_key, last_at) VALUES (4, 'brock', ?)", (now - 90000,))
AL.set_pref(4, "rematch", True)
sent.clear(); assert run(AL.check_rematches(now)) == 0                          # brock was waiting already
G.claim_rematch(4, "misty", now - 3600); G.claim_rematch(4, "erika", now - 1800)
assert G.rematches_of(4, now) == {"brock": 0, "misty": now - 3600 + G.REMATCH_COOLDOWN, "erika": now - 1800 + G.REMATCH_COOLDOWN}
assert run(AL.check_rematches(now)) == 0
assert run(AL.check_rematches(now + G.REMATCH_COOLDOWN)) == 1 and sent == [(4, "A gym rematch is ready!")]
assert run(AL.check_rematches(now + G.REMATCH_COOLDOWN)) == 0                   # once
prev = G.claim_rematch(4, "brock", now + G.REMATCH_COOLDOWN); G.give_rematch_back(4, "brock", prev)
assert run(AL.check_rematches(now + 3 * G.REMATCH_COOLDOWN)) == 0 and G.rematches_of(4, now)["brock"] == 0
assert G.claim_rematch(4, "misty", now + G.REMATCH_COOLDOWN)                       # fought again -> due again later
assert run(AL.check_rematches(now + 3 * G.REMATCH_COOLDOWN)) == 1
AL.set_pref(5, "rematch", False)
with db() as c:
    c.execute("INSERT INTO gym_rematches (user_id, gym_key, last_at) VALUES (5, 'brock', 0)")
assert run(AL.check_rematches(now)) == 0                                       # switched off: nothing
assert run(run_action(5, "alerts", {"kind": "rematch", "on": True}, "en"))[0] == 200 and AL.prefs(5)["rematch"]

# raid: one DM when a raid opens, once per window, only while it's open, only to who asked
from pokebot import raids as RD
async def fixed_raid(now=None): return {"window": RD.raid_window(now), "stars": 4, "floors": []}
RD.current_raid = fixed_raid
AL.set_pref(6, "raid", True)
w = 700 * RD.RAID_INTERVAL
sent.clear()
assert run(AL.check_raid_open(w + 60)) == 1 and sent == [(6, "A 4-star raid is open! ★★★★")], sent
assert run(AL.check_raid_open(w + 600)) == 0                                    # once per window
assert run(AL.check_raid_open(w + RD.RAID_INTERVAL + 171 * 60)) == 0             # closed: nothing
assert run(AL.check_raid_open(w + 2 * RD.RAID_INTERVAL + 5)) == 1

# two alerts at once: Discord says "too fast" -> the DM waits and goes out anyway (one queue for every alert DM)
import importlib, discord
AL2 = importlib.reload(AL)                                       # the real send_alert again
AL2.DM_PAUSE, AL2.TOO_FAST_WAIT = 0, (0, 0)
tries = []
class TooFast(discord.HTTPException):
    code = 40003
class User:
    async def send(self, **kw):
        tries.append(1)
        if len(tries) == 1:
            raise TooFast()
from pokebot.bot import bot as _bot
_bot.get_user = lambda uid: User()
assert run(AL2.send_alert(1, "t", "x")) and len(tries) == 2
# the developers hear about everyone coming online, every time (their friends switch on), friends or not
from pokebot.config import DEV_IDS
dev = next(iter(DEV_IDS))
got = []
AL.send_alert = lambda to, title, text, kind=None: got.append((to, title)) or asyncio.sleep(0)
AL._spawn = lambda coro: run(coro) if asyncio.iscoroutine(coro) else None
AL.set_pref(dev, "friends", True)
AL.friend_online(4242, "Stranger", now=1000)
AL.friend_online(4242, "Stranger", now=1001)                     # no gap for the developers
assert got.count((dev, "Stranger is playing Quintetmon!")) == 2, got
AL.friend_online(dev, "Me", now=1002)                            # not about themselves
assert all(t != "Me is playing Quintetmon!" for _, t in got)
AL.set_pref(dev, "friends", False); got.clear()
AL.friend_online(4242, "Stranger", now=1003)
assert got == []                                                 # their switch still turns it off
print("ALERTS TESTS PASSED")

# ---- each platform its own switches: the app's push ones and the Discord DM ones never change each other ----
with db() as c:                                       # set before the split (push column empty): the app follows it
    c.execute("INSERT INTO alerts (user_id, raid) VALUES (950, 1)")
assert AL.prefs(950)["raid"] and AL.prefs(950, "push")["raid"]
AL.set_pref(950, "raid", False, "push")                                  # off in the app only
assert AL.prefs(950)["raid"] and not AL.prefs(950, "push")["raid"]
AL.set_pref(954, "raid", True)                                           # on in Discord now: the app's stays off
assert AL.prefs(954)["raid"] and not AL.prefs(954, "push")["raid"]
AL.set_pref(951, "boss", True, "push")                                   # on in the app only
assert AL.prefs(951, "push")["boss"] and not AL.prefs(951)["boss"]
with db() as c:
    c.execute("INSERT INTO alerts (user_id, friends) VALUES (952, 1)")    # both on from before the split
AL.set_pref(952, "friends", False)                                       # off in Discord: the app keeps "on"
assert not AL.prefs(952)["friends"] and AL.prefs(952, "push")["friends"]
assert {950, 951}.issubset(set(AL.subscribers("raid")) | set(AL.subscribers("boss")))
assert 951 in AL.subscribers("boss") and 950 in AL.subscribers("raid") and 952 in AL.subscribers("friends")
# the Activity's toggle: from the app (channel "push") it changes only the app's
assert run(run_action(953, "alerts", {"kind": "daily", "on": True}, "en"))[0] == 200
import pokebot.activity_api as A
class _R:
    method, path = "POST", "/api/action"
    def __init__(self, s, body): self.headers, self._b = {"Authorization": f"Bearer {s}"}, body
    async def json(self): return self._b
r = run(A.action(_R(A.new_session(953, "x"), {"action": "alerts", "kind": "daily", "on": False, "channel": "push"})))
assert r.status == 200 and AL.prefs(953)["daily"] and not AL.prefs(953, "push")["daily"]
# delivery follows each platform's switch (the real send_alert, with the DM and push stubbed)
from importlib import reload
REAL = reload(AL)
dms, pushes = [], []
async def _p(uid, title, text): pushes.append(uid); return 1
REAL._push = _p
class _U:
    async def send(self, **kw): dms.append(1)
REAL.bot.get_user = lambda uid: _U()
REAL.DM_PAUSE = 0
run(REAL.send_alert(950, "t", "x", kind="raid"))                         # Discord on, app off
assert dms == [1] and pushes == [], (dms, pushes)
run(REAL.send_alert(951, "t", "x", kind="boss"))                         # app on, Discord off
assert dms == [1] and pushes == [951], (dms, pushes)
run(REAL.send_alert(951, "t", "x"))                                       # no kind (a sale, a gift): both
assert dms == [1, 1] and pushes == [951, 951]
print("ALERT PLATFORMS OK")
