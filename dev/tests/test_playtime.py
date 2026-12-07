"""Time played (playtime.py): heartbeats count the time between them (at most a minute each, once however many devices
are open), the time titles unlock by hours, the catalog shows hours, and the dev player list shows each one's time."""
import asyncio
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import playtime as PT, titles as TT

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (901, 'Red', 0), (902, 'Blue', 0)")
t0 = 1_900_000_000
assert PT.played(901) == 0
assert PT.beat(901, t0) == 60                       # the first heartbeat: the minute before it
assert PT.beat(901, t0 + 60) == 60
assert PT.beat(901, t0 + 65) == 5                   # a second device 5 s later: only those 5 s
assert PT.beat(901, t0 + 65) == 0
assert PT.beat(901, t0 + 4000) == 60                # back after a long break: one minute, not the whole gap
assert PT.played(901) == 185
assert PT.hours_text(185) == "3 min" and PT.hours_text(3 * 3600 + 5 * 60) == "3 h 05 min"
print("heartbeats ok")

# ---- the time titles, by hours
assert {"warming-up", "night-owl", "dedicated", "centurion", "timeless", "living-legend"} <= set(TT.TITLES)
assert TT.TITLES["regular"]["category"] == "economy" and TT.TITLES["devoted"]["category"] == "economy"   # untouched
assert "warming-up" not in TT.check(901)
TT.track(901, "played", 3600)
assert "warming-up" in TT.check(901) and "night-owl" not in TT.owned(901)
cat = {x["key"]: x for x in TT.catalog(901, "en")}
assert cat["night-owl"]["goal"] == 10 and cat["night-owl"]["progress"] == 1 and cat["night-owl"]["unit"] == "h"
assert cat["living-legend"]["goal"] == 500 and cat["living-legend"]["tier"] == "legendary"
assert "time" in TT.CATEGORIES
print("titles ok")

# ---- the API and the dev player list
import pokebot.activity_api as API
srv = __import__("pokebot.web", fromlist=["make_app"]).make_app()
assert ("POST", "/api/played") in srv.router.routes
from pokebot.cmds.dev import player_rows
rows = {p["name"]: p for p in player_rows()}
assert rows["Red"]["played"] == PT.played(901) and rows["Blue"]["played"] == 0
print("PLAYTIME TESTS PASSED")
