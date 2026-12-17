"""Legendary spawns every LEGEND_INTERVAL (!legendary) and the task that tells players by DM (alerts.py) when a new
window opens. There are no channel announcements: alerts go to the players who switched them on."""

from __future__ import annotations

import random

import discord
from discord.ext import commands
from discord.ext import tasks

from pokebot.i18n import LocalizedView
from pokebot.api import get_pokemon_base, species_label
from pokebot.bot import bot
from pokebot.builder import build_pokemon
from pokebot.checks import ACTIVE_BATTLES, not_busy
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, LEGENDARY_LEVEL, LOGGER, SHINY_ODDS
from pokebot.database import DBRow, db
from pokebot.views.wild_battle import start_wild_battle


# Time is cut into fixed 3-hour windows (00:00, 03:00, ... UTC). In every window each trainer gets their own random
# legendary / mythical / paradox / Ultra Beast - never the same species as another trainer in that window while
# unused species remain - and may fight it once. Nothing is lost if the bot restarts: everything lives in SQLite.
LEGEND_INTERVAL = 3 * 60 * 60


LEGEND_ROUTE = {"name": "Legendary Encounter"}


def legend_window(now=None):
    """3-hour windows until Dec 3, then 10:00 / 22:00 Argentina time (schedule.py)."""
    from pokebot import schedule
    return schedule.window("legend", now)


def legend_window_end(window):
    from pokebot import schedule
    return schedule.end("legend", window)


def assign_legend(user_id, window):
    """The trainer's spawn for this window (created on first look). Synchronous on purpose: no await between reading
    the species already handed out and writing the new row, so two trainers can't be given the same one."""
    with db() as conn:
        row = conn.execute("SELECT window, user_id, pokemon_id, status FROM legend_spawns WHERE window = ? AND user_id = ?",
                           (window, user_id)).fetchone()
        if row:
            return row
        taken = {r[0] for r in conn.execute("SELECT pokemon_id FROM legend_spawns WHERE window = ?", (window,))}
        everyone = sorted(ALL_LEGENDARY_MYTHICAL_SET)
        pokemon_id = random.choice([i for i in everyone if i not in taken] or everyone)
        conn.execute("INSERT INTO legend_spawns (window, user_id, pokemon_id, status) VALUES (?, ?, ?, 'assigned')",
                     (window, user_id, pokemon_id))
        return DBRow(window=window, user_id=user_id, pokemon_id=pokemon_id, status="assigned")


def set_legend_status(user_id, window, new, expected):
    with db() as conn:
        cur = conn.execute("UPDATE legend_spawns SET status = ? WHERE window = ? AND user_id = ? AND status = ?",
                           (new, window, user_id, expected))
        return cur.rowcount == 1


async def build_legend(pokemon_id, hidden_odds=None, user_id=None):
    """The timed spawn: Hidden Ability 1 in LEGEND_SPAWN_HIDDEN_ODDS; the weekly mission's passes the wild legendary odds.
    `user_id`: the trainer's shiny odds (shiny.py)."""
    from pokebot.config import LEGEND_SPAWN_HIDDEN_ODDS
    from pokebot.shiny import odds
    return await build_pokemon(pokemon_id, level=LEGENDARY_LEVEL, shiny=random.randint(1, odds(user_id) if user_id else SHINY_ODDS) == 1,
                               wild=True, hidden_odds=hidden_odds or LEGEND_SPAWN_HIDDEN_ODDS)


class LegendaryView(LocalizedView):
    def __init__(self, ctx, window, pokemon_id, lead_name):
        super().__init__(timeout=600)
        self.ctx, self.window, self.pokemon_id, self.lead_name = ctx, window, pokemon_id, lead_name
        self.message = None
        btn = discord.ui.Button(label="Fight!", style=discord.ButtonStyle.danger)
        btn.callback = self.fight
        self.add_item(btn)

    async def fight(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("This legendary belongs to someone else - find yours in Battle.")
            return
        if legend_window() != self.window:
            await interaction.response.edit_message(content="It slipped away before you could challenge it...", embed=None, view=None)
            self.stop()
            return
        if interaction.user.id in ACTIVE_BATTLES:
            await interaction.response.send_message("Finish your current battle first!")
            return
        if not set_legend_status(self.ctx.author.id, self.window, "fought", "assigned"):
            await interaction.response.send_message("You already used this encounter.")
            return
        await interaction.response.edit_message(view=None)
        self.stop()
        started = await start_wild_battle(self.ctx, LEGEND_ROUTE, self.lead_name,
                                          opp_factory=lambda: build_legend(self.pokemon_id, user_id=self.ctx.author.id))
        if not started:                      # nothing happened (bad lead name, API error...): give the chance back
            set_legend_status(self.ctx.author.id, self.window, "assigned", "fought")

    async def on_timeout(self):
        if self.message:
            try:
                await self.message.edit(view=None)
            except discord.HTTPException:
                pass


@bot.hybrid_command(name="legendary", aliases=["legend", "legendaries"])
@commands.guild_only()
@not_busy()
async def legendary(ctx, *, slot: str = None):
    """Your own legendary for now (a new one comes regularly). You can fight it once: `!legendary [party slot]`."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send("You must first choose a starter.")
            return
    window = legend_window()
    end = legend_window_end(window)
    row = assign_legend(ctx.author.id, window)
    if row["status"] != "assigned":
        await ctx.send(f"You already faced your legendary this window. The next one shows up <t:{end}:R> (<t:{end}:t>).")
        return
    base = await get_pokemon_base(row["pokemon_id"])
    if not base:
        await ctx.send("Couldn't look up your legendary right now. Try again in a moment.")
        return
    embed = discord.Embed(title=f"A wild {species_label(base['species'])} appeared!", color=discord.Color.purple(),
                          description=f"This one is **yours alone** - every trainer gets a different one. You only get "
                                      f"**one** fight: fleeing or fainting means it's gone.\nIt leaves <t:{end}:R>.")
    embed.add_field(name="Level", value=str(LEGENDARY_LEVEL), inline=True)
    embed.add_field(name="Type", value=" / ".join(base["types"]), inline=True)
    if base.get("front"):
        embed.set_thumbnail(url=base["front"])
    view = LegendaryView(ctx, window, row["pokemon_id"], slot)
    view.message = await ctx.send(embed=embed, view=view)


@tasks.loop(seconds=30)
async def legend_announcer():
    """Each new legendary window: a DM to every player who switched the legendary alert on (alerts.py)."""
    window = legend_window()
    try:
        from pokebot.alerts import legendary_window_opened
        legendary_window_opened(window, legend_window_end(window))
    except Exception as e:
        LOGGER.error("Legendary alert failed", exc_info=e)


@legend_announcer.before_loop
async def _before_legend_announcer():
    await bot.wait_until_ready()


@legend_announcer.error
async def _legend_announcer_error(error):
    LOGGER.error("Legend announcer crashed", exc_info=error)
