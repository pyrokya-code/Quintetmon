"""Wild encounter generation: routes, rarity tiers, species and level selection."""

from __future__ import annotations

import asyncio
import random

from pokebot.api import cached_lookup, get_evolution_chain, get_pokemon_base, get_species, normalize_name
from pokebot.builder import NON_LEVEL_EVOLUTION_LEVEL, _evo_level, build_pokemon, find_with_parent, min_obtainable_level
from pokebot.config import (
    ALL_LEGENDARY_MYTHICAL_SET,
    WILD_HIDDEN_ODDS,
    API,
    BASE_STAGE_SPREAD,
    DEFAULT_ROUTE,
    FINAL_STAGE_SPREAD,
    LEGENDARY_LEVEL,
    LOGGER,
    MAX_POKEDEX_ID,
    NON_LEVEL_MIN_SPAWN,
    RARITY_BATCH,
    RARITY_CAPTURE_RATE,
    RARITY_ORDER,
    RARITY_ROUNDS,
    RARITY_WEIGHTS,
    ROUTES,
    SHINY_ODDS,
    SINGLE_STAGE_SPREAD,
    WILD_MAX_LEVEL,
    WILD_MIN_LEVEL,
)
from pokebot.gamedata import ALL_TYPE_NAMES, GENDER_FEMALE, GENDER_MALE
from pokebot.route_data import EGG_ROUTES, OLD_EGG_KEYS, REGION_ROUTES, egg_route_label, egg_route_name  # noqa: F401  (re-exported)


