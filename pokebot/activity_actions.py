"""Phase 2 of the Activity: the things a trainer can do from it (buy, equip, use items, move Pokemon, !set, nicknames,
daily reward, vote reward, lowering EVs / IVs; phase 4: moves, evolving, forms, releasing, Exp. Share, language,
registering and the starter).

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
        self.views = []                      # buttons a command offers (e.g. !release's confirmation)

    async def send(self, content=None, embed=None, view=None, **kw):
        if view is not None:
            self.views.append(view)
        if content:
            self.replies.append(str(content))
        if embed is not None:                 # kept in pieces, so each one is translated on its own (like in Discord)
            parts = [(getattr(embed, "title", None),), (getattr(embed, "description", None),)]
            parts += [(f.name, f.value) for f in getattr(embed, "fields", [])]
            self.replies.append(EmbedText(p for p in parts if p[0]))
        return _Message()

    def typing(self):
        return _Typing()


class EmbedText(tuple):
    """An embed a command sent: (title,), (description,), (field name, field value)..."""


def render(reply, lang):
    """One reply in `lang`: plain text, or an embed's pieces translated one by one."""
    if isinstance(reply, EmbedText):
        return "\n".join(tr(p[0], lang) if len(p) == 1 else f"{tr(p[0], lang)}: {tr(p[1], lang)}" for p in reply)
    return tr(reply, lang)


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


def busy_for(user_id, boxed):
    """Busy for a change to a Pokemon: a battle only holds the party, so a boxed one can change mid-battle (a trade
    still blocks everything: it may be the Pokemon on offer)."""
    return user_id in TRADES or (not boxed and user_id in ACTIVE_BATTLES)


# actions that only touch the Pokemon they name: with a box target they work during a battle
BOX_SAFE = {"hold", "unhold", "use", "nickname", "lower_evs", "set_evs", "evolve", "form", "learn", "swap_moves"}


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
    "hold": ("hold", True, lambda d: ((_slug(d.get("item")),), {"slot": _target(d)})),
    "unhold": ("unhold", True, lambda d: ((), {"slot": f"box {_int(d.get('box_slot'), 1)}" if d.get("box_slot")
                                                     else "box all" if d.get("box_all") else str(_int(d.get("slot"), 1, 6))})),
    "use": ("use", True, lambda d: ((_slug(d.get("item")),), {"options": _use_options(d)})),
    "swap": ("swap", True, lambda d: ((_int(d.get("party_slot"), 1, 6), _int(d.get("box_slot"), 1)), {})),
    "withdraw": ("withdraw", True, lambda d: ((_int(d.get("box_slot"), 1),), {})),
    "deposit": ("deposit", True, lambda d: ((_int(d.get("party_slot"), 1, 6),), {})),
    "reorder": ("reorder", True, lambda d: ((_int(d.get("a"), 1, 6), _int(d.get("b"), 1, 6)), {})),
    "swap_moves": ("swapmoves", True, lambda d: ((_int(d.get("a"), 1, 4), _int(d.get("b"), 1, 4)), {"slot": _target(d)})),
    "set_level": ("set", False, lambda d: ((_level(d.get("level")),), {"slot": str(_int(d.get("slot"), 1, 6))})),
    "nickname": ("nickname", True, lambda d: ((), {"args": _nickname_args(d)})),
    "lower_evs": ("lowerevs", True, lambda d: ((), {"args": _lower_evs_args(d)})),
    "set_evs": ("setevs", True, lambda d: ((), {"args": f"{_stat(d.get('stat'))} {_int(d.get('value'), 0, 252)} "
                                                         f"{_target(d)}"})),
    "learn": ("learn", True, lambda d: ((_slug(d.get("move")), _slug(d.get("forget")) if d.get("forget") else None),
                                        {"slot": _target(d)})),
    "evolve": ("evolve", True, lambda d: ((), {"args": (f"{_slug(d.get('target'))} " if d.get("target") else "")
                                                     + (f"box {_int(d.get('box_slot'), 1)}" if d.get("box_slot")
                                                        else str(_int(d.get("slot"), 1, 6)))})),
    "form": ("form", True, lambda d: ((), {"args": f"{_slug(d.get('form'))} "
                                                   + (f"box {_int(d.get('box_slot'), 1)}" if d.get("box_slot")
                                                      else str(_int(d.get("slot"), 1, 6)))})),
    "expshare": ("expshare", False, lambda d: (("on" if d.get("on") else "off",), {})),
    "alerts": ("alerts", False, lambda d: ((_choice(d.get("kind"), ("legendary", "boss", "daily", "rematch", "raid", "friends", "all")),
                                            "on" if d.get("on") else "off"), {})),
    "language": ("language", False, lambda d: ((_choice(d.get("lang"), ("es", "en", "auto")),), {})),
    "starter": ("starter", False, lambda d: ((), {"starter_name": _slug(d.get("starter"))})),
    "offer": ("offer", False, lambda d: ((), {"pokemon_ref": f"box {_int(d.get('box_slot'), 1)}" if d.get("box_slot")
                                                              else str(_int(d.get("slot"), 1, 6))})),
    "lower_iv": ("loweriv", True, lambda d: ((), {"args": f"{_stat(d.get('stat'))} {_int(d.get('value'), 0, 31)} "
                                                           f"{_int(d.get('slot'), 1, 6)}"})),
}


