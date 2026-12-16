"""Move metadata tables (flags, categories, special-case sets) and the `make_move` factory."""

from __future__ import annotations


# Stat changes applied to the user/target. Overrides PokeAPI where the API data is missing or unreliable.
# (chance for secondary effects still comes from the API, e.g. Charge Beam 70%, Fiery Dance 50%)
STATIC_STAT_CHANGES = {
    "spicy-extract": ([("atk", 2), ("def", -2)], "target"), "shelter": ([("def", 2)], "user"),
    "draco-meteor": ([("spa", -2)], "user"), "overheat": ([("spa", -2)], "user"),
    "leaf-storm": ([("spa", -2)], "user"), "fleur-cannon": ([("spa", -2)], "user"),
    "psycho-boost": ([("spa", -2)], "user"), "superpower": ([("atk", -1), ("def", -1)], "user"),
    "close-combat": ([("def", -1), ("spd", -1)], "user"), "hammer-arm": ([("spe", -1)], "user"),
    "dragon-ascent": ([("def", -1), ("spd", -1)], "user"),
    "v-create": ([("def", -1), ("spd", -1), ("spe", -1)], "user"),
    "armor-cannon": ([("def", -1), ("spd", -1)], "user"), "spin-out": ([("spe", -2)], "user"),
    "make-it-rain": ([("spa", -1)], "user"), "headlong-rush": ([("def", -1), ("spd", -1)], "user"),
    "ice-hammer": ([("spe", -1)], "user"),
    "hyperspace-fury": ([("def", -1)], "user"), "clanging-scales": ([("def", -1)], "user"),
    "scale-shot": ([("spe", 1), ("def", -1)], "user"),
    "flame-charge": ([("spe", 1)], "user"), "trailblaze": ([("spe", 1)], "user"),
    "rapid-spin": ([("spe", 1)], "user"), "power-up-punch": ([("atk", 1)], "user"),
    "charge-beam": ([("spa", 1)], "user"), "fiery-dance": ([("spa", 1)], "user"),
    "torch-song": ([("spa", 1)], "user"),
    "swords-dance": ([("atk", 2)], "user"), "dragon-dance": ([("atk", 1), ("spe", 1)], "user"),
    "nasty-plot": ([("spa", 2)], "user"), "calm-mind": ([("spa", 1), ("spd", 1)], "user"),
    "bulk-up": ([("atk", 1), ("def", 1)], "user"), "agility": ([("spe", 2)], "user"),
    "rock-polish": ([("spe", 2)], "user"), "autotomize": ([("spe", 2)], "user"),
    "shift-gear": ([("atk", 1), ("spe", 2)], "user"),
    "quiver-dance": ([("spa", 1), ("spd", 1), ("spe", 1)], "user"),
    "iron-defense": ([("def", 2)], "user"), "acid-armor": ([("def", 2)], "user"),
    "barrier": ([("def", 2)], "user"), "amnesia": ([("spd", 2)], "user"),
    "tail-glow": ([("spa", 3)], "user"), "cotton-guard": ([("def", 3)], "user"),
    "shell-smash": ([("atk", 2), ("spa", 2), ("spe", 2), ("def", -1), ("spd", -1)], "user"),
    "coil": ([("atk", 1), ("def", 1), ("acc", 1)], "user"), "work-up": ([("atk", 1), ("spa", 1)], "user"),
    "hone-claws": ([("atk", 1), ("acc", 1)], "user"), "cosmic-power": ([("def", 1), ("spd", 1)], "user"),
    "defend-order": ([("def", 1), ("spd", 1)], "user"), "minimize": ([("eva", 2)], "user"),
    "double-team": ([("eva", 1)], "user"), "harden": ([("def", 1)], "user"), "withdraw": ([("def", 1)], "user"),
    "howl": ([("atk", 1)], "user"), "sharpen": ([("atk", 1)], "user"), "meditate": ([("atk", 1)], "user"),
    "growth": ([("atk", 1), ("spa", 1)], "user"), "victory-dance": ([("atk", 1), ("def", 1), ("spe", 1)], "user"),
    "growl": ([("atk", -1)], "target"), "tail-whip": ([("def", -1)], "target"), "leer": ([("def", -1)], "target"),
    "string-shot": ([("spe", -2)], "target"), "screech": ([("def", -2)], "target"),
    "scary-face": ([("spe", -2)], "target"), "fake-tears": ([("spd", -2)], "target"),
    "metal-sound": ([("spd", -2)], "target"), "charm": ([("atk", -2)], "target"),
    "feather-dance": ([("atk", -2)], "target"), "captivate": ([("spa", -2)], "target"),
    "sweet-scent": ([("eva", -2)], "target"), "defog": ([("eva", -1)], "target"),
    "noble-roar": ([("atk", -1), ("spa", -1)], "target"), "tickle": ([("atk", -1), ("def", -1)], "target"),
    "confide": ([("spa", -1)], "target"), "eerie-impulse": ([("spa", -2)], "target"),
    "sand-attack": ([("acc", -1)], "target"), "smokescreen": ([("acc", -1)], "target"),
    "flash": ([("acc", -1)], "target"), "kinesis": ([("acc", -1)], "target"),
    "cotton-spore": ([("spe", -2)], "target"), "play-nice": ([("atk", -1)], "target"),
    "baby-doll-eyes": ([("atk", -1)], "target"), "swagger": ([("atk", 2)], "target"),
    "flatter": ([("spa", 1)], "target"),
}


