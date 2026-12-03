"""Alerts by DM, each one switched on by the player (all off by default): a new legendary window, a world boss, the
daily reward ready again, a gym rematch ready again, a raid opening. The Activity's Profile has the switches (and `!alerts`); every DM has a Play button that
opens the Activity.

DMs go out one at a time (DM_PAUSE between them) so a big list never runs into Discord's limits; a player whose DMs
are closed is skipped.
"""

from __future__ import annotations

import asyncio
import time

import discord
from discord.ext import tasks

from pokebot.bot import bot
from pokebot.config import LOGGER
from pokebot.database import db, disk_get, disk_set
from pokebot.i18n import use_user

KINDS = ("legendary", "boss", "daily", "rematch", "raid", "friends")
DM_PAUSE = 1.0
PLAY_ID = "quintetmon:play"


# Each platform has its own switches: "dm" (Discord DMs: the Activity in Discord, the browser / PC app and !alerts) and
# "push" (the Android app's notifications). Turning one off never touches the other. A push switch never set (NULL)
# follows the Discord one, as before they were split.
CHANNELS = ("dm", "push")


def _col(kind, channel):
    return f"push_{kind}" if channel == "push" else kind


def _want(kind, channel):
    """SQL for "this channel wants `kind`" (on the alerts table, aliased `a`)."""
    return f"COALESCE(a.push_{kind}, a.{kind}) = 1" if channel == "push" else f"a.{kind} = 1"


def _any(kind):
    return f"({_want(kind, 'dm')} OR {_want(kind, 'push')})"


