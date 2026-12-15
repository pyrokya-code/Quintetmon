"""The raid remembers the Pokemon last brought (raids.remember_pick / last_pick, user_settings "raid_last"): a new group,
a joined one or the guild boss starts with it picked; the queue page offers it (/api/raid "last"); a released one is
forgotten."""
import asyncio, json
from fakes import *  # noqa: F401,F403
from pokebot.database import db, init_db
init_db()
from pokebot import raids as R

def run(c): return asyncio.new_event_loop().run_until_complete(c)
RAID = {"window": R.raid_window(), "stars": 4, "floors": [{"dex": 25, "tier": "common", "level": 75, "tera": "Electric", "stars": 4}]}
async def fixed(now=None): return dict(RAID)
R.current_raid = fixed
R._need_open = lambda now=None: None
R.ran_this_window = lambda uid, w: False

with db() as c:
    for uid, name in ((1, "Ash"), (2, "Misty")):
        c.execute("INSERT INTO trainers (user_id, name, coins, next_poke_id) VALUES (?, ?, 0, 3)", (uid, name))
        for mid in (1, 2):
            c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES "
                      "(?, ?, 297, 'hariyama', 100, ?, '{}', '{}', '[\"tackle\"]')", (uid, mid, mid))

assert R.last_pick(1) is None
g = run(R.create(1, "Ash"))
assert 1 not in g.picks                                   # nothing remembered yet
R.pick(1, 2)
assert R.last_pick(1) == 2
R.leave(1)
g = run(R.create(1, "Ash"))
assert g.picks[1] == 2                                    # preselected
R.invite(1, 2)
R.queue_join(2, "Misty", 1); R.queue_leave(2)             # the queue remembers too
R.join(2, "Misty", g.id)
assert g.picks[2] == 1
R.pick(2, 2); assert g.picks[2] == 2 and R.last_pick(2) == 2   # a new pick replaces it
R.start(1)
assert g.state == "ready"
R.disband(g)
with db() as c:
    c.execute("DELETE FROM pokedex WHERE user_id = 1 AND id = 2")
assert R.last_pick(1) is None                             # released: forgotten
g = run(R.create(1, "Ash"))
assert 1 not in g.picks
print("RAID LAST PICK OK")
