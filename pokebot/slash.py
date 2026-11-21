"""Slash commands: every command also works as `/command` (they are hybrid commands, see app.py), in Spanish for players
whose Discord is in Spanish.

  * Descriptions come from the !help texts (helpcmd.SHORT), shortened to Discord's 100 characters.
  * Spanish players see each command under its Spanish name (`/caja`, `/equipo`...): the same first alias `!ayuda` shows
    (helpcmd.display_name), and Spanish parameter names (`espacio`, `objeto`...).
  * `/help` (`/ayuda`) shows the same help as `!help`.
  * Commands are only re-sent to Discord when something changed (SLASH_SYNC=1 forces it), because Discord rate-limits that.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re

import discord
from discord import app_commands
from discord.ext import commands

from pokebot.config import LOGGER
from pokebot.database import disk_get, disk_set
from pokebot.helpcmd import display_name, short_text
from pokebot.i18n import lang_from_locale, remember_locale, use_user

DESCRIPTION_LIMIT = 100

# Python parameter name -> (Spanish name, English description, Spanish description)
PARAMS = {
    "slot": ("espacio", "Party slot 1-6 (empty = your lead)", "Espacio del equipo 1-6 (vacío = tu líder)"),
    "leader": ("lider", "Gym leader, e.g. brock (empty = the list)", "Líder de gimnasio, p. ej. brock (vacío = la lista)"),
    "level": ("nivel", "Battle level below its real one, or off", "Nivel de combate menor al real, u off"),
    "options": ("opciones", "Stat and/or party slot, e.g. `speed 2`", "Estadística y/o espacio del equipo, p. ej. `speed 2`"),
    "args": ("opciones", "Details", "Detalles"),
    "item": ("objeto", "Item name, e.g. leftovers", "Nombre del objeto, p. ej. leftovers"),
    "stat": ("estadistica", "Stat, e.g. speed", "Estadística, p. ej. speed"),
    "route_name": ("tipo", "A type, e.g. fire", "Un tipo, p. ej. fuego"),
    "category": ("categoria", "ball, held, evolution, training or mega", "ball, held, evolution, training o mega"),
    "order": ("objeto", "Item to buy, e.g. leftovers", "Objeto a comprar, p. ej. leftovers"),
    "pokemon": ("pokemon", "Pokemon name or Pokedex number", "Nombre del Pokémon o número de Pokédex"),
    "starter_name": ("inicial", "Starter Pokemon, e.g. bulbasaur (empty = see the choices)", "Pokémon inicial, p. ej. bulbasaur (vacío = ver opciones)"),
    "mode": ("modo", "on or off", "on u off"),
    "choice": ("idioma", "es, en or auto", "es, en o auto"),
    "partner": ("entrenador", "The trainer to trade with", "El entrenador con quien intercambiar"),
    "opponent": ("rival", "The trainer to challenge", "El entrenador al que desafías"),
    "pokemon_ref": ("pokemon", "Party slot, or `box <box slot>`", "Espacio del equipo, o `box <espacio de caja>`"),
    "new_move_name": ("movimiento", "Move to learn", "Movimiento a aprender"),
    "old_move_name": ("reemplazar", "Move to replace (or a party slot)", "Movimiento a reemplazar (o un espacio del equipo)"),
    "box_slot": ("espacio_caja", "Box slot", "Espacio de la Caja"),
    "party_slot": ("espacio_equipo", "Party slot 1-6", "Espacio del equipo 1-6"),
    "slot_a": ("espacio_a", "Party slot 1-6", "Espacio del equipo 1-6"),
    "slot_b": ("espacio_b", "Party slot 1-6", "Espacio del equipo 1-6"),
    "move_a": ("movimiento_a", "Move number 1-4", "Número de movimiento 1-4"),
    "move_b": ("movimiento_b", "Move number 1-4", "Número de movimiento 1-4"),
    "where": ("donde", "party or box", "party o box"),
    "slots": ("espacios", "Slot numbers, e.g. `5 8 12`", "Números de espacio, p. ej. `5 8 12`"),
    "target": ("canal", "#channel or off", "#canal u off"),
    "command": ("comando", "A command, e.g. box", "Un comando, p. ej. caja"),
    "ability_name": ("habilidad", "Ability name, e.g. static", "Nombre de la habilidad, p. ej. static"),
    "action": ("accion", "Empty to join the queue, `leave` to leave it", "Vacío para entrar en la cola, `leave` para salir"),
    "member": ("entrenador", "Another trainer (empty = you)", "Otro entrenador (vacío = tú)"),
}
# commands whose free-text `args` means something specific: (English, Spanish)
ARGS_HELP = {
    "box": ("Page, filters and order, e.g. `2 shiny` or `sort:level`", "Página, filtros y orden, p. ej. `2 shiny` u `orden:nivel`"),
    "nickname": ("Party slot and nickname, e.g. `3 Sparky` (or `box 5 Sparky`)", "Espacio y apodo, p. ej. `3 Sparky` (o `box 5 Sparky`)"),
    "moves": ("Party slot and/or physical, special or status", "Espacio del equipo y/o physical, special o status"),
    "loweriv": ("Stat, new value and party slot, e.g. `speed 0 2`", "Estadística, nuevo valor y espacio, p. ej. `speed 0 2`"),
    "lowerevs": ("Stat (or all), amount and party slot, e.g. `speed 20 3`", "Estadística (o all), cantidad y espacio, p. ej. `speed 20 3`"),
    "form": ("Form and party slot, e.g. `heat 2` or `normal`", "Forma y espacio del equipo, p. ej. `heat 2` o `normal`"),
}
# descriptions that read better written out than cut from the !help text: (English, Spanish)
DESCRIPTIONS = {
    "swapmoves": ("Change the order of a Pokemon's moves (their buttons in battle)", "Cambia el orden de los movimientos de un Pokémon (sus botones en combate)"),
    "expshare": ("Exp. Share on or off: the rest of your party gets the same EXP", "Repartir Experiencia on u off: el resto del equipo recibe la misma EXP"),
    "help": ("Every command, or the details of one", "Todos los comandos, o los detalles de uno"),
    "play": ("Open Quintetmon: the whole game is in the Activity", "Abre Quintetmon: todo el juego está en la Actividad"),
    "boss": ("The world boss: a level 100 trainer that shows up every so often, one try each",
             "El jefe mundial: un entrenador de nivel 100 que aparece cada cierto tiempo, un intento cada uno"),
    "ranked": ("Join the global ranked queue: any server, matched by rating", "Entra en la cola ranked global: cualquier servidor, emparejado por puntuación"),
}
SPANISH_PARAM_NAMES = {english: spanish for english, (spanish, _, _) in PARAMS.items()}
SPANISH_TEXTS = {en: es for _, en, es in PARAMS.values()} | {en: es for en, es in ARGS_HELP.values()} \
    | {en: es for en, es in DESCRIPTIONS.values()}


def shorten(text, limit=DESCRIPTION_LIMIT):
    """First sentence of a help text without its examples, cut to Discord's limit."""
    text = re.split(r":\s*`|,\s*(?:e\.g\.|p\.\s*ej\.)|\s+`|\.\s", text.strip(), maxsplit=1)[0].strip().rstrip(".:")
    text = text.replace("`", "")
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


