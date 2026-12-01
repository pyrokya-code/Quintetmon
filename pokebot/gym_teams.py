"""The Kanto gym leaders', Elite Four's and Champion's teams in Showdown's format (gyms.py loads them).
Kanto only (Pokedex 1-151 and their forms - regional forms, Mega Evolutions -; legendaries: Articuno, Zapdos,
Moltres and their Galarian forms, Mewtwo, Mew), and challengers may only bring Kanto Pokemon (gyms.region_block).
"team" is the badge battle: the leader's own Pokemon, full IVs / EVs, at the leader's level (gyms.BADGE_LEVELS).
"rematch" is the daily rematch at level 100: bulky offense built for the AI, which sees the challenger's move
before it picks (pivots with immunities, Sucker Punch / Protect / Counter users, one setup sweeper, one Mega,
at most one Kanto legendary). dev/kanto_teams_proposal.md explains the choices."""

TEAMS = {
    "brock": {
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
        "rematch": """
Golem-Alola @ Custap Berry
Ability: Sturdy
Tera Type: Rock
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Stealth Rock
- Stone Edge
- Double-Edge
- Explosion

Aerodactyl @ Aerodactylite
Ability: Unnerve
Tera Type: Rock
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stone Edge
- Dual Wingbeat
- Earthquake
- Roost

Kabutops @ Life Orb
Ability: Weak Armor
Tera Type: Water
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Swords Dance
- Liquidation
- Stone Edge
- Aqua Jet

Omastar @ White Herb
Ability: Shell Armor
Tera Type: Rock
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Shell Smash
- Hydro Pump
- Ancient Power
- Ice Beam

Rhydon @ Eviolite
Ability: Lightning Rod
Tera Type: Ground
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Stealth Rock
- Earthquake
- Stone Edge
- Protect

Golem @ Weakness Policy
Ability: Sturdy
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Earthquake
- Stone Edge
- Rock Polish
- Explosion
""",
    },
    "misty": {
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

Tentacruel @ Black Sludge
Ability: Clear Body
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Toxic Spikes
- Scald
- Rapid Spin
- Knock Off

Cloyster @ Focus Sash
Ability: Skill Link
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Hydro Pump
""",
        "rematch": """
Starmie @ Starminite
Ability: Analytic
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hydro Pump
- Psychic
- Thunderbolt
- Recover

Gyarados @ Leftovers
Ability: Intimidate
Tera Type: Ground
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Earthquake
- Taunt

Slowbro @ Heavy-Duty Boots
Ability: Regenerator
Tera Type: Fairy
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Scald
- Future Sight
- Slack Off
- Teleport

Lapras @ Leftovers
Ability: Water Absorb
Tera Type: Water
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Freeze-Dry
- Surf
- Thunderbolt
- Protect

Cloyster @ Focus Sash
Ability: Skill Link
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Hydro Pump

Tentacruel @ Black Sludge
Ability: Clear Body
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Toxic Spikes
- Scald
- Rapid Spin
- Knock Off
""",
    },
    "lt-surge": {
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

Electrode-Hisui @ Life Orb
Ability: Aftermath
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Volt Switch
- Leaf Storm
- Thunderbolt
- Taunt
""",
        "rematch": """
Zapdos @ Heavy-Duty Boots
Ability: Static
Tera Type: Electric
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Volt Switch
- Hurricane
- Heat Wave
- Roost

Raichu @ Raichunite Y
Ability: Lightning Rod
Tera Type: Electric
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Thunderbolt
- Focus Blast
- Surf

Raichu-Alola @ Life Orb
Ability: Surge Surfer
Tera Type: Electric
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Thunderbolt
- Psyshock
- Focus Blast

Electrode-Hisui @ Leftovers
Ability: Soundproof
Tera Type: Grass
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Volt Switch
- Leaf Storm
- Taunt
- Thunderbolt

Magneton @ Eviolite
Ability: Analytic
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Volt Switch
- Flash Cannon
- Thunder Wave
- Protect

Jolteon @ Life Orb
Ability: Volt Absorb
Tera Type: Ice
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Thunderbolt
- Shadow Ball
- Volt Switch
- Substitute
""",
    },
    "erika": {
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

Tangela @ Eviolite
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Giga Drain
- Knock Off
- Sleep Powder
- Leech Seed

Exeggutor @ Life Orb
Ability: Harvest
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Giga Drain
- Psychic
- Sleep Powder
- Synthesis

Venusaur @ Black Sludge
Ability: Chlorophyll
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Giga Drain
- Sludge Bomb
- Leech Seed
- Synthesis

Parasect @ Focus Sash
Ability: Dry Skin
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Spore
- Leech Life
- Knock Off
- Seed Bomb
""",
        "rematch": """
Venusaur @ Venusaurite
Ability: Chlorophyll
Tera Type: Grass
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Sludge Bomb
- Earthquake
- Synthesis

Victreebel @ Heat Rock
Ability: Chlorophyll
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Sunny Day
- Solar Beam
- Weather Ball
- Sludge Bomb

Tangela @ Eviolite
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Giga Drain
- Knock Off
- Sleep Powder
- Leech Seed

Exeggutor-Alola @ Sitrus Berry
Ability: Harvest
Tera Type: Fire
EVs: 252 HP / 252 Atk / 4 SpD
Brave Nature
- Trick Room
- Wood Hammer
- Draco Meteor
- Flamethrower

Vileplume @ Black Sludge
Ability: Effect Spore
Tera Type: Steel
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Strength Sap
- Giga Drain
- Sludge Bomb
- Sleep Powder

Parasect @ Focus Sash
Ability: Dry Skin
Tera Type: Water
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Spore
- Leech Life
- Knock Off
- Seed Bomb
""",
    },
    "koga": {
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

Golbat @ Eviolite
Ability: Infiltrator
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Brave Bird
- Toxic
- U-turn
- Roost

Tentacruel @ Black Sludge
Ability: Liquid Ooze
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Toxic Spikes
- Scald
- Rapid Spin
- Knock Off

Beedrill @ Focus Sash
Ability: Swarm
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Poison Jab
- U-turn
- Drill Run
- Knock Off
""",
        "rematch": """
Moltres-Galar @ Life Orb
Ability: Berserk
Tera Type: Poison
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Fiery Wrath
- Hurricane
- Protect

Beedrill @ Beedrillite
Ability: Swarm
Tera Type: Poison
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Poison Jab
- U-turn
- Drill Run
- Knock Off

Weezing-Galar @ Black Sludge
Ability: Levitate
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Strange Steam
- Will-O-Wisp
- Defog
- Pain Split

Muk-Alola @ Assault Vest
Ability: Poison Touch
Tera Type: Dark
EVs: 252 HP / 4 Atk / 252 SpD
Careful Nature
- Knock Off
- Poison Jab
- Drain Punch
- Shadow Sneak

Nidoking @ Life Orb
Ability: Sheer Force
Tera Type: Ground
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Earth Power
- Sludge Wave
- Ice Beam
- Flamethrower

Venomoth @ Heavy-Duty Boots
Ability: Tinted Lens
Tera Type: Bug
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Quiver Dance
- Bug Buzz
- Sludge Bomb
- Sleep Powder
""",
    },
    "sabrina": {
        "team": """
Alakazam @ Life Orb
Ability: Magic Guard
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Shadow Ball
- Focus Blast
- Nasty Plot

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

Starmie @ Life Orb
Ability: Analytic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Hydro Pump
- Thunderbolt
- Recover
""",
        "rematch": """
Articuno-Galar @ Leftovers
Ability: Competitive
Tera Type: Psychic
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Calm Mind
- Freezing Glare
- Hurricane
- Recover

Alakazam @ Alakazite
Ability: Magic Guard
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Shadow Ball
- Focus Blast
- Encore

Slowbro-Galar @ Assault Vest
Ability: Regenerator
Tera Type: Poison
EVs: 252 HP / 252 SpA / 4 SpD
Quiet Nature
- Shell Side Arm
- Psychic
- Fire Blast
- Earthquake

Mr. Mime @ Light Clay
Ability: Filter
Tera Type: Fairy
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Reflect
- Light Screen
- Psychic
- Dazzling Gleam

Starmie @ Life Orb
Ability: Analytic
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Hydro Pump
- Thunderbolt
- Recover

Hypno @ Leftovers
Ability: Insomnia
Tera Type: Fairy
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Psychic
- Wish
- Protect
- Thunder Wave
""",
    },
    "blaine": {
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

Ninetales @ Heat Rock
Ability: Drought
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Flamethrower
- Solar Beam
- Hypnosis

Flareon @ Choice Band
Ability: Guts
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Flare Blitz
- Superpower
- Quick Attack
- Facade

Magmar @ Eviolite
Ability: Flame Body
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Fire Blast
- Thunderbolt
- Focus Blast
- Will-O-Wisp

Charizard @ Heavy-Duty Boots
Ability: Solar Power
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Flamethrower
- Air Slash
- Focus Blast
- Roost
""",
        "rematch": """
Moltres @ Heavy-Duty Boots
Ability: Flame Body
Tera Type: Fire
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Flamethrower
- Hurricane
- Will-O-Wisp
- Roost

Charizard @ Charizardite Y
Ability: Solar Power
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Flamethrower
- Solar Beam
- Focus Blast
- Roost

Arcanine-Hisui @ Heavy-Duty Boots
Ability: Intimidate
Tera Type: Rock
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Flare Blitz
- Head Smash
- Extreme Speed
- Morning Sun

Rapidash-Galar @ Life Orb
Ability: Pastel Veil
Tera Type: Fairy
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Swords Dance
- Play Rough
- Zen Headbutt
- High Horsepower

Ninetales @ Heavy-Duty Boots
Ability: Flash Fire
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Flamethrower
- Solar Beam
- Hypnosis

Flareon @ Toxic Orb
Ability: Guts
Tera Type: Normal
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Flare Blitz
- Facade
- Superpower
- Quick Attack
""",
    },
    "giovanni": {
        "team": """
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

Rhydon @ Eviolite
Ability: Lightning Rod
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Stealth Rock
- Earthquake
- Stone Edge
- Megahorn

Kangaskhan @ Silk Scarf
Ability: Scrappy
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Double-Edge
- Earthquake
- Sucker Punch
- Fake Out
""",
        "rematch": """
Mewtwo @ Life Orb
Ability: Unnerve
Tera Type: Ground
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psystrike
- Earth Power
- Fire Blast

Kangaskhan @ Kangaskhanite
Ability: Scrappy
Tera Type: Normal
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Fake Out
- Double-Edge
- Earthquake
- Sucker Punch

Nidoqueen @ Black Sludge
Ability: Sheer Force
Tera Type: Ground
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Stealth Rock
- Earth Power
- Sludge Wave
- Toxic Spikes

Dugtrio @ Focus Sash
Ability: Arena Trap
Tera Type: Ground
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Earthquake
- Stone Edge
- Sucker Punch
- Memento

Marowak @ Thick Club
Ability: Rock Head
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Earthquake
- Stone Edge
- Swords Dance
- Protect

Rhydon @ Eviolite
Ability: Lightning Rod
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Earthquake
- Stone Edge
- Megahorn
- Swords Dance
""",
    },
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
        "rematch": """
Articuno @ Heavy-Duty Boots
Ability: Pressure
Tera Type: Ice
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Freeze-Dry
- Hurricane
- Roost
- Substitute

Slowbro @ Slowbronite
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Ice Beam
- Slack Off
- Calm Mind

Ninetales-Alola @ Light Clay
Ability: Snow Warning
Tera Type: Ice
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Aurora Veil
- Blizzard
- Moonblast
- Encore

Cloyster @ Focus Sash
Ability: Skill Link
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Ice Shard

Lapras @ Leftovers
Ability: Water Absorb
Tera Type: Ice
EVs: 252 HP / 4 Def / 252 SpD
Calm Nature
- Freeze-Dry
- Surf
- Thunderbolt
- Protect

Jynx @ Life Orb
Ability: Dry Skin
Tera Type: Ice
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Blizzard
- Psychic
- Lovely Kiss
- Focus Blast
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

Poliwrath @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Waterfall
- Close Combat
- Bulk Up
- Ice Punch

Primeape @ Choice Scarf
Ability: Defiant
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Close Combat
- U-turn
- Gunk Shot
- Rage Fist

Onix @ Eviolite
Ability: Sturdy
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Stealth Rock
- Rock Slide
- Body Press
- Roar
""",
        "rematch": """
Zapdos-Galar @ Choice Scarf
Ability: Defiant
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Thunderous Kick
- Brave Bird
- U-turn
- Close Combat

Machamp @ Leftovers
Ability: No Guard
Tera Type: Fighting
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmonlee @ Life Orb
Ability: Reckless
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- High Jump Kick
- Knock Off
- Mach Punch
- Protect

Hitmonchan @ Assault Vest
Ability: Iron Fist
Tera Type: Fighting
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Drain Punch
- Ice Punch
- Thunder Punch
- Mach Punch

Poliwrath @ Leftovers
Ability: Water Absorb
Tera Type: Water
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Bulk Up
- Liquidation
- Close Combat
- Substitute

Primeape @ Leftovers
Ability: Defiant
Tera Type: Ghost
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Bulk Up
- Rage Fist
- Drain Punch
- Protect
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

Arbok @ Black Sludge
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 Spe
Adamant Nature
- Gunk Shot
- Earthquake
- Sucker Punch
- Glare

Haunter @ Focus Sash
Ability: Levitate
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hypnosis
- Shadow Ball
- Sludge Bomb
- Destiny Bond

Marowak-Alola @ Thick Club
Ability: Cursed Body
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Flare Blitz
- Poltergeist
- Bonemerang
- Will-O-Wisp

Golbat @ Eviolite
Ability: Infiltrator
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Brave Bird
- Toxic
- U-turn
- Roost

Muk-Alola @ Black Sludge
Ability: Poison Touch
EVs: 252 HP / 4 Atk / 252 SpD
Careful Nature
- Knock Off
- Poison Jab
- Drain Punch
- Protect
""",
        "rematch": """
Gengar @ Gengarite
Ability: Cursed Body
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Wave
- Focus Blast
- Destiny Bond

Marowak-Alola @ Thick Club
Ability: Cursed Body
Tera Type: Fire
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Flare Blitz
- Poltergeist
- Bonemerang
- Will-O-Wisp

Haunter @ Focus Sash
Ability: Levitate
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Hypnosis
- Destiny Bond

Arbok @ Black Sludge
Ability: Intimidate
Tera Type: Dark
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Gunk Shot
- Glare
- Sucker Punch
- Earthquake

Golbat @ Eviolite
Ability: Infiltrator
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpD
Impish Nature
- Brave Bird
- Toxic
- U-turn
- Roost

Muk-Alola @ Assault Vest
Ability: Poison Touch
Tera Type: Ghost
EVs: 252 HP / 4 Atk / 252 SpD
Careful Nature
- Knock Off
- Poison Jab
- Drain Punch
- Shadow Sneak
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

Dragonair @ Eviolite
Ability: Marvel Scale
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Dragon Tail
- Thunder Wave
- Ice Beam
- Extreme Speed

Exeggutor-Alola @ Sitrus Berry
Ability: Harvest
EVs: 252 HP / 252 Atk / 4 SpD
Brave Nature
- Draco Meteor
- Wood Hammer
- Flamethrower
- Trick Room
""",
        "rematch": """
Dragonite @ Dragoninite
Ability: Multiscale
Tera Type: Normal
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Extreme Speed
- Earthquake
- Fire Punch

Gyarados @ Heavy-Duty Boots
Ability: Moxie
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Tera Blast
- Earthquake

Aerodactyl @ Focus Sash
Ability: Unnerve
Tera Type: Rock
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stealth Rock
- Stone Edge
- Earthquake
- Taunt

Charizard @ Heavy-Duty Boots
Ability: Solar Power
Tera Type: Dragon
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Flamethrower
- Air Slash
- Dragon Pulse
- Roost

Exeggutor-Alola @ Sitrus Berry
Ability: Harvest
Tera Type: Fire
EVs: 252 HP / 252 Atk / 4 SpD
Brave Nature
- Trick Room
- Draco Meteor
- Wood Hammer
- Flamethrower

Dragonair @ Eviolite
Ability: Marvel Scale
Tera Type: Fairy
EVs: 252 HP / 252 Def / 4 SpD
Bold Nature
- Dragon Tail
- Thunder Wave
- Ice Beam
- Extreme Speed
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

Rhydon @ Eviolite
Ability: Lightning Rod
EVs: 252 HP / 252 Atk / 4 Def
Adamant Nature
- Stealth Rock
- Earthquake
- Stone Edge
- Megahorn
""",
        "rematch": """
Mew @ Leftovers
Ability: Synchronize
Tera Type: Steel
EVs: 252 HP / 4 SpA / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Aura Sphere
- Roost

Pidgeot @ Pidgeotite
Ability: Big Pecks
Tera Type: Flying
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hurricane
- Heat Wave
- U-turn
- Roost

Alakazam @ Focus Sash
Ability: Magic Guard
Tera Type: Fighting
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Shadow Ball
- Focus Blast
- Counter

Arcanine @ Leftovers
Ability: Intimidate
Tera Type: Normal
EVs: 252 HP / 4 Atk / 252 Spe
Jolly Nature
- Flare Blitz
- Extreme Speed
- Wild Charge
- Morning Sun

Blastoise @ White Herb
Ability: Torrent
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Shell Smash
- Hydro Pump
- Ice Beam
- Dark Pulse

Exeggutor @ Sitrus Berry
Ability: Harvest
Tera Type: Grass
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Psychic
- Leech Seed
- Synthesis
""",
    },
}
