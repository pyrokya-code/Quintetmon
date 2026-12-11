"""!gym (Spanish !gimnasio) and !badges (!medallas): the gym leaders (gyms.py; Kanto for now, more regions later).

`!gym` lists the leaders; `!gym brock [party slot]` challenges one: the first time for the badge, after that the daily
rematch against the leader's legendary team. Both open with the team preview (views/team_preview.py).
"""

from __future__ import annotations

import time

import discord

from pokebot.bot import bot
from pokebot.database import db
from pokebot.gyms import (
    FIRST_WIN_COINS, GYMS, cap_party, gym_level, REMATCH_COINS, badges_of, build_gym_team, claim_rematch, find_gym, give_rematch_back,
    ready, rematch_ready_at, wild_ceiling, GYM_KEYS, elite_done, locked_reason, title_of, region_block, is_rematch,
)
from pokebot.views.gym_battle import GymBattleView
from pokebot.views.team_preview import PreviewFightView

TYPE_COLORS = {"Rock": 0xB8A038, "Water": 0x6890F0, "Electric": 0xF8D030, "Grass": 0x78C850, "Poison": 0xA040A0,
               "Psychic": 0xF85888, "Fire": 0xF08030, "Ground": 0xE0C068}


class GymView(PreviewFightView):
    FOREIGN = "Challenge a leader yourself from Battle."

    def __init__(self, user_id, key, rematch, slot=None, test=False):
        super().__init__(user_id, slot)
        self.key, self.rematch, self.previous, self.test = key, rematch, None, test
        self.COLOR = discord.Color(TYPE_COLORS.get(GYMS[key]["type"], 0x888888))

    @property
    def gym(self):
        return GYMS[self.key]

    def opponent_name(self):
        return self.gym["name"]

    def title(self):
        return f"{'Test: ' if self.test else ''}{'Rematch: ' if self.rematch else ''}{title_of(self.key)} {self.gym['name']}"

    def preview_text(self):
        if self.elite:
            return ("Team preview: choose your lead below. The Elite Four is one run: your Pokemon don't heal between "
                    "battles, and losing sends you back to Lorelei.")
        if self.test:
            return ("Test battle: choose your lead below. No badge, coins or items, and no rematch is used.")
        if self.rematch:
            return ("Team preview: choose your lead below. The leader has already picked its own (it can't see yours). "
                    "Today's rematch is used once you choose.")
        return (f"Team preview: choose your lead below. The leader has already picked its own (it can't see yours). "
                f"Win to earn the {self.gym['badge']}.")

    @property
    def elite(self):
        """Part of the Elite Four run: the four members' first battles (not the Champion, rematches or tests)."""
        from pokebot import elite
        return bool(self.gym.get("elite")) and not self.test and not self.rematch and not elite.is_champion(self.key)

    def blocked(self):
        region = region_block(self.user_id, self.key)        # only that region's Pokemon (tests too: same rules)
        if region:
            return region
        if self.test:
            return None
        if self.elite:
            from pokebot import elite
            run = elite.current(self.user_id)
            if run and run["party"] != elite.party_ids(self.user_id):   # no swapping halfway
                elite.end(self.user_id)
                return "Your party changed, so your Elite Four run is over. Start again with Lorelei."
        if self.gym.get("elite") and not self.rematch:      # the run's order (the Champion: after Lance)
            reason = locked_reason(self.user_id, self.key)
            if reason:
                return reason
        if self.rematch and self.previous is None and rematch_ready_at(self.user_id, self.key) > time.time():
            return f"You already fought today's rematch against {self.gym['name']}."
        return None

    async def build_team(self):
        return await build_gym_team(self.key, self.rematch)

    def claim(self):
        if not self.rematch or self.test:
            return True
        previous = claim_rematch(self.user_id, self.key)
        if previous is False:
            return False
        self.previous = previous
        return True

    def give_back(self):
        if self.rematch and self.previous is not None:
            give_rematch_back(self.user_id, self.key, self.previous)

    def route_name(self):
        return self.title()

    def prepare_party(self, party):
        """The preview shows the run's carried HP / status (the battle applies the same in make_view)."""
        if not self.elite:
            return
        from pokebot import elite
        run = elite.current(self.user_id)
        if run and run["party"] == elite.party_ids(self.user_id):
            cap_party(party, gym_level(self.key, self.rematch))
            elite.apply(party, run, reorder=False)

    def make_view(self, owner, party, team, route_name=None):
        cap_party(party, gym_level(self.key, self.rematch))        # the challenger fights at the leader's level at most
        from pokebot import elite
        if self.elite:                                      # the Elite Four: one run, the party as the last battle left it
            run = elite.current(self.user_id) or elite.start(self.user_id, self.rematch, party)
            elite.apply(party, run)
        return GymBattleView(owner, party, team, self.key, self.rematch, route_name=route_name, test=self.test)


