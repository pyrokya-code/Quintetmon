"""How a turn runs, checked against the games (Gen 9):
- the end of the turn goes step by step (weather, Future Sight, Wish, Grassy Terrain, Leftovers, Aqua Ring, Ingrain, Leech
  Seed, poison, burn, ... Perish Song, the field's timers, Speed Boost), each step for both Pokemon, fastest first
  (Trick Room: slowest first);
- a Pokemon that faints during it is never healed back (sandstorm KO + Leftovers);
- weather that ends this turn does no damage this turn;
- Leech Seed drains only while the seeder's side has someone out, and the seeder gets the HP;
- Roar / Dragon Tail / Red Card: the turn still ends normally (Leftovers, poison...) after the switch; after Red Card
  the slower Pokemon still moves; Eject Button lets the trainer pick (like U-turn);
- Speed Boost and Stakeout know which Pokemon came in mid-turn; Fake Out works on the first move after coming in;
- Sitrus Berry at half HP; Quick Draw only for attacks."""
import asyncio, random
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.movedata import make_move
from pokebot.engine.ai import new_field
from pokebot.engine.core import FORCE_EVENT, PIVOT_EVENT, reset_volatile
from pokebot.engine.turn import continue_after_force, decide_order, end_turn, play_turn, residual_order

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def mon(name, side, spe=None, label=None, item=None, ability=None):
    p = run(build_pokemon(name, level=50)); p["side"] = side; p["label"] = label or name.title()
    if spe is not None:
        p["speed"] = spe
    if item: p["held_item"] = item
    if ability: p["ability"] = ability
    return p
def pair(fast_item=None, slow_item=None):
    a, b = mon("pikachu", "player", 200, "Fast", fast_item), mon("hariyama", "opp", 50, "Slow", slow_item)
    return a, b, new_field([a], b)

tackle = make_move(slug="tackle", name="Tackle", power=40, type="Normal")
splash = make_move(slug="splash", name="Splash", power=0, **{"class": "status"}, target="user", effect="splash")

# ---- a sandstorm KO is not undone by Leftovers ------------------------------------------------------------------------
a, b, f = pair(slow_item="leftovers")
f["weather"], f["weather_turns"] = "sand", 5
b["types"] = ["Normal"]; b["current_hp"] = 1; log = []
end_turn(a, b, log, f)
assert b["current_hp"] == 0 and not any("Leftovers" in l for l in log), log

# ---- weather that ends this turn does nothing more ---------------------------------------------------------------------
a, b, f = pair()
a["types"] = b["types"] = ["Normal"]
f["weather"], f["weather_turns"] = "sand", 1; log = []
end_turn(a, b, log, f)
assert a["current_hp"] == a["max_hp"] and b["current_hp"] == b["max_hp"] and "buffeted" not in " ".join(log), log
assert f["weather"] is None

# ---- step by step, fastest first; Trick Room the other way ---------------------------------------------------------------
a, b, f = pair(fast_item="leftovers", slow_item="leftovers")
a["status"] = b["status"] = "psn"
a["current_hp"] -= 30; b["current_hp"] -= 30; log = []
end_turn(a, b, log, f)
kinds = [("left" if "Leftovers" in l else "psn") + ("F" if l.startswith("Fast") else "S") for l in log]
assert kinds == ["leftF", "leftS", "psnF", "psnS"], log                    # both Leftovers first, then both poisons
f["trick_room"] = 3
assert residual_order(a, b, f)[0] is b

# ---- Leech Seed: drains before the seeded one's own poison; nothing while the seeder's side is empty --------------------
a, b, f = pair()
b["seeded"], b["status"] = True, "psn"; a["current_hp"] = 50; log = []
end_turn(a, b, log, f)
assert [l.split(" (")[0] for l in log][:3] == ["Slow's health is sapped by Leech Seed!", "Fast absorbed the sapped HP!",
                                                "Slow was hurt by poison!"], log
assert a["current_hp"] == 50 + b["max_hp"] // 8
a["current_hp"], hp, log = 0, b["current_hp"], []
f["parties"]["player"] = [a, mon("pikachu", "player", 10, "Spare")]     # (someone still to come: the battle goes on)
end_turn(a, b, log, f)
assert not any("Leech Seed" in l for l in log) and b["current_hp"] == hp - b["max_hp"] // 8   # only the poison

# ---- Dragon Tail by the faster one: the dragged one's move is lost, the turn still ends normally -------------------------
dtail = make_move(slug="dragon-tail", name="Dragon Tail", power=60, type="Dragon", priority=0, force_switch=True)
a, b, f = pair()
b2 = mon("gengar", "opp", 30, "Bench", "leftovers"); f["parties"]["opp"] = [b, b2]; f["trainer"] = True
b2["current_hp"] -= 40; log = []
play_turn(a, b, dtail, tackle, log, f)
assert FORCE_EVENT["opp"] in f["events"] and f["after_force"] == (None, None)
assert a["current_hp"] == a["max_hp"]                                       # the slower one never moved
reset_volatile(b2); f["active"]["opp"] = b2                                 # (the view brings the dragged one in)
continue_after_force(a, b2, log, f)
assert "after_force" not in f and any("Bench's Leftovers" in l for l in log), log      # the end of the turn happened

