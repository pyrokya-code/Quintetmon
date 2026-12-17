"""Raids: a dungeon of floors that up to four trainers clear together, Gen 9 Tera Raid style.

Every RAID_INTERVAL (3 hours, the same windows as the legendaries) a new raid opens, the same for everyone: 1-5 stars,
It can be started until RAID_OPEN (2 h 50 min) into its window, i.e. up to 10 minutes before the next one opens;
groups already fighting finish it. One floor per star with rarity going up (1 star: a common; 2 stars: a common, then an uncommon boss; ... 5 stars: up
to a legendary as the final boss). Each floor's Pokemon is Terastallized. Right after a 1 or 2 star raid, the next one
is always 4 or 5 stars. Each floor plays as a raid of its own stars (floor 1 a 1-star raid ... floor 5, the
legendary, a 5-star one): HP, shield, extra actions, the competitive set and the catch follow the floor's stars.

A trainer opens a group and invites friends (up to GROUP_SIZE trainers); when the leader starts, empty seats are taken
by bots. Everyone brings ONE Pokemon, healed before every floor. A floor is ONE battle (raid_combat.py): the floor's
Pokemon against the whole team, bots with their own Pokemon (BOT_MONS, at the floor's level) in the empty seats. Every
turn the trainers pick (a timer picks for whoever doesn't), then everything plays by priority and Speed, the boss
moving BOSS_MOVES times; teammates share their side of the field and help each other (ally moves, allies' abilities).
A floor has TURNS_PER_FLOOR turns (each faint costs one; fainted teammates come back): the raid is lost when they run out.

The Gen 9 Tera Raid rules inside each floor:
  HP        the Pokemon's HP x HP_MULT[stars] (1-2 stars x5, 3 x8, 4 x12, 5 x20)
  shield    from SHIELD_STARS stars, once, when the pool drops to SHIELD_AT: damage while it's up is x0.20 without Tera,
            x0.35 Terastallized into another type than the move's, x0.75 Terastallized into the move's type; it blocks
            status moves aimed at the boss; it breaks after SHIELD_HP of the pool in damage, and then the boss loses
            its next turn
  Tera Orb  always ready (TERA_CHARGES 0: no hits needed); Terastallize whenever, once per floor
  cheers    CHEERS per trainer per floor, for the whole team: "Go all-out" (+1 Atk / Sp. Atk), "Hang tough" (+1 Def /
            Sp. Def), "Heal up" (half the HP back, status cured); a cheer takes the trainer's turn
  extra     from EXTRA_STARS stars the boss acts outside its turns at BOSS_ACTIONS points of the pool: it clears its own
            stat drops and status and steals a Tera charge from each teammate, then later wipes the team's stat boosts
A cleared floor gives every trainer an item (rarity by the floor Pokemon's: loot.py "raid_<tier>") and lets them throw
one raid ball at their own copy of that Pokemon (FLOOR_CATCH; the final boss
is always caught). The final boss comes with PERFECT_IVS[stars] IVs at 31; a hidden ability is only possible from
HA_MIN_STARS stars (likelier the rarer the Pokemon, HA_CHANCE). Each trainer runs one raid per window.

Groups live in memory (a restart ends the raids in progress); the window's raid is stored (raid_windows).
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import time

from pokebot import schedule
from pokebot.config import LOGGER
from pokebot.database import db

RAID_INTERVAL = 3 * 3600
GROUP_SIZE = 4
STAR_WEIGHTS = {1: 25, 2: 25, 3: 22, 4: 18, 5: 10}
TIERS = ("common", "uncommon", "rare", "very_rare", "legendary")
HP_MULT = {1: 5, 2: 5, 3: 8, 4: 12, 5: 20}             # Gen 9 Tera Raid HP multipliers by stars
TURNS_PER_FLOOR = 15
BOSS_MOVES = 2                   # the boss moves twice per turn
SHIELD_STARS, SHIELD_AT, SHIELD_HP = 4, 0.5, 0.08
SHIELD_MULT = {"none": 0.20, "other": 0.35, "same": 0.75}
TERA_CHARGES = 0                    # the Tera Orb is always ready: Terastallize whenever (once per floor)
CHEERS = 3
EXTRA_STARS = 3
BOSS_ACTIONS = (0.75, 0.35)      # pool fractions: 1st = clear its drops + steal a Tera charge, 2nd = wipe the trainers' boosts
FLOOR_CATCH, FINAL_CATCH = 0.85, 1.0
PERFECT_IVS = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4}
HA_MIN_STARS = 3
HA_CHANCE = {"common": 0.05, "uncommon": 0.10, "rare": 0.20, "very_rare": 0.30, "legendary": 0.50}
LOBBY_TTL = 30 * 60              # a group that never starts
BOT_NAMES = ("Bot Ace", "Bot Rex", "Bot Nova")
BOT_MONS = (448, 445, 282, 149, 376, 468, 184, 248, 330, 635, 887, 1000, 983, 908)   # the bots' partners (dex), at the floor's level
MAX_DEX = 1025
STAT_KEYS = ("hp", "attack", "defense", "special-attack", "special-defense", "speed")
TIER_LABELS = {"common": "common", "uncommon": "uncommon", "rare": "rare", "very_rare": "very rare",
               "legendary": "legendary"}
TERA_TYPES = ("Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic",
              "Bug", "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy")


class RaidError(Exception):
    """A refused raid action; the message is shown to the player."""


# ---- the window's raid ----------------------------------------------------------------------------------------------
def raid_window(now=None):
    """3-hour windows until Dec 3, then 04:00 / 16:00 Argentina time (schedule.py)."""
    return schedule.window("raid", now)


def window_start(window):
    return schedule.start("raid", window)


RAID_OPEN = 170 * 60             # (3-hour windows) a raid can be started until 10 minutes before the next one opens
CLOSE_BEFORE = 10 * 60


def open_for(window):
    """How long into its window a raid can be started: until 10 minutes before the next one."""
    return schedule.length("raid", window) - CLOSE_BEFORE


OPEN_UNTIL = [0]                 # a developer's spawnraid opens the raid until then (in memory: a restart forgets it)


def is_open(now=None):
    now = time.time() if now is None else now
    w = raid_window(now)
    return now - window_start(w) < open_for(w) or now < OPEN_UNTIL[0]


def closes_at(now=None):
    w = raid_window(now)
    return max(window_start(w) + open_for(w), OPEN_UNTIL[0])


def opens_at(now=None):
    """When the next raid can be started (the start of the next window)."""
    return window_end(raid_window(now))


def _need_open(now=None):
    if not is_open(now):
        raise RaidError(f"The raid is closed. A new one opens every {schedule.hours()} hours (it can be started until 10 minutes before the next).")


def window_end(window):
    return schedule.end("raid", window)


def floor_level(stars, index):
    """The floor's level: higher with the stars and deeper floors (1 star 30 ... a 5-star final boss 100)."""
    return min(100, 15 + 15 * stars + 5 * index)


