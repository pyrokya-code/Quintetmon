import asyncio, json
from fakes import *
from pokebot.database import init_db, db
from pokebot import evtower as T
from pokebot.views import wild_battle as WB
from pokebot.builder import build_pokemon
from pokebot.engine.ai import choose_ai_move

init_db()
user = Obj(id=42, name="tester")
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 't', 0)", (42,))

async def render_file(self): return None
WB.BattleView.render_file = render_file

async def main():
    # 1. species selection: gengar (Ghost) is rejected by the immunity guard, alakazam chosen
    T.TOWER_SPECIES["special-attack"] = ("gengar", "alakazam")
    key, base = await T.pick_species("special-attack"); assert key == "alakazam", key
    assert T.has_type_immunity(["Ghost","Poison"]) and not T.has_type_immunity(["Fighting"]) and not T.has_type_immunity(["Dragon","Fighting"])
    for t in (["Normal"],["Ground"],["Flying","Dragon"],["Dark"],["Steel"],["Fairy"],["Normal","Fairy"]): assert T.has_type_immunity(t), t
    for t in (["Fire"],["Water"],["Grass"],["Electric"],["Ice"],["Fighting"],["Poison"],["Psychic"],["Bug"],["Rock"],["Dragon"]): assert not T.has_type_immunity(t), t
    print("species guard ok")

    # 2. the dummies
    tower = await T.build_tower("hp"); assert tower and len(tower) == 6
    d = tower[0]
    assert d["level"] == 1 and d["ability"] == "No Guard" and [m["slug"] for m in d["moves"]] == ["celebrate"]
    assert d["ev_yield"] == {"hp": 3} and all(v == 0 for v in d["ivs"].values()) and d["nature"] == "Lonely"
    assert choose_ai_move(d, None, {}) is d["scripted_move"]
    print("dummy ok:", d["name"], "HP", d["max_hp"], "Def", d["stats"] if "stats" in d else "")

    # 3. a full run through the real view
    me = await build_pokemon("pikachu", level=20, moves=["thunderbolt"], db_id=None)
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, exp) VALUES (42,1,25,'Pikachu',20,1,NULL,'Timid',?,?,?,8000)",
                  (json.dumps({k:31 for k in ["hp","attack","defense","special-attack","special-defense","speed"]}), json.dumps({}), json.dumps(["thunderbolt"])))
        pid = c.execute("SELECT id FROM pokedex WHERE user_id = 42").fetchone()["id"]
    me["db_id"] = pid
    # a second party member with the Exp. Share ON: the tower must leave it alone too
    from pokebot.database import set_exp_share
    set_exp_share(42, True)
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, box_slot, nature, ivs, evs, moves, exp) VALUES (42,2,25,'Pikachu',10,2,NULL,'Timid',?,?,?,1000)",
                  (json.dumps({k:31 for k in ["hp","attack","defense","special-attack","special-defense","speed"]}), json.dumps({}), json.dumps(["thunderbolt"])))
    buddy = await build_pokemon("pikachu", level=10, moves=["thunderbolt"], db_id=2, exp=1000)
    view = T.TowerBattleView(user, [me, buddy], tower[0], route_name="x", tower=tower, stat="hp")
    view.message = None
    for floor in range(6):
        inter = FakeInteraction(user)
        log = []
        from pokebot.engine.turn import play_turn
        o = view.opp
        hp_before = me["current_hp"]
        p_move = me["moves"][0]
        o_move = choose_ai_move(o, me, view.field)
        play_turn(me, o, p_move, o_move, log, view.field)
        assert not view.handle_events(log)
        await view.resolve(inter, log)
        assert me["current_hp"] >= hp_before, ("player was hurt!", floor, log)
    assert view.over and view.tower_index == 6, (view.over, view.tower_index)
    # the screen shows the Pokemon's EVs of the tower's stat (and its total)
    shown = {f.name: f.value for f in view.make_embed().fields}
    assert shown[f"{me['name']}'s EVs"] == f"HP: **{me['evs']['hp']}/252** | Total: {sum(me['evs'].values())}/510", shown
    assert me["evs"]["hp"] == 18
    with db() as c:
        row = c.execute("SELECT evs, exp, level, friendship FROM pokedex WHERE user_id = 42 AND id=?", (pid,)).fetchone()
    evs = json.loads(row["evs"]); print("saved EVs", evs, "exp", row["exp"], "friendship", row["friendship"])
    assert evs["hp"] == 18, evs
    with db() as c:
        buddy_row = c.execute("SELECT exp, level FROM pokedex WHERE user_id = 42 AND id = 2").fetchone()
    assert buddy_row["exp"] == 1000 and buddy_row["level"] == 10, ("Exp. Share paid out in the tower", dict(buddy_row))
    assert row["exp"] == 8000 and row["level"] == 20, ("the tower must not give EXP or levels", dict(row))
    assert not any("EXP" in line or "grew to" in line for line in view.log), view.log
    print("run log tail:", view.log[-3:])

asyncio.run(main())
print("TOWER TEST PASSED")

# ---- Roar-style "wild_fled" must not pay out, and the run goes on
async def roar_case():
    tower = await T.build_tower("hp")
    me = await build_pokemon("pikachu", level=20, moves=["thunderbolt"], db_id=None)
    view = T.TowerBattleView(user, [me], tower[0], route_name="x", tower=tower, stat="hp")
    view.field["events"].add("wild_fled")
    log = []
    assert view.handle_events(log) is False and view.opp["blown_away"] and view.opp["current_hp"] == 0
    await view.resolve(FakeInteraction(user), log)
    assert view.tower_index == 1 and view.opp is tower[1] and not view.run_evs, (view.tower_index, view.run_evs)
    assert any("blown away" in l for l in log), log
    print("roar case ok:", log)
asyncio.run(roar_case())
