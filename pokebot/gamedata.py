"""Static game data: types, Mega stones, forms, natures, stat names, weather and field-effect tables."""

from __future__ import annotations

import discord


ALL_TYPE_NAMES = ["Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying",
                  "Psychic", "Bug", "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy"]


# ---- Forms ---------------------------------------------------------------------------------------------
# Mega stone -> (base species, PokeAPI form slug). Adding a new Mega is one line here (the stone item and its shop
# entry are generated from this table).
MEGA_STONES = {
    "venusaurite": ("venusaur", "venusaur-mega"), "charizardite-x": ("charizard", "charizard-mega-x"),
    "charizardite-y": ("charizard", "charizard-mega-y"), "blastoisinite": ("blastoise", "blastoise-mega"),
    "beedrillite": ("beedrill", "beedrill-mega"), "pidgeotite": ("pidgeot", "pidgeot-mega"),
    "alakazite": ("alakazam", "alakazam-mega"), "slowbronite": ("slowbro", "slowbro-mega"),
    "gengarite": ("gengar", "gengar-mega"), "kangaskhanite": ("kangaskhan", "kangaskhan-mega"),
    "pinsirite": ("pinsir", "pinsir-mega"), "gyaradosite": ("gyarados", "gyarados-mega"),
    "aerodactylite": ("aerodactyl", "aerodactyl-mega"), "mewtwonite-x": ("mewtwo", "mewtwo-mega-x"),
    "mewtwonite-y": ("mewtwo", "mewtwo-mega-y"), "ampharosite": ("ampharos", "ampharos-mega"),
    "steelixite": ("steelix", "steelix-mega"), "scizorite": ("scizor", "scizor-mega"),
    "heracronite": ("heracross", "heracross-mega"), "houndoominite": ("houndoom", "houndoom-mega"),
    "tyranitarite": ("tyranitar", "tyranitar-mega"), "sceptilite": ("sceptile", "sceptile-mega"),
    "blazikenite": ("blaziken", "blaziken-mega"), "swampertite": ("swampert", "swampert-mega"),
    "gardevoirite": ("gardevoir", "gardevoir-mega"), "sablenite": ("sableye", "sableye-mega"),
    "mawilite": ("mawile", "mawile-mega"), "aggronite": ("aggron", "aggron-mega"),
    "medichamite": ("medicham", "medicham-mega"), "manectite": ("manectric", "manectric-mega"),
    "sharpedonite": ("sharpedo", "sharpedo-mega"), "cameruptite": ("camerupt", "camerupt-mega"),
    "altarianite": ("altaria", "altaria-mega"), "banettite": ("banette", "banette-mega"),
    "absolite": ("absol", "absol-mega"), "glalitite": ("glalie", "glalie-mega"),
    "salamencite": ("salamence", "salamence-mega"), "metagrossite": ("metagross", "metagross-mega"),
    "latiasite": ("latias", "latias-mega"), "latiosite": ("latios", "latios-mega"),
    "lopunnite": ("lopunny", "lopunny-mega"), "garchompite": ("garchomp", "garchomp-mega"),
    "lucarionite": ("lucario", "lucario-mega"), "abomasite": ("abomasnow", "abomasnow-mega"),
    "galladite": ("gallade", "gallade-mega"), "audinite": ("audino", "audino-mega"),
    "diancite": ("diancie", "diancie-mega"),
    # Legends Z-A and Mega Dimension (abilities from Pokemon Champions; Mega Darkrai, Magearna, Zeraora, Tatsugiri and
    # Zygarde wait for Regulation M-D)
    "clefablite": ("clefable", "clefable-mega"),
    "victreebelite": ("victreebel", "victreebel-mega"),
    "starminite": ("starmie", "starmie-mega"),
    "dragoninite": ("dragonite", "dragonite-mega"),
    "meganiumite": ("meganium", "meganium-mega"),
    "feraligite": ("feraligatr", "feraligatr-mega"),
    "skarmorite": ("skarmory", "skarmory-mega"),
    "froslassite": ("froslass", "froslass-mega"),
    "emboarite": ("emboar", "emboar-mega"),
    "excadrite": ("excadrill", "excadrill-mega"),
    "scolipite": ("scolipede", "scolipede-mega"),
    "scraftinite": ("scrafty", "scrafty-mega"),
    "eelektrossite": ("eelektross", "eelektross-mega"),
    "chandelurite": ("chandelure", "chandelure-mega"),
    "chesnaughtite": ("chesnaught", "chesnaught-mega"),
    "delphoxite": ("delphox", "delphox-mega"),
    "greninjite": ("greninja", "greninja-mega"),
    "pyroarite": ("pyroar", "pyroar-mega"),
    "floettite": ("floette", "floette-mega"),
    "malamarite": ("malamar", "malamar-mega"),
    "barbaracite": ("barbaracle", "barbaracle-mega"),
    "dragalgite": ("dragalge", "dragalge-mega"),
    "hawluchanite": ("hawlucha", "hawlucha-mega"),
    "drampanite": ("drampa", "drampa-mega"),
    "falinksite": ("falinks", "falinks-mega"),
    "chimechite": ("chimecho", "chimecho-mega"),
    "staraptite": ("staraptor", "staraptor-mega"),
    "golurkite": ("golurk", "golurk-mega"),
    "crabominite": ("crabominable", "crabominable-mega"),
    "golisopite": ("golisopod", "golisopod-mega"),
    "scovillainite": ("scovillain", "scovillain-mega"),
    "glimmoranite": ("glimmora", "glimmora-mega"),
    "baxcalibrite": ("baxcalibur", "baxcalibur-mega"),
    "heatranite": ("heatran", "heatran-mega"),
    "raichunite-x": ("raichu", "raichu-mega-x"),
    "raichunite-y": ("raichu", "raichu-mega-y"),
    "absolite-z": ("absol", "absol-mega-z"),
    "garchompite-z": ("garchomp", "garchomp-mega-z"),
    "lucarionite-z": ("lucario", "lucario-mega-z"),
    "meowsticite": ("meowstic", "meowstic-male-mega"),
}


