"""Exact display words -> Spanish for the bot's own interface (on / off, party / box, how a number moved...).

Game vocabulary is deliberately NOT here: item, move, Pokemon, ability, nature, type, stat, weather, terrain and route
names always stay English. Spanish lives in the sentences around them, in the command descriptions and in the
aliases (locales/aliases_es.py), which let players type Spanish command, item and route names.
"""
NAMES = {
    'rose': 'subió',
    'fell': 'bajó',
    'higher': 'más alto',
    'lower': 'más bajo',
    'None': 'Ninguno',
    'party': 'equipo',
    'box': 'caja',
    'Party': 'Equipo',
    'Box': 'Caja',
    'ON': 'ACTIVADO',
    'OFF': 'DESACTIVADO',
    'on': 'activado',
    'off': 'desactivado',
    '(chosen manually)': '(elegido manualmente)',
    '(automatic)': '(automático)',
    'Español': 'Español',
    'English': 'Inglés',
}
