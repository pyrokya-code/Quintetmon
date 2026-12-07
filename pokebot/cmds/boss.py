"""World bosses: there is always one up. Each UTC day a boss (picked at random) stays from the moment it appears until the
day ends, and every trainer gets ONE try at it per day (the Activity's Fight tab; `!boss`). It is announced by DM to whoever
switched the boss alert on (alerts.py). `!spawnboss` (developers) swaps in a fresh one right away, for testing or events.
The teams are in bosses.py, the battle in views/boss_battle.py.
"""

from __future__ import annotations

import random
import time

import discord
from discord.ext import tasks

from pokebot.bosses import BOSSES, build_boss_team
from pokebot.bot import bot
from pokebot.checks import is_dev
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.views.boss_battle import BossBattleView
from pokebot.views.team_preview import PreviewFightView

DAY = 24 * 3600
BOSS_DURATION = DAY                 # (the longest a boss stays: one appearing mid-day leaves when that day ends)


# ---------------------------------------------------------------------------------------------- spawns
def _meta(conn, key):
    row = conn.execute("SELECT value FROM boss_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def random_time_in_day(day_start):
    """A random moment of that UTC day that still leaves the boss its full stay inside the day."""
    return int(day_start + random.randint(0, DAY - BOSS_DURATION))


def next_spawn_time(now=None):
    """When the next boss appears: at once when none is up, else when today's leaves (the next UTC midnight)."""
    now = int(now if now is not None else time.time())
    return now if active_spawn(now) is None else now - now % DAY + DAY


def active_spawn(now=None):
    """The boss that is up right now (a boss_spawns row), or None."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        return conn.execute("SELECT * FROM boss_spawns WHERE started_at <= ? AND ends_at > ? ORDER BY id DESC LIMIT 1",
                            (now, now)).fetchone()


def spawn_boss(now=None, key=None):
    """Makes a boss appear now, until the end of this UTC day (any boss still up leaves). Returns the spawn row."""
    now = int(now if now is not None else time.time())
    key = key or random.choice(sorted(BOSSES))
    with db() as conn:
        conn.execute("UPDATE boss_spawns SET ends_at = ? WHERE started_at <= ? AND ends_at > ?", (now, now, now))
        cur = conn.execute("INSERT INTO boss_spawns (boss_key, started_at, ends_at, announced) VALUES (?, ?, ?, 0)",
                           (key, now, now - now % DAY + DAY))
        spawn_id = cur.lastrowid
        return conn.execute("SELECT * FROM boss_spawns WHERE id = ?", (spawn_id,)).fetchone()


def attempt_status(spawn_id, user_id):
    with db() as conn:
        row = conn.execute("SELECT status FROM boss_attempts WHERE spawn_id = ? AND user_id = ?", (spawn_id, user_id)).fetchone()
    return row["status"] if row else None


def claim_attempt(spawn_id, user_id):
    """Takes this trainer's one try (True), or False when it was already used."""
    with db() as conn:
        return conn.execute("INSERT OR IGNORE INTO boss_attempts (spawn_id, user_id, status) VALUES (?, ?, 'fought')",
                            (spawn_id, user_id)).rowcount == 1


def give_attempt_back(spawn_id, user_id):
    with db() as conn:
        conn.execute("DELETE FROM boss_attempts WHERE spawn_id = ? AND user_id = ? AND status = 'fought'", (spawn_id, user_id))


async def announce(spawn):
    """A new boss: a DM to every player who switched the boss alert on (alerts.py). Marked announced first."""
    boss = BOSSES[spawn["boss_key"]]
    with db() as conn:
        conn.execute("UPDATE boss_spawns SET announced = 1 WHERE id = ?", (spawn["id"],))
    from pokebot.alerts import boss_appeared                     # and by DM to whoever asked (alerts.py)
    boss_appeared(boss["name"], boss["level"], spawn["ends_at"])


@tasks.loop(seconds=60)
async def boss_spawner():
    now = time.time()
    if active_spawn(now) is None:                         # always one up: a new one each UTC day
        spawn = spawn_boss(now)
        LOGGER.info("World boss %s appeared until %s", spawn["boss_key"], spawn["ends_at"])
        await announce(spawn)


@boss_spawner.before_loop
async def _wait_ready():
    await bot.wait_until_ready()


@boss_spawner.error
async def _spawner_error(error):
    LOGGER.error("Boss spawner crashed", exc_info=error)


# ---------------------------------------------------------------------------------------------- !boss
class BossView(PreviewFightView):
    """!boss: Fight! opens the team preview and the lead menu (views/team_preview.py). The try is spent once you choose."""
    FOREIGN = "Open Battle to get your own try."

    def __init__(self, user_id, spawn, slot=None):
        super().__init__(user_id, slot)
        self.spawn = spawn

    @property
    def boss(self):
        return BOSSES[self.spawn["boss_key"]]

    def opponent_name(self):
        return self.boss["name"]

    def title(self):
        return f"World boss: {self.boss['name']}"

    def preview_text(self):
        return ("Team preview: choose your lead below. The boss has already picked its own (it can't see yours). "
                "Your try is used once you choose.")

    def blocked(self):
        spawn = active_spawn()
        if spawn is None or spawn["id"] != self.spawn["id"]:
            return "The boss has already left."
        if attempt_status(spawn["id"], self.user_id):
            return "You already used your try against this boss."
        return None

    async def build_team(self):
        return await build_boss_team(self.spawn["boss_key"])

    def claim(self):
        return claim_attempt(self.spawn["id"], self.user_id)

    def give_back(self):
        give_attempt_back(self.spawn["id"], self.user_id)

    def make_view(self, owner, party, team, route_name=None):
        return BossBattleView(owner, party, team, self.spawn["boss_key"], self.spawn["id"], route_name=route_name)


@bot.hybrid_command(name="boss")
async def boss_cmd(ctx, *, slot: str = None):
    """The world boss that is up right now, and your one try against it: `!boss [party slot]` picks your lead."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send("You are not registered yet: open Quintetmon (Play) to start.")
            return
    spawn = active_spawn()
    if spawn is None:
        await ctx.send(f"There is no world boss right now. The next one appears <t:{next_spawn_time()}:R>.")
        return
    boss = BOSSES[spawn["boss_key"]]
    status = attempt_status(spawn["id"], ctx.author.id)
    embed = discord.Embed(title=f"World boss: {boss['name']}", color=discord.Color.dark_red(),
                          description=f"Level {boss['level']} team. It leaves <t:{spawn['ends_at']}:R>. One try per trainer: "
                                      "giving up or losing spends it.")
    embed.add_field(name="Reward", value=f"{boss['coins']:,} coins and a rare item", inline=False)
    if status == "won":
        await ctx.send("You already defeated this boss. Well done!", embed=embed)
    elif status:
        await ctx.send("You already used your try against this boss.", embed=embed)
    else:
        await ctx.send(embed=embed, view=BossView(ctx.author.id, spawn, slot))


@bot.command(name="spawnboss", hidden=True)          # prefix only, like !give
@is_dev()
async def spawnboss_cmd(ctx, key: str = None):
    """Developer only: a boss appears now (`!spawnboss [boss key]`), or `!spawnboss end` removes the current one."""
    if key in ("end", "stop", "remove"):
        spawn = active_spawn()
        if spawn is None:
            await ctx.send("There is no boss up right now.")
            return
        with db() as conn:
            conn.execute("UPDATE boss_spawns SET ends_at = ? WHERE id = ?", (int(time.time()), spawn["id"]))
        await ctx.send(f"{BOSSES[spawn['boss_key']]['name']} left. Battles already started can still be finished.")
        return
    if key and key not in BOSSES:
        await ctx.send(f"Unknown boss. Bosses: {', '.join(BOSSES)}")
        return
    if active_spawn() is not None:
        await ctx.send("A boss is already up.")
        return
    spawn = spawn_boss(key=key)
    await announce(spawn)
    await ctx.send(f"{BOSSES[spawn['boss_key']]['name']} appeared until <t:{spawn['ends_at']}:t>.")


def start_spawner():
    if not boss_spawner.is_running():
        boss_spawner.start()


bot.boss_spawner = boss_spawner
