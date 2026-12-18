// Quintetmon's Discord Activity: the whole game with buttons.
// Profile, party, Storage Box, badges, shop, bag and everything done to a Pokemon (items, box / party moves, battle
// level, nickname, moves, evolving, forms, releasing): every action runs the bot's own command on the server
// (activity_actions.py), so the rules and messages are the commands' own. Battles (wild, exploring on
// repeat, legendaries, boss, gyms): the Activity shows and drives the bot's own battle screens (activity_play.py).
// Versus: challenges, trades and ranked with other players (activity_versus.py). Also: registering and the starter,
// the Pokedex, training (EVs / IVs) and settings.
// Inside Discord it logs in with the Embedded App SDK; on localhost, ?dev=<user id> uses the test login (only when the
// bot runs with WEB_DEV_LOGIN=1).

const TYPE_COLORS = {
  Normal: "#a8a878", Fire: "#f08030", Water: "#6890f0", Electric: "#d8b020", Grass: "#68b848", Ice: "#78c8c8",
  Fighting: "#c03028", Poison: "#a040a0", Ground: "#c8a050", Flying: "#9080e0", Psychic: "#f05888", Bug: "#98a820",
  Rock: "#b8a038", Ghost: "#705898", Dragon: "#7038f8", Dark: "#705848", Steel: "#9898b8", Fairy: "#e898ac",
  Stellar: "#40aadc",
};
const STAT_NAMES = { max_hp: "HP", attack: "Atk", defense: "Def", "special-attack": "SpA", "special-defense": "SpD", speed: "Spe" };
const IV_KEYS = { max_hp: "hp", attack: "attack", defense: "defense", "special-attack": "special-attack",
                  "special-defense": "special-defense", speed: "speed" };

const TEXT = {
  es: {
    nav_casino: "Casino", czLobby: "Salón", czRoulette: "Ruleta", czSlots: "Tragamonedas", czBlackjack: "Blackjack", czPoker: "Póker", cz_poker: "Texas Hold'em", czDoor_roulette: "Europea, un solo cero", czDoor_slots: "Tres rodillos, jackpot ×300", czDoor_blackjack: "6 mazos, blackjack paga 3:2", czDoor_poker: "Hold'em contra la banca", czEdge: "Ventaja de la casa {0}%", czGames: "Partidas", czWagered: "Apostado", czPrizes: "Ganancias", czTitles: "Títulos del casino", czFine: "La casa siempre tiene ventaja: a la larga, el casino gana. Jugá por diversión.", czOddsPoker: "Casino Hold'em con un mazo. Ponés la apuesta inicial y ves tus dos cartas y el flop: te retirás (perdés la inicial) o vas (el doble de la inicial). Salen turn y river y gana la mejor mano de cinco cartas. El crupier califica con par de 4 o mejor: si no califica, la inicial cobra su premio y te devuelven el ir; si califica, la mejor mano gana (premio de la inicial + ir 1:1) y el empate devuelve todo. Jugando perfecto, la casa se queda con ~{0}% de la inicial.", czPayRest: "Escalera o menos", czH_royal_flush: "Escalera real", czH_straight_flush: "Escalera de color", czH_four_kind: "Póker", czH_full_house: "Full", czH_flush: "Color", czH_straight: "Escalera", czH_three_kind: "Trío", czH_two_pair: "Doble par", czH_pair: "Par", czH_high_card: "Carta alta", czNoQualify: "no califica", czBoard: "Mesa", czAnte: "Inicial", czFold: "Retirarse", czCall: "Ir ({0})", czPkHint: "Elegí tu ficha (la apuesta inicial) y repartí.", czPk_fold: "Te retiraste", czPk_win: "¡Ganaste la mano!", czPk_no_qualify: "El crupier no califica: cobrás la inicial", czPk_push: "Empate", czPk_lose: "Gana el crupier", 
    casino: "Casino", czFailed: "No se pudo cargar el casino.", czBank: "Banca del casino", czDebt: "Deuda con el servidor", czRepayAt: "se paga cuando la banca llegue a {0}", czRepaid: "Deuda pagada: el casino se queda con todo lo que gana", cz_roulette: "Ruleta", cz_slots: "Tragamonedas", cz_blackjack: "Blackjack", czChip: "Ficha", czOdds: "Probabilidades", czOddsRoulette: "Ruleta europea, un solo cero (37 casilleros). Número 35:1 · Docena y columna 2:1 · Rojo/negro, par/impar, 1-18/19-36 1:1. El cero le gana a todas las apuestas de afuera: la casa se queda con el {0}%.", czOddsSlots: "Devuelve el {0}% de lo apostado (la casa se queda con el {1}%). Paga por tres iguales en la línea, o dos cerezas.", czOddsBlackjack: "{0} mazos mezclados en cada mano. El crupier pide con 17 blando y mira si tiene blackjack. Blackjack paga 3:2; doblás con las dos primeras cartas (también después de dividir); dividís un par una vez (los ases reciben una carta cada uno y 21 tras dividir paga 1:1). Jugando perfecto, la casa se queda con ~{1}%.", czWon: "Ganaste {0}", czLost: "Perdiste {0}", czBack: "recuperaste tu apuesta", czTotal: "Apostado", czClear: "Borrar", czUndo: "Deshacer", czAgain: "Repetir", czSpin: "Girar", czEven: "Par", czOdd: "Impar", czBet: "Apuesta", czPull: "Tirar", czDealer: "Crupier", czYou: "Vos", czBjHint: "Elegí tu ficha y repartí.", czHit: "Pedir", czStand: "Plantarse", czDouble: "Doblar", czSplit: "Dividir", czHandN: "Mano {0}", czBjS_win: "Gana", czBjS_lose: "Pierde", czBjS_push: "Empate", czBjS_bust: "Se pasó", czBjS_blackjack: "Gana", czDeal: "Repartir", czBj_blackjack: "¡Blackjack!", czBj_win: "¡Ganaste la mano!", czBj_push: "Empate", czBj_lose: "Gana el crupier", czBj_bust: "Te pasaste", 
    brRemove: "Quitar", brfOk: "Solo compatibles", brf31: "Cualquier ×31", brfStats: "Con 31 en:", brfSortIv: "Más 31", breed: "Crianza", brFailed: "No se pudo cargar la crianza.", brRetry: "Reintentar", brSearch: "Buscar por nombre…", brSub: "Dos Pokémon entran, un huevo sale. Los padres se van con el huevo (estilo PokeMMO).", brFree: "Incubadora libre",
    brEggOf: "Huevo de {0}", brReady: "¡Listo para abrir!", brHatchesIn: "Eclosiona en", brBattleTip: "cada combate ganado resta {0} min ({1} si es clasificatorio; Flame Body en el equipo lo duplica)", brBattleTipWarm: "🔥 Flame Body en el equipo: cada combate ganado resta {0} min ({1} si es clasificatorio)", brOpen: "Abrir",
    brPickParent: "Elegir padre", brChange: "Cambiar", brGroup: "Grupo huevo", brTapLock: "tocá uno para asegurarlo",
    brFrom: "de", brSure: "seguro", brBabyIvs: "IVs del bebé", brOutcomes: "resultados posibles y probabilidad",
    brRule: "3 stats vienen tal cual de un padre al azar (los asegurados cuentan) y el resto es el promedio de los dos.",
    brNatureRandomNote: "La naturaleza es al azar: las stats pueden variar ±10%.", brNature: "Mantener naturaleza", brNatureDesc: "El bebé hereda la naturaleza del padre que elijas.",
    brGenderOpt: "Elegir género", brGenderFixed: "Esta especie tiene un solo género.", brGenderDesc: "Elegí si el bebé es macho o hembra.",
    brMale: "Macho", brFemale: "Hembra",
        brAbility: "Habilidad", brBaby: "Bebé", brTotal: "Total", brGone: "{0} y {1} se van para siempre.", brShinySure: "Shiny seguro (padre shiny de la familia)", brGoneDitto: "{0} se va para siempre. Ditto se queda (no se puede criar, así que no se gasta).",
    brBreed: "Criar", brFull: "Las incubadoras están llenas.", brPoor: "No te alcanzan las monedas.", brLeft: "Tenés {0}: te quedan {1}.",
    brPickBoth: "Elegí dos Pokémon compatibles para ver el bebé.", brCompatible: "Compatibles", brTwoDitto: "Dos Ditto no pueden criar.",
    brGenderless: "Un Pokémon sin género solo cría con Ditto.", brSameGender: "Necesitan ser de géneros distintos.", brNoGroup: "No comparten grupo huevo.",
    brBase: "Crianza", brFav: "Favorito: te vamos a preguntar antes de criarlo", brFavWarn: "⚠️ {0} es un favorito ♥. Si lo criás, se va para siempre.", brNone: "No tenés Pokémon que puedan criar.",
    brConfirm: "¿Criar a {0} y {1} por {2} monedas? Los dos se van para siempre.", brConfirmDitto: "¿Criar a {0} con Ditto por {2} monedas? {0} se va para siempre; Ditto se queda.", brHatched: "¡Nació {0}!", brToParty: "Se unió a tu equipo.", brToBox: "Fue a tu caja.",
    profile: "Perfil", party: "Equipo", box: "Caja", shop: "Mercado", mktLast: "Última venta", mktSeller: "Vende", mktLeft: "Quedan", mktEnds: "Termina", mktCancel: "Retirar",
    raid: "Raid", 
    rdNextIn: "Próxima raid en", rdClosesIn: "¡Raid abierta! Cierra en",
    rdClosed: "La raid está cerrada. Cada raid se puede empezar hasta 10 minutos antes de la siguiente: volvé cuando el contador llegue a cero (los grupos que ya empezaron pueden terminarla).", rdNow: "Raid actual", rdLooking: "jugadores buscando raid ahora",
    rdQueue: "Cola global", rdFind: "Elegir Pokémon y buscar grupo", rdFindWith: "Buscar grupo con {0}", rdFindOther: "Elegir otro Pokémon", rdSearching: "Buscando grupo…", rdInQueue: "en la cola",
    rdUnqueue: "Salir de la cola", rdWithFriends: "Con amigos",
    rdQueueHint: "Cuando hay {size} buscando, se arma un grupo y arranca solo. Si en 2 minutos no se juntan, arranca con los que haya y los bots completan.", rdDone: "Ya hiciste esta raid. La próxima abre", rdCreate: "Crear grupo", rdInvites: "Te invitaron",
    rdJoin: "Unirme", rdGroup: "Tu grupo", rdBot: "Bot (completa el lugar vacío)", rdPick: "Elegir mi Pokémon", rdPicked: "Pokémon listo",
    rdNoPick: "falta elegir", rdInvite: "Invitar", rdSearch: "Buscar entrenador…", rdOnlineApp: "Jugando ahora", rdStart: "Empezar raid",
    rdLeave: "Salir del grupo", rdFloor: "Piso", rdFight: "Pelear este piso", rdOut: "fuera de este piso", 
    rdShield: "¡Escudo Tera activo!", rdOrb: "Orbe Tera", rdCheers: "Ánimos", rdCleared: "¡Piso superado!", rdThrow: "Lanzar raid ball",
    rdCaught: "Atrapado", rdEscaped: "Se escapó", rdNextFloor: "Siguiente piso", rdWaitThrows: "Esperando que todos lancen su raid ball…", rdHelper: "Ya hiciste esta raid: venís a ayudar (sin atrapar ni objetos).",
    rdWon: "¡Raid completada!", rdLost: "La raid falló…", rdYourCatches: "Tus capturas", rdYourItems: "Tus ítems", rdRules: "Un Pokémon por jugador, curado en cada piso. Los 4 pelean juntos contra el jefe, que ataca 2 veces por turno; {turns} turnos por piso. Un Pokémon debilitado vuelve curado al segundo turno, pero cada caída cuesta un turno. Teracristalizá cuando quieras, una vez por piso. Contra el escudo, megaevolucionar o llevar un cristal Z cuenta como teracristalizar. {cheers} ánimos por piso.",
    rdWaitLeader: "Esperando que el líder empiece…", 
    rbTurn: "Turno", rbWaitFor: "Esperando a", rbAllIn: "¡Todos eligieron!", rbYouPicked: "Elegiste", rbChange: "Cambiar",
    rbTera: "Teracristalizar", rbWho: "¿A quién?", rbFoe: "Al rival", rbFainted: "Tu Pokémon se debilitó y cuesta un turno: tu equipo sigue peleando,",
    rbAuto: "Si se acaba el tiempo, se elige un movimiento solo.", rbCheerAtk: "¡A por todas!", rbCheerDef: "¡Aguanten!", rbCheerHeal: "¡A curarse!",
    rbYou: "vos", rbThinking: "eligiendo…", rbReady: "listo", rbBackIn: "vuelve en {n} turno(s)", rbMega: "Megaevolucionar", rbTarget: "Objetivo",
    mons: "Pokémon", player: "Jugador",
    missions: "Misiones", msDaily: "Misiones diarias", msWeekly: "Misión semanal", msDailyReward: "Cada una: {coins} monedas, bolas y un ítem. Las dos: otro ítem extra y un día más de racha.", msPerk: "Mientras una misión diaria o semanal de una especie no está completa, esa especie aparece más y es más fácil de atrapar. Además tiene x3 de chance de traer habilidad oculta, incluso después de completarla, hasta que la misión se renueve.",
    msStreak: "Racha diaria", msStreakDays: "días seguidos", msStreakToday: "¡Hoy ya sumaste!", msStreakTodo: "Completá las dos diarias hoy para sumar.", msStreakHint: "Premios extra en los días 3 (más chance de raro), 5 (un raro seguro) y 7 (un épico seguro). Si te salteás un día, vuelve a empezar.",
    msWeeklyReward: "Todo completo: un ticket para el sorteo del sábado y 2 ítems, cada uno épico o legendario.", msResets: "Se renuevan", msLottery: "Sorteo semanal",
    msPool: "Pozo", msDraw: "Sorteo", msTicket: "¡Tenés tu ticket para este sorteo!", msNoTicket: "Todavía no tenés ticket: completá la misión semanal.",
    msHolders: "tickets en juego", msLast: "Último sorteo", msWon: "ganó", msNobody: "Nadie tenía ticket: el pozo se acumuló.", msYouWon: "¡Ganaste vos!",
    msLegendHint: "Aparece explorando:", msDone: "Completada", msBoostOn: "🎯 Aparece más: sí", msBoostOff: "🎯 Aparece más: no", msBoostTip: "Tocá para que esta línea aparezca más (o no) al explorar. La captura más fácil y la habilidad oculta x3 siguen igual.",
    mktPool: "Pozo del sorteo", mktDesc: "Los ítems salen de los combates y se venden entre jugadores. Cada venta paga un {tax}% de impuesto que va al pozo del sorteo semanal. Las publicaciones duran {hours} horas; si nadie compra, el ítem vuelve a tu mochila.",
    mktItems: "Ítems", mktMons: "Pokémon", mktSellMon: "Vender en el mercado", mktView: "Ver", mktMonsEmpty: "No hay Pokémon a la venta todavía. Vendé uno desde su ficha (Equipo o Caja).",
    mktMonNote: "Su objeto vuelve a tu mochila. Si nadie lo compra en 48 horas, vuelve a tu caja.", mktIvs: "IVs",
    mktSearch: "Buscar ítem…", mktAll: "Todos", mktMine: "Mis publicaciones", mktForSale: "En venta", mktEmpty: "No hay nada a la venta todavía. Vendé desde tu Mochila.",
    mktReqs: "Pedidos", mktReqNew: "＋ Nuevo pedido", mktReqMine: "Mis pedidos", mktReqOpen: "Pedidos de otros entrenadores",
    mktReqDesc: "Pedí un ítem o un Pokémon con los IVs, habilidad y naturaleza que quieras, y ofrecé monedas. La recompensa queda reservada al publicar: el que lo entrega cobra (menos el {tax}% de impuesto). Duran {days} días; si nadie cumple, te devolvemos lo que queda. Hasta {max} pedidos abiertos.",
    mktReqEmpty: "No hay pedidos de otros entrenadores todavía.", mktReqBy: "Pide", mktReqReward: "Recompensa", mktReqEach: "c/u",
    mktReqNeeds: "Faltan", mktReqHave: "Tenés", mktReqFits: "Tus Pokémon que cumplen", mktReqDeliver: "Entregar", mktReqItem: "Ítem",
    mktReqItemPick: "Escribí el ítem…", mktReqSpecies: "Pokémon (nombre o número)", mktReqMinIvs: "IVs mínimos (0 = cualquiera)",
    mktReqAll31: "Todos en 31", mktReqClear: "Ninguno", mktReqAny: "Cualquiera", mktReqAbility: "Habilidad", mktReqNature: "Naturaleza",
    mktReqGender: "Género", mktReqShiny: "Shiny", mktReqRewardEach: "Recompensa por unidad (monedas)", mktReqRewardMon: "Recompensa (monedas)",
    mktReqPost: "Publicar pedido", mktReqHeld: "Se reservan", mktReqNoFit: "No tenés ningún Pokémon que cumpla con este pedido.",
    mktReqPickMon: "Elegí cuál entregar (su objeto se queda en tu mochila):", mktReqParty: "Equipo", mktReqBox: "Caja",
    mktReqNoSpecies: "No encontré ese Pokémon.", mktReqFilled: "entregados", mktMale: "Macho", mktFemale: "Hembra",
    mktQuick: "Vender a la tienda", mktEach: "c/u",
    mktSell: "Vender", mktQty: "Cantidad", mktPrice: "Precio por unidad (monedas)", mktList: "Publicar", mktYouGet: "Recibís", mktTax: "impuesto", bag: "Mochila", badges: "Medallas", loading: "Cargando…",
    openInDiscord: "Abrí Quintetmon desde Discord: botón de Actividades (el cohete) en un canal o MD.",
    signInTitle: "Iniciá sesión para jugar", signInHint: "Con Discord usás la misma cuenta que en el bot. Con Google podés jugar sin Discord.",
    signInDiscord: "Entrar con Discord", signInGoogle: "Entrar con Google", signInErr: "No se pudo iniciar sesión. Probá de nuevo.",
    signInLink: "Esa cuenta de Google ya está vinculada a otro entrenador.", linkGoogle: "Vincular Google",
    linkGoogleDesc: "Para entrar con Google a esta misma cuenta, desde cualquier dispositivo.", googleLinked: "Google vinculado ✓", logout: "Cerrar sesión",
    loginFailed: "No se pudo iniciar sesión con Discord. Cerrá y volvé a abrir la actividad.",
    versus: "Ranked", vsRanked: "Ranked", vsRankedDesc: "Cola global: rivales de todos lados con puntaje parecido. Nivel 100, sin especies repetidas.",
    fr: "Amigos", friends: "Amigos", frGift: "Regalar", frGiftTo: "Regalar a", frGiftSearch: "Buscar en la caja (nombre, tipo...)", frGiftNote: "El objeto que lleve vuelve a tu mochila. No podés regalar tu último Pokémon del equipo.", frGiftAsk: "¿Regalar", frAddTitle: "Agregar amigos", frRecord: "Desafíos", dailyClaim: "Reclamar", frGiftNone: "No hay Pokémon en la caja con eso.", frSuggested: "Quizás los conocés", frSuggestedDesc: "Juegan en un servidor de Discord donde jugás vos.", frEmpty: "Todavía no tenés amigos. Agregalos desde quienes están en esta Actividad o buscándolos por nombre abajo.", frEmptyApp: "Todavía no tenés amigos. Buscalos por su nombre de entrenador abajo.", frAdd: "+ Amigo", frAccept: "Aceptar", frDecline: "Rechazar", frCancel: "Cancelar", frRemove: "Quitar", frRemoveAsk: "¿Quitar de tus amigos a", frIncoming: "Solicitudes", frOutgoing: "Enviadas", frOnline: "En línea", frRaid: "En una raid", frBusy: "En combate / intercambio", frOffline: "Desconectado", frSeen: "visto", frFriendsInvite: "Amigos", vsSearch: "Buscar rival", vsFarDescApp: "Le llega un aviso (MD o notificación) y tiene 10 minutos para abrir Quintetmon y aceptar.", vsFarHint: "Nombre del entrenador", vsSent: "Invitación enviada por MD.", vsSentApp: "Invitación enviada.", vsFind: "Buscar", vsNone: "No hay ningún entrenador con ese nombre.", vsHere: "En esta Actividad", vsHereEmpty: "No hay nadie más acá. Invitá a alguien a la Actividad para jugar juntos.",
    vsChallenge: "Desafiar", vsTrade: "Intercambiar", vsInviteChallenge: "te desafía a un combate",
    vsInviteTrade: "quiere intercambiar con vos", vsSee: "Ver", vsBattleOn: "¡Tu combate empezó!", vsOffer: "Ofrecer Pokémon",
    vsOfferTitle: "¿Qué Pokémon ofrecés?", 
    dex: "Pokédex", dexHint: "Nombre o número (p. ej. pikachu o 25)", dexSearch: "Buscar", dexNotFound: "No encontré ese Pokémon.",
    dexCaught: "Ya lo atrapaste", dexNew: "Todavía no lo atrapaste", dexAllRegions: "Todas las regiones", dexAllTypes: "Todos los tipos",
    dexAll: "Todos", dexOnlyCaught: "Atrapados", dexOnlySeen: "Vistos (sin atrapar)", dexMissing: "Sin atrapar", dexUnseen: "Nunca vistos",
    dexAnyKind: "Cualquier clase", dexLegends: "Legendarios y singulares", dexNoLegends: "Sin legendarios", dexBack: "Volver a la Pokédex",
    assistant: "Ayuda", asHello: "¡Hola! Soy el asistente de Quintetmon. Preguntame cómo funciona cualquier cosa del bot: capturas, raids, el pase, objetos, movimientos…",
    asPlaceholder: "Escribí tu pregunta…", asSend: "Enviar", asReset: "Nueva charla", asLeft: "preguntas hoy", asThinking: "Pensando…",
    asOff: "El asistente no está disponible por ahora.", asNote: "Es una IA: puede equivocarse. Solo conoce el juego y tus propios datos.",
    donate: "Donar", donateText: "Quintetmon es gratis. Si querés ayudar con el costo del host y una IA más potente, podés donar por PayPal. ¡Gracias! 💙",
    resetIn: "Punto cero en", resetWhat: "· Ese momento se reinicia todo el progreso de todos (quedan amigos y ajustes).",
    pass: "Pase", passPreview: "Vista previa: todo lo que ganes en el pase (nivel, recompensas, auras, títulos) se reinicia en el punto cero ({when}) y el pase empieza de nuevo.", passLevel: "Nivel", passSeason: "Temporada", passEnds: "Termina", passDaily: "Misiones diarias del pase",
    passWeekly: "Misiones semanales del pase", passRewards: "Recompensas", passClaim: "Reclamar", passClaimed: "Reclamado",
    passSoon: "La próxima temporada empieza", passNone: "No hay temporada de pase por ahora.",
    passHint: "Las misiones del pase se cumplen jugando: capturas, combates, raids, jefe mundial, gimnasios y el daily. Lo que no reclames antes del final de la temporada se pierde.",
    passRenew: "Se renuevan", shinyOdds: "Probabilidad shiny: <b>1/{0}</b>", aura: "Aura", auraNone: "Sin aura", auraApply: "Usar esta aura", auraHint: "Elegí una para verla arriba antes de usarla.", traceBox: "Trace:", incubLine: "Huevos en la incubadora:", incubReady: "¡listo para abrir!", incubWins: "faltan {0} victorias", incubWin1: "falta 1 victoria", incubPer: "cada victoria o captura resta {0} min", incubChip: "Huevos", incubChipReady: "listo", incubChipWins: "{0} vict.", huntBtn: "Cazar", huntStop: "Dejar de cazar", huntDesc: "Cazala junto con su familia: al explorar, cuando sale la rareza de su familia en una ruta donde viven, tiene más chance de ser una de ellas. Cada una que aparece sin ser shiny sube su probabilidad shiny, hasta que sale el shiny. Podés cazar una normal y una legendaria a la vez.", huntOn: "La estás cazando: ella y su familia aparecen más en las rutas donde viven.", huntStarted: "Ahora cazás a {0}.", huntStopped: "Dejaste de cazar.", huntChain: "✨ Cadena shiny: <b>{0}</b> · 1/{1}", chainChip: "Cadena {0} · 1/{1}", chainChipShiny: "¡Shiny tras una cadena de {0}!", chainTip: "Tu cadena shiny de caza y la probabilidad con la que apareció este", huntLineLegend: "Cazando al legendario {0}: sale más cuando toca la rareza legendaria en una ruta donde vive.", huntLine: "Cazando a {0} y su familia: salen más cuando toca su rareza en una ruta donde viven.", passBound: "Regalo: no se puede criar, intercambiar, regalar, vender ni liberar.", giftTag: "Regalo", typePick: "Tipo", typePickHint: "Su tabla / disco viene incluido: no es un objeto, no se puede quitar ni robar. Normal deja que lleve cualquier objeto.", auraLocked: "🔒 Solo vista previa: se gana en el pase de batalla.", auraNames: { yerba: "Yerba mate", papeles: "Papelitos celeste y blanco", xmas: "Adornos navideños", fireworks: "Fuegos artificiales de Año Nuevo" },
    titleLabel: "Título", titleWearing: "Lo estás usando", titleOwned: "Tuyo: tocá para usarlo", titleNew: "¡Nuevo título!", tier_common: "Común", tier_rare: "Raro", tier_epic: "Épico", tier_legendary: "Legendario", tier_mythical: "Mítico", tcat_mythical: "Hazañas míticas", tcat_battle: "Combate", tcat_collection: "Colección", tcat_economy: "Economía", tcat_social: "Social", tcat_breeding: "Crianza", tcat_casino: "Casino", tcat_time: "Tiempo jugado", tcat_special: "Especiales", titleNone: "Sin título", trainerName: "Tu nombre de entrenador", trainerNameHint: "3 a 20 caracteres",
    appUpdate: "Nueva versión de la app", appUpdateDesc: "Hay una versión nueva de Quintetmon para Android. Descargala e instalala encima de esta: no perdés nada.", appUpdateGo: "Descargar",
    renameBtn: "Cambiar nombre", renameDesc: "Podés cambiar tu nombre una vez cada 30 días.", renameWait: "Vas a poder cambiarlo de nuevo", renameSave: "Guardar", askYes: "Sí", askNo: "No",
    info: "Info", infoMoves: "Movimientos", infoAbilities: "Habilidades", infoItems: "Objetos",
    infoAllGroups: "Todos los objetos", infoAllRarities: "Toda rareza",
    infoGroups: { battle: "Combate", type: "Potenciadores de tipo", berry: "Bayas", field: "Clima y campo", legend: "De legendarios", mega: "Megapiedras", z: "Cristales Z" }, infoSearch: "Buscar nombre o efecto…",
    infoAllTypes: "Todos los tipos", infoAllCats: "Todas las clases", infoAnyFlag: "Cualquier rasgo", infoAllOrigins: "Oficiales y custom",
    infoCustom: "Solo custom", infoOfficial: "Solo oficiales", infoSort: "Ordenar", infoName: "Nombre", infoPower: "Potencia",
    infoAcc: "Precisión", infoPP: "PP", infoPrio: "Prioridad", infoShown: "Mostrando", infoMax: "máx.", infoMore: "Ver más",
    infoWhoMove: "¿Quién lo aprende?", infoWhoAbility: "¿Quién la tiene?", infoWhoNone: "Ningún Pokémon.",
    infoNoZ: "Sin movimientos Z", infoNoPast: "Sin retirados", infoPastTag: "retirado", infoZTag: "Z", infoCustomTag: "custom",
    infoFlags: { contact: "Contacto", punch: "Puño", bite: "Mordida", slicing: "Corte", bullet: "Bala", pulse: "Pulso",
                 wind: "Viento", powder: "Polvo", dance: "Danza", heal: "Curación" },
    dexUnseenInfo: "Todavía no lo viste.", dexSeenInfo: "Lo viste, pero no lo atrapaste: atrapalo para ver sus datos.",
    dexCaughtN: "Atrapados", dexSeenN: "Vistos", dexShown: "mostrando", dexSort: "Orden", dexSortNum: "Número", dexSortName: "Nombre",
    baseStats: "Estadísticas base", abilities: "Habilidades", hiddenAb: "Oculta", captureRate: "Captura",
    growth: "Crecimiento", legendaryTag: "Legendario", dexRarity: "Rareza",
    dexTiers: { common: "Común", uncommon: "Poco común", rare: "Raro", very_rare: "Muy raro", legendary: "Legendario" }, customAb: "Habilidad propia del bot",
    welcome: "¡Bienvenido a Quintetmon!", welcomeDesc: "Registrate como entrenador y elegí tu primer Pokémon para empezar.",
    registerBtn: "Registrarme", pickStarter: "Elegí tu Pokémon inicial", pickStarterDesc: "Empieza en nivel 5. ¡Elegí bien!",
    starterConfirm: "¿Empezar con", choose: "Elegir",
    evolve: "Evolucionar", evolveInto: "¿En qué quieres que evolucione?", evoAt: "Evoluciona en {name} al nivel {lv}.", evoGender: "Evoluciona en {name} solo si es {g}.", evoAtGender: "Evoluciona en {name} al nivel {lv} si es {g}.", evoReady: "¡Ya puede evolucionar en {name}! Tocá ✨ Evolucionar.", noticeRestart: "🔄 Quintetmon se está actualizando: en unos segundos vuelve solo.", noticeUpdated: "✨ Quintetmon se actualizó.", battleWaiting: "⚔️ Tenés un combate en curso.", releaseBtn: "Liberar", releaseConfirm: "¿Liberar a", releaseWarn: "No se puede deshacer.",
    rareWarn: "¡Es shiny o legendario!", form: "Forma", changeForm: "Cambiar",
    manageMoves: "Cambiar movimientos", movesOf: "Movimientos de", current: "Actuales", learnable: "Puede aprender",
    all: "Todos", physical: "Físico", special: "Especial", status: "Estado", filterMoves: "Filtrar…", effPowHint: "Poder real en este Pokémon: con su habilidad, su objeto y el STAB",
    learnConfirm: "¿Aprender", forgetWhich: "¿Qué movimiento olvida para aprender", noMoves: "No hay movimientos para mostrar.",
    lvShort: "Nv.", settings: "Ajustes", expShare: "Repartir experiencia (Exp. Share)",
    expShareDesc: "El resto del equipo gana la misma EXP en cada victoria.", on: "Activado", off: "Desactivado",
    language: "Idioma", langAuto: "Automático (el de Discord)", langAutoApp: "Automático", ranking: "Clasificatoria", season: "Temporada",
    rating: "Puntaje", peak: "Máximo", position: "Puesto", notPlaced: "Sin jugar esta temporada", top10: "Top 10",
    noRanked: "Nadie jugó ranked esta temporada todavía.", 
    coins: "Monedas", rank: "Ranked", record: "Récord", species: "Especies",
    wildCap: "Salvajes hasta Nv.", emptyParty: "Tu equipo está vacío.", emptyBox: "Tu caja está vacía.",
    bfTitle: "Filtros", soundTitle: "Sonido", soundDesc: "Cada uno por separado (se guarda en este dispositivo). El botón 🔊 del combate silencia todo junto.", soundFx: "Efectos de sonido (golpes, bolas, clics…)", soundCries: "Gritos de los Pokémon", soundVol: "Volumen", musicOn: "Música de combate", musicDesc: "La música oficial que usa Pokémon Showdown.", musicGen: "Música al explorar", musicAuto: "La de la generación del Pokémon salvaje", musicVol: "Volumen de la música", avatarPick: "Elegí tu entrenador", avatarSearch: "Buscar (cynthia, ash, rocket, gym...)", avatarMore: "Ver más", avatarCount: "entrenadores", avatarHint: "Tocá la imagen para elegir tu entrenador (se ve en combates y para tus amigos).", tmTitle: "Equipos guardados", tmEmpty: "Todavía no guardaste ninguno.", tmName: "Nombre (ej: raid, ranked)", tmSave: "Guardar este equipo", tmLoad: "Cargar", tmDelAsk: "¿Borrar el equipo", tmGone: "Ya no es tuyo", tmHint: "Guarda tu equipo actual con su orden y los objetos que llevan (hasta {n}). Al cargar uno, los demás van a la caja y cada uno recupera su objeto (de la mochila o de otro Pokémon tuyo).", favOn: "Marcar como favorito (no se puede liberar, vender ni regalar)", favOff: "Quitar de favoritos", favAdded: "♥ Favorito: no se puede liberar, vender ni regalar.", favRemoved: "Ya no es favorito.", effNone: "No le afecta", effBlocked: "Lo bloquea", effSuper: "Súper eficaz", effWeak: "Poco eficaz", bg_tera: "Teralitos", bg_battle: "Combate", bg_type: "Tipo", bg_field: "Clima / campo", bg_legend: "Legendarios", bg_other: "Otros", bfName: "Nombre, apodo o especie", bfAbility: "Habilidad", bfMove: "Puede aprender el movimiento", bfNature: "Naturaleza", bfHA: "Habilidad oculta", bfFavs: "Favoritos ♥", bfGift: "Regalos 🎁", bfBaby: "Bebés (Pichu, Magby…)", bfHeld: "Objeto equipado", bfOnly: "Solo esos", bfExclude: "Excluirlos", bfEgg: "Grupo huevo", bfRegion: "Región", bfGender: "Género", bfPerfect: "IVs perfectos (31)", bfIvTotal: "Total de IVs mínimo (máx. 186)", bfStatIv: "IV de cada stat", bfLevel: "Nivel", bfLegend: "Legendario", bfSort: "Orden", bfSlot: "Espacio de caja", bfSortLevel: "Nivel", bfSortIv: "Total de IVs", bfSortName: "Nombre", bfSortRecent: "Más recientes", bfApply: "Aplicar", bfClear: "Limpiar", bfAny: "Cualquiera", noMatch: "Ningún Pokémon coincide.", search: "Filtrar: nombre o apodo, #25, shiny, !legendario, habilidad:levitate, aprende:earthquake, huevo:campo, región:kanto, 6iv, atk:0, nv>=50, orden:nivel…",
    page: "Página", of: "de", prev: "Anterior", next: "Siguiente", level: "Nv.", battleAt: "combate a Nv.",
    dexGender: "Género", dexGenderless: "Sin género", dexLine: "Línea evolutiva", dexForms: "Formas", dexFormItem: "Necesita: {0}", dexFormMove: "Necesita conocer {0}", dexWhere: "Dónde encontrarlo (Explorar)", dexNowhere: "No aparece en ninguna ruta de Explorar.", eggGroupLabel: "Grupo huevo", seeNormal: "Ver forma normal", seeMega: "Ver Mega", ability: "Habilidad", item: "Objeto", pfSee: "Ver perfil", pfMissing: "No se encontró ese perfil.", pfCatches: "Capturas", pfHatched: "Huevos", pfTitles: "Títulos", pfPass: "Nivel de pase", pfShowcase: "Pokémon destacados", pfShowEmpty: "Todavía no eligió Pokémon para mostrar.", pfShowEmptyMe: "Todavía no elegiste Pokémon para mostrar: hacelo en tu Perfil.", pfLatest: "Últimos logros", pfNoFeed: "Sin logros recientes.", pfShowHint: "Elegí hasta 6 Pokémon para que todos los vean en tu perfil.", pfSeeMine: "Ver mi perfil público", pfAlready: "Ese Pokémon ya está en tus destacados.", pfLook: "Forma", pfLookTitle: "¿Cómo se muestra?", pfLookPlain: "Como está", pfLookNone: "Para mostrar su Mega o su forma necesitás el objeto (alcanza con tenerlo en la mochila, no hace falta equiparlo).", nature: "Naturaleza", natNeutral: "neutra", tera: "Teratipo", friendship: "Amistad", otLabel: "Entrenador original", metLabel: "Conocido en",
    none: "Ninguno", stats: "Estadísticas", moves: "Movimientos", won: "Conseguida", missing: "Pendiente",
    leader: "Líder", eliteFour: "Alto Mando", champion: "Campeón", mixedType: "Variado", party_short: "Equipo", box_short: "Caja", ivs: "IV", evs: "EV", slot: "Espacio",
    daily: "Recompensa diaria", dailyNext: "Próxima", vote: "Votar en top.gg", claimVote: "Reclamar voto",
    voteTitle: "Voto en top.gg", voteDays: "días", voteBest: "mejor", voteNextBonus: "Próximo premio: día",
    voteLegend: "pack de 2 tiradas", voteEpic: "1 tirada",
    voteHint: "Votá cada 12 h y girá la ruleta de entrenamiento. Votá todos los días para no perder la racha.",
    roulette: "Ruleta de entrenamiento", dailyPack: "{n} tiradas épicas/legendarias",
    dailyHint: "Reclamá todos los días (antes de 48 h) para no perder la racha: cada 3 días 1 tirada de la ruleta del voto, cada 7 días 2.", rouletteSpin: "Tirada", rouletteDone: "¡Listo!", roulettePack: "Pack de racha",
    buy: "Comprar", owned: "Tenés", emptyBag: "Tu mochila está vacía.", bagSearch: "Buscar en la mochila (nombre o efecto)", bagNoMatch: "Ningún objeto coincide.", equip: "Equipar", unequip: "Quitar objeto",
    use: "Usar", pickMon: "¿En qué Pokémon?", cancel: "Cancelar", save: "Guardar",
    actions: "Acciones", toBox: "Mandar a la caja", toParty: "Al equipo", swapWith: "Cambiar por…",
    moveUp: "Subir", moveDown: "Bajar", battleLevel: "Nivel de combate", nickname: "Apodo", reset: "Quitar",
    holdHint: "Elegí un objeto de tu mochila", feedOwner: "De {0}", cboxFull: "Ver todo", feedTitle_: "Logros de todos", feedEmpty: "Todavía nada: los legendarios y shiny atrapados, los nuevos Campeones y los títulos épicos aparecen acá.", feedCatch: "{0} atrapó a {1}", feedShiny: "{0} atrapó un {1} shiny", feedHatch: "A {0} le nació un {1} shiny", feedChampion: "{0} venció al Alto Mando y es Campeón", feedRematch: "{0} volvió a vencer al Alto Mando", feedTitle: "{0} consiguió el título {1}", holdNone: "Ningún objeto coincide.", noHoldable: "No tenés objetos para equipar.", busy: "Estás en un combate o intercambio.",
    fight: "Combatir",
    tipMaybe: "Puede ser:", tipNoItem: "Ninguno", tipUnknown: "Sin revelar", tipSpeedNote: "(sin objetos ni habilidad)", tipNext: "Próximo turno", tipAcc: "Precisión", tipEva: "Evasión", tipNoMoves: "No usó movimientos todavía.",
    bAbility: "Habilidad", bItem: "Objeto", bYours: "Tu equipo", swForced: "¡Elegí tu próximo Pokémon!", pvLead: "Elegí tu Pokémon inicial", pvWait: "Esperando al rival…", pvOrder: "Tocá tus Pokémon en orden: el 1º sale primero y Zoroark se disfraza del último", pvReset: "Reiniciar", pvStart: "¡Empezar!", bRival: "Rival", catPhys: "Físico", catSpec: "Especial", catStat: "Estado", mvBase: "Base", mvPow: "Pot.", mvNoFx: "Sin efecto adicional.", mvTipQ: "Qué hace este movimiento", mvPrec: "Precisión", mvRange: "Depende de lo que no se sabe del rival", bMaybe: "Posibles",
    gdWhyMission: "misión semanal", gdWhyBoss: "jefe semanal", gdWhyOther: "otro", gdLogMission: "Misión cumplida: {0}. {1} miembros que ayudaron reciben {2} <i class='coin-i'></i> y {3} Quintetos",
    gdLogBoss: "Ataque al jefe: {0} de daño ({1} de la guild)", gdLogBossReward: "Jefe de la semana: puesto {0}. {3} miembros que pelearon reciben {1} <i class='coin-i'></i> y {2} Quintetos",
    gdM_catch: "Atrapar Pokémon", gdM_wild_win: "Ganar combates salvajes", gdM_trainer_win: "Vencer entrenadores", gdM_raid_fought: "Hacer raids",
    gdM_hatch: "Abrir huevos", gdM_boss_damage: "Daño al jefe", gdM_donate: "Donar monedas",
    gdMissions: "Misiones semanales", gdMsMine: "Tu aporte: {0}", gdMsReward: "Cada misión cumplida: +{0} XP para la guild y {1} <i class='coin-i'></i> + {2} Quintetos para cada miembro que ayudó.",
    gdBoss: "Jefe de la guild", gdBossDmg: "Daño de la guild esta semana: {0}", gdBossRank: "puesto {0}",
    gdBossHint: "Un intento por día: solo (con bots) o con hasta 3 compañeros de la guild, {0} turnos. Podés teracristalizar una vez por intento (el jefe no); el jefe mueve dos veces por turno y cada barra que pierde lo hace más fuerte. Un golpe fuerte puede sacarle varias barras.",
    gdBossTried: "Ya peleaste hoy", gdBossTriedShort: "ya peleó", gdBossFight: "Pelear", gdBossRewards: "Premios", gdBossRanking: "Ranking de la semana",
    gdBossRewardsHint: "El lunes se paga la semana: cobra cada miembro que haya peleado contra el jefe, según el puesto de su guild por daño total.",
    gdBossOthers: "Del 4° para abajo", gdBossOver: "¡Intento terminado!", gdBossDealt: "Daño hecho: {0}",
    nav_guild: "Guild", guild: "Guild", gdWeeklySoon: "Las misiones semanales y el jefe de la guild arrancan en", gdWeeklyWhat: "El lunes a las 00:00 (hora de Argentina) se activan solos, y desde ahí se renuevan cada lunes.", gdWeekEnds: "Semana {0} de la guild: termina en {1}", gdStorage: "Almacén", gdStorageHint: "Cualquier miembro guarda y saca; todo queda en el registro. Los objetos repetidos ocupan un solo lugar.", gdItems: "Objetos", gdMons: "Pokémon", gdTake: "Sacar", gdPut: "Guardar", gdTakeMon: "Sacar a mi caja", gdPutItem: "Guardar objeto", gdPutMon: "Guardar Pokémon", gdPutBy: "de {0}", gdEmptyItems: "No hay objetos guardados.", gdEmptyMons: "No hay Pokémon guardados.", gdNoBagItems: "No tenés objetos que se puedan guardar.", gdLogPutItem: "{0} guardó {1} × {2}", gdLogTakeItem: "{0} sacó {1} × {2}", gdLogPutMon: "{0} guardó {1}", gdLogTakeMon: "{0} sacó {1}", gdTitle: "Guilds", gdWhat: "Una guild es un grupo de entrenadores con su propio chat y almacén. Crece con las donaciones, las misiones semanales y el jefe semanal.", gdWait: "Saliste de una guild hace poco: podés unirte a otra en {0} h.", gdMyRequests: "Tus solicitudes", gdCancel: "Cancelar", gdFind: "Buscar una guild", gdSearch: "Nombre o etiqueta…", gdFound: "Fundar una guild", gdFoundCost: "Cuesta {0} monedas. Vas a ser su líder.", gdName: "Nombre (3 a 24)", gdTagHint: "Etiqueta (2 a 4, ej. QTM)", gdFoundBtn: "Fundar ({0} <i class='coin-i'></i>)", gdLevel: "Nivel", gdOpen: "abierta", gdClosed: "con solicitud", gdAsked: "Pedida", gdFull: "Llena", gdJoin: "Unirme", gdAsk: "Pedir unirme", gdNone: "No hay guilds con ese nombre.", gdMembersShort: "miembros", gdMax: "nivel máximo", gdChat: "Chat de la guild", gdSettings: "Ajustes", gdDonate: "Donar", gdDonateHint: "Podés donar hasta {0} monedas por día. Cada 1.000 monedas dan {1} XP a la guild.", gdDonatedToday: "Hoy donaste {0} / {1}.", gdDonatedAll: "Ya donaste todo lo de hoy. ¡Gracias!", gdRequests: "Solicitudes", gdAccept: "Aceptar", gdMembers: "Miembros", gdLog: "Registro", gdLeave: "Salir de la guild", gdLeaveAsk: "¿Salir de la guild? Vas a tener que esperar 24 h para unirte a otra.", gdCloseAsk: "Sos el único miembro: la guild se va a cerrar para siempre. ¿Seguro?", gdLeader: "Líder", gdOfficer: "Oficial", gdMember: "Miembro", gdMakeOfficer: "Hacer oficial", gdMakeMember: "Quitar oficial", gdMakeLeader: "Pasarle el liderazgo", gdKick: "Expulsar", gdKickAsk: "¿Expulsar a {0}?", gdLeaderAsk: "¿Pasarle el liderazgo a {0}? Vos quedás como oficial.", gdOpenDesc: "Abierta: cualquiera entra sin pedir", gdEmblem: "Emblema", gdLogoUp: "Cambiar imagen", gdLogoPick: "Elegir imagen", gdLogoHint: "Una imagen de tu dispositivo: después la ubicás y la acercás en el cuadrado (queda de 128×128). Se puede cambiar después.", cropTitle: "Ubicá el emblema", cropHint: "Arrastrala para moverla; acercá o alejá con la barra, la rueda del mouse o dos dedos.", cropUse: "Usar", cropCancel: "Cancelar", gdLogoBad: "Ese archivo no es una imagen.", gdLogLogo: "{0} cambió la imagen de la guild", gdLogRename: "{0} le cambió el nombre a la guild: {1}", gdNameTag: "Nombre y etiqueta", gdRenameSave: "Guardar nombre", gdJoining: "Ingreso", gdEditT: "Cambiar nombre e imagen", gdLogFound: "{0} fundó la guild", gdLogJoin: "{0} se unió", gdLogLeave: "{0} se fue", gdLogKick: "{1} expulsó a {0}", gdLogDonate: "{0} donó {1} monedas (+{2} XP)", gdLogRole: "{0} ahora es {1}", gdLogXp: "+{0} XP ({1})", chatGuild: "Guild", 
    nav_home: "Inicio", dlTitle: "Descargá Quintetmon", dlDesc: "App para Android y Windows, con notificaciones", dlGo: "Descargar", dlHide: "Ocultar", vfTitle: "Verificarte en Discord", vfDesc: "Vinculá tu cuenta para ver el servidor oficial", vfDone: "Verificado en Discord", vfDoneAs: "Como {n}. Tocá para usar otra cuenta de Discord", vfHint: "En el servidor oficial de Discord, solo los jugadores verificados ven los canales. Tocá Mostrar código y escribilo en el canal de verificación como un mensaje normal. Tu apodo allá pasa a ser tu nombre de entrenador.", vfShow: "Mostrar código", vfAgain: "Mostrar otro código", vfCopy: "Copiar", vfCopied: "Código copiado", vfOpen: "Abrir el canal", vfLeft: "Vence en {n} s", vfExpired: "El código venció. Mostrá otro.", vfSuccess: "¡Listo! Ya estás verificado en Discord.", vfErr: "No se pudo crear el código.", tkTitle: "Contactar al equipo", tkDesc: "Reportá un error, hacé una pregunta o mandá una idea", tkHint: "Le llega al equipo en el Discord oficial. Contá todo lo que puedas.",
    tkPlaceholder: "¿Qué pasó? ¿Qué estabas haciendo?", tkSend: "Enviar", tkSent: "¡Ticket #{n} enviado! El equipo lo va a ver en Discord.",
    tk_bug: "🐞 Error", tk_question: "❓ Pregunta", tk_report: "🚩 Reportar a un jugador", tk_idea: "💡 Idea", tk_other: "📝 Otro",
    tkErr_closed: "Los tickets no están abiertos ahora.", tkErr_short: "Escribí un poco más (al menos 10 letras).",
    tkErr_limit: "Ya mandaste 3 tickets hoy: probá mañana.", tkErr_category: "Elegí un tipo.", tkErr_net: "No se pudo enviar, probá de nuevo.",
    helpTitle: "Guía y ayuda", helpDesc: "Funciones, IVs / EVs, stats y cómo criar un Pokémon perfecto", nav_team: "Pokémon", nav_play: "Combatir", nav_market: "Mercado", nav_goals: "Misiones", nav_more: "Más", speciesShort: "especies", coinsWord: "Monedas",
    playNow: "Jugar ahora", hallTitle: "Salón de la Fama · Beta", hallBoards: "Clasificaciones", hallCurrent: "Actual", hallLive: "En vivo: el top 10 de esta temporada, se actualiza mientras jugás.", hallEmpty: "Todavía no hay nadie acá.", hallDesc: "Así terminó la beta, antes del punto cero. Queda para siempre.", hallRanked: "Ranked", hallDex: "Pokédex", hallCoins: "Monedas", hallPass: "Pase", hallSpecies: "especies", hallLevel: "Nv.", playedLabel: "jugadas", playedHint: "Tu tiempo en el juego (cuenta mientras jugás de verdad, no con la pestaña olvidada abierta).", tileExplore: "Tipos, regiones y grupos huevo", tileRaid: "En equipo de 4", tileRanked: "Subí de rango", tileMissions: "Diarias y semanales",
    themeTitle: "Tema", th_aurora: "Aurora", th_sakura: "Sakura Noche", th_neon: "Neón Arcade", th_forest: "Bosque Dorado",
    training: "Entrenamiento",
    trainMon: "Pokémon", evTotal: "EVs totales", iv: "IV", ev: "EV", lowerEvs: "Editar EVs",
    lowerAllEvs: "Quitar todos los EVs", 
    lowerEvsTitle: "EVs de", lowerEvsHint: "Nuevo valor", lowerEvsAllConfirm: "¿Quitar todos los EVs de",
    bfNone31: "0 (ninguno en 31)", arBtn: "Liberación automática", arOn: "Activada", arDesc: "Al atrapar un Pokémon salvaje, si cumple <b>todas</b> las condiciones marcadas se libera solo, sin preguntarte.", arSafe: "Nunca se liberan: shiny, legendarios, míticos, paradoja, ultraentes ni el primero que atrapes de cada especie. Además siempre te quedás con uno de cada especie y habilidad que no tengas en el equipo o la caja.", ar0iv: "Ningún IV en 31 (0×31)", arNoha: "Sin habilidad oculta", arDup: "Ya tengo uno de esa especie en el equipo o la caja", arQuery: "Filtro extra (como el buscador de la caja)", arSave: "Guardar", mrBtn: "Liberar varios", mrHint: "Tocá los Pokémon para elegirlos. Los favoritos ♥, los regalos 🎁 y los de un equipo guardado no se pueden elegir.", mrCount: "{0} elegidos", mrPage: "Toda la página", mrAll: "Todos los filtrados ({0})", mrNone: "Ninguno", mrGo: "Liberar {0}", mrExit: "Salir", mrAsk: "¿Liberar {0} Pokémon?", mrWarn: "No se puede deshacer. Los objetos que lleven vuelven a tu mochila.", mrRare: "Incluye {0} shiny o legendarios.", yes: "Sí", apply: "Aplicar", unholdAll: "Quitar objetos", unholdAllConfirm: "¿Quitar los objetos de toda la caja?",
    unholdAllHint: "Los objetos equipados de tus Pokémon guardados vuelven a la mochila. El equipo no se toca.", lowerTitle: "Entrenamiento", lowerDesc: "Subir IVs, cambiar naturaleza, habilidad o género cuesta Quintetos; bajar un IV es gratis. Los EVs son gratis: se suben y bajan acá (máximo 252 por estadística y 508 en total); los combates no dan EVs.",
    statNames: { hp: "PS", attack: "Ataque", defense: "Defensa", "special-attack": "At. Esp.", "special-defense": "Def. Esp.", speed: "Velocidad" },
    msWeeklyShort: "semanal", msDailyShort: "diaria", huntLoot: "Objetos de esta exploración", huntBattled: "Pokémon combatidos", huntLegends: "Legendarios encontrados", explore: "Explorar", exploreDesc: "Salvajes de todos lados, o de un tipo, una región o un grupo huevo, uno tras otro hasta que huyas.", explore_all: "Todo", explore_type: "Tipo", explore_region: "Región", explore_egg: "Grupo huevo",
    hunting: "Explorando: al terminar viene otro. Huye para terminar.", nextOne: "Buscando otro Pokémon…", stop: "Parar", legendary: "Tu legendario",
    boss: "Jefe mundial", bossDesc: "Siempre hay uno: un intento por día (cambia a las 00:00 UTC).", gyms: "Gimnasios", gymsDesc: "Medallas y revanchas diarias. Por la medalla, tus Pokémon pelean como máximo al nivel del líder. Solo Pokémon de {0} (#{1}-{2} y sus formas), de los dos lados. La región cambia con cada pase de batalla.", bdgRegion: "Región de esta temporada: {0}", bdgHistory: "Medallas de temporadas anteriores", bdgHistoryHint: "Se guardan para siempre. Lo que dan las medallas (nivel de los salvajes, raros más seguidos) cuenta solo con las de la región actual.",
    lead: "Inicial", leadAuto: "El primero del equipo", start: "Empezar", back: "Volver", 
    battleLog: "Registro del combate", battleStart: "Inicio", turn: "Turno", skip: "Tocá para saltar", sound: "Sonido",
    dev: "Dev", devPlayer: "Jugador", devPlayerHint: "Nombre o ID (vacío = vos)", devBackup: "Copia de la base de datos", devBackupDesc: "Hace una copia ahora, la guarda en la PC (backups/) y abre un link privado para descargarla (vale 24 h). Sin el límite de 10 MB de Discord.", devBackupGo: "Descargar copia", devBackupReady: "Copia lista", devBackupFail: "No se pudo hacer la copia.", 
    qtEdit: "Entrenar (Quintetos)", qtTeraFree: "Gratis", qtTeraFixed: "no se puede cambiar", qtDittoIvs: "Los IVs de Ditto no se cambian: se queda al criar.", qtPrices: "Precios: {iv} por punto de IV subido · naturaleza {nat} (neutras, Lax y Gentle gratis) · habilidad {ab} · habilidad oculta {ha} · género {g}", qtMax: "Todo a 31", qtHidden: "oculta", qtNoAbility: "Su habilidad no se puede cambiar.", qtGender: "Género", qtMale: "Macho", qtFemale: "Hembra", qtCost: "Cuesta", qtHave: "Tienes", qtApply: "Aplicar",
    alerts: "Alertas por MD", alertsDesc: "Te avisamos por mensaje privado de Discord. Todas vienen apagadas.",
    alertsPush: "Notificaciones", alertsPushDesc: "Te llegan como notificación a este celular. Todas vienen apagadas.", alertsPushDescPC: "Te llegan como notificaciones de Windows mientras la app está abierta o en la bandeja (al lado del reloj). Todas vienen apagadas.", deskUpdate: "Nueva versión de la app de Windows", deskUpdateDesc: "Ahora avisa con notificaciones de Windows (legendarios, jefe, raids, amigos...). Bajá el instalador y abrilo: se instala encima de la que tenés.",
    alert_boss: "Cuando aparece el jefe mundial del día", alert_daily: "Cuando tu recompensa diaria está lista", alert_rematch: "Cuando una revancha de gimnasio está lista", alert_raid: "Cuando abre una raid (cada {h} horas)", alert_friends: "Cuando un amigo se conecta (como mucho cada 3 h por amigo)",
    rematchReady: "Revancha lista", rematchesReady: "revanchas listas", rematchNext: "Revancha",
    chat: "Chat", chatBattle: "Combate", chatRaid: "Raid", chatFriends: "Amigos", chatGlobal: "Global", chatLangTip: "Sala del chat global: inglés o español", chatShare: "Mostrar un Pokémon", chatShareGo: "Mostrar en el chat",
    chatShareDesc: "Va al mensaje como su nombre, donde estaba el cursor: todos los del chat lo tocan y lo ven tal como está ahora (no se lo das).", chatMaxMons: "Hasta {n} Pokémon por mensaje.", chatTapInfo: "Tocá para ver todo", chatSharedBy: "Lo mostró {0}.",
    chatDelete: "Borrar", chatDeleteAsk: "¿Borrar este mensaje del chat global?", chatPick: "Elegí un amigo para chatear.",
    chatNoFriends: "Agregá amigos en la pestaña Amigos para chatear con ellos.", chatEmpty: "Todavía no hay mensajes. ¡Saludá!",
    chatSay: "Escribí un mensaje…", chatSend: "Enviar", chatGone: "Este chat se cerró.",
    chatNew: "Mensajes nuevos", chatToday: "Hoy", chatYesterday: "Ayer", chatGlobalDesc: "Todos los entrenadores + el Discord oficial", chatAddFriend: "Agregar como amigo",
    chatDm: "Mensaje privado", chatReqSent: "Solicitud enviada", chatIsFriend: "Son amigos", chatYou: "Sos vos", chatNotTrainer: "Bot del juego",
    chatMuteBtn: "Silenciar", chatHidden: "{n} mensaje(s) oculto(s)", chatUnmuteBtn: "Volver a mostrar sus mensajes",
    chatViaDiscord: "Escrito en el Discord oficial", chatMute: "¿Silenciar a {n}? No vas a ver sus mensajes (en este dispositivo).", chatUnmute: "¿Volver a mostrar los mensajes de {n}?",
    
    chatRaidTip: "Los bots leen el chat: pediles lo que necesites («Ace, pegale con lo más fuerte», «alguien cure a Gold», «Rex, animá»).",
    qc_raid_invite: "📨 ¡Te invitó a su grupo de raid!", qc_guild_invite: "📨 ¡Invitó a {0} a pelear contra el jefe de la guild!", chatJoin: "Unirme", qc_hi: "¡Hola!", qc_gl: "¡Suerte!", qc_gg: "¡Buena partida!", qc_wp: "¡Bien jugado!", qc_nice: "¡Buena jugada!", qc_wow: "¡Wow!",
    qc_oops: "¡Ups!", qc_thanks: "¡Gracias!", qc_sorry: "¡Perdón!", qc_go: "¡Vamos!",
  },
  en: {
    nav_casino: "Casino", czLobby: "Lobby", czRoulette: "Roulette", czSlots: "Slots", czBlackjack: "Blackjack", czPoker: "Poker", cz_poker: "Texas Hold'em", czDoor_roulette: "European, one zero", czDoor_slots: "Three reels, ×300 jackpot", czDoor_blackjack: "6 decks, blackjack pays 3:2", czDoor_poker: "Hold'em against the house", czEdge: "House edge {0}%", czGames: "Games", czWagered: "Wagered", czPrizes: "Winnings", czTitles: "Casino titles", czFine: "The house always has the edge: in the long run, the casino wins. Play for fun.", czOddsPoker: "Casino Hold'em with one deck. Place the ante and see your two cards and the flop: fold (lose the ante) or call (twice the ante). The turn and river come and the best five-card hand wins. The dealer qualifies with a pair of 4s or better: if not, the ante gets its prize and the call comes back; if it does, the better hand wins (ante prize + call 1:1) and a tie gives everything back. With perfect play the house keeps ~{0}% of the ante.", czPayRest: "Straight or less", czH_royal_flush: "Royal flush", czH_straight_flush: "Straight flush", czH_four_kind: "Four of a kind", czH_full_house: "Full house", czH_flush: "Flush", czH_straight: "Straight", czH_three_kind: "Three of a kind", czH_two_pair: "Two pair", czH_pair: "Pair", czH_high_card: "High card", czNoQualify: "doesn't qualify", czBoard: "Board", czAnte: "Ante", czFold: "Fold", czCall: "Call ({0})", czPkHint: "Pick your chip (the ante) and deal.", czPk_fold: "You folded", czPk_win: "You win the hand!", czPk_no_qualify: "The dealer doesn't qualify: your ante is paid", czPk_push: "Push", czPk_lose: "Dealer wins", 
    casino: "Casino", czFailed: "Couldn't load the casino.", czBank: "Casino bank", czDebt: "Debt to the server", czRepayAt: "repaid when the bank reaches {0}", czRepaid: "Debt repaid: the casino keeps everything it makes", cz_roulette: "Roulette", cz_slots: "Slots", cz_blackjack: "Blackjack", czChip: "Chip", czOdds: "Odds", czOddsRoulette: "European roulette, one zero (37 pockets). Number 35:1 · Dozen and column 2:1 · Red/black, even/odd, 1-18/19-36 1:1. The zero beats every outside bet: the house keeps {0}%.", czOddsSlots: "Pays back {0}% of what's bet (the house keeps {1}%). Three of a kind on the line pays, or two cherries.", czOddsBlackjack: "{0} decks shuffled every hand. The dealer hits soft 17 and peeks for blackjack. Blackjack pays 3:2; double on your first two cards (after a split too); split a pair once (split aces get one card each, and 21 after a split pays 1:1). With perfect play the house keeps ~{1}%.", czWon: "You won {0}", czLost: "You lost {0}", czBack: "your bet back", czTotal: "Bet", czClear: "Clear", czUndo: "Undo", czAgain: "Repeat", czSpin: "Spin", czEven: "Even", czOdd: "Odd", czBet: "Bet", czPull: "Pull", czDealer: "Dealer", czYou: "You", czBjHint: "Pick your chip and deal.", czHit: "Hit", czStand: "Stand", czDouble: "Double", czSplit: "Split", czHandN: "Hand {0}", czBjS_win: "Win", czBjS_lose: "Lose", czBjS_push: "Push", czBjS_bust: "Bust", czBjS_blackjack: "Win", czDeal: "Deal", czBj_blackjack: "Blackjack!", czBj_win: "You win the hand!", czBj_push: "Push", czBj_lose: "Dealer wins", czBj_bust: "Bust", 
    brRemove: "Remove", brfOk: "Compatible only", brf31: "Any ×31", brfStats: "With 31 in:", brfSortIv: "Most 31s", breed: "Breeding", brFailed: "Couldn't load breeding.", brRetry: "Try again", brSearch: "Search by name…", brSub: "Two Pokémon in, one egg out. The parents leave with the egg (PokeMMO style).", brFree: "Free incubator",
    brEggOf: "{0} egg", brReady: "Ready to open!", brHatchesIn: "Hatches in", brBattleTip: "each battle won takes {0} min off ({1} if ranked; Flame Body in the party doubles it)", brBattleTipWarm: "🔥 Flame Body in the party: each battle won takes {0} min off ({1} if ranked)", brOpen: "Open",
    brPickParent: "Pick a parent", brChange: "Change", brGroup: "Egg group", brTapLock: "tap one to lock it",
    brFrom: "from", brSure: "sure", brBabyIvs: "Baby's IVs", brOutcomes: "possible outcomes and odds",
    brRule: "3 stats come unchanged from a random parent (locks count) and the rest are the average of both.",
    brNatureRandomNote: "The nature is random: stats can vary ±10%.", brNature: "Keep nature", brNatureDesc: "The baby gets the nature of the parent you pick.",
    brGenderOpt: "Choose gender", brGenderFixed: "This species has only one gender.", brGenderDesc: "Pick whether the baby is male or female.",
    brMale: "Male", brFemale: "Female",
    brAbility: "Ability",
    brBaby: "Baby", brTotal: "Total", brGone: "{0} and {1} leave forever.", brShinySure: "Shiny for sure (a shiny parent of its family)", brGoneDitto: "{0} leaves forever. Ditto stays (it can't be bred, so it isn't used up).",
    brBreed: "Breed", brFull: "The incubators are full.", brPoor: "You don't have enough coins.", brLeft: "You have {0}: {1} left after.",
    brPickBoth: "Pick two compatible Pokémon to see the baby.", brCompatible: "Compatible", brTwoDitto: "Two Ditto can't breed.",
    brGenderless: "A genderless Pokémon only breeds with Ditto.", brSameGender: "They need different genders.", brNoGroup: "They share no egg group.",
    brBase: "Breeding", brFav: "Favorite: you'll be asked before breeding it", brFavWarn: "⚠️ {0} is a ♥ favorite. If you breed it, it's gone forever.", brNone: "You have no Pokémon that can breed.",
    brConfirm: "Breed {0} and {1} for {2} coins? Both leave forever.", brConfirmDitto: "Breed {0} with Ditto for {2} coins? {0} leaves forever; Ditto stays.", brHatched: "{0} hatched!", brToParty: "It joined your party.", brToBox: "It went to your box.",
    profile: "Profile", party: "Party", box: "Box", shop: "Market", mktLast: "Last sale", mktSeller: "Seller", mktLeft: "Left", mktEnds: "Ends", mktCancel: "Take down",
    raid: "Raid", 
    rdNextIn: "Next raid in", rdClosesIn: "Raid open! Closes in",
    rdClosed: "The raid is closed. Each raid can be started until 10 minutes before the next one: come back when the countdown hits zero (groups already fighting can finish it).", rdNow: "Current raid", rdLooking: "players looking for a raid now",
    rdQueue: "Global queue", rdFind: "Pick a Pokémon and find a group", rdFindWith: "Find a group with {0}", rdFindOther: "Pick another Pokémon", rdSearching: "Looking for a group…", rdInQueue: "in the queue",
    rdUnqueue: "Leave the queue", rdWithFriends: "With friends",
    rdQueueHint: "When {size} are looking, a group forms and starts by itself. If they don't gather within 2 minutes, it starts with whoever is there and bots fill in.", rdDone: "You already did this raid. The next one opens", rdCreate: "Create group", rdInvites: "You were invited",
    rdJoin: "Join", rdGroup: "Your group", rdBot: "Bot (fills the empty seat)", rdPick: "Pick my Pokémon", rdPicked: "Pokémon ready",
    rdNoPick: "not picked yet", rdInvite: "Invite", rdSearch: "Search trainer…", rdOnlineApp: "Playing now", rdStart: "Start raid",
    rdLeave: "Leave group", rdFloor: "Floor", rdFight: "Fight this floor", rdOut: "out of this floor", 
    rdShield: "Tera shield up!", rdOrb: "Tera Orb", rdCheers: "Cheers", rdCleared: "Floor cleared!", rdThrow: "Throw raid ball",
    rdCaught: "Caught", rdEscaped: "Broke free", rdNextFloor: "Next floor", rdWaitThrows: "Waiting for everyone to throw their raid ball…", rdHelper: "You already did this raid: you're here to help (no catches or items).",
    rdWon: "Raid complete!", rdLost: "The raid failed…", rdYourCatches: "Your catches", rdYourItems: "Your items", rdRules: "One Pokémon each, healed every floor. All 4 fight the boss together, and it attacks twice per turn; {turns} turns per floor. A fainted Pokémon comes back healed two turns later, but each faint costs a turn. Terastallize whenever you want, once per floor. Against the shield, Mega Evolving or holding a Z-Crystal counts as Terastallizing. {cheers} cheers per floor.",
    rdWaitLeader: "Waiting for the leader to start…", 
    rbTurn: "Turn", rbWaitFor: "Waiting for", rbAllIn: "Everyone picked!", rbYouPicked: "You picked", rbChange: "Change",
    rbTera: "Terastallize", rbWho: "Who?", rbFoe: "The foe", rbFainted: "Your Pokémon fainted, costing a turn: your team fights on,",
    rbAuto: "If time runs out, a move is picked for you.", rbCheerAtk: "Go all-out!", rbCheerDef: "Hang tough!", rbCheerHeal: "Heal up!",
    rbYou: "you", rbThinking: "choosing…", rbReady: "ready", rbBackIn: "back in {n} turn(s)", rbMega: "Mega Evolve", rbTarget: "Target",
    mons: "Pokémon", player: "Player",
    missions: "Missions", msDaily: "Daily missions", msWeekly: "Weekly mission", msDailyReward: "Each: {coins} coins, balls and an item. Both: one more item and one more day of streak.", msPerk: "While a daily or weekly mission for a species is unfinished, that species shows up more and is easier to catch. It also has 3x the odds of having its Hidden Ability, even after you finish it, until the mission is replaced.",
    msStreak: "Daily streak", msStreakDays: "days in a row", msStreakToday: "Today already counts!", msStreakTodo: "Finish both dailies today to keep it going.", msStreakHint: "Extra rewards on days 3 (better odds of a rare), 5 (a rare for sure) and 7 (an epic for sure). Miss a day and it starts over.",
    msWeeklyReward: "All of it: a ticket for Saturday's draw and 2 items, each epic or legendary.", msResets: "Renew", msLottery: "Weekly lottery",
    msPool: "Pool", msDraw: "Draw", msTicket: "You have your ticket for this draw!", msNoTicket: "No ticket yet: complete the weekly mission.",
    msHolders: "tickets in play", msLast: "Last draw", msWon: "won", msNobody: "Nobody had a ticket: the pool carried over.", msYouWon: "You won!",
    msLegendHint: "Shows up exploring:", msDone: "Done", msBoostOn: "🎯 Shows up more: on", msBoostOff: "🎯 Shows up more: off", msBoostTip: "Tap to make this line show up more (or not) while exploring. The easier catch and x3 Hidden Ability stay the same.",
    mktPool: "Lottery pool", mktDesc: "Items drop in battles and players sell them to each other. Every sale pays a {tax}% tax that goes to the weekly lottery pool. Listings last {hours} hours; if nobody buys, the item goes back to your bag.",
    mktItems: "Items", mktMons: "Pokémon", mktSellMon: "Sell on the market", mktView: "View", mktMonsEmpty: "No Pokémon for sale yet. Sell one from its page (Party or Box).",
    mktMonNote: "Its held item goes back to your bag. If nobody buys it within 48 hours, it comes back to your box.", mktIvs: "IVs",
    mktSearch: "Search item…", mktAll: "All", mktMine: "My listings", mktForSale: "For sale", mktEmpty: "Nothing for sale yet. Sell from your Bag.",
    mktReqs: "Requests", mktReqNew: "＋ New request", mktReqMine: "My requests", mktReqOpen: "Other trainers' requests",
    mktReqDesc: "Ask for an item or a Pokémon with the IVs, ability and nature you want, and offer coins. The reward is held when you post: whoever delivers gets it (minus the {tax}% tax). Requests last {days} days; if nobody fills one, what's left comes back to you. Up to {max} open requests.",
    mktReqEmpty: "No requests from other trainers yet.", mktReqBy: "Asked by", mktReqReward: "Reward", mktReqEach: "each",
    mktReqNeeds: "Still needed", mktReqHave: "You have", mktReqFits: "Your Pokémon that fit", mktReqDeliver: "Deliver", mktReqItem: "Item",
    mktReqItemPick: "Type the item…", mktReqSpecies: "Pokémon (name or number)", mktReqMinIvs: "Minimum IVs (0 = any)",
    mktReqAll31: "All 31", mktReqClear: "None", mktReqAny: "Any", mktReqAbility: "Ability", mktReqNature: "Nature",
    mktReqGender: "Gender", mktReqShiny: "Shiny", mktReqRewardEach: "Reward per unit (coins)", mktReqRewardMon: "Reward (coins)",
    mktReqPost: "Post request", mktReqHeld: "Held", mktReqNoFit: "None of your Pokémon fits this request.",
    mktReqPickMon: "Pick which one to deliver (its held item stays in your bag):", mktReqParty: "Party", mktReqBox: "Box",
    mktReqNoSpecies: "Couldn't find that Pokémon.", mktReqFilled: "delivered", mktMale: "Male", mktFemale: "Female",
    mktQuick: "Sell to the shop", mktEach: "each",
    mktSell: "Sell", mktQty: "Quantity", mktPrice: "Price each (coins)", mktList: "List it", mktYouGet: "You get", mktTax: "tax", bag: "Bag", badges: "Badges", loading: "Loading…",
    openInDiscord: "Open Quintetmon from Discord: the Activities button (the rocket) in a channel or DM.",
    signInTitle: "Sign in to play", signInHint: "With Discord you use the same account as in the bot. With Google you can play without Discord.",
    signInDiscord: "Sign in with Discord", signInGoogle: "Sign in with Google", signInErr: "Couldn't sign in. Try again.",
    signInLink: "That Google account is already linked to another trainer.", linkGoogle: "Link Google",
    linkGoogleDesc: "To sign in with Google to this same account, from any device.", googleLinked: "Google linked ✓", logout: "Log out",
    loginFailed: "Could not log in with Discord. Close the activity and open it again.",
    versus: "Ranked", vsRanked: "Ranked", vsRankedDesc: "Global queue: opponents from everywhere with a similar rating. Level 100, no repeated species.",
    fr: "Friends", friends: "Friends", frGift: "Gift", frGiftTo: "Gift to", frGiftSearch: "Search the box (name, type...)", frGiftNote: "Its held item goes back to your bag. You can't give away your last party Pokémon.", frGiftAsk: "Give", frAddTitle: "Add friends", frRecord: "Challenges", dailyClaim: "Claim", frGiftNone: "No Pokémon in the box match.", frSuggested: "People you may know", frSuggestedDesc: "They play in a Discord server you play in.", frEmpty: "No friends yet. Add them from the search below or from who's in this Activity.", frEmptyApp: "No friends yet. Find them by trainer name below.", frAdd: "+ Friend", frAccept: "Accept", frDecline: "Decline", frCancel: "Cancel", frRemove: "Remove", frRemoveAsk: "Remove from your friends:", frIncoming: "Requests", frOutgoing: "Sent", frOnline: "Online", frRaid: "In a raid", frBusy: "In a battle / trade", frOffline: "Offline", frSeen: "seen", frFriendsInvite: "Friends", vsSearch: "Find an opponent", vsFarDescApp: "They get a notice (DM or notification) and have 10 minutes to open Quintetmon and accept.", vsFarHint: "Trainer name", vsSent: "Invitation sent by DM.", vsSentApp: "Invitation sent.", vsFind: "Search", vsNone: "No trainer with that name.", vsHere: "In this Activity", vsHereEmpty: "Nobody else is here. Invite someone to the Activity to play together.",
    vsChallenge: "Challenge", vsTrade: "Trade", vsInviteChallenge: "challenges you to a battle",
    vsInviteTrade: "wants to trade with you", vsSee: "Open", vsBattleOn: "Your battle started!", vsOffer: "Offer a Pokémon",
    vsOfferTitle: "Which Pokémon do you offer?", 
    dex: "Pokédex", dexHint: "Name or number (e.g. pikachu or 25)", dexSearch: "Search", dexNotFound: "I couldn't find that Pokémon.",
    dexCaught: "Already caught", dexNew: "Not caught yet", dexAllRegions: "All regions", dexAllTypes: "All types",
    dexAll: "All", dexOnlyCaught: "Caught", dexOnlySeen: "Seen (not caught)", dexMissing: "Not caught", dexUnseen: "Never seen",
    dexAnyKind: "Any kind", dexLegends: "Legendary & Mythical", dexNoLegends: "No legendaries", dexBack: "Back to the Pokédex",
    assistant: "Help", asHello: "Hi! I'm Quintetmon's assistant. Ask me how anything in the bot works: catching, raids, the pass, items, moves…",
    asPlaceholder: "Type your question…", asSend: "Send", asReset: "New chat", asLeft: "questions today", asThinking: "Thinking…",
    asOff: "The assistant isn't available right now.", asNote: "It's an AI: it can make mistakes. It only knows the game and your own data.",
    donate: "Donate", donateText: "Quintetmon is free. If you'd like to help pay for the host and a stronger AI, you can donate through PayPal. Thank you! 💙",
    resetIn: "Point zero in", resetWhat: "· At that moment everyone's progress is reset (friends and settings stay).",
    pass: "Pass", passPreview: "Preview: everything you earn in the pass (levels, rewards, auras, titles) resets at point zero ({when}) and the pass starts over.", passLevel: "Level", passSeason: "Season", passEnds: "Ends", passDaily: "Daily pass missions",
    passWeekly: "Weekly pass missions", passRewards: "Rewards", passClaim: "Claim", passClaimed: "Claimed",
    passSoon: "The next season starts", passNone: "No pass season right now.",
    passHint: "Pass missions are done by playing: catches, battles, raids, the world boss, gyms and the daily reward. Whatever you don't claim before the season ends is lost.",
    passRenew: "Renew", shinyOdds: "Shiny odds: <b>1/{0}</b>", aura: "Aura", auraNone: "No aura", auraApply: "Use this aura", auraHint: "Pick one to see it above before using it.", traceBox: "Trace:", incubLine: "Eggs in the incubator:", incubReady: "ready to hatch!", incubWins: "{0} more wins", incubWin1: "1 more win", incubPer: "each win or catch takes {0} min off", incubChip: "Eggs", incubChipReady: "ready", incubChipWins: "{0} wins", huntBtn: "Hunt", huntStop: "Stop hunting", huntDesc: "Hunt it with its family: while exploring, when its family\'s rarity comes up on a route where they live, it\'s likelier to be one of them. Each one that shows up not shiny raises their shiny odds, until the shiny comes. You can hunt one normal species and one legendary at a time.", huntOn: "You\'re hunting it: it and its family show up more on routes where they live.", huntStarted: "Now hunting {0}.", huntStopped: "You stopped hunting.", huntChain: "✨ Shiny chain: <b>{0}</b> · 1/{1}", chainChip: "Chain {0} · 1/{1}", chainChipShiny: "Shiny after a chain of {0}!", chainTip: "Your hunt\'s shiny chain and the odds this one showed up at", huntLineLegend: "Hunting the legendary {0}: likelier when the legendary rarity comes up on a route where it lives.", huntLine: "Hunting {0} and its family: likelier when their rarity comes up on a route where they live.", passBound: "A gift: it can\'t be bred, traded, given away, sold or released.", giftTag: "Gift", typePick: "Type", typePickHint: "Its plate / memory is built in: not an item, it can\'t be removed or stolen. Normal lets it hold any item.", auraLocked: "🔒 Preview only: it's earned in the battle pass.", auraNames: { yerba: "Yerba mate", papeles: "Sky-blue & white confetti", xmas: "Christmas decorations", fireworks: "New Year fireworks" },
    titleLabel: "Title", titleWearing: "You're wearing it", titleOwned: "Yours: tap to wear it", titleNew: "New title!", tier_common: "Common", tier_rare: "Rare", tier_epic: "Epic", tier_legendary: "Legendary", tier_mythical: "Mythical", tcat_mythical: "Mythical feats", tcat_battle: "Battle", tcat_collection: "Collection", tcat_economy: "Economy", tcat_social: "Social", tcat_breeding: "Breeding", tcat_casino: "Casino", tcat_time: "Time played", tcat_special: "Special", titleNone: "No title", trainerName: "Your trainer name", trainerNameHint: "3 to 20 characters",
    appUpdate: "New app version", appUpdateDesc: "There's a new version of Quintetmon for Android. Download it and install it over this one: you won't lose anything.", appUpdateGo: "Download",
    renameBtn: "Change name", renameDesc: "You can change your name once every 30 days.", renameWait: "You can change it again", renameSave: "Save", askYes: "Yes", askNo: "No",
    info: "Info", infoMoves: "Moves", infoAbilities: "Abilities", infoItems: "Items",
    infoAllGroups: "All items", infoAllRarities: "Any rarity",
    infoGroups: { battle: "Battle", type: "Type boosters", berry: "Berries", field: "Weather & field", legend: "Legendary", mega: "Mega Stones", z: "Z-Crystals" }, infoSearch: "Search name or effect…",
    infoAllTypes: "All types", infoAllCats: "All categories", infoAnyFlag: "Any trait", infoAllOrigins: "Official & custom",
    infoCustom: "Custom only", infoOfficial: "Official only", infoSort: "Sort", infoName: "Name", infoPower: "Power",
    infoAcc: "Accuracy", infoPP: "PP", infoPrio: "Priority", infoShown: "Showing", infoMax: "max", infoMore: "Show more",
    infoWhoMove: "Who learns it?", infoWhoAbility: "Who has it?", infoWhoNone: "No Pokémon.",
    infoNoZ: "No Z-Moves", infoNoPast: "No removed moves", infoPastTag: "removed", infoZTag: "Z", infoCustomTag: "custom",
    infoFlags: { contact: "Contact", punch: "Punch", bite: "Bite", slicing: "Slicing", bullet: "Bullet", pulse: "Pulse",
                 wind: "Wind", powder: "Powder", dance: "Dance", heal: "Healing" },
    dexUnseenInfo: "You haven't seen it yet.", dexSeenInfo: "Seen but not caught: catch it to see its data.",
    dexCaughtN: "Caught", dexSeenN: "Seen", dexShown: "showing", dexSort: "Sort", dexSortNum: "Number", dexSortName: "Name",
    baseStats: "Base stats", abilities: "Abilities", hiddenAb: "Hidden", captureRate: "Capture rate",
    growth: "Growth", legendaryTag: "Legendary", dexRarity: "Rarity",
    dexTiers: { common: "Common", uncommon: "Uncommon", rare: "Rare", very_rare: "Very rare", legendary: "Legendary" }, customAb: "This bot's own ability",
    welcome: "Welcome to Quintetmon!", welcomeDesc: "Register as a trainer and pick your first Pokémon to begin.",
    registerBtn: "Register", pickStarter: "Choose your starter Pokémon", pickStarterDesc: "It starts at level 5. Choose well!",
    starterConfirm: "Start with", choose: "Choose",
    evolve: "Evolve", evolveInto: "Which evolution do you want?", evoAt: "Evolves into {name} at level {lv}.", evoGender: "Evolves into {name} only if it's {g}.", evoAtGender: "Evolves into {name} at level {lv} if it's {g}.", evoReady: "It can evolve into {name} now! Tap ✨ Evolve.", noticeRestart: "🔄 Quintetmon is updating: it'll be back by itself in a few seconds.", noticeUpdated: "✨ Quintetmon was updated.", battleWaiting: "⚔️ You have a battle in progress.", releaseBtn: "Release", releaseConfirm: "Release", releaseWarn: "This can't be undone.",
    rareWarn: "It's shiny or legendary!", form: "Form", changeForm: "Change",
    manageMoves: "Change moves", movesOf: "Moves of", current: "Current", learnable: "Can learn",
    all: "All", physical: "Physical", special: "Special", status: "Status", filterMoves: "Filter…", effPowHint: "Real power on this Pokémon: with its ability, item and STAB",
    learnConfirm: "Learn", forgetWhich: "Which move should it forget to learn", noMoves: "No moves to show.",
    lvShort: "Lv.", settings: "Settings", expShare: "Exp. Share",
    expShareDesc: "The rest of the party gets the same EXP after every win.", on: "On", off: "Off",
    language: "Language", langAuto: "Automatic (Discord's)", langAutoApp: "Automatic", ranking: "Ranked", season: "Season",
    rating: "Rating", peak: "Peak", position: "Position", notPlaced: "Not played this season", top10: "Top 10",
    noRanked: "Nobody has played ranked this season yet.", 
    coins: "Coins", rank: "Ranked", record: "Record", species: "Species",
    wildCap: "Wild up to Lv.", emptyParty: "Your party is empty.", emptyBox: "Your Storage Box is empty.",
    bfTitle: "Filters", soundTitle: "Sound", soundDesc: "Each one on its own (kept on this device). The battle's 🔊 button mutes everything at once.", soundFx: "Sound effects (hits, balls, clicks…)", soundCries: "Pokémon cries", soundVol: "Volume", musicOn: "Battle music", musicDesc: "The official music Pokémon Showdown uses.", musicGen: "Music while exploring", musicAuto: "The wild Pokémon's generation", musicVol: "Music volume", avatarPick: "Pick your trainer", avatarSearch: "Search (cynthia, ash, rocket, gym...)", avatarMore: "Show more", avatarCount: "trainers", avatarHint: "Tap the picture to pick your trainer (shown in battles and to your friends).", tmTitle: "Saved teams", tmEmpty: "You haven't saved any yet.", tmName: "Name (e.g. raid, ranked)", tmSave: "Save this team", tmLoad: "Load", tmDelAsk: "Delete the team", tmGone: "Not yours anymore", tmHint: "Saves your current party in its order, with their held items (up to {n}). Loading one sends the others to the box and gives each its item back (from the bag or another of your Pokémon).", favOn: "Mark as favorite (it can't be released, sold or given away)", favOff: "Remove from favorites", favAdded: "♥ Favorite: it can't be released, sold or given away.", favRemoved: "No longer a favorite.", effNone: "It doesn't affect it", effBlocked: "Blocked by", effSuper: "Super effective", effWeak: "Not very effective", bg_tera: "Tera Shards", bg_battle: "Battle", bg_type: "Type", bg_field: "Weather / field", bg_legend: "Legendary", bg_other: "Other", bfName: "Name, nickname or species", bfAbility: "Ability", bfMove: "Can learn the move", bfNature: "Nature", bfHA: "Hidden ability", bfFavs: "Favorites ♥", bfGift: "Gifts 🎁", bfBaby: "Babies (Pichu, Magby…)", bfHeld: "Held item", bfOnly: "Only those", bfExclude: "Exclude them", bfEgg: "Egg group", bfRegion: "Region", bfGender: "Gender", bfPerfect: "Perfect IVs (31)", bfIvTotal: "Minimum IV total (max 186)", bfStatIv: "Each stat's IV", bfLevel: "Level", bfLegend: "Legendary", bfSort: "Sort", bfSlot: "Box slot", bfSortLevel: "Level", bfSortIv: "IV total", bfSortName: "Name", bfSortRecent: "Newest", bfApply: "Apply", bfClear: "Clear", bfAny: "Any", noMatch: "No Pokémon match.", search: "Filter: name or nickname, #25, shiny, !legendary, ability:levitate, move:earthquake, egg:field, region:kanto, 6iv, atk:0, lv>=50, sort:level…",
    page: "Page", of: "of", prev: "Previous", next: "Next", level: "Lv.", battleAt: "battles at Lv.",
    dexGender: "Gender", dexGenderless: "Genderless", dexLine: "Evolution line", dexForms: "Forms", dexFormItem: "Needs: {0}", dexFormMove: "Needs to know {0}", dexWhere: "Where to find it (Explore)", dexNowhere: "Not on any Explore route.", eggGroupLabel: "Egg group", seeNormal: "See normal form", seeMega: "See Mega", ability: "Ability", item: "Item", pfSee: "See profile", pfMissing: "That profile wasn't found.", pfCatches: "Catches", pfHatched: "Eggs", pfTitles: "Titles", pfPass: "Pass level", pfShowcase: "Showcase", pfShowEmpty: "No Pokémon picked to show yet.", pfShowEmptyMe: "You haven't picked any Pokémon to show yet: do it on your Profile.", pfLatest: "Latest achievements", pfNoFeed: "No recent achievements.", pfShowHint: "Pick up to 6 Pokémon for everyone to see on your profile.", pfSeeMine: "See my public profile", pfAlready: "That Pokémon is already in your showcase.", pfLook: "Form", pfLookTitle: "How is it shown?", pfLookPlain: "As it is", pfLookNone: "To show its Mega or form you need the item (having it in your bag is enough, no need to equip it).", nature: "Nature", natNeutral: "neutral", tera: "Tera Type", friendship: "Friendship", otLabel: "Original Trainer", metLabel: "Met at",
    none: "None", stats: "Stats", moves: "Moves", won: "Earned", missing: "Not yet",
    leader: "Leader", eliteFour: "Elite Four", champion: "Champion", mixedType: "Mixed", party_short: "Party", box_short: "Box", ivs: "IV", evs: "EV", slot: "Slot",
    daily: "Daily reward", dailyNext: "Next", vote: "Vote on top.gg", claimVote: "Claim vote",
    voteTitle: "Vote on top.gg", voteDays: "days", voteBest: "best", voteNextBonus: "Next bonus: day",
    voteLegend: "a pack of 2 spins", voteEpic: "1 spin",
    voteHint: "Vote every 12 h and spin the training roulette. Vote every day to keep your streak.",
    roulette: "Training roulette", dailyPack: "{n} epic/legendary spins",
    dailyHint: "Claim every day (within 48 h) to keep the streak: every 3 days 1 spin of the vote roulette, every 7 days 2.", rouletteSpin: "Spin", rouletteDone: "Done!", roulettePack: "Streak pack",
    buy: "Buy", owned: "Owned", emptyBag: "Your bag is empty.", bagSearch: "Search the bag (name or effect)", bagNoMatch: "No item matches.", equip: "Equip", unequip: "Remove item",
    use: "Use", pickMon: "On which Pokémon?", cancel: "Cancel", save: "Save",
    actions: "Actions", toBox: "Send to the box", toParty: "To the party", swapWith: "Swap with…",
    moveUp: "Move up", moveDown: "Move down", battleLevel: "Battle level", nickname: "Nickname", reset: "Remove",
    holdHint: "Pick an item from your bag", feedOwner: "{0}'s Pokémon", cboxFull: "Full summary", feedTitle_: "Everyone's achievements", feedEmpty: "Nothing yet: legendaries and shinies caught, new Champions and epic titles show up here.", feedCatch: "{0} caught {1}", feedShiny: "{0} caught a shiny {1}", feedHatch: "{0} hatched a shiny {1}", feedChampion: "{0} beat the Elite Four and became Champion", feedRematch: "{0} beat the Elite Four again", feedTitle: "{0} earned the title {1}", holdNone: "No item matches.", noHoldable: "You have no items to equip.", busy: "You're in a battle or a trade.",
    fight: "Battle",
    tipMaybe: "Possible:", tipNoItem: "None", tipUnknown: "Not revealed", tipSpeedNote: "(before items / ability)", tipNext: "Next turn", tipAcc: "Accuracy", tipEva: "Evasion", tipNoMoves: "No moves seen yet.",
    bAbility: "Ability", bItem: "Item", bYours: "Your team", swForced: "Choose your next Pokémon!", pvLead: "Choose your lead", pvWait: "Waiting for your rival…", pvOrder: "Tap your Pokémon in order: the 1st leads and Zoroark disguises as the last", pvReset: "Reset", pvStart: "Start!", bRival: "Rival", catPhys: "Physical", catSpec: "Special", catStat: "Status", mvBase: "Base", mvPow: "Pow", mvNoFx: "No additional effect.", mvTipQ: "What this move does", mvPrec: "Accuracy", mvRange: "Depends on what you don't know about the foe", bMaybe: "Possible",
    gdWhyMission: "weekly mission", gdWhyBoss: "weekly boss", gdWhyOther: "other", gdLogMission: "Mission done: {0}. {1} members who helped get {2} <i class='coin-i'></i> and {3} Quintetos",
    gdLogBoss: "Boss attempt: {0} damage ({1} from the guild)", gdLogBossReward: "Weekly boss: rank {0}. {3} members who fought get {1} <i class='coin-i'></i> and {2} Quintetos",
    gdM_catch: "Catch Pokémon", gdM_wild_win: "Win wild battles", gdM_trainer_win: "Beat trainers", gdM_raid_fought: "Do raids",
    gdM_hatch: "Hatch eggs", gdM_boss_damage: "Boss damage", gdM_donate: "Donate coins",
    gdMissions: "Weekly missions", gdMsMine: "Your share: {0}", gdMsReward: "Each mission done: +{0} guild XP and {1} <i class='coin-i'></i> + {2} Quintetos for every member who helped.",
    gdBoss: "Guild boss", gdBossDmg: "Guild damage this week: {0}", gdBossRank: "rank {0}",
    gdBossHint: "One attempt a day: alone (with bots) or with up to 3 guild mates, {0} turns. You can Terastallize once per attempt (the boss can't); the boss moves twice a turn and every bar it loses makes it stronger. A big hit can break several bars.",
    gdBossTried: "You fought today", gdBossTriedShort: "fought today", gdBossFight: "Fight", gdBossRewards: "Rewards", gdBossRanking: "This week's ranking",
    gdBossRewardsHint: "The week pays out on Monday: every member who fought the boss gets paid, by their guild's rank in total damage.",
    gdBossOthers: "4th and below", gdBossOver: "Attempt over!", gdBossDealt: "Damage dealt: {0}",
    nav_guild: "Guild", guild: "Guild", gdWeeklySoon: "The guild's weekly missions and boss start in", gdWeeklyWhat: "They switch on by themselves on Monday at 00:00 (Argentina time), and renew every Monday from then on.", gdWeekEnds: "Guild week {0}: ends in {1}", gdStorage: "Storage", gdStorageHint: "Any member puts in and takes out; everything goes in the log. Repeated items take a single slot.", gdItems: "Items", gdMons: "Pokémon", gdTake: "Take", gdPut: "Store", gdTakeMon: "Take to my box", gdPutItem: "Store an item", gdPutMon: "Store a Pokémon", gdPutBy: "from {0}", gdEmptyItems: "No items stored.", gdEmptyMons: "No Pokémon stored.", gdNoBagItems: "You have no items that can be stored.", gdLogPutItem: "{0} stored {1} × {2}", gdLogTakeItem: "{0} took {1} × {2}", gdLogPutMon: "{0} stored {1}", gdLogTakeMon: "{0} took {1}", gdTitle: "Guilds", gdWhat: "A guild is a group of trainers with its own chat and storage. It grows with donations, weekly missions and the weekly boss.", gdWait: "You left a guild recently: you can join another in {0} h.", gdMyRequests: "Your requests", gdCancel: "Cancel", gdFind: "Find a guild", gdSearch: "Name or tag…", gdFound: "Found a guild", gdFoundCost: "It costs {0} coins. You'll be its leader.", gdName: "Name (3 to 24)", gdTagHint: "Tag (2 to 4, e.g. QTM)", gdFoundBtn: "Found ({0} <i class='coin-i'></i>)", gdLevel: "Level", gdOpen: "open", gdClosed: "by request", gdAsked: "Requested", gdFull: "Full", gdJoin: "Join", gdAsk: "Ask to join", gdNone: "No guild with that name.", gdMembersShort: "members", gdMax: "max level", gdChat: "Guild chat", gdSettings: "Settings", gdDonate: "Donate", gdDonateHint: "You can donate up to {0} coins a day. Every 1,000 coins give the guild {1} XP.", gdDonatedToday: "Donated today: {0} / {1}.", gdDonatedAll: "You donated everything for today. Thanks!", gdRequests: "Requests", gdAccept: "Accept", gdMembers: "Members", gdLog: "Log", gdLeave: "Leave the guild", gdLeaveAsk: "Leave the guild? You'll have to wait 24 h to join another.", gdCloseAsk: "You're the only member: the guild will close for good. Sure?", gdLeader: "Leader", gdOfficer: "Officer", gdMember: "Member", gdMakeOfficer: "Make officer", gdMakeMember: "Remove officer", gdMakeLeader: "Hand over the guild", gdKick: "Kick", gdKickAsk: "Kick {0}?", gdLeaderAsk: "Hand the guild over to {0}? You stay as an officer.", gdOpenDesc: "Open: anyone joins without asking", gdEmblem: "Emblem", gdLogoUp: "Change picture", gdLogoPick: "Pick a picture", gdLogoHint: "A picture from your device: then you place and zoom it in the square (it ends up 128×128). You can change it later.", cropTitle: "Place the emblem", cropHint: "Drag it to move it; zoom in or out with the slider, the mouse wheel or two fingers.", cropUse: "Use", cropCancel: "Cancel", gdLogoBad: "That file isn't a picture.", gdLogLogo: "{0} changed the guild's picture", gdLogRename: "{0} renamed the guild: {1}", gdNameTag: "Name and tag", gdRenameSave: "Save name", gdJoining: "Joining", gdEditT: "Change name and picture", gdLogFound: "{0} founded the guild", gdLogJoin: "{0} joined", gdLogLeave: "{0} left", gdLogKick: "{1} kicked {0}", gdLogDonate: "{0} donated {1} coins (+{2} XP)", gdLogRole: "{0} is now {1}", gdLogXp: "+{0} XP ({1})", chatGuild: "Guild", 
    nav_home: "Home", dlTitle: "Get Quintetmon", dlDesc: "Android and Windows apps, with notifications", dlGo: "Download", dlHide: "Hide", vfTitle: "Verify on Discord", vfDesc: "Link your account to see the official server", vfDone: "Verified on Discord", vfDoneAs: "As {n}. Tap to use another Discord account", vfHint: "On the official Discord server only verified players see the channels. Tap Show code and type it in the verification channel as a plain message. Your nickname there becomes your trainer name.", vfShow: "Show code", vfAgain: "Show another code", vfCopy: "Copy", vfCopied: "Code copied", vfOpen: "Open the channel", vfLeft: "Expires in {n} s", vfExpired: "The code expired. Show another one.", vfSuccess: "Done! You're verified on Discord.", vfErr: "Couldn't make the code.", tkTitle: "Contact the team", tkDesc: "Report a bug, ask a question or send an idea", tkHint: "It reaches the team on the official Discord. Tell us as much as you can.",
    tkPlaceholder: "What happened? What were you doing?", tkSend: "Send", tkSent: "Ticket #{n} sent! The team will see it on Discord.",
    tk_bug: "🐞 Bug", tk_question: "❓ Question", tk_report: "🚩 Report a player", tk_idea: "💡 Idea", tk_other: "📝 Other",
    tkErr_closed: "Tickets aren't open right now.", tkErr_short: "Write a bit more (at least 10 letters).",
    tkErr_limit: "You already sent 3 tickets today: try tomorrow.", tkErr_category: "Pick a kind.", tkErr_net: "Couldn't send it, try again.",
    helpTitle: "Guide & help", helpDesc: "Features, IVs / EVs, stats and how to breed a perfect Pokémon", nav_team: "Pokémon", nav_play: "Battle", nav_market: "Market", nav_goals: "Missions", nav_more: "More", speciesShort: "species", coinsWord: "Coins",
    playNow: "Play now", hallTitle: "Hall of Fame · Beta", hallBoards: "Leaderboards", hallCurrent: "Current", hallLive: "Live: this season's top 10, updated as you play.", hallEmpty: "Nobody here yet.", hallDesc: "How the beta ended, right before point zero. It stays forever.", hallRanked: "Ranked", hallDex: "Pokédex", hallCoins: "Coins", hallPass: "Pass", hallSpecies: "species", hallLevel: "Lv.", playedLabel: "played", playedHint: "Your time in the game (it counts while you really play, not with a forgotten tab open).", tileExplore: "Types, regions, egg groups", tileRaid: "Team of 4", tileRanked: "Climb the ranks", tileMissions: "Daily and weekly",
    themeTitle: "Theme", th_aurora: "Aurora", th_sakura: "Sakura Night", th_neon: "Neon Arcade", th_forest: "Golden Forest",
    training: "Training",
    trainMon: "Pokémon", evTotal: "Total EVs", iv: "IV", ev: "EV", lowerEvs: "Edit EVs",
    lowerAllEvs: "Remove all EVs", 
    lowerEvsTitle: "EVs of", lowerEvsHint: "New value", lowerEvsAllConfirm: "Remove every EV from",
    bfNone31: "0 (none at 31)", arBtn: "Auto-release", arOn: "On", arDesc: "When you catch a wild Pokémon that matches <b>every</b> condition you tick, it's released at once, without asking.", arSafe: "Never released: shinies, legendaries, mythicals, paradox Pokémon, Ultra Beasts or the first one of each species you catch. You also always keep one of each species and ability you don't have in your party or box.", ar0iv: "No IV at 31 (0×31)", arNoha: "No Hidden Ability", arDup: "I already have one of that species in my party or box", arQuery: "Extra filter (like the Box's search)", arSave: "Save", mrBtn: "Release several", mrHint: "Tap Pokémon to pick them. Favorites ♥, gifts 🎁 and Pokémon in a saved team can't be picked.", mrCount: "{0} picked", mrPage: "Whole page", mrAll: "Every match ({0})", mrNone: "None", mrGo: "Release {0}", mrExit: "Done", mrAsk: "Release {0} Pokémon?", mrWarn: "This can't be undone. Held items go back to your bag.", mrRare: "It includes {0} shiny or legendary Pokémon.", yes: "Yes", apply: "Apply", unholdAll: "Take items", unholdAllConfirm: "Take the items from the whole box?",
    unholdAllHint: "Your stored Pokémon's held items go back to the bag. Your party isn't touched.", lowerTitle: "Training", lowerDesc: "Raising IVs and changing the nature, ability or gender cost Quintetos; lowering an IV is free. EVs are free: they go up and down here (252 per stat, 508 in total at most); battles give no EVs.",
    statNames: { hp: "HP", attack: "Attack", defense: "Defense", "special-attack": "Sp. Atk", "special-defense": "Sp. Def", speed: "Speed" },
    msWeeklyShort: "weekly", msDailyShort: "daily", huntLoot: "Items found while exploring", huntBattled: "Pokémon battled", huntLegends: "Legendary encounters", explore: "Explore", exploreDesc: "Wild Pokémon from anywhere, or of one type, region or egg group, one after another until you flee.", explore_all: "All", explore_type: "Type", explore_region: "Region", explore_egg: "Egg group",
    hunting: "Exploring: another one follows. Flee to stop.", nextOne: "Looking for another Pokémon…", stop: "Stop", legendary: "Your legendary",
    boss: "World boss", bossDesc: "There's always one: one try per day (a new one at 00:00 UTC).", gyms: "Gyms", gymsDesc: "Badges and daily rematches. For the badge, your Pokémon fight at the leader's level at most. {0} Pokémon only (#{1}-{2} and their forms), on both sides. The region changes with every battle pass.", bdgRegion: "This season's region: {0}", bdgHistory: "Badges from earlier seasons", bdgHistoryHint: "Kept forever. What badges do (wild levels, rarer finds) only counts the current region's.",
    lead: "Lead", leadAuto: "Your first Pokémon", start: "Start", back: "Back", 
    battleLog: "Battle log", battleStart: "Start", turn: "Turn", skip: "Tap to skip", sound: "Sound",
    dev: "Dev", devPlayer: "Player", devPlayerHint: "Name or ID (empty = you)", devBackup: "Database backup", devBackupDesc: "Makes a backup now, keeps it on the host (backups/) and opens a private link to download it (valid 24 h). No Discord 10 MB limit.", devBackupGo: "Download backup", devBackupReady: "Backup ready", devBackupFail: "The backup failed.",
    qtEdit: "Train (Quintetos)", qtTeraFree: "Free", qtTeraFixed: "can't be changed", qtDittoIvs: "Ditto's IVs can't be changed: it stays after breeding.", qtPrices: "Prices: {iv} per IV point raised · nature {nat} (neutral, Lax and Gentle free) · ability {ab} · Hidden Ability {ha} · gender {g}", qtMax: "All to 31", qtHidden: "hidden", qtNoAbility: "Its ability can't be changed.", qtGender: "Gender", qtMale: "Male", qtFemale: "Female", qtCost: "Cost", qtHave: "You have", qtApply: "Apply",
    alerts: "DM alerts", alertsDesc: "We let you know by Discord private message. All of them start off.",
    alertsPush: "Notifications", alertsPushDesc: "They reach this phone as notifications. All of them start off.", alertsPushDescPC: "They show up as Windows notifications while the app is open or in the tray (next to the clock). All of them start off.", deskUpdate: "New version of the Windows app", deskUpdateDesc: "It now alerts you with Windows notifications (legendaries, the boss, raids, friends...). Download the installer and run it: it installs over the one you have.",
    alert_boss: "When the day's world boss appears", alert_daily: "When your daily reward is ready", alert_rematch: "When a gym rematch is ready", alert_raid: "When a raid opens (every {h} hours)", alert_friends: "When a friend comes online (at most every 3 h per friend)",
    rematchReady: "Rematch ready", rematchesReady: "rematches ready", rematchNext: "Rematch",
    chat: "Chat", chatBattle: "Battle", chatRaid: "Raid", chatFriends: "Friends", chatGlobal: "Global", chatLangTip: "Global chat room: English or Spanish", chatShare: "Show a Pokémon", chatShareGo: "Show in chat",
    chatShareDesc: "It goes into your message as its name, where the cursor was: everyone in the chat taps it to see it as it is now (you don't give it away).", chatMaxMons: "Up to {n} Pokémon per message.", chatTapInfo: "Tap to see everything", chatSharedBy: "Shown by {0}.",
    chatDelete: "Delete", chatDeleteAsk: "Delete this line from the global chat?", chatPick: "Pick a friend to chat with.",
    chatNoFriends: "Add friends in the Friends tab to chat with them.", chatEmpty: "No messages yet. Say hi!",
    chatSay: "Write a message…", chatSend: "Send", chatGone: "This chat is closed.",
    chatNew: "New messages", chatToday: "Today", chatYesterday: "Yesterday", chatGlobalDesc: "Every trainer + the official Discord", chatAddFriend: "Add as friend",
    chatDm: "Private message", chatReqSent: "Request sent", chatIsFriend: "You're friends", chatYou: "That's you", chatNotTrainer: "Game bot",
    chatMuteBtn: "Mute", chatHidden: "{n} hidden message(s)", chatUnmuteBtn: "Show their messages again",
    chatViaDiscord: "Written in the official Discord", chatMute: "Mute {n}? You won't see their messages (on this device).", chatUnmute: "Show {n}'s messages again?",
    
    chatRaidTip: "The bots read the chat: ask them for what you need (“Ace, hit it with your strongest move”, “someone heal Gold”, “Rex, cheer us on”).",
    qc_raid_invite: "📨 Invited you to their raid group!", qc_guild_invite: "📨 Invited {0} to fight the guild boss!", chatJoin: "Join", qc_hi: "Hi!", qc_gl: "Good luck!", qc_gg: "Good game!", qc_wp: "Well played!", qc_nice: "Nice move!", qc_wow: "Wow!",
    qc_oops: "Oops!", qc_thanks: "Thanks!", qc_sorry: "Sorry!", qc_go: "Let's go!",
  },
};
const STATS_FOR_CAP = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];

const state = { session: null, sdk: null, lang: "es", tab: "profile", me: null, boxQuery: "", boxPage: 1 };
const $ = (sel) => document.querySelector(sel);
const t = (key) => {                                       // "{h}": the legendary / raid window (3 h, 12 h from Dec 3: schedule.SWITCH_AT)
  const texts = TEXT[state.lang] || TEXT.es;
  // outside Discord (the Android app, a browser) a text that only makes sense in Discord has its own "<key>App" version
  const v = (!state.sdk && state.session && texts[key + "App"]) || texts[key] || key;
  return typeof v === "string" ? v.replace("{h}", (state.me && state.me.window_hours) || 3) : v;
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// a trainer picture that didn't load (Showdown busy): try again a few times, a bit later each time
function avRetry(img) {
  const n = Number(img.dataset.tries || 0) + 1;
  if (n > 4) { img.style.visibility = "hidden"; return; }
  img.dataset.tries = n;
  setTimeout(() => { img.src = img.src.replace(/\?.*$/, "") + `?r=${n}`; }, 1200 * n);
}

// themes: the whole look (colors, fonts, shapes) comes from html[data-theme] in style.css; kept on this device
const THEMES = ["aurora", "sakura", "neon", "forest"];
const THEME_KEY = "qm_theme";
function theme() {
  try { const v = localStorage.getItem(THEME_KEY); return THEMES.includes(v) ? v : "aurora"; } catch { return "aurora"; }
}
function setTheme(k) {
  document.documentElement.dataset.theme = k;
  try { localStorage.setItem(THEME_KEY, k); } catch { /* private window: this session only */ }
}
document.documentElement.dataset.theme = theme();
// a species' picture by its number (the menus' decorations): PokeAPI's address through /api/sprite, Showdown's Gen 5 style
const art = (dex) => `/api/sprite?u=https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${dex}.png&s=gen5`;

// A sprite centered in its tile: the Gen 5 pictures leave empty room around the Pokemon (more below the feet), so the
// picture is cut to the Pokemon itself (its non-transparent pixels) and squared. Same-origin sprites only (/api/sprite).
function centerArt(img, head = false) {
  if (img.dataset.fit && img.dataset.fit === img.src) { img.classList.add("fit"); return; }
  try {
    const w = img.naturalWidth, h = img.naturalHeight;
    if (!w || !h) { img.classList.add("fit"); return; }
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d"); g.drawImage(img, 0, 0);
    const px = g.getImageData(0, 0, w, h).data;
    let l = w, r = -1, top = h, bot = -1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (px[(y * w + x) * 4 + 3] > 16) {
      if (x < l) l = x; if (x > r) r = x; if (y < top) top = y; if (y > bot) bot = y;
    }
    if (r < 0) { img.classList.add("fit"); return; }
    // head: a portrait, the top square of the figure (a trainer's head and shoulders)
    const bw = r - l + 1, bh = head ? Math.min(bot - top + 1, bw) : bot - top + 1, side = Math.max(bw, bh) + 2;
    const out = document.createElement("canvas"); out.width = out.height = side;
    out.getContext("2d").drawImage(c, l, top, bw, bh, Math.floor((side - bw) / 2), Math.floor((side - bh) / 2), bw, bh);
    img.dataset.fit = out.toDataURL();
    img.src = img.dataset.fit;                       // (loads again: the guard above just shows it)
  } catch (e) { img.classList.add("fit"); }
}

// Explore's picture follows the route: a few Pokemon of that type / region / egg group, taking turns every few seconds
const ROUTE_ART = {
  "wild-area": [133, 25, 143, 448, 6, 94], normal: [143, 133, 128], fire: [6, 59, 157], water: [9, 130, 260],
  electric: [25, 135, 405], grass: [3, 154, 470], ice: [471, 131, 478], fighting: [68, 448, 107], poison: [89, 110, 452],
  ground: [51, 445, 450], flying: [18, 663, 142], psychic: [65, 196, 282], bug: [123, 212, 637], rock: [76, 248, 142],
  ghost: [94, 778, 609], dragon: [149, 445, 373], dark: [197, 248, 461], steel: [208, 376, 303], fairy: [700, 36, 282],
  "region-kanto": [4, 25, 1, 7], "region-johto": [158, 155, 152], "region-hoenn": [252, 255, 258], "region-sinnoh": [393, 387, 390],
  "region-unova": [495, 498, 501], "region-kalos": [653, 650, 656], "region-alola": [722, 725, 728], "region-galar": [813, 810, 816],
  "region-paldea": [906, 909, 912], "egg-field": [58, 133, 37], "egg-monster": [4, 1, 248], "egg-water-1": [7, 183, 131],
  "egg-water-2": [129, 118, 318], "egg-water-3": [90, 98, 138], "egg-bug": [10, 123, 127], "egg-flying": [16, 21, 142],
  "egg-fairy": [35, 25, 39], "egg-grass": [43, 69, 114], "egg-human-like": [66, 63, 122], "egg-mineral": [74, 81, 95],
  "egg-amorphous": [92, 88, 109], "egg-dragon": [147, 371, 443],
};
const routeArt = (key) => ROUTE_ART[key] || ROUTE_ART["wild-area"];

function exploreArt(changed = false) {
  clearInterval(state.exploreArtTimer);
  const show = (dex) => {
    const img = $("#explore-art");
    if (!img) { clearInterval(state.exploreArtTimer); return false; }
    img.classList.remove("fit");
    setTimeout(() => { img.dataset.fit = ""; img.src = art(dex); }, 180);
    return true;
  };
  let i = 0;
  const list = () => routeArt(state.route);
  if (changed && !show(list()[0])) return;
  state.exploreArtTimer = setInterval(() => { i = (i + 1) % list().length; show(list()[i]); }, 3500);
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.session) headers.Authorization = `Bearer ${state.session}`;
  const r = await fetch(path, { ...options, headers });
  // Showdown's Gen 5 sprites: every sprite address the bot sends asks for that style
  const gen5 = true;                                       // Showdown's Gen 5 sprites for everyone (no 3D models)
  document.body.classList.toggle("gen5", !!gen5);         // (their 96x96 pictures have room under the feet: CSS lowers them)
  const body = await r.text().then((txt) => JSON.parse(txt, (k, v) =>
    gen5 && typeof v === "string" && v.startsWith("/api/sprite?u=") && !v.includes("&s=") ? `${v}&s=gen5` : v)).catch(() => ({}));
  // signed out by an update (the page was open while the bot restarted): load again, which signs in again
  if (r.status === 401 && state.restartWarned && !state.reloading) {
    state.reloading = true;
    updateReload();
  }
  if (!r.ok && !body.messages && !body.notes && !("main" in body)) throw new Error(`${path}: ${r.status}`);   // a refused move still answers with the screen
  return body;
}

async function act(action, data = {}) {
  const res = await api("/api/action", { method: "POST", headers: { "Content-Type": "application/json" },
                                          body: JSON.stringify({ action, ...data }) });
  toast(res.messages || []);
  state.me = await api("/api/me");
  renderTop();
  return res;
}

// ---------------------------------------------------------------------------------------------- messages
function relTime(unix) {
  const diff = unix - Date.now() / 1000;
  const units = [["day", 86400], ["hour", 3600], ["minute", 60], ["second", 1]];
  const [unit, size] = units.find(([, s]) => Math.abs(diff) >= s) || ["second", 1];
  return new Intl.RelativeTimeFormat(state.lang, { numeric: "auto" }).format(Math.round(diff / size), unit);
}

function fmt(text) {                                      // the commands' Discord markdown, as HTML
  return esc(text)
    .replace(/&lt;t:(\d+):[a-zA-Z]&gt;/g, (_, n) => relTime(Number(n)))
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/(https:\/\/[^\s<]+)/g, '<a href="$1" data-ext="1">$1</a>');
}

function toast(messages, ms = 6000) {
  const box = $("#toast");
  box.innerHTML = messages.map((m) => `<div>${fmt(m)}</div>`).join("");
  box.classList.add("on");
  box.querySelectorAll("a[data-ext]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); openLink(a.href); }));
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => box.classList.remove("on"), ms);
}

function openLink(url) {
  if (state.sdk) state.sdk.commands.openExternalLink({ url }).catch(() => {});
  else if (NATIVE && window.Capacitor.Plugins.Browser) window.Capacitor.Plugins.Browser.open({ url });
  else if (DESKTOP) DESKTOP.openExternal(url);
  else window.open(url, "_blank", "noopener");
}

// ---------------------------------------------------------------------------------------------- login
// An update (!reload) reloads the page. Inside Discord a reload must also redo the SDK handshake, which can hang in the
// Activity's frame: the page keeps its sign-in and Discord context for that one reload (sessionStorage), opens with
// them at once and reconnects the SDK in the background.
const DISCORD_STASH = "qm_discord";
function updateReload() {
  try {
    sessionStorage.setItem("qm_updated", "1");
    if (state.sdk && state.session) {
      sessionStorage.setItem(DISCORD_STASH, JSON.stringify({ session: state.session, instance: state.instance || "",
        channel: state.sdk.channelId || "", guild: state.sdk.guildId || "", at: Date.now() }));
    }
  } catch {}
  location.reload();
}
async function discordSdk() {
  const { DiscordSDK } = await import("/static/vendor/discord-sdk.mjs");
  const { client_id } = await api("/api/config");
  const sdk = new DiscordSDK(client_id);
  await sdk.ready();
  const { code } = await sdk.commands.authorize({ client_id, response_type: "code", state: "", prompt: "none", scope: ["identify"] });
  const res = await api("/api/token", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) });
  await sdk.commands.authenticate({ access_token: res.access_token });
  return { sdk, res };
}
async function resumeDiscord() {
  let stash = null;
  try { stash = JSON.parse(sessionStorage.getItem(DISCORD_STASH) || "null"); sessionStorage.removeItem(DISCORD_STASH); } catch {}
  if (!stash || !stash.session || Date.now() - (stash.at || 0) > 5 * 60 * 1000) return false;
  state.session = stash.session;
  const me = await api("/api/me").catch(() => null);
  if (!me || me.error || !("registered" in me)) { state.session = null; return false; }
  state.instance = stash.instance;
  const pending = discordSdk();
  // until the real SDK is back: the same call / channel, and links wait for it
  state.sdk = { channelId: stash.channel, guildId: stash.guild, instanceId: stash.instance,
                commands: { openExternalLink: (a) => pending.then(({ sdk }) => sdk.commands.openExternalLink(a)) } };
  pending.then(({ sdk, res }) => { state.sdk = sdk; if (res && res.session) state.session = res.session; })
         .catch((e) => console.warn("Discord SDK did not reconnect", e));
  return true;
}

async function login() {
  const params = new URLSearchParams(location.search);
  const local = ["localhost", "127.0.0.1"].includes(location.hostname);
  if (local && params.get("dev")) {                          // tests and screenshots
    state.session = (await api(`/api/dev-login?user=${encodeURIComponent(params.get("dev"))}&name=${encodeURIComponent(params.get("name") || "")}`)).session;
    state.instance = params.get("instance") || "dev";
    return true;
  }
  if (!params.has("frame_id")) return appLogin(params);      // not inside Discord: the app or a browser
  if (await resumeDiscord()) return true;                    // back from an update: no handshake to wait for
  const { sdk, res } = await discordSdk();
  state.session = res.session;
  state.sdk = sdk;
  state.instance = sdk.instanceId;                           // the same call / chat: who can play together
  return true;
}

// ---- outside Discord: the Android app and browsers (web_auth.py). A sign-in in the browser (Discord or Google) comes
// back with an app token, kept on this device; each time the game opens it trades it for a session.
const NATIVE = !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform());
// Android 15+ makes the app edge-to-edge: the page goes under the system buttons (style.css --sab)
if (NATIVE && +((navigator.userAgent.match(/Android (\d+)/) || [])[1] || 0) >= 15) document.documentElement.classList.add("e2e");
const DESKTOP = window.QuintetmonDesktop || null;           // the Windows app (desktop-app/): same sign-in through the browser
const APP_PUSH = NATIVE || !!(DESKTOP && DESKTOP.notify);  // an app with its own notifications (Android, Windows 2.1+)
const TOKEN_KEY = "qm_app_token";
const keep = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { /* private mode */ } };
const kept = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };

async function appLogin(params) {
  if (params.get("token")) keep(TOKEN_KEY, params.get("token"));
  if (params.get("error")) state.signInError = params.get("error");
  if (params.has("token") || params.has("error")) history.replaceState(null, "", location.pathname);
  const token = kept(TOKEN_KEY);
  if (!token) return false;
  const res = await api("/api/app-session", { method: "POST", headers: { "Content-Type": "application/json" },
                                              body: JSON.stringify({ token }) }).catch(() => null);
  if (!res || !res.session) { keep(TOKEN_KEY, null); return false; }
  state.session = res.session;
  state.appToken = token;
  state.instance = "app:" + Math.random().toString(36).slice(2);   // nobody "in the same call" outside Discord
  return true;
}

function signInUrl(provider, link) {
  const q = new URLSearchParams();
  if (NATIVE || DESKTOP) q.set("app", "1");                       // back to the app: quintetmon://auth?token=...
  if (link) q.set("link", state.session);
  return `${location.origin}/auth/${provider}/start?${q}`;
}

function openSignIn(url) {
  // Google doesn't allow signing in inside an app's web view: the app opens the phone's browser and comes back
  if (NATIVE && window.Capacitor.Plugins.Browser) window.Capacitor.Plugins.Browser.open({ url });
  else if (DESKTOP) DESKTOP.openExternal(url);
  else location.href = url;
}

if (DESKTOP) DESKTOP.onDeepLink((url) => {                     // the browser sign-in came back to the Windows app
  if (!url || !url.startsWith("quintetmon://auth")) return;
  location.replace(`${location.pathname}?${url.split("?")[1] || ""}`);
});

if (NATIVE && window.Capacitor.Plugins.App) {
  window.Capacitor.Plugins.App.addListener("appUrlOpen", ({ url }) => {
    if (!url || !url.startsWith("quintetmon://auth")) return;
    const q = new URLSearchParams(url.split("?")[1] || "");
    if (window.Capacitor.Plugins.Browser) window.Capacitor.Plugins.Browser.close().catch(() => {});
    location.replace(`${location.pathname}?${q}`);                 // signs in with the new token (or shows the error)
  });
  window.Capacitor.Plugins.App.addListener("resume", () => { if (state.session) checkAppUpdate(); });   // back from the background
  window.Capacitor.Plugins.App.addListener("backButton", () => {   // Android's back: close a panel, else go back a tab
    if (!$("#sheet").classList.contains("hidden")) dismissSheet();
    else history.back();
  });
}

// The Android app can't update itself (no Play Store): when /app serves a newer version, offer it once per launch.
// The game itself is always current (the app loads it from the bot); only the app shell needs this.
let updateShownAt = 0;
async function checkAppUpdate() {
  const A = NATIVE && window.Capacitor.Plugins.App;
  if (!A || Date.now() - updateShownAt < 3600 * 1000) return;   // (at most once an hour while it stays open)
  try {
    const [info, latest] = await Promise.all([A.getInfo(), api("/api/app-version")]);
    if (!latest.version_code || Number(info.build) >= latest.version_code) return;
    updateShownAt = Date.now();
    openSheet(`<h2 style="margin-top:0">${t("appUpdate")}</h2>
      <div class="muted" style="font-size:13px">${t("appUpdateDesc")} (${esc(info.version)} → ${esc(latest.version_name || "")})</div>
      <div class="row" style="margin-top:12px"><button class="btn primary" id="upd-go">${t("appUpdateGo")}</button></div>`);
    $("#upd-go").onclick = () => { closeSheet(); window.Capacitor.Plugins.Browser.open({ url: location.origin + latest.url }); };
  } catch (e) { /* no update info: carry on */ }
}

// Push notifications (the Android app): ask once, register the phone with the bot (push.py), tap one to open the game.
function alertPrefs(me) {          // this platform's alert switches: the app's push ones, or the Discord DM ones
  const key = APP_PUSH ? "alerts_push" : "alerts";
  return (me[key] = me[key] || {});
}

async function setupPush() {
  const P = NATIVE && window.Capacitor.Plugins.PushNotifications;
  if (!P) return;
  try {
    await P.createChannel({ id: "alerts", name: "Quintetmon", description: "Legendaries, raids, boss, friends", importance: 4 }).catch(() => {});
    let perm = await P.checkPermissions();
    if (perm.receive === "prompt" || perm.receive === "prompt-with-rationale") perm = await P.requestPermissions();
    if (perm.receive !== "granted") return;
    await P.removeAllListeners();
    P.addListener("registration", ({ value }) => {
      api("/api/push/register", { method: "POST", headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify({ token: value, platform: "android" }) }).catch(() => {});
    });
    await P.register();
  } catch (e) { console.warn("push", e); }
}

// The Windows app (2.1+): it registers an id of its own, then checks the bot's inbox every minute (also from the tray)
// and shows each alert as a Windows notification (push.py). An older Windows app is offered the new installer once a day.
async function setupDesktopAlerts() {
  if (!DESKTOP || state.deskAlerts) return;
  state.deskAlerts = true;
  if (!DESKTOP.notify) {
    let asked = 0;
    try { asked = Number(localStorage.getItem("qm_desk_upd")) || 0; } catch (e) {}
    if (Date.now() - asked < 86400 * 1000) return;
    try { localStorage.setItem("qm_desk_upd", String(Date.now())); } catch (e) {}
    openSheet(`<h2 style="margin-top:0">${t("deskUpdate")}</h2>
      <div class="muted" style="font-size:13px">${t("deskUpdateDesc")}</div>
      <div class="row" style="margin-top:12px"><button class="btn primary" id="desk-upd">${t("appUpdateGo")}</button></div>`);
    $("#desk-upd").onclick = () => { closeSheet(); DESKTOP.openExternal(location.origin + "/windows"); };
    return;
  }
  let id = "";
  try { id = localStorage.getItem("qm_desk_id") || ""; } catch (e) {}
  if (!id) {
    id = "desk-" + Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("qm_desk_id", id); } catch (e) {}
  }
  await api("/api/push/register", { method: "POST", headers: { "Content-Type": "application/json" },
                                    body: JSON.stringify({ token: id, platform: "desktop" }) }).catch(() => {});
  let last = null;
  const check = async () => {
    try {
      const r = await api(`/api/push/inbox?token=${encodeURIComponent(id)}${last == null ? "" : `&after=${last}`}`);
      (r.items || []).forEach((n, i) => setTimeout(() => DESKTOP.notify(n.title, n.body), i * 400));
      if (r.last != null) last = r.last;
    } catch (e) { /* offline for a moment: the next check catches up */ }
  };
  await check();
  setInterval(check, 60 * 1000);
}

async function showSignIn() {
  const ready = await api("/api/auth-providers").catch(() => ({}));
  const err = state.signInError ? `<div class="muted" style="color:var(--bad,#f85149);margin-top:8px">${t(state.signInError === "link" ? "signInLink" : "signInErr")}</div>` : "";
  $("#boot").innerHTML = `<div class="card" style="max-width:420px;margin:40px auto;text-align:center;color:var(--text);opacity:1">
      <h2 style="margin-top:0">${t("signInTitle")}</h2><div class="muted" style="font-size:13px">${t("signInHint")}</div>
      <div class="grid" style="gap:10px;margin-top:16px">
        ${ready.discord ? `<button class="btn primary" id="si-discord">${t("signInDiscord")}</button>` : ""}
        ${ready.google ? `<button class="btn" id="si-google">${t("signInGoogle")}</button>` : ""}</div>${err}</div>`;
  if ($("#si-discord")) $("#si-discord").onclick = () => openSignIn(signInUrl("discord"));
  if ($("#si-google")) $("#si-google").onclick = () => openSignIn(signInUrl("google"));
  if (!ready.discord && !ready.google) $("#boot").textContent = t("openInDiscord");
}

// ---------------------------------------------------------------------------------------------- pieces
const typeColor = (ty) => { const k = String(ty || ""); return TYPE_COLORS[k] || TYPE_COLORS[k.charAt(0).toUpperCase() + k.slice(1).toLowerCase()] || "#888"; };
const chip = (type) => `<span class="chip" style="background:${TYPE_COLORS[type] || "#777"}">${esc(type)}</span>`;
const gender = (g) => (g === "♂" || g === "M") ? `<span style="color:#6ea8ff">♂</span>` : (g === "♀" || g === "F") ? `<span style="color:#ff85b4">♀</span>` : "";
const heldIcon = (m) => m.item ? `<img class="held" src="${esc(m.item_icon || "")}" alt="" title="${esc(m.item)}" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'held held-dot',title:this.title,textContent:'🎒'}))">` : "";
const sprite = (url, cls = "") => url ? `<img class="${cls}" src="${esc(url)}" alt="" loading="lazy">` : `<img class="${cls}" alt="">`;


function bindMons(root) {
  root.querySelectorAll("[data-id]").forEach((el) => el.addEventListener("click", () => openPokemon(el.dataset.id)));
}

// ---------------------------------------------------------------------------------------------- views
// Home's global feed (feed.py): legendary / shiny catches, shiny hatches, new Champions, epic / legendary titles
async function fillFeed() {
  const data = await api("/api/feed").catch(() => null);
  const slot = $("#feed-slot");
  if (!slot || !data) return;
  slot.innerHTML = `<div class="sect"><h3>📣 ${t("feedTitle_")}</h3></div>
    <div class="card feed">${data.lines.length ? data.lines.map(feedLineHtml).join("") : `<div class="muted">${t("feedEmpty")}</div>`}</div>`;
  bindFeedLines(slot, data.lines);
}
// one line of the feed (Home's, or a trainer's latest on their profile); a caught / hatched one opens its summary
function feedLineHtml(l, i) {
  const who = `<b class="${l.me ? "fd-me" : ""}">${esc(l.who)}</b>`, mon = `<b>${esc(l.species)}</b>`;
  const text = l.kind === "catch" ? fillTpl(t(l.shiny ? "feedShiny" : "feedCatch"), who, mon)
    : l.kind === "hatch" ? fillTpl(t("feedHatch"), who, mon)
    : l.kind === "champion" ? fillTpl(t(l.rematch ? "feedRematch" : "feedChampion"), who)
    : l.kind === "title" ? fillTpl(t("feedTitle"), who, titleHtml(l.title)) : "";
  const icon = l.sprite ? `<img class="fd-pic" src="${esc(l.sprite)}" alt="" loading="lazy">${l.mon ? `<span class="fd-tap">🔍</span>` : ""}`
    : `<span class="fd-pic fd-emo">${l.kind === "champion" ? "👑" : "🏷️"}</span>`;
  return `<div class="fd-line${l.mon ? " fd-mon" : ""}" ${l.mon ? `data-fd="${i}"` : ""}>${icon}
      <div class="fd-text">${text}<div class="muted fd-when">${relTime(l.at)}</div></div></div>`;
}
function bindFeedLines(root, lines) {
  root.querySelectorAll("[data-fd]").forEach((el) => (el.onclick = () => {
    const l = lines[Number(el.dataset.fd)];
    openSheet(monInfoHtml(chatMonFull(l.mon)) + `<div class="dim" style="margin-top:8px">${fillTpl(t("feedOwner"), esc(l.who))}</div>`);
  }));
}

// ---- public profiles (profiles.py): a trainer's title, guild, numbers, latest achievements and 6 shown Pokemon ----
async function openProfile(id) {
  const p = await api(`/api/profile/${encodeURIComponent(id)}`).catch(() => null);
  if (!p || p.error) return toast([t("pfMissing")]);
  const n = p.numbers, num = (v, label) => `<div class="pf-num"><b>${v}</b><span>${label}</span></div>`;
  openSheet(`<div class="pf">
    <div class="pf-head">${p.avatar ? `<img class="pf-av" src="/api/trainer/${esc(p.avatar)}.png" alt="">` : `<span class="pf-av pf-noav">👤</span>`}
      <div><div class="pf-name">${p.guild ? `<span class="gd-tag">[${esc(p.guild.tag)}]</span> ` : ""}${esc(p.name)}</div>
        ${p.title ? `<div>${titleHtml(p.title)}</div>` : ""}
        <div class="muted" style="font-size:12px">${p.guild ? `🏰 ${esc(p.guild.name)}` : ""}${p.played >= 60 ? `${p.guild ? " · " : ""}⏱️ ${playedText(p.played)}` : ""}</div></div></div>
    <div class="pf-nums">
      ${num(n.species, t("dex"))}${num(n.shinies, "★ Shiny")}${num(`${n.badges}/${n.badges_total}${n.champion ? " 👑" : ""}`, t("badges"))}
      ${num(n.rating, "Elo")}${num(`${n.pvp_wins}-${n.pvp_losses}`, "PvP")}${num(n.catches, t("pfCatches"))}
      ${num(n.raids, t("raid"))}${num(n.hatched, t("pfHatched"))}${num(n.titles, t("pfTitles"))}
      ${n.pass_level != null ? num(n.pass_level, t("pfPass")) : ""}</div>
    <h3>⭐ ${t("pfShowcase")}</h3>
    ${p.showcase.length ? `<div class="pf-show">${p.showcase.map((m, i) => showcaseCard(m, i)).join("")}</div>`
      : `<div class="muted" style="font-size:13px">${t(p.me ? "pfShowEmptyMe" : "pfShowEmpty")}</div>`}
    <h3>📣 ${t("pfLatest")}</h3>
    <div class="card feed">${p.feed.length ? p.feed.map(feedLineHtml).join("") : `<div class="muted">${t("pfNoFeed")}</div>`}</div></div>`);
  const card = $("#sheet-card");
  bindFeedLines(card, p.feed);
  card.querySelectorAll("[data-show]").forEach((b) => (b.onclick = () =>
    openSheet(monInfoHtml(chatMonFull(p.showcase[Number(b.dataset.show)])) + `<div class="dim" style="margin-top:8px">${fillTpl(t("feedOwner"), esc(p.name))}</div>`)));
}
const showcaseCard = (m, i) => `<button class="pf-mon" data-show="${i}" style="--pk:${typeColor((m.types || [])[0])}">
    <img src="${esc(ani(m.sprite) || "")}" alt="" loading="lazy"><b>${esc(m.name)}${m.shiny ? " ★" : ""}</b><small>${t("lvShort")} ${m.level}</small></button>`;

// Home's showcase: a small button inside the profile card (with the count) that opens the showcase in a sheet.
async function fillShowcase() {
  const btn = $("#pf-open");
  if (!btn) return;
  const p = await api("/api/profile/me").catch(() => null);
  if (!p || !$("#pf-open")) return;
  $("#pf-count").textContent = `${p.showcase.length}/6`;
  btn.onclick = () => editShowcase(p.showcase);
}

function editShowcase(list) {
  const save = async (ids) => {
    const r = await api("/api/showcase", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids }) });
    if (r.messages) toast(r.messages);
    const p = await api("/api/profile/me").catch(() => null);
    fillShowcase();
    if (p) editShowcase(p.showcase);
  };
  openSheet(`<h2 style="margin-top:0">⭐ ${t("pfShowcase")}</h2>
    <div class="dim" style="font-size:12px;margin-bottom:8px">${t("pfShowHint")}</div>
    <div class="pf-show">${[0, 1, 2, 3, 4, 5].map((i) => list[i]
      ? `<div class="pf-slot">${showcaseCard(list[i], i)}<button class="pf-x" data-unshow="${i}" title="✕">✕</button>${list[i].lookable
          ? `<button class="pf-look" data-look="${i}" title="${t("pfLook")}">✨ ${t("pfLook")}</button>` : ""}</div>`
      : `<button class="pf-mon pf-empty" data-addshow="${i}"><span>＋</span></button>`).join("")}</div>
    <div class="row" style="margin-top:8px"><button class="btn small" id="pf-mine">👁️ ${t("pfSeeMine")}</button></div>`);
  const card = $("#sheet-card");
  card.querySelectorAll("[data-show]").forEach((b) => (b.onclick = () => openSheet(monInfoHtml(chatMonFull(list[Number(b.dataset.show)])))));
  card.querySelectorAll("[data-unshow]").forEach((b) => (b.onclick = () => save(list.filter((_, i) => i !== Number(b.dataset.unshow)).map((m) => m.id))));
  card.querySelectorAll("[data-look]").forEach((b) => (b.onclick = () => pickShowcaseLook(list[Number(b.dataset.look)], async (key) => {
    const r = await api("/api/showcase", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ look: { id: list[Number(b.dataset.look)].id, key } }) });
    if (r.messages) toast(r.messages);
    const p = await api("/api/profile/me").catch(() => null);
    fillShowcase();
    if (p) editShowcase(p.showcase);
  })));
  card.querySelectorAll("[data-addshow]").forEach((b) => (b.onclick = () => pickAnyMon((_where, id) => {
    if (list.some((m) => m.id === id)) return toast([t("pfAlready")]);
    save([...list.map((m) => m.id), id]);
  })));
  $("#pf-mine").onclick = () => openProfile("me");
}
// A shown Pokemon's look: its Mega / Primal / item form when the trainer owns the item (profiles.look_options).
async function pickShowcaseLook(mon, onPick) {
  const r = await api(`/api/showcase/looks?id=${mon.id}`).catch(() => null);
  if (!r) return;
  const opt = (key, name, src, on) => `<button class="pf-mon${on ? " pf-on" : ""}" data-lk="${esc(key)}"><img src="${esc(ani(src) || "")}" alt="" loading="lazy"><b>${esc(name)}</b></button>`;
  openSheet(`<h2 style="margin-top:0">✨ ${t("pfLookTitle")}</h2>
    <div class="pf-show">${opt("", t("pfLookPlain"), r.plain || (mon.look ? null : mon.sprite), !r.look)}${r.looks.map((o) =>
      opt(o.key, o.name[state.lang] || o.name.en, o.sprite, r.look === o.key)).join("")}</div>
    ${r.looks.length ? "" : `<div class="dim" style="font-size:12px;margin-top:8px">${t("pfLookNone")}</div>`}`);
  $("#sheet-card").querySelectorAll("[data-lk]").forEach((b) => (b.onclick = () => onPick(b.dataset.lk)));
}
const fillTpl = (tpl, ...args) => tpl.replace(/\{(\d)\}/g, (_, n) => args[Number(n)] ?? "");

// The leaderboards on Home: this season's (live) and every past season's final top 10s (point_zero.save_hall, kept
// forever), picked with the buttons above the boards. Developers are on them like everyone.
const HALL_BOARDS = { ranked: ["🏆", "hallRanked"], dex: ["📖", "hallDex"], coins: ["💰", "hallCoins"], pass: ["🎟️", "hallPass"] };
const HALL = { season: "current", board: null, cache: {} };
async function fillHall(season = HALL.season) {
  const slot = $("#hall-slot");
  if (!slot) return;
  const data = HALL.cache[season] || await api(`/api/hall?season=${encodeURIComponent(season)}`).catch(() => null);
  if (!data || !$("#hall-slot")) return;
  if (data.season === "current") HALL.cache = {};         // (the live one is asked again each time it's shown)
  else HALL.cache[data.season] = data;
  HALL.season = data.season;
  const boards = data.boards || {};
  const keys = Object.keys(HALL_BOARDS).filter((k) => (boards[k] || []).length);
  if (!keys.includes(HALL.board)) HALL.board = keys[0] || null;
  const value = (k, v) => k === "ranked" ? `${v} Elo` : k === "dex" ? `${v} ${t("hallSpecies")}` : k === "coins" ? `${Number(v).toLocaleString(state.lang)} <i class='coin-i'></i>`
    : `${t("hallLevel")} ${Math.min(30, Math.floor(v / 200))}`;
  const medal = (n) => ["🥇", "🥈", "🥉"][n - 1] || `${n}.`;
  const board = (k) => k ? `<ol class="lb hall-lb">${boards[k].map((r) => `<li class="${r.me ? "me" : ""}"><span>${medal(r.place)} ${esc(r.name)}</span>
      <span><b>${value(k, r.value)}</b></span></li>`).join("")}</ol>` : `<div class="muted">${t("hallEmpty")}</div>`;
  const seasonName = (x) => x === "current" ? `⭐ ${t("hallCurrent")}` : x === "beta" ? `🏛️ Beta` : `🏛️ ${esc(x)}`;
  slot.innerHTML = `<div class="sect"><h3>🏆 ${t("hallBoards")}</h3></div>
    <div class="card hall">
      ${(data.seasons || []).length > 1 ? `<div class="seg hall-seasons">${data.seasons.map((x) => `<span class="${x === HALL.season ? "on" : ""}" data-hseason="${esc(x)}">${seasonName(x)}</span>`).join("")}</div>` : ""}
      <div class="muted" style="font-size:13px;margin-top:6px">${HALL.season === "current" ? t("hallLive") : t("hallDesc")}</div>
      ${keys.length ? `<div class="chips hall-tabs">${keys.map((k) => `<button class="chip-btn ${k === HALL.board ? "on" : ""}" data-hall="${k}">${HALL_BOARDS[k][0]} ${t(HALL_BOARDS[k][1])}</button>`).join("")}</div>` : ""}
      <div id="hall-board">${board(HALL.board)}</div></div>`;
  slot.querySelectorAll("[data-hseason]").forEach((b) => (b.onclick = () => fillHall(b.dataset.hseason)));
  slot.querySelectorAll("[data-hall]").forEach((b) => (b.onclick = () => {
    HALL.board = b.dataset.hall;
    slot.querySelectorAll("[data-hall]").forEach((x) => x.classList.toggle("on", x === b));
    $("#hall-board").innerHTML = board(HALL.board);
  }));
}

async function showProfile() {
  await profilePage();
  if (state.tab === "profile" && !$("#donate")) $("#view").insertAdjacentHTML("beforeend", donateCard());
}

// Home's banner to the download page (Android / Windows apps): not inside the apps themselves; its ✕ hides it here
function dlBanner() {
  let hidden = false;
  try { hidden = localStorage.getItem("qm_dl_hidden") === "1"; } catch (e) { /* no storage: show it */ }
  if (NATIVE || DESKTOP || hidden || !state.me.site) return "";
  return `<div class="dl-banner" id="dl-banner"><span class="dl-ic">📲</span>
    <span class="grow"><b>${t("dlTitle")}</b><small>${t("dlDesc")}</small></span>
    <button class="btn small primary" id="dl-go">${t("dlGo")}</button><button class="icon-btn" id="dl-x" title="${t("dlHide")}">✕</button></div>`;
}

async function profilePage() {
  const me = state.me;
  const sw = (attrs, on, label, desc = "") => `<label class="srow"><span class="grow">${label}${desc ? `<small>${desc}</small>` : ""}</span>
    <input type="checkbox" ${attrs} ${on ? "checked" : ""}></label>`;
  const line = (label, control) => `<div class="srow"><span class="grow">${label}</span>${control}</div>`;
  const tile = (to, cls, title, sub, dex) => `<button class="tile ${cls}" data-go="${to}"><b>${title}</b><span>${sub}</span>
    <img src="${art(dex)}" alt="" loading="lazy"></button>`;
  const now = Date.now() / 1000, cur = theme();
  $("#view").innerHTML = `
    <div class="hero"${heroColors(me.title)}>
      <div class="hero-sky" aria-hidden="true"><i class="hero-rays"></i><i class="hero-stage"></i>
        ${[0, 1, 2, 3, 4, 5, 6].map((i) => `<i class="hero-spark s${i}"></i>`).join("")}</div>
      <button class="hero-av" id="pick-avatar" title="${t("avatarHint")}">${me.avatar ? `<img src="/api/trainer/${esc(me.avatar)}.png" alt="">` : `<span class="hero-pick"><i>👤</i>${t("avatarPick")}</span>`}</button>
      <div class="hero-name">${me.guild_tag ? `<span class="gd-tag">[${esc(me.guild_tag)}]</span> ` : ""}${esc(me.name)} <button class="icon-btn" id="rename" title="${t("renameBtn")}">✏️</button></div>
      <div id="my-title">${titleHtml(me.title)}</div>
      <div class="hero-meta">${me.played >= 60 ? `<span class="hero-played" title="${esc(t("playedHint"))}">⏱️ ${playedText(me.played)} ${t("playedLabel")}</span>` : ""}
        <button class="hero-show" id="pf-open">⭐ ${t("pfShowcase")} <b id="pf-count">…</b></button></div>
      <div class="hero-stats">
        <button class="hstat" data-go="dex"><b>${(me.counts && me.counts.species) || 0}</b><span>${t("dex")}</span></button>
        <button class="hstat" data-go="badges"><b>${me.badges}/${me.badges_total}</b><span>${t("badges")}</span></button>
        <button class="hstat" data-go="versus"><b>${me.rank ? me.rank.rating : "-"}</b><span>${t("versus")}</span></button></div>
    </div>
    <div class="sect"><h3>${t("playNow")}</h3></div>
    <div class="tiles">
      ${tile("fight", "t-explore", t("explore"), t("tileExplore"), 470)}
      ${tile("raid", "t-raid", t("raid"), t("tileRaid"), 383)}
      ${tile("versus", "t-ranked", t("versus"), me.rank ? `Elo ${me.rank.rating}` : t("tileRanked"), 445)}
      ${tile("missions", "t-missions", t("missions"), !me.daily_next || me.daily_next <= now ? `🎁 ${t("dailyClaim")}` : t("tileMissions"), 25)}
    </div>
    ${state.me.verify && !state.me.verify.linked ? `<button class="dl-banner help-banner" id="verify-go"><span class="dl-ic">🔐</span>
      <span class="grow"><b>${t("vfTitle")}</b><small>${t("vfDesc")}</small></span><span class="help-arrow">›</span></button>` : ""}
    <div id="feed-slot"></div>
    <div id="hall-slot"></div>
    ${dlBanner()}
    ${state.me.site ? `<button class="dl-banner help-banner" id="help-go"><span class="dl-ic">❓</span>
      <span class="grow"><b>${t("helpTitle")}</b><small>${t("helpDesc")}</small></span><span class="help-arrow">›</span></button>` : ""}
    ${state.me.tickets ? `<button class="dl-banner help-banner" id="ticket-go"><span class="dl-ic">🎫</span>
      <span class="grow"><b>${t("tkTitle")}</b><small>${t("tkDesc")}</small></span><span class="help-arrow">›</span></button>` : ""}
    <div class="sect"><h3>${t("themeTitle")}</h3></div>
    <div class="themes">${THEMES.map((k) => `<button class="theme-opt th-${k} ${k === cur ? "on" : ""}" data-theme-pick="${k}">
      <span class="sw"><i></i><i></i><i></i></span><b>${t("th_" + k)}</b></button>`).join("")}</div>
    <div class="sect"><h3>${t("settings")}</h3></div>
    <div class="card set">
      ${sw('id="set-exp"', me.exp_share, t("expShare"), t("expShareDesc"))}
      ${line(t("language"), `<select id="set-lang">
          <option value="auto" ${!me.lang_manual ? "selected" : ""}>${t("langAuto")}</option>
          <option value="es" ${me.lang_manual && me.lang === "es" ? "selected" : ""}>Español</option>
          <option value="en" ${me.lang_manual && me.lang === "en" ? "selected" : ""}>English</option></select>`)}
      ${line(`🏷️ ${t("titleLabel")}`, `<button class="btn small" id="set-title">${me.title ? titleHtml(me.title) : t("titleNone")} ›</button>`)}
      ${me.google_only ? "" : me.google_linked ? line(t("googleLinked"), "")
        : line(`<span title="${t("linkGoogleDesc")}">${t("linkGoogle")}</span>`, `<button class="btn small" id="link-google">${t("linkGoogle")}</button>`)}
      ${state.appToken ? line("", `<button class="btn small" id="app-logout">${t("logout")}</button>`) : ""}
    </div>
    <details class="card set"><summary>🔊 ${t("soundTitle")}<small>${t("soundDesc")}</small></summary>
      ${sw('id="set-fx"', sfx.fx, t("soundFx"))}
      ${line(t("soundVol"), `<input type="range" id="set-fx-vol" min="0" max="1" step="0.05" value="${sfx.fxVol}">`)}
      ${sw('id="set-cries"', sfx.cries, t("soundCries"))}
      ${line(t("soundVol"), `<input type="range" id="set-cry-vol" min="0" max="1" step="0.05" value="${sfx.cryVol}">`)}
      ${sw('id="set-music"', me.music, t("musicOn"), t("musicDesc"))}
      ${line(t("musicGen"), `<select id="set-music-gen">
          <option value="auto" ${me.music_gen === "auto" ? "selected" : ""}>${t("musicAuto")}</option>
          ${[["1", "Gen 1 · HGSS Kanto"], ["2", "Gen 2 · HGSS Johto"], ["3", "Gen 3 · ORAS"], ["4", "Gen 4 · DPP"], ["5", "Gen 5 · BW"],
             ["6", "Gen 6 · XY"], ["7", "Gen 7 · SM"]].map(([v, l]) => `<option value="${v}" ${me.music_gen === v ? "selected" : ""}>${l}</option>`).join("")}</select>`)}
      ${line(t("musicVol"), `<input type="range" id="set-music-vol" min="0" max="1" step="0.05" value="${music.vol}">`)}
    </details>
    <details class="card set"><summary>🔔 ${t(APP_PUSH ? "alertsPush" : "alerts")}<small>${t(NATIVE ? "alertsPushDesc" : APP_PUSH ? "alertsPushDescPC" : "alertsDesc")}</small></summary>
      ${["boss", "daily", "rematch", "raid", "friends"].map((k) => sw(`data-alert="${k}"`, alertPrefs(me)[k], t("alert_" + k))).join("")}
    </details>`;
  fillFeed();
  fillShowcase();
  fillHall();
  $("#view").querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => go(b.dataset.go)));
  $("#view").querySelectorAll("[data-theme-pick]").forEach((b) => (b.onclick = () => {
    setTheme(b.dataset.themePick);
    $("#view").querySelectorAll("[data-theme-pick]").forEach((x) => x.classList.toggle("on", x === b));
    sfx.play("click");
  }));
  $("#set-exp").onchange = async () => { await act("expshare", { on: $("#set-exp").checked }); };
  $("#rename").onclick = () => {
    const wait = me.rename_at && me.rename_at * 1000 > Date.now();
    openSheet(`<h2 style="margin-top:0">${t("renameBtn")}</h2>
      <div class="muted" style="font-size:13px">${wait ? `${t("renameWait")} ${relTime(me.rename_at)}` : t("renameDesc")}</div>
      ${wait ? "" : `<div class="field"><input id="rn-name" maxlength="20" autocomplete="off" value="${esc(me.name)}"></div>
      <div class="row"><button class="btn primary" id="rn-ok">${t("renameSave")}</button></div>`}`);
    if ($("#rn-ok")) $("#rn-ok").onclick = async () => {
      const wanted = $("#rn-name").value.trim().replace(/\s+/g, " ");
      await act("rename", { name: wanted });                       // (act reloads state.me)
      if (state.me.name === wanted) { closeSheet(); profilePage(); }
    };
  };
  if ($("#link-google")) $("#link-google").onclick = () => {
    const url = signInUrl("google", true);
    if (state.sdk) openLink(url); else openSignIn(url);           // (inside Discord: the browser links it)
  };
  if ($("#app-logout")) $("#app-logout").onclick = async () => {
    await api("/api/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: state.appToken }) }).catch(() => {});
    keep(TOKEN_KEY, null);
    location.replace(location.pathname);
  };
  if ($("#set-title")) $("#set-title").onclick = () => pickTitle(() => {
    $("#my-title").innerHTML = titleHtml(me.title);
    $("#set-title").innerHTML = `${me.title ? titleHtml(me.title) : t("titleNone")} ›`;
  });
  // the app's switches are its push notifications; everywhere else they are the Discord DMs (each keeps its own)
  document.querySelectorAll("[data-alert]").forEach((box) => (box.onchange = () => {
    alertPrefs(me)[box.dataset.alert] = box.checked;
    act("alerts", { kind: box.dataset.alert, on: box.checked, channel: APP_PUSH ? "push" : "dm" });
  }));
  if ($("#help-go")) $("#help-go").onclick = () => openLink(`${state.me.site}help?lang=${state.lang === "es" ? "es" : "en"}`);
  if ($("#ticket-go")) $("#ticket-go").onclick = ticketSheet;
  if ($("#verify-go")) $("#verify-go").onclick = verifySheet;
  if ($("#dl-go")) {
    $("#dl-go").onclick = () => openLink(state.me.site);
    $("#dl-x").onclick = () => { try { localStorage.setItem("qm_dl_hidden", "1"); } catch (e) { /* only for now */ } $("#dl-banner").remove(); };
  }
  $("#pick-avatar").onclick = async () => {
    if (!state.trainers) state.trainers = (await api("/api/trainers")).trainers;
    // ~1500 of Showdown's trainers: the well-known ones first, a search box, and more as you go
    openSheet(`<h2 style="margin-top:0">${t("avatarPick")}</h2>
      <div class="toolbar" style="margin:0 0 8px"><input id="av-q" placeholder="${t("avatarSearch")}" style="flex:1"></div>
      <div class="muted" style="font-size:12px;margin-bottom:6px" id="av-n"></div>
      <div class="avatar-grid" id="av-grid"></div>
      <div class="row" style="justify-content:center;margin-top:8px"><button class="btn" id="av-more">${t("avatarMore")}</button></div>`);
    let shown = 0, list = state.trainers;
    const draw = (reset) => {
      if (reset) { shown = 0; $("#av-grid").innerHTML = `<button class="avatar-opt" data-av=""><span>✕</span></button>`; }
      const next = list.slice(shown, shown + 60);
      $("#av-grid").insertAdjacentHTML("beforeend", next.map((a) => `<button class="avatar-opt ${a === me.avatar ? "on" : ""}" data-av="${a}" title="${a}">
        <img src="/api/trainer/${a}.png" alt="" loading="lazy" onerror="avRetry(this)"></button>`).join(""));
      shown += next.length;
      $("#av-n").textContent = `${list.length} ${t("avatarCount")}`;
      $("#av-more").style.display = shown < list.length ? "" : "none";
      $("#sheet-card").querySelectorAll("[data-av]").forEach((b) => (b.onclick = async () => {
        await api("/api/settings/avatar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: b.dataset.av }) });
        state.me = await api("/api/me"); closeSheet(); showProfile();
      }));
    };
    draw(true);
    $("#av-more").onclick = () => draw(false);
    $("#av-q").oninput = () => { clearTimeout(state.avT); state.avT = setTimeout(() => {
      const q = $("#av-q").value.trim().toLowerCase().replace(/\s+/g, "-");
      list = q ? state.trainers.filter((a) => a.includes(q)) : state.trainers; draw(true); }, 200); };
  };
  const saveMusic = async () => {
    await api("/api/settings/music", { method: "POST", headers: { "Content-Type": "application/json" },
                                       body: JSON.stringify({ on: $("#set-music").checked, gen: $("#set-music-gen").value }) });
    state.me = await api("/api/me");
  };
  $("#set-music").onchange = saveMusic;
  $("#set-fx").onchange = () => { sfx.fx = $("#set-fx").checked; if (sfx.fx) sfx.play("click"); };
  $("#set-cries").onchange = () => { sfx.cries = $("#set-cries").checked; };
  $("#set-fx-vol").onchange = () => { sfx.fxVol = Number($("#set-fx-vol").value); sfx.play("click"); };      // (a click to hear it)
  $("#set-cry-vol").onchange = () => { sfx.cryVol = Number($("#set-cry-vol").value); playCry({ cry: "/api/cry/pikachu.mp3" }); };
  $("#set-music-gen").onchange = saveMusic;
  $("#set-music-vol").oninput = () => music.setVol(Number($("#set-music-vol").value));
  $("#set-lang").onchange = async () => {
    await act("language", { lang: $("#set-lang").value });
    state.lang = state.me.lang === "en" ? "en" : "es";
    document.documentElement.lang = state.lang;
    renderTabs(); showProfile();
  };
}

// saved teams: the party as it is now, under a name; loading one puts those Pokemon back in the party, in order
async function renderTeams() {
  const el = $("#teams");
  if (!el) return;
  const d = await api("/api/teams").catch(() => null);
  if (!d || !$("#teams")) return;
  el.innerHTML = `<div class="m">${t("tmTitle")}</div>
    ${d.teams.length ? d.teams.map((tm) => `<div class="vs-player"><span><b>${esc(tm.name)}</b>
        <span class="tm-mons">${tm.members.map((m) => m.here ? sprite(m.sprite, "tm-spr") : `<span class="tm-gone" title="${t("tmGone")}">✕</span>`).join("")}</span></span>
        <span class="row"><button class="btn small primary" data-tload="${esc(tm.name)}">${t("tmLoad")}</button>
        <button class="btn small ds-danger" data-tdel="${esc(tm.name)}">✕</button></span></div>`).join("")
      : `<div class="muted" style="font-size:13px">${t("tmEmpty")}</div>`}
    <div class="toolbar" style="margin:8px 0 0"><input id="tm-name" maxlength="20" placeholder="${t("tmName")}" style="flex:1">
      <button class="btn" id="tm-save">${t("tmSave")}</button></div>
    <div class="dim" style="font-size:12px;margin-top:4px">${t("tmHint").replace("{n}", d.max)}</div>`;
  const post = async (what, name) => {
    const r = await api(`/api/teams/${what}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
    toast(r.messages || []);
    if (what === "load") { state.me = await api("/api/me"); showParty(); } else renderTeams();
  };
  el.querySelectorAll("[data-tload]").forEach((b) => (b.onclick = () => post("load", b.dataset.tload)));
  el.querySelectorAll("[data-tdel]").forEach((b) => (b.onclick = async () => { if (await askConfirm(`${t("tmDelAsk")} ${b.dataset.tdel}?`)) post("delete", b.dataset.tdel); }));
  $("#tm-save").onclick = () => { const n = $("#tm-name").value.trim(); if (n) post("save", n); };
  $("#tm-name").onkeydown = (e) => { if (e.key === "Enter") $("#tm-save").click(); };
}

async function showParty() {
  if (!$("#view .pslot")) $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const { party } = await api("/api/party");
  if (!party.length) { $("#view").innerHTML = `<div class="center muted">${t("emptyParty")}</div>`; return; }
  // two columns of cards, a glow of the Pokemon's first type behind it; ◀ / ▶ change its place (the first one leads)
  $("#view").innerHTML = `<div class="pgrid">${party.map((p, i) => `<div class="pslot" style="--tc:${typeColor(p.types[0])}">
    <button class="pmon" data-id="${p.id}"><span class="pn">${i + 1}</span><span class="plv">${t("level")} ${p.level}</span>
      ${p.shiny ? `<span class="psh">✨</span>` : ""}${sprite(ani(p.sprite), "pimg")}
      <div class="pname">${esc(p.name)} ${gender(p.gender)}${p.pass_bound ? ` <span class="gift" title="${t("passBound")}">🎁</span>` : p.fav ? ' <span class="fav">♥</span>' : ""}</div>
      <div class="ptypes">${p.types.map(chip).join("")}</div>
      ${p.battle_level ? `<div class="pbl">${t("battleAt")} ${p.battle_level}</div>` : ""}
      ${p.item ? `<span class="pitem" title="${esc(p.item)}">${p.item_icon ? `<img src="${esc(p.item_icon)}" alt="">` : "•"}</span>` : ""}</button>
    <div class="porder"><button class="icon-btn" data-up="${p.slot}" title="${esc(t("moveUp"))}" ${i === 0 ? "disabled" : ""}>◀</button>
      <button class="icon-btn" data-down="${p.slot}" title="${esc(t("moveDown"))}" ${i === party.length - 1 ? "disabled" : ""}>▶</button></div></div>`).join("")}</div>
    ${state.me.busy ? `<div class="muted" style="margin-top:8px">${t("busy")}</div>` : ""}
    <div class="card" id="teams" style="margin-top:12px"></div>`;
  bindMons($("#view"));
  renderTeams();
  const move = async (a, b) => {
    $("#view").querySelectorAll(".porder .icon-btn").forEach((x) => (x.disabled = true));
    const res = await api("/api/action", { method: "POST", headers: { "Content-Type": "application/json" },
                                           body: JSON.stringify({ action: "reorder", a, b }) });
    if (res.messages && res.messages.length && !/swapped|cambiaste/i.test(res.messages.join(" "))) toast(res.messages);   // only problems
    showParty();
  };
  $("#view").querySelectorAll("[data-up]").forEach((b) => (b.onclick = () => move(Number(b.dataset.up), Number(b.dataset.up) - 1)));
  $("#view").querySelectorAll("[data-down]").forEach((b) => (b.onclick = () => move(Number(b.dataset.down), Number(b.dataset.down) + 1)));
}

async function showBox() {
  $("#view").innerHTML = `
    <div class="toolbar"><input id="q" placeholder="${esc(t("search"))}" value="${esc(state.boxQuery)}">
      <button class="btn" id="box-filters">⚙ ${t("bfTitle")}</button>
      <button class="btn" id="box-unhold-all" title="${esc(t("unholdAllHint"))}">${t("unholdAll")}</button>
      <button class="btn" id="box-mr">🗑 ${t("mrBtn")}</button>
      <button class="btn${state.me && state.me.autorelease && state.me.autorelease.on ? " primary" : ""}" id="box-ar">♻ ${t("arBtn")}</button></div>
    <div id="box-body" class="muted">${t("loading")}</div>`;
  state.boxSel = null;                                  // the mass release's picks (Map id -> rare), null: not picking
  $("#box-mr").onclick = () => { state.boxSel = state.boxSel ? null : new Map(); loadBox(); };
  $("#box-ar").onclick = () => autoReleaseSheet();
  const input = $("#q");
  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => { state.boxQuery = input.value; state.boxPage = 1; loadBox(); }, 300);
  });
  $("#box-filters").onclick = () => boxFilters((q) => { input.value = q; state.boxQuery = q; state.boxPage = 1; loadBox(); });
  $("#box-unhold-all").onclick = () => {
    openSheet(`<h2 style="margin-top:0">${t("unholdAllConfirm")}</h2><p class="muted">${t("unholdAllHint")}</p>
      <div class="row"><button class="btn primary" id="ua-yes">${t("unholdAll")}</button></div>`);
    $("#ua-yes").onclick = async () => { closeSheet(); await act("unhold", { box_all: true }); loadBox(); };
  };
  loadBox();
}

// Box pages are whole rows: about 30 Pokemon, rounded up to fill the last row of the grid at this width
// (.box cells: minmax(84px, 1fr), 8px gap).
function boxPerPage() {
  const body = $("#box-body");
  const width = (body && body.clientWidth) || 300;
  const cols = Math.max(1, Math.floor((width + 8) / (84 + 8)));
  return Math.min(60, cols * Math.max(1, Math.ceil(30 / cols)));
}

// the filter panel: builds the same text the search box takes (it can be edited there afterwards)
const BOX_NATURES = ["Adamant", "Bashful", "Bold", "Brave", "Calm", "Careful", "Docile", "Gentle", "Hardy", "Hasty", "Impish", "Jolly",
  "Lax", "Lonely", "Mild", "Modest", "Naive", "Naughty", "Quiet", "Quirky", "Rash", "Relaxed", "Sassy", "Serious", "Timid"];
const BOX_REGIONS = ["Kanto", "Johto", "Hoenn", "Sinnoh", "Unova", "Kalos", "Alola", "Galar", "Paldea"];     // boxfilter REGIONS
const BOX_STATS = [["hp", "HP"], ["atk", "Atk"], ["def", "Def"], ["spa", "SpA"], ["spd", "SpD"], ["spe", "Spe"]];
function boxFilters(apply, market = false) {
  const sel = (id, opts) => `<select id="${id}">${opts.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select>`;
  openSheet(`<h2 style="margin-top:0">⚙ ${t("bfTitle")}</h2>
    <div class="field"><label>${t("bfName")}</label><input id="bf-name" placeholder="pikachu, eevee"></div>
    <div class="field"><label>${t("bfAbility")}</label><input id="bf-ability" placeholder="levitate"></div>
    <div class="field"><label>${t("bfMove")}</label><input id="bf-move" placeholder="earthquake"></div>
    <div class="field"><label>${t("bfNature")}</label>${sel("bf-nature", [["", t("bfAny")], ...BOX_NATURES.map((n) => [n.toLowerCase(), natureText(n)])])}</div>
    <div class="field"><label>${t("bfEgg")}</label>${sel("bf-egg", [["", t("bfAny")], ...Object.entries(EGG_GROUPS[state.lang] || EGG_GROUPS.es)
      .sort((a, b) => a[1].localeCompare(b[1], state.lang)).map(([k, l]) => [k, l])])}</div>
    <div class="field"><label>${t("bfRegion")}</label>${sel("bf-region", [["", t("bfAny")], ...BOX_REGIONS.map((r, i) => [r.toLowerCase(), `${r} (Gen ${i + 1})`])])}</div>
    <div class="field"><label>${t("bfGender")}</label>${sel("bf-gender", [["", t("bfAny")], ["male", "♂"], ["female", "♀"]])}</div>
    <div class="field"><label>${t("bfPerfect")}</label>${sel("bf-perfect", [["", t("bfAny")], ...[6, 5, 4, 3, 2, 1].map((n) => [n, `${n}+`]), ["0", t("bfNone31")]])}</div>
    <div class="field"><label>${t("bfIvTotal")}</label><input id="bf-ivt" type="number" min="0" max="186" placeholder="150"></div>
    <div class="field"><label>${t("bfStatIv")} (0-31)</label><div class="bf-ivs">${BOX_STATS.map(([k, l]) => `<span>${l}</span>
      <input id="bf-${k}-min" type="number" min="0" max="31" placeholder="min" inputmode="numeric">
      <input id="bf-${k}-max" type="number" min="0" max="31" placeholder="max" inputmode="numeric">`).join("")}</div></div>
    <div class="field"><label>${t("bfLevel")}</label><div class="row"><input id="bf-lmin" type="number" min="1" max="100" placeholder="min" style="width:80px">
      <input id="bf-lmax" type="number" min="1" max="100" placeholder="max" style="width:80px"></div></div>
    ${[["ha", t("bfHA")], ["shiny", "Shiny"], ["legend", t("bfLegend")], ["baby", t("bfBaby")], ...(market ? [] : [["fav", t("bfFavs")], ["gift", t("bfGift")], ["item", t("bfHeld")]])]
      .map(([k, l]) => `<div class="field"><label>${l}</label>${sel(`bf-${k}`, [["", t("bfAny")], ["yes", t("bfOnly")], ["no", t("bfExclude")]])}</div>`).join("")}
    <div class="field"><label>${t("bfSort")}</label>${sel("bf-sort", [["", market ? t("bfSortRecent") : t("bfSlot")], ["sort:level", t("bfSortLevel")], ["sort:iv", t("bfSortIv")],
      ["sort:dex", "Pokédex"], ["sort:name", t("bfSortName")], ...(market ? [] : [["sort:recent", t("bfSortRecent")]])])}</div>
    <div class="row" style="margin-top:10px"><button class="btn primary" id="bf-apply">${t("bfApply")}</button><button class="btn" id="bf-clear">${t("bfClear")}</button></div>`);
  const v = (id) => ($(`#${id}`).value || "").trim();
  $("#bf-clear").onclick = () => { closeSheet(); apply(""); };
  $("#bf-apply").onclick = () => {
    const parts = [];
    if (v("bf-ability")) parts.push(`ability:${v("bf-ability").replace(/\s+/g, "-")}`);
    if (v("bf-move")) parts.push(`move:${v("bf-move").toLowerCase().replace(/\s+/g, "-")}`);
    if (v("bf-nature")) parts.push(`nature:${v("bf-nature")}`);
    if (v("bf-egg")) parts.push(`egg:${v("bf-egg")}`);
    if (v("bf-region")) parts.push(`region:${v("bf-region")}`);
    if (v("bf-gender")) parts.push(v("bf-gender"));
    if (v("bf-perfect")) parts.push(`${v("bf-perfect")}iv`);
    if (v("bf-ivt")) parts.push(`iv>=${v("bf-ivt")}`);
    const iv = (x) => (x === "" ? null : Math.max(0, Math.min(31, Math.round(Number(x)))));
    BOX_STATS.forEach(([k]) => {
      const lo = iv(v(`bf-${k}-min`)), hi = iv(v(`bf-${k}-max`));
      if (lo !== null && lo === hi) parts.push(`${k}:${lo}`);
      else { if (lo) parts.push(`${k}>=${lo}`); if (hi !== null && hi < 31) parts.push(`${k}<=${hi}`); }
    });
    if (v("bf-lmin")) parts.push(`lv>=${v("bf-lmin")}`);
    if (v("bf-lmax")) parts.push(`lv<=${v("bf-lmax")}`);
    [["ha", "ha"], ["shiny", "shiny"], ["legend", "legendary"], ["baby", "baby"], ["fav", "fav"], ["gift", "gift"], ["item", "item"]].forEach(([k, word]) => {
      const x = $(`#bf-${k}`) ? v(`bf-${k}`) : "";                 // "yes": only those; "no": !word, all but those
      if (x) parts.push(x === "yes" ? word : `!${word}`);
    });
    if (v("bf-sort")) parts.push(v("bf-sort"));
    const names = v("bf-name");
    closeSheet();
    apply([parts.join(" "), names].filter(Boolean).join(" "));
  };
}

async function loadBox() {
  const q = encodeURIComponent(state.boxQuery);
  const per = boxPerPage();
  if (state.boxPer && state.boxPer !== per) {           // the window changed: stay near the same Pokemon
    state.boxPage = Math.floor(((state.boxPage || 1) - 1) * state.boxPer / per) + 1;
  }
  state.boxPer = per;
  const picking = !!state.boxSel;
  const data = await api(`/api/box?q=${q}&page=${state.boxPage}&per=${per}${picking ? "&select=1" : ""}`);
  const body = $("#box-body");
  if (!body) return;
  if ($("#box-mr")) $("#box-mr").classList.toggle("primary", picking);
  if (!data.total) { body.innerHTML = `<div class="center">${t("emptyBox")}</div>`; return; }
  if (!data.matching) { body.innerHTML = `<div class="center">${t("noMatch")}</div>`; return; }
  body.className = "";
  body.innerHTML = `<div class="grid box">${data.items.map((m) => `
      <button class="card cell${picking && state.boxSel.has(m.id) ? " picked" : ""}${picking && (m.fav || m.gift || m.team) ? " nopick" : ""}" data-id="${m.id}"><span class="cell-pic">${sprite(ani(m.sprite))}${heldIcon(m)}</span>
        <div class="n"><span class="nn">${esc(m.name)}</span><span class="nmk">${m.gender === "M" ? '<span class="bxg m">♂</span>' : m.gender === "F" ? '<span class="bxg f">♀</span>' : ""}${m.shiny ? "★" : ""}${m.gift ? '<span class="gift" title="${t("passBound")}">🎁</span>' : m.fav ? '<span class="fav">♥</span>' : ""}</span></div><div class="dim" style="font-size:12px">${t("level")} ${m.level}</div></button>`).join("")}</div>
    <div class="pager"><button class="btn" id="first" ${data.page <= 1 ? "disabled" : ""}>«</button>
      <button class="btn" id="prev" ${data.page <= 1 ? "disabled" : ""}>${t("prev")}</button>
      <span class="muted">${t("page")} ${data.page} ${t("of")} ${data.pages}</span>
      <button class="btn" id="next" ${data.page >= data.pages ? "disabled" : ""}>${t("next")}</button>
      <button class="btn" id="last" ${data.page >= data.pages ? "disabled" : ""}>»</button></div>`;
  if (picking) massRelease(body, data);
  else bindMons(body);
  $("#prev").onclick = () => { state.boxPage -= 1; loadBox(); };
  $("#next").onclick = () => { state.boxPage += 1; loadBox(); };
  $("#first").onclick = () => { state.boxPage = 1; loadBox(); };
  $("#last").onclick = () => { state.boxPage = data.pages; loadBox(); };
}

// the Box's auto-release (autorelease.py): new wild catches matching every ticked condition go back at once
function autoReleaseSheet() {
  const cfg = (state.me && state.me.autorelease) || { on: false, rules: [], query: "" };
  const box = (k, label) => `<label class="ar-row"><input type="checkbox" data-ar="${k}" ${cfg.rules.includes(k) ? "checked" : ""}> ${label}</label>`;
  openSheet(`<h2 style="margin-top:0">♻ ${t("arBtn")}</h2>
    <p class="muted">${t("arDesc")}</p>
    <label class="ar-row ar-main"><input type="checkbox" id="ar-on" ${cfg.on ? "checked" : ""}> <b>${t("arOn")}</b></label>
    ${box("0iv", t("ar0iv"))}${box("noha", t("arNoha"))}${box("dup", t("arDup"))}
    <div class="field"><label>${t("arQuery")}</label><input id="ar-q" value="${esc(cfg.query || "")}" placeholder="iv<100 !nature:jolly lv<20"></div>
    <p class="dim" style="font-size:13px">🛡️ ${t("arSafe")}</p>
    <div class="row"><button class="btn primary" id="ar-save">${t("arSave")}</button></div>`);
  $("#ar-save").onclick = async () => {
    const res = await api("/api/autorelease", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      on: $("#ar-on").checked, query: $("#ar-q").value,
      rules: [...$("#sheet-card").querySelectorAll("[data-ar]")].filter((x) => x.checked).map((x) => x.dataset.ar) }) });
    toast(res.messages || []);
    if (res.autorelease && state.me) state.me.autorelease = res.autorelease;
    if (res.ok) closeSheet();
    if ($("#box-ar")) $("#box-ar").classList.toggle("primary", !!(state.me && state.me.autorelease && state.me.autorelease.on));
  };
}

// the Box's mass release: tap to pick, or a whole page / every match of the filter; one confirmation, one request
function massRelease(body, data) {
  const sel = state.boxSel, all = data.all || [], byId = new Map(all.map((x) => [x.id, x]));
  const bar = document.createElement("div");
  bar.className = "mr-bar";
  body.prepend(bar);
  const paint = () => {
    bar.innerHTML = `<div class="muted" style="font-size:13px">${t("mrHint")}</div><div class="row">
      <b>${t("mrCount").replace("{0}", sel.size)}</b>
      <button class="btn" id="mr-page">${t("mrPage")}</button>
      <button class="btn" id="mr-all">${t("mrAll").replace("{0}", all.filter((x) => !x.fav && !x.gift && !x.team).length)}</button>
      <button class="btn" id="mr-none">${t("mrNone")}</button>
      <button class="btn ds-danger" id="mr-go" ${sel.size ? "" : "disabled"}>🗑 ${t("mrGo").replace("{0}", sel.size)}</button>
      <button class="btn" id="mr-exit">${t("mrExit")}</button></div>`;
    body.querySelectorAll(".cell[data-id]").forEach((el) => el.classList.toggle("picked", sel.has(Number(el.dataset.id))));
    const pick = (list) => { list.forEach((x) => { if (x && !x.fav && !x.gift && !x.team) sel.set(x.id, x.rare); }); paint(); };
    $("#mr-page").onclick = () => pick([...body.querySelectorAll(".cell[data-id]")].map((el) => byId.get(Number(el.dataset.id))));
    $("#mr-all").onclick = () => pick(all);
    $("#mr-none").onclick = () => { sel.clear(); paint(); };
    $("#mr-exit").onclick = () => { state.boxSel = null; loadBox(); };
    $("#mr-go").onclick = () => {
      const rare = [...sel.values()].filter(Boolean).length;
      openSheet(`<h2 style="margin-top:0">${t("mrAsk").replace("{0}", sel.size)}</h2>
        <p class="muted">${t("mrWarn")}${rare ? ` <b style="color:var(--warn)">${t("mrRare").replace("{0}", rare)}</b>` : ""}</p>
        <div class="row"><button class="btn ds-danger" id="mr-yes">🗑 ${t("mrGo").replace("{0}", sel.size)}</button></div>`);
      $("#mr-yes").onclick = async () => {
        closeSheet();
        await act("release_many", { ids: [...sel.keys()] });       // refused: nothing went, the toast says why
        state.boxSel = null;
        loadBox();
      };
    };
  };
  body.querySelectorAll(".cell[data-id]").forEach((el) => (el.onclick = () => {
    const x = byId.get(Number(el.dataset.id));
    if (!x || x.fav || x.gift || x.team) return;
    if (sel.has(x.id)) sel.delete(x.id); else sel.set(x.id, x.rare);
    paint();
  }));
  paint();
}

// ---------------------------------------------------------------------------------------------- raids
async function raidAct(what, body = {}) {
  const res = await api(`/api/raid/${what}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  toast(res.messages || []);
  return res;
}

// "01:23:45" until a unix time
function clock(until) {
  const s = Math.max(0, Math.round(until - Date.now() / 1000));
  return [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map((n) => String(n).padStart(2, "0")).join(":");
}


// ---- the floor's battle: the boss against the whole team (raid_combat.py), every trainer watching the same fight ----
const RB = { floor: null, seen: -1, queued: -1, queue: [], playing: false, skew: 0, last: null, picking: null, log: [] };
const RB_LINE = 850;                                // ms per log line while a turn plays

function rbShow(g) {
  // the battle screen: while the floor is fought, and until its last turn has played for this viewer
  if (g.state === "floor") return true;
  return RB.floor === g.floor && (RB.playing || RB.queue.length || g.battle.turns.some((tn) => tn.n > RB.seen));
}

function rbBar(pct) {
  return `<div class="hpbar"><i style="width:${pct}%;background:${hpColor(pct)}"></i></div>`;
}

function rbTags(m) {
  const tags = (m.tags || []).map((tg) => `<span class="tg" style="background:${tg.color}">${esc(tg.text)}</span>`).join("");
  return tags ? `<div class="tags">${tags}</div>` : "";
}

function rbSeatHtml(s) {
  const m = s.mon;
  // each teammate on its own patch of grass, its box floating above it
  return `<div class="rb-seat ${s.me ? "me" : ""} ${s.out ? "out" : ""}" data-seat="${s.key}">
    <div class="rb-hud">
      <div class="rb-who">${esc(s.name)}${s.me ? ` <span class="dim">(${t("rbYou")})</span>` : ""}</div>
      <div class="rb-mn"><b>${esc(m.name)}</b>${m.gender === "M" ? ' <span class="g m">♂</span>' : m.gender === "F" ? ' <span class="g f">♀</span>' : ""} <span class="dim">${t("level")} ${m.level}</span></div>
      <div class="rb-types" data-types="${s.key}">${(m.types || []).map((ty) => chip(ty)).join(" ")}</div>
      <div data-bar="${s.key}">${rbBar(m.pct)}</div>
      <div class="rb-hpt" data-hpt="${s.key}">${m.hp}/${m.max_hp}</div>
      <div data-tags="${s.key}">${rbTags(m)}</div>
      <div class="rb-mark" data-mark="${s.key}">${rbMark(s)}</div></div>
    <div class="rb-pad">${sprite(m.sprite, "rb-spr")}</div></div>`;
}

// under each teammate: picked / choosing / a bot / when a fainted one comes back
function rbMark(s) {
  if (s.out) return s.back_in ? `💫 ${t("rbBackIn").replace("{n}", s.back_in)}` : "";
  return s.bot ? "🤖" : s.picked ? `✓ ${t("rbReady")}` : `… ${t("rbThinking")}`;
}

function rbBossHtml(b) {
  const m = b.boss;
  const types = m.types.map((ty) => chip(ty)).join(" ");
  return `<div class="rb-boss" data-seat="boss">
    <div class="rb-pad big">${sprite(m.sprite, "rb-bspr")}</div>
    <div class="rb-binfo"><div class="rb-mn">${m.bars != null ? `<span class="gd-bars" data-bars>×${m.bars}</span> ` : ""}<b>${esc(m.name)}</b> <span class="dim">${t("level")} ${m.level}</span> <span data-types="boss">${types}</span></div>
      <div data-bar="boss" class="rb-bbar">${rbBar(m.pct)}</div>
      <div class="row" style="gap:8px"><span class="dim" data-hpt="boss">${pctText(m.pct)}</span>
        <span class="rb-shield ${b.boss.shield ? "on" : ""}">🛡️ ${t("rdShield")}</span></div>
      <div data-tags="boss">${rbTags(m)}</div></div></div>`;
}

function rbControlsHtml(b, g) {
  const me = b.me;
  if (!me || b.over) return "";
  if (!me.alive) return `<div class="muted">${t("rbFainted")}${me.back_in ? ` ${t("rbBackIn").replace("{n}", me.back_in)}` : ""}</div>`;
  const waiting = b.waiting.length ? `${t("rbWaitFor")}: ${b.waiting.map(esc).join(", ")}` : t("rbAllIn");
  if (me.picked && RB.picking !== "change") {
    const what = me.picked.cheer ? t({ attack: "rbCheerAtk", defense: "rbCheerDef", heal: "rbCheerHeal" }[me.picked.cheer])
      : `${esc(me.picked.move)}${me.picked.z ? " (Z)" : ""}${me.picked.mega ? ` + ${t("rbMega")}` : ""}${me.picked.tera ? ` + ${t("rbTera")}` : ""}${
        me.picked.target ? ` → ${esc((b.seats.find((x) => x.key === me.picked.target) || { mon: { name: "?" } }).mon.name)}` : ""}`;
    return `<div class="row"><span>✓ ${t("rbYouPicked")}: <b>${what}</b></span><button class="btn" id="rb-change">${t("rbChange")}</button></div>
      <div class="dim" style="font-size:13px;margin-top:6px">${waiting}</div>`;
  }
  if (RB.picking && RB.picking.move) {                // who gets the ally move
    const mv = RB.picking.move;
    const seats = b.seats.filter((s) => !s.out && (mv.target !== "ally" || !s.me));
    return `<div class="m" style="font-size:15px">${esc(mv.name)} · ${t("rbWho")}</div><div class="row">
      ${seats.map((s) => `<button class="btn" data-rbt="${s.key}">${esc(s.mon.name)} <span class="dim">(${esc(s.name)})</span></button>`).join("")}
      <button class="btn ds-danger" id="rb-cancel">✕</button></div>`;
  }
  const zOn = RB.z && me.z_ready;
  const moves = me.moves.map((m0, i) => {
    // the Mega / Tera box ticked: the move as it'd hit after it (its type, power with the new STAB / ability, effectiveness)
    const m = RB.tera && m0.tera ? { ...m0, ...m0.tera } : RB.mega && m0.mega ? { ...m0, ...m0.mega } : m0;
    const eff = m.immune ? `<span class="eff e0">${m.immune === "type" ? "x0" : `🚫 ${esc(m.immune)}`}</span>`
      : m.mult != null && m.mult !== 1 ? `<span class="eff ${m.mult > 1 ? "eup" : "edown"}">${MULT_TEXT[m.mult] || `x${m.mult}`}</span>` : "";
    const ally = ["ally", "self_or_ally", "team", "allies"].includes(m.target);
    const low = m.max_pp && m.pp <= m.max_pp / 4 ? (m.pp ? " low" : " none") : "";
    return `<button class="btn mvb mv2 rb-move" data-rbm="${i}" ${(zOn ? m.z : m.ok) ? "" : "disabled"} style="--mt:${typeColor(m.type)}">
      <span class="mvn">${esc(zOn && m.z ? m.z : m.name)}</span>${eff}${zOn && m.z ? "" : moveTipQ(`rb${i}`, { ...m, cls: m.class, acc: m.acc })}
      <span class="mvi"><span class="mty" style="background:${typeColor(m.type)}">${esc(m.type || "")}</span>${m.power ? `<span class="mpow${m.base && m.power !== m.base ? (m.power > m.base ? " up" : " down") : ""}"${m.stab || (m.base && m.power !== m.base) ? ` title="${[m.stab ? `STAB ×${m.stab}` : "", m.base ? `${t("mvBase")} ${m.base}` : ""].filter(Boolean).join(" · ")}"` : ""}>${t("mvPow")} ${m.power}${m.stab ? `<i class="mstab">STAB${m.stab !== 1.5 ? ` ×${m.stab}` : ""}</i>` : ""}</span>` : ""}
        <span class="mpp${low}">PP ${m.pp}/${m.max_pp}</span>${ally ? "<span>🤝</span>" : ""}</span></button>`;
  }).join("");
  // who a move aimed at one Pokemon hits: the boss, or (as in doubles) a teammate
  const others = b.seats.filter((s) => !s.out && !s.me);
  if (RB.target && !others.some((s) => s.key === RB.target)) RB.target = null;
  const target = `<label class="rb-target">🎯 ${t("rbTarget")} <select id="rb-target"><option value="">${esc(b.boss.name)} (${t("rbFoe")})</option>
      ${others.map((s) => `<option value="${s.key}" ${RB.target === s.key ? "selected" : ""}>${esc(s.mon.name)} (${esc(s.name)})</option>`).join("")}</select></label>`;
  const mega = me.mega_ready ? `<label class="toggle"><input type="checkbox" id="rb-mega" ${RB.mega ? "checked" : ""}> ${t("rbMega")}</label>` : "";
  const zt = me.z_ready ? `<label class="toggle"><input type="checkbox" id="rb-z" ${RB.z ? "checked" : ""}> Z-Move</label>` : "";
  const orb = `${t("rdOrb")}: ${g.tera_charges ? `${"◆".repeat(Math.min(me.charges, g.tera_charges))}${"◇".repeat(Math.max(0, g.tera_charges - me.charges))}` : me.tera_used ? "" : "◆"}${me.tera_used ? " ✓" : ""}`;
  const tera = me.tera_ready ? `<label class="toggle"><input type="checkbox" id="rb-tera" ${RB.tera ? "checked" : ""}> ${t("rbTera")} ${me.tera_type ? chip(me.tera_type) : ""}</label>` : "";
  const cheers = me.cheers > 0 ? `<div class="row" style="margin-top:6px">${[["attack", "rbCheerAtk"], ["defense", "rbCheerDef"], ["heal", "rbCheerHeal"]]
      .map(([k, label]) => `<button class="btn" data-rbc="${k}">📣 ${t(label)}</button>`).join("")}<span class="dim">${t("rdCheers")}: ${me.cheers}</span></div>` : "";
  return `<div class="row" style="margin-bottom:6px">${target}</div><div class="rb-moves">${moves}</div>
    <div class="row" style="margin-top:6px"><span>${orb}</span>${tera}${mega}${zt}</div>${cheers}
    <div class="dim" style="font-size:12px;margin-top:6px">${waiting} · ${t("rbAuto")}</div>`;
}

function rbBind(b, g, draw) {
  const me = b.me;
  const send = async (what, body) => { RB.picking = null; RB.tera = RB.mega = RB.z = false; await raidAct(what, body); draw(); };
  const extras = () => ({ tera: !!RB.tera, mega: !!RB.mega, z: !!RB.z });
  const on = (sel, fn) => { const el = $(sel); if (el) el.onclick = fn; };
  on("#rb-change", () => { RB.picking = "change"; rbControls(b, g, draw); });
  on("#rb-cancel", () => { RB.picking = null; rbControls(b, g, draw); });
  const tera = $("#rb-tera");
  const mega = $("#rb-mega");
  // (one or the other; the moves are drawn again as they'd hit with it)
  if (tera) tera.onchange = () => { RB.tera = tera.checked; if (tera.checked) RB.mega = false; rbControls(b, g, draw); };
  if (mega) mega.onchange = () => { RB.mega = mega.checked; if (mega.checked) RB.tera = false; rbControls(b, g, draw); };
  const zb = $("#rb-z");
  if (zb) zb.onchange = () => { RB.z = zb.checked; rbControls(b, g, draw); };      // the buttons show the Z-Moves
  const tsel = $("#rb-target");
  if (tsel) tsel.onchange = () => { RB.target = tsel.value || null; };
  bindMoveTips(document);
  document.querySelectorAll("[data-rbm]").forEach((el) => (el.onclick = () => {
    const mv = me.moves[Number(el.dataset.rbm)];
    if (mv.target === "ally" || mv.target === "self_or_ally") {       // a move only for teammates: who?
      RB.picking = { move: mv }; rbControls(b, g, draw); return;
    }
    send("move", { move: mv.slug, target: mv.target === "foe_or_ally" ? RB.target : null, ...extras() });
  }));
  document.querySelectorAll("[data-rbt]").forEach((el) => (el.onclick = () =>
    send("move", { move: RB.picking.move.slug, target: el.dataset.rbt || null, ...extras() })));
  document.querySelectorAll("[data-rbc]").forEach((el) => (el.onclick = () => send("cheer", { kind: el.dataset.rbc })));
}

function rbControls(b, g, draw) {
  const el = $("#rb-controls");
  if (!el) return;
  el.innerHTML = RB.playing ? "" : rbControlsHtml(b, g);
  rbBind(b, g, draw);
}

function rbLog(lines) {
  RB.log = [...RB.log, ...lines].slice(-8);
  const el = $("#rb-log");
  if (el) { el.innerHTML = RB.log.map((l) => `<div>${fmt(l)}</div>`).join(""); el.scrollTop = el.scrollHeight; }
}

function rbSetHp(key, cur, max, bars) {
  if (key === "boss" && bars != null) {                      // the guild boss: its bars broken, "xN"
    const el = document.querySelector("[data-bars]");
    if (el && el.textContent !== `×${bars}`) { el.textContent = `×${bars}`; el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop"); }
  }
  const pct = Math.max(0, Math.min(100, Math.round((1000 * cur) / Math.max(1, max)) / 10));
  const bar = document.querySelector(`[data-bar="${key}"] i`);
  if (bar) { bar.style.width = `${pct}%`; bar.style.background = hpColor(pct); }
  const txt = document.querySelector(`[data-hpt="${key}"]`);
  if (txt) txt.textContent = key === "boss" ? pctText(pct) : `${cur}/${max}`;
  const card = document.querySelector(`[data-seat="${key}"]`);
  if (card) card.classList.toggle("out", cur <= 0);
}

function rbFlash(key, cls) {
  const el = document.querySelector(`[data-seat="${key}"]`);
  if (!el) return;
  el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls);
  setTimeout(() => el.classList.remove(cls), 700);
}

const rbSleep = (ms) => new Promise((r) => setTimeout(r, ms));

// the games' ability banner: "Gyarados / Intimidate" slides in, the boss's from the right, the team's from the left
function rbAbility([_i, key, who, name]) {
  const el = document.querySelector(`.rb-abil.${key === "boss" ? "ab-boss" : "ab-team"}`);
  if (!el) return;
  el.innerHTML = `<span class="who">${esc(who)}</span><span class="nm">${esc(name)}</span>`;
  el.classList.remove("show"); void el.offsetWidth; el.classList.add("show");
  if (typeof sfx !== "undefined") sfx.play("ability");
  clearTimeout(el._hide); el._hide = setTimeout(() => el.classList.remove("show"), 1900);
}

function rbLooks(looks) {
  // a Mega Evolution, Transform, a form change...: the sprite and the name follow
  Object.entries(looks || {}).forEach(([key, [src, name, tags, types]]) => {
    const el = $(`[data-seat="${key}"]`);
    if (!el) return;
    const ty = $(`[data-types="${key}"]`);
    if (ty && types) { const html = types.map((x) => chip(x)).join(" "); if (ty.innerHTML !== html) ty.innerHTML = html; }
    const tg = $(`[data-tags="${key}"]`);
    if (tg && tags) { const html = rbTags({ tags }); if (tg.innerHTML !== html) tg.innerHTML = html; }
    const img = el.querySelector(".rb-spr, .rb-bspr");
    if (img && src && img.getAttribute("src") !== src) img.setAttribute("src", src);
    const nm = el.querySelector(".rb-mn b");
    if (nm && name && nm.textContent !== name) nm.textContent = name;
  });
}

async function rbPlay(b, g, draw) {
  // the turns that came in, one event at a time: the actor steps up, its lines show, the HP bars move
  if (RB.playing) return;
  RB.playing = true;
  rbControls(b, g, draw);
  while (RB.queue.length) {
    const turn = RB.queue.shift();
    if (turn.n > 0) rbLog([`— ${t("rbTurn")} ${turn.n} —`]);
    for (const ev of turn.events) {
      if (state.tab !== "raid" || !$("#rb")) { RB.queue = []; break; }
      if (ev.actor) rbFlash(ev.actor, ev.actor === "boss" ? "go-down" : "go-up");
      // the HP bars move with the first line that changes HP (the hit), not after the lines that follow it
      // (Dragon Ascent's stat drops, a Berry...); an action with no such line moves them at its end
      let moved = false;
      const moveHp = () => {
        if (moved) return;
        moved = true;
        Object.entries(ev.hp).forEach(([key, [cur, max, bars]]) => {
          const prev = RB.last && RB.last[key];
          if (prev && (cur < prev[0] || bars > prev[2])) rbFlash(key, "hit");
          else if (prev && cur > prev[0]) rbFlash(key, "heal");
          rbSetHp(key, cur, max, bars);
        });
      };
      if (ev.start) {                                     // how everyone stood before this event's first line
        const [hp0, tags0, looks0] = ev.start;
        Object.entries(hp0).forEach(([key, [cur, max, bars]]) => rbSetHp(key, cur, max, bars));
        Object.entries(tags0).forEach(([key, tags]) => {
          const tg = $(`[data-tags="${key}"]`);
          if (tg) { const html = rbTags({ tags }); if (tg.innerHTML !== html) tg.innerHTML = html; }
        });
        rbLooks(Object.fromEntries(Object.entries(looks0 || {}).map(([k, [src, name, types]]) => [k, [src, name, null, types]])));
        RB.last = hp0;
      }
      const banners = ev.abilities || [];
      const steps = ev.steps || [];                       // how everyone stood after the lines that changed something
      for (const [li, line] of ev.lines.entries()) {
        const ab = banners.find((x) => x[0] === li);
        if (ab) { rbAbility(ab); await rbSleep(500); }            // the banner first, then its effect (as in singles)
        rbLog([line]);
        const step = steps.find((x) => x[0] === li);
        if (step) {                                       // a multi-hit move hit by hit, drops one at a time
          moved = true;
          Object.entries(step[1]).forEach(([key, [cur, max, bars]]) => {
            const prev = RB.last && RB.last[key];
            if (prev && (cur < prev[0] || bars > prev[2])) rbFlash(key, "hit");
            else if (prev && cur > prev[0]) rbFlash(key, "heal");
            rbSetHp(key, cur, max, bars);
          });
          RB.last = step[1];
          Object.entries(step[2]).forEach(([key, tags]) => {
            const tg = $(`[data-tags="${key}"]`);
            if (tg) { const html = rbTags({ tags }); if (tg.innerHTML !== html) tg.innerHTML = html; }
          });
          if (step[3]) rbLooks(Object.fromEntries(Object.entries(step[3]).map(([k, [src, name, types]]) => [k, [src, name, null, types]])));
        } else if (li === ev.hp_line && !steps.length) moveHp();    // (older turns: the server marks the hit line)
        await rbSleep(RB_LINE);
      }
      if (!steps.length) moveHp(); else Object.entries(ev.hp).forEach(([key, [cur, max, bars]]) => rbSetHp(key, cur, max, bars));
      rbLooks(ev.looks);                                  // sprites, names, stat changes and status as this action left them
      RB.last = ev.hp;
      if (!ev.lines.length) await rbSleep(200);
    }
    RB.seen = Math.max(RB.seen, turn.n);
  }
  RB.playing = false;
  draw();
}

function rbDraw(d, g, draw) {
  const b = g.battle;
  RB.skew = b.now - Date.now() / 1000;
  const fresh = RB.floor !== g.floor || !$("#rb");
  if (fresh) {
    const newFloor = RB.floor !== g.floor;
    RB.floor = g.floor;
    if (newFloor) { RB.log = []; RB.picking = null; RB.tera = RB.mega = RB.z = false; RB.target = null; RB.queue = []; RB.playing = false; RB.queued = -1; }
    // a fresh screen starts from where the fight is now; only a floor that just opened plays its opening
    const latest = b.turns.length ? b.turns[b.turns.length - 1] : null;
    if (newFloor) {
      RB.seen = latest && latest.n === 0 ? -1 : (latest ? latest.n : -1);
      if (latest && latest.n > 0) RB.log = latest.events.flatMap((e) => e.lines).slice(-8);
    } else if (latest) {                                   // (back on the tab: the cards show the fight as it is now,
      RB.queue = []; RB.playing = false;                   //  so a turn that came in meanwhile isn't replayed over them)
      RB.seen = Math.max(RB.seen, latest.n); RB.queued = Math.max(RB.queued, latest.n);
    }
    RB.last = null;
    $("#raid-panel").innerHTML = `<div class="card rb" id="rb">
      <div class="row rb-head"><span class="m">${t("rdFloor")} ${g.floor + 1}/${g.floors} <span style="color:var(--warn)">${"★".repeat(d.floor_stars || d.stars)}</span></span>
        <span class="dim">${t("rbTurn")} <b data-rbturn>${b.turn}</b>/<span data-rbmax>${b.turns_max}</span></span>
        <span class="rb-clockbox">⏱ <b class="rb-timer" data-until="${b.deadline}">${Math.max(0, Math.ceil(b.deadline - b.now))}</b>s</span></div>
      <div class="rb-arena">
        ${rbBossHtml(b)}
        <div class="rb-team">${b.seats.map(rbSeatHtml).join("")}</div>
        <div class="rb-abil ab-team"></div><div class="rb-abil ab-boss"></div></div>
      <div class="rb-log log" id="rb-log"></div>
      <div id="rb-controls"></div></div>`;
    rbLog([]);
    if (RB.seen >= 0 || !b.turns.length) {             // the bars as they are now
      b.seats.forEach((s) => rbSetHp(s.key, s.mon.hp, s.mon.max_hp));
      RB.last = Object.fromEntries([["boss", [b.boss.cur, b.boss.max, b.boss.bars]], ...b.seats.map((s) => [s.key, [s.mon.hp, s.mon.max_hp]])]);
    }
  }
  const unseen = b.turns.filter((tn) => tn.n > Math.max(RB.seen, RB.queued));   // never one twice (a poll mid-playback)
  RB.queue.push(...unseen);
  if (unseen.length) RB.queued = unseen[unseen.length - 1].n;
  // what isn't animated: the timer, the turn, who picked, the shield, the controls
  const tm = $(".rb-timer");
  if (tm) tm.dataset.until = b.deadline;
  const tn = $("[data-rbturn]");
  if (tn) tn.textContent = b.turn;
  if (!RB.playing && !RB.queue.length) {
    rbLooks(Object.fromEntries([["boss", [b.boss.sprite, b.boss.name, b.boss.tags, b.boss.types]], ...b.seats.map((s) => [s.key, [s.mon.sprite, s.mon.name, s.mon.tags, s.mon.types]])]));
    b.seats.forEach((s) => {
      const mark = $(`[data-mark="${s.key}"]`);
      if (mark) mark.textContent = rbMark(s);
      const tags = $(`[data-tags="${s.key}"]`);
      if (tags) tags.innerHTML = rbTags(s.mon);
      rbSetHp(s.key, s.mon.hp, s.mon.max_hp);
    });
    rbSetHp("boss", b.boss.cur, b.boss.max, b.boss.bars);
    RB.last = Object.fromEntries([["boss", [b.boss.cur, b.boss.max, b.boss.bars]], ...b.seats.map((s) => [s.key, [s.mon.hp, s.mon.max_hp]])]);
    const bt = $('[data-tags="boss"]');
    if (bt) bt.innerHTML = rbTags(b.boss);
    const sh = $(".rb-shield");
    if (sh) sh.classList.toggle("on", !!b.boss.shield);
    const tmax = $("[data-rbmax]");
    if (tmax) tmax.textContent = b.turns_max;
    const before = $("#rb-controls").dataset.sig, sig = JSON.stringify([b.turn, b.me && b.me.picked, b.waiting, RB.picking, b.me && b.me.alive]);
    if (before !== sig) { $("#rb-controls").dataset.sig = sig; rbControls(b, g, draw); }
  }
  if (RB.queue.length) rbPlay(b, g, draw);
}

function raidFriendsHtml(g) {
  // the leader's friends, playing now first: one tap to invite
  const fr = ((state.friends && state.friends.friends) || []).filter((f) => !g.members.some((m) => m.id === f.id));
  if (!fr.length) return "";
  const invited = new Set(g.invited || []);
  return `<div class="dim" style="font-size:13px">${t("frFriendsInvite")}</div><div class="row" style="flex-wrap:wrap">${fr.map((f) => `<button class="btn small" data-rinv="${f.id}" ${invited.has(f.id) ? "disabled" : ""}>
      ${f.doing === "offline" ? "○" : "●"} ${esc(f.name)}${invited.has(f.id) ? " ✓" : ""}</button>`).join("")}</div>`;
}

async function showRaid() {
  clearInterval(state.raidPoll);
  await loadFriends();                                         // the leader's quick invites
  state.rdFriendT = 0;
  const draw = async () => {
    if (state.tab !== "raid" || !$("#raid-panel")) { clearInterval(state.raidPoll); return; }
    const d = await api(`/api/raid${RB.floor != null ? `?since=${RB.seen}` : ""}`);
    if (++state.rdFriendT % 8 === 0 && d.group && d.group.state === "lobby") loadFriends();     // who's online, now and then
    const g = d.group;
    if (state.tab !== "raid" || !$("#raid-panel")) return;
    if (g && g.battle && rbShow(g)) { rbDraw(d, g, draw); return; }
    RB.floor = null;
    const stars = "★".repeat(d.stars);
    const floors = d.floors.map((f, i) => `<div class="rd-floor ${g && g.state !== "lobby" && i < g.floor ? "past" : ""} ${g && i === g.floor && g.state !== "lobby" ? "now" : ""}">
        ${f.sprite ? sprite(f.sprite, "rd-spr") : `<div class="rd-q">?</div>`}<div class="dim" style="font-size:11px">${t("rdFloor")} ${i + 1}</div>
        <div style="font-size:12px">${esc(f.name)}</div><div class="rar r-${f.tier === "very_rare" ? "epic" : f.tier}">${esc(f.tier_label)}</div>
        <div class="dim" style="font-size:11px">${t("level")} ${f.level}</div>${f.tera ? chip(f.tera) : ""}</div>`).join("");
    let body = "";
    if (!g) {
      const q = d.queue;
      const inv = d.invites.length ? `<h2>${t("rdInvites")}</h2>${d.invites.map((i) => `<div class="row"><b>${esc(i.leader)}</b>
              <button class="btn primary" data-rjoin="${i.id}">${t("rdJoin")}</button></div>`).join("")}` : "";
      body = !d.open ? `<div class="muted">${t("rdClosed")}</div>${inv}`       // a guild mate's boss invite works any time
        : d.done ? `<div class="muted">${t("rdDone")} ${relTime(d.ends)}.</div>
           ${d.invites.length ? `<h2>${t("rdInvites")}</h2><div class="muted" style="font-size:13px">${t("rdHelper")}</div>
             ${d.invites.map((i) => `<div class="row"><b>${esc(i.leader)}</b>
              <button class="btn primary" data-rjoin="${i.id}">${t("rdJoin")}</button></div>`).join("")}` : ""}`
        : `${d.invites.length ? `<h2>${t("rdInvites")}</h2>${d.invites.map((i) => `<div class="row"><b>${esc(i.leader)}</b>
              <button class="btn primary" data-rjoin="${i.id}">${t("rdJoin")}</button></div>`).join("")}` : ""}
           <h2>${t("rdQueue")}</h2>
           ${q.me ? `<div class="rd-searching">🔎 ${t("rdSearching")} <span class="dim">(${q.count} ${t("rdInQueue")})</span></div>
               <div class="dim" style="font-size:12px">${t("rdQueueHint").replace("{size}", d.rules.size)}</div>
               <div class="row" style="margin-top:8px"><button class="btn" id="rd-unqueue">${t("rdUnqueue")}</button></div>`
             : `<div class="muted" style="font-size:13px">${t("rdQueueHint").replace("{size}", d.rules.size)}</div>
               <div class="row" style="margin-top:8px">${d.last ? `<button class="btn primary" id="rd-queue-last">${sprite(d.last.sprite, "rd-mini")} ${fillTpl(t("rdFindWith"), esc(d.last.name) + (d.last.shiny ? " ★" : ""))}</button>` : ""}
                 <button class="btn ${d.last ? "" : "primary"}" id="rd-queue">${t(d.last ? "rdFindOther" : "rdFind")}</button></div>`}
           <h2>${t("rdWithFriends")}</h2>
           <div class="row"><button class="btn" id="rd-create">${t("rdCreate")}</button></div>`;
    } else {
      const mem = g.members.map((m) => `<div class="rd-mem">${m.mon ? sprite(m.mon.sprite, "rd-mon") : `<div class="rd-mon rd-q">?</div>`}
          <div><div><b>${esc(m.name)}</b>${m.id === g.leader ? " 👑" : ""} ${titleHtml(m.title)}</div>
          ${m.mon ? `<div style="font-size:13px">${esc(m.mon.name)}${m.mon.shiny ? " ★" : ""} <span class="dim">${t("level")} ${m.mon.level}</span></div>` : ""}
          <span class="dim" style="font-size:12px">${g.state === "lobby" ? (m.picked ? `✓ ${t("rdPicked")}` : t("rdNoPick"))
            : m.out ? t("rdOut")
            : g.state === "cleared" ? (m.threw == null ? "…" : m.threw ? `✓ ${t("rdCaught")}` : `✗ ${t("rdEscaped")}`) : ""}</span></div></div>`).join("")
        + (g.state === "lobby" ? Array.from({ length: d.rules.size - g.members.length }, () => `<div class="rd-mem dim"><div class="rd-mon rd-q">🤖</div>${t("rdBot")}</div>`).join("")
          : g.bots.map((b) => `<div class="rd-mem dim"><div class="rd-mon rd-q">🤖</div>${esc(b)}</div>`).join(""));
      let act = "";
      if (g.state === "lobby") {
        act = `<div class="row"><button class="btn" id="rd-pick">${t("rdPick")}</button>
            ${g.me_leader ? `<button class="btn primary" id="rd-start">${t("rdStart")}</button>` : `<span class="muted">${t("rdWaitLeader")}</span>`}
            <button class="btn ds-danger" id="rd-leave">${t("rdLeave")}</button></div>
          ${g.me_leader && g.mates ? `<h2>${t("rdInvite")}</h2>${g.mates.length ? `<div class="row" style="flex-wrap:wrap">${g.mates.map((m) =>
              `<button class="btn small" data-rinv="${m.id}" ${!m.free || (g.invited || []).includes(m.id) ? "disabled" : ""}>${esc(m.name)}${m.free ? "" : ` · ${t("gdBossTriedShort")}`}</button>`).join("")}</div>`
              : `<div class="dim">-</div>`}`
            : g.me_leader ? `<h2>${t("rdInvite")}</h2>${raidFriendsHtml(g)}<div class="row"><input id="rd-q" placeholder="${t("rdSearch")}"></div><div id="rd-found" class="row"></div>` : ""}`;
      } else if (g.state === "ready" || g.state === "floor") {
        act = `<div class="row" style="margin-top:8px"><button class="btn primary" id="rd-fight">${t("rdFight")} ${g.floor + 1}</button></div>`;
      } else if (g.state === "cleared") {
        act = `<h2>${t("rdCleared")}</h2>${g.floor_mon ? `<div class="row">${sprite(g.floor_mon.sprite, "rd-spr")}<b>${esc(g.floor_mon.name)}</b></div>` : ""}
          <div class="row">${g.thrown || g.helper ? "" : `<button class="btn primary" id="rd-throw">${t("rdThrow")}</button>`}
            <button class="btn" id="rd-next">${t("rdNextFloor")}</button></div>
          ${g.helper ? `<div class="muted" style="font-size:13px">${t("rdHelper")}</div>` : ""}
          ${g.members.some((m) => m.threw == null && !m.helper) ? `<div class="muted" style="font-size:13px">${t("rdWaitThrows")}</div>` : ""}`;
      } else {
        const gr = g.guild_boss && g.guild_boss.result;
        act = gr ? `<h2>👹 ${t("gdBossOver")}</h2><div class="gd-bars" style="font-size:22px">×${gr.bars}</div>
            <div>${fillTpl(t("gdBossDealt"), Number(gr.damage).toLocaleString(state.lang))}</div>
            <div class="row" style="margin-top:8px"><button class="btn" id="rd-leave">${t("rdLeave")}</button><button class="btn primary" id="rd-toguild">🏰 ${t("nav_guild")}</button></div>`
          : `<h2>${g.state === "done" ? t("rdWon") : t("rdLost")}</h2><button class="btn" id="rd-leave">${t("rdLeave")}</button>`;
      }
      body = `<h2>${g.guild_boss ? `👹 ${t("gdBoss")}` : `${t("rdGroup")} · ${t("rdFloor")} ${Math.min(g.floor + 1, g.floors)}/${g.floors}`}</h2><div class="rd-mems">${mem}</div>${act}
        ${g.caught.length ? `<div class="muted" style="margin-top:8px">${t("rdYourCatches")}: ${g.caught.map(esc).join(", ")}</div>` : ""}
        ${g.drops.length ? `<div class="muted" style="margin-top:6px">${t("rdYourItems")}:<br>${g.drops.map(fmt).join("<br>")}</div>` : ""}`;
    }
    const keepQ = $("#rd-q") ? $("#rd-q").value : "";
    const focused = document.activeElement && document.activeElement.id === "rd-q";
    const until = d.open ? d.closes : d.opens;
    // the panel is only rebuilt when something in it changed (the countdown ticks by itself): rebuilding it every poll
    // emptied the invite search for a moment and threw phones back to the top of the page
    const gb = !g && d.guild;                                  // the guild's weekly boss, also fought from here
    const gbCard = gb ? `<div class="card gd-boss" style="margin-top:10px"><h3 style="margin:0 0 6px">👹 ${t("gdBoss")}</h3>
        <div class="row" style="gap:10px;align-items:center">${gb.sprite ? sprite(gb.sprite, "gd-boss-spr") : ""}<div style="flex:1;min-width:0">
          <div><b>${esc(gb.name || "?")}</b> <span class="dim">${t("level")} ${gb.level}</span> ${(gb.types || []).map((ty) => chip(ty)).join(" ")}</div>
          <div class="row" style="gap:8px;align-items:center"><span class="gd-bars">×${gb.bars}</span>
            <div class="gd-xp gd-hp" style="flex:1"><i style="width:${Math.round((100 * gb.bar_left) / gb.bar_size)}%"></i></div></div></div></div>
        <div class="dim" style="font-size:12px;margin:6px 0">${fillTpl(t("gdBossHint"), gb.turns)}</div>
        <div class="row" style="gap:8px;flex-wrap:wrap">${gb.tried ? `<span class="good">✓ ${t("gdBossTried")}</span>`
          : `<button class="btn primary" id="rd-guild">⚔️ ${t("gdBossFight")}</button>`}
          <button class="btn" id="rd-guildpage">🏰 ${t("nav_guild")}</button></div></div>` : "";
    const html = d.guild_boss ? `<div class="card" style="margin-top:10px"><div class="row" style="gap:10px">${floors}</div>
        <div class="muted" style="font-size:12px;margin-top:6px">${fillTpl(t("gdBossHint"), d.rules.turns)}</div></div>
      <div class="card" style="margin-top:10px">${body}</div>` : `<div class="card rd-clock ${d.open ? "open" : ""}"><div class="dim">${d.open ? t("rdClosesIn") : t("rdNextIn")}</div>
        <div class="rd-count" data-until="${until}"></div>
        <div class="rd-looking">👥 <b>${d.queue.count}</b> ${t("rdLooking")}</div></div>${gbCard}
      <div class="card" style="margin-top:10px">${body}</div>
      <div class="card" style="margin-top:10px"><div class="row" style="justify-content:space-between">
        <div class="m" style="font-size:18px">${t("rdNow")} <span style="color:var(--warn)">${stars}</span></div></div>
      <div class="rd-floors">${floors}</div>
      <div class="muted" style="font-size:12px;margin-top:6px">${t("rdRules").replace("{turns}", d.rules.turns).replace("{tera}", d.rules.tera).replace("{cheers}", d.rules.cheers)}</div></div>`;
    if (html === state.rdHtml && $("#raid-panel .rd-count")) return;
    state.rdHtml = html;
    const scrollY = window.scrollY, found = $("#rd-found") ? $("#rd-found").innerHTML : "";
    $("#raid-panel").innerHTML = html;
    const cnt = $("#raid-panel .rd-count");
    if (cnt) cnt.textContent = clock(until);
    if ($("#rd-found") && found) $("#rd-found").innerHTML = found;
    document.querySelectorAll("[data-rinv]").forEach((b) => (b.onclick = async () => { b.disabled = true; await raidAct("invite", { id: b.dataset.rinv }); draw(); }));
    window.scrollTo(0, scrollY);
    if ($("#rd-q")) { $("#rd-q").value = keepQ; if (focused) $("#rd-q").focus({ preventScroll: true }); }
    const on = (sel, fn) => { const el = $(sel); if (el) el.onclick = fn; };
    on("#rd-create", async () => { await raidAct("create"); draw(); });
    on("#rd-unqueue", async () => { await raidAct("unqueue"); draw(); });
    on("#rd-queue", async () => {
      pickAnyMon(async (where, id) => { if (id) { await raidAct("queue", { id }); draw(); } });     // party or box
    });
    on("#rd-queue-last", async () => { await raidAct("queue", { id: d.last.id }); draw(); });     // the one brought last time
    on("#rd-leave", async () => { await raidAct("leave"); draw(); });
    on("#rd-start", async () => { await raidAct("start"); draw(); });
    on("#rd-throw", async () => { const res = await raidAct("throw"); draw();
      if (res && res.pokemon_id) (res.mon ? caughtBox(res.mon, res.pokemon_id) : openPokemon(res.pokemon_id)); });
    on("#rd-next", async () => { await raidAct("next"); draw(); });
    on("#rd-toguild", async () => { await raidAct("leave"); go("guild"); });
    on("#rd-guild", async () => { await raidAct("guild"); draw(); });         // its lobby, right here
    on("#rd-guildpage", () => go("guild"));
    on("#rd-pick", async () => {
      pickAnyMon(async (where, id) => { if (id) { await raidAct("pick", { id }); draw(); } });      // party or box
    });
    on("#rd-fight", async () => { await raidAct("fight"); draw(); });
    document.querySelectorAll("[data-rjoin]").forEach((b) => (b.onclick = async () => { await raidAct("join", { group: Number(b.dataset.rjoin) }); draw(); }));
    if ($("#rd-q") && !$("#rd-q").dataset.bound) {
      $("#rd-q").dataset.bound = "1";
      const search = async () => {
        const res = await api("/api/raid/search", { method: "POST", headers: { "Content-Type": "application/json" },
                                                    body: JSON.stringify({ q: $("#rd-q").value.trim() }) });
        const people = [...res.online.map((p) => ({ ...p, online: true })), ...res.found.filter((f) => !res.online.some((o) => o.id === f.id))];
        $("#rd-found").innerHTML = people.map((p) => `<button class="btn" data-rinv="${p.id}">${t("rdInvite")} ${esc(p.name)}${p.online ? " ●" : ""}</button>`).join("");
        document.querySelectorAll("[data-rinv]").forEach((b) => (b.onclick = async () => { await raidAct("invite", { id: b.dataset.rinv }); }));
      };
      $("#rd-q").oninput = () => { clearTimeout(state.rdSearchT); state.rdSearchT = setTimeout(search, 300); };
      search();
    }
  };
  $("#view").innerHTML = `<div id="raid-panel"><div class="muted">${t("loading")}</div></div>`;
  state.rdHtml = null;
  await draw();
  state.raidPoll = setInterval(draw, 2000);
  clearInterval(state.raidClock);                   // the big countdown ticks every second
  state.raidClock = setInterval(() => {
    if (state.tab !== "raid") { clearInterval(state.raidClock); return; }
    const el = $(".rd-count");
    if (el) el.textContent = clock(Number(el.dataset.until));
    const tm = $(".rb-timer");
    if (tm) tm.textContent = Math.max(0, Math.ceil(Number(tm.dataset.until) - (Date.now() / 1000 + RB.skew)));
  }, 1000);
}

// ---------------------------------------------------------------------------------------------- missions & lottery
async function showMissions() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/missions");
  const bar = (m) => `<div class="ms-bar"><i style="width:${Math.round((100 * m.progress) / m.goal)}%"></i></div>`;
  const card = (m) => `<div class="card ms ${m.done ? "done" : ""}">
      ${m.sprite ? sprite(m.sprite, "ms-spr") : `<span class="ms-tier t-${m.tier}"></span>`}
      <div class="ms-main"><div class="m">${esc(m.kind === "catch_legend" ? m.text.replace(/ \(.*\)$/, "") : m.text)}</div>
        ${m.types.length ? `<div class="d">${t("msLegendHint")} ${m.types.map(chip).join("")}</div>` : ""}
        ${bar(m)}<div class="dim" style="font-size:12px">${m.done ? `✓ ${t("msDone")}` : `${m.progress} / ${m.goal}`}${m.reward
          ? ` · 🎁 ${m.reward.icon ? `<img class="ms-ball" src="${esc(m.reward.icon)}" alt="">` : ""}${m.reward.count}× ${esc(m.reward.ball)}` : ""}</div>
        ${m.line && !m.done ? `<button class="btn ms-boost ${m.boost ? "on" : ""}" data-line="${m.line}" data-on="${m.boost ? 1 : 0}" title="${esc(t("msBoostTip"))}">${t(m.boost ? "msBoostOn" : "msBoostOff")}</button>` : ""}</div></div>`;
  const st = d.streak, pos = st.days ? ((st.days - 1) % st.cycle) + 1 : 0;
  const dots = Array.from({ length: st.cycle }, (_, i) => i + 1).map((n) => `<span class="sk-day ${n <= pos ? "on" : ""} ${st.rewards.includes(n) ? "gift" : ""}">${st.rewards.includes(n) ? "🎁" : n}</span>`).join("");
  const streakCard = `<div class="card streak"><div class="row" style="justify-content:space-between"><div class="m">🔥 ${t("msStreak")}</div>
      <div><b class="sk-n">${st.days}</b> <span class="dim">${t("msStreakDays")}</span></div></div>
      <div class="sk-days">${dots}</div>
      <div class="${st.today ? "good" : "muted"}" style="font-size:13px">${st.today ? t("msStreakToday") : t("msStreakTodo")}</div>
      <div class="dim" style="font-size:12px;margin-top:4px">${t("msStreakHint")}</div></div>`;
  const last = d.last ? (d.last.winner ? `${esc(d.last.winner)} ${t("msWon")} <b>${d.last.amount.toLocaleString()}</b>${d.last.me ? ` — ${t("msYouWon")}` : ""}`
    : t("msNobody")) : "-";
  const me = state.me, dailyReady = !me.daily_next || me.daily_next <= Date.now() / 1000;
  const voteReady = me.vote && (!me.vote.next || me.vote.next <= Date.now() / 1000);
  $("#view").innerHTML = `
    <div class="card" style="margin-bottom:10px"><div class="row" style="justify-content:space-between"><div class="m">🎁 ${t("daily")}${me.daily_streak
        ? ` <span class="vote-streak">🔥 ${me.daily_streak.streak} ${t("voteDays")}</span> <span class="dim" style="font-size:12px">(${t("voteBest")} ${me.daily_streak.best})</span>` : ""}</div>
      <button class="btn primary" id="daily" ${dailyReady ? "" : "disabled"}>${dailyReady ? t("dailyClaim") : `${t("dailyNext")} ${relTime(me.daily_next)}`}</button></div>
      ${me.daily_streak ? `<div class="muted" style="font-size:13px;margin-top:6px">${t("voteNextBonus")} ${me.daily_streak.pack_day}: <b>${t("dailyPack").replace("{n}", me.daily_streak.pack)}</b></div>
      <div class="dim" style="font-size:12px;margin-top:4px">${t("dailyHint")}</div>` : ""}</div>
    ${me.vote ? `<div class="card" style="margin-bottom:10px"><div class="row" style="justify-content:space-between;flex-wrap:wrap;gap:6px">
      <div class="m">🗳️ ${t("voteTitle")} <span class="vote-streak">🔥 ${me.vote.streak} ${t("voteDays")}</span> <span class="dim" style="font-size:12px">(${t("voteBest")} ${me.vote.best})</span></div>
      <div class="row" style="gap:6px">${voteReady ? `<button class="btn" id="vote-open">${t("vote")}</button><button class="btn primary" id="vote-claim">${t("claimVote")}</button>`
        : `<button class="btn" disabled>${t("dailyNext")} ${relTime(me.vote.next)}</button>`}</div></div>
      <div class="muted" style="font-size:13px;margin-top:6px">${t("voteNextBonus")} ${me.vote.bonus_day}: <b>${t(me.vote.bonus_kind === "big" ? "voteLegend" : "voteEpic")}</b></div>
      <div class="dim" style="font-size:12px;margin-top:4px">${t("voteHint")}</div></div>` : ""}
    <div class="card lottery">
      <div class="m">🎟️ ${t("msLottery")}</div>
      <div class="lot-row"><div><div class="k">${t("msPool")}</div><div class="v">${d.pool.toLocaleString()}</div></div>
        <div><div class="k">${t("msDraw")}</div><div class="v">${relTime(d.draw_at)}</div></div>
        <div><div class="k">${t("msHolders")}</div><div class="v">${d.tickets}</div></div></div>
      <div class="${d.ticket ? "good" : "muted"}" style="margin-top:6px">${d.ticket ? t("msTicket") : t("msNoTicket")}</div>
      <div class="dim" style="font-size:12px;margin-top:4px">${t("msLast")}: ${last}</div></div>
    <h2>${t("msWeekly")}</h2><div class="muted" style="font-size:13px;margin-bottom:8px">${t("msWeeklyReward")} · ${t("msResets")} ${relTime(d.draw_at)}<br>✨ ${t("msPerk")}</div>
    <div class="grid list">${d.weekly.map(card).join("")}</div>
    <h2>${t("msDaily")}</h2><div class="muted" style="font-size:13px;margin-bottom:8px">${t("msDailyReward").replace("{coins}", d.daily_reward.coins.toLocaleString())
      } · ${t("msResets")} ${relTime(d.day_ends)}<br>✨ ${t("msPerk")}</div>
    ${streakCard}
    <div class="grid list" style="margin-top:8px">${d.daily.map(card).join("")}</div>`;
  $("#daily").onclick = async () => {
    $("#daily").disabled = true;
    const res = await api("/api/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "daily" }) });
    state.me = await api("/api/me");
    await showMissions();
    if (res && res.roulette) { await playRoulette(res.roulette, res.reel || res.roulette, res.pack_reel); toast(res.messages || []); }  // no spoilers
    else toast((res && res.messages) || []);
  };
  document.querySelectorAll(".ms-boost").forEach((b) => (b.onclick = async () => {   // a line's encounter boost on / off
    b.disabled = true;
    const res = await api("/api/missions/boost", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ line: +b.dataset.line, on: b.dataset.on !== "1" }) });
    if (res && res.ok) await showMissions(); else { b.disabled = false; toast((res && res.messages) || []); }
  }));
  if ($("#vote-open")) $("#vote-open").onclick = () => openLink(me.vote.url);
  if ($("#vote-claim")) $("#vote-claim").onclick = async () => {
    $("#vote-claim").disabled = true;
    const res = await api("/api/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "vote" }) });
    state.me = await api("/api/me");
    await showMissions();
    if (res && res.roulette) { await playRoulette(res.roulette, res.reel || res.roulette); toast(res.messages || []); }  // no spoilers
    else toast((res && res.messages) || []);
  };
}

// The training roulette of a vote: a reel of item icons that spins and stops on each prize (the vote's own spin first,
// then the streak pack's); the prizes are already in the bag, this only shows them.
async function playRoulette(prizes, reel, packReel = null) {         // packReel: the streak pack's own roulette
  const cell = (it) => `<div class="rl-cell rar-${esc(it.rarity || "common")}"><img src="${esc(it.icon || "")}" alt="" onerror="this.remove()"><span>${esc(it.name)}</span></div>`;
  openSheet(`<h2>🎰 ${t("roulette")}</h2><div class="muted" id="rl-label"></div>
    <div class="rl-window"><div class="rl-strip" id="rl-strip"></div><div class="rl-pointer"></div></div>
    <div class="rl-won" id="rl-won"></div>`);
  const won = $("#rl-won"), CELL = 96, N = 28;
  for (let i = 0; i < prizes.length; i++) {
    if ($("#sheet").classList.contains("hidden")) return;
    $("#rl-label").textContent = `${i === 0 ? t("rouletteSpin") : `${t("roulettePack")} · ${t("rouletteSpin")} ${i}/${prizes.length - 1}`}`;
    const pool = i > 0 && packReel ? packReel : reel;
    const cells = Array.from({ length: N }, () => pool[Math.floor(Math.random() * pool.length)]);
    cells[N - 3] = prizes[i];
    const strip = $("#rl-strip");
    strip.style.transition = "none"; strip.style.transform = "translateX(0)";
    strip.innerHTML = cells.map(cell).join("");
    void strip.offsetWidth;                                     // restart the transition
    const win = strip.parentElement.clientWidth;
    strip.style.transition = "transform 2.6s cubic-bezier(.12,.75,.2,1)";
    strip.style.transform = `translateX(${-((N - 3) * CELL + CELL / 2 - win / 2)}px)`;
    await new Promise((r) => setTimeout(r, 2800));
    won.insertAdjacentHTML("beforeend", cell(prizes[i]));
  }
  $("#rl-label").textContent = t("rouletteDone");
}

// ---------------------------------------------------------------------------------------------- the market
// No shop: items drop in battles (loot.py) and players sell them to each other here (market.py).
const rarityTag = (i) => i.rarity ? `<span class="rar r-${i.rarity}">${esc(i.rarity_name)}</span>` : "";
// the item's picture (PokeAPI, through the bot's own address); a plain tile when there is none or it fails to load
const itemPic = (i) => i.icon
  ? `<span class="ipic"><img src="${esc(i.icon)}" alt="" loading="lazy" onerror="this.parentNode.classList.add('none');this.remove()"></span>`
  : `<span class="ipic none"></span>`;

async function showShop(opts = {}) {
  // typing in a search box re-asks as you go (opts.focus: that box keeps the focus and what's typed); an older
  // answer that comes back after a newer one is dropped
  const seq = state.mktSeq = (state.mktSeq || 0) + 1;
  if (!opts.focus) $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  // three tabs: everything (the default: items and Pokemon together, one search for both), Items, Pokemon
  const kind = state.mktKind || "all", allTab = kind === "all", reqTab = kind === "requests";
  const q = allTab ? state.mktAllQ || "" : state.mktQ || "", rar = allTab ? "" : state.mktRarity || "";
  const mq = allTab ? state.mktAllQ || "" : state.mktMonQ || "";
  const data = await api(`/api/market?q=${encodeURIComponent(q.trim())}&rarity=${rar}&mq=${encodeURIComponent(mq.trim())}`);
  if (seq !== state.mktSeq) return;
  const last = (slug) => data.last_prices[slug] != null ? `<div class="dim" style="font-size:12px">${t("mktLast")}: ${data.last_prices[slug].toLocaleString()}</div>` : "";
  const row = (l, mine) => `<div class="card item"><div class="item-main"><div class="m">${itemPic(l)}${esc(l.name)} ${rarityTag(l)}</div>
      <div class="d">${esc(l.desc)}</div>
      <div class="dim" style="font-size:12px">${mine ? "" : `${t("mktSeller")}: ${esc(l.seller)} · `}${t("mktLeft")} ${l.quantity} · ${t("mktEnds")} ${relTime(l.expires_at)}</div>${last(l.slug)}</div>
    <div class="item-buy"><div class="price">${l.price.toLocaleString()}</div>
      ${mine ? `<button class="btn" data-cancel="${l.id}">${t("mktCancel")}</button>`
        : `<div class="row"><input type="number" min="1" max="${l.quantity}" value="1" class="qty" data-qty="${l.id}">
           <button class="btn primary" data-buy="${l.id}" data-price="${l.price}">${t("buy")}</button></div>`}</div></div>`;
  const monsTab = kind === "pokemon";
  const ivTotal = (p) => Object.values(p.ivs || {}).reduce((a, b) => a + (b || 0), 0);
  const monRow = (p, mine) => `<div class="card item"><div class="item-main"><div class="m mkt-mon">${sprite(p.sprite, "mkt-spr")}
        <div><div>${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""} <span class="dim">${t("level")} ${p.level}</span></div>
        <div class="row" style="margin-top:3px">${p.types.map(chip).join("")}</div></div></div>
      <div class="d">${natureHtml(p.nature)} · ${esc(p.ability || "-")}${p.hidden_ability ? " (HA)" : ""} · ${t("mktIvs")} ${ivTotal(p)}/186</div>
      <div class="dim" style="font-size:12px">${mine ? "" : `${t("mktSeller")}: ${esc(p.seller)} · `}${t("mktEnds")} ${relTime(p.expires_at)}</div></div>
    <div class="item-buy"><div class="price">${p.price.toLocaleString()}</div><div class="row">
      <button class="btn" data-view="${p.listing}">${t("mktView")}</button>
      ${mine ? `<button class="btn" data-mcancel="${p.listing}">${t("mktCancel")}</button>`
        : `<button class="btn primary" data-mbuy="${p.listing}">${t("buy")}</button>`}</div></div></div>`;
  const itemsHtml = `${data.mine.length ? `<h2>${t("mktMine")}</h2><div class="grid list">${data.mine.map((l) => row(l, true)).join("")}</div>` : ""}
    <h2>${t("mktForSale")}</h2>
    ${data.listings.length ? `<div class="grid list">${data.listings.map((l) => row(l, false)).join("")}</div>`
      : `<div class="center muted" style="min-height:20vh">${t("mktEmpty")}</div>`}`;
  const monsHtml = `${data.my_pokemon.length ? `<h2>${t("mktMine")}</h2><div class="grid list">${data.my_pokemon.map((p) => monRow(p, true)).join("")}</div>` : ""}
    <h2>${t("mktForSale")}</h2>
    ${data.pokemon.length ? `<div class="grid list">${data.pokemon.map((p) => monRow(p, false)).join("")}</div>`
      : `<div class="center muted" style="min-height:20vh">${mq ? t("noMatch") : t("mktMonsEmpty")}</div>`}`;
  // the All tab: both kinds in one list, newest listing first (every listing lasts the same time)
  const merged = (items, mons, mine) => [...items.map((l) => [l.expires_at, row(l, mine)]), ...mons.map((p) => [p.expires_at, monRow(p, mine)])]
    .sort((x, y) => (y[0] > x[0]) - (y[0] < x[0])).map((x) => x[1]).join("");
  const allHtml = `${data.mine.length || data.my_pokemon.length ? `<h2>${t("mktMine")}</h2><div class="grid list">${merged(data.mine, data.my_pokemon, true)}</div>` : ""}
    <h2>${t("mktForSale")}</h2>
    ${data.listings.length || data.pokemon.length ? `<div class="grid list">${merged(data.listings, data.pokemon, false)}</div>`
      : `<div class="center muted" style="min-height:20vh">${q ? t("noMatch") : t("mktEmpty")}</div>`}`;
  $("#view").innerHTML = `
    <div class="row" style="margin-bottom:10px"><button class="pill ${allTab ? "on" : ""}" data-kind="all">${t("mktAll")}</button>
      <button class="pill ${kind === "items" ? "on" : ""}" data-kind="items">${t("mktItems")}</button>
      <button class="pill ${monsTab ? "on" : ""}" data-kind="pokemon">${t("mktMons")}</button>
      <button class="pill ${reqTab ? "on" : ""}" data-kind="requests">📜 ${t("mktReqs")}</button></div>
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <div class="muted">${t("coins")}: <b style="color:var(--text)">${data.coins.toLocaleString()}</b></div>
      <div class="muted">${t("mktPool")}: <b style="color:var(--text)">${data.pool.toLocaleString()}</b></div></div>
    ${reqTab ? mktRequestsHtml(data) : `${allTab ? `<div class="row" style="margin-bottom:10px"><input id="mkt-aq" placeholder="${t("search")}" value="${esc(q)}" style="flex:1"></div>` : `
    <div class="row${monsTab ? " toolbar" : ""}" style="margin-bottom:10px">${monsTab
      ? `<input id="mkt-mq" placeholder="${t("search")}" value="${esc(mq)}" style="flex:1"><button class="btn" id="mkt-filters">⚙ ${t("bfTitle")}</button>`
      : `<input id="mkt-q" placeholder="${t("mktSearch")}" value="${esc(q)}">`}
      ${monsTab ? "" : `<button class="pill ${rar ? "" : "on"}" data-rar="">${t("mktAll")}</button>
      ${data.rarities.map((r) => `<button class="pill ${r.key === rar ? "on" : ""}" data-rar="${r.key}">${esc(r.label)}</button>`).join("")}`}</div>`}
    ${allTab ? allHtml : monsTab ? monsHtml : itemsHtml}
    <div class="muted mkt-desc">${t("mktDesc").replace("{tax}", Math.round(data.tax * 100)).replace("{hours}", data.hours)}</div>`}`;
  const mact = async (what, body) => {
    const res = await api(`/api/market/${what}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    toast(res.messages || []); state.me = await api("/api/me"); showShop();
  };
  const live = (id, key) => {
    const el = $(id);
    if (!el) return;
    el.oninput = () => { state[key] = el.value; clearTimeout(state.mktT); state.mktT = setTimeout(() => showShop({ focus: id }), 300); };
    if (opts.focus === id) { el.focus(); const n = el.value.length; try { el.setSelectionRange(n, n); } catch (e) { /* not a text box */ } }
  };
  live("#mkt-q", "mktQ");
  live("#mkt-aq", "mktAllQ");
  if ($("#mkt-mq")) {
    live("#mkt-mq", "mktMonQ");
    $("#mkt-filters").onclick = () => boxFilters((f) => { state.mktMonQ = f; showShop(); }, true);
  }
  $("#view").querySelectorAll("[data-rar]").forEach((b) => (b.onclick = () => { state.mktRarity = b.dataset.rar; showShop(); }));
  $("#view").querySelectorAll("[data-buy]").forEach((b) => (b.onclick = () => {
    const qty = Number($(`[data-qty="${b.dataset.buy}"]`).value) || 1;
    mact("buy", { listing: Number(b.dataset.buy), qty });
  }));
  $("#view").querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = () => mact("cancel", { listing: Number(b.dataset.cancel) })));
  $("#view").querySelectorAll("[data-kind]").forEach((b) => (b.onclick = () => { state.mktKind = b.dataset.kind; showShop(); }));
  $("#view").querySelectorAll("[data-mbuy]").forEach((b) => (b.onclick = () => mact("buy_pokemon", { listing: Number(b.dataset.mbuy) })));
  $("#view").querySelectorAll("[data-mcancel]").forEach((b) => (b.onclick = () => mact("cancel_pokemon", { listing: Number(b.dataset.mcancel) })));
  $("#view").querySelectorAll("[data-view]").forEach((b) => (b.onclick = () => {
    const p = [...data.pokemon, ...data.my_pokemon].find((x) => x.listing === Number(b.dataset.view));
    if (p) openSheet(monInfoHtml(p));
  }));
  if (reqTab) bindRequests(data, mact);
}

// ---- market requests (market_requests.py): ask for an item or a Pokemon with given traits; others deliver it
const reqIvsHtml = (ivs) => {
  const sh = BR_SHORT[state.lang] || BR_SHORT.en;
  const set = BR_STATS.map((s, i) => ivs && ivs[s] ? `<span class="rq-iv">${sh[i]} ≥${ivs[s]}</span>` : "").filter(Boolean);
  return set.length ? set.join(" ") : "";
};
function reqWantsHtml(w) {
  const bits = [reqIvsHtml(w.ivs),
    w.nature ? natureHtml(w.nature) : "",
    w.ability ? `${esc(w.ability)}${w.hidden ? " (HA)" : ""}` : "",
    w.gender ? gender(w.gender) : "",
    w.shiny ? `★ ${t("mktReqShiny")}` : ""].filter(Boolean);
  return bits.length ? bits.join(" · ") : `<span class="dim">${t("mktReqAny")}</span>`;
}
function mktRequestsHtml(data) {
  const card = (r, mine) => {
    const left = r.quantity - r.filled;
    const head = r.kind === "item"
      ? `<div class="m">${itemPic(r.item)}${esc(r.item.name)} ${rarityTag(r.item)} <span class="dim">x${r.quantity}</span></div>
         <div class="dim" style="font-size:12px">${t("mktReqNeeds")} ${left}${r.filled ? ` · ${r.filled} ${t("mktReqFilled")}` : ""}${mine ? "" : ` · ${t("mktReqHave")} ${r.item.owned}`}</div>`
      : `<div class="m mkt-mon">${sprite(r.sprite, "mkt-spr")}<div><div>${esc(r.name)}</div>
         <div class="d" style="margin-top:3px">${reqWantsHtml(r.wants)}</div></div></div>
         ${mine ? "" : `<div class="dim" style="font-size:12px">${t("mktReqFits")}: ${r.fits}</div>`}`;
    const action = mine ? `<button class="btn" data-rqcancel="${r.id}">${t("mktCancel")}</button>`
      : r.kind === "item"
        ? `<div class="row"><input type="number" min="1" max="${Math.max(1, Math.min(left, r.item.owned))}" value="1" class="qty" data-rqqty="${r.id}">
           <button class="btn primary" data-rqitem="${r.id}" ${r.item.owned ? "" : "disabled"}>${t("mktReqDeliver")}</button></div>`
        : `<button class="btn primary" data-rqmon="${r.id}" ${r.fits ? "" : "disabled"}>${t("mktReqDeliver")}</button>`;
    return `<div class="card item"><div class="item-main">${head}
        <div class="dim" style="font-size:12px">${mine ? "" : `${t("mktReqBy")}: ${esc(r.requester)} · `}${t("mktEnds")} ${relTime(r.expires_at)}</div></div>
      <div class="item-buy"><div class="price">${r.reward.toLocaleString()}${r.kind === "item" ? ` <span class="dim" style="font-size:12px">${t("mktReqEach")}</span>` : ""}</div>${action}</div></div>`;
  };
  return `<div class="muted" style="font-size:13px;margin-bottom:10px">${t("mktReqDesc").replace("{tax}", Math.round(data.tax * 100))
      .replace("{days}", Math.round(data.request_hours / 24)).replace("{max}", data.request_max)}</div>
    <div class="row" style="margin-bottom:10px"><button class="btn primary" id="rq-new">${t("mktReqNew")}</button></div>
    ${data.my_requests.length ? `<h2>${t("mktReqMine")}</h2><div class="grid list">${data.my_requests.map((r) => card(r, true)).join("")}</div>` : ""}
    <h2>${t("mktReqOpen")}</h2>
    ${data.requests.length ? `<div class="grid list">${data.requests.map((r) => card(r, false)).join("")}</div>`
      : `<div class="center muted" style="min-height:20vh">${t("mktReqEmpty")}</div>`}`;
}
function bindRequests(data, mact) {
  const v = $("#view");
  $("#rq-new").onclick = () => newRequestSheet(data, mact);
  v.querySelectorAll("[data-rqcancel]").forEach((b) => (b.onclick = () => mact("cancel_request", { request: Number(b.dataset.rqcancel) })));
  v.querySelectorAll("[data-rqitem]").forEach((b) => (b.onclick = () => {
    const qty = Number($(`[data-rqqty="${b.dataset.rqitem}"]`).value) || 1;
    b.disabled = true;
    mact("fill_item", { request: Number(b.dataset.rqitem), qty });
  }));
  v.querySelectorAll("[data-rqmon]").forEach((b) => (b.onclick = () => deliverMonSheet(Number(b.dataset.rqmon), mact)));
}
// picking which of your Pokemon goes to a Pokemon request (only the ones that fit; a blocked one says why)
async function deliverMonSheet(id, mact) {
  openSheet(`<div class="muted">${t("loading")}</div>`);
  const res = await api(`/api/market/fit?request=${id}`);
  if (!res || !res.mons) { closeSheet(); toast((res && res.messages) || []); return; }
  const row = (p) => `<div class="card item"><div class="item-main"><div class="m mkt-mon">${sprite(p.sprite, "mkt-spr")}
        <div><div>${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""} <span class="dim">${t("level")} ${p.level}</span></div>
        <div class="d">${natureHtml(p.nature)} · ${esc(p.ability || "-")}${p.hidden_ability ? " (HA)" : ""}</div>
        <div class="dim" style="font-size:12px">${p.in_party ? t("mktReqParty") : t("mktReqBox")}${p.blocked ? ` · ${esc(p.blocked)}` : ""}</div></div></div></div>
      <div class="item-buy"><div class="row"><button class="btn" data-rqview="${p.mon_id}">${t("mktView")}</button>
        <button class="btn primary" data-rqgive="${p.mon_id}" ${p.blocked ? "disabled" : ""}>${t("mktReqDeliver")}</button></div></div></div>`;
  openSheet(`<h2 style="margin-top:0">${t("mktReqDeliver")}</h2>
    ${res.mons.length ? `<div class="muted" style="font-size:13px;margin-bottom:8px">${t("mktReqPickMon")}</div><div class="grid list">${res.mons.map(row).join("")}</div>`
      : `<div class="muted">${t("mktReqNoFit")}</div>`}`);
  document.querySelectorAll("[data-rqview]").forEach((b) => (b.onclick = () => {
    const p = res.mons.find((x) => x.mon_id === Number(b.dataset.rqview));
    if (p) openSheet(monInfoHtml(p));
  }));
  document.querySelectorAll("[data-rqgive]").forEach((b) => (b.onclick = () => {
    b.disabled = true; closeSheet();
    mact("fill_pokemon", { request: id, id: Number(b.dataset.rqgive) });
  }));
}
// posting a request: an item (from the market's items) and how many, or a species with the traits it must have
function newRequestSheet(data, mact) {
  const RQ = state.rqForm = state.rqForm || { kind: "pokemon", ivs: {} };
  const sh = BR_SHORT[state.lang] || BR_SHORT.en;
  const natures = Object.keys(NATURE_FX).concat(["Hardy", "Docile", "Serious", "Bashful", "Quirky"]).sort();
  const draw = () => {
    const mon = RQ.kind === "pokemon", sp = RQ.species;
    const abil = sp ? [...sp.abilities.map((a) => [a, false]), ...sp.hidden_abilities.filter((a) => !sp.abilities.includes(a)).map((a) => [a, true])] : [];
    openSheet(`<h2 style="margin-top:0">${t("mktReqNew").replace("＋ ", "")}</h2>
      <div class="row" style="margin-bottom:10px"><button class="pill ${mon ? "on" : ""}" data-rqkind="pokemon">${t("mktMons")}</button>
        <button class="pill ${mon ? "" : "on"}" data-rqkind="item">${t("mktReqItem")}</button></div>
      ${mon ? `<div class="field"><label>${t("mktReqSpecies")}</label><input id="rq-sp" value="${esc(RQ.q || "")}" autocomplete="off"></div>
        <div id="rq-sp-show" class="row" style="min-height:40px;align-items:center">${sp ? `${sprite(sp.sprite, "mkt-spr")} <b>${esc(sp.name)}</b> ${sp.types.map(chip).join("")}`
          : RQ.q ? `<span class="dim">${t("mktReqNoSpecies")}</span>` : ""}</div>
        <div class="rq-ivbox"><div class="muted" style="font-size:13px;margin-bottom:4px">${t("mktReqMinIvs")}</div><div class="rq-ivs">${BR_STATS.map((s, i) => `<label class="rq-ivc"><span>${sh[i]}</span>
          <input type="number" min="0" max="31" data-rqiv="${s}" value="${RQ.ivs[s] || 0}"></label>`).join("")}</div>
          <div class="row" style="margin-top:6px"><button class="pill" id="rq-31">${t("mktReqAll31")}</button><button class="pill" id="rq-0">${t("mktReqClear")}</button></div></div>
        <div class="field"><label>${t("mktReqNature")}</label><select id="rq-nat"><option value="">${t("mktReqAny")}</option>
          ${natures.map((n) => `<option value="${n}" ${RQ.nature === n ? "selected" : ""}>${esc(natureText(n))}</option>`).join("")}</select></div>
        <div class="field"><label>${t("mktReqAbility")}</label><select id="rq-ab" ${sp ? "" : "disabled"}><option value="">${t("mktReqAny")}</option>
          ${abil.map(([a, h]) => `<option value="${esc(a)}" ${RQ.ability === a ? "selected" : ""}>${esc(a)}${h ? " (HA)" : ""}</option>`).join("")}</select></div>
        <div class="field"><label>${t("mktReqGender")}</label><select id="rq-g">
          <option value="">${t("mktReqAny")}</option><option value="M" ${RQ.gender === "M" ? "selected" : ""}>♂ ${t("mktMale")}</option>
          <option value="F" ${RQ.gender === "F" ? "selected" : ""}>♀ ${t("mktFemale")}</option></select></div>
        <div class="field"><label>★ ${t("mktReqShiny")}</label><input type="checkbox" id="rq-shiny" style="flex:none;min-width:0" ${RQ.shiny ? "checked" : ""}></div>`
      : `<div class="field"><label>${t("mktReqItem")}</label><input id="rq-item" list="rq-items" placeholder="${t("mktReqItemPick")}" value="${esc(RQ.itemName || "")}" autocomplete="off">
          <datalist id="rq-items">${data.request_items.map((i) => `<option value="${esc(i.name)}"></option>`).join("")}</datalist></div>
        <div class="field"><label>${t("mktQty")}</label><input type="number" id="rq-qty" min="1" max="99" value="${RQ.qty || 1}"></div>`}
      <div class="field"><label>${mon ? t("mktReqRewardMon") : t("mktReqRewardEach")}</label><input type="number" id="rq-reward" min="1" value="${RQ.reward || ""}"></div>
      <div class="muted" style="font-size:13px" id="rq-note"></div>
      <div class="row" style="margin-top:10px"><button class="btn primary" id="rq-ok" style="flex:1">${t("mktReqPost")}</button></div>`);
    const note = () => {
      const r = Number($("#rq-reward").value) || 0, q = mon ? 1 : Number($("#rq-qty").value) || 0;
      $("#rq-note").textContent = r ? `${t("mktReqHeld")}: ${(r * q).toLocaleString()}` : "";
    };
    $("#rq-reward").oninput = () => { RQ.reward = $("#rq-reward").value; note(); };
    if ($("#rq-qty")) $("#rq-qty").oninput = () => { RQ.qty = $("#rq-qty").value; note(); };
    note();
    document.querySelectorAll("[data-rqkind]").forEach((b) => (b.onclick = () => { RQ.kind = b.dataset.rqkind; draw(); }));
    if (mon) {
      const sp = $("#rq-sp");
      sp.oninput = () => {
        RQ.q = sp.value; clearTimeout(state.rqT);
        const seq = state.rqSeq = (state.rqSeq || 0) + 1;
        state.rqT = setTimeout(async () => {
          const q = RQ.q.trim(), res = q ? await api(`/api/market/species?q=${encodeURIComponent(q)}`) : null;
          if (seq !== state.rqSeq) return;
          RQ.species = res && res.found ? res : null;
          if (RQ.species && RQ.ability && ![...RQ.species.abilities, ...RQ.species.hidden_abilities].includes(RQ.ability)) RQ.ability = "";
          draw();
          const el = $("#rq-sp"); el.focus(); const n = el.value.length; el.setSelectionRange(n, n);
        }, 350);
      };
      document.querySelectorAll("[data-rqiv]").forEach((el) => (el.oninput = () => {
        RQ.ivs[el.dataset.rqiv] = Math.max(0, Math.min(31, Number(el.value) || 0));
      }));
      $("#rq-31").onclick = () => { BR_STATS.forEach((s) => (RQ.ivs[s] = 31)); draw(); };
      $("#rq-0").onclick = () => { RQ.ivs = {}; draw(); };
      $("#rq-nat").onchange = () => (RQ.nature = $("#rq-nat").value);
      $("#rq-ab").onchange = () => (RQ.ability = $("#rq-ab").value);
      $("#rq-g").onchange = () => (RQ.gender = $("#rq-g").value);
      $("#rq-shiny").onchange = () => (RQ.shiny = $("#rq-shiny").checked);
    } else {
      $("#rq-item").oninput = () => (RQ.itemName = $("#rq-item").value);
    }
    $("#rq-ok").onclick = async () => {
      const reward = Number($("#rq-reward").value);
      let body;
      if (mon) {
        if (!RQ.species) { toast([t("mktReqNoSpecies")]); return; }
        body = ["request_pokemon", { species: String(RQ.species.id), reward,
          wants: { ivs: RQ.ivs, nature: RQ.nature || "", ability: RQ.ability || "", gender: RQ.gender || "", shiny: !!RQ.shiny } }];
      } else {
        const name = (RQ.itemName || "").trim().toLowerCase();
        const it = data.request_items.find((i) => i.name.toLowerCase() === name || i.slug === name);
        body = ["request_item", { item: it ? it.slug : name, qty: Number($("#rq-qty").value), reward }];
      }
      $("#rq-ok").disabled = true;
      const res = await api(`/api/market/${body[0]}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body[1]) });
      toast(res.messages || []);
      if (!res.ok) { $("#rq-ok").disabled = false; return; }         // refused: the form stays as it was
      closeSheet(); state.rqForm = null; state.me = await api("/api/me"); showShop();
    };
  };
  draw();
}

// selling from the bag: how many and at what price each
function sellSheet(i, done) {
  openSheet(`<h2 style="margin-top:0">${t("mktSell")}: ${esc(i.name)} ${rarityTag(i)}</h2>
    <div class="field"><label>${t("mktQty")} (1-${i.owned})</label><input type="number" id="sell-qty" min="1" max="${i.owned}" value="1"></div>
    <div class="field"><label>${t("mktPrice")}</label><input type="number" id="sell-price" min="1" value=""></div>
    <div class="muted" style="font-size:13px" id="sell-note"></div>
    <div class="row" style="margin-top:10px"><button class="btn primary" id="sell-ok">${t("mktList")}</button></div>`);
  const note = () => {
    const qty = Number($("#sell-qty").value) || 0, price = Number($("#sell-price").value) || 0;
    const total = qty * price, tax = Math.floor(total * 0.05);
    $("#sell-note").textContent = price ? `${t("mktYouGet")}: ${(total - tax).toLocaleString()} (${t("mktTax")} ${tax.toLocaleString()})` : "";
  };
  $("#sell-qty").oninput = note; $("#sell-price").oninput = note;
  $("#sell-ok").onclick = async () => {
    const res = await api("/api/market/sell", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item: i.slug, qty: Number($("#sell-qty").value), price: Number($("#sell-price").value) }) });
    toast(res.messages || []); closeSheet(); done();
  };
}

// selling a ball straight to the shop: pick how many (slider, -10 / +10 / all), see the coins, sell
function quickSellSheet(i, done) {
  openSheet(`<h2 style="margin-top:0">${t("mktQuick")}</h2>
    <div class="qs-item">${itemPic(i)}<div><b>${esc(i.name)}</b><div class="muted">${i.quick_price} <i class="coin-i"></i> ${t("mktEach")} · x${i.owned}</div></div></div>
    <div class="qs-qty"><button class="btn" data-qs="-10">−10</button><button class="btn" data-qs="-1">−1</button>
      <b id="qs-n">1</b><button class="btn" data-qs="1">+1</button><button class="btn" data-qs="10">+10</button></div>
    <input type="range" id="qs-range" min="1" max="${i.owned}" value="1" class="qs-range">
    <div class="row" style="justify-content:center;margin:2px 0 10px"><button class="pill" data-qs="all">${t("mktAll")} (${i.owned})</button></div>
    <div class="qs-total"><span id="qs-total">${i.quick_price}</span> <i class="coin-i"></i></div>
    <div class="row" style="margin-top:10px"><button class="btn primary" id="qs-ok" style="flex:1">${t("mktSell")}</button></div>`);
  let n = 1;
  const set = (v) => {
    n = Math.max(1, Math.min(i.owned, v));
    $("#qs-n").textContent = n; $("#qs-range").value = n;
    $("#qs-total").textContent = (n * i.quick_price).toLocaleString();
  };
  document.querySelectorAll("[data-qs]").forEach((b) => (b.onclick = () => set(b.dataset.qs === "all" ? i.owned : n + Number(b.dataset.qs))));
  $("#qs-range").oninput = (e) => set(Number(e.target.value));
  $("#qs-ok").onclick = async () => {
    $("#qs-ok").disabled = true;
    const res = await api("/api/market/quick", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item: i.slug, qty: n }) });
    toast(res.messages || []); closeSheet(); state.me = await api("/api/me"); renderTop(); done();
  };
}

async function showBag(cached) {
  if (!cached) $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const data = cached || await api("/api/bag");
  if (!data.items.length) { $("#view").innerHTML = `<div class="center muted">${t("emptyBag")}</div>`; return; }
  // a search box over every category (name or description, accents ignored); typing redraws only what's under it
  $("#view").innerHTML = `<div class="field bag-search"><input id="bag-q" type="search" placeholder="${t("bagSearch")}" value="${esc(state.bagQ || "")}"></div><div id="bag-body"></div>`;
  $("#bag-q").oninput = (e) => {
    if (!(state.bagQ || "").trim() && e.target.value.trim()) { state.bagCat = ""; state.bagGroup = ""; }   // a new search: every category
    state.bagQ = e.target.value; fillBag(data);
  };
  fillBag(data);
}

function fillBag(data) {
  const q = fold((state.bagQ || "").trim());
  const hit = (i) => !q || [i.name, i.slug, i.desc].some((x) => fold(x).includes(q));
  const found = data.items.filter(hit);
  // one window per category, like the Player tab's: only the categories with something in them (or a match)
  const cats = data.categories.filter((c) => found.some((i) => i.category === c.key));
  const body = $("#bag-body");
  if (!cats.length) { body.innerHTML = `<div class="center muted">${t("bagNoMatch")}</div>`; return; }
  // searching shows the matches of every category at once; a category pill narrows them down
  if (q && !cats.some((c) => c.key === state.bagCat)) state.bagCat = "";
  if (!q && !cats.some((c) => c.key === state.bagCat)) state.bagCat = cats[0].key;
  const pills = (q ? `<button class="pill ${state.bagCat ? "" : "on"}" data-bagcat="">${t("mktAll")} <span class="dim">${found.length}</span></button>` : "")
    + cats.map((c) => `<button class="pill ${c.key === state.bagCat ? "on" : ""}" data-bagcat="${c.key}">${esc(c.label)}
      <span class="dim">${found.filter((i) => i.category === c.key).reduce((n, i) => n + (q ? 1 : i.owned), 0)}</span></button>`).join("");
  // the second row: training items by what they change, held items by use (only the groups you have)
  const inCat = found.filter((x) => !state.bagCat || x.category === state.bagCat);
  const groups = state.bagCat ? ["tera", "battle", "type", "field", "legend", "other"].filter((g) => inCat.some((i) => i.group === g)) : [];
  if (state.bagGroup && !groups.includes(state.bagGroup)) state.bagGroup = "";
  const gpills = groups.length > 1 ? `<div class="row" style="flex-wrap:wrap;margin:-4px 0 10px"><button class="pill ${state.bagGroup ? "" : "on"}" data-baggrp="">${t("mktAll")}</button>
      ${groups.map((g) => `<button class="pill ${state.bagGroup === g ? "on" : ""}" data-baggrp="${g}">${t("bg_" + g)}</button>`).join("")}</div>` : "";
  let html = "";
  for (const i of inCat.filter((x) => !state.bagGroup || x.group === state.bagGroup)) {
    const button = i.holdable ? `<button class="btn" data-hold="${i.slug}">${t("equip")}</button>`
      : i.category === "training" ? `<button class="btn" data-use="${i.slug}" data-kind="${i.kind}">${t("use")}</button>` : "";
    const sell = i.quick_price ? `<button class="btn" data-qsell="${i.slug}">${t("mktSell")} · ${i.quick_price} <i class="coin-i"></i></button>`
      : i.sellable ? `<button class="btn" data-sell="${i.slug}">${t("mktSell")}</button>` : "";
    html += `<div class="card item"><div class="item-main"><div class="m">${itemPic(i)}${esc(i.name)} <span class="dim">x${i.owned}</span> ${rarityTag(i)}</div>
      <div class="d">${esc(i.desc)}</div></div><div class="item-buy"><div class="row">${button}${sell}</div></div></div>`;
  }
  body.innerHTML = `<div class="subtabs bag-cats">${pills}</div>${gpills}<div class="grid list">${html}</div>`;
  body.querySelectorAll("[data-bagcat]").forEach((b) => (b.onclick = () => { state.bagCat = b.dataset.bagcat; state.bagGroup = ""; fillBag(data); }));
  body.querySelectorAll("[data-baggrp]").forEach((b) => (b.onclick = () => { state.bagGroup = b.dataset.baggrp; fillBag(data); }));
  body.querySelectorAll("[data-hold]").forEach((b) => b.onclick = () => pickAnyMon(async (where) => {
    await act("hold", { item: b.dataset.hold, ...where }); showBag();
  }));
  body.querySelectorAll("[data-sell]").forEach((b) => (b.onclick = () => sellSheet(data.items.find((x) => x.slug === b.dataset.sell), showBag)));
  body.querySelectorAll("[data-qsell]").forEach((b) => (b.onclick = () => quickSellSheet(data.items.find((x) => x.slug === b.dataset.qsell), showBag)));
  body.querySelectorAll("[data-use]").forEach((b) => b.onclick = () => pickAnyMon(async (where) => {
    await act("use", { item: b.dataset.use, ...where }); showBag();
  }));
}

async function showBadges() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const data = await api("/api/badges");
  const hist = data.history || [];
  $("#view").innerHTML = `${data.region ? `<h2 style="margin-top:0">${esc(fillTpl(t("bdgRegion"), data.region.name))}</h2>` : ""}<div class="muted" style="margin-bottom:10px"><b style="color:var(--text)">${data.badges.filter((b) => b.won && !b.elite).length}/${data.badges.filter((b) => !b.elite).length}</b> ${t("badges")} · ${t("wildCap")} ${data.wild_ceiling}${data.champion ? ` · 🏆 ${t("champion")}` : ""}</div>
    <div class="grid badges">${data.badges.map((b) => `
      <div class="card badge ${b.won ? "" : "off"}"><span class="dot" style="background:${b.won ? TYPE_COLORS[b.type] || "#c9a227" : "transparent"}"></span>
        <div><div style="font-weight:700">${esc(b.elite ? `${t(b.title === "Champion" ? "champion" : "eliteFour")} ${b.leader}` : b.badge)}</div>
        <div class="muted" style="font-size:13px">${b.elite ? t(b.title === "Champion" ? "champion" : "eliteFour") : t("leader")}: ${esc(b.leader)} · ${esc(b.city)} · ${t("level")} ${b.level}</div>
        <div style="font-size:12px;color:${b.won ? "var(--good)" : "var(--dim)"}">${b.won ? t("won") : b.locked ? `🔒 ${esc(b.locked)}` : t("missing")}${rematchNote(b)}</div></div></div>`).join("")}</div>
    ${hist.length ? `<h2>${t("bdgHistory")}</h2><div class="muted" style="font-size:13px;margin-bottom:8px">${t("bdgHistoryHint")}</div>
      <div class="grid badges">${hist.map((h) => `<div class="card badge"><span class="dot" style="background:#c9a227"></span>
        <div><div style="font-weight:700">${esc(h.name)}</div><div class="muted" style="font-size:13px">${h.badges}/${h.total} ${t("badges")}${h.champion ? ` · 🏆 ${t("champion")}` : ""}</div></div></div>`).join("")}</div>` : ""}`;
}

// a won badge's rematch: " · Rematch ready" or " · Rematch in 5 hours"
function rematchNote(b) {
  if (!b.won || b.rematch_at == null) return "";
  return b.rematch_at ? ` · <span class="dim">${t("rematchNext")} ${relTime(b.rematch_at)}</span>`
                      : ` · <b class="ready">${t("rematchReady")}</b>`;
}

// ---------------------------------------------------------------------------------------------- pickers
// Yes / No in the Activity's own sheet: Discord's Activity frame blocks the browser's confirm() (it just says no)
function askConfirm(text) {
  return new Promise((resolve) => {
    openSheet(`<h2 style="margin-top:0">${esc(text)}</h2>
      <div class="row" style="gap:8px;margin-top:12px"><button class="btn primary" id="ask-yes">${t("askYes")}</button>
      <button class="btn" id="ask-no">${t("askNo")}</button></div>`);
    let done = false;
    const finish = (v) => { if (done) return; done = true; closeSheet(); resolve(v); };
    $("#ask-yes").onclick = () => finish(true);
    $("#ask-no").onclick = () => finish(false);
    $("#sheet-card .close").onclick = () => finish(false);
  });
}

// a support ticket (tickets.py): posted to the official Discord's ticket channel
// the official Discord's verification (verify.py): a one-time code made when asked for, good for a few seconds; typed
// in the server's verification channel it gives the Verified role and links the Discord account to this one
function verifySheet() {
  const v = state.me.verify || {};
  const before = v.linked ? v.linked.discord_id : null;
  let timer = null;
  openSheet(`<h2 style="margin-top:0">🔐 ${esc(t("vfTitle"))}</h2><div class="dim" style="font-size:13px;margin-bottom:10px">${esc(t("vfHint"))}</div>
    <div id="vf-box" class="vf-box"></div>
    <div class="row" style="gap:8px;margin-top:10px;flex-wrap:wrap"><button class="btn primary" id="vf-show">${esc(t("vfShow"))}</button>
      ${v.url ? `<button class="btn" id="vf-open">${esc(t("vfOpen"))}</button>` : ""}</div>`);
  const stop = () => { if (timer) clearInterval(timer); timer = null; };
  const box = () => $("#vf-box");
  if ($("#vf-open")) $("#vf-open").onclick = () => openLink(v.url);
  $("#vf-show").onclick = async () => {
    stop();
    const b = $("#vf-show"); b.disabled = true;
    const r = await api("/api/verify", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => null);
    b.disabled = false;
    if (!r || !r.code || !box()) return toast([t("vfErr")]);
    b.textContent = t("vfAgain");
    const end = Date.now() + r.ttl * 1000;
    box().innerHTML = `<div class="vf-code">${esc(r.code.slice(0, 4))} ${esc(r.code.slice(4))}</div>
      <div class="vf-bar"><i id="vf-fill"></i></div><div class="dim vf-left" id="vf-left"></div>
      <button class="btn small" id="vf-copy">${esc(t("vfCopy"))}</button>`;
    $("#vf-copy").onclick = () => { try { navigator.clipboard.writeText(r.code); toast([t("vfCopied")], 2000); } catch (e) { /* no clipboard */ } };
    let ticks = 0;
    const tick = async () => {
      if (!box()) return stop();                              // the sheet was closed
      const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      if (!left) { stop(); box().innerHTML = `<div class="dim">${esc(t("vfExpired"))}</div>`; return; }
      $("#vf-left").textContent = t("vfLeft").replace("{n}", left);
      $("#vf-fill").style.width = `${(100 * (end - Date.now())) / (r.ttl * 1000)}%`;
      if (++ticks % 3 === 0) {                                // typed in Discord yet?
        const me = await api("/api/me").catch(() => null);
        const now = me && me.verify && me.verify.linked;
        if (now && (now.discord_id !== before || now.at !== (v.linked || {}).at)) {
          stop(); state.me = me;
          if (box()) box().innerHTML = `<div class="vf-ok">✅ ${esc(t("vfSuccess"))}</div>`;
          if ($("#vf-show")) $("#vf-show").remove();
          if ($("#verify-go")) $("#verify-go").remove();           // verified: Home's card goes away
        }
      }
    };
    tick();
    timer = setInterval(tick, 1000);
  };
}

function ticketSheet() {
  const cats = ["bug", "question", "report", "idea", "other"];
  openSheet(`<h2 style="margin-top:0">🎫 ${esc(t("tkTitle"))}</h2><div class="dim" style="font-size:13px;margin-bottom:8px">${esc(t("tkHint"))}</div>
    <select id="tk-cat" style="width:100%">${cats.map((c) => `<option value="${c}">${esc(t(`tk_${c}`))}</option>`).join("")}</select>
    <textarea id="tk-text" rows="6" maxlength="1000" placeholder="${esc(t("tkPlaceholder"))}" style="width:100%;margin-top:8px;box-sizing:border-box;font:inherit"></textarea>
    <div class="row" style="gap:8px;margin-top:10px"><button class="btn primary" id="tk-send">${esc(t("tkSend"))}</button></div>`);
  $("#tk-send").onclick = async () => {
    const b = $("#tk-send"); b.disabled = true;
    const r = await fetch("/api/ticket", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${state.session}` },
      body: JSON.stringify({ category: $("#tk-cat").value, text: $("#tk-text").value }) }).then((x) => x.json()).catch(() => ({ error: "net" }));
    if (r.ok) { closeSheet(); toast([t("tkSent").replace("{n}", r.id)]); return; }
    b.disabled = false;
    toast([t(`tkErr_${r.error}`) !== `tkErr_${r.error}` ? t(`tkErr_${r.error}`) : t("tkErr_net")]);
  };
}

function openSheet(html) {
  $("#sheet-card").innerHTML = `<button class="close" aria-label="close">×</button>${html}`;
  $("#sheet").classList.remove("hidden");
  $("#sheet-card .close").onclick = closeSheet;
}

async function pickAnyMon(onPick) {
  // a party Pokemon, or one from the box (searchable with the box filters): onPick({slot}, id) / onPick({box_slot}, id)
  const { party } = await api("/api/party");
  const card = (p, box) => `<button class="card mon" data-mid="${p.id}" ${box ? `data-bslot="${p.box_slot}"` : `data-slot="${p.slot}"`}>${sprite(p.sprite)}<div class="info">
      <div class="name">${esc(p.name)}${p.shiny ? " ★" : ""}</div>
      <div class="muted" style="font-size:13px">${t("level")} ${p.level}${p.item ? ` · ${esc(p.item)}` : ""}</div></div></button>`;
  openSheet(`<h2 style="margin-top:0">${t("pickMon")}</h2>
    <div class="dim" style="font-size:13px">${t("party")}</div><div class="grid">${party.map((p) => card(p, false)).join("")}</div>
    <div class="dim" style="font-size:13px;margin-top:10px">${t("box")}</div>
    <div class="toolbar" style="margin:6px 0"><input id="pick-q" placeholder="${t("search")}" style="flex:1"></div>
    <div class="grid" id="pick-box"></div>`);
  const bind = () => {
    $("#sheet-card").querySelectorAll("[data-slot]").forEach((b) => (b.onclick = () => { closeSheet(); onPick({ slot: Number(b.dataset.slot) }, Number(b.dataset.mid)); }));
    $("#sheet-card").querySelectorAll("[data-bslot]").forEach((b) => (b.onclick = () => { closeSheet(); onPick({ box_slot: Number(b.dataset.bslot) }, Number(b.dataset.mid)); }));
  };
  const loadBoxPick = async () => {
    const q = $("#pick-q") ? $("#pick-q").value.trim() : "";
    const r = await api(`/api/box?per=24&q=${encodeURIComponent(q)}`);
    if ($("#pick-box")) { $("#pick-box").innerHTML = r.items.map((p) => card(p, true)).join("") || `<div class="muted">${t("noMatch")}</div>`; bind(); }
  };
  bind();
  loadBoxPick();
  $("#pick-q").oninput = () => { clearTimeout(state.pickT); state.pickT = setTimeout(loadBoxPick, 300); };
}

async function pickPartyMon(onPick) {
  const { party } = await api("/api/party");
  openSheet(`<h2 style="margin-top:0">${t("pickMon")}</h2><div class="grid">${party.map((p) => `
    <button class="card mon" data-slot="${p.slot}">${sprite(p.sprite)}<div class="info"><div class="name">${esc(p.name)}</div>
      <div class="muted" style="font-size:13px">${t("level")} ${p.level}${p.item ? ` · ${esc(p.item)}` : ""}</div></div></button>`).join("")}</div>`);
  $("#sheet-card").querySelectorAll("[data-slot]").forEach((b) => b.onclick = () => { closeSheet(); onPick(Number(b.dataset.slot)); });
}


// the bag's holdable items: a search box (name or effect, accents ignored) and one pill per kind you have
// whether a held item does something on this Pokemon (item_fit.py): its own species' items, Eviolite if it evolves
function itemFits(i, fit) {
  if (!fit) return true;
  if (fit.skip && fit.skip.includes(i.slug)) return false;
  if (i.evolving) return !!fit.evolves;
  if (!i.only) return true;
  return fit.names.some((n) => i.only.some((s) => n === s || n.startsWith(s + "-")));
}

async function pickHeldItem(onPick, fit) {
  const { items } = await api("/api/bag");
  const holdable = items.filter((i) => i.holdable && itemFits(i, fit)).map((i) => ({ ...i, kind: i.category === "berry" ? "berry" : i.group || "other" }));
  const kinds = ["berry", "battle", "type", "field", "tera", "legend", "other"].filter((k) => holdable.some((i) => i.kind === k));
  const label = (k) => k === "berry" ? t("infoGroups").berry : t("bg_" + k);
  let kind = "", query = "";
  openSheet(`<h2 style="margin-top:0">${t("holdHint")}</h2>${holdable.length ? `
    <input id="hold-q" type="search" placeholder="${esc(t("infoSearch"))}" style="width:100%;margin-bottom:8px">
    ${kinds.length > 1 ? `<div class="row" id="hold-kinds" style="flex-wrap:wrap;margin-bottom:10px"><button class="pill on" data-kind="">${t("mktAll")}</button>
      ${kinds.map((k) => `<button class="pill" data-kind="${k}">${esc(label(k))}</button>`).join("")}</div>` : ""}
    <div class="grid list" id="hold-list"></div>` : `<div class="muted">${t("noHoldable")}</div>`}`);
  if (!holdable.length) return;
  const draw = () => {
    const words = fold(query).split(/\s+/).filter(Boolean);
    const shown = holdable.filter((i) => (!kind || i.kind === kind) && words.every((w) => fold(`${i.name} ${i.desc}`).includes(w)));
    $("#hold-list").innerHTML = shown.length ? shown.map((i) => `
      <button class="card item pick" data-item="${i.slug}"><div class="item-main"><div class="m">${itemPic(i)}${esc(i.name)} <span class="dim">x${i.owned}</span> ${rarityTag(i)}</div>
        <div class="d">${esc(i.desc)}</div></div></button>`).join("") : `<div class="muted">${t("holdNone")}</div>`;
    $("#hold-list").querySelectorAll("[data-item]").forEach((b) => b.onclick = () => { closeSheet(); onPick(b.dataset.item); });
  };
  $("#hold-q").oninput = (e) => { query = e.target.value; draw(); };
  $("#sheet-card").querySelectorAll("[data-kind]").forEach((b) => b.onclick = () => {
    kind = b.dataset.kind;
    $("#sheet-card").querySelectorAll("[data-kind]").forEach((x) => x.classList.toggle("on", x === b));
    draw();
  });
  draw();
}

// ---------------------------------------------------------------------------------------------- one Pokemon
// a summary's moves: type, category, power, accuracy, then what the move does ({en, es} from the server: snapshots are shared)
function summaryMovesHtml(moves) {
  return (moves || []).map((m) => {
    const d = m.desc ? (m.desc[state.lang] || m.desc.en) : "";
    return `<div class="move" style="border-left-color:${TYPE_COLORS[m.type] || "#777"}">
      <div class="m">${esc(m.name)}</div><div class="d">${esc(m.type)} · ${esc(m.class)}${m.power ? ` · ${m.power}` : ""}${m.accuracy ? ` · ${m.accuracy}%` : ""}</div>
      ${d ? `<div class="mdesc">${esc(d)}</div>` : ""}</div>`;
  }).join("");
}
// everything about a Pokemon, read-only (a market listing): the same layout as its own page, without actions
function monInfoHtml(p) {
  const statRows = Object.entries(STAT_NAMES).map(([k, label]) => {
    const v = p.stats[k] ?? 0, pct = Math.min(100, Math.round((v / 400) * 100));
    const color = pct > 60 ? "var(--good)" : pct > 35 ? "var(--warn)" : "var(--bad)";
    const iv = (p.ivs || {})[IV_KEYS[k]] ?? "-", ev = (p.evs || {})[IV_KEYS[k]] ?? 0;
    return `<span class="muted">${label}</span><b>${v}</b><span class="bar"><i style="width:${pct}%;background:${color}"></i></span>
            <span class="dim" style="font-size:12px">${iv} / ${ev}</span>`;
  }).join("");
  const moves = summaryMovesHtml(p.moves);
  return `<div class="detail-head"><div class="aura-prev">${p.aura ? auraHtml(p.aura) : ""}${sprite(p.sprite)}</div><div>
      <div style="font-size:20px;font-weight:700">${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""}</div>
      <div class="muted">${p.nickname ? esc(p.species) + " · " : ""}#${p.dex} · ${t("level")} ${p.level}${p.battle_level ? ` (${t("battleAt")} ${p.battle_level})` : ""}</div>
      <div class="row" style="margin-top:6px">${p.types.map(chip).join("")}</div></div></div>
    <div class="kv">
      <span class="k">${t("ability")}</span><span>${esc(p.ability || "-")}${p.hidden_ability ? " (HA)" : ""}</span>
      ${p.item !== undefined ? `<span class="k">${t("item")}</span><span>${esc(p.item || t("none"))}</span>` : ""}
      <span class="k">${t("nature")}</span><span>${natureHtml(p.nature)}</span>
      ${p.tera_type ? `<span class="k">${t("tera")}</span><span>${chip(p.tera_type)}</span>` : ""}
      ${p.friendship != null ? `<span class="k">${t("friendship")}</span><span>${p.friendship}</span>` : ""}
      ${p.pass_bound ? `<span class="k">🎁</span><span class="dim">${t("passBound")}</span>` : ""}
      ${p.ot ? `<span class="k">${t("otLabel")}</span><span>${esc(p.ot)}</span>` : ""}
      ${p.met ? `<span class="k">${t("metLabel")}</span><span>${esc(p.met[state.lang] || p.met.en)}</span>` : ""}
      ${p.egg_groups ? `<span class="k">${t("eggGroupLabel")}</span><span>🥚 ${esc(p.egg_groups[state.lang] || p.egg_groups.en)}</span>` : ""}
      ${p.price != null ? `<span class="k">${t("mktSeller")}</span><span>${esc(p.seller || "-")} · <b>${p.price.toLocaleString()}</b></span>` : ""}
    </div>
    <h2>${t("stats")} <span class="dim" style="font-size:12px;font-weight:400">${t("ivs")} / ${t("evs")}</span></h2>
    <div class="bars">${statRows}</div>
    <h2>${t("moves")}</h2><div class="moves">${moves}</div>`;
}

// selling one of your Pokemon: the price, then it leaves your party / box until it sells or comes back
function sellMonSheet(p, done) {
  openSheet(`<h2 style="margin-top:0">${t("mktSellMon")}: ${esc(p.name)}</h2>
    <div class="field"><label>${t("mktPrice")}</label><input type="number" id="msell-price" min="1" value=""></div>
    <div class="muted" style="font-size:13px" id="msell-note"></div>
    <p class="muted" style="font-size:13px">${t("mktMonNote")}</p>
    <div class="row" style="margin-top:10px"><button class="btn primary" id="msell-ok">${t("mktList")}</button></div>`);
  $("#msell-price").oninput = () => {
    const price = Number($("#msell-price").value) || 0, tax = Math.floor(price * 0.05);
    $("#msell-note").textContent = price ? `${t("mktYouGet")}: ${(price - tax).toLocaleString()} (${t("mktTax")} ${tax.toLocaleString()})` : "";
  };
  $("#msell-ok").onclick = async () => {
    const res = await api("/api/market/sell_pokemon", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: p.id, price: Number($("#msell-price").value) }) });
    toast(res.messages || []); closeSheet(); state.me = await api("/api/me"); done();
  };
}

async function openPokemon(id, normalForm) {
  openSheet(`<div class="muted">${t("loading")}</div>`);
  let p = await api(`/api/pokemon/${id}`);
  const hasMega = !!p.normal;
  if (normalForm && hasMega) p = { ...p, ...p.normal };     // a Mega Stone holder: its plain form's stats
  const statRows = Object.entries(STAT_NAMES).map(([k, label]) => {
    const v = p.stats[k] ?? 0;
    const pct = Math.min(100, Math.round((v / 400) * 100));
    const color = pct > 60 ? "var(--good)" : pct > 35 ? "var(--warn)" : "var(--bad)";
    const iv = (p.ivs || {})[IV_KEYS[k]] ?? "-", ev = (p.evs || {})[IV_KEYS[k]] ?? 0;
    return `<span class="muted">${label}</span><b>${v}</b><span class="bar"><i style="width:${pct}%;background:${color}"></i></span>
            <span class="dim" style="font-size:12px">${iv} / ${ev}</span>`;
  }).join("");
  const moves = summaryMovesHtml(p.moves);
  const inParty = Boolean(p.slot);
  // evolving: the button only when an evolution is possible now; otherwise what each one still needs (evolution_status)
  const ev = p.evolution, g = (x) => x === "M" ? "♂" : "♀";
  const evoLine = (e) => (e.level && e.gender ? t("evoAtGender").replace("{lv}", e.level).replace("{g}", g(e.gender))
    : e.level ? t("evoAt").replace("{lv}", e.level) : t("evoGender").replace("{g}", g(e.gender))).replace("{name}", esc(e.target));
  const evoNow = ev && ev.ready.length ? [t("evoReady").replace("{name}", ev.ready.map(esc).join(" / "))] : [];
  const evoNote = ev && (evoNow.length || ev.later.length)
    ? `<div class="evo-note">${[...evoNow, ...ev.later.map(evoLine)].join("<br>")}</div>` : "";
  const evoBtn = ev && ev.ready.length ? `<button class="btn primary" id="a-evolve">✨ ${t("evolve")}</button>` : "";
  const formSel = p.forms.length ? `<div class="field"><label>${t("form")}</label><select id="a-form">${p.forms.map((f) =>
      `<option value="${f.key}" ${(p.form || "normal") === f.key ? "selected" : ""}>${esc(f.label)}</option>`).join("")}</select>
      <button class="btn" id="a-form-save">${t("changeForm")}</button></div>` : "";
  const partyActions = inParty ? `
      <div class="row"><button class="btn" id="a-moves">${t("manageMoves")}</button>${evoBtn}</div>${evoNote}${formSel}
      <div class="row"><button class="btn" id="a-hold">${t("equip")}</button>${p.item && !p.item_built_in ? `<button class="btn" id="a-unhold">${t("unequip")}</button>` : ""}
        <button class="btn" id="a-deposit">${t("toBox")}</button>
        ${p.slot > 1 ? `<button class="btn" id="a-up">${t("moveUp")}</button>` : ""}
        ${state.me.counts.party > p.slot ? `<button class="btn" id="a-down">${t("moveDown")}</button>` : ""}</div>
      <div class="field"><label>${t("battleLevel")}</label><input type="number" id="a-level" min="1" max="${p.level}" value="${p.battle_level || p.level}">
        <button class="btn" id="a-level-save">${t("save")}</button>${p.battle_level ? `<button class="btn" id="a-level-off">${t("reset")}</button>` : ""}</div>`
    : `<div class="row"><button class="btn" id="a-moves">${t("manageMoves")}</button><button class="btn" id="a-withdraw">${t("toParty")}</button><button class="btn" id="a-swap">${t("swapWith")}</button>
        ${p.item && !p.item_built_in ? `<button class="btn" id="a-unhold-box">${t("unequip")}</button>` : ""}${evoBtn}</div>${evoNote}${formSel}`;
  openSheet(`
    <div class="detail-head"><div class="aura-prev" id="a-aura-prev">${auraHtml(p.aura)}${sprite(p.sprite)}</div><div>
      <div style="font-size:20px;font-weight:700">${esc(p.name)} ${gender(p.gender)} ${p.shiny ? "★" : ""}
        ${p.pass_bound ? `<span class="gift-tag" title="${t("passBound")}">🎁 ${t("giftTag")}</span>` : `<button class="btn small fav-btn ${p.fav ? "on" : ""}" id="a-fav" title="${t(p.fav ? "favOff" : "favOn")}">${p.fav ? "♥" : "♡"}</button>`}</div>
      ${hasMega ? `<button class="btn small" id="a-megaview" style="margin:4px 0">${t(normalForm ? "seeMega" : "seeNormal")}</button>` : ""}
      <div class="muted">${p.nickname ? esc(p.species) + " · " : ""}#${p.dex} · ${t("level")} ${p.level}${p.battle_level ? ` (${t("battleAt")} ${p.battle_level})` : ""}</div>
      <div class="row" style="margin-top:6px">${p.types.map(chip).join("")}</div></div></div>
    <div class="kv">
      <span class="k">${t("ability")}</span><span>${esc(p.ability || "-")}${p.hidden_ability ? " (HA)" : ""}</span>
      <span class="k">${t("item")}</span><span>${esc(p.item || t("none"))}</span>
      <span class="k">${t("nature")}</span><span>${natureHtml(p.nature)}</span>
      ${p.tera_type ? `<span class="k">${t("tera")}</span><span>${p.tera_choice ? `<select id="a-tera" class="tera-pick">${p.tera_choice.types.map((ty) =>
        `<option value="${esc(ty)}" ${ty === p.tera_type ? "selected" : ""}>${esc(ty)}</option>`).join("")}</select>
        <button class="btn small" id="a-tera-save" hidden>${t("save")}</button> <span class="dim" style="font-size:12px">${t("qtTeraFree")}</span>`
        : chip(p.tera_type)}</span>` : ""}
      <span class="k">${t("friendship")}</span><span>${p.friendship ?? "-"}</span>
      ${p.pass_bound ? `<span class="k">🎁</span><span class="dim">${t("passBound")}</span>` : ""}
      ${p.ot ? `<span class="k">${t("otLabel")}</span><span>${esc(p.ot)}</span>` : ""}
      ${p.met ? `<span class="k">${t("metLabel")}</span><span>${esc(p.met[state.lang] || p.met.en)}</span>` : ""}
      ${p.egg_groups ? `<span class="k">${t("eggGroupLabel")}</span><span>🥚 ${esc(p.egg_groups[state.lang] || p.egg_groups.en)}</span>` : ""}
      <span class="k">${t("slot")}</span><span>${inParty ? `${t("party_short")} ${p.slot}` : t("box_short")}</span>
    </div>
    <h2>${t("actions")}</h2>${state.me.busy ? `<div class="muted">${t("busy")}</div>` : ""}
    <div class="actions">${partyActions}
      ${p.type_choice ? `<div class="field"><label>${t("typePick")}</label><select id="a-type">${p.type_choice.types.map((ty) =>
        `<option value="${ty}" ${p.type_choice.current === ty ? "selected" : ""}>${esc(ty)}</option>`).join("")}</select>
        <button class="btn" id="a-type-save" hidden>${t("save")}</button></div>
        <div class="dim" style="font-size:12px;margin:-4px 0 6px">${t("typePickHint")}</div>` : ""}
      ${AURAS.length ? `<div class="field"><label>✨ ${t("aura")}</label><select id="a-aura">
        <option value="">${t("auraNone")}</option>${AURAS.map((a) => `<option value="${esc(a)}" ${p.aura === a ? "selected" : ""}>${(state.me.auras || []).includes(a) ? "" : "🔒 "}${esc(t("auraNames")[a] || a)}</option>`).join("")}</select>
        <button class="btn" id="a-aura-save" hidden>${t("auraApply")}</button></div>
        <div class="dim" id="a-aura-note" style="font-size:12px;margin:-4px 0 6px">${t("auraHint")}</div>` : ""}
      <div class="field"><label>${t("nickname")}</label><input id="a-nick" maxlength="12" value="${esc(p.nickname || "")}">
        <button class="btn" id="a-nick-save">${t("save")}</button>${p.nickname ? `<button class="btn" id="a-nick-off">${t("reset")}</button>` : ""}</div>
      <div class="row"><button class="btn primary" id="a-qt"><img class="qt-i" src="/static/quinteto.svg" alt=""> ${t("qtEdit")}</button></div>
      <div class="row">${p.pass_bound ? "" : `<button class="btn" id="a-sell">${t("mktSellMon")}</button>`}
        ${p.pass_bound ? "" : `<button class="btn ds-danger" id="a-release">${t("releaseBtn")}</button>`}</div></div>
    <h2>${t("stats")} <span class="dim" style="font-size:12px;font-weight:400">${t("ivs")} / ${t("evs")}</span></h2>
    <div class="bars">${statRows}</div>
    <h2>${t("moves")}</h2><div class="moves">${moves}</div>`);
  const refresh = async () => { await openPokemon(id); refreshView(); };
  const on = (sel, fn) => { const el = $(sel); if (el) el.onclick = fn; };
  on("#a-hold", () => pickHeldItem(async (item) => { await act("hold", { item, slot: p.slot }); refresh(); }, p.fit));
  on("#a-unhold", async () => { await act("unhold", { slot: p.slot }); refresh(); });
  on("#a-deposit", async () => { await act("deposit", { party_slot: p.slot }); closeSheet(); refreshView(); });
  on("#a-up", async () => { await act("reorder", { a: p.slot, b: p.slot - 1 }); refresh(); });
  on("#a-down", async () => { await act("reorder", { a: p.slot, b: p.slot + 1 }); refresh(); });
  on("#a-level-save", async () => { await act("set_level", { slot: p.slot, level: $("#a-level").value }); refresh(); });
  on("#a-level-off", async () => { await act("set_level", { slot: p.slot, level: "off" }); refresh(); });
  on("#a-unhold-box", async () => { await act("unhold", { box_slot: p.box_slot }); refresh(); });
  on("#a-withdraw", async () => { await act("withdraw", { box_slot: p.box_slot }); closeSheet(); refreshView(); });
  on("#a-swap", () => pickPartyMon(async (slot) => { await act("swap", { party_slot: slot, box_slot: p.box_slot }); refreshView(); }));
  const where = inParty ? { slot: p.slot } : { box_slot: p.box_slot };
  on("#a-nick-save", async () => { await act("nickname", { ...where, name: $("#a-nick").value }); refresh(); });
  on("#a-nick-off", async () => { await act("nickname", { ...where, name: "reset" }); refresh(); });
  on("#a-evolve", async () => {
    const res = await act("evolve", { ...where });
    if (!res.choices || !res.choices.length) { refresh(); return; }
    openSheet(`<h2 style="margin-top:0">${t("evolveInto")}</h2>
      <div class="row">${res.choices.map((c, i) => `<button class="btn" data-evo="${i}">${esc(c.label)}</button>`).join("")}</div>`);
    document.querySelectorAll("[data-evo]").forEach((b) => {
      b.onclick = async () => { closeSheet(); await act("evolve", { ...where, target: res.choices[Number(b.dataset.evo)].value }); refreshView(); };
    });
  });
  on("#a-megaview", () => openPokemon(id, !normalForm));
  on("#a-form-save", async () => { await act("form", { ...where, form: $("#a-form").value }); refresh(); });
  on("#a-moves", () => openMoves(where, id));
  // picking an aura previews it on the sprite above; owned ones can then be applied, locked ones are preview only
  const auraSel = $("#a-aura");
  if (auraSel) auraSel.onchange = () => {
    const a = auraSel.value, prev = $("#a-aura-prev"), owned = !a || (state.me.auras || []).includes(a);
    prev.querySelectorAll(".aura").forEach((x) => x.remove());
    prev.insertAdjacentHTML("afterbegin", auraHtml(a));
    $("#a-aura-save").hidden = !owned || a === (p.aura || "");
    $("#a-aura-note").textContent = owned ? t("auraHint") : t("auraLocked");
  };
  on("#a-aura-save", async () => {
    await api("/api/aura", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: p.id, aura: auraSel.value }) });
    refresh();
  });
  const typeSel = $("#a-type");
  if (typeSel) typeSel.onchange = () => { $("#a-type-save").hidden = typeSel.value === p.type_choice.current; };
  on("#a-type-save", async () => {
    const res = await api("/api/type_item", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: p.id, type: typeSel.value }) });
    if (res.messages && res.messages.length) toast(res.messages);
    refresh();
  });
  const teraSel = $("#a-tera");                    // the Tera Type: free, changed right here
  if (teraSel) teraSel.onchange = () => { $("#a-tera-save").hidden = teraSel.value === p.tera_type; };
  on("#a-tera-save", async () => {
    const res = await api("/api/quintetos/edit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: p.id, tera: teraSel.value }) });
    if (res && res.messages && res.messages.length) toast(res.messages);
    await openPokemon(id, normalForm); refreshView();   // Rayquaza's plain-form view stays where it was
  });
  on("#a-sell", () => sellMonSheet(p, refreshView));
  on("#a-qt", () => { state.trainId = p.id; state.trainExtra = inParty ? null : { id: p.id, name: p.name, box_slot: p.box_slot }; go("training"); });
  on("#a-fav", async () => {
    await api("/api/favorite", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: p.id, on: !p.fav }) });
    toast([t(p.fav ? "favRemoved" : "favAdded")]);
    refresh();
  });
  on("#a-release", () => {
    const rare = p.shiny || p.legendary;
    openSheet(`<h2 style="margin-top:0">${t("releaseConfirm")} ${esc(p.name)}?</h2>
      <p class="muted">${t("releaseWarn")}${rare ? ` <b style="color:var(--warn)">${t("rareWarn")}</b>` : ""}</p>
      <div class="row"><button class="btn ds-danger" id="rel-yes">${t("releaseBtn")}</button></div>`);
    $("#rel-yes").onclick = async () => { closeSheet(); await act("release", where); refreshView(); };
  });
}

function closeSheet() { $("#sheet").classList.add("hidden"); }
// the player closes it (✕, a tap outside, Escape, Android's back): through its ✕, which for a battle's menu (the ball
// list, the party) also tells the server, so the menu doesn't come back over the battle later
function dismissSheet() { const x = $("#sheet-card .close"); if (x) x.click(); else closeSheet(); }

// a Pokemon's IVs, nature, ability and gender are paid in Quintetos (quintetos.py), on the Training page
const QT_STATS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];

// ---------------------------------------------------------------------------------------------- battles
async function showFight(menu = false) {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const st = await api("/api/play/state");
  if (!menu && st.main && (st.in_battle || st.next || st.main.components.length)) return renderPlay(st);   // a battle / pending screen
  const [{ party }, { types, regions = [], eggs = [], all = [] }, { badges, region: gymRegion = { name: "Kanto", dex: [1, 151] } }, cd] = await Promise.all([api("/api/party"), api("/api/routes"), api("/api/badges"),
    api("/api/fight-status").catch(() => ({}))]);
  // on cooldown: a live countdown instead of the Start button
  const wait = (until) => until ? `<span class="tag cd">⏳ <span data-cd="${until}">${clock(until)}</span></span>` : "";
  const leadSel = `<select id="lead"><option value="">${t("leadAuto")}</option>${party.map((p) =>
    `<option value="${p.slot}">${p.slot}. ${esc(p.name)} (${t("level")} ${p.battle_level || p.level})</option>`).join("")}</select>`;
  const readyGyms = badges.filter((b) => b.won && b.rematch_at === 0);
  const pickGym = (readyGyms[0] || badges.find((b) => !b.won && !b.locked) || {}).key;   // a rematch that's ready, else the next one
  const card = (id, title, desc, extra = "", until = null, pic = null, cls = "") => `<div class="card fight mode">
    ${pic ? `<div class="mart ${cls}"><img src="${pic}" alt="" ${id === "f-explore" ? 'id="explore-art"' : ""}></div>` : ""}
    <div class="minfo"><div class="m">${title}</div><div class="d">${desc}</div></div>
    <div class="mgo">${until ? wait(until) : `<button class="btn primary go-btn" id="${id}" title="${t("start")}" aria-label="${t("start")}">▶</button>`}</div>
    ${extra ? `<div class="mextra">${extra}</div>` : ""}</div>`;
  // explore everything, or by type, region or egg group: one row of chips per mode
  const ROUTE_MODES = { all, type: types, region: regions, egg: eggs };
  const modeOf = (key) => Object.keys(ROUTE_MODES).find((m) => ROUTE_MODES[m].some((r) => r.key === key));
  if (!state.route && state.me && modeOf(state.me.last_route)) {     // the route explored last (kept by the server)
    state.route = state.me.last_route; state.routeMode = modeOf(state.route);
  }
  if (!ROUTE_MODES[state.routeMode] || !ROUTE_MODES[state.routeMode].length) state.routeMode = modeOf(state.route) || "type";
  const inMode = (m) => ROUTE_MODES[m].some((r) => r.key === state.route) ? state.route : (ROUTE_MODES[m][0] || {}).key;
  const route = inMode(state.routeMode);
  const chips = (m, on) => ROUTE_MODES[m].map((r) => `<button class="chip tpick ${m !== "type" ? "rpick" : ""} ${r.key === on ? "on" : ""}"
    data-route="${esc(r.key)}" ${m === "type" ? `style="background:${typeColor(r.key)}"` : ""}>${esc(r.name)}</button>`).join("");
  const medals = badges.filter((b) => !b.elite).map((b) => `<span class="medal ${b.won ? "got" : ""}" title="${esc(b.leader)} · ${esc(b.badge || "")}"
    style="--mc:${typeColor(b.type)}"></span>`).join("");
  $("#view").innerHTML = `
    <div class="field lead-row"><label>${t("lead")}</label>${leadSel}</div>
    <div class="grid list">
      ${card("f-explore", t("explore"), t("exploreDesc"), `<input type="hidden" id="route" value="${esc(route || "")}">
        <div class="route-mode">${Object.keys(ROUTE_MODES).filter((m) => ROUTE_MODES[m].length).map((m) =>
          `<button class="${m === state.routeMode ? "on" : ""}" data-rmode="${m}">${t("explore_" + m)}</button>`).join("")}</div>
        <div class="type-pick" id="route-chips">${chips(state.routeMode, route)}</div>
        <div class="shiny-chain" id="shiny-chain"></div>`, null, art(routeArt(route)[0]), "g-explore")}
      ${card("f-boss", t("boss") + (cd.boss_name ? `: ${esc(cd.boss_name)}` : ""), t("bossDesc"), "", cd.boss, art(150), "g-boss")}
      ${card("f-gym", t("gyms") + (readyGyms.length ? ` <span class="tag ready">${readyGyms.length === 1
        ? t("rematchReady") : `${readyGyms.length} ${t("rematchesReady")}`}</span>` : ""), fillTpl(t("gymsDesc"), gymRegion.name, gymRegion.dex[0], gymRegion.dex[1]),
        `<div class="medals">${medals}</div><select id="leader">${badges.map((b) => `<option value="${b.key}" ${b.key === pickGym ? "selected" : ""} ${b.locked ? "disabled" : ""}>${
          b.elite ? `${esc(t(b.title === "Champion" ? "champion" : "eliteFour"))} · ` : ""}${b.locked ? "🔒 " : ""}${esc(b.leader)}
          (${esc(b.type === "Mixed" ? t("mixedType") : b.type)}) · ${t("level")} ${b.level}${!b.won ? "" : b.rematch_at == null ? " ✓" : b.rematch_at ? ` ✓ · ${t("rematchNext")} ${relTime(b.rematch_at)}`
          : ` ✓ · ⚔ ${t("rematchReady")}`}</option>`).join("")}</select>`, null, art(95), "g-gym")}
    </div>`;
  const bindChips = () => $("#view").querySelectorAll("[data-route]").forEach((b) => (b.onclick = () => {
    state.route = $("#route").value = b.dataset.route;
    $("#view").querySelectorAll("[data-route]").forEach((x) => x.classList.toggle("on", x === b));
    exploreArt(true);
    renderChain();
  }));
  // under the route chips: the species hunts and the incubator
  const renderChain = () => {
    const el = $("#shiny-chain");
    if (!el) return;
    const so = state.me && state.me.shiny_odds;
    el.innerHTML = (so ? `<div>✨ ${t("shinyOdds").replace("{0}", Number(so).toLocaleString(state.lang))}</div>` : "") + huntList(state.me && state.me.hunt).map((h) => `<div class="charm">${h.legend ? "⭐" : "🎯"} ${t(h.legend ? "huntLineLegend" : "huntLine").replace("{0}", esc(h.name))}${h.odds ? ` <span class="dim">${t("huntChain").replace("{0}", Number(h.chain || 0).toLocaleString(state.lang)).replace("{1}", Number(h.odds).toLocaleString(state.lang))}</span>` : ""}</div>`).join("")
      + incubLine(state.me && state.me.incubator);
  };
  renderChain();
  api("/api/me").then((me) => { if (me && me.registered) { state.me = me; renderChain(); } }).catch(() => {});
  exploreArt();
  bindChips();
  $("#view").querySelectorAll("[data-rmode]").forEach((b) => (b.onclick = () => {
    state.routeMode = b.dataset.rmode;
    $("#view").querySelectorAll("[data-rmode]").forEach((x) => x.classList.toggle("on", x === b));
    state.route = $("#route").value = inMode(state.routeMode);
    $("#route-chips").innerHTML = chips(state.routeMode, state.route);
    bindChips();
    exploreArt(true);
    renderChain();
  }));
  const lead = () => $("#lead").value || null;
  const begin = async (command, args = {}) => {
    $("#view").querySelectorAll("button").forEach((b) => (b.disabled = true));
    const st2 = await api("/api/play/start", { method: "POST", headers: { "Content-Type": "application/json" },
                                                body: JSON.stringify({ command, args: { slot: lead(), ...args } }) });
    if (st2.main) renderPlay(st2); else { toast(st2.notes || []); showFight(true); }
  };
  $("#f-explore").onclick = () => begin("explore", { route_name: $("#route").value });
  if ($("#f-boss")) $("#f-boss").onclick = () => begin("boss");
  clearInterval(state.cdTimer);                               // the countdowns tick while the tab is open
  state.cdTimer = setInterval(() => {
    const els = document.querySelectorAll("[data-cd]");
    if (!els.length || state.tab !== "fight") { clearInterval(state.cdTimer); return; }
    els.forEach((el) => { const u = Number(el.dataset.cd); el.textContent = clock(u); if (u <= Date.now() / 1000) { clearInterval(state.cdTimer); showFight(true); } });
  }, 1000);
  $("#f-gym").onclick = () => begin("gym", { leader: $("#leader").value });
}

// ---------------------------------------------------------------------------------------------- phase 4
async function showWelcome() {
  $("#tabs").innerHTML = "";
  $("#view").innerHTML = `<div class="card center-card"><div style="font-size:22px;font-weight:700">${t("welcome")}</div>
    <p class="muted">${t("welcomeDesc")}</p>
    <div class="field" style="text-align:left"><label>${t("trainerName")}</label>
      <input id="w-name" maxlength="20" autocomplete="off" value="${esc(state.me.suggested_name || "")}" placeholder="${t("trainerNameHint")}"></div>
    <button class="btn primary" id="w-register">${t("registerBtn")}</button></div>`;
  $("#w-register").onclick = async () => {
    $("#w-register").disabled = true;
    await act("register", { name: $("#w-name").value.trim() });
    if (state.me.registered) showStarters(); else $("#w-register").disabled = false;
  };
}

async function showStarters() {
  $("#tabs").innerHTML = "";
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const { gens } = await api("/api/starters");
  $("#view").innerHTML = `<h2 style="margin-top:0">${t("pickStarter")}</h2><p class="muted">${t("pickStarterDesc")}</p>
    ${gens.map((g) => `<div class="gen"><div class="muted" style="margin:12px 0 6px">${esc(g.gen)}</div><div class="grid starters">${g.starters.map((s) =>
      `<button class="card mon starter" data-starter="${s.key}" data-name="${esc(s.name)}">${sprite(s.sprite)}<div class="info">
        <div class="name">${esc(s.name)}</div><div class="row">${s.types.map(chip).join("")}</div></div></button>`).join("")}</div></div>`).join("")}`;
  $("#view").querySelectorAll("[data-starter]").forEach((b) => (b.onclick = () => {
    openSheet(`<h2 style="margin-top:0">${t("starterConfirm")} ${esc(b.dataset.name)}?</h2>
      <div class="row"><button class="btn primary" id="st-yes">${t("choose")}</button></div>`);
    $("#st-yes").onclick = async () => {
      closeSheet();
      await act("starter", { starter: b.dataset.starter });
      if (!state.me.needs_starter) go("profile");
    };
  }));
}

function renderRanking(r) {
  const el = $("#ranking");
  if (!el) return;
  const me = r.me;
  el.innerHTML = `<div class="m">${t("ranking")} · ${t("season")} ${r.season}</div>
    <div class="kv" style="margin:8px 0">
      <span class="k">${t("rating")}</span><span><b>${me.rating}</b> (${esc(me.tier)})</span>
      <span class="k">${t("peak")}</span><span>${me.peak}</span>
      <span class="k">${t("position")}</span><span>${me.position ? `#${me.position}` : t("notPlaced")}</span>
      <span class="k">${t("record")}</span><span>${me.wins}-${me.losses}-${me.draws}</span></div>
    <div class="muted" style="font-size:13px;margin-top:10px">${t("top10")}</div>
    ${r.top.length ? `<ol class="lb">${r.top.map((x) => `<li class="${x.me ? "me" : ""}"><span>${esc(x.name)}</span>
      <span><b>${x.rating}</b> <span class="muted">${esc(x.tier)} · ${x.wins}-${x.losses}-${x.draws}</span></span></li>`).join("")}</ol>`
      : `<div class="muted">${t("noRanked")}</div>`}`;
}

const moveRow = (m, attrs = "") => `<button class="move pick" ${attrs} style="border-left-color:${TYPE_COLORS[m.type] || "#777"}">
  <div class="m">${esc(m.name)}${m.level ? ` <span class="dim" style="font-size:12px">${t("lvShort")} ${m.level}</span>` : ""}</div>
  <div class="d">${esc(m.type)} · ${esc(m.class)}${m.power ? ` · ${m.power}` : ""}${m.eff && m.eff !== m.power ? ` <b class="mv-eff" title="${esc(t("effPowHint"))}">→ ${m.eff}</b>` : ""}${m.accuracy ? ` · ${m.accuracy}%` : ""}${m.pp ? ` · ${m.pp} PP` : ""}</div>
  ${m.desc ? `<div class="mdesc">${esc(m.desc)}</div>` : ""}</button>`;

// text search without case or accents ("pajaro" finds "Pájaro")
const fold = (x) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// the moves it can learn: damaging ones by what they're worth on it (power with its ability and item, x STAB), then
// status moves A-Z; the text filter narrows them as you type
const learnOrder = (list) => [...list].sort((a, b) => (!a.eff - !b.eff) || ((b.eff || 0) - (a.eff || 0)) || a.name.localeCompare(b.name));
const moveMatch = (m, cls, text) => (!cls || m.class.toLowerCase() === cls) &&
  (!text || [m.name, m.type, m.desc || ""].some((x) => fold(x).includes(fold(text))));

// `where`: {slot} (party) or {box_slot} (a boxed Pokemon: its moves change from the Box too, even mid-battle)
async function openMoves(where, detailId, cls = "", text = "") {
  if (typeof where !== "object") where = { slot: where };
  openSheet(`<div class="muted">${t("loading")}</div>`);
  const data = await api(where.box_slot ? `/api/moves/box/${where.box_slot}` : `/api/moves/${where.slot}`);
  const sorted = learnOrder(data.learnable);
  openSheet(`<h2 style="margin-top:0">${t("movesOf")} ${esc(data.name)}</h2>
    <div class="muted" style="font-size:13px">${t("current")}</div><div class="moves">${data.current.map((m, i) => `<div class="move-row">${moveRow(m, "disabled")}
      <div class="order"><button class="btn small" data-mup="${i + 1}" ${i === 0 ? "disabled" : ""}>▲</button>
        <button class="btn small" data-mdown="${i + 1}" ${i === data.current.length - 1 ? "disabled" : ""}>▼</button></div></div>`).join("")}</div>
    <div class="muted" style="font-size:13px;margin-top:12px">${t("learnable")} (${data.learnable.length})</div>
    <div class="row" style="margin:6px 0">${[["", "all"], ["physical", "physical"], ["special", "special"], ["status", "status"]].map(([k, l]) =>
      `<button class="btn small ${cls === k ? "primary" : ""}" data-cls="${k}">${t(l)}</button>`).join("")}
      <input id="mv-filter" class="search" placeholder="${t("filterMoves")}" value="${esc(text)}" style="flex:1;min-width:120px"></div>
    <div class="moves learn" id="mv-learn"></div>`);
  const learnRows = (list) => list.length ? list.map((m) => moveRow(m, `data-learn="${m.slug}" data-name="${esc(m.name)}"`)).join("")
    : `<div class="muted">${t("noMoves")}</div>`;
  const paint = () => {                                // the class buttons and the text box filter here, as you type
    $("#mv-learn").innerHTML = learnRows(sorted.filter((m) => moveMatch(m, cls, text)));
    bindLearn();
  };
  $("#sheet-card").querySelectorAll("[data-cls]").forEach((b) => (b.onclick = () => {
    cls = b.dataset.cls;
    $("#sheet-card").querySelectorAll("[data-cls]").forEach((x) => x.classList.toggle("primary", x.dataset.cls === cls));
    paint();
  }));
  $("#mv-filter").oninput = () => { text = $("#mv-filter").value; paint(); };
  const reorderMove = async (a, b) => {                // the order of the move buttons in battle
    $("#sheet-card").querySelectorAll(".order .btn").forEach((x) => (x.disabled = true));
    await api("/api/action", { method: "POST", headers: { "Content-Type": "application/json" },
                               body: JSON.stringify({ action: "swap_moves", ...where, a, b }) });
    openMoves(where, detailId, cls, $("#mv-filter") ? $("#mv-filter").value : text); refreshView();
  };
  $("#sheet-card").querySelectorAll("[data-mup]").forEach((b) => (b.onclick = () => reorderMove(Number(b.dataset.mup), Number(b.dataset.mup) - 1)));
  $("#sheet-card").querySelectorAll("[data-mdown]").forEach((b) => (b.onclick = () => reorderMove(Number(b.dataset.mdown), Number(b.dataset.mdown) + 1)));
  const done = async () => { await openMoves(where, detailId, cls, text); refreshView(); };
  function bindLearn() { $("#mv-learn").querySelectorAll("[data-learn]").forEach((b) => (b.onclick = () => {
    const move = b.dataset.learn, name = b.dataset.name;
    if (data.current.length < 4) {
      openSheet(`<h2 style="margin-top:0">${t("learnConfirm")} ${esc(name)}?</h2>
        <div class="row"><button class="btn primary" id="lr-yes">${t("yes")}</button></div>`);
      $("#lr-yes").onclick = async () => { await act("learn", { ...where, move }); done(); };
      return;
    }
    openSheet(`<h2 style="margin-top:0">${t("forgetWhich")} ${esc(name)}?</h2>
      <div class="moves">${data.current.map((m) => moveRow(m, `data-forget="${m.slug}"`)).join("")}</div>`);
    $("#sheet-card").querySelectorAll("[data-forget]").forEach((f) => (f.onclick = async () => {
      await act("learn", { ...where, move, forget: f.dataset.forget }); done();
    }));
  })); }
  paint();
}

// The Pokedex: every species, the caught ones in colour with a Poke Ball, the rest in grey; filters by name / number,
// region, type, caught / seen and legendaries. A species opens its page.
async function showDex() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/dex/all");                     // fresh each time: a catch shows up at once
  const f = state.dexFilter || (state.dexFilter = { q: "", region: "", type: "", status: "", kind: "", sort: "num" });
  const opt = (v, label, cur) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(label)}</option>`;
  const legends = new Set(d.legendary);
  const typeSets = Object.fromEntries(Object.entries(d.types).map(([k, ids]) => [k, new Set(ids)]));
  $("#view").innerHTML = `
    <div class="card dex-top"><div class="row"><b>${t("dexCaughtN")} ${d.caught}/${d.total}</b><span class="dim">· ${t("dexSeenN")} ${d.seen}</span><span class="dim">· <span class="dex-star">★</span> ${d.shiny}</span>
      <span class="dim" id="dex-shown" style="margin-left:auto"></span></div>
      <div class="bar" style="margin-top:6px"><i style="width:${(100 * d.caught / Math.max(1, d.total)).toFixed(1)}%;background:var(--good)"></i></div></div>
    <div class="row dex-filters">
      <input id="dex-q" class="search" placeholder="${t("dexHint")}" value="${esc(f.q)}" style="flex:1;min-width:160px">
      <select id="dex-region">${opt("", t("dexAllRegions"), f.region)}${d.regions.map((r) => opt(r.key, `${r.name} (${r.from}-${r.to})`, f.region)).join("")}</select>
      <select id="dex-type">${opt("", t("dexAllTypes"), f.type)}${Object.keys(d.types).map((ty) => opt(ty, ty, f.type)).join("")}</select>
      <select id="dex-status">${[["", "dexAll"], ["caught", "dexOnlyCaught"], ["seen", "dexOnlySeen"], ["missing", "dexMissing"], ["unseen", "dexUnseen"]].map(([v, k]) => opt(v, t(k), f.status)).join("")}</select>
      <select id="dex-kind">${[["", "dexAnyKind"], ["legend", "dexLegends"], ["normal", "dexNoLegends"]].map(([v, k]) => opt(v, t(k), f.kind)).join("")}</select>
      <select id="dex-sort">${[["num", "dexSortNum"], ["name", "dexSortName"]].map(([v, k]) => opt(v, `${t("dexSort")}: ${t(k)}`, f.sort)).join("")}</select>
    </div><div class="dex-grid" id="dex-grid"></div>`;
  const draw = () => {
    const q = f.q.trim().toLowerCase(), region = d.regions.find((r) => r.key === f.region);
    let list = d.entries.filter(([id, name, mark]) => {
      if (q && !(String(id) === q.replace(/^#/, "") || (name && name.toLowerCase().includes(q)))) return false;
      if (region && (id < region.from || id > region.to)) return false;
      if (f.type && !(typeSets[f.type] && typeSets[f.type].has(id))) return false;
      if (f.status === "caught" && mark !== 2) return false;
      if (f.status === "seen" && mark !== 1) return false;
      if (f.status === "missing" && mark === 2) return false;
      if (f.status === "unseen" && mark !== 0) return false;
      if (f.kind === "legend" && !legends.has(id)) return false;
      if (f.kind === "normal" && legends.has(id)) return false;
      return true;
    });
    if (f.sort === "name") list = [...list].sort((a, b) => (a[1] || "\uffff").localeCompare(b[1] || "\uffff"));
    $("#dex-shown").textContent = `${t("dexShown")} ${list.length}`;
    $("#dex-grid").innerHTML = list.map(([id, name, mark, shiny]) => `
      <button class="dex-cell ${mark === 2 ? "caught" : mark === 1 ? "seen" : "unseen"}" data-id="${id}" title="#${id} ${esc(name || "???")}">
        ${mark === 2 ? `<i class="dexball caught"></i>` : ""}${shiny ? `<b class="dex-star">★</b>` : ""}${name
          ? `<img src="${esc(d.sprite.replace("{id}", id))}" alt="" loading="lazy">` : `<span class="dex-unknown">?</span>`}
        <span class="n">#${id}</span><span class="nm">${esc(name || "???")}</span></button>`).join("");
    $("#dex-grid").querySelectorAll("[data-id]").forEach((b) => (b.onclick = () => openDexSheet(b.dataset.id)));
  };
  $("#dex-q").oninput = (e) => { f.q = e.target.value; draw(); };
  $("#dex-q").onkeydown = (e) => { if (e.key === "Enter" && f.q.trim()) openDexSheet(f.q.trim().replace(/^#/, "")); };
  for (const k of ["region", "type", "status", "kind", "sort"]) $(`#dex-${k}`).onchange = (e) => { f[k] = e.target.value; draw(); };
  draw();
}

// One species' page (types, base stats, capture rate, growth, abilities); both sprites when the trainer has it shiny.
// `form` (an index into d.forms: its Megas, regional forms... dex_forms.py) shows that form's picture, types, stats and
// abilities instead; the rest (capture rate, line, routes) is the species'.
function dexCardHtml(d, form) {
  if (d.hidden) return `<div class="detail-head"><div class="dex-unknown big">?</div><div><div style="font-size:20px;font-weight:700">#${d.id} ???</div>
    <div class="muted" style="margin-top:6px">${t("dexUnseenInfo")}</div></div></div>`;
  if (d.dex === "seen") return `<div class="detail-head">${sprite(d.sprite, "dex-grey")}<div><div style="font-size:20px;font-weight:700">#${d.id} ${esc(d.name)}</div>
    <div class="row" style="margin-top:6px">${d.types.map(chip).join("")}</div>
    <div class="muted" style="margin-top:6px">${t("dexSeenInfo")}</div></div></div>`;
  const base = d, f = form != null && d.forms && d.forms[form];
  if (f) d = { ...d, name: f.name, types: f.types, stats: f.stats, total: f.total, abilities: f.abilities,
               hidden_abilities: f.hidden_abilities, sprite: f.sprite, sprite_shiny: d.shiny ? f.sprite_shiny || null : null };
  const names = t("statNames"), keys = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];
  const bars = keys.map((k) => {
    const v = d.stats[k] || 0, pct = Math.min(100, Math.round((v / 200) * 100));
    const color = v >= 100 ? "var(--good)" : v >= 70 ? "var(--warn)" : "var(--bad)";
    return `<span class="muted">${esc(names[k])}</span><b>${v}</b><span class="bar"><i style="width:${pct}%;background:${color}"></i></span><span></span>`;
  }).join("");
  const ab = (a, hidden) => `<button class="btn small" data-ab="${esc(a)}">${esc(a)}${hidden ? ` (${t("hiddenAb")})` : ""}</button>`;
  const pics = d.sprite_shiny ? `<div class="dex-pics">${sprite(d.sprite)}<span class="shiny-pic">${sprite(d.sprite_shiny)}<b class="dex-star">★</b></span></div>`
    : sprite(d.sprite, d.dex === "caught" ? "" : "dex-grey");
  return `<div class="detail-head">${pics}<div><div style="font-size:20px;font-weight:700">${d.dex === "caught" ? `<i class="dexball caught" title="${t("dexCaught")}"></i> ` : ""}#${d.id} ${esc(d.name)}${d.shiny ? ' <span class="dex-star">★</span>' : ""}</div>
      <div class="row" style="margin-top:6px">${d.types.map(chip).join("")}${d.legendary ? `<span class="tag">${t("legendaryTag")}</span>` : ""}</div>
      ${d.owned ? `<div class="muted" style="font-size:13px;margin-top:4px">${t("owned")}: ${d.owned}</div>` : ""}
      ${d.dex === "caught" ? `<div class="row" style="margin-top:6px"><button class="btn small ${d.hunting ? "primary" : ""}" data-hunt="${d.id}"${d.hunting ? " data-stop" : ""}>${d.hunt_legend ? "⭐" : "🎯"} ${t(d.hunting ? "huntStop" : "huntBtn")}</button></div>
        <div class="dim" style="font-size:12px;margin-top:4px">${t(d.hunting ? "huntOn" : "huntDesc")}</div>` : ""}</div></div>
    ${dexFormsHtml(base, form)}
    <h2>${t("baseStats")} <span class="dim" style="font-size:12px;font-weight:400">Total ${d.total}</span></h2><div class="bars wide">${bars}</div>
    <div class="kv" style="margin-top:12px">
      ${d.rarity ? `<span class="k">${t("dexRarity")}</span><span><span class="rar r-${d.rarity === "very_rare" ? "epic" : d.rarity}">${esc(t("dexTiers")[d.rarity] || d.rarity)}</span></span>` : ""}
      <span class="k">${t("captureRate")}</span><span>${d.capture_rate ?? "-"}</span>
      <span class="k">${t("growth")}</span><span>${esc(d.growth || "-")}</span>
      ${d.egg_groups ? `<span class="k">${t("eggGroupLabel")}</span><span>🥚 ${esc(d.egg_groups.length ? d.egg_groups.join(" · ") : "-")}</span>` : ""}
      ${d.gender ? `<span class="k">${t("dexGender")}</span><span>${d.gender.genderless ? t("dexGenderless")
        : `<span style="color:#6aa8ff">♂ ${d.gender.male}%</span> · <span style="color:#ff7eb6">♀ ${d.gender.female}%</span>`}</span>` : ""}</div>
    <h2>${t("abilities")}</h2><div class="row">${d.abilities.map((a) => ab(a, false)).join("")}${d.hidden_abilities.map((a) => ab(a, true)).join("")}</div>
    ${d.line && d.line.length ? `<h2>${t("dexLine")}</h2><div class="dex-line">${d.line.map((s) => `<button class="dex-evo${s.id === d.id ? " on" : ""}" data-dexevo="${s.id}" style="margin-left:${s.depth * 14}px">
      ${s.depth ? `<span class="dim">↳ ${esc(s.level || "")}</span>` : ""}${sprite(s.sprite)}<b>${esc(s.name)}</b></button>`).join("")}</div>` : ""}
    ${d.routes ? `<h2>${t("dexWhere")}</h2>${d.routes.length ? `<div class="row" style="gap:6px">${d.routes.map((r) => `<span class="tag">${esc(r)}</span>`).join("")}</div>`
      : `<div class="dim">${t("dexNowhere")}</div>`}` : ""}`;
}

// An ability's text in the sheet; `back` (optional) returns to what was there.
function bindDexAbilities(root, back) {
  root.querySelectorAll("[data-ab]").forEach((b) => (b.onclick = async () => {
    openSheet(`<div class="muted">${t("loading")}</div>`);
    const a = await api(`/api/ability?name=${encodeURIComponent(b.dataset.ab)}`);
    openSheet(`${back ? `<button class="btn small" id="dex-ab-back">←</button>` : ""}<h2 style="margin-top:${back ? "8px" : "0"}">${esc(a.name || b.dataset.ab)}</h2>${a.custom ? `<div class="tag">${t("customAb")}</div>` : ""}
      <p>${fmt(a.text || "")}</p>`);
    if (back) $("#dex-ab-back").onclick = back;
  }));
}

// A species from the Pokedex grid, in the sheet over it.
async function openDexSheet(id, form) {
  openSheet(`<div class="muted">${t("loading")}</div>`);
  const d = await api(`/api/dex?q=${encodeURIComponent(id)}`);
  if (!d.found) { openSheet(`<div class="muted">${t("dexNotFound")}</div>`); return; }
  drawDexSheet(d, form);
}

function drawDexSheet(d, form) {
  openSheet(dexCardHtml(d, form));
  const card = $("#sheet-card");
  card.querySelectorAll("[data-dexevo]").forEach((b) => { if (Number(b.dataset.dexevo) !== d.id) b.onclick = () => openDexSheet(b.dataset.dexevo); });
  card.querySelectorAll("[data-dexform]").forEach((b) => (b.onclick = () => {
    const i = b.dataset.dexform === "" ? null : Number(b.dataset.dexform);
    if (i !== (form ?? null)) drawDexSheet(d, i);
  }));
  bindDexAbilities(card, () => openDexSheet(d.id, form));
  bindHunt(card, () => openDexSheet(d.id, form));
}

// The species' forms (dex_forms.py) as a row of picture buttons, the normal one first; the one shown is lit, and a
// Mega / Primal / item form names what it takes.
function dexFormsHtml(d, form) {
  if (!d.forms || !d.forms.length) return "";
  const cur = form ?? null, f = cur != null ? d.forms[cur] : null;
  const btn = (i, name, pic) => `<button class="dex-form${i === cur ? " on" : ""}" data-dexform="${i ?? ""}">${sprite(pic)}<span>${esc(name)}</span></button>`;
  const how = f && f.item ? `<div class="dex-how">${f.item.icon ? `<img src="${esc(f.item.icon)}" alt="">` : ""}${esc(t("dexFormItem").replace("{0}", f.item.name))}</div>`
    : f && f.move ? `<div class="dex-how">${esc(t("dexFormMove").replace("{0}", f.move))}</div>` : "";
  return `<h2>${t("dexForms")}</h2><div class="dex-forms">${btn(null, d.name, d.sprite)}${d.forms.map((x, i) => btn(i, x.name, x.sprite)).join("")}</div>${how}`;
}

// A raid catch at a glance: which stats are at 31, its ability (HA) and nature; the full summary is a tap away.
function caughtBox(m, id) {
  const keys = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"], short = BR_SHORT[state.lang] || BR_SHORT.es;
  const ivs = m.ivs || {}, n31 = keys.filter((k) => ivs[k] === 31).length;
  openSheet(`<div class="cbox"><div class="cbox-head">${sprite(m.sprite)}<div><div class="cbox-name">${esc(m.name)}${m.shiny ? ' <span class="dex-star">★</span>' : ""}
 ${gender(m.gender)}</div>
      <div class="dim">${t("lvShort")} ${m.level}${m.nature ? ` · ${natureHtml(m.nature)}` : ""}</div></div></div>
    <div class="cbox-ab">🧬 <b>${esc(m.ability || "-")}</b>${m.hidden_ability ? ' <span class="tag">HA</span>' : ""}</div>
    <div class="cbox-n">${n31}×31</div>
    <div class="cbox-ivs">${keys.map((k, i) => `<span class="${ivs[k] === 31 ? "on" : ""}"><small>${short[i]}</small><b>${ivs[k] ?? "?"}</b></span>`).join("")}</div>
    <div class="row" style="margin-top:12px"><button class="btn" id="cbox-full">${t("cboxFull")}</button></div></div>`);
  $("#cbox-full").onclick = () => openPokemon(id);
}

// what /api/me "hunt" holds: a list (a normal hunt and a legendary one); an older page's single entry still reads
function huntList(h) { return !h ? [] : Array.isArray(h) ? h : [h]; }

// The Pokedex's Hunt button (hunt.py): a normal species and a legendary one at a time, each in its own slot (hunting
// another one replaces that slot's); pressing it on a hunted one stops that hunt.
function bindHunt(root, again) {
  const b = root && root.querySelector("[data-hunt]");
  if (!b) return;
  b.onclick = async () => {
    const res = await api("/api/hunt", { method: "POST", headers: { "Content-Type": "application/json" },
                                          body: JSON.stringify(b.hasAttribute("data-stop") ? { stop: Number(b.dataset.hunt) } : { id: Number(b.dataset.hunt) }) });
    if (res.messages && res.messages.length) { toast(res.messages); return; }
    if (state.me) state.me.hunt = res.hunt;
    const now = huntList(res.hunt).find((h) => h.id === Number(b.dataset.hunt));
    toast([now ? t("huntStarted").replace("{0}", now.name) : t("huntStopped")]);
    again();
  };
}


// the developer's PayPal (only when the bot has a link set)
function donateCard() {
  const url = state.me && state.me.donate_url;
  if (!url) return "";
  setTimeout(() => { const b = $("#donate"); if (b) b.onclick = () => openLink(url.startsWith("http") ? url : `https://${url}`); }, 0);
  return `<div class="card donate-card row" style="justify-content:space-between;margin-top:10px;gap:10px">
    <span class="muted" style="font-size:13px">${t("donateText")}</span>
    <button class="btn primary" id="donate">💙 ${t("donate")}</button></div>`;
}

// ---------------------------------------------------------------------------------------------- the assistant (a chat)
async function showAssistant() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/assistant");
  const bubble = (role, text) => `<div class="as-msg ${role}">${role === "assistant" ? fmt(text).replace(/\n/g, "<br>") : esc(text)}</div>`;
  $("#view").innerHTML = `
    <div class="as-wrap card">
      <div class="row" style="justify-content:space-between"><b>🤖 ${t("assistant")}</b>
        <span class="dim" style="font-size:12px"><span id="as-left">${d.left}</span> ${t("asLeft")} · <button class="btn small" id="as-reset">${t("asReset")}</button></span></div>
      <div class="as-log" id="as-log">${bubble("assistant", d.enabled ? t("asHello") : t("asOff"))}${d.history.map((m) => bubble(m.role, m.content)).join("")}</div>
      <form class="row as-form" id="as-form"><input id="as-q" class="search" maxlength="500" placeholder="${t("asPlaceholder")}" ${d.enabled ? "" : "disabled"} style="flex:1">
        <button class="btn primary" ${d.enabled ? "" : "disabled"}>${t("asSend")}</button></form>
      <div class="dim" style="font-size:11px;margin-top:6px">${t("asNote")}</div></div>
    ${donateCard()}`;
  const log = $("#as-log");
  log.scrollTop = log.scrollHeight;
  $("#as-reset").onclick = async () => { await api("/api/assistant/reset", { method: "POST" }); showAssistant(); };
  $("#as-form").onsubmit = async (e) => {
    e.preventDefault();
    const q = $("#as-q").value.trim();
    if (!q) return;
    $("#as-q").value = ""; $("#as-q").disabled = true;
    log.insertAdjacentHTML("beforeend", bubble("user", q) + `<div class="as-msg assistant pending" id="as-wait">${t("asThinking")}</div>`);
    log.scrollTop = log.scrollHeight;
    let res;
    try {
      res = await api("/api/assistant", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: q }) });
    } catch (err) { res = { error: t("asOff") }; }
    const wait = $("#as-wait"); if (wait) wait.remove();
    log.insertAdjacentHTML("beforeend", res.reply ? bubble("assistant", res.reply) : `<div class="as-msg assistant err">${esc(res.error || t("asOff"))}</div>`);
    if (res.left !== undefined) $("#as-left").textContent = res.left;
    log.scrollTop = log.scrollHeight;
    $("#as-q").disabled = false; $("#as-q").focus();
  };
}

// ---------------------------------------------------------------------------------------------- the battle pass
async function showPass() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/pass");
  if (!d.active) {
    $("#view").innerHTML = `<div class="card center">${d.next ? `🎟️ ${t("passSoon")} <b>${esc(d.next.name)}</b> ${relTime(d.next.start)}` : t("passNone")}</div>`;
    return;
  }
  const inLevel = d.level >= d.levels ? d.level_xp : d.xp % d.level_xp;
  const mission = (m) => `<div class="pass-ms ${m.done ? "done" : ""}"><div class="row" style="justify-content:space-between">
      <span>${m.done ? "✅" : "▫️"} ${esc(m.text)}</span><b class="dim">+${m.xp} XP</b></div>
      <div class="bar"><i style="width:${(100 * m.progress / m.goal).toFixed(0)}%;background:var(--good)"></i></div>
      <div class="dim" style="font-size:12px">${m.progress}/${m.goal}</div></div>`;
  const reward = (r) => `<div class="pass-rw ${r.claimed ? "claimed" : r.ready ? "ready" : "locked"} k-${r.kind}">
      <div class="lv">${r.level}</div>
      <div class="ic">${r.icon ? `<img src="${esc(r.icon)}" alt="" onerror="this.remove()">` : { spin: "🎰", vote_spin: "🎰", tera: "💎", aura: "✨", title: "🏷️", pokemon: "⭐" }[r.kind] || "🎁"}</div>
      <div class="tx">${esc(r.text)}</div>
      ${r.claimed ? `<span class="dim">${t("passClaimed")}</span>` : r.ready ? `<button class="btn primary small" data-claim="${r.level}">${t("passClaim")}</button>` : `<span class="dim">🔒</span>`}</div>`;
  $("#view").innerHTML = `
    <div class="card pass-top"><div class="row" style="justify-content:space-between;flex-wrap:wrap">
      <div class="m">🎟️ ${t("passSeason")} <b>${esc(d.season.name)}</b></div><span class="dim">${t("passEnds")} ${relTime(d.season.end)}</span></div>
    ${d.season.preview_until ? `<div class="pass-preview">🧪 ${t("passPreview").replace("{when}", relTime(d.season.preview_until))}</div>` : ""}
      <div class="row" style="margin-top:8px;gap:10px"><div class="pass-lv">${t("passLevel")} <b>${d.level}</b>/${d.levels}</div>
        <div class="bar" style="flex:1"><i style="width:${(100 * inLevel / d.level_xp).toFixed(0)}%;background:var(--accent, #5b8def)"></i></div>
        <span class="dim">${inLevel}/${d.level_xp} XP</span></div>
      <div class="dim" style="font-size:12px;margin-top:6px">${t("passHint")}</div></div>
    <h2>${t("passDaily")} <span class="dim" style="font-size:12px;font-weight:400">· ${t("passRenew")} ${relTime(d.daily_ends)}</span></h2>
    <div class="grid list">${d.daily.map(mission).join("")}</div>
    <h2>${t("passWeekly")} <span class="dim" style="font-size:12px;font-weight:400">· ${t("passRenew")} ${relTime(d.weekly_ends)}</span></h2>
    <div class="grid list">${d.weekly.map(mission).join("")}</div>
    <h2>${t("passRewards")}</h2><div class="pass-track">${d.rewards.map(reward).join("")}</div>`;
  $("#view").querySelectorAll("[data-claim]").forEach((b) => (b.onclick = async () => {
    b.disabled = true;
    const res = await api("/api/pass/claim", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ level: Number(b.dataset.claim) }) });
    state.me = await api("/api/me");
    await showPass();
    if (res && res.roulette) { await playRoulette(res.roulette, res.reel || res.roulette); }
    toast((res && res.messages) || []);
  }));
}

// ---------------------------------------------------------------------------------------------- info: moves & abilities
// Every move and ability (Showdown's data + the bot's custom ones), searchable by name or effect, with filters.
// a multi-hit move's power: "25 ×2–5 (máx. 125)"; Triple Axel's rising hits show their total
function infoPower(x) {
  const [lo, hi] = x.hits || [1, 1];
  if (hi <= 1) return `${x.power}`;
  return `${x.power} ×${lo === hi ? hi : `${lo}–${hi}`} (${t("infoMax")} ${x.max_power})`;
}

async function showInfo() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = state.infoData || (state.infoData = await api("/api/info"));
  const f = state.infoFilter || (state.infoFilter = { kind: "moves", q: "", group: "", rarity: "", type: "", cat: "", flag: "", origin: "", sort: "name", noZ: true, noPast: false, limit: 120 });
  const opt = (v, label, cur) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(label)}</option>`;
  const types = [...new Set(d.moves.map((m) => m.type))].sort();
  const flagNames = t("infoFlags");
  const moves = f.kind === "moves", items = f.kind === "items";
  const groupNames = t("infoGroups"), rarities = ["common", "uncommon", "rare", "epic", "legendary"];
  $("#view").innerHTML = `
    <div class="row info-kinds">${[["moves", "infoMoves", d.moves.length], ["abilities", "infoAbilities", d.abilities.length], ["items", "infoItems", d.items.length]].map(([k, l, n]) =>
      `<button class="pill ${f.kind === k ? "on" : ""}" data-kind="${k}">${t(l)} <span class="dim">${n}</span></button>`).join("")}
      <span class="dim" id="info-shown" style="margin-left:auto"></span></div>
    <div class="row dex-filters">
      <input id="info-q" class="search" placeholder="${t("infoSearch")}" value="${esc(f.q)}" style="flex:1;min-width:160px">
      ${moves ? `<select id="info-type">${opt("", t("infoAllTypes"), f.type)}${types.map((ty) => opt(ty, ty, f.type)).join("")}</select>
      <select id="info-cat">${opt("", t("infoAllCats"), f.cat)}${["physical", "special", "status"].map((c) => opt(c, t(c), f.cat)).join("")}</select>
      <select id="info-flag">${opt("", t("infoAnyFlag"), f.flag)}${Object.keys(flagNames).map((k) => opt(k, flagNames[k], f.flag)).join("")}</select>` : ""}
      ${items ? `<select id="info-group">${opt("", t("infoAllGroups"), f.group)}${Object.keys(groupNames).map((k) => opt(k, groupNames[k], f.group)).join("")}</select>
      <select id="info-rarity">${opt("", t("infoAllRarities"), f.rarity)}${rarities.map((r) => { const it = d.items.find((x) => x.rarity === r); return it ? opt(r, it.rarity_name, f.rarity) : ""; }).join("")}</select>` : `<select id="info-origin">${[["", "infoAllOrigins"], ["custom", "infoCustom"], ["official", "infoOfficial"]].map(([v, k]) => opt(v, t(k), f.origin)).join("")}</select>`}
      ${moves ? `<select id="info-sort">${[["name", "infoName"], ["power", "infoPower"], ["acc", "infoAcc"], ["pp", "infoPP"], ["prio", "infoPrio"]].map(([v, k]) => opt(v, `${t("infoSort")}: ${t(k)}`, f.sort)).join("")}</select>
      <label class="row" style="gap:4px"><input type="checkbox" id="info-noz" ${f.noZ ? "checked" : ""}>${t("infoNoZ")}</label>` : ""}
      ${items ? "" : `<label class="row" style="gap:4px"><input type="checkbox" id="info-nopast" ${f.noPast ? "checked" : ""}>${t("infoNoPast")}</label>`}
    </div><div id="info-list" class="info-list"></div>`;
  const tag = (x) => `${x.custom ? `<span class="info-tag custom">${t("infoCustomTag")}</span>` : ""}${x.z ? `<span class="info-tag">${t("infoZTag")}</span>` : ""}${x.past ? `<span class="info-tag dim">${t("infoPastTag")}</span>` : ""}`;
  const draw = () => {
    const q = f.q.trim().toLowerCase();
    let list = (moves ? d.moves : items ? d.items : d.abilities).filter((x) => {
      if (q && !x.name.toLowerCase().includes(q) && !(x.desc || "").toLowerCase().includes(q)) return false;
      if (f.origin === "custom" && !x.custom) return false;
      if (f.origin === "official" && x.custom) return false;
      if (f.noPast && x.past) return false;
      if (items) return (!f.group || x.group === f.group) && (!f.rarity || x.rarity === f.rarity);
      if (!moves) return true;
      if (f.noZ && x.z) return false;
      if (f.type && x.type !== f.type) return false;
      if (f.cat && x.cat !== f.cat) return false;
      if (f.flag && !(x.flags || []).includes(f.flag)) return false;
      return true;
    });
    const by = { power: (x) => -(x.max_power ?? x.power), acc: (x) => -(x.acc == null ? 101 : x.acc), pp: (x) => -(x.pp || 0), prio: (x) => -x.prio }[f.sort];
    list = [...list].sort((a, b) => (moves && by ? by(a) - by(b) : 0) || a.name.localeCompare(b.name));
    $("#info-shown").textContent = `${t("infoShown")} ${Math.min(list.length, f.limit)}/${list.length}`;
    $("#info-list").innerHTML = list.slice(0, f.limit).map((x) => items ? `
      <div class="card info-row"><div class="row" style="gap:6px;flex-wrap:wrap">${x.icon ? `<img class="info-icon" src="${esc(x.icon)}" alt="" loading="lazy" onerror="this.remove()">` : ""}
        <b>${esc(x.name)}</b><span class="info-tag dim">${esc(groupNames[x.group] || x.group)}</span>
        ${x.rarity ? `<span class="info-tag rar-${x.rarity}">${esc(x.rarity_name)}</span>` : ""}</div>
        <div class="muted info-desc">${esc(x.desc || "—")}</div></div>` : moves ? `
      <div class="card info-row${x.custom ? " is-custom" : ""}"><div class="row" style="gap:6px;flex-wrap:wrap">
        <b>${esc(x.name)}</b>${chip(x.type)}<span class="info-cat ${x.cat}">${t(x.cat)}</span>${tag(x)}
        <span class="dim info-nums">${x.power ? `${t("infoPower")} ${infoPower(x)}` : ""}${x.power ? " · " : ""}${t("infoAcc")} ${x.acc == null ? "—" : `${x.acc}%`} · PP ${x.pp ?? "—"}${x.prio ? ` · ${t("infoPrio")} ${x.prio > 0 ? "+" : ""}${x.prio}` : ""}</span></div>
        <div class="muted info-desc">${esc(x.desc || "—")}</div>
        <button class="btn small info-who" data-who="move" data-id="${esc(x.id)}">${t("infoWhoMove")}</button><div class="who-list"></div>
        ${(x.flags || []).length ? `<div class="row info-flags">${x.flags.map((k) => `<span class="info-tag dim">${esc(flagNames[k] || k)}</span>`).join("")}</div>` : ""}</div>` : `
      <div class="card info-row${x.custom ? " is-custom" : ""}"><div class="row" style="gap:6px"><b>${esc(x.name)}</b>${tag(x)}</div>
        <div class="muted info-desc">${esc(x.desc || "—")}</div>
        <button class="btn small info-who" data-who="ability" data-id="${esc(x.name)}">${t("infoWhoAbility")}</button><div class="who-list"></div></div>`).join("")
      + (list.length > f.limit ? `<button class="btn" id="info-more" style="width:100%">${t("infoMore")} (${list.length - f.limit})</button>` : "");
    const more = $("#info-more");
    if (more) more.onclick = () => { f.limit += 200; draw(); };
    $("#info-list").querySelectorAll("[data-who]").forEach((b) => (b.onclick = async () => {
      const box = b.nextElementSibling;
      if (box.innerHTML) { box.innerHTML = ""; return; }
      box.innerHTML = `<span class="dim">${t("loading")}</span>`;
      const r = await api(`/api/info/who?kind=${b.dataset.who}&id=${encodeURIComponent(b.dataset.id)}`);
      box.innerHTML = r.pokemon && r.pokemon.length
        ? r.pokemon.map((p) => `<button class="who-mon${p.hidden ? " ha" : ""}${p.note ? " note" : ""}" data-mon="${esc(p.species || p.name)}" title="${p.hidden ? "Hidden Ability" : ""}">${esc(p.name)}${p.hidden ? " (HA)" : ""}${p.note ? ` · ${esc(t(p.note === "pass" ? "pass" : "infoCustomTag"))}` : ""}</button>`).join("")
        : `<span class="dim">${t("infoWhoNone")}</span>`;
      box.querySelectorAll("[data-mon]").forEach((m) => (m.onclick = () => openDexSheet(m.dataset.mon.toLowerCase().replace(/[^a-z0-9]+/g, "-"))));
    }));
  };
  $("#view").querySelectorAll("[data-kind]").forEach((b) => (b.onclick = () => { f.kind = b.dataset.kind; f.limit = 120; showInfo(); }));
  $("#info-q").oninput = (e) => { f.q = e.target.value; f.limit = 120; draw(); };
  for (const k of ["type", "cat", "flag", "origin", "sort", "group", "rarity"]) { const el = $(`#info-${k}`); if (el) el.onchange = (e) => { f[k] = e.target.value; f.limit = 120; draw(); }; }
  for (const [id, k] of [["noz", "noZ"], ["nopast", "noPast"]]) { const el = $(`#info-${id}`); if (el) el.onchange = (e) => { f[k] = e.target.checked; draw(); }; }
  draw();
}

// ---------------------------------------------------------------------------------------------- versus (phase 5)
const playSignature = (st) => st.main ? JSON.stringify([st.main.id, st.main.version, st.main.components.map((c) => [c.id, c.disabled]),
  st.panel && [st.panel.id, st.panel.version], st.next, st.in_battle]) : null;

async function pollPlay() {
  // what the other player did shows up by itself (a battle turn, an accepted challenge, a trade offer)
  if (!state.playing || nextTimer || document.hidden || !$("#sheet").classList.contains("hidden")) return;
  if (document.querySelector(".bscene.playing")) return;          // a turn is playing: its end shows next poll
  const st = await api("/api/play/state").catch(() => null);
  if (!st || !st.main || nextTimer) return;            // a refresh never takes the player out of their battle
  if (state.playing && playSignature(st) !== state.playing) renderPlay(st);
}

// Time played (playtime.py): a heartbeat a minute while the game is on screen and the player did something in the last
// few minutes; the bot counts the time between heartbeats (once, however many devices are open)
const playedText = (sec) => { const m = Math.floor((sec || 0) / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : `${m} min`; };
let lastInput = Date.now();
["pointerdown", "keydown", "wheel", "touchstart"].forEach((ev) => document.addEventListener(ev, () => { lastInput = Date.now(); }, { capture: true, passive: true }));
setInterval(() => {
  if (!state.session || !state.me || !state.me.registered || document.visibilityState !== "visible") return;
  if (Date.now() - lastInput > 5 * 60 * 1000) return;
  api("/api/played", { method: "POST" }).then((r) => { if (r && r.played != null && state.me) state.me.played = r.played; }).catch(() => {});
}, 60 * 1000);

async function lobbyPing() {
  if (!state.session || !state.me || !state.me.registered) return;
  const r = await api("/api/lobby", { method: "POST", headers: { "Content-Type": "application/json" },
                                      body: JSON.stringify({ instance: state.instance || "", channel: (state.sdk && state.sdk.channelId) || "", guild: (state.sdk && state.sdk.guildId) || "" }) }).catch(() => null);
  if (!r) return;
  // !reload: a warning first, then the bot restarts with a new BOOT and every page loads the new code by itself
  if (r.notice === "restart" && !state.restartWarned) { state.restartWarned = true; toast([t("noticeRestart")], 120000); }
  if (r.boot && state.boot && r.boot !== state.boot) {
    updateReload();
    return;
  }
  state.boot = state.boot || r.boot;
  state.lobby = r.players;
  onChatSummary(r.chat);
  if (state.tab === "friends" && $("#vs-players")) renderPlayers();
  if (state.tab === "friends" && $("#vs-friends") && (state.frTick = (state.frTick || 0) + 1) % 2 === 0) loadFriends().then(renderFriends);
  let note = null, target = "versus";
  if (r.invite) note = `<b>${esc(r.invite.from)}</b> ${t(r.invite.kind === "trade" ? "vsInviteTrade" : "vsInviteChallenge")}`;
  else if (r.pvp && !state.playing) { note = t("vsBattleOn"); target = "fight"; }   // a trainer / ranked battle
  else if (r.in_battle && !state.playing) { note = t("battleWaiting"); target = "fight"; }   // one left open came back
  const bar = $("#vs-banner");
  if (!note) { if (bar) bar.remove(); return; }
  if (bar && bar.dataset.note === note) return;
  if (bar) bar.remove();
  const el = document.createElement("div");
  el.id = "vs-banner"; el.className = "vs-banner"; el.dataset.note = note;
  el.innerHTML = `<span>${note}</span><button class="btn primary small">${t("vsSee")}</button>`;
  el.querySelector("button").onclick = () => { el.remove(); go(target); };
  document.body.appendChild(el);
}

function renderPlayers() {
  // who else is in this Activity: add them as friends (battles and trades go through the friends list)
  const el = $("#vs-players");
  if (!el) return;
  const players = state.lobby || [];
  const ids = friendIds();
  el.innerHTML = players.length ? players.map((p) => `<div class="vs-player"><b>${esc(p.name)}</b>
      ${ids.has(p.id) ? `<span class="muted">✓</span>` : `<button class="btn small" data-fadd="${p.id}">${t("frAdd")}</button>`}</div>`).join("")
    : `<div class="muted">${t("vsHereEmpty")}</div>`;
  bindFriendAdd(el);
}

// ---- friends: the list (who's playing now first), requests, and quick challenge / trade / raid invites ----
function friendIds() { return new Set(((state.friends && state.friends.friends) || []).concat((state.friends && state.friends.outgoing) || []).map((f) => f.id)); }

async function loadFriends() {
  state.friends = await api("/api/friends").catch(() => state.friends || { friends: [], incoming: [], outgoing: [] });
  return state.friends;
}

async function friendAct(what, id) {
  const r = await api(`/api/friends/${what}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }) });
  if (r.friends) state.friends = { friends: r.friends, incoming: r.incoming, outgoing: r.outgoing, suggested: r.suggested };
  toast(r.messages || []);
  renderFriends();
  if ($("#vs-players")) renderPlayers();
  return r;
}

function bindFriendAdd(el) {
  el.querySelectorAll("[data-fadd]").forEach((b) => (b.onclick = async () => { b.disabled = true; await friendAct("add", b.dataset.fadd); }));
}

function friendStatus(f) {
  const label = { online: t("frOnline"), raid: t("frRaid"), busy: t("frBusy") }[f.doing];
  return label ? `<span class="fr-dot on"></span><span class="muted" style="font-size:12px">${label}</span>`
    : `<span class="fr-dot"></span><span class="muted" style="font-size:12px">${t("frOffline")}${f.seen ? ` · ${t("frSeen")} ${relTime(f.seen)}` : ""}</span>`;
}

function renderSuggested() {
  const el = $("#fr-sug"), card = $("#fr-sug-card");
  if (!el || !state.friends) return;
  const sug = (state.friends.suggested || []).filter((p) => !friendIds().has(p.id));
  card.style.display = sug.length ? "" : "none";
  el.innerHTML = sug.map((p) => `<div class="vs-player"><b>${esc(p.name)}</b><button class="btn small" data-fadd="${p.id}">${t("frAdd")}</button></div>`).join("");
  bindFriendAdd(el);
}

function renderFriends() {
  renderSuggested();
  const el = $("#vs-friends");
  if (!el || !state.friends) return;
  const { friends, incoming, outgoing } = state.friends;
  const send = async (path, target) => {
    const st = await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target, remote: true }) });
    if (st.main) { state.tab = "versus"; toast([t("vsSent")]); renderPlay(st); } else toast(st.notes || []);
  };
  el.innerHTML = `${incoming.length ? `<div class="dim" style="font-size:13px">${t("frIncoming")}</div>${incoming.map((f) => `<div class="vs-player"><b>${esc(f.name)}</b>
        <span class="row"><button class="btn small primary" data-facc="${f.id}">${t("frAccept")}</button><button class="btn small" data-fdec="${f.id}">${t("frDecline")}</button></span></div>`).join("")}` : ""}
    ${friends.length ? friends.map((f) => `<div class="vs-player"><span>${f.avatar ? `<img class="fr-av" src="${f.avatar}" alt="">` : ""}<b>${esc(f.name)}</b> ${titleHtml(f.title)} ${friendStatus(f)}</span>
        <span class="row"><button class="btn small" data-fprof="${f.id}" title="${t("pfSee")}">👤</button><button class="btn small" data-fchat="${f.id}" title="${t("chat")}">💬${chatUnread(`f:${f.id}`) ? ` <span class="chat-dot">${chatUnread(`f:${f.id}`)}</span>` : ""}</button>
        <button class="btn small" data-fch="${f.id}" ${f.doing === "busy" ? "disabled" : ""}>${t("vsChallenge")}</button>
        <button class="btn small" data-ftr="${f.id}" ${f.doing === "busy" ? "disabled" : ""}>${t("vsTrade")}</button>
        <button class="btn small" data-fgift="${f.id}" data-fname="${esc(f.name)}">🎁 ${t("frGift")}</button>
        <button class="btn small ds-danger" data-frem="${f.id}" data-fname="${esc(f.name)}" title="${t("frRemove")}">✕</button></span></div>`).join("")
      : `<div class="muted" style="font-size:13px">${t("frEmpty")}</div>`}
    ${outgoing.length ? `<div class="dim" style="font-size:13px;margin-top:6px">${t("frOutgoing")}</div>${outgoing.map((f) => `<div class="vs-player"><span class="muted">${esc(f.name)}</span>
        <button class="btn small" data-fcan="${f.id}">${t("frCancel")}</button></div>`).join("")}` : ""}`;
  el.querySelectorAll("[data-facc]").forEach((b) => (b.onclick = () => friendAct("accept", b.dataset.facc)));
  el.querySelectorAll("[data-fdec]").forEach((b) => (b.onclick = () => friendAct("decline", b.dataset.fdec)));
  el.querySelectorAll("[data-fcan]").forEach((b) => (b.onclick = () => friendAct("cancel", b.dataset.fcan)));
  el.querySelectorAll("[data-frem]").forEach((b) => (b.onclick = async () => { if (await askConfirm(`${t("frRemoveAsk")} ${b.dataset.fname}?`)) friendAct("remove", b.dataset.frem); }));
  el.querySelectorAll("[data-fch]").forEach((b) => (b.onclick = () => send("/api/versus/challenge", b.dataset.fch)));
  el.querySelectorAll("[data-ftr]").forEach((b) => (b.onclick = () => send("/api/versus/trade", b.dataset.ftr)));
  el.querySelectorAll("[data-fchat]").forEach((b) => (b.onclick = () => openChat(`f:${b.dataset.fchat}`)));
  el.querySelectorAll("[data-fprof]").forEach((b) => (b.onclick = () => openProfile(b.dataset.fprof)));
  el.querySelectorAll("[data-fgift]").forEach((b) => (b.onclick = () => giftPicker(b.dataset.fgift, b.dataset.fname)));
}

async function giftPicker(friendId, friendName) {
  // one of your Pokemon, from the party or the box (searchable), to this friend
  const { party } = await api("/api/party");
  const card = (p) => `<button class="card mon" data-gid="${p.id}" data-gname="${esc(p.name)}">${sprite(p.sprite)}<div class="info"><div class="name">${esc(p.name)}${p.shiny ? " ★" : ""}</div>
      <div class="muted" style="font-size:13px">${t("level")} ${p.level}</div></div></button>`;
  openSheet(`<h2 style="margin-top:0">🎁 ${t("frGiftTo")} ${esc(friendName)}</h2>
    <div class="dim" style="font-size:13px">${t("party")}</div><div class="grid">${party.map(card).join("")}</div>
    <div class="dim" style="font-size:13px;margin-top:10px">${t("box")}</div>
    <div class="toolbar" style="margin:6px 0"><input id="gift-q" placeholder="${t("frGiftSearch")}" style="flex:1"></div>
    <div class="grid" id="gift-box"></div><div class="muted" style="font-size:12px;margin-top:8px">${t("frGiftNote")}</div>`);
  const bind = () => $("#sheet-card").querySelectorAll("[data-gid]").forEach((b) => (b.onclick = async () => {
    if (!(await askConfirm(`${t("frGiftAsk")} ${b.dataset.gname} → ${friendName}?`))) return;
    const r = await api("/api/friends/gift", { method: "POST", headers: { "Content-Type": "application/json" },
                                               body: JSON.stringify({ id: friendId, pokemon: Number(b.dataset.gid) }) });
    toast(r.messages || []);
    if (r.friends && !r.failed) showFriends();
  }));
  const loadBox = async () => {
    const q = $("#gift-q") ? $("#gift-q").value.trim() : "";
    const r = await api(`/api/box?per=24&q=${encodeURIComponent(q)}`);
    if ($("#gift-box")) { $("#gift-box").innerHTML = r.items.map(card).join("") || `<div class="muted">${t("frGiftNone")}</div>`; bind(); }
  };
  bind();
  loadBox();
  $("#gift-q").oninput = () => { clearTimeout(state.giftT); state.giftT = setTimeout(loadBox, 300); };
}

async function showFriends() {
  $("#view").innerHTML = `<div class="grid list">
    <div class="card"><div class="row" style="justify-content:space-between"><div class="m">${t("fr")}</div>
      <span class="muted" style="font-size:13px">${t("frRecord")}: <b style="color:var(--text)">${state.me.pvp.wins}-${state.me.pvp.losses}</b></span></div>
      <div id="vs-friends" style="margin-top:8px"><div class="muted">${t("loading")}</div></div></div>
    <div class="card" ${state.sdk ? "" : 'style="display:none"'}><div class="m">${t("vsHere")}</div><div id="vs-players" style="margin-top:8px"></div></div>
    <div class="card" id="fr-sug-card" style="display:none"><div class="m">${t("frSuggested")}</div><div class="d muted" style="font-size:13px">${t("frSuggestedDesc")}</div><div id="fr-sug" style="margin-top:8px"></div></div>
    <div class="card"><div class="m">${t("frAddTitle")}</div>
      <div class="toolbar" style="margin:8px 0 0"><input id="fr-q" placeholder="${t("vsFarHint")}" style="flex:1"><button class="btn" id="fr-find">${t("vsFind")}</button></div>
      <div id="fr-found" style="margin-top:8px"></div></div></div>`;
  await loadFriends();
  renderFriends();
  renderPlayers();
  lobbyPing();
  let seq = 0, timer;
  const find = async () => {
    const mine = ++seq;
    const r = await api(`/api/versus/find?q=${encodeURIComponent($("#fr-q").value)}`);
    if (mine !== seq || !$("#fr-found")) return;
    const ids = friendIds();
    $("#fr-found").innerHTML = r.players.length ? r.players.map((p) => `<div class="vs-player"><b>${esc(p.name)}</b>
        ${ids.has(p.id) ? `<span class="muted">✓</span>` : `<button class="btn small" data-fadd="${p.id}">${t("frAdd")}</button>`}</div>`).join("")
      : `<div class="muted">${t("vsNone")}</div>`;
    bindFriendAdd($("#fr-found"));
  };
  $("#fr-find").onclick = find;
  $("#fr-q").oninput = () => { clearTimeout(timer); timer = setTimeout(find, 350); };
  $("#fr-q").onkeydown = (e) => { if (e.key === "Enter") { clearTimeout(timer); find(); } };
}

async function showVersus(menu = false) {
  // Ranked and the PvP ranking; battles and trades with someone in particular are in the Friends tab
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const r = await api("/api/ranking");
  $("#view").innerHTML = `<div class="grid list">
    <div class="card fight"><div><div class="m">${t("vsRanked")}</div>
      <div class="d">${t("vsRankedDesc")}</div></div>
      <div class="row"><button class="btn primary" id="vs-ranked">${t("vsSearch")}</button></div></div>
    <div class="card" id="ranking"></div></div>`;
  renderRanking(r);
  lobbyPing();
  $("#vs-ranked").onclick = async () => {
    $("#vs-ranked").disabled = true;
    const st2 = await api("/api/play/start", { method: "POST", headers: { "Content-Type": "application/json" },
                                               body: JSON.stringify({ command: "ranked", args: {} }) });
    if (st2.main && (st2.in_battle || st2.main.components.length)) renderPlay(st2);
    else { toast(st2.notes || (st2.main && st2.main.content ? [st2.main.content] : [])); showVersus(true); }
  };
}

async function offerPokemon() {
  // the party or the box (searchable): no box numbers to remember
  pickAnyMon(async (where) => { await act("offer", where); renderPlay(await api("/api/play/state")); });
}

// ---------------------------------------------------------------------------------------------- training
async function showTraining(menu = false) {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const { party } = await api("/api/party");
  const extra = state.trainExtra && !party.some((x) => x.id === state.trainExtra.id) ? state.trainExtra : null;   // a boxed one, from its page
  const mons = extra ? [...party, extra] : party;
  if (!mons.length) { $("#view").innerHTML = `<div class="center muted">${t("emptyParty")}</div>`; return; }
  if (!mons.some((x) => x.id === state.trainId)) state.trainId = mons[0].id;
  const p = mons.find((x) => x.id === state.trainId), inParty = p !== extra;
  const o = await api(`/api/quintetos?id=${p.id}`);
  if (!o || !o.costs) { $("#view").innerHTML = `<div class="center muted">${esc(((o && o.messages) || []).join(" "))}</div>`; return; }
  const c = o.costs, names = t("statNames");
  const evs = o.evs || p.evs || {};                // boxed ones too: their EVs come with the Quintetos data
  const where = inParty ? { slot: p.slot } : { box_slot: p.box_slot };
  const total = STATS_FOR_CAP.reduce((n, k) => n + (evs[k] || 0), 0);
  const rows = QT_STATS.map((k) => `<tr><td>${esc(names[k])}</td>
      <td class="num"><input type="number" class="qt-iv" min="0" max="31" data-qtiv="${k}" value="${o.ivs[k]}" ${o.ivs_locked ? "disabled" : ""}></td>
      ${`<td class="num">${evs[k] || 0}<span class="evbar"><i style="width:${Math.round(((evs[k] || 0) / 252) * 100)}%"></i></span></td>
      <td class="acts"><button class="btn small" data-ev="${k}">${t("lowerEvs")}</button></td>`}</tr>`).join("");
  const abil = o.abilities.length ? `<div class="field"><label>${t("ability")}</label><select id="qt-ab">${o.abilities.map((a) =>
      `<option value="${esc(a.name)}" ${a.name === o.ability ? "selected" : ""}>${esc(a.name)}${a.hidden ? ` (${t("qtHidden")})` : ""}</option>`).join("")}</select></div>`
    : `<div class="field"><label>${t("ability")}</label><span>${esc(o.ability || "-")} <span class="dim">· ${t("qtNoAbility")}</span></span></div>`;
  const sex = o.gender_choosable ? `<div class="field"><label>${t("qtGender")}</label><select id="qt-g">
      <option value="M" ${o.gender === "M" ? "selected" : ""}>♂ ${t("qtMale")}</option><option value="F" ${o.gender === "F" ? "selected" : ""}>♀ ${t("qtFemale")}</option></select></div>` : "";
  $("#view").innerHTML = `
    <div class="field" style="margin-bottom:12px"><label>${t("trainMon")}</label><select id="train-mon">${mons.map((x) =>
      `<option value="${x.id}" ${x.id === p.id ? "selected" : ""}>${x === extra ? `${t("box_short")}:` : `${x.slot}.`} ${esc(x.name)}${x === extra ? "" : ` (${t("level")} ${x.battle_level || x.level})`}</option>`).join("")}</select></div>
    <div class="grid list">
      <div class="card"><div class="m"><img class="qt-i big" src="/static/quinteto.svg" alt=""> ${t("lowerTitle")}
          <span class="dim" style="font-weight:400;font-size:13px">· ${t("qtHave")} <b>${o.balance}</b></span></div>
        <div class="d muted" style="font-size:13px">${t("lowerDesc")}</div>
        <div class="qt-prices dim">${t("qtPrices").replace("{iv}", c.iv_point).replace("{nat}", c.nature).replace("{ab}", c.ability)
          .replace("{ha}", c.hidden).replace("{g}", c.gender)}</div>
        ${state.me.busy ? `<div class="muted">${t("busy")}</div>` : ""}
        <table class="train"><thead><tr><th></th><th class="num">${t("iv")}</th><th class="num">${t("ev")}</th><th></th></tr></thead>
          <tbody>${rows}</tbody></table>
        <div class="row" style="justify-content:space-between;margin-top:8px">
          ${o.ivs_locked ? `<span class="muted">${t("qtDittoIvs")}</span>` : `<button class="btn small" id="qt-max">${t("qtMax")}</button>`}
          <span class="muted">${t("evTotal")}: <b>${total}</b> / 508</span>
          <button class="btn small" id="ev-all" ${total ? "" : "disabled"}>${t("lowerAllEvs")}</button></div>
        <div class="field" style="margin-top:10px"><label>${t("nature")}</label><select id="qt-nat">${o.natures.map((n) =>
          `<option value="${esc(n)}" ${n === o.nature ? "selected" : ""}>${esc(natureText(n))}${(o.free_natures || []).includes(n) ? ` (${t("qtTeraFree")})` : ""}</option>`).join("")}</select></div>
        ${abil}${sex}
        <div class="row" style="justify-content:space-between;align-items:center;margin-top:10px">
          <div class="qt-bill" id="qt-bill" style="margin:0"></div><button class="btn primary" id="qt-ok">${t("qtApply")}</button></div></div>
    </div>`;
  $("#train-mon").onchange = () => { state.trainId = Number($("#train-mon").value); showTraining(true); };
  // the price adds up as you pick (the same rules as quintetos.plan; the server prices it again)
  const want = () => {
    const ivs = {};
    document.querySelectorAll("[data-qtiv]").forEach((i) => { ivs[i.dataset.qtiv] = Math.max(0, Math.min(31, Math.round(Number(i.value) || 0))); });
    const ab = $("#qt-ab") ? o.abilities.find((a) => a.name === $("#qt-ab").value) : null;
    return { ivs, nature: $("#qt-nat").value, ability: ab && ab.name !== o.ability ? ab : null, gender: $("#qt-g") ? $("#qt-g").value : o.gender };
  };
  const changed = (w) => QT_STATS.some((k) => w.ivs[k] !== o.ivs[k]) || w.nature !== o.nature || !!w.ability || w.gender !== o.gender;
  const price = (w) => Math.ceil(QT_STATS.reduce((n, k) => n + Math.max(0, w.ivs[k] - o.ivs[k]), 0) * c.iv_point)
    + (w.nature !== o.nature && !(o.free_natures || []).includes(w.nature) ? c.nature : 0) + (w.ability ? (w.ability.hidden ? c.hidden : c.ability) : 0) + (w.gender !== o.gender ? c.gender : 0);
  const bill = () => {
    const w = want(), cost = price(w), poor = cost > o.balance;
    $("#qt-bill").innerHTML = `${t("qtCost")}: <b>${cost}</b> · ${t("qtHave")}: <b class="${poor ? "bad" : ""}">${o.balance}</b>`;
    $("#qt-ok").disabled = !changed(w) || poor;
  };
  $("#view").querySelectorAll("[data-qtiv], #qt-nat, #qt-ab, #qt-g").forEach((el) => (el.oninput = el.onchange = bill));
  if ($("#qt-max")) $("#qt-max").onclick = () => { document.querySelectorAll("[data-qtiv]").forEach((i) => (i.value = 31)); bill(); };
  bill();
  $("#qt-ok").onclick = async () => {
    const w = want(), body = { id: o.id };
    const ivs = Object.fromEntries(QT_STATS.filter((k) => w.ivs[k] !== o.ivs[k]).map((k) => [k, w.ivs[k]]));
    if (Object.keys(ivs).length) body.ivs = ivs;
    if (w.nature !== o.nature) body.nature = w.nature;
    if (w.ability) body.ability = w.ability.name;
    if (w.gender !== o.gender) body.gender = w.gender;
    $("#qt-ok").disabled = true;
    const res = await api("/api/quintetos/edit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    toast(res.messages || []);
    if (res.cost != null) { state.me = await api("/api/me"); renderTop(); }
    showTraining(true);
  };
  const ask = (title, hint, value, min, max, onOk) => {
    openSheet(`<h2 style="margin-top:0">${title}</h2><div class="field"><label>${hint} (${min}-${max})</label>
      <input type="number" id="ask-n" min="${min}" max="${max}" value="${value}"><button class="btn primary" id="ask-ok">${t("apply")}</button></div>`);
    $("#ask-ok").onclick = async () => { closeSheet(); await onOk($("#ask-n").value); showTraining(true); };
  };
  $("#view").querySelectorAll("[data-ev]").forEach((b) => (b.onclick = () => {
    const k = b.dataset.ev;
    const most = Math.min(252, (evs[k] || 0) + 508 - total);          // 252 a stat, 508 in all (gamedata.MAX_EV_TOTAL)
    ask(`${t("lowerEvsTitle")} ${esc(names[k])} · ${esc(p.name)}`, t("lowerEvsHint"), evs[k] || 0, 0, most,
        (v) => act("set_evs", { ...where, stat: k, value: v }));
  }));
  const all = $("#ev-all");
  if (all) all.onclick = () => {
    openSheet(`<h2 style="margin-top:0">${t("lowerEvsAllConfirm")} ${esc(p.name)}?</h2>
      <div class="row"><button class="btn ds-danger" id="ask-yes">${t("yes")}</button></div>`);
    $("#ask-yes").onclick = async () => { closeSheet(); await act("lower_evs", { ...where }); showTraining(true); };
  };
}

function fieldValue(value) {
  const code = value.match(/^```([\s\S]*)```$/);
  return code ? `<pre class="log">${esc(code[1].trim())}</pre>` : `<div>${fmt(value)}</div>`;
}

// ---------------------------------------------------------------------------------------------- sound effects
// Short sounds made on the spot with Web Audio (no sound files): hits, faints and the ball's throw, shakes, click and
// burst. The speaker button on the battle scene turns them off; the choice is remembered in this browser.
const sfx = (() => {
  let ctx = null;
  let on = true, fx = true, cries = true;          // on: everything (the battle's 🔊 button); fx / cries: each kind (Profile)
  try {
    on = localStorage.getItem("qm-sound") !== "off";
    fx = localStorage.getItem("qm-sound-fx") !== "off";
    cries = localStorage.getItem("qm-sound-cries") !== "off";
  } catch (e) { /* storage blocked: sounds stay on */ }
  const keep = (k, v) => { try { localStorage.setItem(k, v ? "on" : "off"); } catch (e) { /* not kept */ } };
  let fxVol = 1, cryVol = 0.55;                    // volumes (Profile's sliders), kept on this device
  try {
    fxVol = Number(localStorage.getItem("qm-fx-vol") ?? 1);
    cryVol = Number(localStorage.getItem("qm-cry-vol") ?? 0.55);
  } catch (e) { /* defaults */ }
  const keepVol = (k, v) => { try { localStorage.setItem(k, String(v)); } catch (e) { /* not kept */ } };
  const audio = () => {
    if (!ctx) { const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return null; ctx = new AC(); }
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    return ctx;
  };
  // one tone: wave, pitch from f0 to f1 (Hz), length (s), loudness, start delay (s)
  const tone = (wave, f0, f1, len, vol = 0.18, at = 0) => {
    const a = audio(); if (!a) return;
    const t0 = a.currentTime + at, o = a.createOscillator(), g = a.createGain();
    o.type = wave; o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(Math.max(1, f1), t0 + len);
    g.gain.setValueAtTime(Math.max(0.0005, vol * fxVol), t0); g.gain.exponentialRampToValueAtTime(0.001, t0 + len);
    o.connect(g).connect(a.destination); o.start(t0); o.stop(t0 + len + 0.02);
  };
  const noise = (len, vol = 0.2, at = 0, cutoff = 1800) => {
    const a = audio(); if (!a) return;
    const t0 = a.currentTime + at, buf = a.createBuffer(1, Math.ceil(a.sampleRate * len), a.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i += 1) d[i] = Math.random() * 2 - 1;
    const src = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain();
    src.buffer = buf; f.type = "lowpass"; f.frequency.value = cutoff;
    g.gain.setValueAtTime(Math.max(0.0005, vol * fxVol), t0); g.gain.exponentialRampToValueAtTime(0.001, t0 + len);
    src.connect(f).connect(g).connect(a.destination); src.start(t0);
  };
  const SOUNDS = {
    hit: () => { noise(0.16, 0.28, 0, 1400); tone("square", 180, 60, 0.12, 0.12); },
    faint: () => { tone("square", 700, 90, 0.75, 0.1); tone("triangle", 350, 45, 0.8, 0.14, 0.05); },
    throw: () => { noise(0.35, 0.12, 0, 3200); tone("sine", 500, 1300, 0.3, 0.06); },
    open: () => { tone("square", 1200, 300, 0.18, 0.08); noise(0.12, 0.1, 0, 4000); },
    wobble: () => { tone("square", 260, 200, 0.07, 0.1); tone("square", 220, 170, 0.07, 0.1, 0.11); },
    click: () => { tone("square", 1500, 1400, 0.05, 0.12); tone("square", 2100, 2000, 0.05, 0.1, 0.07); },
    caught: () => { [523, 659, 784, 1047].forEach((f, i) => tone("square", f, f, 0.16, 0.07, 0.25 + i * 0.13)); },
    burst: () => { noise(0.25, 0.25, 0, 5000); tone("sawtooth", 900, 150, 0.25, 0.08); },
    heal: () => { [660, 880, 1320].forEach((f, i) => tone("sine", f, f * 1.05, 0.22, 0.07, i * 0.09)); },
    hurt: () => { noise(0.14, 0.18, 0, 900); tone("triangle", 220, 120, 0.12, 0.08); },
    statup: () => { [392, 523, 659, 784].forEach((f, i) => tone("triangle", f, f * 1.08, 0.12, 0.08, i * 0.07)); },
    statdown: () => { [784, 622, 494, 392].forEach((f, i) => tone("triangle", f, f * 0.94, 0.13, 0.08, i * 0.08)); },
    shiny: () => { [1568, 2093, 2637, 3136, 2637, 3136].forEach((f, i) => tone("sine", f, f * 1.02, 0.09, 0.06, i * 0.07)); },
    ability: () => { tone("square", 660, 660, 0.07, 0.08); tone("square", 880, 880, 0.07, 0.08, 0.08); tone("square", 1175, 1175, 0.12, 0.08, 0.16); },
    field: () => { noise(0.25, 0.08, 0, 2500); tone("sine", 300, 500, 0.3, 0.05); },
    subon: () => { tone("square", 500, 900, 0.12, 0.07); tone("sine", 900, 1200, 0.15, 0.05, 0.1); },
    suboff: () => { noise(0.2, 0.12, 0, 3000); tone("sine", 700, 250, 0.25, 0.06); },
    status: () => { tone("sawtooth", 300, 260, 0.35, 0.05); tone("sine", 420, 380, 0.35, 0.05, 0.05); },
    critical: () => { [880, 1175, 1568, 2093].forEach((f, i) => tone("triangle", f, f * 1.02, 0.18, 0.07, i * 0.06)); noise(0.3, 0.06, 0.1, 7000); },
    miss: () => { noise(0.3, 0.1, 0, 6000); tone("sine", 900, 300, 0.25, 0.04); },
    nope: () => { tone("square", 196, 190, 0.12, 0.07); tone("square", 147, 140, 0.2, 0.07, 0.13); },
    protect: () => { tone("sine", 1400, 1600, 0.25, 0.06); tone("triangle", 2100, 2300, 0.2, 0.04, 0.05); noise(0.1, 0.06, 0, 6000); },
  };
  return {
    get on() { return on; },
    get fx() { return fx; }, set fx(v) { fx = !!v; keep("qm-sound-fx", fx); },
    get cries() { return cries; }, set cries(v) { cries = !!v; keep("qm-sound-cries", cries); },
    get fxVol() { return fxVol; }, set fxVol(v) { fxVol = v; keepVol("qm-fx-vol", v); },
    get cryVol() { return cryVol; }, set cryVol(v) { cryVol = v; keepVol("qm-cry-vol", v); },
    toggle() { on = !on; try { localStorage.setItem("qm-sound", on ? "on" : "off"); } catch (e) { /* not kept */ }
               if (on) audio(); return on; },
    play(name) { if (!on || !fx || !SOUNDS[name]) return; try { SOUNDS[name](); } catch (e) { /* no audio here */ } },
  };
})();

// ---------------------------------------------------------------------------------------------- the battle scene
// The server sends the battle as data (activity_scene.py); the scene is drawn here: the arena, the Pokemon (their
// animated sprites), a live HUD and the newest turn played back line by line (who attacks, who is hit, HP bars draining,
// faints), with the whole log by turns next to it.
const hpColor = (pct) => (pct > 50 ? "var(--good)" : pct > 20 ? "var(--warn)" : "var(--bad)");
const pctText = (v) => `${v > 0 ? Math.max(1, Math.round(v)) : 0}%`;          // standing at 1 HP is never "0%"

function hudHtml(m, side) {
  // Showdown's box: name, gender, level; the HP bar with its number; types, status, stat changes and timed effects
  const own = side === "me";
  const sex = m.gender === "M" || m.gender === "♂" ? "♂" : m.gender === "F" || m.gender === "♀" ? "♀" : "";   // ("M"/"F" from the server)
  const gender = sex ? `<span class="g ${sex === "♂" ? "m" : "f"}">${sex}</span>` : "";
  const hpText = own && m.max_hp ? `${m.hp}/${m.max_hp}` : pctText(m.pct);
  const types = m.types.map((ty) => `<span class="ty" style="background:${typeColor(ty)}">${esc(ty)}</span>`).join("");
  const tags = m.tags.map((tg) => `<span class="tg" style="background:${tg.color}">${esc(tg.text)}</span>`).join("");
  const chips = (m.chips || []).map((c) => `<span class="tg side">${esc(c)}</span>`).join("");
  const known = [m.ability ? `<b>${esc(m.ability)}</b>` : m.abilities && m.abilities.length ? `<span class="dim">${m.abilities.map(esc).join(" / ")}</span>` : "",
                 m.item ? `<b>${esc(m.item)}</b>` : ""].filter(Boolean);
  return `<div class="hud ${side}" data-tip="${activeTip(side)}">
    <div class="hn">${m.dex ? `<i class="dexball ${m.dex}" title="${t(m.dex === "caught" ? "dexCaught" : "dexNew")}"></i>` : ""}<b>${esc(m.name)}</b>${gender}${m.shiny ? '<span class="sh">★</span>' : ""}${!own && m.rarity ? `<span class="hrar r-${m.rarity === "very_rare" ? "epic" : esc(m.rarity)}" title="${esc(t("dexTiers")[m.rarity] || m.rarity)}">${esc((t("dexTiers")[m.rarity] || m.rarity).split(" ").map((w) => w[0].toUpperCase()).join(""))}</span>` : ""}<span class="lv">${t("level")} ${m.level}</span></div>
    <div class="hrow"><div class="hpbar"><i data-hp="${side}" style="width:${m.pct}%;background:${hpColor(m.pct)}"></i></div>
      <span class="hpt" data-hpt="${side}">${hpText}</span></div>
    ${own && m.exp != null ? `<div class="xp"><i style="width:${m.exp}%"></i></div>` : ""}
    <div class="hts">${types}${tags}${chips}</div>
    ${known.length ? `<div class="hab${animBusy ? " waiting" : ""}">${known.join(" · ")}</div>` : ""}
  </div>`;
}

// under the field (Showdown keeps this around the field): each side's team as icons, and what is known of the two
// Pokemon out: ability, item, the rival's moves seen with their PP. Hidden while a turn plays (it would spoil it).
function teamHtml(team, side) {
  return `<div class="bteam">${(team || []).map((m, i) => m.hidden
    ? `<span class="tmi hid" title="?"><i class="tball"></i></span>`
    : `<span class="tmi${m.fainted ? " ko" : ""}${m.active ? " on" : ""}" data-tip="${side ? `${side}:${i}` : ""}" tabindex="0">
        <img src="${esc(ani(m.sprite) || "")}" alt="" loading="lazy"><i class="tbar"><b style="width:${m.pct}%;background:${hpColor(m.pct)}"></b></i>
        ${m.status ? `<em style="background:${m.status_color || "#777"}">${esc(m.status)}</em>` : ""}</span>`).join("")}</div>`;
}
// both teams in one slim row (Showdown's team bars); hovering or tapping a Pokemon opens its details (tipHtml)
let TIPS = {};
// both teams on the field itself (Showdown: the rival's top right, yours bottom left); hovering or tapping a Pokemon
// (an icon, a Pokemon on the field or its box) opens its details (tipHtml). Hidden while a turn plays (no spoilers).
function fieldTeams(s) {
  TIPS = { foe: s.foe.team || [], me: s.me.team || [] };
  return `<div class="fteam foe">${teamHtml(s.foe.team, "foe")}</div><div class="fteam me">${teamHtml(s.me.team, "me")}</div>`;
}
const activeTip = (side) => { const i = (TIPS[side] || []).findIndex((m) => m.active && !m.hidden); return i < 0 ? "" : `${side}:${i}`; };
// Showdown's team preview: the rival's six on top, yours below, every one with its tooltip; then your lead to pick
function previewHtml(p) {
  TIPS = { foe: p.foe || [], me: p.me || [] };
  const mons = (team, side) => team.map((m, i) => m.hidden ? `<span class="tpv-m"><i class="tball"></i></span>`
    : `<span class="tpv-m${p.chosen != null && side === "me" && m.i === p.chosen ? " lead" : ""}" data-tip="${side}:${i}" tabindex="0"><img src="${esc(ani(m.sprite) || "")}" alt=""></span>`).join("");
  return `<div class="bscene tpv" style="background-image:url('${p.background}')">
      <div class="tpv-side foe"><div class="tpv-t">${esc(p.foe_name || t("bRival"))}</div><div class="tpv-mons">${mons(p.foe, "foe")}</div></div>
      <div class="tpv-vs">VS</div>
      <div class="tpv-side me"><div class="tpv-mons">${mons(p.me, "me")}</div><div class="tpv-t">${esc(t("bYours"))}</div></div>
    </div>`;
}
// the lead (or, with Illusion, the whole order) as buttons under the preview
function leadRowHtml(p) {
  const picking = p.lead && p.chosen == null;
  const ordering = picking && p.order;
  if (ordering && PV_ORDER.lead !== p.lead) { PV_ORDER.lead = p.lead; PV_ORDER.list = []; }
  return `<div class="swrow forced"><div class="swhint">${ordering ? t("pvOrder") : picking ? t("pvLead") : t("pvWait")}</div><div class="swmons">${p.me.map((m, i) => {
      const can = picking && m.lead != null, n = ordering ? PV_ORDER.list.indexOf(m.lead) + 1 : 0;
      const act = !can ? 'aria-disabled="true"' : ordering ? `data-ord="${esc(m.lead)}"` : `data-lead="${esc(m.lead)}"`;
      return `<button class="swb${m.i === p.chosen || n ? " on" : ""}${can ? "" : " off"}" ${act} data-tip="me:${i}">${n ? `<em class="ordn">${n}</em>` : ""}
        <img src="${esc(ani(m.sprite) || "")}" alt="" loading="lazy"><span class="swn">${esc(m.name)}</span>
        <i class="tbar"><b style="width:${m.pct}%;background:${hpColor(m.pct)}"></b></i></button>`;
    }).join("")}</div>${ordering ? `<div class="crow pvo"><button class="btn" data-ordreset ${PV_ORDER.list.length ? "" : "disabled"}>${t("pvReset")}</button>
      <button class="btn ds-primary" data-ordgo ${PV_ORDER.list.length ? "" : "disabled"}>${t("pvStart")}</button></div>` : ""}</div>`;
}
const PV_ORDER = { lead: null, list: [] };                   // the order being picked (a redraw keeps it)

// Showdown's switch row under the moves: your six, each with its HP; a tap switches (the ones that can't are dimmed)
function switchRowHtml(s, sw) {
  const team = s.me.team || [];
  if (!team.length) return "";
  const ok = new Set((sw && sw.switch) || []);
  const forced = sw && sw.forced && ok.size;
  return `<div class="swrow${forced ? " forced" : ""}">${forced ? `<div class="swhint">${t("swForced")}</div>` : ""}<div class="swmons">${team.map((m, i) => {
    const can = m.i != null && ok.has(String(m.i));
    return `<button class="swb${m.active ? " on" : ""}${m.fainted ? " ko" : ""}${can ? "" : " off"}" ${can ? `data-sw="${m.i}"` : 'aria-disabled="true"'} data-tip="me:${i}">
      <img src="${esc(ani(m.sprite) || "")}" alt="" loading="lazy"><span class="swn">${esc(m.name)}</span>
      <i class="tbar"><b style="width:${m.pct}%;background:${hpColor(m.pct)}"></b></i>${m.status ? `<em style="background:${m.status_color || "#777"}">${esc(m.status)}</em>` : ""}</button>`;
  }).join("")}</div></div>`;
}
function tipHtml(m, own) {
  // Showdown's tooltip, in the game's colors: name / level / types, HP, ability · item, stats, then the moves with PP
  const p = m.tip;
  if (!p) return `<div class="tp-h"><b>${esc(m.name)}</b></div>`;
  const S = BR_SHORT[state.lang] || BR_SHORT.en, keys = ["attack", "defense", "special-attack", "special-defense", "speed"];
  const mult = (n) => n > 0 ? (2 + n) / 2 : 2 / (2 - n);
  const boost = (k) => p.boosts && p.boosts[k] ? ` <i class="${p.boosts[k] > 0 ? "up" : "dn"}">${p.boosts[k] > 0 ? "+" : ""}${p.boosts[k]}</i>` : "";
  // yours on the field: the stat as it stands now (stages, Quark Drive, Choice Band, Tailwind...: p.now from the server)
  const stat = (k, v) => p.now && p.now[k] != null && v ? `<b class="${p.now[k] > v ? "up" : "dn"}">${p.now[k]}</b>`
    : p.boosts && p.boosts[k] && v && !p.stats ? `<b>${v}</b> <i class="${p.boosts[k] > 0 ? "up" : "dn"}">→ ${Math.floor(v * mult(p.boosts[k]))}</i>` : `<b>${v ?? "?"}</b>`;
  const types = (p.tera ? [p.tera] : p.types).map((ty) => `<span class="mty" style="background:${typeColor(ty)}">${p.tera ? "Tera " : ""}${esc(ty)}</span>`).join("");
  const rows = [];
  rows.push(`<div class="tp-h"><b>${esc(m.name)}</b><span class="tp-lv">${t("level")} ${p.level}</span><span class="tp-ty">${types}</span></div>`);
  rows.push(`<div class="tp-hp"><span>HP</span><i class="tp-bar"><b style="width:${m.pct}%;background:${hpColor(m.pct)}"></b></i>
    <b>${p.hp ? `${p.hp[0]}/${p.hp[1]} <span class="tp-pct">(${pctText(100 * p.hp[0] / Math.max(1, p.hp[1]))})</span>` : pctText(m.pct)}</b>${m.status ? `<em class="tp-st" style="background:${m.status_color || "#777"}">${esc(m.status)}</em>` : ""}</div>`);
  const abil = p.ability ? `<b>${esc(p.ability[0])}</b>${p.ability[1] ? ' <span class="tp-ha">HA</span>' : ""}`
    : p.abilities && p.abilities.length ? `<span class="dim">${t("tipMaybe")}</span> ${p.abilities.map(esc).join(" / ")}` : `<span class="dim">?</span>`;
  const item = p.item === "-" ? `<span class="dim">${t("tipNoItem")}</span>` : p.item ? `<b>${esc(p.item)}</b>` : `<span class="dim">${t("tipUnknown")}</span>`;
  rows.push(`<div class="tp-line"><span class="tp-k">${t("bAbility")}</span> ${abil}</div><div class="tp-line"><span class="tp-k">${t("bItem")}</span> ${item}</div>`);
  if (p.tera_type) rows.push(`<div class="tp-line"><span class="tp-k">Tera</span> <span class="mty" style="background:${typeColor(p.tera_type)}">${esc(p.tera_type)}</span></div>`);
  if (p.stats) rows.push(`<div class="tp-stats">${keys.map((k, i) => `<span>${S[i + 1]} ${stat(k, p.stats[k])}</span>`).join("")}</div>`);
  else {
    const parts = keys.filter((k) => k !== "speed" && p.boosts && p.boosts[k]).map((k) => `<span>${S[keys.indexOf(k) + 1]}${boost(k)}</span>`);
    if (p.speed) parts.push(`<span>${S[5]} <b>${p.speed[0]}–${p.speed[1]}</b>${boost("speed")}</span>`);
    if (parts.length) rows.push(`<div class="tp-stats">${parts.join("")}</div>`);
    if (p.speed) rows.push(`<div class="tp-note">${t("tipSpeedNote")}</div>`);
  }
  if (p.boosts && (p.boosts.accuracy || p.boosts.evasion)) rows.push(`<div class="tp-stats">${["accuracy", "evasion"].filter((k) => p.boosts[k]).map((k) => `<span>${t(k === "accuracy" ? "tipAcc" : "tipEva")}${boost(k)}</span>`).join("")}</div>`);
  if (p.tick != null) rows.push(`<div class="tp-line"><span class="tp-k">${t("tipNext")}</span> <b class="${p.tick > 0 ? "up" : "dn"}">${p.tick > 0 ? "+" : ""}${p.tick}%</b></div>`);
  if (p.moves && p.moves.length) rows.push(`<ul class="tp-mv">${p.moves.map(([n, pp, max]) => `<li class="${pp ? "" : "out"}">${esc(n)} <b>${pp}/${max}</b></li>`).join("")}</ul>`);
  else if (!own) rows.push(`<div class="tp-note">${t("tipNoMoves")}</div>`);
  return rows.join("");
}
function bindTips(root) {
  let box = document.getElementById("tip-pop");
  if (!box) { box = document.createElement("div"); box.id = "tip-pop"; box.className = "tip-pop hidden"; document.body.appendChild(box); }
  const show = (el) => {
    if (animBusy || el.closest(".waiting")) return;          // a turn playing: its end would show (a spoiler)
    const [side, i] = (el.dataset.tip || "").split(":");
    const m = (TIPS[side] || [])[Number(i)];
    if (!m) return;
    box.innerHTML = tipHtml(m, side === "me"); box.classList.remove("hidden"); box.dataset.for = el.dataset.tip;
    const r = el.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
    const left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2));
    const top = r.top - h - 8 > 6 ? r.top - h - 8 : r.bottom + 8;
    Object.assign(box.style, { left: `${left}px`, top: `${top}px` });
  };
  const hide = () => box.classList.add("hidden");
  root.querySelectorAll("[data-tip]").forEach((el) => {
    if (!el.dataset.tip) return;
    el.onmouseenter = () => show(el);
    el.onmouseleave = hide;
    if (el.dataset.sw || el.dataset.lead || el.dataset.ord) return;            // a switch / lead button: a tap picks it (hover still shows it)
    el.onclick = (e) => { e.stopPropagation(); if (!box.classList.contains("hidden") && box.dataset.for === el.dataset.tip) hide(); else show(el); };
  });

  if (!bindTips.once) { bindTips.once = true; document.addEventListener("click", hide); window.addEventListener("scroll", hide, true); }
}

// ---- the field's drawings (the same ones the battle picture had): hazards, screens, the Substitute doll ----
// Positions in % of the scene, from the picture's layout (800 x 450): each side's platform centre and scale.
const FX_SPOTS = { foe: { cx: 600, cy: 220, k: 1.0 }, me: { cx: 230, cy: 365, k: 1.45 } };
const FX_SCREENS = { foe: [505, 58, 190, 190], me: [98, 150, 264, 255] };
const ROCK_SPOTS = [[-112, -52, 1], [104, -34, 2], [-62, 22, 3]];
const CALTROP_ROW = [[-104, 12], [-62, 19], [-21, 23], [21, 23], [62, 19], [104, 12]];
const pctBox = (x, y, w, h) => `left:${(x / 8).toFixed(2)}%;top:${(y / 4.5).toFixed(2)}%;width:${(w / 8).toFixed(2)}%;height:${(h / 4.5).toFixed(2)}%`;

function fxItems(fx, side) {
  // [{key, layer ("under" the Pokemon / "over" them), cls, style, src}] for one side's hazards and screens
  const { cx, cy, k } = FX_SPOTS[side], out = [];
  if (!fx) return out;
  if (fx.web) { const w = 200 * k, h = w * 0.24;
    out.push({ key: "web", layer: "under", cls: "web", style: pctBox(cx - w / 2, cy - w * 0.12, w, h), src: "web" }); }
  if (fx.rocks) ROCK_SPOTS.forEach(([dx, dy, n]) => { const sz = 30 * k;
    out.push({ key: `rock${n}`, layer: "under", cls: "rock", style: pctBox(cx + dx * k - sz / 2, cy + dy * k - sz / 2, sz, sz), src: `rock${n}` }); });
  const cw = 40 * k, ch = 32 * k;
  CALTROP_ROW.slice(0, fx.spikes).forEach(([dx, dy], i) =>
    out.push({ key: `spike${i}`, layer: "over", cls: "caltrop", style: pctBox(cx + dx * k - cw / 2, cy + dy * k - ch / 2, cw, ch), src: "caltrop" }));
  [...CALTROP_ROW].reverse().slice(0, fx.toxic).forEach(([dx, dy], i) =>
    out.push({ key: `toxic${i}`, layer: "over", cls: "caltrop", style: pctBox(cx + dx * k - cw / 2, cy + dy * k - ch / 2, cw, ch), src: "toxic" }));
  const [x, y, w, h] = FX_SCREENS[side];
  (fx.screens || []).forEach((kind, i) =>
    out.push({ key: `screen-${kind}`, layer: "over", cls: "screen", style: pctBox(x + 8 * i, y + 6 * i, w, h), src: `screen-${kind}` }));
  return out;
}

// draws one side's field effects; with `animate`, new ones arrive and gone ones leave with their animation
function setFx(sceneEl, side, fx, animate) {
  if (!sceneEl) return;
  const want = new Map(fxItems(fx, side).map((it) => [it.key, it]));
  sceneEl.querySelectorAll(`.fxi[data-side="${side}"]`).forEach((el) => {
    if (want.has(el.dataset.key) || el.classList.contains("fx-out")) { want.delete(el.dataset.key); return; }
    if (!animate) { el.remove(); return; }
    el.classList.add("fx-out"); setTimeout(() => el.remove(), 500);
  });
  want.forEach((it) => {
    const img = document.createElement("img");
    img.className = `fxi ${it.cls}${animate ? " fx-in" : ""}`;
    img.dataset.side = side; img.dataset.key = it.key; img.alt = "";
    img.src = `/api/play/art/${it.src}.png`; img.setAttribute("style", it.style);
    const layer = sceneEl.querySelector(`.fxl.${it.layer}`);
    if (layer) layer.appendChild(img);
  });
}

// the Substitute doll stands in for the Pokemon while it has one
function setSub(sceneEl, side, on, animate) {
  const el = sceneEl && sceneEl.querySelector(`[data-spr="${side}"]`);
  if (!el || el.classList.contains("subbed") === !!on) return;
  el.classList.toggle("subbed", !!on);
  if (animate) { el.classList.remove("sub-pop"); void el.offsetWidth; el.classList.add("sub-pop"); }
}

// battle pass auras: particles drawn by CSS around the Pokemon (Argentina pass: yerba mate, sky-blue and white confetti;
// Holidays: Christmas decorations, New Year fireworks)
const AURAS = ["yerba", "papeles", "xmas", "fireworks"];
// [left %, delay s (negative: already falling), fall time s, sideways drift px] per particle
const AURA_SCATTER = [[37, -0.4, 3.9, 9], [82, -2.7, 3.1, -7], [12, -1.3, 4.6, 5], [64, -3.6, 3.5, -10], [5, -0.9, 3.3, 8],
  [51, -2.1, 4.2, -4], [90, -1.7, 3.7, 6], [27, -3.1, 3.0, -8], [73, -0.2, 4.8, 3], [44, -4.2, 3.4, 10],
  [18, -2.4, 4.0, -6], [58, -1.0, 3.2, 7], [96, -3.9, 4.4, -3], [31, -2.9, 3.6, 4], [68, -1.5, 4.1, -9], [9, -4.4, 3.8, -2]];

// a trainer's title: a colored badge next to the name ({name, icon, style} or null)
// tiers: common (plain), rare (solid color), epic (gradient + soft glow), legendary (glow, a shine sweeping over it,
// a moving icon), mythical (a spinning rainbow rim, a holographic background, sparkles, a light sweep, a double glow);
// `hue` colors the rare and epic ones
const titleName = (tl) => (state.lang === "es" && tl.name_es) || tl.name;
// the two colors of a title's badge, for the profile card's scene behind the trainer (null: no title, theme colors)
const TITLE_COLORS = { beta: ["#ff4f9a", "#ffc2e0"], argentina: ["#74acdf", "#f6b40e"], xmas: ["#c8202f", "#1f8a45"],
  newyear: ["#3a46a8", "#ffd760"], indigo: ["#5b3fd0", "#c9a227"], grandmaster: ["#b3170f", "#ff7a3a"], prism: ["#ff5f6d", "#5fd3ff"],
  lucky: ["#ffd34d", "#ff9f1c"], casino: ["#7a2fb0", "#ffd84d"], "m-master": ["#4a23c9", "#ff4fd8"], "m-pantheon": ["#c9a227", "#fff6d0"],
  "m-prism": ["#ff5f8f", "#6fd6ff"], "m-champion": ["#7b2fe0", "#ffd24d"], "m-sovereign": ["#b3170f", "#ffb02e"],
  "m-genesis": ["#22c3a6", "#ff9ad5"], "m-arceus": ["#e8d9a0", "#ffd24d"] };
function titleColors(tl) {
  if (!tl) return null;
  if (TITLE_COLORS[tl.style]) return TITLE_COLORS[tl.style];
  const h = tl.hue != null ? Number(tl.hue) : { common: 220, rare: 210, epic: 270, legendary: 45, mythical: 290 }[tl.tier] ?? 250;
  return [`hsl(${h} 70% 52%)`, `hsl(${h + 45} 75% 60%)`];
}
const heroColors = (tl) => { const c = titleColors(tl); return c ? ` style="--ha:${c[0]};--hb:${c[1]}"` : ""; };
function titleHtml(tl) {
  if (!tl) return "";
  const tier = tl.tier || "legendary";
  const fx = tier === "mythical" ? `<i class="tm-fx"><i class="tm-shine"></i></i><i class="tm-spark"></i>` : "";
  return `<span class="ttl ttl-${esc(tl.style)} ttl-${esc(tier)}"${tl.hue != null ? ` style="--h:${Number(tl.hue)}"` : ""}>${fx}<span class="tn">${esc(titleName(tl))}</span></span>`;
}

// the title picker: every title by category; owned ones are tapped to wear, locked ones say how to get them
async function pickTitle(done) {
  openSheet(`<div class="muted">${t("loading")}</div>`);
  const data = await api("/api/titles").catch(() => null);
  if (!data || !data.titles) { closeSheet(); return; }
  const me = state.me || {}, cur = me.title && me.title.key;
  const card = (x) => `<button class="tl-card${x.owned ? "" : " locked"}${x.key === cur ? " on" : ""}" ${x.owned ? `data-tl="${esc(x.key)}"` : "disabled"}>
      <div class="tl-top">${titleHtml(x)}<span class="tl-tier tl-${esc(x.tier)}">${t("tier_" + x.tier)}</span></div>
      <div class="tl-how">${x.owned ? (x.key === cur ? `✓ ${t("titleWearing")}` : `✓ ${t("titleOwned")}`) : `🔒 ${esc(x.how)}`}</div>
      ${x.owned && x.how ? `<div class="tl-how tl-got">${esc(x.how)}</div>` : ""}
      ${!x.owned && (x.goal > 1 || x.unit) ? `<div class="tl-bar"><i style="width:${Math.round(100 * x.progress / x.goal)}%"></i></div>
        <div class="tl-n">${Number(x.progress).toLocaleString(state.lang)} / ${Number(x.goal).toLocaleString(state.lang)}${x.unit ? ` ${x.unit}` : ""}</div>` : ""}</button>`;
  const owned = data.titles.filter((x) => x.owned).length;
  openSheet(`<h2 style="margin-top:0">🏷️ ${t("titleLabel")} <span class="muted" style="font-size:14px">${owned} / ${data.titles.length}</span></h2>
    <button class="btn" data-tl="" style="margin-bottom:6px">${t("titleNone")}</button>
    ${data.categories.map((c) => {
      const list = data.titles.filter((x) => x.category === c);
      return list.length ? `<h3 class="tl-cat">${t("tcat_" + c)}</h3><div class="tl-grid">${list.map(card).join("")}</div>` : "";
    }).join("")}`);
  $("#sheet-card").querySelectorAll("[data-tl]").forEach((b) => (b.onclick = async () => {
    const key = b.dataset.tl;
    await api("/api/title", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: key }) });
    me.title = key ? data.titles.find((x) => x.key === key) : null;
    closeSheet(); if (done) done();
  }));
}
function auraHtml(aura) {
  if (!AURAS.includes(aura)) return "";
  // each particle its own spot, start, speed and drift (a fixed scatter, so it rains unevenly, never in a line)
  return `<div class="aura a-${aura}">${AURA_SCATTER.map(([x, d, t, w], i) =>
    `<i style="--i:${i};--x:${x}%;--d:${d}s;--t:${t}s;--w:${w}px"></i>`).join("")}</div>`;
}

// the battle field's Pokemon move: every sprite the scene and its turn's steps draw asks for the animated one
function aniScene(s) {
  if (!s || s.aniDone) return;
  s.aniDone = true;
  const a = s.anim || {};
  [s.me, s.foe, ...Object.values(a.before || {}), ...(a.steps || []).map((st) => st.mon)]
    .forEach((m) => { if (m && m.sprite) m.sprite = ani(m.sprite); });
}

// the field's lasting effects (weather, terrain, Trick Room, Gravity) as chips on top of the field
const fieldChips = (list) => (list || []).map((f) => `<span class="bfl">${esc(f)}</span>`).join("");

function sceneHtml(s) {
  aniScene(s);
  TIPS = { foe: s.foe.team || [], me: s.me.team || [] };
  const spr = (m, side) => m.sprite
    ? `<div class="spr ${side}${m.fainted ? " faint" : ""}${m.hidden ? " hidden-mon" : ""}${m.sub ? " subbed" : ""}${m.low ? " low" : ""}" data-spr="${side}" data-tip="${activeTip(side)}">${auraHtml(m.aura)}<img src="${m.sprite}" alt="">` +
      `<img class="doll" src="/api/play/art/sub-${side === "me" ? "back" : "front"}.png" alt=""></div>` : "";
  return `<div class="bscene${s.weather ? " w-" + s.weather : ""}" style="background-image:url('${s.background}')">
    <div class="bterr${s.terrain ? ` tr-${esc(s.terrain)}` : ""}"></div><div class="bwx"><i></i></div>
    <div class="fxl under"></div>
    ${(s.trainers || {}).foe ? `<img class="btrainer foe" src="${s.trainers.foe}" alt="">` : ""}${(s.trainers || {}).me ? `<img class="btrainer me" src="${s.trainers.me}" alt="">` : ""}
    ${spr(s.foe, "foe")}${spr(s.me, "me")}
    <div class="fxl over"></div>
    <div class="abil foe"></div><div class="abil me"></div>
    ${hudHtml(s.foe, "foe")}${hudHtml(s.me, "me")}
    ${fieldTeams(s)}
    <div class="bfield">${s.log.length && s.log[s.log.length - 1].turn ? `<span class="bturn">${t("turn")} ${s.log[s.log.length - 1].turn}</span>` : ""}${s.eggs ? `<span class="beggs">🥚 ${s.eggs.map(esc).join(" · ")}</span>` : ""}<span class="bincub-slot">${incubChip(s.incubator)}</span>${chainChip(s.chain)}${s.trace ? `<span class="btrace">🔍 ${t("traceBox")} <b>${esc(s.trace.ability || "?")}</b>${s.trace.hidden ? " (HA)" : ""}</span>` : ""}${fieldChips(s.field)}</div>
    <div class="bmsg hidden"></div>
  </div>`;
}

function battleLogHtml(s) {
  const turns = s.log.map((e, i) => `<div class="lturn" data-turn="${i}"><div class="lt">${e.turn === 0 ? t("battleStart") : `${t("turn")} ${e.turn}`}</div>
      ${e.lines.map((l) => `<div class="ll">${fmt(l)}</div>`).join("")}</div>`).join("");
  // the sound switch sits on the log's header, out of the field's way
  return `<div class="blog-wrap"><div class="blog-head"><span class="ename">${t("battleLog")}</span>
    <button class="snd" data-snd title="${t("sound")}">${sfx.on ? "🔊" : "🔇"}</button></div>${s.log.length ? `<div class="blog">${turns}</div>` : ""}</div>`;
}

// the newest turn, played back once per turn (the screen is redrawn often: a turn already seen shows as it ends)
// Returns a promise that settles once the turn has played (right away when there is nothing to play), so what comes
// after it (the catch prompt, the next battle) waits for the animation instead of spoiling it.
let animSeen = null, animTimer = null, animDone = null, animLater = [];
// a turn is playing: a new screen state waits for it (redrawing now would show the end of the turn - the next
// Pokemon's sprite and HP - while the turn's sounds and lines still play); the latest one is drawn when it ends
let animBusy = false, pendingPlay = null, animStarted = 0;
const ANIM_HOLD_MAX = 30000;                                // never hold a screen longer than this (a stuck playback)
// sprites are downloaded BEFORE a turn plays, so a Pokemon coming in (or Mega Evolving) never shows the previous
// picture while its own is still loading; a slow connection waits at most PRELOAD_MAX, then the turn plays anyway
const PRELOAD_MAX = 3000;
const spriteCache = new Map();
function preloadSprite(url) {
  if (!url) return Promise.resolve();
  if (!spriteCache.has(url)) {
    spriteCache.set(url, new Promise((resolve) => {
      const img = new Image();
      img.onload = img.onerror = () => resolve();
      img.src = url;
    }));
    if (spriteCache.size > 300) spriteCache.delete(spriteCache.keys().next().value);
  }
  return spriteCache.get(url);
}
function preloadTurn(urls) {
  return Promise.race([Promise.all(urls.map(preloadSprite)), new Promise((r) => setTimeout(r, PRELOAD_MAX))]);
}
// how long each kind of line stays on screen (ms): long enough for its animation and sound, no longer
const LEAVE_MS = 450;                 // a Pokemon still standing leaves (shrinks away) before the next one comes in
const STEP_WAIT = { tera: 1150, miss: 1000, nope: 900, protect: 1000, form: 1150, attack: 1100, faint: 1150, switch: 900, hurt: 850, heal: 950, stat: 950, status: 900, move: 700 };
// every timer a turn's playback starts: all cancelled together when it is skipped, ends or another one starts
function later(fn, ms) { const id = setTimeout(fn, ms); animLater.push(id); return id; }
function stopLater() { animLater.forEach(clearTimeout); animLater = []; }

// A shiny's sparkles (like the games) when it comes out: once per Pokemon per battle, not on every redraw
const SHINY_SEEN = new Set();
// ---- battle sprites at one scale: the picture's own pixel size x SPR_SCALE (in cqw of the scene, 800 px wide), the
// player's back sprite a little bigger, as in the games; the sprite's box is only the upper limit
const SPR_SCALE = { foe: 0.16, me: 0.2 };
// Showdown's animated Gen 5 sprite where it has one (&a=1); the still 96x96 picture otherwise
const ani = (url) => url && url.includes("&s=gen5") && !url.includes("&a=1") ? `${url}&a=1&v=3` : url;   // v: skip old browser copies
// a battle pass skin (activity/skins, a big square picture): the whole picture stands for one 96x96 frame
const isSkin = (img) => /\/skins\//.test(img.getAttribute("src") || "");
const isAni = (img) => !isSkin(img) && !(img.naturalWidth === 96 && img.naturalHeight === 96);   // a still Gen 5 picture is 96x96
// a battle sprite's new picture: hidden until it has loaded and fitSprite has scaled it (no giant flash, and the one
// that left never shows again in the meantime)
function setSprite(img, url) {
  if (img.getAttribute("src") === url) return;
  img.classList.remove("sized");
  img.src = url;
}
function fitSprite(img) {
  const box = img && img.closest && img.closest(".spr");
  if (!box || img.classList.contains("doll") || !img.naturalWidth) return;
  const k = SPR_SCALE[box.classList.contains("me") ? "me" : "foe"];
  img.classList.add("sized");
  img.classList.toggle("ani", isAni(img));         // cropped to the Pokemon: stands higher, where a still one's feet are
  img.classList.toggle("skin", isSkin(img));       // a skin: drawn as big as a 96x96 frame, with an idle animation
  img.style.width = `${((isSkin(img) ? 96 : img.naturalWidth) * k).toFixed(2)}cqw`;
}
// Party / Box pictures: an animated one is cropped to the Pokemon, so it's drawn at the scale its 96x96 frame would
// have in that spot, centred in the same space (a small Pokemon stays small)
function fitIcon(img) {
  img.classList.toggle("skin", isSkin(img));
  if (!img.naturalWidth || !isAni(img)) return;
  if (!img.dataset.bw) { const r = img.getBoundingClientRect(); img.dataset.bw = r.width; img.dataset.bh = r.height; }
  const bw = +img.dataset.bw, bh = +img.dataset.bh;
  if (!bw || !bh) return;
  const f = Math.min(bw, bh) / 96, w = img.naturalWidth * f, h = img.naturalHeight * f;
  Object.assign(img.style, { width: `${w}px`, height: `${h}px`, objectFit: "fill",
    margin: `${(bh - h) / 2}px ${(bw - w) / 2}px` });
}
document.addEventListener("load", (e) => {
  if (!e.target || e.target.tagName !== "IMG") return;
  if (e.target.closest(".mart")) centerArt(e.target);
  else if (e.target.closest(".tb-av")) centerArt(e.target, true);
  else if (e.target.closest(".cell-pic") || e.target.classList.contains("pimg") || (e.target.closest(".tmi") && !e.target.closest(".fteam")) || e.target.closest(".pf-mon")) fitIcon(e.target);
  else fitSprite(e.target);
}, true);
document.addEventListener("error", (e) => { if (e.target && e.target.tagName === "IMG" && e.target.closest(".mart, .tb-av")) e.target.classList.add("fit"); }, true);

// ---- cries (Showdown's): when a Pokemon appears or is sent out, and lower and slower when it faints, as in the games ----
const CRY_SEEN = new Set();
function playCry(m, faint = false) {
  if (!m || !m.cry || !sfx.on || !sfx.cries) return;
  const go = (src, fallback) => {
    const a = new Audio(src);
    a.volume = Math.min(1, sfx.cryVol);
    if (faint) { a.preservesPitch = false; a.mozPreservesPitch = false; a.webkitPreservesPitch = false; a.playbackRate = 0.75; }
    a.onerror = () => { if (fallback) go(fallback, null); };           // a form Showdown has no cry for: its species' one
    a.play().catch(() => {});
  };
  go(m.cry, m.cry_base && m.cry_base !== m.cry ? m.cry_base : null);
}

function shinySparkle(sceneEl, side, msgId, name, force) {
  const key = `${msgId}:${side}:${name}`;
  if (!force && SHINY_SEEN.has(key)) return;
  SHINY_SEEN.add(key);
  const el = sceneEl && sceneEl.querySelector(`[data-spr="${side}"]`);
  if (!el || !el.parentNode) return;
  const fx = document.createElement("div");
  fx.className = `shinyfx ${side}`;
  fx.innerHTML = Array.from({ length: 9 }, (_, i) => {
    const a = (i / 9) * Math.PI * 2, r = 30 + (i % 3) * 9;
    return `<i style="left:${50 + Math.cos(a) * r}%;top:${55 + Math.sin(a) * r}%;animation-delay:${(i % 3) * 120}ms">✦</i>`;
  }).join("");
  el.parentNode.appendChild(fx);
  if (typeof sfx !== "undefined") sfx.play("shiny");
  setTimeout(() => fx.remove(), 1500);
}

function playScene(root, msg) {
  const s = msg.scene;
  aniScene(s);
  const sceneEl = root.querySelector(".bscene"), logEl = root.querySelector(".blog");
  if (sceneEl && s) ["foe", "me"].forEach((side, k) => {          // already out when the battle shows up (a wild one appearing): its cry, once
    const m = s[side], key = `${msg.id}:${side}:${m && m.name}`;
    if (!m || m.fainted || CRY_SEEN.has(key) || (s.anim && s.anim.steps && s.anim.steps.some((st) => st.target === side && st.kind === "switch"))) return;
    CRY_SEEN.add(key);
    setTimeout(() => playCry(m), 250 + k * 700);
  });
  if (sceneEl && s) ["me", "foe"].forEach((side) => {            // a shiny already out (a wild one at the start)
    if (s[side] && s[side].shiny && !(s.anim && s.anim.steps && s.anim.steps.some((st) => st.target === side && st.kind === "switch")))
      setTimeout(() => shinySparkle(sceneEl, side, msg.id, s[side].name), 350);
  });
  if (logEl) logEl.scrollTop = logEl.scrollHeight;
  if (sceneEl && s && s.fx) ["me", "foe"].forEach((side) => setFx(sceneEl, side, s.fx[side], false));
  const sndBtn = root.querySelector("[data-snd]");
  if (sndBtn) sndBtn.onclick = (ev) => {
    ev.stopPropagation(); const on = sfx.toggle(); sndBtn.textContent = on ? "🔊" : "🔇";
    if (on && s && !s.over) music.play(s.music); else music.stop();
  };
  // the eggs chip shows how they stood before this turn until it has played (a catch / win takes minutes off: no spoiler)
  const incSlot = sceneEl && sceneEl.querySelector(".bincub-slot");
  const incNow = () => { LAST_INCUB = s && s.incubator; if (incSlot) incSlot.innerHTML = incubChip(LAST_INCUB); };
  if (!sceneEl || !s || !s.anim || !s.anim.steps.length) { incNow(); return Promise.resolve(); }
  const key = `${msg.id}:${s.turn}`;
  if (animSeen === key) { incNow(); return animDone || Promise.resolve(); }
  if (incSlot) incSlot.innerHTML = incubChip(LAST_INCUB);         // (not known yet: none until the turn has played)
  const first = animSeen === null || !animSeen.startsWith(`${msg.id}:`);
  animSeen = key;
  if (first && s.turn > 1) { animDone = null; return Promise.resolve(); }   // reopened mid-battle: the last turn as it ended
  clearTimeout(animTimer);
  stopLater();                                           // whatever an earlier playback still had pending
  let resolveDone;
  animBusy = true; animStarted = Date.now();
  animDone = new Promise((r) => (resolveDone = () => {
    animBusy = false;
    r();
    if (pendingPlay) { const next = pendingPlay; pendingPlay = null; setTimeout(() => renderPlay(next), 0); }
  }));
  const steps = s.anim.steps, box = sceneEl.querySelector(".bmsg");
  const withMons = steps.some((st) => st.mon);
  const lastTurn = logEl && logEl.querySelector(`.lturn[data-turn="${s.log.length - 1}"]`);
  const lines = lastTurn ? [...lastTurn.querySelectorAll(".ll")] : [];
  lines.forEach((l) => l.classList.add("pending"));
  // who is on each side while the turn plays: the Pokemon out when it began, until the line that switches it
  const before = s.anim.before || {}, cur = { me: s.me, foe: s.foe };
  // `at`: how it stands on that line ({hp, tags}): the step's HP and tags, never the ones it ends the turn with
  const show = (side, m, entering, at) => {
    cur[side] = at && at.tags ? { ...m, tags: at.tags } : m;
    const hud = sceneEl.querySelector(`.hud.${side}`), el = sceneEl.querySelector(`[data-spr="${side}"]`);
    if (hud) hud.outerHTML = hudHtml(hudOf(side), side);
    if (at && at.hp != null) setHp(side, at.hp, true);
    if (el) setSub(sceneEl, side, !!m.sub, false);
    // only one coming in stands up: redrawing a fainted one (its final look at the end of the turn, a tag change) must
    // leave it down, or it popped back up and fainted a second time
    if (el && m.sprite) { const img = el.querySelector("img:not(.doll)"); if (img) setSprite(img, m.sprite);
                          if (entering) { el.classList.remove("faint", "enter"); void el.offsetWidth; el.classList.add("enter"); } }
    if (entering && m.shiny) later(() => shinySparkle(sceneEl, side, msg.id, m.name, true), 300);   // sent in: sparkles
    if (entering) { CRY_SEEN.add(`${msg.id}:${side}:${m.name}`); later(() => playCry(m), 150); }      // and its cry
  };
  // the HUD's party balls, timed effects (Reflect (5)...), EXP bar and level as the turn began: each changes on its line
  const an = s.anim, live = {};
  ["me", "foe"].forEach((side) => {
    live[side] = { balls: (an.start_balls && an.start_balls[side]) || s[side].balls,
                   chips: (an.start_chips && an.start_chips[side]) || s[side].chips,
                   exp: side === "me" ? ("start_exp" in an ? an.start_exp : s.me.exp) : null };
    if (side === "me" && an.start_level) live.me.level = an.start_level;
  });
  const hudOf = (side) => ({ ...cur[side], ...live[side] });
  ["me", "foe"].forEach((side) => { if (before[side]) show(side, before[side], false); });
  const setWeather = (w) => {                               // the weather overlay: w-rain, w-sun...
    [...sceneEl.classList].filter((c) => c.startsWith("w-")).forEach((c) => sceneEl.classList.remove(c));
    if (w) sceneEl.classList.add("w-" + w);
  };
  if ("start_weather" in s.anim) setWeather(s.anim.start_weather);   // as the turn began, not as it ended
  const setTerrain = (tr) => { const el = sceneEl.querySelector(".bterr"); if (el) el.className = `bterr${tr ? ` tr-${tr}` : ""}`; };
  const setField = (list) => {                              // the field's chips (weather, terrain, Trick Room...)
    const fb = sceneEl.querySelector(".bfield");
    if (!fb) return;
    fb.querySelectorAll(".bfl").forEach((el) => el.remove());
    fb.insertAdjacentHTML("beforeend", fieldChips(list));
  };
  if ("start_terrain" in s.anim) setTerrain(s.anim.start_terrain);
  if (s.anim.start_field) setField(s.anim.start_field);
  ["me", "foe"].forEach((side) => {                         // hazards / screens / Substitute as the turn began
    if (s.anim.start_fx) setFx(sceneEl, side, s.anim.start_fx[side], false);
    if (s.anim.start_sub) setSub(sceneEl, side, s.anim.start_sub[side], false);
  });
  const lastHp = {};
  const setHp = (side, value, instant) => {
    if (value == null) return;
    lastHp[side] = value;
    const bar = sceneEl.querySelector(`[data-hp="${side}"]`), txt = sceneEl.querySelector(`[data-hpt="${side}"]`);
    const m = cur[side], pct = side === "me" && m.max_hp ? (100 * value) / m.max_hp : value;
    if (bar) { if (instant) bar.style.transition = "none"; bar.style.width = `${pct}%`; bar.style.background = hpColor(pct);
               if (instant) { void bar.offsetWidth; bar.style.transition = ""; } }
    if (txt) txt.textContent = side === "me" && m.max_hp ? `${Math.round(value)}/${m.max_hp}` : pctText(value);
  };
  // the HUD's tags (stat changes...) as they stand at this point of the turn; the HP bar stays where it was
  const setTags = (side, tags) => {
    const hud = sceneEl.querySelector(`.hud.${side}`);
    if (!hud || !tags) return;
    cur[side] = { ...cur[side], tags };
    redrawHud(side);
  };
  const redrawHud = (side) => {                             // the HUD again (balls, chips, EXP...), the HP bar kept
    const hud = sceneEl.querySelector(`.hud.${side}`);
    if (!hud) return;
    hud.outerHTML = hudHtml(hudOf(side), side);
    if (lastHp[side] != null) setHp(side, lastHp[side], true);
  };
  const spr = (side) => sceneEl.querySelector(`[data-spr="${side}"]`);
  const finals = { me: s.me.fainted, foe: s.foe.fainted };
  ["me", "foe"].forEach((side) => {
    setHp(side, s.anim.start[side], true);
    if (s.anim.start_tags && s.anim.start_tags[side]) setTags(side, s.anim.start_tags[side]);
    else redrawHud(side);                                   // (its balls, timed effects and EXP as the turn began)
    const el = spr(side);
    // one that had fainted when the turn began (replaced now) stays down: it doesn't stand up again to leave
    const img = el && el.querySelector("img");
    if (el) { el.style.transition = "none"; if (img) img.style.transition = "none";
              el.classList.toggle("faint", !!(before[side] && before[side].fainted));
              void el.offsetWidth; el.style.transition = ""; if (img) img.style.transition = ""; }
  });
  // the ball thrown this turn, if any: caught (stays shut, the Pokemon inside) or not (gone, the Pokemon back out)
  const kinds = steps.map((st) => st.kind), caughtNow = kinds.includes("caught");
  let ball = null;
  const ballEl = (src) => {
    if (!ball) { ball = document.createElement("div"); ball.className = "pball"; sceneEl.appendChild(ball); }
    if (src) { ball.style.backgroundImage = `url("${src}")`; ball.dataset.img = "1"; }   // that ball's own picture
    return ball;
  };
  const klass = (b) => `pball${b.dataset.img ? " img" : ""}`;
  // a Pokemon sent out: its own ball (the one it was caught in) pops open where it stands
  const popBall = (side, src) => {
    if (!src) return;
    const b = document.createElement("div");
    b.className = `pball img pop ${side}`; b.style.backgroundImage = `url("${src}")`;
    sceneEl.appendChild(b);
    later(() => b.remove(), 650);
  };
  const ANIMS = ["crit", "miss-me", "miss-foe", "nope", "shield", "mega", "leave", "hit", "hurt", "heal", "statup", "statdown", "statusfx", "buff", "lunge-me", "lunge-foe", "wobble", "burst", "throw"];
  // one mini animation at a time on a sprite: the previous one's class goes first (a rise after a drop stays blue)
  const restart = (el, cls) => { if (!el) return; el.classList.remove(...ANIMS); void el.offsetWidth; el.classList.add(cls); };
  sceneEl.classList.add("playing");
  const comps = root.querySelector(".comps");          // the choices wait for the turn to finish (no spoilers)
  if (comps) comps.classList.add("waiting");
  const bact = root.querySelector(".bact");
  if (bact) bact.classList.add("waiting");
  const intel = [...root.querySelectorAll(".fteam, .hud .hab")];
  intel.forEach((el) => el.classList.add("waiting"));
  let i = 0;
  const finish = () => {
    clearTimeout(animTimer);
    if (music.afterAnim) { music.afterAnim = false; music.stop(); }
    stopLater();                                         // a skip: nothing of the turn may still move afterwards
    sceneEl.querySelectorAll(".abil.show").forEach((el) => { clearTimeout(el._hide); el.classList.remove("show"); });
    ["me", "foe"].forEach((side) => { const el = spr(side); if (el) el.classList.remove("leave");
                                      if (cur[side] !== s[side]) show(side, s[side], false); });
    ["me", "foe"].forEach((side) => { if (s.fx) setFx(sceneEl, side, s.fx[side], false); setSub(sceneEl, side, !!s[side].sub, false); });
    setWeather(s.weather);
    setTerrain(s.terrain);
    setField(s.field);
    ["me", "foe"].forEach((side) => { live[side] = { balls: s[side].balls, chips: s[side].chips, exp: side === "me" ? s.me.exp : null };
                                      redrawHud(side); });
    sceneEl.classList.remove("playing");
    if (comps) comps.classList.remove("waiting");
    if (bact) bact.classList.remove("waiting");
    root.querySelectorAll(".fteam.waiting, .hud .hab.waiting").forEach((el) => el.classList.remove("waiting"));
    bindTips(root);                                      // the boxes redrawn during the turn get their details back
    box.classList.add("hidden");
    lines.forEach((l) => l.classList.remove("pending"));
    ["me", "foe"].forEach((side) => { setHp(side, side === "me" && s.me.max_hp ? s.me.hp : s[side].pct);
                                      const el = spr(side); if (el) el.classList.toggle("faint", finals[side]); });
    const foeEl = spr("foe");
    if (caughtNow) {                                 // the ball it was caught in, shut: its own picture, never the drawn one over it
      if (foeEl) foeEl.classList.add("absorbed");
      const thrown = [...steps].reverse().find((st) => st.kind === "throw" && st.ball);
      const b = ballEl(ball ? null : thrown && thrown.ball); b.className = `${klass(b)} locked`;
    }
    else { if (foeEl) foeEl.classList.remove("absorbed"); if (ball) { ball.remove(); ball = null; } }
    if (logEl) logEl.scrollTop = logEl.scrollHeight;
    incNow();
    resolveDone();
  };
  // the games' ability banner: "Gyarados's / Intimidate" slides in on its side, with a sound, before the effect plays
  const showAbility = (ab) => {
    const el = sceneEl.querySelector(`.abil.${ab.side}`);
    if (!el) return;
    el.innerHTML = `<span class="who">${esc(ab.who)}</span><span class="nm">${esc(ab.name)}</span>`;
    el.classList.remove("show"); void el.offsetWidth; el.classList.add("show");
    sfx.play("ability");
    clearTimeout(el._hide); el._hide = setTimeout(() => el.classList.remove("show"), 1900);
  };
  const step = () => {
    if (i >= steps.length) { animTimer = setTimeout(finish, 700); return; }
    const st = steps[i];
    if (st.ability && !st._bannered) {                       // first the banner, then (same step) the effect
      st._bannered = true;
      showAbility(st.ability);
      animTimer = setTimeout(step, 900);
      return;
    }
    let swap = 0;                                           // how long the one going out takes to leave
    let entered = null;                                     // the side redrawn on this line: its HP comes with it
    if (st.kind === "switch" && st.target) {
      // a line that brings a Pokemon in carries it (even one that faints next); "withdrew" / "Come back" lines bring
      // nobody in and change nothing (only scenes from before steps carried a Pokemon fall back to the final one)
      const incoming = st.mon || (!withMons && cur[st.target] !== s[st.target] ? s[st.target] : null);
      if (incoming) {
        const el = spr(st.target), side = st.target;
        if (el && !el.classList.contains("faint") && !el.classList.contains("absorbed")) {
          restart(el, "leave"); sfx.play("click"); swap = LEAVE_MS;   // still standing (Roar, Dragon Tail, U-turn...)
        }
        later(() => popBall(side, incoming.ball), swap);
        const at = { hp: st[side], tags: st.tags && st.tags[side] };
        later(() => { if (el) el.classList.remove("leave"); show(side, incoming, true, at); sfx.play("open"); }, swap + 250);
        entered = side;
      }
    }
    if (st.kind === "form" && st.target && st.mon) {       // Mega Evolution: a flash of light, then the new form
      const el = spr(st.target), side = st.target;
      restart(el, "mega"); sfx.play("ability");
      const at = { hp: st[side], tags: (st.tags && st.tags[side]) || (cur[side] && cur[side].tags) };
      later(() => show(side, st.mon, false, at), 450);
      swap = 450;
      entered = side;
    }
    if (st.kind === "tera" && st.target) {                 // Terastallization: a flash, then its Tera Type in the HUD
      restart(spr(st.target), "mega"); sfx.play("ability");
    }
    if (st.types) Object.entries(st.types).forEach(([side, types]) => { cur[side] = { ...cur[side], types }; });
    box.innerHTML = fmt(st.text);
    box.classList.remove("hidden");
    if (lines[i]) { lines[i].classList.remove("pending"); if (logEl) logEl.scrollTop = logEl.scrollHeight; }
    const act = st.actor && spr(st.actor), tgt = st.target && spr(st.target);
    const pulse = restart;
    let wait = STEP_WAIT[st.kind] || 750;
    if (st.fx || st.sub) wait = Math.max(wait, 950);            // let a rock drop / a wall shimmer in
    if (st.kind === "attack" || st.kind === "move") pulse(act, st.actor === "me" ? "lunge-me" : "lunge-foe");
    if (st.kind === "attack" || st.kind === "hurt") later(() => {
      pulse(tgt, st.kind === "attack" ? "hit" : "hurt"); sfx.play(st.kind === "attack" ? "hit" : "hurt"); },
                                                               st.kind === "attack" ? 220 : 0);
    if (st.kind === "heal") { pulse(tgt, "heal"); sfx.play("heal"); }
    // a move that doesn't land: the target sidesteps (missed), shakes it off (failed / no effect), or shields (Protect)
    if (st.kind === "miss") { pulse(act, st.actor === "me" ? "miss-me" : "miss-foe");      // the attack goes wide
                              later(() => sfx.play("miss"), 180); }
    if (st.kind === "nope") { later(() => { pulse(tgt, "nope"); sfx.play("nope"); }, 60); }
    if (st.kind === "protect") { pulse(tgt, "shield"); sfx.play("protect"); }
    if (st.tags) Object.entries(st.tags).forEach(([side, tags]) => { if (side !== entered) setTags(side, tags); });
    if (st.fx) Object.entries(st.fx).forEach(([side, fx]) => { setFx(sceneEl, side, fx, true); sfx.play("field"); });
    if ("weather" in st) setWeather(st.weather);              // the ability / move that sets (or ends) it, right now
    if ("terrain" in st) setTerrain(st.terrain);              // (the same for the terrain)
    if (st.field) setField(st.field);                         // and the field's chips
    ["me", "foe"].forEach((side) => {                         // party balls (a faint, a status), timed effects, EXP
      let changed = false;
      if (st.balls && st.balls[side]) { live[side] = { ...live[side], balls: st.balls[side] }; changed = true; }
      if (st.chips && st.chips[side]) { live[side] = { ...live[side], chips: st.chips[side] }; changed = true; }
      if (side === "me" && "exp" in st) { live.me = { ...live.me, exp: st.exp }; changed = true; }
      if (side === "me" && st.level) { live.me = { ...live.me, level: st.level }; changed = true; }
      if (changed && side !== entered) later(() => redrawHud(side), st.kind === "attack" ? 280 : swap + 80);
    });
    if (st.sub) Object.entries(st.sub).forEach(([side, on]) => { setSub(sceneEl, side, on, true); sfx.play(on ? "subon" : "suboff"); });
    if (st.kind === "stat" && st.dir) { pulse(tgt, st.dir === "up" ? "statup" : "statdown"); sfx.play(st.dir === "up" ? "statup" : "statdown"); }
    if (st.kind === "status") { pulse(tgt, "statusfx"); sfx.play("status"); }
    if (st.kind === "faint" && tgt) { tgt.classList.add("faint"); sfx.play("faint"); playCry(cur[st.target], true); }   // its cry, low
    if (st.kind === "throw") {                         // the ball flies in, opens, and the Pokemon is drawn inside
      const b = ballEl(st.ball); b.className = klass(b); restart(b, "throw"); sfx.play("throw");
      later(() => { sfx.play("open"); const f = spr("foe"); if (f) f.classList.add("absorbed"); }, 620);
      wait = 1300;
    }
    if (st.kind === "shake") {                         // one wobble per shake, with a pause before each: the suspense
      const n = st.shakes || 0;
      for (let k = 0; k < n; k += 1) later(() => { if (ball) { restart(ball, "wobble"); sfx.play("wobble"); } }, 350 + k * 1000);
      wait = n ? 350 + n * 1000 + 300 : 400;
    }
    if (st.kind === "critical") {                    // a critical capture: the ball flares gold before its single shake
      const b = ballEl(); restart(b, "crit"); sfx.play("critical"); wait = 1300;
    }
    if (st.kind === "caught") { if (ball) ball.className = `${klass(ball)} locked`; sfx.play("click"); sfx.play("caught"); wait = 1800;
                                music.stop(); }                    // caught: the battle music stops with the click
    if (st.kind === "free") {                          // the ball bursts open and the Pokemon is back
      if (ball) restart(ball, "burst"); sfx.play("burst");
      const f = spr("foe"); if (f) { f.classList.remove("absorbed"); restart(f, "enter"); }
      later(() => { if (ball) { ball.remove(); ball = null; } }, 400);
      wait = 1100;
    }
    later(() => { ["me", "foe"].forEach((side) => { if (side !== entered) setHp(side, st[side]); }); },
          st.kind === "attack" ? 260 : swap + 60);
    i += 1;
    animTimer = setTimeout(step, wait + swap);
  };
  sceneEl.onclick = null;                              // no skipping: every turn plays out whole, the same for everyone
  sceneEl.title = "";
  const urls = [s.me.sprite, s.foe.sprite, ...Object.values(before).map((m) => m && m.sprite),
                ...steps.map((st) => st.mon && st.mon.sprite)].filter(Boolean);
  const ready = preloadTurn(urls);
  animTimer = setTimeout(() => ready.then(() => { if (animSeen === key) step(); }), 0);
  return animDone;
}

// a move button's ⓘ: tapped (or the button hovered) it opens what the move does (its secondary effect, or the effect
// itself for a status move) in the battle's tooltip box; the tap never uses the move
const MTIPS = {};
function moveTipQ(key, m) {
  MTIPS[key] = m;
  return `<span class="mvq" data-mtipq="${esc(key)}" title="${esc(t("mvTipQ"))}">i</span>`;
}
function moveTipHtml(m) {
  const cat = { physical: "catPhys", special: "catSpec", status: "catStat" }[m.cls || m.class];
  const facts = [m.power ? `${t("mvPow")} <b>${m.power}${m.power_max ? `-${m.power_max}` : ""}</b>` : "",
    `${t("mvPrec")} <b>${m.acc ? `${m.acc}%` : "—"}</b>`, m.max_pp ? `PP <b>${m.pp}/${m.max_pp}</b>` : ""].filter(Boolean);
  return `<div class="tp-h"><b>${esc(m.name)}</b><span class="tp-ty"><span class="mty" style="background:${typeColor(m.type)}">${esc(m.type || "")}</span>
      ${cat ? `<span class="mcat c-${m.cls || m.class}">${t(cat)}</span>` : ""}</span></div>
    <div class="tp-stats" style="border-top:0;margin-top:0;padding-top:0">${facts.map((f) => `<span>${f}</span>`).join("")}</div>
    <div class="tp-desc">${m.desc ? esc(m.desc) : `<span class="dim">${t("mvNoFx")}</span>`}</div>`;
}
function bindMoveTips(root) {
  let box = document.getElementById("tip-pop");
  if (!box) { box = document.createElement("div"); box.id = "tip-pop"; box.className = "tip-pop hidden"; document.body.appendChild(box); }
  const show = (el, key) => {
    const m = MTIPS[key];
    if (!m || animBusy || el.closest(".waiting")) return;
    box.innerHTML = moveTipHtml(m); box.classList.remove("hidden"); box.dataset.for = `mv:${key}`;
    const r = el.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
    const left = Math.max(6, Math.min(window.innerWidth - w - 6, r.left + r.width / 2 - w / 2));
    Object.assign(box.style, { left: `${left}px`, top: `${r.top - h - 8 > 6 ? r.top - h - 8 : r.bottom + 8}px` });
  };
  const hide = () => box.classList.add("hidden");
  const hover = matchMedia("(hover: hover)").matches;
  root.querySelectorAll("[data-mtipq]").forEach((q) => {
    const btn = q.closest("button") || q, key = q.dataset.mtipq;
    q.onclick = (e) => {                                     // a tap on the ⓘ: the tip, never the move (a 2nd tap closes it)
      e.stopPropagation(); e.preventDefault();
      if (!hover && !box.classList.contains("hidden") && box.dataset.for === `mv:${key}`) hide(); else show(btn, key);
    };
    if (hover) { btn.onmouseenter = () => show(btn, key); btn.onmouseleave = hide; }
  });
  if (!bindMoveTips.once) { bindMoveTips.once = true; document.addEventListener("click", hide); window.addEventListener("scroll", hide, true); }
}

// a move button: its type as a badge, then the name, then how well it does against the foe on the field
const MULT_TEXT = { 0: "x0", 0.25: "x¼", 0.5: "x½", 2: "x2", 4: "x4" };
function moveHintHtml(c) {
  // Showdown's move button: the name big; type, category, power and PP under it; how well it does on the foe
  const m = c.move;
  let eff = "";
  if (m.immune) eff = `<span class="eff e0" title="${esc(m.immune === "type" ? t("effNone") : `${t("effBlocked")} ${m.immune}`)}">${m.immune === "type" ? "x0" : `🚫 ${esc(m.immune)}`}</span>`;
  else if (m.mult != null && m.mult !== 1) eff = `<span class="eff ${m.mult > 1 ? "eup" : "edown"}" title="${t(m.mult > 1 ? "effSuper" : "effWeak")}">${MULT_TEXT[m.mult] || `x${m.mult}`}</span>`;
  if (!m.name) return `<span class="mty" style="background:${typeColor(m.type)}">${esc(m.type)}</span><span class="mvl">${esc(c.label)}</span>${eff}`;
  const low = m.max_pp && m.pp <= m.max_pp / 4 ? (m.pp ? " low" : " none") : "";
  const cat = { physical: "catPhys", special: "catSpec", status: "catStat" }[m.cls];
  // the power counts STAB in (x1.5, Tera, Adaptability): a small "STAB" mark says so, the hover the listed power
  const stab = m.stab ? `<i class="mstab">STAB${m.stab !== 1.5 ? ` ×${m.stab}` : ""}</i>` : "";
  const why = [m.stab ? `STAB ×${m.stab}` : "", m.base ? `${t("mvBase")} ${m.base}` : ""].filter(Boolean).join(" · ");
  return `<span class="mvn">${esc(m.name)}</span>${eff}${moveTipQ(c.id, m)}
    <span class="mvi"><span class="mty" style="background:${typeColor(m.type)}">${esc(m.type)}</span>${cat ? `<span class="mcat c-${m.cls}">${t(cat)}</span>` : ""}
      ${m.power ? (m.power_max  // the foe's hidden Speed / ability / item: the range it could hit with
        ? `<span class="mpow var" title="${t("mvRange")}${why ? ` · ${why}` : ""}">${t("mvPow")} ${m.power}-${m.power_max}${stab}</span>`
        : `<span class="mpow${m.base && m.power !== m.base ? (m.power > m.base ? " up" : " down") : !m.base ? " var" : ""}"${why && (m.stab || m.power !== m.base) ? ` title="${why}"` : ""}>${t("mvPow")} ${m.power}${stab}</span>`) : ""}${m.acc ? `<span class="macc">${m.acc}%</span>` : ""}<span class="mpp${low}">PP ${m.pp}/${m.max_pp}</span></span>`;
}

function messageHtml(msg) {
  const e = msg.embed || {};
  const fields = (e.fields || []).map((f) => `<div class="efield"><div class="ename">${fmt(f.name)}</div>${fieldValue(f.value)}</div>`).join("");
  const rows = {};
  const sw = msg.scene ? msg.components.find((c) => c.switch) : null;   // how to switch: drawn as the party row instead
  const pv = msg.preview;                                                // a team preview: the lead menu is drawn as buttons
  // a battle drawn here (Showdown's): the moves, the Mega / Tera / Z toggles as small chips above them, and the other
  // actions (Catch, balls, Flee, Forfeit...) as compact buttons on the same row as the toggles
  const actions = [], gimmicks = [];
  for (const c of msg.components) {
    if ((msg.scene && c.switch) || (pv && c.id === pv.lead)) continue;
    if (msg.scene && c.gimmick) { gimmicks.push(c); continue; }
    if (msg.scene && c.type === "button" && !c.move && !/^Struggle|^Forcejeo/.test(c.label || "")) { actions.push(c); continue; }
    (rows[c.row ?? 9] = rows[c.row ?? 9] || []).push(c);
  }
  const gmk = gimmicks.length ? `<div class="gmk">${gimmicks.map((c) => `<button class="gmk-b${c.style === "primary" ? " on" : ""}" data-c="${esc(c.id)}" ${c.disabled ? "disabled" : ""}>
      <i class="gmk-x">${c.style === "primary" ? "✓" : ""}</i>${esc(String(c.label).replace(/:\s*(ON|SÍ|ACTIVADO)$/i, ""))}</button>`).join("")}</div>` : "";
  const act = actions.length ? `<div class="bact">${actions.map((c) => `<button class="btn ds-${c.style}" data-c="${esc(c.id)}" ${c.disabled ? "disabled" : ""}>${esc(c.label)}</button>`).join("")}</div>` : "";
  const comps = Object.keys(rows).sort().map((r) => `<div class="crow">${rows[r].map((c) => c.type === "button"
      ? `<button class="btn ds-${c.style}${c.move ? ` mvb${c.move.name ? " mv2" : ""}` : ""}" data-c="${esc(c.id)}" ${c.disabled ? "disabled" : ""}${c.move ? ` style="--mt:${typeColor(c.move.type)}"` : ""}>${c.move ? moveHintHtml(c) : esc(c.label)}</button>`
      : `<select data-s="${esc(c.id)}" ${c.disabled ? "disabled" : ""}><option value="">${esc(c.placeholder)}</option>${c.options.map((o) =>
          `<option value="${esc(o.value)}">${esc(o.label)}${o.description ? ` — ${esc(o.description)}` : ""}</option>`).join("")}</select>`).join("")}</div>`).join("");
  return `${msg.content ? `<div class="content">${fmt(msg.content)}</div>` : ""}
    ${e.author ? `<div class="eauthor">${fmt(e.author)}</div>` : ""}${e.title ? `<div class="etitle">${fmt(e.title)}</div>` : ""}
    ${e.description ? `<div class="edesc">${fmt(e.description)}</div>` : ""}
    ${msg.scene                         // a battle drawn here (Showdown style): the scene, then the moves and the full log
      ? `<div class="pbody"><div class="pleft">${sceneHtml(msg.scene)}<div class="comps">${gmk || act ? `<div class="bbar">${gmk}${act}</div>` : ""}${comps}${switchRowHtml(msg.scene, sw)}</div></div>
          <div class="pright">${battleLogHtml(msg.scene)}</div></div>`
      : pv                              // a team preview (Showdown's): both teams on the arena, your lead as buttons
      ? `<div class="pbody"><div class="pleft">${previewHtml(pv)}<div class="comps">${leadRowHtml(pv)}${comps}</div></div>
          <div class="pright">${fields}${e.footer ? `<div class="efoot">${fmt(e.footer)}</div>` : ""}</div></div>`
      : msg.image                       // a battle picture (team preview...): the picture, then the moves, then the log
      ? `<div class="pbody"><div class="pleft"><img class="scene" src="${msg.image}" alt=""></div>
          <div class="pright"><div class="comps">${comps}</div>${fields}${e.footer ? `<div class="efoot">${fmt(e.footer)}</div>` : ""}</div></div>`
      : `${fields}${e.footer ? `<div class="efoot">${fmt(e.footer)}</div>` : ""}<div class="comps">${comps}</div>`}`;
}

function bindPlay(root, msg) {
  bindTips(root);
  const send = async (component, values = []) => {
    root.querySelectorAll("button, select").forEach((el) => (el.disabled = true));
    const st = await api("/api/play/press", { method: "POST", headers: { "Content-Type": "application/json" },
                                              body: JSON.stringify({ message: msg.id, component, values }) });
    renderPlay(st);
  };
  root.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => send(b.dataset.c)));
  bindMoveTips(root);
  root.querySelectorAll("[data-sw]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); send("switch", [b.dataset.sw]); }));
  root.querySelectorAll("[data-lead]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); send(msg.preview.lead, [b.dataset.lead]); }));
  const redrawPv = () => {                                   // only the lead row changes (the rest of the screen stays)
    const tmp = document.createElement("div"); tmp.innerHTML = leadRowHtml(msg.preview);
    const old = root.querySelector(".comps > .swrow"), row = tmp.querySelector(".swrow");
    if (old && row) { old.replaceWith(row); bindPlay(root, msg); }
  };
  root.querySelectorAll("[data-ord]").forEach((b) => (b.onclick = (e) => {
    e.stopPropagation();
    const v = b.dataset.ord, k = PV_ORDER.list.indexOf(v);
    if (k >= 0) PV_ORDER.list.splice(k, 1); else PV_ORDER.list.push(v);
    redrawPv();
  }));
  const reset = root.querySelector("[data-ordreset]"), go = root.querySelector("[data-ordgo]");
  if (reset) reset.onclick = () => { PV_ORDER.list = []; redrawPv(); };
  if (go) go.onclick = () => send("order", [...PV_ORDER.list]);
  root.querySelectorAll("[data-s]").forEach((s) => (s.onchange = () => s.value && send(s.dataset.s, [s.value])));
}

let nextTimer = null, renderToken = 0, shownLoot = "";   // shownLoot: the exploring list on screen, swapped only once a turn has played (no spoilers)
const NEXT_DELAY = 0;                        // the pause between battles while exploring (after the last turn played): none, the next one comes at once
function cancelNext() { clearTimeout(nextTimer); nextTimer = null; }

// ---- battle music: Showdown's official tracks (music.py), looping while a battle is on screen ----
const music = (() => {
  const el = new Audio(); el.loop = true; el.preload = "auto";
  let vol = 0.35;
  try { vol = Number(localStorage.getItem("qm-music-vol") ?? 0.35); } catch (e) { /* storage blocked */ }
  el.volume = vol;
  let fade = null;
  const stop = () => {
    if (el.paused) return;
    clearInterval(fade);
    fade = setInterval(() => { el.volume = Math.max(0, el.volume - 0.05); if (el.volume <= 0.01) { clearInterval(fade); el.pause(); el.volume = vol; } }, 60);
  };
  const play = (src) => {
    if (!src || !(state.me && state.me.music) || !sfx.on) { stop(); return; }
    clearInterval(fade); el.volume = vol;
    if (!el.src.endsWith(src)) { el.src = src; el.currentTime = 0; }
    if (el.paused) el.play().catch(() => {});        // (a browser may wait for the first click)
  };
  return { play, stop, afterAnim: false, setVol: (v) => { vol = v; el.volume = v; try { localStorage.setItem("qm-music-vol", String(v)); } catch (e) { /* */ } },
           get vol() { return vol; } };
})();

// the eggs in the incubators (breeding.incubator_status): a line on Explore and a chip on the battle field, so a player
// knows how many more wins each egg needs
function incubLine(inc) {
  if (!inc || !inc.eggs || !inc.eggs.length) return "";
  const one = (e) => `<b>${esc(e.name)}</b> ${e.ready ? `✅ ${t("incubReady")}`
    : `${e.pct}% · ${e.wins === 1 ? t("incubWin1") : t("incubWins").replace("{0}", e.wins)}`}`;
  return `<div class="charm incub">🥚 ${t("incubLine")} ${inc.eggs.map(one).join(" · ")} <span class="dim">(${t("incubPer").replace("{0}", inc.per_win)})</span></div>`;
}
// the hunt's shiny chain on a hunted family's wild Pokemon (activity_scene._hunt_chain): fixed for the whole battle
function chainChip(c) {
  if (!c) return "";
  const n = Number(c.n).toLocaleString(state.lang);
  return `<span class="bchain${c.shiny ? " shiny" : ""}" title="${esc(t("chainTip"))}">✨ ${c.shiny ? esc(t("chainChipShiny").replace("{0}", n))
    : esc(t("chainChip").replace("{0}", n).replace("{1}", Number(c.odds).toLocaleString(state.lang)))}</span>`;
}
let LAST_INCUB;                                       // the eggs chip as last shown (playScene)
function incubChip(inc) {
  if (!inc || !inc.eggs || !inc.eggs.length) return "";
  const all = inc.eggs.every((e) => e.ready);
  const title = inc.eggs.map((e) => `${e.name}: ${e.ready ? t("incubReady") : t("incubWins").replace("{0}", e.wins)}`).join("\n");
  return `<span class="bincub${all ? " ready" : ""}" title="${esc(title)}">🥚 ${inc.eggs.map((e) => `${esc(e.name)} ${e.ready ? `✅ ${t("incubChipReady")}`
    : t("incubChipWins").replace("{0}", e.wins)}`).join(" · ")}</span>`;
}

function renderPlay(st) {
  if (animBusy && st && Date.now() - animStarted < ANIM_HOLD_MAX) { pendingPlay = st; return; }   // see animBusy
  aniScene(st && st.main && st.main.scene);
  animBusy = false; pendingPlay = null;
  cancelNext();
  const sc = st && st.main && st.main.scene;
  // the battle music: on while a battle is on; a battle that just ended stops it once its last turn has played out
  // (no spoilers), except while exploring (it goes on into the next battle, unless that one ended in a catch)
  const hunting = !!(st && (st.next || st.hunt));
  music.afterAnim = false;
  if (sc && !sc.over) music.play(sc.music);
  else if (sc && sc.over && sc.anim && sc.anim.steps && sc.anim.steps.length) music.afterAnim = !hunting;
  else if (!hunting) music.stop();
  const notes = st.notes && st.notes.length ? st.notes : null;     // toasts (mission progress...) wait for the turn too
  if (notes && !st.main) toast(notes);
  if (!["training", "versus"].includes(state.tab)) state.tab = "fight";      // battles show in the tab they were started from
  renderTabs();
  const keepScroll = state.playing ? window.scrollY : 0;      // a press redraws the screen: stay where the player was
  const banner = $("#vs-banner");
  if (banner && st.in_battle && !st.main.shared) banner.remove();      // already looking at the battle
  const wasPlaying = state.playing;
  state.playing = playSignature(st);
  const menu = () => (state.tab === "training" ? showTraining(true) : state.tab === "versus" ? showVersus(true)
    : state.tab === "raid" ? showRaid() : showFight(true));
  if (!st.main) {
    if (wasPlaying && st.hunt && !st.checked) {   // mid-loop: look once more before leaving the battle screen
      setTimeout(async () => { const again = await api("/api/play/state").catch(() => null);
                               if (again) renderPlay({ ...again, checked: true }); else menu(); }, 900);
      return;
    }
    menu(); return;
  }
  const done = !st.in_battle && !st.main.components.length;
  const foot = st.next
    ? `<div class="hunt next"><span>${t("nextOne")}</span><button class="btn" id="play-stop">${t("stop")}</button></div>`
    : done ? `<div class="row" id="play-back-row" style="margin-top:12px;visibility:hidden"><button class="btn primary" id="play-back">${t("back")}</button></div>`
    : st.hunt ? `<div class="hunt">${t("hunting")}</div>` : "";
  // exploring: everything found so far this session, rarest first
  const hc = st.hunt_count || {};
  const lootList = st.hunt && (hc.battled || (st.loot && st.loot.length)) ? `<div class="hunt-loot"><div class="m" style="font-size:14px">${t("huntLoot")}</div>
      <div class="row" style="gap:12px">${t("huntBattled")}: <b>${hc.battled || 0}</b> · ${t("huntLegends")}: <b>${hc.legends || 0}</b></div>
      ${(st.hunt_missions || []).map((m) => `<div class="row" style="gap:6px;font-size:13px">🎯 ${m.legend ? "⭐ " : ""}<b>${esc(m.name)}</b>
        <span class="dim">${m.progress}/${m.goal} · ${t(m.weekly ? "msWeeklyShort" : "msDailyShort")}</span></div>`).join("")}
      ${(st.loot || []).map((i) => `<div class="row" style="gap:6px"><span class="rar r-${i.tier}">${esc(i.tier_label)}</span>
        <span>${esc(i.name)}${i.qty > 1 ? ` <b>x${i.qty}</b>` : ""}</span></div>`).join("")}</div>` : "";
  const offer = st.main.trade_open ? `<div class="row" style="margin-top:10px"><button class="btn primary" id="vs-offer">${t("vsOffer")}</button></div>` : "";
  // the "looking for another one" bar and the exploring list (missions, loot) only change once the turn has played:
  // shown at once they'd give a catch away before the ball shakes
  const footSlot = st.next ? `<div id="play-foot" style="visibility:hidden">${foot}</div>` : foot;
  if (!st.hunt) shownLoot = "";
  const oldComps = $("#view .play .comps");
  const compsH = oldComps ? oldComps.offsetHeight : 0;   // the buttons' room before this turn (measured before redrawing)
  $("#view").innerHTML = `<div class="card play">${messageHtml(st.main)}${offer}${footSlot}<div id="play-loot">${st.hunt ? shownLoot : ""}</div></div>`;
  bindPlay($("#view"), st.main);
  const token = ++renderToken;
  const played = playScene($("#view"), st.main);
  // a battle that ends (a catch, a win) has no buttons: the log under them would jump up before the ball even shakes.
  // While the turn plays, the buttons keep their old room.
  const newComps = $("#view .play .comps");
  if (newComps && compsH && newComps.classList.contains("waiting") && newComps.offsetHeight < compsH) {
    newComps.style.minHeight = `${compsH}px`;
    played.then(() => { newComps.style.minHeight = ""; });
  }
  played.then(() => {
    if (notes) toast(notes);
    if (token !== renderToken) return;
    if ($("#play-foot")) $("#play-foot").style.visibility = "";
    shownLoot = lootList;
    if ($("#play-loot")) $("#play-loot").innerHTML = lootList;
  });
  if (keepScroll) window.scrollTo(0, keepScroll);
  if (st.main.trade_open) $("#vs-offer").onclick = offerPokemon;
  if (st.next) {
    const startNext = () => { if (token !== renderToken || nextTimer !== -1) return; nextTimer = setTimeout(async () => {             // stays set until the next battle is here: no refresh in between
      const next = await api("/api/play/next", { method: "POST" }).catch(() => null);
      nextTimer = null;
      if (next) renderPlay(next);
    }, NEXT_DELAY); };
    nextTimer = -1;                                  // set (waiting for the turn to finish playing)
    played.then(startNext);
    $("#play-stop").onclick = async () => { cancelNext(); renderPlay(await api("/api/play/stop", { method: "POST" })); };
  } else if (done) {                                  // only once the turn has played: it would give the ending away
    $("#play-back").onclick = menu;
    played.then(() => { if (token === renderToken && $("#play-back-row")) $("#play-back-row").style.visibility = ""; });
  }
  if (st.panel) {                                     // e.g. keep / release after a catch: once the ball has clicked shut
    const panel = st.panel;
    played.then(() => {
      if (token !== renderToken) return;
      openSheet(messageHtml(panel));
      bindPlay($("#sheet-card"), panel);
      $("#sheet-card .close").onclick = async () => { closeSheet(); renderPlay(await api("/api/play/close-panel", { method: "POST" })); };
    });
  } else closeSheet();
}

// ---------------------------------------------------------------------------------------------- developer panel
// Only a developer sees this tab, and the server checks every request again (activity_dev.py).
// The developer panel: forms grouped by what they do (give, events, test battles, server), each one running its dev
// command (activity_dev.py); the result opens in a panel. The player at the top is who the "give" / player commands
// act on (empty: yourself).
const DEVT = {
  es: { whoHint: "Lo que dice «al jugador» se aplica a este. Vacío = vos.", give: "Dar al jugador", giveDesc: "Monedas, Quintetos, objetos y Pokémon",
        coins: "Monedas", item: "Objeto", amount: "cant.", mon: "Pokémon", shiny: "Shiny", perfect: "IVs 31", monMore: "Más (opcional)",
        preset: "Regalo especial", level: "Nivel de un Pokémon", slot: "Espacio", elo: "Elo de ranked", giveBtn: "Dar", setBtn: "Poner",
        events: "Eventos", eventsDesc: "Jefe mundial, legendarios y raids", boss: "Jefe mundial", random: "Al azar", spawn: "Aparecer",
        remove: "Quitar", bossReset: "Reiniciar sus intentos al jefe", reset: "Reiniciar", raid: "Raid",
        stars: "Estrellas", auto: "Auto", raidOpen: "Abrir para todos", raidTest: "Probar sola", tests: "Combates de prueba",
        testsDesc: "No dan recompensas", wild: "Salvaje a medida", gym: "Líder de gimnasio", rematch: "Revancha", fight: "Pelear",
        server: "Servidor", serverDesc: "Estado, jugadores, combates, copias", status: "Estado", players: "Jugadores", battles: "Combates",
        apps: "Apps", abuse: "Abusos", official: "Discord oficial", officialDesc: "En qué canal se publica cada cosa", off: "— No publicar —",
        test: "Mensaje de prueba", save: "Guardar", saved: "Guardado", noServers: "El bot no está en ningún servidor donde pueda escribir.",
        annServer: "Servidor", annNoChannels: "El bot no puede escribir en ningún canal de este servidor (le faltan permisos).",
        annMissing: "¿No está tu servidor?", annInvite: "Invitar el bot", annNone: "Elegí al menos un canal.",
        annError: "No se pudieron cargar los servidores: reiniciá el bot con !reload", sent: "enviado", failed: "falló",
        k_market: "Ventas del mercado", k_request: "Peticiones del mercado", k_legend: "Capturas legendarias", k_shiny: "Capturas shiny",
        k_hatch: "Eclosiones shiny de suerte", k_champion: "Nuevos Campeones", k_title: "Títulos épicos / legendarios",
        k_boss: "Jefes mundiales", k_raid: "Incursiones nuevas",
        k_guilds: "Directorio de gremios (se actualiza solo)", k_leaders: "Rankings (en vivo)", k_calendar: "Calendario de eventos (en vivo)",
        k_ticket: "Tickets de jugadores", k_updates: "Novedades del juego (changelog: lo nuevo sale tras un reload)", k_chat_en: "Chat del juego, sala en inglés (en ambos sentidos)", gcSec: "Canales de gremios", gcCat: "Categoría", gcAuto: "— Buscarla por nombre —", gcUsing: "Categoría {c} · {n} canales (cada uno lo ven solo los verificados de su gremio; el chat va en ambos sentidos)", gcNone: "Sin categoría: no se crean canales de gremio.", k_chat_es: "Chat del juego, sala en español (en ambos sentidos)", vfSec: "Verificación", vfNone: "Sin configurar en este servidor.", vfSetup: "Configurar verificación", vfRedo: "Rehacer permisos", vfList: "Verificados", vfOn: "Rol @{r} · canal #{c} · {n} verificados", vfOther: "Configurada en otro servidor.", vfMissing: "Al bot le faltan permisos:", vfReinvite: "Darle permisos", vfSure: "Esto crea el rol Verificado y el canal de verificación, y en cada canal le niega Ver canal a @everyone y se lo permite a Verificado (los canales ya cerrados a @everyone y los demás roles no se tocan). ¿Seguir?", vfDoneSetup: "Verificación lista", vfChan: "Canal de verificación", vfNew: "— Crear uno nuevo —", vfHidden: "{n} canales: @everyone no los ve, Verificado sí.", vfPrivate: "Ya estaban cerrados a @everyone (privados, sin tocar):", vfFailed: "No se pudieron cambiar:", vfErr_perms: "Al bot le faltan permisos", vfErr_own_view: "El rol del bot no tiene Ver canales: perdería la vista del servidor", vfErr_guild: "El bot no está en ese servidor", vfErr_discord: "Discord rechazó un cambio", vfEmpty: "Nadie verificado todavía.", vfUnlink: "Quitar", find: "Página o nombre", cancel: "Cancelar combate #", cancelBtn: "Cancelar", reload: "Recargar el bot",
        force: "Forzar", rankReset: "Borrar todo el ranked", wipe: "Borrar", sure: "¿Seguro?", fill: "Completá los datos primero." },
  en: { whoHint: "Whatever says “to the player” goes to this one. Empty = you.", give: "Give to the player", giveDesc: "Coins, Quintetos, items and Pokémon",
        coins: "Coins", item: "Item", amount: "qty", mon: "Pokémon", shiny: "Shiny", perfect: "31 IVs", monMore: "More (optional)",
        preset: "Special gift", level: "A Pokémon's level", slot: "Slot", elo: "Ranked Elo", giveBtn: "Give", setBtn: "Set",
        events: "Events", eventsDesc: "World boss, legendaries and raids", boss: "World boss", random: "Random", spawn: "Spawn",
        remove: "Remove", bossReset: "Reset their boss attempts", reset: "Reset", raid: "Raid",
        stars: "Stars", auto: "Auto", raidOpen: "Open for everyone", raidTest: "Test alone", tests: "Test battles",
        testsDesc: "No rewards", wild: "Custom wild one", gym: "Gym leader", rematch: "Rematch", fight: "Fight",
        server: "Server", serverDesc: "Status, players, battles, backups", status: "Status", players: "Players", battles: "Battles",
        apps: "Apps", abuse: "Abuse log", official: "Official Discord", officialDesc: "Which channel gets each kind of post", off: "— Don't post —",
        test: "Test post", save: "Save", saved: "Saved", noServers: "The bot isn't in any server where it can write.",
        annServer: "Server", annNoChannels: "The bot can't write in any channel of this server (missing permissions).",
        annMissing: "Server not listed?", annInvite: "Invite the bot", annNone: "Pick at least one channel.",
        annError: "Couldn't load the servers: restart the bot with !reload", sent: "sent", failed: "failed",
        k_market: "Market listings", k_request: "Market requests", k_legend: "Legendary catches", k_shiny: "Shiny catches",
        k_hatch: "Lucky shiny hatches", k_champion: "New Champions", k_title: "Epic / legendary titles",
        k_boss: "World bosses", k_raid: "New raids",
        k_guilds: "Guild directory (kept up to date)", k_leaders: "Leaderboards (live)", k_calendar: "Event calendar (live)",
        k_ticket: "Players' tickets", k_updates: "Game updates (changelog: new entries go out after a reload)", k_chat_en: "Game chat, English room (both ways)", gcSec: "Guild channels", gcCat: "Category", gcAuto: "— Find it by name —", gcUsing: "Category {c} · {n} channels (each one seen only by its guild's verified members; chat goes both ways)", gcNone: "No category: no guild channels are made.", k_chat_es: "Game chat, Spanish room (both ways)", vfSec: "Verification", vfNone: "Not set up in this server.", vfSetup: "Set up verification", vfRedo: "Redo permissions", vfList: "Verified", vfOn: "Role @{r} · channel #{c} · {n} verified", vfOther: "Set up in another server.", vfMissing: "The bot lacks permissions:", vfReinvite: "Grant them", vfSure: "This creates the Verified role and the verification channel, and in every channel denies View Channel to @everyone and allows it for Verified (channels already closed to @everyone and other roles are left alone). Go on?", vfDoneSetup: "Verification ready", vfChan: "Verification channel", vfNew: "— Create a new one —", vfHidden: "{n} channels: hidden from @everyone, open to Verified.", vfPrivate: "Already closed to @everyone (private, left alone):", vfFailed: "Couldn't change:", vfErr_perms: "The bot lacks permissions", vfErr_own_view: "The bot's role lacks View Channels: it would lose sight of the server", vfErr_guild: "The bot isn't in that server", vfErr_discord: "Discord refused a change", vfEmpty: "Nobody verified yet.", vfUnlink: "Remove", find: "Page or name", cancel: "Cancel battle #", cancelBtn: "Cancel", reload: "Reload the bot",
        force: "Force", rankReset: "Wipe all of ranked", wipe: "Wipe", sure: "Sure?", fill: "Fill in the fields first." },
};
const dt = (k) => (DEVT[state.lang] || DEVT.es)[k] || k;

async function showDev() {
  if (!state.me || !state.me.dev) { go("profile"); return; }
  const d = await api("/api/dev");
  const inp = (id, ph, cls = "") => `<input id="${id}" class="${cls}" placeholder="${esc(ph)}" autocomplete="off" autocapitalize="off" spellcheck="false">`;
  const num = (id, ph, cls = "n") => `<input id="${id}" class="${cls}" type="number" inputmode="numeric" placeholder="${esc(ph)}">`;
  const tog = (id, label) => `<label class="dv-tog"><input type="checkbox" id="${id}">${label}</label>`;
  const btn = (id, label, cls = "") => `<button class="btn small ${cls}" id="${id}">${label}</button>`;
  const sel = (id, opts) => `<select id="${id}">${opts.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}</select>`;
  const line = (label, inner) => `<div class="dv-line"><span class="dv-l">${label}</span><div class="dv-in">${inner}</div></div>`;
  const group = (icon, title, desc, body, open = false) =>
    `<details class="card set dv" ${open ? "open" : ""}><summary>${icon} ${title}<small>${desc}</small></summary>${body}</details>`;
  $("#view").innerHTML = `
    <div class="card dv-who"><div class="m">👤 ${t("devPlayer")}</div>
      <input id="dv-player" list="dv-names" placeholder="${esc(t("devPlayerHint"))}" autocomplete="off">
      <datalist id="dv-names">${(d.trainers || []).map((n) => `<option value="${esc(n)}">`).join("")}</datalist>
      <div class="dim" style="font-size:12px;margin-top:6px">${dt("whoHint")}</div></div>
    ${group("🎁", dt("give"), dt("giveDesc"), `
      ${line(`💰 ${dt("coins")}`, num("dv-coins", "1000", "w") + btn("dv-coins-go", dt("giveBtn"), "primary"))}
      ${line("✨ Quintetos", num("dv-qt", "100", "w") + btn("dv-qt-go", dt("giveBtn"), "primary"))}
      ${line("🎟️ Pass mission", sel("dv-mission", [["raid_fought", "raid"], ["boss_fought", "boss"], ["trainer_fought", "trainer_win"], ["catch", "catch"], ["wild_win", "wild_win"], ["daily", "daily"]]) + num("dv-mission-n", "1") + btn("dv-mission-go", dt("giveBtn"), "primary"))}
      ${line(`🎒 ${dt("item")}`, inp("dv-item", "rare-candy", "grow") + num("dv-item-n", dt("amount")) + btn("dv-item-go", dt("giveBtn"), "primary"))}
      ${line(`🐾 ${dt("mon")}`, inp("dv-mon", "garchomp", "grow") + num("dv-mon-lvl", "50") + tog("dv-mon-shiny", dt("shiny")) +
        tog("dv-mon-iv", dt("perfect")) + inp("dv-mon-more", `${dt("monMore")}: jolly choice-scarf ability:rough-skin tera:fire earthquake…`, "full") +
        btn("dv-mon-go", dt("giveBtn"), "primary"))}
      ${(d.presets || []).length ? line(`🎀 ${dt("preset")}`, sel("dv-preset", d.presets.map((k) => [k, k])) + btn("dv-preset-go", dt("giveBtn"), "primary")) : ""}
      ${line(`📈 ${dt("level")}`, sel("dv-slot", [1, 2, 3, 4, 5, 6].map((n) => [n, `${dt("slot")} ${n}`])) + num("dv-lvl", "100") + btn("dv-lvl-go", dt("setBtn")))}
      ${line(`🏆 ${dt("elo")}`, num("dv-elo", "1500", "w") + btn("dv-elo-go", dt("setBtn")))}`, true)}
    ${group("🌍", dt("events"), dt("eventsDesc"), `
      ${line(`👹 ${dt("boss")}`, sel("dv-boss", [["", dt("random")], ...(d.bosses || []).map((b) => [b.key, b.name])]) +
        btn("dv-boss-go", dt("spawn"), "primary") + btn("dv-boss-end", dt("remove")))}
      ${line(`🔁 ${dt("bossReset")}`, btn("dv-boss-reset", dt("reset")))}
      ${line(`🛡️ ${dt("raid")}`, sel("dv-stars", [["", `${dt("stars")}: ${dt("auto")}`], ...[1, 2, 3, 4, 5].map((n) => [n, "★".repeat(n)])]) +
        btn("dv-raid-test", dt("raidTest")) + btn("dv-raid-open", dt("raidOpen"), "ds-danger"))}`)}
    ${group("⚔️", dt("tests"), dt("testsDesc"), `
      ${line(`🌿 ${dt("wild")}`, inp("dev-bmon", "pikachu", "grow") + num("dev-blvl", "50") + btn("dev-battle", dt("fight"), "primary"))}
      ${line(`🏟️ ${dt("gym")}`, inp("dev-gym", "brock, misty…", "grow") + tog("dev-gym-rematch", dt("rematch")) + btn("dev-testgym", dt("fight"), "primary"))}`)}
    ${group("📣", dt("official"), dt("officialDesc"), `<div id="dv-ann">…</div>`)}
    ${group("🛠️", dt("server"), dt("serverDesc"), `
      <div class="dv-btns">${[["status", "📊", "status"], ["battles", "⚔️", "battles"], ["appcheck", "📱", "apps"], ["abuselog", "🚩", "abuse"]]
        .map(([k, ic, l]) => `<button class="btn" data-dv="${k}">${ic} ${dt(l)}</button>`).join("")}</div>
      ${line(`👥 ${dt("players")}`, inp("dv-find", dt("find"), "grow") + btn("dv-players", dt("players"), "primary"))}
      ${line(`✋ ${dt("cancel")}`, num("dv-cancel", "1") + btn("dv-cancel-go", dt("cancelBtn"), "ds-danger"))}
      ${line(`💾 ${t("devBackup")}`, btn("dev-backup", t("devBackupGo"), "primary"))}
      ${line(`🔄 ${dt("reload")}`, btn("dv-reload", dt("reload").split(" ")[0]) + btn("dv-reload-force", dt("force"), "ds-danger"))}
      ${line(`🧹 ${dt("rankReset")}`, btn("dv-rankreset", dt("wipe"), "ds-danger"))}`)}`;
  const val = (id) => (($(`#${id}`) || {}).value || "").trim();
  const result = (title, lines) => openSheet(`<h2 style="margin-top:0">${esc(title)}</h2><pre class="log dv-out">${lines.map(fmt).join("\n\n")}</pre>`);
  // one dev command: its arguments as typed in Discord; the player at the top for the commands that take one
  const run = async (key, args = "", { confirm = false, need = [] } = {}) => {
    if (need.some((x) => !x)) return toast([dt("fill")]);
    if (confirm && !(await askConfirm(`${dt("sure")} ${key}`))) return;
    const res = await api("/api/dev", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: key, args, player: val("dv-player") }) }).catch(() => null);
    result(key, res ? res.messages || [] : ["Error"]);
    state.me = await api("/api/me").catch(() => state.me);
    renderTop();
  };
  const on = (id, fn) => { const el = $(`#${id}`); if (el) el.onclick = fn; };
  on("dv-coins-go", () => run("devcoins", val("dv-coins"), { need: [val("dv-coins")] }));
  on("dv-qt-go", () => run("devquintetos", val("dv-qt"), { need: [val("dv-qt")] }));
  on("dv-mission-go", () => run("devmission", `${val("dv-mission")} ${val("dv-mission-n") || 1}`));
  on("dv-item-go", () => run("devitem", `${val("dv-item").toLowerCase().replace(/\s+/g, "-")} ${val("dv-item-n")}`, { need: [val("dv-item")] }));
  on("dv-mon-go", () => run("devmon", [val("dv-mon").toLowerCase().replace(/\s+/g, "-"), val("dv-mon-lvl"), $("#dv-mon-shiny").checked ? "shiny" : "",
    $("#dv-mon-iv").checked ? "ivs:31" : "", val("dv-mon-more")].filter(Boolean).join(" "), { need: [val("dv-mon")] }));
  on("dv-preset-go", () => run("give", val("dv-preset")));
  on("dv-lvl-go", () => run("devlevel", `${val("dv-slot")} ${val("dv-lvl")}`, { need: [val("dv-lvl")] }));
  on("dv-elo-go", () => run("devrank", val("dv-elo"), { need: [val("dv-elo")] }));
  on("dv-boss-go", () => run("spawnboss", val("dv-boss")));
  on("dv-boss-end", () => run("spawnboss", "end", { confirm: true }));
  on("dv-boss-reset", () => run("resetboss"));
  on("dv-raid-test", () => run("testraid", val("dv-stars")));
  on("dv-raid-open", () => run("spawnraid", val("dv-stars"), { confirm: true }));
  document.querySelectorAll("[data-dv]").forEach((b) => (b.onclick = () => run(b.dataset.dv)));
  on("dv-players", () => run("players", val("dv-find")));
  on("dv-cancel-go", () => run("battles", `cancel ${val("dv-cancel")}`, { confirm: true, need: [val("dv-cancel")] }));
  on("dv-reload", () => run("reload", "", { confirm: true }));
  on("dv-reload-force", () => run("reload", "force", { confirm: true }));
  on("dv-rankreset", () => run("rankreset", "", { confirm: true }));
  on("dev-backup", async () => {
    const b = $("#dev-backup"); b.disabled = true;
    try {
      const r = await api("/api/dev/backup", { method: "POST" });
      if (!r.url) throw new Error(r.error || "error");
      openSheet(`<h2 style="margin-top:0">${esc(t("devBackupReady"))}</h2><div class="muted">${esc(r.size)} · ${r.trainers} · ${r.pokemon}</div>
        <pre class="log dv-out"><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.url)}</a></pre>`);
      openLink(r.url);
    } catch (e) { toast([t("devBackupFail")]); }
    b.disabled = false;
  });
  // its verification part (verify.py): set it up in the picked server, the permissions the bot lacks, who is verified
  const verifyHtml = (v, guild) => {
    const missing = (v.missing || {})[guild.id] || [];
    const set = v.set && v.set.guild === guild.id;
    const info = set ? dt("vfOn").replace("{r}", v.set.role || "?").replace("{c}", v.set.channel || "?").replace("{n}", v.count || 0)
      : v.set ? dt("vfOther") : dt("vfNone");
    return `<div class="sect" style="margin-top:12px"><h3>🔐 ${esc(dt("vfSec"))}</h3></div><div class="dim">${esc(info)}</div>
      ${missing.length ? `<div class="dim" style="margin-top:6px">⚠️ ${esc(dt("vfMissing"))} ${esc(missing.join(", "))} ${btn("dv-vf-invite", esc(dt("vfReinvite")))}</div>` : ""}
      ${line(`# ${esc(dt("vfChan"))}`, sel("dv-vf-chan", [["", dt("vfNew")], ...guild.channels.map((c) => [c.id, `${c.category ? c.category + " › " : ""}#${c.name}`])]))}
      <div class="dv-btns">${btn("dv-vf-setup", dt(set ? "vfRedo" : "vfSetup"), set ? "" : "primary")}${v.count ? btn("dv-vf-list", dt("vfList")) : ""}</div>`;
  };
  // one private channel per guild (guild_channels.py): the category they go in (found by name unless picked)
  const guildChanHtml = (g, guild) => {
    const cats = (g.categories || {})[guild.id] || [];
    const using = g.using ? dt("gcUsing").replace("{c}", g.using.name).replace("{n}", g.count || 0) : dt("gcNone");
    return `<div class="sect" style="margin-top:12px"><h3>🏰 ${esc(dt("gcSec"))}</h3></div><div class="dim">${esc(using)}</div>
      ${line(esc(dt("gcCat")), sel("dv-gc-cat", [["", dt("gcAuto")], ["off", dt("off")], ...cats.map((c) => [c.id, c.name])]))}`;
  };
  // the official Discord (announce.py): pick the server first, then a channel of that server per kind of post
  const annDraw = (a, note = "", guildId = null) => {
    const box = $("#dv-ann");
    if (!box) return;
    const servers = a.servers || [];
    const invite = a.invite ? `<div class="dim" style="margin-top:6px">${esc(dt("annMissing"))} ${btn("dv-ann-invite", esc(dt("annInvite")))}</div>` : "";
    if (!servers.length) {
      box.innerHTML = `<div class="dim">${esc(dt("noServers"))}</div>${invite}`;
      on("dv-ann-invite", () => openLink(a.invite));
      return;
    }
    const routed = Object.values(a.routes || {});
    const gid = guildId || (servers.find((g) => g.channels.some((c) => routed.includes(c.id))) || servers[0]).id;
    const guild = servers.find((g) => g.id === gid) || servers[0];
    const opts = [["", dt("off")], ...guild.channels.map((c) => [c.id, `${c.category ? c.category + " › " : ""}#${c.name}`])];
    box.innerHTML = line(`🏠 ${esc(dt("annServer"))}`, sel("dv-ann-guild", servers.map((g) => [g.id, g.name]))) +
      (guild.channels.length ? "" : `<div class="dim">${esc(dt("annNoChannels"))}</div>`) +
      (a.kinds || []).map((k) => line(esc(dt(`k_${k.key}`)), sel(`dv-ann-${k.key}`, opts))).join("") +
      guildChanHtml(a.guild_channels || {}, guild) +
      `<div class="dv-btns">${btn("dv-ann-save", dt("save"), "primary")}${btn("dv-ann-test", dt("test"))}</div>` +
      (note ? `<div class="dim" style="margin-top:6px">${note}</div>` : "") + invite + verifyHtml(a.verify || {}, guild);
    $("#dv-ann-guild").value = guild.id;
    $("#dv-ann-guild").onchange = (e) => annDraw(a, "", e.target.value);
    on("dv-ann-invite", () => openLink(a.invite));
    on("dv-vf-invite", () => openLink(a.invite));
    if ($("#dv-vf-chan")) {
      const v = a.verify || {}, ids2 = new Set(guild.channels.map((c) => c.id));
      const want = (v.set && v.set.guild === guild.id && v.set.channel_id) || (v.found || {})[guild.id] || "";
      $("#dv-vf-chan").value = ids2.has(want) ? want : "";
    }
    on("dv-vf-setup", async () => {
      if (!(await askConfirm(dt("vfSure")))) return;
      const b = $("#dv-vf-setup"); if (b) b.disabled = true;
      const r = await post({ verify_setup: guild.id, verify_channel: val("dv-vf-chan") });
      if (!r) return annDraw(a, "", guild.id);
      const s = r.setup || {};
      annDraw(r, "", guild.id);
      if (!s.ok) return toast([`${dt("vfErr_" + s.error) || s.error}${s.missing ? ": " + s.missing.join(", ") : ""}${s.detail ? " (" + s.detail + ")" : ""}`]);
      openSheet(`<h2 style="margin-top:0">✅ ${esc(dt("vfDoneSetup"))}</h2><div>@${esc(s.role)} · #${esc(s.channel)}</div>
        <div class="dim" style="margin-top:8px">${esc(dt("vfHidden").replace("{n}", (s.hidden || []).length))}</div>
        ${s.private && s.private.length ? `<div class="dim" style="margin-top:8px">${esc(dt("vfPrivate"))} ${s.private.map((n) => "#" + esc(n)).join(", ")}</div>` : ""}
        ${s.failed && s.failed.length ? `<div class="dim" style="margin-top:8px">⚠️ ${esc(dt("vfFailed"))} ${s.failed.map((n) => "#" + esc(n)).join(", ")}</div>` : ""}`);
    });
    on("dv-vf-list", async () => {
      const draw = (rows) => openSheet(`<h2 style="margin-top:0">${esc(dt("vfList"))} (${rows.length})</h2>
        <div class="dim" style="font-size:13px;margin-bottom:6px"><input id="vf-q" placeholder="${esc(dt("find"))}" style="width:100%"></div>
        <div id="vf-rows">${rows.length ? rows.map((l) => `<div class="srow" data-vfq="${esc(((l.trainer || "") + " " + (l.discord_name || "") + " " + l.discord_id + " " + l.user_id).toLowerCase())}">
          <span class="grow"><b>${esc(l.trainer || "?")}</b> <small class="dim">#${esc(l.user_id)}</small><small>${esc(l.discord_name || "")} · ${esc(l.discord_id)} · ${new Date(l.at * 1000).toLocaleDateString()}</small></span>
          <button class="btn small ds-danger" data-vfout="${esc(l.discord_id)}">${esc(dt("vfUnlink"))}</button></div>`).join("") : `<div class="dim">${esc(dt("vfEmpty"))}</div>`}</div>`);
      const bind = () => {
        const q = $("#vf-q");
        if (q) q.oninput = () => document.querySelectorAll("[data-vfq]").forEach((r) => (r.style.display = r.dataset.vfq.includes(q.value.trim().toLowerCase()) ? "" : "none"));
        document.querySelectorAll("[data-vfout]").forEach((b) => (b.onclick = async () => {
          if (!(await askConfirm(`${dt("sure")} ${dt("vfUnlink")}`))) return;
          const r = await post({ unverify: b.dataset.vfout });
          if (r) { draw(r.links || []); bind(); a.verify = r.verify; }
        }));
      };
      const r = await api("/api/dev/announce?links=1").catch(() => null);
      draw((r && r.links) || []); bind();
    });
    const ids = new Set(guild.channels.map((c) => c.id));
    (a.kinds || []).forEach((k) => { const el = $(`#dv-ann-${k.key}`); const cur = (a.routes || {})[k.key]; if (el) el.value = ids.has(cur) ? cur : ""; });
    const post = (body) => api("/api/dev/announce", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .catch((e) => { toast([`${dt("annError")} (${e.message})`]); return null; });
    const picked = () => Object.fromEntries((a.kinds || []).map((k) => [k.key, val(`dv-ann-${k.key}`)]));
    if ($("#dv-gc-cat")) $("#dv-gc-cat").value = (a.guild_channels || {}).picked || "";
    on("dv-ann-save", async () => { const r = await post({ routes: picked(), ...($("#dv-gc-cat") ? { guild_category: val("dv-gc-cat") } : {}) }); if (r) { annDraw(r, esc(dt("saved")), guild.id); toast([dt("saved")]); } });
    on("dv-ann-test", async () => {
      const r = await post({ routes: picked(), test: true });
      if (!r) return;
      const names = Object.fromEntries(guild.channels.map((c) => [c.id, `#${c.name}`]));
      const tested = Object.entries(r.tested || {});
      annDraw(r, tested.length ? tested.map(([id, ok]) => `${esc(names[id] || id)}: ${ok ? "✅ " + esc(dt("sent")) : "❌ " + esc(dt("failed"))}`).join(" · ")
        : esc(dt("annNone")), guild.id);
    });
  };
  api("/api/dev/announce").then((a) => annDraw(a)).catch((e) => {
    const box = $("#dv-ann");
    if (box) box.innerHTML = `<div class="dim">${esc(dt("annError"))} (${esc(e.message)})</div>`;
  });
  const startTest = async (command, args) => {
    const st2 = await api("/api/play/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ command, args }) });
    if (st2.main) { state.tab = "fight"; renderPlay(st2); } else result(command, st2.notes || []);
  };
  on("dev-battle", () => val("dev-bmon") ? startTest("devbattle", { pokemon: val("dev-bmon"), level: val("dev-blvl") }) : toast([dt("fill")]));
  on("dev-testgym", () => startTest("testgym", { leader: val("dev-gym"), mode: $("#dev-gym-rematch").checked ? "rematch" : "" }));
}

// ---------------------------------------------------------------------------------------------- shell
// ---- chat (chat.py): private chats with friends, and the battle / raid you're in. A floating button shows the unread
// lines (the lobby ping brings the counts); the panel polls its room while open. Free text only: the quick-message
// buttons are gone (older quick lines still show, `qc_` strings).
const CHAT = { open: false, room: null, last: 0, lines: [], gone: false, title: "", timer: null,
               summary: null, peekTimer: null, friendsSig: "" };
const MUTE_KEY = "qm_chat_muted";
function chatMuted() { try { return new Set(JSON.parse(localStorage.getItem(MUTE_KEY) || "[]")); } catch { return new Set(); } }
function setChatMuted(set) { try { localStorage.setItem(MUTE_KEY, JSON.stringify([...set])); } catch { /* private window */ } }
const chatText = (m) => (m.quick ? t(`qc_${m.quick}`).replace("{0}", m.text || "?")
  : String(m.text || "").replace(/\{m(\d)\}/g, (all, n) => (m.mons || [])[+n] ? `[${m.mons[+n].name}]` : all));
const chatUnread = (room) => {
  const s = CHAT.summary;
  if (!s) return 0;
  if (room.startsWith("f:")) return s.friends[room.slice(2)] || 0;
  const r = s.rooms.find((x) => x.room === room);
  return r ? r.unread : 0;
};

function chatButton() {
  let b = $("#chat-btn");
  if (!b) {
    b = document.createElement("button");
    b.id = "chat-btn"; b.className = "chat-btn"; b.title = t("chat"); b.setAttribute("aria-label", t("chat"));
    b.innerHTML = `<span class="chat-ar">‹</span><span class="chat-n hidden"></span><span class="chat-g hidden"></span>`;
    b.onclick = () => (CHAT.open ? closeChat() : openChat());
    document.body.appendChild(b);
  }
  const s = CHAT.summary, n = s ? s.unread : 0, badge = b.querySelector(".chat-n");
  badge.textContent = n > 99 ? "99+" : String(n);
  badge.classList.toggle("hidden", !n || CHAT.open);
  b.querySelector(".chat-g").classList.toggle("hidden", !(s && s.global) || CHAT.open || !!n);   // new global lines: a dot
  b.querySelector(".chat-ar").textContent = CHAT.open ? "›" : "‹";
  b.classList.toggle("live", !!(s && s.rooms.some((r) => r.room !== "guild")));          // a battle or raid to talk in
  b.classList.toggle("unread", !!n);
  b.classList.toggle("on", CHAT.open);
}

function onChatSummary(s) {
  // every lobby ping: the counts for the button, the room chips, a peek at a new battle / raid line, the friends' dots
  if (!s) return;
  const before = CHAT.summary;
  CHAT.summary = s;
  chatButton();
  if (CHAT.open) renderChatRooms();
  else peekChat(s, before);
  const sig = JSON.stringify(s.friends);
  if (sig !== CHAT.friendsSig) { CHAT.friendsSig = sig; if (state.tab === "friends" && $("#vs-friends")) renderFriends(); }
}

async function peekChat(s, before) {
  // a new line in your battle or raid while the panel is closed: a little bubble over the button
  const room = s.rooms.find((r) => r.unread && r.unread !== ((before && before.rooms.find((x) => x.room === r.room)) || {}).unread);
  if (!room) return;
  const r = await api(`/api/chat?room=${room.room}&after=0`).catch(() => null);
  const muted = chatMuted();
  const m = r && (r.messages || []).filter((x) => !x.me && !muted.has(x.sid)).pop();
  if (!m || CHAT.open) return;
  CHAT.summary.unread = Math.max(0, CHAT.summary.unread - room.unread); room.unread = 0;
  chatButton();
  let el = $("#chat-peek");
  if (!el) { el = document.createElement("button"); el.id = "chat-peek"; el.className = "chat-peek"; document.body.appendChild(el); }
  el.innerHTML = `<b>${esc(m.name)}</b> ${esc(chatText(m))}`;
  el.onclick = () => { el.remove(); openChat(room.room); };
  clearTimeout(CHAT.peekTimer);
  CHAT.peekTimer = setTimeout(() => el.remove(), 5000);
}

function openChat(room = null) {
  const s = CHAT.summary || { rooms: [], friends: {} };
  if (!room) {
    const fr = Object.keys(s.friends).find((id) => s.friends[id]);
    room = (s.rooms.find((r) => r.unread) || {}).room || (fr ? `f:${fr}` : null) || (s.rooms.find((r) => r.room !== "guild") || {}).room || "global";
  }
  const p = $("#chat-peek"); if (p) p.remove();
  let el = $("#chat");
  if (!el) {
    // the panel: a title row, the room tabs, a line about the room (EN / ES, a friend's name), the lines, the box
    el = document.createElement("div");
    el.id = "chat"; el.className = "chat"; el.setAttribute("role", "dialog"); el.setAttribute("aria-label", t("chat"));
    el.innerHTML = `<div class="chat-head"><div class="chat-tabs" id="chat-rooms" role="tablist"></div>
        <button class="chat-x" aria-label="✕" title="✕">✕</button></div>
      <div class="chat-bar" id="chat-bar"></div>
      <div class="chat-body" id="chat-body"></div>
      <button class="chat-jump hidden" id="chat-jump">↓ ${t("chatNew")}</button>
      <div class="chat-foot" id="chat-foot"></div>`;
    el.querySelector(".chat-x").onclick = closeChat;
    const body = el.querySelector("#chat-body");
    // pinned to the newest line: it stays there while lines arrive, pictures load or the box / keyboard changes the
    // height; scrolling up unpins it (a "new messages" button then brings it back)
    body.addEventListener("scroll", () => {
      CHAT.stick = body.scrollHeight - body.scrollTop - body.clientHeight < 48;
      if (CHAT.stick) $("#chat-jump").classList.add("hidden");
    }, { passive: true });
    el.querySelector("#chat-jump").onclick = () => chatToEnd(true);
    if (window.ResizeObserver) {
      CHAT.ro = new ResizeObserver(() => { if (CHAT.stick) chatToEnd(); });
      CHAT.ro.observe(body);
    }
    document.body.appendChild(el);
  }
  CHAT.open = true;
  chatButton();
  chatRoom(room);
}

function chatToEnd(smooth = false) {
  const body = $("#chat-body");
  if (!body) return;
  CHAT.stick = true;
  $("#chat-jump").classList.add("hidden");
  body.scrollTo({ top: body.scrollHeight, behavior: smooth ? "smooth" : "auto" });
}

function closeChat() {
  CHAT.open = false;
  clearInterval(CHAT.timer);
  if (CHAT.ro) { CHAT.ro.disconnect(); CHAT.ro = null; }
  const el = $("#chat"); if (el) el.remove();
  chatButton();
}

function renderChatRooms() {
  // tabs: Global, the guild, the battle / raid you're in, Friends (a friend's chat sits under Friends)
  const el = $("#chat-rooms");
  if (!el) return;
  const s = CHAT.summary || { rooms: [] };
  const dot = (n) => (n ? `<span class="chat-dot">${n > 99 ? "99+" : n}</span>` : "");
  const tab = (key, icon, label, n, on) => `<button class="chat-tab ${on ? "on" : ""}" role="tab" aria-selected="${on}" data-croom="${key}">
      <span class="ct-i">${icon}</span><span class="ct-l">${label}</span>${dot(on ? 0 : n)}</button>`;
  const friendRoom = (CHAT.room || "").startsWith("f:");
  const friendsUnread = Object.entries(s.friends || {}).reduce((a, [id, n]) => a + (CHAT.room === `f:${id}` ? 0 : n), 0);
  const rooms = [...s.rooms].sort((a, b) => (a.room === "guild") - (b.room === "guild"));      // a live battle / raid first
  el.innerHTML = [tab("global", "🌍", t("chatGlobal"), s.global || 0, CHAT.room === "global"),
    ...rooms.map((r) => r.room === "raid" ? tab("raid", "🛡", t("chatRaid"), r.unread, CHAT.room === r.room)
      : r.room === "guild" ? tab("guild", "🏰", t("chatGuild"), r.unread, CHAT.room === r.room)
      : tab(r.room, "⚔", t("chatBattle"), r.unread, CHAT.room === r.room)),
    tab("list", "👥", t("chatFriends"), friendsUnread, CHAT.room === "list" || friendRoom)].join("");
  el.querySelectorAll("[data-croom]").forEach((b) => (b.onclick = () => { if (b.dataset.croom !== CHAT.room) chatRoom(b.dataset.croom); }));
  const on = el.querySelector(".on");
  if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest", inline: "nearest" });
  renderChatBar();
}

function renderChatBar() {
  // the line under the tabs says where you are: the global room's language (EN / ES, like the official Discord's two
  // channels), the guild's name, the battle's title, or the friend you're talking to (‹ back to the list)
  const el = $("#chat-bar");
  if (!el) return;
  const room = CHAT.room || "";
  let html = "";
  if (room === "global") {
    html = `<span class="cb-txt">${t("chatGlobalDesc")}</span>${CHAT.lang ? `<span class="chat-lang" title="${t("chatLangTip")}">${["en", "es"].map((l) =>
      `<button class="${CHAT.lang === l ? "on" : ""}" data-clang="${l}">${l === "en" ? "🇬🇧" : "🇪🇸"} ${l.toUpperCase()}</button>`).join("")}</span>` : ""}`;
  } else if (room.startsWith("f:")) {
    html = `<button class="cb-back" data-croom="list" aria-label="${t("chatFriends")}">‹</button>
      ${CHAT.title ? `<button class="cb-peer" data-who="${esc(CHAT.peer || "")}" data-name="${esc(CHAT.title)}">${chatAv({ sid: CHAT.peer || room, name: CHAT.title, av: CHAT.peerAv })}<b>${esc(CHAT.title)}</b></button>` : ""}`;
  } else if (room === "list") {
    html = `<span class="cb-txt">${t("chatPick")}</span>`;
  } else if (room === "raid") {
    html = `<span class="cb-txt">💡 ${t("chatRaidTip")}</span>`;
  } else if (CHAT.title) {
    html = `<span class="cb-txt"><b>${esc(CHAT.title)}</b></span>`;
  }
  el.innerHTML = html;
  el.classList.toggle("hidden", !html);
  el.querySelectorAll("[data-clang]").forEach((b) => (b.onclick = () => setChatLang(b.dataset.clang)));
  el.querySelectorAll("[data-croom]").forEach((b) => (b.onclick = () => chatRoom(b.dataset.croom)));
  el.querySelectorAll("[data-who]").forEach((b) => (b.onclick = () => chatWho(b.dataset.who, b.dataset.name)));
}

async function setChatLang(lang) {
  // the global chat's EN / ES switch: the server keeps the choice, then the room starts over in the other language
  if (lang === CHAT.lang) return;
  CHAT.lang = lang; renderChatBar();
  const r = await api("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ room: "global", lang }) }).catch(() => null);
  if (r && r.lang && CHAT.room === "global") chatRoom("global");
}

async function chatRoom(room) {
  clearInterval(CHAT.timer);
  Object.assign(CHAT, { room, last: 0, lines: [], gone: false, title: "", peer: null, peerAv: null, stick: true, unseen: 0 });
  renderChatRooms();
  if (room === "list") return renderChatList();
  $("#chat-body").innerHTML = `<div class="chat-note">${t("loading")}</div>`;
  $("#chat-foot").innerHTML = "";
  await pullChat(true);
  if (CHAT.room === room) CHAT.timer = setInterval(() => pullChat(false), 2000);
}

async function renderChatList() {
  // which friend to talk to: unread first, then who's playing now (the Friends tab's order)
  const body = $("#chat-body");
  $("#chat-foot").innerHTML = "";
  if (!state.friends) await loadFriends();
  if (CHAT.room !== "list") return;
  const unread = (CHAT.summary && CHAT.summary.friends) || {};
  const list = [...((state.friends && state.friends.friends) || [])].sort((a, b) => (unread[b.id] || 0) - (unread[a.id] || 0));
  const status = (f) => ({ online: t("frOnline"), raid: t("frRaid"), busy: t("frBusy") }[f.doing] || t("frOffline"));
  body.innerHTML = list.length ? `<div class="chat-friends">${list.map((f) => `<button class="chat-friend" data-cf="${f.id}">
      <span class="cf-av">${chatAv({ sid: f.id, name: f.name, av: f.avatar })}${f.doing !== "offline" ? `<span class="cf-on"></span>` : ""}</span>
      <span class="cf-main"><b>${esc(f.name)}</b><small>${status(f)}</small></span>
      ${unread[f.id] ? `<span class="chat-dot">${unread[f.id]}</span>` : `<span class="cf-go">›</span>`}</button>`).join("")}</div>`
    : `<div class="chat-empty"><div class="ce-i">👥</div>${t("chatNoFriends")}</div>`;
  body.querySelectorAll("[data-cf]").forEach((b) => (b.onclick = () => chatRoom(`f:${b.dataset.cf}`)));
  body.scrollTop = 0;
}

async function pullChat(first) {
  const room = CHAT.room;
  const r = await api(`/api/chat?room=${encodeURIComponent(room)}&after=${CHAT.last}`).catch(() => null);
  if (!r || CHAT.room !== room || !CHAT.open) return;
  if (first) {
    CHAT.title = r.title || ""; CHAT.dev = !!r.dev; CHAT.peer = r.peer || null; if (r.lang) CHAT.lang = r.lang;
    const theirs = (r.messages || []).find((m) => !m.me);
    CHAT.peerAv = theirs ? theirs.av : null;
    renderChatRooms();
  }
  if (room === "global" && CHAT.summary && CHAT.summary.global) { CHAT.summary.global = 0; chatButton(); renderChatRooms(); }
  if (r.gone) { CHAT.gone = true; clearInterval(CHAT.timer); }
  const fresh = (r.messages || []).filter((m) => m.id > CHAT.last);
  const drop = new Set(r.drop || []), before = CHAT.lines.length;    // raid invitation lines that went (joined / expired)
  if (drop.size) CHAT.lines = CHAT.lines.filter((m) => !drop.has(m.id));
  const dropped = CHAT.lines.length !== before;
  if (fresh.length) { CHAT.lines.push(...fresh); CHAT.lines = CHAT.lines.slice(-150); CHAT.last = fresh[fresh.length - 1].id; }
  if (first) renderChatFoot();                                   // the box first: the lines then end right above it
  if (first || fresh.length || r.gone || dropped) renderChatBody(first, first ? 0 : fresh.filter((m) => !m.me).length);
  if (CHAT.summary) {                                            // read now: off the button's count
    const n = chatUnread(room);
    if (n) {
      CHAT.summary.unread = Math.max(0, CHAT.summary.unread - n);
      if (room.startsWith("f:")) CHAT.summary.friends[room.slice(2)] = 0;
      else (CHAT.summary.rooms.find((x) => x.room === room) || {}).unread = 0;
      chatButton();
    }
  }
}

// A line's time (the device's clock); the date goes on a divider between days ("Today", "Yesterday", "Dec 14").
function chatTime(at) {
  return new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
function chatDay(at) {
  const d = new Date(at * 1000), today = new Date(), loc = state.lang === "en" ? "en-US" : "es-AR";
  const key = (x) => `${x.getFullYear()}-${x.getMonth()}-${x.getDate()}`;
  const yest = new Date(today); yest.setDate(today.getDate() - 1);
  if (key(d) === key(today)) return t("chatToday");
  if (key(d) === key(yest)) return t("chatYesterday");
  return d.toLocaleDateString(loc, { weekday: "short", day: "numeric", month: "short", ...(d.getFullYear() !== today.getFullYear() ? { year: "numeric" } : {}) });
}
// A sender's round picture: their trainer avatar, else their initial on a color of their own (the same on every line)
function chatAv(m) {
  const name = String(m.name || "?").trim();
  return `<span class="c-av" style="--h:${chatHue(m)}">${m.av ? `<img src="${esc(m.av)}" alt="" loading="lazy">` : esc((name.match(/\p{L}|\p{N}/u) || ["?"])[0].toUpperCase())}</span>`;
}
const CHAT_GROUP_GAP = 300;                                      // a sender's lines this close together share one name

function renderChatBody(first, fresh = 0) {
  const body = $("#chat-body");
  if (!body) return;
  const muted = chatMuted();
  const lines = CHAT.lines;                                       // a muted sender's lines fold into one row (tap to unmute)
  const del = CHAT.room === "global" && CHAT.dev;
  const bubble = (m) => `<div class="cb ${m.quick ? "quick" : ""}"${del ? ` tabindex="0"` : ""}>${m.text || m.quick || m.mons ? chatLineHtml(m) : ""}${del
      ? `<button class="cm-del" data-del="${m.id}" title="${t("chatDelete")}" aria-label="${t("chatDelete")}">✕</button>` : ""}</div>`;
  // lines in groups: one sender, one day, a few minutes apart -> one name and picture, the bubbles stacked under it
  const parts = [];
  let group = null, day = null;
  const close = () => {
    if (!group) return;
    const m0 = group[0], last = group[group.length - 1];
    parts.push(!m0.me && muted.has(m0.sid)
      ? `<div class="cg muted"><button class="cg-name" data-who="${m0.sid}" data-name="${esc(m0.name)}">🔇 ${esc(m0.name)}</button>
        <span>${t("chatHidden").replace("{n}", group.length)}</span></div>`
      : m0.me
      ? `<div class="cg me"><div class="cg-main">${group.map(bubble).join("")}<div class="cg-at">${chatTime(last.at)}</div></div></div>`
      : `<div class="cg"><button class="cg-avb" data-who="${m0.sid}" data-name="${esc(m0.name)}" aria-label="${esc(m0.name)}">${chatAv(m0)}</button>
        <div class="cg-main"><div class="cg-head"><button class="cg-name" data-who="${m0.sid}" data-name="${esc(m0.name)}" style="--h:${chatHue(m0)}">${m0.tag
          ? `<span class="gd-tag">[${esc(m0.tag)}]</span> ` : ""}${esc(m0.name)}</button>${m0.discord
          ? `<span class="cm-dc" title="${t("chatViaDiscord")}">Discord</span>` : ""}<span class="cg-at">${chatTime(m0.at)}</span></div>
          ${group.map(bubble).join("")}</div></div>`);
    group = null;
  };
  for (const m of lines) {
    const d = chatDay(m.at), prev = group && group[group.length - 1];
    if (d !== day) { close(); parts.push(`<div class="c-day"><span>${esc(d)}</span></div>`); day = d; }
    if (prev && (prev.sid !== m.sid || prev.me !== m.me || m.at - prev.at > CHAT_GROUP_GAP || !!prev.discord !== !!m.discord)) close();
    (group = group || []).push(m);
  }
  close();
  body.innerHTML = (lines.length ? `<div class="chat-list">${parts.join("")}</div>`
    : `<div class="chat-empty"><div class="ce-i">💬</div>${t("chatEmpty")}</div>`)
    + (CHAT.gone ? `<div class="chat-note">${t("chatGone")}</div>` : "");
  body.querySelectorAll("[data-mon]").forEach((b) => (b.onclick = () => {
    const m = CHAT.lines.find((x) => String(x.id) === b.dataset.mon), mon = m && (m.mons || [])[+b.dataset.n || 0];
    if (mon) openSheet(monInfoHtml(chatMonFull(mon)) + `<div class="dim" style="margin-top:8px">${t("chatSharedBy").replace("{0}", esc(m.name))}</div>`);
  }));
  body.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
    if (!(await askConfirm(t("chatDeleteAsk")))) return;
    await api("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ room: "global", delete: +b.dataset.del }) }).catch(() => null);
    CHAT.lines = CHAT.lines.filter((x) => String(x.id) !== b.dataset.del);
    renderChatBody(false);
  }));
  body.querySelectorAll("[data-who]").forEach((b) => (b.onclick = () => chatWho(b.dataset.who, b.dataset.name)));
  body.querySelectorAll("[data-cjoin]").forEach((b) => (b.onclick = async () => {   // a raid invitation: join, then the raid
    b.disabled = true;
    await raidAct("join", { group: Number(b.dataset.cjoin) }).catch(() => null);
    closeChat();
    go("raid");
  }));
  const mine = lines.length && lines[lines.length - 1].me && !first && fresh === 0;
  if (first || CHAT.stick || mine) chatToEnd();
  else if (fresh) {                                               // scrolled up: say new lines came instead of jumping
    CHAT.unseen = (CHAT.unseen || 0) + fresh;
    const j = $("#chat-jump");
    j.textContent = `↓ ${t("chatNew")} (${CHAT.unseen})`;
    j.classList.remove("hidden");
  }
}
// a sender's own color (picture and name): from the name, so a friend looks the same in the list and in the chat
const chatHue = (m) => { let h = 0; for (const c of String(m.name || m.sid || "?")) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };

// Tapping a name (or picture) in the chat: who they are, their profile, friendship, a private chat, mute.
async function chatWho(key, name) {
  const muteBtn = () => {
    const on = chatMuted().has(key);
    return `<button class="btn cw-act" id="cw-mute">${on ? "🔊" : "🔇"} <span>${t(on ? "chatUnmuteBtn" : "chatMuteBtn")}</span></button>`;
  };
  openSheet(`<div class="cw"><div class="cw-head">${chatAv({ sid: key, name })}<div><div class="cw-name">${esc(name)}</div>
    <div class="muted" style="font-size:12px">${t("loading")}</div></div></div></div>`);
  const w = key ? await api(`/api/chat/who?sid=${encodeURIComponent(key)}`).catch(() => null) : null;
  if (!$("#sheet-card") || !$("#sheet-card").querySelector(".cw")) return;
  const p = w && w.trainer ? w : null;
  const friend = p && p.friend;
  const friendBtn = !p || p.me ? ""
    : friend === "friends" ? `<button class="btn cw-act primary" id="cw-dm">💬 <span>${t("chatDm")}</span></button>`
    : friend === "sent" ? `<button class="btn cw-act" disabled>⏳ <span>${t("chatReqSent")}</span></button>`
    : friend === "received" ? `<button class="btn cw-act primary" id="cw-accept">🤝 <span>${t("frAccept")}</span></button>`
    : `<button class="btn cw-act primary" id="cw-add">➕ <span>${t("chatAddFriend")}</span></button>`;
  $("#sheet-card").innerHTML = `<div class="cw">
    <div class="cw-head">${chatAv({ sid: key, name: p ? p.name : name, av: p && p.av })}<div>
      <div class="cw-name">${p && p.tag ? `<span class="gd-tag">[${esc(p.tag)}]</span> ` : ""}${esc(p ? p.name : name)}</div>
      ${p && p.title ? `<div>${titleHtml(p.title)}</div>` : ""}
      <div class="muted" style="font-size:12px">${p ? (friend === "friends" ? `🤝 ${t("chatIsFriend")}` : p.me ? t("chatYou") : "") : `🤖 ${t("chatNotTrainer")}`}</div></div></div>
    <div class="cw-acts">
      ${p ? `<button class="btn cw-act" id="cw-prof">👤 <span>${t("pfSee")}</span></button>` : ""}
      ${friendBtn}
      ${p && p.me ? "" : muteBtn()}
    </div></div>`;
  const card = $("#sheet-card");
  const on = (id, fn) => { const b = card.querySelector(id); if (b) b.onclick = fn; };
  on("#cw-prof", () => openProfile(p.id));
  on("#cw-dm", () => { closeSheet(); if (!CHAT.open) openChat(`f:${p.id}`); else chatRoom(`f:${p.id}`); });
  const befriend = (what) => async () => {
    const r = await friendAct(what, p.id).catch(() => null);
    if (r) chatWho(key, p.name);
  };
  on("#cw-add", befriend("add"));
  on("#cw-accept", befriend("accept"));
  on("#cw-mute", () => {
    const set = chatMuted();
    set.has(key) ? set.delete(key) : set.add(key);
    setChatMuted(set);
    closeSheet();
    if (CHAT.open && CHAT.lines.length) renderChatBody(false);
  });
}

function renderChatFoot() {
  const foot = $("#chat-foot");
  if (!foot) return;
  if (CHAT.gone) { foot.innerHTML = ""; return; }
  foot.innerHTML = `<form class="chat-form" id="chat-form">${chatCanShare() ? `<button type="button" class="chat-share" id="chat-share" title="${t("chatShare")}" aria-label="${t("chatShare")}">🐾</button>` : ""}<input id="chat-in" maxlength="200" autocomplete="off" enterkeyhint="send" placeholder="${t("chatSay")}">
      <button class="chat-send" id="chat-send" aria-label="${t("chatSend")}" title="${t("chatSend")}" disabled><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M3.4 20.4 21 12 3.4 3.6 3.4 10.2 15 12 3.4 13.8z"/></svg></button></form>`;
  const input = $("#chat-in"), sendBtn = $("#chat-send");
  input.oninput = () => { sendBtn.disabled = !input.value.trim(); };
  const share = $("#chat-share");
  if (share) {
    share.onmousedown = share.ontouchstart = () => { const i = $("#chat-in"); CHAT.caret = i ? i.selectionStart : null; };
    share.onclick = () => pickChatMon();
  }
  const form = $("#chat-form");
  // the box empties at once (not when the server answers): blurring first ends the phone keyboard's word in progress,
  // which would otherwise be written back into the box after it was cleared (the line then went out twice). A failed
  // send puts the text back; a second tap while one is on its way does nothing.
  if (form) form.onsubmit = (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || CHAT.sending) return;
    CHAT.sending = true;
    input.blur(); input.value = ""; input.focus(); sendBtn.disabled = true;
    CHAT.stick = true;
    sendChat(chatSendText(text)).then((ok) => { if (ok) CHAT.picked = []; else if (!input.value) { input.value = text; sendBtn.disabled = false; } })
      .finally(() => { CHAT.sending = false; });
  };
}

// ---- a Pokemon shown in the chat (global and friends): a card in the line, its whole summary on a tap
const chatCanShare = () => CHAT.room === "global" || CHAT.room === "guild" || (CHAT.room || "").startsWith("f:");
const chatMonFull = (mon) => ({ stats: {}, moves: [], types: [], ivs: {}, evs: {}, ...mon });
// a shown Pokemon is its name in the line, in its first type's color (★ when shiny): a tap opens its summary. The text
// places each one with {m0}, {m1}...; one not placed (or a line from before) goes at the end.
function chatMonName(m, n) {
  const p = m.mons[n];
  return `<button class="cm-pk" data-mon="${m.id}" data-n="${n}" style="--pk:${typeColor((p.types || [])[0])}">${esc(p.name || "?")}${p.shiny ? " ★" : ""}</button>`;
}
function chatLineHtml(m) {
  if (m.quick) return esc(chatText(m)) + (m.invite ? ` <button class="btn primary cm-join" data-cjoin="${m.invite}">${t("chatJoin")}</button>` : "");
  const mons = m.mons || [], used = new Set();
  let html = esc(m.text || "").replace(/\{m(\d)\}/g, (all, n) => mons[+n] ? (used.add(+n), chatMonName(m, +n)) : all);
  mons.forEach((_, n) => { if (!used.has(n)) html += `${html ? " " : ""}${chatMonName(m, n)}`; });
  return html;
}

// a picked Pokemon goes into the box as "[Name]" where the cursor was (as many as CHAT_MAX_MONS, anywhere in the line);
// sending turns each name still there into {mN} with its id (chatSendText)
const CHAT_MAX_MONS = 3;
function chatInsertMon(p) {
  const input = $("#chat-in");
  if (!input) return;
  const v = input.value, picked = (CHAT.picked || []).filter((x) => v.includes(x.token));
  if (picked.length >= CHAT_MAX_MONS) { toast([t("chatMaxMons").replace("{n}", CHAT_MAX_MONS)]); return; }
  let token = `[${p.name}${p.shiny ? " ★" : ""}]`;
  for (let k = 2; v.includes(token); k++) token = `[${p.name}${p.shiny ? " ★" : ""} ${k}]`;
  CHAT.picked = [...picked, { id: p.id, token }];
  const at = Math.min(CHAT.caret ?? v.length, v.length), pre = v.slice(0, at), post = v.slice(at);
  const add = (pre && !pre.endsWith(" ") ? " " : "") + token + (post.startsWith(" ") ? "" : " ");
  input.value = pre + add + post;
  input.dispatchEvent(new Event("input"));
  input.focus();
  input.setSelectionRange(pre.length + add.length, pre.length + add.length);
}
function chatSendText(text) {
  let out = text;
  const mons = [];
  for (const pk of CHAT.picked || []) {
    const i = out.indexOf(pk.token);
    if (i < 0) continue;
    out = out.slice(0, i) + `{m${mons.length}}` + out.slice(i + pk.token.length);
    mons.push(pk.id);
  }
  return mons.length ? { text: out, mons } : { text: out };
}

async function pickChatMon(q0 = "", room = CHAT.room) {
  // the party first, then the box (a filter like the Box's); a tap shows its summary, then Back (to the list, same
  // filter) or Share (it goes to the room)
  openSheet(`<h2>🐾 ${t("chatShare")}</h2><div class="dim">${t("chatShareDesc")}</div>
    <input id="share-q" class="search" placeholder="${t("search")}" value="${esc(q0)}" style="width:100%;margin-top:8px">
    <div class="share-list" id="share-list"><div class="muted">${t("loading")}</div></div>`);
  const draw = async () => {
    const q = ($("#share-q") || {}).value || "";
    const [party, box] = await Promise.all([q ? { party: [] } : api("/api/party").catch(() => ({ party: [] })),
                                            api(`/api/box?per=60&q=${encodeURIComponent(q)}`).catch(() => ({ items: [] }))]);
    const list = $("#share-list");
    if (!list) return;
    const mons = [...(party.party || []), ...(box.items || [])];
    list.innerHTML = mons.length ? mons.map((p) => `<button data-share="${p.id}">${p.sprite ? `<img src="${esc(p.sprite)}" alt="">` : ""}
        <b>${esc(p.name)}${p.shiny ? " ★" : ""}</b><span class="dim">${t("level")} ${p.level}</span></button>`).join("")
      : `<div class="muted">${t("noMatch")}</div>`;
    list.querySelectorAll("[data-share]").forEach((b) => (b.onclick = () => {
      const p = mons.find((x) => String(x.id) === b.dataset.share);
      if (p) previewChatMon(p, q, room);
    }));
  };
  let timer = null;
  $("#share-q").oninput = () => { clearTimeout(timer); timer = setTimeout(draw, 300); };
  draw();
}

// the chosen Pokemon's summary before it goes to the chat: Back to the list or Share it
async function previewChatMon(p, q, room) {
  openSheet(`<div class="muted">${t("loading")}</div>`);
  const full = await api(`/api/pokemon/${p.id}`).catch(() => null);
  const bar = `<div class="row share-bar"><button class="btn share-back">← ${t("back")}</button>
    <button class="btn primary share-go">🐾 ${t("chatShareGo")}</button></div>`;
  openSheet(`${bar}${full && full.stats ? monInfoHtml(full) : `<div class="muted">${esc(p.name)}</div>`}${bar}`);
  $("#sheet-card").querySelectorAll(".share-back").forEach((b) => (b.onclick = () => pickChatMon(q, room)));
  $("#sheet-card").querySelectorAll(".share-go").forEach((b) => (b.onclick = async () => {
    closeSheet();
    if (CHAT.room !== room) await chatRoom(room);
    chatInsertMon(p);
  }));
}

async function sendChat(what) {
  const room = CHAT.room;
  const r = await api("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
                                     body: JSON.stringify({ room, ...what }) }).catch(() => null);
  if (!r || !r.message) { toast((r && r.notes) || []); return false; }
  if (CHAT.room === room) await pullChat(false);
  return true;
}

// ---------------------------------------------------------------------------------------------- casino
// Roulette, slots and blackjack for coins (casino.py), against the casino's own bank (a 1,000,000 loan from the server,
// paid back when the bank doubles; only developers see the bank). The odds of every game are shown under it.
// Its own section of the bottom bar: a lobby (your numbers, the games, the casino titles) and a page per game.
const CZ = { game: "roulette", chip: 100, bets: {}, lastBets: null, spinning: false, turn: 0 };
const CZ_PAGES = { czRoulette: "roulette", czSlots: "slots", czBlackjack: "blackjack", czPoker: "poker" };
const CZ_ICON = { roulette: "🎡", slots: "🎰", blackjack: "🃏", poker: "♠️" };
const SLOT_ICON = { cherry: "🍒", lemon: "🍋", grape: "🍇", bell: "🔔", star: "⭐", gem: "💎", seven: "7️⃣" };
const SUIT_ICON = { S: "♠", H: "♥", D: "♦", C: "♣" };
const CZ_CHIPS = [10, 100, 1000, 10000, 100000, 1000000];
const czNum = (n) => Number(n || 0).toLocaleString(state.lang);

async function showCasino() {
  const page = state.tab;
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/casino").catch(() => null);
  if (state.tab !== page) return;
  if (!d || !d.odds) { $("#view").innerHTML = `<div class="card"><p>${t("czFailed")}</p></div>`; return; }
  CZ.data = d;
  if (page === "czLobby") { czLobby(); return; }
  CZ.game = CZ_PAGES[page];
  czDraw();
}
const czLive = () => state.tab === `cz${CZ.game[0].toUpperCase()}${CZ.game.slice(1)}`;     // still on this game's page

// the lobby: a marquee, your casino numbers, a door to each game and the casino titles
function czLobby() {
  const d = CZ.data, me = d.me || {}, o = d.odds;
  const net = (me.won || 0);
  const edge = { roulette: o.roulette.edge, slots: +(100 - o.slots.rtp).toFixed(1), blackjack: o.blackjack.edge, poker: o.poker.edge };
  const door = (g) => `<button class="cz-door g-${g}" data-czgo="cz${g[0].toUpperCase()}${g.slice(1)}">
      <span class="ic">${CZ_ICON[g]}</span><span class="nm">${t("cz_" + g)}</span><span class="ds">${t("czDoor_" + g)}</span>
      <span class="ed">${t("czEdge").replace("{0}", edge[g].toLocaleString(state.lang))}</span></button>`;
  const title = (x) => `<div class="cz-ttl ${x.owned ? "got" : ""}">${titleHtml(x)}
      <div class="dim">${esc(x.how)}</div>${!x.owned && x.goal > 1 ? `<div class="tl-bar"><i style="width:${Math.round(100 * x.progress / x.goal)}%"></i></div>` : ""}</div>`;
  $("#view").innerHTML = `<div class="cz-marquee"><div class="lights"></div><h1>QUINTETMON <b>CASINO</b></h1><div class="lights"></div></div>
    ${czBank()}
    <div class="cz-stats"><div><div class="k">${t("czGames")}</div><div class="v">${czNum(me.game)}</div></div>
      <div><div class="k">${t("czWagered")}</div><div class="v">${czNum(me.bet)}</div></div>
      <div><div class="k">${t("czPrizes")}</div><div class="v cz-win">${czNum(net)}</div></div></div>
    <div class="cz-doors">${["roulette", "slots", "blackjack", "poker"].map(door).join("")}</div>
    <div class="card"><div class="m">🏷️ ${t("czTitles")}</div><div class="cz-ttls">${(d.titles || []).map(title).join("")}</div></div>
    <div class="dim cz-fine">${t("czFine")}</div>`;
  $("#view").querySelectorAll("[data-czgo]").forEach((b) => (b.onclick = () => go(b.dataset.czgo)));
}

// the bank and its debt: only developers see them (the API sends them only to them)
function czBank() {
  const d = CZ.data.dev;
  if (!d) return "";
  const debt = d.debt > 0
    ? `${t("czDebt")}: <b>${czNum(d.debt)}</b> · ${t("czRepayAt").replace("{0}", czNum(d.repay_at))}`
    : `✓ ${t("czRepaid")}`;
  return `<div class="cz-bank"><div><div class="k">${t("czBank")} · dev</div><div class="v">${czNum(d.bank)}</div></div>
    <div class="cz-debt">${debt}</div></div>`;
}

function czDraw() {
  $("#view").innerHTML = `<div class="card casino"><div class="cz-head">${CZ_ICON[CZ.game]} ${t("cz_" + CZ.game)}</div>
      <div class="cz-chips"><span class="dim">${t("czChip")}</span>${CZ_CHIPS.map((c) => `<button class="cz-chip c${c} ${c === CZ.chip ? "on" : ""}" data-chip="${c}">${c >= 1000000 ? c / 1000000 + "M" : c >= 1000 ? c / 1000 + "k" : c}</button>`).join("")}</div>
      <div id="cz-game"></div></div>
    <div class="card cz-odds"><div class="m">${t("czOdds")}</div><div id="cz-odds"></div></div>`;
  $("#view").querySelectorAll("[data-chip]").forEach((b) => (b.onclick = () => {
    CZ.chip = Number(b.dataset.chip);
    $("#view").querySelectorAll("[data-chip]").forEach((x) => x.classList.toggle("on", x === b));
    if (CZ.game !== "roulette") czGame();
  }));
  czGame();
}

function czGame() {
  ({ roulette: czRoulette, slots: czSlots, blackjack: czBlackjack, poker: czPoker })[CZ.game]();
  const o = CZ.data.odds;
  $("#cz-odds").innerHTML = CZ.game === "roulette" ? t("czOddsRoulette").replace("{0}", o.roulette.edge.toLocaleString(state.lang, { minimumFractionDigits: 2 }))
    : CZ.game === "slots" ? `${t("czOddsSlots").replace("{0}", o.slots.rtp.toLocaleString(state.lang)).replace("{1}", (100 - o.slots.rtp).toLocaleString(state.lang, { maximumFractionDigits: 1 }))}
      <div class="cz-pay">${Object.entries(o.slots.pay3).reverse().map(([s, m]) => `<span>${SLOT_ICON[s].repeat(3)} <b>×${m}</b></span>`).join("")}
      <span>🍒🍒 <b>×${o.slots.two_cherries}</b></span></div>`
    : CZ.game === "blackjack" ? t("czOddsBlackjack").replace("{0}", o.blackjack.decks).replace("{1}", o.blackjack.edge.toLocaleString(state.lang))
    : `${t("czOddsPoker").replace("{0}", o.poker.edge.toLocaleString(state.lang))}
      <div class="cz-pay">${Object.entries(o.poker.pays).map(([h, m]) => `<span>${t("czH_" + h)} <b>${m}:1</b></span>`).join("")}<span>${t("czPayRest")} <b>1:1</b></span></div>`;
}

// after a game: the player's coins in the top bar
function czAfter(res) {
  if (res.coins != null && state.me) { state.me.coins = res.coins; renderTop(); }
}

async function czPost(game, body) {
  const res = await api(`/api/casino/${game}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .catch(() => ({ messages: [t("czFailed")] }));
  if (res.messages) { toast(res.messages); return null; }
  czAfter(res);
  return res;
}

const czResult = (won, bet) => won > 0
  ? `<span class="cz-win">${t("czWon").replace("{0}", czNum(won))}</span>${won === bet ? ` · ${t("czBack")}` : ""}`
  : `<span class="cz-lose">${t("czLost").replace("{0}", czNum(bet))}</span>`;

// ---- roulette: the wheel (European order) and a vertical table (fits a phone)
// the roulette table's undo: each chip, Clear or Repeat saves how the table was before it (↶ goes back one step)
function czKeep() { (CZ.undo = CZ.undo || []).push({ ...CZ.bets }); if (CZ.undo.length > 100) CZ.undo.shift(); }

function czRoulette() {
  const d = CZ.data, red = new Set(d.red), seg = 360 / 37;
  const color = (n) => n === 0 ? "green" : red.has(n) ? "red" : "black";
  const grad = d.wheel.map((n, i) => `var(--cz-${color(n)}) ${i * seg}deg ${(i + 1) * seg}deg`).join(",");
  const labels = d.wheel.map((n, i) => `<span style="transform:rotate(${i * seg + seg / 2}deg)">${n}</span>`).join("");
  const cell = (kind, label, cls = "") => `<button class="rc ${cls}" data-bet="${kind}">${label}${CZ.bets[kind] ? `<i>${CZ.bets[kind] >= 1000 ? +(CZ.bets[kind] / 1000).toFixed(1) + "k" : CZ.bets[kind]}</i>` : ""}</button>`;
  let nums = "";
  for (let row = 0; row < 12; row++) for (let c = 1; c <= 3; c++) { const n = row * 3 + c; nums += cell("n" + n, n, color(n)); }
  const total = Object.values(CZ.bets).reduce((a, b) => a + b, 0);
  $("#cz-game").innerHTML = `<div class="cz-roul">
      <div class="cz-wheelbox"><div class="cz-pointer"></div><div class="cz-wheel" id="cz-wheel" style="background:conic-gradient(${grad});transform:rotate(${CZ.turn}deg)">${labels}<div class="cz-hub" id="cz-hub"></div></div></div>
      <div class="cz-table">
        <div class="cz-zero">${cell("n0", 0, "green")}</div>
        <div class="cz-nums">${nums}</div>
        <div class="cz-dozens">${cell("dozen1", "1-12")}${cell("dozen2", "13-24")}${cell("dozen3", "25-36")}</div>
        <div class="cz-cols">${cell("col1", "2:1")}${cell("col2", "2:1")}${cell("col3", "2:1")}</div>
        <div class="cz-out">${cell("low", "1-18")}${cell("even", t("czEven"))}${cell("red", "◆", "red")}${cell("black", "◆", "black")}${cell("odd", t("czOdd"))}${cell("high", "19-36")}</div>
      </div></div>
    <div class="row cz-actions"><span>${t("czTotal")}: <b>${czNum(total)}</b></span>
      <button class="btn small" id="cz-undo" ${(CZ.undo || []).length ? "" : "disabled"}>↶ ${t("czUndo")}</button>
      <button class="btn small" id="cz-clear">${t("czClear")}</button>
      ${CZ.lastBets ? `<button class="btn small" id="cz-again">${t("czAgain")}</button>` : ""}
      <button class="btn primary" id="cz-spin" ${total ? "" : "disabled"}>${t("czSpin")}</button></div>
    <div class="cz-msg" id="cz-msg">${CZ.msg || ""}</div>`;
  $("#cz-game").querySelectorAll("[data-bet]").forEach((b) => (b.onclick = () => {
    if (CZ.spinning) return;
    czKeep();
    CZ.bets[b.dataset.bet] = (CZ.bets[b.dataset.bet] || 0) + CZ.chip; CZ.msg = ""; czRoulette();
  }));
  $("#cz-undo").onclick = () => { if (!CZ.spinning && (CZ.undo || []).length) { CZ.bets = CZ.undo.pop(); CZ.msg = ""; czRoulette(); } };
  $("#cz-clear").onclick = () => { if (!CZ.spinning && Object.keys(CZ.bets).length) { czKeep(); CZ.bets = {}; CZ.msg = ""; czRoulette(); } };
  if ($("#cz-again")) $("#cz-again").onclick = () => { if (!CZ.spinning) { czKeep(); CZ.bets = { ...CZ.lastBets }; CZ.msg = ""; czRoulette(); } };
  $("#cz-spin").onclick = async () => {
    if (CZ.spinning) return;
    CZ.spinning = true; $("#cz-spin").disabled = true;
    const bets = Object.entries(CZ.bets).map(([kind, amount]) => ({ kind, amount }));
    const res = await czPost("roulette", { bets });
    if (!res) { CZ.spinning = false; $("#cz-spin").disabled = false; return; }
    const i = d.wheel.indexOf(res.number);
    CZ.turn = CZ.turn - (CZ.turn % 360) - 360 * 5 - (i * seg + seg / 2);    // five turns, then the number under the pointer
    const wheel = $("#cz-wheel");
    wheel.style.transition = "transform 4s cubic-bezier(.17,.67,.2,1)";
    wheel.style.transform = `rotate(${CZ.turn}deg)`;
    await new Promise((r) => setTimeout(r, 4100));
    CZ.lastBets = { ...CZ.bets }; CZ.bets = {}; CZ.undo = []; CZ.spinning = false;
    CZ.msg = `<span class="cz-ball ${color(res.number)}">${res.number}</span> ${czResult(res.won, res.bet)}`;
    if (czLive()) czRoulette();
  };
}

// ---- slots: three reels that stop one after the other
function czSlots() {
  const reels = CZ.reels || ["seven", "seven", "seven"];
  $("#cz-game").innerHTML = `<div class="cz-slots"><div class="cz-reels">${reels.map((s, i) => `<div class="cz-reel" id="cz-r${i}">${SLOT_ICON[s]}</div>`).join("")}</div></div>
    <div class="row cz-actions"><span>${t("czBet")}: <b>${czNum(CZ.chip)}</b></span><button class="btn primary" id="cz-pull">${t("czPull")}</button></div>
    <div class="cz-msg" id="cz-msg">${CZ.msg || ""}</div>`;
  $("#cz-pull").onclick = async () => {
    if (CZ.spinning) return;
    CZ.spinning = true; $("#cz-pull").disabled = true; $("#cz-msg").innerHTML = "";
    const icons = Object.values(SLOT_ICON);
    const timers = [0, 1, 2].map((i) => setInterval(() => { $(`#cz-r${i}`).textContent = icons[Math.floor(Math.random() * icons.length)]; }, 70));
    $("#view").querySelectorAll(".cz-reel").forEach((r) => r.classList.add("spin"));
    const res = await czPost("slots", { bet: CZ.chip });
    const stopAt = res ? [700, 1100, 1500] : [0, 0, 0];
    await Promise.all(timers.map((tm, i) => new Promise((r) => setTimeout(() => {
      clearInterval(tm);
      const el = $(`#cz-r${i}`);
      if (el) { el.classList.remove("spin"); if (res) el.textContent = SLOT_ICON[res.reels[i]]; }
      r();
    }, stopAt[i]))));
    CZ.spinning = false;
    if (!res) { czSlots(); return; }
    CZ.reels = res.reels;
    CZ.msg = czResult(res.won, res.bet);
    if (czLive()) czSlots();
  };
}

// ---- blackjack
// `a`: how the card comes in ({cls: "deal" | "flip", d: seconds of delay}), from czPlan
function czCard(c, a = null, extra = "") {
  const anim = a ? ` ${a.cls}" style="--d:${a.d}s` : "";
  if (c === "??") return `<div class="pcard back ${extra}${anim}"></div>`;
  const rank = c.slice(0, -1), suit = c.slice(-1);
  return `<div class="pcard ${suit === "H" || suit === "D" ? "red" : ""} ${extra}${anim}">${rank}<small>${SUIT_ICON[suit]}</small></div>`;
}

// The cards that changed since the last screen: new ones fly in from the shoe (face down, turned over as they land),
// a hidden one that shows now turns over. A fresh deal goes round the table (each row's first card, then the second...);
// otherwise row by row in the order given. Returns {anims: {row: {index: {cls, d}}}, end: seconds until all is down}.
const CZ_STEP = 0.24, CZ_LAND = 0.5;
function czPlan(rows, fresh) {
  const kind = (prev, now, i) => {
    if (!now[i] || now[i] === "") return null;
    if (prev[i] == null || prev[i] === "") return "deal";
    if (prev[i] === "??" && now[i] !== "??") return "flip";
    return null;
  };
  const order = [];
  if (fresh) {
    const longest = Math.max(0, ...rows.map((r) => r.now.length));
    for (let i = 0; i < longest; i++) rows.forEach((r) => { if (r.deal !== false || i < 2) order.push([r, i]); });
    rows.forEach((r) => r.now.forEach((_, i) => { if (!order.some(([x, j]) => x === r && j === i)) order.push([r, i]); }));
  } else rows.forEach((r) => r.now.forEach((_, i) => order.push([r, i])));
  const anims = {};
  let n = 0;
  for (const [r, i] of order) {
    const cls = kind(fresh ? [] : r.prev, r.now, i);
    if (!cls) continue;
    (anims[r.key] = anims[r.key] || {})[i] = { cls, d: +(n++ * CZ_STEP).toFixed(2) };
  }
  return { anims, end: n ? +((n - 1) * CZ_STEP + CZ_LAND).toFixed(2) : 0 };
}

// while the cards are moving the buttons wait; then a win throws coins, a loss slides the chips to the house
function czSettle(plan, outcome) {
  const game = $("#cz-game");
  if (!game) return;
  const buttons = [...game.querySelectorAll(".cz-actions button")];
  if (plan.end > 0) {
    CZ.spinning = true;
    buttons.forEach((b) => (b.disabled = true));
    setTimeout(() => { CZ.spinning = false; if (game.isConnected) buttons.forEach((b) => (b.disabled = false)); }, plan.end * 1000);
  }
  if (outcome === "win" || outcome === "big") {
    const table = game.querySelector(".cz-bj");
    const burst = document.createElement("div");
    burst.className = `cz-coins ${outcome}`;
    burst.style.setProperty("--d", `${plan.end}s`);
    const count = outcome === "big" ? 22 : 12;
    burst.innerHTML = Array.from({ length: count }, (_, i) => {
      const ang = (i / count) * Math.PI * 2 + Math.random() * 0.4, dist = 60 + Math.random() * (outcome === "big" ? 110 : 60);
      return `<i style="--x:${Math.round(Math.cos(ang) * dist)}px;--y:${Math.round(Math.sin(ang) * dist - 30)}px;--r:${Math.round(Math.random() * 720 - 360)}deg;--k:${(Math.random() * 0.25).toFixed(2)}s"><b class='coin-i'></b></i>`;
    }).join("");
    if (table) table.appendChild(burst);
    setTimeout(() => burst.remove(), (plan.end + 2) * 1000);
  }
}

// the bet as a chip stack on the table: it slides in on a deal, comes to you on a win, goes to the dealer on a loss
const czPot = (amount, state_, d) => amount ? `<div class="cz-pot ${state_}" style="--d:${d}s"><i></i><i></i><i></i><b>${czNum(amount)}</b></div>` : "";

function czBlackjack() {
  const h = CZ.data.hand;
  const live = h && !h.over;
  const prev = CZ.anim && CZ.anim.game === "blackjack" ? CZ.anim.prev : undefined;
  const animate = prev !== undefined && h;
  CZ.anim = null;
  const fresh = animate && (!prev || prev.over);
  const handsOf = (x) => (x && (x.hands || [{ cards: x.player, total: x.total }])) || [];
  const mine = handsOf(h);
  // the player's hands as they were: a split shows each half as already there, then deals its second card
  let before = fresh ? [] : handsOf(prev).map((x) => x.cards);
  if (before.length === 1 && mine.length === 2) before = [[before[0][0]], [before[0][1]]];
  const plan = animate ? czPlan([...mine.map((x, i) => ({ key: `p${i}`, prev: before[i] || [], now: x.cards })),
                                 { key: "dealer", prev: (prev && !fresh && prev.dealer) || [], now: h.dealer }], fresh) : { anims: {}, end: 0 };
  const later = (html) => (plan.end ? `<span class="cz-later" style="--d:${plan.end}s">${html}</span>` : html);
  const cards = (key, list) => list.map((c, i) => czCard(c, (plan.anims[key] || {})[i])).join("");
  const outcome = h && h.over ? (h.result === "blackjack" ? "big" : h.won > h.bet ? "win" : h.won === h.bet ? "push" : "lose") : null;
  const pot = h ? czPot(h.bet, outcome === "win" || outcome === "big" ? "won" : outcome === "lose" ? "lost" : fresh ? "in" : "", plan.end) : "";
  const result = h && h.over ? `<span class="${h.won > 0 ? "cz-win" : "cz-lose"}">${t("czBj_" + h.result)}</span> · ${czResult(h.won, h.bet)}` : "";
  const split = mine.length > 1;
  const handHtml = (x, i) => {
    const label = split ? t("czHandN").replace("{0}", i + 1) : t("czYou");
    const res = split && h.over && x.result ? ` · ${later(`<b class="${x.won > x.bet ? "cz-win" : x.won === x.bet ? "" : "cz-lose"}">${t("czBjS_" + x.result)}</b>`)}` : "";
    const on = split && live && h.active === i ? " on" : "";
    return `<div class="cz-hand${split ? " half" : ""}${on}"><div class="dim">${label} · ${later(x.total)}${split ? ` · ${czNum(x.bet)}` : ""}${res}</div>
      <div class="cards ${h.over && x.total > 21 ? "bust" : ""}">${cards(`p${i}`, x.cards)}</div></div>`;
  };
  $("#cz-game").innerHTML = `<div class="cz-bj ${outcome === "big" ? "natural" : ""}${split ? " split" : ""}" style="--end:${plan.end}s"><div class="cz-shoe"></div>${pot}
      ${h ? `<div class="cz-hand"><div class="dim">${t("czDealer")} · ${later(h.dealer_total)}</div><div class="cards">${cards("dealer", h.dealer)}</div></div>
      <div class="cz-hands">${mine.map(handHtml).join("")}</div>`
      : `<div class="cz-hand empty dim">${t("czBjHint")}</div>`}</div>
    <div class="row cz-actions">${live
      ? `<span>${t("czBet")}: <b>${czNum(h.bet)}</b></span><button class="btn" id="cz-hit">${t("czHit")}</button>
         <button class="btn" id="cz-stand">${t("czStand")}</button>${h.can_double ? `<button class="btn" id="cz-double">${t("czDouble")}</button>` : ""}${h.can_split ? `<button class="btn" id="cz-split">${t("czSplit")}</button>` : ""}`
      : `<span>${t("czBet")}: <b>${czNum(CZ.chip)}</b></span><button class="btn primary" id="cz-deal">${t("czDeal")}</button>`}</div>
    <div class="cz-msg">${later(result)}</div>`;
  const play = (action) => async () => {
    if (CZ.spinning) return;
    CZ.spinning = true;
    $("#cz-game").querySelectorAll("button").forEach((b) => (b.disabled = true));
    const before = CZ.data.hand ? JSON.parse(JSON.stringify(CZ.data.hand)) : null;
    const res = await czPost("blackjack", { action, bet: CZ.chip });
    CZ.spinning = false;
    if (res) { CZ.data.hand = res; CZ.anim = { game: "blackjack", prev: before }; }
    if (czLive()) czBlackjack();
  };
  for (const a of ["deal", "hit", "stand", "double", "split"]) if ($(`#cz-${a}`)) $(`#cz-${a}`).onclick = play(a);
  if (animate) czSettle(plan, outcome);
}

// ---- Texas Hold'em against the house (Casino Hold'em): ante, flop, call (2x) or fold, then turn, river and showdown
function czPoker() {
  const h = CZ.data.poker;
  const live = h && !h.over;
  const ante = CZ.chip;
  const prev = CZ.anim && CZ.anim.game === "poker" ? CZ.anim.prev : undefined;
  const animate = prev !== undefined && h;
  CZ.anim = null;
  const fresh = animate && (!prev || prev.over);
  const board = h ? h.board.concat(Array(5 - h.board.length).fill("")) : [];
  // a deal: your two, the dealer's two (face down), then the flop; a call: turn, river, then the dealer shows
  const plan = animate ? czPlan(fresh
    ? [{ key: "player", prev: [], now: h.player }, { key: "dealer", prev: [], now: h.dealer }, { key: "board", prev: [], now: board, deal: false }]
    : [{ key: "board", prev: (prev && prev.board) || [], now: board }, { key: "dealer", prev: (prev && prev.dealer) || [], now: h.dealer },
       { key: "player", prev: (prev && prev.player) || [], now: h.player }], fresh) : { anims: {}, end: 0 };
  const later = (html) => (plan.end && html ? `<span class="cz-later" style="--d:${plan.end}s">${html}</span>` : html);
  const glow = (c, best) => (h && h.over && best.includes(c) ? "best" : "");
  const row = (key, label, cards, best = []) => `<div class="cz-hand"><div class="dim">${label}</div><div class="cards">${cards.map((c, i) =>
    c ? czCard(c, (plan.anims[key] || {})[i], glow(c, best)) : `<div class="pcard slot"></div>`).join("")}</div></div>`;
  const folded = h && h.over && h.result === "fold";
  const outcome = h && h.over ? (folded ? "lose" : h.won > 2 * (h.bet || 0) ? "big" : h.won > (h.bet || 0) ? "win" : h.won ? "push" : "lose") : null;
  const pot = h ? czPot(h.bet || h.ante, outcome === "win" || outcome === "big" ? "won" : outcome === "lose" ? "lost" : fresh ? "in" : "", plan.end) : "";
  const result = h && h.over ? `<span class="${h.won > (h.bet || 0) ? "cz-win" : h.won ? "" : "cz-lose"}">${t("czPk_" + h.result)}</span>
      ${h.result === "fold" ? "" : `· ${czResult(h.won, h.bet)}`}` : "";
  $("#cz-game").innerHTML = `<div class="cz-bj cz-pk ${folded ? "folded" : ""}" style="--end:${plan.end}s"><div class="cz-shoe"></div>${pot}
      ${h ? `${row("dealer", `${t("czDealer")}${h.over ? later(` · ${t("czH_" + h.dealer_hand)}${h.qualifies ? "" : ` (${t("czNoQualify")})`}`) : ""}`, h.dealer, h.dealer_best || [])}
      ${row("board", t("czBoard"), board, h.best || [])}
      ${row("player", `${t("czYou")} · ${h.over ? later(t("czH_" + h.hand)) : t("czH_" + h.hand)}`, h.player, h.best)}`
      : `<div class="cz-hand empty dim">${t("czPkHint")}</div>`}</div>
    <div class="row cz-actions">${live
      ? `<span>${t("czAnte")}: <b>${czNum(h.ante)}</b></span><button class="btn" id="cz-fold">${t("czFold")}</button>
         <button class="btn primary" id="cz-call">${t("czCall").replace("{0}", czNum(2 * h.ante))}</button>`
      : `<span>${t("czAnte")}: <b>${czNum(ante)}</b></span><button class="btn primary" id="cz-deal">${t("czDeal")}</button>`}</div>
    <div class="cz-msg">${later(result)}</div>`;
  const play = (action) => async () => {
    if (CZ.spinning) return;
    CZ.spinning = true;
    $("#cz-game").querySelectorAll("button").forEach((b) => (b.disabled = true));
    const before = CZ.data.poker ? JSON.parse(JSON.stringify(CZ.data.poker)) : null;
    const res = await czPost("poker", { action, bet: ante });
    CZ.spinning = false;
    if (res) { CZ.data.poker = res; CZ.anim = { game: "poker", prev: before }; }
    if (czLive()) czPoker();
  };
  for (const a of ["deal", "call", "fold"]) if ($(`#cz-${a}`)) $(`#cz-${a}`).onclick = play(a);
  if (animate) czSettle(plan, outcome);
}

// ---------------------------------------------------------------------------------------------- breeding
// PokeMMO style (breeding.py): two Pokemon in, both lost (a Ditto stays), one egg out; coins buy what items do in the games. The page:
// the incubators, the two parents (tap an IV to lock it), the options as checks, and a preview of the baby's IVs (each
// stat: its 3 possible outcomes and their odds) with the bill. The server rolls everything; the preview uses its rules.
const BR_STATS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];
const BR_SHORT = { es: ["PS", "Ata", "Def", "AtE", "DfE", "Vel"], en: ["HP", "Atk", "Def", "SpA", "SpD", "Spe"] };
const NATURE_FX = { Lonely: [1, 2], Brave: [1, 5], Adamant: [1, 3], Naughty: [1, 4], Bold: [2, 1], Relaxed: [2, 5], Impish: [2, 3],
  Lax: [2, 4], Timid: [5, 1], Hasty: [5, 2], Jolly: [5, 3], Naive: [5, 4], Modest: [3, 1], Mild: [3, 2], Quiet: [3, 5], Rash: [3, 4],
  Calm: [4, 1], Gentle: [4, 2], Sassy: [4, 5], Careful: [4, 3] };
// "Jolly (+Spe −Atk)": what a nature raises and lowers (a neutral one says so)
function natureHtml(n) {
  if (!n) return "-";
  const fx = NATURE_FX[n], sh = BR_SHORT[state.lang] || BR_SHORT.en;
  return `${esc(n)} <span class="natfx">${fx ? `<b class="up">+${sh[fx[0]]}</b> <b class="dn">−${sh[fx[1]]}</b>` : t("natNeutral")}</span>`;
}
// the same as plain text, for a <select>'s options: "Jolly (+Spe −Atk)"
function natureText(n) {
  const fx = NATURE_FX[n], sh = BR_SHORT[state.lang] || BR_SHORT.en;
  return n ? `${n} (${fx ? `+${sh[fx[0]]} −${sh[fx[1]]}` : t("natNeutral")})` : "-";
}
const EGG_GROUPS = {
  es: { monster: "Monstruo", water1: "Agua 1", bug: "Bicho", flying: "Volador", ground: "Campo", fairy: "Hada", plant: "Planta",
        humanshape: "Humanoide", water3: "Agua 3", mineral: "Mineral", indeterminate: "Amorfo", water2: "Agua 2", ditto: "Ditto", dragon: "Dragón", "no-eggs": "Desconocido" },
  en: { monster: "Monster", water1: "Water 1", bug: "Bug", flying: "Flying", ground: "Field", fairy: "Fairy", plant: "Grass",
        humanshape: "Human-Like", water3: "Water 3", mineral: "Mineral", indeterminate: "Amorphous", water2: "Water 2", ditto: "Ditto", dragon: "Dragon", "no-eggs": "Undiscovered" },
};
const BR = { data: null, a: null, b: null, locks: { a: null, b: null }, nature: null, gender: null, timer: null };
// what a battle won takes off the eggs' time (a ranked win more; Flame Body in the party doubles both)
const brTip = (d) => t(d.warm ? "brBattleTipWarm" : "brBattleTip").replace("{0}", d.battle_minutes).replace("{1}", d.ranked_minutes || d.battle_minutes);
const brNum = (n) => Number(n || 0).toLocaleString(state.lang);
const brMon = (id) => (BR.data.mons || []).find((m) => m.id === id) || null;
const brGender = (g) => (g === "F" ? ` <span class="g f">♀</span>` : g === "M" ? ` <span class="g m">♂</span>` : "");

function brCompat(a, b) {          // the same rules as breeding.compatible: null, or why not
  if (!a || !b) return null;
  if (a.dex === 132 && b.dex === 132) return t("brTwoDitto");
  if (a.dex === 132 || b.dex === 132) return null;
  if (a.gender === "-" || b.gender === "-") return t("brGenderless");
  if (a.gender === b.gender) return t("brSameGender");
  if (!a.groups.some((g) => b.groups.includes(g))) return t("brNoGroup");
  return null;
}
// a shiny parent that leaves and is of the egg's family makes the egg shiny (breeding.shiny_kept)
const brShinyKept = (a, b, baby) => [a, b].some((m) => m.shiny && m.dex !== 132 && m.baby && m.baby.species === baby.species);
// with a Ditto (it can't be bred, so it stays): the parent that leaves; null when both leave
const brDitto = (a, b) => (a.dex === 132 ? b : b.dex === 132 ? a : null);
const brMotherKey = (a, b) => (a.dex === 132 ? "b" : b.dex === 132 ? "a" : a.gender === "F" ? "a" : "b");

function brOdds(a, b) {            // {stat: [[iv, chance], ...]} (breeding.iv_odds)
  const locks = {};
  if (BR.locks.a) locks[BR.locks.a] = a.ivs;
  if (BR.locks.b) locks[BR.locks.b] = b.ivs;
  const n = Object.keys(locks).length, free = 6 - n;
  const direct = (BR.data.direct - n) / free;
  const out = {};
  for (const s of BR_STATS) {
    if (locks[s]) { out[s] = [[locks[s][s] ?? 0, 1]]; continue; }
    const x = a.ivs[s] ?? 0, y = b.ivs[s] ?? 0, m = {};
    for (const [iv, p] of [[Math.min(x, y), direct / 2], [Math.floor((x + y) / 2), 1 - direct], [Math.max(x, y), direct / 2]]) m[iv] = (m[iv] || 0) + p;
    out[s] = Object.entries(m).map(([iv, p]) => [Number(iv), p]).sort((p, q) => p[0] - q[0]);
  }
  return out;
}

function brCost() {
  const c = BR.data.costs, locks = (BR.locks.a ? 1 : 0) + (BR.locks.b ? 1 : 0);
  const lines = [[t("brBase"), c.base]];
  if (locks) lines.push([`🔒 ${locks} IV${locks > 1 ? "s" : ""}`, c.lock * locks]);
  if (BR.nature) lines.push([t("brNature"), c.nature]);
  if (BR.gender) lines.push([t("brGenderOpt"), c.gender]);
  return { lines, total: lines.reduce((s, [, v]) => s + v, 0) };
}

async function showBreed() {
  $("#view").innerHTML = `<div class="muted">${t("loading")}</div>`;
  const d = await api("/api/breed").catch(() => null);
  if (state.tab !== "breed") return;
  if (!d || !Array.isArray(d.mons)) {        // never stuck on "loading": say so and offer to try again
    $("#view").innerHTML = `<div class="card"><p>${t("brFailed")}</p><button class="btn primary" id="br-retry">${t("brRetry")}</button></div>`;
    $("#br-retry").onclick = showBreed;
    return;
  }
  BR.data = d;
  for (const k of ["a", "b"]) if (BR[k] && !brMon(BR[k])) BR[k] = null;      // gone (bred, sold...) since
  brDraw();
}

// an egg's rolled IVs / nature / gender / ability, on its incubator card (no shiny: that's for the hatch)
function brEggFacts(f) {
  if (!f || !f.ivs) return "";
  const short = BR_SHORT[state.lang] || BR_SHORT.es, n31 = BR_STATS.filter((s) => f.ivs[s] === 31).length;
  return `<div class="egg-facts"><div class="muted"><span class="ef31">${n31}×31</span> ·${brGender(f.gender)} ${esc(natureText(f.nature))} · ${esc(f.ability || "-")}${f.hidden ? " (HA)" : ""}</div>
    <div class="ivs">${BR_STATS.map((s, i) => `<div class="iv${f.ivs[s] === 31 ? " max" : ""}">${short[i]}<b>${f.ivs[s] ?? "?"}</b></div>`).join("")}</div></div>`;
}

function brEggs() {
  const d = BR.data, now = Date.now() / 1000;
  const cards = [];
  for (let i = 0; i < d.incubators; i++) {
    const e = d.eggs[i];
    if (!e) { cards.push(`<div class="inc free">${t("brFree")}</div>`); continue; }
    const left = Math.max(0, e.hatch_at - now), done = left <= 0, pct = Math.min(100, Math.round((1 - left / e.total) * 100));
    const h = Math.floor(left / 3600), m = Math.ceil((left % 3600) / 60);
    cards.push(`<div class="inc"><div class="egg${done ? " ready" : ""}"></div><div class="inc-t"><b>${t("brEggOf").replace("{0}", esc(e.name))}</b>
      <small>${done ? t("brReady") : `${t("brHatchesIn")} ${h ? `${h} h ` : ""}${m} min · ${brTip(d)}`}</small>
      ${done ? "" : `<div class="bar"><i style="width:${pct}%"></i></div>`}${brEggFacts(e.facts)}</div>
      ${done ? `<button class="btn primary go" data-hatch="${e.id}">${t("brOpen")}</button>` : ""}</div>`);
  }
  return `<div class="incs">${cards.join("")}</div>`;
}

function brParent(k) {
  const m = brMon(BR[k]), other = brMon(BR[k === "a" ? "b" : "a"]), short = BR_SHORT[state.lang] || BR_SHORT.es;
  if (!m) return `<button class="par empty" data-pick="${k}"><span class="plus">＋</span><b>${t("brPickParent")}</b></button>`;
  const otherLock = BR.locks[k === "a" ? "b" : "a"];
  const blocked = (s) => s === otherLock;
  const groups = m.groups.map((g) => (EGG_GROUPS[state.lang] || EGG_GROUPS.es)[g] || g).join(", ");
  return `<div class="par"><button class="btn swap" data-pick="${k}" title="${t("brChange")}">⇄</button>
    <button class="btn unpick" data-unpick="${k}" title="${t("brRemove")}">✕</button>
    <div class="ptop">${sprite(m.sprite)}<div><div class="nm">${esc(m.name)}${brGender(m.gender)}${m.shiny ? " ★" : ""}</div>
      <div class="meta">${t("level")} ${m.level} · ${esc(natureText(m.nature))} · ${esc(m.ability || "-")}${m.hidden ? " (HA)" : ""}<br>${t("brGroup")}: ${esc(groups)}</div></div></div>
    <div class="ivh">IVs <span>${t("brTapLock")}</span></div>
    <div class="ivs">${BR_STATS.map((s, i) => `<button class="iv${m.ivs[s] === 31 ? " max" : ""}${BR.locks[k] === s ? " lock" : ""}${blocked(s) ? " off" : ""}"
      data-lock="${k}" data-stat="${s}" ${blocked(s) ? "disabled" : ""}>${short[i]}<b>${m.ivs[s] ?? 0}</b></button>`).join("")}</div>
    ${other ? "" : ""}</div>`;
}

function brOpt(key, on, title, desc, price, extra = "", disabled = false) {
  return `<div class="opt${on ? " on" : ""}${disabled ? " dis" : ""}" ${disabled ? "" : `data-opt="${key}"`}><div class="ck">${on ? "✓" : ""}</div>
    <div class="t"><b>${title}</b><small>${desc}</small>${extra}</div><div class="pr">${price}</div></div>`;
}

function brPreview(a, b, baby) {
  const short = BR_SHORT[state.lang] || BR_SHORT.es, odds = brOdds(a, b);
  const nat = BR.nature ? (BR.nature === "a" ? a : b).nature : null, fx = nat ? NATURE_FX[nat] : null;
  const stat = (i, iv) => {
    const base = (baby.stats || {})[BR_STATS[i]] || 50;
    if (!i) return 2 * base + iv + 110;
    const m = fx ? (fx[0] === i ? 1.1 : fx[1] === i ? 0.9 : 1) : 1;
    return Math.floor((2 * base + iv + 5) * m);
  };
  const lockedFrom = (s) => (BR.locks.a === s ? a : BR.locks.b === s ? b : null);
  const rows = BR_STATS.map((s, i) => {
    const o = odds[s], src = lockedFrom(s);
    let outs;
    if (src) outs = `<div class="out lockd"><b>${o[0][0]} 🔒</b><small>${t("brFrom")} ${esc(src.name)}</small></div>`;
    else if (o.length === 1) outs = `<div class="out same${o[0][0] === 31 ? " max" : ""}"><b>${o[0][0]}</b><small>${t("brSure")}</small></div>`;
    else outs = o.map(([iv, p]) => `<div class="out${iv === 31 ? " max" : ""}"><i class="fill" style="width:${Math.round(p * 100)}%"></i><b>${iv}</b><small>${+(p * 100).toFixed(1)}%</small></div>`).join("");
    const st = o.map(([iv]) => stat(i, iv));
    const mark = fx && i ? (fx[0] === i ? " ▲" : fx[1] === i ? " ▼" : "") : "";
    return `<div class="pvr2"><span class="s">${short[i]}${mark}</span><div class="outs">${outs}</div>
      <span class="v">${st.length > 1 ? `${st[0]}–${st[st.length - 1]}` : st[0]}<small>${t("level")} 100</small></span></div>`;
  }).join("");
  return `<div class="pv"><div class="pv-h">${t("brBabyIvs")} <span>${t("brOutcomes")}</span></div>${rows}
    <div class="pvnote">${t("brRule")}${nat ? "" : ` ${t("brNatureRandomNote")}`}</div></div>`;
}

function brDraw() {
  const d = BR.data, a = brMon(BR.a), b = brMon(BR.b);
  const why = a && b ? brCompat(a, b) : null;
  const ok = a && b && !why;
  const mom = ok ? (brMotherKey(a, b) === "a" ? a : b) : null, baby = mom && mom.baby;
  const genders = baby && baby.gender_rate > 0 && baby.gender_rate < 8;
  if (BR.gender && !genders) BR.gender = null;
  const fem = baby ? (baby.gender_rate / 8 * 100) : 0;
  const bill = brCost(), full = d.eggs.length >= d.incubators, poor = bill.total > d.coins;
  const opts = `<div class="opts">
    ${brOpt("nature", !!BR.nature, t("brNature"), t("brNatureDesc"), brNum(d.costs.nature),
      a && b ? `<div class="seg">${["a", "b"].map((k) => { const m = k === "a" ? a : b;
        return `<span class="${BR.nature === k ? "on" : ""}" data-nat="${k}">${esc(m.name)} · ${esc(natureText(m.nature))}</span>`; }).join("")}</div>` : "", !(a && b))}
    ${brOpt("gender", !!BR.gender, t("brGenderOpt"), baby ? (genders ? `${esc(baby.name)}: ${+(100 - fem).toFixed(1)}% ♂ · ${+fem.toFixed(1)}% ♀` : t("brGenderFixed")) : t("brGenderDesc"),
      brNum(d.costs.gender), genders ? `<div class="seg"><span class="${BR.gender === "M" ? "on" : ""}" data-gen="M">♂ ${t("brMale")}</span><span class="${BR.gender === "F" ? "on" : ""}" data-gen="F">♀ ${t("brFemale")}</span></div>` : "", !genders)}
  </div>`;
  const chips = baby ? [[BR.gender ? (BR.gender === "F" ? `♀ ${t("brFemale")}` : `♂ ${t("brMale")}`) : `🎲 ${t("brGenderOpt")}`, !!BR.gender],
                        [BR.nature ? `${esc(natureText((BR.nature === "a" ? a : b).nature))} 🔒` : `🎲 ${t("brNature")}`, !!BR.nature],
                        baby.ability ? [`🧬 ${esc(baby.ability)}${baby.ability_hidden ? " (HA)" : ""} 🔒`, true]
                          : [`🎲 ${(baby.ability_options || []).map(esc).join(" / ") || t("brAbility")}`, false], brShinyKept(a, b, baby) ? [`✨ ${t("brShinySure")} 🔒`, true] : [`✨ 1/${Number((state.me && state.me.shiny_odds) || 8192).toLocaleString(state.lang)}`, false]] : [];
  const side = ok && baby ? `<div class="sum"><div class="row1"><div class="egg big"></div><div><h3>${t("brBaby")}: ${esc(baby.name)} · ${t("level")} 1</h3>
      <div class="pvx">${chips.map(([x, lk]) => `<span class="${lk ? "lk" : ""}">${x}</span>`).join("")}</div>
      <div class="dim" style="font-size:12px;margin-top:6px">⏳ ${baby.hours} h · ${brTip(d)}</div></div></div>
      ${brPreview(a, b, baby)}
      <div class="bill">${bill.lines.map(([x, v]) => `<span>${x}</span><span>${brNum(v)}</span>`).join("")}<span class="tot">${t("brTotal")}</span><span class="tot c">${brNum(bill.total)}</span></div>
      <div class="warn">⚠️ ${brDitto(a, b) ? t("brGoneDitto").replace("{0}", esc(brDitto(a, b).name)) : t("brGone").replace("{0}", esc(a.name)).replace("{1}", esc(b.name))}</div>
      <button class="btn primary bigbtn" id="br-go" ${full || poor ? "disabled" : ""}>🥚 ${t("brBreed")} · ${brNum(bill.total)}</button>
      <div class="b-tip">${full ? t("brFull") : poor ? t("brPoor") : t("brLeft").replace("{0}", brNum(d.coins)).replace("{1}", brNum(d.coins - bill.total))}</div></div>`
    : `<div class="sum hint"><div class="egg big"></div><div>${why ? `<b>✗ ${esc(why)}</b>` : t("brPickBoth")}</div></div>`;
  $("#view").innerHTML = `<div class="breed"><div class="br-wrap">
    <div class="br-h"><div><h2>${t("breed")}</h2><div class="sub">${t("brSub")}</div></div></div>
    ${brEggs()}
    <div class="cols"><div class="br-wrap"><div class="pair">${brParent("a")}
      <div class="heart">${a && b ? (why ? `<b style="color:var(--bad);font-size:20px">✗</b>` : `<div class="egg eggi"></div>${t("brCompatible")} <b style="color:var(--good)">✓</b>`) : `<b style="font-size:20px">♥</b>`}</div>
      ${brParent("b")}</div>${opts}</div>
    <div class="side">${side}</div></div></div></div>`;
  brBind();
}

function brBind() {
  const v = $("#view");
  v.querySelectorAll("[data-pick]").forEach((x) => (x.onclick = () => brPick(x.dataset.pick)));
  v.querySelectorAll("[data-unpick]").forEach((x) => (x.onclick = () => {      // empty that parent slot
    const k = x.dataset.unpick;
    BR[k] = null; BR.locks[k] = null; if (BR.nature === k) BR.nature = null;
    brDraw();
  }));
  v.querySelectorAll("[data-lock]").forEach((x) => (x.onclick = () => {
    const k = x.dataset.lock, s = x.dataset.stat;
    BR.locks[k] = BR.locks[k] === s ? null : s;
    brDraw();
  }));
  v.querySelectorAll("[data-opt]").forEach((x) => (x.onclick = (e) => {
    if (e.target.closest("[data-nat],[data-gen]")) return;
    const k = x.dataset.opt;
    if (k === "nature") BR.nature = BR.nature ? null : "a";
    if (k === "gender") BR.gender = BR.gender ? null : "F";
    brDraw();
  }));
  v.querySelectorAll("[data-nat]").forEach((x) => (x.onclick = () => { BR.nature = x.dataset.nat; brDraw(); }));
  v.querySelectorAll("[data-gen]").forEach((x) => (x.onclick = () => { BR.gender = x.dataset.gen; brDraw(); }));
  v.querySelectorAll("[data-hatch]").forEach((x) => (x.onclick = () => brHatch(Number(x.dataset.hatch))));
  const go = $("#br-go");
  if (go) go.onclick = brStart;
  clearInterval(BR.timer);
  if (BR.data.eggs.length) BR.timer = setInterval(() => {
    if (state.tab !== "breed") { clearInterval(BR.timer); return; }
    const box = v.querySelector(".incs");
    if (box) { box.outerHTML = brEggs(); v.querySelectorAll("[data-hatch]").forEach((x) => (x.onclick = () => brHatch(Number(x.dataset.hatch)))); }
  }, 30000);
}

function brPick(k) {
  const other = brMon(BR[k === "a" ? "b" : "a"]);
  const list = BR.data.mons.filter((m) => m.id !== (other && other.id))
    .map((m) => ({ m, why: other ? brCompat(m, other) : null }))
    // compatible first; among them the hatched ones on top, the latest first (ids only grow), then the most 31s
    .sort((p, q) => (!!p.why - !!q.why) || (!!q.m.bred - !!p.m.bred) || (p.m.bred && q.m.bred ? q.m.id - p.m.id : 0)
      || ((q.m.ivs && Object.values(q.m.ivs).filter((x) => x === 31).length) - Object.values(p.m.ivs).filter((x) => x === 31).length));
  const favWarn = (m) => m.fav && m.dex !== 132;                  // a ♥ one can go in, with a warning at Breed (a ♥ Ditto stays: nothing to warn)
  const short = BR_SHORT[state.lang] || BR_SHORT.es;
  const perfect = (m) => {                                        // which stats are at 31
    const at = BR_STATS.map((s, i) => (m.ivs[s] === 31 ? short[i] : null)).filter(Boolean);
    return `<div class="br-31">${at.length ? `<b>${at.length}×31</b> ${at.map((x) => `<span>${x}</span>`).join("")}` : `<b class="none">0×31</b>`}</div>`;
  };
  const card = ({ m, why }) => `<button class="card mon br-pick${why ? " off" : ""}" data-id="${m.id}" ${why ? "disabled" : ""}>${sprite(m.sprite)}<div class="info">
      <div class="name">${esc(m.name)}${brGender(m.gender)}${m.shiny ? " ★" : ""}</div>
      <div class="muted" style="font-size:12px">${t("level")} ${m.level} · ${esc(natureText(m.nature))}${m.party ? ` · ${t("party")}` : ""}</div>
      <div style="font-size:12px">🧬 ${esc(m.ability || "-")}${m.hidden ? ` <span class="ha-tag">HA</span>` : ""}</div>
      ${perfect(m)}
      ${why ? `<div style="font-size:11px;color:var(--bad)">${esc(why)}</div>` : favWarn(m) ? `<div style="font-size:11px;color:var(--dim)">♥ ${t("brFav")}</div>` : ""}</div></button>`;
  // filters (kept between openings): text, compatible only, gender, HA, how many 31s, which stats at 31, nature, egg group, sort
  // (each parent slot keeps its own: the second one doesn't open with the first one's search)
  // every opening starts clean: no search text, no filters (nothing is remembered)
  const F = { q: "", ok: false, gender: "", ha: false, min31: 0, stats: [], nature: "", eggs: [], sort: "iv" };
  const n31 = (m) => BR_STATS.filter((s) => m.ivs[s] === 31).length;
  const names = EGG_GROUPS[state.lang] || EGG_GROUPS.es;
  const natures = [...new Set(list.map(({ m }) => m.nature).filter(Boolean))].sort();
  const groups = [...new Set(list.flatMap(({ m }) => m.groups || []))].filter((g) => names[g]).sort((a, b) => names[a].localeCompare(names[b], state.lang));
  const sel = (id, opts, cur) => `<select id="${id}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(cur) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  openSheet(`<h2 style="margin-top:0">${t("brPickParent")}</h2>
    <div class="toolbar" style="margin:6px 0"><input id="br-q" placeholder="${t("brSearch")}" value="${esc(F.q)}" style="flex:1"></div>
    <div class="br-filters">
      <button class="chip-btn${F.ok ? " on" : ""}" data-pf="ok">✓ ${t("brfOk")}</button>
      <button class="chip-btn${F.gender === "M" ? " on" : ""}" data-pf="M">♂</button>
      <button class="chip-btn${F.gender === "F" ? " on" : ""}" data-pf="F">♀</button>
      <button class="chip-btn${F.ha ? " on" : ""}" data-pf="ha">HA</button>
      ${sel("pf-min", [[0, t("brf31")], ...[1, 2, 3, 4, 5, 6].map((n) => [n, `${n}+×31`])], F.min31)}
      ${sel("pf-nat", [["", t("nature")], ...natures.map((n) => [n, natureText(n)])], F.nature)}
      ${sel("pf-sort", [["iv", t("brfSortIv")], ["level", t("bfSortLevel")], ["name", t("bfSortName")]], F.sort)}
    </div>
    ${groups.length > 1 ? `<div class="br-filters"><span class="dim" style="font-size:12px">🥚 ${t("bfEgg")}:</span>${groups.map((g) =>
      `<button class="chip-btn${F.eggs.includes(g) ? " on" : ""}" data-pegg="${esc(g)}">${esc(names[g])}</button>`).join("")}</div>` : ""}
    <div class="br-filters"><span class="dim" style="font-size:12px">${t("brfStats")}</span>${BR_STATS.map((s, i) => `<button class="chip-btn${F.stats.includes(s) ? " on" : ""}" data-pstat="${s}">${short[i]}</button>`).join("")}</div>
    <div class="dim" id="br-count" style="font-size:12px;margin:4px 0"></div>
    <div class="grid" id="br-list"></div>`);
  const bind = () => $("#br-list").querySelectorAll("[data-id]").forEach((x) => (x.onclick = () => {
    BR[k] = Number(x.dataset.id); BR.locks[k] = null; if (BR.nature === k) BR.nature = null;
    closeSheet(); brDraw();
  }));
  const paint = () => {
    const q = fold(F.q.trim());
    const shown = list.filter(({ m, why }) => (!q || [m.name, m.species, m.ability, m.nature].some((x) => fold(x || "").includes(q)))
      && (!F.ok || !why) && (!F.gender || m.gender === F.gender) && (!F.ha || m.hidden)
      && n31(m) >= F.min31 && F.stats.every((s) => m.ivs[s] === 31) && (!F.nature || m.nature === F.nature)
      && (!F.eggs.length || (m.groups || []).some((g) => F.eggs.includes(g))));      // any of the picked egg groups
    if (F.sort === "level") shown.sort((p, q2) => (!!p.why - !!q2.why) || q2.m.level - p.m.level);
    else if (F.sort === "name") shown.sort((p, q2) => (!!p.why - !!q2.why) || p.m.name.localeCompare(q2.m.name, state.lang));
    $("#br-count").textContent = `${shown.length} / ${list.length}`;
    $("#br-list").innerHTML = shown.length ? shown.map(card).join("") : `<div class="muted">${t(list.length ? "noMatch" : "brNone")}</div>`;
    bind();
  };
  paint();
  $("#br-q").oninput = () => { F.q = $("#br-q").value; paint(); };
  const sheet = $("#sheet-card");
  sheet.querySelectorAll("[data-pf]").forEach((b) => (b.onclick = () => {
    const w = b.dataset.pf;
    if (w === "ok") F.ok = !F.ok; else if (w === "ha") F.ha = !F.ha; else F.gender = F.gender === w ? "" : w;
    sheet.querySelectorAll("[data-pf]").forEach((x) => x.classList.toggle("on",
      x.dataset.pf === "ok" ? F.ok : x.dataset.pf === "ha" ? F.ha : F.gender === x.dataset.pf));
    paint();
  }));
  sheet.querySelectorAll("[data-pstat]").forEach((b) => (b.onclick = () => {
    const s = b.dataset.pstat;
    F.stats = F.stats.includes(s) ? F.stats.filter((x) => x !== s) : [...F.stats, s];
    b.classList.toggle("on", F.stats.includes(s));
    paint();
  }));
  $("#pf-min").onchange = () => { F.min31 = Number($("#pf-min").value); paint(); };
  $("#pf-nat").onchange = () => { F.nature = $("#pf-nat").value; paint(); };
  sheet.querySelectorAll("[data-pegg]").forEach((b) => (b.onclick = () => {
    const g = b.dataset.pegg;
    F.eggs = F.eggs.includes(g) ? F.eggs.filter((x) => x !== g) : [...F.eggs, g];
    b.classList.toggle("on", F.eggs.includes(g));
    paint();
  }));
  $("#pf-sort").onchange = () => { F.sort = $("#pf-sort").value; paint(); };
}

async function brStart() {
  const a = brMon(BR.a), b = brMon(BR.b);
  const keeps = brDitto(a, b);
  const ask = keeps ? t("brConfirmDitto").replace(/\{0\}/g, keeps.name) : t("brConfirm").replace("{0}", a.name).replace("{1}", b.name);
  if (!(await askConfirm(ask.replace("{2}", brNum(brCost().total))))) return;
  // a ♥ favorite that would be lost (not a Ditto: it stays) gets its own warning, one per favorite
  const favs = [a, b].filter((m) => m && m.fav && m.dex !== 132);
  for (const m of favs) if (!(await askConfirm(t("brFavWarn").replace("{0}", m.name)))) return;
  const res = await api("/api/breed/start", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ a: BR.a, b: BR.b, locks: BR.locks, nature: BR.nature, gender: BR.gender, favorites_ok: favs.length > 0 }) }).catch(() => null);
  toast((res && res.messages) || []);
  if (res && res.egg) {
    Object.assign(BR, { a: null, b: null, locks: { a: null, b: null }, nature: null, gender: null });
    state.me = await api("/api/me"); renderTop();
  }
  await showBreed();
}

async function brHatch(id) {
  const res = await api("/api/breed/hatch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ egg: id }) }).catch(() => null);
  if (!res || !res.baby) { toast((res && res.messages) || []); return; }
  const p = res.baby, short = BR_SHORT[state.lang] || BR_SHORT.es;
  openSheet(`<div class="breed hatch"><div class="egg big crack"></div>
    <div class="born">${sprite(p.sprite)}</div>
    <h2>${t("brHatched").replace("{0}", esc(p.name))}${p.shiny ? " ✨" : ""}</h2>
    <div class="muted">${brGender(p.gender)} · ${esc(natureText(p.nature))} · ${esc(p.ability)}${p.hidden ? " (HA)" : ""}</div>
    <div class="ivs">${BR_STATS.map((s, i) => `<div class="iv${p.ivs[s] === 31 ? " max" : ""}">${short[i]}<b>${p.ivs[s]}</b></div>`).join("")}</div>
    <div class="dim" style="margin-top:8px">${p.slot ? t("brToParty") : t("brToBox")}</div></div>`);
  await showBreed();
}


// ---------------------------------------------------------------------------------------------- guilds (guilds.py)
// Its own bottom-bar section: without a guild, find one (search, requests) or found one; in one, its card (level, XP),
// donations, requests (staff), members, the log, and the chat room "guild".
const GUILD = { q: "", timer: null, seq: 0 };
const guildPost = async (data) => {
  const res = await api("/api/guild", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  if (res.messages && res.messages.length) { toast(res.messages); return null; }
  if (res.notes && res.notes.length) toast(res.notes);
  state.me && api("/api/me").then((m) => { state.me = m; renderTop(); }).catch(() => {});
  return res;
};
const roleName = (r) => t(r === "leader" ? "gdLeader" : r === "officer" ? "gdOfficer" : "gdMember");

function guildLogLine(l) {
  const who = `<b>${esc(l.who || "?")}</b>`, mon = () => `<b>${esc(l.mon || "?")}${l.shiny ? " ★" : ""}</b> (${t("lvShort")} ${l.level})`;
  const txt = l.kind === "found" ? fillTpl(t("gdLogFound"), who) : l.kind === "join" ? fillTpl(t("gdLogJoin"), who)
    : l.kind === "leave" ? fillTpl(t("gdLogLeave"), who) : l.kind === "kick" ? fillTpl(t("gdLogKick"), who, `<b>${esc(l.by || "?")}</b>`)
    : l.kind === "donate" ? fillTpl(t("gdLogDonate"), who, Number(l.coins).toLocaleString(state.lang), l.xp)
    : l.kind === "role" ? fillTpl(t("gdLogRole"), who, roleName(l.role))
    : l.kind === "logo" ? fillTpl(t("gdLogLogo"), who)
    : l.kind === "rename" ? fillTpl(t("gdLogRename"), who, `<b>[${esc(l.tag || "")}] ${esc(l.name || "")}</b>`)
    : l.kind === "put_item" ? fillTpl(t("gdLogPutItem"), who, l.qty, `<b>${esc(l.item_name || l.item)}</b>`)
    : l.kind === "take_item" ? fillTpl(t("gdLogTakeItem"), who, l.qty, `<b>${esc(l.item_name || l.item)}</b>`)
    : l.kind === "put_mon" ? fillTpl(t("gdLogPutMon"), who, mon())
    : l.kind === "take_mon" ? fillTpl(t("gdLogTakeMon"), who, mon())
    : l.kind === "xp" ? fillTpl(t("gdLogXp"), l.xp, esc(t(l.why === "mission" ? "gdWhyMission" : l.why === "boss" ? "gdWhyBoss" : "gdWhyOther")))
    : l.kind === "mission" ? fillTpl(t("gdLogMission"), esc(t("gdM_" + l.mission) || l.mission), l.helpers, Number(l.coins).toLocaleString(state.lang), l.quintetos)
    : l.kind === "boss" ? fillTpl(t("gdLogBoss"), Number(l.damage).toLocaleString(state.lang), l.fighters)
    : l.kind === "boss_reward" ? fillTpl(t("gdLogBossReward"), l.rank, Number(l.coins).toLocaleString(state.lang), l.quintetos, l.fighters)
    : esc(l.kind);
  return `<div class="gd-log-l"><span>${txt}</span><span class="dim">${relTime(l.at)}</span></div>`;
}

// the week: three missions for the whole guild and the weekly boss (guild_weekly.py)
function guildWeeklyHtml(w) {
  if (!w) return "";
  const n = (v) => Number(v).toLocaleString(state.lang);
  const ms = w.missions.map((m) => `<div class="gd-ms ${m.done ? "done" : ""}"><div class="row" style="justify-content:space-between;gap:6px">
      <span>${m.done ? "✅" : "🎯"} ${esc(m.text)}</span><span class="dim" style="font-size:12px">${n(m.progress)}/${n(m.goal)}</span></div>
      <div class="gd-xp"><i style="width:${Math.min(100, Math.round((100 * m.progress) / m.goal))}%"></i></div>
      ${m.mine ? `<div class="dim" style="font-size:11px">${fillTpl(t("gdMsMine"), n(m.mine))}</div>` : ""}</div>`).join("");
  const r = w.mission_reward, b = w.boss;
  const rank = b.ranking.map((x) => `<div class="row gd-row"><b style="width:26px">${x.rank <= 3 ? ["🥇", "🥈", "🥉"][x.rank - 1] : x.rank}</b>
      <span style="flex:1;min-width:0">${guildEmblem(x, true)} <span class="gd-tag">[${esc(x.tag)}]</span> ${esc(x.name)}</span>
      <span class="dim">×${x.bars} · ${n(x.damage)}</span></div>`).join("");
  const fighters = b.fighters.map((f) => `<span class="tag">${esc(f.name)} · ${n(f.damage)}</span>`).join(" ");
  return `<div class="card"><h3 style="margin:0 0 6px">🎯 ${t("gdMissions")}</h3>
      <div class="dim" style="font-size:12px;margin-bottom:6px">${fillTpl(t("gdMsReward"), n(r.xp), n(r.coins), r.quintetos)}</div>${ms}</div>
    <div class="card gd-boss"><h3 style="margin:0 0 6px">👹 ${t("gdBoss")}</h3>
      <div class="row" style="gap:10px;align-items:center">${b.sprite ? sprite(b.sprite, "gd-boss-spr") : ""}<div style="flex:1;min-width:0">
        <div><b>${esc(b.name || "?")}</b> <span class="dim">${t("level")} ${b.level}</span> ${(b.types || []).map((ty) => chip(ty)).join(" ")}</div>
        <div class="row" style="gap:8px;align-items:center"><span class="gd-bars">×${b.bars}</span>
          <div class="gd-xp gd-hp" style="flex:1"><i style="width:${Math.round((100 * b.bar_left) / b.bar_size)}%"></i></div></div>
        <div class="dim" style="font-size:12px">${fillTpl(t("gdBossDmg"), n(b.damage))}${b.rank ? ` · ${fillTpl(t("gdBossRank"), b.rank)}` : ""}</div></div></div>
      <div class="dim" style="font-size:12px;margin:6px 0">${fillTpl(t("gdBossHint"), b.turns)}</div>
      <div class="row" style="gap:8px;flex-wrap:wrap">${b.tried ? `<span class="good">✓ ${t("gdBossTried")}</span>`
        : `<button class="btn primary" id="gd-boss-go">⚔️ ${t("gdBossFight")}</button>`}
        <button class="btn" id="gd-boss-rew">🏆 ${t("gdBossRewards")}</button></div>
      ${fighters ? `<div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:4px">${fighters}</div>` : ""}
      ${rank ? `<h3 style="margin:10px 0 4px">${t("gdBossRanking")}</h3>${rank}` : ""}</div>`;
}

function guildRewardsSheet(w) {
  const n = (v) => Number(v).toLocaleString(state.lang), rw = w.boss.rewards;
  const line = (label, x) => `<div class="row gd-row"><b style="flex:1">${label}</b><span>${n(x.coins)} <i class='coin-i'></i> · ${x.quintetos} Q · +${n(x.xp)} XP</span></div>`;
  openSheet(`<h2 style="margin-top:0">🏆 ${t("gdBossRewards")}</h2><div class="dim" style="font-size:13px;margin-bottom:8px">${t("gdBossRewardsHint")}</div>
    ${line("🥇 1", rw.ranks[1])}${line("🥈 2", rw.ranks[2])}${line("🥉 3", rw.ranks[3])}${line(t("gdBossOthers"), rw.other)}`);
}

// the guild page follows what others do (requests, joins, donations, storage, missions...): while it's open, it asks
// again every few seconds and redraws only when something changed (not while a sheet is open or a field is in use;
// last-seen times and countdowns don't count as changes)
const GD_LIVE = { sig: "", busy: false };
const guildSig = (d) => JSON.stringify(d, (k, v) => k === "seen" || k === "wait" || k === "until" ? undefined
  : k === "members" && Array.isArray(v) ? [...v].sort((a, b) => String(a.key).localeCompare(String(b.key))) : v);
setInterval(async () => {
  if (state.tab !== "guild" || document.hidden || GD_LIVE.busy || !$("#sheet").classList.contains("hidden")) return;
  const a = document.activeElement;
  if (a && $("#view").contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)) return;
  GD_LIVE.busy = true;
  try {
    const d = await api("/api/guild");
    if (state.tab === "guild" && $("#sheet").classList.contains("hidden") && guildSig(d) !== GD_LIVE.sig) {
      const y = window.scrollY; await showGuild(d); window.scrollTo(0, y);
    }
  } catch (e) { /* the next try */ } finally { GD_LIVE.busy = false; }
}, 5000);

async function showGuild(d = null) {
  d = d || await api("/api/guild");
  if (state.tab !== "guild") return;
  GD_LIVE.sig = guildSig(d);
  if (!d.guild) return guildLobby(d);
  const g = d.guild, lv = g.level, staff = d.role === "leader" || d.role === "officer", leader = d.role === "leader";
  const pct = lv.next ? Math.min(100, Math.round(((lv.xp - lv.at) / (lv.next - lv.at)) * 100)) : 100;
  const left = d.donate_max - d.donated;
  const logLine = guildLogLine;
  $("#view").innerHTML = `<div class="card gd-head">${leader ? `<button class="gd-edit" id="gd-edit" title="${t("gdEditT")}">${guildEmblem(g)}<i>✏️</i></button>` : guildEmblem(g)}<div style="flex:1;min-width:0">
      <div class="gd-name"><span class="gd-tag">[${esc(g.tag)}]</span> ${esc(g.name)}</div>
      <div class="dim">${t("gdLevel")} ${lv.level} · ${g.members}/${lv.members} ${t("gdMembersShort")} · ${t(g.open ? "gdOpen" : "gdClosed")}</div>
      <div class="gd-xp"><i style="width:${pct}%"></i></div>
      <div class="dim" style="font-size:12px">${lv.next ? `${Number(lv.xp).toLocaleString(state.lang)} / ${Number(lv.next).toLocaleString(state.lang)} XP` : `${Number(lv.xp).toLocaleString(state.lang)} XP · ${t("gdMax")}`}</div></div></div>
    <div class="card gd-clock" id="gd-clock"></div>
    ${guildWeeklyHtml(d.weekly)}
    <div class="row" style="margin:10px 0;gap:8px;flex-wrap:wrap"><button class="btn primary" id="gd-chat">💬 ${t("gdChat")}</button>
      ${leader ? `<button class="btn" id="gd-set">⚙ ${t("gdSettings")}</button>` : ""}</div>
    <div class="card"><h3 style="margin:0 0 6px">💰 ${t("gdDonate")}</h3>
      <div class="dim" style="font-size:13px">${fillTpl(t("gdDonateHint"), Number(d.donate_max).toLocaleString(state.lang), Math.round(1000 * d.xp_per_coin))}</div>
      <div class="dim" style="font-size:13px;margin-top:4px">${fillTpl(t("gdDonatedToday"), Number(d.donated).toLocaleString(state.lang), Number(d.donate_max).toLocaleString(state.lang))}</div>
      ${left > 0 ? `<div class="row" style="gap:6px;margin-top:8px;flex-wrap:wrap">${[100, 500, left].filter((v, i, a) => v <= left && a.indexOf(v) === i)
        .map((v) => `<button class="btn ${v === left ? "primary" : ""}" data-don="${v}">${Number(v).toLocaleString(state.lang)} <i class='coin-i'></i></button>`).join("")}</div>`
        : `<div class="good" style="margin-top:6px">✓ ${t("gdDonatedAll")}</div>`}</div>
    ${staff && d.requests.length ? `<div class="card"><h3 style="margin:0 0 6px">📨 ${t("gdRequests")} (${d.requests.length})</h3>
      ${d.requests.map((r) => `<div class="row gd-row"><b style="flex:1">${esc(r.name)}</b><span class="dim">${relTime(r.at)}</span>
        <button class="btn small primary" data-acc="${r.key}">${t("gdAccept")}</button><button class="btn small" data-dec="${r.key}">✕</button></div>`).join("")}</div>` : ""}
    <div class="card"><h3 style="margin:0 0 6px">👥 ${t("gdMembers")} (${g.members}/${lv.members})</h3>
      ${d.members.map((m) => `<div class="row gd-row"><div style="flex:1;min-width:0"><b class="${m.me ? "fd-me" : ""}">${esc(m.name)}</b>
          <span class="tag gd-r-${m.role}">${roleName(m.role)}</span>
          <div class="dim" style="font-size:12px">${m.seen ? relTime(m.seen) : ""}${m.donated ? ` · 💰 ${Number(m.donated).toLocaleString(state.lang)}` : ""}</div></div>
        ${staff && !m.me && m.role !== "leader" && (leader || m.role === "member") ? `<button class="btn small" data-mem="${m.key}">⋯</button>` : ""}</div>`).join("")}</div>
    <div class="card"><h3 style="margin:0 0 6px">📦 ${t("gdStorage")}</h3><div class="dim" style="font-size:12px;margin-bottom:8px">${t("gdStorageHint")}</div><div id="gd-store"><div class="dim">${t("loading")}</div></div></div>
    <div class="card"><h3 style="margin:0 0 6px">📜 ${t("gdLog")}</h3><div id="gd-log">${d.log.length ? d.log.map(logLine).join("") : `<div class="dim">-</div>`}</div></div>
    <div class="row" style="margin-top:12px"><button class="btn danger" id="gd-leave">${t("gdLeave")}</button></div>`;
  $("#gd-chat").onclick = () => openChat("guild");
  if ($("#gd-boss-go")) $("#gd-boss-go").onclick = async () => {
    await raidAct("guild");
    const r = await api("/api/raid");
    if (r.group && r.guild_boss) go("raid");          // its lobby: invite guild mates, pick a Pokemon, start
  };
  if ($("#gd-boss-rew")) $("#gd-boss-rew").onclick = () => guildRewardsSheet(d.weekly);
  state.gdWeek = d.week; guildClock(d.week);
  guildStorage();
  $("#view").querySelectorAll("[data-don]").forEach((b) => (b.onclick = async () => {
    const res = await guildPost({ action: "donate", amount: +b.dataset.don }); if (res) showGuild(res);
  }));
  $("#view").querySelectorAll("[data-acc],[data-dec]").forEach((b) => (b.onclick = async () => {
    const res = await guildPost({ action: "answer", user: b.dataset.acc || b.dataset.dec, accept: !!b.dataset.acc }); if (res) showGuild(res);
  }));
  $("#view").querySelectorAll("[data-mem]").forEach((b) => (b.onclick = () => {
    const m = d.members.find((x) => x.key === b.dataset.mem);
    const opts = [];
    if (leader && m.role === "member") opts.push(["officer", `⬆ ${t("gdMakeOfficer")}`]);
    if (leader && m.role === "officer") opts.push(["member", `⬇ ${t("gdMakeMember")}`]);
    if (leader) opts.push(["leader", `👑 ${t("gdMakeLeader")}`]);
    opts.push(["kick", `🚪 ${t("gdKick")}`]);
    openSheet(`<h2 style="margin-top:0">${esc(m.name)} <span class="tag">${roleName(m.role)}</span></h2>
      <div class="col" style="gap:8px">${opts.map(([k, l]) => `<button class="btn ${k === "kick" ? "danger" : ""}" data-op="${k}">${l}</button>`).join("")}</div>`);
    $("#sheet-card").querySelectorAll("[data-op]").forEach((o) => (o.onclick = async () => {
      const k = o.dataset.op;
      if ((k === "kick" || k === "leader") && !confirm(fillTpl(t(k === "kick" ? "gdKickAsk" : "gdLeaderAsk"), m.name))) return;
      closeSheet();
      const res = await guildPost(k === "kick" ? { action: "kick", user: m.key } : { action: "role", user: m.key, role: k });
      if (res) showGuild(res);
    }));
  }));
  if ($("#gd-edit")) $("#gd-edit").onclick = () => $("#gd-set").click();
  if ($("#gd-set")) $("#gd-set").onclick = () => {
    openSheet(`<h2 style="margin-top:0">⚙ ${t("gdSettings")}</h2>
      <h3 style="margin-top:0">${t("gdNameTag")}</h3>
      <div class="col" style="gap:8px"><input id="gd-rn-name" class="gd-in" maxlength="24" value="${esc(g.name)}" placeholder="${t("gdName")}">
        <input id="gd-rn-tag" class="gd-in" maxlength="4" value="${esc(g.tag)}" placeholder="${t("gdTagHint")}" style="text-transform:uppercase">
        <button class="btn primary" id="gd-rn-save">${t("gdRenameSave")}</button></div>
      <h3>${t("gdJoining")}</h3>
      <label class="row" style="gap:8px"><input type="checkbox" id="gd-open" ${g.open ? "checked" : ""}> ${t("gdOpenDesc")}</label>
      <h3>${t("gdEmblem")}</h3><div class="row" style="gap:10px">${guildEmblem(g)}<button class="btn" id="gd-logo-up">🖼 ${t("gdLogoUp")}</button></div>
      <div class="dim" style="font-size:12px;margin-top:4px">${t("gdLogoHint")}</div>`);
    $("#gd-rn-save").onclick = async () => {
      const res = await guildPost({ action: "rename", name: $("#gd-rn-name").value, tag: $("#gd-rn-tag").value.toUpperCase() });
      if (res) { closeSheet(); showGuild(res); }
    };
    $("#gd-open").onchange = async (e) => { const res = await guildPost({ action: "settings", open: e.target.checked }); if (res) showGuild(res); };
    $("#gd-logo-up").onclick = async () => {
      const data = await pickGuildLogo(); if (!data) return;
      closeSheet(); const res = await guildPost({ action: "logo", data }); if (res) showGuild(res);
    };
  };
  $("#gd-leave").onclick = async () => {
    if (!confirm(t(leader && g.members === 1 ? "gdCloseAsk" : "gdLeaveAsk"))) return;
    const res = await guildPost({ action: "leave" }); if (res) showGuild(res);
  };
}

// the guild's weekly clock: before WEEKLY_START a countdown to the missions and the boss, then the week's end
function guildClock(w) {
  const el = $("#gd-clock");
  if (!el || !w) return;
  const left = Math.max(0, w.until - Date.now() / 1000), d = Math.floor(left / 86400), h = Math.floor(left % 86400 / 3600),
    m = Math.floor(left % 3600 / 60), s = Math.floor(left % 60);
  const txt = `${d ? `${d}d ` : ""}${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  el.innerHTML = w.started ? `🗓️ ${fillTpl(t("gdWeekEnds"), w.n + 1, `<b>${txt}</b>`)}`
    : `⏳ ${t("gdWeeklySoon")} <b>${txt}</b><div class="dim" style="font-size:12px;margin-top:2px">${t("gdWeeklyWhat")}</div>`;
  if (left <= 0 && !state.gdClockReload) { state.gdClockReload = true; setTimeout(() => { state.gdClockReload = false; if (state.tab === "guild") showGuild(); }, 1500); }
}
setInterval(() => { if (state.tab === "guild" && state.gdWeek) guildClock(state.gdWeek); }, 1000);

// the storage: items (one slot per kind) and Pokemon; anyone puts in and takes out, the log says who
const GSTORE = { tab: "items" };
async function guildStorage(data = null) {
  const box = $("#gd-store");
  if (!box) return;
  const d = data || await api("/api/guild?storage=1").catch(() => null);
  if (!d || !d.caps || !$("#gd-store")) return;
  const tab = (k, n, cap, label) => `<button class="pill ${GSTORE.tab === k ? "on" : ""}" data-gst="${k}">${label} ${n}/${cap}</button>`;
  const items = d.items.map((i) => `<div class="row gd-row"><img class="gd-ico" src="${esc(i.icon)}" alt=""><div style="flex:1;min-width:0"><b>${esc(i.name)}</b>
      ${i.rarity ? `<span class="rar r-${i.rarity}">${esc(i.rarity_name || "")}</span>` : ""}<div class="dim" style="font-size:12px">×${i.qty}</div></div>
      <button class="btn small" data-take="${esc(i.slug)}">${t("gdTake")}</button></div>`).join("") || `<div class="dim">${t("gdEmptyItems")}</div>`;
  const mons = d.mons.length ? `<div class="grid">${d.mons.map((m, n) => `<button class="card mon" data-gmon="${n}">${sprite(m.sprite)}<div class="info">
      <div class="name">${esc(m.name)}${m.shiny ? " ★" : ""}</div><div class="muted" style="font-size:12px">${t("level")} ${m.level} · ${fillTpl(t("gdPutBy"), esc(m.by))}</div></div></button>`).join("")}</div>`
    : `<div class="dim">${t("gdEmptyMons")}</div>`;
  box.innerHTML = `<div class="row" style="gap:6px;margin-bottom:8px">${tab("items", d.items.length, d.caps.items, `🎒 ${t("gdItems")}`)}${tab("mons", d.mons.length, d.caps.mons, `🐾 ${t("gdMons")}`)}</div>
    ${GSTORE.tab === "items" ? items : mons}
    <div class="row" style="margin-top:10px"><button class="btn primary" id="gd-put">＋ ${t(GSTORE.tab === "items" ? "gdPutItem" : "gdPutMon")}</button></div>`;
  box.querySelectorAll("[data-gst]").forEach((b) => (b.onclick = () => { GSTORE.tab = b.dataset.gst; guildStorage(d); }));
  const send = async (body) => { const r = await guildPost(body); if (r && r.storage) { guildStorage(r.storage); showGuildLog(); } return r; };
  box.querySelectorAll("[data-take]").forEach((b) => (b.onclick = () => {
    const it = d.items.find((x) => x.slug === b.dataset.take);
    qtySheet(it, it.qty, "gdTake", (q) => send({ action: "take_item", item: it.slug, qty: q }));
  }));
  box.querySelectorAll("[data-gmon]").forEach((b) => (b.onclick = () => {
    const m = d.mons[Number(b.dataset.gmon)];
    openSheet(monInfoHtml(chatMonFull(m)) + `<div class="dim" style="margin-top:8px">${fillTpl(t("gdPutBy"), esc(m.by))} · ${relTime(m.at)}</div>
      <div class="row" style="margin-top:10px"><button class="btn primary" id="gd-takemon">${t("gdTakeMon")}</button></div>`);
    $("#gd-takemon").onclick = async () => { closeSheet(); await send({ action: "take_mon", stored: m.stored }); };
  }));
  $("#gd-put").onclick = async () => {
    if (GSTORE.tab === "mons") return pickAnyMon((where, id) => send({ action: "put_mon", mon: id }));
    const bag = await api("/api/bag");
    const ok = (bag.items || []).filter((i) => (i.sellable || i.quick_price) && i.owned > 0);
    openSheet(`<h2 style="margin-top:0">${t("gdPutItem")}</h2><input id="gd-iq" class="search" placeholder="${t("search")}" style="width:100%;margin-bottom:8px">
      <div id="gd-ilist">${ok.map((i) => `<button class="row gd-row gd-pick" data-pi="${esc(i.slug)}" data-n="${esc(fold(i.name))}"><img class="gd-ico" src="${esc(i.icon)}" alt="">
        <b style="flex:1;text-align:left">${esc(i.name)}</b><span class="dim">×${i.owned}</span></button>`).join("") || `<div class="dim">${t("gdNoBagItems")}</div>`}</div>`);
    $("#gd-iq").oninput = () => { const q = fold($("#gd-iq").value.trim()); $("#gd-ilist").querySelectorAll("[data-pi]").forEach((x) => (x.style.display = !q || x.dataset.n.includes(q) ? "" : "none")); };
    $("#sheet-card").querySelectorAll("[data-pi]").forEach((x) => (x.onclick = () => {
      const it = ok.find((i) => i.slug === x.dataset.pi);
      qtySheet(it, it.owned, "gdPut", (q) => send({ action: "put_item", item: it.slug, qty: q }));
    }));
  };
}

// how many (1..max) of an item, then `go(qty)`
function qtySheet(it, max, verb, go) {
  openSheet(`<div class="row" style="gap:10px"><img class="gd-ico" src="${esc(it.icon)}" alt=""><h2 style="margin:0">${esc(it.name)}</h2></div>
    <div class="row" style="gap:8px;margin-top:12px"><input id="gd-qty" type="number" min="1" max="${max}" value="${max}" style="width:110px">
      <span class="dim">/ ${max}</span><button class="btn primary" id="gd-qgo">${t(verb)}</button></div>`);
  $("#gd-qgo").onclick = () => { const q = Math.max(1, Math.min(max, parseInt($("#gd-qty").value, 10) || 0)); closeSheet(); go(q); };
}

async function showGuildLog() {
  const d = await api("/api/guild").catch(() => null);
  if (d && d.guild && $("#gd-log")) $("#gd-log").innerHTML = d.log.length ? d.log.map(guildLogLine).join("") : `<div class="dim">-</div>`;
}

// A guild's emblem: the picture its leader uploaded, else its tag on a badge.
function guildEmblem(g, sm) {
  return g.logo ? `<img class="gd-logo${sm ? " sm" : ""}" src="/api/guild/logo/${g.id}?v=${g.logo}" alt="">`
    : `<span class="gd-logo none${sm ? " sm" : ""}">${esc(g.tag || "?")}</span>`;
}

// Lets the player pick a picture from the device and shrinks it to a small WebP (the server stores it as a PNG).
// the emblem's square: drag the picture to place it, zoom with the slider, the wheel or two fingers; it starts covering
// the square (the zoom can go down to the whole picture, the rest left transparent). Gives a 128x128 picture or null.
function cropLogo(img) {
  return new Promise((done) => {
    const B = 240, W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
    const fit = Math.min(B / W, B / H), cover = Math.max(B / W, B / H);
    let sc = cover, x = (B - W * sc) / 2, y = (B - H * sc) / 2;
    openSheet(`<h2 style="margin-top:0">${t("cropTitle")}</h2>
      <div class="crop-box" id="crop-box"><img src="${img.src}" alt="" draggable="false"></div>
      <input type="range" id="crop-zoom" min="0" max="1000" value="${Math.round(1000 * Math.log(cover / fit) / Math.log(4 * cover / fit))}" class="crop-zoom">
      <div class="dim" style="font-size:12px">${t("cropHint")}</div>
      <div class="row" style="gap:8px;margin-top:10px"><button class="btn" id="crop-no">${t("cropCancel")}</button>
        <button class="btn primary" id="crop-ok">${t("cropUse")}</button></div>`);
    const box = $("#crop-box"), pic = box.querySelector("img"), zoom = $("#crop-zoom");
    const clamp = () => {
      const w = W * sc, h = H * sc;
      x = w >= B ? Math.min(0, Math.max(B - w, x)) : Math.max(0, Math.min(B - w, x));
      y = h >= B ? Math.min(0, Math.max(B - h, y)) : Math.max(0, Math.min(B - h, y));
      pic.style.width = `${w}px`; pic.style.height = `${h}px`; pic.style.transform = `translate(${x}px, ${y}px)`;
    };
    const zoomTo = (n, cx = B / 2, cy = B / 2) => {          // keep the point under (cx, cy) where it is
      n = Math.max(fit, Math.min(4 * cover, n));
      x = cx - (cx - x) * n / sc; y = cy - (cy - y) * n / sc; sc = n; clamp();
      zoom.value = Math.round(1000 * Math.log(sc / fit) / Math.log(4 * cover / fit));
    };
    zoom.oninput = () => zoomTo(fit * Math.pow(4 * cover / fit, zoom.value / 1000));
    box.onwheel = (e) => { e.preventDefault(); const r = box.getBoundingClientRect(); zoomTo(sc * (e.deltaY < 0 ? 1.1 : 1 / 1.1), e.clientX - r.left, e.clientY - r.top); };
    const pts = new Map(); let pinch = 0;
    box.onpointerdown = (e) => { box.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); pinch = 0; };
    box.onpointermove = (e) => {
      const old = pts.get(e.pointerId); if (!old) return;
      pts.set(e.pointerId, [e.clientX, e.clientY]);
      if (pts.size === 1) { x += e.clientX - old[0]; y += e.clientY - old[1]; clamp(); return; }
      const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), r = box.getBoundingClientRect();
      if (pinch) zoomTo(sc * d / pinch, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top);
      pinch = d;
    };
    box.onpointerup = box.onpointercancel = (e) => { pts.delete(e.pointerId); pinch = 0; };
    $("#crop-no").onclick = () => { closeSheet(); done(null); };
    $("#sheet-card .close").onclick = () => { closeSheet(); done(null); };
    $("#crop-ok").onclick = () => {
      const c = document.createElement("canvas"), k = 128 / B;
      c.width = c.height = 128;
      const g = c.getContext("2d"); g.imageSmoothingQuality = "high";
      g.drawImage(img, x * k, y * k, W * sc * k, H * sc * k);
      let data = c.toDataURL("image/webp", 0.9);
      if (!data.startsWith("data:image/webp")) data = c.toDataURL("image/png");
      closeSheet(); done(data);
    };
    clamp();
  });
}

function pickGuildLogo() {
  return new Promise((done) => {
    const inp = document.createElement("input");
    inp.type = "file"; inp.accept = "image/*";
    inp.onchange = () => {
      const f = inp.files && inp.files[0];
      if (!f) return done(null);
      const url = URL.createObjectURL(f), img = new Image();
      img.onload = () => cropLogo(img).then((data) => { URL.revokeObjectURL(url); done(data); });
      img.onerror = () => { URL.revokeObjectURL(url); toast(t("gdLogoBad")); done(null); };
      img.src = url;
    };
    inp.click();
  });
}

function guildLobby(d) {
  const hours = Math.ceil((d.wait || 0) / 3600);
  $("#view").innerHTML = `<div class="card"><h2 style="margin-top:0">🏰 ${t("gdTitle")}</h2><div class="dim">${t("gdWhat")}</div>
      ${d.wait ? `<div class="bad" style="margin-top:8px">${fillTpl(t("gdWait"), hours)}</div>` : ""}</div>
    ${d.requests.length ? `<div class="card"><h3 style="margin:0 0 6px">📨 ${t("gdMyRequests")}</h3>${d.requests.map((g) => `<div class="row gd-row">
      ${guildEmblem(g, true)}<b style="flex:1">[${esc(g.tag)}] ${esc(g.name)}</b>
      <button class="btn small" data-cancel="${g.id}">${t("gdCancel")}</button></div>`).join("")}</div>` : ""}
    <div class="card"><h3 style="margin:0 0 6px">🔎 ${t("gdFind")}</h3>
      <input id="gd-q" class="search" placeholder="${t("gdSearch")}" value="${esc(GUILD.q)}" style="width:100%"><div id="gd-list" style="margin-top:8px"></div></div>
    <div class="card"><h3 style="margin:0 0 6px">✨ ${t("gdFound")}</h3>
      <div class="dim" style="font-size:13px">${fillTpl(t("gdFoundCost"), Number(d.found_cost).toLocaleString(state.lang))}</div>
      <div class="col" style="gap:8px;margin-top:8px">
        <input id="gd-name" class="gd-in" maxlength="24" placeholder="${t("gdName")}">
        <input id="gd-tag" class="gd-in" maxlength="4" placeholder="${t("gdTagHint")}" style="text-transform:uppercase">
        <div class="row" style="gap:10px"><span id="gd-logo-prev"><span class="gd-logo none">?</span></span>
          <button class="btn" id="gd-logo-pick" type="button">🖼 ${t("gdLogoPick")}</button></div>
        <div class="dim" style="font-size:12px">${t("gdLogoHint")}</div>
        <button class="btn primary" id="gd-found" ${d.coins < d.found_cost ? "disabled" : ""}>${fillTpl(t("gdFoundBtn"), Number(d.found_cost).toLocaleString(state.lang))}</button></div></div>`;
  let logo = null;
  $("#gd-logo-pick").onclick = async () => {
    const data = await pickGuildLogo(); if (!data) return;
    logo = data; $("#gd-logo-prev").innerHTML = `<img class="gd-logo" src="${data}" alt="">`;
  };
  $("#gd-found").onclick = async () => {
    let res = await guildPost({ action: "found", name: $("#gd-name").value, tag: $("#gd-tag").value });
    if (res && logo) res = (await guildPost({ action: "logo", data: logo })) || res;
    if (res) showGuild(res);
  };
  $("#view").querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = async () => {
    const res = await guildPost({ action: "cancel", guild: +b.dataset.cancel }); if (res) showGuild(res);
  }));
  const list = async () => {
    const mine = ++GUILD.seq;
    const res = await api(`/api/guild?browse=${encodeURIComponent(GUILD.q)}`).catch(() => null);
    if (!res || mine !== GUILD.seq || !$("#gd-list")) return;
    const asked = new Set(d.requests.map((g) => g.id));
    $("#gd-list").innerHTML = res.guilds.length ? res.guilds.map((g) => `<div class="row gd-row">${guildEmblem(g, true)}
        <div style="flex:1;min-width:0"><b>[${esc(g.tag)}] ${esc(g.name)}</b><div class="dim" style="font-size:12px">${t("gdLevel")} ${g.level} · ${g.members}/${g.cap} · ${t(g.open ? "gdOpen" : "gdClosed")}</div></div>
        ${asked.has(g.id) ? `<span class="dim">${t("gdAsked")}</span>` : g.members >= g.cap ? `<span class="dim">${t("gdFull")}</span>`
          : `<button class="btn small primary" data-join="${g.id}" ${d.wait ? "disabled" : ""}>${t(g.open ? "gdJoin" : "gdAsk")}</button>`}</div>`).join("")
      : `<div class="dim">${t("gdNone")}</div>`;
    $("#gd-list").querySelectorAll("[data-join]").forEach((b) => (b.onclick = async () => {
      const r = await guildPost({ action: "request", guild: +b.dataset.join }); if (r) showGuild(r);
    }));
  };
  $("#gd-q").oninput = () => { GUILD.q = $("#gd-q").value.trim(); clearTimeout(GUILD.timer); GUILD.timer = setTimeout(list, 300); };
  list();
}

const VIEWS = { guild: showGuild, czLobby: showCasino, czRoulette: showCasino, czSlots: showCasino, czBlackjack: showCasino, czPoker: showCasino, breed: showBreed, profile: showProfile, party: showParty, box: showBox, fight: showFight, raid: showRaid, missions: showMissions, training: showTraining, versus: showVersus, friends: showFriends,
                dex: showDex, info: showInfo, pass: showPass, assistant: showAssistant, shop: showShop, bag: showBag, badges: showBadges, dev: showDev };

// the bottom bar: six sections; a section with more than one page shows its pages as a row under the top bar
const TAB_GROUPS = { home: ["profile"], team: ["party", "box", "breed", "bag", "training", "badges", "dex"], play: ["fight", "raid", "versus"], guild: ["guild"],
                     casino: ["czLobby", "czRoulette", "czSlots", "czBlackjack", "czPoker"],
                     market: ["shop"], goals: ["missions", "pass"], more: ["friends", "info", "assistant", "dev"] };
const TAB_ORDER = Object.keys(TAB_GROUPS);
const NAV_ICON = { home: "🏠", team: "🎒", play: "⚔️", guild: "🏰", casino: "🎰", market: `<img class="nimg" src="/static/coins.svg" alt="">`, goals: "📜", more: "✨" };
const groupOf = (tab) => TAB_ORDER.find((g) => TAB_GROUPS[g].includes(tab));
const pagesOf = (g) => TAB_GROUPS[g].filter((k) => k !== "dev" || (state.me && state.me.dev));

// the countdown to point zero (the bot's official start: everything is reset then): one line under the top bar
function resetBanner() {
  const el = $("#season");
  if (!el) return;
  const at = state.me && state.me.reset_at;
  if (!at || at <= Date.now() / 1000) {
    el.classList.add("hidden");
    if (at && !state.resetSeen) afterReset();
    return;
  }
  el.classList.remove("hidden");
  if (!el.onclick) el.onclick = () => el.classList.toggle("open");      // the explanation, cut to one line, opens on a tap
  const left = Math.max(0, at - Date.now() / 1000), d = Math.floor(left / 86400), h = Math.floor(left % 86400 / 3600),
    m = Math.floor(left % 3600 / 60), s = Math.floor(left % 60);
  el.innerHTML = `<span class="sdot"></span><span class="stx">${t("resetIn")} <b>${d ? `${d}d ` : ""}${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}</b>
    <span class="dim">· ${t("resetWhat")}</span></span>`;
}
setInterval(resetBanner, 1000);

// a page left open over point zero: once the bot is back (it restarts right after the wipe), everyone registers again
function afterReset() {
  state.resetSeen = true;
  const check = async () => {
    try {
      const me = await api("/api/me");
      if (me && me.registered === false) {
        state.me = me;
        closeSheet();
        $("#topbar").innerHTML = `<div class="brand">Quintetmon</div>`;
        $("#subtabs").classList.add("hidden");
        return showWelcome();
      }
      if (me && me.registered && !me.reset_at) { state.me.reset_at = null; return; }    // (already registered again)
    } catch (e) { /* the bot is restarting */ }
    setTimeout(check, 30 * 1000);
  };
  setTimeout(check, 20 * 1000 + Math.random() * 20 * 1000);          // not everyone at the same second
}

// the top bar: the trainer (a tap: Home), their coins
function renderTop() {
  const me = state.me, el = $("#topbar");
  if (!el || !me || !me.registered) return;
  const fresh = (me.new_titles || []).filter((x) => !(state.toldTitles = state.toldTitles || new Set()).has(x.key));
  if (fresh.length) {                                    // a task done: tell them once
    fresh.forEach((x) => state.toldTitles.add(x.key));
    toast(fresh.map((x) => `🏷️ ${t("titleNew")}: ${titleName(x)}`));
  }
  el.innerHTML = `<button class="tb-av" id="tb-av" title="${t("nav_home")}">${me.avatar ? `<img src="/api/trainer/${esc(me.avatar)}.png" alt="">` : "<span>👤</span>"}</button>
    <div class="tb-who"><b>${me.guild_tag ? `<span class="gd-tag">[${esc(me.guild_tag)}]</span> ` : ""}${esc(me.name)}</b><span>${me.rank ? `Elo ${me.rank.rating} · ` : ""}${(me.counts && me.counts.species) || 0} ${t("speciesShort")}</span></div>
    <div class="tb-coins tb-q" title="Quintetos"><img src="/static/quinteto.svg" alt="">${Number(me.quintetos || 0).toLocaleString(state.lang)}</div>
    <div class="tb-coins" title="${t("coinsWord")}"><i></i>${Number(me.coins || 0).toLocaleString(state.lang)}</div>`;
  $("#tb-av").onclick = () => { music.stop(); go("profile"); };
}

function renderTabs() {
  const current = groupOf(state.tab) || state.tab, me = state.me || {}, now = Date.now() / 1000;
  const dots = { goals: (me.daily_next !== undefined && (!me.daily_next || me.daily_next <= now)) || !!(me.vote && (!me.vote.next || me.vote.next <= now)),
                 more: ((state.friends && state.friends.incoming) || []).length };
  $("#tabs").innerHTML = TAB_ORDER.map((g) => `<button data-tab="${g}" class="${g === current ? "on" : ""}"><span class="ni">${NAV_ICON[g]}</span>
    <span class="nl">${t("nav_" + g)}</span>${dots[g] ? `<span class="nd">${dots[g] === true ? "" : dots[g]}</span>` : ""}</button>`).join("");
  $("#tabs").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    music.stop();
    const g = b.dataset.tab;
    go(pagesOf(g).includes((state.lastSub || {})[g]) ? state.lastSub[g] : pagesOf(g)[0]);
  }));
  const sub = $("#subtabs"), group = groupOf(state.tab), pages = group ? pagesOf(group) : [];
  renderTop();
  if (!sub) return;
  sub.classList.toggle("hidden", pages.length < 2);
  sub.innerHTML = pages.length < 2 ? "" : pages.map((k) => `<button data-sub="${k}" class="${k === state.tab ? "on" : ""}">${t(k)}</button>`).join("");
  sub.querySelectorAll("[data-sub]").forEach((b) => b.addEventListener("click", () => go(b.dataset.sub)));
  const on = sub.querySelector(".on");
  if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function refreshView() { VIEWS[state.tab]().catch((e) => console.error(e)); }

async function go(tab) {
  cancelNext();                                   // leaving the battle: the next one waits until you come back
  clearInterval(state.raidPoll); clearInterval(state.raidClock);
  state.playing = null;
  state.tab = tab;
  if (groupOf(tab)) (state.lastSub = state.lastSub || {})[groupOf(tab)] = tab;     // a group's tab remembers its last page
  renderTabs();
  closeSheet();
  try { await VIEWS[tab](); } catch (e) { console.error(e); $("#view").innerHTML = `<div class="center muted">${esc(e.message)}</div>`; }
}

async function main() {
  $("#sheet").addEventListener("click", (e) => { if (e.target.id === "sheet") dismissSheet(); });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("#sheet").classList.contains("hidden")) dismissSheet(); else if (CHAT.open) closeChat();
  });
  let ok = false;
  try { ok = await login(); } catch (e) { console.error(e); $("#boot").textContent = t("loginFailed"); return; }
  if (!ok) return showSignIn();
  setupPush();                                             // the Android app: alerts as push notifications
  state.me = await api("/api/me");
  state.lang = state.me.lang === "en" ? "en" : "es";
  document.documentElement.lang = state.lang;
  setupDesktopAlerts();                                    // the Windows app: alerts as Windows notifications
  if (!state.me.registered) return showWelcome();
  if (state.me.needs_starter) return showStarters();
  await go("profile");
  checkAppUpdate();               // the Android app: a newer APK at /app? (after the first screen: changing tabs closes panels)
  chatButton();
  setInterval(lobbyPing, 6000); lobbyPing();
  try { if (sessionStorage.getItem("qm_updated")) { sessionStorage.removeItem("qm_updated"); toast([t("noticeUpdated")]); } } catch {}
  setInterval(pollPlay, 2500);
}

main();

// The Box's page size follows the window: a resize that changes how many fit in a row loads the page again.
let boxResizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(boxResizeTimer);
  boxResizeTimer = setTimeout(() => { if (state.tab === "box" && $("#box-body") && boxPerPage() !== state.boxPer) loadBox(); }, 250);
});
