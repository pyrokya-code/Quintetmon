"""The guilds' week (guild_weekly.py): the weekly missions (drawn per guild, shared progress, rewards to who helped),
the weekly boss's bars (bigger each time, several broken by one hit, x N, stronger), the daily attempt, the guild boss
on the raid engine (no Tera, two moves a turn, a fixed number of turns, damage recorded) and Monday's payout."""
import asyncio
import json
import random

from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
from pokebot import guilds as G, guild_weekly as W, raids as R, battlepass
from pokebot.movedata import make_move


def run(co): return asyncio.new_event_loop().run_until_complete(co)

import time
G.WEEKLY_START = int(time.time()) - 3600   # (the real clock: invites / joins check it) the week started an hour ago
T = G.WEEKLY_START + 3600
with db() as c:
    for uid, name in ((1, "Ash"), (2, "Misty"), (3, "Brock"), (4, "Gary"), (5, "Oak")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 100000, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 297, 'hariyama', 100, 1, ?, '{}', '[\"tackle\", \"close-combat\"]')",
                  (uid, json.dumps({k: 31 for k in R.STAT_KEYS})))
g1 = G.found(1, "Quintet", "QTM", "🔥", now=T - 30 * 86400)
G.settings(1, open_=True)
G.request(2, g1, now=T - 30 * 86400)
g2 = G.found(4, "Rivals", "RVL", "⚡", now=T - 30 * 86400)


def coins(uid):
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (uid,)).fetchone()["coins"]


def qt(uid):
    with db() as c:
        return c.execute("SELECT COALESCE(quintetos, 0) q FROM trainers WHERE user_id = ?", (uid,)).fetchone()["q"]


def xp(gid):
    with db() as c:
        return c.execute("SELECT xp FROM guilds WHERE id = ?", (gid,)).fetchone()["xp"]


# ---- nothing before Monday -------------------------------------------------------------------------------------------
assert W.week_json(1, now=G.WEEKLY_START - 10) is None
W.mission_event(1, "catch", 5, now=G.WEEKLY_START - 10)
with db() as c:
    W.tables(c); assert not c.execute("SELECT COUNT(*) FROM guild_missions").fetchone()[0]
try:
    W.boss_check(1, now=G.WEEKLY_START - 10); raise AssertionError("before Monday")
except G.GuildError as e:
    assert "Monday" in str(e)
print("before monday ok")

# ---- missions ------------------------------------------------------------------------------------------------------
w = W.week_json(1, now=T)
assert w["week"] == 0 and len(w["missions"]) == W.MISSIONS_PER_WEEK
assert w["missions"] == W.week_json(2, now=T)["missions"]                              # the same three for everyone
kinds = [m["kind"] for m in w["missions"]]
assert len(set(kinds)) == 3 and all(m["goal"] == W.POOL[m["kind"]][0] * W.MIN_MEMBERS for m in w["missions"])  # 2 members -> 5
other = next(k for k in W.POOL if k not in kinds)
W.mission_event(1, other, 99, now=T)                                                    # not one of theirs: nothing
k0, goal0 = kinds[0], w["missions"][0]["goal"]
c1, c2, c4, q1, x1 = coins(1), coins(2), coins(4), qt(1), xp(g1)
W.mission_event(1, k0, goal0 - 1, now=T)
W.mission_event(4, k0, goal0, now=T)                                                    # another guild: its own missions
m = W.week_json(1, now=T)["missions"][0]
assert m["progress"] == goal0 - 1 and not m["done"] and m["mine"] == goal0 - 1
W.mission_event(2, k0, 5, now=T)
m = W.week_json(1, now=T)["missions"][0]
assert m["done"] and m["progress"] == goal0
assert coins(1) == c1 + W.MISSION_REWARD["coins"] and coins(2) == c2 + W.MISSION_REWARD["coins"]      # both helped
assert qt(1) == q1 + W.MISSION_REWARD["quintetos"] and xp(g1) == x1 + W.MISSION_XP
W.mission_event(1, k0, 50, now=T)                                                       # done: paid once
assert coins(1) == c1 + W.MISSION_REWARD["coins"]
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM guild_log WHERE guild_id = ? AND kind = 'mission'", (g1,)).fetchone()[0] == 1
# the hooks: a catch through the battle pass, a donation
if "catch" in kinds[1:]:
    before = W.week_json(1, now=T)["missions"][kinds.index("catch")]["progress"]
    battlepass.event(1, "catch", now=T)
    assert W.week_json(1, now=T)["missions"][kinds.index("catch")]["progress"] == before + 1
