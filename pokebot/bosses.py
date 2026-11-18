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

# Showdown species names that are a held item's effect here, not a separate Pokemon
SPECIES_ALIASES = {"groudon-primal": "groudon", "kyogre-primal": "kyogre"}


BOSSES = {
    "primordial-champion": {
        "name": "Primordial Champion",
        "level": BOSS_LEVEL,
        "coins": 50_000,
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
}

# What a win pays besides the boss's coins: one of these, at random
REWARD_ITEMS = ("gold-bottle-cap", "ability-patch", "stellar-tera-shard")


def species_slug(name):
    slug = normalize_name(name)
    if slug.startswith("arceus-"):                  # Arceus' type comes from its plate (Multitype)
        return "arceus"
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
                mon["moves"].append(normalize_name(line[1:].strip()))
        team.append(mon)
    return team


async def build_boss_team(key):
    """The boss's team as battle-ready Pokemon at its level (forms such as Primal Reversion prepared). None if it fails."""
    boss = BOSSES[key]
    return await build_showdown_team(boss["team"], boss["level"])


async def build_showdown_team(text, level):
    """A team pasted in Showdown's format as battle-ready Pokemon at `level` (bosses, gym leaders). None if it fails."""
    specs = parse_showdown(text)

    async def one(spec):
        poke = await build_pokemon(species_slug(spec["species"]), level=level, ivs=spec["ivs"], evs=spec["evs"],
                                   nature=spec["nature"], moves=spec["moves"][:4], ability=spec["ability"],
                                   held_item=normalize_name(spec["item"]) if spec["item"] else None,
                                   shiny=spec["shiny"], gender=spec["gender"], tera_type=spec["tera_type"],
                                   level_cap=level)
        if poke:
            await attach_forms(poke)
            poke["is_boss"] = True
        return poke

    team = await asyncio.gather(*(one(s) for s in specs))
    return None if not team or not all(team) else list(team)
