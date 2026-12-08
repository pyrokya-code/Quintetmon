"""Z-Moves (Gen 7): a Pokemon holding a Z-Crystal can turn one of its moves into a Z-Move, once per battle per trainer.

    type crystals     Firium Z & co.: any damaging move of that type becomes the type's Z-Move (Inferno Overdrive...), with a
                      power taken from the base move's power (Z_POWER_OVERRIDES for the moves the games price apart); a
                      status move of that type becomes its Z-version: the move itself plus a bonus (Z_STATUS_EFFECTS)
    signature         Pikanium Z & co.: one species + one move = its own Z-Move (SIGNATURE_Z), with its own power and effect
    rules             always hits, never makes contact, goes through Protect for a quarter of the damage, no secondary
                      effects of the base move; PP comes from the base move. It ignores Encore, Disable and Taunt, and
                      Encore / Disable fail on a Pokemon whose last move was a Z-Move. A Pokemon holding a Z-Crystal can't
                      Terastallize (like Mega Stones). Mega, Z and Tera can each be used once per battle, on different Pokemon.
    Ultra Burst       Dusk Mane / Dawn Wings Necrozma holding Ultranecrozium Z becomes Ultra Necrozma (its own button, not
                      the trainer's Mega); Light That Burns the Sky makes it Ultra Burst first if it hasn't yet.
    data              the Z powers priced apart and every Z status bonus come from Pokemon Showdown (zmoves_data.py).

z_move_for(poke, move) builds the Z-Move dict the engine plays; it is None when that move can't become one.
"""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.gamedata import ALL_TYPE_NAMES, MEMORIES, PLATES
from pokebot.movedata import make_move
from pokebot.zmoves_data import Z_POWER_OVERRIDES, Z_STATUS_DATA

Z_CRYSTAL_PRICE, SIGNATURE_Z_PRICE = 8000, 15000

TYPE_CRYSTALS = {
    "normalium-z": ("Normal", "Breakneck Blitz"), "fightinium-z": ("Fighting", "All-Out Pummeling"),
    "flyinium-z": ("Flying", "Supersonic Skystrike"), "poisonium-z": ("Poison", "Acid Downpour"),
    "groundium-z": ("Ground", "Tectonic Rage"), "rockium-z": ("Rock", "Continental Crush"),
    "buginium-z": ("Bug", "Savage Spin-Out"), "ghostium-z": ("Ghost", "Never-Ending Nightmare"),
    "steelium-z": ("Steel", "Corkscrew Crash"), "firium-z": ("Fire", "Inferno Overdrive"),
    "waterium-z": ("Water", "Hydro Vortex"), "grassium-z": ("Grass", "Bloom Doom"),
    "electrium-z": ("Electric", "Gigavolt Havoc"), "psychium-z": ("Psychic", "Shattered Psyche"),
    "icium-z": ("Ice", "Subzero Slammer"), "dragonium-z": ("Dragon", "Devastating Drake"),
    "darkinium-z": ("Dark", "Black Hole Eclipse"), "fairium-z": ("Fairy", "Twinkle Tackle"),
}
assert {t for t, _ in TYPE_CRYSTALS.values()} == set(ALL_TYPE_NAMES)

