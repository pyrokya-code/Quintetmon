"""Loads every feature module (importing a module registers its commands / events on `bot`) and starts the bot."""
from __future__ import annotations

import importlib

from pokebot.bot import bot
from pokebot.config import LOGGER, TOKEN
from pokebot.database import init_db
from pokebot.items import refund_removed_items
from pokebot.ownership import relabel_species_names

FEATURE_MODULES = (
    "pokebot.cmds.trainer",
    "pokebot.cmds.collection",
    "pokebot.cmds.moves",
    "pokebot.cmds.shop",
    "pokebot.cmds.forms",
    "pokebot.cmds.pokedex",
    "pokebot.cmds.evolution",
    "pokebot.cmds.wild",
    "pokebot.cmds.evtower",
    "pokebot.cmds.admin",              # also loads custom/content.py (your moves, abilities, Pokemon, Megas)
    "pokebot.cmds.dev",                # developer test / monitoring commands (!devhelp)
    "pokebot.trading",
    "pokebot.pvp",
    "pokebot.cmds.ranked",
    "pokebot.cmds.daily",
    "pokebot.cmds.vote",
    "pokebot.cmds.boss",
    "pokebot.cmds.gyms",
    "pokebot.legendary",
)


def load_features():
    for name in FEATURE_MODULES:
        importlib.import_module(name)
    from pokebot.backup import setup_backups
    from pokebot.locales.aliases_es import apply_command_aliases
    from pokebot.slash import setup_slash
    setup_backups(bot)                    # daily database backup by DM + !backup
    apply_command_aliases(bot)            # Spanish command names (!caja, !equipo, !tienda ...)
    setup_slash(bot)                      # the same commands as /slash commands, also in Spanish


def main():
    if not TOKEN:
        raise SystemExit("Set the DISCORD_TOKEN environment variable before starting the bot.")
    from pokebot.updater import update_at_startup
    update_at_startup()                   # the latest code from GitHub first: restarting the bot is enough to update it
    from pokebot.backup import restore_pending
    restore_pending()                     # restore.db.gz uploaded next to the database? it becomes the database now
    load_features()
    init_db()
    renamed = relabel_species_names()         # "Zuper-ampharos" -> "Zuper Ampharos" for Pokemon caught before the fix
    if renamed:
        LOGGER.info("Updated the species name of %d stored Pokemon", renamed)
    refunds = refund_removed_items()          # medicine / X items / EV berries no longer exist: pay owners back
    if refunds:
        LOGGER.info("Refunded removed items to %d trainer(s): %d coins in total", len(refunds), sum(refunds.values()))
    bot.run(TOKEN)
