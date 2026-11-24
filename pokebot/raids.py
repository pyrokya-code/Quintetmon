"""Raids: a dungeon of floors that up to four trainers clear together, Gen 9 Tera Raid style.

Every RAID_INTERVAL (3 hours, the same windows as the legendaries) a new raid opens, the same for everyone: 1-5 stars,
It can be started only in the first RAID_OPEN (50) minutes of its window, so everyone looks for a group at once;
groups already fighting finish it. One floor per star with rarity going up (1 star: a common; 2 stars: a common, then an uncommon boss; ... 5 stars: up
to a legendary as the final boss). Each floor's Pokemon is Terastallized. Right after a 1 or 2 star raid, the next one
is always 4 or 5 stars.

A trainer opens a group and invites friends (up to GROUP_SIZE trainers); when the leader starts, empty seats are taken
by bots. Everyone brings ONE Pokemon, healed before every floor. On a floor each trainer fights the floor's Pokemon in
their own battle, all at once, and every hit comes off one shared HP pool; the bots chip in after every trainer's turn.
A trainer has TURNS_PER_FLOOR turns per floor; the raid is lost when every trainer is out of turns or fainted with the
pool still up.

The Gen 9 Tera Raid rules inside each floor:
  HP        the Pokemon's HP x HP_MULT[stars] (1-2 stars x5, 3 x8, 4 x12, 5 x20)
  shield    from SHIELD_STARS stars, once, when the pool drops to SHIELD_AT: damage while it's up is x0.20 without Tera,
            x0.35 Terastallized into another type than the move's, x0.75 Terastallized into the move's type; it blocks
            status moves aimed at the boss; it breaks after SHIELD_HP of the pool in damage, and then the boss loses
            its next move against every trainer
  Tera Orb  Terastallizing needs TERA_CHARGES charges, one per direct-damaging hit; once per raid
  cheers    CHEERS per trainer per raid, for the whole team: "Go all-out" (+1 Atk / Sp. Atk), "Hang tough" (+1 Def /
            Sp. Def), "Heal up" (half the HP back, status cured); a cheer takes the trainer's turn
  extra     from EXTRA_STARS stars the boss acts outside its turns at BOSS_ACTIONS points of the pool: it clears its own
            stat drops and status and steals a Tera charge from each trainer, then later wipes the trainers' stat boosts
A cleared floor gives every trainer an item (rarity by the floor Pokemon's: loot.py "raid_<tier>") and lets them throw
one raid ball at their own copy of that Pokemon (FLOOR_CATCH; the final boss
is always caught). The final boss comes with PERFECT_IVS[stars] IVs at 31; a hidden ability is only possible from
HA_MIN_STARS stars (likelier the rarer the Pokemon, HA_CHANCE). Each trainer runs one raid per window.

Groups live in memory (a restart ends the raids in progress); the window's raid is stored (raid_windows).
"""

from __future__ import annotations

import asyncio
import json
import random
import time

from pokebot.config import LOGGER
from pokebot.database import db

