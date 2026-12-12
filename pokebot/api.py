"""PokeAPI client: shared aiohttp session, memory + disk caching, parsing of species / moves / chains."""

from __future__ import annotations

import asyncio
import threading
import unicodedata

import aiohttp
from collections import OrderedDict

from pokebot.config import API, SPRITE_CACHE_SIZE
from pokebot.custom.registry import ABILITIES as CUSTOM_ABILITIES, CUSTOM_POKEMON, POKEMON_PATCHES
from pokebot.database import disk_get, disk_set
from pokebot.gamedata import STAT_NAME_MAP
from pokebot.movedata import (
    AILMENT_TO_STATUS,
    ALWAYS_CRIT_MOVES,
    BITING_MOVES,
    BULLET_MOVES,
    CLEARS_HAZARDS,
    COUNTER_MOVES,
    DYNAMIC_POWER_MOVES,
    FIRST_TURN_ONLY,
    FIXED_DAMAGE,
    FOE_KINDS,
    FORCE_SWITCH_DAMAGE,
    HP_RECOIL,
    NON_CONTACT_PHYSICAL,
    PIVOT_MOVES,
    PULSE_MOVES,
    PUNCHING_MOVES,
    RECHARGE_MOVES,
    SELF_KO_MOVES,
    SELF_VOLATILES,
    SLICING_MOVES,
    SLUG_EFFECTS,
    SPECIAL_CONTACT,
    STATIC_STAT_CHANGES,
    TRAPPING_MOVES,
    TWO_HIT_MOVES,
    TWO_TURN_MOVES,
    UNSPECIFIED_POWER_MOVES,
    CELEBRATE,
    make_move,
)


POKEMON_CACHE = OrderedDict()


MOVE_CACHE = OrderedDict()
MOVE_CACHE["celebrate"] = CELEBRATE     # hand-made move (PokeAPI has no effect data for it)


SPECIES_CACHE = OrderedDict()


CHAIN_CACHE = {}


class LRUCache:
    """A small thread-safe dict that forgets its least recently used entries past `maxsize` (battle images are drawn in
    worker threads, so the lock matters)."""

    def __init__(self, maxsize):
        self.maxsize, self._data, self._lock = max(1, maxsize), OrderedDict(), threading.Lock()

    def get(self, key, default=None):
        with self._lock:
            if key not in self._data:
                return default
            self._data.move_to_end(key)
            return self._data[key]

    def put(self, key, value):
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)

    def __contains__(self, key):
        with self._lock:
            return key in self._data

    def __len__(self):
        with self._lock:
            return len(self._data)

    def clear(self):
        with self._lock:
            self._data.clear()


SPRITE_CACHE = LRUCache(SPRITE_CACHE_SIZE)


_session = None


_api_sem = None


async def get_session():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))
    return _session


async def close_session():
    if _session is not None and not _session.closed:
        await _session.close()


async def fetch_json(url):
    """GET json with a concurrency limit (the !moves command can fire hundreds of lookups) and 1 retry."""
    global _api_sem
    if _api_sem is None:
        _api_sem = asyncio.Semaphore(8)
    s = await get_session()
    async with _api_sem:
        for attempt in range(2):
            try:
                async with s.get(url) as r:
                    if r.status == 200:
                        return await r.json()
                    if r.status == 404:
                        return None
            except Exception:
                pass
            await asyncio.sleep(0.5)
    return None