# ---- Red Card: the faster one is dragged out, the slower one still moves (at whoever came in) -------------------------
a, b, f = pair(slow_item="red-card")
a2 = mon("alakazam", "player", 30, "Sub"); f["parties"]["player"] = [a, a2]; log = []
play_turn(a, b, tackle, tackle, log, f)
assert any("Red Card" in l for l in log) and f["after_force"][1] == "opp", log
reset_volatile(a2); f["active"]["player"] = a2
continue_after_force(a2, b, log, f)
assert a2["current_hp"] < a2["max_hp"] and a["current_hp"] == a["max_hp"], log       # the new one took the hit

# ---- Red Card with nobody to come in: nothing happens, the card stays ----------------------------------------------------
a, b, f = pair(slow_item="red-card"); log = []
play_turn(a, b, tackle, tackle, log, f)
assert not any("Red Card" in l for l in log) and b["held_item"] == "red-card" and "after_force" not in f, log

# ---- Eject Button: a switch the trainer chooses (U-turn style), the holder's move is lost --------------------------------
a, b, f = pair(slow_item="eject-button"); f["trainer"] = True
f["parties"]["opp"] = [b, mon("gengar", "opp", 30, "Bench")]; log = []
play_turn(a, b, tackle, tackle, log, f)
assert PIVOT_EVENT["opp"] in f["events"] and f["turn_open"] and f["pending_move"] is None and a["current_hp"] == a["max_hp"]

# ---- Speed Boost: a lead / a replacement boosts at the end of the turn, one that came in mid-turn doesn't ----------------
a, b, f = pair(); a["ability"] = "speed-boost"; log = []
end_turn(a, b, log, f); assert a["stat_stages"]["spe"] == 1
reset_volatile(a); a["fresh"] = True; log = []
end_turn(a, b, log, f); assert a["stat_stages"]["spe"] == 0 and not a["fresh"]
end_turn(a, b, log, f); assert a["stat_stages"]["spe"] == 1

# ---- Fake Out: works on the first move since it came in (even the turn after a mid-turn switch), then fails -------------
fake = make_move(slug="fake-out", name="Fake Out", power=40, type="Normal", priority=3, first_turn_only=True, flinch_chance=100)
a, b, f = pair(); a["moves"] = [fake]
reset_volatile(a); a["fresh"] = True; end_turn(a, b, [], f)               # came in mid-turn last turn
log = []; play_turn(a, b, fake, tackle, log, f)
assert b["current_hp"] < b["max_hp"] and not any("But it failed" in l for l in log), log
log = []; play_turn(a, b, fake, tackle, log, f)
assert any("But it failed" in l for l in log), log

# ---- Sitrus Berry at half HP -----------------------------------------------------------------------------------------
a, b, f = pair(slow_item="sitrus-berry"); b["status"] = "psn"
b["current_hp"] = b["max_hp"] // 2 + b["max_hp"] // 8 - 1; log = []
end_turn(a, b, log, f)
assert any("Sitrus Berry" in l for l in log) and b["held_item"] is None, log

# ---- Quick Draw only for attacks -------------------------------------------------------------------------------------
a, b, f = pair(); b["ability"] = "quick-draw"
random.seed(1)
assert all(decide_order(a, b, tackle, splash, [], f) for _ in range(60))      # a status move never gets the boost
assert not all(decide_order(a, b, tackle, tackle, [], f) for _ in range(60))
# ---- the screenshot case: the seeder is knocked out by the hit -> "fainted!" right after it, no Leech Seed after ------
a, b, f = pair()
b["seeded"], a["current_hp"] = True, 1                                     # Slow is seeded by Fast, Fast has 1 HP
log = []
play_turn(a, b, tackle, tackle, log, f)
assert log.index("Fast fainted!") == 2 and not any("Leech Seed" in l for l in log), log
# ---- a move that fails before hitting says who used what: "Slow used Counter... But it failed!" ---------------------
counter = make_move(slug="counter", name="Counter", power=1, type="Fighting", priority=-5, counter="physical")
special = make_move(slug="swift", name="Swift", power=60, type="Normal", accuracy=None, **{"class": "special"})
a, b, f = pair(); log = []
play_turn(a, b, special, counter, log, f)
assert "Slow used Counter... But it failed!" in log, log
print("TURN ORDER TESTS PASSED")

# ---- the battle is over (a side's last Pokemon fainted): no poison, Leftovers... after it ------------------------------
a, b, f = pair(fast_item="leftovers")
a["status"] = "psn"; a["current_hp"] = a["max_hp"] // 2; b["current_hp"] = 0; log = []
hp = a["current_hp"]
end_turn(a, b, log, f)
assert a["current_hp"] == hp and not any("poison" in l.lower() or "Leftovers" in l for l in log), log
c = mon("pikachu", "opp", 10, "Spare"); f["parties"]["opp"] = [b, c]       # a Pokemon still to come: the turn ends as usual
log = []
end_turn(a, b, log, f)
assert a["current_hp"] != hp and any("poison" in l.lower() for l in log), log
print("decided battle ok")

