"""!form: free, permanent form changes (Rotom, Therian / Origin formes, fusions...). The rules are in pokebot/formchange.py."""

from __future__ import annotations

import json

from pokebot.api import get_pokemon_base, normalize_name
from pokebot.bot import bot
from pokebot.builder import default_moves, safe_json
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.formchange import (
    FORMS, NORMAL_WORDS, form_slug, legal_moves, plan_form_change, remap_ability, species_forms,
)
from pokebot.ownership import absorb_partner, find_fusion_partner, party_target, release_partner


def split_form_args(text):
    """'heat 2' -> ('heat', '2'); '2' -> (None, '2'); 'heat' -> ('heat', None)."""
    words = (text or "").split()
    keys = {k for data in FORMS.values() for k in data["forms"]} | NORMAL_WORDS
    if words and normalize_name(words[0]) in keys:
        return words[0], " ".join(words[1:]) or None
    return None, (text or None)


@bot.hybrid_command(name="form", aliases=["forms"])
@not_busy()
async def form_cmd(ctx, *, args: str = ""):
    """Changes the form of a Pokemon that has several (Rotom, Therian / Origin formes, fusions...): `!form heat`,
    `!form therian 2` (party slot 2), `!form normal`. Free. Kyurem, Calyrex and Necrozma fuse with Zekrom / Reshiram,
    Glastrier / Spectrier and Solgaleo / Lunala, which you must own."""
    wanted, slot = split_form_args(args)
    row = await party_target(ctx, slot)
    if not row:
        return
    old_base = await get_pokemon_base(row["pokemon_id"])
    species = old_base["species"] if old_base else row["pokemon_name"]
    if not species_forms(species):
        await ctx.send(f"**{row['pokemon_name']}** has no other forms. Pokemon with forms: "
                       + ", ".join(s.title() for s in FORMS) + ".")
        return
    with db() as conn:
        owned = {r["pokemon_id"] for r in conn.execute("SELECT DISTINCT pokemon_id FROM pokedex WHERE user_id = ?", (ctx.author.id,))}
    current = row["form"]
    ok, msg, target = plan_form_change(species, current, wanted, owned)
    if not ok:
        await ctx.send(msg)
        return
    new_slug = form_slug(row["pokemon_id"], target) if target else row["pokemon_id"]
    async with ctx.typing():
        new_base = await get_pokemon_base(new_slug)
    if not new_base:
        await ctx.send("Couldn't load that form right now, try again in a moment.")
        return
    ability, hidden = remap_ability(old_base or {}, new_base, row["ability"], bool(row["is_hidden_ability"]))
    moves = legal_moves(safe_json(row["moves"], []), new_base)
    if not moves:
        moves = [m["slug"] for m in await default_moves(new_base, row["level"] or 1)]
    forms = species_forms(species)
    old_need = (forms.get(current) or {}).get("needs") if current else None
    new_need = (forms.get(target) or {}).get("needs") if target else None
    back = taken = None
    with db() as conn:
        still = conn.execute("SELECT form FROM pokedex WHERE user_id = ? AND id = ?", (ctx.author.id, row["id"])).fetchone()
        if not still or still["form"] != current:      # changed meanwhile (the same request from another device)
            await ctx.send("That Pokemon changed meanwhile. Try again.")
            return
        if new_need:                                   # the partner leaves the party / box while they are fused
            partner = find_fusion_partner(conn, ctx.author.id, new_need[0], row["id"])
            if partner is None:
                await ctx.send(f"**{row['pokemon_name']}** can only fuse with a **{new_need[1]}** you own.")
                return
        if old_need:                                   # unfusing (or switching fusions): the old partner comes back
            back = release_partner(conn, ctx.author.id, row)
        if new_need:
            absorb_partner(conn, ctx.author.id, row["id"], partner)
            taken = partner["nickname"] or partner["pokemon_name"]
        conn.execute("UPDATE pokedex SET form = ?, ability = ?, is_hidden_ability = ?, moves = ? WHERE id = ? AND user_id = ?",
                     (target, ability, int(hidden), json.dumps(moves), row["id"], ctx.author.id))
    await ctx.send(msg)
    if back:
        await ctx.send(f"**{back}** came back to your Storage Box.")
    if taken:
        await ctx.send(f"**{taken}** stays with it until you unfuse them (`!form normal`).")
    if normalize_name(ability) != normalize_name(row["ability"] or ""):
        await ctx.send(f"Its ability is now **{ability}**.")
