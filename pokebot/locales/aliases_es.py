"""Spanish names: of the commands (the bot's texts that still name one use the Spanish name, i18n.spanish_commands) and
of the types (typed in searches, shown in Spanish). Accents and capitals never matter (normalize_name folds them).
"""

# English command name -> Spanish names. The first one is the name Spanish texts use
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
    "swapmoves": ["ordenarmovs", "cambiarmovs"],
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
    "alerts": ["alertas", "avisos"],
    "play": ["jugar", "actividad"],
    "expshare": ["repartirexp", "repartirexperiencia", "compartirexp", "expcompartida"],
    "language": ["idioma", "lenguaje"],
    "evtower": ["torreev", "torreevs", "torre"],
}

# Spanish type name (accents and capitals never matter) -> English type, for `!explore <tipo>`
TYPE_ALIASES = {
    "normal": "Normal", "fuego": "Fire", "agua": "Water", "electrico": "Electric", "planta": "Grass", "hierba": "Grass",
    "hielo": "Ice", "lucha": "Fighting", "veneno": "Poison", "tierra": "Ground", "volador": "Flying",
    "psiquico": "Psychic", "bicho": "Bug", "roca": "Rock", "fantasma": "Ghost", "dragon": "Dragon",
    "siniestro": "Dark", "acero": "Steel", "hada": "Fairy",
}

# English type -> its Spanish name, to show (`!explore` hints, the Activity's type menu)
TYPE_NAMES_ES = {
    "Normal": "Normal", "Fire": "Fuego", "Water": "Agua", "Electric": "Eléctrico", "Grass": "Planta", "Ice": "Hielo",
    "Fighting": "Lucha", "Poison": "Veneno", "Ground": "Tierra", "Flying": "Volador", "Psychic": "Psíquico", "Bug": "Bicho",
    "Rock": "Roca", "Ghost": "Fantasma", "Dragon": "Dragón", "Dark": "Siniestro", "Steel": "Acero", "Fairy": "Hada",
}


def type_name(english, lang):
    """A type's name in `lang`."""
    return TYPE_NAMES_ES.get(english, english) if lang == "es" else english

