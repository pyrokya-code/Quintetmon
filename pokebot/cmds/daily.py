"""!daily: once every 24 hours, DAILY_COINS coins and a legendary encounter of your own.

The daily legendary is separate from the 3-hour window one (!legendary): it waits for the trainer until they fight it or
claim their next daily (which replaces it). One fight only, like every legendary: fleeing or fainting means it's gone.
`!daily` while the 24 hours are not over shows the legendary again if it is still waiting.
"""

from __future__ import annotations

import random
import time

import discord

from pokebot.api import get_pokemon_base, species_label
from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, LEGENDARY_LEVEL
from pokebot.database import db
from pokebot.i18n import LocalizedView
from pokebot.items import BASIC_BALL, add_item
from pokebot.legendary import LEGEND_ROUTE, build_legend
from pokebot.views.wild_battle import start_wild_battle

DAILY_COINS = 10_000
DAILY_BALLS = (5, 10)          # a pack of Poke Balls with every daily reward
DAILY_COOLDOWN = 24 * 3600


def daily_row(user_id):
    with db() as conn:
        return conn.execute("SELECT * FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()


def claim_daily(user_id, now=None):
    """Pays the coins and the Poke Balls and rolls the legendary. Returns its Pokedex id, or None when the 24 hours are
    not over yet. How many balls it gave: last_daily_balls(user_id)."""
    now = int(now if now is not None else time.time())
    legend = random.choice(sorted(ALL_LEGENDARY_MYTHICAL_SET))
    with db() as conn:
        row = conn.execute("SELECT last_claim FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()
        if row and now - row["last_claim"] < DAILY_COOLDOWN:
            return None
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (DAILY_COINS, user_id))
        balls = random.randint(*DAILY_BALLS)
        add_item(conn, user_id, BASIC_BALL, balls)
        LAST_BALLS[user_id] = balls
        conn.execute("INSERT INTO daily_claims (user_id, last_claim, legend_id, legend_status, total) VALUES (?, ?, ?, 'waiting', 1) "
                     "ON CONFLICT(user_id) DO UPDATE SET last_claim = excluded.last_claim, legend_id = excluded.legend_id, "
                     "legend_status = 'waiting', total = total + 1", (user_id, now, legend))
    return legend


LAST_BALLS = {}


def last_daily_balls(user_id):
    return LAST_BALLS.get(user_id, DAILY_BALLS[0])


def set_daily_legend(user_id, new, expected):
    """Atomic status change of the daily legendary ('waiting' -> 'fought' and back). True when it happened."""
    with db() as conn:
        return conn.execute("UPDATE daily_claims SET legend_status = ? WHERE user_id = ? AND legend_status = ?",
                            (new, user_id, expected)).rowcount == 1


class ChannelCtx:
    """What start_wild_battle needs, built from a button press: answers go to the channel, so the button keeps working
    long after the command (a slash command's own reply token expires after 15 minutes)."""

    def __init__(self, interaction):
        self.author, self.channel, self.guild = interaction.user, interaction.channel, interaction.guild
        self.interaction = None

    async def send(self, *args, **kwargs):
        return await self.channel.send(*args, **kwargs)

    def typing(self):
        return self.channel.typing()


class DailyLegendView(LocalizedView):
    def __init__(self, user_id, pokemon_id, slot=None):
        super().__init__(timeout=1800)
        self.user_id, self.pokemon_id, self.slot = user_id, pokemon_id, slot
        btn = discord.ui.Button(label="Fight!", style=discord.ButtonStyle.danger)
        btn.callback = self.fight
        self.add_item(btn)
        self.message = None

    async def fight(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This legendary belongs to someone else - use `!daily` to find yours.")
            return
        if interaction.user.id in ACTIVE_BATTLES or interaction.user.id in TRADES:
            await interaction.response.send_message("Finish your current battle or trade first!")
            return
        row = daily_row(self.user_id)
        if not row or row["legend_id"] != self.pokemon_id or not set_daily_legend(self.user_id, "fought", "waiting"):
            await interaction.response.edit_message(content="This legendary is no longer waiting for you.", view=None)
            self.stop()
            return
        await interaction.response.edit_message(view=None)
        self.stop()
        started = await start_wild_battle(ChannelCtx(interaction), LEGEND_ROUTE, self.slot,
                                          opp_factory=lambda: build_legend(self.pokemon_id))
        if not started:                                   # bad slot, busy, API error...: the encounter waits again
            set_daily_legend(self.user_id, "waiting", "fought")

    async def on_timeout(self):
        if self.message is not None:
            try:
                await self.message.edit(view=None)
            except discord.HTTPException:
                pass


async def legend_embed(pokemon_id, header):
    base = await get_pokemon_base(pokemon_id)
    if not base:
        return None
    embed = discord.Embed(title=f"A wild {species_label(base['species'])} appeared!", color=discord.Color.purple(),
                          description=f"{header}\nIt waits for you until your next `!daily`. You only get **one** fight: "
                                      "fleeing or fainting means it's gone.")
    embed.add_field(name="Level", value=str(LEGENDARY_LEVEL), inline=True)
    embed.add_field(name="Type", value=" / ".join(base["types"]), inline=True)
    if base.get("front"):
        embed.set_thumbnail(url=base["front"])
    return embed


@bot.hybrid_command(name="daily")
async def daily_cmd(ctx, *, slot: str = None):
    """Every 24 hours: 10,000 coins and a legendary of your own to fight (`!daily [party slot]` picks your lead)."""
    uid = ctx.author.id
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (uid,)).fetchone():
            await ctx.send("You are not registered yet. Use `!register` first.")
            return
    legend = claim_daily(uid)
    row = daily_row(uid)
    if legend is None:                                     # already claimed today
        again = int(row["last_claim"] + DAILY_COOLDOWN)
        if row["legend_status"] != "waiting":
            await ctx.send(f"You already claimed your daily reward. Come back <t:{again}:R>.")
            return
        header = f"Your daily legendary is still waiting for you. Next daily <t:{again}:R>."
    else:
        header = (f"Daily reward: **{DAILY_COINS:,} coins** and **{last_daily_balls(uid)} Poke Balls**! "
                  "And a legendary appeared just for you.")
    async with ctx.typing():
        embed = await legend_embed(row["legend_id"], header)
    if embed is None:
        await ctx.send(header + "\nCouldn't look up your legendary right now: use `!daily` again in a moment to see it.")
        return
    view = DailyLegendView(uid, row["legend_id"], slot)
    view.message = await ctx.send(embed=embed, view=view)
