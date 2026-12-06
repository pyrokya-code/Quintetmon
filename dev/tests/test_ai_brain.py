"""The AI brain: the old ranked bots' memory merged once into ai_brain, and the planner using it."""
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import ai_brain as B

# ---- nothing to merge on a fresh database
assert B.merge_bots_once() is None and B.memory() == {"_loaded": (0, 0.0)}

# ---- an old database: several bots' memories, their scouting, results and ladder rows
with db() as c:
    c.execute("CREATE TABLE bot_memory (bot INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL, value REAL NOT NULL, "
              "PRIMARY KEY (bot, key))")
    c.executemany("INSERT INTO bot_memory VALUES (?, ?, ?, ?)", [
        (0, "m:gengar|snorlax|shadow-ball", 6, 1.0), (1, "m:gengar|snorlax|shadow-ball", 2, -1.0),   # -> 8 tries, 0.5
        (0, "m:gengar|snorlax|hypnosis", 10, -0.4),
        (2, "r:snorlax|gengar", 1, 2.0),                                                            # too few: dropped
        (0, "L:gengar|snorlax", 5, 0.8)])
    c.execute("CREATE TABLE bot_scout (opp INTEGER, key TEXT, n INTEGER)")
    c.execute("CREATE TABLE bot_results (id INTEGER PRIMARY KEY, at INTEGER)")
    c.execute("CREATE TABLE bot_meta (key TEXT PRIMARY KEY, value TEXT)")
    c.execute("INSERT INTO ranked (user_id, rating, peak, wins) VALUES (-3, 1400, 1400, 9), (55, 1100, 1100, 2)")
    c.execute("INSERT INTO ranked_matches (season, user_a, user_b, winner, ended_at) VALUES ('x', 55, -3, -3, 1), ('x', 55, 56, 55, 2)")
assert B.merge_bots_once() == 3
mem = B.memory()
assert mem["m:gengar|snorlax|shadow-ball"] == (8, 0.5) and "r:snorlax|gengar" not in mem and mem["L:gengar|snorlax"] == (5, 0.8)
with db() as c:
    tables = {r["name"] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert not tables & set(B.BOT_TABLES) and "ai_brain" in tables
    assert [r["user_id"] for r in c.execute("SELECT user_id FROM ranked")] == [55]
    assert c.execute("SELECT COUNT(*) AS n FROM ranked_matches").fetchone()["n"] == 1
assert B.merge_bots_once() is None                     # once
print("merge ok")

# ---- the ladder: only trainers
from pokebot import ranked as RK
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name) VALUES (55, 'Ash')")
    c.execute("INSERT INTO ranked (user_id, rating, peak, wins) VALUES (-4, 2000, 2000, 30)")    # a leftover bot row
assert [r["user_id"] for r in RK.leaderboard()] == [55] and RK.position_of(55) == 1
print("ladder ok")

# ---- the planner adds what was learned: Shadow Ball (learned good) over Hypnosis (learned bad)
gengar = {"name": "Gengar", "species": "gengar", "current_hp": 100, "max_hp": 100, "stat_stages": {}}
snorlax = {"name": "Snorlax", "species": "snorlax", "current_hp": 100, "max_hp": 100, "stat_stages": {}}
field = {"active": {"opp": gengar, "player": snorlax}, "parties": {"opp": [gengar], "player": [snorlax]}}
ball = {"kind": "move", "move": {"slug": "shadow-ball"}, "tera": False}
hyp = {"kind": "move", "move": {"slug": "hypnosis"}, "tera": False}
other = {"kind": "move", "move": {"slug": "sludge-bomb"}, "tera": False}
b_ball, b_hyp, b_other = B.action_bonuses(field, [ball, hyp, other])
assert b_ball > 0 > b_hyp and b_other == 0.0, (b_ball, b_hyp, b_other)
assert B.lead_bonus(gengar, [snorlax]) > B.lead_bonus(snorlax, [gengar])
print("AI BRAIN TESTS PASSED")
