"""The AI never sees the player's choice: it plans the turn before the player's move / switch / ball happens and
assumes the player's best move (planner.PREDICT)."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot import api
from pokebot.builder import build_pokemon
from pokebot.engine import planner as P
from pokebot.engine.ai import new_field
from pokebot.movedata import make_move
import pokebot.views.wild_battle as WB

LOOP = asyncio.new_event_loop()
def run(c): return LOOP.run_until_complete(c)
api.MOVE_CACHE["thunderbolt"] = make_move(slug="thunderbolt", name="Thunderbolt", power=90, type="Electric", **{"class": "special"})
user = Obj(id=1, name="Ash", display_name="Ash", mention="<@1>")

# ---- the planner: PREDICT = the player's best-scoring move -------------------------------------------------------
me = run(build_pokemon("pikachu", level=50, moves=["tackle", "thunderbolt"]))
foe = run(build_pokemon("hariyama", level=50, moves=["tackle"]))
f = new_field([me], foe)
assert P.predicted_player_move(f)["slug"] == "thunderbolt"
assert P.best_action(f, P.PREDICT)["kind"] == "move"
print("planner ok")

# ---- the views: what the AI is told, and when ---------------------------------------------------------------------
seen = []
async def main():
    me = await build_pokemon("pikachu", level=50, moves=["tackle"], db_id=1)
    buddy = await build_pokemon("gengar", level=50, moves=["tackle"], db_id=2)
    wild = await build_pokemon("hariyama", level=50, moves=["tackle"], db_id=None)
    v = WB.BattleView(user, [me, buddy], wild, route_name="x"); v.message = None; v.build_components()
    async def spy(player_move):
        seen.append((player_move, v.player["name"]))
        return {"kind": "move", "move": api.MOVE_CACHE["tackle"], "tera": False}
    v.plan_opponent = spy
    me["max_hp"] = me["current_hp"] = buddy["max_hp"] = buddy["current_hp"] = 9999
    b = next(i for i in v.children if i.label.startswith("Tackle"))
    await b.callback(FakeInteraction(user))
    assert seen[-1][0] == P.PREDICT, seen                        # not the move the player picked
    sw = v.make_switch_callback(v.turn); inter = FakeInteraction(user); inter.data = {"values": ["1"]}
    await sw(inter)
    assert seen[-1] == (P.PREDICT, "Pikachu"), seen             # planned before the switch: against the one going out
    assert v.player["name"] == "Gengar"
run(main())

# ---- the player's ability counts as seen once a log line shows it (plan_opponent reads the last turn's log) --------
async def shown():
    me = await build_pokemon("pikachu", level=50, moves=["tackle"], db_id=1)
    wild = await build_pokemon("hariyama", level=50, moves=["tackle"], db_id=None)
    me["ability"] = "Static"
    v = WB.BattleView(user, [me], wild, route_name="x"); v.message = None
    v.log = ["Hariyama used Tackle!"]
    await v.plan_opponent(P.PREDICT)
    assert not me.get("ability_revealed")
    v.log = ["Hariyama used Tackle!", "Pikachu's Static paralyzed Hariyama!"]
    await v.plan_opponent(P.PREDICT)
    assert me.get("ability_revealed")
    me["held_item"] = "leftovers"
    v.log = ["Pikachu restored a little HP using its Leftovers!"]
    await v.plan_opponent(P.PREDICT)
    assert me.get("item_revealed") == "leftovers", me.get("item_revealed")
run(shown())
src = open("../../pokebot/views/wild_battle.py").read()
assert "plan_opponent(chosen)" not in src and "plan_opponent(None)" not in src
print("AI BLIND TESTS PASSED")
