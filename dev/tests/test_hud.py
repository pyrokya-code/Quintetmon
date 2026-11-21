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
                     "sticky-web": True, "safeguard": 3}) == ["Reflect (4)", "Tailwind (2)", "Safeguard (3)"]   # hazards: drawn
foe["substitute"] = 30; assert "Substitute" not in [t for t, _ in R.battle_tags(foe)]; foe["substitute"] = 0
f = new_field([me], foe); f.update(weather="rain", weather_turns=3, trick_room=2, gravity=4)
assert R.field_lines(f) == ["Rain (3)", "Trick Room (2)", "Gravity (4)"]
print("text ok")

# the rival's ability is hidden until it activates (any battle)
pf = new_field_pvp([me], [foe])
assert field_for(pf, "player")["hide_foe"] and field_for(pf, "opp")["hide_foe"]
draw = R.ImageDraw.Draw(Image.new("RGBA", (10, 10)), "RGBA")
assert R.box_layout(draw, R.StatBox(foe, False, ability=True))[0] == R.box_layout(draw, R.StatBox(foe, False))[0] + 16
# the rival's ability shows only once the battle log names it (it activated), and stays shown
lbl, abl = foe["label"], foe["ability"]
R.reveal_abilities([foe], [f"{lbl} used Tackle!", "It's super effective!"])
assert not foe.get("ability_revealed")
R.reveal_abilities([foe], [f"{lbl}'s {abl} activated!"])
assert foe["ability_revealed"]
R.reveal_abilities([foe], [])
assert foe["ability_revealed"]
# its held item shows the same way: once a line names it, until it holds another one
holder = {"label": "Snorlax", "ability": "Thick Fat", "held_item": "leftovers"}
R.reveal_abilities([holder], ["Snorlax used Body Slam for 40% DMG!"]); assert not holder.get("item_revealed")
R.reveal_abilities([holder], ["Snorlax's Leftovers restored HP! (+6% HP)"]); assert holder["item_revealed"] == "leftovers"
orb = {"label": "Pikachu", "ability": "Static", "held_item": "life-orb"}
R.reveal_abilities([orb], ["Pikachu is hurt by its Life Orb! (-10% HP)"]); assert orb["item_revealed"] == "life-orb"
orb["held_item"] = "choice-scarf"                                                  # (Trick) a new item: hidden again
R.reveal_abilities([orb], []); assert orb["item_revealed"] != orb["held_item"]
R.reveal_abilities([orb], ["Pikachu obtained Choice Scarf."]); assert orb["item_revealed"] == "choice-scarf"
tracer = {"label": "Gardevoir", "ability": "Static"}
R.reveal_abilities([tracer], ["Gardevoir traced Pikachu's Static!"])
assert tracer.get("ability_revealed")
print("visibility ok")

# a Hidden Ability is marked "(HA)" in the box, while it is still the Pokemon's own one
def box_texts(poke, **kw):
    img = Image.new("RGBA", (400, 300)); d = R.ImageDraw.Draw(img, "RGBA"); said = []
    real = d.text
    d.text = lambda xy, text, *a, **k: (said.append(text), real(xy, text, *a, **k))[1]
    box = R.StatBox(poke, **kw); R.draw_statbox(d, 0, 0, box, R.box_layout(d, box))
    return said
ha = run(build_pokemon("pikachu", level=50, ability="Lightning Rod", is_hidden_ability=True))
assert any(t.startswith("Lightning Rod (HA)") for t in box_texts(ha, details=True)), box_texts(ha, details=True)
assert any(t == "Lightning Rod (HA)" for t in box_texts(ha, details=False, ability=True))       # the rival's too
ha["ability"] = "Static"                                                          # e.g. after Skill Swap / Trace
assert not any("(HA)" in t for t in box_texts(ha, details=True))
plain = run(build_pokemon("pikachu", level=50, ability="Static", is_hidden_ability=False))
assert not any("(HA)" in t for t in box_texts(plain, details=True))
print("hidden ability ok")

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
for want in ("Rain (3) · Trick Room (2) · Gravity (4)", "Reflect (4) · Tailwind (2)", "Tera Fire", "+2 Atk", "-1 Spe", "Confused", "%"):
    assert want in text, (want, drawn)
assert "Stealth Rock" not in text and "Spikes" not in text
assert "MOVES FIRST" not in text
assert item_name("light-ball") == "Light Ball" and item_name("leftovers") == "Leftovers"
print("HUD TESTS PASSED")

# ---- field graphics: hazards on the ground, screens in front, the Substitute doll instead of the Pokemon ----
from pokebot import field_art as A
used = []
for name in ("rock", "caltrop", "web", "screen", "substitute"):
    real = getattr(A, name)
    def make_spy(real=real, name=name):
        def spy_art(*a, **k):
            used.append(name); return real(*a, **k)
        return spy_art
    setattr(A, name, make_spy())
f = new_field([me], foe)
f["sides"]["opp"].update(**{"stealth-rock": True, "spikes": 2, "toxic-spikes": 1, "light-screen": 3})
f["sides"]["player"].update(**{"sticky-web": True, "reflect": 4})
foe["substitute"] = 40
R.render_battle_scene(me, foe, None, None, 0, None, f)
assert used.count("rock") == 3 and used.count("caltrop") == 3 and used.count("web") == 1, used
assert used.count("screen") == 2 and used.count("substitute") == 1, used
for img in (A.rock(1), A.caltrop(), A.web(200, 48), A.screen("reflect", 120, 120), A.substitute(True, 150)):
    assert img.mode == "RGBA" and img.getbbox() is not None
assert A.rock(1) is A.rock(1)                                                         # drawn once, then cached
print("FIELD ART OK")