def _choice(value, allowed):
    if value not in allowed:
        raise ValueError("bad choice")
    return value


def _stat(value):
    if value not in STAT_WORDS:
        raise ValueError("bad stat")
    return value


def _lower_evs_args(d):
    """`!lowerevs speed 20 3` / `!lowerevs speed all 3` / `!lowerevs all 3` (no stat: every EV)."""
    slot = _target(d)                                  # a party slot or "box N"
    if not d.get("stat"):
        return f"all {slot}"
    amount = d.get("amount")
    return f"{_stat(d.get('stat'))} {_int(amount, 1, 252) if amount not in (None, '') else 'all'} {slot}"


def _target(d):
    """A party slot ("3") or a box slot ("box 12")."""
    return f"box {_int(d.get('box_slot'), 1)}" if d.get("box_slot") else str(_int(d.get("slot"), 1, 6))


def _use_options(d):
    slot = _target(d)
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


async def run_action(user_id, action, data, lang, name=None, extra=None):
    """Runs one action for `user_id`. Returns (status, messages) with the messages in `lang`. `extra` (a dict), when
    given, receives "choices": the options a command asks the player to pick from (e.g. !evolve's evolutions)."""
    if action not in ACTIONS:
        return 400, ["Unknown action."]
    command_name, needs_free, build = ACTIONS[action]
    try:
        args, kwargs = build(data or {})
    except ValueError:
        return 400, [tr("That doesn't look right. Check the values and try again.", lang)]
    boxed = action in BOX_SAFE and bool((data or {}).get("box_slot") or (data or {}).get("box_all"))
    if needs_free and busy_for(user_id, boxed):
        return 409, [tr("Finish your current battle or trade first!", lang)]
    command = bot.get_command(command_name)
    if command is None:
        return 500, ["Command missing."]
    ctx = CapturedCtx(user_id, name or trainer_name(user_id))
    await command.callback(ctx, *args, **kwargs)
    if extra is not None and getattr(ctx, "choices", None):
        extra["choices"] = ctx.choices
    return 200, [render(reply, lang) for reply in ctx.replies] or [tr("Done!", lang)]


NAME_MIN, NAME_MAX = 3, 20


def name_problem(name, user_id=None):
    """Why this trainer name can't be used, or None: 3-20 letters, numbers, spaces and . _ -, and nobody else's
    (trainers or ranked bots, any capitalization)."""
    import re
    if not name or not NAME_MIN <= len(name) <= NAME_MAX:
        return f"Your name must be {NAME_MIN} to {NAME_MAX} characters long."
    if not re.fullmatch(r"[\w .\-]+", name) or name.strip(" .-_") == "":
        return "Use only letters, numbers, spaces and . _ - in your name."
    with db() as conn:
        taken = conn.execute("SELECT 1 FROM trainers WHERE LOWER(name) = LOWER(?) AND user_id != ?",
                             (name, user_id or 0)).fetchone()
    return "That name is already taken. Try another one." if taken else None


