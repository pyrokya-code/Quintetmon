# Roadmap

Ideas para más adelante, con notas sobre lo que ya existe y lo que hay que decidir antes de empezar.

## 1. Medallas por región y Alto Mando contra bots

Gimnasios contra entrenadores controlados por el bot en cada región y, después, el Alto Mando de esa región. Equipos competitivos y buena recompensa en monedas.

**Lo que ya sirve:** el motor de combate, la IA de los salvajes, la recompensa en monedas del PvP y los combates que sobreviven a un reinicio (`battle_store.py`).

**Lo nuevo:**
- Una IA más lista: que cambie de Pokémon cuando le conviene, use movimientos de estado y aproveche las megas.
- Equipos competitivos definidos a mano, por ejemplo en un archivo como `custom/content.py`.
- Una tabla de medallas por jugador.

**A decidir:**
- ¿Las medallas desbloquean algo (por ejemplo, subir el límite de nivel de los salvajes) o solo dan monedas?
- ¿Se pueden repetir los combates? Conviene dar la recompensa completa solo la primera vez; si no, la gente repetirá el gimnasio más fácil sin parar.
- ¿El Alto Mando exige las 8 medallas de la región?

## 2. Líderes de gimnasio reales por servidor

Cada servidor tiene un líder por tipo, que es una persona real, solo puede usar equipos monotipo y lo administran los admins de cada servidor.

**Lo nuevo:**
- Comandos de admin del servidor (con el mismo control de permisos que `!legendchannel`) para nombrar un líder por tipo.
- Validar el equipo monotipo al empezar cada combate, con cuidado con las formas, la tera (si se añade) y las megas que cambian de tipo.
- Medallas por servidor, separadas de las regionales.
- Se apoya en el PvP que ya existe.

**A resolver:** que el líder no esté conectado cuando lo retan. Opciones:
- Una cola de retos con aviso al líder.
- Un plazo para aceptar.
- Si no responde, que el reto lo pelee la IA con el equipo registrado del líder.

## 3. Más jefes mundiales: entrenadores icónicos

Ya existe el sistema de jefes mundiales (ver "Hecho"); falta sumar jefes. La idea es usar entrenadores icónicos de los
juegos, cada uno con su equipo característico en versión competitiva y a nivel 100. Por ejemplo:

- **Red** (Monte Plateado): Pikachu, Lapras, Snorlax, Venusaur, Charizard, Blastoise.
- **Cynthia** (Campeona de Sinnoh): Garchomp, Spiritomb, Lucario, Milotic, Togekiss, Roserade.
- Otros candidatos: Blue, Lance, Steven, Leon, N, Giovanni, Geeta.

**Lo que ya sirve:** todo. Cada jefe es una entrada en `BOSSES` (`pokebot/bosses.py`) con su equipo pegado en formato
Showdown (pokepast.es), su nivel, sus monedas y su nombre. El que aparece cada día se elige al azar entre todos, y
`!spawnboss <clave>` permite probar uno concreto.

**A decidir:**
- Los equipos: los del juego original, versiones competitivas o una mezcla (por ejemplo, el equipo de Red con sets
  competitivos y teras pensadas).
- Si algunos jefes son más difíciles que otros, con recompensas distintas (más monedas o un objeto especial propio).
- Si se muestra la imagen del entrenador en el anuncio y en la vista previa del equipo. Mejor evitar arte oficial,
  igual que con el resto del bot.

## 4. Base de datos más rápida (cuando haga falta)

Hoy el bot usa **SQLite** (un archivo, `pokemon_bot.db`, en modo WAL). Para el tamaño actual alcanza y sobra, es simple
y el backup es mandar ese archivo. El cambio lógico a futuro es **PostgreSQL**.

**Cuándo hace falta (señales):**
- Aparece `database is locked` en la consola, o los comandos tardan cuando hay mucha gente jugando a la vez.
- El bot pasa a correr en **varios procesos** (por ejemplo, shards repartidos en varias máquinas, o el servidor web de
  la Activity aparte del bot): SQLite es un archivo local y no se comparte bien entre procesos o máquinas.
- Cientos de servidores con muchos combates y capturas por minuto.

**Lo que ya ayuda:** todo pasa por `db()` en `pokebot/database.py`, así que hay un solo lugar donde cambiar la conexión.

**Lo que habría que hacer:**
- Elegir dónde alojar PostgreSQL (Altare, si lo ofrece, o un servicio aparte) y guardar la conexión en el `.env`.
- Adaptar las consultas que son propias de SQLite (`INSERT OR REPLACE`, `INSERT OR IGNORE`, `PRAGMA`...) y los tipos.
- Un script que copie todos los datos actuales de SQLite a PostgreSQL, probado antes con una copia.
- Cambiar el backup diario por DM (hoy manda el archivo `.db`) por un volcado de PostgreSQL.
- Correr todos los tests contra PostgreSQL antes de migrar el bot real.

