"""Battles survive a restart: saved after every turn, restored exactly, posted again in their channel, dropped when over."""
import asyncio, json, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import battle_store as BS
from pokebot.builder import build_pokemon
from pokebot.checks import ACTIVE_BATTLES
from pokebot.views import wild_battle as WB
from pokebot.pvp import PvPBattleView


async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
PvPBattleView.render_file = no_file


def run(coro): return asyncio.new_event_loop().run_until_complete(coro)


# ---- the encoder keeps shared objects shared, and sets / tuples as they were ----
shared = {"hp": 10}
graph = {"party": [shared], "field": {"active": shared, "events": {"a", "b"}, "pair": (1, 2)}}
back = BS.decode(json.loads(json.dumps(BS.encode(graph))))
assert back == graph and back["field"]["active"] is back["party"][0]
assert isinstance(back["field"]["events"], set) and back["field"]["pair"] == (1, 2)
try:
    BS.encode({"x": object()}); raise AssertionError("should refuse")
except TypeError:
    pass
print("encoder ok")


class Channel:
    def __init__(self, cid): self.id, self.sent, self.edited = cid, [], []
    async def send(self, content=None, **kw):
        msg = Obj(id=len(self.sent) + 500, channel=self); self.sent.append((content, kw)); return msg
    def get_partial_message(self, mid):
        channel = self
        class P:
            async def edit(self, **kw): channel.edited.append((mid, kw))
        return P()


class FakeBot:
    def __init__(self, channels, users): self.channels, self.users = channels, users
    def get_channel(self, cid): return self.channels.get(cid)
    def get_user(self, uid): return self.users.get(uid)
    async def fetch_channel(self, cid): raise discord.HTTPException()
    async def fetch_user(self, uid): raise discord.HTTPException()


import discord
user = Obj(id=77, name="tester", display_name="tester", mention="<@77>")
foe_user = Obj(id=78, name="rival", display_name="rival", mention="<@78>")


