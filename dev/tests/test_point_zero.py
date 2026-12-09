"""Point zero (2026-12-07 00:00 Argentina): the wipe (friends and settings stay), its backup, and the 12-hour windows."""
import os
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import point_zero as PZ, schedule as S
from pokebot import raids as RD, legendary as LG

R = S.SWITCH_AT
# ---- the windows: 3 h before Dec 3 (SWITCH_AT), 12 h after at fixed Argentina times ----
assert RD.raid_window(R - 1) == LG.legend_window(R - 1) == int((R - 1) // 10800)
assert LG.legend_window_end(LG.legend_window(R - 1)) == R
lw = LG.legend_window(R)
assert S.start("legend", lw) == R - 2 * 3600 and LG.legend_window_end(lw) == R + 10 * 3600     # 22:00 -> 10:00 ART
rw = RD.raid_window(R + 4 * 3600)                                                                 # 04:00 ART
assert S.start("raid", rw) == R + 4 * 3600 and RD.window_end(rw) == R + 16 * 3600                 # -> 16:00 ART
assert RD.is_open(R + 4 * 3600 + 11 * 3600) and not RD.is_open(R + 4 * 3600 + 11 * 3600 + 55 * 60)   # closes 10 min before
assert RD.closes_at(R + 5 * 3600) == R + 16 * 3600 - 600
assert S.hours(R - 1) == 3 and S.hours(R) == 12
assert LG.legend_window(R + 13 * 3600) == lw + 1 and lw > S.NEW_BASE
print("windows ok")
R = S.RESET_AT

# ---- the wipe ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (701, 'Uno', 5000), (702, 'Dos', 10)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (701, 1, 25, 'Pikachu', 5, 1, '{}', '{}', '[]')")
    c.execute("INSERT INTO items (user_id, item_slug, quantity) VALUES (701, 'poke-ball', 10)")
    c.execute("INSERT INTO friends (user_id, friend_id, status, since) VALUES (701, 702, 'friends', 1), (702, 701, 'friends', 1)")
    c.execute("INSERT INTO user_settings (user_id, key, value) VALUES (701, 'sprites', 'gen5'), (701, 'assistant_day', '2026-12-06|5')")
    c.execute("INSERT INTO pass_progress (user_id, season, xp) VALUES (701, 'argentina', 300)")
    c.execute("INSERT INTO market_meta (key, value) VALUES ('lottery_pool', 9999) ON CONFLICT(key) DO UPDATE SET value = 9999")
# what came after point zero was planned: the casino bank, titles (the one shown), title counters, Windows alerts
from pokebot import casino as CZ, push as PU, titles as TT
CZ.bank_info()
with db() as c:
    c.execute("UPDATE casino SET bank = 1500000, debt = 0")
    c.execute("INSERT INTO user_settings (user_id, key, value) VALUES (701, 'title', 'champion'), (702, 'title', 'beta')")
TT.track(701, "casino_game", 5)
PU.queue(701, "old alert", "x")
# the beta's Hall of Fame: saved by the wipe (developers left out), kept after it
from pokebot.config import DEV_IDS
DEV = next(iter(DEV_IDS))
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'TheDev', 99999999)", (DEV,))
    c.execute("INSERT INTO ranked (user_id, rating, peak, wins, losses, draws) VALUES (702, 1600, 1600, 9, 1, 0), (701, 1400, 1450, 2, 3, 0)")
assert PZ.hall() == {}
assert PZ.pending(R - 100) == R
assert PZ.wipe(R - 1) is None                               # not yet
made = []
import pokebot.backup as B
B.make_backup = lambda: (made.append(1) or (b"backup", "x"))
B._db_dir = lambda: os.path.dirname(os.environ.get("POKEMON_DB", "./x.db")) or "."
summary = PZ.wipe(R + 1)
assert made and summary["trainers"] == 3 and summary["pokedex"] == 1 and summary["items"] == 1
assert os.path.exists(os.path.join(B._db_dir(), PZ.BACKUP_NAME))
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM trainers").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM pokedex").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM pass_progress").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM friends").fetchone()[0] == 2                    # friends stay
    keys = {r["key"] for r in c.execute("SELECT key FROM user_settings WHERE user_id = 701")}
    assert keys == {"sprites", "title"}                                                   # settings stay (+ the title shown)
    shown = {r["user_id"]: r["value"] for r in c.execute("SELECT user_id, value FROM user_settings WHERE key = 'title' AND user_id IN (701, 702)")}
    assert shown == {701: "beta", 702: "beta"}                    # a wiped title is taken off; Beta Tester goes on
    assert c.execute("SELECT COUNT(*) FROM title_stats").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM push_inbox").fetchone()[0] == 0
    beta = {r["user_id"] for r in c.execute("SELECT user_id FROM cosmetics WHERE key = 'title:beta'")}
    assert beta == {701, 702, DEV}                # everyone registered before point zero keeps Beta Tester
    assert c.execute("SELECT value FROM market_meta WHERE key = 'lottery_pool'").fetchone()[0] == 0