## 5. Misiones diarias y semanales

Objetivos cortos que se renuevan solos: "atrapa 3 Pokémon de tipo Agua", "gana 5 combates con un Pokémon de tipo
Fuego", "derrota a un líder de gimnasio", "usa un Movimiento Z". Al completarlas dan monedas, mentas, teralitos u otros
objetos.

**Lo que ya sirve:** `!daily` (la recompensa diaria y su reinicio), el inventario y todos los puntos donde pasan las cosas
(capturas, victorias en `wild_battle.py`, gimnasios, PvP, ranked), donde solo hay que sumar un contador.

**Lo nuevo:**
- Una tabla de progreso por jugador y misión, y un generador que elige las misiones del día y de la semana.
- `!misiones` / `!quests` y una sección en la Actividad (Perfil) con barras de progreso y un botón para cobrar.
- Avisar en el mensaje del combate cuando se completa una misión.

**A decidir:**
- ¿Las mismas misiones para todos (más fácil de comentar entre jugadores) o distintas para cada uno?
- ¿Cuántas por día y por semana, y cuánto dan? Que las semanales sean más difíciles y den algo raro.
- ¿Se puede cambiar una misión que no gusta (una vez por día)?

## 6. Tipo destacado del día en `!explore` (shiny potenciado)

Cada día hay un tipo destacado que rota solo, por ejemplo hoy `!explore fairy`. Explorando ese tipo, la probabilidad de
shiny es mayor. El resto de tipos queda igual, así la gente prueba rutas distintas cada día.

**Lo que ya sirve:** `!explore <tipo>` (también en la Actividad, en bucle) y la tirada de shiny al generar el salvaje.

**Lo nuevo:**
- Elegir el tipo del día a partir de la fecha (sin guardar nada: el mismo para todos, cambia a medianoche).
- Aplicar el multiplicador de shiny solo en ese tipo.
- Mostrarlo: en `!explore` sin tipo, en la Actividad (pestaña Combatir, junto a los tipos) y quizás en el anuncio del
  canal configurado con `!canallegendario`.

**A decidir:**
- ¿Cuánto más? (por ejemplo, x3 o x5).
- ¿Rota en un orden fijo (los 18 tipos en ciclo) o al azar sin repetir hasta pasar por todos?
- ¿A qué hora cambia? (medianoche de qué zona horaria).

## 7. Incursiones (raids) y combates dobles

Varios jugadores (2 a 4) contra un jefe muy fuerte, a la vez. La Actividad es el lugar ideal: el lobby ya junta a la
gente que está en la misma llamada o chat.

**Antes hace falta el motor de dobles.** Hoy el motor es de combates individuales (1 contra 1). Para las incursiones:
- **Objetivos:** elegir a qué rival atacar, y movimientos que golpean a varios (Terremoto, Surf, Onda Ígnea...) con el
  daño reducido como en los juegos (x0.75).
- **Habilidades de dobles:** Intimidación a los dos rivales, Encuentro (Friend Guard), Telepatía, Pararrayos y Colector
  que atraen el ataque, Plus/Minus, Poder Solar compartido...
- **Movimientos de dobles:** Vasta Guardia (Wide Guard), Señuelo y Polvo Ira (Follow Me / Rage Powder), Refuerzo
  (Helping Hand), Reflejo y Pantalla de Luz cubriendo a los dos, Cambio Banda (Ally Switch).
- La IA y la pantalla de combate (imagen y botones) para cuatro Pokémon a la vez.

**Lo que ya sirve:** los jefes (`bosses.py`, con equipos en formato Showdown), la IA que planifica, el lobby y las
invitaciones de la Actividad (fase 5).

**A decidir:**
- ¿Raid "a lo Pokémon GO/Escarlata" (un jefe con mucha vida contra 4 jugadores, cada uno con su Pokémon) o dobles
  clásicos 2 contra 2?
- Recompensas y cuántos intentos por día; ¿el jefe se puede atrapar al final?
- ¿Solo en la Actividad o también por Discord?

## 8. Animaciones en los combates

Que lo importante se vea en la imagen y no haya que leer todo el registro: el ataque golpeando, la barra de vida bajando,
"¡Es muy eficaz!", golpe crítico, el cambio de estado (quemado, paralizado), las subidas y bajadas de estadísticas, la
megaevolución / teracristalización y el debilitamiento.