RENAME_EVERY = 30 * 86400          # a trainer can change their name once every 30 days


def rename_ready_at(user_id):
    """When this trainer may change their name again (0: now). Kept in user_settings, so point zero doesn't reset it."""
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'renamed_at'", (user_id,)).fetchone()
    try:
        return int(row["value"]) + RENAME_EVERY if row else 0
    except (TypeError, ValueError):
        return 0


def rename(user_id, new_name, lang, now=None):
    """Changes the trainer's name (once every RENAME_EVERY)."""
    import time as _t
    now = int(now or _t.time())
    with db() as conn:
        row = conn.execute("SELECT name FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return 400, [tr("You are not registered yet.", lang)]
    new_name = " ".join(str(new_name or "").split())
    if new_name == row["name"]:
        return 400, [tr("That's already your name.", lang)]
    ready = rename_ready_at(user_id)
    if ready > now:
        return 400, [tr(f"You can change your name again in {max(1, (ready - now + 86399) // 86400)} day(s).", lang)]
    problem = name_problem(new_name, user_id)
    if problem:
        return 400, [tr(problem, lang)]
    with db() as conn:
        conn.execute("UPDATE trainers SET name = ? WHERE user_id = ?", (new_name, user_id))
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'renamed_at', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, str(now)))
    from pokebot.verify import renamed
    renamed(user_id, new_name)                       # the official Discord's nickname follows (verify.py)
    return 200, [tr(f"Your name is now {new_name}!", lang)]


async def register(user_id, name, lang, chosen=None):
    """!register with the name the player chose (or their Discord / Google name)."""
    if chosen is not None:
        chosen = " ".join(str(chosen).split())
        problem = name_problem(chosen, user_id)
        if problem:
            return 400, [tr(problem, lang)]
        name = chosen
    ctx = CapturedCtx(user_id, name or "Trainer")
    await bot.get_command("register").callback(ctx)
    return 200, [render(reply, lang) for reply in ctx.replies]


class _Press:
    """A button press on a view a command offered (the Activity already asked the player to confirm)."""

    def __init__(self, user_id):
        self.user = _User(user_id, "")
        self.replies = []
        self.response = self

    def is_done(self):
        return False

    async def defer(self, **_):
        pass

    async def edit_message(self, content=None, **_):
        if content:
            self.replies.append(str(content))

    async def send_message(self, content=None, **_):
        if content:
            self.replies.append(str(content))


async def release(user_id, data, lang):
    """!release of one Pokemon, confirmed: the Activity asks first (its own dialog), then the command's own Release
    button is pressed, so every check of the command still applies."""
    try:
        if data.get("box_slot"):
            where, slot = "box", _int(data.get("box_slot"), 1)
        else:
            where, slot = "party", _int(data.get("slot"), 1, 6)
    except ValueError:
        return 400, [tr("That doesn't look right. Check the values and try again.", lang)]
    if busy_for(user_id, where == "box"):
        return 409, [tr("Finish your current battle or trade first!", lang)]
    ctx = CapturedCtx(user_id, trainer_name(user_id))
    await bot.get_command("release").callback(ctx, where, slots=str(slot))
    if not ctx.views:                                   # refused (empty slot, last party Pokemon...)
        return 200, [render(reply, lang) for reply in ctx.replies]
    view = ctx.views[-1]
    yes = next((b for b in view.children if getattr(getattr(b, "style", None), "name", "") == "danger"), None)
    press = _Press(user_id)
    await yes.callback(press)
    return 200, [tr(reply, lang) for reply in press.replies] or [tr("Done!", lang)]


RELEASE_MANY_MAX = 300


