"""The AI and hazards: what they're worth (more while the foe still has Pokemon in the back; nothing for Heavy-Duty Boots),
setting them up early and for as long as it pays, clearing its own side (Defog, Rapid Spin, Court Change), and the
suicide lead (a hazard setter with a Focus Sash / Sturdy opens the battle)."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import ai_score, hazard_cost, new_field
from pokebot.engine import planner as P
from pokebot.movedata import make_move


def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name="pikachu"): return run(build_pokemon(name, level=50))
def mv(slug, power=None, cls="status", typ="Normal", **kw):
    return make_move(slug=slug, name=slug.replace("-", " ").title(), power=power, type=typ, **{"class": cls}, **kw)


rocks = mv("stealth-rock", typ="Rock", effect="hazard", arg="stealth-rock", target="user")
spikes = mv("spikes", typ="Ground", effect="hazard", arg="spikes", target="user")
defog = mv("defog", typ="Flying", effect="clear-hazards", target="target")
tackle = mv("tackle", 40, "physical")

players = [mon("gengar"), mon("alakazam"), mon("pikachu"), mon("hariyama"), mon("gengar")]
ai = mon("hariyama"); ai["side"] = "opp"
f = new_field(players, ai)

# ---- the cost of hazards: more with more Pokemon in the back; nothing on a last Pokemon or with Heavy-Duty Boots ----
f["sides"]["player"]["stealth-rock"] = True
full = hazard_cost(f, "player")
for m in players[1:]:
    m["current_hp"] = 0
last = hazard_cost(f, "player")
assert full > 0.5 and last < 0.1, (full, last)
for m in players:
    m["current_hp"] = m["max_hp"]
for m in players[1:]:
    m["held_item"] = "heavy-duty-boots"
assert hazard_cost(f, "player") < 0.1
for m in players:
    m["held_item"] = None
f["sides"]["player"]["stealth-rock"] = False
print("hazard cost ok")

# ---- setting them: worth a lot early, less and less as the foe runs out of Pokemon, nothing once maxed ----
early = ai_score(ai, players[0], rocks, f)
assert early >= 60, early
for m in players[2:]:
    m["current_hp"] = 0
late = ai_score(ai, players[0], rocks, f)
assert 0 < late < early, (late, early)
for m in players:
    m["current_hp"] = m["max_hp"]
f["sides"]["player"]["stealth-rock"] = True
assert ai_score(ai, players[0], rocks, f) == 0 and ai_score(ai, players[0], spikes, f) > 0
f["sides"]["player"]["spikes"] = 3
assert ai_score(ai, players[0], spikes, f) == 0
print("setting hazards ok")

# ---- clearing its own side: Defog when its hazards cost more than the foe's ----
f["sides"]["player"].update({"stealth-rock": False, "spikes": 0})
assert ai_score(ai, players[0], defog, f) == 0
f["parties"]["opp"] = [ai, mon("gengar"), mon("pikachu"), mon("alakazam")]
for m in f["parties"]["opp"]:
    m["side"] = "opp"
f["sides"]["opp"]["stealth-rock"] = True
f["sides"]["opp"]["spikes"] = 2
assert ai_score(ai, players[0], defog, f) > 30
f["sides"]["player"]["stealth-rock"] = True
f["sides"]["player"]["spikes"] = 3                   # theirs are worse: Defog would help the foe more
assert ai_score(ai, players[0], defog, f) == 0
print("clearing hazards ok")

# ---- a trainer (gyms, the Elite Four, bosses) sets them up early: Stealth Rock before a weak hit ----
f = new_field([mon("gengar"), mon("alakazam"), mon("pikachu"), mon("hariyama")], ai)
f["parties"]["opp"] = [ai, mon("gengar")]
for m in f["parties"]["opp"]:
    m["side"] = "opp"
ai["moves"] = [rocks, tackle]
ai["pp"] = {"stealth-rock": 20, "tackle": 35}
f["ai_view"] = True                                  # (full knowledge: this tests hazards, not guessing sets)
random.seed(3)
choice = P.best_action(f, player_move=None, samples=3, turns=P.BOSS_TURNS)      # a trainer plans 9 turns
assert choice["move"]["slug"] == "stealth-rock", choice
print("plans rocks first ok")

# ---- the suicide lead: a hazard setter with a Focus Sash opens ----
setter, a1, a2 = mon("pikachu"), mon("hariyama"), mon("alakazam")
setter["held_item"], setter["moves"] = "focus-sash", [rocks, tackle]
setter["pp"] = {"stealth-rock": 20, "tackle": 35}
assert P.hazard_lead_bonus(setter, 4) > P.hazard_lead_bonus(dict(setter, held_item=None), 4) > 0
assert P.hazard_lead_bonus(a1, 4) == 0 and P.hazard_lead_bonus(setter, 2) == 0
team = [a1, a2, setter]
for m in team:
    m["side"] = "opp"
f = new_field([mon("gengar"), mon("alakazam"), mon("pikachu"), mon("hariyama")], team[0])
f["parties"]["opp"] = team
random.seed(1)
assert P.best_lead(f) == 2
print("suicide lead ok")

print("HAZARD AI TESTS PASSED")
