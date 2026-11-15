"""!pokedex, !search and !ability."""

from __future__ import annotations

import discord

from pokebot.api import ability_text, get_ability_info, get_pokemon_base, get_species, species_label
from pokebot.bot import bot
from pokebot.builder import default_moves, gender_tag, shown_name
from pokebot.database import db
from pokebot.gamedata import STAT_LABELS
from pokebot.i18n import current_lang


@bot.hybrid_command(name="search")
async def search(ctx, *, pokemon: str):
    async with ctx.typing():
        base = await get_pokemon_base(pokemon)
        if not base:
            await ctx.send(f"Could not find any Pokemon named or with ID **{pokemon}**.")
            return
        species = await get_species(base["species"]) or {}
        sample = await default_moves(base, 50)
    st = base["stats"]
    embed = discord.Embed(title=f"#{base['id']} - {species_label(base['name'])}", color=discord.Color.red())
    embed.add_field(name="Types", value=", ".join(base["types"]), inline=False)
    embed.add_field(name="Base Stats", value=(
        f"HP **{st['hp']}** | Atk **{st['attack']}** | Def **{st['defense']}**\n"
        f"SpA **{st['special-attack']}** | SpD **{st['special-defense']}** | Spe **{st['speed']}**\n"
        f"Total: **{sum(st.values())}**"), inline=False)
    ev_yield = base.get("ev_yield") or {}
    embed.add_field(name="EV Yield", value=", ".join(f"+{v} {STAT_LABELS[k]}" for k, v in ev_yield.items()) or "None",
                    inline=False)
    abilities = ", ".join(base.get("std_abilities", []))
    if base.get("hidden_abilities"):
        abilities += f" | Hidden: {', '.join(base['hidden_abilities'])}"
    embed.add_field(name="Abilities", value=abilities, inline=False)
    embed.set_footer(text="!ability <name> explains what an ability does.")
    embed.add_field(name="Capture Rate", value=str(species.get("capture_rate", "?")), inline=True)
    embed.add_field(name="Growth Rate", value=species.get("growth", "?").replace("-", " ").title(), inline=True)
    embed.add_field(name="Typical moves (Lvl 50)", value=", ".join(m["name"] for m in sample), inline=False)
    if base["front"]:
        embed.set_thumbnail(url=base["front"])
    await ctx.send(embed=embed)


@bot.hybrid_command(name="pokedex")
async def pokedex(ctx):
    with db() as conn:
        rows = conn.execute(
            "SELECT pokemon_id, pokemon_name, nickname, level, nature, slot, box_slot, shiny, gender FROM pokedex "
            "WHERE user_id = ? ORDER BY id DESC LIMIT 10", (ctx.author.id,)).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ?", (ctx.author.id,)).fetchone()[0]
        species = conn.execute("SELECT COUNT(DISTINCT pokemon_id) FROM pokedex WHERE user_id = ?", (ctx.author.id,)).fetchone()[0]
    if not rows:
        await ctx.send(f"**{ctx.author.name}**, your PokeDex is empty. Pick a starter with `!starter <name>`!")
        return
    text = "\n".join(
        f"- **#{r['pokemon_id']} {shown_name(r['nickname'], r['pokemon_name'])}** {gender_tag(r['gender'])}{' [SHINY]' if r['shiny'] else ''} | Lvl {r['level']} | "
        f"{r['nature']} | [{'Party Slot ' + str(r['slot']) if r['slot'] else 'Box Slot #' + str(r['box_slot'])}]" for r in rows)
    embed = discord.Embed(title=f"{ctx.author.name}'s PokeDex",
                          description=f"**Caught:** {total} | **Unique species:** {species}\n*(latest 10)*",
                          color=discord.Color.blue())
    embed.add_field(name="Your Pokemon", value=text, inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="ability")
async def ability_cmd(ctx, *, ability_name: str):
    """What an ability does, custom ones included: `!ability static` or `!ability zuperbia blessing`."""
    async with ctx.typing():
        info = await get_ability_info(ability_name)
    if not info:
        await ctx.send(f"I don't know an ability called **{ability_name}**.")
        return
    text = ability_text(info, current_lang())
    embed = discord.Embed(title=info["name"], description=text or "No description yet.",
                          color=discord.Color.gold() if info.get("custom") else discord.Color.blue())
    if info.get("custom"):
        embed.set_footer(text="Custom ability of this bot")
    await ctx.send(embed=embed)
