"""Ranked bots: named AI trainers with Smogon sample teams. After BOT_WAIT seconds without a human match a bot takes it
(power and rating close to the player's); a bot match moves both ratings at half the usual Elo, once; bots stay off
the ladder, play each other and learn their teams."""
import asyncio, random, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import ranked as RK, ranked_bots as RB
import pokebot.cmds.ranked as CR

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)

# ---- the teams: 100+, every format, power levels by rating ----
T = RB.teams()
assert len(T) >= 70 and {t["format"] for t in T} == {"National Dex Ubers", "Anything Goes", "Champions OU", "Ubers",
                                                       "National Dex OU", "National Dex UU"}           # no Monotype
assert all(t["team"].count("\n\n") == 5 for t in T)                          # six Pokemon each
assert len(RB.candidates(1000, random.Random(1))) == len(T)                    # any format: by rating only
with db() as c:
    c.execute("INSERT OR REPLACE INTO ranked (user_id, rating, peak) VALUES (?, 1400, 1400)", (RB.bot_id(4),))
assert RB.candidates(1400, random.Random(1))[0] == 4 and RB.candidates(1000, random.Random(1))[0] != 4
with db() as c:
    c.execute("DELETE FROM ranked WHERE user_id = ?", (RB.bot_id(4),))
assert len({t["bot"] for t in T}) == len(T) and RB.bot_name(T[0]) == T[0]["bot"]              # one username each
assert RB.BOT_WAIT == 10
import os
SPRITES = set(open(os.path.join(os.path.dirname(RB.__file__), "trainer_sprites.txt")).read().split())
assert all(t["avatar"] in SPRITES for t in T) and len({t["avatar"] for t in T}) == len(T)        # a sprite each
assert RB.bot_of(RB.bot_id(3)) is T[3] and RB.is_bot(-1) and not RB.is_bot(5) and RB.bot_of(7) is None
print("teams ok")

# ---- half Elo, off the ladder ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Ana', 0), (902, 'Leo', 0)")
start = RK.get_rating(901)["rating"]
full = RK.rating_delta(start, RK.get_rating(RB.bot_id(0))["rating"], 1.0, 0)
old, new = RB.record_bot_result(901, 0, True)
assert old == start and new - old == full and new > old                       # the usual Elo
assert RK.get_rating(RB.bot_id(0))["rating"] < 1000                          # the bot lost rating too
old2, new2 = RB.record_bot_result(901, 0, False)
assert new2 < old2
row = RK.get_rating(901)
assert row["wins"] == 1 and row["losses"] == 1
with db() as c:
    m = c.execute("SELECT * FROM ranked_matches WHERE user_a = 901 ORDER BY id").fetchall()
assert len(m) == 2 and m[0]["user_b"] == RB.bot_id(0) and m[0]["winner"] == 901 and m[1]["winner"] == RB.bot_id(0)
board = RK.leaderboard()
assert any(r["user_id"] == RB.bot_id(0) and r["name"] == T[0]["bot"] for r in board)        # bots on the ladder, by name
print("elo ok")

# ---- the queue: a human first; after BOT_WAIT a bot ----
started = []
async def fake_bot(entry): started.append(entry["user_id"]); return True
async def fake_pair(a, b): started.append((a["user_id"], b["user_id"])); return True
CR.start_bot_ranked, CR.start_ranked = fake_bot, fake_pair
now = time.time()
CR.QUEUE.clear()
CR.QUEUE[901] = {"user_id": 901, "rating": 1000, "joined": now - 3, "channel": None, "user": None}
run(CR.matchmaker.fn())
assert started == [] and 901 in CR.QUEUE                                      # waited 3 s: still looking
CR.QUEUE[901]["joined"] = now - RB.BOT_WAIT - 1
run(CR.matchmaker.fn())
assert started == [901] and 901 not in CR.QUEUE                               # a minute: the bot takes it
CR.QUEUE[901] = {"user_id": 901, "rating": 1000, "joined": now - 200, "channel": None, "user": None}
CR.QUEUE[902] = {"user_id": 902, "rating": 1000, "joined": now - 5, "channel": None, "user": None}
run(CR.matchmaker.fn())
assert started[-1] == (901, 902)                                               # a human is always preferred
print("queue ok")

