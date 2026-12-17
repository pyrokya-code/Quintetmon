"""Trainer titles: a badge next to a trainer's name (profile, friends, raid groups). Owned titles are cosmetics
("title:<key>"); the one shown is the user setting "title" (settings survive point zero).

Tiers, from the easiest tasks to the hardest (the badge gets fancier with each one):
    common      a plain badge                          (beat Brock, 10 catches, a first friend...)
    rare        a solid colored badge                  (4 badges, 25 raids, a shiny...)
    epic        a gradient with a soft glow             (the 8 badges, the Champion, 1,000,000 coins...)
    legendary   animated: a glow, a shine sweeping over it, a moving icon (the Champion's rematch, 1800 rating,
                Beta Tester, each battle pass's title...)
    mythical    the super achievements (the whole National Dex, every legend, 100 shiny species, every other title...):
                a spinning rainbow rim, a holographic background, sparkles, a light sweep and a double glow

Most titles unlock by themselves: `check` (run on /api/me) compares each rule with the trainer's numbers. A rule is
(stat, goal); a stat is either a counter kept in title_stats (`track`, called by battlepass.event for every battle won /
catch / daily reward, and by a few other places: rematches, ranked wins, market sales, gifts, hatched eggs) or worked
out from the trainer's data (badges, Pokedex, shinies, coins, friends, ranked peak). Titles with no rule (Beta Tester,
the battle pass ones) are given by their own feature. Developers own every title (to try them out).
"""
from __future__ import annotations

import time

from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET, LOGGER, MAX_POKEDEX_ID
from pokebot.route_data import REGION_ROUTES
from pokebot.database import db

CATEGORIES = ("mythical", "battle", "collection", "economy", "social", "breeding", "casino", "time", "special")
TIERS = ("common", "rare", "epic", "legendary", "mythical")


def _t(name, es, icon, tier, cat, rule, how, how_es, style=None, hue=None):
    return {"name": name, "name_es": es, "icon": icon, "tier": tier, "category": cat, "rule": rule,
            "how": how, "how_es": how_es, "style": style or tier, "hue": hue}


LEGENDS = frozenset(i for i in ALL_LEGENDARY_MYTHICAL_SET if i <= MAX_POKEDEX_ID)

