"""!ranked (global matchmaking queue), !rank and !leaderboard. The rules and the Elo maths live in pokebot/ranked.py,
the cross-server battle in views/ranked_battle.py.

The queue is shared by every server the bot is in (one process, every shard): players are matched by rating, the battle is
posted in the channel where each one queued, and the result changes both ratings. Leaving the queue: `!ranked leave` or the
button under the search message. The queue lives in memory: a restart empties it (battles already running survive).
"""

from __future__ import annotations

import time

import discord
from discord.ext import tasks

from pokebot.bot import bot
from pokebot.builder import OWNED_COLS
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.i18n import LocalizedView, current_lang, use_user
from pokebot.pvp import DMFailed, load_pvp_party
from pokebot.ranked import (
    QUEUE_TIMEOUT, ensure_season, find_pairs, games_of, get_rating, leaderboard, level_for_ranked, party_problem,
    position_of, tier_of,
)
from pokebot.views.ranked_battle import RankedBattleView
from pokebot.views.ranked_bot_battle import RankedBotBattleView  # noqa: F401  (registers it for resuming)

QUEUE = {}                                    # user_id -> {"user_id", "user", "channel", "rating", "joined", "message"}
RANK_LABELS_EN = {"rating": "Rating", "peak": "Peak", "position": "Position", "record": "Record"}
RANK_LABELS_ES = {"rating": "Puntuación", "peak": "Máximo", "position": "Posición", "record": "Récord"}
LEAVE_WORDS = {"leave", "exit", "cancel", "quit", "stop", "salir", "cancelar", "dejar"}


def party_rows(user_id):
    with db() as conn:
        return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                            (user_id,)).fetchall()


async def tell(entry, **kwargs):
    """Edits the player's search message (in their language); never raises."""
    use_user(entry["user_id"], getattr(entry["channel"], "guild", None))
    try:
        if entry.get("message") is not None:
            await entry["message"].edit(**kwargs)
        else:
            await entry["channel"].send(**kwargs)
    except discord.HTTPException:
        pass