# ---- the battle: a win or a loss rates once ----
from pokebot.views.ranked_bot_battle import RankedBotBattleView
v = RankedBotBattleView.__new__(RankedBotBattleView)
v.bot, v.rated, v.over, v.won, v.lead, v.boss_key = 5, False, False, False, "garchomp", "rankedbot"
v.player_lead, v.steps, v.field = "pikachu", [], None
v.owner = Obj(id=902)
log = []
v.pay_victory(log)
assert v.won and v.rated and log[0] == f"You defeated {T[5]['bot']}!"
assert "rating:" in log[1] and "bot" not in " ".join(log).lower()                # nothing says it's a bot
assert RB.memory(5)["L:garchomp|pikachu"] == (1, -1.0)                       # its lead lost there: it remembers
before = RK.get_rating(902)["rating"]
v.rate(False, [])                                                              # already rated: nothing changes
assert RK.get_rating(902)["rating"] == before
from pokebot.activity_scene import _trainers
assert _trainers(v, 902, "player")["foe"] == f"/api/trainer/{T[5]['avatar']}.png"   # the battle shows its sprite

# ---- learning: running averages (recent lessons keep counting: MIN_RATE) ----
RB.learn(7, [("L:a", 1.0), ("L:a", 0.0), ("L:b", 1.0)])
mem = RB.memory(7)
assert mem["L:a"] == (2, 0.5) and mem["L:b"] == (1, 1.0)
RB.learn(7, [("x", 1.0)] * 100 + [("x", 0.0)])
assert RB.memory(7)["x"][1] <= 1 - RB.MIN_RATE + 1e-9                          # the 101st lesson still moved it
# ---- scouting reports ----
RB.observe(902, ["lead:pikachu", "lead:pikachu", "mv:pikachu|gengar|thunderbolt"])
assert RB.report(902) == {"lead:pikachu": 2, "mv:pikachu|gengar|thunderbolt": 1}
assert "pikachu x2" in "\n".join(RB.scout_lines(902)) and RB.scout_lines(1) == ["No scouting report."]

# ---- the brain: a full battle between two bots, with lessons and what each was seen doing ----
from pokebot import bot_brain as BB
from pokebot.builder import build_pokemon
def mon(n): return run(build_pokemon(n, level=100))
def teams2(): return [mon("pikachu"), mon("hariyama"), mon("gengar")], [mon("hariyama"), mon("alakazam"), mon("pikachu")]
a_team, b_team = teams2()
res = BB.play(a_team, b_team, {}, {}, rng=random.Random(2), samples=1)
assert res["result"] in ("a", "b") and res["turns"] >= 1
keys = [k for k, _ in res["lessons"]["a"]]
assert any(k.startswith("m:") for k in keys) and any("#" in k for k in keys)      # matchup + situation keys
assert any(k.startswith("L:") and "|" in k for k in keys) and res["seen"]["a"][0].startswith("lead:")
won = res["result"]
assert dict(res["lessons"][won])[f"L:{res['lead_' + won]}"] == 1.0
# credit: the result counts more for the last decisions than the first
ls = BB.lessons_from([(("k1",), 0.0), (("k2",), 0.0)], 0.0, True)
assert ls[1][1] > ls[0][1] > 0
# mirror: a bot on the "player" side picks among its own Pokemon's moves and switches
f = __import__("pokebot.engine.ai", fromlist=["new_field"]).new_field
a_team, b_team = teams2()
for p in a_team: p["side"] = "player"
for p in b_team: p["side"] = "opp"
field = f(a_team, b_team[0]); field["parties"]["opp"] = b_team; field["trainer"] = True
act, k = BB.decide(field, "player", samples=1)
assert act and (act["kind"] == "switch" and 1 <= act["idx"] < 3 or act["move"] in a_team[0]["moves"]), act
assert k[0].startswith(("m:pikachu|hariyama", "s:pikachu|hariyama"))
assert field["active"]["player"] is a_team[0] and a_team[0]["side"] == "player"   # the real battle wasn't touched
# a learned value steers the decision
best = {}
for m in a_team[0]["moves"]:
    best[BB.action_keys(a_team[0], b_team[0], {"kind": "move", "move": m}, a_team)[0]] = (50, -3.0)