def prefs(user_id, channel="dm"):
    with db() as conn:
        row = conn.execute(f"SELECT {', '.join(KINDS)}, {', '.join('push_' + k for k in KINDS)} FROM alerts "
                           "WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return {k: False for k in KINDS}
    if channel == "push":
        return {k: bool(row["push_" + k] if row["push_" + k] is not None else row[k]) for k in KINDS}
    return {k: bool(row[k]) for k in KINDS}


def set_pref(user_id, kind, on, channel="dm"):
    if kind not in KINDS or channel not in CHANNELS:
        raise ValueError(kind)
    with db() as conn:
        conn.execute("INSERT OR IGNORE INTO alerts (user_id) VALUES (?)", (user_id,))
        if channel == "dm":           # the app's switch keeps the value it had (it followed this one until now)
            conn.execute(f"UPDATE alerts SET push_{kind} = {kind} WHERE user_id = ? AND push_{kind} IS NULL", (user_id,))
        conn.execute(f"UPDATE alerts SET {_col(kind, channel)} = ? WHERE user_id = ?", (int(bool(on)), user_id))
        if kind == "daily" and on:              # don't announce a reward that was already waiting before switching on
            row = conn.execute("SELECT last_claim FROM daily_claims WHERE user_id = ?", (user_id,)).fetchone()
            conn.execute("UPDATE alerts SET daily_sent_for = ? WHERE user_id = ?", (row["last_claim"] if row else -1, user_id))
        if kind == "rematch" and on:            # same: the rematches already waiting aren't announced
            conn.execute("UPDATE gym_rematches SET alerted = 1 WHERE user_id = ?", (user_id,))


def subscribers(kind):
    """Everyone who wants `kind` on at least one platform."""
    with db() as conn:
        return [r["user_id"] for r in conn.execute(f"SELECT a.user_id FROM alerts a WHERE {_any(kind)}")]


class PlayButton(discord.ui.View):
    """The DM's button: opens the Activity right there (where Discord allows it)."""

    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(discord.ui.Button(label="Play", style=discord.ButtonStyle.success, custom_id=PLAY_ID))


@bot.listen("on_interaction")
async def open_activity(interaction):
    if (interaction.data or {}).get("custom_id") != PLAY_ID:
        return
    try:
        await interaction.response.launch_activity()
    except (discord.HTTPException, discord.InteractionResponded, AttributeError):
        use_user(interaction.user.id)
        from pokebot.i18n import tr
        try:
            await interaction.response.send_message(
                tr("Open **Quintetmon** from the Activities button (the rocket) in a server or here in DMs.", None))
        except (discord.HTTPException, discord.InteractionResponded):
            pass


_DM_LOCK = None
TOO_FAST = 40003                 # Discord: "You are opening direct messages too fast"
TOO_FAST_WAIT = (5, 20)          # seconds before trying again, then again


def plain_for_push(text, lang, now=None):
    """A DM's text as a phone notification shows it: Discord's time codes (<t:123:R>) as "in 2 h" / "en 2 h", no
    markdown stars or backticks."""
    import re
    import time as _t
    now = now or _t.time()

    def when(m):
        left = int(m.group(1)) - now
        if left <= 0:
            return "ahora" if lang == "es" else "now"
        n, unit = (max(1, round(left / 60)), "min") if left < 3600 else (round(left / 3600), "h")
        return f"en {n} {unit}" if lang == "es" else f"in {n} {unit}"
    text = re.sub(r"<t:(\d+)(?::[a-zA-Z])?>", when, text)
    return text.replace("**", "").replace("`", "")


async def _push(user_id, title, text):
    """The alert as a push notification, in the player's language (0 when they have no app or push isn't set up)."""
    try:
        from pokebot import push
        if not push.tokens_of(user_id):
            return 0
        from pokebot.i18n import current_lang, tr
        use_user(user_id)
        lang = current_lang()
        return await push.send(user_id, plain_for_push(tr(title, None), lang), plain_for_push(tr(text, None), lang))
    except Exception as e:
        LOGGER.info("Push alert to %s failed: %s", user_id, e)
        return 0


async def send_alert(user_id, title, text, kind=None):
    """One DM, in the player's language. False when it couldn't be sent (DMs closed, unknown user). Every DM of the
    bot's alerts goes through one queue, DM_PAUSE apart, so two alerts at once (a boss and a legendary) never trip
    Discord's limit; if it does say "too fast", it waits and tries again. With `kind` (one of KINDS), only the platforms
    whose switch for it is on get it (the DM, the app's push, or both); without it (a sale, a gift...) both do."""
    global _DM_LOCK
    want = {"dm": True, "push": True} if kind is None else \
        {ch: prefs(user_id, ch).get(kind, False) for ch in CHANNELS}
    pushed = await _push(user_id, title, text) if want["push"] else 0      # the Android app's phones (push.py), if any
    if not want["dm"]:
        return pushed > 0
    from pokebot.web_auth import is_google_only
    if is_google_only(user_id):                          # no Discord account behind it: no DM to send
        return pushed > 0
    if _DM_LOCK is None:
        _DM_LOCK = asyncio.Lock()
    async with _DM_LOCK:
        for attempt in range(len(TOO_FAST_WAIT) + 1):
            use_user(user_id)
            try:
                user = bot.get_user(user_id) or await bot.fetch_user(user_id)
                embed = discord.Embed(title=title, description=text, color=discord.Color.gold())
                embed.set_footer(text="Turn alerts off in the Activity: Profile > Alerts.")
                await user.send(embed=embed, view=PlayButton())
                await asyncio.sleep(DM_PAUSE)
                return True
            except discord.HTTPException as e:
                if getattr(e, "code", None) == TOO_FAST and attempt < len(TOO_FAST_WAIT):
                    await asyncio.sleep(TOO_FAST_WAIT[attempt])
                    continue
                LOGGER.info("Alert DM to %s failed: %s", user_id, e)
                return pushed > 0
            except AttributeError as e:
                LOGGER.info("Alert DM to %s failed: %s", user_id, e)
                return pushed > 0
        return pushed > 0


async def broadcast(kind, title, text):
    """The same alert to every player who switched `kind` on, one at a time."""
    sent = 0
    for user_id in subscribers(kind):
        if await send_alert(user_id, title, text, kind=kind):            # (send_alert spaces the DMs out itself)
            sent += 1
    if sent:
        LOGGER.info("Alert '%s' sent to %d player(s)", kind, sent)
    return sent


def _spawn(coro):
    task = asyncio.get_event_loop().create_task(coro)
    task.add_done_callback(lambda t: t.exception() and LOGGER.error("Alert failed", exc_info=t.exception()))
    return task


# ---- the three alerts ------------------------------------------------------------------------------------------
def legendary_window_opened(window, ends_at):
    """Called by the legendary announcer each time a new window opens (once per window, whatever the servers)."""
    hit, last = disk_get("alerts:legend_window")
    if hit and last >= window:
        return None
    disk_set("alerts:legend_window", window)
    return _spawn(broadcast("legendary", "A legendary presence stirs...",
                            f"Your own legendary is waiting. Meet it in Quintetmon (Fight > Legendary) - it leaves <t:{ends_at}:R>."))


def boss_appeared(name, level, ends_at):
    return _spawn(broadcast("boss", f"A world boss appeared: {name}!",
                            f"Its team is level {level}. You get one try - it leaves <t:{ends_at}:R>."))


DAILY_COOLDOWN = 24 * 3600


async def check_daily(now=None):
    """DMs the players whose daily reward is ready again (once per claim)."""
    now = int(now if now is not None else time.time())
    with db() as conn:
        due = conn.execute(
            "SELECT a.user_id, d.last_claim FROM alerts a JOIN daily_claims d ON d.user_id = a.user_id "
            f"WHERE {_any('daily')} AND d.last_claim + ? <= ? AND COALESCE(a.daily_sent_for, 0) != d.last_claim",
            (DAILY_COOLDOWN, now)).fetchall()
        for row in due:                                   # mark first: never sent twice
            conn.execute("UPDATE alerts SET daily_sent_for = ? WHERE user_id = ?", (row["last_claim"], row["user_id"]))
    for row in due:
        await send_alert(row["user_id"], "Your daily reward is ready!",
                         "Claim your coins, Poke Balls and item in Quintetmon (Missions tab).", kind="daily")
    return len(due)


async def check_rematches(now=None):
    """DMs the players whose gym rematches are ready again: one DM per player listing the leaders, once per rematch
    fought (claim_rematch writes a fresh row, so it's due again after the next fight)."""
    from pokebot.gyms import GYMS, REMATCH_COOLDOWN
    now = int(now if now is not None else time.time())
    with db() as conn:
        due = conn.execute(
            "SELECT g.user_id, g.gym_key FROM gym_rematches g JOIN alerts a ON a.user_id = g.user_id "
            f"WHERE {_any('rematch')} AND g.last_at + ? <= ? AND COALESCE(g.alerted, 0) = 0",
            (REMATCH_COOLDOWN, now)).fetchall()
        for row in due:                                   # mark first: never sent twice
            conn.execute("UPDATE gym_rematches SET alerted = 1 WHERE user_id = ? AND gym_key = ?",
                         (row["user_id"], row["gym_key"]))
    by_user = {}
    for row in due:
        if row["gym_key"] in GYMS:
            by_user.setdefault(row["user_id"], []).append(GYMS[row["gym_key"]]["name"])
    for user_id, leaders in by_user.items():
        await send_alert(user_id, "A gym rematch is ready!",
                         f"Ready again: **{', '.join(leaders)}**. Fight them in Quintetmon (Fight > Gyms).", kind="rematch")
    return len(by_user)


async def check_raid_open(now=None):
    """A raid just opened (it can be started until 10 minutes before the next one): one DM to whoever switched the raid alert on, once per
    window."""
    from pokebot import raids
    now = now if now is not None else time.time()
    if not raids.is_open(now):
        return 0
    window = raids.raid_window(now)
    hit, last = disk_get("alerts:raid_window")
    if hit and last >= window:
        return 0
    disk_set("alerts:raid_window", window)
    raid = await raids.current_raid(now)
    stars = "★" * raid["stars"]
    return await broadcast("raid", f"A {raid['stars']}-star raid is open! {stars}",
                           f"Find a group in Quintetmon (Raid tab) - it closes <t:{int(raids.closes_at(now))}:R>.")


@tasks.loop(minutes=5)
async def daily_checker():
    try:
        await check_daily()
    except Exception as e:
        LOGGER.error("Daily alert check failed", exc_info=e)
    try:
        await check_rematches()
    except Exception as e:
        LOGGER.error("Rematch alert check failed", exc_info=e)
    try:
        await check_raid_open()
    except Exception as e:
        LOGGER.error("Raid alert failed", exc_info=e)
    try:
        from pokebot.missions import run_due_draws          # Saturday 20:00 (Argentina): the weekly lottery
        await run_due_draws()
    except Exception as e:
        LOGGER.error("Lottery draw failed", exc_info=e)


@daily_checker.before_loop
async def _before_daily_checker():
    await bot.wait_until_ready()


bot.daily_checker = daily_checker


# ---- !alerts (the Activity's switches run it too) -----------------------------------------------------------
@bot.hybrid_command(name="alerts", aliases=["notifications"])
async def alerts_cmd(ctx, kind: str = None, mode: str = None):
    """DM alerts, each one on or off: `!alerts` shows them, `!alerts legendary on`, `!alerts boss off`,
    `!alerts daily on`, `!alerts rematch on`, `!alerts raid on`, `!alerts friends on`, `!alerts all off`."""
    current = prefs(ctx.author.id)
    kind = (kind or "").lower()
    if not kind:
        lines = [f"**{k.title()}**: {'on' if current[k] else 'off'}" for k in KINDS]
        await ctx.send("Your DM alerts:\n" + "\n".join(lines) + "\nChange one with `!alerts <legendary|boss|daily|rematch|raid|friends|all> <on|off>`.")
        return
    kinds = KINDS if kind == "all" else (kind,)
    if kind != "all" and kind not in KINDS or (mode or "").lower() not in ("on", "off"):
        await ctx.send("Usage: `!alerts <legendary|boss|daily|rematch|raid|friends|all> <on|off>`.")
        return
    for k in kinds:
        set_pref(ctx.author.id, k, mode.lower() == "on")
    await ctx.send(f"DM alerts for **{kind}** are now **{mode.lower()}**.")



# ---- a friend opened the Activity -------------------------------------------------------------------------------
FRIEND_ALERT_GAP = 3 * 3600           # the same friend announced to the same player at most this often
_FRIEND_SENT = {}                      # (to, friend) -> when


def friend_online(user_id, name, now=None):
    """`user_id` just opened the Activity: a DM to each friend who switched the friends alert on and isn't playing."""
    import time as _t
    from pokebot.activity_versus import LOBBY, LOBBY_TTL
    now = now or _t.time()
    with db() as conn:
        rows = conn.execute("SELECT f.friend_id AS id FROM friends f JOIN alerts a ON a.user_id = f.friend_id "
                            f"WHERE f.user_id = ? AND f.status = 'friends' AND {_any('friends')}", (user_id,)).fetchall()
    sent = set()
    for r in rows:
        to = r["id"]
        here = LOBBY.get(to)
        if here and now - here["seen"] <= LOBBY_TTL:          # playing already: they see it in the Friends tab
            continue
        if now - _FRIEND_SENT.get((to, user_id), 0) < FRIEND_ALERT_GAP:
            continue
        _FRIEND_SENT[(to, user_id)] = now
        sent.add(to)
        _spawn(send_alert(to, f"{name} is playing Quintetmon!", "Open Quintetmon to play together (Friends tab).",
                          kind="friends"))
    # the developers hear about everyone who comes online, every time (no gap), while their friends alert is on
    from pokebot.config import DEV_IDS
    for dev in DEV_IDS:
        if dev == user_id or dev in sent or not any(prefs(dev, ch).get("friends") for ch in CHANNELS):
            continue
        _spawn(send_alert(dev, f"{name} is playing Quintetmon!", f"{name} just opened Quintetmon.", kind="friends"))
