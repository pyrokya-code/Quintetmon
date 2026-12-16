"""The developer panel in the Activity: the dev commands (`!devhelp`) as forms, only for config.DEV_IDS.

The tab only shows for a developer, and every request is checked again here: nobody else can run them, whatever they
send. Each command runs its own function (the same one `!devmon`, `!spawnboss`... run) with a stand-in context, so its
rules and messages are the command's own. "Player" picks the trainer a command acts on (by name or user id; empty =
yourself), the way a @mention does in Discord. `!devbattle` / `!testgym` open as normal battle screens (activity_play).
There is no console: every command the Activity can use has its own form (panel_data() fills its lists).
"""

from __future__ import annotations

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
    "devmission": ("devmission", True, False, "<kind> [amount]"),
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
    "abuselog": ("abuselog", False, False, "[count]"),
    "announce": ("announce", False, False, "here|<channel id>|off|test / <kind> on|off"),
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


def panel_data():
    """What the panel's forms offer: the gift presets, the world bosses and the trainers (most recently seen first)."""
    from pokebot.bosses import BOSSES
    from pokebot.custom.content import GIFTS
    with db() as conn:
        names = [r["name"] for r in conn.execute("SELECT name FROM trainers WHERE name IS NOT NULL "
                                                 "ORDER BY COALESCE(last_seen, 0) DESC LIMIT 300")]
    return {"commands": commands_json(), "presets": list(GIFTS),
            "bosses": [{"key": k, "name": b["name"]} for k, b in BOSSES.items()], "trainers": names}
