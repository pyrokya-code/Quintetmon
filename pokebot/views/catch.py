"""Keep-or-release prompt shown after a successful catch."""

from __future__ import annotations


import discord

from pokebot.i18n import LocalizedView
from pokebot.database import db
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE, GENDER_NONE, STAT_KEYS
from pokebot.ownership import add_pokemon
from pokebot.views.summary import nature_text


GENDER_WORDS = {GENDER_MALE: "Male", GENDER_FEMALE: "Female", GENDER_NONE: "Genderless"}


def catch_confirm_embed(o):
    """Summary of a freshly caught Pokemon. Always shows nature, IVs, ability and gender (the point of the confirmation)."""
    ivs = o["ivs"]
    total = sum(ivs.get(k, 0) for k in STAT_KEYS)
    shiny_tag = " [SHINY]" if o.get("shiny") else ""
    ha_tag = " [Hidden Ability]" if o.get("is_hidden_ability") else ""
    embed = discord.Embed(
        title=f"Gotcha! {o['name']} (Level {o['level']}){shiny_tag}",
        description=(f"**Gender:** {GENDER_WORDS.get(o.get('gender'), 'Genderless')}\n"
                     f"**Ability:** {o.get('original_ability') or o.get('ability')}{ha_tag}\n"
                     f"**Nature:** {nature_text(o['nature'])}"),
        color=discord.Color.gold() if o.get("shiny") else discord.Color.green())
    if o.get("front_sprite"):
        embed.set_thumbnail(url=o["front_sprite"])
    embed.add_field(name="Types", value=", ".join(o["types"]), inline=False)
    embed.add_field(name="Individual Values (IVs)", value=(
        f"```HP: {ivs.get('hp', 0)}/31 | Atk: {ivs.get('attack', 0)}/31 | Def: {ivs.get('defense', 0)}/31\n"
        f"SpA: {ivs.get('special-attack', 0)}/31 | SpD: {ivs.get('special-defense', 0)}/31 | "
        f"Spe: {ivs.get('speed', 0)}/31\nTotal: {total}/186```"), inline=False)
    embed.set_footer(text="Keep it or release it? If you don't answer in 5 minutes it is kept automatically.")
    return embed


class CatchConfirmView(LocalizedView):
    """Keep / Release prompt shown after a successful catch (only the trainer who caught it can press the buttons). Nothing is written to the database until the
    trainer presses Keep (or the prompt times out, in which case the Pokemon is kept so it can never be lost by accident)."""

    def __init__(self, owner_id, caught):
        super().__init__(timeout=300)
        self.owner_id, self.caught = owner_id, caught
        self.done = False
        self.message = None

    def save(self):
        o = self.caught
        with db() as conn:
            _, slot, box_slot = add_pokemon(conn, self.owner_id, o, original_ability=o["original_ability"], to_box=True)
        return (f"{o['name']} joined your Party (Slot {slot}/6)!" if slot
                else f"{o['name']} was sent to your Storage Box (Box Slot #{box_slot})!")

    async def conclude(self, text, interaction=None):
        self.done = True
        for item in self.children:
            item.disabled = True
        self.stop()
        try:
            if interaction is not None:
                await interaction.response.edit_message(content=text, embed=None, view=None)
            elif self.message is not None:
                await self.message.edit(content=text, embed=None, view=None)
        except discord.HTTPException:
            pass

    async def interaction_check(self, interaction):
        await super().interaction_check(interaction)          # language selection
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Only the trainer who caught it can decide.")
            return False
        return True

    @discord.ui.button(label="Keep", style=discord.ButtonStyle.success)
    async def keep(self, interaction, button):
        if self.done:
            return
        self.done = True                       # claim it first so a double click can't save twice
        await self.conclude(self.save(), interaction)

    @discord.ui.button(label="Release", style=discord.ButtonStyle.danger)
    async def release(self, interaction, button):
        if self.done:
            return
        self.done = True
        await self.conclude(f"You released {self.caught['name']} back into the wild.", interaction)

    async def on_timeout(self):
        if self.done:
            return
        self.done = True
        await self.conclude(self.save() + " (kept automatically - no answer)")
