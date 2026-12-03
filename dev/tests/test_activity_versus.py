"""Activity phase 5 (activity_versus.py + activity_play.py): the lobby only shows players of the same Activity instance
who pinged recently; a challenge / trade is one message shown on both screens and answered there; a player's "DMs" are
their Activity screen; mentions show as names; unanswered challenges and idle trades expire."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import activity_play as P
from pokebot import activity_versus as V
from pokebot.checks import ACTIVE_BATTLES, TRADES

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

with db() as c:
    for uid, name in ((1, "Ann"), (2, "Ben"), (3, "Cal"), (4, "Dee")):
        c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 0)", (uid, name))
    for uid in (1, 2, 3):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, shiny, "
                  "ability, is_hidden_ability, gender) VALUES (?, 1, 25, 'Pikachu', 50, 1, 'Hardy', '{}', '{}', '[\"tackle\"]', 0, 0, "
                  "'Static', 0, 'M')", (uid,))

# ---- lobby: same instance, recent pings only
assert V.ping(1, "Ann", "room") == []
assert [p["name"] for p in V.ping(2, "Ben", "room")] == ["Ann"]
V.ping(3, "Cal", "other-room")
assert [p["name"] for p in V.ping(1, "Ann", "room")] == ["Ben"]
V.LOBBY[2]["seen"] -= V.LOBBY_TTL + 1
assert V.ping(1, "Ann", "room") == [] and 2 not in V.LOBBY
V.ping(2, "Ben", "room")

# ---- a player's DMs are their screen
screen = P.screen_for(1, "Ann")
assert run(screen.user.create_dm()) is screen.channel

# ---- challenge: one shared message, the target answers it; refused when busy / alone / without a party
status, st = run(V.challenge(1, "Ann", 1, "en")); assert status == 409
status, st = run(V.challenge(1, "Ann", 3, "en")); assert status == 409          # Cal is in another instance
V.ping(4, "Dee", "room")
status, st = run(V.challenge(1, "Ann", 4, "en")); assert status == 409 and "party is empty" in st["notes"][0], st
status, st = run(V.challenge(1, "Ann", 2, "en"))
assert status == 200 and st["main"]["kind"] == "challenge" and st["main"]["shared"], st
assert "**Ben**, **Ann** challenges you" in st["main"]["content"], st["main"]["content"]       # mention -> name
assert V.pending_for(2) == {"kind": "challenge", "from": "Ann"} and V.pending_for(1) is None
ben = P.SCREENS[2]
assert ben.main is P.SCREENS[1].main
assert run(V.challenge(1, "Ann", 2, "en"))[0] == 409                              # one open challenge at a time
decline = next(c for c in ben.main.view.children if c.label == "Decline")
status, st = run(P.press(2, "Ben", ben.main.id, decline.custom_id, [], "en"))
assert status == 200 and "declined the challenge" in st["main"]["content"] and st["main"]["components"] == []
assert V.pending_for(2) is None

# an unanswered challenge expires after a minute
run(V.challenge(1, "Ann", 2, "en"))
view = P.SCREENS[1].main.view
run(V.expire(now=V.INVITES[-1]["created"] + V.CHALLENGE_TTL - 1)); assert not view.done
run(V.expire(now=V.INVITES[-1]["created"] + V.CHALLENGE_TTL + 1)); assert view.done and not V.INVITES

# accepting starts the trainer battle on both screens (start_pvp is the bot's own; here it records its call)
import pokebot.pvp as pvp
started = []
async def fake_start(channel, a, b):
    started.append((a.id, b.id, run_dm := await a.create_dm(), await b.create_dm()))
pvp.start_pvp = fake_start
run(V.challenge(1, "Ann", 2, "en"))
accept = next(c for c in ben.main.view.children if c.label == "Accept")
run(P.press(2, "Ben", ben.main.id, accept.custom_id, [], "en"))
assert started and started[0][:2] == (1, 2) and started[0][2] is P.SCREENS[1].channel and started[0][3] is ben.channel
ACTIVE_BATTLES.difference_update({1, 2})

# ---- trade: shared, accepted by the partner, offers from the Activity, confirmed by both
from pokebot import activity_actions as A
status, st = run(V.trade(1, "Ann", 2, "en"))
assert status == 200 and st["main"]["kind"] == "trade" and not st["main"]["trade_open"] and 1 in TRADES and 2 in TRADES
assert V.pending_for(2) == {"kind": "trade", "from": "Ann"}
acc = next(c for c in ben.main.view.children if c.label == "Accept trade")
status, st = run(P.press(2, "Ben", ben.main.id, acc.custom_id, [], "en"))
assert st["main"]["trade_open"] and V.pending_for(2) is None
assert run(A.run_action(1, "offer", {"slot": 1}, "en"))[0] == 200
assert run(A.run_action(2, "offer", {"slot": 1}, "en"))[0] == 200
session = TRADES[1]
assert session.offers[1] and session.offers[2]
for uid, name in ((1, "Ann"), (2, "Ben")):
    scr = P.SCREENS[uid]
    ok = next(c for c in scr.main.view.children if c.label == "Confirm trade")
    run(P.press(uid, name, scr.main.id, ok.custom_id, [], "en"))
assert 1 not in TRADES and 2 not in TRADES and session.done
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id IN (1, 2)").fetchone()[0] == 2

# an idle trade expires
run(V.trade(1, "Ann", 2, "en"))
inv = V.INVITES[-1]
run(V.expire(now=inv["created"] + V.TRADE_WAIT_TTL + 1))
assert inv["view"].session.done and 1 not in TRADES

# ---- ranked can be started from the Activity
assert P.START_COMMANDS["ranked"] == ("action",)
# pressing buttons in the Activity never switches a player's language (Discord would attach their locale)
from pokebot.i18n import get_pref, set_pref
set_pref(2, "es", False)
run(V.challenge(1, "Ann", 2, "en"))
dec = next(c for c in P.SCREENS[2].main.view.children if c.label == "Decline")
run(P.press(2, "Ben", P.SCREENS[2].main.id, dec.custom_id, [], "es"))
assert get_pref(2)[0] == "es"

# ---- someone who isn't in the Activity: found by name, invited by DM, the invitation waits REMOTE_TTL
import pokebot.alerts as AL
told = []
async def fake_alert(uid, title, text, kind=None): told.append((uid, title)); return True
AL.send_alert = fake_alert
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (9, 'Zed', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, moves) VALUES (9, 1, 25, 'Pikachu', 50, 1, '[]')")
assert [p["name"] for p in V.find(1, "ze")] == ["Zed"] and V.find(1, "z") == []        # 2 letters at least
assert run(V.challenge(1, "Ann", 9, "en"))[0] == 409                                     # not here: only as remote
loop = asyncio.new_event_loop()
async def remote():
    status, st = await V.challenge(1, "Ann", 9, "en", remote=True)
    await asyncio.sleep(0)
    return status
assert loop.run_until_complete(remote()) == 200 and told == [(9, "Ann challenges you to a battle!")], told
inv = V.INVITES[-1]
assert inv["to"] == 9 and inv["ttl"] == V.REMOTE_TTL and V.pending_for(9)["from"] == "Ann"
loop.run_until_complete(V.expire(now=inv["created"] + V.CHALLENGE_TTL + 5))
assert not inv["view"].done                                                              # still waiting after a minute
loop.run_until_complete(V.expire(now=inv["created"] + V.REMOTE_TTL + 1))
assert inv["view"].done
print("ACTIVITY VERSUS TESTS PASSED")