DYNAMIC_POWER_MOVES = {"beat-up", "magnitude", "trump-card", "hard-press", "pika-papow", "veevee-volley", "present", "spit-up",
                       "natural-gift", "fling", "return", "frustration", "echoed-voice", "triple-axel", "triple-kick", "grass-knot", "low-kick", "heavy-slam", "heat-crash"}


RECHARGE_MOVES = {"hyper-beam", "giga-impact", "blast-burn", "frenzy-plant", "hydro-cannon",
                  "rock-wrecker", "roar-of-time", "eternabeam", "prismatic-laser", "meteor-assault"}


TRAPPING_MOVES = {"bind", "fire-spin", "whirlpool", "sand-tomb", "wrap", "clamp",
                  "magma-storm", "infestation", "snap-trap"}


ALWAYS_CRIT_MOVES = {"wicked-blow", "flower-trick", "frost-breath", "storm-throw", "surging-strikes"}


TWO_HIT_MOVES = {"tachyon-cutter", "double-iron-bash", "double-kick", "dual-wingbeat", "dual-chop",
                 "dragon-darts", "bonemerang", "double-hit", "twineedle", "gear-grind"}


SELF_KO_MOVES = {"explosion", "self-destruct", "misty-explosion"}


COUNTER_MOVES = {"counter": "physical", "mirror-coat": "special", "metal-burst": "both"}


TWO_TURN_MOVES = {"solar-beam", "solar-blade", "razor-wind", "skull-bash", "sky-attack", "freeze-shock",
                  "ice-burn", "meteor-beam", "electro-shot", "fly", "dig", "dive", "bounce",
                  "phantom-force", "shadow-force", "geomancy"}


SEMI_INVULNERABLE = {"fly": "fly", "bounce": "bounce", "dig": "dig", "dive": "dive",
                     "phantom-force": "phantom-force", "shadow-force": "shadow-force"}


# moves that CAN hit a semi-invulnerable target
SEMI_INV_HITS = {
    "fly": {"thunder", "hurricane", "gust", "twister", "sky-uppercut", "smack-down"},
    "bounce": {"thunder", "hurricane", "gust", "twister", "sky-uppercut", "smack-down"},
    "dig": {"earthquake", "fissure", "magnitude", "bulldoze"},
    "dive": {"surf", "whirlpool"},
}


CHARGE_BOOSTS = {"meteor-beam": [("spa", 1)], "skull-bash": [("def", 1)], "electro-shot": [("spa", 1)]}


PIVOT_MOVES = {"u-turn", "volt-switch", "flip-turn", "parting-shot", "baton-pass", "chilly-reception", "teleport"}


POWDER_MOVES = {"sleep-powder", "stun-spore", "poison-powder", "spore", "cotton-spore", "powder"}


FORCE_SWITCH_DAMAGE = {"dragon-tail", "circle-throw"}


CLEARS_HAZARDS = {"rapid-spin", "mortal-spin"}


FIRST_TURN_ONLY = {"fake-out", "first-impression", "mat-block"}


HP_RECOIL = {"steel-beam": 0.5, "mind-blown": 0.5, "chloroblast": 0.5}      # % of MAX hp (not of damage)


CRASH_MOVES = {"jump-kick", "high-jump-kick", "axe-kick", "supercell-slam"}                              # lose 1/2 max HP on miss


RAMPAGE_MOVES = {"outrage", "thrash", "petal-dance", "raging-fury"}


THAW_MOVES = {"flame-wheel", "sacred-fire", "flare-blitz", "fusion-flare", "scald", "steam-eruption",
              "burn-up", "scorching-sands", "pyro-ball", "matcha-gotcha"}


PROTECT_BREAKERS = {"phantom-force", "shadow-force", "feint", "hyperspace-fury", "hyperspace-hole", "mighty-cleave"}
# aimed at the foe but not stopped by Protect (Showdown: no "protect" flag); they don't break it either
PROTECT_IGNORERS = {"roar", "whirlwind", "mean-look", "block", "play-nice", "tearful-look", "confide",
                    "bestow", "hyper-drill", "curse", "psych-up", "transform", "sketch", "perish-song", "haze"}
