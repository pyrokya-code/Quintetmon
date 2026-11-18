"""The battle HUD (rendering.py): who moves first, the side conditions with their turns, what each side may see
(exact HP / ability / item), Gravity among the field labels, and a scene that renders with all of it at once."""
import asyncio, io
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from PIL import Image
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.items import item_name
from pokebot.pvp import field_for, new_field_pvp
from pokebot import rendering as R

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

fast, slow = run(build_pokemon("pikachu", level=50)), run(build_pokemon("hariyama", level=50))
fast["speed"], slow["speed"] = 150, 50
f = new_field([fast], slow)
assert R.moves_first(fast, slow, f) == "player"
f["trick_room"] = 3; assert R.moves_first(fast, slow, f) == "opp"                    # Trick Room flips it
f["trick_room"] = 0; slow["speed"] = 150; assert R.moves_first(fast, slow, f) is None   # speed tie
slow["speed"] = 50; slow["current_hp"] = 0; assert R.moves_first(fast, slow, f) is None
slow["current_hp"] = slow["max_hp"]
print("moves first ok")

assert R.side_chips({"reflect": 4, "tailwind": 2, "stealth-rock": True, "spikes": 2, "toxic-spikes": 1,
                     "light-screen": 0, "sticky-web": True}) == [
    ("REFLECT 4", R.SIDE_CHIP_COLORS["reflect"]), ("TAILWIND 2", R.SIDE_CHIP_COLORS["tailwind"]),
    ("STEALTH ROCK", R.SIDE_CHIP_COLORS["stealth-rock"]), ("SPIKES x2", R.SIDE_CHIP_COLORS["spikes"]),
    ("TOXIC SPIKES", R.SIDE_CHIP_COLORS["toxic-spikes"]), ("STICKY WEB", R.SIDE_CHIP_COLORS["sticky-web"])]
assert R.side_chips({}) == []
print("side chips ok")

# trainer battles hide the rival's ability; wild / boss / gym show it
pf = new_field_pvp([fast], [slow])
assert field_for(pf, "player")["hide_foe"] and field_for(pf, "opp")["hide_foe"]
img = Image.new("RGBA", (10, 10)); draw = R.ImageDraw.Draw(img, "RGBA")
shown = R.hud_metrics(draw, R.HudInfo(slow, False, False, ability=True))[0]
hidden = R.hud_metrics(draw, R.HudInfo(slow, False, False, ability=False))[0]
assert shown == hidden + 18
print("visibility ok")

# everything at once: it renders, and Gravity is among the field labels
f = new_field([fast, run(build_pokemon("gengar", level=50))], slow)
f["parties"]["opp"] = [slow, run(build_pokemon("alakazam", level=50))]
f.update(weather="rain", weather_turns=3, trick_room=2, gravity=4)
f["sides"]["player"].update(reflect=4, tailwind=2); f["sides"]["opp"].update(**{"stealth-rock": True, "spikes": 2})
fast.update(status="brn", confused=2, terastallized=True, tera_type="Fire"); fast["stat_stages"].update(atk=2, spe=-1)
labels = []
real_text = R.ImageDraw.ImageDraw.text
def spy(self, xy, text, *a, **k):
    labels.append(text); return real_text(self, xy, text, *a, **k)
R.ImageDraw.ImageDraw.text = spy
buf, ext = R.render_battle_scene(fast, slow, None, None, 0, 0.5, f)
R.ImageDraw.ImageDraw.text = real_text
assert ext in ("png", "gif") and Image.open(io.BytesIO(buf.getvalue())).size == (R.W, R.H)
for want in ("GRAVITY 4", "TRICK ROOM 2", "REFLECT 4", "TAILWIND 2", "STEALTH ROCK", "SPIKES x2", "MOVES FIRST", "TERA FIRE"):
    assert want in labels, (want, labels)
assert item_name("light-ball") == "Light Ball" and item_name("leftovers") == "Leftovers"
print("HUD TESTS PASSED")
