"""The battle scene (rendering.py), Showdown style: small status boxes with tags (Tera, status, stat changes, effects),
each side's screens and hazards as text, the field as one line, the rival's ability only outside trainer battles, no
'moves first' hint, and a scene that renders with everything at once."""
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

me, foe = run(build_pokemon("pikachu", level=50)), run(build_pokemon("hariyama", level=50))
assert not hasattr(R, "moves_first")                                                  # the rival's Speed stays hidden

me.update(status="brn", confused=2, terastallized=True, tera_type="Fire"); me["stat_stages"].update(atk=2, spe=-1)
assert [t for t, _ in R.battle_tags(me)] == ["Tera Fire", "BRN", "+2 Atk", "-1 Spe", "Confused"]
assert R.side_lines({"reflect": 4, "tailwind": 2, "stealth-rock": True, "spikes": 2, "toxic-spikes": 1, "light-screen": 0,
                     "sticky-web": True}) == ["Reflect (4)", "Tailwind (2)", "Stealth Rock", "Spikes x2", "Toxic Spikes",
                                              "Sticky Web"]
f = new_field([me], foe); f.update(weather="rain", weather_turns=3, trick_room=2, gravity=4)
assert R.field_lines(f) == ["Rain (3)", "Trick Room (2)", "Gravity (4)"]
print("text ok")

# trainer battles hide the rival's ability; wild / boss / gym show it
pf = new_field_pvp([me], [foe])
assert field_for(pf, "player")["hide_foe"] and field_for(pf, "opp")["hide_foe"]
draw = R.ImageDraw.Draw(Image.new("RGBA", (10, 10)), "RGBA")
assert R.box_layout(draw, R.StatBox(foe, False, ability=True))[0] == R.box_layout(draw, R.StatBox(foe, False))[0] + 16
print("visibility ok")

# everything at once: it renders and every piece of text is drawn
f = new_field([me, run(build_pokemon("gengar", level=50))], foe)
f["parties"]["opp"] = [foe, run(build_pokemon("alakazam", level=50))]
f.update(weather="rain", weather_turns=3, trick_room=2, gravity=4)
f["sides"]["player"].update(reflect=4, tailwind=2); f["sides"]["opp"].update(**{"stealth-rock": True, "spikes": 2})
drawn = []
real_text = R.ImageDraw.ImageDraw.text
def spy(self, xy, text, *a, **k):
    drawn.append(text); return real_text(self, xy, text, *a, **k)
R.ImageDraw.ImageDraw.text = spy
buf, ext = R.render_battle_scene(me, foe, None, None, 0, 0.5, f)
R.ImageDraw.ImageDraw.text = real_text
assert ext == "png" and Image.open(io.BytesIO(buf.getvalue())).size == (R.W, R.H)
text = "\n".join(drawn)
for want in ("Rain (3) · Trick Room (2) · Gravity (4)", "Reflect (4) · Tailwind (2)", "Stealth Rock · Spikes x2",
             "Tera Fire", "+2 Atk", "-1 Spe", "Confused", "%"):
    assert want in text, (want, drawn)
assert "MOVES FIRST" not in text
assert item_name("light-ball") == "Light Ball" and item_name("leftovers") == "Leftovers"
print("HUD TESTS PASSED")
