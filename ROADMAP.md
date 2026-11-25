# Roadmap

Ideas para más adelante, con notas sobre lo que ya existe y lo que hay que decidir antes de empezar.

## 1. Líderes de gimnasio reales por servidor

Cada servidor tiene un líder por tipo, que es una persona real, solo puede usar equipos monotipo y lo administran los admins de cada servidor.

**Lo nuevo:**
- Una opción de admin del servidor para nombrar un líder por tipo.
- Validar el equipo monotipo al empezar cada combate, con cuidado con las formas, la tera (si se añade) y las megas que cambian de tipo.
- Medallas por servidor, separadas de las regionales.
- Se apoya en el PvP que ya existe.

**A resolver:** que el líder no esté conectado cuando lo retan. Opciones:
- Una cola de retos con aviso al líder.
- Un plazo para aceptar.
- Si no responde, que el reto lo pelee la IA con el equipo registrado del líder.

## 2. Más jefes mundiales: entrenadores icónicos

Ya existe el sistema de jefes mundiales (ver "Hecho"); falta sumar jefes. La idea es usar entrenadores icónicos de los
juegos, cada uno con su equipo característico en versión competitiva y a nivel 100. Por ejemplo:

- **Red** (Monte Plateado): Pikachu, Lapras, Snorlax, Venusaur, Charizard, Blastoise.
- **Cynthia** (Campeona de Sinnoh): Garchomp, Spiritomb, Lucario, Milotic, Togekiss, Roserade.
- Otros candidatos: Blue, Lance, Steven, Leon, N, Giovanni, Geeta.

**Lo que ya sirve:** todo. Cada jefe es una entrada en `BOSSES` (`pokebot/bosses.py`) con su equipo pegado en formato
Showdown (pokepast.es), su nivel y su nombre. El que aparece cada día se elige al azar entre todos, y
`!spawnboss <clave>` permite probar uno concreto.

**A decidir:**
- Los equipos: los del juego original, versiones competitivas o una mezcla (por ejemplo, el equipo de Red con sets
  competitivos y teras pensadas).
- Si algunos jefes son más difíciles que otros, con mejores objetos de recompensa (o uno especial propio).
- Si se muestra la imagen del entrenador en el aviso y en la vista previa del equipo. Mejor evitar arte oficial,
  igual que con el resto del bot.

## 3. Base de datos más rápida (cuando haga falta)

Hoy el bot usa **SQLite** (un archivo, `pokemon_bot.db`, en modo WAL). Para el tamaño actual alcanza y sobra, es simple
y el backup es mandar ese archivo. El cambio lógico a futuro es **PostgreSQL**.

**Cuándo hace falta (señales):**
- Aparece `database is locked` en la consola, o los comandos tardan cuando hay mucha gente jugando a la vez.
- El bot pasa a correr en **varios procesos** (por ejemplo, shards repartidos en varias máquinas, o el servidor web de
  la Activity aparte del bot): SQLite es un archivo local y no se comparte bien entre procesos o máquinas.
- Cientos de servidores con muchos combates y capturas por minuto.

**Lo que ya ayuda:** todo pasa por `db()` en `pokebot/database.py`, así que hay un solo lugar donde cambiar la conexión.

**Lo que habría que hacer:**
- Elegir dónde alojar PostgreSQL (en la misma PC o un servicio aparte) y guardar la conexión en el `.env`.
- Adaptar las consultas que son propias de SQLite (`INSERT OR REPLACE`, `INSERT OR IGNORE`, `PRAGMA`...) y los tipos.
- Un script que copie todos los datos actuales de SQLite a PostgreSQL, probado antes con una copia.
- Cambiar el backup diario por DM (hoy manda el archivo `.db`) por un volcado de PostgreSQL.
- Correr todos los tests contra PostgreSQL antes de migrar el bot real.

## 4. Tipo destacado del día en la exploración (shiny potenciado)

Cada día hay un tipo destacado que rota solo, por ejemplo hoy el tipo Hada. Explorando ese tipo, la probabilidad de
shiny es mayor. El resto de tipos queda igual, así la gente prueba rutas distintas cada día.

**Lo que ya sirve:** explorar por tipo (en la Actividad, en bucle), la tirada de shiny al generar el salvaje y el
multiplicador de shiny que ya usan las misiones (`MISSION_SHINY`, x3), que muestra cómo sumarlo.

**Lo nuevo:**
- Elegir el tipo del día a partir de la fecha (sin guardar nada: el mismo para todos, cambia a medianoche).
- Aplicar el multiplicador de shiny solo en ese tipo.
- Mostrarlo en la Actividad (pestaña Combatir, junto a los tipos) y quizás como aviso por MD a quien lo active.

