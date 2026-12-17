"""The Info tab's 'who learns it / who has it' lists, and the donate link in /api/me's data."""
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
import custom_fixture  # noqa: F401  (test-only custom content: the game ships none)
from pokebot.activity_api import who_has
from pokebot.config import DONATE_URL

names = lambda rows: [r["name"] for r in rows]
assert names(who_has("move", "population-bomb"))[:2] == ["Tandemaus", "Maushold"]
assert "Pikachu" in names(who_has("move", "Thunderbolt")) and who_has("move", "no-such-move") == []
lv = who_has("ability", "Liquid Voice")
assert [(r["name"], r["hidden"]) for r in lv[:3]] == [("Popplio", True), ("Brionne", True), ("Primarina", True)]
assert lv[-1]["note"] == "pass" and lv[-1]["species"] == "primarina"
assert who_has("ability", "Zuperbia Blessing")[0]["note"] == "custom"
assert names(who_has("move", "static-lance")) == ["Zuper Ampharos"]
assert who_has("move", "parting-shot")[-1]["species"] == "corviknight"
assert DONATE_URL == "https://paypal.me/Siegleicht"
print("INFO WHO TESTS PASSED")