def wild_level_range(chain, species_name, bst, ceiling=WILD_MAX_LEVEL):
    """(lowest, highest) wild level for a species, from where it sits in its evolution line:
    first stages stop right before they evolve, middle stages span their own stage, final stages start where they are
    reached, and species that never evolve scale with their base stat total. `ceiling` is the trainer's highest wild
    level (gym badges raise it above WILD_MAX_LEVEL): fully evolved and single-stage species reach that much higher."""
    bonus = max(0, ceiling - WILD_MAX_LEVEL)
    node, parent = find_with_parent(chain, normalize_name(species_name)) if chain else (None, None)
    children = (node or {}).get("evolves_to") or []
    if node is None or (parent is None and not children):
        lo = min(ceiling, max(WILD_MIN_LEVEL, (bst - 250) // 10))
        return lo, min(ceiling, lo + SINGLE_STAGE_SPREAD + bonus)
    arrive = _evo_level(node.get("evolution_details")) if parent is not None else None
    # Level-up evolutions arrive at their own level. Anything else (stone, trade, friendship, "other"...) arrives as soon
    # as the pre-evolution can exist, so it spawns from the lowest level it can really be obtained at.
    reachable = arrive or (min_obtainable_level(chain, normalize_name(species_name), NON_LEVEL_MIN_SPAWN) if parent is not None else None)
    if children:
        leave_levels = [lv for lv in (_evo_level(c.get("evolution_details")) for c in children) if lv]
        leave = min(leave_levels) if leave_levels else NON_LEVEL_EVOLUTION_LEVEL
        hi = max(WILD_MIN_LEVEL, leave - 1)
        lo = reachable if reachable else max(WILD_MIN_LEVEL, hi - BASE_STAGE_SPREAD)
        return min(lo, hi), hi
    lo = min(ceiling, reachable or WILD_MIN_LEVEL)
    return lo, min(ceiling, lo + FINAL_STAGE_SPREAD + bonus)


def rarity_of(species_id, species):
    """Rarity tier of one species by its own capture rate. The game uses family_rarity (its line's first stage)."""
    if species_id in ALL_LEGENDARY_MYTHICAL_SET or (species or {}).get("legendary"):
        return "legendary"
    rate = (species or {}).get("capture_rate", 190)
    return next(tier for tier, threshold in RARITY_CAPTURE_RATE if rate >= threshold)


async def family_rarity(species_id, species=None):
    """Rarity tier of a species while exploring (Dec 16): its whole evolution family shares the first stage's tier
    (Pidgeot is common like Pidgey; Dragonite very rare like Dratini). Legendary / mythical ones stay legendary.
    Shown on the Pokedex page and the wild battle HUD; spawns, raids, missions, hunts, Hidden Ability odds and drops."""
    if species is None:
        species = await get_species(str(species_id)) or {}
    if species_id in ALL_LEGENDARY_MYTHICAL_SET or (species or {}).get("legendary"):
        return "legendary"
    root, root_id, seen = species or {}, species_id, set()
    while root.get("evolves_from") and root["evolves_from"] not in seen:       # down to the first stage of the line
        seen.add(root["evolves_from"])
        prev = await get_species(root["evolves_from"])
        if not prev:
            break
        root, root_id = prev, None
    return rarity_of(root_id, root)


TYPE_POOL_CACHE = {}


def _slim_type_pool(data):
    ids = set()
    for entry in data.get("pokemon", []):
        try:
            pid = int(entry["pokemon"]["url"].rstrip("/").rsplit("/", 1)[-1])
        except (KeyError, ValueError):
            continue
        if pid <= MAX_POKEDEX_ID:               # ids above that are alternate forms (Megas, regionals...)
            ids.add(pid)
    return sorted(ids)


async def type_pool(type_name):
    key = normalize_name(type_name)
    return await cached_lookup(TYPE_POOL_CACHE, "typepool1", key, f"{API}/type/{key}", _slim_type_pool) or []


# ---- explore by region (National Dex ranges) and by egg group --------------------------------------------------------
EGG_POOL_CACHE = {}


def _slim_egg_pool(data):
    ids = set()
    for entry in data.get("pokemon_species", []):
        try:
            sid = int(entry["url"].rstrip("/").rsplit("/", 1)[-1])
        except (KeyError, ValueError):
            continue
        if sid <= MAX_POKEDEX_ID:
            ids.add(sid)
    return sorted(ids)


async def egg_group_pool(group):
    return await cached_lookup(EGG_POOL_CACHE, "eggpool1", group, f"{API}/egg-group/{group}", _slim_egg_pool) or []


def region_route(key):
    for k, name, lo, hi in REGION_ROUTES:
        if key in (k, f"region-{k}"):
            return {"key": f"region-{k}", "name": f"{name} Region", "desc": f"Pokemon from {name}.", "types": None, "dex": (lo, hi)}
    return None


def egg_route(key):
    if key.startswith("egg-") and key[4:] in OLD_EGG_KEYS:
        key = f"egg-{OLD_EGG_KEYS[key[4:]]}"
    for k, groups in EGG_ROUTES:
        if key == f"egg-{k}":
            return {"key": f"egg-{k}", "name": egg_route_name(groups), "desc": f"Pokemon of the {egg_route_label(groups)} egg group(s).",
                    "types": None, "egg_groups": groups}
    return None


ALL_ROUTE_WORDS = ("all", "everything", "any", "todo", "todos", "cualquiera")


def find_route(text):
    """The Wild Area (no text), the trail of one type named in English or Spanish (`fire`, `fuego`), a region (`kanto`,
    `region-kanto`) or an egg-group route (`egg-field`: EGG_ROUTES); None otherwise."""
    key = normalize_name(text or DEFAULT_ROUTE)
    from pokebot.locales.aliases_es import TYPE_ALIASES as TYPE_ALIASES_ES
    folded = key.replace("-", "")
    if key in ALL_ROUTE_WORDS:
        key = DEFAULT_ROUTE
    if key in ROUTES:
        return {"key": key, **ROUTES[key]}
    special = region_route(key) or egg_route(key)
    if special:
        return special
    type_name = next((t for t in ALL_TYPE_NAMES if t.lower() == key), None) or TYPE_ALIASES_ES.get(folded)
    if type_name:
        return {"key": type_name.lower(), "name": f"{type_name} Trail", "desc": f"{type_name} types.", "types": [type_name]}
    return None


DITTO_ID = 132

async def route_pool(route):
    """Species ids that can appear on the route. A type list that fails to load raises instead of quietly widening the
    pool to every species (which is how off-type Pokemon could show up on a typed route)."""
    if route.get("dex"):
        lo, hi = route["dex"]
        return list(range(lo, hi + 1))
    if route.get("egg_groups"):
        lists = await asyncio.gather(*(egg_group_pool(g) for g in route["egg_groups"]))
        for g, ids in zip(route["egg_groups"], lists):
            if not ids:
                raise RuntimeError(f"Could not load the {g} egg group for route {route.get('key')}")
        # every egg route also has Ditto (it breeds with all of them) and, as a surprise, every legendary, mythical,
        # paradox Pokemon and Ultra Beast (at the usual legendary odds: pick_species_id keeps them to that tier)
        legends = {i for i in ALL_LEGENDARY_MYTHICAL_SET if i <= MAX_POKEDEX_ID}
        return sorted(set().union(*lists) | {DITTO_ID} | legends)
    types = route.get("types")
    if not types:
        return list(range(1, MAX_POKEDEX_ID + 1))
    lists = await asyncio.gather(*(type_pool(t) for t in types))
    for t, ids in zip(types, lists):
        if not ids:
            raise RuntimeError(f"Could not load the {t} species list for route {route.get('key')}")
    return sorted(set().union(*lists))


async def pick_species_id(pool, tier):
    """Species id of the rolled rarity tier from `pool`; settles for the closest tier the pool offers."""
    if tier == "legendary":
        legends = [i for i in pool if i in ALL_LEGENDARY_MYTHICAL_SET]
        if legends:
            return random.choice(legends)
        tier = "very_rare"
    remaining = [i for i in pool if i not in ALL_LEGENDARY_MYTHICAL_SET]
    random.shuffle(remaining)
    seen = {}
    for _ in range(RARITY_ROUNDS):
        batch, remaining = remaining[:RARITY_BATCH], remaining[RARITY_BATCH:]
        if not batch:
            break
        specs = await asyncio.gather(*(get_species(i) for i in batch))
        tiers = await asyncio.gather(*(family_rarity(i, sp) for i, sp in zip(batch, specs) if sp))
        tiers = iter(tiers)
        for i, sp in zip(batch, specs):
            t = next(tiers) if sp else None
            if t and t != "legendary":
                seen[i] = t
        matches = [i for i, t in seen.items() if t == tier]
        if matches:
            return random.choice(matches)
    if seen:
        rank = RARITY_ORDER.index
        best = min(set(seen.values()), key=lambda t: (abs(rank(t) - rank(tier)), rank(t)))
        return random.choice([i for i, t in seen.items() if t == best])
    return random.choice([i for i in pool if i not in ALL_LEGENDARY_MYTHICAL_SET] or pool)


SYNCHRONIZE_CHANCE = 1.0      # Synchronize in the party: the wild Pokemon gets its nature (Scarlet / Violet)
CUTE_CHARM_CHANCE = 2 / 3     # Cute Charm in the party: the wild Pokemon is the other gender (when the species can be)


def party_ability(party, slug):
    """The first party Pokemon with this ability (its own, not one changed in a battle), or None."""
    from pokebot.engine.core import raw_ab
    return next((m for m in party or () if raw_ab({"ability": m.get("original_ability") or m.get("ability")}) == slug), None)


def chain_ids(chain):
    """Every species of an evolution chain (its Pokedex numbers)."""
    out, todo = [], [chain] if chain else []
    while todo:
        node = todo.pop()
        try:
            out.append(int(node["species"]["url"].rstrip("/").rsplit("/", 1)[-1]))
        except (KeyError, TypeError, ValueError):
            pass
        todo.extend(node.get("evolves_to") or [])
    return out


async def hunt_by_tier(hunt, pool):
    """The hunted species' family on this route, by rarity tier: {tier: [Pokedex numbers]}. The family shares its
    first stage's tier (family_rarity): when that tier comes up, one of the family's stages on the route is picked
    HUNT_CHANCE of the time."""
    species = await get_species(hunt) or {}
    chain = await get_evolution_chain(species.get("evolution_chain")) if species else None
    family = set(chain_ids(chain)) | {hunt}
    out = {}
    for sid in sorted(family & set(pool)):
        info = species if sid == hunt else (await get_species(sid) or {})
        out.setdefault(await family_rarity(sid, info), []).append(sid)
    return out


async def generate_wild(route=None, max_level=None, ceiling=WILD_MAX_LEVEL, weights=None, missions=None, party=None, hunt=None):
    """Rolls a rarity tier, then a species of that tier from the route, then a level that fits the species.
    `max_level` caps the level of common wild Pokemon (legendaries keep their fixed level): species whose whole level
    band is above the cap are re-rolled a few times, and if none fits the level is simply clamped. `ceiling` and `weights`
    come from the trainer's gym badges (gyms.wild_ceiling / gyms.rarity_weights). `missions(pool)`: an async hook giving
    the trainer's unfinished mission lines' species on this route (missions.mission_species): like a hunt, when their
    tier comes up one of them is picked MISSION_CHANCE of the time, stacked with the hunt (chances add up). `party`: the trainer's Pokemon, for
    the overworld abilities (Synchronize: the nature, SYNCHRONIZE_CHANCE; Cute Charm: the other gender, CUTE_CHARM_CHANCE).
    Each works once, however many party Pokemon have it. `hunt`: the trainer's hunted species (hunt.py: a number or a
    list, a normal one and a legendary one): a hunted family's stage of the rolled tier is picked HUNT_CHANCE of the
    time (the legendary slot's LEGEND_HUNT_CHANCE), when the route has one (hunt_by_tier)."""
    sync = party_ability(party, "synchronize")
    nature = sync["nature"] if sync and random.random() < SYNCHRONIZE_CHANCE else None
    charm = party_ability(party, "cute-charm")
    charm_gender = {GENDER_MALE: GENDER_FEMALE, GENDER_FEMALE: GENDER_MALE}.get((charm or {}).get("gender"))
    charm_hit = charm_gender is not None and random.random() < CUTE_CHARM_CHANCE
    weights = weights or RARITY_WEIGHTS
    route = route or find_route(DEFAULT_ROUTE)
    shiny = random.randint(1, SHINY_ODDS) == 1
    pool = await route_pool(route)
    has_legendary = any(i in ALL_LEGENDARY_MYTHICAL_SET for i in pool)
    tiers = [t for t in RARITY_ORDER if t != "legendary" or has_legendary]
    attempts = 6 if max_level else 3
    from pokebot.hunt import HUNT_CHANCE, LEGEND_HUNT_CHANCE
    from pokebot.missions import MISSION_CHANCE
    hunted, chance = {}, {}                           # the hunted families (a normal one and a legendary one)
    for h in ([hunt] if isinstance(hunt, int) else hunt or []):
        odds = LEGEND_HUNT_CHANCE if h in ALL_LEGENDARY_MYTHICAL_SET else HUNT_CHANCE
        for tier, ids in (await hunt_by_tier(h, pool)).items():
            hunted.setdefault(tier, []).extend(i for i in ids if i not in hunted.get(tier, []))
            chance[tier] = max(chance.get(tier, 0), odds)
    lines = {}                                        # the mission lines' species on this route, by tier
    for sid in (await missions(pool) if missions else None) or []:
        tier = await family_rarity(sid, await get_species(sid) or {})
        lines.setdefault(tier, []).append(sid)
    for attempt in range(attempts):
        tier = random.choices(tiers, weights=[weights[t] for t in tiers], k=1)[0]
        roll = random.random()                        # one roll: hunt first, then the missions on top (they stack)
        if hunted.get(tier) and roll < chance[tier]:
            species_id = random.choice(hunted[tier])      # the hunted family's stage of this tier (hunt.py)
        elif lines.get(tier) and roll < chance.get(tier, 0) + MISSION_CHANCE:
            species_id = random.choice(lines[tier])       # a mission line's species of this tier (missions.py)
        else:
            species_id = await pick_species_id(pool, tier)
        base = await get_pokemon_base(species_id)
        if not base:
            continue
        if species_id in ALL_LEGENDARY_MYTHICAL_SET:
            level = LEGENDARY_LEVEL
        else:
            species = await get_species(base["species"]) or {}
            chain = await get_evolution_chain(species.get("evolution_chain"))
            lo, hi = wild_level_range(chain, base["species"], sum(base["stats"].values()), ceiling)
            if max_level and lo > max_level and attempt < attempts - 1:
                continue                                  # too strong for this party: pick another species
            if max_level:                                 # first fix the ceiling, then roll inside the allowed band
                hi = max(1, min(hi, max_level))
                lo = min(lo, hi)
            level = random.randint(lo, hi)
        gender = None
        if charm_hit:
            gr = ((await get_species(base["species"])) or {}).get("gender_rate", -1)
            gender = charm_gender if 0 < gr < 8 else None          # both genders possible: Cute Charm decides
        tier = await family_rarity(species_id, await get_species(base["species"]) or {})
        hidden_odds = WILD_HIDDEN_ODDS.get(tier)                          # rarer: likelier Hidden Ability
        poke = await build_pokemon(species_id, level=level, shiny=shiny, wild=True, nature=nature, gender=gender,
                                   hidden_odds=hidden_odds)
        if poke:
            poke["hidden_odds"] = hidden_odds                             # (missions.py rolls again at these odds)
        wanted = {t.lower() for t in route.get("types") or []}
        if poke and wanted and not wanted & {t.lower() for t in poke["types"]}:
            LOGGER.warning("Route %s rolled %s (%s): wrong type, re-rolling", route.get("key"), poke["name"], poke["types"])
            continue                                      # last line of defence: a typed route never serves off-type mons
        return poke
    return None
