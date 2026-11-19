"""The EV Tower: `!evtower <stat>` - six level 1 training dummies of one species, built to be fainted as fast as possible.

Every dummy
  * gives exactly 3 EVs in the tower's stat (and nothing else) - forced in code, whatever the species' natural yield is;
  * has no type immunity at all, so every move of the player can hit it (Normal/Ghost/Ground/Flying/Dark/Steel/Fairy
    species are skipped automatically);
  * has the ability No Guard (a species could never have it) so even 0%-chance-looking moves like Thunder/Blizzard/Focus
    Blast/Hypnosis never miss;
  * knows only Celebrate, which does nothing: it can't hurt the player, stall the battle or Struggle (the AI is scripted);
  * has 0 IVs everywhere and a nature that lowers its higher defence, so it has the smallest HP / Defence / Sp. Def
    the species can have at level 1.

Each KO is rewarded and saved straight away (3 EVs, Power-item bonuses, a little friendship), so leaving or timing out
mid-run never loses progress. The tower gives NO EXP (no level-ups, and the Exp. Share stays idle) and no coins: it is
a pure EV training tool, not an EXP or money farm (TOWER_COINS_PER_KO).
"""

from __future__ import annotations

import discord

from pokebot.api import get_pokemon_base, normalize_name
from pokebot.battle_store import resumable
from pokebot.builder import attach_forms, build_pokemon
from pokebot.config import LOGGER
from pokebot.engine.ai import describe_field, trim_log
from pokebot.engine.core import apply_on_entry_abilities, refresh_gas
from pokebot.engine.restrictions import is_locked_in
from pokebot.engine.stats import TYPE_CHART, apply_stats, get_type_multiplier
from pokebot.gamedata import MAX_EV_PER_STAT, MAX_EV_TOTAL, STAT_KEYS, STAT_LABELS
from pokebot.movedata import CELEBRATE
from pokebot.views.wild_battle import BattleView

TOWER_SIZE = 6
EVS_PER_KO = 3
TOWER_COINS_PER_KO = 0
TOWER_ABILITY = "No Guard"
TRAINER_NAME = "Tower Master"

# stat -> species to try, best first. The first one that really has no type immunity is used. Picked for low base
# HP / Defence / Sp. Def, and for naturally giving 3 EVs in that stat (the yield is forced to 3 anyway).
TOWER_SPECIES = {
    "hp": ("hariyama", "dondozo", "wailord"),
    "attack": ("machamp", "haxorus", "gallade"),
    "defense": ("kommo-o", "cloyster", "crustle"),
    "special-attack": ("alakazam", "delphox", "vileplume"),
    "special-defense": ("goodra", "slowking", "ludicolo"),
    "speed": ("accelgor", "cinderace", "sneasler"),
}

# every way a player may type a stat (English + Spanish); folded: lowercase letters/digits only
TOWER_ALIASES = {
    "hp": "hp", "ps": "hp", "health": "hp", "vida": "hp",
    "attack": "attack", "atk": "attack", "atq": "attack", "ataque": "attack",
    "defense": "defense", "defence": "defense", "def": "defense", "defensa": "defense",
    "specialattack": "special-attack", "spatk": "special-attack", "spa": "special-attack", "satk": "special-attack",
    "atesp": "special-attack", "atqesp": "special-attack", "ataqueespecial": "special-attack", "ataqueesp": "special-attack",
    "specialdefense": "special-defense", "specialdefence": "special-defense", "spdef": "special-defense",
    "spd": "special-defense", "sdef": "special-defense", "defesp": "special-defense", "defensaespecial": "special-defense",
    "defensaesp": "special-defense",
    "speed": "speed", "spe": "speed", "vel": "speed", "velocidad": "speed",
}


def fold(text):
    return "".join(ch for ch in normalize_name(text) if ch.isalnum())


def parse_tower_stat(text):
    return TOWER_ALIASES.get(fold(text))


def has_type_immunity(types):
    """True when any attacking type deals 0x damage to a Pokemon of these types."""
    return any(get_type_multiplier(atk, list(types)) == 0 for atk in TYPE_CHART)


def dummy_nature(base_stats):
    """The nature that cuts the higher of Defence / Sp. Def. The raised stat is always Attack (Lonely / Naughty), which the
    dummies never use."""
    return "Lonely" if base_stats.get("defense", 0) >= base_stats.get("special-defense", 0) else "Naughty"


async def pick_species(stat):
    """First candidate for this stat whose types have no immunity. Returns (key, base_data)."""
    for key in TOWER_SPECIES[stat]:
        base = await get_pokemon_base(key)
        if not base:
            continue
        if has_type_immunity(base["types"]):
            LOGGER.warning("EV Tower: %s has a type immunity, trying the next candidate", key)
            continue
        return key, base
    return None, None


async def build_dummy(key, base, stat):
    poke = await build_pokemon(
        key, level=1, ivs={k: 0 for k in STAT_KEYS}, nature=dummy_nature(base["stats"]), shiny=False,
        moves=["celebrate"], ability=TOWER_ABILITY, is_hidden_ability=False)
    if not poke:
        return None
    poke["ev_yield"] = {stat: EVS_PER_KO}
    poke["scripted_move"] = poke["moves"][0] if poke["moves"] and poke["moves"][0]["slug"] == "celebrate" else dict(CELEBRATE)
    poke["moves"] = [poke["scripted_move"]]
    poke["held_item"] = poke["start_item"] = None
    poke["side"] = "opp"
    poke["is_tower"] = True
    apply_stats(poke, heal_to_full=True)
    return poke


