"""One trainer's battle on a raid floor (raids.py): the wild battle screen against the floor's Terastallized Pokemon,
whose HP is the group's shared pool.

Every turn: what the team did since (cheers, the boss's extra actions) is applied first; then the trainer's move and
the boss's (the boss skips its move right after its shield broke; a status move at a shielded boss is blocked); then
the damage goes to the pool, the bots chip in, and the Pokemon's HP shown is the pool. No catching, switching, Mega
Evolution or Z-Moves here (as in Gen 9 raids); Terastallizing takes a full Tera Orb. The battle isn't saved for a
restart (a restart ends the raids in progress).
"""

from __future__ import annotations

import random

import discord

from pokebot import raids as R
from pokebot.checks import ACTIVE_BATTLES
from pokebot.battle_items import apply_on_entry_item
from pokebot.engine.ai import opponent_turn
from pokebot.engine.core import announce_faints, apply_on_entry_abilities, change_stages, heal_hp, terastallize
from pokebot.engine.damage import effective_speed
from pokebot.engine.turn import end_turn
from pokebot.engine.status_moves import execute_move
from pokebot.views.wild_battle import BattleView


class RaidBattleView(BattleView):
    PERSIST_KIND = "raid"                  # not registered for a resume: a restart drops it

    def __init__(self, owner, mon, boss, group):
        self.group = group
        super().__init__(owner, [mon], boss, route_name="Raid")
        g = group
        boss["max_hp"] = g.pool_max            # the HP bar is the shared pool
        boss["current_hp"] = g.pool
        self.sync_boss()

    # ---- the shared pool -----------------------------------------------------------------------------------------
    def sync_boss(self):
        g = self.group
        self.opp["current_hp"] = max(0, g.pool) if g.state in ("floor", "cleared") else self.opp["current_hp"]
        self.opp["raid_shield"] = g.shield

    def mega_available(self):
        return False

    def z_available(self):
        return False

    def tera_available(self):
        return super().tera_available() and self.group.can_tera(self.owner.id)

    def build_components(self):
        self.clear_items()
        if self.over:
            return
        self.add_move_buttons()
        g = self.group
        left = g.cheers.get(self.owner.id, R.CHEERS)
        if left > 0 and not self.must_switch:
            for kind, label in (("attack", "Cheer: Go all-out"), ("defense", "Cheer: Hang tough"), ("heal", "Cheer: Heal up")):
                self.public_button(f"{label} ({left})", discord.ButtonStyle.success, self.make_cheer_callback(kind), 3)
        self.public_button("Leave floor", discord.ButtonStyle.danger, self.flee_callback, 4)

    # ---- the team's events, at the start of this trainer's turn ---------------------------------------------------------
    def apply_pending(self, log):
        g, p, o, who = self.group, self.player, self.opp, self.owner.id
        events, g.pending[who] = g.pending.get(who, []), []
        for ev in events:
            if ev == "cheer_attack" and p["current_hp"] > 0:
                log.append("Your team cheered: Go all-out!")
                change_stages(p, p, [{"stat": "atk", "change": 1}, {"stat": "spa", "change": 1}], log, self.field)
            elif ev == "cheer_defense" and p["current_hp"] > 0:
                log.append("Your team cheered: Hang tough!")
                change_stages(p, p, [{"stat": "def", "change": 1}, {"stat": "spd", "change": 1}], log, self.field)
            elif ev == "cheer_heal" and p["current_hp"] > 0:
                log.append("Your team cheered: Heal up!")
                p["status"] = None
                heal_hp(p, p["max_hp"] // 2, log, f"{p['label']} recovered HP!")
            elif ev == "action1":
                log.append(f"{o['label']} is gathering its power! It cleared its stat drops and status!")
                o["stat_stages"] = {k: max(0, v) for k, v in o["stat_stages"].items()}
                o["status"], o["confused"] = None, 0
                log.append("It drained some of the Tera Orb's energy!")
            elif ev == "action2":
                log.append(f"{o['label']} unleashed a wave of energy! Your Pokemon's stat boosts were wiped out!")
                p["stat_stages"] = {k: min(0, v) for k, v in p["stat_stages"].items()}

    # ---- a turn ---------------------------------------------------------------------------------------------------
    def play_ai_turn(self, action, player_move, log):
        g, p, o, who = self.group, self.player, self.opp, self.owner.id
        if g.state != "floor":
            return
        self.sync_boss()
        self.apply_pending(log)
        before = o["current_hp"]
        was_tera = bool(p.get("terastallized"))
        if player_move is not None and g.shield and player_move.get("class") == "status" \
                and player_move.get("target") == "target":
            log.append(f"{p['label']} used {player_move['name']}... but the shield blocked it!")
            opponent_turn(p, o, log, self.field, move=action["move"])
        elif who in g.skip and player_move is not None:       # its shield just broke: it can't move this turn
            g.skip.discard(who)
            from pokebot.engine.turn import begin_turn
            begin_turn(p, o, self.field)
            log.append(f"{o['label']} is reeling from its broken shield and can't move!")
            execute_move(p, o, player_move, log, self.field)
            announce_faints(log, p)
            end_turn(p, o, log, self.field)
        else:
            super().play_ai_turn(action, player_move, log)
        if p.get("terastallized") and not was_tera:
            g.tera_used.add(who)
        after = o["current_hp"]
        damage, healed = max(0, before - after), max(0, after - before)
        if damage > 0 and player_move is not None and player_move.get("class") != "status":
            g.charge(who)
            if g.can_tera(who) and who not in g.tera_used and g.charges.get(who) == R.TERA_CHARGES:
                log.append("Your Tera Orb is fully charged! You can Terastallize.")
        bots, happened = g.hit(who, damage, healed)
        if bots:
            log.append(f"Your raid partners attacked! ({100 * bots / g.pool_max:.0f}% of its HP)")
        if "shield" in happened:
            log.append(f"{o['label']} put up a Tera shield! Attacks deal much less damage now.")
        if "shield_broke" in happened:
            log.append(f"{o['label']}'s shield broke! It is stunned.")
        self.sync_boss()

    def make_cheer_callback(self, kind):
        async def callback(interaction):
            if not await self.begin(interaction, self.turn):
                return
            async with self.lock:
                g, log = self.group, []
                if g.state != "floor":
                    await self.resolve(interaction, log)
                    return
                try:
                    g.cheer(self.owner.id, kind)
                except R.RaidError as e:
                    await interaction.followup.send(str(e))
                    return
                action = await self.plan_opponent(None)        # the cheer takes the turn: the boss still moves
                self.play_ai_turn(action, None, log)
                await self.resolve(interaction, log)
        return callback

    # ---- how a floor ends for this trainer --------------------------------------------------------------------------
    async def resolve(self, interaction, log):
        g, p, who = self.group, self.player, self.owner.id
        self.sync_boss()
        if g.state in ("cleared", "ready", "done") or g.pool <= 0:
            log.append(f"{self.opp['label']} was defeated! The floor is cleared: throw your raid ball from the Raid panel.")
            self.over = True
        elif g.state == "failed":
            log.append("The raid failed... Everyone ran out of time or Pokemon.")
            self.over = True
        elif p["current_hp"] <= 0:
            announce_faints(log, p)
            if g.drop_out(who):
                log.append("The raid failed... Everyone ran out of time or Pokemon.")
            else:
                log.append("You're out of this floor. Your team fights on!")
            self.over = True
        elif g.turns_left(who) <= 0:
            log.append("Out of time for this floor!")
            if g.drop_out(who):
                log.append("The raid failed... Everyone ran out of time or Pokemon.")
            self.over = True
        self.log = log
        await self.refresh(interaction)

    async def flee_callback(self, interaction):
        if not await self.begin(interaction):
            return
        async with self.lock:
            failed = self.group.drop_out(self.owner.id)
            log = ["You left the floor."] + (["The raid failed... Everyone ran out of time or Pokemon."] if failed else [])
            self.over = True
            self.log = log
            await self.refresh(interaction)

    def finish(self):
        super().finish()
        ACTIVE_BATTLES.discard(self.owner.id)


async def start_floor_battle(ctx, user_id):
    """The 'raidfloor' command: this trainer's battle on their group's current floor (opening it if it's the first)."""
    from pokebot.builder import pokemon_from_row, OWNED_COLS
    from pokebot.database import db
    g = R.group_of(user_id)
    if g is None:
        await ctx.send("You're not in a raid group.")
        return False
    async with g.lock:
        if g.state not in ("ready", "floor"):
            await ctx.send("There's no floor to fight right now.")
            return False
        if user_id in ACTIVE_BATTLES:
            await ctx.send("You're already in a battle!")
            return False
        if g.state == "floor" and (user_id in g.out or user_id in g.started):
            await ctx.send("You already fought this floor.")
            return False
        floor = g.floor_info
        boss = await R.build_floor_boss(floor)
        if boss is None:
            await ctx.send("Couldn't build the raid Pokemon. Try again in a moment.")
            return False
        if g.state == "ready":
            g.start_floor(boss["max_hp"])
        with db() as conn:
            row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND id = ?",
                               (user_id, g.picks.get(user_id))).fetchone()
        mon = await pokemon_from_row(row) if row else None
        if mon is None:
            await ctx.send("Your raid Pokemon is gone.")
            g.drop_out(user_id)
            return False
        g.started.add(user_id)
        ACTIVE_BATTLES.add(user_id)
    view = RaidBattleView(ctx.author, mon, boss, g)
    view.log.append(f"Raid floor {g.floor + 1}/{len(g.raid['floors'])}: {view.opp['label']} appeared!")
    terastallize(view.opp, view.log, view.field)            # a Tera Raid Pokemon: Terastallized from the start
    pair = [(view.player, view.opp), (view.opp, view.player)]
    random.shuffle(pair)                                    # both out at once: fastest first, a speed tie a coin flip
    pair.sort(key=lambda mf: effective_speed(mf[0], view.field), reverse=True)
    for m, foe in pair:
        apply_on_entry_abilities(m, foe, view.log, view.field)
    for m, _ in pair:
        apply_on_entry_item(m, view.field, view.log)
    await view.send_initial(ctx)
    return True
