"""The battle pass: its season, its missions moved by gameplay events, XP and levels, claiming rewards, auras."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import battlepass as BP
from pokebot.items import ITEMS, get_inventory
from pokebot.i18n import tr

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

S = BP.SEASONS[0]
from pokebot.titles import TITLES as _TT
TITLES_OK = lambda k: _TT[k]['tier'] == 'legendary'
IN = S["start"] + 3600                     # a moment inside the season
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (501, 'Pia', 0), (502, 'Leo', 0)")

# ---- the season and its numbers ----
assert S["key"] == "argentina" and S["end"] - S["start"] == 14 * 86400
assert BP.season_at(S["open"] - 1) is None and BP.season_at(IN) is S and BP.season_at(BP.SEASONS[-1]["end"]) is None
assert BP.season_at(S["start"] - 1) is S and S["open"] < S["start"]          # open now as a preview (point zero resets it)
assert BP.next_season(S["open"] - 10) is S
assert BP.status(501, now=S["start"] - 100)["season"]["preview_until"] == S["start"] and BP.status(501, now=IN)["season"]["preview_until"] is None
assert len(BP.SEASON_REWARDS["argentina"]) == BP.LEVELS == 30 and BP.LEVEL_XP * BP.LEVELS <= 0.75 * (3 * 14 * BP.DAILY_XP + 2 * 5 * BP.WEEKLY_XP)   # skip a quarter, still finish
assert BP.level_of(0) == 0 and BP.level_of(199) == 0 and BP.level_of(200) == 1 and BP.level_of(10**6) == 30
assert BP.SEASON_REWARDS["argentina"][10] == ("pokemon", "primarina") and BP.SEASON_REWARDS["argentina"][20] == ("pokemon", "cinderace-messi")
assert BP.SEASON_REWARDS["argentina"][30] == ("pokemon", "corviknight-gaucho")
assert [BP.SEASON_REWARDS["argentina"][l] for l in (5, 15, 25)] == [("aura", "yerba"), ("aura", "papeles"), ("title", "campeon")]
assert sum(1 for k, a in BP.SEASON_REWARDS["argentina"].values() if k == "aura") == 2 and sum(1 for k, a in BP.SEASON_REWARDS["argentina"].values() if k == "title") == 1
for lv, (kind, arg) in BP.SEASON_REWARDS["argentina"].items():
    if kind == "item":
        assert arg in ITEMS, arg
    BP.reward_text(lv, "argentina")
# the Holidays pass: right after Argentina, 14 days, its 4 skins (sprites on disk), 2 auras, 2 titles
import os
H = BP.SEASONS[1]
assert H["key"] == "holidays" and H["start"] == S["end"] and H["end"] - H["start"] == 14 * 86400
assert BP.season_at(S["end"]) is H and BP.next_season(S["end"] - 10) is H
HR = BP.rewards("holidays")
assert sorted(HR) == list(range(1, 31))
assert [HR[l] for l in (3, 8, 20, 30)] == [("pokemon", "delibird-santa"), ("pokemon", "starmie-xmas"),
                                          ("pokemon", "chandelure-fireworks"), ("pokemon", "gholdengo-gallant")]
assert [HR[l] for l in (5, 15)] == [("aura", "xmas"), ("aura", "fireworks")]
assert [HR[l] for l in (10, 25)] == [("title", "merry-xmas"), ("title", "happy-new-year")]
SKINS = os.path.join(os.path.dirname(BP.__file__), "activity", "skins")
for lv, (kind, arg) in HR.items():
    if kind == "item":
        assert arg in ITEMS, arg
    if kind == "pokemon":
        for side in ("front", "back"):
            assert os.path.exists(os.path.join(SKINS, f"{BP.PASS_POKEMON[arg]['skin']}-{side}.png")), arg
    if kind == "title":
        assert TITLES_OK(arg)
    BP.reward_text(lv, "holidays")
assert tr("Christmas decoration aura", "es") == "Aura de adornos navideños" and tr("Holidays", "es") == "Fiestas"
# a skin never Mega Evolves: holding its stone, a skinned Starmie has no Mega (a plain one does)
from pokebot.engine.core import mega_info
assert mega_info({"species": "starmie", "held_item": "starminite", "moves": []})["form"] == "starmie-mega"
assert mega_info({"species": "starmie", "held_item": "starminite", "moves": [], "skin": "starmie-xmas"}) is None
print("season ok")

# ---- missions: none outside a season; 3 daily + 5 weekly inside, the same ones when asked again ----
assert BP.missions(501, S["open"] - 5) == ([], [])
assert BP.event(501, "catch", now=S["open"] - 5) == []
daily, weekly = BP.missions(501, IN, rng=random.Random(1))
assert len(daily) == 3 and len(weekly) == 5 and len({m["kind"] for m in daily}) == 3
assert BP.missions(501, IN) == (daily, weekly)
assert all(m["goal"] == BP.DAILY_POOL[m["kind"]] for m in daily) and all(m["goal"] == BP.WEEKLY_POOL[m["kind"]] for m in weekly)
# make the missions known: daily = catch 8, catch_type Fire 3, raid 1; weekly = catch 40 and four others
with db() as c:
    c.execute("DELETE FROM pass_missions WHERE user_id = 501")
day, week = BP._periods(IN)
with db() as c:
    for slot, (kind, arg, goal) in enumerate([("catch", None, 8), ("catch_type", "Fire", 3), ("raid", None, 1)]):
        c.execute("INSERT INTO pass_missions (user_id, period, slot, kind, arg, goal) VALUES (501, ?, ?, ?, ?, ?)", (day, slot, kind, arg, goal))
    for slot, (kind, goal) in enumerate([("catch", 40), ("wild_win", 60), ("raid", 5), ("boss", 3), ("trainer_win", 2)]):
        c.execute("INSERT INTO pass_missions (user_id, period, slot, kind, arg, goal) VALUES (501, ?, ?, ?, NULL, ?)", (week, slot, kind, goal))
lines = []
for i in range(3):
    lines += BP.event(501, "catch", types=["Fire", "Flying"], now=IN)       # counts for catch AND catch_type Fire
assert lines == ["Battle pass mission done: Catch 3 Fire-type Pokemon (+100 XP)"], lines
assert BP.progress(501, "argentina")[0] == 100
for i in range(5):
    lines = BP.event(501, "catch", types=["Water"], now=IN)
assert lines == ["Battle pass mission done: Catch 8 Pokemon (+100 XP)"], lines
assert BP.event(501, "catch", types=["Fire"], now=IN) == []               # done missions don't move (nor pay twice)
assert BP.event(501, "raid_fought", now=IN) == ["Battle pass mission done: Take part in 1 raid(s) (+100 XP)"]   # a failed raid counts
assert BP.progress(501, "argentina")[0] == 300
d2, w2 = BP.missions(501, IN)
assert [m["done"] for m in d2] == [1, 1, 1] and w2[0]["progress"] == 9 and w2[2]["progress"] == 1
assert BP.event(501, "nonsense", now=IN) == []
BP.event(501, "boss_fought", now=IN); BP.event(501, "boss", now=IN); BP.event(501, "trainer_fought", now=IN)   # lost fights count
_, w3 = BP.missions(501, IN)
assert w3[3]["progress"] == 2 and w3[4]["progress"] == 1, w3
assert tr("Battle pass mission done: Catch 8 Pokemon (+100 XP)", "es") == "¡Misión del pase cumplida: Atrapa 8 Pokémon (+100 XP)!"
print("missions ok")

# ---- claiming: only reached levels, once each ----
ok, lines, won = run(BP.claim(501, 2, now=IN))
assert not ok and lines == ["You haven't reached that level yet."]
ok, lines, won = run(BP.claim(501, 1, now=IN, rng=random.Random(3)))
from pokebot.quintetos import balance as _qt
assert ok and len(won) == 1 and ITEMS[won[0]]["category"] in ("training", "currency")
assert (get_inventory(501).get(won[0]) == 1) if ITEMS[won[0]]["category"] == "training" else _qt(501) == ITEMS[won[0]]["amount"]
assert lines[0].startswith("Level 1: **")
assert run(BP.claim(501, 1, now=IN))[:2] == (False, ["You already claimed that reward."])
assert run(BP.claim(501, 99, now=IN))[1] == ["That level doesn't exist."]
assert run(BP.claim(501, 1, now=BP.SEASONS[-1]["end"] + 5))[1] == ["No battle pass season is running."]
BP.add_xp(501, "argentina", 30 * BP.LEVEL_XP)
ok, lines, won = run(BP.claim(501, 2, now=IN, rng=random.Random(4)))          # a daily spin (was a Tera Shard)
assert ok and won[0].startswith("quintetos-")
assert not any(k == "tera" for k, _a in BP.SEASON_REWARDS["argentina"].values())
ok, lines, won = run(BP.claim(501, 12, now=IN))
_before = _qt(501)
assert ok and won == [] and "5 Quintetos" in lines[0] and not get_inventory(501).get("quintetos-5")   # fixed: no roulette
ok, lines, won = run(BP.claim(501, 29, now=IN, rng=random.Random(5)))          # a vote-roulette spin
assert ok and won[0] in ("quintetos-5", "quintetos-15", "quintetos-12")
# an aura: a cosmetic, then put on a Pokemon
ok, lines, won = run(BP.claim(501, 5, now=IN))
assert ok and won == [] and "aura:yerba" in BP.owned_cosmetics(501)
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (501, 1, 25, 'Pikachu', 10, 1, '{}', '{}', '[]')")
assert BP.set_aura(501, 1, "yerba") is None
assert BP.set_aura(501, 1, "papeles") == "You don't have that aura."
assert BP.set_aura(502, 1, None) == "That Pokemon isn't yours."
with db() as c:
    assert c.execute("SELECT aura FROM pokedex WHERE user_id = 501 AND id = 1").fetchone()["aura"] == "yerba"
# the pass's title (level 25): owned, not shown until chosen
from pokebot import titles as TT
ok, lines, won = run(BP.claim(501, 25, now=IN))
assert ok and lines == ["Level 25: the title **Campeón**! Choose it in your Profile."] and TT.owned(501) == ["campeon"]
assert TT.badge(501) is None and TT.choose(501, "campeon") is None and TT.badge(501)["style"] == "argentina"
assert TT.badge(501)["tier"] == "legendary" and TT.choose(501, "beta") == "You don't have that title."
assert TT.choose(501, None) is None and TT.badge(501) is None
# developers get nothing for free: they earn auras and titles like everyone
from pokebot.config import DEV_IDS
dev = next(iter(DEV_IDS))
assert not BP.owned_cosmetics(dev) and TT.owned(dev) == []
# Beta Tester: every trainer registered before point zero (shown at once); nobody after it
from pokebot import schedule as SCH
assert TT.grant_beta(now=SCH.RESET_AT - 10) >= 2 and TT.badge(502)["name"] == "Beta Tester"
assert TT.grant_beta(503, now=SCH.RESET_AT - 10) == 0                     # not registered
assert TT.grant_beta(now=SCH.RESET_AT + 10) == 0
# a pass Pokemon: made with its extra move and skin (give_pokemon is stubbed: no PokeAPI here)
import pokebot.custom.tools as T
made = []
async def fake_give(uid, species, level=50, **kw):
    made.append((uid, species, level, kw))
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (?, 7, 823, 'Corviknight', ?, 2, '{}', '{}', '[]')", (uid, level))
    return {"db_id": 7}, 2, None
T.give_pokemon = fake_give
ok, lines, won = run(BP.claim(501, 30, now=IN))
assert ok and lines == ["Level 30: **Corviknight Gaucho (Parting Shot)** joined your party!"], lines
assert made[0][1] == "corviknight" and "parting-shot" in made[0][3]["moves"] and made[0][3]["ability"] == "Mirror Armor"
with db() as c:
    row = c.execute("SELECT extra_moves, skin FROM pokedex WHERE user_id = 501 AND id = 7").fetchone()
assert json.loads(row["extra_moves"]) == ["parting-shot"] and row["skin"] == "gaucho"
# a failed reward can be claimed again
async def broken(*a, **k): raise RuntimeError("PokeAPI down")
T.give_pokemon = broken
try:
    run(BP.claim(501, 10, now=IN))
except RuntimeError:
    pass
assert 10 not in BP.progress(501, "argentina")[1]
st = BP.status(501, now=IN)
assert st["active"] and st["level"] == 30 and [r["claimed"] for r in st["rewards"]][:5] == [True, True, False, False, True]
assert st["rewards"][24]["claimed"]
assert st["rewards"][9]["ready"] and len(st["daily"]) == 3
assert BP.status(501, now=S["open"] - 10) == {"active": False, "next": {"name": "Argentina", "start": S["open"]}}
print("claim ok")

# ---- the scene shows the skin and the aura; the row loads extra moves ----
from pokebot.activity_scene import skin_sprite
assert skin_sprite("messi") == "/static/skins/messi-front.png" and skin_sprite("gaucho", True) == "/static/skins/gaucho-back.png"
import os
for name in ("messi-front", "messi-back", "gaucho-front", "gaucho-back"):
    assert os.path.exists(os.path.join(os.path.dirname(BP.__file__), "activity", "skins", name + ".png")), name
print("BATTLE PASS TESTS PASSED")
