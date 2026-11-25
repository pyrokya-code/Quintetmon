"""Held-item data and the in-battle held-item hooks (Rocky Helmet, Eject Button, ...)."""

from __future__ import annotations

from pokebot.engine.core import PIVOT_EVENT, ab, change_stages, force_out, it, lose_hp, side_key
from pokebot.items import FORM_HELD_ITEMS, HELD_ITEMS, ITEMS, item_name
from pokebot.zmoves import crystal_items


# ---- Competitive held items: type boosters, resist berries, and the standard mechanical items ----
TYPE_BOOST_ITEMS = {
    "silk-scarf": "Normal", "charcoal": "Fire", "mystic-water": "Water", "magnet": "Electric",
    "miracle-seed": "Grass", "never-melt-ice": "Ice", "black-belt": "Fighting", "poison-barb": "Poison",
    "soft-sand": "Ground", "sharp-beak": "Flying", "twisted-spoon": "Psychic", "silver-powder": "Bug",
    "hard-stone": "Rock", "spell-tag": "Ghost", "dragon-fang": "Dragon", "black-glasses": "Dark",
    "metal-coat": "Steel", "fairy-feather": "Fairy",
}


TYPE_RESIST_BERRIES = {
    "occa-berry": "Fire", "passho-berry": "Water", "rindo-berry": "Grass", "wacan-berry": "Electric",
    "yache-berry": "Ice", "chople-berry": "Fighting", "kebia-berry": "Poison", "shuca-berry": "Ground",
    "coba-berry": "Flying", "payapa-berry": "Psychic", "tanga-berry": "Bug", "charti-berry": "Rock",
    "kasib-berry": "Ghost", "haban-berry": "Dragon", "colbur-berry": "Dark", "babiri-berry": "Steel",
    "roseli-berry": "Fairy", "chilan-berry": "Normal",
}


TERRAIN_SEEDS = {"electric-seed": ("electric", "def"), "grassy-seed": ("grassy", "def"),
                 "misty-seed": ("misty", "spd"), "psychic-seed": ("psychic", "spd")}


COMPETITIVE_HELD_ITEMS = {
    "assault-vest":  {"name": "Assault Vest", "price": 3000, "desc": "+50% Sp. Def, but the holder can't use status moves."},
    "eviolite":      {"name": "Eviolite", "price": 2000, "desc": "+50% Def and Sp. Def if the holder can still evolve."},
    "rocky-helmet":  {"name": "Rocky Helmet", "price": 2000, "desc": "Contact moves against the holder cost the attacker 1/6 max HP."},
    "black-sludge":  {"name": "Black Sludge", "price": 2000, "desc": "Heals a Poison-type holder 1/16 HP/turn; damages any other type 1/8 HP/turn."},
    "expert-belt":   {"name": "Expert Belt", "price": 2500, "desc": "+20% damage on super-effective hits."},
    "weakness-policy": {"name": "Weakness Policy", "price": 1500, "desc": "+2 Attack and +2 Sp. Atk once, when hit super-effectively."},
    "air-balloon":   {"name": "Air Balloon", "price": 1200, "desc": "Immune to Ground moves until the holder is hit by any attack."},
    "heavy-duty-boots": {"name": "Heavy-Duty Boots", "price": 2000, "desc": "Immune to entry hazards."},
    "safety-goggles": {"name": "Safety Goggles", "price": 2000, "desc": "Immune to powder moves and weather chip damage."},
    "mental-herb":   {"name": "Mental Herb", "price": 1000, "desc": "Cures Taunt, Torment, Encore or Disable once, immediately."},
    "white-herb":    {"name": "White Herb", "price": 1000, "desc": "Restores any lowered stat stages to normal once."},
    "power-herb":    {"name": "Power Herb", "price": 1000, "desc": "Lets a two-turn move (like Solar Beam) fire in one turn, once."},
    "red-card":      {"name": "Red Card", "price": 1000, "desc": "Forces the attacker out when the holder is hit."},
    "eject-button":  {"name": "Eject Button", "price": 1000, "desc": "Switches the holder out automatically when it's hit."},
    "light-clay":    {"name": "Light Clay", "price": 1500, "desc": "Extends Reflect, Light Screen and Aurora Veil to 8 turns."},
    "damp-rock":     {"name": "Damp Rock", "price": 1500, "desc": "Rain started by the holder lasts 8 turns."},
    "heat-rock":     {"name": "Heat Rock", "price": 1500, "desc": "Harsh sunlight started by the holder lasts 8 turns."},
    "smooth-rock":   {"name": "Smooth Rock", "price": 1500, "desc": "A sandstorm started by the holder lasts 8 turns."},
    "icy-rock":      {"name": "Icy Rock", "price": 1500, "desc": "Snow started by the holder lasts 8 turns."},
    "terrain-extender": {"name": "Terrain Extender", "price": 1500, "desc": "A terrain started by the holder lasts 8 turns."},
    "electric-seed": {"name": "Electric Seed", "price": 800, "desc": "+1 Defense on entry if Electric Terrain is active, once."},
    "grassy-seed":   {"name": "Grassy Seed", "price": 800, "desc": "+1 Defense on entry if Grassy Terrain is active, once."},
    "misty-seed":    {"name": "Misty Seed", "price": 800, "desc": "+1 Sp. Def on entry if Misty Terrain is active, once."},
    "psychic-seed":  {"name": "Psychic Seed", "price": 800, "desc": "+1 Sp. Def on entry if Psychic Terrain is active, once."},
    "booster-energy": {"name": "Booster Energy", "price": 2000, "desc": "Activates Protosynthesis/Quark Drive for the battle, once (Paradox Pokemon only)."},
}