# legendaries that still evolve never show up as a raid's legendary: Type: Null, Cosmog, Cosmoem, Poipole, Meltan, Kubfu
RAID_NO_BABIES = frozenset((772, 789, 790, 803, 808, 891))


async def _species_of_tier(tier, rng):
    from pokebot.api import get_pokemon_base, get_species
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    from pokebot.wild import family_rarity
    if tier == "legendary":
        for _ in range(30):
            dex = rng.choice(sorted(ALL_LEGENDARY_MYTHICAL_SET - RAID_NO_BABIES))
            base = await get_pokemon_base(dex)
            if base:
                return dex
        return None
    for _ in range(60):
        dex = rng.randint(1, MAX_DEX)
        sp = await get_species(str(dex))
        if sp and await family_rarity(dex, sp) == tier:
            final = await final_stage(dex, sp, rng)        # raids are always the line's last evolution (Dec 16)
            if await get_pokemon_base(final):
                return final
    return None


def _species_id(node):
    try:
        return int(node["species"]["url"].rstrip("/").rsplit("/", 1)[-1])
    except (KeyError, TypeError, ValueError):
        return None


async def final_stage(dex, species, rng=random):
    """The last evolution of `dex`'s line from `dex` on (a branch picked at random: Eevee -> any Eeveelution); `dex`
    itself when it doesn't evolve or the chain can't be read."""
    from pokebot.api import get_evolution_chain
    try:
        chain = await get_evolution_chain((species or {}).get("evolution_chain"))
    except Exception:
        chain = None
    todo, node = [chain] if chain else [], None
    while todo:                                         # find dex's own node in the chain
        n = todo.pop()
        if _species_id(n) == dex:
            node = n
            break
        todo.extend(n.get("evolves_to") or [])
    while node and node.get("evolves_to"):
        nxt = [n for n in node["evolves_to"] if (_species_id(n) or MAX_DEX + 1) <= MAX_DEX]
        if not nxt:
            break
        node = rng.choice(nxt)
    return _species_id(node) if node else dex


PITY_LOW, PITY_HIGH = (1, 2), (4, 5)     # after a 1-2 star raid, the next one is 4-5 stars


def roll_stars(previous=None, rng=random):
    """The raid's stars: weighted, but right after a 1 or 2 star raid it is a 4 or 5 star one (bad-luck protection)."""
    pool = {s: w for s, w in STAR_WEIGHTS.items() if previous not in PITY_LOW or s in PITY_HIGH}
    return rng.choices(list(pool), weights=list(pool.values()))[0]


async def make_raid(window, rng=random, previous=None, stars=None):
    """Rolls a window's raid: {"window", "stars", "floors": [{"dex", "tier", "level", "tera"}]}. `previous`: the stars
    of the raid before it (for the bad-luck protection); `stars`: these stars instead (developers)."""
    stars = stars if stars in HP_MULT else roll_stars(previous, rng)
    floors = []
    for i, tier in enumerate(TIERS[:stars]):
        dex = await _species_of_tier(tier, rng)
        if dex is None:
            continue
        floors.append({"dex": dex, "tier": tier, "level": floor_level(stars, i), "tera": rng.choice(TERA_TYPES),
                       "stars": i + 1})                 # each floor plays as a raid of its own stars
    return {"window": window, "stars": stars, "floors": floors}


async def current_raid(now=None):
    """This window's raid (rolled once, then stored)."""
    window = raid_window(now)
    with db() as conn:
        row = conn.execute("SELECT data FROM raid_windows WHERE window = ?", (window,)).fetchone()
    if row:
        return json.loads(row["data"])
    with db() as conn:                                  # the last raid rolled before this one (for the pity)
        prev = conn.execute("SELECT data FROM raid_windows WHERE window < ? ORDER BY window DESC LIMIT 1", (window,)).fetchone()
    raid = await make_raid(window, previous=json.loads(prev["data"])["stars"] if prev else None)
    with db() as conn:
        conn.execute("INSERT OR IGNORE INTO raid_windows (window, data) VALUES (?, ?)", (window, json.dumps(raid)))
        row = conn.execute("SELECT data FROM raid_windows WHERE window = ?", (window,)).fetchone()
    return json.loads(row["data"])


