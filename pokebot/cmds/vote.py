"""!vote: vote for the bot on top.gg every 12 hours and claim VOTE_COINS coins plus a random Mint.

How it is checked: top.gg's API (`/bots/<id>/check?userId=`) says whether the user voted in the last 12 hours. The bot asks
it when the player uses `!vote` (or presses "Claim reward"), so no public web server / webhook is needed on the host.
One reward per vote: a claim is accepted again only VOTE_COOLDOWN after the previous one.

Setup: put the bot's top.gg token (top.gg -> your bot -> Webhooks / API -> Token) in TOPGG_TOKEN, in `.env` or the panel.
Without it, !vote explains that voting isn't set up yet.
"""

from __future__ import annotations

import random
import time

import discord

from pokebot.api import get_session
from pokebot.bot import bot
from pokebot.config import LOGGER, TOPGG_TOKEN
from pokebot.database import db
from pokebot.i18n import LocalizedView
from pokebot.items import ITEMS, add_item, item_name

VOTE_COINS = 10_000
VOTE_COOLDOWN = 12 * 3600                # top.gg lets a user vote once every 12 hours
TOPGG_API = "https://top.gg/api"


def bot_id():
    """The bot's Discord id (None before it has logged in)."""
    return getattr(getattr(bot, "user", None), "id", None)


def vote_url():
    return f"https://top.gg/bot/{bot_id() or 0}/vote"


# ---- vote streak: one day per UTC day with a claimed vote; a day without one starts it again ----------------------------
# Every 3rd day of the streak gives a training item from the epic tier (Ability Capsule, sometimes upgraded), every 7th one
# from the legendary tier (Ability Patch, Gold Bottle Cap): the ones players use again and again.
STREAK_EPIC = ("ability-capsule",)
STREAK_LEGENDARY = ("ability-patch", "gold-bottle-cap")
STREAK_EPIC_EVERY, STREAK_LEGENDARY_EVERY = 3, 7
STREAK_UPGRADE_CHANCE = 0.2                 # an epic streak bonus that turns into a legendary one


def streak_bonus_kind(day):
    """'legendary' / 'epic' / None: what reaching this streak day gives."""
    if day % STREAK_LEGENDARY_EVERY == 0:
        return "legendary"
    if day % STREAK_EPIC_EVERY == 0:
        return "epic"
    return None


def next_bonus_day(day):
    d = day + 1
    while not streak_bonus_kind(d):
        d += 1
    return d


def roll_streak_bonus(day, rng=random):
    kind = streak_bonus_kind(day)
    if kind == "epic" and rng.random() < STREAK_UPGRADE_CHANCE:
        kind = "legendary"
    return rng.choice(STREAK_LEGENDARY if kind == "legendary" else STREAK_EPIC) if kind else None


def utc_day(ts):
    return int(ts) // 86400


def streak_of(user_id, now=None):
    """The streak as it stands now: 0 once a whole UTC day went by without a vote."""
    now = time.time() if now is None else now
    with db() as conn:
        row = conn.execute("SELECT streak, streak_day, best_streak FROM vote_claims WHERE user_id = ?", (user_id,)).fetchone()
    if not row or not row["streak"] or utc_day(now) - (row["streak_day"] or 0) > 1:
        return {"streak": 0, "best": row["best_streak"] if row else 0}
    return {"streak": row["streak"], "best": row["best_streak"] or row["streak"]}


def mint_slugs():
    return sorted(slug for slug, meta in ITEMS.items() if meta.get("kind") == "mint")


async def has_voted(user_id):
    """True / False from top.gg, or None when it could not be asked (no token, network error...)."""
    if not TOPGG_TOKEN or bot_id() is None:
        return None
    try:
        session = await get_session()
        async with session.get(f"{TOPGG_API}/bots/{bot_id()}/check", params={"userId": str(user_id)},
                               headers={"Authorization": TOPGG_TOKEN}) as r:
            if r.status != 200:
                LOGGER.warning("top.gg vote check answered %s", r.status)
                return None
            return bool((await r.json()).get("voted"))
    except Exception as e:
        LOGGER.warning("top.gg vote check failed: %s", e)
        return None


def last_claim(user_id):
    with db() as conn:
        row = conn.execute("SELECT last_claim FROM vote_claims WHERE user_id = ?", (user_id,)).fetchone()
    return row["last_claim"] if row else 0


