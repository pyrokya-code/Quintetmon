"""World bosses: competitive teams written in Pokemon Showdown's export format (what pokepast.es shows), fought at a fixed
level by the AI. Add a boss by pasting its team into BOSSES; parse_showdown() turns the text into battle-ready Pokemon.

    Groudon-Primal @ Red Orb          species (a "-Primal" / "Arceus-<Type>" name becomes the base species + its item)
    Ability: Drought                  Tera Type: Ground      EVs: 248 HP / 68 Def / 192 SpD
    Relaxed Nature                    IVs: 0 Atk             - Stealth Rock   (up to four moves)

The battle itself is views/boss_battle.py, the spawns and !boss are cmds/boss.py.
"""

from __future__ import annotations

import asyncio
import re

from pokebot.api import normalize_name
from pokebot.builder import attach_forms, build_pokemon

BOSS_LEVEL = 100

STAT_KEYS = {"hp": "hp", "atk": "attack", "def": "defense", "spa": "special-attack", "spd": "special-defense", "spe": "speed"}

# Showdown species names that are a held item's effect here, not a separate Pokemon, or whose plain name PokeAPI only
# knows with its default form ("Landorus" = landorus-incarnate)
SPECIES_ALIASES = {
    "groudon-primal": "groudon", "kyogre-primal": "kyogre",
    "landorus": "landorus-incarnate", "thundurus": "thundurus-incarnate", "tornadus": "tornadus-incarnate",
    "enamorus": "enamorus-incarnate", "keldeo": "keldeo-ordinary", "deoxys": "deoxys-normal",
    "giratina": "giratina-altered", "shaymin": "shaymin-land", "meloetta": "meloetta-aria", "darmanitan": "darmanitan-standard",
    "aegislash": "aegislash-shield", "zygarde": "zygarde-50", "wishiwashi": "wishiwashi-solo", "lycanroc": "lycanroc-midday",
    "mimikyu": "mimikyu-disguised", "toxtricity": "toxtricity-amped", "urshifu": "urshifu-single-strike",
    "eiscue": "eiscue-ice", "morpeko": "morpeko-full-belly", "oricorio": "oricorio-baile", "minior": "minior-red-meteor",
    "pumpkaboo": "pumpkaboo-average", "gourgeist": "gourgeist-average", "wormadam": "wormadam-plant",
    "basculin": "basculin-red-striped", "palafin": "palafin-zero", "tatsugiri": "tatsugiri-curly",
    "maushold": "maushold-family-of-four", "dudunsparce": "dudunsparce-two-segment",
    "squawkabilly": "squawkabilly-green-plumage",
    "greninja-bond": "greninja", "pikachu-kalos": "pikachu-kalos-cap",
    "necrozma-dusk-mane": "necrozma-dusk", "necrozma-dawn-wings": "necrozma-dawn",
}
GENDERED_FORMS = {"indeedee", "meowstic", "basculegion", "oinkologne"}       # PokeAPI: indeedee-male / indeedee-female


