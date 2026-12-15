"""Trace (Mega Alakazam): a Mega's entry ability acts after the turn's switches, against whoever is out then, and a
traced ability lasts only while the holder stays out (it is Trace again after a switch), as in the games."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot import bosses as B
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import apply_on_entry_abilities, backup_stat, mega_evolve, reset_volatile
from pokebot.movedata import make_move

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)
def mon(name, **kw): return run(build_pokemon(name, level=50, **kw))


def with_trace_mega(p):
    """A fake Mega form whose ability is Trace (Mega Alakazam's), built from the Pokemon's own data."""
    base = {"name": p["species"], "stats": dict(p["base_stats"]), "weight": p.get("weight", 1), "types": list(p["types"]),
            "front": p.get("front_sprite"), "back": p.get("back_sprite")}
    p["forms"] = {"base": base, "mega": {**base, "name": p["species"] + "-mega", "std_abilities": ["Trace"]}}
    p["mega_info"] = {"kind": "mega", "form": p["species"] + "-mega", "label": "Mega " + p["species"].title(),
                      "stone": "alakazite"}
    return p


# ---- engine: a traced ability goes back to Trace when the holder leaves ----------------------------------------
zam, foe = mon("alakazam", ability="Trace"), mon("hariyama", ability="Guts")
f = new_field([zam], foe); foe["side"] = "opp"
log = []
apply_on_entry_abilities(zam, foe, log, f)
assert zam["ability"] == "Guts" and any("traced" in l for l in log), log
reset_volatile(zam)                                        # switched out
assert zam["ability"] == "Trace", zam["ability"]
print("trace reverts on switch ok")

# a fainted foe gives nothing to trace
zam, foe = mon("alakazam", ability="Trace"), mon("hariyama", ability="Guts")
foe["current_hp"] = 0
log = []
apply_on_entry_abilities(zam, foe, log, new_field([zam], foe))
assert zam["ability"] == "Trace" and not log, log
print("no trace on a fainted foe ok")

# Mega Evolving: Trace copies the foe; after a switch the Mega is Trace again (the Mega's ability, not the old one)
zam, foe = with_trace_mega(mon("alakazam", ability="Synchronize")), mon("hariyama", ability="Guts")
f = new_field([zam], foe); foe["side"] = "opp"
log = []
assert mega_evolve(zam, foe, f, log)
assert zam["ability"] == "Guts" and zam["mega_done"], (zam["ability"], log)
reset_volatile(zam)
assert zam["ability"] == "Trace", zam["ability"]
# a Skill Swap before the Mega Evolution doesn't come back after it either: the Mega keeps its own ability
zam = with_trace_mega(mon("alakazam", ability="Synchronize"))
backup_stat(zam, "ability"); zam["ability"] = "Guts"     # (Skill Swap)
mega_evolve(zam, None, f, [], entry=False)
reset_volatile(zam)
assert zam["ability"] == "Trace", zam["ability"]
print("mega trace reverts ok")

# ---- the player's Mega Evolution comes after the trainer's switch: Trace copies the Pokemon sent in ----------------
from pokebot.views.boss_battle import BossBattleView
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
B.BOSSES["trace-boss"] = {"name": "Trace Boss", "level": 50, "coins": 0, "team": "Hariyama\nAbility: Guts\n- Tackle\n"}
api.MOVE_CACHE["tackle"] = make_move(slug="tackle", name="Tackle", power=40, type="Normal", **{"class": "physical"})
tackle = api.MOVE_CACHE["tackle"]
user = Obj(id=411, name="Zed", display_name="Zed", mention="<@411>")
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (411, 'Zed', 0)")


def boss_view(party, team, sid):
    v = BossBattleView(user, party, team, "trace-boss", sid, route_name="x"); v.message = None
    for p in team:
        p["side"] = "opp"
    return v


zam = with_trace_mega(mon("alakazam", ability="Synchronize", moves=["tackle"]))
first, second = mon("hariyama", ability="Guts"), mon("gengar", ability="Cursed Body")
v = boss_view([zam], [first, second], 7001)
v._gimmicks = (True, False)                               # the move button with Mega armed
log = []
v.play_ai_turn({"kind": "switch", "idx": 1}, tackle, log)
assert v.opp is second and zam["mega_done"], log
assert zam["ability"] == "Cursed Body", (zam["ability"], log)
sent = next(i for i, l in enumerate(log) if "sent out" in l)
traced = next(i for i, l in enumerate(log) if "traced" in l)
assert sent < traced and "Gengar" in log[traced], log
print("player mega after the trainer's switch ok")

# ---- the trainer's Mega Evolves while planning, but its Trace waits for the player's switch ---------------------
async def fake_plan(self, player_move): return {"kind": "move", "move": tackle, "tera": False}
WB.BattleView.planner_action = fake_plan
bzam = with_trace_mega(mon("alakazam", ability="Synchronize", moves=["tackle"]))
mine, other = mon("hariyama", ability="Guts", moves=["tackle"]), mon("gengar", ability="Cursed Body", moves=["tackle"])
for p in (mine, other):
    p["current_hp"] = p["max_hp"] = 9999
v = boss_view([mine, other], [bzam], 7002)
action = run(v.plan_opponent(None))
assert bzam["mega_done"] and bzam["ability"] == "Trace"   # Mega form already (its plan uses it), nothing traced yet
log = []
v.do_switch(1, log)                                        # the player switches to Gengar
v.play_ai_turn(action, None, log)
assert bzam["ability"] == "Cursed Body", (bzam["ability"], log)
assert next(i for i, l in enumerate(log) if "Mega Evolved" in l) < next(i for i, l in enumerate(log) if "traced" in l), log
assert not any("Guts" in l for l in log), log
print("trainer mega traces the switched-in Pokemon ok")
