"""Who is busy (battle / trade) and the `not_busy` command check."""

from __future__ import annotations

from discord.ext import commands

from pokebot.config import DEV_IDS


ACTIVE_BATTLES = set()


TRADES = {}          # user id -> TradeSession (both traders are registered here while a trade is open)


class BusyError(commands.CheckFailure):
    pass


def not_busy():
    """Blocks commands that change a trainer's party / items while they are in a battle or a trade."""
    async def predicate(ctx):
        if ctx.author.id in ACTIVE_BATTLES:
            raise BusyError("You're in the middle of a battle! Finish it (or wait for it to time out) first.")
        if ctx.author.id in TRADES:
            raise BusyError("You're in the middle of a trade! Finish it or use `!canceltrade` first.")
        return True
    return commands.check(predicate)


def is_dev():
    """Command check: only the bot's developers (config.DEV_IDS)."""
    return commands.check(lambda ctx: ctx.author.id in DEV_IDS)
