"""!raidfloor: the trainer's battle on their raid group's current floor (raids.py). The Activity's Raid panel runs it;
the groups themselves (create, invite, pick, start, throw, next floor) are Activity actions."""

from __future__ import annotations

from pokebot.bot import bot
from pokebot.checks import not_busy


@bot.command(name="raidfloor", hidden=True)
@not_busy()
async def raidfloor(ctx):
    from pokebot.views.raid_battle import start_floor_battle
    await start_floor_battle(ctx, ctx.author.id)