# Primal Reversion happens automatically on entry while holding the orb.
PRIMAL_ORBS = {"red-orb": ("groudon", "groudon-primal"), "blue-orb": ("kyogre", "kyogre-primal")}
# Sinnoh's legendary orbs: held by their own Pokemon, its moves of these types are 1.2x stronger (forms come from !form)
LEGEND_ORBS = {"adamant-orb": ("dialga", ("Dragon", "Steel")), "lustrous-orb": ("palkia", ("Dragon", "Water")),
               "griseous-orb": ("giratina", ("Dragon", "Ghost"))}
LEGEND_ORB_PRICE = 20000


# Mega Rayquaza needs no stone, only the move.
MEGA_BY_MOVE = {"rayquaza": ("rayquaza-mega", "dragon-ascent")}


MEGA_STONE_PRICE, PRIMAL_ORB_PRICE = 8000, 20000


# Primal weathers never time out and are only cleared when their holder leaves the field.
PRIMAL_ABILITIES = {"sun": "desolate-land", "rain": "primordial-sea", "wind": "delta-stream",
                    "royal": "born-to-rule"}           # (custom: the Royal Aura takes away the Water type's weaknesses)


# Ability-driven battle forms: species -> {form key: PokeAPI form slug}. Forms that fail to load are simply skipped.
BATTLE_FORMS = {
    "mimikyu": {"busted": "mimikyu-busted"}, "eiscue": {"noice": "eiscue-noice"},
    "aegislash": {"blade": "aegislash-blade"}, "darmanitan": {"zen": "darmanitan-zen"},
    "wishiwashi": {"school": "wishiwashi-school"}, "morpeko": {"hangry": "morpeko-hangry"},
    "castform": {"sunny": "castform-sunny", "rainy": "castform-rainy", "snowy": "castform-snowy"},
    "cramorant": {"gulping": "cramorant-gulping", "gorging": "cramorant-gorging"},
    "minior": {},        # the Core form slug depends on the colour, resolved in attach_forms()
    "palafin": {"hero": "palafin-hero"},                 # Zero to Hero: after it switches out once
    "zygarde": {"complete": "zygarde-complete"},         # Power Construct: at half HP or less
    "meloetta": {"pirouette": "meloetta-pirouette"},     # Relic Song: Aria <-> Pirouette
    "greninja": {"ash": "greninja-ash"},                 # Battle Bond (Gen 7): Ash-Greninja after it knocks one out
}
# Abilities of event Pokemon only (Battle Bond Greninja): never rolled for a wild / generated Pokemon, never reached or left
# with an Ability Capsule / Patch; always male and never shiny, as the event one.
EVENT_ABILITIES = {"battle-bond"}


