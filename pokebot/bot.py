"""The Bot instance, global events and the error handler."""

from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from pokebot.i18n import install_hooks, remember_locale, use_ctx
from pokebot.api import close_session, get_session
from pokebot.checks import BusyError
from pokebot.config import LOGGER, MESSAGE_CONTENT_INTENT, SLASH_SYNC


class PokeBot(commands.AutoShardedBot):
    """AutoShardedBot: Discord requires shards past 2,500 servers; below that it simply runs one shard."""

    async def setup_hook(self):
        from pokebot.legendary import legend_announcer       # imported lazily: legendary.py itself needs `bot`
        from pokebot.slash import sync_slash
        await get_session()
        await sync_slash(self, force=SLASH_SYNC)
        legend_announcer.start()
        from pokebot.announce import raid_announcer          # new raids in the official Discord's channel
        if not raid_announcer.is_running():
            raid_announcer.start()
        from pokebot.boards import board_loop                # the live boards (leaderboards every ~15 s)
        if not board_loop.is_running():
            board_loop.start()
        if getattr(self, "daily_backup", None) is not None:
            self.daily_backup.start()
        if getattr(self, "boss_spawner", None) is not None:
            self.boss_spawner.start()
        if getattr(self, "daily_checker", None) is not None:
            self.daily_checker.start()
        try:
            from pokebot.raids import restore_groups
            n = restore_groups()                            # raids in progress before the restart
            if n:
                LOGGER.info("%d raid group(s) restored", n)
        except Exception as e:
            LOGGER.warning("Raid groups not restored: %s", e)
        from pokebot.web import WebServer
        self.web = WebServer()                              # the Activity's web server
        await self.web.start()
        from pokebot.repairs import run_repairs
        self.loop.create_task(run_repairs())               # one-time data fixes, in the background
        from pokebot.point_zero import watch
        self.loop.create_task(watch())                     # point zero (2026-12-07): wipe everything on time, then restart

    async def close(self):
        from pokebot.legendary import legend_announcer
        legend_announcer.cancel()
        from pokebot.announce import raid_announcer
        raid_announcer.cancel()
        from pokebot.boards import board_loop
        board_loop.cancel()
        if getattr(self, "daily_backup", None) is not None:
            self.daily_backup.cancel()
        if getattr(self, "boss_spawner", None) is not None:
            self.boss_spawner.cancel()
        if getattr(self, "daily_checker", None) is not None:
            self.daily_checker.cancel()
        if getattr(self, "web", None) is not None:
            await self.web.stop()
        await close_session()
        await super().close()


intents = discord.Intents.default()
intents.message_content = MESSAGE_CONTENT_INTENT

# "!" and "@Bot " both work as prefixes; the mention keeps text commands usable without the Message Content intent
bot = PokeBot(command_prefix=commands.when_mentioned_or("!"), intents=intents, help_command=None)

install_hooks()                 # Spanish support: translate outgoing messages (see pokebot/i18n.py)


@bot.before_invoke
async def pick_language(ctx):
    if ctx.interaction is not None:                  # slash command: Discord tells us the player's language...
        remember_locale(ctx.author.id, ctx.interaction.locale)
    use_ctx(ctx)
    if ctx.interaction is not None and not ctx.interaction.response.is_done() and not no_defer(ctx):
        await ctx.defer()                            # ...and wants an answer within 3 seconds: "Bot is thinking..."


NO_DEFER = {"play"}         # /play opens the Activity, which must be the interaction's FIRST answer (no "thinking...")


def no_defer(ctx):
    command = (getattr(ctx.command, "root_parent", None) or ctx.command) if ctx.command else None
    return command is not None and command.name in NO_DEFER


_battles_resumed = False


@bot.event
async def on_ready():
    global _battles_resumed
    if not _battles_resumed:                 # on_ready also fires after reconnects: resume only once per start
        _battles_resumed = True
        from pokebot.battle_store import resume_battles
        await resume_battles(bot)
        try:
            from pokebot.cmds.dev import announce_back
            await announce_back(bot)                 # "ready again" where !reload was asked
        except Exception as e:
            LOGGER.warning("Reload notice failed: %s", e)
    LOGGER.info("Pokemon Bot online as %s (%d servers, %d shard(s))", bot.user, len(bot.guilds), bot.shard_count or 1)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.HybridCommandError):            # a slash command: unwrap the real error
        error = error.original
        if isinstance(error, app_commands.TransformerError):
            error = commands.BadArgument(str(error))
        elif isinstance(error, app_commands.CheckFailure):
            error = commands.CheckFailure(str(error))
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
    from pokebot.gateway import MovedToActivity
    if isinstance(error, MovedToActivity):                  # already answered: it's in the Activity now
        return
    if isinstance(error, commands.CheckFailure):
        await ctx.send("You can't use that command.")
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Missing argument `{error.param.name}`.")
    elif isinstance(error, commands.UserInputError):
        await ctx.send("Invalid input.")
    else:
        LOGGER.error("Command %s failed", ctx.command, exc_info=getattr(error, "original", error))
        await ctx.send("Something went wrong. Please try again.")
