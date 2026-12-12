"""Held-item data and the in-battle held-item hooks (Rocky Helmet, Eject Button, ...)."""

from __future__ import annotations

from pokebot.engine.core import pct_hp, PIVOT_EVENT, ab, change_stages, force_out, it, lose_hp, side_key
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

# More competitive items (their effects: engine/more_items.py). Sold, and dropped by tier in loot.py
MORE_HELD_ITEMS = {
    'loaded-dice': {"name": 'Loaded Dice', "price": 3000, "desc": 'Multi-hit moves hit at least 4 times; Population Bomb checks accuracy once and hits 4 to 10 times.'},
    'covert-cloak': {"name": 'Covert Cloak', "price": 3000, "desc": "The holder is immune to the added effects of foes' moves (flinch, burns, stat drops...)."},
    'clear-amulet': {"name": 'Clear Amulet', "price": 3000, "desc": "Foes can't lower the holder's stats (Intimidate, Icy Wind...)."},
    'wide-lens': {"name": 'Wide Lens', "price": 2000, "desc": "Boosts the accuracy of the holder's moves by 10%."},
    'zoom-lens': {"name": 'Zoom Lens', "price": 1500, "desc": '+20% accuracy if the holder moves after its target.'},
    'scope-lens': {"name": 'Scope Lens', "price": 2000, "desc": "Raises the holder's critical-hit ratio by one stage."},
    'razor-claw': {"name": 'Razor Claw', "price": 2000, "desc": "Raises the holder's critical-hit ratio by one stage."},
    'punching-glove': {"name": 'Punching Glove', "price": 2000, "desc": "Punching moves get 10% more power and don't make contact."},
    'throat-spray': {"name": 'Throat Spray', "price": 1500, "desc": '+1 Sp. Atk once, after the holder uses a sound move.'},
    'blunder-policy': {"name": 'Blunder Policy', "price": 1500, "desc": "+2 Speed once, when the holder's move misses."},
    'mirror-herb': {"name": 'Mirror Herb', "price": 1500, "desc": "Copies a foe's stat boosts once."},
    'room-service': {"name": 'Room Service', "price": 1500, "desc": '-1 Speed once, when Trick Room is set.'},
    'eject-pack': {"name": 'Eject Pack', "price": 1500, "desc": 'Switches the holder out once, when its stats are lowered.'},
    'adrenaline-orb': {"name": 'Adrenaline Orb', "price": 1000, "desc": '+1 Speed once, when the holder is hit by Intimidate.'},
    'protective-pads': {"name": 'Protective Pads', "price": 1500, "desc": "The holder's contact moves don't trigger the target's contact effects (Rocky Helmet, Rough Skin...)."},
    'utility-umbrella': {"name": 'Utility Umbrella', "price": 1500, "desc": "Sun and rain don't change the holder's damage dealt or taken."},
    'ability-shield': {"name": 'Ability Shield', "price": 1500, "desc": "The holder's ability can't be changed, suppressed or ignored."},
    'flame-orb': {"name": 'Flame Orb', "price": 1500, "desc": 'Burns the holder at the end of the turn (for Guts, Marvel Scale...).'},
    'toxic-orb': {"name": 'Toxic Orb', "price": 1500, "desc": 'Badly poisons the holder at the end of the turn (for Poison Heal, Guts...).'},
    'muscle-band': {"name": 'Muscle Band', "price": 1500, "desc": 'Boosts physical moves by 10%.'},
    'wise-glasses': {"name": 'Wise Glasses', "price": 1500, "desc": 'Boosts special moves by 10%.'},
    'focus-band': {"name": 'Focus Band', "price": 1500, "desc": '10% chance to survive a KO hit with 1 HP.'},
    'light-ball': {"name": 'Light Ball', "price": 2000, "desc": 'Held by Pikachu: doubles its Attack and Sp. Atk.'},
    'thick-club': {"name": 'Thick Club', "price": 2000, "desc": 'Held by Cubone or Marowak: doubles its Attack.'},
    'leek': {"name": 'Leek', "price": 1500, "desc": "Held by Farfetch'd or Sirfetch'd: critical-hit ratio +2 stages."},
    'soul-dew': {"name": 'Soul Dew', "price": 2500, "desc": 'Held by Latias or Latios: its Psychic and Dragon moves x1.2.'},
    'custap-berry': {"name": 'Custap Berry', "price": 1000, "desc": 'At 1/4 HP or less, the holder moves first in its priority bracket once.'},
    'starf-berry': {"name": 'Starf Berry', "price": 1000, "desc": 'At 1/4 HP or less, sharply raises a random stat once.'},
    'quick-claw': {"name": 'Quick Claw', "price": 1000, "desc": '20% chance to move first in its priority bracket.'},
    'bright-powder': {"name": 'Bright Powder', "price": 1000, "desc": 'Lowers the accuracy of moves against the holder by 10%.'},
    'lax-incense': {"name": 'Lax Incense', "price": 1000, "desc": 'Lowers the accuracy of moves against the holder by 10%.'},
    'shed-shell': {"name": 'Shed Shell', "price": 1000, "desc": 'The holder can always switch out, even when trapped.'},
    'iron-ball': {"name": 'Iron Ball', "price": 1000, "desc": "Halves the holder's Speed and grounds it."},
    'lagging-tail': {"name": 'Lagging Tail', "price": 1000, "desc": 'The holder moves last in its priority bracket (Trick it onto a foe).'},
    'ring-target': {"name": 'Ring Target', "price": 1000, "desc": 'The holder loses its type immunities.'},
    'sticky-barb': {"name": 'Sticky Barb', "price": 1000, "desc": 'Hurts the holder 1/8 HP each turn; sticks to attackers that make contact.'},
    'grip-claw': {"name": 'Grip Claw', "price": 1000, "desc": 'Binding moves (Wrap, Fire Spin...) last 7 turns.'},
    'binding-band': {"name": 'Binding Band', "price": 1000, "desc": 'Binding moves deal 1/6 HP per turn instead of 1/8.'},
    'big-root': {"name": 'Big Root', "price": 1000, "desc": 'Draining moves and Leech Seed restore 30% more HP.'},
    'shell-bell': {"name": 'Shell Bell', "price": 1000, "desc": 'Restores 1/8 of the damage the holder deals.'},
    'lucky-punch': {"name": 'Lucky Punch', "price": 800, "desc": 'Held by Chansey: critical-hit ratio +2 stages.'},
    'metal-powder': {"name": 'Metal Powder', "price": 800, "desc": 'Held by Ditto (not transformed): doubles its Defense.'},
    'quick-powder': {"name": 'Quick Powder', "price": 800, "desc": 'Held by Ditto (not transformed): doubles its Speed.'},
    'liechi-berry': {"name": 'Liechi Berry', "price": 600, "desc": '+1 Attack once, at 1/4 HP or less.'},
    'ganlon-berry': {"name": 'Ganlon Berry', "price": 600, "desc": '+1 Defense once, at 1/4 HP or less.'},
    'salac-berry': {"name": 'Salac Berry', "price": 600, "desc": '+1 Speed once, at 1/4 HP or less.'},
    'petaya-berry': {"name": 'Petaya Berry', "price": 600, "desc": '+1 Sp. Atk once, at 1/4 HP or less.'},
    'apicot-berry': {"name": 'Apicot Berry', "price": 600, "desc": '+1 Sp. Def once, at 1/4 HP or less.'},
    'micle-berry': {"name": 'Micle Berry', "price": 600, "desc": 'At 1/4 HP or less, the next move gets +20% accuracy.'},
    'lansat-berry': {"name": 'Lansat Berry', "price": 600, "desc": 'At 1/4 HP or less, critical-hit ratio +2 stages.'},
    'kee-berry': {"name": 'Kee Berry', "price": 500, "desc": '+1 Defense once, when hit by a physical move.'},
    'maranga-berry': {"name": 'Maranga Berry', "price": 500, "desc": '+1 Sp. Def once, when hit by a special move.'},
    'jaboca-berry': {"name": 'Jaboca Berry', "price": 500, "desc": 'When hit by a physical move, the attacker loses 1/8 of its HP, once.'},
    'rowap-berry': {"name": 'Rowap Berry', "price": 500, "desc": 'When hit by a special move, the attacker loses 1/8 of its HP, once.'},
    'figy-berry': {"name": 'Figy Berry', "price": 500, "desc": 'Heals 1/3 of max HP once, at 1/4 HP or less (Sitrus: 1/4 at half). Confuses Bold, Timid, Modest and Calm natures (they lower Attack).'},
    'wiki-berry': {"name": 'Wiki Berry', "price": 500, "desc": 'Heals 1/3 of max HP once, at 1/4 HP or less (Sitrus: 1/4 at half). Confuses Adamant, Impish, Jolly and Careful natures (they lower Sp. Atk).'},
    'mago-berry': {"name": 'Mago Berry', "price": 500, "desc": 'Heals 1/3 of max HP once, at 1/4 HP or less (Sitrus: 1/4 at half). Confuses Brave, Relaxed, Quiet and Sassy natures (they lower Speed).'},
    'aguav-berry': {"name": 'Aguav Berry', "price": 500, "desc": 'Heals 1/3 of max HP once, at 1/4 HP or less (Sitrus: 1/4 at half). Confuses Naughty, Lax, Naive and Rash natures (they lower Sp. Def).'},
    'iapapa-berry': {"name": 'Iapapa Berry', "price": 500, "desc": 'Heals 1/3 of max HP once, at 1/4 HP or less (Sitrus: 1/4 at half). Confuses Lonely, Hasty, Mild and Gentle natures (they lower Defense).'},
    'cheri-berry': {"name": 'Cheri Berry', "price": 300, "desc": 'Cures paralysis once.'},
    'chesto-berry': {"name": 'Chesto Berry', "price": 300, "desc": 'Cures sleep once.'},
    'pecha-berry': {"name": 'Pecha Berry', "price": 300, "desc": 'Cures poison once.'},
    'rawst-berry': {"name": 'Rawst Berry', "price": 300, "desc": 'Cures burns once.'},
    'aspear-berry': {"name": 'Aspear Berry', "price": 300, "desc": 'Cures freezing once.'},
    'persim-berry': {"name": 'Persim Berry', "price": 300, "desc": 'Cures confusion once.'},
    'leppa-berry': {"name": 'Leppa Berry', "price": 400, "desc": 'Restores 10 PP to a move that runs out, once.'},
}
COMPETITIVE_HELD_ITEMS.update(MORE_HELD_ITEMS)