**A decidir:**
- ¿Cuánto más? (por ejemplo, x3 o x5).
- ¿Rota en un orden fijo (los 18 tipos en ciclo) o al azar sin repetir hasta pasar por todos?
- ¿A qué hora cambia? (medianoche de qué zona horaria).

## 5. Alto Mando y otras regiones

Los gimnasios de Kanto ya están (ver "Hecho"). Falta el Alto Mando de Kanto, que llevaría el nivel máximo de los
salvajes a 100, y después las otras regiones con sus 8 gimnasios y su Alto Mando.

**Lo que ya sirve:** el flujo de gimnasio (`gyms.py`, `gym_teams.py`), las revanchas diarias con botín, la IA que
planifica y `!testgym` para probar sin recompensas.

**A decidir:** si el Alto Mando se pelea seguido (los 4 y el campeón sin curar entre medio, como en los juegos) y qué da.

## 6. Pendientes chicos

- **Captadores de tipo y de nivel al explorar** (efectos fuera de combate que todavía no están): Static / Pararrayos
  (más Eléctricos), Imán (más Acero), Absorbe Fuego, Colector, Cosecha, e Intimidación / Vista Lince / Entusiasmo /
  Presión (nivel de los salvajes). Ya están Pickup, Ojo Compuesto, Super Suerte, Sincronía y Gran Encanto.
- **Comprobar en la Actividad** cómo se ven Comandante (Tatsugiri dentro de Dondozo) e Ilusión (Zoroark disfrazado):
  funcionan y tienen tests, pero no se miraron en el navegador.
- **Ranked trabado sin puntos:** falta el log de la consola de la vez que pasó para encontrar la causa.
- **Más pisos y jefes de incursión:** los pisos usan los Pokémon de la ventana; se podrían sumar incursiones especiales
  (eventos de un legendario concreto, 6 o 7 estrellas).

## Orden recomendado

1. **Tipo destacado del día:** rápido de hacer y da un motivo para volver cada día.
2. **Más jefes mundiales:** solo hace falta el equipo de cada uno.
3. **Alto Mando de Kanto**, y después las otras regiones.
4. **Pendientes chicos**, cuando haya un rato.
5. **Al final los líderes de gimnasio reales:** es lo que más depende de las personas y de la moderación de cada servidor.
6. **PostgreSQL:** solo cuando aparezcan las señales de la sección 3.

## Hecho

- **Rankeds** con cola global, Elo, rangos y temporadas mensuales.
- **Jefes mundiales:** uno al día a una hora al azar, durante 2 horas, con un intento por jugador, nivel 100 y un objeto
  de recompensa (épico 80 % / legendario 20 %). Primer jefe: el Primordial Champion.
- **IA que planifica:** conoce el movimiento del jugador, usa las tiradas reales de daño y simula sus opciones; los jefes
  planifican 9 turnos y buscan la victoria más rápida. Evalúa enfrentamientos, condiciones de victoria y sacrificios.
- **Vista previa de equipos** y elección del Pokémon inicial en PvP, rankeds y jefes, con Poké Balls del equipo en la pantalla
  de combate.
- **Rocas de clima y Terrain Extender** (clima y campo de 8 turnos).
- **Gimnasios de Kanto:** los 8 líderes, sin orden obligatorio. La medalla se pelea contra los Pokémon del líder a nivel
  creciente; después, una revancha diaria con equipo legendario que da un objeto (poco común 40 / raro 35 / épico 18 /
  legendario 7). Cada medalla sube el nivel máximo de los salvajes (60 → 92 con las 8) y la probabilidad de raros.
  Aviso por MD cuando la revancha se renueva.
- **Movimientos Z:** los 18 cristales de tipo y los 17 de especie, Movimientos Z de estado con su bonificación, un uso por
  combate y entrenador; quien lleva un Cristal Z no puede teracristalizar. Los jefes también pueden usar uno.
- **Teracristalización** fiel a los juegos (incluidos Stellar, Ogerpon y Terapagos): una vez por combate, nunca en un
  Pokémon con Megapiedra; mega y tera pueden usarse en el mismo combate en Pokémon distintos.
- **La Actividad de Discord es el juego:** Jugador (perfil, equipo, caja, mochila con categorías, entrenamiento de EVs),
  Combatir, Incursión, Misiones, Mercado, Versus (desafíos, ranked, intercambios, invitar a cualquiera por MD) y Pokédex.
  Discord conserva `/play`, el comando de admin y `!reload`. Se abre también en MD y grupos. Panel de desarrollador.