TITLES = {
    # ---- special: given by their own feature ----
    "beta": _t("Beta Tester", "Beta Tester", "💗", "legendary", "special", None,
               "Play before point zero (Dec 7, 2026).", "Jugar antes del punto cero (7 de dic. de 2026).", style="beta"),
    "campeon": _t("Campeón", "Campeón", "☀️", "legendary", "special", None,
                  "Reach level 25 of the Argentina battle pass.", "Llegar al nivel 25 del pase Argentina.", style="argentina"),
    "merry-xmas": _t("Merry Xmas", "Feliz Navidad", "🎄", "legendary", "special", None,
                     "Reach level 10 of the Holidays battle pass.", "Llegar al nivel 10 del pase Fiestas.", style="xmas"),
    "happy-new-year": _t("Happy New Year", "Feliz Año Nuevo", "🎆", "legendary", "special", None,
                         "Reach level 25 of the Holidays battle pass.", "Llegar al nivel 25 del pase Fiestas.", style="newyear"),

    # ---- battle ----
    "rookie": _t("Rookie", "Novato", "🌱", "common", "battle", ("wild_win", 25),
                 "Win 25 wild battles.", "Ganar 25 combates salvajes.", hue=120),
    "rock-breaker": _t("Rock Breaker", "Rompe Rocas", "🪨", "common", "battle", ("badge:brock", 1),
                       "Defeat Brock, the Pewter City leader.", "Vencer a Brock, el líder de Ciudad Plateada.", hue=30),
    "contender": _t("Contender", "Contendiente", "⚔️", "common", "battle", ("ranked_win", 1),
                    "Win a ranked battle.", "Ganar un combate clasificatorio.", hue=0),
    "raider": _t("Raider", "Asaltante", "🛡️", "common", "battle", ("raid", 1),
                 "Clear a raid.", "Completar una raid.", hue=200),
    "boss-hunter": _t("Boss Hunter", "Cazajefes", "💥", "common", "battle", ("boss", 1),
                      "Defeat a world boss.", "Derrotar a un jefe mundial.", hue=15),
    "route-ranger": _t("Route Ranger", "Guardabosques", "🌿", "rare", "battle", ("wild_win", 500),
                       "Win 500 wild battles.", "Ganar 500 combates salvajes.", hue=140),
    "badge-collector": _t("Badge Collector", "Coleccionista de Medallas", "🎖️", "rare", "battle", ("badges", 4),
                          "Win 4 gym badges.", "Ganar 4 medallas de gimnasio.", hue=45),
    "rematch-veteran": _t("Rematch Veteran", "Veterano de Revanchas", "🔁", "rare", "battle", ("rematch", 10),
                          "Win 10 gym rematches.", "Ganar 10 revanchas de gimnasio.", hue=260),
    "gladiator": _t("Gladiator", "Gladiador", "🏛️", "rare", "battle", ("ranked_win", 50),
                    "Win 50 ranked battles.", "Ganar 50 combates clasificatorios.", hue=350),
    "raid-captain": _t("Raid Captain", "Capitán de Raid", "🧭", "rare", "battle", ("raid", 25),
                       "Clear 25 raids.", "Completar 25 raids.", hue=190),
    "kanto-ace": _t("Kanto Ace", "As de Kanto", "🏅", "epic", "battle", ("badges:kanto", 8),
                    "Win all 8 Kanto gym badges.", "Ganar las 8 medallas de Kanto.", hue=40),
    "indigo-champion": _t("Indigo Champion", "Campeón Índigo", "👑", "epic", "battle", ("badge:blue", 1),
                          "Defeat the Elite Four and Champion Blue.", "Vencer al Alto Mando y al Campeón Azul.", hue=275),
    "johto-ace": _t("Johto Ace", "As de Johto", "🎐", "epic", "battle", ("badges:johto", 8),
                    "Win all 8 Johto gym badges.", "Ganar las 8 medallas de Johto.", hue=190),
    "johto-champion": _t("Johto Champion", "Campeón de Johto", "🐉", "epic", "battle", ("badge:johto-lance", 1),
                         "Defeat Johto's Elite Four and Champion Lance.", "Vencer al Alto Mando de Johto y al Campeón Lance.",
                         hue=320),
    "leader-slayer": _t("Leader Slayer", "Cazalíderes", "🗡️", "epic", "battle", ("rematch", 50),
                        "Win 50 gym rematches.", "Ganar 50 revanchas de gimnasio.", hue=300),
    "wild-tamer": _t("Wild Tamer", "Domador Salvaje", "🐾", "epic", "battle", ("wild_win", 2500),
                     "Win 2,500 wild battles.", "Ganar 2.500 combates salvajes.", hue=100),
    "ace-trainer": _t("Ace Trainer", "Entrenador As", "💠", "epic", "battle", ("ranked_peak", 1500),
                      "Reach a ranked rating of 1500 (Master Ball).", "Llegar a 1500 de puntaje clasificatorio (Master Ball).",
                      hue=285),
    "titan-slayer": _t("Titan Slayer", "Matatitanes", "🌋", "epic", "battle", ("boss", 25),
                       "Defeat 25 world bosses.", "Derrotar a 25 jefes mundiales.", hue=10),
    "dungeon-master": _t("Dungeon Master", "Amo del Calabozo", "🗝️", "epic", "battle", ("raid", 100),
                         "Clear 100 raids.", "Completar 100 raids.", hue=210),
    "indigo-legend": _t("Indigo Legend", "Leyenda Índigo", "🏆", "legendary", "battle", ("champion_rematch", 1),
                        "Win a Champion's rematch: its team at level 100.",
                        "Ganar la revancha de un Campeón: su equipo a nivel 100.", style="indigo"),
    "grandmaster": _t("Grandmaster", "Gran Maestro", "🐉", "legendary", "battle", ("ranked_peak", 1800),
                      "Reach a ranked rating of 1800.", "Llegar a 1800 de puntaje clasificatorio.", style="grandmaster"),

    # ---- collection ----
    "catcher": _t("Catcher", "Atrapador", "🎯", "common", "collection", ("catch", 10),
                  "Catch 10 Pokémon.", "Atrapar 10 Pokémon.", hue=0),
    "researcher": _t("Researcher", "Investigador", "📖", "common", "collection", ("species", 50),
                     "Register 50 species as caught in your Pokédex.", "Registrar 50 especies atrapadas en tu Pokédex.", hue=180),
    "shiny-hunter": _t("Shiny Hunter", "Cazashiny", "✨", "rare", "collection", ("shinies", 1),
                       "Own a shiny Pokémon you found yourself.", "Tener un Pokémon shiny que encontraste vos.", hue=50),
    "myth-seeker": _t("Myth Seeker", "Buscamitos", "🔮", "rare", "collection", ("legends", 1),
                      "Own a legendary or mythical Pokémon.", "Tener un Pokémon legendario o mítico.", hue=265),
    "poke-collector": _t("Poké Collector", "Coleccionista", "🎒", "rare", "collection", ("catch", 500),
                         "Catch 500 Pokémon.", "Atrapar 500 Pokémon.", hue=20),
    "professor": _t("Professor", "Profesor", "🔬", "epic", "collection", ("species", 151),
                    "Register 151 species as caught.", "Registrar 151 especies atrapadas.", hue=170),
    "sparkle": _t("Sparkle Collector", "Brillo Eterno", "🌟", "epic", "collection", ("shinies", 10),
                  "Own 10 shiny Pokémon you found yourself.", "Tener 10 Pokémon shiny que encontraste vos.", hue=48),
    "legend-keeper": _t("Legend Keeper", "Guardián de Leyendas", "🏺", "epic", "collection", ("legends", 10),
                        "Own 10 different legendary or mythical species.", "Tener 10 especies legendarias o míticas distintas.",
                        hue=255),
    # one per region: every species of its Pokedex range caught (route_data.REGION_ROUTES; stat "dex:<region>")
    **{f"dex-{key}": _t(f"{label} Sage", f"Sabio de {label}", icon, "epic", "collection", (f"dex:{key}", hi - lo + 1),
                        f"Complete the {label} Pokédex: all {hi - lo + 1} species (#{lo}-#{hi}) caught.",
                        f"Completar la Pokédex de {label}: las {hi - lo + 1} especies (#{lo}-#{hi}) atrapadas.", hue=hue)
       for (key, label, lo, hi), icon, hue in zip(REGION_ROUTES, ("🗻", "🔔", "🌋", "⏳", "🌉", "🗼", "🌺", "🏰", "🍇"),
                                                   (0, 35, 200, 230, 260, 310, 330, 285, 20))},
    "living-dex": _t("Living Pokédex", "Pokédex Viviente", "📚", "legendary", "collection", ("species", 500),
                     "Register 500 species as caught.", "Registrar 500 especies atrapadas.", style="prism"),

    # ---- economy ----
    "saver": _t("Saver", "Ahorrista", "🪙", "common", "economy", ("coins", 100_000),
                "Have 100,000 coins.", "Tener 100.000 monedas.", hue=45),
    "merchant": _t("Merchant", "Comerciante", "🏪", "common", "economy", ("market_sale", 1),
                   "Sell something on the market.", "Vender algo en el mercado.", hue=30),
    "shopper": _t("Shopper", "Comprador", "🛍️", "common", "economy", ("market_buy", 10),
                  "Buy 10 times on the market.", "Comprar 10 veces en el mercado.", hue=330),
    "regular": _t("Regular", "Habitué", "📅", "common", "economy", ("daily", 7),
                  "Claim 7 daily rewards.", "Reclamar 7 recompensas diarias.", hue=210),
    "devoted": _t("Devoted", "Fiel", "🗓️", "rare", "economy", ("daily", 30),
                  "Claim 30 daily rewards.", "Reclamar 30 recompensas diarias.", hue=220),
    "market-mogul": _t("Market Mogul", "Rey del Mercado", "📈", "rare", "economy", ("market_sale", 50),
                       "Make 50 market sales.", "Hacer 50 ventas en el mercado.", hue=150),
    "tycoon": _t("Tycoon", "Magnate", "💰", "epic", "economy", ("coins", 1_000_000),
                 "Have 1,000,000 coins.", "Tener 1.000.000 de monedas.", hue=42),

    # ---- social ----
    "friendly": _t("Friendly", "Amigable", "🤝", "common", "social", ("friends", 1),
                   "Make a friend.", "Hacer un amigo.", hue=190),
    "popular": _t("Popular", "Popular", "🎉", "rare", "social", ("friends", 10),
                  "Have 10 friends.", "Tener 10 amigos.", hue=320),
    "generous": _t("Generous", "Generoso", "🎁", "rare", "social", ("gift", 5),
                   "Give 5 Pokémon to friends.", "Regalar 5 Pokémon a amigos.", hue=0),
    "beloved": _t("Beloved", "Querido por Todos", "💞", "epic", "social", ("friends", 30),
                  "Have 30 friends.", "Tener 30 amigos.", hue=335),

    # ---- breeding ----
    "egg-sitter": _t("Egg Sitter", "Niñera de Huevos", "🥚", "common", "breeding", ("hatch", 1),
                     "Hatch an egg.", "Abrir un huevo.", hue=40),
    "breeder": _t("Breeder", "Criador", "🐣", "rare", "breeding", ("hatch", 25),
                  "Hatch 25 eggs.", "Abrir 25 huevos.", hue=55),
    "perfectionist": _t("Perfectionist", "Perfeccionista", "💎", "epic", "breeding", ("hatch_6iv", 1),
                        "Hatch a baby with all six IVs at 31.", "Que nazca un bebé con los seis IVs en 31.", hue=195),
    "golden-hatch": _t("Golden Hatch", "Eclosión Dorada", "🌈", "legendary", "breeding", ("hatch_shiny", 1),
                       "Hatch a shiny baby by pure luck.", "Que nazca un bebé shiny por pura suerte.", style="lucky"),

    # ---- casino (casino.py) ----
    "lucky-chip": _t("Lucky Chip", "Ficha de la Suerte", "🎲", "common", "casino", ("casino_game", 10),
                     "Play 10 casino games.", "Jugar 10 partidas en el casino.", hue=280),
    "natural": _t("Natural", "Natural", "🃏", "common", "casino", ("bj_natural", 1),
                  "Get a blackjack.", "Sacar un blackjack.", hue=0),
    "on-the-number": _t("On the Number", "Pleno", "🎯", "common", "casino", ("roulette_straight", 1),
                        "Win a bet on a single roulette number.", "Ganar una apuesta a un número de la ruleta.", hue=140),
    "casino-regular": _t("Casino Regular", "Cliente de la Casa", "🎰", "rare", "casino", ("casino_game", 250),
                         "Play 250 casino games.", "Jugar 250 partidas en el casino.", hue=300),
    "card-shark": _t("Card Shark", "Tiburón de las Cartas", "🦈", "rare", "casino", ("poker_win", 50),
                     "Win 50 hands of Texas Hold'em.", "Ganar 50 manos de Texas Hold'em.", hue=200),
    "high-roller": _t("High Roller", "Gran Apostador", "💸", "epic", "casino", ("casino_bet", 1_000_000),
                      "Bet 1,000,000 coins at the casino.", "Apostar 1.000.000 de monedas en el casino.", hue=48),
    "jackpot": _t("Jackpot", "Jackpot", "7️⃣", "legendary", "casino", ("slots_jackpot", 1),
                  "Line up 7️⃣7️⃣7️⃣ on the slots.", "Sacar 7️⃣7️⃣7️⃣ en el tragamonedas.", style="casino"),
    "royal-flush": _t("Royal Flush", "Escalera Real", "👑", "legendary", "casino", ("poker_royal", 1),
                      "Make a royal flush in Texas Hold'em.", "Hacer una escalera real en Texas Hold'em.", style="casino"),
    # time played (playtime.py: seconds, shown in hours)
    "warming-up": _t("Warming Up", "Entrando en Calor", "⏱️", "common", "time", ("played", 3600),
                     "Play for 1 hour.", "Jugar 1 hora.", hue=190),
    "night-owl": _t("Night Owl", "Búho Nocturno", "🦉", "common", "time", ("played", 10 * 3600),
                  "Play for 10 hours.", "Jugar 10 horas.", hue=210),
    "dedicated": _t("Dedicated", "Entregado", "⌛", "rare", "time", ("played", 50 * 3600),
                  "Play for 50 hours.", "Jugar 50 horas.", hue=35),
    "centurion": _t("Centurion", "Centurión", "💯", "epic", "time", ("played", 100 * 3600),
                    "Play for 100 hours.", "Jugar 100 horas.", hue=0),
    "timeless": _t("Timeless", "Atemporal", "🕰️", "epic", "time", ("played", 250 * 3600),
                   "Play for 250 hours.", "Jugar 250 horas.", hue=270),
    "living-legend": _t("Living Legend", "Leyenda Viviente", "🌟", "legendary", "time", ("played", 500 * 3600),
                        "Play for 500 hours.", "Jugar 500 horas."),

    # ---- mythical: the super achievements ----
    "pokemon-master": _t("Pokémon Master", "Maestro Pokémon", "🌌", "mythical", "mythical", ("species", MAX_POKEDEX_ID),
                         f"Complete the National Pokédex: all {MAX_POKEDEX_ID:,} species caught.",
                         f"Completar la Pokédex Nacional: las {MAX_POKEDEX_ID:,} especies atrapadas.".replace(",", "."),
                         style="m-master"),
    "pantheon": _t("Pantheon", "Panteón", "🔱", "mythical", "mythical", ("legends_caught", len(LEGENDS)),
                   f"Catch every legendary, mythical, paradox Pokémon and Ultra Beast ({len(LEGENDS)} species).",
                   f"Atrapar todos los legendarios, singulares, paradoja y Ultraentes ({len(LEGENDS)} especies).",
                   style="m-pantheon"),
    "prismatic": _t("Prismatic", "Prismático", "💫", "mythical", "mythical", ("shiny_species", 100),
                    "Register 100 different species as shiny in your Pokédex, from shinies you found yourself.",
                    "Registrar 100 especies distintas shiny en tu Pokédex, con shinies que encontraste vos.", style="m-prism"),
    "eternal-champion": _t("Eternal Champion", "Campeón Eterno", "🏵️", "mythical", "mythical", ("champion_rematch", 50),
                           "Beat the Champion's rematch 50 times.", "Ganar la revancha del Campeón 50 veces.",
                           style="m-champion"),
    "sovereign": _t("Sovereign", "Soberano", "☄️", "mythical", "mythical", ("ranked_peak", 2000),
                    "Reach a ranked rating of 2000.", "Llegar a 2000 de puntaje clasificatorio.", style="m-sovereign"),
    "genesis": _t("Genesis", "Génesis", "🧬", "mythical", "mythical", ("hatch_shiny", 10),
                  "Hatch 10 shiny babies by pure luck.", "Que nazcan 10 bebés shiny por pura suerte.", style="m-genesis"),
    "arceus-chosen": _t("Arceus' Chosen", "Elegido de Arceus", "⚜️", "mythical", "mythical", ("titles", 0),
                        "Earn every other title you can unlock by playing.",
                        "Conseguir todos los demás títulos que se desbloquean jugando.", style="m-arceus"),
}
# Arceus' Chosen: every other title with a rule (not the mythical ones)
EARNABLE = tuple(k for k, t in TITLES.items() if t["rule"] and t["tier"] != "mythical")
TITLES["arceus-chosen"]["rule"] = ("titles", len(EARNABLE))
KEPT_AT_RESET = ("title:beta",)
TRACKED = {"wild_win", "trainer_win", "boss", "raid", "catch", "daily", "rematch", "champion_rematch", "ranked_win",
           "market_sale", "market_buy", "gift", "hatch", "hatch_6iv", "hatch_shiny",
           "casino_game", "casino_bet", "casino_won", "bj_natural", "roulette_straight", "slots_jackpot", "poker_win",
           "poker_royal", "played"}