for _slug, _typ in TYPE_BOOST_ITEMS.items():
    COMPETITIVE_HELD_ITEMS.setdefault(_slug, {"name": _slug.replace("-", " ").title(), "price": 1200,
                                              "desc": f"Boosts the power of the holder's {_typ}-type moves by 20%."})


for _slug, _typ in TYPE_RESIST_BERRIES.items():
    COMPETITIVE_HELD_ITEMS[_slug] = {"name": _slug.replace("-", " ").title(), "price": 400,
                                     "desc": f"Halves damage from a super-effective {_typ}-type move, once."}


COMPETITIVE_HELD_ITEMS["chilan-berry"]["desc"] = "Halves damage from a Normal-type move, once."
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
        lose_hp(att, max(1, pct_hp(att) // 6), log, f"{att['label']} was hurt by {dfn['label']}'s Rocky Helmet!")


def check_weakness_policy(dfn, mult, log, field):
    if it(dfn) == "weakness-policy" and mult > 1 and dfn["current_hp"] > 0:
        change_stages(dfn, dfn, [{"stat": "atk", "change": 2}, {"stat": "spa", "change": 2}], log, field)
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None


def check_balloon_pop(dfn, log):
    if it(dfn) == "air-balloon" and dfn["current_hp"] > 0:
        dfn["held_item"] = None
        log.append(f"{dfn['label']}'s Air Balloon popped!")


def resist_berry_works(dfn, mtype, mult):
    """A type-resist berry halves a super-effective hit of its type; the Chilan Berry any Normal-type hit."""
    if TYPE_RESIST_BERRIES.get(it(dfn)) != mtype or dfn.get("unnerved") or mult <= 0:
        return False
    return mult > 1 or mtype == "Normal"


def check_resist_berry_consumed(dfn, mtype, mult, log):
    if resist_berry_works(dfn, mtype, mult) and dfn["current_hp"] > 0:
        slug = it(dfn)
        log.append(f"{dfn['label']}'s {item_name(slug)} weakened the hit!")
        dfn["consumed_item"], dfn["held_item"] = dfn.get("held_item"), None
        from pokebot.engine.core import ate_berry
        ate_berry(dfn, slug)


def check_red_card(att, dfn, log, field):
    """Red Card: the attacker is dragged out. Only when it can be: a wild one (it flees) or a trainer's with another
    Pokemon able to come in (as in the games, otherwise the card stays and nothing is said)."""
    key = side_key(att)
    can_go = (key == "opp" and not field.get("pvp") and not field.get("trainer")) \
        or any(x is not att and x["current_hp"] > 0 for x in (field.get("parties") or {}).get(key) or ())
    if it(dfn) == "red-card" and dfn["current_hp"] > 0 and att["current_hp"] > 0 and can_go:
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


def use_terrain_seed(poke, log, field):
    """A Seed matching the terrain: +1 Def / SpD, then it's used up. On entry and when that terrain starts."""
    seed = TERRAIN_SEEDS.get(it(poke))
    if not seed or poke["current_hp"] <= 0 or field.get("terrain") != seed[0]:
        return
    name = item_name(poke["held_item"])
    poke["consumed_item"], poke["held_item"] = poke.get("held_item"), None
    log.append(f"{poke['label']} used its {name}!")
    change_stages(poke, poke, [{"stat": seed[1], "change": 1}], log, field)


def apply_on_entry_item(poke, field, log):
    """Entry-only held-item effects: the Air Balloon's announcement, terrain seeds and Booster Energy. Called alongside
    apply_on_entry_abilities."""
    if poke["current_hp"] <= 0:
        return
    slug = it(poke)
    if slug == "air-balloon":                         # announced on entry, as in the games: no Ground moves until it pops
        log.append(f"{poke['label']} floats in the air with its Air Balloon!")
    elif slug in TERRAIN_SEEDS:
        use_terrain_seed(poke, log, field)
    elif slug == "booster-energy" and ab(poke) in ("protosynthesis", "quark-drive"):
        poke["booster_active"] = True
        poke["consumed_item"], poke["held_item"] = poke.get("held_item"), None
        log.append(f"{poke['label']}'s Booster Energy activated its {poke['ability']}!")
        from pokebot.engine.core import announce_paradox_boost
        announce_paradox_boost(poke, field, log)      # which stat, and the HUD's box, right away (not at the turn's end)
