"""Missions and the weekly lottery (missions.py): Argentina days and Saturday-20:00 weeks; the dailies (5 of a common
line, 2 of an uncommon line - any stage of the line counts) pay coins + Great / Ultra Balls, a bonus item and a day of streak when both are done (extra rolls on days 3, 5,
7), and make their line easier to catch and likelier shiny while open;
the weekly (a specific legendary found while exploring its type's trail, plus a line per rarity) gives one ticket; the draw gives the whole pool to
one ticket, once, and carries the pool over when nobody has a ticket."""
import asyncio, calendar, random
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import missions as MS, market as MK, wild as W
from pokebot.items import get_inventory

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def ts(y, mo, d, h, mi=0): return calendar.timegm((y, mo, d, h, mi, 0))

# ---- time: Saturday 20:00 in Argentina is 23:00 UTC; a day starts at 03:00 UTC
tue = ts(2026, 11, 24, 12)
assert MS.next_draw(tue) == ts(2026, 11, 28, 23)
assert MS.next_draw(ts(2026, 11, 28, 22, 59)) == ts(2026, 11, 28, 23)
assert MS.next_draw(ts(2026, 11, 28, 23)) == ts(2026, 12, 5, 23)          # at the draw: the next week starts
assert MS.day_key(ts(2026, 11, 25, 2)) == "2026-11-24" and MS.day_key(ts(2026, 11, 25, 3)) == "2026-11-25"
assert MS.next_day(tue) == ts(2026, 11, 25, 3)
print("time ok")

# ---- the missions: each one names an evolution line (any stage counts); rarities stay hidden -----------------------
async def legend(rng=random): return {"dex": 150, "base": "mewtwo", "types": ["Psychic"]}
MS.pick_legend = legend
LINES = {"common": ("c/pika", "pichu", 172), "uncommon": ("c/gas", "gastly", 92), "rare": ("c/abra", "abra", 63),
         "very_rare": ("c/maku", "makuhita", 296)}
async def line(tier, avoid=(), rng=random):
    chain, base, dex = LINES[tier]
    return {"chain": chain, "base": base, "dex": dex, "types": ["Normal"], "tier": tier}
MS.pick_line = line
CHAINS = {"pikachu": "c/pika", "raichu": "c/pika", "gengar": "c/gas", "alakazam": "c/abra", "hariyama": "c/maku",
          "mewtwo": "c/mew", "rattata": "c/rat"}
import pokebot.api as API
async def species(name): return {"name": name, "evolution_chain": CHAINS.get(name)}
API.get_species = species
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (1, 'Ash', 0), (2, 'Gary', 0)")
    # a mission from before line missions: rolled again as a line
    c.execute("INSERT INTO missions (user_id, period, slot, kind, params, goal) VALUES (2, ?, 0, 'catch_tier', '{\"tier\": \"common\"}', 5)",
              (f"d:{MS.day_key(tue)}",))
daily, weekly = run(MS.ensure(1, tue))
assert [(r["kind"], r["goal"]) for r in daily] == [("catch_line", 5), ("catch_line", 2)]
assert [(r["kind"], r["goal"]) for r in weekly] == [("catch_legend", 1), ("catch_line", 15), ("catch_line", 8),
                                                    ("catch_line", 4), ("catch_line", 2)]
assert run(MS.ensure(1, tue + 60))[0] == daily                     # the same ones all day
assert MS.mission_text(weekly[0]).startswith("Catch the legendary Mewtwo")
assert MS.mission_text(daily[1]) == "Catch 2 Pokemon of the Gastly line (any stage counts)"
assert [r["kind"] for r in run(MS.ensure(2, tue))[0]] == ["catch_line", "catch_line"]       # the old one replaced
assert run(MS.record_catch(1, "rattata", 19, now=tue)) == []                                # another line: nothing

lines = []
# a wild Pokemon of an open daily's line: flagged (easier to catch), no extra shiny rolls
class Shiny:
    def randint(self, a, b): return 1
    def choice(self, seq): return seq[0]
class NoShiny:
    def randint(self, a, b): return 2
