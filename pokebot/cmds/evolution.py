"""!evolve: every evolution whose requirements are met is offered; with several, the player picks one by name."""

from __future__ import annotations

import random

import discord

from pokebot.api import get_move, get_pokemon_base, normalize_name, species_label
from pokebot.bot import bot
from pokebot.builder import build_pokemon, pokemon_from_row, safe_json
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.evolution import evolution_node, evolution_options_from_node
from pokebot.items import get_inventory, item_name, remove_item
from pokebot.ownership import party_target


def split_evolve_args(text):
    """`!evolve`, `!evolve 2`, `!evolve lunala`, `!evolve lunala 2` -> (wanted evolution or None, party slot or None)."""
    slot, words = None, []
    for token in (text or "").split():
        if token.isdigit() and slot is None:
            slot = token
        else:
            words.append(token)
    return (" ".join(words) or None), slot


async def evolution_info(user_id, row):
    """What the evolution requirements look at for this stored Pokemon."""
    poke = await pokemon_from_row(row)
    moves = safe_json(row["moves"], [])
    move_types = set()
    for slug in moves:
        move = await get_move(slug)
        if move:
            move_types.add(move["type"].lower())
    with db() as conn:
        party = conn.execute("SELECT pokemon_id FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 AND id != ?",
                             (user_id, row["id"])).fetchall()
    party_species, party_types = set(), set()
    for r in party:
        base = await get_pokemon_base(r["pokemon_id"])
        if base:
            party_species.add(normalize_name(base["species"]))
            party_types.update(t.lower() for t in base.get("types") or [])
    base = await get_pokemon_base(row["pokemon_id"])
    return {"form": (base or {}).get("name"), "level": row["level"] or 1, "friendship": row["friendship"] if row["friendship"] is not None else 70,
            "gender": row["gender"], "attack": (poke or {}).get("attack"), "defense": (poke or {}).get("defense"),
            "moves": {normalize_name(m) for m in moves}, "move_types": move_types, "party_species": party_species,
            "party_types": party_types, "items": {s for s, n in get_inventory(user_id).items() if n > 0}}


@bot.hybrid_command(name="evolve")
@not_busy()
async def evolve(ctx, *, args: str = None):
    """Evolves a party Pokemon: `!evolve [slot]`. When it can take several evolutions, pick one: `!evolve lunala [slot]`."""
    wanted, slot = split_evolve_args(args)
    row = await party_target(ctx, slot)
    if not row:
        return
    pname = row["pokemon_name"]
    async with ctx.typing():
        row_base = await get_pokemon_base(row["pokemon_id"])
        species_name = row_base["species"] if row_base else pname
        node = await evolution_node(species_name)
        if not node or not node.get("evolves_to"):
            await ctx.send(f"**{species_label(species_name)}** cannot evolve.")
            return
        options = evolution_options_from_node(node, await evolution_info(ctx.author.id, row))
        if wanted:
            key = normalize_name(wanted)
            chosen = next((o for o in options if o["target"] == key), None)
            if chosen is None:
                known = {e["species"]["name"] for e in node["evolves_to"]}
                if key in known:
                    await ctx.send(f"**{pname}** doesn't meet the requirements to evolve into **{species_label(key)}** yet. "
                                   f"Check `!shop evolution` for items that might help.")
                else:
                    await ctx.send(f"**{pname}** can't evolve into **{wanted}**. It evolves into: "
                                   + ", ".join(species_label(n) for n in sorted(known)) + ".")
                return
        elif not options:
            await ctx.send(f"**{species_label(species_name)}** doesn't meet the requirements to evolve yet. "
                           f"Check `!shop evolution` for items that might help.")
            return
        elif len(options) > 1:
            names = ", ".join(f"**{species_label(o['target'])}**" for o in options)
            ctx.choices = [{"value": o["target"], "label": species_label(o["target"])} for o in options]
            slot_no = row["slot"]
            await ctx.send(f"**{pname}** can evolve into {names}. Choose one: `!evolve <name> {slot_no}` "
                           f"(e.g. `!evolve {options[0]['target']} {slot_no}`).")
            return
        else:
            chosen = options[0]
        target, item_used = chosen["target"], chosen["item"]
        evo_base = await get_pokemon_base(target)
        std, hidden = (evo_base["std_abilities"], evo_base["hidden_abilities"]) if evo_base else ([], [])
        old_ab = row["ability"]
        if old_ab in std + hidden:                         # keep the ability if the evolution has it
            ability, was_ha = old_ab, old_ab in hidden
        elif row["is_hidden_ability"] and hidden:
            ability, was_ha = hidden[0], True
        else:
            ability, was_ha = (random.choice(std) if std else None), False
        friendship = row["friendship"] if row["friendship"] is not None else 70
        evolved = await build_pokemon(target, level=row["level"], ivs=safe_json(row["ivs"]), friendship=friendship,
                                      exp=row["exp"] or 0, nature=row["nature"], shiny=bool(row["shiny"]),
                                      moves=safe_json(row["moves"], []), db_id=row["id"],
                                      ability=ability, is_hidden_ability=was_ha, gender=row["gender"] or None,
                                      held_item=row["held_item"], evs=safe_json(row["evs"]))
    if not evolved:
        await ctx.send("Error fetching evolved Pokemon data.")
        return
    with db() as conn:
        if item_used and not remove_item(conn, ctx.author.id, item_used, 1):      # only spent once the evolution really happens
            await ctx.send(f"You don't have any {item_name(item_used)}.")
            return
        conn.execute("UPDATE pokedex SET form = NULL, pokemon_id = ?, pokemon_name = ?, ability = ?, is_hidden_ability = ? WHERE user_id = ? AND id = ?",
                     (evolved["id"], evolved["name"], evolved["ability"], int(evolved["is_hidden_ability"]), ctx.author.id, row["id"]))
    stone_note = f" using a **{item_name(item_used)}**" if item_used else ""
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
