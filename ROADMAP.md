# Roadmap

Ideas para más adelante, con notas sobre lo que ya existe y lo que hay que decidir antes de empezar.

## 0. Próximo pase de batalla (antes del 14 de diciembre de 2026)

El pase **Argentina** termina el lunes 21 de diciembre de 2026 a las 00:00 (Argentina). El siguiente tiene que estar
listo **una semana antes** (14 de diciembre) para probarlo y que empiece justo cuando termina el actual. Regla de
ahora en adelante: cada pase nuevo queda listo una semana antes de que termine el que está corriendo.

**Qué lleva cada pase** (todo en `pokebot/battlepass.py`, `titles.py` y el CSS de las auras):
- Una entrada en `SEASONS` (clave, nombre, inicio = fin del anterior, 14 días).
- 30 niveles en `REWARDS`: tiradas, Teralitos, Cápsulas, Chapas, un Parche, **dos auras** (niveles 5 y 15),
  **un título legendario** (nivel 25) y **tres Pokémon** especiales (niveles 10, 20 y 30: movimiento extra y/o
  aspecto propio, en `PASS_POKEMON`).
- Las dos auras: partículas en CSS (`.a-<clave>`) y su nombre en las dos lenguas.
- El título: entrada en `titles.TITLES` (nivel legendario, colores e ícono del tema).
- Los sprites de los aspectos nuevos los pasás vos (`activity/skins/`).

**A decidir:** el tema y nombre del próximo pase, sus dos auras, su título y sus tres Pokémon.

## 1. Más jefes mundiales: entrenadores icónicos

Ya existe el sistema de jefes mundiales; falta sumar jefes. La idea es usar entrenadores icónicos de los juegos, cada
uno con su equipo característico en versión competitiva y a nivel 100. Por ejemplo:

- **Red** (Monte Plateado): Pikachu, Lapras, Snorlax, Venusaur, Charizard, Blastoise.
- **Cynthia** (Campeona de Sinnoh): Garchomp, Spiritomb, Lucario, Milotic, Togekiss, Roserade.
- Otros candidatos: Blue, Lance, Steven, Leon, N, Giovanni, Geeta.

**Lo que ya sirve:** todo. Cada jefe es una entrada en `BOSSES` (`pokebot/bosses.py`) con su equipo pegado en formato
Showdown (pokepast.es), su nivel y su nombre (un premio propio la primera vez, como el Greninja de Ash, es opcional).
El jefe de cada día se elige al azar entre todos, y `!spawnboss <clave>` permite probar uno concreto.

**A decidir:**
- Los equipos: los del juego original, versiones competitivas o una mezcla (por ejemplo, el equipo de Red con sets
  competitivos y teras pensadas).
- Si algunos jefes son más difíciles que otros, con mejores objetos de recompensa (o uno especial propio).
- Si se muestra la imagen del entrenador en el aviso y en la vista previa del equipo. Mejor evitar arte oficial,
  igual que con el resto del bot.

## 2. Otras regiones

Kanto ya está completo, con gimnasios y Alto Mando. Lo siguiente serían las otras regiones, cada una con sus 8
gimnasios y su Alto Mando.

**Lo que ya sirve:** el flujo de gimnasio y Alto Mando (`gyms.py`, `gym_teams.py`, `elite.py`), las revanchas diarias
con botín, la IA que planifica y `!testgym` para probar sin recompensas.

**A decidir:** qué desbloquea cada región, ya que el nivel máximo de los salvajes llega a 100 con Kanto.

**Regla ya hecha (Kanto):** cada región solo con sus Pokémon, de los dos lados (`gyms.REGIONS`, `region_block`):
al sumar una región, agregar su rango de Pokédex y sus equipos con sus legendarios.