# ---- Terastallization specials ---------------------------------------------------------------------------
# Ogerpon's Tera Type is fixed by its mask; Terastallizing turns its ability into Embody Aspect, which raises one stat.
# Keys are the PokeAPI forms (a mask is a form): (Tera Type, raised stat).
OGERPON_MASKS = {
    "ogerpon": ("Grass", "spe"),                      # Teal Mask
    "ogerpon-wellspring-mask": ("Water", "spd"),
    "ogerpon-hearthflame-mask": ("Fire", "atk"),
    "ogerpon-cornerstone-mask": ("Rock", "def"),
}
# Terapagos: Tera Shift turns it into its Terastal Form (Tera Shell) as soon as it enters a battle; it can only Terastallize
# into the Stellar type, which turns it into its Stellar Form (Teraform Zero).
NO_TERA_SPECIES = set()
BATTLE_FORMS["terapagos"] = {"terastal": "terapagos-terastal", "stellar": "terapagos-stellar"}

# Stellar: the Pokemon keeps its own types; the first move of each type it uses gets a one-time boost (2x for its own types,
# 1.2x for the others), every time for Terapagos. Not a type in the chart: only Stellar Tera Blast / Tera Starstorm use it.
STELLAR = "Stellar"


def fixed_tera_type(form_name):
    """The Tera Type a Pokemon must have (Ogerpon's masks, Terapagos), or None when it is free."""
    if str(form_name or "").startswith("terapagos"):
        return STELLAR
    mask = OGERPON_MASKS.get(form_name)
    return mask[0] if mask else None


# Arceus' plates: Multitype makes the holder that type; Judgment takes it; a plate also powers its type's moves by 1.2x.
PLATES = {
    "flame-plate": "Fire", "splash-plate": "Water", "zap-plate": "Electric", "meadow-plate": "Grass",
    "icicle-plate": "Ice", "fist-plate": "Fighting", "toxic-plate": "Poison", "earth-plate": "Ground",
    "sky-plate": "Flying", "mind-plate": "Psychic", "insect-plate": "Bug", "stone-plate": "Rock",
    "spooky-plate": "Ghost", "draco-plate": "Dragon", "dread-plate": "Dark", "iron-plate": "Steel", "pixie-plate": "Fairy",
}
# Silvally's memories: RKS System makes the holder that type; Multi-Attack takes it (no power boost).
MEMORIES = {f"{t.lower()}-memory": t for t in ALL_TYPE_NAMES if t != "Normal"}
CHOICE_ITEMS = {"choice-band", "choice-specs", "choice-scarf"}


# Forms that revert to the normal form when the Pokemon switches out (the rest last until the battle ends).
TEMP_FORMS = {"blade", "zen", "school", "sunny", "rainy", "snowy", "hangry", "gulping", "gorging"}


FORM_BADGES = {"mega": "MEGA", "busted": "BUSTED", "noice": "NOICE FACE", "blade": "BLADE", "zen": "ZEN",
               "school": "SCHOOL", "core": "CORE", "hangry": "HANGRY", "sunny": "SUNNY", "rainy": "RAINY",
               "snowy": "SNOWY", "gulping": "GULPING", "gorging": "GORGING"}


# Gender is stored as plain text: "M", "F" or "-" (genderless).
GENDER_MALE, GENDER_FEMALE, GENDER_NONE = "M", "F", "-"


