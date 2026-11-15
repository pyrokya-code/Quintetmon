"""!evtower - EV training against six level 1 dummies that give 3 EVs each (see pokebot/evtower.py)."""

from __future__ import annotations

import discord

from pokebot.bot import bot
from pokebot.checks import not_busy
from pokebot.evtower import (
    EVS_PER_KO,
    TOWER_SIZE,
    TOWER_SPECIES,
    TowerBattleView,
    build_tower,
    parse_tower_stat,
)
from pokebot.gamedata import STAT_LABELS
from pokebot.views.wild_battle import start_wild_battle


def tower_list_embed():
    embed = discord.Embed(
        title="EV Tower", color=discord.Color.purple(),
        description=(f"Six level 1 dummies per run, each giving **{EVS_PER_KO} EVs** in one stat (**{EVS_PER_KO * TOWER_SIZE} per run**). "
                     "They only know Celebrate and have No Guard, so nothing you throw at them can miss.\n"
                     "`!evtower <stat> [lead pokemon]` - progress is saved after every KO."))
    for stat, species in TOWER_SPECIES.items():
        embed.add_field(name=STAT_LABELS[stat], value=f"`!evtower {stat}` ({species[0].capitalize()})", inline=True)
    return embed


@bot.command(name="evtower", aliases=["tower", "torre", "torreev"])
@not_busy()
async def evtower(ctx, stat: str = None, *, pokemon_name: str = None):
    """EV Tower: faint six level 1 dummies that give 3 EVs each. `!evtower` lists the towers, `!evtower speed [lead pokemon]` starts one.
    Stats: hp, attack, defense, special-attack, special-defense, speed (atk, def, spa, spd, spe also work)."""
    if not stat:
        await ctx.send(embed=tower_list_embed())
        return
    key = parse_tower_stat(stat)
    if not key:
        await ctx.send(f"I don't know a tower called **{stat}**. Use hp, attack, defense, special-attack, special-defense or speed.")
        return
    towers = {}

    async def make_opp():
        towers["mons"] = await build_tower(key)
        return towers["mons"][0] if towers["mons"] else None

    def make_view(owner, party, opp, route_name=None):
        return TowerBattleView(owner, party, opp, route_name=route_name, tower=towers["mons"], stat=key)

    await start_wild_battle(ctx, {"name": f"EV Tower: {STAT_LABELS[key]}"}, pokemon_name, opp_factory=make_opp, view_factory=make_view)
