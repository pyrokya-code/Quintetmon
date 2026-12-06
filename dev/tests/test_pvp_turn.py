"""PvP / ranked: a turn where one trainer switches and the other attacks (pvp.single_move_turn) runs to its end.
It used to crash on a missing import (FLEE_EVENTS) right after the attack, leaving the battle stuck."""
import asyncio
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import api
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.movedata import make_move
from pokebot import pvp

LOOP = asyncio.new_event_loop()
species(18, "pidgeot", ["Normal", "Flying"], [83, 80, 75, 70, 70, 101], abil=("Keen Eye",))
species(28, "sandslash", ["Ground"], [75, 100, 110, 45, 55, 65], abil=("Sand Veil",))
api.MOVE_CACHE["quick-attack"] = make_move(slug="quick-attack", name="Quick Attack", power=40, type="Normal", priority=1,
                                           **{"class": "physical"})


def mon(name, side):
    p = LOOP.run_until_complete(build_pokemon(name, level=50, nature="Hardy", moves=["quick-attack"]))
    p["side"] = side
    return p


att, dfn = mon("pidgeot", "player"), mon("sandslash", "opp")
f = new_field([att], dfn)
log = []
pvp.single_move_turn(att, dfn, att["moves"][0], log, f)          # the opponent switched in Sandslash; Pidgeot attacks
assert dfn["current_hp"] < dfn["max_hp"], log
print("PVP TURN TESTS PASSED")
