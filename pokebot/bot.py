"""The Bot instance, global events and the error handler."""

from __future__ import annotations

import discord
from discord.ext import commands

from pokebot.i18n import install_hooks, use_ctx
from pokebot.api import close_session, get_session
from pokebot.checks import BusyError
from pokebot.config import LOGGER
from pokebot.helpcmd import PokeHelp, display_name


class PokeBot(commands.Bot):
    async def setup_hook(self):
        from pokebot.legendary import legend_announcer       # imported lazily: legendary.py itself needs `bot`
        await get_session()
        legend_announcer.start()

    async def close(self):
        from pokebot.legendary import legend_announcer
        legend_announcer.cancel()
        await close_session()
        await super().close()


intents = discord.Intents.default()
intents.message_content = True

bot = PokeBot(command_prefix="!", intents=intents, help_command=PokeHelp())

install_hooks()                 # Spanish support: translate outgoing messages (see pokebot/i18n.py)


@bot.before_invoke
async def pick_language(ctx):
    use_ctx(ctx)


@bot.event
async def on_ready():
    LOGGER.info("Pokemon Bot online as %s", bot.user)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    use_ctx(ctx)                # error handlers run in their own task, so pick the language again
    if isinstance(error, BusyError):
        await ctx.send(str(error))
        return
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("You need the **Manage Server** permission to use that command.")
        return
    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send("That command only works inside a server.")
        return
    if isinstance(error, commands.CheckFailure):
        await ctx.send("You can't use that command.")
        return
    help_name = display_name(ctx.command) if ctx.command else "help"
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Missing argument `{error.param.name}`. Try `!help {help_name}`.")
    elif isinstance(error, commands.UserInputError):
        await ctx.send(f"Invalid input. Try `!help {help_name}`.")
    else:
        LOGGER.error("Command %s failed", ctx.command, exc_info=getattr(error, "original", error))
        await ctx.send("Something went wrong. Please try again.")