RESET_RUNS_MARK, RESET_RUNS_UNTIL = "raid_runs_reset_2026_12_09", 1796947200     # (Dec 11, 2026 00:00 UTC)


def reset_runs_once(now=None):
    """Once (Dec 9, 2026): this window's raid can be done again by everyone (a boss charged Fly / Dig... at the end of
    every turn and couldn't be hit: NO_RAID_MOVES). Only shortly after the fix. Returns the rows freed, or None."""
    now = time.time() if now is None else now
    if now >= RESET_RUNS_UNTIL:
        return None
    with db() as conn:
        if conn.execute("SELECT 1 FROM market_meta WHERE key = ?", (RESET_RUNS_MARK,)).fetchone():
            return None
        freed = conn.execute("DELETE FROM raid_runs WHERE window = ?", (raid_window(now),)).rowcount
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, 1)", (RESET_RUNS_MARK,))
    LOGGER.info("Raid attempts of this window reset: %s trainers can do it again", freed)
    return freed


def ran_this_window(user_id, window):
    with db() as conn:
        return conn.execute("SELECT 1 FROM raid_runs WHERE window = ? AND user_id = ?", (window, user_id)).fetchone() is not None


# ---- groups -----------------------------------------------------------------------------------------------------------
GROUPS = {}                      # group id -> Group
MEMBER_OF = {}                   # user id -> group id
_next_id = [1]


class Group:
    def __init__(self, leader_id, leader_name, raid):
        self.id = _next_id[0]
        _next_id[0] += 1
        self.raid, self.window = raid, raid["window"]
        self.leader = leader_id
        self.members = [leader_id]                  # trainers, in joining order
        self.names = {leader_id: leader_name}
        self.picks = {}                             # user id -> their Pokemon's id
        self.invited = set()
        self.bots = 0
        self.state = "lobby"                        # lobby -> floor -> cleared -> ... -> done / failed
        self.floor = 0
        self.pool = self.pool_max = 0
        self.combat = None                          # the floor's battle (raid_combat.RaidCombat)
        self.thrown = {}                            # user id -> True (caught) / False on the cleared floor
        self.caught = {}                            # user id -> [species names caught]
        self.last_caught = {}                       # user id -> the Pokemon (pokedex id) just caught
        self.drops = {}                             # user id -> [item lines won]
        self.charges = {}                           # user id -> Tera Orb charges
        self.tera_used = set()
        self.cheers = {}                            # user id -> cheers left
        self.shield, self.shield_hp = False, 0
        self.actions_done = 0                       # BOSS_ACTIONS reached so far on this floor
        self.created = time.time()
        self.lock = asyncio.Lock()
        self.test = False                           # a developer's test raid (testraid): no rewards, the window not spent
        self.helpers = set()                        # members who already did this window's raid: they help, no catches or items
        self.orders = {}                            # bot name -> its order from the chat (chat.raid_order), this floor

    # -- the floor
    @property
    def floor_info(self):
        return self.raid["floors"][self.floor]

    @property
    def floor_stars(self):
        """The stars this floor plays as: floor 1 is a 1-star raid, floor 2 a 2-star one... (HP, shield, extra
        actions, 5-star sets, catches)."""
        return self.floor_info.get("stars") or min(5, self.floor + 1)

    @property
    def final(self):
        return self.floor == len(self.raid["floors"]) - 1

    async def open_floor(self, now=None):
        """Opens the current floor: the floor's Pokemon against the team (everyone's Pokemon healed, bots in the empty
        seats with their own Pokemon at the floor's level), all in one battle (raid_combat.py)."""
        from pokebot.builder import OWNED_COLS, build_pokemon, pokemon_from_row
        from pokebot.raid_combat import RaidCombat, Seat
        floor = self.floor_info
        boss = await build_floor_boss(floor, self.floor_stars)
        if boss is None:
            raise RaidError("Couldn't build the raid Pokemon. Try again in a moment.")
        seats = []
        with db() as conn:
            rows = {uid: conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id = ?",
                                      (uid, self.picks.get(uid))).fetchone() for uid in self.members}
        for uid in self.members:
            mon = await pokemon_from_row(rows[uid]) if rows[uid] else None
            if mon is not None:
                seats.append((uid, self.names.get(uid, "?"), mon))
        species = list(BOT_MONS)
        random.shuffle(species)
        for i in range(GROUP_SIZE - len(seats)):
            mon = None
            while mon is None and species:
                mon = await build_pokemon(species.pop(), level=floor["level"])
            if mon is None:
                break
            seats.append((None, BOT_NAMES[i % len(BOT_NAMES)], mon))
        if not any(uid is not None for uid, _, _ in seats):
            raise RaidError("Your raid Pokemon is gone.")
        from pokebot.builder import attach_forms
        await asyncio.gather(*(attach_forms(mon) for _, _, mon in seats))       # battle forms, as in any battle
        self.state = "floor"
        self.base_hp = boss["max_hp"]
        self.pool = self.pool_max = int(boss["max_hp"] * HP_MULT[self.floor_stars])
        if is_guild(self):                          # the guild boss: the guild's bars, stronger for each one broken
            from pokebot import guild_weekly as GW
            self.start_total = GW.guild_total(self.guild, self.week)
            self.bar_base = await GW.week_base(self.week)          # the first bar: the Pokemon's own HP
            self.bars_seen = GW.bars_at(self.start_total, self.bar_base)[0]
            self.pool = self.pool_max = GW.pool_from(self.start_total, self.bar_base)
            self.dealt = {}
            boss["heal_block"] = 10 ** 6            # it never heals (its HP is the guild's whole week)
            boss["guild_power"] = GW.power_for(self.bars_seen)    # hidden: more damage dealt, less taken
            boss["guild_boss"] = True               # stat stages never change, infinite PP, no swaps (engine)
            await guild_moveset(boss)               # no healing or boosting moves (they'd be wasted)
        self.thrown = {}
        self.shield, self.shield_hp, self.actions_done = False, 0, 0
        self.tera_used = set()                      # the Tera Orb: once per floor (its charges carry over until used)
        self.cheers = {}                            # CHEERS per trainer per floor
        self.orders = {}                            # the bots' orders were for the last floor's Pokemon
        self.combat = RaidCombat(self, boss, [Seat(f"a{i}", mon, name, uid) for i, (uid, name, mon) in enumerate(seats)], now)
        self.combat.open()
        return self.combat

    def tick(self, now=None):
        """Plays the turn when everyone picked or the timer ran out. Returns True when a turn was played."""
        c = self.combat
        if self.state == "floor" and c and c.ready(now):
            c.play_turn(now)
            return True
        return False

    def floor_drops(self):
        """A cleared floor: an item for every trainer of the group, its rarity by the floor Pokemon's (loot.py,
        "raid_<tier>")."""
        from pokebot import loot
        if self.test:                                # a test raid: no items
            return
        floor = self.floor_info
        for uid in self.members:
            if uid in self.helpers:                  # already did this raid: helping, no items
                continue
            drop = loot.roll(uid, f"raid_{floor['tier']}")
            if drop:
                self.drops.setdefault(uid, []).append(loot.drop_line(drop))

    def can_tera(self, user_id):
        return self.charges.get(user_id, 0) >= TERA_CHARGES and user_id not in self.tera_used

    def json(self, viewer):
        c = self.combat if self.state != "ready" else None
        seat_of = {sk.user_id: sk for sk in c.seats} if c else {}
        return {"id": self.id, "leader": str(self.leader), "me_leader": viewer == self.leader, "state": self.state,
                "members": [{"id": str(uid), "name": self.names.get(uid, "?"), "picked": uid in self.picks,
                             "out": uid in seat_of and not seat_of[uid].alive, "threw": self.thrown.get(uid),
                             "helper": uid in self.helpers, "title": _title(uid)}
                            for uid in self.members],
                "bots": [BOT_NAMES[i] for i in range(self.bots)], "floor": self.floor,
                "floors": len(self.raid["floors"]), "pool": self.pool, "pool_max": self.pool_max,
                "pct": round(100 * self.pool / self.pool_max, 1) if self.pool_max else 100,
                "caught": self.caught.get(viewer, []), "drops": self.drops.get(viewer, []), "my_pick": self.picks.get(viewer),
                "thrown": viewer in self.thrown, "invited": [str(u) for u in self.invited],
                "charges": self.charges.get(viewer, 0), "tera_charges": TERA_CHARGES, "tera_used": viewer in self.tera_used,
                "cheers": self.cheers.get(viewer, CHEERS), "shield": self.shield, "stars": self.raid["stars"],
                "floor_stars": self.floor_stars,
                "test": self.test, "helper": viewer in self.helpers}


