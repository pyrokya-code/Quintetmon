"""Quintetmon is played in the Activity. In Discord only a few commands are left:

- `/play` (`!play`, `/jugar`): opens the Activity.
- `!reload`, for the developers: the way back if the Activity itself ever fails to load.

Every other command typed in Discord answers with where it went (the Activity) and the Play button. The commands
themselves stay: the Activity's buttons run their very functions (activity_actions / activity_play), never through
Discord, so these checks never stop them. Their /slash versions are taken out, so Discord only lists the ones above.
"""

from __future__ import annotations

import discord
from discord.ext import commands

from pokebot.alerts import PlayButton
from pokebot.bot import bot
from pokebot.slash import PLAY_DESCRIPTION

DISCORD_COMMANDS = {"play", "reload"}


class MovedToActivity(commands.CheckFailure):
    """A command that is played in the Activity now (the reply was already sent)."""


async def tell_moved(ctx):
    await ctx.send("Quintetmon is played in the **Activity** now: press Play (or the Activities button, the rocket) "
                   "and everything is there - your party, battles, the shop, gyms, ranked...", view=PlayButton())


async def only_activity(ctx):
    command = (getattr(ctx.command, "root_parent", None) or ctx.command) if ctx.command else None
    if command is None or command.name in DISCORD_COMMANDS:
        return True
    await tell_moved(ctx)
    raise MovedToActivity()


if hasattr(bot, "add_check"):                 # (the test stand-in for discord.py has no global checks)
    bot.add_check(only_activity)


@bot.hybrid_command(name="play", aliases=["activity", "jugar", "actividad"], description=PLAY_DESCRIPTION)
async def play_cmd(ctx):
    """Opens Quintetmon (the Activity)."""
    if ctx.interaction is not None:
        try:
            await ctx.interaction.response.launch_activity()
            return
        except (discord.HTTPException, discord.InteractionResponded, AttributeError) as e:
            from pokebot.config import LOGGER
            LOGGER.warning("/play couldn't open the Activity directly (%s): sending the Play button", e)
    await ctx.send("Press **Play** to open Quintetmon.", view=PlayButton())


def _open_play_everywhere():
    """/play works in servers, the bot's DMs and other DMs / group DMs, installed on a server or by a user."""
    app = getattr(play_cmd, "app_command", None)
    try:
        from discord import app_commands
        if app is not None and hasattr(app_commands, "AppInstallationType"):
            app.allowed_installs = app_commands.AppInstallationType(guild=True, user=True)
            app.allowed_contexts = app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True)
    except (AttributeError, TypeError):
        pass


_open_play_everywhere()


def prune_slash(bot_):
    """Only the commands still used in Discord stay as /slash commands."""
    tree = getattr(bot_, "tree", None)
    if tree is None:
        return
    for command in list(tree.get_commands()):
        if command.name not in DISCORD_COMMANDS:
            tree.remove_command(command.name)
