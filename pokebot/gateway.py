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
    from pokebot.config import DEV_IDS
    if command.hidden and ctx.author.id in DEV_IDS:       # the developer commands (!devhelp) stay in Discord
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


# ---- the "Game invitation" messages ----------------------------------------------------------------------------------
# Every launch (the Activity's Launch command, /play) leaves an invitation from the app in the channel. Only the newest
# one per channel is kept: the older ones are deleted (they're the bot's own messages, no permission needed).
LAUNCH_COMMANDS = {"launch", "play", "jugar"}
LAST_INVITE = {}                       # channel id -> the invitations still up (the newest, and open ones)


def is_invite(message, me_id):
    """An Activity invitation from this app: its own message, from a launch, with no text or embeds of its own."""
    if getattr(message.author, "id", None) != me_id or message.content or message.embeds or message.attachments:
        return False
    meta = getattr(message, "interaction", None)          # (the older field, with the command's name)
    if meta is not None:
        return str(getattr(meta, "name", "")).lower() in LAUNCH_COMMANDS
    return getattr(message, "interaction_metadata", None) is not None and not message.components


def launcher_of(message):
    meta = getattr(message, "interaction_metadata", None) or getattr(message, "interaction", None)
    return getattr(getattr(meta, "user", None), "id", None)


def still_open(message):
    """The invitation of someone whose Activity is open right now: it stays."""
    from pokebot.activity_api import is_open
    who = launcher_of(message)
    return who is not None and is_open(who)


@bot.listen("on_message")
async def keep_one_invite(message):
    me = getattr(bot, "user", None)
    if me is None or not is_invite(message, me.id):
        return
    channel = message.channel
    earlier = LAST_INVITE.get(channel.id)
    if earlier is None:                                         # (after a restart: look back a little)
        earlier = []
        try:
            async for m in channel.history(limit=50, before=message):
                if is_invite(m, me.id):
                    earlier.append(m.id)
        except (discord.HTTPException, AttributeError):
            pass
    kept = [message.id]
    for mid in earlier:                    # the older ones go, unless that player's Activity is still open
        try:
            m = await channel.fetch_message(mid)
        except (discord.HTTPException, AttributeError):
            continue
        if still_open(m):
            kept.append(mid)
            continue
        try:
            await m.delete()
        except discord.HTTPException:
            pass
    LAST_INVITE[channel.id] = kept
