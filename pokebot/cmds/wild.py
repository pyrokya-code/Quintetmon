"""Wild battles: !battle, !explore, !routes."""

from __future__ import annotations

import discord

from pokebot.bot import bot
from pokebot.checks import not_busy
from pokebot.config import DEFAULT_ROUTE, ROUTES
from pokebot.views.wild_battle import start_wild_battle
from pokebot.wild import find_route


@bot.command(name="battle")
@not_busy()
async def battle(ctx, *, pokemon_name: str = None):
    """Wild battle anywhere in the Wild Area. Use `!routes` / `!explore` to hunt specific types."""
    await start_wild_battle(ctx, find_route(DEFAULT_ROUTE), pokemon_name)


@bot.command(name="explore", aliases=["route"])
@not_busy()
async def explore(ctx, route_name: str = None, *, pokemon_name: str = None):
    """Wild battle on a route that only holds certain types, e.g. `!explore lake` or `!explore fire Charizard`."""
    if not route_name:
        await ctx.send("Pick a route: `!explore <route> [lead pokemon]`. See `!routes` for the list.")
        return
    route = find_route(route_name)
    if not route:
        await ctx.send(f"I don't know a route called **{route_name}**. See `!routes` for the list.")
        return
    await start_wild_battle(ctx, route, pokemon_name)


@bot.command(name="routes")
async def routes_cmd(ctx):
    """Lists the routes you can explore."""
    embed = discord.Embed(title="Routes", color=discord.Color.green(),
                          description="`!explore <route> [lead pokemon]` - a plain type name works too (`!explore ghost`).")
    for key, r in ROUTES.items():
        embed.add_field(name=f"{r['name']} (`{key}`)", value=r["desc"], inline=True)
    await ctx.send(embed=embed)
