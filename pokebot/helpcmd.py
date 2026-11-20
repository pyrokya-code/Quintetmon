"""Custom !help / !ayuda: one embed per ~20 commands, grouped by category, with every description shown in full.

Spanish readers (see pokebot/i18n.py) get the Spanish descriptions and see each command under its Spanish alias
(`!caja` instead of `!box`), both in the list and in the examples inside the descriptions."""
from __future__ import annotations

import re

import discord
from discord.ext import commands

from pokebot.i18n import current_lang, tr
from pokebot.locales.aliases_es import COMMAND_ALIASES

# category -> command names, in display order
CATEGORIES = (
    ("Getting started", ("register", "starter", "profile", "language", "expshare", "help")),
    ("Your Pokemon", ("party", "box", "info", "infobox", "swap", "reorder", "deposit", "withdraw", "release", "nickname", "set")),
    ("Moves & growth", ("moves", "learn", "swapmoves", "evolve", "evs", "lowerevs", "use", "loweriv", "form", "pokedex", "search", "ability")),
    ("Shop & items", ("shop", "buy", "bag", "hold", "unhold")),
    ("Wild battles", ("battle", "explore", "legendary", "boss", "evtower")),
    ("Trainers", ("challenge", "trade", "offer", "canceltrade")),
    ("Ranked", ("ranked", "rank", "leaderboard")),
    ("Rewards", ("daily", "vote", "alerts")),
    ("Gyms", ("gym", "badges")),
    ("Server admin", ("legendchannel",)),
)

# what each command does - written out in full so nothing ever gets cut off
SHORT = {
    "register": "Create your trainer profile.",
    "starter": "Pick your starter Pokemon, e.g. `!starter bulbasaur`. Run it with no name to see the choices.",
    "profile": "Your trainer card: coins, Pokemon caught and trainer battle record.",
    "help": "Shows this list. `!help <command>` explains one command in detail.",
    "party": "Shows your party (slots 1-6).",
    "box": "Browse your Storage Box: `!box [page] [filters] [sort:order]`. Filters: species names or `#dex` numbers (comma separated), `-name` to exclude, `shiny`, `legendary`, `item` / `noitem` / `item:leftovers` (held items). Orders: `level`, `dex`, `name`, `nature`, `ability`, `iv`, `ev`, `shiny`, `item`, `recent` (`:asc` / `:desc` flips it) - e.g. `!box shiny`, `!box item:orb` or `!box sort:level`.",
    "info": "Summary card of a party Pokemon: `!info [slot 1-6]`.",
    "infobox": "Summary card of a boxed Pokemon: `!infobox <box slot>`.",
    "swap": "Swap a party Pokemon with a boxed one: `!swap <party slot> <box slot>`.",
    "reorder": "Swap two party slots (slot 1 is your lead): `!reorder 1 3`.",
    "deposit": "Send a party Pokemon to the Storage Box: `!deposit <party slot>`.",
    "withdraw": "Take a boxed Pokemon into your party: `!withdraw <box slot>`.",
    "nickname": "Name one of your Pokemon: `!nickname <party slot> <nickname>` or `!nickname box <box slot> <nickname>`. `reset` removes it.",
    "release": "Release Pokemon for good: `!release party 3` or `!release box 5 8 12` (max 10 at once).",
    "moves": "Learnable moves of a party Pokemon, optionally filtered: `!moves [party slot] [physical/special/status]`.",
    "learn": "Teach a move: `!learn <new move> [move to replace] [party slot]`.",
    "evolve": "Evolve a Pokemon that meets its requirements: `!evolve [party slot]`. If it can take several evolutions, pick one: `!evolve <name> [party slot]`.",
    "evs": "Shows the EV spread of a party Pokemon: `!evs [party slot]`.",
    "lowerevs": "Remove EVs for free: `!lowerevs speed`, `!lowerevs attack 20 3` or `!lowerevs all`.",
    "use": "Use a training item: `!use adamant-mint 2`, `!use ability-capsule`, `!use ability-patch`, `!use silver-bottle-cap speed`, `!use gold-bottle-cap`, `!use fire-tera-shard 2`.",
    "loweriv": "Lower one IV of a Pokemon (never raise it): `!loweriv speed 0` or `!loweriv attack 10 3`.",
    "form": "Change a Pokemon's form for free: `!form heat`, `!form therian 2`, `!form normal`. Kyurem, Calyrex and Necrozma fuse with Zekrom / Reshiram, Glastrier / Spectrier and Solgaleo / Lunala, which you must own.",
    "pokedex": "Your PokeDex: Pokemon caught, unique species and your 10 latest catches.",
    "search": "Look up any Pokemon (name or number): types, base stats, abilities, capture rate.",
    "ability": "What an ability does, custom ones included: `!ability static`.",
    "set": "Battle at a lower level: `!set 50 2` makes party slot 2 fight at Lv.50 (only below its real level). `!set off 2` undoes it. It keeps its real level and gains no EXP while set.",
    "shop": "Browse the PokeMart: `!shop` or `!shop <ball/held/evolution/training/mega>`.",
    "buy": "Buy an item: `!buy leftovers` or `!buy adamant mint`.",
    "bag": "Your item inventory, grouped by category.",
    "hold": "Give a party Pokemon a held item: `!hold leftovers` or `!hold leftovers 3`.",
    "swapmoves": "Change the order of a Pokemon's moves (their buttons in battle): `!swapmoves 1 3 [party slot]`.",
    "unhold": "Take a held item back into your bag: `!unhold [party slot]`, or from stored Pokemon: `!unhold box 5`, `!unhold box 3 7 12` or `!unhold box all`.",
    "battle": "Fight a wild Pokemon anywhere in the Wild Area. Its level stays near your party's average.",
    "explore": "Wild battle with Pokemon of one type only: `!explore fire` or `!explore water 2`.",
    "evtower": "EV Tower: faint six level 1 dummies that give 3 EVs each. `!evtower` lists the towers, `!evtower speed [party slot]` starts one.",
    "language": "Choose the bot's language: `!language es` or `!language en` (`!language auto` follows your Discord language).",
    "expshare": "Exp. Share: `!expshare on` / `!expshare off`. While on, the rest of your party gets the same EXP after a win.",
    "legendary": "Your own legendary for now (a new one comes regularly) - one fight only: `!legendary [party slot]`.",
    "challenge": "Challenge another trainer to a 6v6 battle, played in your DMs (each one sees it from their side): `!challenge @friend`.",
    "trade": "Start a trade: `!trade @friend`, then both use `!offer` and confirm.",
    "offer": "Choose the Pokemon you put up in your open trade: `!offer 2` or `!offer box 5`.",
    "canceltrade": "Cancel your open trade.",
    "ranked": "Join the global ranked queue: a trainer with a similar rating, from any server. Level 100, species clause, only your rating is at stake. `!ranked leave` leaves it.",
    "rank": "Your ranked rating, tier and record this season (or another trainer's): `!rank @friend`.",
    "leaderboard": "This season's top ranked trainers, from every server.",
    "boss": "The world boss: a level 100 trainer that shows up for a while every so often; one try each with `!boss` for coins and a rare item.",
    "gym": "The gym leaders: `!gym` lists them, `!gym brock` challenges one. The first win gives its badge and 10,000 coins; then a daily rematch against a legendary team gives coins and special items. Level 100 battles (`!set` lowers yours).",
    "badges": "Your gym badges. Each one lets wild Pokemon reach higher levels and makes rare Pokemon appear more often.",
    "daily": "Every 24 hours: 10,000 coins and a legendary of your own to fight. `!daily 2` sends party slot 2 first.",
    "alerts": "DM alerts you switch on: `!alerts legendary on`, `!alerts boss on`, `!alerts daily on` (or `all off`).",
    "vote": "Vote for the bot on top.gg every 12 hours: 10,000 coins and a random Mint each time.",
    "legendchannel": "Admin: announce each new legendary window in a channel: `!legendchannel #channel` or `!legendchannel off`.",
}

