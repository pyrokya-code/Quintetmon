"""The Activity's battle scene (activity_scene.py): the battle as data, the log kept by turns, and the newest turn line
by line with both HP bars after each line (worked out from the HP now and what the lines report), including a Pokemon
switching in mid-turn."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot import activity_scene as SC

def run(c): return asyncio.new_event_loop().run_until_complete(c)
me = run(build_pokemon("pikachu", level=50)); me["side"] = "player"
foe = run(build_pokemon("hariyama", level=50)); foe["side"] = "opp"
nxt = run(build_pokemon("gengar", level=50)); nxt["side"] = "opp"

class Battle:
    def __init__(self):
        self.player, self.opp, self.party, self.turn, self.over, self.theme = me, foe, [me], 0, False, 2
        self.field = new_field([me], foe); self.field["parties"]["opp"] = [foe, nxt]; self.log = []
class Msg:
    def __init__(self, battle): self.battle = battle

b = Battle()
SC.record_log(b)                                    # the opening screen: nothing logged yet, but a snapshot
assert b._web_turns == [] and b._web_snap["opp"]["label"] == "Hariyama"
# turn 1: Pikachu hits for 40, Hariyama hits back for 30, Pikachu loses 10 to Life Orb; Hariyama faints, Gengar comes in
foe_hp0, me_hp0 = foe["current_hp"], me["current_hp"]
b.turn, b.log = 1, ["Pikachu used Thunderbolt for 40 DMG!", "Hariyama used Close Combat for 30 DMG!",
                    "Pikachu is hurt by its Life Orb! (-10 HP)", "Hariyama fainted!", "The wild trainer sent out Gengar!"]
foe["current_hp"] = 0; me["current_hp"] = me_hp0 - 40
b.opp = nxt; b.field["active"]["opp"] = nxt
s = SC.scene_json(Msg(b), 1, "en")
pct = lambda n, m: f"{max(1, round(100 * n / m['max_hp']))}%"
shown = ["Pikachu used Thunderbolt for %s DMG!" % pct(40, foe), "Hariyama used Close Combat for %s DMG!" % pct(30, me),
         "Pikachu is hurt by its Life Orb! (-%s HP)" % pct(10, me), "Hariyama fainted!", "The wild trainer sent out Gengar!"]
assert s["log"] == [{"turn": 1, "lines": shown}] and s["turn"] == 1, s["log"]      # shares of max HP, never exact damage
assert [st["text"] for st in s["anim"]["steps"]] == shown
assert s["foe"]["name"] == "Gengar" and s["foe"]["hp"] is None and s["me"]["hp"] == me_hp0 - 40   # never the rival's HP
assert s["background"] == "/api/play/bg/2.png" and s["me"]["balls"] == ["ok"] and s["foe"]["balls"] == ["fainted", "ok"]
a = s["anim"]
kinds = [(st["kind"], st["actor"], st["target"]) for st in a["steps"]]
assert kinds == [("attack", "me", "foe"), ("attack", "foe", "me"), ("hurt", "me", "me"), ("faint", "foe", "foe"),
                 ("switch", None, "foe")], kinds
assert a["start"]["me"] == me_hp0 and [st["me"] for st in a["steps"]] == [me_hp0, me_hp0 - 30, me_hp0 - 40, me_hp0 - 40, me_hp0 - 40]
assert a["before"]["foe"]["name"] == "Hariyama"                   # the turn starts with Hariyama out...
assert a["start"]["foe"] == 100 and a["steps"][0]["foe"] == round(100 * (foe_hp0 - 40) / foe["max_hp"], 1)
assert a["steps"][-1]["foe"] == 100                               # ...and Gengar comes in healthy on the last line
# the next turn starts from there: no "before" (same Pokemon), and the log keeps both turns
b.turn, b.log = 2, ["Gengar used Shadow Ball for 25 DMG!"]
me["current_hp"] -= 25
s = SC.scene_json(Msg(b), 1, "en")
assert [e["turn"] for e in s["log"]] == [1, 2] and s["anim"]["before"] == {} and s["anim"]["start"]["me"] == me["current_hp"] + 25
# the rival's item: hidden until a line names it; the Air Balloon announces itself on entry
assert s["foe"]["item"] is None
nxt["held_item"] = "air-balloon"
from pokebot.battle_items import apply_on_entry_item
b.turn, b.log = 3, []
apply_on_entry_item(nxt, b.field, b.log)
assert b.log == ["Gengar floats in the air with its Air Balloon!"], b.log
s = SC.scene_json(Msg(b), 1, "en")
assert s["foe"]["item"] == "Air Balloon"
assert SC.background_png(2)[:4] == b"\x89PNG" and SC.background_png(99) is None

# a ball thrown: the throw, the shakes (how many), then caught / broke free, so the browser can play the suspense
a = SC.animation(["Ash threw a Great Ball!", "Shake... Shake... Shake... ", "Gotcha! Gengar was caught!"],
                 me, nxt, "player", False, "en")
assert [(st["kind"], st["target"], st.get("shakes")) for st in a["steps"]] == \
    [("throw", "foe", None), ("shake", "foe", 3), ("caught", "foe", None)], a["steps"]
a = SC.animation(["Ash threw a Poke Ball!", "Oh no! The Pokemon broke free instantly!", "Aww! Gengar broke free!"],
                 me, nxt, "player", False, "en")
assert [(st["kind"], st.get("shakes")) for st in a["steps"]] == [("throw", None), ("shake", 0), ("free", None)]

# a Pokemon that comes in and faints in the same turn (Stealth Rock, then an attack): each one that came in is shown
# with its own sprite / HUD and HP, and the hits are put on it (not on the one out at the end)
t1 = run(build_pokemon("hariyama", level=50)); t1["side"] = "opp"; t1["label"] = "Hariyama"
t2 = run(build_pokemon("pikachu", level=5)); t2["side"] = "opp"; t2["label"] = "Pikachu"
t3 = run(build_pokemon("gengar", level=50)); t3["side"] = "opp"; t3["label"] = "Gengar"
mine = run(build_pokemon("hariyama", level=60)); mine["side"] = "player"; mine["label"] = "Makuhita"
rock = t2["max_hp"] // 8
t1["current_hp"], t2["current_hp"] = 0, 0
lines = ["Makuhita used Close Combat for 200 DMG!", "Hariyama fainted!", "The rival sent out Pikachu!",
         f"Pikachu is hurt by Stealth Rock! (-{rock} HP)", f"Makuhita used Close Combat for {t2['max_hp'] - rock} DMG!",
         "Pikachu fainted!",
         "The rival sent out Gengar!"]
before = {"me": dict(mine), "foe": {**t1, "current_hp": 200}}
a = SC.animation(lines, mine, t3, "player", False, "en", before, party={"me": [mine], "foe": [t1, t2, t3]},
                 mon_json=lambda side, m: {"name": m["label"]})
kinds = [(st["kind"], st["target"]) for st in a["steps"]]
assert kinds == [("attack", "foe"), ("faint", "foe"), ("switch", "foe"), ("hurt", "foe"), ("attack", "foe"),
                 ("faint", "foe"), ("switch", "foe")], kinds
assert a["steps"][2]["mon"] == {"name": "Pikachu"} and a["steps"][6]["mon"] == {"name": "Gengar"}
hp = [st["foe"] for st in a["steps"]]
full = 100.0
assert hp[0] == 0 and hp[2] == full and hp[3] == round(100 * (t2["max_hp"] - rock) / t2["max_hp"], 1) and hp[5] == 0, hp
assert hp[6] == full, hp                                           # Gengar comes in healthy

# U-turn / Volt Switch out and back in the same turn: the one that leaves brings nobody in by itself ("withdrew"), the
# next one in faints, then the first comes back and takes the rocks - in that order, each with its own HP
vs = run(build_pokemon("pikachu", level=50)); vs["side"] = "opp"; vs["label"] = "Pikachu"
mid = run(build_pokemon("gengar", level=50)); mid["side"] = "opp"; mid["label"] = "Gengar"; mid["current_hp"] = 0
rock = vs["max_hp"] // 8; vs["current_hp"] = vs["max_hp"] - rock
lines = ["Pikachu used Volt Switch for 30 DMG!", "Brock withdrew Pikachu!", "Brock sent out Gengar!",
         f"Makuhita used Knock Off for {mid['max_hp']} DMG!", "Gengar fainted!", "Brock sent out Pikachu!",
         f"Pointed stones dug into Pikachu! (-{rock} HP)"]
a = SC.animation(lines, mine, vs, "player", False, "en", {"me": dict(mine), "foe": dict(vs, current_hp=vs["max_hp"])},
                 party={"me": [mine], "foe": [vs, mid]}, mon_json=lambda side, m: {"name": m["label"]})
st = a["steps"]
assert "mon" not in st[1] and st[2]["mon"] == {"name": "Gengar"} and st[5]["mon"] == {"name": "Pikachu"}
assert [x["foe"] for x in st] == [full, full, full, 0, 0, full, round(100 * (vs["max_hp"] - rock) / vs["max_hp"], 1)]

# stat changes play as blocks: the rises together, then the drops together (Shell Smash); Calm Mind in one
lines = SC.group_stat_lines(["Omastar used Shell Smash!", "Omastar's Atk sharply rose!", "Omastar's SpA sharply rose!",
                             "Omastar's Spe sharply rose!", "Omastar's Def fell!", "Omastar's SpD fell!",
                             "Gardevoir's SpA rose!", "Gardevoir's SpD rose!", "Pikachu's Atk sharply rose!",
                             "Pikachu's Spe rose!", "Hariyama's Def fell!"])
assert lines == ["Omastar used Shell Smash!", "Omastar's Atk, SpA and Spe sharply rose!", "Omastar's Def and SpD fell!",
                 "Gardevoir's SpA and SpD rose!", "Pikachu's Atk sharply rose! Pikachu's Spe rose!", "Hariyama's Def fell!"], lines
from pokebot.i18n import tr
assert tr("Omastar's Atk, SpA and Spe sharply rose!", "es") == "¡Atk, SpA y Spe de Omastar subieron mucho!"
a = SC.animation(["Makuhita's Atk and Def rose!", "Makuhita's Spe fell!", "Gengar fainted! You earned 290 PokeCoins."],
                 mine, t3, "player", False, "en", party={"me": [mine], "foe": [t3]})
assert [(st["kind"], st.get("dir"), st["target"]) for st in a["steps"]] == \
    [("stat", "up", "me"), ("stat", "down", "me"), ("faint", None, "foe")], a["steps"]
assert SC.stat_deltas("Omastar's Atk, SpA and Spe sharply rose!") == {"atk": 2, "spa": 2, "spe": 2}
assert SC.stat_deltas("Pikachu's Atk sharply rose! Pikachu's Spe rose!") == {"atk": 2, "spe": 1}
# the HUD's stat tags step by step: Shell Smash from 0 -> the rises -> then the drops too
smasher = run(build_pokemon("pikachu", level=50)); smasher["side"] = "player"; smasher["label"] = "Pikachu"
smasher["stat_stages"].update({"atk": 2, "spa": 2, "spe": 2, "def": -1, "spd": -1})
start = dict(smasher, stat_stages={k: 0 for k in smasher["stat_stages"]})
lines = SC.group_stat_lines(["Pikachu used Shell Smash!", "Pikachu's Atk sharply rose!", "Pikachu's SpA sharply rose!",
                             "Pikachu's Spe sharply rose!", "Pikachu's Def fell!", "Pikachu's SpD fell!"])
a = SC.animation(lines, smasher, t3, "player", False, "en", {"me": start, "foe": dict(t3)},
                 party={"me": [smasher], "foe": [t3]}, tags_json=lambda side, m, st: sorted(k for k, v in st.items() if v))
assert a["start_tags"]["me"] == [] and a["steps"][1]["tags"]["me"] == ["atk", "spa", "spe"]
assert a["steps"][2]["tags"]["me"] == ["atk", "def", "spa", "spd", "spe"], a["steps"]

# hazards / screens / Substitute are drawn, not written: they come on the line that sets them
fx_end = {"me": SC.field_fx({"reflect": 4}), "foe": SC.field_fx({"stealth-rock": True, "spikes": 2})}
assert fx_end["foe"] == {"rocks": True, "spikes": 2, "toxic": 0, "web": False, "screens": []}
assert fx_end["me"]["screens"] == ["reflect"] and SC._side_chips({"reflect": 4, "tailwind": 2}, "en") == ["Reflect (4)", "Tailwind (2)"]
lines = ["Makuhita used Stealth Rock!", "Stealth Rock was set on the foe's side!", "Gengar used Reflect!",
         "Reflect took effect on Gengar's side!", "Makuhita used Substitute!", "Makuhita put up a substitute! (-25 HP)"]
gen = run(build_pokemon("gengar", level=50)); gen["side"] = "opp"; gen["label"] = "Gengar"
mine["substitute"] = 30
fx_end = {"me": SC.field_fx({}), "foe": SC.field_fx({"stealth-rock": True, "reflect": 5})}
a = SC.animation(lines, mine, gen, "player", False, "en", party={"me": [mine], "foe": [gen]}, fx=fx_end,
                 fx_start={"me": SC.field_fx({}), "foe": SC.field_fx({})})
assert a["start_fx"]["foe"]["rocks"] is False and a["steps"][1]["fx"] == {"foe": fx_end["foe"]}, a["steps"][1]
assert a["steps"][3]["fx"] == {"foe": fx_end["foe"]} and a["steps"][5]["sub"] == {"me": True}
assert a["start_sub"]["me"] is False
# a bounced hazard (Magic Bounce) lands on the user's own side, on its line
bouncer = dict(gen, label="Espeon")
lines = ["Makuhita's Stealth Rock was bounced back by Espeon's Magic Bounce!", "Stealth Rock was set on the foe's side!",
         "Espeon used Splash!", "But nothing happened!"]
fx_end = {"me": SC.field_fx({"stealth-rock": True}), "foe": SC.field_fx({})}
a = SC.animation(lines, mine, bouncer, "player", False, "en", party={"me": [mine], "foe": [bouncer]}, fx=fx_end,
                 fx_start={"me": SC.field_fx({}), "foe": SC.field_fx({})})
assert a["steps"][1]["fx"] == {"me": fx_end["me"]}, a["steps"]
# the weather overlay comes in on the line that sets it (Drizzle on entry, a move), not when the turn starts
assert SC.weather_change("Kyogre's Drizzle made it rain!") == "rain"
assert SC.weather_change("Harsh Sunlight began! (Gengar's Sunny Day)") == "sun"
assert SC.weather_change("The rain stopped.") == "" and SC.weather_change("Gengar used Rain Dance!") is None
lines = ["Makuhita used Stealth Rock!", "Stealth Rock was set on the foe's side!", "Gengar used Sunny Day!",
         "Harsh Sunlight began! (Gengar's Sunny Day)"]
a = SC.animation(lines, mine, gen, "player", False, "en", party={"me": [mine], "foe": [gen]}, weather=("rain", "sun"))
assert a["start_weather"] == "rain" and a["steps"][3]["weather"] == "sun"
assert all("weather" not in st for st in a["steps"][:3]), a["steps"]
a = SC.animation(lines[:2] + ["The rain stopped."], mine, gen, "player", False, "en",
                 party={"me": [mine], "foe": [gen]}, weather=("rain", None))
assert a["start_weather"] == "rain" and a["steps"][2]["weather"] is None
a = SC.animation(lines[:2], mine, gen, "player", False, "en", party={"me": [mine], "foe": [gen]}, weather=("sun", "sun"))
assert a["start_weather"] == "sun" and all("weather" not in st for st in a["steps"])
print("weather timing ok")
# a ball that fails, then the wild one sets Psychic Terrain and Reflect, faints to recoil...: nothing shows before its line
assert SC.terrain_change("Psychic Terrain spread across the battlefield!") == "psychic"
assert SC.terrain_change("Tapu Koko's Electric Surge set Electric Terrain!") == "electric"
assert SC.terrain_change("The psychic terrain faded.") == "" and SC.terrain_change("Gengar used Psychic!") is None
from pokebot.engine.ai import new_field
me2, foe2 = dict(mine, substitute=0), dict(gen)
fld = new_field([me2], foe2)
fld.update(terrain="psychic", terrain_turns=4, trick_room=4)
fld["sides"]["opp"]["reflect"] = 4
snap = {"player": dict(me2, stat_stages=dict(me2["stat_stages"])), "opp": dict(foe2, stat_stages=dict(foe2["stat_stages"])),
        "_wx": None, "_terrain": None, "_field": {}, "_chips": {"player": [], "opp": []},
        "_fx": {"player": SC.field_fx(None), "opp": SC.field_fx(None)}, "_balls": {"player": ["ok"], "opp": ["ok"]}}
lines = ["You threw a Poke Ball! Shake...", "Oh no! The Pokemon broke free!", "Gengar used Psychic Terrain!",
         "Psychic Terrain spread across the battlefield!", "Gengar used Trick Room!", "Gengar twisted the dimensions!",
         "Gengar used Reflect!", "Reflect took effect on Gengar's side!", "Gengar was badly poisoned!"]
foe2["status"] = "tox"
a = SC._anim((3, lines, snap), me2, foe2, "player", False, "en", {"player": [me2], "opp": [foe2]}, field=fld,
            fx={"me": SC.field_fx(fld["sides"]["player"]), "foe": SC.field_fx(fld["sides"]["opp"])})
st = a["steps"]
assert a["start_terrain"] is None and a["start_field"] == [] and a["start_chips"]["foe"] == [], a
assert all("terrain" not in x and "field" not in x for x in st[:3]), st[:3]
assert st[3]["terrain"] == "psychic" and st[3]["field"] == ["Psychic Terrain (4)"], st[3]
assert st[5]["field"] == ["Psychic Terrain (4)", "Trick Room (4)"], st[5]
assert "chips" not in st[5] and st[7]["chips"] == {"foe": ["Reflect (4)"]}, st[7]
assert a["start_balls"]["foe"] == ["ok"] and st[8]["balls"] == {"foe": ["status"]}, st[8]
# the EXP bar and the level wait for their lines
me2["exp"] = me2.get("exp", 0)
won = ["Makuhita used Close Combat for 999 DMG!", "Gengar fainted!", f"{me2['name']} gained 50 EXP!",
       f"{me2['name']} grew to Level 61!"]
then = dict(me2, stat_stages=dict(me2["stat_stages"]))
me3 = dict(me2, level=61)
foe2["current_hp"] = 0
a = SC._anim((4, won, {**snap, "player": then}), me3, foe2, "player", False, "en", {"player": [me3], "opp": [foe2]},
             field=new_field([me3], foe2))
assert a["start_level"] == 60 and a["steps"][3]["level"] == 61 and "exp" in a["steps"][2], a
assert a["steps"][1]["balls"] == {"foe": ["fainted"]} and a["start_balls"]["foe"] == ["ok"]
# the Exp. Share: a benched Pokemon's own "gained EXP" / "grew to Level" lines never move the active one's bar / level
shared = won[:3] + ["Pidgey gained 40 EXP!", "Pidgey grew to Level 12!"]
a = SC._anim((4, shared, {**snap, "player": then}), dict(me2), foe2, "player", False, "en", {"player": [me2], "opp": [foe2]},
             field=new_field([me2], foe2))
assert "exp" in a["steps"][2] and all("level" not in x and "exp" not in x for x in a["steps"][3:]), a["steps"]
bench = ["Makuhita used Close Combat for 999 DMG!", "Gengar fainted!", "Pidgey gained 40 EXP!", "Pidgey grew to Level 12!"]
a = SC._anim((4, bench, {**snap, "player": then}), dict(me2), foe2, "player", False, "en", {"player": [me2], "opp": [foe2]},
             field=new_field([me2], foe2))
assert all("level" not in x and "exp" not in x for x in a["steps"]), a["steps"]
# the battle's opening: an entry ability's terrain shows on its line, not before "Go!"
a = SC._anim((0, ["Go, Makuhita!", "Gengar's Psychic Surge set Psychic Terrain!"], None), me2, gen, "player", False,
             "en", {"player": [me2], "opp": [gen]}, field=fld)
assert a["start_terrain"] is None and a["steps"][1]["terrain"] == "psychic"
print("field timeline ok")
# an ability at work gets the games' banner on its step (once for a run of lines about it)
gya = run(build_pokemon("hariyama", level=50)); gya["side"] = "player"; gya["label"] = "Gyarados"; gya["ability"] = "Intimidate"
a = SC.animation(["Go, Gyarados!", "Gyarados's Intimidate cuts Gengar's Attack!", "Gengar's Atk fell!"], gya, gen,
                 "player", False, "en", party={"me": [gya], "foe": [gen]})
assert a["steps"][1]["ability"] == {"side": "me", "who": "Hariyama", "name": "Intimidate"} and "ability" not in a["steps"][2]
assert SC.art_png("rock1")[:4] == b"\x89PNG" and SC.art_png("nope") is None
# Mega Evolution: its own step carrying the new form, so one that Mega Evolves and faints the same turn is still seen
vs = run(build_pokemon("pikachu", level=50)); vs["side"] = "opp"; vs["label"] = "Pikachu"
mega = dict(vs, label="Mega Pikachu", current_hp=0)
a = SC.animation(["Pikachu Mega Evolved into Mega Pikachu!", f"Makuhita used Close Combat for {vs['max_hp']} DMG!",
                  "Mega Pikachu fainted!"], mine, mega, "player", False, "en",
                 {"me": dict(mine), "foe": dict(vs)}, party={"me": [mine], "foe": [mega]},
                 mon_json=lambda side, m: {"name": m["label"]})
st = a["steps"]
assert st[0]["kind"] == "form" and st[0]["target"] == "foe" and st[0]["mon"] == {"name": "Mega Pikachu"}, st[0]
assert [x["kind"] for x in st] == ["form", "attack", "faint"] and [x["foe"] for x in st] == [full, 0, 0]
# a rival's Mega (the log names the form without its tag), KOed and replaced the same turn: drawn as itself, never as
# the replacement (which would then seem to faint)
rmega = dict(vs, label="Mega Pikachu (rival)", current_hp=0)
nxt = dict(vs, label="Gengar (rival)", current_hp=vs["max_hp"])
a = SC.animation(["Pikachu (rival) Mega Evolved into Mega Pikachu!", f"Makuhita used Close Combat for {vs['max_hp']} DMG!",
                  "Mega Pikachu (rival) fainted!", "Bot sent out Gengar (rival)!"], mine, nxt, "player", False, "en",
                 {"me": dict(mine), "foe": dict(vs, label="Pikachu (rival)")}, party={"me": [mine], "foe": [rmega, nxt]},
                 mon_json=lambda side, m: {"name": m["label"]})
st = a["steps"]
assert [x["kind"] for x in st] == ["form", "attack", "faint", "switch"], st
assert st[0]["mon"] == {"name": "Mega Pikachu (rival)"} and st[3]["mon"] == {"name": "Gengar (rival)"}, st
# a form whose Pokemon can't be told (Ultra Burst, then replaced): no redraw rather than the replacement's picture
a = SC.animation(["Necrozma (rival) regained its true power through Ultra Burst!", "Ultra Necrozma (rival) fainted!",
                  "Bot sent out Gengar (rival)!"], mine, nxt, "player", False, "en",
                 {"me": dict(mine), "foe": dict(vs, label="Necrozma (rival)")},
                 party={"me": [mine], "foe": [dict(vs, label="Ultra Necrozma (rival)", current_hp=0), nxt]},
                 mon_json=lambda side, m: {"name": m["label"]})
assert a["steps"][0]["kind"] == "form" and "mon" not in a["steps"][0], a["steps"][0]
assert SC.animation(["Pikachu regained its true power through Ultra Burst!"], mine, dict(vs), "player", False, "en",
                    mon_json=lambda side, m: {"name": m["label"]})["steps"][0]["kind"] == "form"
# a replacement that Primal Reverts on entry, the turn its teammate fainted: the log calls it by its old name first
# ("sent out Kyogre!"), so the turn starts with the fainted one drawn, never with the end-of-turn Primal Kyogre
lun = dict(vs, label="Lunala", current_hp=0)
prim = dict(vs, label="Primal Kyogre", base_label="Kyogre", current_hp=vs["max_hp"])
a = SC.animation([f"Makuhita used Close Combat for {vs['max_hp']} DMG!", "Lunala fainted!", "Bot sent out Kyogre!",
                  "Kyogre's Blue Orb is reacting!", "Kyogre reverted to Primal Kyogre!"], mine, prim, "player", False, "en",
                 {"me": dict(mine), "foe": dict(vs, label="Lunala")}, party={"me": [mine], "foe": [lun, prim]},
                 mon_json=lambda side, m: {"name": m["label"]})
st = a["steps"]
assert [x["kind"] for x in st] == ["attack", "faint", "switch", None, "form"], st
assert st[2]["target"] == "foe" and st[4]["mon"] == {"name": "Primal Kyogre"}, st
assert SC._by_label({"opp": [prim]})["Kyogre"][1] is prim
# a mirror species: the rival's Groudon Primal Reverts on entry while the player also has a Groudon. "sent out Groudon
# (rival)!" must never redraw the player's side as their own Groudon (with or without the remembered base_label)
mygro = dict(mine, label="Groudon")
for base in (True, False):
    rg = dict(vs, label="Primal Groudon (rival)", current_hp=vs["max_hp"], **({"base_label": "Groudon (rival)"} if base else {}))
    a = SC.animation(["Bot withdrew Kyogre!", "Bot sent out Groudon (rival)!", "Groudon (rival)'s Red Orb is reacting!",
                      "Groudon (rival) reverted to Primal Groudon!"], mine, rg, "player", False, "en",
                     {"me": dict(mine), "foe": dict(vs, label="Kyogre (rival)")},
                     party={"me": [mine, mygro], "foe": [dict(vs, label="Kyogre (rival)"), rg]},
                     mon_json=lambda side, m: {"name": m["label"]})
    assert all(x["target"] != "me" for x in a["steps"]), a["steps"]
    if base:
        assert a["steps"][1]["target"] == "foe" and a["steps"][3]["mon"] == {"name": "Primal Groudon (rival)"}, a["steps"]
# a throw shown shake by shake: one step (one wobble) per line
a = SC.animation(["Ash threw a Great Ball!", "Shake... ", "Shake... ", "Aww! Gengar broke free!"], mine, mega, "player",
                 False, "en")
assert [(x["kind"], x.get("shakes")) for x in a["steps"]] == [("throw", None), ("shake", 1), ("shake", 1), ("free", None)]
# moves that don't land have their own steps: missed (the target dodges), failed / no effect (a shake), Protect (a shield)
a = SC.animation(["Makuhita's Close Combat missed!", "Pikachu used Counter... But it failed!", "Makuhita used Fake Out!",
                  "Fake Out can't affect Pikachu! (Psychic Terrain)", "It doesn't affect Pikachu...",
                  "Pikachu protected itself from Tackle!", "Makuhita used Tackle... it doesn't affect Pikachu!"],
                 mine, dict(vs), "player", False, "en")
got = [(x["kind"], x["target"]) for x in a["steps"]]
assert got == [("miss", "foe"), ("nope", "foe"), ("move", None), ("nope", "foe"), ("nope", "foe"), ("protect", "foe"),
               ("nope", "foe")], got
# a critical capture: its own step (the ball flares), then straight to Gotcha (no shake)
a = SC.animation(["Ash threw a Poke Ball!", "A critical capture!", "Gotcha! Gengar was caught!"], mine, mega,
                 "player", False, "en")
assert [(x["kind"], x.get("shakes")) for x in a["steps"]] == [("throw", None), ("critical", None), ("caught", None)], a["steps"]

# the catch formula: no critical capture with 30 species or fewer; with many, about floor(value * 2.5 / 6) / 256; a
# critical capture shows one shake
import random as _r
from pokebot.engine.ai import attempt_catch, critical_multiplier
assert critical_multiplier(0) == 0 and critical_multiplier(30) == 0 and critical_multiplier(31) == 0.5
assert critical_multiplier(601) == 2.5 and critical_multiplier(200) == 1.0
_r.seed(3)
assert not any(attempt_catch(10, 100, 45, None, 1.0, species_caught=10)[2] for _ in range(500))
rolls = [attempt_catch(1, 100, 255, "slp", 1.0, species_caught=700) for _ in range(2000)]   # (asleep: a sure catch)
crits = [r for r in rolls if r[2]]
assert 650 < len(crits) < 1000, len(crits)                          # ~106/256 of the throws
assert all(r[0] == 0 and r[1] for r in crits)                         # no shake, always caught
_r.seed(5)
hard_crits = [r for r in (attempt_catch(100, 100, 3, None, 1.0, species_caught=900) for _ in range(6000)) if r[2]]
assert hard_crits and all(r[0] == 0 and r[1] for r in hard_crits)     # even a hard species: a critical always catches
# a non-legendary is almost a sure catch (~95%) even at full HP with a hard species; legendaries keep the games' odds
easy = sum(attempt_catch(100, 100, 3, None, 1.0)[1] for _ in range(4000))
hard = sum(attempt_catch(100, 100, 3, None, 1.0, legendary=True)[1] for _ in range(4000))
assert 3650 < easy < 3950 and 280 < hard < 520, (easy, hard)                   # legendaries: ~10% at full HP...
best = sum(attempt_catch(1, 100, 3, "slp", 2.0, legendary=True)[1] for _ in range(4000))
assert 2600 < best < 3050, best                                                   # ...~70% at best, never sure
assert all(attempt_catch(100, 100, 3, None, 255.0, legendary=True)[1] for _ in range(300))   # the Master Ball still is
# ---- a mirror match: "Pikachu" is inside "Pikachu (rival)", and a line about the rival's must never move yours ----
from pokebot.activity_scene import _switch_side
_L = {"me": ["Pikachu", "Gengar"], "foe": ["Pikachu (rival)", "Onix"]}
assert _switch_side("Brock sent out Pikachu (rival)!", _L) == "foe"
assert _switch_side("Pointed stones dug into Pikachu (rival)! (-12 HP)", _L) == "foe"
assert _switch_side("It doesn't affect Pikachu (rival)...", _L) == "foe"
assert _switch_side("Go, Pikachu!", _L) == "me" and _switch_side("Pointed stones dug into Pikachu! (-12 HP)", _L) == "me"
print("mirror names ok")
print("ACTIVITY SCENE TESTS PASSED")
# team preview (ranked / PvP): the rival's whole team is shown, not closed balls for the ones not seen yet
_a, _b = dict(vs, label="Pikachu (rival)"), dict(vs, label="Gengar (rival)")
assert SC._team([_a, _b], _a, False, set(), "en")[1] == {"hidden": True}
assert "sprite" in SC._team([_a, _b], _a, False, set(), "en", preview=True)[1]
from pokebot.views.boss_battle import BossBattleView
from pokebot.views.gym_battle import GymBattleView
from pokebot.views.wild_battle import BattleView
assert GymBattleView.TEAM_PREVIEW and BossBattleView.TEAM_PREVIEW and not getattr(BattleView, "TEAM_PREVIEW", False)
print("TEAM PREVIEW OK")
# a Terastallized Pokemon: only its "Tera <type>" tag, not its original types too
_t = SC._mon(dict(vs, terastallized=True, tera_type="Water"), True, "en", False)
assert _t["types"] == [] and any(tg["text"] == "Tera Water" for tg in _t["tags"]), _t
print("TERA HUD OK")
# Terastallizing mid-turn: the HUD shows the Tera type from that line on (not only when the turn ends)
_tm = dict(mine, terastallized=True, tera_type="Fighting")
_tags = lambda side, m, st: [tg["text"] for tg in SC._tags(m, "en", st)]
a = SC.animation(["Makuhita terastallized into the Fighting type!", "Makuhita used Tackle for 10 DMG!"],
                 _tm, vs, "player", False, "en", {"me": dict(mine), "foe": dict(vs)},
                 party={"me": [_tm], "foe": [vs]}, tags_json=_tags)
_s = a["steps"][0]
assert _s["kind"] == "tera" and _s["types"] == {"me": []} and "Tera Fighting" in _s["tags"]["me"], _s
assert "Tera Fighting" not in a["start_tags"]["me"] and "tera" not in _s, a["start_tags"]
print("TERA STEP OK")
# no shiny chains any more (flat 1/8192, Dec 17)
assert "shiny_chain" not in open("../../pokebot/activity_scene.py").read()
# met on an egg route: its egg groups by their own names (species_egg_groups -> scene "eggs")
from pokebot.activity_scene import _egg_names
assert _egg_names(["water1", "ground"], "en") == ["Water 1", "Field"] and _egg_names(["ground"], "es") == ["Campo"]
assert _egg_names(None, "en") is None and _egg_names([], "es") is None
import asyncio as _asy, pokebot.api as _api2
from pokebot.views.wild_battle import species_egg_groups
_old_egg = _api2.get_egg_info
async def _fake_egg(name): return {"egg_groups": ["water1", "monster"]} if name == "squirtle" else {"egg_groups": []}
_api2.get_egg_info = _fake_egg
assert _asy.run(species_egg_groups({"id": 7, "species": "squirtle"})) == ["water1", "monster"]
assert _asy.run(species_egg_groups({"id": 172, "species": "pichu"})) == ["no-eggs"]
_api2.get_egg_info = _old_egg
# overworld abilities in wild battles: Trace anywhere in the party shows the wild ability
from pokebot.views.wild_battle import overworld_reveal
_wild = dict(vs, ability="Levitate")
assert SC._mon(_wild, False, "en", False)["ability"] is None
overworld_reveal([{"ability": "Water Absorb"}], _wild)
assert not _wild.get("ability_revealed")
overworld_reveal([{"ability": "Water Absorb"}, {"ability": "Synchronize"}, {"ability": "Trace"}], _wild)
assert SC._mon(_wild, False, "en", False)["ability"] == "Levitate"
assert _wild["traced"]                                              # the battle screen's Trace box: its ability, (HA)
_src = open("../../pokebot/activity_scene.py").read()
assert '"trace": None if pvp or not foe.get("traced")' in _src and '"hidden": bool(foe.get("is_hidden_ability"))' in _src
assert "overworld_reveal(party_pokes, opp)" in open("../../pokebot/views/wild_battle.py").read()
print("OVERWORLD REVEAL OK")
# move buttons show the power a move hits with now (Hex on a statused foe, Facade, Eruption at low HP...)
from pokebot.activity_play import _move_facts
_att = run(build_pokemon("pikachu", level=50)); _dfn = run(build_pokemon("hariyama", level=50))
_fld = new_field([_att], _dfn)
_hex = {"slug": "hex", "name": "Hex", "class": "special", "power": 65, "accuracy": 100, "type": "Ghost", "pp": 10}
assert _move_facts(_att, _hex, "en", _dfn, _fld)["power"] == 65
_dfn["status"] = "par"
_f = _move_facts(_att, _hex, "en", _dfn, _fld)
assert _f["power"] == 130 and _f["base"] == 65, _f
_spout = {"slug": "water-spout", "name": "Water Spout", "class": "special", "power": 150, "accuracy": 100, "type": "Water", "pp": 5}
_att["max_hp"], _att["current_hp"] = 200, 100            # (an even max HP: half is exact)
assert _move_facts(_att, _spout, "en", _dfn, _fld)["power"] == 75
assert _move_facts(_att, _spout, "en")["power"] == 150                     # no foe known: the listed power
# what the player can't know about the foe makes a range: its Speed (Electro Ball), an unrevealed ability (Heavy Metal
# for Low Kick), an unseen item (Knock Off); a species with one ability shows it, others list what it could be
from pokebot.engine.hints import power_range, possible_abilities, known_ability_of, speed_range
_att["current_hp"] = _att["max_hp"]; _dfn["status"] = None
_dfn["forms"]["base"] = {**_dfn["forms"]["base"], "std_abilities": ["Thick Fat", "Guts"], "hidden_abilities": ["Heavy Metal"]}
_dfn["ability"], _dfn["weight"] = "Guts", 2538            # 253.8 kg; Heavy Metal would double it
assert possible_abilities(_dfn) == ["Thick Fat", "Guts", "Heavy Metal"] and known_ability_of(_dfn) is None
_lo, _hi = speed_range(_dfn)
assert _lo < _dfn["speed"] < _hi
_mv = lambda slug, pw: {"slug": slug, "name": slug, "class": "special", "power": pw, "accuracy": 100, "type": "Electric", "pp": 10}
_att["speed"] = 2 * _lo                                  # (fixed, not rolled: 2x its slowest, slower than its fastest)
assert _att["speed"] < _hi and power_range(_att, _dfn, _mv("electro-ball", 1), _fld) == (40, 80), (_lo, _hi)
assert power_range(_att, _dfn, _mv("low-kick", 1), _fld) == (120, 120)
_dfn["weight"] = 600                                       # 60 kg: 80, or 100 with Heavy Metal (120 kg)
assert power_range(_att, _dfn, _mv("low-kick", 1), _fld) == (80, 100)
_dfn["ability_revealed"] = True
assert power_range(_att, _dfn, _mv("low-kick", 1), _fld) == (80, 80)
assert power_range(_att, _dfn, _mv("knock-off", 65), _fld) == (65, 97)
_dfn["held_item"], _dfn["item_revealed"] = "leftovers", "leftovers"
assert power_range(_att, _dfn, _mv("knock-off", 65), _fld) == (97, 97)
_f = _move_facts(_att, _mv("electro-ball", 1), "en", _dfn, _fld)
assert (_f["power"], _f["power_max"], _f["stab"]) == (60, 120, 1.5), _f      # STAB counted in (Electric Pikachu)
assert _move_facts(_att, _mv("thunderbolt", 90), "en", _dfn, _fld)["power_max"] is None
# the owner's case: a weak move of the Tera Type hits with 60 power, x Tera STAB = 90 on the button; with Terastallize
# toggled on (gimmick_preview) the buttons show it already, and the real Pokemon doesn't change
from pokebot.engine.hints import gimmick_preview
_swipe = {"slug": "false-swipe", "name": "False Swipe", "class": "physical", "power": 40, "accuracy": 100, "type": "Normal", "pp": 40}
_att["tera_type"] = "Normal"
_f = _move_facts(_att, _swipe, "en", _dfn, _fld)
assert (_f["power"], _f["stab"]) == (40, None), _f
_p2, _d2, _f2 = gimmick_preview(_att, _dfn, _fld, tera=True)
assert not _att.get("terastallized") and _att["types"] == ["Electric"] and _p2["terastallized"]
_f = _move_facts(_p2, _swipe, "en", _d2, _f2)
assert (_f["power"], _f["base"], _f["stab"]) == (90, 40, 1.5), _f
assert _move_facts(_p2, _mv("thunderbolt", 90), "en", _d2, _f2)["power"] == 135     # its own type keeps x1.5
assert gimmick_preview(_att, _dfn, _fld) == (_att, _dfn, _fld)                         # untoggled: the real ones
_att["terastallized"], _att["pre_tera_types"], _att["types"] = True, ["Electric"], ["Normal"]
assert _move_facts(_att, _swipe, "en", _dfn, _fld)["power"] == 90
_att["terastallized"], _att["types"] = False, ["Electric"]
_att.pop("pre_tera_types")
_dfn["ability_revealed"] = False
assert SC._mon(_dfn, False, "en", False)["ability"] is None
assert SC._mon(_dfn, False, "en", False)["abilities"] == ["Thick Fat", "Guts", "Heavy Metal"]
_dfn["forms"]["base"] = {**_dfn["forms"]["base"], "std_abilities": ["Guts"], "hidden_abilities": []}
assert SC._mon(_dfn, False, "en", False)["ability"] == "Guts"      # only one possible: shown as known
assert SC._mon(_dfn, False, "en", False)["abilities"] is None
print("POWER RANGE OK")
from pokebot.activity_api import site_url
assert site_url() == "https://quintetmon.baryonyx-sun.ts.net/"                  # Home's download banner goes there
_js = open("../../pokebot/activity/app.js", encoding="utf-8").read()
assert "${dlBanner()}" in _js and "if (NATIVE || DESKTOP" in _js
# the moves sheet: each move's effect in a few words (move_short: rules + data/move_short.json), and its max PP
from pokebot.activity_api import move_desc, move_json, dexinfo
from pokebot import move_short
assert move_desc("spore", "en") == "Sleeps the target" and move_desc("spore", "es") == "Duerme al objetivo"
assert move_desc("mach-punch", "en") == "+1 priority" and move_desc("mach-punch", "es") == "Prioridad +1"
assert move_desc("swagger", "en") == "Target Atk +2, confuses"
assert move_desc("flamethrower", "es") == "10% quemadura" and move_desc("tackle", "en") == ""
assert move_desc("vice-grip", "en") == "" and move_desc("no-such-move", "es") == ""
_mj = move_json({"slug": "spore", "name": "Spore", "type": "Grass", "class": "status", "pp": 15}, lang="es")
assert _mj["desc"] == "Duerme al objetivo" and _mj["pp"] == 24
_gaps = {s for m in dexinfo()["moves"] if not m.get("z") for s in move_short.unknown(m.get("desc") or "")}
assert not _gaps, sorted(_gaps)[:10]                                       # every real move has a short text
print("MOVE DESC OK")

# ---- the rival's Pokemon read like Showdown: "The opposing Pikachu", "¡El Pikachu rival ...!" ----
assert SC.opposing("Pikachu (rival) used Thunderbolt!", "en") == "The opposing Pikachu used Thunderbolt!"
assert SC.opposing("It doesn't affect Mega Pikachu (rival)...", "en") == "It doesn't affect the opposing Mega Pikachu..."
assert SC.opposing("Bot sent out Gengar (rival)!", "en") == "Bot sent out Gengar!"
assert SC.opposing("¡Pikachu (rival) usó Rayo!", "es") == "¡El Pikachu rival usó Rayo!"
assert SC.opposing("Le dio a Pikachu (rival)", "es") == "Le dio al Pikachu rival"
assert SC.opposing("Pikachu used Tackle!", "en") == "Pikachu used Tackle!"
print("OPPOSING OK")

# ---- nothing shows before it happens ----
# a form an ability switches (Hunger Switch at the end of the turn): its own "form" step, after the attack
hun = dict(vs, label="Pikachu", stat_stages=dict(vs["stat_stages"]))
a = SC.animation([f"Makuhita used Close Combat for 5 DMG!", "Pikachu switched to Hangry Mode!"], mine, hun, "player", False,
                 "en", {"me": dict(mine), "foe": dict(hun)}, party={"me": [mine], "foe": [hun]},
                 mon_json=lambda side, m: {"name": m["label"]})
assert [x["kind"] for x in a["steps"]] == ["attack", "form"] and a["steps"][1]["target"] == "foe", a["steps"]
for line in ("Darmanitan changed to Zen Mode!", "Mimikyu's disguise was busted!", "Aegislash changed to Blade Forme!",
             "Wishiwashi formed a school!", "Minior's shields were shattered!", "Eiscue changed to Noice Face!"):
    assert SC.FORM.search(line), line
# a status shows from its own line: none at the start, burned after "was burned!" (and gone after a cure)
tags = lambda side, m, stages: [m.get("status") or "-"]
calm = dict(vs, status=None, stat_stages=dict(vs["stat_stages"]))
a = SC.animation(["Makuhita used Will-O-Wisp!", "Pikachu was burned!"], mine, dict(calm, status="brn"), "player", False,
                 "en", {"me": dict(mine), "foe": dict(calm)}, party={"me": [mine], "foe": [dict(calm, status="brn")]},
                 tags_json=tags)
assert a["start_tags"]["foe"] == ["-"] and a["steps"][1]["tags"]["foe"] == ["brn"], (a["start_tags"], a["steps"])
a = SC.animation(["Pikachu woke up!", "Pikachu used Tackle!"], mine, dict(calm), "player", False, "en",
                 {"me": dict(mine), "foe": dict(calm, status="slp")}, party={"me": [mine], "foe": [dict(calm)]},
                 tags_json=tags)
assert a["start_tags"]["foe"] == ["slp"] and a["steps"][0]["tags"]["foe"] == ["-"], (a["start_tags"], a["steps"])
print("NO SPOILERS OK")

# ---- team icon tooltips: yours in full, the rival's only what was seen; Speed as a range; the next poison tick ----
_me = {"label": "Breloom", "name": "Breloom", "level": 50, "types": ["Grass", "Fighting"], "current_hp": 100, "max_hp": 160,
       "status": "tox", "tox_count": 3, "ability": "poison-heal", "is_hidden_ability": True, "held_item": "toxic-orb",
       "attack": 200, "defense": 100, "special-attack": 60, "special-defense": 80, "speed": 120,
       "stat_stages": {"attack": 1}, "moves": [{"slug": "spore", "name": "Spore", "pp": 15, "max_pp": 15}]}
_t = SC._tip(_me, True, "en")
assert _t["hp"] == [100, 160] and _t["ability"][1] and _t["stats"]["speed"] == 120 and _t["boosts"] == {"attack": 1}
assert _t["tick"] == 12.5 and _t["moves"][0][0] == "Spore"                     # Poison Heal: +1/8
_foe = {**_me, "ability": "cute-charm", "status": "tox", "tox_count": 3, "revealed": [], "held_item": "leftovers",
        "base_stats": {"speed": 100}, "level": 50}
_f = SC._tip(_foe, False, "en")
assert _f["hp"] is None and _f["item"] is None and _f["moves"] == [] and "stats" not in _f
assert _f["speed"] == [94, 167], _f["speed"]                                   # 0 IV / 0 EV / -Spe .. 31 / 252 / +Spe
assert _f["tick"] == -18.8, _f["tick"]                                         # toxic, 3rd turn: 3/16
# on the field: the stats as they stand now (stat stages + Quark Drive on its highest stat + paralysis)
_qd = {**_me, "ability": "quark-drive", "status": "par", "held_item": None, "turns_out": 1, "types": ["Electric"],
       "stat_stages": {"atk": 1, "def": 0, "spa": 0, "spd": -1, "spe": 0, "accuracy": 0, "evasion": 0}}
_t = SC._tip(_qd, True, "en", {"terrain": "electric", "sides": {"player": {"tailwind": 0}, "opp": {"tailwind": 0}}})
assert _t["now"] == {"attack": 390, "special-defense": 53, "speed": 60}, _t["now"]    # 200 x1.5 x1.3; 80 x2/3; 120 / 2
assert "now" not in SC._tip(_qd, True, "en")                                   # on the bench: plain stats
_t = SC._tip(dict(_qd, ability="pressure", status=None, stat_stages={k: 0 for k in _qd["stat_stages"]}), True, "en", {"sides": {"player": {"tailwind": 0}, "opp": {"tailwind": 0}}})
assert _t["now"] is None                                                       # nothing changed: no arrows
# Quark Drive / Protosynthesis: the HUD box with the boosted stat shows from the line that names it, never before
from pokebot.engine import core as _core
from pokebot.rendering import battle_tags as _bt
_iv = {**_me, "label": "Iron Valiant", "ability": "Quark Drive", "status": None, "held_item": None, "turns_out": 1,
       "paradox_announced": False, "stat_stages": {k: 0 for k in ("atk", "def", "spa", "spd", "spe", "accuracy", "evasion")}}
_pk = dict(_iv, label="Pikachu", ability="Static")
_fd = {"sides": {"player": {"tailwind": 0}, "opp": {"tailwind": 0}}, "active": {"player": _iv, "opp": _pk}}
_lg = []
_core.set_terrain(_fd, "electric", _lg, "An electric current ran across the battlefield!")
assert _lg[-1] == "Iron Valiant's Quark Drive boosted its Atk!" and _iv["paradox_stat"] == "atk", _lg
assert ("Quark Drive: Atk", (214, 160, 20)) in _bt(_iv)
_fd["terrain"] = None
_core.announce_paradox_boost(_iv, _fd, _lg)
assert _lg[-1] == "The effects of Iron Valiant's Quark Drive wore off!" and _iv["paradox_stat"] is None
# Booster Energy: the boosted stat is named on the same entry, not at the end of the next turn
from pokebot.battle_items import apply_on_entry_item as _entry
_be = dict(_iv, held_item="booster-energy", paradox_announced=False, paradox_stat=None, booster_active=False)
_lg = []
_entry(_be, {"sides": _fd["sides"], "active": {"player": _be}}, _lg)
assert _lg == ["Iron Valiant's Booster Energy activated its Quark Drive!", "Iron Valiant's Quark Drive boosted its Atk!"], _lg
assert _be["paradox_stat"] == "atk"
_tj = lambda side, mon, st: [t[0] for t in _bt({**mon, "stat_stages": st})]
_a = SC.animation(["Pikachu used Electric Terrain!", "An electric current ran across the battlefield!",
                   "Iron Valiant's Quark Drive boosted its Atk!"], dict(_iv, paradox_stat="atk"), dict(_pk), "player", False,
                  "en", {"me": dict(_iv), "foe": dict(_pk)}, party={"me": [dict(_iv, paradox_stat="atk")], "foe": [dict(_pk)]},
                  tags_json=_tj)
assert _a["start_tags"]["me"] == [] and _a["steps"][2]["tags"]["me"] == ["Quark Drive: Atk"], (_a["start_tags"], _a["steps"])
print("team tooltips ok")

# ---- the team preview (Showdown's): both teams with their tooltips, your lead as buttons ----
import discord
class _PV:                                   # a boss / gym leader's preview once Fight! was pressed (PreviewFightView)
    THEME = 3
    def __init__(self):
        self.party, self.team, self.slots = [dict(me), dict(foe)], [dict(nxt)], [2, 5]
        sel = discord.ui.Select(placeholder=SC.LEAD_PLACEHOLDER, options=[discord.SelectOption(label="a", value="2"),
                                                                           discord.SelectOption(label="b", value="5")])
        self.children = [sel]
    def opponent_name(self): return "Brock"
class _M:
    def __init__(self, v): self.view, self.battle = v, None
pv = SC.preview_json(_M(_PV()), 1, "en")
assert pv["foe_name"] == "Brock" and pv["background"] == "/api/play/bg/3.png" and pv["chosen"] is None
assert [m["lead"] for m in pv["me"]] == ["2", "5"]
assert len(pv["foe"]) == 1 and not pv["foe"][0].get("hidden")       # the whole team is shown
assert pv["foe"][0]["tip"]["hp"] is None and "stats" not in pv["foe"][0]["tip"]               # the rival: only what is known
assert pv["me"][0]["tip"]["stats"]                                                          # yours in full
assert SC.preview_json(_M(type("V", (), {"children": []})()), 1, "en") is None                # no preview: nothing
print("team preview ok")

# PvP: a whole order picked at team preview is applied when the battle opens (the first leads)
from pokebot import pvp as PVP
class _B: pass
_b = _B(); _b.parties = {"player": ["a", "b", "c"]}; _b.field = {"parties": {"player": ["a", "b", "c"]}}
_b.__dict__["orders"] = {"player": [2, 0]}; _b.leads = {"player": 2}
PVP.PvPBattleView.apply_orders(_b)
assert _b.parties["player"] == ["c", "a", "b"] == _b.field["parties"]["player"] and _b.leads["player"] == 0
print("team order ok")

# HP lines the scene used to miss: confusion's self-hit names nobody, a faint after an explosion / Destiny Bond, Pain
# Split / Rest / Belly Drum amounts. Played forwards, the bars end where the battle is.
me_ = {"label": "Pawmi", "name": "Pawmi", "current_hp": 0, "max_hp": 100}
foe_ = {"label": "Spheal (rival)", "name": "Spheal", "current_hp": 40, "max_hp": 100}
a = SC.animation(["Spheal (rival) is confused!", "It hurt itself in its confusion! (-20 HP)",
                  "Pawmi used Self-Destruct for 40 DMG!", "Pawmi fainted from the explosion!", "Pawmi fainted!"],
                 me_, foe_, "player", False, "en", {"me": dict(me_, current_hp=70), "foe": dict(foe_, current_hp=100)})
assert a["steps"][1]["foe"] == 80.0 and a["steps"][-1]["me"] == 0 and a["steps"][-1]["foe"] == 40.0, a["steps"]
me_ = {"label": "Pawmi", "name": "Pawmi", "current_hp": 50, "max_hp": 100}
foe_ = {"label": "Cleffa (rival)", "name": "Cleffa", "current_hp": 50, "max_hp": 100}
a = SC.animation(["Cleffa (rival) used Pain Split!", "The battlers shared their pain!", "Pawmi lost HP! (-30 HP)",
                  "Cleffa (rival) restored HP! (+30 HP)"],
                 me_, foe_, "player", False, "en", {"me": dict(me_, current_hp=80), "foe": dict(foe_, current_hp=20)})
assert a["steps"][1]["me"] == 80 and a["steps"][2]["me"] == 50 and a["steps"][3]["foe"] == 50.0, a["steps"]
print("scene hp lines ok")

# statuses and stat stages on the right line: Rest's sleep (a line that also heals), Synchronize passing it back, Haze /
# Psych Up setting stages outright
tj = lambda side, m, stages: {"st": m.get("status"), "stages": {k: v for k, v in stages.items() if v}}
z = {k: 0 for k in ("atk", "def", "spa", "spd", "spe", "accuracy", "evasion")}
me_ = {"label": "Maractus", "name": "Maractus", "current_hp": 100, "max_hp": 100, "status": "slp", "stat_stages": dict(z)}
foe_ = {"label": "Alcremie (rival)", "name": "Alcremie", "current_hp": 100, "max_hp": 100, "status": None,
        "stat_stages": dict(z, spd=-2)}
a = SC.animation(["Maractus used Rest!", "Maractus fell asleep and restored all its HP! (+40 HP)",
                  "Alcremie (rival) used Psych Up!", "Alcremie (rival) copied Maractus's stat changes!"],
                 dict(me_, stat_stages=dict(z, spd=-2)), foe_, "player", False, "en",
                 {"me": dict(me_, current_hp=60, status=None, stat_stages=dict(z, spd=-2)),
                  "foe": dict(foe_, stat_stages=dict(z))}, tags_json=tj)
assert a["start_tags"]["me"]["st"] is None and a["steps"][1]["tags"]["me"]["st"] == "slp", a
assert "foe" not in a["steps"][1].get("tags", {}) and a["steps"][3]["tags"]["foe"]["stages"] == {"spd": -2}, a
a = SC.animation(["Ribombee (rival) used Stun Spore!", "Musharna was paralyzed! It may be unable to move!",
                  "Ribombee (rival) was paralyzed by Musharna's Synchronize!"],
                 {"label": "Musharna", "current_hp": 9, "max_hp": 9, "status": "par", "stat_stages": dict(z)},
                 {"label": "Ribombee (rival)", "current_hp": 9, "max_hp": 9, "status": "par", "stat_stages": dict(z)},
                 "player", False, "en",
                 {"me": {"label": "Musharna", "current_hp": 9, "max_hp": 9, "status": None, "stat_stages": dict(z)},
                  "foe": {"label": "Ribombee (rival)", "current_hp": 9, "max_hp": 9, "status": None, "stat_stages": dict(z)}},
                 tags_json=tj)
assert a["start_tags"]["foe"]["st"] is None and a["steps"][2]["tags"]["foe"]["st"] == "par", a
print("scene tags ok")
a = SC.animation(["Comfey (rival) used Aromatherapy!", "A soothing bell cured the team's status conditions!"],
                 {"label": "Bisharp", "current_hp": 9, "max_hp": 9, "status": None, "stat_stages": dict(z)},
                 {"label": "Comfey (rival)", "current_hp": 9, "max_hp": 9, "status": None, "stat_stages": dict(z)},
                 "player", False, "en",
                 {"me": {"label": "Bisharp", "current_hp": 9, "max_hp": 9, "status": None, "stat_stages": dict(z)},
                  "foe": {"label": "Comfey (rival)", "current_hp": 9, "max_hp": 9, "status": "par", "stat_stages": dict(z)}},
                 tags_json=tj)
assert a["start_tags"]["foe"]["st"] == "par" and a["steps"][1]["tags"]["foe"]["st"] is None, a
print("team cure ok")
# a terrain ending is not the weather ending (the sun overlay vanished when the terrain faded)
assert SC.weather_change("The electric terrain faded.") is None and SC.terrain_change("The electric terrain faded.") == ""
assert SC.weather_change("The sunlight faded.") == ""
print("terrain end ok")

# party balls: confusion isn't a status, Rest's sleep is (on a line that heals), Mental Herb cures no status, Natural
# Cure clears it as the Pokemon leaves; Tailwind's chip shows on its line
assert not SC.CURED.search("Archaludon's Mental Herb cured it!") and SC.CURED.search("Pikachu's Cheri Berry cured it!")
_m = lambda lab, hp=5, st=None: {"label": lab, "name": lab, "current_hp": hp, "max_hp": 5, "status": st, "stat_stages": dict(z)}
me1, me2 = _m("Swablu"), _m("Garchomp")
fo1 = _m("Sableye")
lines = ["Sableye used Swagger!", "Swablu's Atk sharply rose!", "Swablu became confused!", "Come back, Swablu!", "Go, Garchomp!"]
a = SC.animation(lines, me2, fo1, "player", False, "en", {"me": dict(me1), "foe": dict(fo1)},
                 party={"me": [me1, me2], "foe": [fo1]})
SC._timeline(a, lines, {"_balls": {"player": ["status", "ok"], "opp": ["ok"]}}, me2, "player", False, "en",
             {"player": [me1, me2], "opp": [fo1]}, {"sides": {}})
balls = [st.get("balls") for st in a["steps"]]
assert balls[2] is None and balls[3] == {"me": ["ok", "ok"]}, balls     # confusion: nothing; leaving: Natural Cure
assert SC.fx_target("Tailwind took effect on Tranquill's side!", "me", {"me": ["Tranquill"], "foe": []}) == "me"
# two of one species share a label: the ball that falls is the one that fainted (the second Pikachu here)
pk1, pk2, fo2 = _m("Pikachu"), _m("Pikachu", hp=0), _m("Sableye")
lines = ["Sableye used Shadow Ball for 5 DMG!", "Pikachu fainted!"]
a = SC.animation(lines, pk2, fo2, "player", False, "en", {"me": dict(pk2, current_hp=5), "foe": dict(fo2)},
                 party={"me": [pk1, pk2], "foe": [fo2]})
SC._timeline(a, lines, {"_balls": {"player": ["ok", "ok"], "opp": ["ok"]}}, pk2, "player", False, "en",
             {"player": [pk1, pk2], "opp": [fo2]}, {"sides": {}})
assert a["steps"][1]["balls"] == {"me": ["ok", "fainted"]}, a["steps"]
# Healing Wish cures the one coming in, Revival Blessing brings a fainted ball back, each on its line
hw1, hw2, hw3 = _m("Mesprit", hp=0), _m("Audino"), _m("Chi-Yu")
fo3 = _m("Ninetales")
lines = ["Mesprit used Healing Wish!", "Mesprit fainted!", "Go, Audino!", "The healing wish came true for Audino!",
         "Pawmot used Revival Blessing!", "Mesprit was revived and is ready to fight again!"]
hw1["current_hp"] = 2
a = SC.animation(lines, hw2, fo3, "player", False, "en", {"me": dict(hw1, current_hp=5), "foe": dict(fo3)},
                 party={"me": [hw1, hw2, hw3], "foe": [fo3]})
SC._timeline(a, lines, {"_balls": {"player": ["ok", "status", "ok"], "opp": ["ok"]}}, hw2, "player", False, "en",
             {"player": [hw1, hw2, hw3], "opp": [fo3]}, {"sides": {}})
b = [st.get("balls") for st in a["steps"]]
assert b[1] == {"me": ["fainted", "status", "ok"]} and b[3] == {"me": ["fainted", "ok", "ok"]}, b
assert b[5] == {"me": ["ok", "ok", "ok"]}, b
assert SC.fx_target("Mr. Rime's Screen Cleaner removed all screens!", "foe", {"me": [], "foe": ["Mr. Rime"]}) == "both"
print("balls ok")


# the Pokedex shows a species' Explore rarity (Dec 16) and Heatranite is an epic ("very rare") drop
from pokebot.loot import rarity_of as _item_rarity
assert _item_rarity("heatranite") == "epic"
from pokebot.wild import rarity_of as _wild_rarity
assert _wild_rarity(1, {"capture_rate": 45}) == "very_rare" and _wild_rarity(150, {"capture_rate": 3}) == "legendary"
import os
_src = open(os.path.join(os.path.dirname(__file__), "..", "..", "pokebot", "activity", "app.js"), encoding="utf-8").read()
assert _src.count("dexTiers:") == 2 and '"rarity": await family_rarity(' in open(os.path.join(os.path.dirname(__file__), "..", "..", "pokebot", "activity_api.py"), encoding="utf-8").read()
print("dex rarity ok")
# wild battles: the foe's rarity next to its name (views/wild_battle.start_wild_battle -> scene "foe" -> hudHtml)
assert '"rarity": None if pvp else foe.get("rarity")' in open(os.path.join(os.path.dirname(__file__), "..", "..", "pokebot", "activity_scene.py"), encoding="utf-8").read()
assert '!own && m.rarity' in _src
print("hud rarity ok")
# a whole evolution family shares its first stage's rarity (wild.family_rarity, Dec 16)
import pokebot.wild as _W
_SP = {"pidgey": {"capture_rate": 255, "evolves_from": None}, "pidgeotto": {"capture_rate": 120, "evolves_from": "pidgey"},
       "pidgeot": {"capture_rate": 45, "evolves_from": "pidgeotto"}, "dratini": {"capture_rate": 45, "evolves_from": None},
       "dragonite": {"capture_rate": 45, "evolves_from": "dragonair"}, "dragonair": {"capture_rate": 45, "evolves_from": "dratini"}}
async def _fake_species(n):
    return _SP.get(str(n))
_old = _W.get_species
_W.get_species = _fake_species
try:
    assert asyncio.run(_W.family_rarity(18, _SP["pidgeot"])) == "common"
    assert asyncio.run(_W.family_rarity(17, _SP["pidgeotto"])) == "common"
    assert asyncio.run(_W.family_rarity(149, _SP["dragonite"])) == "very_rare"
    assert asyncio.run(_W.family_rarity(150, {"capture_rate": 3})) == "legendary"
finally:
    _W.get_species = _old
print("family rarity ok")

# A multi-hit move's "Hit N times!" line ends with the total share of HP it took (Showdown style).
_parties = {"player": [{"label": "Cloyster", "max_hp": 200, "current_hp": 200}],
            "opp": [{"label": "Garchomp (rival)", "max_hp": 300, "current_hp": 10}]}
_snap = {"player": {"label": "Cloyster"}, "opp": {"label": "Garchomp (rival)"}}
_out = SC.percentify(["Cloyster used Icicle Spear for 40 DMG!", "Cloyster used Icicle Spear for 40 DMG! A critical hit!",
                     "Cloyster used Icicle Spear for 41 DMG!", "Hit 3 times!",
                     "Garchomp (rival) used Earthquake for 50 DMG!", "Hit 1 time!"], _parties, _snap)
assert _out[3] == "Hit 3 times! (40% DMG in total)", _out
assert _out[5] == "Hit 1 time!", _out
from pokebot.i18n import tr as _tr
assert _tr(_out[3], "es") == "¡Golpeó 3 veces! (40% de daño en total)"
print("multi-hit total ok")
