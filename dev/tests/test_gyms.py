"""Kanto gyms (gyms.py, cmds/gyms.py, views/gym_battle.py): finding leaders, !gym and !badges, the first fight for the
badge, the daily rematch (spent at the start, given back if the battle can't start), rewards, and what badges do for
wild encounters."""
import asyncio, json, random
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.builder import build_pokemon
from pokebot import gyms as G; import pokebot.gyms as _G; _G.current_region = lambda now=None: "kanto"   # (these tests are Kanto's season)
from pokebot.cmds import gyms as CG
from pokebot.config import RARITY_WEIGHTS, WILD_MAX_LEVEL
from pokebot.wild import wild_level_range
from pokebot.views import team_preview as TP
from pokebot.views import wild_battle as WB
from pokebot.views.gym_battle import GymBattleView

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

# ---- finding a leader: name, alias, city, type (English / Spanish), badge ----
assert [G.find_gym(t) for t in ("brock", "Surge", "lt. surge", "Pewter City", "roca", "water", "boulder badge", "cascade",
                                "nope", "")] == \
    ["brock", "lt-surge", "lt-surge", "brock", "brock", "misty", "brock", "misty", None, None]
print("find ok")

# ---- what badges do: the wild level ceiling and the rarity odds ----
assert G.wild_ceiling(0) == WILD_MAX_LEVEL == 60 and G.wild_ceiling(8) == 92
w0, w8 = G.rarity_weights(0), G.rarity_weights(8)
assert w0 == RARITY_WEIGHTS and abs(sum(w8.values()) - sum(w0.values())) < 1e-9
assert w8["common"] < w0["common"] and w8["rare"] > w0["rare"] and w8["very_rare"] > w0["very_rare"]
lo, hi = wild_level_range(None, "x", 600)
lo8, hi8 = wild_level_range(None, "x", 600, ceiling=92)
assert lo8 == lo and hi8 == min(92, hi + 32) and hi <= 60, (lo, hi, lo8, hi8)
print("badge effects ok")

# ---- a test leader team ----
TEAM = """
Gengar @ Life Orb
Ability: Cursed Body
Tera Type: Ghost
- Tackle

Hariyama
Ability: Guts
- Tackle
"""
G.GYMS["brock"]["team"] = TEAM
G.GYMS["brock"]["rematch_team"] = TEAM
G.GYMS["misty"]["team"] = G.GYMS["misty"]["rematch_team"] = ""          # a leader without a team: "coming soon"
team = run(G.build_gym_team("brock"))
assert [p["level"] for p in team] == [30, 30]                              # the badge battle: at the leader's level
assert [p["level"] for p in run(G.build_gym_team("brock", rematch=True))] == [100, 100]
assert [G.BADGE_LEVELS[k] for k in G.open_keys("kanto")] == [G.BADGE_LEVELS[k] for k in G.open_keys("johto")] == [30, 36, 42, 48, 54, 60, 66, 72, 76, 80, 84, 88, 92] and G.gym_level("koga", rematch=True) == 100
assert G.ready("brock") and G.ready("brock", rematch=True) and not G.ready("misty")

with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (60, 'Leo', 0)")
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, shiny, "
              "ability, is_hidden_ability, gender) VALUES (60, 1, 25, 'Pikachu', 50, 1, 'Hardy', ?, '{}', ?, 0, 0, 'Static', 0, 'Male')",
              (json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")}),
               json.dumps(["thunderbolt", "tackle"])))
user = Obj(id=60, name="leo", display_name="Leo", mention="<@60>")


class Ctx:
    def __init__(self): self.author = user; self.guild = None; self.interaction = None; self.sent = []
    async def send(self, content=None, **kw): self.sent.append((content, kw))