# ---- owning and showing ---------------------------------------------------------------------------------------------
def owned(user_id):
    with db() as conn:
        keys = {r["key"] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ? AND key LIKE 'title:%'",
                                              (user_id,))}
    return [k for k in TITLES if f"title:{k}" in keys]


def active(user_id):
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'title'", (user_id,)).fetchone()
    key = row["value"] if row else None
    return key if key in TITLES and key in owned(user_id) else None


def choose(user_id, key):
    """Shows an owned title (None: no title). Returns an error text or None."""
    if key is not None and key not in owned(user_id):
        return "You don't have that title."
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'title', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, key or ""))
    return None


def shown(key):
    """A title as the screens draw it: {key, name, name_es, icon, style, tier, hue} (the client picks the name)."""
    t = TITLES[key]
    return {"key": key, "name": t["name"], "name_es": t["name_es"], "icon": t["icon"], "style": t["style"],
            "tier": t["tier"], "hue": t["hue"]}


def badge(user_id):
    """The shown title or None."""
    key = active(user_id)
    return shown(key) if key else None


def give(conn, user_id, key, show=True):
    """Gives a title; `show` puts it on when the trainer shows none yet."""
    conn.execute("INSERT OR IGNORE INTO cosmetics (user_id, key) VALUES (?, ?)", (user_id, f"title:{key}"))
    if show:
        conn.execute("INSERT OR IGNORE INTO user_settings (user_id, key, value) VALUES (?, 'title', ?)", (user_id, key))


