"""Which abilities the ability-changing effects can't touch (engine/ability_flags.py, Showdown's Gen 9 flags): Gastro
Acid / Worry Seed / Simple Beam / Entrainment / Neutralizing Gas vs the abilities that can't be suppressed, Role Play /
Doodle vs the uncopyable ones, Skill Swap / Wandering Spirit, Trace, Mummy / Lingering Aroma, and Receiver / Power of
Alchemy for raid teammates."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import ab, apply_on_entry_abilities, refresh_gas
from pokebot.engine import ability_flags as F
from pokebot.engine.extra_moves import EXTRA_HANDLERS as H
import pokebot.engine.core as C

def run(c): return asyncio.new_event_loop().run_until_complete(c)
def fresh(a_ab, b_ab):
    a, b = run(build_pokemon("hariyama", level=50)), run(build_pokemon("pikachu", level=50))
    a["ability"], b["ability"] = a_ab, b_ab
    return a, b, new_field([a], b)
M = {"name": "X", "slug": "x", "target": "target"}
log = []

# names in any spelling
assert F.aid("Embody Aspect (Teal)") == F.aid("embody-aspect--teal-mask") == "embodyaspectteal"
assert F.cant_suppress("Zen Mode") and F.cant_suppress("gulp-missile") and not F.cant_suppress("Commander")
assert F.no_skill_swap("Protosynthesis") and F.no_skill_swap("Wonder Guard") and not F.no_skill_swap("Trace")
assert F.no_role_play("Trace") and F.no_trace("Illusion") and not F.no_trace("Wonder Guard")

# Gastro Acid / Worry Seed / Simple Beam: not on an ability that can't be suppressed, fine on Commander
for slug in ("gastro-acid", "worry-seed", "simple-beam"):
    a, b, f = fresh("Static", "Zen Mode")
    assert not H[slug](a, b, M, log, f), slug
    a, b, f = fresh("Static", "Commander")
    assert H[slug](a, b, M, log, f), slug
a, b, f = fresh("Static", "Truant")
assert not H["worry-seed"](a, b, M, log, f)

# Role Play: the target's must be copyable, the user's must not be stuck
a, b, f = fresh("Static", "Protosynthesis")
assert not H["role-play"](a, b, M, log, f)
a, b, f = fresh("Disguise", "Guts")
assert not H["role-play"](a, b, M, log, f)
a, b, f = fresh("Static", "Gulp Missile")                  # can't be suppressed, but can be copied
assert H["role-play"](a, b, M, log, f) and ab(a) == "gulp-missile"
# Doodle: like Role Play
a, b, f = fresh("Static", "Guts")
assert H["doodle"](a, b, M, log, f) and ab(a) == "guts"
a, b, f = fresh("Static", "Illusion")
assert not H["doodle"](a, b, M, log, f)

# Skill Swap: either one blocks; Trace and Gulp Missile can be swapped
for x, y in (("Wonder Guard", "Guts"), ("Static", "Quark Drive"), ("Static", "Tera Shell"), ("Embody Aspect (Teal)", "Guts")):
    a, b, f = fresh(x, y)
    assert not H["skill-swap"](a, b, M, log, f), (x, y)
a, b, f = fresh("Trace", "Guts")
assert H["skill-swap"](a, b, M, log, f) and ab(a) == "guts" and ab(b) == "trace"

# Entrainment: the user's must be givable, the target's must be replaceable
a, b, f = fresh("Trace", "Guts")
assert not H["entrainment"](a, b, M, log, f)
a, b, f = fresh("Static", "Shields Down")
assert not H["entrainment"](a, b, M, log, f)
a, b, f = fresh("Static", "Commander")
assert H["entrainment"](a, b, M, log, f) and ab(b) == "static"

# Trace
a, b, f = fresh("Trace", "Illusion")
apply_on_entry_abilities(a, b, log, f)
assert ab(a) == "trace"
a, b, f = fresh("Trace", "Wonder Guard")
apply_on_entry_abilities(a, b, log, f)
assert ab(a) == "wonder-guard"

# Neutralizing Gas leaves the abilities that can't be suppressed alone
a, b, f = fresh("Neutralizing Gas", "Zen Mode")
f["active"] = {"player": a, "opp": b}
refresh_gas(f)
assert not b["ability_suppressed"] and ab(b) == "zen-mode"
b["ability"] = "Guts"; refresh_gas(f)
assert b["ability_suppressed"]

# Mummy / Lingering Aroma (on contact): not over an ability that can't be suppressed; they replace each other
contact = {"name": "Tackle", "slug": "tackle", "class": "physical", "makes_contact": True, "type": "Normal", "power": 40}
for att_ab, dfn_ab, after in (("Guts", "Mummy", "mummy"), ("Zen Mode", "Mummy", "zen-mode"), ("Mummy", "Mummy", "mummy"),
                              ("Lingering Aroma", "Mummy", "mummy"), ("Mummy", "Lingering Aroma", "lingering-aroma"),
                              ("Disguise", "Lingering Aroma", "disguise")):
    a, b, f = fresh(att_ab, dfn_ab)
    C.check_contact_abilities(a, b, contact, log, f)
    assert ab(a) == after, (att_ab, dfn_ab, ab(a))
# Wandering Spirit swaps on contact, not with an ability Skill Swap can't take
a, b, f = fresh("Guts", "Wandering Spirit")
C.check_contact_abilities(a, b, contact, log, f)
assert ab(a) == "wandering-spirit" and ab(b) == "guts"
a, b, f = fresh("Commander", "Wandering Spirit")
C.check_contact_abilities(a, b, contact, log, f)
assert ab(a) == "commander" and ab(b) == "wandering-spirit"
print("contact ok")

# Receiver / Power of Alchemy: a raid teammate takes a fainted ally's ability (not one NO_RECEIVER lists)
from pokebot.raid_combat import RaidCombat, Seat
class G:
    pool_max, shield, charges, tera_used, cheers, raid = 5000, False, {}, set(), {}, {"stars": 1}
team = [run(build_pokemon(n, level=50)) for n in ("hariyama", "pikachu", "alakazam")]
boss = run(build_pokemon("gengar", level=50))
team[0]["ability"], team[1]["ability"], team[2]["ability"] = "Huge Power", "Receiver", "Illusion"
c = RaidCombat(G(), boss, [Seat(f"a{i}", m, f"T{i}", i + 1) for i, m in enumerate(team)])
team[2]["current_hp"] = 0; log = []
c.receive_abilities(log)
assert ab(team[1]) == "receiver" and not log                                         # Illusion can't be received
team[0]["current_hp"] = 0
c.receive_abilities(log)
assert ab(team[1]) == "huge-power" and "took on" in log[-1], log
print("ABILITY FLAG TESTS PASSED")
