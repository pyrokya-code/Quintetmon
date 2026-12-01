# Gimnasios y Alto Mando de Kanto: solo Pokémon de Kanto (propuesta para discutir)

Reglas: solo Pokémon con número 1 a 151 y sus formas (Alola, Galar, Hisui, Paldea, megas). Las evoluciones y
preevoluciones nuevas no cuentan (nada de Scizor, Steelix, Kingdra, Crobat, Pichu...). Legendarios: solo los de Kanto
(Articuno, Zapdos, Moltres y sus formas de Galar, Mewtwo con sus megas, Mew). Pueden teracristalizar. El jugador
también tiene que usar solo Pokémon de Kanto.

Formato de cada set: **Pokémon @ objeto** · habilidad · naturaleza y EVs · Tera · movimientos.

---

## 1. Cómo juega la IA y qué estilo le conviene

**Lo que sabe la IA:** antes de elegir, **ve el movimiento que eligió el jugador ese turno** y simula cada opción
suya con el motor real (tiradas de daño, críticos, precisión, habilidades, objetos). En gimnasios mira 2 turnos
adelante; los jefes, 9. Puede cambiar de Pokémon, megaevolucionar y teracristalizar.

**Lo que hace perfecto gracias a eso** (porque nunca adivina, siempre sabe):
- **Cambiar al Pokémon justo:** entra el que es inmune o resiste exactamente el ataque elegido (un Fantasma ante un
  ataque Lucha, uno con Levitate ante un Terremoto, uno con Water Absorb ante un ataque Agua).
- **Sucker Punch, Protect, Counter, Mirror Coat, Destiny Bond, Encore, Taunt:** los usa solo cuando funcionan.
  Sucker Punch nunca falla, Protect nunca se desperdicia.
- **Prepararse en el momento exacto:** Swords Dance, Dragon Dance o Calm Mind solo cuando el jugador cambia, usa un
  movimiento de estado o un ataque débil.
- **Teracristalizar para sobrevivir:** cambia de tipo justo contra el ataque que lo iba a debilitar.

**Su debilidad:** mira solo 2 turnos adelante en los gimnasios. No arma planes largos: trampas que rinden en
muchos turnos, ganar por Toxic o agotar PP. Por eso el estilo *stall* (muros que ganan por desgaste) le rinde mal.