RAID_INTERVAL = 3 * 3600
GROUP_SIZE = 4
STAR_WEIGHTS = {1: 25, 2: 25, 3: 22, 4: 18, 5: 10}
TIERS = ("common", "uncommon", "rare", "very_rare", "legendary")
HP_MULT = {1: 5, 2: 5, 3: 8, 4: 12, 5: 20}             # Gen 9 Tera Raid HP multipliers by stars
TURNS_PER_FLOOR = 15
BOT_HIT = 0.45                   # a bot's hit: this share of the Pokemon's own HP, per round of the trainers
SHIELD_STARS, SHIELD_AT, SHIELD_HP = 4, 0.5, 0.08
SHIELD_MULT = {"none": 0.20, "other": 0.35, "same": 0.75}
TERA_CHARGES = 3
CHEERS = 3
EXTRA_STARS = 3
BOSS_ACTIONS = (0.75, 0.35)      # pool fractions: 1st = clear its drops + steal a Tera charge, 2nd = wipe the trainers' boosts
FLOOR_CATCH, FINAL_CATCH = 0.85, 1.0
PERFECT_IVS = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4}
HA_MIN_STARS = 3
HA_CHANCE = {"common": 0.05, "uncommon": 0.10, "rare": 0.20, "very_rare": 0.30, "legendary": 0.50}
LOBBY_TTL = 30 * 60              # a group that never starts
BOT_NAMES = ("Bot Ace", "Bot Rex", "Bot Nova")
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
    return int((time.time() if now is None else now) // RAID_INTERVAL)


RAID_OPEN = 50 * 60              # a raid can be started only in the first 50 minutes of its window (everyone at once)


def is_open(now=None):
    now = time.time() if now is None else now
    return now - raid_window(now) * RAID_INTERVAL < RAID_OPEN


def closes_at(now=None):
    return raid_window(now) * RAID_INTERVAL + RAID_OPEN


def opens_at(now=None):
    """When the next raid can be started (the start of the next window)."""
    return window_end(raid_window(now))


def _need_open(now=None):
    if not is_open(now):
        raise RaidError("The raid is closed. A new one opens every 3 hours, for 50 minutes.")


def window_end(window):
    return (window + 1) * RAID_INTERVAL


def floor_level(stars, index):
    """The floor's level: higher with the stars and deeper floors (1 star 30 ... a 5-star final boss 100)."""
    return min(100, 15 + 15 * stars + 5 * index)


async def _species_of_tier(tier, rng):
    from pokebot.api import get_pokemon_base, get_species
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
    from pokebot.wild import rarity_of
    if tier == "legendary":
        for _ in range(30):
            dex = rng.choice(sorted(ALL_LEGENDARY_MYTHICAL_SET))
            base = await get_pokemon_base(dex)
            if base:
                return dex
        return None
    for _ in range(60):
        dex = rng.randint(1, MAX_DEX)
        sp = await get_species(str(dex))
        if sp and rarity_of(dex, sp) == tier and await get_pokemon_base(dex):
            return dex
    return None


PITY_LOW, PITY_HIGH = (1, 2), (4, 5)     # after a 1-2 star raid, the next one is 4-5 stars


def roll_stars(previous=None, rng=random):
    """The raid's stars: weighted, but right after a 1 or 2 star raid it is a 4 or 5 star one (bad-luck protection)."""
    pool = {s: w for s, w in STAR_WEIGHTS.items() if previous not in PITY_LOW or s in PITY_HIGH}
    return rng.choices(list(pool), weights=list(pool.values()))[0]


async def make_raid(window, rng=random, previous=None):
    """Rolls a window's raid: {"window", "stars", "floors": [{"dex", "tier", "level", "tera"}]}. `previous`: the stars
    of the raid before it (for the bad-luck protection)."""
    stars = roll_stars(previous, rng)
    floors = []
    for i, tier in enumerate(TIERS[:stars]):
        dex = await _species_of_tier(tier, rng)
        if dex is None:
            continue
        floors.append({"dex": dex, "tier": tier, "level": floor_level(stars, i), "tera": rng.choice(TERA_TYPES)})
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
        self.turns = {}                             # user id -> turns used on this floor
        self.out = set()                            # trainers out of this floor (fainted / out of turns)
        self.thrown = {}                            # user id -> True (caught) / False on the cleared floor
        self.caught = {}                            # user id -> [species names caught]
        self.drops = {}                             # user id -> [item lines won]
        self.charges = {}                           # user id -> Tera Orb charges
        self.tera_used = set()
        self.cheers = {}                            # user id -> cheers left
        self.pending = {}                           # user id -> [events to apply at their next turn]
        self.shield, self.shield_hp, self.shield_done = False, 0, False
        self.skip = set()                           # trainers the boss skips next (its shield just broke)
        self.actions_done = 0                       # BOSS_ACTIONS reached so far on this floor
        self.created = time.time()
        self.lock = asyncio.Lock()

    # -- the floor
    @property
    def floor_info(self):
        return self.raid["floors"][self.floor]

    @property
    def final(self):
        return self.floor == len(self.raid["floors"]) - 1

    def start_floor(self, base_hp):
        """Opens the current floor; `base_hp` is the floor Pokemon's max HP at its level."""
        self.state = "floor"
        self.base_hp = base_hp
        self.pool = self.pool_max = int(base_hp * HP_MULT[self.raid["stars"]])
        self.turns = {uid: 0 for uid in self.members}
        self.out, self.thrown, self.started = set(), {}, set()
        self.pending = {uid: [] for uid in self.members}
        self.shield, self.shield_hp, self.shield_done, self.skip, self.actions_done = False, 0, False, set(), 0

    def hit(self, user_id, damage, healed=0):
        """A trainer's turn: their damage (already cut by the shield) and the Pokemon's own healing on the pool, then
        the bots' share. Returns (bots' damage, [what happened: "shield", "shield_broke", "action1", "action2"])."""
        self.turns[user_id] = self.turns.get(user_id, 0) + 1
        happened = []
        self.pool = max(0, min(self.pool_max, self.pool - max(0, damage) + max(0, healed)))
        if self.shield and damage > 0:
            self.shield_hp -= damage
            if self.shield_hp <= 0:
                self.shield = False
                self.skip = set(self.members)            # the boss loses its next move against everyone
                happened.append("shield_broke")
        bots = 0
        if self.pool > 0 and self.bots:
            bots = int(self.base_hp * BOT_HIT * self.bots / max(1, len(self.members)))
            if self.shield:
                bots = int(bots * SHIELD_MULT["none"])
            self.pool = max(0, self.pool - bots)
        stars = self.raid["stars"]
        if self.pool > 0 and stars >= SHIELD_STARS and not self.shield_done and self.pool <= self.pool_max * SHIELD_AT:
            self.shield, self.shield_done = True, True
            self.shield_hp = int(self.pool_max * SHIELD_HP)
            happened.append("shield")
        while self.pool > 0 and stars >= EXTRA_STARS and self.actions_done < len(BOSS_ACTIONS) \
                and self.pool <= self.pool_max * BOSS_ACTIONS[self.actions_done]:
            self.actions_done += 1
            kind = f"action{self.actions_done}"
            happened.append(kind)
            if kind == "action1":                        # it steals a Tera charge from every trainer
                for uid in self.members:
                    self.charges[uid] = max(0, self.charges.get(uid, 0) - 1)
            for uid in self.members:
                self.pending.setdefault(uid, []).append(kind)
        if self.pool <= 0 and self.state == "floor":
            self.state = "cleared"
            self.floor_drops()
        return bots, happened

    def floor_drops(self):
        """A cleared floor: an item for every trainer of the group, its rarity by the floor Pokemon's (loot.py,
        "raid_<tier>"), half the time of its Tera Type when there's one."""
        from pokebot import loot
        floor = self.floor_info
        for uid in self.members:
            drop = loot.roll(uid, f"raid_{floor['tier']}", theme=floor.get("tera"))
            if drop:
                self.drops.setdefault(uid, []).append(loot.drop_line(drop))

    def charge(self, user_id):
        self.charges[user_id] = min(TERA_CHARGES, self.charges.get(user_id, 0) + 1)

    def can_tera(self, user_id):
        return self.charges.get(user_id, 0) >= TERA_CHARGES and user_id not in self.tera_used

    def cheer(self, user_id, kind):
        """A cheer for the whole team (applied to each trainer's Pokemon at their next turn)."""
        if kind not in ("attack", "defense", "heal"):
            raise RaidError("Unknown cheer.")
        left = self.cheers.get(user_id, CHEERS)
        if left <= 0:
            raise RaidError("You have no cheers left.")
        self.cheers[user_id] = left - 1
        for uid in self.members:
            self.pending.setdefault(uid, []).append(f"cheer_{kind}")

    def turns_left(self, user_id):
        return max(0, TURNS_PER_FLOOR - self.turns.get(user_id, 0))

    def drop_out(self, user_id):
        """A trainer can't go on this floor (fainted / no turns left). Returns True when that loses the raid: every
        trainer who started this floor is out (and nobody else is fighting)."""
        self.out.add(user_id)
        if self.state == "floor" and self.pool > 0 and all(uid in self.out or uid not in self.started for uid in self.members):
            self.state = "failed"
            return True
        return False

    def json(self, viewer):
        return {"id": self.id, "leader": str(self.leader), "me_leader": viewer == self.leader, "state": self.state,
                "members": [{"id": str(uid), "name": self.names.get(uid, "?"), "picked": uid in self.picks,
                             "out": uid in self.out, "turns_left": self.turns_left(uid) if self.state == "floor" else None,
                             "threw": self.thrown.get(uid), "fighting": uid in getattr(self, "started", ())}
                            for uid in self.members],
                "bots": [BOT_NAMES[i] for i in range(self.bots)], "floor": self.floor,
                "floors": len(self.raid["floors"]), "pool": self.pool, "pool_max": self.pool_max,
                "pct": round(100 * self.pool / self.pool_max, 1) if self.pool_max else 100,
                "caught": self.caught.get(viewer, []), "drops": self.drops.get(viewer, []), "my_pick": self.picks.get(viewer),
                "thrown": viewer in self.thrown, "invited": [str(u) for u in self.invited],
                "charges": self.charges.get(viewer, 0), "tera_charges": TERA_CHARGES, "tera_used": viewer in self.tera_used,
                "cheers": self.cheers.get(viewer, CHEERS), "shield": self.shield,
                "stars": self.raid["stars"], "out": viewer in self.out,
                "me_fighting": viewer in getattr(self, "started", ())}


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
    for uid in group.members:
        if MEMBER_OF.get(uid) == group.id:
            MEMBER_OF.pop(uid, None)


async def create(user_id, name, now=None):
    cleanup(now)
    _need_open(now)
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    raid = await current_raid(now)
    if not raid["floors"]:
        raise RaidError("This raid isn't ready, try again in a moment.")
    if ran_this_window(user_id, raid["window"]):
        raise RaidError("You already did this raid. A new one opens every 3 hours.")
    g = Group(user_id, name, raid)
    GROUPS[g.id], MEMBER_OF[user_id] = g, g.id
    return g


def invite(leader_id, target_id):
    g = group_of(leader_id)
    if not g or g.leader != leader_id or g.state != "lobby":
        raise RaidError("Only the leader of a group that hasn't started can invite.")
    if len(g.members) >= GROUP_SIZE:
        raise RaidError("The group is full.")
    if target_id in g.members:
        raise RaidError("They're already in your group.")
    g.invited.add(target_id)
    return g


def join(user_id, name, group_id):
    _need_open()
    g = GROUPS.get(group_id)
    if not g or user_id not in g.invited or g.state != "lobby":
        raise RaidError("That invitation is gone.")
    if group_of(user_id):
        raise RaidError("You're already in a raid group.")
    if len(g.members) >= GROUP_SIZE:
        raise RaidError("The group is full.")
    if ran_this_window(user_id, g.window):
        raise RaidError("You already did this raid. A new one opens every 3 hours.")
    g.invited.discard(user_id)
    g.members.append(user_id)
    g.names[user_id] = name
    MEMBER_OF[user_id] = g.id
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
    else:                                            # mid-raid: out for good; the others go on
        g.out.add(user_id)
        MEMBER_OF.pop(user_id, None)
        if user_id in g.members:
            g.members.remove(user_id)
            g.bots = min(GROUP_SIZE - len(g.members), g.bots + 1)     # a bot takes the seat
        if not g.members:
            disband(g)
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
    return g


def start(leader_id, now=None):
    """The leader starts: empty seats go to bots; everyone's raid for this window is spent."""
    g = group_of(leader_id)
    if not g or g.leader != leader_id or g.state != "lobby":
        raise RaidError("Only the leader can start, from the lobby.")
    _need_open(now)
    missing = [g.names[u] for u in g.members if u not in g.picks]
    if missing:
        raise RaidError(f"Waiting for a Pokemon from: {', '.join(missing)}.")
    g.bots = GROUP_SIZE - len(g.members)
    g.invited.clear()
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
        raise RaidError("You already did this raid. A new one opens every 3 hours.")
    with db() as conn:
        if not conn.execute("SELECT 1 FROM pokedex WHERE user_id = ? AND id = ?", (user_id, mon_id)).fetchone():
            raise RaidError("That Pokemon isn't yours.")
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
async def build_floor_boss(floor):
    """The floor's Pokemon for one trainer's battle (Terastallized; its HP is replaced by the shared pool)."""
    from pokebot.builder import attach_forms, build_pokemon
    boss = await build_pokemon(floor["dex"], level=floor["level"])
    if boss:
        await attach_forms(boss)
        boss["tera_type"] = floor["tera"]
    return boss


async def throw(user_id, now=None, rng=random):
    """A trainer's one raid ball at the cleared floor's Pokemon (their own copy). Returns (caught, species label)."""
    from pokebot.api import get_pokemon_base, species_label
    from pokebot.custom.tools import give_pokemon
    g = group_of(user_id)
    if not g or g.state != "cleared":
        raise RaidError("There's nothing to catch right now.")
    if user_id in g.thrown:
        raise RaidError("You already threw your raid ball on this floor.")
    floor = g.floor_info
    base = await get_pokemon_base(floor["dex"]) or {}
    name = base.get("species") or base.get("name") or str(floor["dex"])
    caught = rng.random() < (FINAL_CATCH if g.final else FLOOR_CATCH)
    g.thrown[user_id] = caught
    if caught:
        ability = None
        hidden = base.get("hidden_abilities") or []
        if hidden and g.raid["stars"] >= HA_MIN_STARS and rng.random() < HA_CHANCE[floor["tier"]]:
            ability = rng.choice(hidden)
        ivs = None
        if g.final:                               # the final boss: PERFECT_IVS[stars] IVs at 31
            perfect = set(rng.sample(STAT_KEYS, PERFECT_IVS[g.raid["stars"]]))
            ivs = {k: 31 if k in perfect else rng.randint(0, 31) for k in STAT_KEYS}
        poke, _, _ = await give_pokemon(user_id, floor["dex"], floor["level"], ability=ability, ivs=ivs)
        if ability:
            with db() as conn:
                conn.execute("UPDATE pokedex SET is_hidden_ability = 1 WHERE user_id = ? AND id = "
                             "(SELECT MAX(id) FROM pokedex WHERE user_id = ?)", (user_id, user_id))
        g.caught.setdefault(user_id, []).append(species_label(name))
    return caught, species_label(name)


def advance(user_id):
    """After a cleared floor: everyone threw (or the leader moves on) -> the next floor, or the raid is done."""
    g = group_of(user_id)
    if not g or g.state != "cleared":
        raise RaidError("The floor isn't cleared yet.")
    if user_id != g.leader and not all(uid in g.thrown for uid in g.members):
        raise RaidError("Waiting for everyone to throw their raid ball (or the leader to go on).")
    if g.final:
        g.state = "done"
    else:
        g.floor += 1
        g.state = "ready"
    return g
