"""Trainer names: chosen when registering (the Discord / Google name by default), 3-20 characters, unique (trainers
and ranked bots, any capitalization); changed from Profile once every 30 days."""
import asyncio, time
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import activity_actions as A
from pokebot.ranked_bots import teams

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)
def name_of(uid):
    with db() as c:
        return c.execute("SELECT name FROM trainers WHERE user_id = ?", (uid,)).fetchone()["name"]

# ---- the rules ----
assert A.name_problem("Al") == "Your name must be 3 to 20 characters long."
assert A.name_problem("x" * 21) == "Your name must be 3 to 20 characters long."
assert A.name_problem("Ash<script>") == "Use only letters, numbers, spaces and . _ - in your name."
assert A.name_problem("Ñandú Rojo") is None and A.name_problem("ash.ketchum_99") is None
assert A.name_problem(teams()[0]["bot"].upper()) == "That name is already taken. Try another one."   # a bot's
print("rules ok")

# ---- registering with a chosen name (or the account's name), never a taken one ----
status, msgs = run(A.register(801, "DiscordName", "en", "  Ash   Ketchum "))
assert status == 200 and name_of(801) == "Ash Ketchum"
status, msgs = run(A.register(802, "Other", "en", "ash ketchum"))
assert status == 400 and msgs == ["That name is already taken. Try another one."]
status, msgs = run(A.register(802, "Misty", "en"))                              # nothing chosen: the account's name
assert status == 200 and name_of(802) == "Misty"
print("register ok")

# ---- changing it: once every 30 days; the wait survives point zero (a user setting) ----
now = int(time.time())
assert A.rename_ready_at(801) == 0
assert A.rename(801, "Ash Ketchum", "en", now)[1] == ["That's already your name."]
assert A.rename(801, "Misty", "en", now)[1] == ["That name is already taken. Try another one."]
assert A.rename(801, "Red", "en", now) == (200, ["Your name is now Red!"]) and name_of(801) == "Red"
assert A.rename_ready_at(801) == now + A.RENAME_EVERY
assert A.rename(801, "Blue", "en", now + 86400)[1] == ["You can change your name again in 29 day(s)."]
assert A.rename(801, "Blue", "en", now + A.RENAME_EVERY)[0] == 200 and name_of(801) == "Blue"
assert A.rename(999, "Gary", "en", now)[1] == ["You are not registered yet."]
from pokebot.i18n import tr
assert tr("You can change your name again in 29 day(s).", "es") == "Vas a poder cambiar tu nombre de nuevo en 29 día(s)."
print("TRAINER NAME TESTS PASSED")
