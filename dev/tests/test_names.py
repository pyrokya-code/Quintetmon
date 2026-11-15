"""Species display names: no stray dashes, and every name still finds its Pokemon (`!info mr-mime`)."""
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.api import SPECIES_LABELS, normalize_name, species_label
from pokebot.database import db, init_db
from pokebot.ownership import find_owned, relabel_species_names
init_db()

assert species_label("zuper-ampharos") == "Zuper Ampharos"
assert species_label("tapu-koko") == "Tapu Koko" and species_label("pikachu") == "Pikachu"
assert species_label("mr-mime") == "Mr. Mime" and species_label("ho-oh") == "Ho-Oh"
assert species_label("Zuper-ampharos") == "Zuper Ampharos"                 # an old stored name
for slug, label in SPECIES_LABELS.items():                                  # every special name maps back to its slug
    assert normalize_name(label) == slug, (slug, label)

# old rows are renamed, and lookups work with any spelling
with db() as c:
    for i, name in enumerate(["Zuper-ampharos", "Mr-mime", "Pikachu"], start=1):
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, exp, moves, ivs, evs, nature, "
                  "friendship, slot, shiny, ability, gender) VALUES (7, ?, 1, ?, 5, 0, '[]', '{}', '{}', 'Hardy', 70, ?, 0, 'x', '-')",
                  (9000 + i, name, i))
assert relabel_species_names() == 2 and relabel_species_names() == 0
# commands pick Pokemon by party slot only, never by name (two Pokemon can share a name)
from pokebot.ownership import party_slot
assert find_owned(7)["pokemon_name"] == "Zuper Ampharos" and find_owned(7, "2")["pokemon_name"] == "Mr. Mime"
assert find_owned(7, "zuper-ampharos") is None and find_owned(7, "7") is None
assert [party_slot(x) for x in (None, "", "3", " 6 ", "0", "7", "pikachu")] == [1, 1, 3, 6, None, None, None]
print("NAME TESTS PASSED")
