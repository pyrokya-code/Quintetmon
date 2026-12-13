"""Fight! -> team preview -> choose your lead: the opening shared by world bosses and gym leaders.

Pressing Fight! shows both teams as a picture and a menu to choose the lead. The AI picks its own lead first, without
seeing yours (planner.best_lead). Choosing starts the battle (start_wild_battle with the subclass's battle view); a try,
if there is one, is spent at that moment and given back when the battle could not start.

A subclass fills in the hooks: what it is called, whether it can still be fought, how its team is built, how a try is
claimed / given back, and which battle view plays it.
"""

from __future__ import annotations

import asyncio

import discord

from pokebot.builder import OWNED_COLS, apply_battle_level, attach_forms, pokemon_from_row
from pokebot.checks import ACTIVE_BATTLES, TRADES
from pokebot.config import LOGGER
from pokebot.database import db
from pokebot.engine.ai import new_field
from pokebot.engine.planner import best_lead
from pokebot.i18n import LocalizedView, tr
from pokebot.rendering import load_sprite, render_team_preview
from pokebot.views.wild_battle import start_wild_battle



class ChannelCtx:
    """What start_wild_battle needs, built from a button press: answers go to the channel, so the button keeps working
    long after the command (a slash command's own reply token expires after 15 minutes)."""

    def __init__(self, interaction):
        self.author, self.channel, self.guild = interaction.user, interaction.channel, interaction.guild
        self.interaction = None

    async def send(self, *args, **kwargs):
        return await self.channel.send(*args, **kwargs)

    def typing(self):
        return self.channel.typing()

class PreviewFightView(LocalizedView):
    FOREIGN = "This isn't your battle."         # someone else pressed the button
    THEME = 3                                   # arena colours of the preview picture
    COLOR = discord.Color.dark_red()

    def __init__(self, user_id, slot=None):
        super().__init__(timeout=900)
        self.user_id, self.slot = user_id, slot
        self.team, self.slots, self.started, self.party = None, [], False, []
        self.order = None                               # the whole party order, when picked (activity_play: "order")
        btn = discord.ui.Button(label="Fight!", style=discord.ButtonStyle.danger)
        btn.callback = self.fight
        self.add_item(btn)
        self.add_cancel()

    def add_cancel(self):
        """Cancel: leave before the battle starts (Fight! screen or team preview); nothing is spent."""
        btn = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary, row=4)
        btn.callback = self.cancel
        self.add_item(btn)

    async def cancel(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(self.FOREIGN)
            return
        if self.started:
            return
        self.started = True                             # (a late lead pick does nothing)
        await interaction.response.edit_message(content=tr("Battle cancelled: nothing was spent."), embed=None,
                                                view=None, attachments=[])
        self.stop()

    # ---- hooks ---------------------------------------------------------------------------------------------
    def opponent_name(self):
        raise NotImplementedError

    def title(self):
        return self.opponent_name()

    def preview_text(self):
        return "Team preview: choose your lead below. Your opponent has already picked its own (it can't see yours)."

    def blocked(self):
        """None while it can still be fought, else the message that replaces the view."""
        return None

    async def build_team(self):
        raise NotImplementedError

    def claim(self):
        """Spends the try at the start of the battle. False (with blocked() saying why) when it is no longer there."""
        return True

    def give_back(self):
        """The battle could not start: the try is returned."""

    def route_name(self):
        return self.title()

    def make_view(self, owner, party, team, route_name=None):
        raise NotImplementedError

    def prepare_party(self, party):
        """The party as the battle will start it, for the preview (the Elite Four run: its carried HP / status)."""

    # ---- the flow ------------------------------------------------------------------------------------------
    async def still_open(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(self.FOREIGN)
            return False
        if interaction.user.id in ACTIVE_BATTLES or interaction.user.id in TRADES:
            await interaction.response.send_message("Finish your current battle or trade first!")
            return False
        reason = self.blocked()
        if reason:
            await interaction.response.edit_message(content=reason, embed=None, view=None, attachments=[])
            self.stop()
            return False
        return True

    async def fight(self, interaction):
        """Team preview: both teams in a picture, and the lead menu."""
        if not await self.still_open(interaction):
            return
        await interaction.response.defer()
        user = interaction.user
        with db() as conn:
            rows = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                                (user.id,)).fetchall()
        if not rows:
            await interaction.followup.send("Your Party is empty. Move a Pokemon from your Box (Pokémon > Box) to lead!")
            return
        try:
            loaded = await asyncio.gather(*(pokemon_from_row(r) for r in rows))
            pairs = [(r["slot"], apply_battle_level(p, r)) for r, p in zip(rows, loaded) if p]
            party = [p for _, p in pairs]
            await asyncio.gather(*(attach_forms(p) for p in party))
            self.prepare_party(party)
            if self.team is None:
                team = await self.build_team()
                field = new_field(party, team[0])
                field["parties"]["opp"] = team
                lead = await asyncio.to_thread(best_lead, field)
                self.team = [team[lead]] + [m for i, m in enumerate(team) if i != lead]
            self.slots = [slot for slot, _ in pairs]
            self.party = party                              # the Activity draws the preview itself (preview_json)
            sprites = await asyncio.gather(*(load_sprite(m["front_sprite"]) for m in party + self.team))
            buf = await asyncio.to_thread(render_team_preview, party, [{**m, "label": m["name"]} for m in self.team],
                                          sprites[:len(party)], sprites[len(party):], self.THEME, tr("Your team"),
                                          tr(f"{self.opponent_name()}'s team"))
        except Exception as e:
            LOGGER.error("Team preview failed", exc_info=e)
            await interaction.followup.send("Error starting battle. Please try again.")
            return
        preselect = str(self.slot) if self.slot and str(self.slot).isdigit() else None
        options = [discord.SelectOption(label=f"{slot}. {p['name']} Lv.{p['level']}", value=str(slot),
                                        default=str(slot) == preselect) for slot, p in pairs]
        self.clear_items()
        select = discord.ui.Select(placeholder="Choose your lead!", options=options)
        select.callback = self.choose_lead
        self.add_item(select)
        self.add_cancel()
        embed = discord.Embed(title=self.title(), color=self.COLOR, description=self.preview_text())
        embed.set_image(url="attachment://preview.png")
        await interaction.edit_original_response(embed=embed, view=self, attachments=[discord.File(buf, "preview.png")])

    async def choose_lead(self, interaction):
        if self.started or not await self.still_open(interaction):
            return
        slot = interaction.data["values"][0]
        if not self.claim():
            await interaction.response.edit_message(content=self.blocked() or "You can't fight this right now.",
                                                    embed=None, view=None, attachments=[])
            self.stop()
            return
        self.started = True
        await interaction.response.edit_message(view=None)
        self.stop()
        team = self.team

        async def make_opp():
            return team[0]

        def make_view(owner, party, opp, route_name=None):
            return self.make_view(owner, party, team, route_name=route_name)

        started = await start_wild_battle(ChannelCtx(interaction), {"name": self.route_name()}, slot,
                                          opp_factory=make_opp, view_factory=make_view,
                                          **({"order": self.order} if self.order else {}))
        if not started:                                  # couldn't start (busy, bad slot, API error): the try is given back
            self.give_back()
