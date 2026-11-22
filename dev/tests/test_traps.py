"""Partial traps (Magma Storm, Fire Spin, Wrap...) and Mean Look / Block end when the Pokemon that used them leaves
the field or faints; while it stays, they hold."""
import asyncio
from fakes import *  # noqa: F401,F403
from pokebot.database import init_db
init_db()
from pokebot.builder import build_pokemon
from pokebot.engine.ai import new_field
from pokebot.engine.core import is_trapped, release_stale_traps
from pokebot.engine.turn import apply_end_of_turn_effects

def run(c): return asyncio.new_event_loop().run_until_complete(c)
me = run(build_pokemon("pikachu", level=50)); heatran = run(build_pokemon("hariyama", level=50)); other = run(build_pokemon("gengar", level=50))
heatran["side"] = other["side"] = "opp"
f = new_field([me], heatran)
me.update(trapped_turns=4, trapped_move_name="Magma Storm", trapped_by=heatran)
assert is_trapped(me, heatran)                                   # its trapper is still out
log = []; apply_end_of_turn_effects(me, heatran, log, f)
assert me["trapped_turns"] == 3 and any("Magma Storm" in l for l in log)
f["active"]["opp"] = other                                       # Heatran switched out
assert not is_trapped(me, other) and me["trapped_turns"] == 0
me.update(trapped_turns=4, trapped_move_name="Magma Storm", trapped_by=heatran)
log = []; apply_end_of_turn_effects(me, other, log, f)           # no more damage either
assert me["trapped_turns"] == 0 and not any("Magma Storm" in l for l in log), log
me.update(no_escape=True, no_escape_by=heatran)                 # Mean Look / Block
assert is_trapped(me, heatran)
heatran["current_hp"] = 0                                        # the trapper fainted
release_stale_traps(me, heatran); assert not me["no_escape"]
print("TRAP TESTS PASSED")
