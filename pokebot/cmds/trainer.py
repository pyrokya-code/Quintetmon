"""Registration, starter, profile and settings commands."""

from __future__ import annotations

import random

import discord

from pokebot.api import normalize_name
from pokebot.bot import bot
from pokebot.builder import build_pokemon, move_line
from pokebot.config import SHINY_ODDS, STARTERS_BY_GEN, STARTER_SET
from pokebot.i18n import LANGS, fold, get_pref, resolve, set_pref, use_ctx
from pokebot.database import db, exp_share_enabled, set_exp_share
from pokebot.ownership import add_pokemon
from pokebot.items import STARTER_BALLS, give_starter_balls


ON_WORDS = ("on", "show", "yes", "true", "1", "si", "activar", "encender")
OFF_WORDS = ("off", "hide", "no", "false", "0", "desactivar", "apagar")


@bot.hybrid_command(name="register", aliases=["signup"])
async def register(ctx):
    with db() as conn:
        if conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send(f"**{ctx.author.name}**, you are already registered! Pick your starter with `!starter <name>`.")
            return
        conn.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, ?, 100)", (ctx.author.id, ctx.author.name))
        give_starter_balls(conn, ctx.author.id)
        from pokebot.point_zero import beta_gift
        gift = beta_gift(conn, ctx.author.id)
    await ctx.send(f"Congratulations **{ctx.author.name}**! You registered as a Trainer and received 100 PokeCoins "
                   f"and {STARTER_BALLS} Poke Balls!\n"
                   "Now pick your starter with `!starter <name>` (e.g. `!starter Charmander`).")
    if gift:
        await ctx.send(f"Thanks for testing the beta! Your head start: {gift['coins']:,} coins, "
                       f"{gift['quintetos']} Quintetos and {gift['ultra-ball']} Ultra Balls.")


@bot.hybrid_command(name="starter")
async def starter(ctx, *, starter_name: str = None):
    with db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ?", (ctx.author.id,)).fetchone()[0]
    if count > 0:
        await ctx.send(f"**{ctx.author.name}**, you have already chosen your starter Pokemon!")
        return

    def starter_list_embed():
        embed = discord.Embed(title="Choose your Starter Pokemon!",
                              description="Type `!starter <name>` (e.g. `!starter Charmander`).",
                              color=discord.Color.green())
        for gen, names in STARTERS_BY_GEN:
            embed.add_field(name=gen, value=", ".join(n.capitalize() for n in names), inline=True)
        return embed

    if not starter_name:
        await ctx.send(embed=starter_list_embed())
        return
    slug = normalize_name(starter_name)
    if slug not in STARTER_SET:
        await ctx.send(f"**{starter_name}** is not a starter. Only the Grass, Fire and Water starters of the main games are allowed:",
                       embed=starter_list_embed())
        return

    async with ctx.typing():
        poke = await build_pokemon(slug, level=5, shiny=random.randint(1, SHINY_ODDS) == 1)
    if not poke:
        await ctx.send(f"Could not load **{starter_name}** right now. Please try again.")
        return

    with db() as conn:
        # checked again here: a second !starter sent at the same time (another device, a double tap) passed the first
        # check while this one was loading, and must not give a second starter
        if conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? LIMIT 1", (ctx.author.id,)).fetchone():
            already = True
        else:
            already = False
            conn.execute("INSERT OR IGNORE INTO trainers (user_id, name, coins) VALUES (?, ?, 100)", (ctx.author.id, ctx.author.name))
            add_pokemon(conn, ctx.author.id, {**poke, "level": 5})
    if already:
        await ctx.send(f"**{ctx.author.name}**, you have already chosen your starter Pokemon!")
        return

    shiny = " **It's shiny!**" if poke["shiny"] else ""
    nature_line = f"\n**Nature:** {poke['nature']}"
    embed = discord.Embed(
        title="Welcome to your Pokemon Adventure!",
        description=f"**{ctx.author.name}**, you received **{poke['name']}** (Level 5)!{shiny}{nature_line}",
        color=discord.Color.green())
    if poke["front_sprite"]:
        embed.set_thumbnail(url=poke["front_sprite"])
    embed.add_field(name="Types", value=", ".join(poke["types"]), inline=True)
    embed.add_field(name="Max HP", value=f"{poke['max_hp']} HP", inline=True)
    embed.add_field(name="Starter Moveset", value="\n".join(move_line(m) for m in poke["moves"])[:1020] or "None", inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="profile")