print("missions ok")

# ---- the bars --------------------------------------------------------------------------------------------------------
assert W.bars_at(0) == (0, W.BAR_BASE, W.BAR_BASE)
assert W.bar_size(1) > W.bar_size(0) and W.bar_size(10) > W.bar_size(9)                 # each one bigger
big = W.bar_size(0) + W.bar_size(1) + W.bar_size(2) + 100
assert W.bars_at(big) == (3, W.bar_size(3) - 100, W.bar_size(3))                        # one hit, three bars: x3
assert W.pool_from(0) > sum(W.bar_size(i) for i in range(30))
assert W.power_for(0) == 1 and W.power_for(10) == 1.2 and W.power_for(W.POWER_BARS_MAX) == W.power_for(999) == 2
# no move it would waste: healing, raising its own stats (a Ghost's Curse is an attack)
_mv = lambda **k: make_move(**{"slug": "x", "name": "X", "power": 0, "type": "Normal", "class": "status", **k})
assert W.wasted_move(_mv(slug="recover", effect="heal")) and W.wasted_move(_mv(slug="rest", effect="rest"))
assert W.wasted_move(_mv(slug="calm-mind", stat_target="user", stat_changes=[{"stat": "spa", "change": 1}]))
assert not W.wasted_move(_mv(slug="swagger", stat_target="target", stat_changes=[{"stat": "atk", "change": 2}]))
assert not W.wasted_move(make_move(slug="draco-meteor", name="Draco Meteor", power=130, type="Dragon",
                                   stat_target="user", stat_changes=[{"stat": "spa", "change": -2}]))
assert W.wasted_move(_mv(slug="curse")) and not W.wasted_move(_mv(slug="curse"), ("Ghost",))
print("bars ok")

# ---- the boss on the raid engine ---------------------------------------------------------------------------------------
W.boss_dex = lambda week: 25                                                             # (a species the fakes know)
R.BOT_MONS = (65, 94)
grp = run(R.create_guild_boss(1, "Ash", now=T))
assert R.is_guild(grp) and grp.guild == g1
try:
    R.invite(1, 4); raise AssertionError("another guild's trainer")
except R.RaidError:
    pass
R.invite(1, 2); R.join(2, "Misty", grp.id)
R.pick(1, 1); R.pick(2, 1)
R.start(1, now=T)
with db() as c:
    assert W.tried_today(c, 1, T) and W.tried_today(c, 2, T)
try:
    run(R.create_guild_boss(3, "Brock", now=T)); raise AssertionError("Brock isn't in a guild")
except R.RaidError:
    pass
c = run(grp.open_floor(now=T))
B = grp.bar_base                                                                         # Pikachu's own HP at level 100
assert B == W.base_hp(35) == 211 and W.bar_size(0, B) == B and W.bar_size(4, B) == 2 * B
assert not c.boss.get("terastallized") and grp.pool_max == W.pool_from(0, B)
assert c.bar_state() == (0, B, B)
assert c.hp_snapshot()["boss"] == [B, B, 0]
for s_ in c.seats[:2]:
    s_.mon["moves"].append(make_move(slug="close-combat", name="Close Combat", power=120, type="Fighting"))