def release_many(user_id, data, lang):
    """The Box's mass release: boxed Pokemon by id, confirmed in the page. All or nothing: favorites, fused ones, ones in a
    saved team (teams.py) or any that isn't in the box any more cancel it. Held items go back to the bag."""
    from pokebot.items import add_item
    from pokebot.teams import team_ids
    try:
        ids = list(dict.fromkeys(int(i) for i in (data.get("ids") or [])))
    except (TypeError, ValueError):
        return 400, [tr("That doesn't look right. Check the values and try again.", lang)]
    if not ids:
        return 400, [tr("Pick the Pokemon to release.", lang)]
    if len(ids) > RELEASE_MANY_MAX:
        return 400, [tr("You can release at most {0} Pokemon at once.", lang).format(RELEASE_MANY_MAX)]
    if busy_for(user_id, True):                 # (boxed ones only)
        return 409, [tr("Finish your current battle or trade first!", lang)]
    marks = ",".join("?" * len(ids))
    with db() as conn:
        rows = conn.execute(f"SELECT id, held_item, favorite, fused_with, no_breed FROM pokedex WHERE user_id = ? AND id IN ({marks}) "
                            "AND box_slot IS NOT NULL", (user_id, *ids)).fetchall()
        if len(rows) != len(ids):
            return 409, [tr("Something changed in your box: nothing was released. Try again.", lang)]
        if any(r["no_breed"] for r in rows):
            return 400, [tr("Reward Pokemon 🎁 can't be released: nothing was released.", lang)]
        if any(r["favorite"] for r in rows):
            return 400, [tr("Favorites can't be released (unmark the ♥ first): nothing was released.", lang)]
        if any(r["fused_with"] for r in rows):
            return 400, [tr("A fused Pokemon can't be released: unfuse it first. Nothing was released.", lang)]
        if team_ids(conn, user_id) & set(ids):
            return 400, [tr("Pokemon in a saved team can't be released: nothing was released.", lang)]
        for r in rows:
            if r["held_item"]:
                add_item(conn, user_id, r["held_item"], 1)
        conn.execute(f"DELETE FROM pokedex WHERE user_id = ? AND id IN ({marks})", (user_id, *ids))
    return 200, [tr("You released {0} Pokemon. Bye-bye!", lang).format(len(ids))]


async def claim_daily_reward(user_id, lang):
    """The daily reward: coins, Poke Balls and an item roll (cmds/daily.py)."""
    from pokebot.cmds.daily import daily_text
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            return 400, [tr("You are not registered yet: open Quintetmon (Play) to start.", lang)]
    return 200, [tr(line, lang) for line in daily_text(user_id).split("\n")]


async def claim_vote_reward(user_id, lang):
    """The vote reward when the player voted on top.gg; otherwise where to vote."""
    from pokebot.cmds.vote import claim, vote_url
    text, _ = await claim(user_id)
    if text is None:                                     # not voted yet
        return 200, [tr("Vote for the bot on top.gg first, then claim your reward here.", lang), vote_url()]
    return 200, [tr(line, lang) for line in text.split("\n")]


def take_daily_spin(user_id):
    from pokebot.cmds.daily import LAST_SPIN
    return LAST_SPIN.pop(user_id, None) or []


def take_vote_spins(user_id):
    """The items the last vote claim spun (the roulette's own spin, then the streak pack's), once."""
    from pokebot.cmds.vote import LAST_SPINS
    return LAST_SPINS.pop(user_id, [])


def vote_status(user_id):
    """The Missions tab's vote card: when the next vote can be claimed, the streak and its next bonus."""
    from pokebot.cmds.vote import VOTE_COOLDOWN, last_claim, next_bonus_day, streak_bonus_kind, streak_of, vote_url
    st = streak_of(user_id)
    prev = last_claim(user_id)
    nxt = next_bonus_day(st["streak"])
    return {"next": int(prev + VOTE_COOLDOWN) if prev else 0, "streak": st["streak"], "best": st["best"],
            "bonus_day": nxt, "bonus_kind": streak_bonus_kind(nxt), "url": vote_url()}


def daily_streak_status(user_id):
    from pokebot.cmds.daily import daily_pack_size, daily_streak_of, next_daily_pack
    st = daily_streak_of(user_id)
    nxt = next_daily_pack(st["streak"])
    return {"streak": st["streak"], "best": st["best"], "pack_day": nxt, "pack": daily_pack_size(nxt)}


def daily_status(user_id):
    from pokebot.cmds.daily import DAILY_COOLDOWN, daily_row
    row = daily_row(user_id)
    return int(row["last_claim"] + DAILY_COOLDOWN) if row and row["last_claim"] else 0