async def base_of(x): return {"front": "f", "front_shiny": "fs", "back": "b", "back_shiny": "bs"}
API.get_pokemon_base = base_of
wild = {"name": "pikachu", "species": "pikachu", "id": 25, "shiny": False, "front_sprite": "f"}
assert run(MS.mark_daily_target(1, wild, NoShiny(), now=tue)) and wild["mission_target"] and not wild["shiny"]
assert run(MS.mark_daily_target(1, wild, Shiny(), now=tue)) and not wild["shiny"]     # no shiny boost any more (Dec 17)
assert not run(MS.mark_daily_target(1, {"name": "rattata", "species": "rattata"}, Shiny(), now=tue))
assert MS.MISSION_CATCH > 1 and not hasattr(MS, "MISSION_SHINY")
for name in ("pikachu", "raichu", "pikachu", "raichu", "pikachu"):            # any stage of the line counts
    lines += run(MS.record_catch(1, name, 25, now=tue))
assert lines[0] == "Daily mission complete! +1,500 coins and 3 Great Balls." and lines[1].startswith("Item found:"), lines
assert run(MS.mark_daily_target(1, {"name": "pikachu", "species": "pikachu", "shiny": False}, Shiny(), now=tue))   # still a weekly goal
# a weekly goal's line has the perks too (each goal on its own), and showing up more on routes where it lives
assert run(MS.mission_target(1, "hariyama", now=tue))                             # the weekly very rare line
async def ids(chain): return {"c/pika": {172, 25, 26}, "c/gas": {92, 93, 94}, "c/abra": {63, 64, 65}, "c/maku": {296, 297}}.get(chain, set())
MS.line_ids = ids
assert run(MS.mission_species(1, [1, 4, 297], now=tue)) == [297]
assert run(MS.mission_species(1, [1, 4, 7], now=tue)) == []                       # none of them lives here
# the Missions page's switch: a line's encounter boost off (kept by its first stage), then on again
assert MS.set_boost(1, 296, False, tue) == {296} and MS.boost_off(1) == {296}
assert run(MS.mission_species(1, [1, 4, 297], now=tue)) == []
assert MS.set_boost(1, 999, False, tue) is None                                     # not one of the trainer's lines
assert MS.set_boost(1, 296, True, tue) == set()
assert run(MS.mission_species(1, [1, 4, 297], now=tue)) == [297]
lines = run(MS.record_catch(1, "gengar", 94, now=tue)) + run(MS.record_catch(1, "gengar", 94, now=tue))
assert lines[0].startswith("Daily mission complete!") and lines[1].startswith("Item found:") \
    and lines[2].startswith("All daily missions done!"), lines
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()[0] == 3000
inv = get_inventory(1)
assert inv["great-ball"] >= 3 and inv["ultra-ball"] >= 2, inv                     # (the item rolls may add more)
assert any(l.startswith("Daily streak started!") for l in lines), lines
assert MS.streak(1, tue) == (1, True)
assert run(MS.record_catch(1, "pikachu", 25, now=tue)) == []      # done for today: nothing more
print("daily ok")

# ---- the streak: days in a row with both dailies done; extra rolls on days 3, 5 and 7; a missed day starts over
def both_dailies(day):
    run(MS.ensure(1, day))
    out = []
    for name in ("pikachu",) * 5 + ("gengar",) * 2:
        out += run(MS.record_catch(1, name, 25, now=day))
    return out
day2 = tue + 86400
assert MS.streak(1, day2) == (1, False)                             # yesterday's still counts until today ends
out = both_dailies(day2)
assert "Daily streak: 2 days in a row!" in out and "Streak bonus!" not in out, out
out = both_dailies(day2 + 86400)
assert "Daily streak: 3 days in a row!" in out and "Streak bonus!" in out, out
assert MS.streak(1, day2 + 3 * 86400) == (0, False)                 # a day missed: over
out = both_dailies(day2 + 3 * 86400)
assert any(l.startswith("Daily streak started!") for l in out), out
assert [MS.streak_day(n) for n in (1, 3, 7, 8, 14)] == [1, 3, 7, 1, 7]
from pokebot import loot as LT
assert LT.SOURCES["streak_5"][1] == {"rare": 100} and LT.SOURCES["streak_7"][1] == {"epic": 85, "legendary": 15}
print("streak ok")

# the weekly legendary: only while exploring a trail of its type, rarely
class Hit:
    def random(self): return 0.0
class Miss:
    def random(self): return 0.99
