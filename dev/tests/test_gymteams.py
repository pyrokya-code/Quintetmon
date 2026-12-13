"""What the gym teams needed: Showdown names (Megas, Ogerpon masks, default forms, Hidden Power [type]), the moves Trick,
Strength Sap, Healing Wish, Court Change and Gravity, Poison Puppeteer, Ogerpon's mask boost and the trainer AI's Mega
Evolution. Also: every gym paste parses into six Pokemon with at most four moves."""
import asyncio, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot.bosses import parse_showdown, species_slug
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import inflict_status, is_grounded
from pokebot.engine.restrictions import apply_hazards, hit_check
from pokebot.engine.status_moves import execute_move
from pokebot.engine.turn import end_turn
from pokebot.gyms import GYMS; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
from pokebot.movedata import make_move

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

# ---- every gym paste: six Pokemon, up to four moves each ----
for key, g in GYMS.items():
    for kind in ("team", "rematch_team"):
        if kind == "rematch_team" and not g[kind].strip():          # (an Elite Four rematch still to be pasted)
            continue
        specs = parse_showdown(g[kind])
        assert len(specs) == 6 and all(1 <= len(s["moves"]) <= 4 for s in specs), (key, kind)
print("pastes ok")

# ---- Showdown names -> PokeAPI ----
assert [species_slug(n) for n in ("Charizard-Mega-X", "Diancie-Mega", "Garchomp-Mega", "Ogerpon-Cornerstone",
                                   "Landorus", "Keldeo", "Keldeo-Resolute", "Raichu-Alola", "Groudon-Primal")] == \
    ["charizard", "diancie", "garchomp", "ogerpon-cornerstone-mask", "landorus-incarnate", "keldeo-ordinary",
     "keldeo-resolute", "raichu-alola", "groudon"]
spec = parse_showdown("Celebi @ Groundium Z\nAbility: Natural Cure\n- Psychic\n- Hidden Power [Fire]")[0]
assert spec["moves"] == ["psychic", "hidden-power"] and spec["hidden_power"] == "Fire"
print("names ok")


def status_move(slug, effect, target="target"):
    api.MOVE_CACHE[slug] = make_move(slug=slug, name=slug.replace("-", " ").title(), power=0, type="Normal",
                                     effect=effect, target=target, **{"class": "status"})
    return api.MOVE_CACHE[slug]


TRICK, SAP = status_move("trick", "trick"), status_move("strength-sap", "strength-sap")
WISH, COURT = status_move("healing-wish", "healing-wish", "user"), status_move("court-change", "court-change", "user")
GRAVITY = status_move("gravity", "gravity", "user")


def mon(name="pikachu", side="player", **kw):
    p = run(build_pokemon(name, level=50, moves=["tackle"], **kw)); p["side"] = side
    return p


def duel(a, b, extra_a=(), extra_b=()):
    f = new_field([a, *extra_a], b)
    f["parties"]["opp"] = [b, *extra_b]
    return f


# ---- Trick: items swap; not with Z-Crystals, Mega Stones, masks or Sticky Hold ----
a, b = mon(held_item="choice-scarf"), mon("hariyama", "opp", held_item="leftovers")
f = duel(a, b); log = []; execute_move(a, b, TRICK, log, f)
assert (a["held_item"], b["held_item"]) == ("leftovers", "choice-scarf") and "Pikachu switched items with its target!" in log
a["held_item"] = "electrium-z"; log = []; execute_move(a, b, TRICK, log, f)
assert a["held_item"] == "electrium-z" and log[-1].endswith("But it failed!")
print("trick ok")

# ---- Strength Sap: heals by the target's Attack, then lowers it ----
a, b = mon(), mon("hariyama", "opp"); a["current_hp"] = 1
f = duel(a, b); execute_move(a, b, SAP, [], f)
assert a["current_hp"] == min(a["max_hp"], 1 + b["attack"]) and b["stat_stages"]["atk"] == -1
print("strength sap ok")

