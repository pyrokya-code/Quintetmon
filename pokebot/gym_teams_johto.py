"""The Johto gym leaders', Elite Four's and Champion's teams in Showdown's format (gyms.py loads them), for the
seasons whose region is Johto (gyms.REGION_ORDER). Johto's own Pokemon only: #152-251, no regional forms (Hisuian,
Galarian, Paldean...), Mega Evolutions allowed; the challenger too (gyms.region_block).
"team" is the badge battle: the leader's own Pokemon, full IVs / EVs, at the leader's level (gyms.BADGE_LEVELS), no
legendaries, at most one Mega. "rematch" is the daily rematch at level 100 in the same bulky-offense style as Kanto's
(dev/kanto_teams_proposal.md): pivots with immunities, Sucker Punch / Protect users, one setup sweeper, at most one Mega
and at most one legendary. Every move and ability is checked against data/learners.json (test_johto_gyms.py)."""

TEAMS = {
    "falkner": {
        "team": """
Skarmory @ Skarmorite
Ability: Sturdy
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Iron Head
- Swords Dance
- Roost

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

Mantine @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Scald
- Hurricane
- Roost
- Haze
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

Jumpluff @ Heavy-Duty Boots
Ability: Infiltrator
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Acrobatics
- Sleep Powder
- Leech Seed
- U-turn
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

Shuckle @ Mental Herb
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Sticky Web
- Stealth Rock
- Encore
- Toxic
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

Yanma @ Eviolite
Ability: Speed Boost
Tera Type: Bug
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Bug Buzz
- Air Slash
- Giga Drain
- Protect

Ledian @ Heavy-Duty Boots
Ability: Early Bird
Tera Type: Fighting
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Bug Buzz
- Roost
- Encore
- Reflect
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

Granbull @ Leftovers
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Play Rough
- Earthquake
- Close Combat
- Thunder Wave

Stantler @ Life Orb
Ability: Intimidate
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Double-Edge
- Megahorn
- Earthquake
- Jump Kick

Furret @ Choice Band
Ability: Frisk
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Double-Edge
- Knock Off
- U-turn
- Trick
""",
        "rematch": """
Miltank @ Leftovers
Ability: Thick Fat
Tera Type: Normal
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Body Slam
- Milk Drink
- Stealth Rock
- Earthquake

Blissey @ Leftovers
Ability: Natural Cure
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Seismic Toss
- Soft-Boiled
- Thunder Wave
- Calm Mind

Ursaring @ Flame Orb
Ability: Guts
Tera Type: Normal
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Facade
- Close Combat
- Crunch
- Swords Dance

Porygon2 @ Eviolite
Ability: Download
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Tri Attack
- Ice Beam
- Recover
- Thunder Wave

Girafarig @ Life Orb
Ability: Sap Sipper
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Hyper Voice
- Thunderbolt

Granbull @ Leftovers
Ability: Intimidate
Tera Type: Fairy
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Play Rough
- Earthquake
- Close Combat
- Thunder Wave
""",
    },
    "morty": {
        "team": """
Misdreavus @ Eviolite
Ability: Levitate
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Will-O-Wisp
- Hex
- Pain Split
- Taunt

Houndoom @ Life Orb
Ability: Flash Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Dark Pulse
- Flamethrower
- Sludge Bomb
- Nasty Plot

Slowking @ Leftovers
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Fire Blast

Murkrow @ Eviolite
Ability: Prankster
EVs: 252 HP / 4 Atk / 252 Def
Bold Nature
- Foul Play
- Roost
- Haze
- Thunder Wave

Girafarig @ Life Orb
Ability: Sap Sipper
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Shadow Ball
- Thunderbolt

Noctowl @ Leftovers
Ability: Tinted Lens
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Hurricane
- Hyper Voice
- Moonblast
- Roost
""",
        "rematch": """
Suicune @ Leftovers
Ability: Pressure
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Calm Mind
- Scald
- Ice Beam
- Extrasensory

Misdreavus @ Eviolite
Ability: Levitate
Tera Type: Fairy
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Will-O-Wisp
- Hex
- Pain Split
- Taunt

Houndoom @ Life Orb
Ability: Flash Fire
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Dark Pulse
- Flamethrower
- Sludge Bomb
- Nasty Plot

Slowking @ Leftovers
Ability: Regenerator
Tera Type: Ghost
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Fire Blast

Murkrow @ Eviolite
Ability: Prankster
Tera Type: Ghost
EVs: 252 HP / 4 Atk / 252 Def
Bold Nature
- Foul Play
- Roost
- Haze
- Thunder Wave

Girafarig @ Life Orb
Ability: Sap Sipper
Tera Type: Ghost
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Shadow Ball
- Thunderbolt
""",
    },
    "chuck": {
        "team": """
Heracross @ Heracronite
Ability: Guts
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Hitmontop @ Leftovers
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Granbull @ Leftovers
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Play Rough
- Earthquake
- Close Combat
- Thunder Wave

Politoed @ Leftovers
Ability: Drizzle
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Hydro Pump
- Ice Beam
- Focus Blast
- Encore

Donphan @ Leftovers
Ability: Sturdy
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Knock Off
- Ice Shard
- Rapid Spin

Sudowoodo @ Focus Sash
Ability: Rock Head
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Head Smash
- Wood Hammer
- Sucker Punch
- Stealth Rock
""",
        "rematch": """
Entei @ Choice Band
Ability: Inner Focus
Tera Type: Fire
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Sacred Fire
- Extreme Speed
- Stone Edge
- Flare Blitz

Heracross @ Heracronite
Ability: Moxie
Tera Type: Fighting
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Hitmontop @ Leftovers
Ability: Intimidate
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Granbull @ Leftovers
Ability: Intimidate
Tera Type: Fairy
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Play Rough
- Earthquake
- Close Combat
- Thunder Wave

Politoed @ Leftovers
Ability: Drizzle
Tera Type: Water
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Hydro Pump
- Ice Beam
- Focus Blast
- Encore

Donphan @ Leftovers
Ability: Sturdy
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Knock Off
- Ice Shard
- Rapid Spin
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

Forretress @ Leftovers
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball

Ampharos @ Leftovers
Ability: Static
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch

Lanturn @ Leftovers
Ability: Volt Absorb
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Scald
- Volt Switch
- Ice Beam
- Heal Bell
""",
        "rematch": """
Raikou @ Leftovers
Ability: Pressure
Tera Type: Steel
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Thunderbolt
- Volt Switch
- Scald
- Calm Mind

Steelix @ Steelixite
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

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

Ampharos @ Leftovers
Ability: Static
Tera Type: Fairy
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch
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

Sneasel @ Eviolite
Ability: Pickpocket
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance

Delibird @ Focus Sash
Ability: Hustle
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Ice Shard
- Brave Bird
- Ice Spinner
- Rapid Spin

Octillery @ Life Orb
Ability: Sniper
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Ice Beam
- Hydro Pump
- Fire Blast
- Gunk Shot

Mantine @ Leftovers
Ability: Water Absorb
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Scald
- Ice Beam
- Roost
- Haze

Quagsire @ Leftovers
Ability: Unaware
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Earthquake
- Scald
- Recover
- Ice Beam
""",
        "rematch": """
Piloswine @ Eviolite
Ability: Thick Fat
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Icicle Crash
- Stealth Rock
- Ice Shard

Sneasel @ Eviolite
Ability: Pickpocket
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance

Delibird @ Focus Sash
Ability: Hustle
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Ice Shard
- Brave Bird
- Ice Spinner
- Rapid Spin

Octillery @ Life Orb
Ability: Sniper
Tera Type: Ice
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Ice Beam
- Hydro Pump
- Fire Blast
- Gunk Shot

Mantine @ Leftovers
Ability: Water Absorb
Tera Type: Water
EVs: 252 HP / 4 SpA / 252 SpD
Calm Nature
- Scald
- Ice Beam
- Roost
- Haze

Quagsire @ Leftovers
Ability: Unaware
Tera Type: Water
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Earthquake
- Scald
- Recover
- Ice Beam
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

Ampharos @ Ampharosite
Ability: Static
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch

Feraligatr @ Life Orb
Ability: Sheer Force
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Liquidation
- Ice Punch
- Crunch

Typhlosion @ Choice Specs
Ability: Flash Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Eruption
- Fire Blast
- Focus Blast
- Solar Beam

Meganium @ Leftovers
Ability: Leaf Guard
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Dragon Tail
- Synthesis
- Leech Seed

Granbull @ Leftovers
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Play Rough
- Earthquake
- Close Combat
- Thunder Wave
""",
        "rematch": """
Ampharos @ Ampharosite
Ability: Static
Tera Type: Dragon
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch

Kingdra @ Life Orb
Ability: Sniper
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Feraligatr @ Life Orb
Ability: Sheer Force
Tera Type: Dragon
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Liquidation
- Ice Punch
- Crunch

Typhlosion @ Choice Specs
Ability: Flash Fire
Tera Type: Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Eruption
- Fire Blast
- Focus Blast
- Solar Beam

Meganium @ Leftovers
Ability: Leaf Guard
Tera Type: Steel
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Giga Drain
- Dragon Tail
- Synthesis
- Leech Seed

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
    "will": {
        "team": """
Espeon @ Life Orb
Ability: Magic Bounce
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Dazzling Gleam
- Shadow Ball
- Calm Mind

Xatu @ Rocky Helmet
Ability: Magic Bounce
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Psychic
- Heat Wave
- U-turn
- Roost

Slowking @ Leftovers
Ability: Regenerator
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Fire Blast

Girafarig @ Life Orb
Ability: Sap Sipper
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Hyper Voice
- Thunderbolt

Bellossom @ Leftovers
Ability: Chlorophyll
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Quiver Dance
- Moonblast
- Giga Drain
- Strength Sap

Azumarill @ Choice Band
Ability: Huge Power
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Aqua Jet
- Play Rough
- Liquidation
- Knock Off
""",
        "rematch": """
Celebi @ Leftovers
Ability: Natural Cure
Tera Type: Steel
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Giga Drain
- Earth Power
- Recover

Espeon @ Life Orb
Ability: Magic Bounce
Tera Type: Fairy
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Psychic
- Dazzling Gleam
- Shadow Ball
- Calm Mind

Xatu @ Rocky Helmet
Ability: Magic Bounce
Tera Type: Psychic
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Psychic
- Heat Wave
- U-turn
- Roost

Slowking @ Leftovers
Ability: Regenerator
Tera Type: Water
EVs: 252 HP / 252 Def / 4 SpA
Bold Nature
- Scald
- Psychic
- Slack Off
- Fire Blast

Girafarig @ Life Orb
Ability: Sap Sipper
Tera Type: Psychic
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Nasty Plot
- Psychic
- Hyper Voice
- Thunderbolt

Azumarill @ Choice Band
Ability: Huge Power
Tera Type: Water
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Aqua Jet
- Play Rough
- Liquidation
- Knock Off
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

Qwilfish @ Focus Sash
Ability: Intimidate
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Waterfall
- Poison Jab
- Spikes
- Destiny Bond

Ariados @ Focus Sash
Ability: Sniper
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Sticky Web
- Sucker Punch
- Megahorn
- Toxic Thread

Forretress @ Leftovers
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball

Dunsparce @ Leftovers
Ability: Serene Grace
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Glare
- Body Slam
- Roost
- Coil

Jumpluff @ Heavy-Duty Boots
Ability: Infiltrator
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Acrobatics
- Sleep Powder
- Leech Seed
- U-turn
""",
        "rematch": """
Crobat @ Heavy-Duty Boots
Ability: Inner Focus
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Brave Bird
- Cross Poison
- U-turn
- Roost

Qwilfish @ Focus Sash
Ability: Intimidate
Tera Type: Poison
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Waterfall
- Poison Jab
- Spikes
- Destiny Bond

Ariados @ Focus Sash
Ability: Sniper
Tera Type: Ghost
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Sticky Web
- Sucker Punch
- Megahorn
- Toxic Thread

Forretress @ Leftovers
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Relaxed Nature
- Spikes
- Rapid Spin
- Volt Switch
- Gyro Ball

Jumpluff @ Heavy-Duty Boots
Ability: Infiltrator
Tera Type: Flying
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Acrobatics
- Sleep Powder
- Leech Seed
- U-turn

Gligar @ Eviolite
Ability: Immunity
Tera Type: Poison
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Earthquake
- Knock Off
- U-turn
- Roost
""",
    },
    "johto-bruno": {
        "team": """
Heracross @ Heracronite
Ability: Moxie
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Pin Missile
- Rock Blast
- Close Combat
- Swords Dance

Hitmontop @ Leftovers
Ability: Intimidate
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Steelix @ Leftovers
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

Donphan @ Leftovers
Ability: Sturdy
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Knock Off
- Ice Shard
- Rapid Spin

Ursaring @ Flame Orb
Ability: Guts
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Facade
- Close Combat
- Crunch
- Swords Dance

Sudowoodo @ Focus Sash
Ability: Rock Head
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Head Smash
- Wood Hammer
- Sucker Punch
- Stealth Rock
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

Hitmontop @ Leftovers
Ability: Intimidate
Tera Type: Ghost
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Close Combat
- Rapid Spin
- Sucker Punch
- Fake Out

Steelix @ Leftovers
Ability: Sturdy
Tera Type: Ground
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Stealth Rock
- Heavy Slam
- Earthquake
- Roar

Sudowoodo @ Focus Sash
Ability: Rock Head
Tera Type: Rock
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Head Smash
- Wood Hammer
- Sucker Punch
- Stealth Rock

Ursaring @ Flame Orb
Ability: Guts
Tera Type: Normal
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Facade
- Close Combat
- Crunch
- Swords Dance

Donphan @ Leftovers
Ability: Sturdy
Tera Type: Ground
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Earthquake
- Knock Off
- Ice Shard
- Rapid Spin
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

Sneasel @ Eviolite
Ability: Pickpocket
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance

Gligar @ Eviolite
Ability: Immunity
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Earthquake
- Knock Off
- U-turn
- Roost
""",
        "rematch": """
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

Murkrow @ Eviolite
Ability: Prankster
Tera Type: Dark
EVs: 252 HP / 4 Atk / 252 Def
Bold Nature
- Foul Play
- Roost
- Haze
- Thunder Wave

Sneasel @ Eviolite
Ability: Pickpocket
Tera Type: Ice
EVs: 252 Atk / 4 Def / 252 Spe
Jolly Nature
- Triple Axel
- Knock Off
- Ice Shard
- Swords Dance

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
    "johto-lance": {
        "team": """
Feraligatr @ Feraligite
Ability: Sheer Force
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Liquidation
- Ice Punch
- Crunch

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

Typhlosion @ Choice Specs
Ability: Flash Fire
EVs: 252 SpA / 4 SpD / 252 Spe
Timid Nature
- Eruption
- Fire Blast
- Focus Blast
- Solar Beam

Skarmory @ Rocky Helmet
Ability: Sturdy
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Brave Bird
- Spikes
- Roost
- Whirlwind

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
Ho-Oh @ Heavy-Duty Boots
Ability: Regenerator
Tera Type: Fire
EVs: 252 HP / 252 Atk / 4 SpD
Adamant Nature
- Sacred Fire
- Brave Bird
- Earthquake
- Recover

Feraligatr @ Feraligite
Ability: Sheer Force
Tera Type: Dragon
EVs: 252 Atk / 4 Def / 252 Spe
Adamant Nature
- Dragon Dance
- Liquidation
- Ice Punch
- Crunch

Kingdra @ Life Orb
Ability: Sniper
Tera Type: Water
EVs: 252 SpA / 4 SpD / 252 Spe
Modest Nature
- Draco Meteor
- Surf
- Ice Beam
- Flip Turn

Tyranitar @ Leftovers
Ability: Sand Stream
Tera Type: Fairy
EVs: 252 HP / 4 Def / 252 SpD
Careful Nature
- Stone Edge
- Crunch
- Earthquake
- Stealth Rock

Skarmory @ Rocky Helmet
Ability: Sturdy
Tera Type: Steel
EVs: 252 HP / 4 Atk / 252 Def
Impish Nature
- Brave Bird
- Spikes
- Roost
- Whirlwind

Ampharos @ Leftovers
Ability: Static
Tera Type: Dragon
EVs: 252 HP / 252 SpA / 4 SpD
Modest Nature
- Thunderbolt
- Dragon Pulse
- Focus Blast
- Volt Switch
""",
    },
}
