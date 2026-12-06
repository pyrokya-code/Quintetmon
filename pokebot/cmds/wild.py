"""Wild battles: !battle (anything) and !explore <type> (one type only)."""

from __future__ import annotations

from pokebot.bot import bot
from pokebot.checks import not_busy
from pokebot.config import DEFAULT_ROUTE
from pokebot.gamedata import ALL_TYPE_NAMES
from pokebot.i18n import current_lang
from pokebot.locales.aliases_es import type_name
from pokebot.views.wild_battle import start_wild_battle
from pokebot.wild import find_route



@bot.hybrid_command(name="battle")
@not_busy()
async def battle(ctx, *, slot: str = None):
    """Wild battle anywhere in the Wild Area. Use `!explore <type>` to hunt one type."""
    await start_wild_battle(ctx, find_route(DEFAULT_ROUTE), slot)


@bot.hybrid_command(name="explore", aliases=["route"])
@not_busy()
async def explore(ctx, route_name: str = None, *, slot: str = None):
    """Wild battle with only Pokemon of one type, e.g. `!explore fire` or `!explore water 2`."""
    if not route_name or not find_route(route_name):                # (the Wild Area by name: "wild-area", "all", "todos")
        lang = current_lang()
        types = ", ".join(f"`{type_name(t, lang).lower()}`" for t in ALL_TYPE_NAMES)       # in the reader's language
        await ctx.send(f"Pick a type: `!explore <type> [party slot]`. Types: {types}.")
        return
    await start_wild_battle(ctx, find_route(route_name), slot)