class Inter:
    def __init__(self, values=None):
        self.user = user; self.channel = Obj(id=7); self.guild = None; self.response = self; self.followup = self
        self.said = []; self.data = {"values": values or []}
    async def edit_message(self, **k): self.said.append(k)
    async def send_message(self, *a, **k): self.said.append(a)
    async def send(self, *a, **k): self.said.append(a)
    async def defer(self, **k): pass
    async def edit_original_response(self, **k): self.said.append(k)


gym, badges = bot.get_command("gym").callback, bot.get_command("badges").callback
async def no_sprite(url): return None
TP.load_sprite = no_sprite
started = []
async def fake_start(ctx, route, slot, opp_factory=None, view_factory=None, ok=True):
    opp = await opp_factory()
    me = await build_pokemon("pikachu", level=50, moves=["thunderbolt"])
    started.append({"route": route["name"], "slot": slot, "view": view_factory(user, [me], opp, route_name=route["name"])})
    return fake_start.ok
fake_start.ok = True
TP.start_wild_battle = fake_start
WB.BattleView.render_file = lambda self, *a, **k: None

# ---- !gym: the list ----
ctx = Ctx(); run(gym(ctx))
e = ctx.sent[0][1]["embed"]
fields = {f.name: f.value for f in e.fields}
assert fields["Brock (Rock)"] == "Challenge for the Boulder Badge" and fields["Misty (Water)"] == "Coming soon", fields
assert e.footer.text == "Badges: 0/8" if hasattr(e.footer, "text") else True
ctx = Ctx(); run(gym(ctx, "misty")); assert ctx.sent[0][0] == "Misty's team isn't ready yet. Coming soon!"
ctx = Ctx(); run(gym(ctx, "gary")); assert ctx.sent[0][0].startswith("There is no gym leader called **gary**")
print("list ok")

# ---- the first fight: team preview, lead, battle; winning gives the badge and 10,000 coins ----
ctx = Ctx(); run(gym(ctx, "brock"))
view = ctx.sent[0][1]["view"]
assert isinstance(view, CG.GymView) and not view.rematch and [f.value for f in ctx.sent[0][1]["embed"].fields] == \
    ["The Boulder Badge and 10,000 coins"]
run(view.fight(Inter()))
assert view.children[0].placeholder == "Choose your lead!" and len(view.team) == 2
run(view.choose_lead(Inter(["1"])))
battle = started[-1]["view"]
assert isinstance(battle, GymBattleView) and started[-1]["route"] == "Gym Leader Brock" and started[-1]["slot"] == "1"
me = battle.party[0]                                       # the level 50 Pikachu fights at Brock's 30 (nothing saved)
assert me["level"] == 30 and me["true_level"] == 50 and me["current_hp"] == me["max_hp"]
assert battle.field["trainer"] and battle.author_text() == "Gym Leader Brock (Rock)"
assert battle.ai_options()["turns"] == 9 and battle.ai_options()["allow_z"]
log = []; battle.pay_victory(log)
assert log[0] == "You defeated Gym Leader Brock! You got 10,000 coins and the Boulder Badge!", log
assert len(log) == 1, log                                    # the badge battle drops no item (only rematches)
assert G.badges_of(60) == {"brock"} and G.badge_count(60) == 1
with db() as c: assert c.execute("SELECT coins FROM trainers WHERE user_id = 60").fetchone()["coins"] == 10_000
log = []; battle.pay_victory(log)                        # the same first fight won again (e.g. resumed): no second payment
assert log == ["You defeated Gym Leader Brock again!"], log
with db() as c: assert c.execute("SELECT coins FROM trainers WHERE user_id = 60").fetchone()["coins"] == 10_000
print("first fight ok")