BOSSES = {
    "primordial-champion": {
        "name": "Primordial Champion",
        "level": BOSS_LEVEL,
        "coins": 30_000,
        "team": """
Groudon-Primal @ Red Orb
Ability: Drought
Tera Type: Ground
EVs: 248 HP / 68 Def / 192 SpD
Relaxed Nature
- Stealth Rock
- Precipice Blades
- Rock Tomb
- Overheat

Yveltal @ Choice Scarf
Ability: Dark Aura
Tera Type: Dark
EVs: 120 HP / 164 Def / 224 Spe
Timid Nature
- Foul Play
- Toxic
- U-turn
- Defog

Arceus-Ground @ Earth Plate
Ability: Multitype
Tera Type: Ground
EVs: 248 HP / 108 Def / 28 SpA / 124 Spe
Bold Nature
IVs: 0 Atk
- Judgment
- Ice Beam
- Toxic
- Recover

Zacian-Crowned @ Rusted Sword
Ability: Intrepid Sword
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Behemoth Blade
- Swords Dance
- Close Combat
- Wild Charge

Marshadow @ Life Orb
Ability: Technician
Tera Type: Ghost
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Spectral Thief
- Close Combat
- Rock Tomb
- Shadow Sneak

Kyogre-Primal @ Blue Orb
Ability: Primordial Sea
EVs: 248 HP / 236 Def / 24 SpD
Bold Nature
IVs: 0 Atk
- Calm Mind
- Rest
- Scald
- Ice Beam
""",
    },
    # Ash: a National Dex AG hyper offense team (Geysers' "Misc. HO", Smogon's NatDex AG Team Bazaar) with his partners
    # in two slots that do the same job: Battle Bond Greninja (Choice Specs) for Aerodactyl's slot and Pikachu
    # (Kalos cap, 650 base stats, Light Ball, Tera Normal) for the fast physical cleaner with priority (Marshadow).
    "ash": {
        "name": "Ash",
        "trainer": "ash",                             # his sprite in the battle (Showdown's trainer sprites)
        "music": "xy-rival",                          # his battle theme (one of Showdown's tracks, music.py)
        "level": BOSS_LEVEL,
        "coins": 30_000,
        "first_win": {"species": 658, "ability": "Battle Bond", "level": 50, "name": "Greninja (Battle Bond)"},
        # his Pikachu is no ordinary one: base stats totalling 650 (a physical cleaner, fast)
        "tera_on": "pikachu",                         # his Tera goes to Pikachu, always (Tera Normal)
        "base_stats": {"pikachu": {"hp": 80, "attack": 140, "defense": 80, "special-attack": 110,
                                   "special-defense": 90, "speed": 150}},
        "team": """
Greninja-Bond @ Choice Specs
Ability: Battle Bond
EVs: 4 Atk / 252 SpA / 252 Spe
Timid Nature
- Hydro Pump
- Dark Pulse
- Ice Beam
- Water Shuriken

Rayquaza-Mega @ Life Orb
Ability: Delta Stream
EVs: 252 Atk / 4 SpD / 252 Spe
Adamant Nature
- Extreme Speed
- Dragon Dance
- Dragon Ascent
- V-create

Necrozma-Dusk-Mane @ Ultranecrozium Z
Ability: Prism Armor
EVs: 4 HP / 252 Atk / 28 Def / 224 Spe
Jolly Nature
- Swords Dance
- Photon Geyser
- Rock Blast
- Earthquake

Arceus @ Life Orb
Ability: Multitype
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Extreme Speed
- Earthquake
- Shadow Claw

Pikachu-Kalos (M) @ Light Ball
Ability: Static
Tera Type: Normal
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Volt Tackle
- Extreme Speed
- Fake Out
- Knock Off

Xerneas @ Power Herb
Ability: Fairy Aura
EVs: 188 HP / 252 SpA / 68 Spe
Modest Nature
IVs: 0 Atk
- Geomancy
- Moonblast
- Focus Blast
- Psyshock
""",
    },
}

# What a win pays besides the boss's coins: one of these, at random


def species_slug(name):
    slug = normalize_name(name)
    if slug.startswith("arceus-"):                  # Arceus' type comes from its plate (Multitype)
        return "arceus"
    mega = re.match(r"^(.+?)-mega(-[xy])?$", slug)
    if mega:                                        # "Charizard-Mega-X @ Charizardite X": its stone Mega Evolves it
        return mega.group(1)
    if slug in ("ogerpon-wellspring", "ogerpon-hearthflame", "ogerpon-cornerstone"):
        return f"{slug}-mask"                       # PokeAPI's names for Ogerpon's masked forms
    return SPECIES_ALIASES.get(slug, slug)



def parse_stats(text, default):
    """'248 HP / 68 Def / 192 SpD' -> {"hp": 248, "defense": 68, ...} starting from `default` for every stat."""
    out = {key: default for key in STAT_KEYS.values()}
    for part in text.split("/"):
        m = re.match(r"\s*(\d+)\s+(\w+)", part)
        if m and m.group(2).lower() in STAT_KEYS:
            out[STAT_KEYS[m.group(2).lower()]] = int(m.group(1))
    return out


