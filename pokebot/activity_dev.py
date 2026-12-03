"""The developer panel in the Activity: the dev commands (`!devhelp`) with buttons, only for config.DEV_IDS.

The tab only shows for a developer, and every request is checked again here: nobody else can run them, whatever they
send. Each command runs its own function (the same one `!devmon`, `!spawnboss`... run) with a stand-in context, so its
rules and messages are the command's own. "Player" picks the trainer a command acts on (by name or user id; empty =
yourself), the way a @mention does in Discord. `!devbattle` opens as a normal battle screen (activity_play).

The console (console()) takes a whole command line, like typing it in Discord: `!players 2`, `!devcoins 500 @Ana`,
`!give @"Ash K" zuper-ampharos`. `@name` (or `@id`) stands for a @mention. Any developer command runs, except the ones
that open a battle screen (their buttons are above it).
"""

from __future__ import annotations

import shlex

from pokebot.activity_actions import CapturedCtx, _User, render
from pokebot.bot import bot
from pokebot.config import DEV_IDS
from pokebot.database import db

# key -> (command, takes a player, needs confirming, what the arguments are)
COMMANDS = {
    "devmon": ("devmon", True, False, "<pokemon> [level] [item] [shiny] [nature] [ivs:31] [evs:252/0/0/0/4/252] [ability:<name>] [tera:<type>] [moves...]"),
    "devitem": ("devitem", True, False, "<item> [amount]"),
    "devcoins": ("devcoins", True, False, "<amount>"),
    "devquintetos": ("devquintetos", True, False, "<amount>"),
    "devlevel": ("devlevel", True, False, "<party slot> <level>"),
    "give": ("give", True, False, "<preset>"),
    "spawnboss": ("spawnboss", False, False, "[boss key] / end"),
    "spawnraid": ("spawnraid", False, True, "[stars]"),
    "testraid": ("testraid", False, False, "[stars]"),
    "resetboss": ("resetboss", True, False, ""),
    "spawnlegend": ("spawnlegend", True, False, ""),
    "devrank": ("devrank", True, False, "<rating>"),
    "rankreset": ("rankreset", False, True, ""),
    "status": ("status", False, False, ""),
    "battles": ("battles", False, False, "[cancel <n>]"),
    "players": ("players", False, False, "[page | name]"),
    "reload": ("reload", False, True, "[force]"),
    "backup": ("backup", False, False, ""),
    "appcheck": ("appcheck", False, False, ""),
}


def is_dev(user_id):
    return user_id in DEV_IDS


def find_player(text):
    """(user id, name) of the trainer named / numbered `text`, or None."""
    text = (text or "").strip()
    if not text:
        return None
    with db() as conn:
        if text.isdigit():
            row = conn.execute("SELECT user_id, name FROM trainers WHERE user_id = ?", (int(text),)).fetchone()
            return (int(text), row["name"] if row else text)
        row = conn.execute("SELECT user_id, name FROM trainers WHERE LOWER(name) = LOWER(?) LIMIT 1", (text,)).fetchone()
    return (row["user_id"], row["name"]) if row else None


def commands_json():
    return [{"key": k, "player": player, "confirm": confirm, "args": args} for k, (_, player, confirm, args) in COMMANDS.items()]


async def run(user_id, name, key, args_text, player_text, lang):
    """Runs one dev command. Returns (status, messages)."""
    if not is_dev(user_id):
        return 403, ["Developers only."]
    if key not in COMMANDS:
        return 400, ["Unknown command."]
    command_name, takes_player, _confirm, _ = COMMANDS[key]
    ctx = CapturedCtx(user_id, name)
    target = None
    if takes_player and (player_text or "").strip():
        found = find_player(player_text)
        if found is None:
            return 404, [f"No trainer called **{player_text}**."]
        target = _User(*found)
        ctx.message.mentions = [target]                   # what a @mention does in Discord
    args = (args_text or "").split()[:12]
    if key == "rankreset":                                # confirmed in the panel already
        from pokebot.cmds.dev import wipe_ranked
        return 200, [wipe_ranked()]
    command = bot.get_command(command_name)
    if command is None:
        return 500, ["Command missing."]
    if key == "give":
        await command.callback(ctx, target or ctx.author, args[0] if args else None)
    else:
        await command.callback(ctx, *args)
    return 200, [render(reply, lang) for reply in ctx.replies] or ["Done!"]


CONSOLE_EXTRA = {"give", "spawnboss"}                 # dev-only commands defined outside cmds/dev.py
CONSOLE_BLOCKED = {"devbattle", "testgym"}            # they open a battle screen: the panel's own buttons do that
CONSOLE_MAX = 300


def console_names():
    from pokebot.cmds.dev import DEV_NAMES
    return sorted((DEV_NAMES | CONSOLE_EXTRA) - CONSOLE_BLOCKED)


async def console(user_id, name, line, lang):
    """Runs one typed command line. Returns (status, messages)."""
    if not is_dev(user_id):
        return 403, ["Developers only."]
    line = (line or "").strip()[:CONSOLE_MAX]
    try:
        words = shlex.split(line)
    except ValueError:                                  # an unclosed quote
        words = line.split()
    if not words:
        return 400, ["Type a command, e.g. `!players` or `help`."]
    word = words[0].lstrip("!/").lower()
    if word in ("help", "?", "commands"):
        word = "devhelp"
    if word in CONSOLE_BLOCKED:
        return 400, [f"`!{word}` opens a battle: use its button below."]
    command = bot.get_command(word)
    if command is None or word not in console_names():
        return 404, [f"Unknown dev command `{word}`. Type `help` for the list."]
    ctx = CapturedCtx(user_id, name)
    args, mentions = [], []
    for w in words[1:13]:
        if w.startswith("@") and len(w) > 1:
            found = find_player(w[1:])
            if found is None:
                return 404, [f"No trainer called **{w[1:]}**."]
            mentions.append(_User(*found))
        else:
            args.append(w)
    ctx.message.mentions = mentions                     # what @mentions do in Discord
    try:
        if word == "rankreset":                         # (it asks with a button in Discord; the console asked already)
            from pokebot.cmds.dev import wipe_ranked
            return 200, [wipe_ranked()]
        if word == "give":
            await command.callback(ctx, mentions[0] if mentions else ctx.author, args[0] if args else None)
        else:
            await command.callback(ctx, *args)
    except TypeError:
        return 400, [f"That doesn't fit `!{word}`. Type `help` for its usage."]
    except Exception as e:
        from pokebot.config import LOGGER
        LOGGER.error("Dev console: %s failed", line, exc_info=e)
        return 500, [f"`!{word}` failed: `{type(e).__name__}: {str(e)[:200]}`"]
    return 200, [render(reply, lang) for reply in ctx.replies] or ["Done!"]