_BOT = None                    # set by setup_slash


def slash_description(command, lang="en"):
    if command.name in DESCRIPTIONS:
        return DESCRIPTIONS[command.name][lang == "es"]
    return shorten(short_text(command, _BOT, "!", lang)) or "…"


class PokeTranslator(app_commands.Translator):
    """Spanish command names, descriptions and parameter names for Spanish Discord clients (es-ES and es-419)."""

    async def translate(self, string, locale, context):
        if lang_from_locale(locale) != "es" or _BOT is None:
            return None
        where = context.location
        L = app_commands.TranslationContextLocation
        data = getattr(context, "data", None)
        if where in (L.command_name, L.command_description):
            command = _BOT.get_command(getattr(data, "name", ""))
            if command is None:
                return None
            if where == L.command_name:
                name = display_name(command, "es")
                return name if name != command.name else None
            return slash_description(command, "es")
        if where == L.parameter_name:
            return SPANISH_PARAM_NAMES.get(string.message)
        if where == L.parameter_description:
            return SPANISH_TEXTS.get(string.message)
        return None


def setup_slash(bot):
    """Gives every hybrid command its short description and parameter help, and adds /help. Call after the aliases."""
    global _BOT
    _BOT = bot
    for command in bot.commands:
        app = getattr(command, "app_command", None)
        if app is None:                                  # prefix-only command (e.g. !give)
            continue
        app.description = slash_description(command, "en")
        for name, param in (getattr(app, "_params", None) or {}).items():
            text = ARGS_HELP[command.name][0] if name == "args" and command.name in ARGS_HELP else \
                (PARAMS[name][1] if name in PARAMS else None)
            if text:
                param.description = app_commands.locale_str(text)     # locale_str: so the translator is asked for it
    tree = getattr(bot, "tree", None)
    if tree is None or tree.get_command("help") is not None:
        return

    @tree.command(name="help", description=DESCRIPTIONS["help"][0])
    @app_commands.describe(command=PARAMS["command"][1])
    async def slash_help(interaction: discord.Interaction, command: str = None):
        remember_locale(interaction.user.id, interaction.locale)
        use_user(interaction.user.id, interaction.guild)
        await interaction.response.defer()
        ctx = await commands.Context.from_interaction(interaction)
        if command:
            await ctx.send_help(command)
        else:
            await ctx.send_help()


def _signature(bot):
    """Changes whenever the slash commands Discord should show change (names, options, texts, translations)."""
    payload = [c.to_dict(bot.tree) for c in bot.tree.get_commands()]
    here = pathlib.Path(__file__).parent
    extra = "".join((here / f).read_text(encoding="utf-8") for f in ("locales/aliases_es.py", "locales/es_data.py", "helpcmd.py"))
    extra += f"entry-point:{INTEGRATION_TYPES}:{CONTEXTS}"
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
