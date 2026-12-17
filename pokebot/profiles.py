"""Public profiles: what other trainers see when they open someone's profile (the friend list's "Profile" button).

Each trainer picks up to SHOWCASE_MAX of their Pokemon to show off (user_settings "showcase", a JSON list of pokedex
ids); the profile shows them as they are now (a released / traded one just drops out). Plus the trainer's title,
guild, numbers (Pokedex, badges, Elo, time played, catches...) and their latest lines in Home's feed.

Looks: a shown Pokemon can wear a Mega / Primal / Ultra Burst / item form (Crowned Zacian, Origin Giratina, Ogerpon's
masks) without holding the item, as long as the trainer owns it (bag or held by any of their Pokemon). Mega Rayquaza
needs no item (Dragon Ascent is always learnable), so any Rayquaza can show it. A skin keeps its look. Kept in
user_settings "showcase_looks" ({id: key}, the key is the item slug or "dragon-ascent"); a look whose item is gone
just isn't drawn (it comes back with the item).
"""

from __future__ import annotations

import json

from pokebot.database import db

SHOWCASE_MAX = 6
FEED_SHOWN = 6


class ProfileError(Exception):
    pass


def showcase_ids(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'showcase'", (user_id,)).fetchone()
    try:
        ids = [int(i) for i in json.loads(row["value"])] if row else []
    except (TypeError, ValueError):
        ids = []
    return ids[:SHOWCASE_MAX]


def set_showcase(user_id, ids):
    """Up to SHOWCASE_MAX of the trainer's own Pokemon, in order. Returns the stored list."""
    try:
        ids = list(dict.fromkeys(int(i) for i in (ids or [])))
    except (TypeError, ValueError):
        raise ProfileError("That doesn't look right. Check the values and try again.")
    if len(ids) > SHOWCASE_MAX:
        raise ProfileError(f"You can show at most {SHOWCASE_MAX} Pokemon.")
    with db() as conn:
        if ids:
            marks = ",".join("?" * len(ids))
            mine = {r["id"] for r in conn.execute(f"SELECT id FROM pokedex WHERE user_id = ? AND id IN ({marks})",
                                                  (user_id, *ids))}
            if len(mine) != len(ids):
                raise ProfileError("That Pokemon isn't yours.")
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'showcase', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, json.dumps(ids)))
    looks = looks_of(user_id)
    if any(k not in ids for k in looks):
        _save_looks(user_id, {k: v for k, v in looks.items() if k in ids})
    return ids


RAYQUAZA_LOOK = "dragon-ascent"
# item forms' names (the Megas / Primals / Ultra Necrozma use mega_info's label)
FORM_NAMES = {"zacian-crowned": ("Crowned Zacian", "Zacian Espada Suprema"),
              "zamazenta-crowned": ("Crowned Zamazenta", "Zamazenta Escudo Supremo"),
              "giratina-origin": ("Origin Giratina", "Giratina Origen"),
              "dialga-origin": ("Origin Dialga", "Dialga Origen"),
              "palkia-origin": ("Origin Palkia", "Palkia Origen"),
              "ogerpon-wellspring-mask": ("Wellspring Mask Ogerpon", "Ogerpon Máscara Fuente"),
              "ogerpon-hearthflame-mask": ("Hearthflame Mask Ogerpon", "Ogerpon Máscara Horno"),
              "ogerpon-cornerstone-mask": ("Cornerstone Mask Ogerpon", "Ogerpon Máscara Cimiento")}


def _es_label(label):
    if label.startswith("Primal "):
        return label.removeprefix("Primal ") + " Primigenio"
    if label.startswith("Ultra "):
        return "Ultra-" + label.removeprefix("Ultra ")
    return "Mega-" + label.removeprefix("Mega ") if label.startswith("Mega ") else label


