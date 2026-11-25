"""The Kanto gym leaders', Elite Four's and Champion's teams in Showdown's format (gyms.py loads them).
"team" is the badge battle: six Pokemon the leader used in the games (no legendaries), full IVs / EVs, at the leader's
level (gyms.BADGE_LEVELS). "rematch" is the daily rematch at level 100, pasted from pokepast.es (link and author above
each)."""

TEAMS = {
    "brock": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Golem @ Weakness Policy
Ability: Sturdy
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Stealth Rock
- Earthquake
- Stone Edge
- Explosion

Rhydon @ Eviolite
Ability: Lightning Rod
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Rock Slide
- Megahorn
- Swords Dance

Kabutops @ Life Orb
Ability: Swift Swim
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Waterfall
- Stone Edge
- Aqua Jet
- Swords Dance

Omastar @ White Herb
Ability: Shell Armor
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Shell Smash
- Hydro Pump
- Ancient Power
- Ice Beam

Aerodactyl @ Choice Band
Ability: Unnerve
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stone Edge
- Earthquake
- Double-Edge
- Aerial Ace

Onix @ Eviolite
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Rock Slide
- Dragon Tail
- Roar
""",
        # https://pokepast.es/a9ddf0e344bb9daf (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Shuckle @ Mental Herb
Ability: Sturdy
Tera Type: Bug
EVs: 248 HP / 252 Def / 8 SpD
Impish Nature
- Knock Off
- Sticky Web
- Stealth Rock
- Encore

Diancie-Mega @ Diancite
Ability: Magic Bounce
Tera Type: Rock
EVs: 4 Atk / 252 SpA / 252 Spe
Naive Nature
- Moonblast
- Earth Power
- Mystical Fire
- Diamond Storm

Ogerpon-Cornerstone (F) @ Cornerstone Mask
Ability: Sturdy
Tera Type: Rock
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Horn Leech
- Ivy Cudgel
- Trailblaze
- Swords Dance

Iron Boulder @ Psychium Z
Ability: Quark Drive
Tera Type: Rock
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Zen Headbutt
- Mighty Cleave
- Close Combat
- Swords Dance

Arcanine-Hisui @ Heavy-Duty Boots
Ability: Rock Head
Tera Type: Fire
EVs: 228 Atk / 28 Def / 252 Spe
Jolly Nature
- Flare Blitz
- Head Smash
- Substitute
- Morning Sun

Nihilego @ Power Herb
Ability: Beast Boost
Tera Type: Rock
EVs: 80 HP / 176 SpA / 252 Spe
Timid Nature
IVs: 0 Atk
- Sludge Wave
- Thunderbolt
- Grass Knot
- Meteor Beam
""",
    },
    "misty": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Starmie @ Life Orb
Ability: Analytic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hydro Pump
- Psychic
- Thunderbolt
- Ice Beam

Gyarados @ Leftovers
Ability: Intimidate
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Bounce
- Earthquake

Lapras @ Sitrus Berry
Ability: Water Absorb
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Freeze-Dry
- Hydro Pump
- Thunderbolt
- Perish Song

Golduck @ Choice Scarf
Ability: Cloud Nine
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hydro Pump
- Ice Beam
- Psychic
- Focus Blast

Quagsire @ Leftovers
Ability: Unaware
EVs: 252 HP / 252 Def / 4 SpD
Relaxed Nature
- Scald
- Earthquake
- Recover
- Toxic

Politoed @ Damp Rock
Ability: Drizzle
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Scald
- Ice Beam
- Encore
- Perish Song
""",
        # https://pokepast.es/3cfed5cfd3afc392 (Elvira, gen9nationaldexmonotype)
        "rematch": """
Greninja @ Choice Specs
Ability: Protean
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Sludge Wave
- Ice Beam
- Dark Pulse
- U-turn

Keldeo @ Fightinium Z
Ability: Justified
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Calm Mind
- Scald
- Secret Sword
- Taunt

Gyarados-Mega @ Gyaradosite
Ability: Intimidate
Tera Type: Water
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Dragon Dance
- Crunch
- Earthquake
- Substitute

Empoleon @ Leftovers
Ability: Competitive
Tera Type: Water
EVs: 248 HP / 8 Def / 252 SpD
Calm Nature
- Flash Cannon
- Defog
- Flip Turn
- Roost

