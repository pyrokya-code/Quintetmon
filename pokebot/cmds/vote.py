"""!vote: vote for the bot on top.gg every 12 hours and claim a spin of the training roulette.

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

VOTE_COOLDOWN = 12 * 3600                # top.gg lets a user vote once every 12 hours
TOPGG_API = "https://top.gg/api"


def bot_id():
    """The bot's Discord id (None before it has logged in)."""
    return getattr(getattr(bot, "user", None), "id", None)


def vote_url():
    return f"https://top.gg/bot/{bot_id() or 0}/vote"


# ---- the training roulette: every vote spins it once; streak days give packs of several spins --------------------------
# (what to get, weight): a Mint or a Tera Shard is a random one of them
ROULETTE = (("mint", 40), ("tera-shard", 25), ("silver-bottle-cap", 18), ("ability-capsule", 10),
            ("gold-bottle-cap", 4), ("ability-patch", 3))
TOP_PRIZES = ("ability-capsule", "gold-bottle-cap", "ability-patch")      # a pack's guaranteed last spin
STREAK_EPIC_EVERY, STREAK_LEGENDARY_EVERY = 3, 7
SMALL_PACK, BIG_PACK = 3, 5                     # spins in the 3-day pack and in the 7-day one


def spin(rng=random, top=False):
    """One roulette spin: an item slug. top=True: only Ability Capsule or better."""
    table = [(k, w) for k, w in ROULETTE if not top or k in TOP_PRIZES]
    key = rng.choices([k for k, _ in table], weights=[w for _, w in table])[0]
    if key == "mint":
        return rng.choice(mint_slugs())
    if key == "tera-shard":
        return rng.choice(sorted(s for s, m in ITEMS.items() if m.get("kind") == "tera-shard"))
    return key


def streak_bonus_kind(day):
    """'big' / 'small' / None: the pack reaching this streak day gives."""
    if day % STREAK_LEGENDARY_EVERY == 0:
        return "big"
    if day % STREAK_EPIC_EVERY == 0:
        return "small"
    return None


def next_bonus_day(day):
    d = day + 1
    while not streak_bonus_kind(d):
        d += 1
    return d


def roll_streak_pack(day, rng=random):
    """The streak pack's spins (an empty list on a day without one); the big pack's last spin is a top prize."""
    kind = streak_bonus_kind(day)
    if kind == "big":
        return [spin(rng) for _ in range(BIG_PACK - 1)] + [spin(rng, top=True)]
    if kind == "small":
        return [spin(rng) for _ in range(SMALL_PACK)]
    return []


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
    """One roulette spin (+ the streak pack), recorded as this vote's claim. Returns {"spin", "streak", "pack"}
    (pack: the streak pack's item slugs, maybe none), or None when this vote was already
    claimed: the check is repeated here, right before paying, because two claims can both pass the first check while
    top.gg is being asked (a double click, or the button and the Activity at once)."""
    now = int(now if now is not None else time.time())
    prize = spin(rng)
    today = utc_day(now)
    with db() as conn:
        row = conn.execute("SELECT * FROM vote_claims WHERE user_id = ?", (user_id,)).fetchone()
        if row and now - row["last_claim"] < VOTE_COOLDOWN:
            return None
        streak, day = (row["streak"] or 0, row["streak_day"] or 0) if row else (0, 0)
        pack = []
        if not (streak and day == today):            # (the day's second vote: the streak already counts today)
            streak = streak + 1 if streak and day == today - 1 else 1
            pack = roll_streak_pack(streak, rng)
        for slug in [prize, *pack]:
            add_item(conn, user_id, slug, 1)
        conn.execute("INSERT INTO vote_claims (user_id, last_claim, total, streak, streak_day, best_streak) "
                     "VALUES (?, ?, 1, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET last_claim = excluded.last_claim, "
                     "total = total + 1, streak = excluded.streak, streak_day = excluded.streak_day, "
                     "best_streak = MAX(COALESCE(best_streak, 0), excluded.streak)", (user_id, now, streak, today, streak))
    return {"spin": prize, "streak": streak, "pack": pack}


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
    LAST_SPINS[user_id] = [got["spin"], *got["pack"]]          # the Activity plays them on its roulette
    lines = [f"Thanks for voting! Your training roulette spin: **{item_name(got['spin'])}**."]
    if got["pack"]:
        lines.append(f"🔥 Streak pack (day {got['streak']}), {len(got['pack'])} spins: "
                     + ", ".join(f"**{item_name(x)}**" for x in got["pack"]) + "!")
    lines.append(f"🔥 Vote streak: **{got['streak']}** days. Next bonus on day {next_bonus_day(got['streak'])}: "
                 f"{streak_reward_label(next_bonus_day(got['streak']))}.")
    return "\n".join(lines), True


LAST_SPINS = {}


def streak_reward_label(day):
    return (f"a pack of {BIG_PACK} spins, the last one Ability Capsule or better" if streak_bonus_kind(day) == "big"
            else f"a pack of {SMALL_PACK} spins")


def vote_embed():
    embed = discord.Embed(title="Vote for the bot", color=discord.Color.green(), url=vote_url())
    embed.description = (f"Vote on top.gg every 12 hours and spin the **training roulette** (Mints, Tera Shards, Bottle "
                         f"Caps, Ability Capsule, Ability Patch)!\n"
                         f"Vote every day to build a streak: every {STREAK_EPIC_EVERY} days a pack of {SMALL_PACK} spins, "
                         f"every {STREAK_LEGENDARY_EVERY} days a pack of {BIG_PACK} with an Ability Capsule or better.\n"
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
    """Vote for the bot on top.gg every 12 hours: a training roulette spin each time."""
    async with ctx.typing():
        text, _ = await claim(ctx.author.id)
    if text is None:                                   # hasn't voted yet: show how
        await ctx.send(embed=vote_embed(), view=VoteView(ctx.author.id))
    else:
        await ctx.send(text)
