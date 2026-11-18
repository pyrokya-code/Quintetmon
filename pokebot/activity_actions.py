"""Phase 2 of the Activity: the things a trainer can do from it (buy, equip, use items, move Pokemon, !set, nicknames,
daily reward, vote reward, lowering EVs / IVs).

Every action runs the bot's own command (the same function `!buy`, `!hold`... run), with a stand-in for Discord's
context that keeps what the command would have sent instead of posting it. The rules, limits and messages are
therefore exactly the commands' own; the messages come back translated for the player. Actions the commands refuse
during a battle or a trade (they use @not_busy) are refused the same way here.
"""

from __future__ import annotations

import re

from pokebot.bot import bot
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.database import db
from pokebot.i18n import tr

STAT_WORDS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")


class CapturedCtx:
    """What a command needs from `ctx`, keeping its replies instead of sending them."""

    def __init__(self, user_id, name):
        self.author = _User(user_id, name)
        self.guild = None
        self.interaction = None
        self.channel = None
        self.message = _Message()
        self.replies = []

    async def send(self, content=None, embed=None, **kw):
        if content:
            self.replies.append(str(content))
        if embed is not None:
            parts = [getattr(embed, "title", None), getattr(embed, "description", None)]
            parts += [f"{f.name}: {f.value}" for f in getattr(embed, "fields", [])]
            self.replies.append("\n".join(p for p in parts if p))
        return _Message()

    def typing(self):
        return _Typing()


class _User:
    def __init__(self, user_id, name):
        self.id, self.name, self.display_name, self.mention = user_id, name, name, f"<@{user_id}>"
        self.bot = False


class _Message:
    mentions = ()
    id = 0

    async def edit(self, **kw):
        pass


class _Typing:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


def trainer_name(user_id):
    with db() as conn:
        row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    return row["name"] if row else "Trainer"


def busy(user_id):
    return user_id in ACTIVE_BATTLES or user_id in TRADES


def _int(value, lo=None, hi=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError("bad number")
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        raise ValueError("out of range")
    return n


def _slug(value):
    text = str(value or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9-]{1,60}", text):
        raise ValueError("bad item")
    return text


# action -> (command name, needs to be free of battles / trades, function turning the request into the call's args)
ACTIONS = {
    "buy": ("buy", False, lambda d: ((), {"order": f"{_slug(d.get('item'))} {_int(d.get('qty', 1), 1, 999)}"})),
    "hold": ("hold", True, lambda d: ((_slug(d.get("item")),), {"slot": str(_int(d.get("slot"), 1, 6))})),
    "unhold": ("unhold", True, lambda d: ((), {"slot": str(_int(d.get("slot"), 1, 6))})),
    "use": ("use", True, lambda d: ((_slug(d.get("item")),), {"options": _use_options(d)})),
    "swap": ("swap", True, lambda d: ((_int(d.get("party_slot"), 1, 6), _int(d.get("box_slot"), 1)), {})),
    "withdraw": ("withdraw", True, lambda d: ((_int(d.get("box_slot"), 1),), {})),
    "deposit": ("deposit", True, lambda d: ((_int(d.get("party_slot"), 1, 6),), {})),
    "reorder": ("reorder", True, lambda d: ((_int(d.get("a"), 1, 6), _int(d.get("b"), 1, 6)), {})),
    "set_level": ("set", False, lambda d: ((_level(d.get("level")),), {"slot": str(_int(d.get("slot"), 1, 6))})),
    "nickname": ("nickname", True, lambda d: ((), {"args": _nickname_args(d)})),
    "lower_evs": ("lowerevs", True, lambda d: ((), {"args": _lower_evs_args(d)})),
    "lower_iv": ("loweriv", True, lambda d: ((), {"args": f"{_stat(d.get('stat'))} {_int(d.get('value'), 0, 31)} "
                                                           f"{_int(d.get('slot'), 1, 6)}"})),
}


def _stat(value):
    if value not in STAT_WORDS:
        raise ValueError("bad stat")
    return value


def _lower_evs_args(d):
    """`!lowerevs speed 20 3` / `!lowerevs speed all 3` / `!lowerevs all 3` (no stat: every EV)."""
    slot = _int(d.get("slot"), 1, 6)
    if not d.get("stat"):
        return f"all {slot}"
    amount = d.get("amount")
    return f"{_stat(d.get('stat'))} {_int(amount, 1, 252) if amount not in (None, '') else 'all'} {slot}"


def _use_options(d):
    slot = str(_int(d.get("slot"), 1, 6))
    stat = d.get("stat")
    if stat:
        if stat not in STAT_WORDS:
            raise ValueError("bad stat")
        return f"{stat} {slot}"
    return slot


def _level(value):
    if str(value).lower() == "off":
        return "off"
    return str(_int(value, 1, 100))


def _nickname_args(d):
    name = str(d.get("name") or "").strip()
    if not name or len(name) > 40 or "\n" in name:
        raise ValueError("bad name")
    if d.get("box_slot"):
        return f"box {_int(d.get('box_slot'), 1)} {name}"
    return f"{_int(d.get('slot'), 1, 6)} {name}"


async def run_action(user_id, action, data, lang):
    """Runs one action for `user_id`. Returns (status, messages) with the messages in `lang`."""
    if action not in ACTIONS:
        return 400, ["Unknown action."]
    command_name, needs_free, build = ACTIONS[action]
    try:
        args, kwargs = build(data or {})
    except ValueError:
        return 400, [tr("That doesn't look right. Check the values and try again.", lang)]
    if needs_free and busy(user_id):
        return 409, [tr("Finish your current battle or trade first!", lang)]
    command = bot.get_command(command_name)
    if command is None:
        return 500, ["Command missing."]
    ctx = CapturedCtx(user_id, trainer_name(user_id))
    await command.callback(ctx, *args, **kwargs)
    return 200, [tr(reply, lang) for reply in ctx.replies] or [tr("Done!", lang)]


async def claim_daily_reward(user_id, lang):
    """The daily coins (the legendary it brings is fought from Discord with !daily, until battles come to the
    Activity)."""
    from pokebot.cmds.daily import DAILY_COINS, DAILY_COOLDOWN, claim_daily, daily_row
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            return 400, [tr("You are not registered yet. Use `!register` first.", lang)]
    legend = claim_daily(user_id)
    row = daily_row(user_id)
    again = int(row["last_claim"] + DAILY_COOLDOWN)
    if legend is None:
        return 200, [tr(f"You already claimed your daily reward. Come back <t:{again}:R>.", lang)]
    return 200, [tr(f"Daily reward: **{DAILY_COINS:,} coins**! A legendary appeared just for you: fight it with "
                    "`!daily` in Discord.", lang)]


async def claim_vote_reward(user_id, lang):
    """The vote reward when the player voted on top.gg; otherwise where to vote."""
    from pokebot.cmds.vote import claim, vote_url
    text, _ = await claim(user_id)
    if text is None:                                     # not voted yet
        return 200, [tr("Vote for the bot on top.gg first, then claim your reward here.", lang), vote_url()]
    return 200, [tr(text, lang)]


def daily_status(user_id):
    from pokebot.cmds.daily import DAILY_COOLDOWN, daily_row
    row = daily_row(user_id)
    return int(row["last_claim"] + DAILY_COOLDOWN) if row and row["last_claim"] else 0
