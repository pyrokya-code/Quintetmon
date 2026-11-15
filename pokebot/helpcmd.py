"""Custom !help: one embed per ~20 commands, grouped by category, with every description shown in full."""
from __future__ import annotations

import discord
from discord.ext import commands

# category -> command names, in display order
CATEGORIES = (
    ("Getting started", ("register", "starter", "profile", "language", "expshare", "help")),
    ("Your Pokemon", ("party", "box", "info", "infobox", "swap", "reorder", "deposit", "withdraw", "release", "nickname")),
    ("Moves & growth", ("moves", "learn", "evolve", "evs", "lowerevs", "use", "loweriv", "form", "pokedex", "search")),
    ("Shop & items", ("shop", "buy", "bag", "hold", "unhold")),
    ("Wild battles", ("battle", "explore", "routes", "legendary", "evtower")),
    ("Trainers", ("challenge", "trade", "offer", "canceltrade")),
    ("Server admin", ("legendchannel",)),
)

# what each command does - written out in full so nothing ever gets cut off
SHORT = {
    "register": "Create your trainer profile.",
    "starter": "Pick your starter Pokemon, e.g. `!starter bulbasaur`. Run it with no name to see the choices.",
    "profile": "Your trainer card: coins, Pokemon caught and trainer battle record.",
    "help": "Shows this list. `!help <command>` explains one command in detail.",
    "party": "Shows your party (slots 1-6).",
    "box": "Browse your Storage Box: `!box [page] [filters]`. Filters: species names or `#dex` numbers (comma separated), `-name` to exclude, `shiny`, `legendary` - e.g. `!box pikachu, eevee` or `!box shiny`.",
    "info": "Summary card of a party Pokemon: `!info [slot 1-6]`.",
    "infobox": "Summary card of a boxed Pokemon: `!infobox <box slot>`.",
    "swap": "Swap a party Pokemon with a boxed one: `!swap <party slot> <box slot>`.",
    "reorder": "Swap two party slots (slot 1 is your lead): `!reorder 1 3`.",
    "deposit": "Send a party Pokemon to the Storage Box: `!deposit <party slot>`.",
    "withdraw": "Take a boxed Pokemon into your party: `!withdraw <box slot>`.",
    "nickname": "Name one of your Pokemon: `!nickname <party slot or pokemon name> <nickname>` or `!nickname box <box slot> <nickname>`. `reset` removes it.",
    "release": "Release Pokemon for good: `!release party 3` or `!release box 5 8 12` (max 10 at once).",
    "moves": "Learnable moves of a Pokemon, optionally filtered: physical, special or status.",
    "learn": "Teach a move: `!learn <new move> [move to replace] [pokemon]`.",
    "evolve": "Evolve a Pokemon that meets its requirements: `!evolve [pokemon]`.",
    "evs": "Shows the EV spread of a party Pokemon: `!evs [pokemon]`.",
    "lowerevs": "Remove EVs for free: `!lowerevs speed`, `!lowerevs attack 20 Pikachu` or `!lowerevs all`.",
    "use": "Use a training item: `!use adamant-mint Pikachu`, `!use ability-capsule`, `!use ability-patch`, `!use silver-bottle-cap speed`, `!use gold-bottle-cap`.",
    "loweriv": "Lower one IV of a Pokemon (never raise it): `!loweriv speed 0` or `!loweriv attack 10 Pikachu`.",
    "form": "Change a Pokemon's form for free: `!form heat Rotom`, `!form therian Landorus`, `!form normal`. Kyurem, Calyrex and Necrozma fuse with Zekrom / Reshiram, Glastrier / Spectrier and Solgaleo / Lunala, which you must own.",
    "pokedex": "Your PokeDex: Pokemon caught, unique species and your 10 latest catches.",
    "search": "Look up any Pokemon (name or number): types, base stats, abilities, capture rate.",
    "shop": "Browse the PokeMart: `!shop` or `!shop <ball/held/evolution/training/mega>`.",
    "buy": "Buy an item: `!buy leftovers` or `!buy adamant mint`.",
    "bag": "Your item inventory, grouped by category.",
    "hold": "Give a party Pokemon a held item: `!hold leftovers` or `!hold leftovers 3`.",
    "unhold": "Take a Pokemon's held item back into your bag.",
    "battle": "Fight a wild Pokemon anywhere in the Wild Area. Its level stays near your party's average.",
    "explore": "Wild battle on a route with certain types only: `!explore lake` or `!explore fire Charizard`.",
    "routes": "Lists the routes you can explore.",
    "evtower": "EV Tower: faint six level 1 dummies that give 3 EVs each. `!evtower` lists the towers, `!evtower speed [lead pokemon]` starts one.",
    "language": "Choose the bot's language: `!language es` or `!language en` (`!language auto` follows your Discord language).",
    "expshare": "Exp. Share: `!expshare on` / `!expshare off`. While on, the rest of your party gets half the EXP after a win.",
    "legendary": "Your own legendary of this 3-hour window - one fight only: `!legendary [lead pokemon]`.",
    "challenge": "Challenge another trainer to a private-moves 6v6 battle: `!challenge @friend`.",
    "trade": "Start a trade: `!trade @friend`, then both use `!offer` and confirm.",
    "offer": "Choose the Pokemon you put up in your open trade: `!offer 2` or `!offer box 5`.",
    "canceltrade": "Cancel your open trade.",
    "legendchannel": "Admin: announce each new legendary window in a channel: `!legendchannel #channel` or `!legendchannel off`.",
}

EMBED_BUDGET = 5500        # Discord caps an embed at 6000 characters in total
FIELD_LIMIT = 1000         # ... and a field value at 1024


def short_text(command):
    return SHORT.get(command.name) or (command.help or "").strip().split("\n")[0] or "No description yet."


class PokeHelp(commands.HelpCommand):
    def __init__(self):
        super().__init__(command_attrs={"help": SHORT["help"], "aliases": ["commands"]})

    def usage(self, command):
        return f"{self.context.clean_prefix}{command.qualified_name} {command.signature}".strip()

    async def send_bot_help(self, mapping):
        prefix = self.context.clean_prefix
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
            lines = [f"`{prefix}{c.name}` - {short_text(c)}" for c in cmds]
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
        for embed in embeds:
            await self.get_destination().send(embed=embed)

    def new_embed(self, first):
        prefix = self.context.clean_prefix
        embed = discord.Embed(title="Pokemon Bot - commands" if first else "Pokemon Bot - commands (cont.)",
                              color=discord.Color.blue())
        if first:
            embed.description = f"Use `{prefix}help <command>` for details on one command, e.g. `{prefix}help release`."
        return embed

    async def send_command_help(self, command):
        embed = discord.Embed(title=self.usage(command), color=discord.Color.blue(),
                              description=short_text(command))
        docs = (command.help or "").strip()
        if docs and docs != short_text(command):
            embed.add_field(name="Details", value=docs[:1000], inline=False)
        if command.aliases:
            embed.add_field(name="Aliases", value=", ".join(f"`{self.context.clean_prefix}{a}`" for a in command.aliases),
                            inline=False)
        embed.set_footer(text="<required>  [optional]")
        await self.get_destination().send(embed=embed)

    async def send_error_message(self, error):
        await self.get_destination().send(f"{error} Use `{self.context.clean_prefix}help` to see every command.")
