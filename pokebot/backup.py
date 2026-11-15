"""Daily database backup, sent by direct message to the bot's owner, and an easy restore.

  * Every day at BACKUP_HOUR_UTC the bot copies the database (SQLite's backup API: safe while the bot is writing), drops
    the PokeAPI cache from the copy (it downloads itself again), compresses it and DMs it to the owner.
  * Who gets it: the Discord user ids in BACKUP_DM_IDS (comma separated), or else the bot's owner from the Developer Portal.
  * `!backup` (owner only) sends one right away.
  * Restoring: upload the file as `restore.db.gz` next to the database (the folder with `pokebot`) and restart the bot. The
    current database is kept as `pokemon_bot.before-restore-<date>.db` first, and the restore file is renamed afterwards so it
    is never applied twice.
"""

from __future__ import annotations

import asyncio
import datetime
import gzip
import io
import os
import shutil
import sqlite3
import tempfile

import discord
from discord.ext import commands, tasks

from pokebot.config import BACKUP_DM_IDS, BACKUP_HOUR_UTC, DB_NAME, LOGGER

DM_FILE_LIMIT = 10 * 1024 * 1024 - 256 * 1024       # Discord's 10 MB upload limit, with some room for the message
NOT_BACKED_UP = ("api_cache", "open_battles")       # rebuilt by themselves: no need to keep them


def _db_dir():
    return os.path.dirname(os.path.abspath(DB_NAME))


def restore_path():
    return os.path.join(_db_dir(), "restore.db.gz")


# ---------------------------------------------------------------------------------------------- making a backup
def make_backup():
    """Returns (gzipped bytes, {"trainers": n, "pokemon": n}). Safe to run while the bot uses the database."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "backup.db")
        src, dst = sqlite3.connect(DB_NAME, timeout=30), sqlite3.connect(copy)
        try:
            src.backup(dst)
        finally:
            src.close()
        try:
            tables = {r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            for table in NOT_BACKED_UP:
                if table in tables:
                    dst.execute(f"DELETE FROM {table}")
            dst.commit()
            dst.execute("VACUUM")
            stats = {"trainers": dst.execute("SELECT COUNT(*) FROM trainers").fetchone()[0],
                     "pokemon": dst.execute("SELECT COUNT(*) FROM pokedex").fetchone()[0]}
        finally:
            dst.close()
        with open(copy, "rb") as f:
            data = gzip.compress(f.read(), compresslevel=9)
    return data, stats


def human_size(n):
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


async def recipient_ids(bot):
    """BACKUP_DM_IDS, or the bot's owner (every member of the team if the app belongs to a team)."""
    if BACKUP_DM_IDS:
        return sorted(BACKUP_DM_IDS)
    try:
        info = await bot.application_info()
    except discord.HTTPException as e:
        LOGGER.warning("Could not find the bot's owner for the backup: %s", e)
        return []
    if getattr(info, "team", None):
        return sorted(m.id for m in info.team.members)
    return [info.owner.id] if getattr(info, "owner", None) else []


async def send_backup(bot):
    """Makes a backup and DMs it to every recipient. Returns how many received it."""
    from pokebot.i18n import use_user
    data, stats = await asyncio.to_thread(make_backup)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d-%H%M")
    filename = f"quintetmon-{stamp}.db.gz"
    delivered = 0
    for uid in await recipient_ids(bot):
        try:
            user = bot.get_user(uid) or await bot.fetch_user(uid)
            use_user(uid)                                     # the DM goes out in the owner's language
            if len(data) > DM_FILE_LIMIT:
                await user.send(f"The database backup is {human_size(len(data))}, more than Discord lets a bot send "
                                f"(10 MB). Download `{os.path.basename(DB_NAME)}` from your host's file manager instead.")
                continue
            await user.send(f"Database backup: {stats['trainers']} trainers, {stats['pokemon']} Pokemon "
                            f"({human_size(len(data))}).\nTo restore it, upload it as `restore.db.gz` next to the "
                            f"`pokebot` folder and restart the bot.",
                            file=discord.File(io.BytesIO(data), filename=filename))
            delivered += 1
        except discord.HTTPException as e:                    # DMs closed, user gone...
            LOGGER.warning("Could not DM the backup to %s: %s", uid, e)
    LOGGER.info("Database backup (%s, %d trainers) sent to %d recipient(s)", human_size(len(data)), stats["trainers"], delivered)
    return delivered


# ---------------------------------------------------------------------------------------------- restoring
def restore_pending():
    """If restore.db.gz (or restore.db) sits next to the database, makes it the database. Call before anything opens it.
    Returns the path of the safety copy of the old database, or None when there was nothing to restore."""
    folder = _db_dir()
    source = next((p for p in (restore_path(), os.path.join(folder, "restore.db")) if os.path.exists(p)), None)
    if source is None:
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".db", delete=False) as tmp:
        new_db = tmp.name
    try:
        opener = gzip.open if source.endswith(".gz") else open
        with opener(source, "rb") as src, open(new_db, "wb") as dst:
            shutil.copyfileobj(src, dst)
        check = sqlite3.connect(new_db)
        try:
            ok = check.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            has_tables = {"trainers", "pokedex"} <= {r[0] for r in check.execute("SELECT name FROM sqlite_master")}
        finally:
            check.close()
        if not (ok and has_tables):
            raise ValueError("not a Quintetmon database")
    except Exception as e:
        os.remove(new_db)
        os.replace(source, f"{source}.invalid-{stamp}")
        LOGGER.error("%s is not a valid backup (%s): nothing was restored", os.path.basename(source), e)
        return None
    safety = None
    if os.path.exists(DB_NAME):                              # keep the current database, consistent even in WAL mode
        safety = os.path.join(folder, f"{os.path.splitext(os.path.basename(DB_NAME))[0]}.before-restore-{stamp}.db")
        src, dst = sqlite3.connect(DB_NAME), sqlite3.connect(safety)
        try:
            src.backup(dst)
        finally:
            src.close()
            dst.close()
    for leftover in (f"{DB_NAME}-wal", f"{DB_NAME}-shm"):
        if os.path.exists(leftover):
            os.remove(leftover)
    os.replace(new_db, DB_NAME)
    os.replace(source, f"{source}.restored-{stamp}")         # never applied twice
    LOGGER.info("Restored the database from %s (old one kept as %s)", os.path.basename(source), safety)
    return safety


# ---------------------------------------------------------------------------------------------- schedule + command
def setup_backups(bot):
    @tasks.loop(time=datetime.time(hour=BACKUP_HOUR_UTC, tzinfo=datetime.timezone.utc))
    async def daily_backup():
        await send_backup(bot)

    @daily_backup.before_loop
    async def _wait():
        await bot.wait_until_ready()

    @daily_backup.error
    async def _failed(error):
        LOGGER.error("Daily backup failed", exc_info=error)

    async def is_recipient(ctx):
        return ctx.author.id in await recipient_ids(bot)

    @bot.command(name="backup", hidden=True)          # prefix only, like !give
    @commands.check(is_recipient)
    async def backup_now(ctx):
        """Bot owner: get a database backup by DM right now."""
        delivered = await send_backup(bot)
        await ctx.send("Sent you the backup by DM." if delivered else "I couldn't DM you: check that your DMs are open.")

    bot.daily_backup = daily_backup
    return daily_backup