**Lo que ya sirve:** los combates ya se dibujan como GIF animado (`rendering.py`, los sprites se mueven) y la Actividad
muestra la misma imagen.

**Lo nuevo:**
- Generar los cuadros del turno a partir de lo que pasó (el motor ya deja todo en el registro; convendría que también
  deje "eventos" ordenados: quién atacó, cuánto daño, efectividad, estados).
- En Discord: un GIF por turno con esos cuadros (cuidando el tamaño y el tiempo de dibujo, que hoy está en ~170 ms).
- En la Actividad: animarlo en el navegador (más fluido y sin generar GIFs), con textos cortos sobre la imagen.

**A decidir:** ¿mantener el registro completo debajo (para quien quiera el detalle) o resumirlo?

## 9. Recordatorios

Avisos para que la gente vuelva: "tu recompensa diaria está lista", "ya puedes votar otra vez", "tu revancha de
gimnasio se renovó", "apareció un legendario / un jefe mundial", "terminó tu temporada de ranked".

**Opciones:**
- **MD del bot** (lo más simple): solo a quien lo active con un comando (`!recordatorios on`), nunca por defecto.
- **Notificaciones de la Actividad:** Discord no permite notificaciones push propias de una Actividad; se puede mostrar un
  aviso al abrirla.

**Lo nuevo:** una tabla con las preferencias de cada jugador (qué avisos quiere), y una tarea que revise cada pocos
minutos qué recordatorios tocan (como el anunciador de legendarios).

**A decidir:** qué avisos existen, y un límite para no molestar (por ejemplo, como mucho uno cada pocas horas). Ojo con
los MD: Discord limita los mensajes y algunos usuarios los tienen cerrados.

## Orden recomendado

1. **Primero las medallas y el Alto Mando:** la IA mejorada y los equipos competitivos se reutilizan en los otros dos.
2. **Misiones, tipo destacado del día y recordatorios:** rápidos de hacer y dan motivos para volver cada día.
3. **Después más jefes mundiales:** solo hace falta el equipo de cada uno.
4. **Animaciones:** mejoran todos los combates de una vez.
5. **Incursiones:** las más grandes, porque antes hay que hacer el motor de dobles.
6. **Al final los líderes de gimnasio:** es lo que más depende de las personas y de la moderación de cada servidor.

## Hecho

- **Rankeds** con cola global, Elo, rangos y temporadas mensuales.
- **Jefes mundiales:** uno al día a una hora al azar, durante 2 horas, con un intento por jugador, nivel 100, monedas y un
  objeto raro de recompensa. Primer jefe: el Primordial Champion.
- **IA que planifica:** conoce el movimiento del jugador, usa las tiradas reales de daño y simula sus opciones; los jefes
  planifican 9 turnos y buscan la victoria más rápida.
- **Vista previa de equipos** y elección del Pokémon inicial en PvP, rankeds y jefes, con Poké Balls del equipo en la pantalla
  de combate.
- **Rocas de clima y Terrain Extender** (clima y campo de 8 turnos).
- **Gimnasios de Kanto (base):** `!gimnasio` y `!medallas`. Los 8 líderes, sin orden obligatorio, a nivel 100. La primera
  victoria da la medalla y 10.000 monedas; después, una revancha diaria con equipo legendario (el intento se gasta al
  empezar) da 20.000 monedas, el Cristal Z o Teralito del tipo del líder y a veces un objeto raro. Cada medalla sube el
  nivel máximo de los salvajes (60 → 92 con las 8) y la probabilidad de raros. Los 16 equipos están en
  `pokebot/gym_teams.py`. **Falta:** el Alto Mando, que llevará el nivel máximo a 100.
- **Movimientos Z:** los 18 cristales de tipo y los 17 de especie (Catastropika, Light That Burns the Sky...), Movimientos Z
  de estado con su bonificación, un uso por combate y entrenador; quien lleva un Cristal Z no puede teracristalizar. Los
  jefes también pueden usar uno.
- **Teracristalización** fiel a los juegos (incluidos Stellar, Ogerpon y Terapagos): una vez por combate, nunca en un
  Pokémon con Megapiedra; mega y tera pueden usarse en el mismo combate en Pokémon distintos.

## Antes de la primera temporada oficial de ranked

- **Volver a activar el anti-farmeo:** en `pokebot/ranked.py`, poner `REMATCH_COOLDOWN = 900` (las mismas dos personas no se
  emparejan otra vez durante 15 minutos). Está en `0` mientras se prueba.
- Opcional: empezar de cero las puntuaciones de prueba (vaciar las tablas `ranked`, `ranked_matches` y `ranked_history`).