def group_of(user_id):
    gid = MEMBER_OF.get(user_id)
    return GROUPS.get(gid) if gid else None


def invites_for(user_id):
    return [g for g in GROUPS.values() if user_id in g.invited and g.state == "lobby" and user_id not in g.members]


def cleanup(now=None):
    """Drops finished groups and lobbies nobody started, and groups from an old window."""
    now = now or time.time()
    window = raid_window(now)
    for gid, g in list(GROUPS.items()):
        stale = (g.state == "lobby" and now - g.created > LOBBY_TTL) or g.window != window and g.state in ("lobby", "done", "failed")
        if stale:
            disband(g)


def disband(group):
    GROUPS.pop(group.id, None)
    if group.invited:
        from pokebot.chat import drop_invites
        drop_invites(group.id)
    for uid in group.members:
        if MEMBER_OF.get(uid) == group.id:
            MEMBER_OF.pop(uid, None)


# ---- surviving a restart ---------------------------------------------------------------------------------------------
# Every group (lobby, floor battle, cleared floor...) is kept in raid_groups after each change, so a !reload or a crash
# doesn't end a raid: restore_groups brings them all back at startup. Everything is stored as one graph
# (battle_store.encode), so the Pokemon shared by the seats, the field and the boss stay shared.
_GROUP_SKIP = ("lock", "combat", "_saved")
_COMBAT_SKIP = ("R", "group", "seats")


def _group_state(g):
    c = g.combat
    return {"group": {k: v for k, v in vars(g).items() if k not in _GROUP_SKIP},
            "combat": ({k: v for k, v in vars(c).items() if k not in _COMBAT_SKIP} if c else None),
            "seats": [dict(vars(s)) for s in c.seats] if c else None}


def save_group(g):
    """Stores the group (only when something changed). Never raises: a raid goes on even if it can't be saved."""
    from pokebot.battle_store import encode
    try:
        data = json.dumps(encode(_group_state(g)), separators=(",", ":"))
    except Exception as e:                                # noqa: BLE001
        LOGGER.warning("raid group %s not saved: %s", g.id, e)
        return
    if getattr(g, "_saved", None) == data:
        return
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO raid_groups (id, data, updated_at) VALUES (?, ?, ?)",
                     (g.id, data, int(time.time())))
    g._saved = data


