"""Pokemon Champions balance patch (Dec 2, 2026): moves, abilities and new learnable moves."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.damage import calc_damage
from pokebot.engine.status_moves import _sub_blocks
from pokebot import api
import random

init_db()
def run(c): return asyncio.new_event_loop().run_until_complete(c)

# moves: accuracy and Rock Slide's flinch
for slug in ("screech", "metal-sound", "steel-wing", "frost-breath"):
    assert api._with_fixes(slug, {"accuracy": 85})["accuracy"] == 100, slug
rs = api._with_fixes("rock-slide", {"accuracy": 90, "flinch_chance": 30})
assert rs["accuracy"] == 95 and rs["flinch_chance"] == 20, rs

# Toxic Boost: x2 while poisoned
a, b = run(build_pokemon("hariyama", level=50)), run(build_pokemon("pikachu", level=50))
f = new_field([a], b)
mv = {"name": "Tackle", "slug": "tackle", "power": 80, "type": "Normal", "damage_class": "physical",
      "category": "physical", "accuracy": 100}
def hit(ability, status):
    a["ability"], a["status"] = ability, status
    random.seed(3)
    return calc_damage(a, b, dict(mv), field=f)[0]
plain, boosted = hit("Toxic Boost", None), hit("Toxic Boost", "psn")
assert 1.9 < boosted / plain <= 2.05, (plain, boosted)
assert hit("Guts", "psn") / plain < 1.6                       # Guts stays x1.5

# Flash Fire: the boost is kept after the ability changes (Mega Evolution)
fire = {**mv, "name": "Flame", "slug": "flame", "type": "Fire"}
a["status"], a["ability"], a["flash_fire"] = None, "Flash Fire", False
random.seed(3); base = calc_damage(a, b, dict(fire), field=f)[0]
a["flash_fire"], a["ability"] = True, "Thick Fat"                # boosted, then Mega Evolved into another ability
random.seed(3); kept = calc_damage(a, b, dict(fire), field=f)[0]
assert kept > base * 1.4, (base, kept)
a["flash_fire"] = False

# Stalwart: ignores Substitute
b["substitute"] = 50
a["ability"] = "Stalwart"
assert not _sub_blocks(a, b, {"slug": "toxic"})
a["ability"] = "Static"
assert _sub_blocks(a, b, {"slug": "toxic"})
b["substitute"] = 0

# new learnable moves: merged into "other" when PokeAPI's data loads
assert len(api.CHAMPIONS_MOVES) == 34 and api.CHAMPIONS_MOVES["umbreon"] == ["play-rough", "wonder-room"]
assert all(api.CHAMPIONS_MOVES[k] == ["psych-up"] for k in ("rotom-heat", "rotom-wash", "rotom-frost", "rotom-fan", "rotom-mow"))
umb = api.champions_moves({"name": "umbreon", "levelup": {"bite": 1}, "other": ["wonder-room"]})
assert umb["other"] == ["play-rough", "wonder-room"], umb
same = {"name": "pikachu", "levelup": {}, "other": ["thunderbolt"]}
assert api.champions_moves(same) is same

# status: paralysis stops 1 in 8, sleep lasts 1-2 turns, freeze thaws by the 3rd try (25% before)
from pokebot.engine.core import inflict_status
from pokebot.engine.restrictions import can_act
tackle = {"slug": "tackle", "name": "Tackle"}
random.seed(7)
turns = []
for _ in range(600):
    a["status"] = None
    inflict_status(a, "slp", [])
    turns.append(a["status_turns"])
assert set(turns) == {1, 2} and 0.25 < turns.count(1) / len(turns) < 0.42, turns.count(1)
def tries_frozen():
    a["status"] = None
    inflict_status(a, "frz", [])
    n = 0
    while not can_act(a, tackle, [], f):
        n += 1
    return n
frozen = [tries_frozen() for _ in range(2000)]
assert max(frozen) == 2 and 0.2 < frozen.count(0) / 2000 < 0.3, (max(frozen), frozen.count(0))
a["status"], a["status_turns"] = "par", 0
lost = sum(not can_act(a, tackle, [], f) for _ in range(4000))
assert 0.1 < lost / 4000 < 0.15, lost
a["status"] = None

# texts
assert "Doubles" in run(api.get_ability_info("Toxic Boost"))["desc"]
assert "Substitute" in run(api.get_ability_info("stalwart"))["desc"]
print("champions patch ok")