good = next(m for m in a_team[0]["moves"] if m["slug"] == "tackle")
best[BB.action_keys(a_team[0], b_team[0], {"kind": "move", "move": good}, a_team)[0]] = (50, 3.0)
act, _ = BB.decide(field, "player", mem=best, samples=1, allow_switch=False)
assert act["move"]["slug"] == "tackle", act
# leads: what it learned against the rival's likely lead
lead_mem = {f"L:hariyama|{BB.sp(b_team[0])}": (20, 1.0), f"L:pikachu|{BB.sp(b_team[0])}": (20, -1.0)}
assert BB.choose_lead(a_team, b_team, lead_mem, {"hariyama": 5}) == 1
# the league plays with the brain (in a thread here: no worker process in the tests)
assert not RB.USE_WORKER
# the pre-season training (bot_seed.json) loads once, never over what was learned live
import json as _json, tempfile as _tf
seed_path = os.path.join(_tf.gettempdir(), "test_bot_seed.json")
RB.learn(3, [("m:a|b|c", 0.9)])
_json.dump({"version": 5, "memory": {T[3]["bot"]: {"m:a|b|c": [9, -1.0], "m:a|b|d": [4, 0.5]}},
            "scout": {T[3]["bot"]: {"lead:a": 7}}}, open(seed_path, "w"))
assert RB.apply_seed(seed_path) == 1 and RB.memory(3)["m:a|b|c"] == (1, 0.9) and RB.memory(3)["m:a|b|d"] == (4, 0.5)
assert RB.report(RB.bot_id(3))["lead:a"] == 7 and RB.apply_seed(seed_path) == 0          # once per version
print("brain ok")

# ---- results kept for good: !botstats ----
assert any(r["opp_player"] == 902 and r["bot"] == 5 and r["won"] == 0 and r["lead"] == "garchomp" for r in RB.results())
for k in range(6):                                                              # bot 0 beats bot 1 five times of six
    RB.log_result(0, k < 5, opp_bot=1, turns=20, lead="x", opp_lead="y")
    RB.log_result(1, k >= 5, opp_bot=0, turns=20, lead="y", opp_lead="x")
over = "\n".join(RB.stats_overview(min_games=5))
assert "Best" in over and T[0]["bot"] in over and "Pokemon" in over
one = "\n".join(RB.stats_for(T[0]["bot"]))
assert "Against bots: " in one and f"{T[1]['bot']} 83% (5-1)" in one and "Leads: x" in one, one
assert RB.stats_for("nobody") == ["No bot called nobody."]
import pokebot.point_zero as PZ
assert "bot_results" not in PZ.WIPED and "bot_memory" not in PZ.WIPED          # they survive point zero

# ---- availability: a bot in a battle isn't offered to anyone, and bots only meet free bots ----
RB.BUSY.clear(); RB.BUSY.add(2)
assert 2 not in RB.candidates(1000, random.Random(1))
RB.BUSY.update(range(len(T)))
assert RB.candidates(1000) == [] and run(RB.bot_vs_bot()) is None and run(RB.build_bot_team(1000)) == (None, None)
RB.BUSY.clear()
pair = []
async def fake_play(i, j, rng):
    pair.append((i, j)); assert {i, j} <= RB.BUSY
    return {"i": i, "j": j, "result": "a", "lessons_a": [("L:x", 1.0)], "lessons_b": [], "lead_a": "x", "lead_b": "y",
            "seen_a": ["lead:x"], "seen_b": ["lead:y"], "turns": 12}