Gastrodon @ Heavy-Duty Boots
Ability: Sticky Hold
Tera Type: Water
EVs: 248 HP / 8 Def / 252 SpD
Calm Nature
IVs: 0 Atk
- Stealth Rock
- Earth Power
- Ice Beam
- Recover

Azumarill @ Leftovers
Ability: Sap Sipper
Tera Type: Water
EVs: 248 HP / 96 Def / 164 SpD
Bold Nature
- Whirlpool
- Perish Song
- Knock Off
- Protect
""",
    },
    "lt-surge": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Raichu @ Life Orb
Ability: Lightning Rod
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Thunderbolt
- Focus Blast
- Grass Knot

Electrode @ Light Clay
Ability: Soundproof
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Light Screen
- Reflect
- Volt Switch
- Explosion

Magneton @ Choice Specs
Ability: Analytic
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Flash Cannon
- Volt Switch
- Tri Attack

Electabuzz @ Eviolite
Ability: Vital Spirit
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Wild Charge
- Ice Punch
- Cross Chop
- Volt Switch

Jolteon @ Choice Specs
Ability: Volt Absorb
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Thunderbolt
- Shadow Ball
- Volt Switch
- Hyper Voice

Magnezone @ Assault Vest
Ability: Magnet Pull
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Flash Cannon
- Volt Switch
- Body Press
""",
        # https://pokepast.es/494343530ef58b37 (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Tapu Koko @ Expert Belt
Ability: Electric Surge
Tera Type: Electric
EVs: 4 Def / 252 SpA / 252 Spe
Timid Nature
IVs: 0 Atk
- Dazzling Gleam
- Grass Knot
- Hidden Power [Ice]
- Volt Switch

Zapdos @ Heavy-Duty Boots
Ability: Static
Tera Type: Electric
EVs: 248 HP / 176 Def / 16 SpA / 48 SpD / 20 Spe
Bold Nature
IVs: 0 Atk
- Hurricane
- Heat Wave
- Volt Switch
- Roost

Rotom-Wash @ Leftovers
Ability: Levitate
Tera Type: Electric
EVs: 248 HP / 212 Def / 48 Spe
Bold Nature
IVs: 0 Atk
- Hydro Pump
- Volt Switch
- Will-O-Wisp
- Defog

Raging Bolt @ Dragonium Z
Ability: Protosynthesis
Tera Type: Electric
EVs: 168 HP / 132 Def / 8 SpA / 24 SpD / 176 Spe
Modest Nature
IVs: 0 Atk
- Calm Mind
- Draco Meteor
- Thunderbolt
- Thunderclap

Raichu-Alola @ Choice Specs
Ability: Surge Surfer
Tera Type: Electric
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Volt Switch
- Psyshock
- Rising Voltage
- Focus Blast

Zeraora @ Choice Band
Ability: Volt Absorb
Tera Type: Electric
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Plasma Fists
- Play Rough
- Close Combat
- Knock Off
""",
    },
    "erika": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Vileplume @ Black Sludge
Ability: Effect Spore
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Giga Drain
- Sludge Bomb
- Strength Sap
- Sleep Powder

Victreebel @ Heat Rock
Ability: Chlorophyll
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Sunny Day
- Solar Beam
- Sludge Bomb
- Weather Ball

Tangrowth @ Rocky Helmet
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpD
Relaxed Nature
- Giga Drain
- Knock Off
- Sleep Powder
- Earthquake

Bellossom @ Leftovers
Ability: Chlorophyll
EVs: 252 HP / 252 SpA / 4 Spe
Modest Nature
- Quiver Dance
- Giga Drain
- Moonblast
- Strength Sap

Jumpluff @ Leftovers
Ability: Infiltrator
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Acrobatics
- Leech Seed
- Sleep Powder
- U-turn

Roserade @ Focus Sash
Ability: Natural Cure
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Toxic Spikes
- Leaf Storm
- Sludge Bomb
- Shadow Ball
""",
        # https://pokepast.es/7bb3e8afbc5a4538 (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Venusaur-Mega @ Venusaurite
