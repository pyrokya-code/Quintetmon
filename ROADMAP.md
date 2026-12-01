# Roadmap

Ideas para más adelante, con notas sobre lo que ya existe y lo que hay que decidir antes de empezar.

## 0. Antes del punto cero: cada región solo con sus Pokémon (el gran cambio final)

Los gimnasios y el Alto Mando de Kanto van a usar **solo Pokémon de Kanto**, y **solo se los va a poder enfrentar con
Pokémon de Kanto**. Las formas de Pokémon de Kanto agregadas en otras generaciones cuentan como de Kanto (Alola, Galar,
Hisui, el Tauros de Paldea, sus megaevoluciones). Va a ser la regla para todas las regiones: los gimnasios de cada
región, con los Pokémon de esa región.

**Lo que hay que hacer:**
- Una lista de qué Pokémon son de cada región (Kanto: Pokédex nacional 1 a 151 y sus formas).
- Revisar los equipos de los 8 líderes y del Alto Mando (primera pelea y revanchas): hoy las revanchas usan equipos
  legendarios que no son todos de Kanto.
- Al elegir equipo para un gimnasio o el Alto Mando, bloquear los Pokémon que no son de la región, con un aviso claro
  de cuáles no pueden entrar.
- Avisarlo en la guía del asistente y en la pestaña de combate.

**A decidir:**
- Las evoluciones agregadas en generaciones posteriores (Scizor, Steelix, Kingdra, Magnezone, Sylveon...): ¿cuentan
  como de Kanto porque vienen de un Pokémon de Kanto, o no porque su número es de otra región?
- Las preevoluciones nuevas (Pichu, Cleffa, Igglybuff, Munchlax...): lo mismo.
- Las revanchas legendarias de Kanto: ¿solo Articuno, Zapdos, Moltres, Mewtwo y Mew (y sus formas de Galar), o
  equipos fuertes de Kanto sin legendarios?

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