# a hit that breaks several bars at once: x3 and stronger
log = []
c.boss["current_hp"] -= W.bar_size(0, B) + W.bar_size(1, B) + W.bar_size(2, B) + 10
c.bar_check(log)
assert grp.bars_seen == 3 and any("lost 3 HP bars! x3" in l for l in log), log
assert set(c.boss["stat_stages"].values()) == {0} and any("grows stronger" in l for l in log)
assert c.boss["guild_power"] == W.power_for(3) and c.boss["guild_boss"]
# hidden power: more damage dealt, less taken; never stat stages, never Speed
from pokebot.engine import damage as D, core as CORE
from pokebot.engine.status_moves import execute_status_move
from pokebot.movedata import spend_pp, max_pp
hero = c.seats[0].mon
cc = next(m for m in hero["moves"] if m["slug"] == "close-combat")
def _dmg(a, d):
    random.seed(1)
    return D.calc_damage(a, d, cc, field=c.field)[0]
c.boss["guild_power"] = 1.0
plain_in = _dmg(hero, c.boss)
c.boss["guild_power"] = 2.0
assert _dmg(hero, c.boss) < plain_in
c.boss["guild_power"] = W.power_for(3)
random.seed(1); base_out = D.calc_damage(c.boss, hero, cc, field=c.field)[0]
c.boss["guild_power"] = 2.0
random.seed(1); assert D.calc_damage(c.boss, hero, cc, field=c.field)[0] > base_out
c.boss["guild_power"] = W.power_for(3)
log = []
assert CORE.change_stages(hero, c.boss, [{"stat": "def", "change": -2}], log, c.field) is False
assert c.boss["stat_stages"]["def"] == 0 and any("can't be changed" in l for l in log)
assert CORE.change_stages(c.boss, c.boss, [{"stat": "atk", "change": 2}], [], c.field) is False
hero["stat_stages"]["def"] = 3
log = []
execute_status_move(hero, c.boss, make_move(slug="guard-swap", name="Guard Swap", power=0, type="Psychic",
                                            **{"class": "status"}, effect="guard-swap", target="target"), log, c.field)
assert any("failed" in l for l in log) and c.boss["stat_stages"]["def"] == 0 and hero["stat_stages"]["def"] == 3
hero["stat_stages"]["def"] = 0
for slug in ("imprison", "transform", "power-swap", "spite"):                           # cheese fails
    log = []
    execute_status_move(hero, c.boss, make_move(slug=slug, name=slug, power=0, type="Normal", **{"class": "status"},
                                                effect=slug, target="target"), log, c.field)
    assert any("failed" in l for l in log), (slug, log)
assert CORE.transform_into(hero, c.boss, []) is False and not hero.get("transform_backup")  # Imposter too
bm = c.boss["moves"][0]
spend_pp(c.boss, bm, hero)
assert c.boss["pp"][bm["slug"]] == max_pp(bm)                                            # infinite PP
c.boss["stat_stages"]["atk"] = 2                                                          # (whatever got through)
c.bar_check([])
assert c.boss["stat_stages"]["atk"] == 0
st = c.state_json(1, "en")
assert st["boss"]["bars"] == 3 and st["boss"]["max"] == W.bar_size(3, B) and st["turns_max"] == W.BOSS_TURNS
assert st["me"]["tera_ready"] and c.orb_full(c.seats[0]) and "tera" not in st["boss"].get("tags", [])  # players' Tera Orb works
assert not c.boss.get("terastallized")                                                  # the boss never Terastallizes
random.seed(5)
for turn in range(W.BOSS_TURNS):
    if c.over:
        break
    c.choose(1, "close-combat", tera=turn == 0); c.choose(2, "close-combat")
    events = c.play_turn(now=T + turn)
    if turn == 0:
        lines = [l for e in events for l in e["lines"]]
        assert any(l.startswith("Hariyama terastallized") for l in lines) and c.seats[0].mon.get("terastallized"), lines  # Tera Orb used
        assert not c.boss.get("terastallized") and not c.orb_full(c.seats[0])                # once per attempt
        assert sum(1 for l in lines if l.startswith(c.boss["label"]) and " used " in l) == 2, lines  # two moves a turn
        assert not any("shield" in l.lower() for l in lines)
