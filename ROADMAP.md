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

## 3. Jefes mundiales aleatorios

Jefes (por ejemplo, un entrenador famoso) que aparecen al azar, con equipos muy competitivos y nivel máximo 110.

**Lo que ya sirve:** el anuncio de legendarios por canal y las ventanas de tiempo cada 3 horas.

**Ojo con el nivel:** el bot tiene `MAX_LEVEL = 100`, y la experiencia y algunas tablas solo llegan hasta ahí. Las fórmulas de estadísticas sí funcionan por encima de 100, así que un jefe de nivel 110 se puede hacer como excepción, sin que los jugadores puedan pasar de 100.

**A decidir:** ¿cada jugador lo pelea por su cuenta (como los legendarios) o todo el servidor contra el mismo jefe, sumando daño entre todos (tipo raid)? Lo segundo es más espectacular, pero bastante más trabajo.

## Orden recomendado

1. **Primero las medallas y el Alto Mando:** la IA mejorada y los equipos competitivos se reutilizan en los otros dos.
2. **Después los jefes mundiales:** se apoyan en el sistema de legendarios.
3. **Al final los líderes de gimnasio:** es lo que más depende de las personas y de la moderación de cada servidor.

## Hecho

- **Rankeds** con cola global, Elo, rangos y temporadas mensuales.
- **Teracristalización** fiel a los juegos (incluidos Stellar, Ogerpon y Terapagos): una vez por combate, nunca en un
  Pokémon con Megapiedra; mega y tera pueden usarse en el mismo combate en Pokémon distintos.

## Antes de la primera temporada oficial de ranked

- **Volver a activar el anti-farmeo:** en `pokebot/ranked.py`, poner `REMATCH_COOLDOWN = 900` (las mismas dos personas no se
  emparejan otra vez durante 15 minutos). Está en `0` mientras se prueba.
- Opcional: empezar de cero las puntuaciones de prueba (vaciar las tablas `ranked`, `ranked_matches` y `ranked_history`).
