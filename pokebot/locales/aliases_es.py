"""Spanish aliases: command names and route / type names players may type (item names are English only). Accents and capitals never matter
(normalize_name folds them), so `!caja`, `!CAJA` and `!cája` are the same word.

Add more in COMMAND_ALIASES / ROUTE_ALIASES / TYPE_ALIASES - `apply_command_aliases(bot)` registers the command ones at startup
and skips any alias that would clash with an existing command.
"""

# English command name -> Spanish aliases. The first one is the name Spanish players see in `!ayuda`
# (it may be the English name itself when that is what Spanish players say too, e.g. `!evs`, `!pokedex`).
COMMAND_ALIASES = {
    "register": ["registrar", "registro", "inscribir"],
    "starter": ["inicial", "elegirinicial"],
    "profile": ["perfil", "entrenador"],
    "nickname": ["apodo", "mote"],
    "help": ["ayuda", "comandos"],
    "party": ["equipo"],
    "box": ["caja", "almacen"],
    "info": ["datos", "resumen", "estadisticas"],
    "infobox": ["infocaja", "datoscaja"],
    "swap": ["cambiar", "intercambiarcaja"],
    "reorder": ["reordenar", "lider"],
    "deposit": ["depositar", "guardar"],
    "withdraw": ["retirar", "sacar"],
    "release": ["liberar", "soltar"],
    "moves": ["movimientos", "movs", "ataques"],
    "learn": ["aprender", "olvidar"],
    "evolve": ["evolucionar"],
    "evs": ["evs", "puntosesfuerzo", "esfuerzo"],
    "lowerevs": ["quitarevs", "borrarevs", "reiniciarevs"],
    "use": ["usar", "utilizar"],
    "loweriv": ["bajariv", "reduciriv"],
    "form": ["forma", "formas", "cambiarforma"],
    "pokedex": ["pokedex", "dex"],
    "search": ["buscar", "consultar"],
    "ability": ["habilidad", "habilidades"],
    "set": ["nivelcombate", "fijarnivel"],
    "shop": ["tienda", "pokemart", "pokétienda", "mercado"],
    "buy": ["comprar"],
    "bag": ["mochila", "bolsa", "objetos", "inventario"],
    "hold": ["equipar", "sostener", "llevar"],
    "unhold": ["desequipar", "quitarobjeto"],
    "battle": ["batalla", "combate", "luchar"],
    "explore": ["explorar", "ruta"],
    "routes": ["rutas"],
    "legendary": ["legendario", "legendarios"],
    "challenge": ["desafiar", "retar", "duelo"],
    "trade": ["intercambiar", "intercambio", "comerciar"],
    "offer": ["ofrecer", "oferta"],
    "canceltrade": ["cancelarintercambio", "cancelarcambio"],
    "ranked": ["clasificatoria", "rankeds", "competitivo"],
    "rank": ["rango", "elo", "miranking"],
    "leaderboard": ["clasificacion", "top", "tabla"],
    "daily": ["diario", "diaria", "recompensa"],
    "boss": ["jefe", "jefemundial"],
    "gym": ["gimnasio", "gimnasios", "lider", "lideres"],
    "badges": ["medallas", "medalla"],
    "vote": ["votar", "voto"],
    "legendchannel": ["canallegendario"],
    "expshare": ["repartirexp", "repartirexperiencia", "compartirexp", "expcompartida"],
    "language": ["idioma", "lenguaje"],
    "evtower": ["torreev", "torreevs", "torre"],
}

# Spanish words for the routes. Only names of routes that hold exactly that type are listed here; Spanish type names of
# every other type are in TYPE_ALIASES (they open a single-type trail, so `!explorar hada` is Fairy only).
ROUTE_ALIASES = {
    "salvaje": "wild-area", "zonasalvaje": "wild-area", "cualquiera": "wild-area", "aleatorio": "wild-area",
    "pradera": "meadow", "bosque": "meadow",
    "llanura": "plains", "llanuras": "plains",
    "lago": "lake", "agua": "lake", "mar": "lake",
    "volcan": "volcano", "fuego": "volcano",
    "central": "power-plant", "electrico": "power-plant", "electrica": "power-plant", "centralelectrica": "power-plant",
    "cueva": "cave", "caverna": "cave",
    "nieve": "snowfield", "hielo": "snowfield", "nevado": "snowfield",
    "lucha": "dojo",
    "torreencantada": "haunted-tower",
    "pantano": "swamp", "veneno": "swamp",
    "ruinas": "ruins",
    "fundicion": "foundry", "acero": "foundry",
    "guarida": "dragon-den", "dragon": "dragon-den",
}

# Spanish type name (accents and capitals never matter) -> English type, for `!explore <tipo>`
TYPE_ALIASES = {
    "normal": "Normal", "fuego": "Fire", "agua": "Water", "electrico": "Electric", "planta": "Grass", "hierba": "Grass",
    "hielo": "Ice", "lucha": "Fighting", "veneno": "Poison", "tierra": "Ground", "volador": "Flying",
    "psiquico": "Psychic", "bicho": "Bug", "roca": "Rock", "fantasma": "Ghost", "dragon": "Dragon",
    "siniestro": "Dark", "acero": "Steel", "hada": "Fairy",
}


def apply_command_aliases(bot):
    """Registers the Spanish aliases on the bot's commands. Returns how many were added."""
    from pokebot.api import normalize_name
    added = 0
    for name, aliases in COMMAND_ALIASES.items():
        command = bot.get_command(name)
        if command is None:
            continue
        for alias in aliases:
            alias = normalize_name(alias)
            if alias in bot.all_commands or alias == command.name:
                continue
            command.aliases = list(command.aliases) + [alias]
            bot.all_commands[alias] = command
            added += 1
    return added