def sync(groups=()):
    """Saves these groups and forgets the stored ones that are gone (disbanded, cleaned up)."""
    for g in groups:
        if g is not None and GROUPS.get(g.id) is g:
            save_group(g)
    with db() as conn:
        stored = [r[0] for r in conn.execute("SELECT id FROM raid_groups")]
        gone = [gid for gid in stored if gid not in GROUPS]
        if gone:
            conn.execute(f"DELETE FROM raid_groups WHERE id IN ({','.join('?' * len(gone))})", gone)


def restore_groups(now=None):
    """Startup: brings back every stored group. The turn's timer starts again (nobody gets a move picked for them
    because of the restart). Returns how many came back."""
    import sys
    from pokebot.battle_store import decode
    from pokebot.raid_combat import CHOICE_TIME, RaidCombat, Seat
    now = now or time.time()
    with db() as conn:
        rows = conn.execute("SELECT id, data FROM raid_groups").fetchall()
    back = 0
    for row in rows:
        gid = row[0]
        try:
            state = decode(json.loads(row[1]))
            g = Group.__new__(Group)
            vars(g).update(state["group"])
            g.lock, g.combat = asyncio.Lock(), None
            if state["combat"] is not None:
                c = RaidCombat.__new__(RaidCombat)
                vars(c).update(state["combat"])
                c.R, c.group = sys.modules[__name__], g
                c.seats = []
                for sd in state["seats"]:
                    seat = Seat.__new__(Seat)
                    vars(seat).update(sd)
                    c.seats.append(seat)
                if not c.over:
                    c.deadline = now + CHOICE_TIME
                g.combat = c
        except Exception as e:                            # noqa: BLE001
            LOGGER.warning("raid group %s not restored: %s", gid, e)
            with db() as conn:
                conn.execute("DELETE FROM raid_groups WHERE id = ?", (gid,))
            continue
        g._saved = row[1]
        GROUPS[g.id] = g
        for uid in g.members:
            MEMBER_OF[uid] = g.id
        _next_id[0] = max(_next_id[0], g.id + 1)
        back += 1
    return back


async def create(user_id, name, now=None, test_stars=None):
    """A group led by this trainer. `test_stars` (developers, testraid): a test raid of a fresh roll with those stars
    (or random) - open any time, the window's raid not spent, no rewards."""
    cleanup(now)
    test = test_stars is not None
    if not test:
        _need_open(now)
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    if test:
        raid = await make_raid(raid_window(now), stars=test_stars or None)
    else:
        raid = await current_raid(now)
    if not raid["floors"]:
        raise RaidError("This raid isn't ready, try again in a moment.")
    if not test and ran_this_window(user_id, raid["window"]):
        raise RaidError(f"You already did this raid. A new one opens every {schedule.hours()} hours.")
    g = Group(user_id, name, raid)
    g.test = test
    GROUPS[g.id], MEMBER_OF[user_id] = g, g.id
    _preselect(g, user_id)
    return g


async def create_guild_boss(user_id, name, now=None):
    """A group for the guild's weekly boss (guild_weekly.py): alone with bots, or with up to 3 guild mates invited.
    The floor: this week's legendary at level 100, never Terastallized (the trainers' Tera Orb works); its HP is the guild's bars (guild_weekly.pool_from)."""
    from pokebot import guild_weekly as GW
    from pokebot.guilds import GuildError
    cleanup(now)
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    try:
        gid, week = GW.boss_check(user_id, None, now)
    except GuildError as e:
        raise RaidError(str(e))
    raid = {"window": raid_window(now), "stars": 5, "guild": gid, "week": week,
            "floors": [{"dex": GW.boss_dex(week), "tier": "legendary", "level": GW.BOSS_LEVEL, "tera": None, "stars": 5}]}
    g = Group(user_id, name, raid)
    g.guild, g.week = gid, week
    GROUPS[g.id], MEMBER_OF[user_id] = g, g.id
    _preselect(g, user_id)
    return g


def is_guild(g):
    return bool(getattr(g, "guild", None))


def invite(leader_id, target_id):
    g = group_of(leader_id)
    if not g or g.leader != leader_id or g.state != "lobby":
        raise RaidError("Only the leader of a group that hasn't started can invite.")
    if len(g.members) >= GROUP_SIZE:
        raise RaidError("The group is full.")
    if is_guild(g):
        from pokebot import guild_weekly as GW
        from pokebot.guilds import GuildError
        try:
            GW.boss_check(target_id, g.guild)
        except GuildError as e:
            raise RaidError(str(e))
    if target_id in g.members:
        raise RaidError("They're already in your group.")
    g.invited.add(target_id)
    from pokebot.chat import post_invite
    post_invite(g, target_id)                        # also in the chat: a private line, or the guild's chat
    return g


def join(user_id, name, group_id):
    g = GROUPS.get(group_id)
    if not (g and (g.test or is_guild(g))):
        _need_open()
    if not g or user_id not in g.invited or g.state != "lobby":
        raise RaidError("That invitation is gone.")
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    if len(g.members) >= GROUP_SIZE:
        raise RaidError("The group is full.")
    if is_guild(g):
        from pokebot import guild_weekly as GW
        from pokebot.guilds import GuildError
        try:
            GW.boss_check(user_id, g.guild)
        except GuildError as e:
            raise RaidError(str(e))
    elif not g.test and ran_this_window(user_id, g.window):
        g.helpers.add(user_id)                       # already did it: invited, they can still help (no catches or items)
    g.invited.discard(user_id)
    from pokebot.chat import drop_invites
    drop_invites(g.id, user_id)                      # accepted: the invitation's chat line goes
    g.members.append(user_id)
    g.names[user_id] = name
    MEMBER_OF[user_id] = g.id
    _preselect(g, user_id)
    return g


