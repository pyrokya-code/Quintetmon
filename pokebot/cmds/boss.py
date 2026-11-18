"""World bosses: once a day, at a random time, a boss appears for BOSS_DURATION. It is announced in every server's legendary
channel (!legendchannel) and every trainer gets ONE try at it with `!boss` (Spanish `!jefe`). `!spawnboss` (developers)
makes one appear right away, for testing or events.
The teams are in bosses.py, the battle in views/boss_battle.py.
"""

from __future__ import annotations

import asyncio
import random
import time

import discord
from discord.ext import tasks

from pokebot.bosses import BOSSES, build_boss_team
from pokebot.bot import bot
from pokebot.builder import OWNED_COLS, apply_battle_level, attach_forms, pokemon_from_row
from pokebot.checks import ACTIVE_BATTLES, TRADES, is_dev
from pokebot.cmds.daily import ChannelCtx
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.engine.ai import new_field
from pokebot.engine.planner import best_lead
from pokebot.i18n import LocalizedView, _current, lang_from_locale, tr
from pokebot.rendering import load_sprite, render_team_preview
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
class BossView(LocalizedView):
    """!boss: Fight! opens the team preview (the boss's team and yours, as a picture) and a menu to choose your lead. The
    boss picks its own lead without knowing yours (planner.best_lead); the try is only spent once you choose."""

    def __init__(self, user_id, spawn, slot=None):
        super().__init__(timeout=900)
        self.user_id, self.spawn, self.slot = user_id, spawn, slot
        self.team, self.slots, self.started = None, [], False
        btn = discord.ui.Button(label="Fight!", style=discord.ButtonStyle.danger)
        btn.callback = self.fight
        self.add_item(btn)

    async def still_open(self, interaction):
        """Owner, not busy, the boss still up and the try still unused. Answers and returns False otherwise."""
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Use `!boss` to get your own try.")
            return False
        if interaction.user.id in ACTIVE_BATTLES or interaction.user.id in TRADES:
            await interaction.response.send_message("Finish your current battle or trade first!")
            return False
        spawn = active_spawn()
        if spawn is None or spawn["id"] != self.spawn["id"]:
            await interaction.response.edit_message(content="The boss has already left.", embed=None, view=None, attachments=[])
            self.stop()
            return False
        if attempt_status(spawn["id"], self.user_id):
            await interaction.response.edit_message(content="You already used your try against this boss.", embed=None,
                                                    view=None, attachments=[])
            self.stop()
            return False
        return True

    async def fight(self, interaction):
        """Team preview: both teams in a picture, and the lead menu."""
        if not await self.still_open(interaction):
            return
        await interaction.response.defer()
        user = interaction.user
        with db() as conn:
            rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                                (user.id,)).fetchall()
        if not rows:
            await interaction.followup.send("Your Party is empty. Use `!swap 1 <box_slot>` to assign a Lead!")
            return
        try:
            loaded = await asyncio.gather(*(pokemon_from_row(r) for r in rows))
            pairs = [(r["slot"], apply_battle_level(p, r)) for r, p in zip(rows, loaded) if p]
            party = [p for _, p in pairs]
            await asyncio.gather(*(attach_forms(p) for p in party))
            if self.team is None:
                team = await build_boss_team(self.spawn["boss_key"])
                field = new_field(party, team[0])
                field["parties"]["opp"] = team
                lead = await asyncio.to_thread(best_lead, field)
                self.team = [team[lead]] + [m for i, m in enumerate(team) if i != lead]
            self.slots = [slot for slot, _ in pairs]
            sprites = await asyncio.gather(*(load_sprite(m["front_sprite"]) for m in party + self.team))
            boss = BOSSES[self.spawn["boss_key"]]
            buf = await asyncio.to_thread(render_team_preview, party, [{**m, "label": m["name"]} for m in self.team],
                                          sprites[:len(party)], sprites[len(party):], 3, tr("Your team"),
                                          tr(f"{boss['name']}'s team"))
        except Exception as e:
            LOGGER.error("Boss team preview failed", exc_info=e)
            await interaction.followup.send("Error starting battle. Please try again.")
            return
        preselect = str(self.slot) if self.slot and str(self.slot).isdigit() else None
        options = [discord.SelectOption(label=f"{slot}. {p['name']} Lv.{p['level']}", value=str(slot),
                                        default=str(slot) == preselect) for slot, p in pairs]
        self.clear_items()
        select = discord.ui.Select(placeholder="Choose your lead!", options=options)
        select.callback = self.choose_lead
        self.add_item(select)
        embed = discord.Embed(title=f"World boss: {boss['name']}", color=discord.Color.dark_red(),
                              description="Team preview: choose your lead below. The boss has already picked its own "
                                          "(it can't see yours). Your try is used once you choose.")
        embed.set_image(url="attachment://preview.png")
        await interaction.edit_original_response(embed=embed, view=self, attachments=[discord.File(buf, "preview.png")])

    async def choose_lead(self, interaction):
        if self.started or not await self.still_open(interaction):
            return
        slot = interaction.data["values"][0]
        if not claim_attempt(self.spawn["id"], self.user_id):
            await interaction.response.edit_message(content="You already used your try against this boss.", embed=None,
                                                    view=None, attachments=[])
            self.stop()
            return
        self.started = True
        await interaction.response.edit_message(view=None)
        self.stop()
        key, team = self.spawn["boss_key"], self.team

        async def make_opp():
            return team[0]

        def make_view(owner, party, opp, route_name=None):
            return BossBattleView(owner, party, team, key, self.spawn["id"], route_name=route_name)

        started = await start_wild_battle(ChannelCtx(interaction), {"name": f"World boss: {BOSSES[key]['name']}"}, slot,
                                          opp_factory=make_opp, view_factory=make_view)
        if not started:                                  # couldn't start (busy, bad slot, API error): the try is given back
            give_attempt_back(self.spawn["id"], self.user_id)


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
