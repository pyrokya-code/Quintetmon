"""A world boss battle: the player's party against a boss trainer's team, played by the AI (bosses.py holds the teams).

It is the wild battle screen (moves, Mega / Tera, switching) with a trainer on the other side, played by the planning AI
(engine/planner.py): it knows the player's move, simulates its options with the real damage rolls and plans 9 turns ahead,
and as a trainer it may also switch Pokemon and Terastallize once. When a boss Pokemon faints, the replacement with the best
simulated next turn comes in; it pivots with U-turn and is dragged out by Roar like a trainer. Winning pays the boss's
coins and a rare item; giving up or blacking out uses up the try. No EXP: it is a challenge, not training.
"""

from __future__ import annotations

import asyncio

import random

import discord

from pokebot.battle_items import apply_on_entry_item
from pokebot.battle_store import resumable
from pokebot.bosses import BOSSES
from pokebot.database import db
from pokebot.engine.ai import describe_field, trim_log
from pokebot.engine.core import (
    announce_faints,
    FORCE_EVENT, PIVOT_EVENT, apply_on_entry_abilities, can_mega, mega_evolve, on_switch_out, refresh_gas, reset_volatile,
)
from pokebot.engine.planner import BOSS_TURNS, best_switch_in, one_sided_turn
from pokebot.engine.restrictions import apply_hazards, is_locked_in
from pokebot.engine.turn import resume_turn
from pokebot import loot
from pokebot.api import normalize_name
from pokebot.config import LOGGER
from pokebot.views.wild_battle import BattleView, mark_rivals


