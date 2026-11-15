"""!help / !ayuda: Spanish readers get Spanish descriptions and Spanish command names."""
from fakes import *  # noqa: F401,F403  (sets up the stubs and a temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.helpcmd import display_name, short_text

box, release, evs = bot.get_command("box"), bot.get_command("release"), bot.get_command("evs")

# English stays as it was
assert display_name(box, "en") == "box"
assert short_text(box, bot, "!", "en").startswith("Browse your Storage Box: `!box")

# Spanish: Spanish alias as the name, and inside the examples
assert display_name(box, "es") == "caja" and display_name(release, "es") == "liberar"
assert display_name(evs, "es") == "evs"                         # the first "alias" may be the English name itself
text = short_text(box, bot, "!", "es")
assert text.startswith("Explora tu Caja: `!caja") and "`!box" not in text, text
assert "`!idioma es`" in short_text(bot.get_command("language"), bot, "!", "es")
print("HELP TESTS PASSED")