Ability: Chlorophyll
Tera Type: Grass
EVs: 248 HP / 184 Def / 60 SpD / 16 Spe
Bold Nature
IVs: 0 Atk
- Synthesis
- Earth Power
- Giga Drain
- Hidden Power [Fire]

Ferrothorn @ Leftovers
Ability: Iron Barbs
Tera Type: Grass
EVs: 248 HP / 168 Def / 92 SpD
Relaxed Nature
- Gyro Ball
- Stealth Rock
- Leech Seed
- Body Press

Meowscarada @ Choice Scarf
Ability: Protean
Tera Type: Grass
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Play Rough
- U-turn
- Knock Off
- Triple Axel

Ogerpon-Cornerstone (F) @ Cornerstone Mask
Ability: Sturdy
Tera Type: Rock
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Ivy Cudgel
- Horn Leech
- Superpower

Brambleghast @ Heavy-Duty Boots
Ability: Wind Rider
Tera Type: Grass
EVs: 152 HP / 140 Atk / 4 Def / 212 Spe
Jolly Nature
- Poltergeist
- Rapid Spin
- Strength Sap
- Spikes

Celebi @ Groundium Z
Ability: Natural Cure
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Nasty Plot
- Psychic
- Earth Power
- Hidden Power [Fire]
""",
    },
    "koga": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Weezing @ Black Sludge
Ability: Levitate
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Sludge Bomb
- Flamethrower
- Will-O-Wisp
- Pain Split

Muk @ Black Sludge
Ability: Poison Touch
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Gunk Shot
- Knock Off
- Shadow Sneak
- Curse

Venomoth @ Life Orb
Ability: Tinted Lens
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Quiver Dance
- Bug Buzz
- Sludge Bomb
- Sleep Powder

Crobat @ Heavy-Duty Boots
Ability: Infiltrator
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Ariados @ Focus Sash
Ability: Swarm
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Sticky Web
- Toxic Spikes
- Sucker Punch
- Megahorn

Forretress @ Leftovers
Ability: Sturdy
EVs: 252 HP / 252 Def / 4 SpD
Relaxed Nature
- Spikes
- Rapid Spin
- Gyro Ball
- Volt Switch
""",
        # https://pokepast.es/56d6686e3014501e (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Venusaur-Mega @ Venusaurite
Ability: Chlorophyll
Tera Type: Grass
EVs: 248 HP / 244 Def / 16 Spe
Bold Nature
IVs: 0 Atk
- Giga Drain
- Sludge Bomb
- Hidden Power [Fire]
- Synthesis

Toxapex @ Icium Z
Ability: Regenerator
Tera Type: Poison
EVs: 248 HP / 252 Def / 8 SpD
Bold Nature
IVs: 0 Atk
- Scald
- Toxic Spikes
- Haze
- Recover

Weezing-Galar @ Black Sludge
Ability: Levitate
Tera Type: Poison
EVs: 248 HP / 252 Def / 8 SpD
Bold Nature
IVs: 0 Atk
- Strange Steam
- Will-O-Wisp
- Defog
- Pain Split

Muk-Alola @ Black Sludge
Ability: Poison Touch
Tera Type: Poison
EVs: 248 HP / 20 Atk / 12 Def / 228 SpD
Careful Nature
- Poison Jab
- Knock Off
- Haze
- Pursuit

Nidoking (M) @ Life Orb
Ability: Sheer Force
Tera Type: Poison
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Earth Power
- Ice Beam
- Flamethrower
- Stealth Rock

