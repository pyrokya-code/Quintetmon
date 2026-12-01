# Roadmap

Ideas para más adelante, con notas sobre lo que ya existe y lo que hay que decidir antes de empezar.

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