@resumable("boss")
class BossBattleView(BattleView):
    MET = "boss"                     # a first-win gift's met location (met.py)
    TEAM_PREVIEW = True              # its team was shown before the fight: the battle's team bar shows it whole
    FOOTER_LABEL, SIDE_NAME = "Boss", "the boss's"          # gym leaders (views/gym_battle.py) change these
    PASS_FOUGHT = "boss_fought"                               # the battle pass event of a lost fight (COUNTS_AS)
    PERSIST = BattleView.PERSIST + ("team", "boss_key", "spawn_id", "ai_tera_used", "ai_z_used", "ai_mega_used", "won")

    def __init__(self, owner, party, team, boss_key, spawn_id, route_name=None):
        self.team, self.boss_key, self.spawn_id = team, boss_key, spawn_id
        self.ai_tera_used, self.ai_z_used, self.ai_mega_used, self.won = False, False, False, False
        super().__init__(owner, party, team[0], route_name=route_name)
        for p in team:
            p["side"] = "opp"
        mark_rivals(party, team)
        self.field["parties"]["opp"] = list(team)
        self.field["trainer"] = True                     # the opponent switches like a trainer (no fleeing)
        self.field["names"] = {"player": "your", "opp": self.SIDE_NAME}

    @property
    def boss(self):
        return BOSSES[self.boss_key]

    # ---- the screen ------------------------------------------------------------------------------------
    def build_components(self):
        self.clear_items()
        if self.over:
            return
        if self.revive_pending() and self.add_revive_menu():
            return
        if self.must_switch:
            self.public_button("Choose next Pokemon", discord.ButtonStyle.primary, self.open_switch, 0)
            return
        self.add_move_buttons()
        if self.switch_options() and not is_locked_in(self.player):       # mid Fly / Dig / Outrage: no switching
            self.public_button("Pokemon", discord.ButtonStyle.secondary, self.open_switch, 2)
        self.public_button("Give up", discord.ButtonStyle.danger, self.flee_callback, 3)

    def author_text(self):
        return f"World boss: {self.boss['name']}"

    def make_embed(self):
        p, o = self.player, self.opp
        embed = discord.Embed(title=f"{p['name']} vs {o['label']}", color=discord.Color.dark_red())
        embed.set_author(name=self.author_text())
        embed.set_image(url=f"attachment://{self.filename}")
        embed.add_field(name="Battle Log", value=f"```{trim_log(self.log)[-1000:]}```", inline=False)
        conditions = describe_field(self.field)
        if conditions:
            embed.add_field(name="Field", value=conditions, inline=False)
        marks = lambda team: " ".join("O" if x["current_hp"] > 0 else "X" for x in team)
        embed.set_footer(text=f"Party: {marks(self.party)}   |   {self.FOOTER_LABEL}: {marks(self.team)}")
        return embed

    # ---- the AI (engine/planner.py) ----------------------------------------------------------------------------
    def ai_options(self):
        """A boss is a trainer: it may switch, Terastallize and use a Z-Move once per battle each, and it plans BOSS_TURNS
        turns ahead."""
        return {"allow_switch": not self.__dict__.get("_mega_this_turn"), "allow_tera": not self.ai_tera_used and self.tera_here(),
                "turns": BOSS_TURNS, "allow_z": not self.__dict__.get("ai_z_used", False)}

    async def plan_opponent(self, player_move):
        """A trainer Mega Evolves (once per battle) as soon as a Pokemon that can is out, before it plans the turn, so the
        plan already uses the Mega's stats and ability. Like a player, it can't switch out on the turn it Mega Evolves."""
        megaed = False
        if not self.__dict__.get("ai_mega_used") and can_mega(self.opp) and self.opp["current_hp"] > 0:
            self.ai_mega_used = megaed = True
            mega_log = []
            mega_evolve(self.opp, self.player, self.field, mega_log, entry=False)   # its plan sees the Mega form;
            self.__dict__.setdefault("_ai_log", []).extend(mega_log)              # its ability acts in play_ai_turn
            self._ai_mega_entry = True
        self._mega_this_turn = megaed
        try:
            return await super().plan_opponent(player_move)
        finally:
            self._mega_this_turn = False

    def tera_here(self):
        """A boss that keeps its Tera for one Pokemon (Ash: Pikachu) only Terastallizes with that one out."""
        only = self.boss.get("tera_on")
        return not only or normalize_name(self.opp.get("species") or "").split("-")[0] == only

    def play_ai_turn(self, action, player_move, log):
        log.extend(self.__dict__.pop("_ai_log", []))      # the Mega Evolution happens at the start of the turn,
        if self.__dict__.pop("_ai_mega_entry", False) and self.opp["current_hp"] > 0:   # after the player's switch:
            apply_on_entry_abilities(self.opp, self.player, log, self.field)          # Trace copies who came in
        # consecutive voluntary switches make the next one cost more (planner.SWITCH_COST)
        self.field["ai_switch_streak"] = self.field.get("ai_switch_streak", 0) + 1 if action["kind"] == "switch" else 0
        if action["kind"] == "switch":                   # switches go first; then only the player's move happens
            self.ai_send(self.field["parties"]["opp"][action["idx"]], log)
            self.player_gimmicks(log)                    # the player's Mega / Tera come after the switch
            if player_move is not None:
                one_sided_turn(self.player, self.opp, player_move, log, self.field)
            return
        if self.boss.get("tera_on") and action["kind"] == "move" and not self.ai_tera_used and self.tera_here():
            action = {**action, "tera": True}           # its Tera Pokemon always Terastallizes as it attacks
        if action.get("tera"):
            self.ai_tera_used = True
        if action.get("z"):
            self.ai_z_used = True
        super().play_ai_turn(action, player_move, log)

    def best_next(self):
        """After a faint: the boss Pokemon whose simulated next turn goes best (None when none is left)."""
        alive = [p for p in self.team if p is not self.opp and p["current_hp"] > 0]
        if not alive:
            return None
        try:
            idx = best_switch_in(self.field, turns=BOSS_TURNS)
        except Exception:
            idx = None
        return self.field["parties"]["opp"][idx] if idx is not None else alive[0]

    def ai_send(self, nxt, log, dragged=False):
        old = self.opp
        if old["current_hp"] > 0:
            on_switch_out(old)
            reset_volatile(old)
            if not dragged:
                log.append(f"{self.boss['name']} withdrew {old['label']}!")
        self.opp = nxt
        self.field["active"]["opp"] = nxt
        reset_volatile(nxt)
        nxt["fresh"] = old["current_hp"] > 0   # came in mid-turn (a switch, U-turn, Roar...), not to replace a fainted one
        log.append(f"{nxt['label']} was dragged out!" if dragged else f"{self.boss['name']} sent out {nxt['label']}!")
        refresh_gas(self.field)
        apply_hazards(nxt, self.field, log)
        if nxt["current_hp"] > 0:
            apply_on_entry_abilities(nxt, self.player, log, self.field)
            apply_on_entry_item(nxt, self.field, log)

    def handle_events(self, log):
        ev = self.field["events"]
        for _ in range(4):                               # a resumed turn can raise new events: handle them in order
            if PIVOT_EVENT["opp"] in ev:                 # the boss used U-turn: its pick comes in and the turn goes on
                ev.discard(PIVOT_EVENT["opp"])
                nxt = self.best_next()
                if nxt is not None and self.opp["current_hp"] > 0:
                    self.ai_send(nxt, log)
                    if self.field["turn_open"]:
                        resume_turn(self.player, self.opp, log, self.field)
                        continue
            break
        return super().handle_events(log)

    def handle_forced(self, log):
        ev = self.field["events"]
        if FORCE_EVENT["opp"] in ev:                     # Roar / Whirlwind / Dragon Tail on the boss: a random one comes in
            ev.discard(FORCE_EVENT["opp"])
            others = [p for p in self.team if p is not self.opp and p["current_hp"] > 0]
            if others and self.opp["current_hp"] > 0 and self.player["current_hp"] > 0:
                self.ai_send(random.choice(others), log, dragged=True)
        super().handle_forced(log)

    # ---- how it ends ---------------------------------------------------------------------------------------
    async def resolve(self, interaction, log):
        while self.opp["current_hp"] <= 0 and not self.over:   # a replacement can faint on entry hazards too
            announce_faints(log, self.opp)
            nxt = await asyncio.to_thread(self.best_next)   # (a few hundred ms of simulation: off the event loop)
            if nxt is None:
                self.pay_victory(log)
                await self.give_first_win(log)
            elif self.player["current_hp"] > 0 or any(x["current_hp"] > 0 for x in self.party):
                self.ai_send(nxt, log)
            else:
                break
        if not self.over:
            p = self.player
            if p["current_hp"] <= 0:
                announce_faints(log, p)
                if any(x["current_hp"] > 0 for x in self.party):
                    self.must_switch = True
                    log.append("Choose your next Pokemon!")
                else:
                    self.over = True
                    log.append(f"You have no more Pokemon able to battle... {self.boss['name']} wins this time.")
                    if not getattr(self, "test", False):            # the battle pass counts a fight lost, too
                        from pokebot import battlepass
                        log.extend(battlepass.event(self.owner.id, self.PASS_FOUGHT))
            elif PIVOT_EVENT["player"] in self.field["events"]:
                self.must_switch = True
                log.append("Choose the Pokemon to switch in!")
        self.log = log
        await self.refresh(interaction)

    def pay_victory(self, log):
        self.over, self.won = True, True
        coins = self.boss["coins"]
        with db() as conn:
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (coins, self.owner.id))
            conn.execute("UPDATE boss_attempts SET status = 'won' WHERE spawn_id = ? AND user_id = ?",
                         (self.spawn_id, self.owner.id))
        log.append(f"You defeated {self.boss['name']}! You got {coins:,} coins!")
        from pokebot import battlepass
        log.extend(battlepass.event(self.owner.id, "boss"))
        drop = loot.roll(self.owner.id, "boss")           # always an item: rare, epic or legendary (loot.py)
        if drop:
            log.append(loot.drop_line(drop))
        from pokebot.cmds.vote import spin                # and a spin of the vote's roulette (epic / legendary training)
        from pokebot.items import add_item, item_name
        prize = spin()
        with db() as conn:
            add_item(conn, self.owner.id, prize, 1)
        log.append(f"Boss roulette: **{item_name(prize)}**!")
        gift = self.boss.get("first_win")
        if gift and not self.won_before():                # a boss's own prize, the first time it's beaten (Ash: his Greninja)
            self.first_win_gift = gift

    async def give_first_win(self, log):
        gift = self.__dict__.pop("first_win_gift", None)
        if not gift:
            return
        from pokebot.custom.tools import give_pokemon
        from pokebot.battlepass import PERFECT_IVS
        try:
            poke, slot, box = await give_pokemon(self.owner.id, gift["species"], level=gift.get("level", 50),
                                                 ability=gift.get("ability"), ivs=dict(PERFECT_IVS), met=self.MET)
            with db() as conn:                            # a 🎁 reward like the pass' Pokemon: 6x31, bound
                conn.execute("UPDATE pokedex SET no_breed = 1 WHERE user_id = ? AND id = ?",
                             (self.owner.id, poke["db_id"]))
            where = "your party" if slot else f"your box (slot {box})"
            log.append(f"First victory against {self.boss['name']}! {gift['name']} joined you! It's in {where}.")
        except Exception as e:                            # the win stays; the gift is logged to be given by hand
            LOGGER.error("Boss first-win gift failed for %s (%s): %s", self.owner.id, self.boss_key, e)

    def won_before(self):
        """True when this trainer had already beaten this boss (an earlier spawn of it)."""
        with db() as conn:
            return conn.execute("SELECT 1 FROM boss_attempts a JOIN boss_spawns s ON s.id = a.spawn_id WHERE a.user_id = ? "
                                "AND a.status = 'won' AND s.boss_key = ? AND a.spawn_id != ? LIMIT 1",
                                (self.owner.id, self.boss_key, self.spawn_id)).fetchone() is not None

    async def flee_callback(self, interaction):
        """Giving up ends the battle; the try is spent."""
        if not await self.begin(interaction):
            return
        async with self.lock:
            self.log = [f"You gave up against {self.boss['name']}."]
            self.over = True
            if self.turn > 0 and not getattr(self, "test", False):   # fought, then gave up: the pass counts it (fought)
                from pokebot import battlepass
                self.log.extend(battlepass.event(self.owner.id, self.PASS_FOUGHT))
            await self.refresh(interaction)