- **Animaciones en los combates (Actividad):** combate dibujado en vivo estilo Showdown con reproducción del turno: ataques,
  fallos, barras de vida que siguen al texto, cambios de estadísticas en bloques, estados, cartel de habilidad con sonido,
  megaevolución, teracristalización, trampas, pantallas y Sustituto dibujados, lanzamiento y sacudidas de la Poké Ball,
  debilitamiento y efectos de sonido. Registro completo con el daño en % de la vida.
- **Incursiones estilo Escarlata/Púrpura:** de 1 a 5 estrellas, varios pisos por incursión, una por ventana de 3 horas
  (abierta 50 minutos), equipos de 4 con bots en los lugares vacíos y cola global. Un solo combate 4 contra 1 por piso:
  todos eligen y se resuelve el turno, el jefe actúa dos veces, escudo tera (que se rompe con daño), Orbe Tera una vez
  por piso, ánimos (3 por piso), megas y Movimientos Z, acciones extra del jefe al 75 % y 35 %. Un debilitado pierde
  una sola acción y vuelve curado; cada debilitamiento resta un turno al límite (15 por piso). Movimientos y habilidades
  entre compañeros: Señuelo, Polvo Ira, Foco, Refuerzo, Vasta Guardia, Anticipo, Cede Paso, Último Lugar, Instrucción,
  Ánimo Dragón, Intimidación del jefe a todo el equipo, Telepatía, Comandante, Coestrella, Hospitalidad, Medicina
  Curiosa, Simbiosis, Velo Flor, Receptor. Pantalla con arena, cada Pokémon en su parche de pasto. Botín por piso según
  la rareza. `!spawnraid` y `!testraid` para probar.
- **Misiones diarias y semanales** con líneas evolutivas: las diarias dan un objeto cada una y una racha de 7 días con
  premios en los días 3, 5 y 7; la semanal da 3 objetos (épico o legendario) y un boleto de la **lotería semanal**, que
  junta el impuesto del mercado y sortea los sábados. Mientras la misión está abierta, su línea aparece más
  (15 %), se atrapa más fácil (x1,25) y es más probablemente shiny (x3).
- **Economía sin tienda:** los objetos caen en combates según su rareza (salvajes 33 %, mejores cuanto más raro el
  Pokémon vencido; Poké Ball x10 entre los comunes), con piedad para raros y épicos. Los jugadores los venden en el
  **mercado** (objetos y Pokémon), con impuesto. Las Poké Balls son un objeto más (packs de 20; Ultra de 10), con
  Quick Ball, captura crítica y botón de "última Poké Ball". Recompensa diaria: monedas, Poké Balls y un objeto.
- **Recordatorios por MD**, cada uno activado por el jugador: legendario, jefe mundial, recompensa diaria, revancha de
  gimnasio, incursión abierta. Se mandan de a uno y reintentan si Discord frena.
- **Pokédex:** registro de vistos, atrapados y shiny (los que ya tenía cada jugador se importaron una vez). La pestaña
  muestra los 1025: atrapados en color con Poké Ball (y ★ si es shiny), vistos en gris con nombre, foto y tipos, y los
  nunca vistos solo con el número. Filtros por nombre o número, región, tipo, estado y legendarios. En los combates
  salvajes, una Poké Ball junto al nombre dice si ya lo tenés.
- **Motor de combate auditado contra Showdown (Gen 9):** orden de turno y de fin de turno, todos los movimientos de
  combates individuales y los de dobles que aplican, banderas de movimientos (contacto, sonido, viento...), objetos y
  habilidades (incluidas las de las megas de Leyendas Z-A), qué revela cada cosa (Cacheo, Desarme...).
- **Efectos fuera de combate:** Recogida, Ojo Compuesto y Super Suerte (objeto al ganar: 50 % en vez de 33 %, una vez),
  Sincronía (naturaleza, 100 %) y Gran Encanto (género opuesto, 2/3), desde cualquier lugar del equipo; Recogebolas
  devuelve la primera Poké Ball fallada.
- **Más:** evoluciones con formas regionales (como opción cuando el Pokémon no tiene forma de esa región), Smeargle
  aprende todo, fusiones, los combates sobreviven a reinicios, el bot corre en Windows y en servidor, y backup diario
  por MD.

## Antes de la primera temporada oficial de ranked

- **Volver a activar el anti-farmeo:** en `pokebot/ranked.py`, poner `REMATCH_COOLDOWN = 900` (las mismas dos personas no se
  emparejan otra vez durante 15 minutos). Está en `0` mientras se prueba.
- Opcional: empezar de cero las puntuaciones de prueba (vaciar las tablas `ranked`, `ranked_matches` y `ranked_history`).