# ---- fixed damage says nothing of type matchups (Night Shade into a Psychic type: no "super effective", no STAB) ---------
shade = make_move(slug="night-shade", name="Night Shade", power=0, type="Ghost", fixed="level", **{"class": "special"})
a, b = mon("gengar", "player", 200, "Gengar"), mon("alakazam", "opp", 50, "Alakazam")
f = new_field([a], b); log = []
play_turn(a, b, shade, splash, log, f)
hit = next(l for l in log if l.startswith("Gengar used Night Shade"))
assert hit == "Gengar used Night Shade for 50 DMG!", log
print("fixed damage text ok")

# ---- Encore before the target moves: it uses the encored move this turn (not a lost turn) ---------------------------------
encore = make_move(slug="encore", name="Encore", power=0, type="Normal", effect="volatile", arg="encore", **{"class": "status"})
a, b = mon("pikachu", "player", 200, "Fast"), mon("hariyama", "opp", 50, "Slow")
a["moves"], b["moves"] = [encore, splash], [tackle, splash]
f = new_field([a], b); log = []
play_turn(a, b, splash, splash, log, f)                       # the slow one's last move: Splash
log = []
play_turn(a, b, encore, tackle, log, f)
assert any("received an encore" in l for l in log) and "Slow used Splash!" in " ".join(log) \
    and not any("Tackle" in l or "must repeat" in l for l in log), log
print("encore ok")

# ---- Encore and PP: the encored move running dry ends Encore; at 0 PP it Struggles, never infinite PP ----------------------
from pokebot.engine.restrictions import forced_move, locked_move, usable_moves
a, b = mon("pikachu", "player", 200, "Fast"), mon("hariyama", "opp", 50, "Slow")
a["moves"], b["moves"] = [encore, splash], [tackle, splash]
a["max_hp"] = a["current_hp"] = 9999                           # lives through every Tackle
f = new_field([a], b); play_turn(a, b, splash, tackle, [], f)
b["pp"]["tackle"] = 2
log = []; play_turn(a, b, encore, splash, log, f)              # encored into Tackle, uses it (1 PP left)
assert b["encore_turns"] > 0 and b["pp"]["tackle"] == 1, (b["encore_turns"], b["pp"])
log = []; play_turn(a, b, splash, splash, log, f)              # last PP spent: Encore ends at the end of the turn
assert b["pp"]["tackle"] == 0 and b["encore_turns"] == 0 and any("encore wore off" in l for l in log), log
assert forced_move(b) is None and [m["slug"] for m in usable_moves(b)] == ["splash"]
b["moves"] = [tackle]                                          # nothing left at all: Struggle
assert [m["slug"] for m in usable_moves(b)] == ["struggle"]
b["moves"] = [tackle, splash]
b["encore_turns"], b["last_move"] = 2, "tackle"                # still encored with 0 PP (mid-turn): Struggle, not Tackle
assert locked_move(b, splash)["slug"] == "struggle" and [m["slug"] for m in usable_moves(b)] == ["struggle"]
log = []; play_turn(a, b, splash, splash, log, f)
assert b["pp"]["tackle"] == 0 and "Slow used Tackle" not in " ".join(log) and b["encore_turns"] == 0, log
b["last_move"] = "tackle"; log = []                            # Encore on a move with 0 PP fails
play_turn(a, b, encore, splash, log, f)
assert b["encore_turns"] == 0 and not any("received an encore" in l for l in log), log
print("encore pp ok")

b["moves"] = [tackle]; b["pp"]["tackle"] = 0; b["encore_turns"] = 0      # Struggle was its last move: Encore fails
from pokebot.engine.core import STRUGGLE
assert usable_moves(b) == [STRUGGLE]
log = []; play_turn(a, b, splash, STRUGGLE, log, f)
assert b["last_move"] == "struggle", b["last_move"]
log = []; play_turn(a, b, encore, splash, log, f)
assert b["encore_turns"] == 0 and not any("received an encore" in l for l in log), log
print("encore after struggle ok")

# ---- Sheer Force: a move with a secondary effect takes no Life Orb recoil ------------------------------------------------
wave = make_move(slug="sludge-wave", name="Sludge Wave", power=95, type="Poison", status_effect="psn", effect_chance=10,
                 **{"class": "special"})
a, b = mon("pikachu", "player", 200, "Fast", "life-orb", "sheer-force"), mon("hariyama", "opp", 50, "Slow")
f = new_field([a], b); log = []
play_turn(a, b, wave, splash, log, f)
assert a["current_hp"] == a["max_hp"] and not any("Life Orb" in l for l in log), log
a, b = mon("pikachu", "player", 200, "Fast", "life-orb", "sheer-force"), mon("hariyama", "opp", 50, "Slow")
f = new_field([a], b); log = []
play_turn(a, b, tackle, splash, log, f)                       # no secondary effect: the recoil stays
assert any("Life Orb" in l for l in log), log
print("sheer force life orb ok")