H = PZ.hall()
assert [(r["name"], r["value"]) for r in H["ranked"]] == [("Dos", 1600), ("Uno", 1400)]
assert [(r["name"], r["value"]) for r in H["coins"]] == [("TheDev", 99999999), ("Uno", 5000), ("Dos", 10)]   # devs too
assert H["dex"][0]["name"] == "Uno" and H["dex"][0]["value"] == 1 and H["pass"][0]["value"] == 300
# a beta hall saved the old way (without developers) is saved again from the copy point zero kept, once
with db() as c:
    c.execute("DELETE FROM hall_of_fame WHERE board = 'coins' AND user_id = ?", (DEV,))
    c.execute("DELETE FROM market_meta WHERE key = ?", (PZ.HALL_DEVS_MARK,))
import gzip, sqlite3, tempfile
_tmp = tempfile.mkdtemp()
_old = sqlite3.connect(os.path.join(_tmp, "old.db"))          # the copy point zero kept (the real one is the whole database)
_old.executescript(f"""CREATE TABLE trainers (user_id INTEGER, name TEXT, coins INTEGER);
    INSERT INTO trainers VALUES (701, 'Uno', 5000), (702, 'Dos', 10), ({DEV}, 'TheDev', 99999999);""")
_old.commit(); _old.close()
with open(os.path.join(_tmp, "old.db"), "rb") as f, open(os.path.join(B._db_dir(), PZ.BACKUP_NAME), "wb") as g:
    g.write(gzip.compress(f.read()))
assert PZ.rebuild_beta_hall() > 0 and PZ.rebuild_beta_hall() is None
assert [r["name"] for r in PZ.hall()["coins"]] == ["TheDev", "Uno", "Dos"]
assert PZ.seasons() == ["beta"]
assert CZ.bank_info()["bank"] == CZ.LOAN and CZ.bank_info()["debt"] == CZ.LOAN        # the casino starts again with its loan
assert PZ.done() and PZ.wipe(R + 5) is None and PZ.pending(R - 100) is None                # once
# after it: the same player registers again (their old name is free again) and starts from scratch
import asyncio
from pokebot import activity_actions as AA
status, msgs = asyncio.new_event_loop().run_until_complete(AA.register(701, "Uno", "en", "Uno"))
assert status == 200, msgs
with db() as c:
    row = c.execute("SELECT name, coins, quintetos FROM trainers WHERE user_id = 701").fetchone()
    G = PZ.BETA_GIFT                                    # a beta tester: the head start, once
    assert row["name"] == "Uno" and row["coins"] == 100 + G["coins"] and row["quintetos"] == G["quintetos"], dict(row)
    assert c.execute("SELECT quantity FROM items WHERE user_id = 701 AND item_slug = 'ultra-ball'").fetchone()[0] == G["ultra-ball"]
    assert PZ.beta_gift(c, 701) is None
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (704, 'Nuevo', 100)")
    assert PZ.beta_gift(c, 704) is None                 # not a beta tester
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = 701").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM friends WHERE user_id = 701").fetchone()[0] == 1     # still friends with Dos
    assert c.execute("SELECT value FROM user_settings WHERE user_id = 701 AND key = 'title'").fetchone()[0] == "beta"
assert any("head start" in m for m in msgs), msgs
# a failed backup wipes nothing
with db() as c:
    c.execute("DELETE FROM market_meta WHERE key = ?", (PZ.MARK,))
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (703, 'Tres', 1)")
def boom(): raise OSError("disk full")
B.make_backup = boom
assert PZ.wipe(R + 10) is None
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM trainers").fetchone()[0] == 3                   # (701 again, 704 and 703)
# the live boards (this season's), developers included
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (?, 'TheDev', 777)", (DEV,))
    c.execute("UPDATE trainers SET coins = 777 WHERE user_id = ?", (DEV,))
live = PZ.current_hall()
assert any(r["user_id"] == DEV and r["value"] == 777 for r in live["coins"]), live
print("leaderboards ok")
# the Pokedex board counts species caught in the Pokedex (released ones too), not the Pokemon stored
with db() as c:
    c.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (801, 'Dex', 0), (802, 'Box', 0)")
    c.executemany("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, ?, ?, 0)",
                  [(801, 1, 1), (801, 4, 1), (801, 7, 1), (801, 10, 0)])          # 3 caught (since released), 1 seen
    c.executemany("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, box_slot, ivs, evs, moves) "
                  "VALUES (?, ?, ?, 'x', 5, ?, '{}', '{}', '[]')",
                  [(801, 9001, 1, 1), (802, 9002, 25, 1), (802, 9003, 25, 2), (802, 9004, 26, 3), (802, 9005, 10100, 4)])
    st = {r["name"]: r["value"] for r in PZ.standings(c)["dex"]}
assert st["Dex"] == 3 and st["Box"] == 2, st      # Box: Pikachu x2 + Raichu = 2 species (the form id is not a species)
from pokebot.dex_registry import caught_species
with db() as c:
    assert caught_species(c, 801) == 3 and caught_species(c, 802) == 2     # the profile's count: the same as the board
print("POINT ZERO TESTS PASSED")
