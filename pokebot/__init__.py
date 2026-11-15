"""Pokemon Discord Bot - Gen 9 Edition.

Run with `python -m pokebot` (needs DISCORD_TOKEN in the environment or a .env file).

Layout (each layer only imports from the layers above it):
    config, gamedata, movedata        constants and static game data
    database, api                     SQLite storage, PokeAPI client + caches
    evs, items, battle_items          EVs, item catalogue, held-item hooks
    engine/                           the battle engine (stats, core mechanics, damage, moves, turn flow, AI)
    builder, wild, ownership          building Pokemon, wild encounters, looking up owned Pokemon
    rendering                         Pillow battle scenes
    checks, bot                       busy-state check and the Bot instance
    views/                            Discord UI views (box, catch prompt, wild battle ...)
    cmds/, trading, pvp, legendary    feature modules; importing one registers its commands on `bot`
    app                               loads every feature module and starts the bot
"""
