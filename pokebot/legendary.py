"""Legendary spawns every LEGEND_INTERVAL (!legendary, !legendchannel) and their announcer task."""

from __future__ import annotations

import random
import time

import discord
from discord.ext import commands
from discord.ext import tasks

from pokebot.i18n import LocalizedView, _current, resolve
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
    return int((time.time() if now is None else now) // LEGEND_INTERVAL)


def legend_window_end(window):
    return (window + 1) * LEGEND_INTERVAL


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


async def build_legend(pokemon_id):
    return await build_pokemon(pokemon_id, level=LEGENDARY_LEVEL, shiny=random.randint(1, SHINY_ODDS) == 1)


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
            await interaction.response.send_message("This legendary belongs to someone else - use `!legendary` to find yours.")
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
                                          opp_factory=lambda: build_legend(self.pokemon_id))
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
            await ctx.send("You must first choose a starter using `!starter <name>`.")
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


@bot.hybrid_command(name="legendchannel", aliases=["setlegendchannel"])
@commands.guild_only()
@commands.has_permissions(manage_guild=True)
async def legendchannel(ctx, target: str = None):
    """Admin: announce every new legendary window in a channel. `!legendchannel #channel` (or no argument = here), `!legendchannel off`."""
    if target and target.lower() in ("off", "none", "disable"):
        with db() as conn:
            conn.execute("DELETE FROM legend_channels WHERE guild_id = ?", (ctx.guild.id,))
        await ctx.send("Legendary announcements are off for this server.")
        return
    channel = ctx.channel
    if target:
        try:
            channel = await commands.TextChannelConverter().convert(ctx, target)
        except commands.BadArgument:
            await ctx.send("I couldn't find that channel. Use `!legendchannel #channel`.")
            return
    if not channel.permissions_for(ctx.guild.me).send_messages:
        await ctx.send(f"I can't send messages in {channel.mention}.")
        return
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO legend_channels (guild_id, channel_id, last_window) VALUES (?, ?, ?)",
                     (ctx.guild.id, channel.id, legend_window()))
    end = legend_window_end(legend_window())
    hours = max(1, LEGEND_INTERVAL // 3600)             # follows LEGEND_INTERVAL if it ever changes
    await ctx.send(f"Legendary spawns will be announced in {channel.mention} every {hours} hours. Next one <t:{end}:R>.")


@tasks.loop(seconds=30)
async def legend_announcer():
    window = legend_window()
    try:                                                          # players who asked for a DM (alerts.py)
        from pokebot.alerts import legendary_window_opened
        legendary_window_opened(window, legend_window_end(window))
    except Exception as e:
        LOGGER.error("Legendary alert failed", exc_info=e)
    with db() as conn:
        rows = conn.execute("SELECT guild_id, channel_id FROM legend_channels WHERE COALESCE(last_window, 0) < ?",
                            (window,)).fetchall()
    for row in rows:
        with db() as conn:                                       # mark first: never announce twice
            conn.execute("UPDATE legend_channels SET last_window = ? WHERE guild_id = ?", (window, row["guild_id"]))
        channel = bot.get_channel(row["channel_id"])
        if channel is None:
            continue
        end = legend_window_end(window)
        embed = discord.Embed(title="A legendary presence stirs...", color=discord.Color.purple(),
                              description=f"Every trainer has their **own** legendary, mythical, paradox or Ultra Beast waiting.\n"
                                          f"Meet yours in the Activity (`/play`, Battle > Legendary) - you get one fight. It leaves <t:{end}:R>.")
        try:
            _current.set(resolve(0, getattr(channel, "guild", None)))      # announce in the server's language
            await channel.send(embed=embed)
        except discord.HTTPException:
            LOGGER.warning("Couldn't announce legendary spawn in channel %s", row["channel_id"])


@legend_announcer.before_loop
async def _before_legend_announcer():
    await bot.wait_until_ready()


@legend_announcer.error
async def _legend_announcer_error(error):
    LOGGER.error("Legend announcer crashed", exc_info=error)