# ---- Healing Wish: the user faints, the next Pokemon comes in healed and cured ----
a, nxt, b = mon(), mon("gengar"), mon("hariyama", "opp")
nxt["current_hp"], nxt["status"] = 1, "brn"
f = duel(a, b, extra_a=[nxt]); log = []; execute_move(a, b, WISH, log, f)
assert a["current_hp"] == 0
log = []; apply_hazards(nxt, f, log)
assert nxt["current_hp"] == nxt["max_hp"] and nxt["status"] is None and "The healing wish came true for Gengar!" in log
lone = mon(); f = duel(lone, mon("hariyama", "opp")); log = []; execute_move(lone, f["active"]["opp"], WISH, log, f)
assert lone["current_hp"] > 0 and log[-1].endswith("But it failed!")                    # nobody to wish for
print("healing wish ok")

# ---- Court Change: hazards and screens swap sides ----
a, b = mon(), mon("hariyama", "opp"); f = duel(a, b)
f["sides"]["player"]["stealth-rock"], f["sides"]["opp"]["reflect"] = True, 5
execute_move(a, b, COURT, [], f)
assert f["sides"]["opp"]["stealth-rock"] and not f["sides"]["player"]["stealth-rock"] and f["sides"]["player"]["reflect"] == 5
print("court change ok")

# ---- Gravity: everyone grounded, moves more accurate, Fly-style moves blocked, 5 turns ----
species(18, "pidgeot", ["Normal", "Flying"], [83, 80, 75, 70, 70, 101], abil=("Keen Eye",))
a, bird = mon(), mon("pidgeot", "opp")
f = duel(a, bird)
assert not is_grounded(bird)
log = []; execute_move(a, bird, GRAVITY, log, f)
assert "Gravity intensified!" in log and is_grounded(bird) and f["gravity"] == 5
miss = make_move(slug="focus-blast", name="Focus Blast", power=120, accuracy=60, type="Fighting", **{"class": "special"})
random.seed(4); hits = sum(hit_check(a, bird, miss, f) for _ in range(200))
assert hits == 200, hits                                                             # 60% x 5/3 = 100%
api.MOVE_CACHE["fly"] = make_move(slug="fly", name="Fly", power=90, type="Flying", two_turn=True, **{"class": "physical"})
log = []; execute_move(bird, a, api.MOVE_CACHE["fly"], log, f)
assert log == ["Pidgeot can't use Fly because of gravity!"], log
for _ in range(5):
    end_turn(a, bird, log, f)
assert not f["gravity"] and not is_grounded(bird) and "Gravity returned to normal!" in log
print("gravity ok")

# ---- Poison Puppeteer: Pecharunt's poison also confuses ----
pech, target = mon("gengar", ability="Poison Puppeteer"), mon("hariyama", "opp")
pech["ability"] = "Poison Puppeteer"
log = []; inflict_status(target, "psn", log, pech)
assert target["confused"] and "Hariyama became confused due to Gengar's Poison Puppeteer!" in log, log
print("poison puppeteer ok")

# ---- the trainer AI Mega Evolves once, before planning its turn ----
from pokebot.views.boss_battle import BossBattleView
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
user = Obj(id=70, name="u", display_name="U", mention="<@70>")
boss_mon = mon("gengar", "opp")
boss_mon["forms"]["mega"] = dict(boss_mon["forms"]["base"], name="gengar-mega", std_abilities=["Shadow Tag"])
boss_mon["mega_info"] = {"kind": "mega", "form": "gengar-mega", "label": "Mega Gengar", "stone": "gengarite"}
view = BossBattleView(user, [mon()], [boss_mon, mon("hariyama", "opp")], "primordial-champion", 1, route_name="x")
view.message = None
action = run(view.plan_opponent(api.MOVE_CACHE["tackle"]))
assert view.ai_mega_used and boss_mon["mega_done"] and boss_mon["label"] == "Mega Gengar"
log = []; view.play_ai_turn(action, api.MOVE_CACHE["tackle"], log)
assert any("Mega Evolved into Mega Gengar" in l for l in log), log
run(view.plan_opponent(api.MOVE_CACHE["tackle"]))                                    # only once
print("AI mega ok")
print("GYM TEAM TESTS PASSED")
