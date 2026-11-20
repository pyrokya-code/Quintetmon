"""The Activity's developer panel (activity_dev.py): developers only (checked on every request, whatever is sent), a
player picked by name or id acts like a @mention, and the test battle can only be started by a developer."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import activity_dev as D
from pokebot import activity_play as P
from pokebot.config import DEV_IDS

def run(c): return asyncio.new_event_loop().run_until_complete(c)
DEV = next(iter(DEV_IDS))
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Dev', 0)", (DEV,))
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (5, 'Juli', 100)")

assert run(D.run(5, "Juli", "devcoins", "1000", "", "en"))[0] == 403            # not a developer
assert run(P.start(5, "Juli", "devbattle", {"pokemon": "pikachu"}, "en"))[0] == 403
status, msgs = run(D.run(DEV, "Dev", "devcoins", "500", "juli", "en"))           # by name, any case
assert status == 200, msgs
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 5").fetchone()["coins"] == 600
    assert c.execute("SELECT coins FROM trainers WHERE user_id = ?", (DEV,)).fetchone()["coins"] == 0
assert run(D.run(DEV, "Dev", "devcoins", "50", "", "en"))[0] == 200              # empty player: yourself
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = ?", (DEV,)).fetchone()["coins"] == 50
assert run(D.run(DEV, "Dev", "devcoins", "50", "nobody", "en"))[0] == 404
assert run(D.run(DEV, "Dev", "nope", "", "", "en"))[0] == 400
status, msgs = run(D.run(DEV, "Dev", "rankreset", "", "", "en"))
assert status == 200 and msgs[0].startswith("Ranked wiped"), msgs
assert {c["key"] for c in D.commands_json()} >= {"devmon", "spawnboss", "reload", "status", "rankreset"}
print("ACTIVITY DEV TESTS PASSED")
