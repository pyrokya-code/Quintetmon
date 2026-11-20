"""The first message in a new server (and forgetting a server's settings when the bot leaves it): what the bot is, the one setup step an admin should do (the channel for the
legendary / world boss announcements), how to start playing, and the Discord Activity.

It goes to the server's system channel (where Discord posts "X joined"), or else the first text channel the bot can
write in. Spanish servers (Discord's server language) get it in Spanish, with the Spanish command names.
"""

from __future__ import annotations

import discord

from pokebot.bot import bot
from pokebot.config import LOGGER
from pokebot.i18n import lang_from_locale

TEXT = {
    "en": {
        "title": "Thanks for adding Quintetmon!",
        "intro": "A Pokemon adventure right here in Discord, played as an Activity: catch, train and battle with your friends.",
        "setup": ("1. Set up a channel (admins)",
                  "Run `!legendchannel #channel` in the channel you want: that's where the bot announces "
                  "**legendaries** and other special appearances. Without it, nobody finds out when they show up!"),
        "start": ("2. Start playing",
                  "Type `/play` (or press the **Activities** button, the rocket, in a voice channel or a chat) and open "
                  "**Quintetmon**: pick your first Pokemon and play everything with buttons, alone or with whoever is "
                  "there with you."),
        "activity": ("3. Alerts",
                     "In the game, **Profile > DM alerts** lets the bot message you when your legendary or a world boss "
                     "shows up, or your daily reward is ready."),
        "more": ("More", "The game shows in your Discord language; you can change it in Profile."),
        "footer": "Have fun!",
    },
    "es": {
        "title": "¡Gracias por agregar Quintetmon!",
        "intro": "Una aventura Pokémon dentro de Discord, como Actividad: captura, entrena y combate con tus amigos.",
        "setup": ("1. Configura un canal (administradores)",
                  "Usa `!canallegendario #canal` en el canal que quieras: ahí el bot anuncia los **legendarios** y "
                  "otras apariciones especiales. ¡Sin esto nadie se entera cuando aparecen!"),
        "start": ("2. Empieza a jugar",
                  "Escribe `/jugar` (o toca el botón de **Actividades**, el cohete, en un canal de voz o en un chat) y abre "
                  "**Quintetmon**: elige tu primer Pokémon y juega todo con botones, solo o con quien esté ahí contigo."),
        "activity": ("3. Alertas",
                     "En el juego, **Perfil > Alertas por MD** hace que el bot te escriba cuando aparece tu legendario o un "
                     "jefe mundial, o cuando tu recompensa diaria está lista."),
        "more": ("Más", "El juego se muestra en el idioma de tu Discord; puedes cambiarlo en Perfil."),
        "footer": "¡A divertirse!",
    },
}


def welcome_embed(lang):
    t = TEXT[lang if lang in TEXT else "en"]
    embed = discord.Embed(title=t["title"], description=t["intro"], color=discord.Color.gold())
    for key in ("setup", "start", "activity", "more"):
        name, value = t[key]
        embed.add_field(name=name, value=value, inline=False)
    embed.set_footer(text=t["footer"])
    return embed


def can_post(channel, me):
    perms = channel.permissions_for(me)
    return perms.send_messages and perms.embed_links


def welcome_channel(guild):
    """Where to say hello: the system channel, or else the first text channel the bot can write in."""
    me = guild.me
    system = guild.system_channel
    if system is not None and can_post(system, me):
        return system
    for channel in sorted(guild.text_channels, key=lambda c: c.position):
        if can_post(channel, me):
            return channel
    return None


@bot.listen("on_guild_join")
async def say_hello(guild):
    channel = welcome_channel(guild)
    if channel is None:
        LOGGER.info("Joined %s but found no channel to say hello in", guild.name)
        return
    try:
        await channel.send(embed=welcome_embed(lang_from_locale(getattr(guild, "preferred_locale", None))))
        LOGGER.info("Joined %s: welcome message sent", guild.name)
    except discord.HTTPException as e:
        LOGGER.warning("Could not send the welcome message in %s: %s", guild.name, e)


@bot.listen("on_guild_remove")
async def forget_guild(guild):
    """The bot left (or was removed from) a server: its announcement channel setting goes too."""
    from pokebot.database import db
    with db() as conn:
        conn.execute("DELETE FROM legend_channels WHERE guild_id = ?", (guild.id,))