EMBED_BUDGET = 5500        # Discord caps an embed at 6000 characters in total
FIELD_LIMIT = 1000         # ... and a field value at 1024

# Help-screen wording that differs from a straight sentence translation (the rest goes through i18n.tr)
ES = {
    "title": "Pokémon Bot - comandos",
    "title_cont": "Pokémon Bot - comandos (cont.)",
    "intro": "Usa `{p}ayuda <comando>` para ver los detalles de un comando, p. ej. `{p}ayuda liberar`. "
             "Todos los comandos funcionan también con `/` (`/caja`, `/equipo`...).",
    "intro_en": "Use `{p}help <command>` for details on one command, e.g. `{p}help release`. "
                "Every command also works as a slash command (`/box`, `/party`...).",
    "details": "Detalles",
    "aliases": "Otros nombres",
    "footer": "<obligatorio>  [opcional]",
    "not_found": 'No existe ningún comando llamado "{0}".',
    "see_all": "{0} Usa `{1}ayuda` para ver todos los comandos.",
}


def spanish(lang=None):
    return (lang or current_lang()) == "es"


def display_name(command, lang=None):
    """The name a reader should type: the first registered Spanish alias for Spanish readers, else the English name."""
    if spanish(lang):
        for alias in COMMAND_ALIASES.get(command.name, ()):
            if alias == command.name or alias in command.aliases:     # only names that really work (no clashes)
                return alias
    return command.name