def leave(user_id):
    g = group_of(user_id)
    if not g:
        return None
    if g.state == "lobby":
        if user_id == g.leader:
            disband(g)
        else:
            g.members.remove(user_id)
            g.picks.pop(user_id, None)
            MEMBER_OF.pop(user_id, None)
    else:                                            # mid-raid: out for good; a bot takes their seat, the others go on
        MEMBER_OF.pop(user_id, None)
        seat = g.combat.seat_of(user_id) if g.combat else None
        if seat:
            seat.user_id, seat.bot = None, True
            seat.name = BOT_NAMES[g.bots % len(BOT_NAMES)]
            g.combat.choices.pop(seat.key, None)
        if user_id in g.members:
            g.members.remove(user_id)
            g.bots = min(GROUP_SIZE - len(g.members), g.bots + 1)
        if not g.members:
            disband(g)
        elif g.leader == user_id:
            g.leader = g.members[0]
    return g


def pick(user_id, mon_id):
    g = group_of(user_id)
    if not g or g.state != "lobby":
        raise RaidError("Pick your Pokemon in the group's lobby.")
    with db() as conn:
        row = conn.execute("SELECT id FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone()
    if not row:
        raise RaidError("That Pokemon isn't yours.")
    g.picks[user_id] = mon_id
    remember_pick(user_id, mon_id)
    return g


def remember_pick(user_id, mon_id):
    """The Pokemon last brought to a raid (user_settings "raid_last"): the next group starts with it picked."""
    with db() as conn:
        conn.execute("INSERT INTO user_settings (user_id, key, value) VALUES (?, 'raid_last', ?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value", (user_id, str(mon_id)))


def last_pick(user_id):
    """The remembered raid Pokemon's id, if the trainer still has it (released / traded ones are forgotten)."""
    with db() as conn:
        row = conn.execute("SELECT value FROM user_settings WHERE user_id = ? AND key = 'raid_last'", (user_id,)).fetchone()
        if not row or not str(row["value"]).isdigit():
            return None
        mid = int(row["value"])
        return mid if conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mid)).fetchone() else None


def _preselect(g, user_id):
    if user_id not in g.picks:
        mid = last_pick(user_id)
        if mid:
            g.picks[user_id] = mid


def start(leader_id, now=None):
    """The leader starts: empty seats go to bots; everyone's raid for this window is spent."""
    g = group_of(leader_id)
    if not g or g.leader != leader_id or g.state != "lobby":
        raise RaidError("Only the leader can start, from the lobby.")
    if is_guild(g):
        from pokebot import guild_weekly as GW
        from pokebot.guilds import GuildError
        try:
            for uid in g.members:
                GW.boss_check(uid, g.guild, now)
        except GuildError as e:
            raise RaidError(str(e))
    elif not g.test:
        _need_open(now)
    missing = [g.names[u] for u in g.members if u not in g.picks]
    if missing:
        raise RaidError(f"Waiting for a Pokemon from: {', '.join(missing)}.")
    g.bots = GROUP_SIZE - len(g.members)
    g.invited.clear()
    from pokebot.chat import drop_invites
    drop_invites(g.id)
    if is_guild(g):                                  # the guild boss: today's try is spent
        from pokebot import guild_weekly as GW
        GW.spend_tries(g.members, now)
    elif not g.test:                                 # a test raid doesn't spend the window's
        with db() as conn:
            for uid in g.members:
                conn.execute("INSERT OR IGNORE INTO raid_runs (window, user_id) VALUES (?, ?)", (g.window, uid))
    g.state = "ready"
    return g


# ---- the global queue ---------------------------------------------------------------------------------------------------
# A trainer with a Pokemon picked can look for a group instead of inviting friends: as soon as GROUP_SIZE are waiting,
# the GROUP_SIZE who waited longest become a group that starts at once; whoever waited QUEUE_WAIT seconds starts with
# whoever is there (bots fill the rest).
QUEUE = {}                       # user id -> {"name", "mon", "since"}
QUEUE_WAIT = 120
QUEUE_STALE = 30                 # a trainer whose Raid tab stopped asking (closed the Activity) leaves the queue


def queue_seen(user_id, now=None):
    import time as _t
    if user_id in QUEUE:
        QUEUE[user_id]["seen"] = now or _t.time()


def queue_count(now=None):
    import time as _t
    now = now or _t.time()
    for uid, e in list(QUEUE.items()):
        if now - e.get("seen", e["since"]) > QUEUE_STALE:
            QUEUE.pop(uid, None)
    return len(QUEUE)


def queue_join(user_id, name, mon_id, now=None):
    import time as _t
    now = now or _t.time()
    _need_open(now)
    window = raid_window(now)
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    if ran_this_window(user_id, window):
        raise RaidError(f"You already did this raid. A new one opens every {schedule.hours()} hours.")
    with db() as conn:
        if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone():
            raise RaidError("That Pokemon isn't yours.")
    remember_pick(user_id, mon_id)
    QUEUE[user_id] = {"name": name, "mon": mon_id, "since": QUEUE.get(user_id, {}).get("since", now), "seen": now}


def queue_leave(user_id):
    return QUEUE.pop(user_id, None) is not None