async def main():
    # ---- a wild battle: one turn, then "restart" ----
    me = await build_pokemon("pikachu", level=20, moves=["thunderbolt", "tackle"], db_id=1)
    wild = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    wild["current_hp"] = wild["max_hp"] = 9999          # a lucky crit must not end the battle before the "restart"
    view = WB.BattleView(user, [me], wild, route_name="Lake")
    view.message = Obj(id=41, channel=Channel(9))
    BS.save_battle(view)
    mv = next(i for i in view.children if i.label.startswith("Tackle"))
    await mv.callback(FakeInteraction(user))                  # a turn: saved again by refresh()
    assert not view.over
    row = BS.saved_battles()[0]
    assert row["kind"] == "wild" and row["channel_id"] == 9 and row["message_id"] == 41 and json.loads(row["user_ids"]) == [77]
    state = BS.decode(json.loads(row["data"]))
    assert state["turn"] == view.turn == 1 and state["opp"]["current_hp"] == wild["current_hp"]
    assert state["party"][0]["pp"] == me["pp"] and state["party"][0]["current_hp"] == me["current_hp"]
    assert state["field"]["active"]["player"] is state["party"][0] and state["field"]["active"]["opp"] is state["opp"]
    print("wild save ok")

    # restart: the in-memory battle is gone, the saved one comes back in channel 9
    ACTIVE_BATTLES.clear()
    channel = Channel(9)
    assert await BS.resume_battles(FakeBot({9: channel}, {77: user})) == 1
    assert 77 in ACTIVE_BATTLES
    content, kw = channel.sent[0]
    assert content == "<@77>, the bot restarted: your battle continues here!" and kw["view"].opp["current_hp"] == wild["current_hp"]
    assert channel.edited == [(41, {"view": None})]           # the old message lost its dead buttons
    resumed = kw["view"]
    assert resumed.turn == 1 and resumed.player["pp"] == me["pp"] and resumed.field["active"]["player"] is resumed.player
    assert BS.saved_battles()[0]["message_id"] == 500         # the save now points at the new message
    # it is a working battle: play on
    resumed.message = Obj(id=500, channel=channel)
    mv = next(i for i in resumed.children if i.label.startswith("Tackle"))
    await mv.callback(FakeInteraction(user))
    assert resumed.turn == 2
    resumed.finish()
    assert BS.saved_battles() == [] and 77 not in ACTIVE_BATTLES
    print("wild resume ok")

    # ---- stale saves and missing channels are dropped, not resumed ----
    view = WB.BattleView(user, [me], wild, route_name="Lake"); view.message = Obj(id=1, channel=Channel(9))
    BS.save_battle(view)
    with db() as c: c.execute("UPDATE open_battles SET updated_at = ?", (int(time.time()) - BS.RESUME_MAX_AGE - 5,))
    assert await BS.resume_battles(FakeBot({9: Channel(9)}, {77: user})) == 0 and BS.saved_battles() == []
    BS.save_battle(view)
    assert await BS.resume_battles(FakeBot({}, {77: user})) == 0 and BS.saved_battles() == []
    ACTIVE_BATTLES.clear()
    print("stale ok")

    # ---- a trainer battle keeps both sides and the locked-in action, and comes back in both trainers' DMs ----
    dms = {77: Channel(1077), 78: Channel(1078)}
    async def dm_of(uid): return dms[uid]
    user.create_dm = lambda: dm_of(77)
    foe_user.create_dm = lambda: dm_of(78)
    pa = [await build_pokemon("pikachu", level=50, moves=["tackle"], db_id=1)]
    pb = [await build_pokemon("hariyama", level=50, moves=["tackle"], db_id=2)]
    pvp = PvPBattleView(user, foe_user, pa, pb)
    pvp.message = Obj(id=3, channel=Channel(9))
    pvp.actions = {"player": {"kind": "move", "move": pa[0]["moves"][0]}}
    BS.save_battle(pvp)
    channel = Channel(9)
    assert await BS.resume_battles(FakeBot({9: channel}, {77: user, 78: foe_user})) == 1
    assert channel.sent == []                                     # not in the server channel...
    content, kw = dms[77].sent[0]                                 # ...but in each trainer's DMs
    p2 = kw["view"].battle
    assert content == "The bot restarted: your battle against **rival** continues here!" and {77, 78} <= ACTIVE_BATTLES
    assert dms[78].sent[0][0] == "The bot restarted: your battle against **tester** continues here!"
    assert dms[78].sent[0][1]["view"].battle is p2 and set(p2.messages) == {"player", "opp"}
    assert p2.actions["player"]["move"]["slug"] == "tackle" and p2.users["opp"] is foe_user
    assert p2.timer is not None                                   # its turn timer runs again
    p2.cancel_timer()
    print("pvp resume ok")

    # ---- a trainer battle started in the Activity (no real channel) continues in Discord DMs after a restart ----
    BS.drop_battle(p2); ACTIVE_BATTLES.clear(); dms[77].sent.clear(); dms[78].sent.clear()
    pvp = PvPBattleView(user, foe_user, pa, pb)
    pvp.message = Obj(id=4, channel=Obj(id=0))                    # the Activity's screen channel
    BS.save_battle(pvp)
    assert await BS.resume_battles(FakeBot({}, {77: user, 78: foe_user})) == 1
    assert dms[77].sent and dms[78].sent and {77, 78} <= ACTIVE_BATTLES
    dms[77].sent[0][1]["view"].battle.cancel_timer()
    BS.drop_battle(dms[77].sent[0][1]["view"].battle); ACTIVE_BATTLES.clear()
    print("activity pvp resume ok")

    # ---- a battle played in the Activity comes back on the player's screen, never in Discord ----
    from pokebot import activity_play as P
    screen = P.screen_for(90, "Web")
    wild2 = await build_pokemon("hariyama", level=5, moves=["tackle"], db_id=None)
    wild2["current_hp"] = wild2["max_hp"] = 9999
    mine = await build_pokemon("pikachu", level=20, moves=["thunderbolt", "tackle"], db_id=1)
    screen.hunt = {"command": "explore", "params": {"route_name": "fire", "slot": None}, "battled": 3}
    view = WB.BattleView(screen.user, [mine], wild2, route_name="Fire")
    ACTIVE_BATTLES.add(90)
    await view.send_initial(P.WebCtx(screen))
    row = BS.saved_battles()[0]
    assert json.loads(row["web_users"]) == [90] and row["channel_id"] is None and json.loads(row["meta"])["hunt"]["battled"] == 3
    msg = screen.main
    tackle = next(c for c in msg.view.children if getattr(c, "label", "").startswith("Tackle"))
    status, _ = await P.press(90, "Web", msg.id, tackle.custom_id, [], "en")
    assert status == 200 and view.turn == 1
    hp_after = view.opp["current_hp"]
    # restart: memory is gone; the battle comes back on a fresh screen, with the explore loop
    P.SCREENS.clear(); BS.LIVE_BATTLES.clear(); ACTIVE_BATTLES.clear()
    channel = Channel(9)
    assert await BS.resume_battles(FakeBot({9: channel}, {})) == 1 and channel.sent == []
    screen = P.SCREENS[90]
    back = screen.main.battle
    assert back is not view and back.turn == 1 and back.opp["current_hp"] == hp_after and P.in_battle(screen)
    assert screen.main.content is None and screen.hunt["battled"] == 3 and 90 in ACTIVE_BATTLES
    tackle = next(c for c in screen.main.view.children if getattr(c, "label", "").startswith("Tackle"))
    status, _ = await P.press(90, "Web", screen.main.id, tackle.custom_id, [], "en")
    assert status == 200 and back.turn == 2                    # it plays on
    print("activity restart ok")
    # the app closed for a while: the battle is put away (still saved) and comes back when the player returns
    await P.sweep(now=screen.last + P.IDLE_TIMEOUT + 1)
    assert 90 not in P.SCREENS and 90 not in ACTIVE_BATTLES and BS.saved_battles() and back.persist_key() not in BS.LIVE_BATTLES
    assert await P.ensure_resumed(90) and P.in_battle(P.SCREENS[90]) and P.SCREENS[90].main.battle.turn == 2
    assert not await P.ensure_resumed(90)                       # already there: nothing twice
    again = P.SCREENS[90].main.battle
    again.finish()
    assert BS.saved_battles() == [] and not await P.ensure_resumed(90)
    print("activity disconnect ok")
    # a day later it is gone
    view = WB.BattleView(P.screen_for(90, "Web").user, [mine], wild2)
    await view.send_initial(P.WebCtx(P.SCREENS[90]))
    with db() as c: c.execute("UPDATE open_battles SET updated_at = ?", (int(time.time()) - BS.WEB_RESUME_MAX_AGE - 5,))
    P.SCREENS.clear(); BS.LIVE_BATTLES.clear(); ACTIVE_BATTLES.clear()
    assert not await P.ensure_resumed(90) and BS.saved_battles() == []
    print("activity stale ok")

    # ---- a trainer battle between an Activity player and a Discord player: each gets it back where they play ----
    web = P.screen_for(91, "Webby")
    dms[78].sent.clear()
    pvp = PvPBattleView(web.user, foe_user, [await build_pokemon("pikachu", level=50, moves=["tackle"], db_id=1)],
                        [await build_pokemon("hariyama", level=50, moves=["tackle"], db_id=2)])
    await pvp.post_to_dms()
    pvp.cancel_timer()
    BS.save_battle(pvp)
    assert json.loads(BS.saved_battles()[0]["web_users"]) == [91]
    P.SCREENS.clear(); BS.LIVE_BATTLES.clear(); ACTIVE_BATTLES.clear(); dms[78].sent.clear()
    assert await BS.resume_battles(FakeBot({}, {78: foe_user})) == 1
    p3 = P.SCREENS[91].main.battle
    assert p3 is not pvp and dms[78].sent and dms[78].sent[0][1]["view"].battle is p3 and {91, 78} <= ACTIVE_BATTLES
    p3.cancel_timer(); BS.drop_battle(p3); ACTIVE_BATTLES.clear()
    print("mixed pvp resume ok")


BS.RESUME_PAUSE = 0
run(main())
print("RESUME TESTS PASSED")