def look_keys(species):
    """Every look a species can wear: the item slugs that give it a form, plus Rayquaza's Dragon Ascent."""
    from pokebot.api import normalize_name
    from pokebot.builder import ITEM_FORMS, OGERPON_MASK_ITEMS
    from pokebot.gamedata import MEGA_BY_MOVE, MEGA_STONES, PRIMAL_ORBS
    species = normalize_name(species or "")
    keys = [s for s, e in MEGA_STONES.items() if e[0] == species]
    keys += [s for s, e in PRIMAL_ORBS.items() if e[0] == species]
    if species == "necrozma":
        keys.append("ultranecrozium-z")
    if species in ITEM_FORMS:
        keys += sorted(ITEM_FORMS[species][0])
    if species == "ogerpon":
        keys += list(OGERPON_MASK_ITEMS)
    if species in MEGA_BY_MOVE:
        keys.append(RAYQUAZA_LOOK)
    return keys


def owned_items(user_id):
    """Item slugs the trainer has: in the bag or held by any of their Pokemon."""
    from pokebot.items import get_inventory
    with db() as conn:
        held = {r["held_item"] for r in conn.execute(
            "SELECT DISTINCT held_item FROM pokedex WHERE user_id = ? AND held_item IS NOT NULL", (user_id,))}
    return set(get_inventory(user_id)) | held


async def _looked(row, key):
    """(the Pokemon from this pokedex row wearing look `key`, {en, es} name) or (None, None) when the look does nothing
    on it (wrong species, a skin, Ultra Burst without Dusk Mane / Dawn Wings...). The real held item stays."""
    from pokebot.builder import apply_battle_level, as_form, pokemon_from_row
    from pokebot.engine.core import mega_info, mega_label
    from pokebot.gamedata import MEGA_BY_MOVE
    from pokebot.api import normalize_name
    row = dict(row)
    real = row.get("held_item")
    if key == RAYQUAZA_LOOK:
        poke = await pokemon_from_row(row)
        form = (MEGA_BY_MOVE.get(normalize_name((poke or {}).get("species") or "")) or (None,))[0]
        info = {"kind": "mega", "form": form, "label": mega_label(form)} if form else None
    else:
        poke = await pokemon_from_row({**row, "held_item": key})
        info = mega_info(poke) if poke else None
    if not poke or poke.get("skin"):
        return None, None
    poke = apply_battle_level(poke, row)
    if info and info["kind"] in ("mega", "primal", "ultra"):
        shown = await as_form(poke, info)
        names = (info["label"], _es_label(info["label"]))
    else:
        base = normalize_name(((poke.get("forms") or {}).get("base") or {}).get("name") or "")
        names = FORM_NAMES.get(base)
        plain = await pokemon_from_row(row)
        same = not names or normalize_name(((plain.get("forms") or {}).get("base") or {}).get("name") or "") == base
        shown = None if same else poke
    if not shown:
        return None, None
    shown["held_item"] = real
    return shown, {"en": names[0], "es": names[1]}


def _row(user_id, mon_id):
    from pokebot.builder import OWNED_COLS
    with db() as conn:
        return conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()


def _allowed(key, species, owned):
    return key in look_keys(species) and (key == RAYQUAZA_LOOK or key in owned)


async def look_options(user_id, mon_id):
    """[{key, name {en, es}, sprite}] of the looks this Pokemon can wear now (items the trainer owns)."""
    from pokebot.activity_api import sprite_url
    row = _row(user_id, mon_id)
    if not row:
        raise ProfileError("That Pokemon isn't yours.")
    owned, out = owned_items(user_id), []
    for key in look_keys(row["pokemon_name"]):
        if not _allowed(key, row["pokemon_name"], owned):
            continue
        shown, names = await _looked(row, key)
        if shown:
            out.append({"key": key, "name": names, "sprite": sprite_url(shown.get("front_sprite"))})
    return out


async def plain_sprite(user_id, mon_id):
    """The picture of a shown Pokemon as it is (no look)."""
    from pokebot.activity_api import sprite_url
    from pokebot.builder import as_shown, pokemon_from_row
    row = _row(user_id, mon_id)
    poke = await pokemon_from_row(row) if row else None
    if not poke:
        return None
    if poke.get("skin"):
        from pokebot.activity_scene import skin_sprite
        return skin_sprite(poke["skin"])
    return sprite_url((await as_shown(poke)).get("front_sprite"))


