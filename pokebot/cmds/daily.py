"""!daily: once every 24 hours, DAILY_COINS coins, a pack of Poke Balls and an item roll like the world boss's (loot.py,
source "daily_claim": epic or legendary). The Activity's Missions tab claims it too (activity_actions.claim_daily_reward).
"""

from __future__ import annotations

import random
import time

from pokebot.bot import bot
from pokebot.database import db
from pokebot.items import BASIC_BALL, add_item

DAILY_COINS = 10_000
DAILY_BALLS = (20, 20)         # a pack of Poke Balls with every daily reward
DAILY_COOLDOWN = 24 * 3600


def daily_row(user_id):
    with db() as conn:
        return conn.execute("SELECT * FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()


def claim_daily(user_id, now=None):
    """Pays the coins and the Poke Balls and rolls the item. Returns {"balls", "drop" (loot.py's line, or None)}, or
    None when the 24 hours are not over yet."""
    from pokebot import loot
    now = int(now if now is not None else time.time())
    with db() as conn:
        row = conn.execute("SELECT last_claim FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()
        if row and now - row["last_claim"] < DAILY_COOLDOWN:
            return None
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (DAILY_COINS, user_id))
        balls = random.randint(*DAILY_BALLS)
        add_item(conn, user_id, BASIC_BALL, balls)
        LAST_BALLS[user_id] = balls
        conn.execute("INSERT INTO daily_claims (user_id, last_claim, legend_id, legend_status, total) VALUES (?, ?, NULL, NULL, 1) "
                     "ON CONFLICT(user_id) DO UPDATE SET last_claim = excluded.last_claim, legend_id = NULL, "
                     "legend_status = NULL, total = total + 1", (user_id, now))
    drop = loot.roll(user_id, "daily_claim")
    return {"balls": balls, "drop": loot.drop_line(drop) if drop else None}


LAST_BALLS = {}


def last_daily_balls(user_id):
    return LAST_BALLS.get(user_id, DAILY_BALLS[0])


def daily_text(user_id, now=None):
    """Claims the daily reward and says what it gave (or when the next one is ready)."""
    got = claim_daily(user_id, now)
    if got is None:
        again = int(daily_row(user_id)["last_claim"] + DAILY_COOLDOWN)
        return f"You already claimed your daily reward. Come back <t:{again}:R>."
    text = f"Daily reward: **{DAILY_COINS:,} coins** and **{got['balls']} Poke Balls**!"
    return text + (f"\n{got['drop']}" if got["drop"] else "")


@bot.hybrid_command(name="daily")
async def daily_cmd(ctx):
    """Every 24 hours: 10,000 coins, Poke Balls and an epic or legendary item."""
    uid = ctx.author.id
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (uid,)).fetchone():
            await ctx.send("You are not registered yet. Use `!register` first.")
            return
    await ctx.send(daily_text(uid))