Sneasler @ Choice Band
Ability: Poison Touch
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Close Combat
- Gunk Shot
- U-turn
- Throat Chop
""",
    },
    "sabrina": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Alakazam @ Life Orb
Ability: Magic Guard
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Shadow Ball
- Focus Blast
- Nasty Plot

Espeon @ Leftovers
Ability: Magic Bounce
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Calm Mind
- Psychic
- Dazzling Gleam
- Morning Sun

Mr. Mime @ Light Clay
Ability: Filter
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Reflect
- Light Screen
- Psychic
- Dazzling Gleam

Slowbro @ Leftovers
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Scald
- Psychic
- Slack Off
- Thunder Wave

Hypno @ Leftovers
Ability: Insomnia
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Psychic
- Wish
- Protect
- Thunder Wave

Jynx @ Choice Specs
Ability: Dry Skin
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Ice Beam
- Psychic
- Focus Blast
- Lovely Kiss
""",
        # https://pokepast.es/e6eff3062b7da8c5 (Neko, gen9nationaldexmonotype)
        "rematch": """
Jirachi @ Leftovers
Ability: Serene Grace
Tera Type: Steel
EVs: 248 HP / 140 SpD / 120 Spe
Careful Nature
- Stealth Rock
- Thunder Wave
- Iron Head
- U-turn

Slowbro @ Colbur Berry
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpD
Relaxed Nature
IVs: 0 Atk / 0 Spe
- Thunder Wave
- Scald
- Slack Off
- Teleport

Latios (M) @ Firium Z
Ability: Levitate
Tera Type: Dragon
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Luster Purge
- Mystical Fire
- Defog
- Draco Meteor

Gallade-Mega (M) @ Galladite
Ability: Inner Focus
Tera Type: Psychic
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Close Combat
- Triple Axel
- Knock Off

Tapu Lele @ Choice Scarf
Ability: Psychic Surge
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Moonblast
- Psyshock
- Thunderbolt
- Focus Blast

Victini @ Choice Band
Ability: Victory Star
Tera Type: Psychic
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- U-turn
- V-create
- Bolt Strike
- Trick
""",
    },
    "blaine": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Arcanine @ Heavy-Duty Boots
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Flare Blitz
- Extreme Speed
- Wild Charge
- Morning Sun

Rapidash @ Choice Band
Ability: Flash Fire
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Flare Blitz
- Wild Charge
- High Horsepower
- Megahorn

Magmortar @ Assault Vest
Ability: Vital Spirit
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Fire Blast
- Thunderbolt
- Focus Blast
- Psychic

Ninetales @ Heat Rock
Ability: Drought
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Flamethrower
- Solar Beam
- Hypnosis

Magcargo @ Leftovers
Ability: Flame Body
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Stealth Rock
- Lava Plume
- Recover
- Earth Power

