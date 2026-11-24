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
async def fake_send(uid, title, text): sent.append((uid, title)); return True
AL.send_alert, AL.DM_PAUSE = fake_send, 0

assert AL.prefs(1) == {"legendary": False, "boss": False, "daily": False}          # off by default
ctx = CapturedCtx(1, "A"); run(AL.alerts_cmd.callback(ctx, "legendary", "on"))
assert AL.prefs(1)["legendary"] and "now **on**" in ctx.replies[0]
assert run(run_action(2, "alerts", {"kind": "boss", "on": True}, "en"))[0] == 200   # the Activity's toggle
assert AL.prefs(2) == {"legendary": False, "boss": True, "daily": False}
ctx = CapturedCtx(1, "A"); run(AL.alerts_cmd.callback(ctx, "nonsense", "on")); assert "Usage" in ctx.replies[0]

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
assert AL.prefs(3) == {"legendary": False, "boss": False, "daily": False}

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
print("ALERTS TESTS PASSED")
