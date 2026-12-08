"""Permanent alternate forms of Pokemon (Rotom's appliances, Therian formes, Origin formes...), changed for free with `!form`.

Pure rules, no Discord and no database, so they can be unit tested. The chosen form is stored in pokedex.form ("heat",
"therian"...; NULL = normal form) while pokemon_id stays the species' Pokedex number. Fusion forms (Kyurem, Calyrex, Necrozma)
also need the Pokemon they fuse with: the trainer must own one (party or box), and it is kept inside the fused Pokemon
until they are unfused (ownership.absorb_partner / release_partner).
"""

from __future__ import annotations

from pokebot.api import normalize_name, species_label

NORMAL_WORDS = {"normal", "base", "default", "original", "reset"}


def _f(slug, label, needs=None):
    return {"slug": slug, "label": label, "needs": needs}      # needs = (Pokedex number, name) of the fusion partner


# species -> Pokedex number (what pokedex.pokemon_id holds) and its alternate forms
FORMS = {
    "rotom": {"dex": 479, "forms": {"heat": _f("rotom-heat", "Heat"), "wash": _f("rotom-wash", "Wash"),
                                    "frost": _f("rotom-frost", "Frost"), "fan": _f("rotom-fan", "Fan"),
                                    "mow": _f("rotom-mow", "Mow")}},
    "tornadus": {"dex": 641, "forms": {"therian": _f("tornadus-therian", "Therian")}},
    "thundurus": {"dex": 642, "forms": {"therian": _f("thundurus-therian", "Therian")}},
    "landorus": {"dex": 645, "forms": {"therian": _f("landorus-therian", "Therian")}},
    "enamorus": {"dex": 905, "forms": {"therian": _f("enamorus-therian", "Therian")}},
    "shaymin": {"dex": 492, "forms": {"sky": _f("shaymin-sky", "Sky")}},
    "hoopa": {"dex": 720, "forms": {"unbound": _f("hoopa-unbound", "Unbound")}},
    "keldeo": {"dex": 647, "forms": {"resolute": _f("keldeo-resolute", "Resolute")}},
    "urshifu": {"dex": 892, "forms": {"rapid-strike": _f("urshifu-rapid-strike", "Rapid Strike")}},
    # (Complete Forme isn't a form to choose: Power Construct turns it Complete in battle, at half HP or less)
    "zygarde": {"dex": 718, "forms": {"10": _f("zygarde-10", "10%")}},
    "deoxys": {"dex": 386, "forms": {"attack": _f("deoxys-attack", "Attack"), "defense": _f("deoxys-defense", "Defense"),
                                     "speed": _f("deoxys-speed", "Speed")}},
    # fusions: the trainer must own the Pokemon it fuses with
    "kyurem": {"dex": 646, "forms": {"black": _f("kyurem-black", "Black", (644, "Zekrom")),
                                     "white": _f("kyurem-white", "White", (643, "Reshiram"))}},
    "calyrex": {"dex": 898, "forms": {"ice": _f("calyrex-ice", "Ice Rider", (896, "Glastrier")),
                                      "shadow": _f("calyrex-shadow", "Shadow Rider", (897, "Spectrier"))}},
    "necrozma": {"dex": 800, "forms": {"dusk": _f("necrozma-dusk", "Dusk Mane", (791, "Solgaleo")),
                                       "dawn": _f("necrozma-dawn", "Dawn Wings", (792, "Lunala"))}},
}


# forms that follow the held item (builder.held_item_form), not `!form`
HELD_ITEM_FORMS = {"ogerpon": "Ogerpon's form follows the mask it holds: give it a Wellspring, Hearthflame or Cornerstone Mask.",
                   "arceus": "Arceus chooses its type on its page in the Activity (Team).",
                   "silvally": "Silvally chooses its type on its page in the Activity (Team).",
                   "zacian": "Zacian is Crowned while it holds the Rusted Sword.",
                   "zamazenta": "Zamazenta is Crowned while it holds the Rusted Shield.",
                   "giratina": "Giratina takes its Origin Forme while it holds the Griseous Core (or Orb).",
                   "dialga": "Dialga takes its Origin Forme while it holds the Adamant Crystal.",
                   "palkia": "Palkia takes its Origin Forme while it holds the Lustrous Globe.",
                   "meloetta": "Meloetta changes to its Pirouette Forme in battle, with Relic Song."}