class QueueView(LocalizedView):
    """The Leave button under a search message."""

    def __init__(self, user_id):
        super().__init__(timeout=QUEUE_TIMEOUT + 60)
        self.user_id = user_id
        btn = discord.ui.Button(label="Leave queue", style=discord.ButtonStyle.secondary)
        btn.callback = self.leave
        self.add_item(btn)

    async def leave(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This isn't your search.")
            return
        left = QUEUE.pop(self.user_id, None) is not None
        self.stop()
        await interaction.response.edit_message(content="You left the ranked queue." if left else "You're not in the ranked queue.",
                                                view=None)


# ---------------------------------------------------------------------------------------------- matchmaking
@tasks.loop(seconds=3)
async def matchmaker():
    now = time.time()
    for uid, entry in list(QUEUE.items()):
        if uid in ACTIVE_BATTLES or uid in TRADES:          # started something else meanwhile: out of the queue
            QUEUE.pop(uid, None)
        elif now - entry["joined"] > QUEUE_TIMEOUT:
            QUEUE.pop(uid, None)
            await tell(entry, content="No opponent found in 10 minutes. Try again later!", view=None)
    for a, b in find_pairs(list(QUEUE.values()), now=now):
        QUEUE.pop(a["user_id"], None)
        QUEUE.pop(b["user_id"], None)
        await start_ranked(a, b)
    from pokebot.ranked_bots import BOT_WAIT
    for uid, entry in list(QUEUE.items()):              # nobody for BOT_WAIT seconds: a bot takes the match
        if now - entry["joined"] >= BOT_WAIT and uid not in ACTIVE_BATTLES:
            QUEUE.pop(uid, None)
            await start_bot_ranked(entry)


@tasks.loop(seconds=30)
async def bot_league():
    """The bots' own ranked life (ranked_bots.league_tick): finished battles count, free bots queue again at once."""
    from pokebot.ranked_bots import league_tick
    try:
        await league_tick()
    except Exception as e:
        LOGGER.warning("Bot league tick failed: %s", e)


bot.bot_league = bot_league


@matchmaker.error
async def _matchmaker_error(error):
    LOGGER.error("Ranked matchmaker crashed", exc_info=error)


def requeue(entry):
    """Back to the queue keeping its waiting time (the other player was the problem)."""
    if entry["user_id"] not in ACTIVE_BATTLES:
        QUEUE[entry["user_id"]] = entry


async def start_ranked(a, b):
    """Loads both parties and sends the battle to both trainers' DMs. Any problem puts the blameless player back in the
    queue: a party that stopped being valid, or DMs that are closed."""
    ACTIVE_BATTLES.update((a["user_id"], b["user_id"]))
    try:
        parties = []
        for me, other in ((a, b), (b, a)):
            problem = party_problem(party_rows(me["user_id"]))
            if problem:                                        # the party changed while waiting
                ACTIVE_BATTLES.difference_update((a["user_id"], b["user_id"]))
                await tell(me, content=problem, view=None)
                requeue(other)
                return False
            parties.append(level_for_ranked(await load_pvp_party(me["user"])))
        view = RankedBattleView(a["user"], b["user"], parties[0], parties[1], (a["rating"], b["rating"]))
        try:
            await view.send_initial()
        except DMFailed as e:
            ACTIVE_BATTLES.difference_update((a["user_id"], b["user_id"]))
            closed, other = (a, b) if e.side == "player" else (b, a)
            await tell(closed, content="Ranked battles are played in DMs and I can't send you one. Allow DMs from this "
                                       "server's members (server menu > Privacy Settings) and queue again.", view=None)
            requeue(other)
            return False
        for me, other in ((a, b), (b, a)):
            await tell(me, content=f"Opponent found: **{other['user'].display_name}** ({other['rating']}, "
                                   f"{tier_of(other['rating'])})! The battle continues in your DMs.", view=None)
        return True
    except Exception as e:
        ACTIVE_BATTLES.difference_update((a["user_id"], b["user_id"]))
        LOGGER.error("Ranked battle setup failed", exc_info=e)
        for entry in (a, b):
            await tell(entry, content="Error starting the ranked battle. Please try again.", view=None)
        return False


class _EntryCtx:
    """What BattleView.send_initial needs, for a battle started from the queue (no command running)."""

    def __init__(self, entry):
        self.author, self.channel = entry["user"], entry["channel"]

    async def send(self, *args, **kwargs):
        return await self.channel.send(*args, **kwargs)


async def start_bot_ranked(entry):
    """A ranked match against a bot (ranked_bots.py), in the channel (or Activity) where the player queued."""
    from pokebot.ranked_bots import bot_name, build_bot_team, teams
    uid = entry["user_id"]
    problem = party_problem(party_rows(uid))
    if problem:
        await tell(entry, content=problem, view=None)
        return False
    ACTIVE_BATTLES.add(uid)
    try:
        index, team = await build_bot_team(entry["rating"])
        if team is None:                                    # every bot busy (or none builds): keep looking
            ACTIVE_BATTLES.discard(uid)
            requeue(entry)
            return False
        party = level_for_ranked(await load_pvp_party(entry["user"]))
        from pokebot import bot_brain
        from pokebot.ranked_bots import memory, report
        try:                                                # its lead against this player's team (bot_brain.choose_lead)
            scouted = {k[5:]: n for k, n in report(uid).items() if k.startswith("lead:")}
            lead = bot_brain.choose_lead(team, party, memory(index), scouted)
        except Exception as e:
            LOGGER.warning("Ranked bot lead choice failed: %s", e)
            lead = 0
        team = [team[lead]] + [p for i, p in enumerate(team) if i != lead]
        from pokebot.views.ranked_bot_battle import BotLeadPreview
        preview = BotLeadPreview(entry["user"], party, team, index, _EntryCtx(entry))
        from pokebot.ranked_bots import bot_id
        rating = get_rating(bot_id(index))["rating"]          # the same message as a match against a trainer
        await tell(entry, content=f"Opponent found: **{bot_name(teams()[index])}** ({rating}, {tier_of(rating)})!",
                   view=None)
        await preview.send()                                # team preview + lead menu, like against a trainer
        return True
    except Exception as e:
        ACTIVE_BATTLES.discard(uid)
        from pokebot.ranked_bots import BUSY
        BUSY.discard(locals().get("index"))
        LOGGER.error("Ranked bot battle setup failed", exc_info=e)
        await tell(entry, content="Error starting the ranked battle. Please try again.", view=None)
        return False


# ---------------------------------------------------------------------------------------------- commands
@bot.hybrid_command(name="ranked", aliases=["queue"])
async def ranked_cmd(ctx, *, action: str = None):
    """Joins the global ranked queue (`!ranked`) or leaves it (`!ranked leave`). Matches are made by rating with trainers of
    every server; battles are at level 100 with the species clause, and only the rating is at stake."""
    uid = ctx.author.id
    if action and action.strip().lower() in LEAVE_WORDS:
        entry = QUEUE.pop(uid, None)
        if entry is None:
            await ctx.send("You're not in the ranked queue.")
            return
        await tell(entry, content="You left the ranked queue.", view=None)
        same_channel = getattr(entry.get("channel"), "id", None) == getattr(ctx.channel, "id", None)
        if ctx.interaction is not None or not same_channel:   # a slash command must always get an answer
            await ctx.send("You left the ranked queue.")
        return
    if uid in QUEUE:
        await ctx.send("You're already in the ranked queue. Use `!ranked leave` to leave it.")
        return
    if uid in ACTIVE_BATTLES:
        await ctx.send("You're in the middle of a battle! Finish it (or wait for it to time out) first.")
        return
    if uid in TRADES:
        await ctx.send("You're in the middle of a trade! Finish it or use `!canceltrade` first.")
        return
    with db() as conn:
        registered = conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (uid,)).fetchone()
    if not registered:
        await ctx.send("You are not registered yet. Use `!register` first.")
        return
    problem = party_problem(party_rows(uid))
    if problem:
        await ctx.send(problem)
        return
    row = get_rating(uid)
    entry = {"user_id": uid, "user": ctx.author, "channel": ctx.channel, "rating": row["rating"], "joined": time.time(),
             "message": None}
    QUEUE[uid] = entry
    entry["message"] = await ctx.send(f"Searching for a ranked opponent... Your rating: **{row['rating']}** "
                                      f"({tier_of(row['rating'])}). The search widens the longer you wait.",
                                      view=QueueView(uid))
    if not matchmaker.is_running():
        matchmaker.start()


