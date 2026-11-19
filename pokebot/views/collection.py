"""Box and moves list views."""

from __future__ import annotations

import math

import discord

from pokebot.items import item_name
from pokebot.i18n import LocalizedView, clamp_text, current_lang
from pokebot.builder import gender_tag, move_line, shown_name


class BoxView(LocalizedView):
    PER_PAGE = 15

    def __init__(self, owner_id, owner_name, rows, start_page=1, filter_text=None, total=None, sort_text=None):
        super().__init__(timeout=180)
        self.sort_text = sort_text              # the active `sort:` (a BoxFilter), or None
        self.owner_id = owner_id
        self.owner_name = owner_name
        self.filter_text = filter_text          # description of the active !box filter, if any
        self.total = total if total is not None else len(rows)
        self.rows = rows
        self.pages = max(1, math.ceil(len(rows) / self.PER_PAGE))
        self.page = max(0, min(self.pages - 1, start_page - 1))

        self.first_btn = discord.ui.Button(label="<< First", style=discord.ButtonStyle.secondary)
        self.prev_btn = discord.ui.Button(label="< Prev", style=discord.ButtonStyle.secondary)
        self.next_btn = discord.ui.Button(label="Next >", style=discord.ButtonStyle.primary)
        self.last_btn = discord.ui.Button(label="Last >>", style=discord.ButtonStyle.secondary)

        self.first_btn.callback = self.make_goto(lambda page: 0)
        self.prev_btn.callback = self.make_goto(lambda page: page - 1)
        self.next_btn.callback = self.make_goto(lambda page: page + 1)
        self.last_btn.callback = self.make_goto(lambda page: self.pages - 1)

        for btn in (self.first_btn, self.prev_btn, self.next_btn, self.last_btn):
            self.add_item(btn)

        self.sync_buttons()

    def sync_buttons(self):
        self.first_btn.disabled = self.prev_btn.disabled = self.page <= 0
        self.next_btn.disabled = self.last_btn.disabled = self.page >= self.pages - 1

    def make_embed(self):
        chunk = self.rows[
            self.page * self.PER_PAGE:
            (self.page + 1) * self.PER_PAGE
        ]

        lines = [
            f"- **Box Slot #{r.get('box_slot', i)}**: #{r['pokemon_id']} **{shown_name(r.get('nickname'), r['pokemon_name'])}** "
            f"{gender_tag(r['gender'])}"
            f"{' [SHINY]' if r['shiny'] else ''} "
            f"| Lvl {r['level']}"
            f" | {r['nature']} | {r['ability'] or 'Unknown'}{' [HA]' if r['is_hidden_ability'] else ''}"
            f"{' | 🎒 ' + item_name(r['held_item']) if r.get('held_item') else ''}"
            for i, r in enumerate(
                chunk,
                start=self.page * self.PER_PAGE + 1
            )
        ]

        embed = discord.Embed(
            title=f"{self.owner_name}'s Storage Box (page {self.page + 1}/{self.pages})",
            description=(
                (f"**{len(self.rows)} of {self.total} Pokemon match** `{self.filter_text}`. "
                 if self.filter_text else f"**{len(self.rows)} Pokemon stored.** ")
                + (self.sort_text.describe_sort(current_lang()) if self.sort_text else "")
                + "Use `!swap <party_slot> <box_slot>` or `!withdraw <box_slot>`."
            ),
            color=discord.Color.purple()
        )

        current = ""

        for line in lines:
            candidate = f"{current}\n{line}" if current else line

            if len(candidate) > 1024:
                embed.add_field(
                    name="Stored Pokemon",
                    value=current,
                    inline=False
                )
                current = line
            else:
                current = candidate

        if current:
            embed.add_field(
                name="Stored Pokemon",
                value=current,
                inline=False
            )

        return embed

    def make_goto(self, target):
        """Button callback that moves to target(current page), kept inside the box."""
        async def callback(interaction):
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message(
                    "This isn't your box!"
                )
                return

            self.page = max(0, min(self.pages - 1, target(self.page)))

            self.sync_buttons()

            await interaction.response.edit_message(
                embed=self.make_embed(),
                view=self
            )

        return callback


class MovesView(LocalizedView):
    PER_PAGE = 15                # at most this many moves per page...
    PAGE_CHARS = 780             # ...and at most this many characters (Spanish is longer; a field may hold 1024)

    def __init__(self, owner_id, poke, entries, move_filter=None):
        super().__init__(timeout=180)
        self.owner_id, self.poke, self.entries, self.page = owner_id, poke, entries, 0
        self.move_filter = move_filter
        self.chunks, current, size = [], [], 0
        for m in entries:
            n = len(move_line(m)) + 1
            if current and (len(current) >= self.PER_PAGE or size + n > self.PAGE_CHARS):
                self.chunks.append(current)
                current, size = [], 0
            current.append(m)
            size += n
        if current:
            self.chunks.append(current)
        self.pages = max(1, len(self.chunks))
        self.prev_btn = discord.ui.Button(label="< Prev", style=discord.ButtonStyle.secondary)
        self.next_btn = discord.ui.Button(label="Next >", style=discord.ButtonStyle.primary)
        self.prev_btn.callback = self.make_flip(-1)
        self.next_btn.callback = self.make_flip(1)
        self.add_item(self.prev_btn)
        self.add_item(self.next_btn)
        self.sync_buttons()

    def sync_buttons(self):
        self.prev_btn.disabled = self.page <= 0
        self.next_btn.disabled = self.page >= self.pages - 1

    def make_embed(self):
        poke = self.poke
        filter_str = f" [{self.move_filter.capitalize()}]" if self.move_filter else ""
        embed = discord.Embed(
            title=f"{poke['name']}'s Moves (Lvl {poke['level']}){filter_str}",
            description="`!learn <new_move>` or `!learn <new_move> <old_move>`",
            color=discord.Color.blue())
        active_text = "\n".join(move_line(m) for m in poke["moves"]) or "None"
        embed.add_field(name=f"Active Moveset ({len(poke['moves'])}/4)", value=clamp_text(active_text, 1020), inline=False)
        chunk = self.chunks[self.page] if self.chunks else []
        text = "\n".join(move_line(m) for m in chunk) or "No learnable moves matching this filter."
        f_label = f"Learnable {self.move_filter.capitalize()} " if self.move_filter else "Learnable "
        embed.add_field(name=f"{f_label}moves ({len(self.entries)} total)", value=clamp_text(text, 1020), inline=False)
        embed.set_footer(text=f"Page {self.page + 1}/{self.pages}")
        return embed

    def make_flip(self, delta):
        async def callback(interaction):
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message("This isn't your list!")
                return
            self.page = max(0, min(self.pages - 1, self.page + delta))
            self.sync_buttons()
            await interaction.response.edit_message(embed=self.make_embed(), view=self)
        return callback