def grant_reward(user_id, now=None, rng=random):
    """Coins + a random Mint (+ the streak bonus), recorded as this vote's claim. Returns {"mint", "streak", "bonus"}
    (bonus: an item slug or None), or None when this vote was already
    claimed: the check is repeated here, right before paying, because two claims can both pass the first check while
    top.gg is being asked (a double click, or the button and the Activity at once)."""
    now = int(now if now is not None else time.time())
    mint = rng.choice(mint_slugs())
    today = utc_day(now)
    with db() as conn:
        row = conn.execute("SELECT * FROM vote_claims WHERE user_id = ?", (user_id,)).fetchone()
        if row and now - row["last_claim"] < VOTE_COOLDOWN:
            return None
        streak, day = (row["streak"] or 0, row["streak_day"] or 0) if row else (0, 0)
        bonus = None
        if streak and day == today:                  # the day's second vote: the streak already counts today
            pass
        else:
            streak = streak + 1 if streak and day == today - 1 else 1
            bonus = roll_streak_bonus(streak, rng)
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (VOTE_COINS, user_id))
        add_item(conn, user_id, mint, 1)
        if bonus:
            add_item(conn, user_id, bonus, 1)
        conn.execute("INSERT INTO vote_claims (user_id, last_claim, total, streak, streak_day, best_streak) "
                     "VALUES (?, ?, 1, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET last_claim = excluded.last_claim, "
                     "total = total + 1, streak = excluded.streak, streak_day = excluded.streak_day, "
                     "best_streak = MAX(COALESCE(best_streak, 0), excluded.streak)", (user_id, now, streak, today, streak))
    return {"mint": mint, "streak": streak, "bonus": bonus}


async def claim(user_id):
    """(text, voted) for this user right now: the reward, a 'come back later', or how to vote."""
    with db() as conn:
        registered = conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    if not registered:
        return "You are not registered yet. Use `!register` first.", False
    if not TOPGG_TOKEN:
        return "Voting isn't set up on this bot yet.", False
    now = time.time()
    previous = last_claim(user_id)
    if now - previous < VOTE_COOLDOWN:
        return f"You already claimed your vote reward. You can vote again <t:{int(previous + VOTE_COOLDOWN)}:R>.", True
    voted = await has_voted(user_id)
    if voted is None:
        return "I couldn't reach top.gg right now. Try again in a minute.", False
    if not voted:
        return None, False
    got = grant_reward(user_id, now)
    if got is None:                                    # another claim of this same vote got there first
        return f"You already claimed your vote reward. You can vote again <t:{int(last_claim(user_id) + VOTE_COOLDOWN)}:R>.", True
    lines = [f"Thanks for voting! You got **{VOTE_COINS:,} coins** and a **{item_name(got['mint'])}**."]
    if got["bonus"]:
        lines.append(f"🔥 Vote streak bonus (day {got['streak']}): **{item_name(got['bonus'])}**!")
    lines.append(f"🔥 Vote streak: **{got['streak']}** days. Next bonus on day {next_bonus_day(got['streak'])}: "
                 f"{streak_reward_label(next_bonus_day(got['streak']))}.")
    return "\n".join(lines), True


def streak_reward_label(day):
    return "Ability Patch or Gold Bottle Cap" if streak_bonus_kind(day) == "legendary" \
        else "Ability Capsule (20% chance: Ability Patch or Gold Bottle Cap)"


def vote_embed():
    embed = discord.Embed(title="Vote for the bot", color=discord.Color.green(), url=vote_url())
    embed.description = (f"Vote on top.gg every 12 hours and get **{VOTE_COINS:,} coins** and a random **Mint**!\n"
                         f"Vote every day to build a streak: every {STREAK_EPIC_EVERY} days an **Ability Capsule**, every "
                         f"{STREAK_LEGENDARY_EVERY} days an **Ability Patch** or a **Gold Bottle Cap**.\n"
                         f"[Vote here]({vote_url()}), then press **Claim reward** (or use `!vote` again).")
    return embed


class VoteView(LocalizedView):
    def __init__(self, user_id):
        super().__init__(timeout=900)
        self.user_id = user_id
        self.add_item(discord.ui.Button(label="Vote on top.gg", style=discord.ButtonStyle.link, url=vote_url()))
        btn = discord.ui.Button(label="Claim reward", style=discord.ButtonStyle.success)
        btn.callback = self.claim
        self.add_item(btn)

    async def claim(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Use `!vote` to claim your own reward.")
            return
        await interaction.response.defer()
        text, _ = await claim(self.user_id)
        if text is None:
            text = "top.gg doesn't show your vote yet. Vote with the button above, wait a few seconds and try again."
        else:
            self.stop()
        await interaction.followup.send(text)


@bot.hybrid_command(name="vote")
async def vote_cmd(ctx):
    """Vote for the bot on top.gg every 12 hours: 10,000 coins and a random Mint each time."""
    async with ctx.typing():
        text, _ = await claim(ctx.author.id)
    if text is None:                                   # hasn't voted yet: show how
        await ctx.send(embed=vote_embed(), view=VoteView(ctx.author.id))
    else:
        await ctx.send(text)
