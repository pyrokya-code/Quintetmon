"""What's new in Quintetmon, for the official Discord's updates channel (posted by updates.py, oldest first).

HOW TO ADD AN ENTRY (every PR with a player-facing change):
- Append a dict at the END of ENTRIES: a new unique "id" (e.g. "2026-12-17-market"), "en" and "es", each
  (title, body). Start the title with an emoji and the date ("Dec 17" / "17 dic"). Body: 1-5 short "• " lines.
- Write for players, vaguely and kindly: what they can now do or will notice. Never exact odds, rates, formulas or
  numbers that are balance internals; never security, anti-cheat, moderation or verification internals; never dev
  panel / dev commands, refactors, tests, tools or hosting; nothing players don't need to know. No "!commands".
- Small fixes nobody would notice need no entry; group a day's changes into one entry when you can.
- The bot posts new entries on its next tick after !reload. Editing a posted entry's text edits its Discord message
  (fine for typos); never change an "id" (it would be posted again). Deleting an entry doesn't delete the message.
- test_updates.py checks ids, both languages and Discord's size limits.
"""

ENTRIES = [
    {
        "id": "welcome",
        "en": ("📰 Quintetmon updates", """
            This channel tells you what's new in the game.
            To kick it off, here is everything that has changed since Quintetmon began, in order. 👇
        """),
        "es": ("📰 Novedades de Quintetmon", """
            En este canal te contamos qué hay de nuevo en el juego.
            Para empezar, acá está todo lo que cambió desde que nació Quintetmon, en orden. 👇
        """),
    },
    {
        "id": "2026-11-15",
        "en": ("🌱 Nov 15 – 17 · The beginning", """
            • Quintetmon starts as a Discord bot: catch, train and battle Pokémon.
            • Ranked battles with ratings, tiers and seasons, plus friendly PvP.
            • Mega Evolution, Terastallization (Stellar too) and Z-Moves.
            • The first world boss, and AI opponents that plan their moves ahead.
            • Team preview and lead choice before the big battles.
        """),
        "es": ("🌱 15 – 17 nov · El comienzo", """
            • Quintetmon nace como bot de Discord: capturá, entrená y combatí con Pokémon.
            • Combates clasificatorios con puntaje, ligas y temporadas, y PvP amistoso.
            • Megaevolución, Teracristalización (también Astral) y Movimientos Z.
            • El primer jefe mundial, y rivales con IA que planean sus jugadas.
            • Vista previa de equipos y elección del primer Pokémon en los combates importantes.
        """),
    },
    {
        "id": "2026-11-18",
        "en": ("📱 Nov 18 – 21 · The Activity arrives", """
            • Quintetmon opens as a Discord Activity: profile, party, Box, Pokédex, battles and trades on one screen.
            • Kanto gyms with badges and rematches.
            • A Showdown-style battle scene, drawn live with turn playback and a full log.
            • Explore by type, and a Training page to shape your Pokémon.
            • Optional DM alerts for legendaries, world bosses and daily rewards.
            • The whole game moves to the Activity: /play is all you need.
        """),
        "es": ("📱 18 – 21 nov · Llega la Actividad", """
            • Quintetmon abre como Actividad de Discord: perfil, equipo, Caja, Pokédex, combates e intercambios en una sola pantalla.
            • Gimnasios de Kanto con medallas y revanchas.
            • Escena de combate estilo Showdown, en vivo, con repetición del turno y registro completo.
            • Explorar por tipo, y una página de Entrenamiento para moldear a tus Pokémon.
            • Avisos opcionales por MD de legendarios, jefes mundiales y recompensas diarias.
            • Todo el juego pasa a la Actividad: con /play alcanza.
        """),
    },
    {
        "id": "2026-11-24",
        "en": ("🎒 Nov 24 · Items, market and raids", """
            • Items now drop from battles by rarity, and players trade them on the new market (Pokémon too).
            • Daily and weekly missions, and a weekly lottery.
            • Raids: teams of four against a Tera boss across several floors, with a global queue.
            • Critical captures.
            • Lots of new battle animations and sounds: faints, ball shakes, stat changes, ability banners, hazards and screens.
            • Almost every single-battle move now works.
        """),
        "es": ("🎒 24 nov · Objetos, mercado e incursiones", """
            • Los objetos ahora caen en los combates según su rareza, y se intercambian en el nuevo mercado (Pokémon también).
            • Misiones diarias y semanales, y una lotería semanal.
            • Incursiones: equipos de cuatro contra un jefe Tera en varios pisos, con cola global.
            • Capturas críticas.
            • Muchas animaciones y sonidos nuevos: debilitados, sacudidas de la Ball, cambios de stats, carteles de habilidad, trampas y pantallas.
            • Funcionan casi todos los movimientos de combate individual.
        """),
    },
    {
        "id": "2026-11-25",
        "en": ("🏆 Nov 25 – 27 · Elite Four and Pokédex", """
            • The Kanto Elite Four and the Champion, with tougher rematch teams.
            • A Pokédex with your seen, caught and shiny records.
            • Daily rewards with streaks.
            • Regional evolutions; Synchronize, Cute Charm, Pickup and friends work outside battle.
            • Trainers' teams hold competitive items.
            • Shiny sparkles in battle, Transform copies the look, and Crowned / Origin forms follow their item.
            • EV totals now match the main games.
        """),
        "es": ("🏆 25 – 27 nov · Alto Mando y Pokédex", """
            • El Alto Mando de Kanto y el Campeón, con equipos de revancha más duros.
            • Una Pokédex con tus registros de vistos, capturados y shiny.
            • Recompensas diarias con rachas.
            • Evoluciones regionales; Sincronía, Gran Encanto, Recogida y compañía funcionan fuera del combate.
            • Los equipos de entrenadores llevan objetos competitivos.
            • Brillos shiny en combate, Transformación copia el aspecto y las formas Suprema / Origen siguen a su objeto.
            • El total de EVs ahora es igual al de los juegos.
        """),
    },
    {
        "id": "2026-11-29",
        "en": ("🤝 Nov 29 – 30 · Friends and favorites", """
            • Friends: requests, who's online, quick challenges, trades, gifts and raid invites.
            • Favorites (♥) and saved teams.
            • Many more Box filters.
            • Move buttons show the real type, power and effectiveness.
            • New Mega Evolutions from Legends Z-A.
            • Raids show every change as it happens, and fainted teammates come back.
            • A new world boss, with a special Greninja for beating it.
        """),
        "es": ("🤝 29 – 30 nov · Amigos y favoritos", """
            • Amigos: solicitudes, quién está jugando, desafíos rápidos, intercambios, regalos e invitaciones a incursiones.
            • Favoritos (♥) y equipos guardados.
            • Muchos más filtros en la Caja.
            • Los botones de movimientos muestran el tipo, la potencia y la efectividad reales.
            • Nuevas Megaevoluciones de Leyendas Z-A.
            • Las incursiones muestran cada cambio en el momento, y los compañeros debilitados vuelven.
            • Un nuevo jefe mundial, con un Greninja especial por vencerlo.
        """),
    },
    {
        "id": "2026-12-01",
        "en": ("🎵 Dec 1 · Sights and sounds", """
            • Gen 5-style sprites for everyone, real Poké Ball pictures, and over a thousand trainer sprites to choose from.
            • Battle music and Pokémon cries, each with its own volume.
            • Info tab: every move, ability and item, with filters.
            • The battle pass: missions, levels, skins and auras.
            • A help assistant that answers questions about the game.
            • Titles to earn, and the countdown to Point Zero.
            • Fairer rules for raid bosses.
        """),
        "es": ("🎵 1 dic · Imagen y sonido", """
            • Sprites estilo Gen 5 para todos, dibujos reales de cada Poké Ball y más de mil sprites de entrenador para elegir.
            • Música de combate y gritos de Pokémon, cada uno con su volumen.
            • Pestaña Info: todos los movimientos, habilidades y objetos, con filtros.
            • El pase de batalla: misiones, niveles, skins y auras.
            • Un asistente que responde preguntas sobre el juego.
            • Títulos para ganar, y la cuenta regresiva al Punto Cero.
            • Reglas más justas para los jefes de incursión.
        """),
    },
    {
        "id": "2026-12-02",
        "en": ("🎨 Dec 2 – 4 · Apps, chat and a new look", """
            • Android and Windows apps, with notifications.
            • Pick your own trainer name.
            • Chat with friends, in battles and in raid groups.
            • All-new menus with themes and a bottom bar, and a battle screen makeover.
            • Breeding, PokeMMO style.
            • Dozens of new titles that unlock by themselves.
            • Catching regular Pokémon is friendlier.
            • Quintetos: one training currency replaces mints, bottle caps and ability items.
        """),
        "es": ("🎨 2 – 4 dic · Apps, chat y un look nuevo", """
            • Apps para Android y Windows, con notificaciones.
            • Elegí tu propio nombre de entrenador.
            • Chat con amigos, en combates y en grupos de incursión.
            • Menús nuevos con temas y barra inferior, y una pantalla de combate renovada.
            • Crianza al estilo PokeMMO.
            • Decenas de títulos nuevos que se desbloquean solos.
            • Capturar Pokémon comunes es más amigable.
            • Quintetos: una sola moneda de entrenamiento reemplaza mentas, chapas y objetos de habilidad.
        """),
    },
    {
        "id": "2026-12-06",
        "en": ("🚀 Dec 6 – 7 · Point Zero", """
            • Point Zero: a fresh start for everyone. The beta's final standings stay in the Hall of Fame, and beta testers got a thank-you gift.
            • Explore by region, by egg group, or everything at once.
            • The Casino opens: roulette, slots, blackjack and Hold'em.
            • Shiny chains on a route, and time played with titles for it.
            • A global chat where you can show off your Pokémon.
            • Battles and raids survive restarts and disconnects.
            • Easier evolving, original trainer in the summary, moves from every game, and short move descriptions.
            • Ranked is players only.
        """),
        "es": ("🚀 6 – 7 dic · Punto Cero", """
            • Punto Cero: un nuevo comienzo para todos. La clasificación final de la beta queda en el Salón de la Fama, y los beta testers recibieron un regalo de agradecimiento.
            • Explorar por región, por grupo huevo o todo junto.
            • Abre el Casino: ruleta, tragamonedas, blackjack y Hold'em.
            • Cadenas shiny en una ruta, y tiempo jugado con sus títulos.
            • Un chat global donde podés mostrar a tus Pokémon.
            • Los combates y las incursiones sobreviven a reinicios y desconexiones.
            • Evolucionar es más fácil, el entrenador original en el resumen, movimientos de todos los juegos y descripciones cortas.
            • Las clasificatorias son solo entre jugadores.
        """),
    },
    {
        "id": "2026-12-08",
        "en": ("🔍 Dec 8 – 10 · Hunts and the feed", """
            • Change your Tera Type for free; Arceus and Silvally pick their type on their page.
            • Hunt a species straight from the Pokédex.
            • AI opponents play fair: they only know what they've seen of your team.
            • A global feed on Home with great catches, lucky hatches and new Champions.
            • Met location and egg groups in summaries, and a full guide on the download page.
            • Egg progress shows while you battle.
            • Auto-release and mass release in the Box.
            • The Pokémon Champions balance patch: moves, abilities and status rules.
            • Elite Four and breeding improvements.
        """),
        "es": ("🔍 8 – 10 dic · Búsquedas y el feed", """
            • Cambiá tu Teratipo gratis; Arceus y Silvally eligen su tipo en su página.
            • Buscá una especie directo desde la Pokédex.
            • Los rivales con IA juegan limpio: solo saben lo que vieron de tu equipo.
            • Un feed global en Inicio con grandes capturas, eclosiones con suerte y nuevos Campeones.
            • Lugar de encuentro y grupos huevo en los resúmenes, y una guía completa en la página de descarga.
            • El progreso de los huevos se ve mientras combatís.
            • Liberación automática y liberación en masa en la Caja.
            • El parche de balance de Pokémon Champions: movimientos, habilidades y reglas de estados.
            • Mejoras en el Alto Mando y en la crianza.
        """),
    },
    {
        "id": "2026-12-11",
        "en": ("🏰 Dec 11 · Guilds", """
            • Guilds: found one or join, chat, donate, level up, shared storage, weekly missions and a weekly boss.
            • Public profiles with a six-Pokémon showcase.
            • Animated sprites in battle, in your party and in the Box.
            • A Showdown-style battle screen: both teams on the field, tooltips and a switch row.
            • Mega and other forms shown in your party and Box.
            • Incubating eggs show what's inside.
        """),
        "es": ("🏰 11 dic · Gremios", """
            • Gremios: fundá uno o sumate, chat, donaciones, niveles, almacén compartido, misiones semanales y un jefe semanal.
            • Perfiles públicos con una vitrina de seis Pokémon.
            • Sprites animados en combate, en tu equipo y en la Caja.
            • Pantalla de combate estilo Showdown: los dos equipos en el campo, fichas de información y una fila de cambios.
            • Las Megas y otras formas se ven en tu equipo y en la Caja.
            • Los huevos en la incubadora muestran lo que traen.
        """),
    },
    {
        "id": "2026-12-12",
        "en": ("⚔️ Dec 12 – 13 · Battle polish and balance", """
            • A big accuracy pass: dozens of moves, abilities and items now work like the main games, and every effect shows the moment it happens.
            • Tooltips show your active Pokémon's stats as they stand.
            • Region Pokédex titles and a new mythical tier of titles.
            • Guild emblems, and leaders can rename their guild.
            • Smarter drops: fewer copies of what you already have.
            • Quick-sell Poké Balls and Great Balls from the bag.
            • Reward Pokémon are now 🎁 gifts.
            • Gyms change region with each battle pass: Johto comes with the Holidays pass.
            • A livelier profile card on Home.
        """),
        "es": ("⚔️ 12 – 13 dic · Pulido y balance de combate", """
            • Una gran revisión: decenas de movimientos, habilidades y objetos funcionan como en los juegos, y cada efecto se ve en el momento exacto.
            • Las fichas muestran los stats actuales de tu Pokémon en combate.
            • Títulos de Pokédex por región y un nuevo nivel mítico de títulos.
            • Emblemas de gremio, y los líderes pueden renombrar su gremio.
            • Drops más inteligentes: menos copias de lo que ya tenés.
            • Venta rápida de Poké Balls y Super Balls desde la mochila.
            • Los Pokémon de recompensa ahora son 🎁 regalos.
            • Los gimnasios cambian de región con cada pase de batalla: Johto llega con el pase de Fiestas.
            • Una tarjeta de perfil más viva en Inicio.
        """),
    },
    {
        "id": "2026-12-15",
        "en": ("📜 Dec 15 – 16 · Requests and the official Discord", """
            • Market requests: ask for an item, or a Pokémon with the traits you want.
            • Hatches go to the Box, raids remember your last pick, and Explore goes straight to the next Pokémon.
            • Reward and drop balancing; species rarity shows in the Pokédex and in wild battles.
            • The official Discord: news posts, live leaderboards, an event calendar, support tickets, verification and a chat linked with the game.
            • A redesigned in-game chat with English and Spanish rooms.
        """),
        "es": ("📜 15 – 16 dic · Pedidos y el Discord oficial", """
            • Pedidos en el mercado: pedí un objeto, o un Pokémon con lo que buscás.
            • Las eclosiones van a la Caja, las incursiones recuerdan tu última elección y Explorar pasa directo al siguiente Pokémon.
            • Balance de recompensas y drops; la rareza de cada especie se ve en la Pokédex y en los combates salvajes.
            • El Discord oficial: noticias, clasificaciones en vivo, calendario de eventos, tickets de soporte, verificación y un chat unido al juego.
            • Un chat del juego renovado, con salas en inglés y en español.
        """),
    },
    {
        "id": "2026-12-16-shiny-chains",
        "en": ("✨ Dec 16 · Longer shiny chains", """
            • Shiny chains on an Explore route now keep improving your odds for much longer: the longer you stay on one route, the better your chances.
        """),
        "es": ("✨ 16 dic · Cadenas shiny más largas", """
            • Las cadenas shiny en una ruta de Explorar ahora siguen mejorando tus chances por mucho más tiempo: cuanto más te quedes en una ruta, mejores probabilidades.
        """),
    },
    {
        "id": "2026-12-17-breed-favorites",
        "en": ("♥ Dec 17 · Breed your favorites", """
            • ♥ favorites can now be picked as breeding parents. The game warns you and asks to confirm before one goes in.
        """),
        "es": ("♥ 17 dic · Criá a tus favoritos", """
            • Ahora podés elegir favoritos ♥ como padres para criar. El juego te avisa y te pide confirmación antes de usar uno.
        """),
    },
    {
        "id": "2026-12-17-showcase-forms",
        "en": ("⭐ Dec 17 · Megas and forms in your showcase", """
            • Your showcase can now show a Pokémon as its Mega, Primal or item form (Crowned Zacian, Origin Giratina, Ogerpon's masks...) just by owning the item: no need to equip it. Mega Rayquaza needs nothing at all.
        """),
        "es": ("⭐ 17 dic · Megas y formas en tus destacados", """
            • Tus destacados ahora pueden mostrar a un Pokémon como su Mega, su forma Primigenia o la forma de su objeto (Zacian Espada Suprema, Giratina Origen, las máscaras de Ogerpon...) con solo tener el objeto: no hace falta equiparlo. Mega-Rayquaza no necesita nada.
        """),
    },
    {
        "id": "2026-12-17-raid-boss-posts",
        "en": ("🛡️ Dec 17 · Raid posts name the boss", """
            • The new raid posts on this server now say which Pokémon is the raid's boss, with its picture and every floor's Pokémon.
        """),
        "es": ("🛡️ 17 dic · Las incursiones dicen su jefe", """
            • Los avisos de incursión nueva en este servidor ahora dicen qué Pokémon es el jefe, con su imagen y el Pokémon de cada piso.
        """),
    },
    {
        "id": "2026-12-17-casino-always-open",
        "en": ("🎰 Dec 17 · The casino takes every bet", """
            • The casino no longer turns bets down when its bank runs low: any bet you can afford is always accepted, at every table.
        """),
        "es": ("🎰 17 dic · El casino acepta todas las apuestas", """
            • El casino ya no rechaza apuestas cuando su banca anda corta: cualquier apuesta que puedas pagar se acepta siempre, en todas las mesas.
        """),
    },
    {
        "id": "2026-12-17-quinteto-roulettes",
        "en": ("💜 Dec 17 · Rarer big Quinteto prizes", """
            • The 5 Quintetos prize is now the jackpot of the daily and vote roulettes: much harder to land than before.
        """),
        "es": ("💜 17 dic · Premios grandes de Quintetos más raros", """
            • El premio de 5 Quintetos ahora es el gran premio de las ruletas diaria y de voto: sale mucho menos que antes.
        """),
    },
    {
        "id": "2026-12-17-bag-search",
        "en": ("🔎 Dec 17 · Search your bag and nicknames", """
            • The bag has a search box: type part of an item's name or what it does to find it in any pocket.
            • The Box search now finds Pokémon by their nickname too, just by typing it.
        """),
        "es": ("🔎 17 dic · Buscá en la mochila y por apodo", """
            • La mochila tiene un buscador: escribí parte del nombre de un objeto o de lo que hace para encontrarlo en cualquier bolsillo.
            • El buscador de la Caja ahora también encuentra Pokémon por su apodo, con solo escribirlo.
        """),
    },
    {
        "id": "2026-12-17-guild-boss-raids",
        "en": ("👹 Dec 17 · Guild boss in the Raids page", """
            • The guild's weekly boss now has its own card on the Raids page: see its bars and fight it from there, even while the regular raid is closed. Guild mates' boss invites show up there at any time too.
        """),
        "es": ("👹 17 dic · El jefe de la guild en Raid", """
            • El jefe semanal de la guild ahora tiene su propia tarjeta en la página de Raid: mirá sus barras y peleale desde ahí, aunque la raid normal esté cerrada. Las invitaciones de tus compañeros al jefe también aparecen ahí en cualquier momento.
        """),
    },
    {
        "id": "2026-12-17-tera-summary",
        "en": ("💎 Dec 17 · Tera Type on the summary", """
            • Change a Pokémon's Tera Type right from its summary, still for free. It's no longer on the Training page.
            • Pokémon that can't Terastallize (holding their Mega Stone or a Z-Crystal) no longer show a Tera Type.
        """),
        "es": ("💎 17 dic · El teratipo en el resumen", """
            • Cambiá el teratipo de un Pokémon directo desde su resumen, sigue siendo gratis. Ya no está en Entrenamiento.
            • Los Pokémon que no pueden teracristalizar (con su megapiedra o un cristal Z) ya no muestran teratipo.
        """),
    },
    {
        "id": "2026-12-17-tidier-layout",
        "en": ("🧹 Dec 17 · Tidier menus on phones", """
            • On phones, every page of a section now fits on screen: the Pokédex, Training, Badges and Poker no longer hide past the right edge.
            • Home shows Play now right under your profile; the download and guide cards moved further down.
            • Raids show the queue and your group first, and the market shows its search and listings before the explanation.
            • Tidier search boxes, Box pages and Training texts.
        """),
        "es": ("🧹 17 dic · Menús más prolijos en el celu", """
            • En el celu, todas las páginas de cada sección entran en pantalla: la Pokédex, Entrenamiento, Medallas y Póker ya no quedan escondidas a la derecha.
            • El Inicio muestra Jugar ahora justo debajo de tu perfil; la descarga y la guía bajaron.
            • Las raids muestran primero la cola y tu grupo, y el mercado muestra la búsqueda y lo que está a la venta antes de la explicación.
            • Buscadores, páginas de la Caja y textos de Entrenamiento más prolijos.
        """),
    },
    {
        "id": "2026-12-17-official-only",
        "en": ("📘 Dec 17 · Official Pokémon only", """
            • The few Pokémon, moves and abilities made just for Quintetmon are gone: everything in the game is now official.
            • The battle pass Pokémon stay as they are.
        """),
        "es": ("📘 17 dic · Solo Pokémon oficiales", """
            • Los pocos Pokémon, movimientos y habilidades hechos solo para Quintetmon se fueron: ahora todo en el juego es oficial.
            • Los Pokémon del pase de batalla siguen igual.
        """),
    },
    {
        "id": "2026-12-17-legend-hunt",
        "en": ("🎯 Dec 17 · Stronger legendary hunts", """
            • Hunting a legendary now pays off much more: when a legendary shows up on a route where it lives, it's far more likely to be the one you hunt.
        """),
        "es": ("🎯 17 dic · Cacerías legendarias más fuertes", """
            • Cazar un legendario ahora rinde mucho más: cuando aparece un legendario en una ruta donde vive, es mucho más probable que sea el que cazás.
        """),
    },
    {
        "id": "2026-12-17-lucky-shinies",
        "en": ("✨ Dec 17 · Shiny titles are for lucky finds", """
            • Shiny titles now only count shinies you found yourself by luck: bought, traded, gifted or passed-down shinies don't count.
            • Progress from those was recounted, and titles earned that way were taken back.
        """),
        "es": ("✨ 17 dic · Los títulos shiny son para la suerte", """
            • Los títulos shiny ahora cuentan solo los shiny que encontraste vos por suerte: los comprados, intercambiados, regalados o heredados no cuentan.
            • El progreso que venía de esos se recontó, y los títulos ganados así se quitaron.
        """),
    },
    {
        "id": "2026-12-17-shiny-odds",
        "en": ("✨ Dec 17 · New shiny odds", """
            • Shiny odds are now 1 in 8192, and 1 in 4096 once you've beaten this season's Champion (it resets when the gym region changes). Beta testers get a small extra boost. Shiny chains are gone.
            • Your current shiny odds show under the Explore routes.
        """),
        "es": ("✨ 17 dic · Nuevas probabilidades shiny", """
            • La probabilidad shiny ahora es 1 en 8192, y 1 en 4096 cuando venciste al Campeón de la temporada (se reinicia cuando cambia la región de los gimnasios). Los beta testers tienen un pequeño extra. Las cadenas shiny ya no existen.
            • Tu probabilidad shiny se ve debajo de las rutas de Explorar.
        """),
    },
    {
        "id": "2026-12-17-no-timed-legendary",
        "en": ("⭐ Dec 17 · No more personal legendary", """
            • The personal legendary that showed up twice a day is gone, along with its alert.
            • Legendaries still appear while exploring, through the weekly mission and hunts, and in raids and bosses.
        """),
        "es": ("⭐ 17 dic · Se va el legendario personal", """
            • El legendario personal que aparecía dos veces por día ya no existe, y su aviso tampoco.
            • Los legendarios siguen apareciendo al explorar, con la misión semanal y la caza, y en raids y jefes.
        """),
    },
    {
        "id": "2026-12-17-guild-boss-tera",
        "en": ("💎 Dec 17 · Tera against the guild boss", """
            • You can now Terastallize in the guild's weekly boss fight, once per attempt. The boss itself still never does.
        """),
        "es": ("💎 17 dic · Tera contra el jefe de la guild", """
            • Ahora podés teracristalizar en el jefe semanal de la guild, una vez por intento. El jefe sigue sin hacerlo.
        """),
    },
    {
        "id": "2026-12-17-raid-invites-chat",
        "en": ("📨 Dec 17 · Raid invitations in the chat", """
            • Raid invitations from a friend now also arrive in your private chat with them, with a Join button.
            • Guild boss invitations show up in the guild chat (and its Discord channel).
            • These messages go away once you join or after a little while if nobody answers. Invitations still show on the Raid screen too.
        """),
        "es": ("📨 17 dic · Invitaciones de raid en el chat", """
            • Las invitaciones a raids de un amigo ahora también llegan a tu chat privado, con un botón para unirte.
            • Las invitaciones al jefe de la guild aparecen en el chat de la guild (y en su canal de Discord).
            • Estos mensajes se borran cuando te unís o al rato si nadie responde. Las invitaciones siguen apareciendo en la pantalla de Raid.
        """),
    },
    {
        "id": "2026-12-17-dex-forms",
        "en": ("📖 Dec 17 · Forms in the Pokédex", """
            • A species' Pokédex page now shows its other forms: Megas, Primal forms, regional forms and more.
            • Tap one to see its picture, types, stats and abilities, and what it needs.
        """),
        "es": ("📖 17 dic · Formas en la Pokédex", """
            • La página de cada especie en la Pokédex ahora muestra sus otras formas: Megas, formas primigenias, formas regionales y más.
            • Tocá una para ver su imagen, tipos, estadísticas y habilidades, y qué necesita.
        """),
    },
    {
        "id": "2026-12-17-mission-boost-like-hunt",
        "en": ("🎯 Dec 17 · Mission lines work like hunts", """
            • Pokémon from your mission lines now show up more the same way a hunt does: when their rarity comes up on a route where they live.
            • It stacks with your hunt, so hunting a mission line makes it even likelier.
            • Each line on the Missions page has a switch to turn its extra encounters off (and back on).
        """),
        "es": ("🎯 17 dic · Las líneas de misión funcionan como las cazas", """
            • Los Pokémon de tus líneas de misión ahora aparecen más igual que con una caza: cuando sale su rareza en una ruta donde viven.
            • Se suma a tu caza, así que cazar una línea de misión la hace todavía más probable.
            • Cada línea en la página de Misiones tiene un interruptor para apagar (y volver a prender) que aparezca más.
        """),
    },
    {
        "id": "2026-12-17-autorelease-abilities",
        "en": ("🔒 Dec 17 · Auto-release keeps one of each ability", """
            • Auto-release now always keeps a catch if you don't have that species with that ability in your party or box.
            • So you keep one of each of a species' abilities, and the log tells you why it was kept.
        """),
        "es": ("🔒 17 dic · La liberación automática guarda una de cada habilidad", """
            • La liberación automática ahora siempre se queda con una captura si no tenés esa especie con esa habilidad en el equipo o la caja.
            • Así guardás uno de cada habilidad de una especie, y el registro te dice por qué se quedó.
        """),
    },
    {
        "id": "2026-12-18-move-after-hazard-faint",
        "en": ("🛠️ Dec 18 · Your move no longer gets skipped", """
            • When the Pokémon coming in fainted to entry hazards (after a switch or a move like Volt Switch), the other side's move was skipped. Now moves like Dragon Dance or Calm Mind still happen, and an attack with nothing left to hit fails as in competitive battles.
        """),
        "es": ("🛠️ 18 dic · Tu movimiento ya no se salta", """
            • Cuando el Pokémon que entraba se debilitaba por las trampas (tras un cambio o un movimiento como Voltiocambio), el movimiento del otro lado se salteaba. Ahora movimientos como Danza Dragón o Paz Mental igual se usan, y un ataque que ya no tiene a quién golpear falla como en los combates competitivos.
        """),
    },
    {
        "id": "2026-12-18-rematch-drops",
        "en": ("🎁 Dec 18 · Better rematch items", """
            • Gym and Elite Four rematches now always drop a rare item or better, with much better odds of the rarest ones.
        """),
        "es": ("🎁 18 dic · Mejores objetos en las revanchas", """
            • Las revanchas de gimnasio y del Alto Mando ahora siempre dan un objeto raro o mejor, con muchas más chances de los más raros.
        """),
    },
    {
        "id": "2026-12-18-multi-hit-total",
        "en": ("⚔️ Dec 18 · Multi-hit totals and HP in tooltips", """
            • Multi-hit moves now show the total damage they dealt at the end, next to how many times they hit.
            • Your Pokémon's tooltip in battle shows how much HP it has left as a percentage too.
        """),
        "es": ("⚔️ 18 dic · Daño total de golpes múltiples y PS en el cuadro de info", """
            • Los movimientos de varios golpes ahora muestran el daño total al final, junto a cuántas veces golpearon.
            • El cuadro de info de tu Pokémon en combate también muestra sus PS en porcentaje.
        """),
    },
    {
        "id": "2026-12-18-hunt-shiny-chain",
        "en": ("✨ Dec 18 · Shiny chains for your hunts", """
            • Every Pokémon of your hunted family that shows up not shiny raises your shiny odds for it, until the shiny comes.
            • Rarer families climb faster, and legendary hunts have a chain too.
            • Changing or stopping a hunt starts its chain over. You can see the chain and your odds under the routes.
            • In battle, a chip on the field shows the chain a hunted Pokémon brought you to and the odds it appeared at.
        """),
        "es": ("✨ 18 dic · Cadenas shiny para tus cazas", """
            • Cada Pokémon de la familia que cazás que aparece sin ser shiny sube tu probabilidad shiny para ella, hasta que sale el shiny.
            • Las familias más raras suben más rápido, y las cazas legendarias también tienen cadena.
            • Cambiar o dejar una caza reinicia su cadena. La cadena y tu probabilidad se ven debajo de las rutas.
            • En combate, un chip en el campo muestra a qué cadena te llevó un Pokémon cazado y con qué probabilidad apareció.
        """),
    },
]