RB._play_bots = fake_play
t0 = time.time()
m = run(RB.bot_vs_bot(random.Random(3)))
i, j = pair[0]
assert m and i != j and {i, j} <= RB.BUSY and RB.PENDING == [m]               # simulated, but "still fighting"
assert t0 + RB.BATTLE_SPAN[0] <= m["ends"] <= t0 + RB.BATTLE_SPAN[1] + 1
assert RB.settle_bot_battles(now=m["ends"] - 1) == [] and {i, j} <= RB.BUSY   # not over yet: nothing counts
before = RK.get_rating(RB.bot_id(i))["rating"]
assert RB.settle_bot_battles(now=m["ends"]) == [m] and not RB.BUSY and not RB.PENDING
assert RK.get_rating(RB.bot_id(i))["rating"] > before and RB.memory(i)["L:x"] == (1, 1.0)   # it counts when it "ends"
assert RB.report(RB.bot_id(i))["lead:x"] == 1 and RB.report(RB.bot_id(j))["lead:y"] == 1
assert {i, j}.isdisjoint(RB.BUSY)                                               # free: they queue again at once

# ---- the league: every free bot queues at once (up to MAX_NEW a tick), RESERVE stay free for players ----
pair.clear()
assert run(RB.league_tick(random.Random(4))) == RB.MAX_NEW and len(RB.PENDING) == RB.MAX_NEW
for _ in range(20):
    run(RB.league_tick(random.Random(5)))
free = [k for k in range(len(T)) if k not in RB.BUSY]
assert RB.RESERVE <= len(free) < RB.RESERVE + 2                                  # all the others are fighting
assert RB.candidates(1000) and set(RB.candidates(1000)) == set(free)              # players meet the free ones
# the league settles in a thread (the database writes never hold up the event loop / Discord's heartbeat)
import threading
seen_threads = []
_orig_record = RB._record_finished
RB._record_finished = lambda done, now: (seen_threads.append(threading.current_thread() is threading.main_thread()), _orig_record(done, now))[1]
first = min(m["ends"] for m in RB.PENDING)
assert run(RB.settle_bot_battles_async(now=first)) and seen_threads == [False]
assert run(RB.settle_bot_battles_async(now=0)) == [] and seen_threads == [False]          # nothing due: no thread
RB._record_finished = _orig_record
far = max(m["ends"] for m in RB.PENDING)
RB.settle_bot_battles(now=far)
assert not RB.PENDING and not RB.BUSY

# ---- team preview against a bot: the player picks the lead, like against a trainer ----
from pokebot.views import ranked_bot_battle as RBV
class _Owner: id, name, display_name = 903, "p", "p"
sent = []
async def _fake_send(self, ctx): sent.append(self)
RBV.RankedBotBattleView.send_initial = _fake_send
party = [mon("pikachu"), mon("hariyama"), mon("gengar")]
bot_team = [mon("hariyama"), mon("pikachu")]
bot_team[0]["ability"] = "Intimidate"
pv = RBV.BotLeadPreview(_Owner(), party, bot_team, 3, None)
assert 3 in RB.BUSY
opts = pv.make_view().children[0].options
assert [o.value for o in opts] == ["0", "1", "2"] and "Gengar" in opts[2].label
run(pv.begin(2))
assert sent and sent[0].party[0]["species"].lower() == "gengar" and sent[0].player is sent[0].party[0], sent[0].party[0]["species"]
# the leads' entry abilities run at the start (they used to be skipped: no Intimidate, no Born to Rule aura)
assert any("Intimidate" in line for line in sent[0].log), sent[0].log
run(pv.begin(0)); assert len(sent) == 1                                          # only once (a late click / the timeout)
sent[0].finish() if hasattr(sent[0], "finish") else None
print("RANKED BOT TESTS PASSED")
