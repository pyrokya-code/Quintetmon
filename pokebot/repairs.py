"""One-time data repairs, run in the background at startup. Each one is safe to run again (it only changes what is
still wrong) and remembers it finished in api_cache, so later starts skip it.

form_abilities_v1: the Ability Capsule / Ability Patch used to read the species' abilities instead of the current
form's, so a Pokemon in another form (Landorus-Therian, Calyrex-Shadow, Rotom-Wash...) could end up with an ability
its form doesn't have. Such a Pokemon gets the ability of the same slot in its form (formchange.remap_ability), as
`!form` would have given it.
"""

from __future__ import annotations

from pokebot.config import LOGGER
from pokebot.database import db, disk_get, disk_set

FORM_ABILITIES = "repair:form_abilities_v1"


async def repair_form_abilities():
    """Returns the number of Pokemon fixed, or None when it already ran or the data couldn't be loaded."""
    from pokebot.api import get_pokemon_base, normalize_name
    from pokebot.formchange import form_slug, remap_ability
    if disk_get(FORM_ABILITIES)[0]:
        return None
    with db() as conn:
        rows = conn.execute("SELECT user_id, id, pokemon_id, form, ability, is_hidden_ability FROM pokedex "
                            "WHERE form IS NOT NULL AND form != ''").fetchall()
    fixed = 0
    for row in rows:
        slug = form_slug(row["pokemon_id"], row["form"])
        if not slug:
            continue
        form_base, species_base = await get_pokemon_base(slug), await get_pokemon_base(row["pokemon_id"])
        if not form_base or not species_base:
            LOGGER.warning("Ability repair: couldn't load %s, will try again at the next start", slug)
            return None
        ability, hidden = remap_ability(species_base, form_base, row["ability"], bool(row["is_hidden_ability"]))
        if normalize_name(ability) == normalize_name(row["ability"] or "") and bool(hidden) == bool(row["is_hidden_ability"]):
            continue
        with db() as conn:
            conn.execute("UPDATE pokedex SET ability = ?, is_hidden_ability = ? WHERE user_id = ? AND id = ? AND ability IS ?",
                         (ability, int(hidden), row["user_id"], row["id"], row["ability"]))
        LOGGER.info("Ability repair: %s (user %s, #%s) %s -> %s", slug, row["user_id"], row["id"], row["ability"], ability)
        fixed += 1
    disk_set(FORM_ABILITIES, {"fixed": fixed})
    LOGGER.info("Ability repair finished: %d Pokemon fixed", fixed)
    return fixed


async def run_repairs():
    try:
        await repair_form_abilities()
    except Exception:
        LOGGER.exception("Ability repair failed; it will try again at the next start")
    try:
        import asyncio
        from pokebot.shiny_luck import recount_once
        await asyncio.to_thread(recount_once)               # (once) the shiny titles count only lucky shinies
    except Exception:
        LOGGER.exception("Lucky shiny recount failed; it will try again at the next start")
    try:
        import asyncio
        from pokebot.point_zero import rebuild_beta_hall
        await asyncio.to_thread(rebuild_beta_hall)          # (once) the beta's Hall of Fame, developers included
    except Exception:
        LOGGER.exception("Hall of Fame rebuild failed; it will try again at the next start")