assert c.over == "failed" and grp.state == "failed" and c.turn == W.BOSS_TURNS == 5     # 5 turns, faints or not
dealt = grp.pool_max - grp.pool
assert dealt > 0 and grp.result["damage"] == dealt
assert W.guild_total(g1, 0) == dealt and sum(grp.dealt.values()) <= dealt
w = W.week_json(1, now=T)
assert w["boss"]["damage"] == dealt and w["boss"]["tried"] and w["boss"]["rank"] == 1
assert {f["name"] for f in w["boss"]["fighters"]} == {"Ash", "Misty"}
card = W.raid_card(1, now=T)                                                              # the Raids page's card
assert card["tried"] and (card["bars"], card["bar_left"], card["bar_size"]) == (w["boss"]["bars"], w["boss"]["bar_left"], w["boss"]["bar_size"])
assert card["dex"] == 25 and card["turns"] == W.BOSS_TURNS and W.raid_card(3, now=T) is None    # Brock: no guild
assert W.raid_card(1, now=G.WEEKLY_START - 10) is None and not W.raid_card(4, now=T)["tried"] and W.raid_card(4, now=T)["bars"] == 0
R.guild_boss_over(grp)                                                                    # recorded once
assert W.guild_total(g1, 0) == dealt
R.leave(1); R.leave(2)
# its moves: the wasted ones swapped for its strongest learnable attacks
import pokebot.api as API
_MOVES = {"calm-mind": _mv(slug="calm-mind", stat_target="user", stat_changes=[{"stat": "spa", "change": 1}]),
          "recover": _mv(slug="recover", effect="heal"),
          "thunderbolt": make_move(slug="thunderbolt", name="Thunderbolt", power=90, type="Electric"),
          "tackle": make_move(slug="tackle", name="Tackle", power=40, type="Normal"),
          "surf": make_move(slug="surf", name="Surf", power=90, type="Water"),
          "slam": make_move(slug="slam", name="Slam", power=80, type="Normal")}
async def _gm(slug):
    return _MOVES.get(slug)
_real_gm, API.get_move = API.get_move, _gm
mon = {"types": ["Electric"], "level": 100, "levelup": {"tackle": 1, "slam": 20, "surf": 30}, "other_moves": [],
       "moves": [_MOVES["calm-mind"], _MOVES["recover"], _MOVES["thunderbolt"]]}
assert run(R.guild_moveset(mon)) == ["calm-mind", "recover"]
assert [m["slug"] for m in mon["moves"]] == ["thunderbolt", "surf", "slam", "tackle"] and len(mon["pp"]) == 4
API.get_move = _real_gm
print("boss battle ok")

# ---- the week's payout ------------------------------------------------------------------------------------------------
W.record(g2, 0, dealt * 2, {4: dealt * 2}, now=T)                                         # Rivals did more
g3 = G.found(5, "Third", "THR", "🌙", now=T)
W.record(g3, 0, 10, {5: 10}, now=T)
assert [r["id"] for r in W.ranking(0)] == [g2, g1, g3]
assert W.settle(now=T) == []                                                              # the week isn't over
c1, c2, c4, c5, x1 = coins(1), coins(2), coins(4), coins(5), xp(g1)
nxt = T + G.WEEK
assert W.settle(now=nxt) == [0] and W.settle(now=nxt) == []                               # once
assert coins(4) == c4 + W.RANK_REWARDS[1]["coins"]
assert coins(1) == c1 + W.RANK_REWARDS[2]["coins"] and coins(2) == c2 + W.RANK_REWARDS[2]["coins"]
assert coins(5) == c5 + W.RANK_REWARDS[3]["coins"] and xp(g1) == x1 + W.RANK_REWARDS[2]["xp"]
# a new week: a new day's try, a fresh boss total
assert W.guild_total(g1, 1) == 0 and W.week_json(1, now=nxt)["boss"]["damage"] == 0
assert not W.week_json(1, now=nxt)["boss"]["tried"]
print("payout ok")
