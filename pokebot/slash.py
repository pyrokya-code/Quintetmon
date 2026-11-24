"""The bot's /slash commands with Discord: only `/play` is left (gateway.py), shown as `/jugar` to Spanish Discord
clients. They are only re-sent to Discord when something changed (SLASH_SYNC=1 forces it), because Discord
rate-limits that, and always together with the Activity's Entry Point command, allowed in servers and DMs.
"""

from __future__ import annotations

import hashlib
import json

import discord
from discord import app_commands

from pokebot.config import LOGGER
from pokebot.database import disk_get, disk_set
from pokebot.i18n import lang_from_locale

# Spanish name and description of each slash command left: English name -> (Spanish name, Spanish description)
SPANISH = {"play": ("jugar", "Abre Quintetmon: todo el juego está en la Actividad")}
PLAY_DESCRIPTION = "Open Quintetmon: the whole game is in the Activity"


class PokeTranslator(app_commands.Translator):
    """Spanish command names and descriptions for Spanish Discord clients (es-ES and es-419)."""

    async def translate(self, string, locale, context):
        if lang_from_locale(locale) != "es":
            return None
        L = app_commands.TranslationContextLocation
        name = getattr(getattr(context, "data", None), "name", "")
        if name not in SPANISH:
            return None
        if context.location == L.command_name:
            return SPANISH[name][0]
        if context.location == L.command_description:
            return SPANISH[name][1]
        return None


def _signature(bot):
    """Changes whenever the slash commands Discord should show change (names, options, texts, translations)."""
    payload = [c.to_dict(bot.tree) for c in bot.tree.get_commands()]
    extra = json.dumps(SPANISH) + f"entry-point:{INTEGRATION_TYPES}:{CONTEXTS}"
    return hashlib.sha256((json.dumps(payload, sort_keys=True, default=str) + extra).encode()).hexdigest()


async def sync_slash(bot, force=False):
    """Sends the slash commands to Discord when they changed since the last sync. Never stops the bot from starting."""
    try:
        await bot.tree.set_translator(PokeTranslator())
        signature = _signature(bot)
        _, last = disk_get("slash_sync_signature")
        if not force and last == signature:
            LOGGER.info("Slash commands unchanged, no sync needed")
            return
        try:
            synced = await bot.tree.sync()
        except discord.HTTPException as e:
            if getattr(e, "code", None) != ENTRY_POINT_ERROR:
                raise
            synced = await sync_keeping_entry_point(bot)
        disk_set("slash_sync_signature", signature)
        LOGGER.info("Synced %d slash commands with Discord", len(synced))
    except Exception as e:
        LOGGER.warning("Could not sync the slash commands: %s", e)


ENTRY_POINT_ERROR = 50240        # "You cannot remove this app's Entry Point command in a bulk update operation"
ENTRY_POINT_TYPE = 4             # the command Discord adds for the Activity (it launches it)


async def sync_keeping_entry_point(bot):
    """Like tree.sync(), but sends the Activity's Entry Point command along: Discord refuses a bulk update that leaves
    it out, and discord.py doesn't know that command."""
    tree, app_id = bot.tree, bot.application_id
    commands = tree._get_all_commands(guild=None)
    translator = tree.translator
    payload = ([await c.get_translated_payload(tree, translator) for c in commands] if translator
               else [c.to_dict(tree) for c in commands])
    existing = await bot.http.get_global_commands(app_id)
    payload += [open_everywhere(c) for c in existing if c.get("type") == ENTRY_POINT_TYPE]
    return await bot.http.bulk_upsert_global_commands(app_id, payload=payload)


# Where the Activity (and /play) can be opened: servers, the bot's DMs and other DMs / group DMs; installed on a
# server or by a user ("User Install" in the Developer Portal). Discord created the Entry Point command when the app
# was server-only and keeps it that way unless it is told otherwise - then a DM shows "This server does not have
# access to the requested activity".
INTEGRATION_TYPES = [0, 1]          # guild install, user install
CONTEXTS = [0, 1, 2]                # guild, bot DM, private channel (DMs and group DMs)


def open_everywhere(command):
    """The Entry Point command, allowed in servers and DMs, for server and user installs."""
    command = {k: v for k, v in command.items() if k != "dm_permission"}     # (the old switch; contexts replaces it)
    command["integration_types"], command["contexts"] = list(INTEGRATION_TYPES), list(CONTEXTS)
    return command
