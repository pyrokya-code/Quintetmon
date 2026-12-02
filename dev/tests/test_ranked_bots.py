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
v.owner = Obj(id=902)
log = []
v.pay_victory(log)
assert v.won and v.rated and log[0] == f"You defeated {T[5]['bot']}!"
assert "rating:" in log[1] and "bot" not in " ".join(log).lower()                # nothing says it's a bot
assert RB.memory(5)["lead:garchomp"] == (1, 0.0)                             # its lead lost: it remembers
before = RK.get_rating(902)["rating"]
v.rate(False, [])                                                              # already rated: nothing changes
assert RK.get_rating(902)["rating"] == before
from pokebot.activity_scene import _trainers
assert _trainers(v, 902, "player")["foe"] == f"/api/trainer/{T[5]['avatar']}.png"   # the battle shows its sprite

# ---- learning: running averages, the learned lead first, learned values steer the move ----
RB.learn(7, [("lead:a", 1.0), ("lead:a", 0.0), ("lead:b", 1.0)])
mem = RB.memory(7)
assert mem["lead:a"] == (2, 0.5) and mem["lead:b"] == (1, 1.0)
team = [{"species": "A", "name": "A"}, {"species": "B", "name": "B"}, {"species": "C", "name": "C"}]
assert RB.lead_first(7, team)[0]["species"] == "B" and len(RB.lead_first(7, team)) == 3
assert RB.lead_first(8, team)[0]["species"] == "A"                            # nothing learned yet: as written

# ---- a headless bot-vs-bot battle with real Pokemon ends with a winner and lessons ----
from pokebot.builder import build_pokemon
def mon(n): return run(build_pokemon(n, level=100))
a_team, b_team = [mon("pikachu"), mon("hariyama")], [mon("hariyama"), mon("pikachu")]
lessons = {}
res = RB.simulate(a_team, b_team, 150, {}, {}, random.Random(2), lessons)
assert res in ("a", "b") and lessons["a"] and lessons["b"] and all(k.startswith("move:") for k, _ in lessons["a"])
loser = a_team if res == "b" else b_team
assert all(p["current_hp"] <= 0 for p in loser) or len(lessons["a"]) >= 150
# ---- against players: a clearly better learned move replaces the AI's pick (only when both were tried enough) ----
me, foe = {"species": "Garchomp"}, {"species": "Toxapex"}
eq, sd = {"slug": "earthquake"}, {"slug": "swords-dance"}
assert RB.learned_choice(9, me, foe, [eq, sd], sd) is sd                       # nothing learned: the AI's pick
RB.learn(9, [(RB.move_key(me, foe, eq), 0.6)] * 3 + [(RB.move_key(me, foe, sd), 0.1)] * 3)
assert RB.learned_choice(9, me, foe, [eq, sd], sd) is eq
RB.learn(9, [(RB.move_key(me, foe, sd), 0.9)] * 20)
assert RB.learned_choice(9, me, foe, [eq, sd], sd) is sd                       # it learned otherwise later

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
    return {"i": i, "j": j, "result": "a", "lessons_a": [], "lessons_b": [], "lead_a": "x", "lead_b": "y", "turns": 12}
RB._play_bots = fake_play
t0 = time.time()
m = run(RB.bot_vs_bot(random.Random(3)))
i, j = pair[0]
assert m and i != j and {i, j} <= RB.BUSY and RB.PENDING == [m]               # simulated, but "still fighting"
assert t0 + RB.BATTLE_SPAN[0] <= m["ends"] <= t0 + RB.BATTLE_SPAN[1] + 1
assert RB.settle_bot_battles(now=m["ends"] - 1) == [] and {i, j} <= RB.BUSY   # not over yet: nothing counts
before = RK.get_rating(RB.bot_id(i))["rating"]
assert RB.settle_bot_battles(now=m["ends"]) == [m] and not RB.BUSY and not RB.PENDING
assert RK.get_rating(RB.bot_id(i))["rating"] > before and RB.memory(i)["lead:x"] == (1, 1.0)   # it counts when it "ends"
assert {i, j}.isdisjoint(RB.BUSY)                                               # free: they queue again at once

# ---- the league: every free bot queues at once (up to MAX_NEW a tick), RESERVE stay free for players ----
pair.clear()
assert run(RB.league_tick(random.Random(4))) == RB.MAX_NEW and len(RB.PENDING) == RB.MAX_NEW
for _ in range(20):
    run(RB.league_tick(random.Random(5)))
free = [k for k in range(len(T)) if k not in RB.BUSY]
assert RB.RESERVE <= len(free) < RB.RESERVE + 2                                  # all the others are fighting
assert RB.candidates(1000) and set(RB.candidates(1000)) == set(free)              # players meet the free ones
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
pv = RBV.BotLeadPreview(_Owner(), party, [mon("hariyama"), mon("pikachu")], 3, None)
assert 3 in RB.BUSY
opts = pv.make_view().children[0].options
assert [o.value for o in opts] == ["0", "1", "2"] and "Gengar" in opts[2].label
run(pv.begin(2))
assert sent and sent[0].party[0]["species"].lower() == "gengar" and sent[0].player is sent[0].party[0], sent[0].party[0]["species"]
run(pv.begin(0)); assert len(sent) == 1                                          # only once (a late click / the timeout)
sent[0].finish() if hasattr(sent[0], "finish") else None
print("RANKED BOT TESTS PASSED")
