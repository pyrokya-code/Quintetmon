"""Raids (raids.py, views/raid_battle.py): groups (create, invite, join, pick, start with bots in the empty seats, one
raid per window), the shared HP pool with Gen 9 multipliers, the bots' share, the turn limit, losing when everyone is
out, the shield (damage x0.20 / x0.35 / x0.75, blocks status moves, breaks and stuns), the Tera Orb (3 charges), cheers
and the boss's extra actions, the raid ball (floors 85%, the final boss always), the final boss's perfect IVs."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403
from discord.ext import commands as dcmds
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import raids as R
from pokebot.builder import build_pokemon
from pokebot.movedata import make_move
from pokebot.engine.ai import new_field
from pokebot.engine.damage import calc_damage
from pokebot.views import wild_battle as WB
from pokebot.views.raid_battle import RaidBattleView, start_floor_battle

async def render_file(self): return None
WB.BattleView.render_file = render_file
def run(c): return asyncio.new_event_loop().run_until_complete(c)
class Ctx(dcmds.Context):
    def __init__(self, uid, name):
        self.author = Obj(id=uid, name=name, display_name=name, mention=f"<@{uid}>"); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    async def send(self, content=None, **kw): self.sent.append((content, kw)); return Obj(id=1, edit=None)

RAID = {"window": R.raid_window(), "stars": 4, "floors": [
    {"dex": 25, "tier": "common", "level": 75, "tera": "Electric"},
    {"dex": 94, "tier": "uncommon", "level": 80, "tera": "Ghost"},
    {"dex": 65, "tier": "rare", "level": 85, "tera": "Psychic"},
    {"dex": 297, "tier": "very_rare", "level": 90, "tera": "Fighting"}]}
async def fixed(now=None): return dict(RAID)
R.current_raid = fixed
OPEN_FOR = R.RAID_OPEN
R.RAID_OPEN = R.RAID_INTERVAL                 # the tests below don't depend on the time of day (checked at the end)
with db() as c:
    for uid, name in ((1, "Ash"), (2, "Misty"), (3, "Brock")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 297, 'hariyama', 100, 1, ?, '{}', '[\"tackle\", \"close-combat\"]')",
                  (uid, json.dumps({k: 31 for k in R.STAT_KEYS})))

# ---- the stars: after a 1-2 star raid the next one is 4-5 stars ------------------------------------------------------
_r = random.Random(4)
assert all(R.roll_stars(1, _r) in (4, 5) and R.roll_stars(2, _r) in (4, 5) for _ in range(300))
assert {R.roll_stars(3, _r) for _ in range(400)} == {1, 2, 3, 4, 5}
assert {R.roll_stars(None, _r) for _ in range(400)} == {1, 2, 3, 4, 5}
print("pity ok")

# ---- groups ----------------------------------------------------------------------------------------------------------
g = run(R.create(1, "Ash"))
for bad in (lambda: R.join(2, "Misty", g.id),            # not invited
            lambda: R.start(1),                          # no Pokemon picked
            lambda: R.invite(2, 1)):                     # not the leader
    try:
        bad(); raise AssertionError("should be refused")
    except R.RaidError:
        pass
R.invite(1, 2); R.join(2, "Misty", g.id)
assert [x.id for x in R.invites_for(2)] == [] and g.members == [1, 2]
R.pick(1, 1); R.pick(2, 1)
R.start(1)
assert g.bots == 2 and g.state == "ready" and R.ran_this_window(1, g.window)
try:
    run(R.create(1, "Ash")); raise AssertionError("already in a group")
except R.RaidError:
    pass
print("groups ok")

# ---- a floor: the shared pool --------------------------------------------------------------------------------------
ctx1, ctx2 = Ctx(1, "Ash"), Ctx(2, "Misty")
assert run(start_floor_battle(ctx1, 1))
assert g.state == "floor" and g.pool_max == g.base_hp * 12                         # 4 stars: x12
view = next(kw["view"] for _, kw in ctx1.sent if kw.get("view") is not None)
assert view.opp["terastallized"] and view.opp["types"] == ["Electric"] and view.opp["current_hp"] == g.pool
assert not view.mega_available() and not view.z_available() and not view.tera_available()
labels = [i.label for i in view.children]
assert any(l.startswith("Cheer: Go all-out") for l in labels) and "Catch" not in labels and "Pokemon" not in labels
tackle = next(m for m in view.player["moves"] if m["slug"] == "tackle")
pool0 = g.pool
run(view.make_move_callback(tackle, view.turn)(FakeInteraction(view.owner)))
assert g.pool < pool0 and g.turns[1] == 1 and g.charges[1] == 1
assert any("raid partners attacked" in l for l in view.log), view.log                # the bots' share
assert view.opp["current_hp"] == g.pool
print("pool ok")

# ---- the shield: x0.20 without Tera, x0.35 Tera of another type, x0.75 Tera of the move's type -----------------------
a = run(build_pokemon("hariyama", level=50)); d = run(build_pokemon("pikachu", level=50))
f = new_field([a], d); cc = make_move(slug="close-combat", name="Close Combat", power=120, type="Fighting")
random.seed(5); plain = calc_damage(a, d, cc, False, f)[0]
d["raid_shield"] = True
random.seed(5); assert calc_damage(a, d, cc, False, f)[0] in (int(plain * 0.20), int(plain * 0.20) + 1, max(1, int(plain * 0.2)))
a.update(terastallized=True, tera_type="Fighting")
random.seed(5); full = calc_damage(a, d, cc, False, {**f})[0]
assert full >= int(plain * 0.7)                                                     # x0.75 (and Tera STAB)
a.update(tera_type="Water")
random.seed(5); assert calc_damage(a, d, cc, False, f)[0] < full
print("shield damage ok")

# the shield goes up at half the pool (4 stars), blocks status moves, breaks and stuns the boss
g.pool = int(g.pool_max * 0.51)
bots, happened = g.hit(1, int(g.pool_max * 0.02))
assert "shield" in happened and g.shield and "action1" in happened, happened         # 75% passed too: extra action
bots, happened = g.hit(1, g.shield_hp + 1)
assert "shield_broke" in happened and not g.shield and g.skip == {1, 2}
print("shield ok")

# ---- the Tera Orb, cheers ---------------------------------------------------------------------------------------------
g.charges[1] = 3
assert g.can_tera(1)
g.cheer(1, "attack")
assert g.cheers[1] == 2 and "cheer_attack" in g.pending[2]
print("orb and cheers ok")

# ---- losing: everyone who fought is out --------------------------------------------------------------------------------
g2_state = g.state
g.started = {1}
assert g.drop_out(1) is True and g.state == "failed"
g.state = "floor"; g.out = set()
print("failure ok")

# ---- clearing a floor and the raid ball ---------------------------------------------------------------------------
g.pool = 1; g.state = "floor"; g.hit(2, 5)
assert g.state == "cleared"
assert len(g.drops[1]) == 1 and len(g.drops[2]) == 1 and "(Common)" in g.drops[1][0], g.drops   # floor 1: a common
from pokebot import loot as L
assert L.SOURCES["raid_legendary"][1] == {"epic": 40, "legendary": 60} and L.SOURCES["wild"][0] == 0.33
class Lucky:
    def random(self): return 0.0
    def sample(self, pop, k): return list(pop)[:k]
    def randint(self, a, b): return a
    def choice(self, seq): return seq[0]
caught, name = run(R.throw(1, rng=Lucky()))
assert caught and g.caught[1] == [name]
try:
    run(R.throw(1)); raise AssertionError("one ball per floor")
except R.RaidError:
    pass
try:
    R.advance(2); raise AssertionError("waiting for Misty's throw")
except R.RaidError:
    pass
R.advance(1)                                                                         # the leader moves on
assert g.state == "ready" and g.floor == 1
# the final floor: always caught, PERFECT_IVS[4] = 3 IVs at 31
g.floor, g.state, g.thrown = 3, "cleared", {}
class Unlucky(Lucky):
    def random(self): return 0.99
    def randint(self, a, b): return 0
caught, name = run(R.throw(2, rng=Unlucky()))
assert caught                                                                        # FINAL_CATCH = 1.0
with db() as c:
    row = c.execute("SELECT ivs FROM pokedex WHERE user_id = 2 ORDER BY id DESC LIMIT 1").fetchone()
assert sum(1 for v in json.loads(row["ivs"]).values() if v == 31) == 3, row["ivs"]
R.advance(1)
assert g.state == "done"
# ---- the global queue: 4 waiting -> a group that starts at once; after QUEUE_WAIT, whoever is there + bots ---------------
R.GROUPS.clear(); R.MEMBER_OF.clear()
with db() as c:
    c.execute("DELETE FROM raid_runs")
    for uid, name in ((4, "Gary"), (5, "Erika"), (6, "Koga"), (7, "Sabrina"), (8, "Blaine")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 2)", (uid, name))
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                  "(?, 1, 25, 'pikachu', 50, 1, '{}', '{}', '[\"tackle\"]')", (uid,))
t0 = 400 * R.RAID_INTERVAL + 60
for k, uid in enumerate((4, 5, 6)):
    R.queue_join(uid, f"P{uid}", 1, now=t0 + k)
assert R.queue_count(t0 + 5) == 3 and run(R.match_queue(t0 + 5)) == []          # 3 waiting: not yet
R.queue_join(7, "P7", 1, now=t0 + 6)
made = run(R.match_queue(t0 + 7))
assert len(made) == 1 and made[0].members == [4, 5, 6, 7] and made[0].bots == 0 and made[0].state == "ready"
assert R.queue_count(t0 + 7) == 0 and R.group_of(5) is made[0]
R.queue_join(8, "P8", 1, now=t0 + 10)
assert run(R.match_queue(t0 + 20)) == []                                         # alone, waiting
R.queue_seen(8, now=t0 + 100)
made = run(R.match_queue(t0 + 10 + R.QUEUE_WAIT))
assert len(made) == 1 and made[0].members == [8] and made[0].bots == 3          # waited long enough: bots fill
print("queue ok")
# ---- open only for the first 50 minutes of each window ----------------------------------------------------------------
R.RAID_OPEN = OPEN_FOR
w0 = 500 * R.RAID_INTERVAL
assert R.is_open(w0 + 60) and R.is_open(w0 + 49 * 60) and not R.is_open(w0 + 51 * 60)
assert R.closes_at(w0 + 60) == w0 + 50 * 60 and R.opens_at(w0 + 51 * 60) == w0 + R.RAID_INTERVAL
R.GROUPS.clear(); R.MEMBER_OF.clear(); R.QUEUE.clear()
for bad in (lambda: run(R.create(4, "Gary", now=w0 + 51 * 60)), lambda: R.queue_join(4, "Gary", 1, now=w0 + 51 * 60)):
    try:
        bad(); raise AssertionError("closed")
    except R.RaidError:
        pass
R.QUEUE[4] = {"name": "Gary", "mon": 1, "since": w0, "seen": w0}
assert run(R.match_queue(w0 + 51 * 60)) == [] and not R.QUEUE                   # closing empties the queue
print("open window ok")
print("RAID TESTS PASSED")
