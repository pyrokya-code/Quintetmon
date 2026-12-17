"""!evolve: every evolution this Pokemon can take is offered (evolution.py: the level, or nothing, and the gender);
with several, the player picks one."""

from __future__ import annotations

import json
import random

import discord

from pokebot.api import get_pokemon_base, normalize_name, species_label
from pokebot.bot import bot
from pokebot.builder import build_pokemon, safe_json
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.evolution import evolution_label, evolution_node, evolution_options_from_node, with_regional_forms
from pokebot.ownership import party_target


def split_evolve_args(text):
    """`!evolve`, `!evolve 2`, `!evolve lunala`, `!evolve lunala 2`, `!evolve box 14` -> (wanted evolution or None,
    party slot / "box N" or None)."""
    slot, words = None, []
    tokens = (text or "").split()
    if len(tokens) >= 2 and tokens[-2].lower() in ("box", "caja") and tokens[-1].isdigit():     # a boxed Pokemon
        return (" ".join(tokens[:-2]) or None), f"box {tokens[-1]}"
    for token in tokens:
        if token.isdigit() and slot is None:
            slot = token
        else:
            words.append(token)
    return (" ".join(words) or None), slot


async def evolution_info(row):
    """What the evolution rules look at for this stored Pokemon."""
    base = await get_pokemon_base(row["pokemon_id"])
    return {"form": (base or {}).get("name"), "level": row["level"] or 1, "gender": row["gender"]}


@bot.hybrid_command(name="evolve")
@not_busy()
async def evolve(ctx, *, args: str = None):
    """Evolves a party or boxed Pokemon: `!evolve [slot]` / `!evolve box <n>`. When it can take several evolutions, pick one: `!evolve lunala [slot]`."""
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
        info = await evolution_info(row)
        options = await with_regional_forms(species_name, info["form"], evolution_options_from_node(node, info), node)
        if wanted:
            key = normalize_name(wanted)
            by_label = {normalize_name(evolution_label(o)): o for o in options}       # "hisuian sliggoo" works too
            chosen = key if key in options else by_label.get(key)
            if chosen is None:
                known = {e["species"]["name"] for e in node["evolves_to"]}
                if key in known:
                    await ctx.send(f"**{pname}** can't evolve into **{species_label(key)}** yet: it needs a higher level"
                                   " (or the other gender).")
                else:
                    await ctx.send(f"**{pname}** can't evolve into **{wanted}**. It evolves into: "
                                   + ", ".join(species_label(n) for n in sorted(known)) + ".")
                return
        elif not options:
            await ctx.send(f"**{species_label(species_name)}** can't evolve yet: it needs a higher level (or the other gender).")
            return
        elif len(options) > 1:
            names = ", ".join(f"**{evolution_label(o)}**" for o in options)
            ctx.choices = [{"value": o, "label": evolution_label(o)} for o in options]
            await ctx.send(f"**{pname}** can evolve into {names}. Choose one.")
            return
        else:
            chosen = options[0]
        target = chosen
        evo_base = await get_pokemon_base(target)
        std, hidden = (evo_base["std_abilities"], evo_base["hidden_abilities"]) if evo_base else ([], [])
        old_ab = row["ability"]
        if old_ab in std + hidden:                         # keep the ability if the evolution has it
            ability, was_ha = old_ab, old_ab in hidden
        elif row["is_hidden_ability"] and hidden:
            ability, was_ha = hidden[0], True
        else:
            from pokebot.gamedata import EVENT_ABILITIES
            pool = [a for a in std if normalize_name(a) not in EVENT_ABILITIES] or std      # (never an event ability)
            ability, was_ha = (random.choice(pool) if pool else None), False
        friendship = row["friendship"] if row["friendship"] is not None else 70
        evolved = await build_pokemon(target, level=row["level"], ivs=safe_json(row["ivs"]), friendship=friendship,
                                      exp=row["exp"] or 0, nature=row["nature"], shiny=bool(row["shiny"]),
                                      moves=safe_json(row["moves"], []), db_id=row["id"],
                                      ability=ability, is_hidden_ability=was_ha, gender=row["gender"] or None,
                                      held_item=row["held_item"], evs=safe_json(row["evs"]))
    if not evolved:
        await ctx.send("Error fetching evolved Pokemon data.")
        return
    # moves learned on evolving (Spirit Shackle, Bullet Punch...): straight in while there's room, otherwise `!learn`
    from pokebot.api import get_move
    from pokebot.builder import evolution_moves
    slugs = [m["slug"] for m in evolved["moves"] if m]
    learned, waiting = [], []
    for name in evolution_moves(evolved):
        mv = await get_move(name)
        if not mv or mv["slug"] in slugs:
            continue
        if len(slugs) < 4:
            slugs.append(mv["slug"])
            learned.append(mv["name"])
        else:
            waiting.append(mv["name"])
    with db() as conn:
        conn.execute("UPDATE pokedex SET form = NULL, pokemon_id = ?, pokemon_name = ?, ability = ?, is_hidden_ability = ? WHERE user_id = ? AND id = ?",
                     (evolved["id"], evolved["name"], evolved["ability"], int(evolved["is_hidden_ability"]), ctx.author.id, row["id"]))
        if learned:
            conn.execute("UPDATE pokedex SET moves = ? WHERE user_id = ? AND id = ?", (json.dumps(slugs), ctx.author.id, row["id"]))
    # the Pokedex: the evolution counts as caught (by its species' National Dex number: a regional form's own id is
    # past the National Dex)
    from pokebot.dex_registry import dex_number, mark_caught
    from pokebot.shiny_luck import row_is_lucky
    mark_caught(ctx.author.id, await dex_number(evolved), evolved.get("shiny"), lucky=row_is_lucky(row, ctx.author.id))
    embed = discord.Embed(
        title="What? Your Pokemon is evolving!",
        description=f"**{ctx.author.name}**, your **{pname}** evolved into **{evolution_label(target)}**!",
        color=discord.Color.purple())
    if evolved["front_sprite"]:
        embed.set_thumbnail(url=evolved["front_sprite"])
    embed.add_field(name="Types", value=", ".join(evolved["types"]), inline=True)
    embed.add_field(name="Max HP", value=f"{evolved['max_hp']} HP", inline=True)
    embed.add_field(name="Ability", value=evolved["ability"], inline=True)
    await ctx.send(embed=embed)
    evo_name = evolution_label(target)
    for move in learned:
        await ctx.send(f"**{evo_name}** learned **{move}**!")
    for move in waiting:
        await ctx.send(f"**{evo_name}** wants to learn **{move}**! Swap it in from its moves (Pokémon > Party).")
