"""A gym leader battle: the world boss battle (views/boss_battle.py: trainer AI that plans ahead, switches, Terastallizes
and uses a Z-Move once) against a gym leader's team (Kanto, Johto...), with the gym's rewards instead of the boss's.

The first win gives the badge and gyms.FIRST_WIN_COINS; a rematch win gives coins and items (gyms.rematch_rewards).
"""

from __future__ import annotations

from pokebot.battle_store import resumable
from pokebot.database import db
from pokebot.gyms import FIRST_WIN_COINS, GYMS, give_badge, rematch_rewards, title_of
from pokebot import loot
from pokebot.views.boss_battle import BossBattleView


@resumable("gym")
class GymBattleView(BossBattleView):
    MET = "gym"
    FOOTER_LABEL, SIDE_NAME = "Leader", "the leader's"
    PASS_FOUGHT = "trainer_fought"
    PERSIST = BossBattleView.PERSIST + ("rematch", "test")

    def __init__(self, owner, party, team, gym_key, rematch=False, route_name=None, test=False):
        self.rematch, self.test = rematch, test         # test: a developer's testgym, no rewards
        super().__init__(owner, party, team, gym_key, None, route_name=route_name)

    @property
    def boss(self):                     # BossBattleView talks about "the boss": here, the leader
        return GYMS[self.boss_key]

    def author_text(self):
        gym = self.boss
        return f"{'Test: ' if getattr(self, 'test', False) else ''}{'Rematch: ' if self.rematch else ''}{title_of(self.boss_key)} {gym['name']} ({gym['type']})"

    def pay_victory(self, log):
        self.over, self.won = True, True
        gym = self.boss
        if getattr(self, "test", False):
            log.append(f"You beat {gym['name']} in a test battle (no rewards).")
            return
        from pokebot import battlepass
        log.extend(battlepass.event(self.owner.id, "trainer_win"))
        if gym.get("elite") and not self.rematch:
            self.elite_win(log)
            return
        if self.rematch:                                  # the Elite Four's and the Champion's too: each a battle of its own
            from pokebot.titles import track
            track(self.owner.id, "rematch")
            coins = rematch_rewards(self.boss_key)
            with db() as conn:
                conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (coins, self.owner.id))
            log.append(f"You won the rematch against {gym['name']}! You got {coins:,} coins!")
            self.drop_item(log)
            from pokebot import elite
            if gym.get("elite") and elite.is_champion(self.boss_key):
                track(self.owner.id, "champion_rematch")
                from pokebot import feed
                feed.champion(self.owner.id, True)
                self.hall_of_fame()
            return
        if not give_badge(self.owner.id, self.boss_key):      # already had it (e.g. a battle resumed after a restart)
            log.append(f"You defeated {title_of(self.boss_key)} {gym['name']} again!")
            return
        with db() as conn:                                    # the first win's coins come with the new badge, once
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (FIRST_WIN_COINS, self.owner.id))
        log.append(f"You defeated Gym Leader {gym['name']}! You got {FIRST_WIN_COINS:,} coins and the {gym['badge']}!")

    def elite_win(self, log):
        """An Elite Four member beaten for the first time: the run moves on (the party stays as it is). Each member gives
        its win and FIRST_WIN_COINS as it falls (the Champion also gives any member's still missing, from runs before
        this rule). The Champion completes it, then the Hall of Fame DM. (Rematches are separate battles: pay_victory.)"""
        from pokebot import elite
        from pokebot.gyms import elite_keys, title_of
        key, gym = self.boss_key, self.boss
        ELITE_KEYS = elite_keys(gym["region"])
        log.append(f"You defeated {title_of(key)} {gym['name']}!")
        for k in ELITE_KEYS if elite.is_champion(key) else [key]:     # this member's win and coins, once
            if give_badge(self.owner.id, k):
                with db() as conn:
                    conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (FIRST_WIN_COINS, self.owner.id))
                log.append(f"You got {FIRST_WIN_COINS:,} coins!" if k == key else
                           f"You got {FIRST_WIN_COINS:,} coins for beating {GYMS[k]['name']}!")
        nxt = elite.won_member(self.owner.id, key, self.party)
        if nxt is not None:
            if nxt == ELITE_KEYS[-1]:
                log.append(f"You beat the Elite Four! Champion {GYMS[nxt]['name']} awaits: a battle of its own, fully "
                           f"healed, with any party, and you can try again if you lose.")
            else:
                log.append(f"Next: {title_of(nxt)} {GYMS[nxt]['name']}. Your Pokemon rest: status cured, PP restored, "
                           f"items back and half their HP back (fainted ones revived).")
            return
        log.append("You are the new Champion! Wild Pokemon can now reach level 100, and rare ones show up more.")
        self.hall_of_fame()

    def hall_of_fame(self):
        """The winning party, as a picture, by DM (the Champion beaten)."""
        import asyncio
        from pokebot import elite
        from pokebot.gyms import REGIONS
        try:
            asyncio.get_running_loop().create_task(
                elite.send_hall_of_fame(self.owner.id, getattr(self.owner, "display_name", None) or self.owner.name,
                                        [dict(p) for p in self.party], self.rematch,
                                        REGIONS[self.boss["region"]]["name"]))
        except RuntimeError:                              # no running loop (a test): no DM
            pass

    def end_elite_run(self):
        """An Elite Four battle that ended without a win (lost, given up, timed out): the run is over. Not the Champion's:
        it isn't part of the run, so it can be tried again."""
        from pokebot import elite
        if self.boss.get("elite") and not elite.is_champion(self.boss_key) and not getattr(self, "test", False) \
                and not self.rematch and not self.won:
            elite.end(self.owner.id)

    def finish(self):
        self.end_elite_run()
        super().finish()

    async def on_timeout(self):
        self.end_elite_run()
        await super().on_timeout()

    def drop_item(self, log):
        """A won rematch drops an item, often of the leader's type (loot.py). The badge battle gives no item."""
        drop = loot.roll(self.owner.id, "gym")
        if drop:
            log.append(loot.drop_line(drop))

    async def flee_callback(self, interaction):
        """Giving up ends the battle (a rematch try stays spent)."""
        if not await self.begin(interaction):
            return
        async with self.lock:
            self.log = [f"You gave up against {self.boss['name']}."]
            self.over = True
            await self.refresh(interaction)
