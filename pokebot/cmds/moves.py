"""!moves and !learn."""

from __future__ import annotations

import asyncio
import json

from pokebot.api import get_move, normalize_name
from pokebot.bot import bot
from pokebot.builder import build_move_entries, learnable_names, pokemon_from_row
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.ownership import party_target
from pokebot.views.collection import MovesView


@bot.hybrid_command(name="moves")
async def moves_cmd(ctx, *, args: str = None):
    """Lists learnable moves for a Pokemon with optional category filtering (physical, special, status)."""
    filter_class, remaining = None, []
    for tok in (args or "").split():
        if normalize_name(tok) in ("physical", "special", "status") and filter_class is None:
            filter_class = normalize_name(tok)
        else:
            remaining.append(tok)
    slot = " ".join(remaining) or None

    row = await party_target(ctx, slot)
    if not row:
        return
    async with ctx.typing():
        poke = await pokemon_from_row(row)
        if not poke:
            await ctx.send("Error fetching Pokemon data.")
            return
        fetched = await asyncio.gather(*(get_move(n) for n in learnable_names(poke)))
        entries = build_move_entries(poke, fetched)
        if filter_class:
            entries = [m for m in entries if m.get("class", "").lower() == filter_class]
    view = MovesView(ctx.author.id, poke, entries, move_filter=filter_class)
    await ctx.send(embed=view.make_embed(), view=view)


@bot.hybrid_command(name="learn", aliases=["relearn", "forget"])
@not_busy()
async def learn(ctx, new_move_name: str, old_move_name: str = None, *, slot: str = None):
    """Teaches a move: `!learn <new move> [move to replace] [party slot]`, e.g. `!learn thunderbolt tackle 2`."""
    if slot is None and old_move_name and old_move_name.isdigit():     # `!learn thunderbolt 2`
        old_move_name, slot = None, old_move_name
    row = await party_target(ctx, slot)
    if not row:
        return
    async with ctx.typing():
        poke = await pokemon_from_row(row)
        if not poke:
            await ctx.send("Error fetching Pokemon data.")
            return
        slug = normalize_name(new_move_name)
        if slug not in learnable_names(poke):
            await ctx.send(f"**{new_move_name}** is not learnable by **{poke['name']}** at Level {poke['level']}!")
            return
        new_move = await get_move(slug)
    if not new_move:
        await ctx.send("That move isn't supported yet.")
        return

    current = poke["moves"]
    if any(m["slug"] == new_move["slug"] for m in current):
        await ctx.send(f"**{poke['name']}** already knows **{new_move['name']}**!")
        return
    if len(current) < 4:
        current.append(new_move)
        msg = f"**{poke['name']}** learned **{new_move['name']}** ({len(current)}/4)!"
    else:
        if not old_move_name:
            await ctx.send(f"**{poke['name']}** already has 4 moves! Use `!learn \"{new_move_name}\" \"<move to forget>\"`")
            return
        old_slug = normalize_name(old_move_name)
        idx = next((i for i, m in enumerate(current) if m["slug"] == old_slug), None)
        if idx is None:
            await ctx.send(f"**{poke['name']}** doesn't know **{old_move_name}**!")
            return
        forgot = current[idx]["name"]
        current[idx] = new_move
        msg = f"**{poke['name']}** forgot **{forgot}** and learned **{new_move['name']}**!"
    with db() as conn:
        conn.execute("UPDATE pokedex SET moves = ? WHERE user_id = ? AND id = ?",
                     (json.dumps([m["slug"] for m in current]), ctx.author.id, row["id"]))
    await ctx.send(msg)


@bot.hybrid_command(name="swapmoves", aliases=["moveorder"])
@not_busy()
async def swapmoves(ctx, move_a: int, move_b: int, *, slot: str = None):
    """Swaps the places of two of a Pokemon's moves (the order of its buttons in battle): `!swapmoves 1 3 [party slot]`."""
    row = await party_target(ctx, slot)
    if not row:
        return
    moves = json.loads(row["moves"] or "[]")
    if not (1 <= move_a <= len(moves) and 1 <= move_b <= len(moves)) or move_a == move_b:
        await ctx.send(f"Pick two different move numbers between 1 and {len(moves)}, e.g. `!swapmoves 1 3`.")
        return
    moves[move_a - 1], moves[move_b - 1] = moves[move_b - 1], moves[move_a - 1]
    with db() as conn:
        conn.execute("UPDATE pokedex SET moves = ? WHERE user_id = ? AND id = ?", (json.dumps(moves), ctx.author.id, row["id"]))
    await ctx.send(f"**{row['pokemon_name']}**'s moves {move_a} and {move_b} switched places.")