async def build_tower(stat):
    """Six identical dummies for the stat. Returns the list or None."""
    key, base = await pick_species(stat)
    if not key:
        return None
    dummies = [await build_dummy(key, base, stat) for _ in range(TOWER_SIZE)]
    if not all(dummies):
        return None
    for d in dummies:
        await attach_forms(d)
    return dummies


@resumable("tower")
class TowerBattleView(BattleView):
    """BattleView where the foe is a queue of six dummies. Reuses all of the battle UI and engine plumbing."""

    PERSIST = BattleView.PERSIST + ("tower", "tower_index", "stat")

    def __init__(self, owner, party, opp, route_name=None, tower=None, stat=None):
        self.tower = tower or [opp]
        self.tower_index = 0
        self.stat = stat
        super().__init__(owner, party, opp, route_name=route_name)
        for d in self.tower:
            d["side"] = "opp"
        self.field["parties"]["opp"] = list(self.tower)
        self.field["names"] = {"player": "Your", "opp": "Tower"}
        self.log = [f"{TRAINER_NAME}: \"Faint all {len(self.tower)} of my {opp['label']}!\"",
                    f"{TRAINER_NAME} sent out {opp['label']}!"]

    # ---- UI --------------------------------------------------------------------------------------------
    def build_components(self):
        self.clear_items()
        if self.over:
            return
        if self.must_switch:
            self.public_button("Choose next Pokemon", discord.ButtonStyle.primary, self.open_switch, 0)
            return
        self.add_move_buttons()
        if self.switch_options() and not is_locked_in(self.player):       # mid Fly / Dig / Outrage: no switching
            self.public_button("Pokemon", discord.ButtonStyle.secondary, self.open_switch, 2)
        self.public_button("Leave tower", discord.ButtonStyle.danger, self.flee_callback, 3)

    def make_embed(self):
        p, o = self.player, self.opp
        embed = discord.Embed(title=f"{p['name']} vs {o['label']}", color=discord.Color.purple())
        embed.set_author(name=f"EV Tower: {STAT_LABELS[self.stat]}")
        embed.set_image(url=f"attachment://{self.filename}")
        embed.add_field(name="Battle Log", value=f"```{trim_log(self.log)[-1000:]}```", inline=False)
        gained = ", ".join(f"+{v} {STAT_LABELS[k]}" for k, v in self.run_evs.items() if v) or "none yet"
        evs = p.get("evs") or {}
        embed.add_field(name="Tower Progress", value=f"Floor {min(self.tower_index + 1, len(self.tower))}/{len(self.tower)} | "
                                                     f"EVs this run: {gained}", inline=False)
        embed.add_field(name=f"{p['name']}'s EVs", value=f"{STAT_LABELS[self.stat]}: **{evs.get(self.stat, 0)}/{MAX_EV_PER_STAT}** | "
                                                         f"Total: {sum(evs.values())}/{MAX_EV_TOTAL}", inline=False)
        conditions = describe_field(self.field)
        if conditions:
            embed.add_field(name="Field", value=conditions, inline=False)
        embed.set_footer(text="Party: " + " ".join("O" if x["current_hp"] > 0 else "X" for x in self.party))
        return embed

    # ---- battle flow -----------------------------------------------------------------------------------
    def handle_events(self, log):
        ev = self.field["events"]
        if "wild_fled" in ev:                     # Roar / Whirlwind / Dragon Tail: the dummy is gone, no reward for it
            ev.discard("wild_fled")
            self.opp["blown_away"] = True
            self.opp["current_hp"] = 0
        return super().handle_events(log)

    async def flee_callback(self, interaction):
        if not await self.begin(interaction):
            return
        async with self.lock:
            self.log = [f"You left the EV Tower after {self.tower_index} of {len(self.tower)} floors."]
            self.over = True
            await self.refresh(interaction)

    async def resolve(self, interaction, log):
        p = self.player
        if self.opp["current_hp"] <= 0:
            await self.tower_ko(log)
        if not self.over:
            if p["current_hp"] <= 0:
                log.append(f"{p['name']} fainted!")
                if any(x["current_hp"] > 0 for x in self.party):
                    self.must_switch = True
                    log.append("Choose your next Pokemon!")
                else:
                    self.over = True
                    log.append("You have no more Pokemon able to battle... you blacked out!")
            elif "pivot" in self.field["events"]:
                self.must_switch = True
                log.append("Choose the Pokemon to switch in!")
        self.log = log
        await self.refresh(interaction)

    async def tower_ko(self, log):
        o = self.opp
        if o.get("blown_away"):
            log.append(f"{o['label']} was blown away! No reward for that one.")
        else:
            log.append(f"{o['label']} fainted!")
            await self.grant_kill_rewards(log, friendship=1, give_exp=False)
        self.tower_index += 1
        if self.tower_index >= len(self.tower):
            gained = ", ".join(f"+{v} {STAT_LABELS[k]}" for k, v in self.run_evs.items() if v) or "no EVs"
            log.append(f"Tower cleared! Total this run: {gained}.")
            self.over = True
            return
        nxt = self.tower[self.tower_index]
        self.opp = nxt
        self.field["active"]["opp"] = nxt
        refresh_gas(self.field)
        log.append(f"{TRAINER_NAME} sent out {nxt['label']}!")
        apply_on_entry_abilities(nxt, self.player, log, self.field)


def ev_room_note(poke, stat):
    """Warning shown at the start when the lead can't take any more EVs of the tower's stat."""
    evs = poke.get("evs") or {}
    if evs.get(stat, 0) >= MAX_EV_PER_STAT:
        return f"{poke['name']} already has the maximum {STAT_LABELS[stat]} EVs ({MAX_EV_PER_STAT})."
    if sum(evs.values()) >= MAX_EV_TOTAL:
        return f"{poke['name']} already has the maximum total EVs ({MAX_EV_TOTAL})."
    return None