def normalize_name(value):
    """Lowercase slug: accents folded (poción -> pocion), spaces -> '-', dots and apostrophes dropped."""
    text = unicodedata.normalize("NFKD", str(value).strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.replace(" ", "-").replace(".", "").replace("'", "")


# Display names that a plain "dashes -> spaces, Title Case" would get wrong. Every value must turn back into its key
# through normalize_name, because stored names are matched that way (`!info mr-mime`, evolutions, box filters).
SPECIES_LABELS = {
    "ho-oh": "Ho-Oh", "porygon-z": "Porygon-Z", "jangmo-o": "Jangmo-o", "hakamo-o": "Hakamo-o", "kommo-o": "Kommo-o",
    "nidoran-f": "Nidoran-F", "nidoran-m": "Nidoran-M", "mr-mime": "Mr. Mime", "mime-jr": "Mime Jr.", "mr-rime": "Mr. Rime",
    "chi-yu": "Chi-Yu", "chien-pao": "Chien-Pao", "ting-lu": "Ting-Lu", "wo-chien": "Wo-Chien",
}


def species_label(name):
    """'zuper-ampharos' -> 'Zuper Ampharos', 'tapu-koko' -> 'Tapu Koko', 'mr-mime' -> 'Mr. Mime', 'pikachu' -> 'Pikachu'."""
    slug = normalize_name(name)
    return SPECIES_LABELS.get(slug) or slug.replace("-", " ").title()


def dig(d, *keys):
    for k in keys:
        d = (d or {}).get(k)
    return d or {}


# Newest game first: the level-up moves (and their levels) come from ONE version group; every other move the Pokemon
# could learn in any game (an older TM like Raichu's Zap Cannon in Gold / Silver, a tutor, an egg move, an old level-up
# move...) is in "other": it can be taught. Moves the engine doesn't know are left out later, as always.
VERSION_GROUP_PRIORITY = ["scarlet-violet", "the-teal-mask", "the-indigo-disk", "legends-arceus",
                          "brilliant-diamond-and-shining-pearl", "sword-shield", "ultra-sun-ultra-moon",
                          "sun-moon", "omega-ruby-alpha-sapphire", "x-y", "black-2-white-2", "black-white"]


def slim_pokemon(data):
    sprites = data.get("sprites", {})
    showdown = dig(sprites, "other", "showdown")
    anim = dig(sprites, "versions", "generation-v", "black-white", "animated")

    def pick(key):
        return showdown.get(key) or anim.get(key) or sprites.get(key)

    present = {v["version_group"]["name"] for m in data.get("moves", []) for v in m.get("version_group_details", [])}
    vg = next((g for g in VERSION_GROUP_PRIORITY if g in present), None)

    levelup, other = {}, []
    for m in data.get("moves", []):
        lvl, extra = None, False
        for v in m.get("version_group_details", []):
            method = v["move_learn_method"]["name"]
            if method == "level-up" and (not vg or v["version_group"]["name"] == vg):
                learned = v.get("level_learned_at", 0)
                if lvl is None or learned > 0:
                    lvl = learned
            else:
                extra = True                           # any other game or way (TM, tutor, egg, Light Ball egg...)
        if lvl is not None:
            levelup[m["move"]["name"]] = lvl
        elif extra:
            other.append(m["move"]["name"])

    std_abilities, hidden_abilities = [], []
    for a in data.get("abilities", []):
        ab_name = a["ability"]["name"].replace("-", " ").title()
        (hidden_abilities if a.get("is_hidden") else std_abilities).append(ab_name)

    return {
        "id": data["id"], "name": data["name"], "species": data["species"]["name"],
        "types": [t["type"]["name"].capitalize() for t in data["types"]],
        "weight": data.get("weight", 100), "base_exp": data.get("base_experience") or 100,
        "stats": {s["stat"]["name"]: s["base_stat"] for s in data["stats"]},
        "front": pick("front_default"), "back": pick("back_default"),
        "front_shiny": pick("front_shiny"), "back_shiny": pick("back_shiny"),
        "levelup": levelup, "other": sorted(other),
        "std_abilities": std_abilities or ["Overgrow"], "hidden_abilities": hidden_abilities,
    }


def slim_species(d):
    return {
        "capture_rate": d.get("capture_rate", 190),
        "legendary": bool(d.get("is_legendary") or d.get("is_mythical")),
        "growth": (d.get("growth_rate") or {}).get("name", "medium"),
        "evolution_chain": (d.get("evolution_chain") or {}).get("url"),
        "base_stage": d.get("evolves_from_species") is None,
        "gender_rate": d.get("gender_rate", 4),
        "evolves_from": (d.get("evolves_from_species") or {}).get("name"),
        "name": d.get("name"),
    }


def is_contact_move(slug, dmg_class):
    from pokebot.move_flags import FLAG_CONTACT, KNOWN_MOVES
    if slug in KNOWN_MOVES:                       # Showdown's data (move_flags.py)
        return slug in FLAG_CONTACT
    if dmg_class == "physical":
        return slug not in NON_CONTACT_PHYSICAL
    return slug in SPECIAL_CONTACT


_MOVE_TITLES = None


def move_title(slug):
    """A move's name as the games write it ("u-turn" -> "U-turn", "will-o-wisp" -> "Will-O-Wisp", from Showdown's
    data/dexinfo.json), else the slug in title case. Only a name that turns back into its slug (normalize_name)."""
    global _MOVE_TITLES
    if _MOVE_TITLES is None:
        import json
        from pathlib import Path
        try:
            data = json.loads((Path(__file__).parent / "data" / "dexinfo.json").read_text(encoding="utf-8"))
            _MOVE_TITLES = {m["id"]: m["name"] for m in data.get("moves", ())}
        except (OSError, ValueError):
            _MOVE_TITLES = {}
    plain = str(slug).replace("-", " ").title()
    name = _MOVE_TITLES.get(str(slug).replace("-", ""))
    return name if name and normalize_name(name) == slug else plain


def _with_fixes(slug, move):
    """The parsed move with movedata.MOVE_FIXES on top (what PokeAPI leaves out or has wrong)."""
    from pokebot.movedata import MOVE_FIXES
    move["name"] = move_title(slug)
    fix = MOVE_FIXES.get(slug)
    if fix:
        move.update({k: (list(v) if isinstance(v, list) else v) for k, v in fix.items()})
    return move


def parse_move(data):
    """Converts a PokeAPI move into the bot's move dict. Returns None for moves the engine can't run."""
    slug = data["name"]
    dmg_class = data["damage_class"]["name"]
    meta = data.get("meta") or {}
    category = (meta.get("category") or {}).get("name", "")
    target_name = (data.get("target") or {}).get("name", "selected-pokemon")
    on_user = target_name in ("user", "user-or-ally", "user-and-allies", "users-field")
    power = data.get("power") or 0
    fixed, counter = FIXED_DAMAGE.get(slug), COUNTER_MOVES.get(slug)

    if dmg_class == "status":
        stat_target = "user" if on_user else "target"
    elif slug in STATIC_STAT_CHANGES and STATIC_STAT_CHANGES[slug][1] == "user" or on_user or category == "damage+raise":
        stat_target = "user"
    elif category == "damage+lower" or data.get("stat_changes"):
        stat_target = "target"
    else:
        stat_target = None

    stat_changes = []
    for sc in data.get("stat_changes", []):
        key = STAT_NAME_MAP.get(sc["stat"]["name"])
        if key:
            stat_changes.append({"stat": key, "change": sc["change"]})
    if slug in STATIC_STAT_CHANGES:
        changes, stat_target = STATIC_STAT_CHANGES[slug]
        stat_changes = [{"stat": s, "change": c} for s, c in changes]
    elif slug == "tera-blast":
        stat_changes = []           # only a Stellar Tera Blast lowers its user's stats (engine/execution.py does it)
    elif dmg_class != "status" and stat_changes and all(c["change"] > 0 for c in stat_changes):
        stat_target = "user"        # an attack never raises its target's stats: Diamond Storm, Meteor Mash, Ancient Power...

    effect = arg = None
    target = "target"
    if dmg_class == "status":
        if slug in SLUG_EFFECTS:
            effect, arg = SLUG_EFFECTS[slug]
        elif category == "net-good-stats":
            effect = "stats"
        elif category == "swagger":
            effect = "swagger"
        elif category == "heal" and (meta.get("healing") or 0) > 0:
            # Heal Pulse / Floral Healing heal their target: in a single battle, the opposing Pokemon
            effect, arg = ("heal" if on_user else "heal-target"), meta["healing"] / 100
        elif category == "ailment":
            code = AILMENT_TO_STATUS.get((meta.get("ailment") or {}).get("name"))
            if code in ("par", "brn", "psn", "slp", "conf"):
                effect, arg = "ailment", code
        if slug in ("swagger", "flatter"):
            effect = "swagger"
        if effect is None and slug in STATIC_STAT_CHANGES:
            effect = "stats"                # Shell Smash, Victory Dance: PokeAPI files them as "unique"
        if effect is None or (effect in ("stats", "swagger") and not stat_changes):
            return None
        if effect == "volatile":
            target = "user" if arg in SELF_VOLATILES else "target"
        elif effect in FOE_KINDS:
            target = "target"
        elif effect == "stats":
            target = stat_target
        elif effect == "clear-hazards" and stat_changes:
            target = "target"          # Defog: -1 evasion on the foe, hazards cleared on both sides
        else:
            target = "user"
        power = 0
    elif not power:
        if slug in DYNAMIC_POWER_MOVES or slug in UNSPECIFIED_POWER_MOVES:     # power worked out in battle
            power = 40
        elif fixed is None and counter is None:
            return None

    status_effect = AILMENT_TO_STATUS.get((meta.get("ailment") or {}).get("name", "none"))
    if slug == "poison-fang":
        status_effect = "tox"
    ailment_chance = meta.get("ailment_chance") or 0
    if dmg_class != "status" and status_effect and ailment_chance == 0 and category == "damage+ailment":
        ailment_chance = 100
    min_hits, max_hits = meta.get("min_hits") or 1, meta.get("max_hits") or 1
    if slug in TWO_HIT_MOVES:
        min_hits = max_hits = 2

    return _with_fixes(slug, make_move(
        slug=slug, name=move_title(slug), power=power, accuracy=data.get("accuracy"),
        type=data["type"]["name"].capitalize(), **{"class": dmg_class},
        min_hits=min_hits, max_hits=max_hits, drain=meta.get("drain") or 0,
        crit_rate=3 if slug in ALWAYS_CRIT_MOVES else (meta.get("crit_rate") or 0),
        flinch_chance=meta.get("flinch_chance") or 0, priority=data.get("priority", 0),
        is_recharge=slug in RECHARGE_MOVES, is_trapping=slug in TRAPPING_MOVES,
        self_ko=slug in SELF_KO_MOVES, stat_target=stat_target, stat_chance=meta.get("stat_chance") or 100,
        stat_changes=stat_changes, status_effect=status_effect if dmg_class != "status" else None,
        effect_chance=ailment_chance, effect=effect, arg=arg, target=target, fixed=fixed, counter=counter,
        two_turn=slug in TWO_TURN_MOVES, pivot=slug in PIVOT_MOVES, pass_stats=slug == "baton-pass",
        force_switch=slug in FORCE_SWITCH_DAMAGE, clears_hazards=slug in CLEARS_HAZARDS,
        first_turn_only=slug in FIRST_TURN_ONLY, recoil_max=HP_RECOIL.get(slug, 0),
        makes_contact=is_contact_move(slug, dmg_class),
        is_slicing=slug in SLICING_MOVES, is_punching=slug in PUNCHING_MOVES, is_biting=slug in BITING_MOVES,
        is_bullet=slug in BULLET_MOVES, is_pulse=slug in PULSE_MOVES, pp=data.get("pp") or 10, pk_target=target_name))


async def cached_lookup(memory, kind, key, url, slim):
    if key in memory:
        return memory[key]
    hit, value = disk_get(f"{kind}:{key}")
    if not hit:
        data = await fetch_json(url)
        if data is None:
            return None
        value = slim(data)
        disk_set(f"{kind}:{key}", value)
    memory[key] = value
    return value


def apply_patch(value):
    """Merges custom/content.py `patch_pokemon(...)` data into a real species (new level-up moves, abilities...)."""
    patch = POKEMON_PATCHES.get(value["name"]) or POKEMON_PATCHES.get(value["species"])
    if not patch:
        return value
    value = {**value, "levelup": {**value["levelup"], **patch.get("levelup", {})},
             "other": sorted(set(value["other"]) | set(patch.get("other", ()))),
             "std_abilities": list(patch.get("std_abilities") or value["std_abilities"]),
             "hidden_abilities": list(patch.get("hidden_abilities") if patch.get("hidden_abilities") is not None
                                      else value["hidden_abilities"])}
    return value


async def custom_pokemon_base(key):
    """Data of a custom species / form (see custom/content.py `register_pokemon`), or None when `key` is not custom.
    Copies the species it is based on from PokeAPI (stats, sprites, learnset...) and applies your overrides on top."""
    recipe = CUSTOM_POKEMON.get(key)
    if not recipe:
        return None
    base = {}
    if recipe.get("based_on"):
        base = await get_pokemon_base(recipe["based_on"])
        if not base:
            return None
    value = {"levelup": {}, "other": [], "hidden_abilities": [], "front": None, "back": None,
             "front_shiny": None, "back_shiny": None, "weight": 100, "base_exp": 100, "std_abilities": ["Overgrow"],
             **base, **recipe["data"]}
    value.setdefault("species", recipe["slug"])
    if recipe.get("species_data"):                       # a brand new species: PokeAPI has no species record for it
        SPECIES_CACHE[value["species"]] = recipe["species_data"]
    return value


MOVE_LIST_CACHE = {}


# Pokemon Champions balance patch (Dec 2, 2026): new learnable moves for 34 species (Showdown's champions mod)
CHAMPIONS_MOVES = {
    "absol": ["psych-up"], "alakazam": ["psych-up"], "altaria": ["psych-up"], "annihilape": ["psych-up"],
    "audino": ["psych-up"], "beedrill": ["roost"], "castform": ["psych-up"], "cofagrigus": ["psych-up"],
    "drampa": ["psych-up"], "emboar": ["slack-off"], "emolga": ["tailwind"], "espeon": ["play-rough"],
    "flareon": ["play-rough"], "glaceon": ["play-rough"], "hydreigon": ["roost"], "jolteon": ["play-rough"],
    "leafeon": ["play-rough"], "liepard": ["psych-up"], "mawile": ["psych-up"], "mr-mime": ["psych-up"],
    "musharna": ["psych-up"], "roserade": ["psych-up"], "rotom": ["psych-up"], "rotom-fan": ["psych-up"],
    "rotom-frost": ["psych-up"], "rotom-heat": ["psych-up"], "rotom-mow": ["psych-up"], "rotom-wash": ["psych-up"],
    "slurpuff": ["psych-up"], "spiritomb": ["psych-up"], "starmie": ["psych-up"],
    "umbreon": ["play-rough", "wonder-room"], "vaporeon": ["play-rough"], "weavile": ["psych-up"],
}


def champions_moves(value):
    """The species' data with the Champions patch's new learnable moves in "other"."""
    new = set(CHAMPIONS_MOVES.get(value.get("name"), ())) - set(value["levelup"]) - set(value["other"])
    return {**value, "other": sorted(set(value["other"]) | new)} if new else value


# abilities PokeAPI leaves out: Zygarde 50% / 10% also have Power Construct (it turns Complete in battle)
ABILITY_FIXES = {"zygarde-50": ("Aura Break", "Power Construct"), "zygarde-10": ("Aura Break", "Power Construct"),
                 "zygarde": ("Aura Break", "Power Construct"),
                 "heatran-mega": ("Water Compaction",),
                 "greninja": ("Torrent", "Battle Bond")}         # Battle Bond Greninja (PokeAPI keeps it a separate variety)           # (Pokemon Champions; PokeAPI has none yet)


async def get_pokemon_base(key):
    key = normalize_name(key)
    if key in POKEMON_CACHE:
        return POKEMON_CACHE[key]
    value = await custom_pokemon_base(key)
    if value is None:
        hit, value = disk_get(f"pokemon4:{key}")          # "pokemon4": the cache format of this data (4: moves from every game)
        if not hit:
            data = await fetch_json(f"{API}/pokemon/{key}")
            if data is None and key and not key.isdigit():
                # a species PokeAPI only has with its default form ("gourgeist" -> gourgeist-average, "meowstic" ->
                # meowstic-male): evolution chains name the species, so evolving into them needs this
                species = await fetch_json(f"{API}/pokemon-species/{key}")
                default = next((v["pokemon"]["name"] for v in (species or {}).get("varieties") or [] if v.get("is_default")), None)
                if default and default != key:
                    data = await fetch_json(f"{API}/pokemon/{default}")
            if data is None:
                return None
            value = slim_pokemon(data)
            for alias in {key, str(value["id"]), value["name"]}:
                disk_set(f"pokemon4:{alias}", value)
        value = apply_patch(value)
    value = champions_moves(value)
    if value.get("name") in ABILITY_FIXES:              # abilities PokeAPI leaves out
        value = {**value, "std_abilities": list(ABILITY_FIXES[value["name"]])}
    if value.get("species") == "smeargle":              # Sketch: Smeargle can learn (almost) any move
        sketchable = await sketchable_moves()
        if sketchable:
            value = {**value, "other": sorted(set(value["other"]) | (set(sketchable) - set(value["levelup"])))}
    value = await inherit_prevo_moves(value)
    for alias in {key, str(value["id"]), value["name"]}:
        POKEMON_CACHE[alias] = value
    return value


async def inherit_prevo_moves(value):
    """Moves only a pre-evolution learns (Shroomish's Spore for Breloom) join the evolution's "other" moves, like the
    games' move reminder from Legends Z-A on. The pre-evolution's own data already holds its ancestors' moves."""
    try:
        species = await get_species(value.get("species") or value["name"])
        prevo = (species or {}).get("evolves_from")
        before = await get_pokemon_base(prevo) if prevo and prevo != value.get("species") else None
    except Exception:
        return value
    if not before:
        return value
    extra = (set(before.get("levelup") or ()) | set(before.get("other") or ())) - set(value["levelup"]) - set(value["other"])
    return {**value, "other": sorted(set(value["other"]) | extra)} if extra else value


# what Sketch can't copy: Z-Moves (and the signature ones), Max Moves and Max Guard, Shadow moves, Struggle, Chatter
NOT_SKETCHABLE_IDS = {*range(622, 659), *range(695, 704), 719, *range(723, 729), 743, *range(757, 775), 165, 448}


async def sketchable_moves():
    """Every move Smeargle can learn through Sketch (PokeAPI's whole list minus NOT_SKETCHABLE_IDS and the Shadow moves,
    ids 10001+). Moves the engine doesn't know are left out later, as for any Pokemon. [] if the list can't load."""
    def slim(data):
        out = []
        for r in data.get("results") or []:
            mid = int(str(r.get("url", "")).rstrip("/").split("/")[-1] or 0)
            if 0 < mid < 10000 and mid not in NOT_SKETCHABLE_IDS:
                out.append(r["name"])
        return out
    return await cached_lookup(MOVE_LIST_CACHE, "movelist1", "all", f"{API}/move?limit=3000", slim) or []


async def get_species(name):
    name = normalize_name(name)
    return await cached_lookup(SPECIES_CACHE, "species", name, f"{API}/pokemon-species/{name}", slim_species)


def slim_egg(d):
    """What breeding needs of a species (breeding.py): egg groups, hatch steps, gender rate, legendary, its chain."""
    return {"egg_groups": [g["name"] for g in d.get("egg_groups") or []], "hatch_counter": d.get("hatch_counter") or 20,
            "gender_rate": d.get("gender_rate", 4), "legendary": bool(d.get("is_legendary") or d.get("is_mythical")),
            "chain": (d.get("evolution_chain") or {}).get("url"), "name": d.get("name")}


EGG_CACHE = OrderedDict()


async def get_egg_info(name):
    name = normalize_name(name)
    return await cached_lookup(EGG_CACHE, "egg1", name, f"{API}/pokemon-species/{name}", slim_egg)


ABILITY_CACHE = OrderedDict()


def _clean_text(text):
    return " ".join(str(text or "").replace("\f", " ").split())


def slim_ability(data):
    """PokeAPI ability -> {"name", "desc"}: the English name and short effect. Real abilities are described in English
    for everyone: PokeAPI's Spanish game texts use Spanish stat / move names, and those stay English in this bot."""
    names = {n["language"]["name"]: n["name"] for n in data.get("names", [])}
    effects = {e["language"]["name"]: e for e in data.get("effect_entries", [])}
    english = effects.get("en", {})
    return {"name": names.get("en") or data.get("name", "").replace("-", " ").title(),
            "desc": _clean_text(english.get("short_effect") or english.get("effect")), "desc_es": "", "custom": False}


# abilities the game runs differently from PokeAPI's text (Pokemon Champions balance patch, Dec 2026)
ABILITY_TEXT_FIXES = {
    "toxic-boost": ("Doubles the power of physical moves while the Pokemon is poisoned.",
                    "Duplica la potencia de los movimientos físicos mientras el Pokémon está envenenado."),
    "flash-fire": ("Absorbs Fire moves: the Pokemon's Fire moves get 1.5x power, and the boost stays after Mega Evolving.",
                   "Absorbe los movimientos de tipo Fuego: los suyos ganan x1.5 de potencia, y el aumento se mantiene al "
                   "megaevolucionar."),
    "stalwart": ("The Pokemon's moves can't be redirected and ignore the target's Substitute.",
                 "Sus movimientos no pueden ser redirigidos e ignoran el Sustituto del objetivo."),
}


async def get_ability_info(name):
    """What an ability does: a custom one from custom/content.py (its desc / desc_es), else PokeAPI's English text.
    None if unknown."""
    slug = normalize_name(name)
    custom = CUSTOM_ABILITIES.get(slug)
    if custom:
        return {"name": custom["name"], "desc": custom.get("desc") or "", "desc_es": custom.get("desc_es") or "", "custom": True}
    if slug in ABILITY_TEXT_FIXES:
        en, es = ABILITY_TEXT_FIXES[slug]
        return {"name": " ".join(w.capitalize() for w in slug.split("-")), "desc": en, "desc_es": es, "custom": False}
    return await cached_lookup(ABILITY_CACHE, "ability2", slug, f"{API}/ability/{slug}", slim_ability)


def ability_text(info, lang="en"):
    """The description in `lang` (Spanish falls back to English), or "" when there is none."""
    if not info:
        return ""
    return (info.get("desc_es") if lang == "es" else "") or info.get("desc") or ""


async def get_move(name):
    slug = normalize_name(name)
    move = await cached_lookup(MOVE_CACHE, "move12", slug, f"{API}/move/{slug}", parse_move)
    return _with_fixes(slug, move) if move else move        # (a fix added later reaches moves already on disk too)


async def get_evolution_chain(url):
    if not url:
        return None
    if url in CHAIN_CACHE:
        return CHAIN_CACHE[url]
    hit, value = disk_get(f"chain:{url}")
    if not hit:
        data = await fetch_json(url)
        if not data:
            return None
        value = data.get("chain")
        disk_set(f"chain:{url}", value)
    CHAIN_CACHE[url] = value
    return value


TACKLE = make_move(slug="tackle", name="Tackle", power=40)