assert run(MS.weekly_legend_for(1, {"types": ["Psychic"]}, tue, Hit())) == 150
assert run(MS.weekly_legend_for(1, {"types": ["Fire"]}, tue, Hit())) is None
assert run(MS.weekly_legend_for(1, {"types": ["Psychic"]}, tue, Miss())) is None
assert run(MS.weekly_legend_for(1, {"name": "Wild Area"}, tue, Hit())) is None         # not a trail
# the weekly: everything for one ticket (commons caught for the daily counted for it too)
for name, dex, n in (("pikachu", 25, 9), ("gengar", 94, 6), ("alakazam", 65, 4), ("hariyama", 297, 1)):
    for _ in range(n):
        run(MS.record_catch(1, name, dex, now=tue))
assert not MS.has_ticket(1, MS.week_key(tue))
lines = run(MS.record_catch(1, "hariyama", 297, now=tue))
assert lines == ["Weekly goal done!", "Catch 2 Pokemon of the Makuhita line (any stage counts)"], lines
inv_before = sum(get_inventory(1).values())
lines = run(MS.record_catch(1, "mewtwo", 150, now=tue))
assert lines[0] == "Weekly mission complete! You got a ticket for Saturday's lottery." and len(lines) == 3, lines
assert all("(Epic)" in l or "(Legendary)" in l for l in lines[1:]), lines
assert sum(get_inventory(1).values()) == inv_before + 2 - sum("Quinteto" in l for l in lines[1:]), lines   # Quintetos go to the balance
assert MS.has_ticket(1, MS.week_key(tue)) and run(MS.weekly_legend_for(1, {"types": ["Psychic"]}, tue, Hit())) is None
assert not run(MS.mission_target(1, "hariyama", now=tue))                         # its weekly goal done: catch / spawn end
assert run(MS.mission_species(1, [297], now=tue)) == []
# ...but its Hidden Ability boost lasts until the missions are replaced
assert run(MS.mission_target(1, "hariyama", now=tue, finished=True))
async def base_ha(x): return {"front_shiny": "fs", "back_shiny": "bs", "hidden_abilities": ["Sheer Force"]}
API.get_pokemon_base = base_ha
done_wild = {"name": "hariyama", "species": "hariyama", "id": 297, "shiny": False, "ability": "Thick Fat",
             "original_ability": "Thick Fat", "is_hidden_ability": False}
assert not run(MS.mark_daily_target(1, done_wild, Shiny(), now=tue))             # not flagged: no easier catch
assert not done_wild["shiny"] and done_wild["is_hidden_ability"] and done_wild["ability"] == "Sheer Force"
assert "mission_target" not in done_wild
plain = dict(done_wild, shiny=False, ability="Thick Fat", is_hidden_ability=False)
run(MS.mark_daily_target(1, plain, NoShiny(), now=tue))
assert not plain["shiny"] and not plain["is_hidden_ability"]
off_line = {"name": "rattata", "species": "rattata", "id": 19, "shiny": False, "ability": "Guts", "is_hidden_ability": False}
run(MS.mark_daily_target(1, off_line, Shiny(), now=tue))
assert not off_line["shiny"] and not off_line["is_hidden_ability"]               # not a mission line: nothing
next_week = tue + 7 * 86400                                                       # replaced: the boosts go with it
assert not run(MS.mission_target(1, "hariyama", now=next_week, finished=True))
assert MS.MISSION_HIDDEN > 1
print("weekly ok")

# ---- the lottery ----------------------------------------------------------------------------------------------------
with db() as c:
    c.execute("INSERT INTO market_meta (key, value) VALUES (?, 9000)", (MK.POOL_KEY,))
week = MS.week_key(tue)
assert MS.due_draws(tue) == [week - 7 * 86400]                    # last week's draw (nobody had a ticket)
assert MS.draw(week - 7 * 86400, tue)["winner_id"] is None and MK.pool() == 9000      # the pool carries over
assert MS.due_draws(week + 60) == [week]
with db() as c:
    before = c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()[0]
r = MS.draw(week, week + 60)
assert r == {"week": week, "winner_id": 1, "amount": 9000, "tickets": 1} and MK.pool() == 0
assert MS.draw(week, week + 120) is None                          # once
with db() as c:
    assert c.execute("SELECT coins FROM trainers WHERE user_id = 1").fetchone()[0] == before + 9000
assert MS.last_draw()["winner_id"] == 1
print("MISSIONS TESTS PASSED")
