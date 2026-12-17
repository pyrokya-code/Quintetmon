"""Test-only custom content: the game ships none (Dec 17, 2026), but the custom/ helpers (register_move,
define_ability, register_pokemon, register_mega, !give presets) still work. Importing this registers a sample set:
the old Zuper Ampharos (custom species, Mega form + stone, ability, three moves) and a two-hit custom move."""
from pokebot.custom.content import GIFTS
from pokebot.custom.tools import define_ability, register_mega, register_move, register_pokemon
from pokebot.engine.core import set_terrain

STATIC_LANCE = register_move(
    "Static Lance", "Electric", 120, category="special", accuracy=100, pp=10, status_effect="par", effect_chance=30,
    drain=50, desc="Heals the user by half the damage it deals. 30% chance to paralyze the target.",
    desc_es="El usuario recupera la mitad del daño que hace. 30 % de probabilidad de paralizar al rival.")
SUCKER_BOLT = register_move("Sucker Bolt", "Electric", 70, category="special", accuracy=100, pp=15, priority=3,
                            desc="Almost always moves first.", desc_es="Casi siempre ataca primero.")
DRACO_PLANET = register_move(
    "Draco Planet", "Dragon", 120, category="special", accuracy=100, pp=10,
    stat_changes=[{"stat": "spa", "change": 2}], stat_target="user", stat_chance=100,
    desc="Raises the user's Sp. Atk by 2 stages after hitting.", desc_es="Sube 2 niveles el Sp. Atk del usuario.")
TWIN_MAGNUM = register_move(
    "Twin Magnum", "Water", 100, category="special", accuracy=100, pp=8, min_hits=2, max_hits=2, makes_contact=False,
    crit_drop=[{"stat": "spd", "change": -2}], desc="Hits twice. Every critical hit lowers the target's Sp. Def by 2 stages.",
    desc_es="Golpea dos veces. Cada golpe crítico baja 2 niveles el Sp. Def del rival.")


def _zuper_entry(att, dfn, log, field):
    set_terrain(field, "electric", log, f"{att['label']}'s Zuperbia's Blessing lit up the battlefield for good!", turns=999)
    if field.get("terrain") == "electric":
        field["terrain_locked"] = True


define_ability(
    "Zuperbia Blessing",
    "When it enters battle it sets a permanent Electric Terrain. Its Electric moves also hit Ground types.",
    desc_es="Al entrar en combate activa un Electric Terrain permanente. Sus movimientos Electric golpean a los Ground.",
    on_entry=_zuper_entry,
    power_mult=lambda att, dfn, move, mtype, field: 1.5 if move.get("class") == "special" and field.get("terrain") == "electric" else 1.0,
    ignore_immunity=lambda att, dfn, move, mtype, field: mtype == "Electric")

ZUPER_FORM = register_pokemon("zuper-ampharos-z", id=90001, based_on="ampharos-mega", types=["Electric", "Dragon"],
                              stats=[120, 50, 120, 150, 120, 152], abilities=["Zuperbia Blessing"],
                              label="Zuper Ampharos Z", is_form=True)
ZUPER_STONE = register_mega("zuper-ampharosite", species="Zuper Ampharos", form=ZUPER_FORM, name="Zuper Ampharosite")
register_pokemon("Zuper Ampharos", id=90100, based_on="ampharos", types=["Electric", "Dragon"],
                 stats=[120, 75, 85, 150, 90, 55])

PERFECT_IVS = {"hp": 31, "attack": 31, "defense": 31, "special-attack": 31, "special-defense": 31, "speed": 31}
GIFTS["zuper-ampharos"] = dict(species="Zuper Ampharos", level=60, nickname="Zuper",
                               moves=[STATIC_LANCE, DRACO_PLANET, SUCKER_BOLT], ability="Static",
                               held_item=ZUPER_STONE, nature="Timid", ivs=PERFECT_IVS,
                               evs={"hp": 4, "special-attack": 252, "speed": 252})