def registered(user_id):
    with db() as conn:
        return conn.execute("SELECT 1 FROM trainers WHERE user_id = ?", (user_id,)).fetchone() is not None


@bot.hybrid_command(name="gym", aliases=["gyms", "leader", "leaders"])
async def gym_cmd(ctx, leader: str = None, slot: str = None):
    """The gym leaders: `!gym` lists them, `!gym brock` challenges one (for the badge, then a daily rematch)."""
    if not registered(ctx.author.id):
        await ctx.send("You must first choose a starter.")
        return
    badges, now = badges_of(ctx.author.id), time.time()
    if leader is None:
        embed = discord.Embed(title="Gym Leaders", color=discord.Color.blue(),
                              description=f"Each leader has a level (Brock the lowest, Giovanni the highest): your Pokemon fight at "
                                          f"that level at most. First win: the badge and {FIRST_WIN_COINS:,} coins. "
                                          f"After that, a daily level 100 rematch against a legendary team: "
                                          f"{REMATCH_COINS:,} coins and an item.")
        embed.add_field(name="Rule", value="Kanto Pokemon only (#1-151 and their forms), on both sides.", inline=False)
        for key, g in GYMS.items():
            if not ready(key):
                status = "Coming soon"
            elif key not in badges and locked_reason(ctx.author.id, key, badges):
                status = locked_reason(ctx.author.id, key, badges)
            elif key not in badges:
                status = f"Challenge for the {g['badge']}"
            elif not ready(key, rematch=True):
                status = f"{g['badge']} won. Rematch: coming soon"
            else:
                at = rematch_ready_at(ctx.author.id, key)
                status = (f"{g['badge']} won. Rematch ready" if at <= now
                          else f"{g['badge']} won. Next rematch <t:{int(at)}:R>")
            embed.add_field(name=f"{'✅ ' if key in badges else ''}{g['name']} ({g['type']})", value=status, inline=False)
        embed.set_footer(text=f"Badges: {len(badges & set(GYM_KEYS))}/{len(GYM_KEYS)}"
                              + (" · Champion" if elite_done(badges) else ""))
        await ctx.send(embed=embed)
        return
    key = find_gym(leader)
    if key is None:
        await ctx.send(f"There is no gym leader called **{leader}**. Leaders: {', '.join(g['name'] for g in GYMS.values())}.")
        return
    g = GYMS[key]
    rematch = is_rematch(key, badges)
    if not rematch and locked_reason(ctx.author.id, key, badges):
        await ctx.send(locked_reason(ctx.author.id, key, badges))
        return
    if not ready(key, rematch):
        await ctx.send(f"{g['name']}'s {'rematch ' if rematch else ''}team isn't ready yet. Coming soon!")
        return
    region = region_block(ctx.author.id, key)
    if region:
        await ctx.send(region)
        return
    if rematch:
        at = rematch_ready_at(ctx.author.id, key)
        if at > now:
            await ctx.send(f"You already fought today's rematch against {g['name']}. Next one <t:{int(at)}:R>.")
            return
    embed = discord.Embed(title=f"{'Rematch: ' if rematch else ''}{title_of(key)} {g['name']}",
                          color=discord.Color(TYPE_COLORS.get(g["type"], 0x888888)),
                          description=(f"{g['city']} - {g['type']} type. Level {gym_level(key, rematch)} team"
                                       + ("." if rematch else ": your Pokemon fight at that level at most.")
                                       + (" Legendary team, one try per day: it is used when the battle starts."
                                          if rematch else " You can try as many times as you like.")))
    embed.add_field(name="Reward", value=(f"{REMATCH_COINS:,} coins and an item" if rematch
                                          else f"The {g['badge']} and {FIRST_WIN_COINS:,} coins"), inline=False)
    await ctx.send(embed=embed, view=GymView(ctx.author.id, key, rematch, slot))


@bot.hybrid_command(name="badges")
async def badges_cmd(ctx):
    """Your gym badges and what they do for wild encounters."""
    won = badges_of(ctx.author.id)
    badges = won & set(GYM_KEYS)
    lines = [f"{'✅' if k in won else '⬜'} {g['badge']} ({g['name']})" for k, g in GYMS.items()]
    embed = discord.Embed(title=f"{ctx.author.display_name}'s badges: {len(badges)}/{len(GYM_KEYS)}",
                          color=discord.Color.gold(), description="\n".join(lines))
    embed.add_field(name="Effect", value=(f"Wild Pokemon up to level {wild_ceiling(len(badges), elite_done(won))}, and rare "
                                          "Pokemon appear more often with every badge (and once you beat the Champion)."),
                    inline=False)
    await ctx.send(embed=embed)
