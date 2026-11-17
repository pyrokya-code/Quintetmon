"""World bosses: once a day, at a random time, a boss appears for BOSS_DURATION. It is announced in every server's legendary
channel (!legendchannel) and every trainer gets ONE try at it with `!boss` (Spanish `!jefe`). `!spawnboss` (developers)
makes one appear right away, for testing or events.
The teams are in bosses.py, the battle in views/boss_battle.py.
"""

from __future__ import annotations

import random
import time

import discord
from discord.ext import tasks

from pokebot.bosses import BOSSES, build_boss_team
from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES, TRADES, is_dev
from pokebot.cmds.daily import ChannelCtx
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.i18n import LocalizedView, _current, lang_from_locale
from pokebot.views.boss_battle import BossBattleView
from pokebot.views.wild_battle import start_wild_battle

BOSS_DURATION = 2 * 3600            # how long a boss stays
DAY = 24 * 3600


# ---------------------------------------------------------------------------------------------- spawns
def _meta(conn, key):
    row = conn.execute("SELECT value FROM boss_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def random_time_in_day(day_start):
    """A random moment of that UTC day that still leaves the boss its full stay inside the day."""
    return int(day_start + random.randint(0, DAY - BOSS_DURATION))


def next_spawn_time(now=None):
    """When the next boss appears (planned once, stored in boss_meta)."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        planned = _meta(conn, "next_spawn")
        if planned is not None:
            return int(planned)
        today = now - now % DAY
        when = random_time_in_day(today)
        if when <= now:
            when = random_time_in_day(today + DAY)
        conn.execute("INSERT OR REPLACE INTO boss_meta (key, value) VALUES ('next_spawn', ?)", (str(when),))
    return when


def active_spawn(now=None):
    """The boss that is up right now (a boss_spawns row), or None."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        return conn.execute("SELECT * FROM boss_spawns WHERE started_at <= ? AND ends_at > ? ORDER BY id DESC LIMIT 1",
                            (now, now)).fetchone()


def spawn_boss(now=None, key=None):
    """Makes a boss appear now and plans the next one for a random time of the next day. Returns the spawn row."""
    now = int(now if now is not None else time.time())
    key = key or random.choice(sorted(BOSSES))
    with db() as conn:
        cur = conn.execute("INSERT INTO boss_spawns (boss_key, started_at, ends_at, announced) VALUES (?, ?, ?, 0)",
                           (key, now, now + BOSS_DURATION))
        spawn_id = cur.lastrowid
        tomorrow = now - now % DAY + DAY
        conn.execute("INSERT OR REPLACE INTO boss_meta (key, value) VALUES ('next_spawn', ?)",
                     (str(random_time_in_day(tomorrow)),))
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
    """Posts the boss in every server's legendary channel, in that server's language."""
    boss = BOSSES[spawn["boss_key"]]
    with db() as conn:
        rows = conn.execute("SELECT guild_id, channel_id FROM legend_channels").fetchall()
        conn.execute("UPDATE boss_spawns SET announced = 1 WHERE id = ?", (spawn["id"],))
    for row in rows:
        channel = bot.get_channel(row["channel_id"])
        if channel is None:
            continue
        _current.set(lang_from_locale(getattr(getattr(channel, "guild", None), "preferred_locale", None)))
        embed = discord.Embed(title=f"A world boss appeared: {boss['name']}!", color=discord.Color.dark_red(),
                              description=f"Its team is level {boss['level']}. It leaves <t:{spawn['ends_at']}:R>. "
                                          f"Every trainer gets one try: use `!boss`.")
        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            LOGGER.warning("Could not announce the boss in %s: %s", row["channel_id"], e)


@tasks.loop(seconds=60)
async def boss_spawner():
    now = time.time()
    if active_spawn(now) is None and now >= next_spawn_time(now):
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
def team_preview(key):
    from pokebot.bosses import parse_showdown
    return ", ".join(m["species"] for m in parse_showdown(BOSSES[key]["team"]))


class BossView(LocalizedView):
    def __init__(self, user_id, spawn, slot=None):
        super().__init__(timeout=900)
        self.user_id, self.spawn, self.slot = user_id, spawn, slot
        btn = discord.ui.Button(label="Fight!", style=discord.ButtonStyle.danger)
        btn.callback = self.fight
        self.add_item(btn)

    async def fight(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Use `!boss` to get your own try.")
            return
        if interaction.user.id in ACTIVE_BATTLES or interaction.user.id in TRADES:
            await interaction.response.send_message("Finish your current battle or trade first!")
            return
        spawn = active_spawn()
        if spawn is None or spawn["id"] != self.spawn["id"]:
            await interaction.response.edit_message(content="The boss has already left.", embed=None, view=None)
            self.stop()
            return
        if not claim_attempt(spawn["id"], self.user_id):
            await interaction.response.edit_message(content="You already used your try against this boss.", embed=None, view=None)
            self.stop()
            return
        await interaction.response.edit_message(view=None)
        self.stop()
        key, team_box = spawn["boss_key"], {}

        async def make_opp():
            team_box["team"] = await build_boss_team(key)
            return team_box["team"][0] if team_box["team"] else None

        def make_view(owner, party, opp, route_name=None):
            return BossBattleView(owner, party, team_box["team"], key, spawn["id"], route_name=route_name)

        started = await start_wild_battle(ChannelCtx(interaction), {"name": f"World boss: {BOSSES[key]['name']}"}, self.slot,
                                          opp_factory=make_opp, view_factory=make_view)
        if not started:                                  # couldn't start (busy, bad slot, API error): the try is given back
            give_attempt_back(spawn["id"], self.user_id)


@bot.hybrid_command(name="boss")
async def boss_cmd(ctx, *, slot: str = None):
    """The world boss that is up right now, and your one try against it: `!boss [party slot]` picks your lead."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send("You are not registered yet. Use `!register` first.")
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
    embed.add_field(name="Team", value=team_preview(spawn["boss_key"]), inline=False)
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
    """Developer only: a boss appears now (`!spawnboss [boss key]`)."""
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