# status moves Magic Bounce / Magic Coat send back (Showdown: "reflectable")
REFLECTABLE = frozenset((
    "attract", "baby-doll-eyes", "block", "captivate", "charm", "confide", "confuse-ray", "corrosive-gas",
    "cotton-spore", "dark-void", "defog", "disable", "eerie-impulse", "embargo", "encore", "entrainment",
    "fake-tears", "feather-dance", "flash", "flatter", "floral-healing", "foresight", "forests-curse", "gastro-acid",
    "glare", "grass-whistle", "growl", "heal-block", "heal-pulse", "hypnosis", "kinesis", "leech-seed", "leer",
    "lovely-kiss", "magic-powder", "mean-look", "metal-sound", "miracle-eye", "noble-roar", "odor-sleuth",
    "parting-shot", "play-nice", "poison-gas", "poison-powder", "powder", "purify", "roar", "sand-attack",
    "scary-face", "screech", "simple-beam", "sing", "sleep-powder", "smokescreen", "soak", "spicy-extract",
    "spider-web", "spikes", "spite", "spore", "stealth-rock", "sticky-web", "strength-sap", "string-shot",
    "stun-spore", "supersonic", "swagger", "sweet-kiss", "sweet-scent", "tail-whip", "tar-shot", "taunt",
    "tearful-look", "telekinesis", "thunder-wave", "tickle", "topsy-turvy", "torment", "toxic", "toxic-spikes",
    "toxic-thread", "trick-or-treat", "venom-drench", "whirlwind", "will-o-wisp", "worry-seed", "yawn",
))

# every other real status move (custom ones fall back to the effect-based rule)
STATUS_MOVES_KNOWN = frozenset((
    "acid-armor", "acupressure", "after-you", "agility", "ally-switch", "amnesia", "aqua-ring", "aromatherapy",
    "aromatic-mist", "assist", "aurora-veil", "autotomize", "baneful-bunker", "barrier", "baton-pass", "belly-drum",
    "bestow", "bulk-up", "burning-bulwark", "calm-mind", "camouflage", "celebrate", "charge", "chilly-reception",
    "clangorous-soul", "coaching", "coil", "conversion", "conversion-2", "copycat", "cosmic-power", "cotton-guard",
    "court-change", "crafty-shield", "curse", "decorate", "defend-order", "defense-curl", "destiny-bond", "detect",
    "doodle", "double-team", "dragon-cheer", "dragon-dance", "electric-terrain", "electrify", "endure",
    "extreme-evoboost", "fairy-lock", "fillet-away", "flower-shield", "focus-energy", "follow-me", "gear-up",
    "geomancy", "grassy-terrain", "gravity", "growth", "grudge", "guard-split", "guard-swap", "hail", "happy-hour",
    "harden", "haze", "heal-bell", "heal-order", "healing-wish", "heart-swap", "helping-hand", "hold-hands",
    "hone-claws", "howl", "imprison", "ingrain", "instruct", "ion-deluge", "iron-defense", "jungle-healing",
    "kings-shield", "laser-focus", "life-dew", "light-screen", "lock-on", "lucky-chant", "lunar-blessing",
    "lunar-dance", "magic-coat", "magic-room", "magnet-rise", "magnetic-flux", "mat-block", "max-guard", "me-first",
    "meditate", "memento", "metronome", "milk-drink", "mimic", "mind-reader", "minimize", "mirror-move", "mist",
    "misty-terrain", "moonlight", "morning-sun", "mud-sport", "nasty-plot", "nature-power", "nightmare",
    "no-retreat", "obstruct", "octolock", "pain-split", "perish-song", "power-shift", "power-split", "power-swap",
    "power-trick", "protect", "psych-up", "psychic-terrain", "psycho-shift", "quash", "quick-guard", "quiver-dance",
    "rage-powder", "rain-dance", "recover", "recycle", "reflect", "reflect-type", "refresh", "rest",
    "revival-blessing", "rock-polish", "role-play", "roost", "rototiller", "safeguard", "sandstorm", "sharpen",
    "shed-tail", "shell-smash", "shelter", "shift-gear", "shore-up", "silk-trap", "sketch", "skill-swap",
    "slack-off", "sleep-talk", "snatch", "snowscape", "soft-boiled", "speed-swap", "spiky-shield", "splash",
    "stockpile", "stuff-cheeks", "substitute", "sunny-day", "swallow", "switcheroo", "swords-dance", "synthesis",
    "tail-glow", "tailwind", "take-heart", "teatime", "teeter-dance", "teleport", "tidy-up", "transform", "trick",
    "trick-room", "victory-dance", "water-sport", "wide-guard", "wish", "withdraw", "wonder-room", "work-up",
))


# status moves aimed at the foe that go through its Substitute (Showdown: "bypasssub"; sound moves do too)
BYPASS_SUB = {"after-you", "attract", "bestow", "conversion-2", "curse", "defog", "disable", "encore", "foresight",
              "guard-swap", "heart-swap", "instruct", "me-first", "mimic", "miracle-eye", "odor-sleuth", "play-nice",
              "powder", "power-swap", "psych-up", "reflect-type", "role-play", "sketch", "skill-swap", "speed-swap",
              "spite", "taunt", "torment", "whirlwind"}
# shields that stop only attacks: a status move goes through them (Showdown: checkMoveBypassesProtect(blockStatus=False))
STATUS_THROUGH_SHIELDS = {"kings-shield", "obstruct", "silk-trap", "burning-bulwark"}
# work on the user's side here but need to reach the foe, so Protect stops them (Showdown: "protect" flag)
PROTECTED_SWAPS = {"guard-split", "power-split", "guard-swap", "power-swap", "heart-swap", "speed-swap",
                   "reflect-type", "lock-on", "mind-reader"}