# crystal: (species it works for, base move, Z-Move name, type, class, power, extra fields)
SIGNATURE_Z = {
    "pikanium-z": (("pikachu",), "volt-tackle", "Catastropika", "Electric", "physical", 210, {}),
    "pikashunium-z": (("pikachu",), "thunderbolt", "10,000,000 Volt Thunderbolt", "Electric", "special", 195,
                      {"crit_rate": 2}),
    "aloraichium-z": (("raichu-alola",), "thunderbolt", "Stoked Sparksurfer", "Electric", "special", 175,
                      {"status_effect": "par", "effect_chance": 100}),
    "decidium-z": (("decidueye",), "spirit-shackle", "Sinister Arrow Raid", "Ghost", "physical", 180, {}),
    "incinium-z": (("incineroar",), "darkest-lariat", "Malicious Moonsault", "Dark", "physical", 180, {}),
    "primarium-z": (("primarina",), "sparkling-aria", "Oceanic Operetta", "Water", "special", 195, {}),
    "eevium-z": (("eevee",), "last-resort", "Extreme Evoboost", "Normal", "status", 0, {}),
    "snorlium-z": (("snorlax",), "giga-impact", "Pulverizing Pancake", "Normal", "physical", 210, {}),
    "mewnium-z": (("mew",), "psychic", "Genesis Supernova", "Psychic", "special", 185, {"z_after": "psychic-terrain"}),
    "tapunium-z": (("tapu-koko", "tapu-lele", "tapu-bulu", "tapu-fini"), "natures-madness", "Guardian of Alola", "Fairy",
                   "special", 0, {"fixed": "three-quarters"}),
    "marshadium-z": (("marshadow",), "spectral-thief", "Soul-Stealing 7-Star Strike", "Ghost", "physical", 195, {}),
    "kommonium-z": (("kommo-o",), "clanging-scales", "Clangorous Soulblaze", "Dragon", "special", 185,
                    {"stat_changes": [{"stat": s, "change": 1} for s in ("atk", "def", "spa", "spd", "spe")],
                     "stat_target": "user", "stat_chance": 100}),
    "lycanium-z": (("lycanroc",), "stone-edge", "Splintered Stormshards", "Rock", "physical", 190, {"z_after": "end-terrain"}),
    "mimikium-z": (("mimikyu",), "play-rough", "Let's Snuggle Forever", "Fairy", "physical", 190, {}),
    "solganium-z": (("solgaleo", "necrozma"), "sunsteel-strike", "Searing Sunraze Smash", "Steel", "physical", 200,
                    {"ignores_abilities": True}),
    "lunalium-z": (("lunala", "necrozma"), "moongeist-beam", "Menacing Moonraze Maelstrom", "Ghost", "special", 200,
                   {"ignores_abilities": True}),
    "ultranecrozium-z": (("necrozma-ultra",), "photon-geyser", "Light That Burns the Sky", "Psychic", "special", 200,
                         {"ignores_abilities": True, "best_attack_stat": True}),
}
SIGNATURE_SPECIES_NAMES = {"pikanium-z": "Pikachu", "pikashunium-z": "Pikachu", "aloraichium-z": "Alolan Raichu",
                           "tapunium-z": "the Tapus", "solganium-z": "Solgaleo", "lunalium-z": "Lunala",
                           "ultranecrozium-z": "Necrozma", "kommonium-z": "Kommo-o"}

# Base power -> Z power, as in the games (moves priced apart are in Z_POWER_OVERRIDES)
Z_POWER_STEPS = ((140, 200), (130, 195), (120, 190), (110, 185), (100, 180), (90, 175), (80, 160), (70, 140), (60, 120))


def z_power(move):
    slug = move.get("slug", "")
    if slug in Z_POWER_OVERRIDES:
        return Z_POWER_OVERRIDES[slug]
    power = move.get("power") or 0
    for floor, z in Z_POWER_STEPS:
        if power >= floor:
            return z
    return 100


# ---- Z status moves: the move itself plus a bonus for the user (zmoves_data.Z_STATUS_DATA) -------------------------
def _effect(entry):
    kind = entry[0]
    return {"kind": kind, "stats": entry[1]} if kind == "boost" else {"kind": kind}


Z_STATUS_EFFECTS = {slug: _effect(entry) for slug, entry in Z_STATUS_DATA.items()}
Z_STATUS_EFFECTS["extreme-evoboost"] = {"kind": "boost", "stats": {s: 2 for s in ("atk", "def", "spa", "spd", "spe")}}


# ---- what a Pokemon can do with its crystal ------------------------------------------------------------------------
def multitype_type(item, ability):
    """Arceus' type from its held item: a plate (Judgment follows a plate whoever holds it), or - with Multitype, as
    in Sun / Moon - a type Z-Crystal (Fairium Z: Fairy). None for anything else."""
    item = normalize_name(item or "")
    if item in PLATES:
        return PLATES[item]
    if item in MEMORIES and normalize_name(ability or "") == "rks-system":       # Silvally's memory
        return MEMORIES[item]
    if item in TYPE_CRYSTALS and normalize_name(ability or "") == "multitype":
        return TYPE_CRYSTALS[item][0]
    return None


def held_crystal(poke):
    item = normalize_name(poke.get("held_item") or "")
    return item if item in TYPE_CRYSTALS or item in SIGNATURE_Z else None


def holds_z_crystal(poke):
    return held_crystal(poke) is not None