async def profile(ctx):
    with db() as conn:
        trainer = conn.execute("SELECT name, coins, registration_date, pvp_wins, pvp_losses FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone()
        if not trainer:
            await ctx.send("You are not registered yet. Use `!starter <name>` to begin.")
            return
        total = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ?", (ctx.author.id,)).fetchone()[0]
    embed = discord.Embed(title=f"Trainer Profile - {trainer['name']}", color=discord.Color.gold())
    embed.add_field(name="PokeCoins", value=f"{trainer['coins']} coins", inline=True)
    embed.add_field(name="Pokemon Caught", value=str(total), inline=True)
    embed.add_field(name="Trainer Battles", value=f"{trainer['pvp_wins'] or 0}W / {trainer['pvp_losses'] or 0}L", inline=True)
    embed.set_footer(text=f"Member since: {str(trainer['registration_date'])[:10]}")
    await ctx.send(embed=embed)


@bot.hybrid_command(name="expshare", aliases=["exp-share", "expall"])
async def expshare_cmd(ctx, mode: str = None):
    """Turn the Exp. Share on or off: `!expshare on` / `!expshare off`. While on, the rest of your party (the ones still standing)
    gets the same EXP after every win (no EVs: those go only to the Pokemon that lands the KO)."""
    with db() as conn:
        if not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone():
            await ctx.send("You are not registered yet. Use `!register` first.")
            return
    word = normalize_name(mode) if mode else None
    if word in ON_WORDS:
        set_exp_share(ctx.author.id, True)
        await ctx.send("The **Exp. Share is ON**: the rest of your party gets the same EXP after every win (no EVs).")
    elif word in OFF_WORDS:
        set_exp_share(ctx.author.id, False)
        await ctx.send("The **Exp. Share is OFF**: only the Pokemon that lands the KO gets EXP.")
    else:
        await ctx.send(f"The Exp. Share is currently **{'ON' if exp_share_enabled(ctx.author.id) else 'OFF'}**. "
                       "Change it with `!expshare on` or `!expshare off`.")


LANGUAGE_WORDS = {"en": "en", "eng": "en", "english": "en", "ingles": "en", "es": "es", "esp": "es", "spanish": "es",
                  "espanol": "es", "castellano": "es", "spa": "es"}


@bot.hybrid_command(name="language", aliases=["lang", "idioma", "lenguaje"])
async def language_cmd(ctx, choice: str = None):
    """Choose the bot's language: `!language es` (Espanol) or `!language en` (English). `!language auto` goes back to using
    your Discord language. Without a choice it shows the current one."""
    lang, manual = get_pref(ctx.author.id)
    word = fold(choice) if choice else None
    if word in ("auto", "automatic", "automatico", "discord", "reset"):
        set_pref(ctx.author.id, resolve(ctx.author.id, ctx.guild), False)   # keep what we know, but let detection update it
        use_ctx(ctx)
        await ctx.send("Language set to **automatic**: I'll follow your Discord language (it's detected when you press a button).")
        return
    if word in LANGUAGE_WORDS:
        set_pref(ctx.author.id, LANGUAGE_WORDS[word], True)
        use_ctx(ctx)
        await ctx.send(f"Language set to **{LANGS[LANGUAGE_WORDS[word]]}**.")
        return
    use_ctx(ctx)
    current = LANGS.get(resolve(ctx.author.id, ctx.guild), "English")
    await ctx.send(f"Your language is **{current}**{' (chosen manually)' if manual else ' (automatic)'}. "
                   "Change it with `!language en` or `!language es`; `!language auto` follows your Discord language.")