def parse_showdown(text):
    """A Showdown team export -> list of dicts (species, item, ability, tera_type, evs, ivs, nature, moves, shiny, gender)."""
    team = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
        if not lines:
            continue
        head, _, item = lines[0].partition(" @ ")
        gender = None
        g = re.search(r"\((M|F)\)\s*$", head)
        if g:
            gender, head = g.group(1), head[:g.start()].strip()
        nick = re.match(r"^(.*)\(([^()]+)\)\s*$", head)              # "Nickname (Species)"
        species = nick.group(2) if nick else head
        mon = {"species": species.strip(), "item": item.strip() or None, "ability": None, "tera_type": None,
               "evs": parse_stats("", 0), "ivs": parse_stats("", 31), "nature": "Hardy", "moves": [], "shiny": False,
               "gender": gender}
        for line in lines[1:]:
            low = line.lower()
            if low.startswith("ability:"):
                mon["ability"] = line.split(":", 1)[1].strip()
            elif low.startswith("tera type:"):
                mon["tera_type"] = line.split(":", 1)[1].strip().capitalize()
            elif low.startswith("evs:"):
                mon["evs"] = parse_stats(line.split(":", 1)[1], 0)
            elif low.startswith("ivs:"):
                mon["ivs"] = parse_stats(line.split(":", 1)[1], 31)
            elif low.endswith(" nature"):
                mon["nature"] = line.split()[0].capitalize()
            elif low.startswith("shiny:"):
                mon["shiny"] = "yes" in low
            elif line.startswith("-"):
                move = line[1:].strip()
                hp = re.match(r"(?i)^hidden power\s*\[(\w+)\]$", move)
                if hp:                              # "Hidden Power [Ice]": the move, with its type remembered
                    mon.setdefault("hidden_power", hp.group(1).capitalize())
                    move = "hidden-power"
                mon["moves"].append(normalize_name(move))
        team.append(mon)
    return team


async def build_boss_team(key):
    """The boss's team as battle-ready Pokemon at its level (forms such as Primal Reversion prepared). None if it fails."""
    boss = BOSSES[key]
    team = await build_showdown_team(boss["team"], boss["level"])
    from pokebot.engine.stats import apply_stats
    for poke in team or []:                           # a boss's own Pokemon with stats of their own (Ash's Pikachu)
        stats = boss.get("base_stats", {}).get(normalize_name(poke["species"]).split("-")[0])
        if stats:
            poke["base_stats"] = dict(stats)
            apply_stats(poke, heal_to_full=True)
    return team


async def build_showdown_team(text, level):
    """A team pasted in Showdown's format as battle-ready Pokemon at `level` (bosses, gym leaders). None if it fails."""
    specs = parse_showdown(text)

    async def one(spec):
        slug = species_slug(spec["species"])
        if slug in GENDERED_FORMS:
            slug = f"{slug}-{'female' if spec['gender'] == 'F' else 'male'}"
        ability = spec["ability"]
        if "-mega" in normalize_name(spec["species"]):      # "Diancie-Mega / Magic Bounce": that's the Mega's ability;
            ability = None                               # before it Mega Evolves it has its own (Clear Body)
        poke = await build_pokemon(slug, level=level, ivs=spec["ivs"], evs=spec["evs"],
                                   nature=spec["nature"], moves=spec["moves"][:4], ability=ability,
                                   held_item=normalize_name(spec["item"]) if spec["item"] else None,
                                   shiny=spec["shiny"], gender=spec["gender"], tera_type=spec["tera_type"],
                                   level_cap=level)
        if poke and spec.get("hidden_power"):     # Hidden Power keeps the type the paste gave it
            poke["moves"] = [{**m, "type": spec["hidden_power"], "name": f"Hidden Power [{spec['hidden_power']}]"}
                             if m["slug"] == "hidden-power" else m for m in poke["moves"]]
        if poke:
            await attach_forms(poke)
            poke["is_boss"] = True
        return poke

    team = await asyncio.gather(*(one(s) for s in specs))
    return None if not team or not all(team) else list(team)