def _localize_commands(text, bot, prefix):
    """`!box shiny` -> `!caja shiny`: swaps every `<prefix><english command>` for its Spanish alias."""
    def swap(match):
        command = bot.get_command(match.group(1).lower())
        if command is None or command.name != match.group(1).lower():
            return match.group(0)
        return prefix + display_name(command, "es")
    return re.sub(re.escape(prefix) + r"([A-Za-z]+)\b", swap, text)


def short_text(command, bot=None, prefix="!", lang=None):
    text = SHORT.get(command.name) or (command.help or "").strip().split("\n")[0] or "No description yet."
    if spanish(lang):
        text = tr(text, "es")
        if bot is not None:
            text = _localize_commands(text, bot, prefix)
    return text


class PokeHelp(commands.HelpCommand):
    def __init__(self):
        super().__init__(command_attrs={"help": SHORT["help"], "aliases": ["commands"]})

    @property
    def prefix(self):
        return self.context.clean_prefix

    def get_destination(self):
        # a slash /help must answer its interaction (ctx.send does), a text !help just posts in the channel
        return self.context if getattr(self.context, "interaction", None) else super().get_destination()

    def describe(self, command):
        return short_text(command, self.context.bot, self.prefix)

    def usage(self, command):
        name = display_name(command)
        parent = command.full_parent_name
        return f"{self.prefix}{parent + ' ' if parent else ''}{name} {command.signature}".strip()

    async def send_bot_help(self, mapping):
        es = spanish()
        available = {c.name: c for c in self.context.bot.commands if not c.hidden}
        listed = {n for _, names in CATEGORIES for n in names}
        groups = [(title, [available[n] for n in names if n in available]) for title, names in CATEGORIES]
        extra = sorted(n for n in available if n not in listed)          # commands added later but not categorised yet
        if extra:
            groups.append(("Other", [available[n] for n in extra]))

        embeds, used = [], 0
        current = self.new_embed(first=True)
        for title, cmds in groups:
            if not cmds:
                continue
            if es:
                title = tr(title, "es")
            lines = [f"`{self.prefix}{display_name(c)}` - {self.describe(c)}" for c in cmds]
            chunks, buf = [], ""
            for line in lines:                                           # split by lines, never mid-sentence
                if buf and len(buf) + len(line) + 1 > FIELD_LIMIT:
                    chunks.append(buf)
                    buf = ""
                buf += ("\n" if buf else "") + line
            chunks.append(buf)
            for i, chunk in enumerate(chunks):
                name = title if i == 0 else f"{title} (cont.)"
                if used + len(chunk) + len(name) > EMBED_BUDGET:
                    embeds.append(current)
                    current, used = self.new_embed(first=False), 0
                current.add_field(name=name, value=chunk, inline=False)
                used += len(chunk) + len(name)
        embeds.append(current)
        destination = self.get_destination()
        for embed in embeds:
            await destination.send(embed=embed)

    def new_embed(self, first):
        es = spanish()
        if es:
            title = ES["title"] if first else ES["title_cont"]
        else:
            title = "Pokemon Bot - commands" if first else "Pokemon Bot - commands (cont.)"
        embed = discord.Embed(title=title, color=discord.Color.blue())
        if first:
            embed.description = (ES["intro"] if es else ES["intro_en"]).format(p=self.prefix)
        return embed

    async def send_command_help(self, command):
        es = spanish()
        short = self.describe(command)
        embed = discord.Embed(title=self.usage(command), color=discord.Color.blue(), description=short)
        docs = (command.help or "").strip()
        if es and docs:
            translated = tr(docs, "es")
            docs = _localize_commands(translated, self.context.bot, self.prefix) if translated != docs else ""
            # (docstrings without a Spanish version are skipped: the Spanish summary above already covers them)
        if docs and docs != short and docs != SHORT.get(command.name):
            embed.add_field(name=ES["details"] if es else "Details", value=docs[:FIELD_LIMIT], inline=False)
        shown = display_name(command)
        names = [command.name] + list(command.aliases)
        if es:                                                          # Spanish aliases first, English ones after
            spanish_names = [a for a in COMMAND_ALIASES.get(command.name, ()) if a == command.name or a in command.aliases]
            names = spanish_names + [n for n in names if n not in spanish_names]
        others = [n for n in names if n != shown]
        if others:
            embed.add_field(name=ES["aliases"] if es else "Aliases",
                            value=", ".join(f"`{self.prefix}{a}`" for a in others), inline=False)
        embed.set_footer(text=ES["footer"] if es else "<required>  [optional]")
        await self.get_destination().send(embed=embed)

    def command_not_found(self, string):
        if spanish():
            return ES["not_found"].format(string)
        return super().command_not_found(string)

    async def send_error_message(self, error):
        if spanish():
            await self.get_destination().send(ES["see_all"].format(error, self.prefix))
        else:
            await self.get_destination().send(f"{error} Use `{self.prefix}help` to see every command.")
