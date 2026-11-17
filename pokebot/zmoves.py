"""Z-Moves (Gen 7): a Pokemon holding a Z-Crystal can turn one of its moves into a Z-Move, once per battle per trainer.

    type crystals     Firium Z & co.: any damaging move of that type becomes the type's Z-Move (Inferno Overdrive...), with a
                      power taken from the base move's power (Z_POWER_OVERRIDES for the moves the games price apart); a
                      status move of that type becomes its Z-version: the move itself plus a bonus (Z_STATUS_EFFECTS)
    signature         Pikanium Z & co.: one species + one move = its own Z-Move (SIGNATURE_Z), with its own power and effect
    rules             always hits, never makes contact, goes through Protect for a quarter of the damage, no secondary
                      effects of the base move; PP comes from the base move. A Pokemon holding a Z-Crystal can't
                      Terastallize (like Mega Stones). Mega, Z and Tera can each be used once per battle, on different Pokemon.

z_move_for(poke, move) builds the Z-Move dict the engine plays; it is None when that move can't become one.
"""

from __future__ import annotations

from pokebot.api import normalize_name
from pokebot.gamedata import ALL_TYPE_NAMES
from pokebot.movedata import make_move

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
    "ultranecrozium-z": (("necrozma",), "photon-geyser", "Light That Burns the Sky", "Psychic", "special", 200,
                         {"ignores_abilities": True, "best_attack_stat": True}),
}
SIGNATURE_SPECIES_NAMES = {"pikanium-z": "Pikachu", "pikashunium-z": "Pikachu", "aloraichium-z": "Alolan Raichu",
                           "tapunium-z": "the Tapus", "solganium-z": "Solgaleo", "lunalium-z": "Lunala",
                           "ultranecrozium-z": "Necrozma", "kommonium-z": "Kommo-o"}

# Base power -> Z power, as in the games
Z_POWER_STEPS = ((55, 100), (65, 120), (75, 140), (85, 160), (95, 175), (100, 180), (110, 185), (125, 190), (130, 195))
Z_POWER_OVERRIDES = {
    "mega-drain": 120, "weather-ball": 160, "hex": 160, "gear-grind": 180, "v-create": 220, "flying-press": 170,
    "core-enforcer": 140, "return": 160, "frustration": 160, "low-kick": 160, "grass-knot": 160, "heavy-slam": 160,
    "heat-crash": 160, "electro-ball": 160, "gyro-ball": 160, "seismic-toss": 100, "night-shade": 100, "psywave": 100,
    "super-fang": 100, "natures-madness": 100, "endeavor": 160, "counter": 75, "mirror-coat": 100, "metal-burst": 100,
    "fissure": 180, "guillotine": 180, "horn-drill": 180, "sheer-cold": 180, "fling": 100, "magnitude": 140,
    "present": 100, "natural-gift": 160, "trump-card": 160, "punishment": 160, "reversal": 160, "flail": 160,
    "beat-up": 100, "spit-up": 100, "crush-grip": 190, "wring-out": 190, "eruption": 200, "water-spout": 200,
    "stored-power": 160, "power-trip": 160, "sonic-boom": 100, "dragon-rage": 100, "double-kick": 140,
    "bullet-seed": 140, "rock-blast": 140, "icicle-spear": 140, "pin-missile": 140, "tail-slap": 140,
    "double-hit": 140, "dual-chop": 100, "bonemerang": 100, "arm-thrust": 100, "fury-swipes": 100, "fury-attack": 100,
    "double-slap": 100, "comet-punch": 100, "barrage": 100, "spike-cannon": 100, "triple-kick": 120, "bone-rush": 140,
    "water-shuriken": 100, "scale-shot": 140, "triple-axel": 140, "surging-strikes": 140, "dragon-darts": 100,
}


def z_power(move):
    slug = move.get("slug", "")
    if slug in Z_POWER_OVERRIDES:
        return Z_POWER_OVERRIDES[slug]
    power = move.get("power") or 0
    if not power:
        return 100
    for limit, z in Z_POWER_STEPS:
        if power <= limit:
            return z
    return 200


# ---- Z status moves: the move itself plus a bonus for the user ------------------------------------------------------
def _boost(stat, n):
    return {"kind": "boost", "stats": {stat: n}}