@bot.hybrid_command(name="rank", aliases=["rating", "myrank"])
async def rank_cmd(ctx, member: discord.Member = None):
    """Your ranked rating, tier and record this season (or another trainer's): `!rank @friend`."""
    who = member or ctx.author
    season = ensure_season()
    row = get_rating(who.id)
    # field labels written in the reader's language here (one-word templates could also catch a nickname elsewhere)
    labels = RANK_LABELS_ES if current_lang() == "es" else RANK_LABELS_EN
    embed = discord.Embed(title=f"{who.display_name} - ranked season {season}", color=discord.Color.gold())
    embed.add_field(name=labels["rating"], value=f"**{row['rating']}** ({tier_of(row['rating'])})", inline=True)
    embed.add_field(name=labels["peak"], value=str(row["peak"]), inline=True)
    position = position_of(who.id)
    embed.add_field(name=labels["position"], value=f"#{position}" if position else "Not placed yet: play a ranked battle!",
                    inline=True)
    if games_of(row):
        embed.add_field(name=labels["record"], value=f"{row['wins']}W {row['losses']}L {row['draws']}D", inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="leaderboard", aliases=["lb", "ladder"])
async def leaderboard_cmd(ctx):
    """This season's top ranked trainers, from every server."""
    season = ensure_season()
    top = leaderboard(10)
    embed = discord.Embed(title=f"Ranked leaderboard - season {season}", color=discord.Color.gold())
    if not top:
        embed.description = "Nobody has played ranked this season yet. Be the first with `!ranked`!"
    else:
        embed.description = "\n".join(
            f"**{i}.** {r['name']} - **{r['rating']}** ({tier_of(r['rating'])}) | {r['wins']}W {r['losses']}L {r['draws']}D"
            for i, r in enumerate(top, start=1))
    position = position_of(ctx.author.id)
    me = get_rating(ctx.author.id)
    embed.set_footer(text=f"Your position: #{position} ({me['rating']})" if position else "You haven't played ranked this season.")
    await ctx.send(embed=embed)