async def match_queue(now=None):
    """Makes groups out of the queue (see above). Returns the groups made."""
    import time as _t
    now = now or _t.time()
    if not is_open(now):                              # closed: nobody is looking any more
        QUEUE.clear()
        return []
    queue_count(now)                                  # the ones who left first
    made = []
    while QUEUE:
        waiting = sorted(QUEUE.items(), key=lambda kv: kv[1]["since"])
        if len(waiting) < GROUP_SIZE and now - waiting[0][1]["since"] < QUEUE_WAIT:
            break
        take = waiting[:GROUP_SIZE]
        for uid, _ in take:
            QUEUE.pop(uid, None)
        take = [(uid, e) for uid, e in take if not group_of(uid) and not ran_this_window(uid, raid_window(now))]
        if not take:
            continue
        (leader, first), rest = take[0], take[1:]
        g = await create(leader, first["name"], now)
        g.picks[leader] = first["mon"]
        for uid, e in rest:
            g.members.append(uid)
            g.names[uid] = e["name"]
            g.picks[uid] = e["mon"]
            MEMBER_OF[uid] = g.id
        start(leader, now)
        made.append(g)
    return made


# ---- building the floor's Pokemon -------------------------------------------------------------------------------
async def spawn_raid(stars=None, now=None):
    """Developers: a new raid for this window, right now - rolled again (with `stars` if given), everyone's run of this
    window forgotten, and open for RAID_OPEN from now. Returns the raid."""
    now = time.time() if now is None else now
    window = raid_window(now)
    raid = await make_raid(window, stars=stars)
    if not raid["floors"]:
        raise RaidError("Couldn't roll a raid right now, try again in a moment.")
    with db() as conn:
        conn.execute("INSERT INTO raid_windows (window, data) VALUES (?, ?) ON CONFLICT(window) DO UPDATE SET data = excluded.data",
                     (window, json.dumps(raid)))
        conn.execute("DELETE FROM raid_runs WHERE window = ?", (window,))
    OPEN_UNTIL[0] = now + RAID_OPEN
    for g in list(GROUPS.values()):                  # lobbies of the old roll start over
        if g.state == "lobby" and not g.test and g.window == window:
            disband(g)
    from pokebot.announce import raid_spawned                   # the official Discord's channel
    raid_spawned(raid, now)
    return raid


def _title(uid):
    from pokebot.titles import badge
    return badge(uid)


SET_STARS = 5                    # floors of this many stars (the legendary) use competitive sets (data/raid_sets.json)
# never on a raid boss: it moves several times a turn, so it would charge one at the end of every turn and be out of
# reach (in the sky, underground...) for the whole team's next turn
NO_RAID_MOVES = frozenset(("fly", "bounce", "dig", "dive", "phantom-force", "shadow-force", "sky-drop"))


def strip_raid_moves(boss):
    """Drops NO_RAID_MOVES from a boss (raids saved before the rule too), as long as it keeps a move."""
    keep = [m for m in boss.get("moves") or [] if m.get("slug") not in NO_RAID_MOVES]
    if keep and len(keep) < len(boss.get("moves") or []):
        boss["moves"] = keep
    return boss
_SETS = {}


def raid_set(dex):
    """The competitive set of a species for 5-star raid bosses: {"moves", "ability", "nature", "evs"} or None.
    Built by dev/tools/build_raid_sets.py from Smogon's sets: no healing, spread attacks where they keep the power."""
    if not _SETS:
        try:
            with open(os.path.join(os.path.dirname(__file__), "data", "raid_sets.json"), encoding="utf-8") as f:
                _SETS.update(json.load(f)["sets"])
        except (OSError, ValueError, KeyError):
            LOGGER.warning("raid_sets.json missing: 5-star raid bosses use their default moves")
            _SETS["-"] = None
    return _SETS.get(str(dex))


async def guild_moveset(boss):
    """The guild boss's moves without the ones it would waste (guild_weekly.wasted_move: healing, raising its own
    stats), filled back with its strongest learnable attacks. Returns the slugs dropped."""
    from pokebot import guild_weekly as GW
    from pokebot.api import get_move
    from pokebot.builder import SELF_FAINT_MOVES, STALL_MOVES, harms_itself, learnable_names
    from pokebot.movedata import max_pp
    moves = boss.get("moves") or []
    keep = [m for m in moves if not GW.wasted_move(m, boss.get("types"))]
    dropped = [m["slug"] for m in moves if m not in keep]
    if not dropped:
        return []
    have = {m["slug"] for m in keep} | set(dropped)
    names = [n for n in learnable_names(boss) if n not in have and n not in NO_RAID_MOVES
             and n not in STALL_MOVES and n not in SELF_FAINT_MOVES][:GUILD_MOVE_LOOKUPS]
    found = []
    for i in range(0, len(names), 8):
        found += [m for m in await asyncio.gather(*(get_move(n) for n in names[i:i + 8])) if m]
    attacks = [m for m in found if m.get("class") != "status" and (m.get("power") or 0) > 0
               and not GW.wasted_move(m, boss.get("types")) and not harms_itself(m) and not m.get("is_recharge")]
    attacks.sort(key=lambda m: -((m.get("power") or 0) * (1.5 if m.get("type") in (boss.get("types") or ()) else 1)
                                 * min(100, m.get("accuracy") or 100) / 100))
    covered = {m.get("type") for m in keep}
    for m in sorted(attacks, key=lambda m: m.get("type") in covered):    # a new type first, then the strongest
        if len(keep) >= 4:
            break
        if m["slug"] not in {k["slug"] for k in keep}:
            keep.append(m)
            covered.add(m.get("type"))
    if not keep:
        return []                                  # (nothing else to use: keep what it had)
    boss["moves"] = keep
    boss["pp"] = {m["slug"]: max_pp(m) for m in keep}
    return dropped


GUILD_MOVE_LOOKUPS = 40                            # learnable moves looked at to replace the wasted ones