def grant_beta(user_id=None, now=None):
    """Beta Tester for every trainer registered before point zero (one, or all of them). Nothing after it."""
    from pokebot import point_zero
    now = time.time() if now is None else now
    if now >= point_zero.RESET_AT or point_zero.done():
        return 0
    with db() as conn:
        ids = [user_id] if user_id is not None else [r["user_id"] for r in conn.execute("SELECT user_id FROM trainers")]
        if user_id is not None and not conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone():
            return 0
        for uid in ids:
            give(conn, uid, "beta")
    return len(ids)


# ---- progress -------------------------------------------------------------------------------------------------------
def track(user_id, key, amount=1):
    """Counts something towards titles. Never raises (a title problem must not break a battle or a sale)."""
    if key not in TRACKED or not user_id or amount <= 0:
        return
    try:
        with db() as conn:
            conn.execute("INSERT INTO title_stats (user_id, key, n) VALUES (?, ?, ?) "
                         "ON CONFLICT(user_id, key) DO UPDATE SET n = n + excluded.n", (user_id, key, int(amount)))
    except Exception as e:
        LOGGER.warning("title stat %s for %s: %s", key, user_id, e)


def stats(user_id):
    """Every number the rules look at."""
    from pokebot.gyms import REGION_ORDER, badges_of, gym_keys
    out = {}
    with db() as conn:
        for r in conn.execute("SELECT key, n FROM title_stats WHERE user_id = ?", (user_id,)):
            out[r["key"]] = r["n"]
        from pokebot.dex_registry import sync_owned
        sync_owned(conn, user_id)                      # what they own now counts as caught (an evolution, a trade...)
        out["species"] = conn.execute("SELECT COUNT(*) FROM dex_entries WHERE user_id = ? AND caught = 1",
                                      (user_id,)).fetchone()[0]
        caught = {r[0] for r in conn.execute("SELECT pokemon_id FROM dex_entries WHERE user_id = ? AND caught = 1 "
                                             "AND pokemon_id BETWEEN 1 AND ?", (user_id, MAX_POKEDEX_ID))}
        for key, _label, lo, hi in REGION_ROUTES:
            out[f"dex:{key}"] = sum(1 for i in caught if lo <= i <= hi)
        out["legends_caught"] = len(caught & LEGENDS)
        # shinies: only the lucky ones the trainer found themselves (shiny_luck.py)
        out["shiny_species"] = conn.execute("SELECT COUNT(*) FROM dex_entries WHERE user_id = ? AND lucky_shiny = 1 "
                                            "AND pokemon_id BETWEEN 1 AND ?", (user_id, MAX_POKEDEX_ID)).fetchone()[0]
        have = {r[0][6:] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ? AND key LIKE 'title:%'",
                                               (user_id,))}
        out["titles"] = len(have & set(EARNABLE))
        out["shinies"] = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND shiny = 1 AND lucky_shiny = 1 "
                                      "AND ot_id = user_id", (user_id,)).fetchone()[0]
        dexes = {r[0] for r in conn.execute("SELECT DISTINCT pokemon_id FROM pokedex WHERE user_id = ?", (user_id,))}
        out["legends"] = len(dexes & set(ALL_LEGENDARY_MYTHICAL_SET))
        row = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
        out["coins"] = row["coins"] if row else 0
        out["friends"] = conn.execute("SELECT COUNT(*) FROM friends WHERE user_id = ? AND status = 'friends'",
                                      (user_id,)).fetchone()[0]
        row = conn.execute("SELECT peak, rating FROM ranked WHERE user_id = ?", (user_id,)).fetchone()
        out["ranked_peak"] = max(row["peak"] or 0, row["rating"] or 0) if row else 0
    won = badges_of(user_id)
    for region in REGION_ORDER:                          # each region's badges, kept after its season (Kanto Ace...)
        out[f"badges:{region}"] = len(won & set(gym_keys(region)))
    out["badges"] = sum(out[f"badges:{region}"] for region in REGION_ORDER)
    for key in won:
        out[f"badge:{key}"] = 1
    return out


