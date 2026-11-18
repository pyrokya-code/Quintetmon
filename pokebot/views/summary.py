"""The Pokemon summary card shown by !info / !infobox."""

from __future__ import annotations

import discord

from pokebot.api import ability_text, get_ability_info, species_label
from pokebot.builder import gender_tag, move_line, pokemon_from_row, shown_name
from pokebot.gamedata import MAX_EV_TOTAL, NATURES, STAT_KEYS, STAT_LABELS
from pokebot.i18n import current_lang
from pokebot.items import item_name


def ev_summary_text(evs):
    parts = [f"{STAT_LABELS[k]} {evs[k]}" for k in STAT_KEYS]
    return " | ".join(parts) + f"\nTotal: {sum(evs.values())}/{MAX_EV_TOTAL}"


def nature_text(nature):
    nat = NATURES.get(nature, NATURES["Hardy"])
    if nat["plus"]:
        return f"**{nature}** (+{STAT_LABELS[nat['plus']]} / -{STAT_LABELS[nat['minus']]})"
    return f"**{nature}** (Neutral)"


async def render_pokemon_summary(ctx, row):
    async with ctx.typing():
        poke = await pokemon_from_row(row)
    if not poke:
        await ctx.send("Error fetching Pokemon details.")
        return

    shiny_tag = " [SHINY]" if poke.get("shiny") else ""
    if row["slot"]:
        location = f"Party Slot {row['slot']}"
    elif row.get("box_slot"):
        location = f"Storage Box (Slot #{row['box_slot']})"
    else:
        location = "Storage Box"

    ivs = poke["ivs"]
    ha_tag = " [HA]" if poke.get("is_hidden_ability") else ""
    held = item_name(poke["held_item"]) if poke.get("held_item") else "None"
    ability_line = f"**{poke.get('ability', 'Unknown')}**{ha_tag}"
    try:                                       # what the ability does, in the reader's language (custom ones included)
        what = ability_text(await get_ability_info(poke["ability"]), current_lang()) if poke.get("ability") else ""
    except Exception:
        what = ""
    if what:
        ability_line += f"\n*{what[:300]}*"
    nature_str = nature_text(poke["nature"])
    species = species_label(row["pokemon_name"]) if row.get("nickname") else poke["name"]
    title_name = shown_name(row.get("nickname"), species)
    embed = discord.Embed(
        title=f"#{poke['id']} {title_name} {gender_tag(poke.get('gender'))}{shiny_tag} (Level {poke['level']})",
        description=(f"**Ability:** {ability_line}\n"
                     f"**Location:** {location}\n"
                     f"**Held item:** {held}\n"
                     f"**Tera Type:** {poke.get('tera_type') or '-'}\n"
                     + (f"**Battle level:** {row['battle_level']} (`!set`)\n"
                        if row.get("battle_level") and row["battle_level"] < poke["level"] else "")
                     + (f"**Form:** {poke['form_label']}\n" if poke.get("form_label") else "") +
                     f"**Nature:** {nature_str} | **Friendship:** {poke['friendship']}/255"),
        color=discord.Color.gold() if poke.get("shiny") else discord.Color.teal())
    if poke.get("front_sprite"):
        embed.set_thumbnail(url=poke["front_sprite"])
    embed.add_field(name="Types", value=", ".join(poke["types"]), inline=False)
    embed.add_field(name="Stats", value=(
        f"**HP:** {poke['max_hp']} | **Attack:** {poke['attack']} | **Defense:** {poke['defense']}\n"
        f"**Sp. Atk:** {poke['special-attack']} | **Sp. Def:** {poke['special-defense']} | **Speed:** {poke['speed']}"),
        inline=False)
    embed.add_field(name="Individual Values (IVs)", value=(
        f"```HP: {ivs.get('hp', 0)}/31 | Atk: {ivs.get('attack', 0)}/31 | Def: {ivs.get('defense', 0)}/31\n"
        f"SpA: {ivs.get('special-attack', 0)}/31 | SpD: {ivs.get('special-defense', 0)}/31 | Spe: {ivs.get('speed', 0)}/31```"),
        inline=False)
    embed.add_field(name="Effort Values (EVs)", value=f"```{ev_summary_text(poke['evs'])}```", inline=False)
    embed.add_field(name="Moveset", value="\n".join(move_line(m) for m in poke["moves"])[:1020] or "None", inline=False)
    await ctx.send(embed=embed)
