"""A gym leader battle: the world boss battle (views/boss_battle.py: trainer AI that plans ahead, switches, Terastallizes
and uses a Z-Move once) against a Kanto leader's team, with the gym's rewards instead of the boss's.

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
    FOOTER_LABEL, SIDE_NAME = "Leader", "the leader's"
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
        if self.rematch:
            coins = rematch_rewards(self.boss_key)
            with db() as conn:
                conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (coins, self.owner.id))
            log.append(f"You won the rematch against {gym['name']}! You got {coins:,} coins!")
            self.drop_item(log)
            return
        if not give_badge(self.owner.id, self.boss_key):      # already had it (e.g. a battle resumed after a restart)
            log.append(f"You defeated {title_of(self.boss_key)} {gym['name']} again!")
            return
        with db() as conn:                                    # the first win's coins come with the new badge, once
            conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (FIRST_WIN_COINS, self.owner.id))
        if gym.get("elite"):
            log.append(f"You defeated {title_of(self.boss_key)} {gym['name']}! You got {FIRST_WIN_COINS:,} coins!")
            if self.boss_key == "blue":
                log.append("You are the new Champion! Wild Pokemon can now reach level 100, and rare ones show up more.")
        else:
            log.append(f"You defeated Gym Leader {gym['name']}! You got {FIRST_WIN_COINS:,} coins and the {gym['badge']}!")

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
