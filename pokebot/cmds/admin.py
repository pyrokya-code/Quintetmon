"""!give: admins hand out the presets defined in custom/content.py (GIFTS)."""

from __future__ import annotations

import discord
from discord.ext import commands

from pokebot.api import normalize_name
from pokebot.bot import bot
from pokebot.builder import gender_tag
from pokebot.custom.content import GIFTS
from pokebot.custom.tools import give_pokemon


@bot.command(name="give")
@commands.guild_only()
@commands.check(lambda ctx: ctx.author.id == 348211542979903499)
async def give(ctx, member: discord.Member = None, preset: str = None):
    key = normalize_name(preset or "")
    if member is None or key not in GIFTS:
        names = ", ".join(f"`{n}`" for n in GIFTS) or "none yet"
        await ctx.send(f"Usage: `!give @player <preset>`. Presets: {names}")
        return
    async with ctx.typing():
        try:
            poke, slot, box_slot = await give_pokemon(member.id, **GIFTS[key])
        except ValueError as err:
            await ctx.send(f"Could not give **{key}**: {err}")
            return
    place = f"party slot {slot}" if slot else f"box slot {box_slot}"
    moves = ", ".join(m["name"] for m in poke["moves"])
    held = f" holding **{poke['held_item'].replace('-', ' ').title()}**" if poke.get("held_item") else ""
    await ctx.send(f"Gave **{poke['name']}** {gender_tag(poke['gender'])} Lv.{poke['level']}{held} to {member.display_name} "
                   f"({place}). Ability: **{poke['ability']}**. Moves: {moves}.")