SCREEN_BREAKERS = {"brick-break", "psychic-fangs", "raging-bull"}


HAZARD_ON_HIT = {"ceaseless-edge": "spikes", "stone-axe": "stealth-rock"}


LOSE_TYPE_MOVES = {"burn-up": "Fire", "double-shock": "Electric"}


SUCKER_MOVES = {"sucker-punch", "thunderclap"}


THREE_HIT_POWER_INCREASE_MOVES = {
    "triple-axel": [20, 40, 60],
    "triple-kick": [10, 20, 30],
    "population-bomb": [20] * 10,
}


SOUND_MOVES = {
    "round", "hyper-voice", "bug-buzz", "snore", "uproar", "boomburst", "chatter",
    "disarming-voice", "echoed-voice", "relic-song", "overdrive", "howl", "roar",
    "sing", "grass-whistle", "metal-sound", "screech", "supersonic", "parting-shot",
    "torch-song", "alluring-voice", "sparkling-aria", "clanging-scales", "clangorous-soul",
    "perish-song", "growl", "eerie-spell", "noble-roar", "confide", "psychic-noise", "snarl",
}


WIND_MOVES = {"hurricane", "heat-wave", "bleakwind-storm", "sandsear-storm", "springtide-storm", "wildbolt-storm",
              "blizzard", "icy-wind", "twister", "air-cutter", "gust", "petal-blizzard", "fairy-wind", "razor-wind"}


DANCE_MOVES = {"dragon-dance", "swords-dance", "quiver-dance", "feather-dance", "fiery-dance", "petal-dance",
               "revelation-dance", "victory-dance", "aqua-step", "lunar-dance", "teeter-dance"}


SLICING_MOVES = {"air-slash", "cut", "slash", "night-slash", "psyblade", "bitter-blade", "sacred-sword", "secret-sword",
                 "razor-shell", "solar-blade", "stone-axe", "aqua-cutter", "population-bomb", "cross-poison",
                 "x-scissor", "leaf-blade", "psycho-cut", "fury-cutter", "ceaseless-edge", "kowtow-cleave",
                 "tachyon-cutter", "mighty-cleave", "razor-leaf", "air-cutter"}


PUNCHING_MOVES = {"fire-punch", "ice-punch", "thunder-punch", "bullet-punch", "mach-punch", "drain-punch",
                  "shadow-punch", "focus-punch", "hammer-arm", "power-up-punch", "rage-fist", "surging-strikes",
                  "wicked-blow", "plasma-fists", "jet-punch", "double-iron-bash", "comet-punch", "dynamic-punch",
                  "mega-punch", "meteor-mash", "sky-uppercut", "ice-hammer"}


BITING_MOVES = {"bite", "crunch", "thunder-fang", "ice-fang", "fire-fang", "poison-fang", "psychic-fangs",
                "hyper-fang", "fishious-rend", "jaw-lock"}


BULLET_MOVES = {"shadow-ball", "sludge-bomb", "energy-ball", "electro-ball", "gyro-ball", "focus-blast",
                "aura-sphere", "pollen-puff", "pyro-ball", "rock-wrecker", "acid-spray", "zap-cannon",
                "seed-bomb", "mud-bomb", "octazooka", "weather-ball", "magnet-bomb", "egg-bomb", "barrage",
                "bullet-seed", "ice-ball", "searing-shot", "beak-blast"}


PULSE_MOVES = {"dark-pulse", "dragon-pulse", "water-pulse", "aura-sphere", "terrain-pulse", "origin-pulse"}


# Physical moves that do NOT make contact (PokeAPI has no contact flag, so we keep a list).
NON_CONTACT_PHYSICAL = {
    "earthquake", "rock-slide", "rock-blast", "stone-edge", "rock-tomb", "rock-throw", "rock-wrecker",
    "bullet-seed", "icicle-spear", "icicle-crash", "pin-missile", "poison-sting", "twineedle", "barrage",
    "bone-rush", "bone-club", "bonemerang", "egg-bomb", "magnitude", "bulldoze", "fissure", "razor-leaf",
    "seed-bomb", "gunk-shot", "psycho-cut", "aqua-cutter", "dragon-darts", "poltergeist", "shadow-bone",
    "ice-shard", "diamond-storm", "smack-down", "thousand-arrows", "thousand-waves", "precipice-blades",
    "explosion", "self-destruct", "fling", "flower-trick", "freeze-shock", "triple-dive", "order-up",
    "barb-barrage", "mountain-gale", "spike-cannon", "attack-order", "leaf-tornado", "scale-shot",
    "magnet-bomb", "mud-shot", "steel-beam", "lands-wrath", "pyro-ball", "sandsear-storm",
}


# Special moves that DO make contact
SPECIAL_CONTACT = {"draining-kiss", "grass-knot", "infestation", "petal-dance", "trump-card", "wring-out",
                   "electro-drift", "lick"}