def species_forms(species):
    return (FORMS.get(normalize_name(species)) or {}).get("forms", {})


def form_slug(pokemon_id, form):
    """PokeAPI name of a stored form for the species with this Pokedex number, or None (normal form / unknown)."""
    for data in FORMS.values():
        if data["dex"] == pokemon_id and form in data["forms"]:
            return data["forms"][form]["slug"]
    return None


def form_label(pokemon_id, form):
    for data in FORMS.values():
        if data["dex"] == pokemon_id and form in data["forms"]:
            return data["forms"][form]["label"]
    return None


def form_list_text(species, current=None):
    parts = []
    for key, f in species_forms(species).items():
        need = f" (needs {f['needs'][1]})" if f["needs"] else ""
        parts.append(f"`{key}` - {f['label']}{need}{' [current]' if key == current else ''}")
    return ", ".join(parts)


def plan_form_change(species, current, wanted, owned_dex):
    """Decides what `!form` does. `current` is the stored form (None = normal), `wanted` the typed form word or None,
    `owned_dex` the set of Pokedex numbers the trainer owns. Returns (ok, message, target) - target None = back to normal."""
    forms = species_forms(species)
    name = species_label(species)
    if normalize_name(species) in HELD_ITEM_FORMS:
        return False, HELD_ITEM_FORMS[normalize_name(species)], None
    if not forms:
        return False, f"{name} has no other forms.", None
    key = normalize_name(wanted) if wanted else None
    if key is None:
        if len(forms) > 1:
            return False, f"Which form? {form_list_text(species, current)}.", None
        key = next(iter(forms))
        if current == key:
            key = "normal"                                   # one alternate form: the command toggles
    if key in NORMAL_WORDS:
        if current is None:
            return False, f"{name} is already in its normal form.", None
        return True, f"{name} returned to its normal form!", None
    if key not in forms:
        return False, f"{name} has no form called **{wanted}**. Forms: {form_list_text(species, current)}.", None
    if current == key:
        return False, f"{name} is already in its {forms[key]['label']} form.", None
    need = forms[key]["needs"]
    if need and need[0] not in owned_dex:
        return False, f"{name} can only take its {forms[key]['label']} form by fusing with **{need[1]}**, and you don't own one.", None
    if need:
        return True, f"{name} fused with {need[1]} and changed to its **{forms[key]['label']}** form!", key
    return True, f"{name} changed to its **{forms[key]['label']}** form!", key


def remap_ability(old_base, new_base, ability, hidden):
    """Ability a Pokemon has after a form change: the same one if the new form has it, else the same slot."""
    def fold(a):
        return normalize_name(a or "")
    new_std, new_hid = new_base.get("std_abilities") or [], new_base.get("hidden_abilities") or []
    known = {fold(a): (a, False) for a in new_std}
    known.update({fold(a): (a, True) for a in new_hid})
    if fold(ability) in known:
        return known[fold(ability)]
    old_list = (old_base.get("hidden_abilities") if hidden else old_base.get("std_abilities")) or []
    idx = next((i for i, a in enumerate(old_list) if fold(a) == fold(ability)), 0)
    pool = (new_hid or new_std) if hidden else new_std
    if not pool:
        return ability, hidden
    return pool[min(idx, len(pool) - 1)], bool(hidden and new_hid)


def legal_moves(moves, new_base):
    """Keeps the stored move slugs the new form can know; an empty learnset (no data) keeps everything."""
    legal = set(new_base.get("levelup") or {}) | set(new_base.get("other") or [])
    return [m for m in moves if m in legal] if legal else list(moves)
