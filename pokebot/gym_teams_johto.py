"""The Johto gym leaders', Elite Four's and Champion's teams in Showdown's format (gyms.py loads them), for the
seasons whose region is Johto (gyms.REGION_ORDER). Johto Pokemon only: the Johto Pokedex, #1-251 and their forms
(regional forms, Mega Evolutions); the challenger too (gyms.region_block).
"team" is the badge battle: the leader's own Pokemon, full IVs / EVs, at the leader's level (gyms.BADGE_LEVELS), no
legendaries, at most one Mega. "rematch" is the daily rematch at level 100 in the same bulky-offense style as Kanto's
(dev/kanto_teams_proposal.md): pivots with immunities, Sucker Punch / Protect users, one setup sweeper, at most one Mega
and at most one legendary. Every move and ability is checked against data/learners.json (test_johto_gyms.py)."""

TEAMS = {
    "falkner": {
        "team": """
Pidgeot @ Pidgeotite
Ability: Big Pecks
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hurricane
- Heat Wave
- U-turn
- Roost

Skarmory @ Rocky Helmet
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Brave Bird
- Spikes
- Roost
- Whirlwind

Crobat @ Heavy-Duty Boots
Ability: Inner Focus
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Xatu @ Rocky Helmet
Ability: Magic Bounce
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Psychic
- Heat Wave
- U-turn
- Roost

Noctowl @ Leftovers
Ability: Tinted Lens
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Hurricane
- Hyper Voice
- Moonblast
- Roost

Togetic @ Eviolite
Ability: Serene Grace
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Air Cutter
- Dazzling Gleam
- Roost
- Thunder Wave
""",
        "rematch": """
Ho-Oh @ Heavy-Duty Boots
Ability: Regenerator
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Sacred Fire
- Brave Bird
- Earthquake
- Recover

Skarmory @ Skarmorite
Ability: Sturdy
Tera Type: Steel
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Iron Head
- Swords Dance
- Roost

Crobat @ Heavy-Duty Boots
Ability: Inner Focus
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Pidgeot @ Life Orb
Ability: Keen Eye
Tera Type: Normal
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Hurricane
- Heat Wave
- U-turn
- Roost

Xatu @ Rocky Helmet
Ability: Magic Bounce
Tera Type: Psychic
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Psychic
- Heat Wave
- U-turn
- Roost

Gligar @ Eviolite
Ability: Immunity
Tera Type: Ground
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Earthquake
- Knock Off
- U-turn
- Roost
""",
    },
    "bugsy": {
        "team": """
Scizor @ Scizorite
Ability: Technician
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Bullet Punch
- U-turn
- Swords Dance
- Roost

Heracross @ Flame Orb
Ability: Guts
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Close Combat
- Megahorn
- Facade
- Knock Off

Forretress @ Leftovers
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball

Yanma @ Eviolite
Ability: Speed Boost
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Bug Buzz
- Air Slash
- Giga Drain
- Protect

Ariados @ Focus Sash
Ability: Sniper
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Sticky Web
- Sucker Punch
- Megahorn
- Toxic Thread

Butterfree @ Heavy-Duty Boots
Ability: Tinted Lens
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Quiver Dance
- Bug Buzz
- Hurricane
- Sleep Powder
""",
        "rematch": """
Heracross @ Heracronite
Ability: Moxie
Tera Type: Bug
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Scizor @ Life Orb
Ability: Technician
Tera Type: Steel
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Bullet Punch
- U-turn
- Close Combat
- Swords Dance

Forretress @ Leftovers
Ability: Sturdy
Tera Type: Water
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball

Shuckle @ Mental Herb
Ability: Sturdy
Tera Type: Rock
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Sticky Web
- Stealth Rock
- Encore
- Toxic

Pinsir @ Life Orb
Ability: Moxie
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- X-Scissor
- Close Combat
- Earthquake
- Stone Edge

Yanma @ Eviolite
Ability: Speed Boost
Tera Type: Bug
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Bug Buzz
- Air Slash
- Giga Drain
- Protect
""",
    },
    "whitney": {
        "team": """
Miltank @ Leftovers
Ability: Thick Fat
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Body Slam
- Milk Drink
- Stealth Rock
- Earthquake

Kangaskhan @ Kangaskhanite
Ability: Scrappy
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Fake Out
- Double-Edge
- Sucker Punch
- Earthquake

Ursaring @ Flame Orb
Ability: Guts
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Facade
- Close Combat
- Crunch
- Swords Dance

Porygon2 @ Eviolite
Ability: Download
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Tri Attack
- Ice Beam
- Recover
- Thunder Wave

Tauros @ Life Orb
Ability: Intimidate
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Body Slam
- Close Combat
- Earthquake
- Zen Headbutt

Clefable @ Leftovers
Ability: Magic Guard
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Calm Mind
- Moonblast
- Flamethrower
- Moonlight
""",
        "rematch": """
Kangaskhan @ Kangaskhanite
Ability: Scrappy
Tera Type: Normal
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Fake Out
- Double-Edge
- Sucker Punch
- Power-Up Punch

Miltank @ Leftovers
Ability: Thick Fat
Tera Type: Normal
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Body Slam
- Milk Drink
- Stealth Rock
- Earthquake

Snorlax @ Leftovers
Ability: Thick Fat
Tera Type: Ghost
EVs: 252 HP / 252 Atk / 4 SpD
Careful Nature
- Body Slam
- Curse
- Heavy Slam
- Rest

Porygon2 @ Eviolite
Ability: Download
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Tri Attack
- Ice Beam
- Recover
- Thunder Wave

Ursaring @ Flame Orb
Ability: Guts
Tera Type: Normal
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Facade
- Close Combat
- Crunch
- Swords Dance

Clefable @ Leftovers
Ability: Magic Guard
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Calm Mind
- Moonblast
- Flamethrower
- Moonlight
""",
    },
    "morty": {
        "team": """
Gengar @ Gengarite
Ability: Cursed Body
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Focus Blast
- Destiny Bond

Typhlosion-Hisui @ Choice Scarf
Ability: Frisk
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Eruption
- Focus Blast
- Overheat

Marowak-Alola @ Thick Club
Ability: Rock Head
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Shadow Bone
- Flare Blitz
- Bonemerang
- Swords Dance

Misdreavus @ Eviolite
Ability: Levitate
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Will-O-Wisp
- Hex
- Pain Split
- Taunt

Haunter @ Focus Sash
Ability: Levitate
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Thunderbolt
- Destiny Bond

Slowking-Galar @ Black Sludge
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpA
Relaxed Nature
- Sludge Bomb
- Future Sight
- Flamethrower
- Slack Off
""",
        "rematch": """
Gengar @ Gengarite
Ability: Cursed Body
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Focus Blast
- Nasty Plot

Suicune @ Leftovers
Ability: Pressure
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Calm Mind
- Scald
- Ice Beam
- Extrasensory

Typhlosion-Hisui @ Choice Specs
Ability: Frisk
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Eruption
- Focus Blast
- Overheat

Marowak-Alola @ Thick Club
Ability: Rock Head
Tera Type: Ghost
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Shadow Bone
- Flare Blitz
- Bonemerang
- Swords Dance

Misdreavus @ Eviolite
Ability: Levitate
Tera Type: Fairy
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Will-O-Wisp
- Hex
- Pain Split
- Taunt

Slowking-Galar @ Black Sludge
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpA
Relaxed Nature
- Sludge Bomb
- Future Sight
- Flamethrower
- Slack Off
""",
    },
    "chuck": {
        "team": """
Poliwrath @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Liquidation
- Close Combat
- Bulk Up
- Ice Punch

Machamp @ Life Orb
Ability: No Guard
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmontop @ Leftovers
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Hitmonlee @ Life Orb
Ability: Reckless
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- High Jump Kick
- Knock Off
- Mach Punch
- Stone Edge

Primeape @ Eviolite
Ability: Defiant
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Close Combat
- U-turn
- Rage Fist
- Bulk Up

Hitmonchan @ Assault Vest
Ability: Iron Fist
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Drain Punch
- Ice Punch
- Thunder Punch
- Mach Punch
""",
        "rematch": """
Heracross @ Heracronite
Ability: Moxie
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Poliwrath @ Leftovers
Ability: Water Absorb
Tera Type: Water
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Liquidation
- Close Combat
- Bulk Up
- Ice Punch

Machamp @ Life Orb
Ability: No Guard
Tera Type: Fighting
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmontop @ Leftovers
Ability: Intimidate
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Primeape @ Eviolite
Ability: Defiant
Tera Type: Ghost
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Close Combat
- U-turn
- Rage Fist
- Bulk Up

Entei @ Choice Band
Ability: Inner Focus
Tera Type: Fire
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Sacred Fire
- Extreme Speed
- Stone Edge
- Flare Blitz
""",
    },
    "jasmine": {
        "team": """
Steelix @ Steelixite
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

Magneton @ Eviolite
Ability: Analytic
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Flash Cannon
- Volt Switch
- Tri Attack

Skarmory @ Rocky Helmet
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Brave Bird
- Spikes
- Roost
- Whirlwind

Scizor @ Choice Band
Ability: Technician
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Bullet Punch
- U-turn
- Knock Off
- Superpower

Dugtrio-Alola @ Focus Sash
Ability: Tangling Hair
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Iron Head
- Earthquake
- Sucker Punch
- Stone Edge

Ampharos @ Leftovers
Ability: Static
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch
""",
        "rematch": """
Steelix @ Steelixite
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

Raikou @ Leftovers
Ability: Pressure
Tera Type: Steel
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Thunderbolt
- Volt Switch
- Scald
- Calm Mind

Magneton @ Eviolite
Ability: Analytic
Tera Type: Water
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Flash Cannon
- Volt Switch
- Tri Attack

Skarmory @ Rocky Helmet
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Brave Bird
- Spikes
- Roost
- Whirlwind

Scizor @ Life Orb
Ability: Technician
Tera Type: Steel
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Bullet Punch
- U-turn
- Knock Off
- Swords Dance

Forretress @ Leftovers
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball
""",
    },
    "pryce": {
        "team": """
Piloswine @ Eviolite
Ability: Thick Fat
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Icicle Crash
- Stealth Rock
- Ice Shard

Cloyster @ White Herb
Ability: Skill Link
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Ice Shard

Lapras @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Freeze-Dry
- Surf
- Thunderbolt
- Ice Beam

Ninetales-Alola @ Light Clay
Ability: Snow Warning
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Aurora Veil
- Blizzard
- Moonblast
- Encore

Sneasel @ Eviolite
Ability: Pickpocket
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance

Jynx @ Life Orb
Ability: Dry Skin
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Lovely Kiss
- Psychic
- Ice Beam
- Focus Blast
""",
        "rematch": """
Articuno @ Heavy-Duty Boots
Ability: Pressure
Tera Type: Ice
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Freeze-Dry
- Hurricane
- Roost
- U-turn

Piloswine @ Eviolite
Ability: Thick Fat
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Icicle Crash
- Stealth Rock
- Ice Shard

Cloyster @ White Herb
Ability: Skill Link
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Shell Smash
- Icicle Spear
- Rock Blast
- Ice Shard

Ninetales-Alola @ Light Clay
Ability: Snow Warning
Tera Type: Steel
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Aurora Veil
- Blizzard
- Moonblast
- Encore

Lapras @ Leftovers
Ability: Water Absorb
Tera Type: Water
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Freeze-Dry
- Surf
- Thunderbolt
- Ice Beam

Sandslash-Alola @ Life Orb
Ability: Slush Rush
Tera Type: Steel
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Icicle Crash
- Iron Head
- Earthquake
- Rapid Spin
""",
    },
    "clair": {
        "team": """
Kingdra @ Life Orb
Ability: Sniper
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Dragonair @ Eviolite
Ability: Marvel Scale
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Extreme Speed
- Waterfall
- Dragon Tail

Dragonite @ Heavy-Duty Boots
Ability: Multiscale
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Dragon Claw
- Extreme Speed
- Earthquake

Exeggutor-Alola @ Sitrus Berry
Ability: Harvest
EVs: 252 HP / 252 SpA / 4 SpD
Quiet Nature
- Draco Meteor
- Flamethrower
- Wood Hammer
- Trick Room

Ampharos @ Ampharosite
Ability: Static
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch

Gyarados @ Leftovers
Ability: Intimidate
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Earthquake
- Taunt
""",
        "rematch": """
Dragonite @ Dragoninite
Ability: Multiscale
Tera Type: Normal
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Dragon Claw
- Extreme Speed
- Earthquake

Kingdra @ Life Orb
Ability: Sniper
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Ampharos @ Leftovers
Ability: Static
Tera Type: Fairy
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch

Exeggutor-Alola @ Sitrus Berry
Ability: Harvest
Tera Type: Fire
EVs: 252 HP / 252 SpA / 4 SpD
Quiet Nature
- Draco Meteor
- Flamethrower
- Wood Hammer
- Trick Room

Gyarados @ Leftovers
Ability: Intimidate
Tera Type: Ground
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Earthquake
- Taunt

Dragonair @ Eviolite
Ability: Marvel Scale
Tera Type: Steel
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Extreme Speed
- Waterfall
- Dragon Tail
""",
    },
    "will": {
        "team": """
Slowbro @ Slowbronite
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Calm Mind

Espeon @ Life Orb
Ability: Magic Bounce
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Dazzling Gleam
- Shadow Ball
- Calm Mind

Alakazam @ Focus Sash
Ability: Magic Guard
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Focus Blast
- Shadow Ball
- Energy Ball

Xatu @ Rocky Helmet
Ability: Magic Bounce
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Psychic
- Heat Wave
- U-turn
- Roost

Jynx @ Life Orb
Ability: Dry Skin
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Lovely Kiss
- Psychic
- Ice Beam
- Focus Blast

Exeggutor @ Sitrus Berry
Ability: Harvest
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Psychic
- Energy Ball
- Sludge Bomb
- Trick Room
""",
        "rematch": """
Lugia @ Leftovers
Ability: Multiscale
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Aeroblast
- Psychic
- Calm Mind
- Roost

Alakazam @ Alakazite
Ability: Magic Guard
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Focus Blast
- Shadow Ball
- Energy Ball

Slowking @ Leftovers
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Fire Blast

Espeon @ Life Orb
Ability: Magic Bounce
Tera Type: Fairy
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Dazzling Gleam
- Shadow Ball
- Calm Mind

Starmie @ Life Orb
Ability: Analytic
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Surf
- Ice Beam
- Thunderbolt

Exeggutor @ Sitrus Berry
Ability: Harvest
Tera Type: Grass
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Psychic
- Energy Ball
- Sludge Bomb
- Trick Room
""",
    },
    "johto-koga": {
        "team": """
Crobat @ Heavy-Duty Boots
Ability: Inner Focus
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Muk-Alola @ Black Sludge
Ability: Poison Touch
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Knock Off
- Poison Jab
- Drain Punch
- Shadow Sneak

Weezing-Galar @ Black Sludge
Ability: Levitate
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Strange Steam
- Will-O-Wisp
- Pain Split
- Toxic Spikes

Nidoking @ Life Orb
Ability: Sheer Force
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Earth Power
- Sludge Wave
- Ice Beam
- Flamethrower

Tentacruel @ Black Sludge
Ability: Liquid Ooze
EVs: 252 HP / 252 SpA / 4 SpD
Timid Nature
- Scald
- Sludge Bomb
- Toxic Spikes
- Rapid Spin

Qwilfish-Hisui @ Eviolite
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Crunch
- Gunk Shot
- Spikes
- Taunt
""",
        "rematch": """
Venusaur @ Venusaurite
Ability: Chlorophyll
Tera Type: Poison
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Sludge Bomb
- Earth Power
- Synthesis

Crobat @ Heavy-Duty Boots
Ability: Inner Focus
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Muk-Alola @ Black Sludge
Ability: Poison Touch
Tera Type: Dark
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Knock Off
- Poison Jab
- Drain Punch
- Shadow Sneak

Weezing-Galar @ Black Sludge
Ability: Levitate
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Strange Steam
- Will-O-Wisp
- Pain Split
- Toxic Spikes

Nidoking @ Life Orb
Ability: Sheer Force
Tera Type: Ground
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Earth Power
- Sludge Wave
- Ice Beam
- Flamethrower

Gengar @ Focus Sash
Ability: Cursed Body
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Shadow Ball
- Sludge Bomb
- Focus Blast
- Destiny Bond
""",
    },
    "johto-bruno": {
        "team": """
Heracross @ Heracronite
Ability: Guts
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Machamp @ Choice Band
Ability: No Guard
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmontop @ Leftovers
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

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

Steelix @ Leftovers
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar
""",
        "rematch": """
Heracross @ Heracronite
Ability: Moxie
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Machamp @ Choice Band
Ability: No Guard
Tera Type: Fighting
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dynamic Punch
- Stone Edge
- Knock Off
- Bullet Punch

Hitmontop @ Leftovers
Ability: Intimidate
Tera Type: Ghost
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Hitmonlee @ Life Orb
Ability: Reckless
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- High Jump Kick
- Knock Off
- Mach Punch
- Stone Edge

Steelix @ Leftovers
Ability: Sturdy
Tera Type: Ground
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

Mew @ Leftovers
Ability: Synchronize
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Swords Dance
- Drain Punch
- Knock Off
- Roost
""",
    },
    "karen": {
        "team": """
Umbreon @ Leftovers
Ability: Synchronize
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Foul Play
- Wish
- Protect
- Yawn

Houndoom @ Houndoominite
Ability: Flash Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Dark Pulse
- Flamethrower
- Sludge Bomb
- Nasty Plot

Tyranitar @ Life Orb
Ability: Sand Stream
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Stone Edge
- Crunch
- Earthquake
- Dragon Dance

Murkrow @ Eviolite
Ability: Prankster
EVs: 252 HP / 4 Atk / 252 Def
Bold Nature
- Foul Play
- Roost
- Haze
- Thunder Wave

Persian-Alola @ Life Orb
Ability: Fur Coat
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Dark Pulse
- Power Gem
- Thunderbolt

Vileplume @ Black Sludge
Ability: Effect Spore
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Sludge Bomb
- Strength Sap
- Sleep Powder
""",
        "rematch": """
Moltres-Galar @ Heavy-Duty Boots
Ability: Berserk
Tera Type: Dark
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Fiery Wrath
- Hurricane
- Nasty Plot
- Agility

Tyranitar @ Tyranitarite
Ability: Sand Stream
Tera Type: Rock
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Stone Edge
- Crunch
- Earthquake
- Dragon Dance

Houndoom @ Life Orb
Ability: Flash Fire
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Dark Pulse
- Flamethrower
- Sludge Bomb
- Nasty Plot

Umbreon @ Leftovers
Ability: Synchronize
Tera Type: Poison
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Foul Play
- Wish
- Protect
- Yawn

Muk-Alola @ Black Sludge
Ability: Poison Touch
Tera Type: Dark
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Knock Off
- Poison Jab
- Drain Punch
- Shadow Sneak

Sneasel @ Eviolite
Ability: Pickpocket
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance
""",
    },
    "johto-lance": {
        "team": """
Dragonite @ Heavy-Duty Boots
Ability: Multiscale
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Dragon Claw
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

Charizard @ Heavy-Duty Boots
Ability: Solar Power
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Flamethrower
- Air Slash
- Dragon Pulse
- Roost

Aerodactyl @ Focus Sash
Ability: Unnerve
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stone Edge
- Earthquake
- Stealth Rock
- Taunt

Kingdra @ Life Orb
Ability: Sniper
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Tyranitar @ Leftovers
Ability: Sand Stream
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Stone Edge
- Crunch
- Earthquake
- Stealth Rock
""",
        "rematch": """
Ho-Oh @ Heavy-Duty Boots
Ability: Regenerator
Tera Type: Fire
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Sacred Fire
- Brave Bird
- Earthquake
- Recover

Dragonite @ Dragoninite
Ability: Multiscale
Tera Type: Normal
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Dragon Dance
- Dragon Claw
- Extreme Speed
- Earthquake

Gyarados @ Heavy-Duty Boots
Ability: Moxie
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Dragon Dance
- Waterfall
- Crunch
- Earthquake

Kingdra @ Life Orb
Ability: Sniper
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Aerodactyl @ Focus Sash
Ability: Unnerve
Tera Type: Rock
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Stone Edge
- Earthquake
- Stealth Rock
- Taunt

Tyranitar @ Leftovers
Ability: Sand Stream
Tera Type: Fairy
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Stone Edge
- Crunch
- Earthquake
- Stealth Rock
""",
    },
}
