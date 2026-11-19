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
        "intro": "A Pokemon adventure right here in Discord: catch, train and battle with your friends.",
        "setup": ("1. Set up a channel (admins)",
                  "Run `!legendchannel #channel` in the channel you want: that's where the bot announces "
                  "**legendaries** and other special appearances. Without it, nobody finds out when they show up!"),
        "start": ("2. Start playing",
                  "`!register`, then `!starter <name>` to pick your first Pokemon (e.g. `!starter charmander`). "
                  "Then `!battle` or `!explore <type>` to find wild Pokemon. Slash commands (`/`) work too."),
        "activity": ("3. Play from the Activity",
                     "Prefer buttons to commands? Press the **Activities** button (the rocket) in a voice channel or a "
                     "chat and open **Quintetmon** to play with buttons, alone or with whoever is there with you."),
        "more": ("More", "`!help` lists every command. `!language es` switches to Spanish."),
        "footer": "Have fun!",
    },
    "es": {
        "title": "¡Gracias por agregar Quintetmon!",
        "intro": "Una aventura Pokémon dentro de Discord: captura, entrena y combate con tus amigos.",
        "setup": ("1. Configura un canal (administradores)",
                  "Usa `!canallegendario #canal` en el canal que quieras: ahí el bot anuncia los **legendarios** y "
                  "otras apariciones especiales. ¡Sin esto nadie se entera cuando aparecen!"),
        "start": ("2. Empieza a jugar",
                  "`!registrar` y después `!inicial <nombre>` para elegir tu primer Pokémon (p. ej. `!inicial "
                  "charmander`). Luego `!batalla` o `!explorar <tipo>` para buscar Pokémon salvajes. También "
                  "funcionan los comandos con `/`."),
        "activity": ("3. Juega desde la Actividad",
                     "¿Prefieres botones antes que comandos? Toca el botón de **Actividades** (el cohete) en un canal de "
                     "voz o en un chat y abre **Quintetmon** para jugar con botones, solo o con quien esté ahí contigo."),
        "more": ("Más", "`!ayuda` muestra todos los comandos. `!idioma en` cambia el bot a inglés."),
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