def looks_of(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'showcase_looks'", (user_id,)).fetchone()
    try:
        data = json.loads(row["value"]) if row else {}
        return {int(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (TypeError, ValueError):
        return {}


def _save_looks(user_id, looks):
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'showcase_looks', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
                     (user_id, json.dumps({str(k): v for k, v in looks.items()})))


async def set_look(user_id, mon_id, key):
    """Puts look `key` on a shown Pokemon (None / "" = as it is). Returns the stored key."""
    try:
        mon_id = int(mon_id)
    except (TypeError, ValueError):
        raise ProfileError("That doesn't look right. Check the values and try again.")
    if mon_id not in showcase_ids(user_id):
        raise ProfileError("That Pokemon isn't in your showcase.")
    looks = looks_of(user_id)
    if key:
        if key not in {o["key"] for o in await look_options(user_id, mon_id)}:
            raise ProfileError("You need the item for that form.")
        looks[mon_id] = key
    else:
        looks.pop(mon_id, None)
    _save_looks(user_id, looks)
    return key or None


async def showcase(user_id):
    """[{id, look, ...summary}] of the shown Pokemon the trainer still owns, in their order, each in its look."""
    from pokebot.activity_api import chat_mon
    out, looks = [], looks_of(user_id)
    owned = owned_items(user_id) if looks else set()
    for mon_id in showcase_ids(user_id):
        look = looks.get(mon_id)
        try:
            row = _row(user_id, mon_id) if look else None
            shown = None
            if row and _allowed(look, row["pokemon_name"], owned):
                shown, _names = await _looked(row, look)
            snap = await chat_mon(user_id, mon_id, shown=shown)
        except Exception:
            snap, shown = None, None
        if snap:
            name = (row or _row(user_id, mon_id) or {"pokemon_name": ""})["pokemon_name"]
            out.append({"id": mon_id, "look": look if shown else None, "lookable": bool(look_keys(name)), **snap})
    return out


async def public(user_id, viewer=None, lang="en"):
    """Everything the profile page shows, or None for someone who isn't registered."""
    from pokebot import feed, playtime
    from pokebot.gyms import badges_of, elite_done, gym_keys
    from pokebot.ranked import get_rating, tier_of
    from pokebot.titles import badge as title_badge, owned as titles_owned, stats as title_stats
    with db() as conn:
        tr_row = conn.execute("SELECT name, pvp_wins, pvp_losses FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
        if not tr_row:
            return None
        av = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'avatar'", (user_id,)).fetchone()
        guild = None
        try:
            from pokebot.guilds import tables as guild_tables
            guild_tables(conn)
            g = conn.execute("SELECT g.id, g.name, g.tag, g.logo, m.role FROM guild_members m JOIN guilds g ON g.id = m.guild_id "
                             "WHERE m.user_id = ?", (user_id,)).fetchone()
            if g:
                guild = {"id": g["id"], "name": g["name"], "tag": g["tag"], "logo": g["logo"], "role": g["role"]}
        except Exception:
            guild = None
    st = title_stats(user_id)
    won = badges_of(user_id)
    rank = get_rating(user_id)
    try:
        from pokebot.battlepass import progress, level_of, season_at
        import time
        season = season_at(time.time())
        pass_level = level_of(progress(user_id, season["key"])[0]) if season else None
    except Exception:
        pass_level = None
    return {
        "id": str(user_id), "name": tr_row["name"], "me": viewer == user_id,
        "avatar": av["value"] if av else None, "title": title_badge(user_id), "guild": guild,
        "played": playtime.played(user_id),
        "numbers": {"species": st.get("species", 0), "shinies": st.get("shinies", 0),
                    "badges": len(won & set(gym_keys())), "badges_total": len(gym_keys()), "champion": elite_done(won),
                    "rating": rank["rating"], "tier": tier_of(rank["rating"]), "peak": rank["peak"],
                    "pvp_wins": tr_row["pvp_wins"] or 0, "pvp_losses": tr_row["pvp_losses"] or 0,
                    "catches": st.get("catch", 0), "wild_wins": st.get("wild_win", 0), "raids": st.get("raid", 0),
                    "hatched": st.get("hatch", 0), "titles": len(titles_owned(user_id)), "pass_level": pass_level},
        "feed": feed.recent(viewer, lang, FEED_SHOWN, user=user_id),
        "showcase": await showcase(user_id),
    }