# The flags above follow Pokemon Showdown's Gen 9 data for every move it knows (move_flags.py, generated); the lists
# above only still decide moves it doesn't know (custom moves). Updated in place: modules that imported a set see it.
from pokebot.move_flags import (FLAG_BITE, FLAG_BULLET, FLAG_PULSE, FLAG_PUNCH, FLAG_SLICING, FLAG_SOUND, FLAG_WIND,
                                KNOWN_MOVES)
for _old, _flag in ((SOUND_MOVES, FLAG_SOUND), (WIND_MOVES, FLAG_WIND), (SLICING_MOVES, FLAG_SLICING),
                    (PUNCHING_MOVES, FLAG_PUNCH), (BITING_MOVES, FLAG_BITE), (BULLET_MOVES, FLAG_BULLET),
                    (PULSE_MOVES, FLAG_PULSE)):
    _keep = {m for m in _old if m not in KNOWN_MOVES}
    _old.clear()
    _old.update(_flag | _keep)


# What PokeAPI leaves out or has wrong for some moves (checked against Showdown's Gen 9 data): applied on top of the
# parsed move (api.parse_move).
def _st(target, chance, **ch):
    return {"stat_changes": [{"stat": k, "change": v} for k, v in ch.items()], "stat_target": target, "stat_chance": chance}


MOVE_FIXES = {
    # Rototiller boosts only grounded Grass types, both sides (PokeAPI files it as a plain stat raise on the target)
    "rototiller": {"effect": "rototiller", "target": "user", "stat_changes": [], "stat_target": None},
    # PokeAPI files these as "swagger" (stats + an ailment): they'd confuse. Their own handlers (engine/extra_moves.py)
    **{slug: {"effect": slug, "arg": None, "target": "target", "stat_changes": [], "stat_target": None}
       for slug in ("toxic-thread", "tar-shot", "venom-drench")},
    # PokeAPI leaves these effects out (Showdown): Axe Kick 30% confusion; Alluring Voice confuses a target whose stats
    # rose this turn (core.try_inflict_status checks the "this turn" part, as for Burning Jealousy's burn)
    "axe-kick": {"status_effect": "conf", "effect_chance": 30},
    "comeuppance": {"counter": "both"},
    "syrup-bomb": {"stat_changes": [], "stat_target": None, "effect_chance": None},   # no drop on the hit: -1 Spe at
                                                          # the end of 3 turns (execution / turn._eot_syrup_bomb)                   # 1.5x the damage it took this turn, like Metal Burst
    "alluring-voice": {"status_effect": "conf", "effect_chance": 100},
    # Pokemon Champions balance patch (Dec 2, 2026): five moves more accurate, Rock Slide flinches less
    "screech": {"accuracy": 100},
    "metal-sound": {"accuracy": 100},
    "steel-wing": {"accuracy": 100},
    "frost-breath": {"accuracy": 100},
    "rock-slide": {"accuracy": 95, "flinch_chance": 20},
    "geomancy": {"two_turn": True},           # it charges first, then the boosts (moves read before the fix included)
    # Sunsteel Strike, Moongeist Beam, Photon Geyser: they ignore the target's ability (like Mold Breaker)
    "sunsteel-strike": {"ignores_abilities": True},
    "moongeist-beam": {"ignores_abilities": True},
    "photon-geyser": {"ignores_abilities": True},
    "barb-barrage": {"status_effect": "psn", "effect_chance": 50},
    "blazing-torque": {"status_effect": "brn", "effect_chance": 30},
    "combat-torque": {"status_effect": "par", "effect_chance": 30},
    "noxious-torque": {"status_effect": "psn", "effect_chance": 30},
    "wicked-torque": {"status_effect": "slp", "effect_chance": 10},
    "magical-torque": {"status_effect": "conf", "effect_chance": 30},
    "infernal-parade": {"status_effect": "brn", "effect_chance": 30},
    "malignant-chain": {"status_effect": "tox", "effect_chance": 50},
    "matcha-gotcha": {"status_effect": "brn", "effect_chance": 20, "drain": 50},
    "mortal-spin": {"status_effect": "psn", "effect_chance": 100},
    "sandsear-storm": {"status_effect": "brn", "effect_chance": 20},
    "wildbolt-storm": {"status_effect": "par", "effect_chance": 20},
    "bleakwind-storm": _st("target", 30, spe=-1),
    "springtide-storm": _st("target", 30, atk=-1),
    "bitter-malice": _st("target", 100, atk=-1),
    "esper-wing": {**_st("user", 100, spe=1), "crit_rate": 1},
    "mystical-power": _st("user", 100, spa=1),
    "psyshield-bash": _st("user", 100, **{"def": 1}),
    "triple-arrows": {**_st("target", 50, **{"def": -1}), "flinch_chance": 30, "crit_rate": 1},
    "mountain-gale": {"flinch_chance": 30},
    "upper-hand": {"flinch_chance": 100},
    "bitter-blade": {"drain": 50},
    "bouncy-bubble": {"drain": 50},
    "aqua-cutter": {"crit_rate": 1},
    "ivy-cudgel": {"crit_rate": 1},
    "twin-beam": {"min_hits": 2, "max_hits": 2},
    "triple-dive": {"min_hits": 3, "max_hits": 3},
    "wave-crash": {"drain": -33},
    # Secret Power: 30% paralysis (the terrain changes it: try_inflict_status). PokeAPI gives it no effect, so
    # Sheer Force didn't boost it either.
    "secret-power": {"status_effect": "par", "effect_chance": 30},
    "take-heart": {"pp": 15},                  # (Showdown; PokeAPI has 10)
}


