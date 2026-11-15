"""!evolve and the evolution checks."""

from __future__ import annotations

import random

import discord

from pokebot.api import get_pokemon_base
from pokebot.bot import bot
from pokebot.builder import build_pokemon, safe_json
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.evolution import EVOLUTION_ITEMS, check_item_evolution, check_pokemon_evolution
from pokebot.items import STONE_ITEMS, get_inventory, item_name, remove_item
from pokebot.ownership import find_owned


@bot.command(name="evolve")
@not_busy()
async def evolve(ctx, *, pokemon_name: str = None):
    row = find_owned(ctx.author.id, pokemon_name)
    if not row:
        await ctx.send(f"You don't have a Pokemon named **{pokemon_name}**!" if pokemon_name else "Your Party Slot 1 is empty.")
        return
    friendship = row["friendship"] if row["friendship"] is not None else 70
    pname = row["pokemon_name"]
    gender = row["gender"]
    async with ctx.typing():
        row_base = await get_pokemon_base(row["pokemon_id"])
        species_name = row_base["species"] if row_base else pname
        target, message = await check_pokemon_evolution(species_name, row["level"], friendship, gender)
        stone_used = None
        if message:
            inv = get_inventory(ctx.author.id)
            owned_evo_items = {s for s in (set(STONE_ITEMS) | set(EVOLUTION_ITEMS)) if inv.get(s, 0) > 0}
            stone_target, stone_used = await check_item_evolution(species_name, owned_evo_items)
            if not stone_target:
                await ctx.send(f"{message} Check `!shop evolution` for items that might help.")
                return
            target = stone_target
        evo_base = await get_pokemon_base(target)
        std, hidden = (evo_base["std_abilities"], evo_base["hidden_abilities"]) if evo_base else ([], [])
        old_ab = row["ability"]
        if old_ab in std + hidden:                         # keep the ability if the evolution has it
            ability, was_ha = old_ab, old_ab in hidden
        elif row["is_hidden_ability"] and hidden:
            ability, was_ha = hidden[0], True
        else:
            ability, was_ha = (random.choice(std) if std else None), False
        evolved = await build_pokemon(target, level=row["level"], ivs=safe_json(row["ivs"]), friendship=friendship,
                                      exp=row["exp"] or 0, nature=row["nature"], shiny=bool(row["shiny"]),
                                      moves=safe_json(row["moves"], []), db_id=row["id"],
                                      ability=ability, is_hidden_ability=was_ha, gender=gender or None,
                                      held_item=row["held_item"], evs=safe_json(row["evs"]))
    if not evolved:
        await ctx.send("Error fetching evolved Pokemon data.")
        return
    with db() as conn:
        if stone_used and not remove_item(conn, ctx.author.id, stone_used, 1):      # only spent once the evolution really happens
            await ctx.send(message)
            return
        conn.execute("UPDATE pokedex SET form = NULL, pokemon_id = ?, pokemon_name = ?, ability = ?, is_hidden_ability = ? WHERE user_id = ? AND id = ?",
                     (evolved["id"], evolved["name"], evolved["ability"], int(evolved["is_hidden_ability"]), ctx.author.id, row["id"]))
    stone_note = f" using a **{item_name(stone_used)}**" if stone_used else ""
    embed = discord.Embed(
        title="What? Your Pokemon is evolving!",
        description=f"**{ctx.author.name}**, your **{pname}** evolved into **{evolved['name']}**{stone_note}!",
        color=discord.Color.purple())
    if evolved["front_sprite"]:
        embed.set_thumbnail(url=evolved["front_sprite"])
    embed.add_field(name="Types", value=", ".join(evolved["types"]), inline=True)
    embed.add_field(name="Max HP", value=f"{evolved['max_hp']} HP", inline=True)
    embed.add_field(name="Ability", value=evolved["ability"], inline=True)
    await ctx.send(embed=embed)
