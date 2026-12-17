"""Titles: tiers, rules that unlock by themselves (counters and the trainer's data), the catalog for the picker."""
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import titles as T
from pokebot.config import DEV_IDS

# every title is well formed
for k, t in T.TITLES.items():
    assert t["tier"] in T.TIERS and t["category"] in T.CATEGORIES and t["name"] and t["name_es"] and t["how"] and t["how_es"], k
    assert t["rule"] is None or (isinstance(t["rule"][1], int) and t["rule"][1] >= 1), k
    assert t["tier"] in ("legendary",) or t["hue"] is not None or t["style"] != t["tier"], k
assert T.TITLES["rock-breaker"]["tier"] == "common" and T.TITLES["indigo-legend"]["tier"] == "legendary"
print("catalog shape ok")

U = 4242
assert U not in DEV_IDS
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Ash', 500)", (U,))
assert T.check(U) == [] and T.owned(U) == []

# counters: battles, catches... (battlepass.event counts them too)
from pokebot import battlepass
for _ in range(25):
    battlepass.event(U, "wild_win")
T.track(U, "catch", 9)
assert set(T.check(U)) == {"rookie"}
T.track(U, "catch")
assert T.check(U) == ["catcher"] and T.check(U) == []                   # once
T.track(U, "not-a-stat", 5)                                              # unknown keys are ignored
with db() as c:
    assert not c.execute("SELECT 1 FROM title_stats WHERE key = 'not-a-stat'").fetchone()

# the trainer's data: badges, coins, friends, ranked peak
from pokebot.gyms import give_badge; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
give_badge(U, "brock")
with db() as c:
    c.execute("UPDATE trainers SET coins = 150000 WHERE user_id = ?", (U,))
    c.execute("INSERT INTO friends (user_id, friend_id, status, since) VALUES (?, 1, 'friends', 0)", (U,))
got = set(T.check(U))
assert got == {"rock-breaker", "saver", "friendly"}, got
for k in ("misty", "lt-surge", "erika"):
    give_badge(U, k)
assert T.check(U) == ["badge-collector"]

# hooks: a gym rematch, the Champion's rematch run, ranked wins, a hatched shiny 6IV baby
T.track(U, "champion_rematch")
T.track(U, "hatch"), T.track(U, "hatch_shiny"), T.track(U, "hatch_6iv")
assert set(T.check(U)) == {"indigo-legend", "egg-sitter", "golden-hatch", "perfectionist"}
from pokebot import ranked
ranked.ensure_season()
with db() as c:
    c.execute("INSERT OR IGNORE INTO ranked (user_id) VALUES (?)", (U,))
    c.execute("INSERT OR IGNORE INTO ranked (user_id) VALUES (?)", (U + 1,))
ranked.record_result(U, U + 1, U)
assert "contender" in T.check(U)

# the catalog: owned or locked, the rule's progress, the reader's language
cat = {x["key"]: x for x in T.catalog(U, "es")}
assert cat["rock-breaker"]["owned"] and not cat["kanto-ace"]["owned"]
assert cat["kanto-ace"]["progress"] == 4 and cat["kanto-ace"]["goal"] == 8 and cat["kanto-ace"]["how"].startswith("Ganar las 8")
assert cat["route-ranger"]["progress"] == 25 and cat["beta"]["goal"] is None and cat["beta"]["owned"] is False
assert T.catalog(U, "en")[2]["how"] and set(T.shown("rookie")) >= {"name", "name_es", "tier", "hue", "style", "icon"}
assert T.choose(U, "kanto-ace") and T.choose(U, "rookie") is None and T.badge(U)["key"] == "rookie"

# point zero wipes the counters too
from pokebot import point_zero
assert "title_stats" in point_zero.WIPED
print("TITLES TESTS PASSED")

# ---- region Pokedex titles and the mythical ones --------------------------------------------------------------------
from pokebot.route_data import REGION_ROUTES
assert all(f"dex-{k}" in T.TITLES and T.TITLES[f"dex-{k}"]["rule"] == (f"dex:{k}", hi - lo + 1) for k, _l, lo, hi in REGION_ROUTES)
myth = [k for k, t in T.TITLES.items() if t["tier"] == "mythical"]
assert len(myth) >= 6 and all(T.TITLES[k]["category"] == "mythical" and T.TITLES[k]["rule"] for k in myth), myth
assert T.TITLES["pokemon-master"]["rule"] == ("species", 1025) and "arceus-chosen" not in T.EARNABLE
assert not set(myth) & set(T.EARNABLE) and T.TITLES["arceus-chosen"]["rule"][1] == len(T.EARNABLE)
V = 5151
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Red', 0)", (V,))
    c.executemany("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, ?, 1, 0)",
                  [(V, i) for i in range(1, 151)])                       # Kanto but Mew
assert "dex-kanto" not in T.check(V)                                # (Researcher: 50 species)
cat = {x["key"]: x for x in T.catalog(V)}
assert cat["dex-kanto"]["progress"] == 150 and cat["dex-kanto"]["goal"] == 151
assert cat["pantheon"]["progress"] == 4                                  # the birds and Mewtwo
with db() as c:
    c.execute("INSERT INTO dex_entries (user_id, pokemon_id, caught, shiny) VALUES (?, 151, 1, 0)", (V,))
assert set(T.check(V)) == {"dex-kanto", "professor"}
with db() as c:                                                          # the whole National Dex, every species shiny (lucky ones)
    c.executemany("INSERT OR REPLACE INTO dex_entries (user_id, pokemon_id, caught, shiny, lucky_shiny) VALUES (?, ?, 1, 1, 1)",
                  [(V, i) for i in range(1, 1026)])
got = set(T.check(V))
assert {"pokemon-master", "pantheon", "prismatic", "dex-paldea", "living-dex"} <= got, got
assert "arceus-chosen" not in got and "dex-kanto" not in got
with db() as c:                                                          # every other earnable title but one
    for k in T.EARNABLE[:-1]:
        T.give(c, V, k, show=False)
assert "arceus-chosen" not in T.check(V)
with db() as c:
    c.execute("DELETE FROM cosmetics WHERE user_id = ? AND key = ?", (V, f"title:{T.EARNABLE[-1]}"))
key, goal = T.EARNABLE[-1], T.TITLES[T.EARNABLE[-1]]["rule"]
with db() as c:                                                          # the last one unlocked by its rule: both at once
    c.execute("INSERT OR REPLACE INTO title_stats (user_id, key, n) VALUES (?, ?, ?)", (V, goal[0], goal[1]))
got = T.check(V)
assert key in got and "arceus-chosen" in got, (key, goal, got)
print("region and mythical titles ok")