Flareon @ Choice Band
Ability: Guts
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Flare Blitz
- Superpower
- Quick Attack
- Facade
""",
        # https://pokepast.es/322c1c2f3f315aa2 (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Torkoal @ Heavy-Duty Boots
Ability: Drought
Tera Type: Fire
EVs: 248 HP / 216 Def / 44 SpD
Relaxed Nature
IVs: 0 Spe
- Rapid Spin
- Lava Plume
- Gyro Ball
- Stealth Rock

Charizard-Mega-X @ Charizardite X
Ability: Tough Claws
Tera Type: Fire
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Dragon Dance
- Dragon Claw
- Flare Blitz
- Roost

Volcarona @ Heavy-Duty Boots
Ability: Flame Body
Tera Type: Bug
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Quiver Dance
- Psychic
- Giga Drain
- Fiery Dance

Heatran @ Air Balloon
Ability: Flash Fire
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Flash Cannon
- Magma Storm
- Earth Power
- Taunt

Cinderace @ Normalium Z
Ability: Libero
Tera Type: Fire
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Pyro Ball
- Double-Edge
- Sucker Punch

Blacephalon @ Choice Scarf
Ability: Beast Boost
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Shadow Ball
- Trick
- Hidden Power [Ice]
- Flamethrower
""",
    },
    "giovanni": {
        # badge battle: the leader's own Pokemon from the games, no legendaries (gyms.BADGE_LEVELS)
        "team": """
Rhyperior @ Weakness Policy
Ability: Solid Rock
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Stone Edge
- Megahorn
- Rock Polish

Nidoking @ Life Orb
Ability: Sheer Force
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Earth Power
- Sludge Wave
- Ice Beam
- Flamethrower

Nidoqueen @ Black Sludge
Ability: Sheer Force
EVs: 252 HP / 4 SpA / 252 Def
Bold Nature
- Stealth Rock
- Earth Power
- Sludge Wave
- Toxic Spikes

Dugtrio @ Focus Sash
Ability: Arena Trap
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Earthquake
- Stone Edge
- Sucker Punch
- Memento

Marowak @ Thick Club
Ability: Rock Head
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Earthquake
- Double-Edge
- Swords Dance
- Stone Edge

Garchomp @ Choice Scarf
Ability: Rough Skin
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Earthquake
- Outrage
- Stone Edge
- Fire Fang
""",
        # https://pokepast.es/6dc44868973a34f5 (NDM Samples, gen9nationaldexmonotype)
        "rematch": """
Hippowdon @ Eject Button
Ability: Sand Stream
Tera Type: Ground
EVs: 248 HP / 252 Def / 8 SpD
Impish Nature
- Earthquake
- Stealth Rock
- Whirlwind
- Slack Off

Excadrill @ Steelium Z
Ability: Sand Rush
Tera Type: Ground
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Earthquake
- Iron Head
- Rapid Spin

Landorus (M) @ Life Orb
Ability: Sheer Force
Tera Type: Ground
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Earth Power
- Gravity
- Sludge Wave
- Focus Blast

Clodsire @ Black Sludge
Ability: Water Absorb
Tera Type: Poison
EVs: 248 HP / 164 Def / 96 SpD
Careful Nature
- Poison Jab
- Earthquake
- Recover
- Toxic Spikes

Mamoswine @ Choice Band
Ability: Thick Fat
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Earthquake
- Icicle Crash
- Ice Shard
- Knock Off

Garchomp-Mega @ Garchompite
Ability: Rough Skin
Tera Type: Dragon
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Earthquake
- Scale Shot
- Fire Fang
""",
    },
    # ---- the Elite Four and the Champion (Indigo Plateau): their own Pokemon from the games, at gyms.BADGE_LEVELS.
    # "rematch" (level 100) is still to be pasted: until then only the first battle can be fought.
    "lorelei": {
        "team": """
Lapras @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Freeze-Dry
- Surf
- Thunderbolt
- Ice Shard

Cloyster @ Focus Sash
Ability: Skill Link
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Ice Shard

Dewgong @ Leftovers
Ability: Thick Fat
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Ice Beam
- Surf
- Perish Song
- Protect

Jynx @ Life Orb
Ability: Dry Skin
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Blizzard
- Psychic
- Lovely Kiss
- Focus Blast

Slowbro @ Rocky Helmet
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Ice Beam

Ninetales-Alola @ Light Clay
Ability: Snow Warning
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Aurora Veil
- Blizzard
- Moonblast
- Freeze-Dry
""",
        # the developer's team
        "rematch": """
Fox (Ninetales-Alola) @ Light Clay
Ability: Snow Warning
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Aurora Veil
- Freeze-Dry
- Encore
- Moonblast

Tiger (Chien-Pao) @ Heavy-Duty Boots
Ability: Sword of Ruin
Tera Type: Ice
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Swords Dance
- Ice Spinner
- Ice Shard
- Crunch

Dragon (Kyurem-Black) @ Dragonium Z
Ability: Teravolt
Shiny: Yes
Tera Type: Ice
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Dragon Dance
- Fusion Bolt
- Icicle Spear
- Outrage

Kaiju (Baxcalibur) @ Heavy-Duty Boots
Ability: Thermal Exchange
Tera Type: Ice
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Dragon Dance
- Glaive Rush
- Icicle Crash
- Earthquake

Glacier (Avalugg) @ Heavy-Duty Boots
Ability: Sturdy
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Rapid Spin
- Recover
- Iron Defense
- Body Press

Penguin (Iron Bundle) @ Choice Scarf
Ability: Quark Drive
EVs: 4 HP / 252 SpA / 252 Spe
Timid Nature
- Flip Turn
- Freeze-Dry
- Ice Beam
- Hydro Pump
""",
    },
    "bruno": {
        "team": """
Machamp @ Leftovers
Ability: No Guard
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmonlee @ Life Orb
Ability: Reckless
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- High Jump Kick
- Knock Off
- Mach Punch
- Stone Edge

Hitmonchan @ Assault Vest
Ability: Iron Fist
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Drain Punch
- Ice Punch
- Thunder Punch
- Mach Punch

Hitmontop @ Leftovers
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 SpD
Careful Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Poliwrath @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Waterfall
- Close Combat
- Bulk Up
- Ice Punch

Steelix @ Steelixite
Ability: Sturdy
EVs: 252 HP / 252 Atk / 4 Def
Impish Nature
- Stealth Rock
- Earthquake
- Heavy Slam
- Roar
""",
        # the developer's team
        "rematch": """
Moolerb (Breloom) @ Focus Sash
Ability: Technician
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Spore
- Mach Punch
- Bullet Seed
- Gunk Shot

Atnezamaz (Zamazenta-Crowned) @ Rusted Shield
Ability: Dauntless Shield
EVs: 252 HP / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Body Press
- Iron Defense
- Rest
- Sleep Talk

Asomorehp (Pheromosa) @ Expert Belt
Ability: Beast Boost
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Close Combat
- U-turn
- Triple Axel
- Poison Jab

Nekizalb (Blaziken-Mega) @ Blazikenite
Ability: Speed Boost
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Adamant Nature
- Swords Dance
- Protect
- Close Combat
- Blaze Kick

Lavauqauq (Quaquaval) @ Choice Scarf
Ability: Moxie
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Aqua Step
- Close Combat
- U-turn
- Aqua Jet

O-ommok (Kommo-o) @ Kommonium Z
Ability: Soundproof
Tera Type: Fighting
EVs: 4 Atk / 252 SpA / 252 Spe
Naive Nature
- Clanging Scales
- Taunt
- Flamethrower
- Drain Punch
""",
    },
    "agatha": {
        "team": """
Gengar @ Gengarite
Ability: Cursed Body
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Focus Blast
- Destiny Bond

Mismagius @ Life Orb
Ability: Levitate
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Dazzling Gleam
- Thunderbolt
- Nasty Plot

Crobat @ Black Sludge
Ability: Inner Focus
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Arbok @ Black Sludge
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 Spe
Adamant Nature
- Gunk Shot
- Earthquake
- Sucker Punch
- Glare

Dusknoir @ Leftovers
Ability: Frisk
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Poltergeist
- Shadow Sneak
- Will-O-Wisp
- Pain Split

Haunter @ Focus Sash
Ability: Levitate
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hypnosis
- Shadow Ball
- Sludge Bomb
- Destiny Bond
""",
        # the developer's team
        "rematch": """
Lunala @ Leftovers
Ability: Shadow Shield
Tera Type: Fairy
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
IVs: 0 Atk
- Moongeist Beam
- Moonblast
- Will-O-Wisp
- Roost

Dragapult @ Choice Scarf
Ability: Infiltrator
Shiny: Yes
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Draco Meteor
- Shadow Ball
- Flamethrower
- U-turn

Gholdengo @ Air Balloon
Ability: Good as Gold
Tera Type: Steel
EVs: 248 HP / 36 Def / 224 Spe
Bold Nature
IVs: 0 Atk
- Thunderbolt
- Make It Rain
- Nasty Plot
- Recover

Marshadow @ Marshadium Z
Ability: Technician
Tera Type: Fighting
EVs: 252 Atk / 4 SpD / 252 Spe
Jolly Nature
- Bulk Up
- Spectral Thief
- Close Combat
- Shadow Sneak

Giratina-Origin @ Griseous Core
Ability: Levitate
Tera Type: Ghost
EVs: 252 HP / 252 Atk / 4 Spe
Adamant Nature
- Defog
- Poltergeist
- Outrage
- Shadow Sneak

Corsola-Galar @ Eviolite
Ability: Cursed Body
Tera Type: Ghost
EVs: 248 HP / 8 Def / 252 SpD
Calm Nature
IVs: 0 Atk
- Stealth Rock
- Night Shade
- Whirlpool
- Strength Sap
""",
    },
    "lance": {
        "team": """
Dragonite @ Heavy-Duty Boots
Ability: Multiscale
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Outrage
- Extreme Speed
- Earthquake

Gyarados @ Gyaradosite
Ability: Moxie
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Crunch
- Earthquake

Aerodactyl @ Life Orb
Ability: Unnerve
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stone Edge
- Earthquake
- Aerial Ace
- Stealth Rock

Charizard @ Heavy-Duty Boots
Ability: Solar Power
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Flamethrower
- Air Slash
- Dragon Pulse
- Focus Blast

Kingdra @ Choice Specs
Ability: Swift Swim
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Hydro Pump
- Surf
- Ice Beam

Salamence @ Choice Scarf
Ability: Intimidate
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Outrage
- Earthquake
- Fire Fang
- Dragon Claw
""",
        # the developer's team, with Uber dragons in some slots
        "rematch": """
Dialga-Origin @ Adamant Crystal
Ability: Pressure
Tera Type: Steel
EVs: 248 HP / 8 SpA / 252 SpD
Calm Nature
IVs: 0 Atk
- Stealth Rock
- Draco Meteor
- Flash Cannon
- Thunder Wave

1999 (Roaring Moon) @ Choice Scarf
Ability: Protosynthesis
Tera Type: Dragon
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Crunch
- U-turn
- Outrage
- Earthquake

Soft and Wet (Latias-Mega) (F) @ Latiasite
Ability: Levitate
Tera Type: Dragon
EVs: 248 HP / 228 Def / 32 Spe
Bold Nature
IVs: 0 Atk
- Thunder Wave
- Thunderbolt
- Ice Beam
- Roost

Miraidon @ Choice Scarf
Ability: Hadron Engine
Tera Type: Electric
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
IVs: 0 Atk
- Electro Drift
- Draco Meteor
- Volt Switch
- Overheat

Zygarde @ Leftovers
Ability: Power Construct
Tera Type: Steel
EVs: 248 HP / 40 Def / 220 SpD
Careful Nature
- Thousand Arrows
- Dragon Tail
- Glare
- Protect

Raspberry Berret (Kommo-o) @ Kommonium Z
Ability: Soundproof
Tera Type: Dragon
EVs: 4 Atk / 252 SpA / 252 Spe
Naive Nature
- Clanging Scales
- Drain Punch
- Flamethrower
- Vacuum Wave
""",
    },
    "blue": {
        "team": """
Pidgeot @ Pidgeotite
Ability: Big Pecks
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hurricane
- Heat Wave
- U-turn
- Roost

Alakazam @ Focus Sash
Ability: Magic Guard
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Shadow Ball
- Focus Blast
- Calm Mind

Rhyperior @ Weakness Policy
Ability: Solid Rock
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Stone Edge
- Megahorn
- Ice Punch

Exeggutor @ Life Orb
Ability: Chlorophyll
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Leaf Storm
- Psychic
- Sleep Powder
- Giga Drain

Arcanine @ Leftovers
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 Spe
Adamant Nature
- Flare Blitz
- Extreme Speed
- Wild Charge
- Morning Sun

Blastoise @ White Herb
Ability: Torrent
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Shell Smash
- Hydro Pump
- Ice Beam
- Dark Pulse
""",
        # the developer's team
        "rematch": """
Groudon-Primal @ Red Orb
Ability: Desolate Land
Tera Type: Ground
EVs: 248 HP / 140 Def / 104 SpD / 16 Spe
Relaxed Nature
- Stealth Rock
- Rock Tomb
- Precipice Blades
- Overheat

Ho-Oh @ Heavy-Duty Boots
Ability: Regenerator
Tera Type: Flying
EVs: 248 HP / 176 Atk / 16 Def / 56 SpD / 12 Spe
Adamant Nature
- Sacred Fire
- Brave Bird
- Thunder Wave
- Defog

Arceus-Dark @ Dread Plate
Ability: Multitype
Tera Type: Poison
EVs: 248 HP / 4 Def / 4 SpA / 104 SpD / 148 Spe
Timid Nature
IVs: 0 Atk
- Taunt
- Recover
- Calm Mind
- Judgment

Zygarde @ Leftovers
Ability: Power Construct
Tera Type: Fairy
EVs: 252 HP / 248 Def / 8 Spe
Impish Nature
- Coil
- Toxic
- Thousand Arrows
- Rest

Eternatus @ Choice Specs
Ability: Pressure
Tera Type: Dragon
EVs: 252 SpA / 252 Spe
Timid Nature
IVs: 0 Atk
- Dynamax Cannon
- Sludge Bomb
- Fire Blast
- Draco Meteor

Ditto @ Choice Scarf
Ability: Imposter
Tera Type: Ghost
EVs: 248 HP / 8 Atk / 252 Def
Relaxed Nature
IVs: 0 Spe
- Transform
""",
    },
}
