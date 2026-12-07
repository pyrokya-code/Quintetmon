"""!daily: once every 24 hours, DAILY_COINS coins, a pack of Poke Balls and a spin of the daily training roulette
(mostly a few Quintetos or a Tera Shard; a small chance of the bigger Quinteto prizes the vote's roulette gives). The Activity's Missions tab claims it too (activity_actions.claim_daily_reward) and plays the spin.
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
# (what to get, weight): a Tera Shard is a random one; Quintetos where the training items used to be (quintetos.py:
# a Mint's slot 1, a Silver Bottle Cap's 3, the Ability Capsule's 5, the Patch's 12, the Gold Bottle Cap's 15)
DAILY_ROULETTE = (("quintetos-1", 45), ("tera-shard", 35), ("quintetos-3", 17),          # uncommon / rare
                  ("quintetos-5", 2.5), ("quintetos-15", 0.3), ("quintetos-12", 0.2))     # epic / legendary: rare


def daily_spin(rng=random):
    from pokebot.items import ITEMS
    key = rng.choices([k for k, _ in DAILY_ROULETTE], weights=[w for _, w in DAILY_ROULETTE])[0]
    if key == "tera-shard":
        return rng.choice(sorted(s for s, m in ITEMS.items() if m.get("kind") == key and m["category"] == "training"))
    return key


def daily_reel():
    """A sample of what the daily roulette holds, for the Activity's reel."""
    return ["quintetos-1", "fire-tera-shard", "quintetos-3", "water-tera-shard", "quintetos-1", "fairy-tera-shard",
            "quintetos-5", "ground-tera-shard", "quintetos-1", "quintetos-3", "quintetos-15", "quintetos-12"]


# ---- daily streak: a claim within DAILY_STREAK_WINDOW of the previous one keeps it going. Its packs are spins of the
# VOTE's roulette (epic / legendary), so a daily player gets closer to what voting gives
DAILY_STREAK_WINDOW = 48 * 3600
DAILY_SMALL_EVERY, DAILY_BIG_EVERY = 3, 7
DAILY_SMALL_PACK, DAILY_BIG_PACK = 1, 2


def daily_pack_size(day):
    return DAILY_BIG_PACK if day % DAILY_BIG_EVERY == 0 else DAILY_SMALL_PACK if day % DAILY_SMALL_EVERY == 0 else 0


def next_daily_pack(day):
    d = day + 1
    while not daily_pack_size(d):
        d += 1
    return d


def daily_streak_of(user_id, now=None):
    now = time.time() if now is None else now
    row = daily_row(user_id)
    if not row or not row["streak"] or now - row["last_claim"] > DAILY_STREAK_WINDOW:
        return {"streak": 0, "best": (row["best_streak"] or 0) if row else 0}
    return {"streak": row["streak"], "best": row["best_streak"] or row["streak"]}


def daily_row(user_id):
    with db() as conn:
        return conn.execute("SELECT * FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()


def claim_daily(user_id, now=None):
    """Pays the coins and the Poke Balls, spins the roulette and the streak pack. Returns {"balls", "spin" (an item slug),
    "streak", "pack" (the streak pack's item slugs, maybe none)}, or None when the 24 hours are not over yet."""
    from pokebot.cmds.vote import spin as vote_spin
    now = int(now if now is not None else time.time())
    with db() as conn:
        row = conn.execute("SELECT last_claim, streak FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()
        if row and now - row["last_claim"] < DAILY_COOLDOWN:
            return None
        streak = (row["streak"] or 0) + 1 if row and now - row["last_claim"] <= DAILY_STREAK_WINDOW else 1
        pack = [vote_spin() for _ in range(daily_pack_size(streak))]
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (DAILY_COINS, user_id))
        balls = random.randint(*DAILY_BALLS)
        add_item(conn, user_id, BASIC_BALL, balls)
        LAST_BALLS[user_id] = balls
        prize = daily_spin()
        for slug in [prize, *pack]:
            add_item(conn, user_id, slug, 1)
        conn.execute("INSERT INTO daily_claims (user_id, last_claim, legend_id, legend_status, total, streak, best_streak) "
                     "VALUES (?, ?, NULL, NULL, 1, ?, ?) ON CONFLICT(user_id) DO UPDATE SET last_claim = excluded.last_claim, "
                     "legend_id = NULL, legend_status = NULL, total = total + 1, streak = excluded.streak, "
                     "best_streak = MAX(COALESCE(best_streak, 0), excluded.streak)", (user_id, now, streak, streak))
    LAST_SPIN[user_id] = [prize, *pack]             # the Activity plays them on its roulette
    return {"balls": balls, "spin": prize, "streak": streak, "pack": pack}


LAST_BALLS = {}
LAST_SPIN = {}


def last_daily_balls(user_id):
    return LAST_BALLS.get(user_id, DAILY_BALLS[0])


def daily_text(user_id, now=None):
    """Claims the daily reward and says what it gave (or when the next one is ready)."""
    got = claim_daily(user_id, now)
    if got is None:
        again = int(daily_row(user_id)["last_claim"] + DAILY_COOLDOWN)
        return f"You already claimed your daily reward. Come back <t:{again}:R>."
    from pokebot.items import item_name
    from pokebot import battlepass
    lines = [f"Daily reward: **{DAILY_COINS:,} coins** and **{got['balls']} Poke Balls**!",
             f"Training roulette: **{item_name(got['spin'])}**."]
    if got["pack"]:
        lines.append(f"🔥 Daily streak pack (day {got['streak']}), {len(got['pack'])} epic / legendary spins: "
                     + ", ".join(f"**{item_name(x)}**" for x in got["pack"]) + "!")
    nxt = next_daily_pack(got["streak"])
    lines.append(f"🔥 Daily streak: **{got['streak']}** days. Next pack on day {nxt}: {daily_pack_size(nxt)} epic / "
                 f"legendary spins.")
    lines += battlepass.event(user_id, "daily")
    return "\n".join(lines)


@bot.hybrid_command(name="daily")
async def daily_cmd(ctx):
    """Every 24 hours: 10,000 coins, Poke Balls and a training roulette spin (Quintetos or a Tera Shard)."""
    uid = ctx.author.id
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (uid,)).fetchone():
            await ctx.send("You are not registered yet: open Quintetmon (Play) to start.")
            return
    await ctx.send(daily_text(uid))
