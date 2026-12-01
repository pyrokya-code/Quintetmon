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
assert len(T) >= 100 and {t["format"] for t in T} >= {"National Dex Ubers", "Anything Goes", "Champions OU",
                                                        "National Dex OU", "National Dex Monotype"}
assert all(t["team"].count("\n\n") == 5 for t in T)                          # six Pokemon each
assert RB.powers_for(900) == (1,) and RB.powers_for(1200) == (1, 2) and RB.powers_for(1400) == (2, 3) and RB.powers_for(1600) == (3,)
assert {T[i]["power"] for i in RB.candidates(1600, random.Random(1))} == {3}
assert {T[i]["power"] for i in RB.candidates(1000, random.Random(1))} == {1}
assert len({t["bot"] for t in T}) == len(T) and RB.bot_name(T[0]) == T[0]["bot"]              # one username each
assert RB.BOT_WAIT == 10
assert RB.bot_of(RB.bot_id(3)) is T[3] and RB.is_bot(-1) and not RB.is_bot(5) and RB.bot_of(7) is None
print("teams ok")

# ---- half Elo, off the ladder ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Ana', 0), (902, 'Leo', 0)")
start = RK.get_rating(901)["rating"]
full = RK.rating_delta(start, RK.get_rating(RB.bot_id(0))["rating"], 1.0, 0)
old, new = RB.record_bot_result(901, 0, True)
assert old == start and new - old == round(full * RB.BOT_ELO) and new > old
assert RK.get_rating(RB.bot_id(0))["rating"] < 1000                          # the bot lost rating too
old2, new2 = RB.record_bot_result(901, 0, False)
assert new2 < old2
row = RK.get_rating(901)
assert row["wins"] == 1 and row["losses"] == 1
with db() as c:
    m = c.execute("SELECT * FROM ranked_matches WHERE user_a = 901 ORDER BY id").fetchall()
assert len(m) == 2 and m[0]["user_b"] == RB.bot_id(0) and m[0]["winner"] == 901 and m[1]["winner"] == RB.bot_id(0)
assert all(r["user_id"] > 0 for r in RK.leaderboard()) and RK.position_of(901) == 1            # bots off the ladder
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
v.bot, v.rated, v.over, v.won, v.lead = 5, False, False, False, "garchomp"
v.owner = Obj(id=902)
log = []
v.pay_victory(log)
assert v.won and v.rated and log[0] == f"You defeated {T[5]['bot']}!"
assert "rating:" in log[1] and "bot" not in " ".join(log).lower()                # nothing says it's a bot
assert RB.memory(5)["lead:garchomp"] == (1, 0.0)                             # its lead lost: it remembers
before = RK.get_rating(902)["rating"]
v.rate(False, [])                                                              # already rated: nothing changes
assert RK.get_rating(902)["rating"] == before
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
print("RANKED BOT TESTS PASSED")