Z_STATUS_EFFECTS = {}
for _stat, _n, _moves in (
        ("atk", 1, "bulk-up hone-claws howl laser-focus leer meditate odor-sleuth power-trick rototiller screech sharpen "
                   "tail-whip taunt topsy-turvy will-o-wisp work-up"),
        ("atk", 2, "mirror-move"), ("atk", 3, "splash"),
        ("def", 1, "aqua-ring baby-doll-eyes baneful-bunker block charm defend-order fairy-lock feather-dance "
                   "flower-shield grassy-terrain growl harden mat-block noble-roar pain-split play-nice poison-gas "
                   "poison-powder quick-guard reflect roar spider-web spikes spiky-shield stun-spore tearful-look tickle "
                   "venom-drench wide-guard withdraw"),
        ("spa", 1, "confuse-ray electrify embargo fake-tears gear-up gravity growth instruct ion-deluge metal-sound "
                   "mind-reader miracle-eye nightmare psychic-terrain reflect-type simple-beam soak sweet-kiss "
                   "teeter-dance telekinesis"),
        ("spa", 2, "heal-block psycho-shift"),
        ("spd", 1, "charge confide cosmic-power crafty-shield eerie-impulse entrainment flatter glare ingrain "
                   "light-screen magic-room magnetic-flux mean-look misty-terrain mud-sport spotlight thunder-wave "
                   "water-sport whirlwind wish wonder-room"),
        ("spd", 2, "aromatic-mist captivate imprison magic-coat powder"),
        ("spe", 1, "after-you aurora-veil electric-terrain gastro-acid grass-whistle guard-split guard-swap hail "
                   "hypnosis lock-on lovely-kiss power-split power-swap quash rain-dance role-play safeguard sandstorm "
                   "scary-face sing skill-swap sleep-powder speed-swap sticky-web string-shot sunny-day supersonic "
                   "toxic toxic-spikes trick worry-seed yawn snowscape"),
        ("spe", 2, "ally-switch"),
        ("acc", 1, "copycat defense-curl focus-energy mimic sand-attack trick-room"),
        ("eva", 1, "camouflage detect flash kinesis lucky-chant magnet-rise smokescreen")):
    for _m in _moves.split():
        Z_STATUS_EFFECTS[_m] = _boost(_stat, _n)
for _m in "celebrate conversion forests-curse geomancy happy-hour hold-hands purify sketch trick-or-treat".split():
    Z_STATUS_EFFECTS[_m] = {"kind": "boost", "stats": {s: 1 for s in ("atk", "def", "spa", "spd", "spe")}}
for _m in "acupressure foresight heart-swap sleep-talk tailwind".split():
    Z_STATUS_EFFECTS[_m] = {"kind": "crit"}
for _m in "belly-drum haze heal-bell mist psych-up refresh spite stockpile teleport transform conversion-2".split():
    Z_STATUS_EFFECTS[_m] = {"kind": "heal"}
for _m in ("acid-armor agility amnesia attract autotomize barrier baton-pass calm-mind coil cotton-guard cotton-spore "
           "dark-void disable double-team dragon-dance endure floral-healing follow-me heal-order heal-pulse "
           "helping-hand iron-defense kings-shield leech-seed milk-drink minimize moonlight morning-sun nasty-plot "
           "perish-song protect quiver-dance rage-powder recover rest rock-polish roost shell-smash shift-gear "
           "shore-up slack-off soft-boiled spore strength-sap substitute swagger swallow swords-dance synthesis "
           "tail-glow").split():
    Z_STATUS_EFFECTS[_m] = {"kind": "reset"}
Z_STATUS_EFFECTS["curse"] = {"kind": "curse"}
Z_STATUS_EFFECTS["extreme-evoboost"] = {"kind": "boost", "stats": {s: 2 for s in ("atk", "def", "spa", "spd", "spe")}}
del _stat, _n, _moves, _m


# ---- what a Pokemon can do with its crystal ------------------------------------------------------------------------
def held_crystal(poke):
    item = normalize_name(poke.get("held_item") or "")
    return item if item in TYPE_CRYSTALS or item in SIGNATURE_Z else None


def holds_z_crystal(poke):
    return held_crystal(poke) is not None


def _species_ok(poke, species):
    names = {poke.get("species") or "", normalize_name(poke.get("name") or ""),
             (((poke.get("forms") or {}).get("base") or {}).get("name") or "")}
    return any(n == s or n.startswith(s + "-") for n in names for s in species)


def z_move_for(poke, move):
    """The Z-Move `move` becomes for `poke` (with its held crystal), or None."""
    crystal = held_crystal(poke)
    if not crystal or not move or move.get("slug") == "struggle":
        return None
    if crystal in SIGNATURE_Z:
        species, base_slug, name, mtype, cls, power, extra = SIGNATURE_Z[crystal]
        if move["slug"] != base_slug or not _species_ok(poke, species):
            return None
        if cls == "status":                               # Extreme Evoboost: a pure stat boost
            return make_move(slug=normalize_name(name), name=name, power=0, accuracy=None, type=mtype, effect="z-boost",
                             target="user", makes_contact=False, z_base=move,
                             z_effect=Z_STATUS_EFFECTS["extreme-evoboost"], **{"class": "status"})
        return make_move(slug=normalize_name(name), name=name, power=power, accuracy=None, type=mtype, makes_contact=False,
                         z_base=move, z_signature=True, **{"class": cls}, **extra)
    ztype, zname = TYPE_CRYSTALS[crystal]
    if move.get("type") != ztype:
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