**Lo que dice Smogon** sobre los estilos ([guía de inicio](https://www.smogon.com/articles/getting-started),
[estilos de OU](https://www.smogon.com/forums/threads/ou-playstyles.3543733/),
[guía de armado](https://www.smogon.com/forums/threads/teambuilding-guide.3552468/)):
- **Hyper offense:** atacantes que presionan sin parar y se sacrifican en vez de cambiar.
- **Bulky offense:** casi todo ofensivo, con 1 a 3 Pokémon defensivos que entran a recibir golpes resistidos, más
  movimientos de pivote (U-turn, Volt Switch, Flip Turn).
- **Balance:** un núcleo defensivo (3 o 4 Pokémon) más 2 o 3 atacantes.
- **Stall:** muros que ganan por daño residual.

**El estilo elegido: *bulky offense* con "castigadores".** Es el que más saca provecho de ver la jugada del jugador:
- Cada equipo tiene **pivotes con inmunidades** para entrar gratis (Ghost, Levitate, Water Absorb, Flash Fire,
  Lightning Rod, Volt Absorb, tipo Tierra contra Eléctrico...).
- **Atacantes con Sucker Punch, Protect, Substitute o Counter.** Para un jugador humano son apuestas; para la IA son
  jugadas seguras.
- **Un preparador por equipo** (Dragon Dance, Swords Dance, Quiver Dance, Nasty Plot): la IA sabe cuándo es seguro.
- **Pocos objetos Choice:** atarse a un movimiento le quita la mayor ventaja, que es cambiar de plan cada turno.
- **Nada de stall puro.**

Las primeras peleas siguen siendo los Pokémon del líder (sin legendarios ni megas, salvo las megas que ya había
antes), al nivel de la medalla. Las revanchas (nivel 100) tienen un legendario de Kanto como mucho y una sola mega
por equipo, como ahora.

---

## 2. Comparación de nivel con los equipos actuales

**Primeras peleas:** ya eran casi todos de Kanto. Cambio solo los que no lo son, por Pokémon del mismo papel. El
nivel queda igual o apenas más bajo, porque se pierden piezas fuertes de otras generaciones (Garchomp, Rhyperior,
Magnezone, Tangrowth, Salamence, Kingdra, Crobat).

**Revanchas:** hoy son equipos de Ubers/OU de National Dex, con legendarios de todas las generaciones, Movimientos Z
y megas. Con solo Kanto bajan un escalón de poder bruto. Lo compenso así:
- Las megas más fuertes de Kanto (incluidas las de Leyendas Z-A): Gengar, Alakazam, Kangaskhan, Charizard Y,
  Dragonite, Starmie, Venusaur, Aerodactyl, Slowbro, Pidgeot, Beedrill, Raichu Y.
- Un legendario de Kanto en 8 de los 13 equipos.
- Tera ofensiva bien elegida, sets competitivos y el estilo pensado para la IA.

Calculo que quedan al nivel de un buen equipo de OU: más fácil que hoy contra un equipo Ubers, pero el jugador
también va a estar limitado a Pokémon de Kanto.

---

## 3. Primeras peleas: solo los cambios

Los Pokémon que no figuran quedan como están (todos ya eran de Kanto).

**Brock (nivel 30):** sin cambios. Golem, Rhydon, Kabutops, Omastar, Aerodactyl y Onix ya son de Kanto.

**Misty (36):** Quagsire y Politoed salen.
- **Tentacruel @ Black Sludge** · Clear Body · Bold 252 HP / 252 Def · Toxic Spikes / Scald / Rapid Spin / Knock Off
- **Cloyster @ Focus Sash** · Skill Link · Jolly 252 Atk / 252 Spe · Shell Smash / Icicle Spear / Rock Blast / Hydro Pump

**Lt. Surge (42):** Magnezone sale.
- **Electrode-Hisui @ Life Orb** · Aftermath · Timid 252 SpA / 252 Spe · Volt Switch / Leaf Storm / Thunderbolt / Taunt

**Erika (48):** Tangrowth, Bellossom, Jumpluff y Roserade salen.
- **Tangela @ Eviolite** · Regenerator · Bold 252 HP / 252 Def · Giga Drain / Knock Off / Sleep Powder / Leech Seed
- **Exeggutor @ Life Orb** · Harvest · Modest 252 SpA / 252 HP · Giga Drain / Psychic / Sleep Powder / Synthesis
- **Venusaur @ Black Sludge** · Chlorophyll · Bold 252 HP / 252 Def · Giga Drain / Sludge Bomb / Leech Seed / Synthesis
- **Parasect @ Focus Sash** · Dry Skin · Adamant 252 Atk / 252 HP · Spore / Leech Life / Knock Off / Seed Bomb

**Koga (54):** Crobat, Ariados y Forretress salen.
- **Golbat @ Eviolite** · Infiltrator · Impish 252 HP / 252 Def · Brave Bird / Toxic / U-turn / Roost
- **Tentacruel @ Black Sludge** · Liquid Ooze · Bold 252 HP / 252 Def · Toxic Spikes / Scald / Rapid Spin / Knock Off
- **Beedrill @ Focus Sash** · Swarm · Jolly 252 Atk / 252 Spe · Poison Jab / U-turn / Drill Run / Knock Off

**Sabrina (60):** Espeon sale.
- **Starmie @ Life Orb** · Analytic · Timid 252 SpA / 252 Spe · Psychic / Hydro Pump / Thunderbolt / Recover

**Blaine (66):** Magmortar y Magcargo salen.
- **Magmar @ Eviolite** · Flame Body · Bold 252 HP / 252 Def · Fire Blast / Thunderbolt / Focus Blast / Will-O-Wisp
- **Charizard @ Heavy-Duty Boots** · Solar Power · Timid 252 SpA / 252 Spe · Flamethrower / Air Slash / Focus Blast / Roost

**Giovanni (72):** Rhyperior y Garchomp salen.
- **Rhydon @ Eviolite** · Lightning Rod · Adamant 252 HP / 252 Atk · Stealth Rock / Earthquake / Stone Edge / Megahorn
- **Kangaskhan @ Silk Scarf** · Scrappy · Jolly 252 Atk / 252 Spe · Double-Edge / Earthquake / Sucker Punch / Fake Out

**Lorelei (76):** sin cambios.

**Bruno (80):** Hitmontop y Mega Steelix salen.
- **Primeape @ Choice Scarf** · Defiant · Jolly 252 Atk / 252 Spe · Close Combat / U-turn / Gunk Shot / Rage Fist
- **Onix @ Eviolite** · Sturdy · Impish 252 HP / 252 Def · Stealth Rock / Rock Slide / Body Press / Roar

**Agatha (84):** Mismagius, Crobat y Dusknoir salen.
- **Marowak-Alola @ Thick Club** · Cursed Body · Adamant 252 HP / 252 Atk · Flare Blitz / Poltergeist / Bonemerang / Will-O-Wisp
- **Golbat @ Eviolite** · Infiltrator · Impish 252 HP / 252 Def · Brave Bird / Toxic / U-turn / Roost
- **Muk-Alola @ Black Sludge** · Poison Touch · Careful 252 HP / 252 SpD · Knock Off / Poison Jab / Drain Punch / Protect

**Lance (88):** Kingdra y Salamence salen.
- **Dragonair @ Eviolite** · Marvel Scale · Bold 252 HP / 252 Def · Dragon Tail / Thunder Wave / Ice Beam / Extreme Speed
- **Exeggutor-Alola @ Sitrus Berry** · Harvest · Brave 252 HP / 252 Atk · Draco Meteor / Wood Hammer / Flamethrower / Trick Room

**Blue (92):** Rhyperior sale.
- **Rhydon @ Eviolite** · Lightning Rod · Adamant 252 HP / 252 Atk · Stealth Rock / Earthquake / Stone Edge / Megahorn

---

## 4. Revanchas (nivel 100): equipos nuevos

Cada línea es un set completo. Va en negrita el papel de cada uno dentro del estilo *bulky offense*.

### Brock (Roca) · mega: Aerodactyl
- **Pivote y trampas** · Golem-Alola @ Custap Berry · Sturdy · Adamant 252 HP / 252 Atk · Tera Rock · Stealth Rock / Stone Edge / Double-Edge / Explosion
- **Mega rápida** · Aerodactyl @ Aerodactylite · Tough Claws · Jolly 252 Atk / 252 Spe · Tera Rock · Stone Edge / Dual Wingbeat / Earthquake / Roost
- **Preparador** · Kabutops @ Life Orb · Weak Armor · Adamant 252 Atk / 252 Spe · Tera Water · Swords Dance / Liquidation / Stone Edge / Aqua Jet
- **Rompemuros** · Omastar @ White Herb · Shell Armor · Modest 252 SpA / 252 Spe · Tera Rock · Shell Smash / Hydro Pump / Ancient Power / Ice Beam
- **Muro físico** · Rhydon @ Eviolite · Lightning Rod · Impish 252 HP / 252 Def · Tera Ground · Stealth Rock / Earthquake / Stone Edge / Protect
- **Castigador** · Golem @ Weakness Policy · Sturdy · Adamant 252 HP / 252 Atk · Tera Ground · Earthquake / Stone Edge / Rock Polish / Explosion

### Misty (Agua) · mega: Starmie
- **Mega atacante** · Starmie @ Starminite · (habilidad de la mega) · Timid 252 SpA / 252 Spe · Tera Water · Hydro Pump / Psychic / Thunderbolt / Recover
- **Preparador** · Gyarados @ Leftovers · Intimidate · Jolly 252 HP / 252 Spe · Tera Ground · Dragon Dance / Waterfall / Earthquake / Taunt
- **Pivote** · Slowbro @ Heavy-Duty Boots · Regenerator · Bold 252 HP / 252 Def · Tera Fairy · Scald / Future Sight / Slack Off / Teleport
- **Bulky** · Lapras @ Leftovers · Water Absorb · Calm 252 HP / 252 SpD · Tera Water · Freeze-Dry / Surf / Thunderbolt / Protect
- **Shell Smash** · Cloyster @ Focus Sash · Skill Link · Jolly 252 Atk / 252 Spe · Tera Ice · Shell Smash / Icicle Spear / Rock Blast / Hydro Pump
- **Soporte** · Tentacruel @ Black Sludge · Clear Body · Bold 252 HP / 252 Def · Tera Water · Toxic Spikes / Scald / Rapid Spin / Knock Off

### Lt. Surge (Eléctrico) · legendario: Zapdos · mega: Raichu Y
- **Legendario** · Zapdos @ Heavy-Duty Boots · Static · Timid 252 HP / 252 Spe · Tera Electric · Volt Switch / Hurricane / Heat Wave / Roost
- **Mega rompemuros** · Raichu @ Raichunite Y · (habilidad de la mega) · Timid 252 SpA / 252 Spe · Tera Electric · Nasty Plot / Thunderbolt / Focus Blast / Surf
- **Inmune a Tierra** · Raichu-Alola @ Life Orb · Surge Surfer · Timid 252 SpA / 252 Spe · Tera Electric · Nasty Plot / Thunderbolt / Psyshock / Focus Blast
- **Pivote veloz** · Electrode-Hisui @ Leftovers · Soundproof · Timid 252 SpA / 252 Spe · Tera Grass · Volt Switch / Leaf Storm / Taunt / Thunderbolt
- **Muro especial** · Magneton @ Eviolite · Analytic · Bold 252 HP / 252 Def · Tera Water · Volt Switch / Flash Cannon / Thunder Wave / Protect
- **Volt Absorb** · Jolteon @ Life Orb · Volt Absorb · Timid 252 SpA / 252 Spe · Tera Ice · Thunderbolt / Shadow Ball / Volt Switch / Substitute

### Erika (Planta) · mega: Venusaur
- **Mega muro** · Venusaur @ Venusaurite · Thick Fat · Bold 252 HP / 252 Def · Tera Grass · Giga Drain / Sludge Bomb / Earthquake / Synthesis
- **Sol** · Victreebel @ Heat Rock · Chlorophyll · Modest 252 SpA / 252 Spe · Tera Fire · Sunny Day / Solar Beam / Weather Ball / Sludge Bomb
- **Pivote con Regenerator** · Tangela @ Eviolite · Regenerator · Bold 252 HP / 252 Def · Tera Water · Giga Drain / Knock Off / Sleep Powder / Leech Seed
- **Trick Room** · Exeggutor-Alola @ Sitrus Berry · Harvest · Brave 252 HP / 252 Atk · Tera Fire · Trick Room / Wood Hammer / Draco Meteor / Flamethrower
- **Preparador** · Vileplume @ Black Sludge · Effect Spore · Calm 252 HP / 252 SpD · Tera Steel · Strength Sap / Giga Drain / Sludge Bomb / Sleep Powder
- **Castigador** · Parasect @ Focus Sash · Dry Skin · Adamant 252 Atk / 252 HP · Tera Water · Spore / Leech Life / Knock Off / Seed Bomb

### Koga (Veneno) · legendario: Moltres de Galar · mega: Beedrill
- **Legendario preparador** · Moltres-Galar @ Life Orb · Berserk · Timid 252 SpA / 252 Spe · Tera Poison · Nasty Plot / Fiery Wrath / Hurricane / Protect
- **Mega veloz** · Beedrill @ Beedrillite · (habilidad de la mega) · Jolly 252 Atk / 252 Spe · Tera Poison · Poison Jab / U-turn / Drill Run / Knock Off
- **Levitate** · Weezing-Galar @ Black Sludge · Levitate · Bold 252 HP / 252 Def · Tera Steel · Strange Steam / Will-O-Wisp / Defog / Pain Split
- **Muro especial** · Muk-Alola @ Assault Vest · Poison Touch · Careful 252 HP / 252 SpD · Tera Dark · Knock Off / Poison Jab / Drain Punch / Shadow Sneak
- **Rompemuros** · Nidoking @ Life Orb · Sheer Force · Timid 252 SpA / 252 Spe · Tera Ground · Earth Power / Sludge Wave / Ice Beam / Flamethrower
- **Preparador** · Venomoth @ Heavy-Duty Boots · Tinted Lens · Timid 252 SpA / 252 Spe · Tera Bug · Quiver Dance / Bug Buzz / Sludge Bomb / Sleep Powder

### Sabrina (Psíquico) · legendario: Articuno de Galar · mega: Alakazam
- **Legendario** · Articuno-Galar @ Leftovers · Competitive · Timid 252 SpA / 252 Spe · Tera Psychic · Calm Mind / Freezing Glare / Hurricane / Recover
- **Mega veloz** · Alakazam @ Alakazite · (habilidad de la mega) · Timid 252 SpA / 252 Spe · Tera Psychic · Psychic / Shadow Ball / Focus Blast / Encore
- **Pivote** · Slowbro-Galar @ Assault Vest · Regenerator · Quiet 252 HP / 252 SpA · Tera Poison · Shell Side Arm / Psychic / Fire Blast / Earthquake
- **Pantallas** · Mr. Mime @ Light Clay · Filter · Timid 252 HP / 252 Spe · Tera Fairy · Reflect / Light Screen / Psychic / Dazzling Gleam
- **Castigador** · Starmie @ Life Orb · Analytic · Timid 252 SpA / 252 Spe · Tera Psychic · Psychic / Hydro Pump / Thunderbolt / Recover
- **Soporte** · Hypno @ Leftovers · Insomnia · Calm 252 HP / 252 SpD · Tera Fairy · Psychic / Wish / Protect / Thunder Wave

### Blaine (Fuego) · legendario: Moltres · mega: Charizard Y
- **Legendario** · Moltres @ Heavy-Duty Boots · Flame Body · Bold 252 HP / 252 Def · Tera Fire · Flamethrower / Hurricane / Will-O-Wisp / Roost
- **Mega sol** · Charizard @ Charizardite Y · Drought · Timid 252 SpA / 252 Spe · Tera Fire · Flamethrower / Solar Beam / Focus Blast / Roost
- **Intimidate** · Arcanine-Hisui @ Heavy-Duty Boots · Intimidate · Adamant 252 Atk / 252 Spe · Tera Rock · Flare Blitz / Head Smash / Extreme Speed / Morning Sun
- **Preparador Hada** · Rapidash-Galar @ Life Orb · Pastel Veil · Jolly 252 Atk / 252 Spe · Tera Fairy · Swords Dance / Play Rough / Zen Headbutt / High Horsepower
- **Preparador** · Ninetales @ Heavy-Duty Boots · Flash Fire · Timid 252 SpA / 252 Spe · Tera Fire · Nasty Plot / Flamethrower / Solar Beam / Hypnosis
- **Castigador** · Flareon @ Toxic Orb · Guts · Adamant 252 Atk / 252 Spe · Tera Normal · Flare Blitz / Facade / Superpower / Quick Attack

### Giovanni (Tierra) · legendario: Mewtwo · mega: Kangaskhan
- **Legendario** · Mewtwo @ Life Orb · Unnerve · Timid 252 SpA / 252 Spe · Tera Ground · Nasty Plot / Psystrike / Earth Power / Fire Blast
- **Mega** · Kangaskhan @ Kangaskhanite · Scrappy · Jolly 252 Atk / 252 Spe · Tera Normal · Fake Out / Double-Edge / Earthquake / Sucker Punch
- **Trampas** · Nidoqueen @ Black Sludge · Sheer Force · Bold 252 HP / 252 Def · Tera Ground · Stealth Rock / Earth Power / Sludge Wave / Toxic Spikes
- **Atrapador** · Dugtrio @ Focus Sash · Arena Trap · Jolly 252 Atk / 252 Spe · Tera Ground · Earthquake / Stone Edge / Sucker Punch / Memento
- **Muro con Thick Club** · Marowak @ Thick Club · Rock Head · Adamant 252 HP / 252 Atk · Tera Ground · Earthquake / Stone Edge / Swords Dance / Protect
- **Lightning Rod** · Rhydon @ Eviolite · Lightning Rod · Impish 252 HP / 252 Def · Tera Water · Earthquake / Stone Edge / Megahorn / Swords Dance

### Lorelei (Hielo) · legendario: Articuno · mega: Slowbro
- **Legendario** · Articuno @ Heavy-Duty Boots · Pressure · Timid 252 HP / 252 Spe · Tera Ice · Freeze-Dry / Hurricane / Roost / Substitute
- **Mega muro** · Slowbro @ Slowbronite · (habilidad de la mega) · Bold 252 HP / 252 Def · Tera Water · Scald / Ice Beam / Slack Off / Calm Mind
- **Aurora Veil** · Ninetales-Alola @ Light Clay · Snow Warning · Timid 252 SpA / 252 Spe · Tera Ice · Aurora Veil / Blizzard / Moonblast / Encore
- **Shell Smash** · Cloyster @ Focus Sash · Skill Link · Jolly 252 Atk / 252 Spe · Tera Ice · Shell Smash / Icicle Spear / Rock Blast / Ice Shard
- **Bulky** · Lapras @ Leftovers · Water Absorb · Calm 252 HP / 252 SpD · Tera Ice · Freeze-Dry / Surf / Thunderbolt / Protect
- **Castigador** · Jynx @ Life Orb · Dry Skin · Timid 252 SpA / 252 Spe · Tera Ice · Blizzard / Psychic / Lovely Kiss / Focus Blast

### Bruno (Lucha) · legendario: Zapdos de Galar
- **Legendario** · Zapdos-Galar @ Choice Scarf · Defiant · Jolly 252 Atk / 252 Spe · Tera Fighting · Thunderous Kick / Brave Bird / U-turn / Close Combat
- **No Guard** · Machamp @ Leftovers · No Guard · Adamant 252 HP / 252 Atk · Tera Fighting · Dynamic Punch / Stone Edge / Knock Off / Bullet Punch
- **Castigador** · Hitmonlee @ Life Orb · Reckless · Jolly 252 Atk / 252 Spe · Tera Fighting · High Jump Kick / Knock Off / Mach Punch / Protect
- **Assault Vest** · Hitmonchan @ Assault Vest · Iron Fist · Adamant 252 HP / 252 Atk · Tera Fighting · Drain Punch / Ice Punch / Thunder Punch / Mach Punch
- **Water Absorb** · Poliwrath @ Leftovers · Water Absorb · Adamant 252 HP / 252 Atk · Tera Water · Bulk Up / Liquidation / Close Combat / Substitute
- **Rage Fist** · Primeape @ Leftovers · Defiant · Adamant 252 HP / 252 Atk · Tera Ghost · Bulk Up / Rage Fist / Drain Punch / Protect

### Agatha (Fantasma) · mega: Gengar
- **Mega** · Gengar @ Gengarite · Shadow Tag · Timid 252 SpA / 252 Spe · Tera Ghost · Shadow Ball / Sludge Wave / Focus Blast / Destiny Bond
- **Inmune a Lucha y Normal** · Marowak-Alola @ Thick Club · Cursed Body · Adamant 252 HP / 252 Atk · Tera Fire · Flare Blitz / Poltergeist / Bonemerang / Will-O-Wisp
- **Destiny Bond** · Haunter @ Focus Sash · Levitate · Timid 252 SpA / 252 Spe · Tera Ghost · Shadow Ball / Sludge Bomb / Hypnosis / Destiny Bond
- **Intimidate** · Arbok @ Black Sludge · Intimidate · Jolly 252 HP / 252 Spe · Tera Dark · Gunk Shot / Glare / Sucker Punch / Earthquake
- **Pivote** · Golbat @ Eviolite · Infiltrator · Impish 252 HP / 252 Def · Tera Steel · Brave Bird / Toxic / U-turn / Roost
- **Muro especial** · Muk-Alola @ Assault Vest · Poison Touch · Careful 252 HP / 252 SpD · Tera Ghost · Knock Off / Poison Jab / Drain Punch / Shadow Sneak

### Lance (Dragón) · mega: Dragonite
- **Mega preparador** · Dragonite @ Dragoninite · (habilidad de la mega) · Adamant 252 Atk / 252 Spe · Tera Normal · Dragon Dance / Extreme Speed / Earthquake / Fire Punch
- **Preparador** · Gyarados @ Heavy-Duty Boots · Moxie · Jolly 252 Atk / 252 Spe · Tera Flying · Dragon Dance / Waterfall / Tera Blast / Earthquake
- **Trampas** · Aerodactyl @ Focus Sash · Unnerve · Jolly 252 Atk / 252 Spe · Tera Rock · Stealth Rock / Stone Edge / Earthquake / Taunt
- **Especial** · Charizard @ Heavy-Duty Boots · Solar Power · Timid 252 SpA / 252 Spe · Tera Dragon · Flamethrower / Air Slash / Dragon Pulse / Roost
- **Trick Room** · Exeggutor-Alola @ Sitrus Berry · Harvest · Brave 252 HP / 252 Atk · Tera Fire · Trick Room / Draco Meteor / Wood Hammer / Flamethrower
- **Pivote** · Dragonair @ Eviolite · Marvel Scale · Bold 252 HP / 252 Def · Tera Fairy · Dragon Tail / Thunder Wave / Ice Beam / Extreme Speed

### Blue (Campeón, variado) · legendario: Mew · mega: Pidgeot
- **Legendario** · Mew @ Leftovers · Synchronize · Timid 252 HP / 252 Spe · Tera Steel · Nasty Plot / Psychic / Aura Sphere / Roost
- **Mega** · Pidgeot @ Pidgeotite · No Guard · Timid 252 SpA / 252 Spe · Tera Flying · Hurricane / Heat Wave / U-turn / Roost
- **Rompemuros** · Alakazam @ Focus Sash · Magic Guard · Timid 252 SpA / 252 Spe · Tera Fighting · Psychic / Shadow Ball / Focus Blast / Counter
- **Intimidate** · Arcanine @ Leftovers · Intimidate · Jolly 252 HP / 252 Spe · Tera Normal · Flare Blitz / Extreme Speed / Wild Charge / Morning Sun
- **Shell Smash** · Blastoise @ White Herb · Torrent · Modest 252 SpA / 252 Spe · Tera Water · Shell Smash / Hydro Pump / Ice Beam / Dark Pulse
- **Muro** · Exeggutor @ Sitrus Berry · Harvest · Bold 252 HP / 252 Def · Tera Grass · Giga Drain / Psychic / Leech Seed / Synthesis

---

## 5. Para decidir

1. **El estilo:** bulky offense con castigadores. ¿Te convence?
2. **Los legendarios:** Articuno → Lorelei, Zapdos → Surge, Moltres → Blaine, Articuno-Galar → Sabrina,
   Zapdos-Galar → Bruno, Moltres-Galar → Koga, Mewtwo → Giovanni (el Team Rocket lo creó), Mew → Blue.
   ¿Querés que Blue tenga a Mewtwo, con mega incluida, y Giovanni otro?
3. **Las megas de Leyendas Z-A** (Starmie, Raichu Y, Dragonite): las uso porque ya están en el bot. ¿Van o preferís
   solo las clásicas?
4. **Cualquier set** que quieras cambiar.

Pendiente técnico: antes de cargar los equipos los paso por el motor para confirmar que cada Pokémon puede usar esos
movimientos, habilidades y objetos en el bot. Si alguno no puede, te aviso con la alternativa.