UNSPECIFIED_POWER_MOVES = {
    "grass-knot", "low-kick", "flail", "reversal", "eruption", "water-spout",
    "heavy-slam", "heat-crash", "gyro-ball", "electro-ball", "stored-power",
    "power-trip", "punishment", "wring-out", "crush-grip", "return", "frustration", "echoed-voice",
    "triple-axel", "triple-kick", "last-respects", "payback", "bolt-beak", "fishious-rend",
    "rising-voltage", "terrain-pulse",
    "beat-up", "magnitude", "trump-card", "hard-press", "pika-papow", "veevee-volley", "present", "spit-up", "natural-gift", "fling",
}

# Natural Gift: the berry's type (every berry here is 80 power)
NATURAL_GIFT_TYPES = {"oran-berry": "Poison", "sitrus-berry": "Psychic", "lum-berry": "Flying", "occa-berry": "Fire",
                      "passho-berry": "Water", "wacan-berry": "Electric", "rindo-berry": "Grass", "yache-berry": "Ice",
                      "chople-berry": "Fighting", "kebia-berry": "Poison", "shuca-berry": "Ground",
                      "coba-berry": "Flying", "payapa-berry": "Psychic", "tanga-berry": "Bug", "charti-berry": "Rock",
                      "kasib-berry": "Ghost", "haban-berry": "Dragon", "colbur-berry": "Dark", "babiri-berry": "Steel",
                      "roseli-berry": "Fairy", "chilan-berry": "Normal"}
# Fling's power by item (anything else: 30); berries, herbs and the like 10
FLING_POWER = {"thick-club": 90, "hard-stone": 100, "rocky-helmet": 60, "terrain-extender": 60, "heavy-duty-boots": 80,
               "assault-vest": 80, "eviolite": 40, "weakness-policy": 80, "black-sludge": 30, "life-orb": 30,
               "choice-band": 10, "choice-specs": 10, "choice-scarf": 10, "focus-sash": 10, "leftovers": 10,
               "air-balloon": 10, "red-card": 10, "eject-button": 10, "mental-herb": 10, "white-herb": 10,
               "power-herb": 10, "expert-belt": 10, "safety-goggles": 80, "booster-energy": 30, "light-clay": 30,
               "damp-rock": 60, "heat-rock": 60, "icy-rock": 40, "smooth-rock": 10}


CONDITIONAL_DOUBLE_MOVES = {
    "acrobatics": (55, 110, "Double PWR (110) - no held items"),
    "assurance": (60, 120, "Double PWR (120) if target already damaged"),
    "facade": (70, 140, "Double PWR (140) if status condition"),
    "hex": (65, 130, "Double PWR (130) if target status condition"),
    "venoshock": (65, 130, "Double PWR (130) if target poisoned"),
    "brine": (65, 130, "Double PWR (130) if target HP <= 50%"),
    "retaliate": (70, 140, "Double PWR (140) if ally fainted last turn"),
    "avalanche": (60, 120, "Double PWR (120) if user took damage"),
    "revenge": (60, 120, "Double PWR (120) if user took damage"),
    "barb-barrage": (60, 120, "Double PWR (120) if target poisoned"),
    "infernal-parade": (60, 120, "Double PWR (120) if target status condition"),
    "weather-ball": (50, 100, "Double PWR (100) in active weather, type changes"),
}


VARIABLE_POWER_MOVES = UNSPECIFIED_POWER_MOVES | set(CONDITIONAL_DOUBLE_MOVES.keys())


AILMENT_TO_STATUS = {
    "paralysis": "par", "burn": "brn", "poison": "psn", "sleep": "slp", "confusion": "conf", "freeze": "frz",
}


# "level" = user level, "half" = half of target's current HP, "ohko" = one-hit KO, "endeavor" = HP gap
FIXED_DAMAGE = {"final-gambit": "gambit", "psywave": "psywave", "bide": "bide", "dragon-rage": 40, "sonic-boom": 20, "night-shade": "level", "seismic-toss": "level",
                "super-fang": "half", "natures-madness": "half", "ruination": "half", "endeavor": "endeavor",
                "fissure": "ohko", "guillotine": "ohko", "horn-drill": "ohko", "sheer-cold": "ohko"}


