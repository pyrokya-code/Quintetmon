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

## Orden recomendado

1. **Primero las medallas y el Alto Mando:** la IA mejorada y los equipos competitivos se reutilizan en los otros dos.
2. **Después más jefes mundiales:** solo hace falta el equipo de cada uno.
3. **Al final los líderes de gimnasio:** es lo que más depende de las personas y de la moderación de cada servidor.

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