for _slug, _typ in TYPE_BOOST_ITEMS.items():
    COMPETITIVE_HELD_ITEMS.setdefault(_slug, {"name": _slug.replace("-", " ").title(), "price": 1200,
                                              "desc": f"Boosts the power of the holder's {_typ}-type moves by 20%."})


for _slug, _typ in TYPE_RESIST_BERRIES.items():
    COMPETITIVE_HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": 400,
                                     "desc": f"Halves damage from a super-effective {_typ}-type move, once."}


del _slug, _typ


HELD_ITEMS.update(COMPETITIVE_HELD_ITEMS)


HELD_ITEMS.update(FORM_HELD_ITEMS)


for _slug, _d in COMPETITIVE_HELD_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "held"}


for _slug, _d in FORM_HELD_ITEMS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "mega"}


Z_CRYSTALS = crystal_items()            # Firium Z, Pikanium Z... (zmoves.py)
HELD_ITEMS.update(Z_CRYSTALS)
for _slug, _d in Z_CRYSTALS.items():
    ITEMS[_slug] = {**_d, "slug": _slug, "category": "z"}


del _slug, _d


def check_rocky_helmet(att, dfn, move, log, field):
    from pokebot.engine.more_items import makes_contact
    if makes_contact(att, move) and it(dfn) == "rocky-helmet" and ab(att) != "magic-guard" and att["current_hp"] > 0:
        lose_hp(att, max(1, att["max_hp"] // 6), log, f"{att['label']} was hurt by {dfn['label']}'s Rocky Helmet!")


def check_weakness_policy(dfn, mult, log, field):
    if it(dfn) == "weakness-policy" and mult > 1 and dfn["current_hp"] > 0:
        change_stages(dfn, dfn, [{"stat": "atk", "change": 2}, {"stat": "spa", "change": 2}], log, field)
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None


def check_balloon_pop(dfn, log):
    if it(dfn) == "air-balloon" and dfn["current_hp"] > 0:
        dfn["held_item"] = None
        log.append(f"{dfn['label']}'s Air Balloon popped!")


def check_resist_berry_consumed(dfn, mtype, mult, log):
    if TYPE_RESIST_BERRIES.get(it(dfn)) == mtype and mult > 1 and dfn["current_hp"] > 0 and not dfn.get("unnerved"):
        slug = it(dfn)
        log.append(f"{dfn['label']}'s {item_name(slug)} weakened the hit!")
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None
        from pokebot.engine.core import ate_berry
        ate_berry(dfn, slug)


def check_red_card(att, dfn, log, field):
    if it(dfn) == "red-card" and dfn["current_hp"] > 0 and att["current_hp"] > 0:
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None
        log.append(f"{dfn['label']}'s Red Card forces {att['label']} out!")
        force_out(att, log, field)


def check_eject_button(dfn, log, field):
    key = side_key(dfn)
    if it(dfn) == "eject-button" and dfn["current_hp"] > 0 and (key == "player" or field.get("pvp") or field.get("trainer")) \
            and any(x is not dfn and x["current_hp"] > 0 for x in field["parties"][key]):
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None
        log.append(f"{dfn['label']}'s Eject Button whisked it to safety!")
        field["events"].add(PIVOT_EVENT[key])        # its trainer picks who comes in (like U-turn); its move is lost


def apply_on_entry_item(poke, field, log):
    """Entry-only held-item effects: the Air Balloon's announcement, terrain seeds and Booster Energy. Called alongside
    apply_on_entry_abilities."""
    if poke["current_hp"] <= 0:
        return
    slug = it(poke)
    if slug == "air-balloon":                         # announced on entry, as in the games: no Ground moves until it pops
        log.append(f"{poke['label']} floats in the air with its Air Balloon!")
    elif slug in TERRAIN_SEEDS:
        terrain, stat = TERRAIN_SEEDS[slug]
        if field.get("terrain") == terrain:
            change_stages(poke, poke, [{"stat": stat, "change": 1}], log, field)
            poke["consumed_item"], poke["held_item"] = poke.get("held_item"), None
    elif slug == "booster-energy" and ab(poke) in ("protosynthesis", "quark-drive"):
        poke["booster_active"] = True
        poke["consumed_item"], poke["held_item"] = poke.get("held_item"), None
        log.append(f"{poke['label']}'s Booster Energy activated its {poke['ability']}!")