SLUG_EFFECTS = {
    # moves for an ally: they fail with nobody beside the user; a raid's team plays them (raid_combat.py)
    "helping-hand": ("ally", None), "coaching": ("ally", None), "decorate": ("ally", None),
    # moves for double battles: with no ally (singles) the ally ones fail; a raid runs them with its team
    "follow-me": ("ally", None), "rage-powder": ("ally", None), "ally-switch": ("ally", None),
    "hold-hands": ("ally", None), "dragon-cheer": ("ally", None), "spotlight": ("ally", None),
    "after-you": ("after-you", None), "quash": ("quash", None), "instruct": ("instruct", None),
    "wide-guard": ("team-guard", "wide_guard"), "quick-guard": ("team-guard", "quick_guard"),
    "crafty-shield": ("team-guard", "crafty_shield"), "mat-block": ("team-guard", "mat_block"),
    "happy-hour": ("happy-hour", None), "teatime": ("teatime", None), "sketch": ("sketch", None),
    "aromatic-mist": ("ally", None), "magnetic-flux": ("ally", None), "gear-up": ("ally", None),
    "rain-dance": ("weather", "rain"), "sunny-day": ("weather", "sun"),
    "sandstorm": ("weather", "sand"), "hail": ("weather", "snow"), "snowscape": ("weather", "snow"),
    "chilly-reception": ("weather", "snow"),
    "electric-terrain": ("terrain", "electric"), "grassy-terrain": ("terrain", "grassy"),
    "psychic-terrain": ("terrain", "psychic"), "misty-terrain": ("terrain", "misty"),
    "reflect": ("screen", "reflect"), "light-screen": ("screen", "light-screen"),
    "aurora-veil": ("screen", "aurora-veil"), "safeguard": ("screen", "safeguard"),
    "mist": ("screen", "mist"), "tailwind": ("screen", "tailwind"),
    "trick-room": ("field", "trick-room"), "spikes": ("hazard", "spikes"),
    "gravity": ("gravity", None), "trick": ("trick", None), "switcheroo": ("trick", None), "strength-sap": ("strength-sap", None),
    "healing-wish": ("healing-wish", None), "lunar-dance": ("healing-wish", None), "court-change": ("court-change", None),
    "toxic-spikes": ("hazard", "toxic-spikes"), "stealth-rock": ("hazard", "stealth-rock"),
    "sticky-web": ("hazard", "sticky-web"), "defog": ("clear-hazards", None),
    "ingrain": ("ingrain", None), "aqua-ring": ("aqua-ring", None),
    "perish-song": ("perish-song", None), "belly-drum": ("belly-drum", None),
    "recover": ("heal", 0.5), "roost": ("heal", 0.5), "soft-boiled": ("heal", 0.5),
    "milk-drink": ("heal", 0.5), "slack-off": ("heal", 0.5), "heal-order": ("heal", 0.5),
    "life-dew": ("heal", 0.25), "synthesis": ("heal", "sun-based"),
    "morning-sun": ("heal", "sun-based"), "moonlight": ("heal", "sun-based"), "shore-up": ("heal", "sand-based"),
    "rest": ("rest", None), "substitute": ("substitute", None), "protect": ("protect", "protect"),
    "detect": ("protect", "protect"), "spiky-shield": ("protect", "spiky-shield"),
    "baneful-bunker": ("protect", "baneful-bunker"), "obstruct": ("protect", "obstruct"),
    "silk-trap": ("protect", "silk-trap"), "kings-shield": ("protect", "kings-shield"),
    "burning-bulwark": ("protect", "burning-bulwark"),
    "endure": ("volatile", "endure"), "focus-energy": ("volatile", "focus_energy"),
    "taunt": ("volatile", "taunt"), "torment": ("volatile", "torment"),
    "disable": ("volatile", "disable"), "encore": ("volatile", "encore"), "attract": ("volatile", "attract"),
    "toxic": ("ailment", "tox"), "yawn": ("ailment", "yawn"), "leech-seed": ("ailment", "seed"),
    "roar": ("force-switch", None), "whirlwind": ("force-switch", None),
    "teleport": ("teleport", None), "baton-pass": ("baton-pass", None), "parting-shot": ("stats", None),
    "wish": ("wish", None), "haze": ("haze", None), "pain-split": ("pain-split", None),
    "heal-bell": ("cure-team", None), "aromatherapy": ("cure-team", None),
    "mean-look": ("block", None), "block": ("block", None), "spider-web": ("block", None),
    "curse": ("curse", None), "memento": ("memento", None),
    # engine/extra_moves.py
    **{slug: (slug, None) for slug in (
        "splash", "sleep-talk", "destiny-bond", "tidy-up", "shed-tail", "fillet-away", "take-heart", "refresh", "purify",
        "psycho-shift", "psych-up", "guard-swap", "power-swap", "heart-swap", "topsy-turvy", "acupressure",
        "power-trick", "power-shift", "speed-swap", "guard-split", "power-split", "flower-shield", "rototiller", "worry-seed",
        "toxic-thread", "tar-shot", "venom-drench",
        "simple-beam", "entrainment", "role-play", "doodle", "skill-swap", "gastro-acid", "soak", "trick-or-treat",
        "forests-curse", "reflect-type", "camouflage", "conversion", "conversion-2", "spite", "magnet-rise",
        "heal-block", "corrosive-gas", "recycle",
        "metronome", "copycat", "mirror-move", "me-first", "assist", "nature-power", "mimic", "transform", "magic-coat",
        "snatch", "laser-focus", "imprison", "grudge", "nightmare", "embargo", "miracle-eye", "telekinesis",
        "electrify", "powder", "octolock", "fairy-lock", "ion-deluge", "lucky-chant", "wonder-room", "magic-room",
        "mud-sport", "water-sport", "magic-powder", "bestow", "revival-blessing")},
    "lock-on": ("lock-on", None), "mind-reader": ("lock-on", None),
    "foresight": ("identify", None), "odor-sleuth": ("identify", None),
    "lunar-blessing": ("heal-cure", None), "jungle-healing": ("heal-cure", None),
    "stockpile": ("stockpile", None),
}


