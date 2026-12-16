"""Loads every feature module (importing a module registers its commands / events on `bot`) and starts the bot."""
from __future__ import annotations

import importlib
import os
import sys
import time

import discord

from pokebot.bot import bot
from pokebot.config import LOGGER, TOKEN
from pokebot.database import init_db
from pokebot.items import grant_starter_balls_once, refund_removed_items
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
    "pokebot.welcome",                 # the first message in a new server
    "pokebot.alerts",                  # opt-in DM alerts (legendaries, world bosses, the daily reward)
    "pokebot.gateway",                 # in Discord: /play opens the Activity; other commands point to it
)


def load_features():
    for name in FEATURE_MODULES:
        importlib.import_module(name)
    from pokebot.backup import setup_backups
    setup_backups(bot)                    # daily database backup by DM + !backup
    from pokebot.gateway import prune_slash
    prune_slash(bot)                      # only /play is left as a /slash command: the game is the Activity
    from pokebot.verify import setup_listener
    setup_listener()                      # codes typed in the official Discord's verification channel (verify.py)
    from pokebot import chat_bridge
    chat_bridge.setup_listener()          # the global chat <-> the official Discord's chat channels (chat_bridge.py)


def no_quick_edit():
    """Windows: turns the console's QuickEdit mode off. With it on, a click in the bot's window starts selecting text
    and PAUSES the bot (no Discord, no Activity) until a key is pressed. Does nothing elsewhere or without a console."""
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)                  # the console's input
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            ENABLE_QUICK_EDIT_MODE, ENABLE_EXTENDED_FLAGS = 0x0040, 0x0080
            kernel32.SetConsoleMode(handle, (mode.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS)
    except Exception:
        pass


def main():
    if not TOKEN:
        raise SystemExit("Set the DISCORD_TOKEN environment variable before starting the bot.")
    no_quick_edit()                       # Windows: a click in the console window must never pause the bot
    from pokebot.updater import update_at_startup
    update_at_startup()                   # the latest code from GitHub first: restarting the bot is enough to update it
    from pokebot.backup import restore_pending
    restore_pending()                     # restore.db.gz uploaded next to the database? it becomes the database now
    load_features()
    init_db()
    renamed = relabel_species_names()         # "Zuper-ampharos" -> "Zuper Ampharos" for Pokemon caught before the fix
    if renamed:
        LOGGER.info("Updated the species name of %d stored Pokemon", renamed)
    granted = grant_starter_balls_once()      # the infinite Poke Ball is gone: everyone already playing gets a stack once
    if granted:
        LOGGER.info("Gave the starter Poke Balls to %d existing trainer(s)", granted)
    from pokebot.economy_reset import reset_economy_once
    reset_economy_once()
    from pokebot.quintetos import convert_retired_once
    convert_retired_once()                    # Mints / Bottle Caps / Capsules / Patches in bags -> Quintetos, once
    from pokebot.quintetos import convert_tera_shards_once
    convert_tera_shards_once()                # the Tera Shards in bags / on the market -> Quintetos, once
    from pokebot.type_items import convert_plates_once
    convert_plates_once()                     # plates are Arceus' built-in type now: loose ones -> boosting items, once
    from pokebot.ownership import strip_boxed_items_once
    stripped = strip_boxed_items_once()       # boxed Pokemon hold nothing: their items -> the bag, once
    if stripped:
        LOGGER.info("Boxed Pokemon: %d held items went back to the bags", stripped)
    from pokebot.battlepass import fix_pass_pokemon_once
    fix_pass_pokemon_once()                   # the pass Pokemon already given: 6x31, favorite, unbreedable, once
    from pokebot.battlepass import fix_pass_abilities_once
    fix_pass_abilities_once()                 # skinned pass Pokemon already given: their set ability (Gaucho: Pressure)
    from pokebot.battlepass import fix_boss_gifts_once
    fix_boss_gifts_once()                     # Ash's Greninjas already given: 6x31, bound, once
    from pokebot.battlepass import unfavorite_rewards_once
    unfavorite_rewards_once()                 # rewards carry the 🎁 tag instead of the ♥, once
    from pokebot.ai_brain import merge_bots_once
    merge_bots_once()                         # the old ranked bots' memory -> the AI brain, their tables dropped, once
    from pokebot.raids import reset_runs_once
    reset_runs_once()                         # this window's raid open again for everyone (the Fly / Dig boss), once
    from pokebot.point_zero import run_if_due
    from pokebot.titles import grant_beta
    grant_beta()                              # before point zero: every trainer gets the Beta Tester title
    run_if_due()                              # the bot was off at point zero (2026-12-07): wipe now (backup first)                      # once: coins and items to zero to try the market (backup saved first)
    refunds = refund_removed_items()          # medicine / X items / EV berries no longer exist: pay owners back
    if refunds:
        LOGGER.info("Refunded removed items to %d trainer(s): %d coins in total", len(refunds), sum(refunds.values()))
    run_bot()


LOGIN_WAIT = "QUINTETMON_LOGIN_WAIT"
FIRST_WAIT, LONGEST_WAIT = 10 * 60, 60 * 60


def run_bot():
    """Starts the bot. When Discord turns the login away for too many requests (HTTP 429: Cloudflare blocks the host's
    IP for a while, often because of other bots sharing it), crashing would make the host restart the bot right away
    and every attempt can lengthen the block. So it waits (10 min, then 20, 40, then every 60) and tries again by
    itself. Discord's own Retry-After can say a whole day: the bot still tries every hour, so it is back as soon as the
    block is lifted."""
    try:
        bot.run(TOKEN)
    except discord.HTTPException as e:
        if getattr(e, "status", None) != 429:
            raise
        wait = int(os.environ.get(LOGIN_WAIT) or FIRST_WAIT)
        retry_after = getattr(getattr(e, "response", None), "headers", {}).get("Retry-After")
        if str(retry_after or "").isdigit():
            LOGGER.warning("Discord asks to wait %d minutes; trying again sooner (at most every %d minutes) in case the "
                           "block is lifted earlier", round(int(retry_after) / 60), LONGEST_WAIT // 60)
        wait = min(wait, LONGEST_WAIT)        # one attempt an hour at most can't make the block worse
        LOGGER.error("Discord is rate limiting this server's connection (HTTP 429 at login, usually a temporary Cloudflare "
                     "block of the host's IP). Trying again in %d minutes by itself - please don't restart the server "
                     "meanwhile: every attempt can make the block longer.", round(wait / 60))
        time.sleep(wait)
        os.environ[LOGIN_WAIT] = str(min(wait * 2, LONGEST_WAIT))
        os.execv(sys.executable, [sys.executable, "-m", "pokebot"])
