"""!set: a Pokemon fights at a battle level below its real level. The real level, EXP and stored data never change."""
import asyncio, json
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.builder import build_pokemon
from pokebot.i18n import tr
from pokebot.pvp import load_pvp_party
from pokebot.ranked import level_for_ranked

LOOP = asyncio.new_event_loop()
def run(coro): return LOOP.run_until_complete(coro)

IVS = json.dumps({k: 31 for k in ("hp", "attack", "defense", "special-attack", "special-defense", "speed")})
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (30, 'Mia', 0)")
    for i, (pid, name, level, exp) in enumerate(((297, "Hariyama", 100, 1_000_000), (25, "Pikachu", 1, 0)), start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, nature, ivs, evs, moves, exp, "
                  "shiny, ability, is_hidden_ability, gender) VALUES (30,?,?,?,?,?,'Hardy',?,'{}',?,?,0,'Guts',0,'Male')",
                  (i, pid, name, level, i, IVS, json.dumps(["tackle"]), exp))
user = Obj(id=30, name="mia", display_name="Mia", mention="<@30>")


class Ctx:
    def __init__(self): self.author = user; self.guild = None; self.sent = []; self.interaction = None
    async def send(self, content=None, **kw): self.sent.append(content)
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    def last(self): return self.sent[-1]


set_cmd = bot.get_command("set").callback
def stored(slot=1):
    with db() as c:
        return c.execute("SELECT level, exp, battle_level FROM pokedex WHERE user_id = 30 AND slot = ?", (slot,)).fetchone()

# ---- the command: only below the real level ----
ctx = Ctx(); run(set_cmd(ctx, "99"))
assert stored()["battle_level"] == 99 and "will battle at **Lv.99**" in ctx.last(), ctx.last()
ctx = Ctx(); run(set_cmd(ctx, "101")); assert ctx.last().startswith("Choose a level from 1 to 99") and stored()["battle_level"] == 99
ctx = Ctx(); run(set_cmd(ctx, "50", "2")); assert ctx.last() == "Pikachu is Lv.1: it can't battle any lower."
ctx = Ctx(); run(set_cmd(ctx, "50", "4")); assert ctx.last() == "Your party slot 4 is empty."
ctx = Ctx(); run(set_cmd(ctx)); assert ctx.last() == "Slot 1: Hariyama Lv.100 -> battles at Lv.99", ctx.last()
assert tr("Hariyama (Lv.100) will battle at **Lv.99**. It keeps its real level and gains no EXP while set. `!set off 1` undoes it.",
          "es").startswith("Hariyama (Nv. 100) combatirá a **nivel 99**")
print("command ok")

# ---- in battle: the lower level and its stats; ranked stays at 100 ----
party = run(load_pvp_party(user))
real = run(build_pokemon("hariyama", level=100, nature="Hardy", ivs=json.loads(IVS)))
hari = party[0]
assert hari["level"] == 99 and hari["true_level"] == 100 and hari["max_hp"] < real["max_hp"] and hari["current_hp"] == hari["max_hp"]
assert party[1]["level"] == 1 and "true_level" not in party[1]
assert level_for_ranked(run(load_pvp_party(user)))[0]["level"] == 100
print("battle level ok")

# ---- winning never saves the lower level, and gives no EXP while set ----
from pokebot.views import wild_battle as WB
async def no_file(self, *a, **k): return None
WB.BattleView.render_file = no_file
wild = run(build_pokemon("pikachu", level=50))
view = WB.BattleView(user, run(load_pvp_party(user)), wild, route_name="x"); view.message = None
log = []; run(view.grant_kill_rewards(log))
assert not any("EXP" in l and "gained" in l for l in log), log
assert (stored()["level"], stored()["exp"]) == (100, 1_000_000), dict(stored())
print("rewards ok")

# ---- off: back to its real level ----
ctx = Ctx(); run(set_cmd(ctx, "off")); assert stored()["battle_level"] is None and "real level again (Lv.100)" in ctx.last()
assert run(load_pvp_party(user))[0]["level"] == 100
print("SET LEVEL TESTS PASSED")