# effects that are aimed at the opposing Pokemon (so Protect / accuracy / Substitute / immunities apply)
FOE_KINDS = {"me-first", "nightmare", "embargo", "identify", "miracle-eye", "telekinesis", "electrify", "powder",
             "octolock", "magic-powder", "bestow", "purify", "psycho-shift", "topsy-turvy", "worry-seed", "simple-beam", "entrainment", "skill-swap",
             "gastro-acid", "soak", "trick-or-treat", "forests-curse", "spite", "heal-block", "corrosive-gas",
             "memento", "ailment", "force-switch", "block", "pain-split", "swagger", "trick", "strength-sap", "heal-target"}


SELF_VOLATILES = {"endure", "focus_energy"}


_MOVE_DEFAULTS = {
    "slug": "", "name": "", "power": 0, "accuracy": 100, "type": "Normal", "class": "physical",
    "min_hits": 1, "max_hits": 1, "drain": 0, "crit_rate": 0, "flinch_chance": 0, "priority": 0,
    "is_recharge": False, "is_trapping": False, "self_ko": False, "stat_target": None, "stat_chance": 100,
    "stat_changes": [], "status_effect": None, "effect_chance": 0,
    "effect": None, "arg": None, "target": "target", "fixed": None, "counter": None, "two_turn": False,
    "pivot": False, "pass_stats": False, "force_switch": False, "clears_hazards": False,
    "first_turn_only": False, "recoil_max": 0, "is_slicing": False, "is_punching": False,
    "is_biting": False, "is_bullet": False, "is_pulse": False, "makes_contact": True, "pp": 10,
    "pk_target": "selected-pokemon",     # PokeAPI's target (who a move can aim at with more than two on the field)
    "crit_drop": None,                   # (custom moves) stat changes on the target after each critical hit
}


def make_move(**kw):
    move = {k: (list(v) if isinstance(v, list) else v) for k, v in _MOVE_DEFAULTS.items()}
    move.update(kw)
    return move


# ---- PP ----------------------------------------------------------------------------------------------------
# For now every Pokemon starts a battle with the MAXIMUM PP of each move (base PP with all three PP Ups: base x 8/5,
# e.g. Roost 5 -> 8, Flamethrower 15 -> 24). The remaining PP lives in the battle dict `p["pp"]` ({move slug: PP left}),
# is filled lazily the first time a move is looked at (so moves learned mid-battle just work) and is not saved to the
# database: it is full again at the start of every battle. Struggle never uses PP.
def max_pp(move):
    return (move.get("pp") or _MOVE_DEFAULTS["pp"]) * 8 // 5


def pp_left(p, move):
    return p.setdefault("pp", {}).setdefault(move["slug"], max_pp(move))


def reveal(p, slug):
    """A move of its own the Pokemon was seen using: the other side's HUD lists it with its PP (p["revealed"])."""
    if slug and any(m.get("slug") == slug for m in p.get("moves") or []):
        seen = p.setdefault("revealed", [])
        if slug not in seen:
            seen.append(slug)


def presses(att, dfn, move):
    """Pressure: a move aimed at a foe with Pressure (its side too: Stealth Rock, Spikes...) costs one PP more."""
    from pokebot.engine.core import ab
    return dfn is not None and dfn is not att and dfn.get("side") != att.get("side") and dfn.get("current_hp", 0) > 0 \
        and ab(dfn) == "pressure" and (move.get("target") != "user" or move.get("effect") == "hazard")


def spend_pp(p, move, foe=None):
    if move.get("slug") == "struggle":
        return
    reveal(p, move.get("slug"))
    if p.get("guild_boss"):                                # the guild boss (raids.py): infinite PP
        return
    if presses(p, foe, move) and pp_left(p, move) > 1:
        p["pp"][move["slug"]] -= 1                         # Pressure's extra PP (the last one is spent below)
    p["pp"][move["slug"]] = max(0, pp_left(p, move) - 1)
    if p["pp"][move["slug"]] == 0:
        from pokebot.engine.more_items import leppa
        leppa(p, move)                                     # Leppa Berry: 10 PP back


# Celebrate: the "does nothing" move. PokeAPI has no effect data for it, so the engine gets a hand-made entry.
# A turn spent on Celebrate can never hurt anyone.
CELEBRATE = make_move(slug="celebrate", name="Celebrate", power=0, accuracy=None, type="Normal",
                      **{"class": "status"}, effect="celebrate", target="user", makes_contact=False)