def crystal_type(poke):
    """The type of the Z-Crystal `poke` holds (Firium Z: Fire; a signature crystal: its Z-Move's type), or None."""
    item = held_crystal(poke)
    if item in TYPE_CRYSTALS:
        return TYPE_CRYSTALS[item][0]
    if item in SIGNATURE_Z:
        return SIGNATURE_Z[item][3]
    return None


def _species_ok(poke, species):
    forms = poke.get("forms") or {}
    names = {poke.get("species") or "", normalize_name(poke.get("name") or ""),
             (forms.get("base") or {}).get("name") or "", (forms.get(poke.get("form")) or {}).get("name") or ""}
    return any(n == s or n.startswith(s + "-") for n in names if n for s in species)


def z_move_for(poke, move):
    """The Z-Move `move` becomes for `poke` (with its held crystal), or None."""
    crystal = held_crystal(poke)
    if not crystal or not move or move.get("slug") == "struggle":
        return None
    if crystal in SIGNATURE_Z:
        species, base_slug, name, mtype, cls, power, extra = SIGNATURE_Z[crystal]
        ultra_pending = crystal == "ultranecrozium-z" and (poke.get("mega_info") or {}).get("kind") == "ultra" \
            and not poke.get("mega_done")
        if move["slug"] != base_slug or not (_species_ok(poke, species) or ultra_pending):
            return None
        if ultra_pending:
            extra = {**extra, "needs_ultra_burst": True}
        if cls == "status":                               # Extreme Evoboost: a pure stat boost
            return make_move(slug=normalize_name(name), name=name, power=0, accuracy=None, type=mtype, effect="z-boost",
                             target="user", makes_contact=False, z_base=move,
                             z_effect=Z_STATUS_EFFECTS["extreme-evoboost"], **{"class": "status"})
        return make_move(slug=normalize_name(name), name=name, power=power, accuracy=None, type=mtype, makes_contact=False,
                         z_base=move, z_signature=True, **{"class": cls}, **extra)
    ztype, zname = TYPE_CRYSTALS[crystal]
    mtype = move.get("type")
    if move.get("slug") == "judgment":                    # Arceus' Judgment takes its crystal's type: Twinkle Tackle...
        mtype = multitype_type(crystal, poke.get("ability")) or mtype
    if mtype != ztype:
        return None
    if move["class"] == "status":                         # Z-Swords Dance & co.: the move plus its Z bonus
        return {**move, "name": f"Z-{move['name']}", "z_base": move, "z_effect": Z_STATUS_EFFECTS.get(move["slug"])}
    return make_move(slug=normalize_name(zname), name=zname, power=z_power(move), accuracy=None, type=ztype,
                     makes_contact=False, z_base=move, **{"class": move["class"]})


def z_options(poke, moves=None):
    """{base move slug: Z-Move} for every move of `poke` that can become a Z-Move."""
    out = {}
    for m in (moves if moves is not None else poke.get("moves") or []):
        z = z_move_for(poke, m)
        if z is not None:
            out[m["slug"]] = z
    return out


def z_label(z):
    """A Z-Move as a button label: its name and power (status Z-Moves just their name)."""
    return (f"{z['name']} ({z['power']} PWR)" if z.get("power") else z["name"])[:80]


def can_z(poke, moves=None):
    return poke.get("current_hp", 0) > 0 and bool(z_options(poke, moves))


# ---- the shop entries ----------------------------------------------------------------------------------------------
def crystal_items():
    out = {}
    for slug, (t, zname) in TYPE_CRYSTALS.items():
        out[slug] = {"name": slug.replace("-z", " Z").replace("-", " ").title().replace(" Z", " Z"),
                     "price": Z_CRYSTAL_PRICE,
                     "desc": f"Turns one {t} move into a Z-Move ({zname}) once per battle. The holder can't Terastallize."}
    for slug, (species, base, zname, *_rest) in SIGNATURE_Z.items():
        who = SIGNATURE_SPECIES_NAMES.get(slug) or species[0].replace("-", " ").title()
        out[slug] = {"name": slug.replace("-z", " Z").replace("-", " ").title(), "price": SIGNATURE_Z_PRICE,
                     "desc": f"{who}'s {base.replace('-', ' ').title()} becomes {zname} once per battle. "
                             "The holder can't Terastallize."}
    return out