# ---- the rematch: once a day, spent at the start, given back when the battle can't start ----
ctx = Ctx(); run(gym(ctx, "brock"))
view = ctx.sent[0][1]["view"]
assert view.rematch and ctx.sent[0][1]["embed"].title == "Rematch: Gym Leader Brock"
run(view.fight(Inter()))
fake_start.ok = False
run(view.choose_lead(Inter(["1"])))
assert G.rematch_ready_at(60, "brock") == 0                                       # couldn't start: given back
ctx = Ctx(); run(gym(ctx, "brock")); view = ctx.sent[0][1]["view"]; run(view.fight(Inter()))
fake_start.ok = True
run(view.choose_lead(Inter(["1"])))
assert G.rematch_ready_at(60, "brock") > 0 and started[-1]["view"].rematch
ctx = Ctx(); run(gym(ctx, "brock")); assert ctx.sent[0][0].startswith("You already fought today's rematch against Brock. Next one <t:")
random.seed(0)
log = []; started[-1]["view"].pay_victory(log)
assert log[0] == "You won the rematch against Brock! You got 10,000 coins!" and log[1].startswith("Item found: **"), log
with db() as c:
    owned = c.execute("SELECT COUNT(*) FROM items WHERE user_id = 60 AND quantity > 0").fetchone()[0]
    qt = c.execute("SELECT quintetos FROM trainers WHERE user_id = 60").fetchone()["quintetos"]   # (a Quintetos drop is paid out)
    assert (owned >= 1 or qt) and c.execute("SELECT coins FROM trainers WHERE user_id = 60").fetchone()["coins"] == 20_000
assert G.claim_rematch(60, "brock") is False                                         # still today
assert started[-1]["view"].party[0]["level"] == 50                         # the level 100 rematch caps nothing
print("rematch ok")

# ---- Thick Club: Marowak's Attack doubled (Giovanni's), nobody else's ----
from pokebot.engine.damage import calc_damage
from pokebot.engine.ai import new_field
import pokebot.engine.damage as D
async def thick():
    wak = await build_pokemon("hariyama", level=50, moves=["tackle"])       # (the test data has no Marowak: dressed up)
    foe = await build_pokemon("pikachu", level=50, moves=["tackle"])
    wak["side"], foe["side"] = "player", "opp"
    f = new_field([wak], foe)
    move = wak["moves"][0]
    random.seed(3); plain = calc_damage(wak, foe, move, field=f)
    wak["held_item"] = "thick-club"
    random.seed(3); club = calc_damage(wak, foe, move, field=f)
    wak["species"] = "marowak"
    random.seed(3); wak_club = calc_damage(wak, foe, move, field=f)
    return plain, club, wak_club
plain, club, wak_club = run(thick())
assert club[0] == plain[0] and wak_club[0] > 1.8 * plain[0], (plain, club, wak_club)
print("thick club ok")

# ---- !badges ----
ctx = Ctx(); run(badges(ctx)); e = ctx.sent[0][1]["embed"]
assert e.title == "Leo's badges: 1/8" and "✅ Boulder Badge (Brock)" in e.description and "level 64" in e.fields[0].value
print("badges ok")

# ---- wild battles use the trainer's badges ----
seen = {}
async def fake_generate(route, max_level=None, ceiling=None, weights=None, missions=None, party=None, hunt=None):
    seen.update(ceiling=ceiling, weights=weights); return None
WB.generate_wild = fake_generate
class WCtx(Ctx):
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
run(WB.start_wild_battle(WCtx(), {"name": "x"}))
assert seen["ceiling"] == 64 and seen["weights"] == G.rarity_weights(1), seen
WB.ACTIVE_BATTLES.discard(60)