async def build_floor_boss(floor, stars=None):
    """The floor's Pokemon for one trainer's battle (Terastallized; its HP is replaced by the shared pool). In a 5-star
    raid it comes with its competitive set: its moves, ability, nature and EVs, every IV at 31 and no item."""
    from pokebot.builder import attach_forms, build_pokemon
    s = raid_set(floor["dex"]) if stars == SET_STARS else None
    boss = None
    if s:
        boss = await build_pokemon(floor["dex"], level=floor["level"], no_self_faint=True, moves=s["moves"],
                                   ability=s.get("ability"), nature=s.get("nature"), evs=s.get("evs"),
                                   ivs={k: 31 for k in STAT_KEYS})
    if boss is None:
        boss = await build_pokemon(floor["dex"], level=floor["level"], no_self_faint=True,   # no Final Gambit / Memento,
                                   no_stall=True, skip_moves=NO_RAID_MOVES)            # no Protect, no Fly / Dig...
    if boss:
        strip_raid_moves(boss)                     # (a 5-star set: none has them, but never)
        await attach_forms(boss)
        if floor.get("tera"):                      # (the guild boss has none)
            boss["tera_type"] = floor["tera"]
    return boss


async def throw(user_id, now=None, rng=random):
    """A trainer's one raid ball at the cleared floor's Pokemon (their own copy). Returns (caught, species label)."""
    from pokebot.api import get_pokemon_base, species_label
    from pokebot.custom.tools import give_pokemon
    g = group_of(user_id)
    if not g or g.state != "cleared":
        raise RaidError("There's nothing to catch right now.")
    if user_id in g.helpers:
        raise RaidError("You already did this raid: you're here to help (no catches or items).")
    if user_id in g.thrown:
        raise RaidError("You already threw your raid ball on this floor.")
    floor = g.floor_info
    base = await get_pokemon_base(floor["dex"]) or {}
    name = base.get("species") or base.get("name") or str(floor["dex"])
    caught = rng.random() < (FINAL_CATCH if g.final else FLOOR_CATCH)
    g.thrown[user_id] = caught
    if caught and g.test:                            # a test raid: the throw shows, nothing is given
        return caught, species_label(name) + " (test: not kept)"
    if caught:
        ability = None
        hidden = base.get("hidden_abilities") or []
        if hidden and g.floor_stars >= HA_MIN_STARS and rng.random() < HA_CHANCE[floor["tier"]]:
            ability = rng.choice(hidden)
        ivs = None
        if g.final:                               # the final boss: PERFECT_IVS[stars] IVs at 31
            perfect = set(rng.sample(STAT_KEYS, PERFECT_IVS[g.floor_stars]))
            ivs = {k: 31 if k in perfect else rng.randint(0, 31) for k in STAT_KEYS}
        s = raid_set(floor["dex"]) if g.floor_stars == SET_STARS else None
        try:                                      # a 5-star catch keeps the boss's moves (the rest is its own roll)
            poke, _, _ = await give_pokemon(user_id, floor["dex"], floor["level"], ability=ability, ivs=ivs,
                                            moves=s["moves"] if s else None, met="raid", to_box=True)
        except ValueError:
            if not s:
                raise
            poke, _, _ = await give_pokemon(user_id, floor["dex"], floor["level"], ability=ability, ivs=ivs, met="raid", to_box=True)
        if ability:
            with db() as conn:
                conn.execute("UPDATE pokedex SET is_hidden_ability = 1 WHERE user_id = ? AND id = "
                             "(SELECT MAX(id) FROM pokedex WHERE user_id = ?)", (user_id, user_id))
        g.caught.setdefault(user_id, []).append(species_label(name))
        g.last_caught[user_id] = poke.get("db_id")         # the Activity shows its summary
        from pokebot import battlepass
        battlepass.event(user_id, "catch", types=poke.get("types") or ())
    return caught, species_label(name)


def guild_boss_over(g):
    """A guild boss attempt ended (its turns ran out): the damage goes to the guild's week (once)."""
    if getattr(g, "recorded", False):
        return
    g.recorded = True
    from pokebot import guild_weekly as GW
    total = max(0, g.pool_max - g.pool)
    by = {uid: g.dealt.get(uid, 0) for uid in g.members}
    GW.record(g.guild, g.week, total, by)
    base = getattr(g, "bar_base", GW.BAR_BASE)
    g.result = {"damage": total, "bars": GW.bars_at(g.start_total + total, base)[0] - GW.bars_at(g.start_total, base)[0]}


def count_raid(g):
    """The battle pass's "take part in a raid": once per raid and trainer, as soon as their first floor battle ends
    (cleared or lost), so nobody depends on pressing "next" at the end. Helpers and test raids don't count."""
    if g.test or is_guild(g):
        return
    counted = g.__dict__.setdefault("pass_counted", set())
    from pokebot import battlepass
    for uid in g.members:
        if uid not in g.helpers and uid not in counted:
            counted.add(uid)
            battlepass.event(uid, "raid_fought")


def advance(user_id):
    """After a cleared floor: everyone threw (or the leader moves on) -> the next floor, or the raid is done."""
    g = group_of(user_id)
    if not g or g.state != "cleared":
        raise RaidError("The floor isn't cleared yet.")
    if user_id != g.leader and not all(uid in g.thrown or uid in g.helpers for uid in g.members):
        raise RaidError("Waiting for everyone to throw their raid ball (or the leader to go on).")
    if g.final:
        g.state = "done"
        if not g.test:                                     # a raid cleared: the titles' count and the eggs (the pass
            from pokebot.breeding import battle_tick       # mission already counted it: count_raid)
            from pokebot.titles import track
            for uid in g.members:
                if uid not in g.helpers:
                    track(uid, "raid")
                    battle_tick(uid)
    else:
        g.floor += 1
        g.state = "ready"
    return g
