"""A foe pivots (Volt Switch) into a Pokemon that faints to entry hazards: the slower player's move still happens when it
needs no target (Dragon Dance), an attack fails with "no target", and the turn still ends (Showdown)."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.turn import play_turn, resume_turn
from pokebot.movedata import make_move

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name): return run(build_pokemon(name, level=50))
volt = make_move(slug="volt-switch", name="Volt Switch", type="Electric", power=1, priority=5, pivot=True,
                 **{"class": "special"})
dd = make_move(slug="dragon-dance", name="Dragon Dance", type="Dragon", target="user", effect="stats",
               stat_changes=[{"stat": "atk", "change": 1}, {"stat": "spe", "change": 1}], stat_target="user",
               **{"class": "status"})
tackle = make_move(slug="tackle", name="Tackle", type="Normal", power=40, **{"class": "physical"})


def turn(my_move):
    me, foe, foe2 = mon("hariyama"), mon("pikachu"), mon("alakazam")
    f = new_field([me], foe)
    f["parties"]["opp"], f["trainer"] = [foe, foe2], True
    foe["side"] = foe2["side"] = "opp"
    log = []
    play_turn(me, foe, my_move, volt, log, f)
    assert f["turn_open"] and f["pending_move"] is my_move, log
    foe2["current_hp"] = 0                         # the view sent it in and Stealth Rock took it down
    f["active"]["opp"] = foe2
    resume_turn(me, foe2, log, f)
    assert not f["turn_open"], log
    return me, log


me, log = turn(dd)
assert me["stat_stages"]["atk"] == 1 and me["stat_stages"]["spe"] == 1, (me["stat_stages"], log)
print("dragon dance after a hazard faint ok")
me, log = turn(tackle)
assert any("no target" in l for l in log), log
print("PIVOT HAZARD FAINT TESTS PASSED")


# ---- the leader switched (not a pivot) into a Pokemon that fainted to hazards: the player's move still resolves ------
from pokebot.engine.ai import opponent_turn
from pokebot.engine.planner import one_sided_turn
for my_move in (dd, tackle):
    me, foe = mon("hariyama"), mon("pikachu")
    f = new_field([me], foe)
    f["trainer"] = True
    foe["side"] = "opp"
    foe["current_hp"] = 0                          # sent in, and Stealth Rock took it down
    log = []
    one_sided_turn(me, foe, my_move, log, f)
    if my_move is dd:
        assert me["stat_stages"]["atk"] == 1, log
    else:
        assert any("no target" in l for l in log), log
print("leader switch-in hazard faint ok")

# ---- the mirror: the player's switch-in fainted to hazards, the foe's Dragon Dance still happens ---------------------
me, foe = mon("hariyama"), mon("pikachu")
f = new_field([me], foe)
foe["side"] = "opp"
me["current_hp"] = 0
log = []
opponent_turn(me, foe, log, f, move=dd)
assert foe["stat_stages"]["atk"] == 1, log
print("SWITCH HAZARD FAINT TESTS PASSED")