# ---- !testgym (developers): the same battle, no rewards, no rematch used ----
from pokebot.bot import bot as BOT
with db() as c: coins_before = c.execute("SELECT coins FROM trainers WHERE user_id = 60").fetchone()["coins"]
ready_before = G.rematch_ready_at(60, "brock")
ctx = Ctx(); run(BOT.get_command("testgym").callback(ctx, "brock", "rematch"))
view = ctx.sent[0][1]["view"]
assert view.test and view.rematch and ctx.sent[0][1]["embed"].title == "Test: Rematch: Gym Leader Brock"
run(view.fight(Inter())); run(view.choose_lead(Inter(["1"])))
battle = started[-1]["view"]
assert battle.test and battle.author_text().startswith("Test: ")
log = []; battle.pay_victory(log)
assert log == ["You beat Brock in a test battle (no rewards)."], log
with db() as c: assert c.execute("SELECT coins FROM trainers WHERE user_id = 60").fetchone()["coins"] == coins_before
assert G.rematch_ready_at(60, "brock") == ready_before                               # no rematch used
ctx = Ctx(); run(BOT.get_command("testgym").callback(ctx, "nobody")); assert ctx.sent[0][0].startswith("Usage")
print("testgym ok")
# ---- the Elite Four: all 8 badges, then in order; beating the Champion: level 100 and rarer encounters ----
assert G.elite_keys("kanto") == ["lorelei", "bruno", "agatha", "lance", "blue"] and len(G.gym_keys("kanto")) == 8
assert all(G.ready(k) for k in G.elite_keys("kanto")) and G.ready("lorelei", rematch=True)
assert [G.GYMS[k]["type"] for k in G.elite_keys("kanto")] == ["Ice", "Fighting", "Ghost", "Dragon", "Mixed"]
assert G.find_gym("hielo") == "lorelei" and G.find_gym("lance") == "lance" and G.title_of("blue") == "Champion"
assert G.locked_reason(61, "brock") is None and "8 Kanto badges" in G.locked_reason(61, "lorelei", set())
eight = set(G.gym_keys("kanto"))
assert G.locked_reason(61, "lorelei", eight) is None
assert G.locked_reason(61, "bruno", eight) == "The Elite Four is fought in one go: start with Lorelei."   # (test_elite.py)
assert not G.elite_done(eight | {"lorelei"}) and G.elite_done(eight | set(G.elite_keys("kanto")))
assert G.wild_ceiling(8) == 92 and G.wild_ceiling(8, True) == 100
r8, r_elite = G.rarity_weights(8), G.rarity_weights(8, True)
assert r_elite["common"] < r8["common"] and r_elite["rare"] > r8["rare"] and r_elite["very_rare"] > r8["very_rare"]
with db() as c:
    c.execute("DELETE FROM gym_badges WHERE user_id = 62")
for k in G.gym_keys("kanto") + ["lorelei"]:
    G.give_badge(62, k)
assert G.badge_count(62) == 8 and G.progress(62) == (8, False)
saved, G.GYMS["lorelei"]["rematch_team"] = G.GYMS["lorelei"]["rematch_team"], ""
assert "lorelei" not in G.rematches_of(62)                          # a rematch team not pasted yet: no rematch
G.GYMS["lorelei"]["rematch_team"] = saved
assert "lorelei" not in G.rematches_of(62)                          # Lorelei alone: no rematch before the Champion
for k in G.elite_keys("kanto"):
    G.give_badge(62, k)
assert G.progress(62) == (8, True) and G.rematches_of(62)["lorelei"] == 0
print("elite four ok")

# ---- Cancel before the battle starts: on the Fight! screen and the team preview, nothing spent -----------------------
from types import SimpleNamespace as _NS
from pokebot.views.team_preview import PreviewFightView as _PV
class _Edit:
    async def edit_message(self, **k): self.k = k
    async def send_message(self, *a, **k): self.sent = a
_v = _PV(62)
assert [c.label for c in _v.children] == ["Fight!", "Cancel"]
_given = []
_v.give_back = lambda: _given.append(1)
_i = _NS(user=_NS(id=99), response=_Edit())
asyncio.run(_v.cancel(_i))                                  # someone else: refused, nothing changes
assert not _v.started and _i.response.sent
_i = _NS(user=_NS(id=62), response=_Edit())
asyncio.run(_v.cancel(_i))
assert _v.started and _i.response.k["view"] is None and "cancelled" in _i.response.k["content"]
assert not _given                                           # no try was claimed, so none to give back
print("cancel ok")
print("GYM TESTS PASSED")