NATURES = {
    "Hardy":   {"plus": None, "minus": None},   "Lonely":  {"plus": "attack", "minus": "defense"},
    "Brave":   {"plus": "attack", "minus": "speed"},     "Adamant": {"plus": "attack", "minus": "special-attack"},
    "Naughty": {"plus": "attack", "minus": "special-defense"}, "Bold":    {"plus": "defense", "minus": "attack"},
    "Docile":  {"plus": None, "minus": None},   "Relaxed": {"plus": "defense", "minus": "speed"},
    "Impish":  {"plus": "defense", "minus": "special-attack"}, "Lax":     {"plus": "defense", "minus": "special-defense"},
    "Timid":   {"plus": "speed", "minus": "attack"},     "Hasty":   {"plus": "speed", "minus": "defense"},
    "Serious": {"plus": None, "minus": None},   "Jolly":   {"plus": "speed", "minus": "special-attack"},
    "Naive":   {"plus": "speed", "minus": "special-defense"}, "Modest":  {"plus": "special-attack", "minus": "attack"},
    "Mild":    {"plus": "special-attack", "minus": "defense"}, "Quiet":   {"plus": "special-attack", "minus": "speed"},
    "Bashful": {"plus": None, "minus": None},   "Rash":    {"plus": "special-attack", "minus": "special-defense"},
    "Calm":    {"plus": "special-defense", "minus": "attack"}, "Gentle":  {"plus": "special-defense", "minus": "defense"},
    "Sassy":   {"plus": "special-defense", "minus": "speed"}, "Careful": {"plus": "special-defense", "minus": "special-attack"},
    "Quirky":  {"plus": None, "minus": None},
}

# natures nobody hunts for: the neutral ones and Lax / Gentle (+Def -SpD / +SpD -Def). Never rolled on a new Pokemon
# (build_pokemon), free on the Training page (quintetos.plan).
FREE_NATURES = ("Hardy", "Docile", "Serious", "Bashful", "Quirky", "Lax", "Gentle")
ROLLED_NATURES = tuple(n for n in NATURES if n not in FREE_NATURES)


STAT_KEYS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]


MAX_EV_PER_STAT = 252


MAX_EV_TOTAL = 508          # (the games say 510; 508 = 252 + 252 + 4 leaves no wasted points)


# Battle stat stages use the SHORT keys below.
STAGE_KEYS = ("atk", "def", "spa", "spd", "spe", "acc", "eva")


STAT_NAME_MAP = {
    "hp": "hp", "attack": "atk", "defense": "def",
    "special-attack": "spa", "special-defense": "spd", "speed": "spe",
    "accuracy": "acc", "evasion": "eva",
}


STAT_LABELS = {
    "hp": "HP", "attack": "Atk", "defense": "Def", "special-attack": "SpA",
    "special-defense": "SpD", "speed": "Spe", "acc": "Acc", "eva": "Eva",
    "atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe",
}


CRIT_CHANCES = [1 / 24, 1 / 8, 1 / 2, 1.0]          # Gen 7+ crit stages


TYPE_BUTTON_STYLES = {
    "Water": discord.ButtonStyle.primary, "Ice": discord.ButtonStyle.primary,
    "Flying": discord.ButtonStyle.primary, "Dragon": discord.ButtonStyle.primary,
    "Grass": discord.ButtonStyle.success, "Bug": discord.ButtonStyle.success,
    "Poison": discord.ButtonStyle.success, "Fire": discord.ButtonStyle.danger,
    "Electric": discord.ButtonStyle.danger, "Fighting": discord.ButtonStyle.danger,
}


WEATHER_NAMES = {
    "rain": "Rain", "sun": "Harsh Sunlight",
    "sand": "Sandstorm", "snow": "Snow", "wind": "Strong Winds", "royal": "Royal Aura",
    "electric": "Electric Terrain", "grassy": "Grassy Terrain",
    "psychic": "Psychic Terrain", "misty": "Misty Terrain",
}


WEATHER_END = {
    "rain": "The rain stopped.", "sun": "The sunlight faded.",
    "sand": "The sandstorm subsided.", "snow": "The snow stopped.", "wind": "The mysterious strong winds dissipated.",
    "royal": "The royal aura faded.",
    "electric": "The electric terrain faded.", "grassy": "The grassy terrain faded.",
    "psychic": "The psychic terrain faded.", "misty": "The misty terrain faded.",
}


SIDE_TIMERS = [("reflect", "Reflect"), ("light-screen", "Light Screen"), ("aurora-veil", "Aurora Veil"),
               ("safeguard", "Safeguard"), ("mist", "Mist"), ("tailwind", "Tailwind")]


SIDE_TURNS = {"reflect": 5, "light-screen": 5, "aurora-veil": 5, "safeguard": 5, "mist": 5, "tailwind": 4}


STATUS_IMMUNE_TYPES = {
    "brn": ("Fire",), "psn": ("Poison", "Steel"), "tox": ("Poison", "Steel"),
    "par": ("Electric",), "frz": ("Ice",), "slp": (), "conf": (),
}