def check(user_id):
    """Gives every title whose rule is met now. Returns the new keys (to tell the player). Never raises."""
    try:
        with db() as conn:                               # (what they really hold: developers get the rest for free)
            have = {r["key"][6:] for r in conn.execute("SELECT key FROM cosmetics WHERE user_id = ? AND key LIKE 'title:%'",
                                                         (user_id,))}
        todo = [k for k, t in TITLES.items() if t["rule"] and k not in have]
        if not todo:
            return []
        numbers = stats(user_id)
        new = [k for k in todo if numbers.get(TITLES[k]["rule"][0], 0) >= TITLES[k]["rule"][1]]
        if new:
            numbers["titles"] = numbers.get("titles", 0) + len(set(new) & set(EARNABLE))  # the last earnable one can complete Arceus' Chosen
            t = TITLES["arceus-chosen"]
            if "arceus-chosen" in todo and "arceus-chosen" not in new and numbers["titles"] >= t["rule"][1]:
                new.append("arceus-chosen")
            with db() as conn:
                for k in new:
                    give(conn, user_id, k, show=False)
            from pokebot import feed
            feed.titles(user_id, new)                            # epic / legendary ones: Home's feed
        return new
    except Exception as e:
        LOGGER.warning("title check for %s: %s", user_id, e)
        return []


def catalog(user_id, lang="en"):
    """Every title for the selector: owned or not, how to unlock it and the progress so far."""
    have = set(owned(user_id))
    numbers = stats(user_id)
    es = lang == "es"
    out = []
    for k, t in TITLES.items():
        rule = t["rule"]
        out.append({**shown(k), "category": t["category"], "owned": k in have, "how": t["how_es"] if es else t["how"],
                    "goal": rule[1] if rule else None, "progress": min(numbers.get(rule[0], 0), rule[1]) if rule else None})
        if rule and rule[0] == "played":                 # time titles: progress in hours, not seconds
            out[-1].update(goal=rule[1] // 3600, progress=out[-1]["progress"] // 3600, unit="h")
    return out
