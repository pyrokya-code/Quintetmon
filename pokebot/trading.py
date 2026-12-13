"""Trading (!trade / !offer / !canceltrade)."""

from __future__ import annotations

import re

import discord

from pokebot.i18n import LocalizedView
from pokebot.bot import bot
from pokebot.builder import OWNED_COLS, gender_tag, pokemon_from_row
from pokebot.checks import ACTIVE_BATTLES, TRADES, not_busy
from pokebot.database import db
from pokebot.gamedata import STAT_KEYS
from pokebot.items import add_item, is_built_in, item_name
from pokebot.ownership import allocate_id, get_box_pokemon
from pokebot.views.summary import nature_text


def parse_pokemon_ref(text):
    """'3' / 'p3' / 'party 3' -> ('party', 3); 'b12' / 'box 12' -> ('box', 12); anything else -> None."""
    s = "".join(str(text or "").lower().split())
    m = re.fullmatch(r"(party|p|box|b)?(\d+)", s)
    if not m:
        return None
    kind = "box" if m.group(1) in ("box", "b") else "party"
    n = int(m.group(2))
    if kind == "party" and not 1 <= n <= 6:
        return None
    return kind, n


PASS_BOUND = "Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold."


async def trade_snapshot(row):
    """Everything the trade screen shows about a Pokemon. Moves are deliberately left out (private)."""
    poke = await pokemon_from_row(row)
    if not poke:
        return None
    return {"db_id": row["id"], "slot": row["slot"], "id": poke["id"], "name": poke["name"], "level": poke["level"],
            "gender": poke.get("gender"), "shiny": bool(poke.get("shiny")), "types": list(poke["types"]),
            "held": item_name(poke["held_item"]) if poke.get("held_item") else "None",
            "nature": poke["nature"], "ability": poke.get("ability") or "Unknown",
            "hidden_ability": bool(poke.get("is_hidden_ability")), "ivs": dict(poke["ivs"]),
            "stats": {k: poke[k] for k in ("max_hp", "attack", "defense", "special-attack", "special-defense", "speed")},
            "sprite": poke.get("front_sprite")}


def trade_summary_text(snap, detailed):
    st = snap["stats"]
    lines = [f"**#{snap['id']} {snap['name']}** {gender_tag(snap['gender'])}{' [SHINY]' if snap['shiny'] else ''} - Lv {snap['level']}",
             f"Type: {', '.join(snap['types'])} (its held item stays with its trainer)",
             f"HP {st['max_hp']} | Atk {st['attack']} | Def {st['defense']}\n"
             f"SpA {st['special-attack']} | SpD {st['special-defense']} | Spe {st['speed']}"]
    if detailed:
        iv = snap["ivs"]
        iv_total = sum(iv.get(k, 0) for k in STAT_KEYS)
        lines.append(f"Nature: {nature_text(snap['nature'])}\n"
                     f"Ability: **{snap['ability']}**{' [HA]' if snap['hidden_ability'] else ''}\n"
                     f"IVs: {iv_total}/186 (" + "/".join(str(iv.get(k, 0)) for k in STAT_KEYS) + ")")
    else:
        lines.append("Nature / ability / IVs: hidden")
    return "\n".join(lines)


class TradeSession:
    def __init__(self, starter_user, partner):
        self.users = {starter_user.id: starter_user, partner.id: partner}
        self.starter_id, self.partner_id = starter_user.id, partner.id
        self.offers = {starter_user.id: None, partner.id: None}
        self.confirmed = set()
        self.accepted = False
        self.done = False
        self.view = None


class TradeView(LocalizedView):
    def __init__(self, session):
        super().__init__(timeout=60)           # short while waiting for the partner, extended once accepted
        self.session = session
        self.message = None
        self.sync_buttons()

    def sync_buttons(self):
        self.clear_items()
        if self.session.done:
            return
        if not self.session.accepted:
            accept = discord.ui.Button(label="Accept trade", style=discord.ButtonStyle.success)
            accept.callback = self.accept_callback
            self.add_item(accept)
            decline = discord.ui.Button(label="Decline", style=discord.ButtonStyle.danger)
            decline.callback = self.cancel_callback
            self.add_item(decline)
            return
        both = all(self.session.offers.values())
        confirm = discord.ui.Button(label="Confirm trade", style=discord.ButtonStyle.success, disabled=not both)
        confirm.callback = self.confirm_callback
        cancel = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.danger)
        cancel.callback = self.cancel_callback
        self.add_item(confirm)
        self.add_item(cancel)

    def make_embed(self, footer=None, color=None):
        s = self.session
        a, b = s.users[s.starter_id], s.users[s.partner_id]
        detailed = True
        embed = discord.Embed(title=f"Trade: {a.display_name} <-> {b.display_name}",
                              color=color or discord.Color.orange())
        if not s.accepted:
            embed.description = f"{b.mention}, **{a.display_name}** wants to trade with you. Accept?"
        else:
            embed.description = ("Offer a Pokemon. "
                                 "Changing an offer resets the confirmations. Both of you must press **Confirm trade**.")
            for user in (a, b):
                snap = s.offers[user.id]
                mark = " (confirmed)" if user.id in s.confirmed else ""
                embed.add_field(name=f"{user.display_name} offers{mark}",
                                value=trade_summary_text(snap, detailed) if snap else "*nothing yet*", inline=True)
        if footer:
            embed.set_footer(text=footer)
        return embed

    async def update(self):
        self.sync_buttons()
        if self.message:
            try:
                await self.message.edit(embed=self.make_embed(), view=None if self.session.done else self)
            except discord.HTTPException:
                pass

    def release(self):
        self.session.done = True
        for uid in self.session.users:
            TRADES.pop(uid, None)
        self.stop()

    async def close(self, text, color=None):
        self.release()
        if self.message:
            try:
                await self.message.edit(embed=self.make_embed(footer=text, color=color or discord.Color.red()), view=None)
            except discord.HTTPException:
                pass

    async def on_timeout(self):
        if not self.session.done:
            await self.close("The trade timed out.")

    def in_trade(self, interaction):
        return interaction.user.id in self.session.users

    async def accept_callback(self, interaction):
        s = self.session
        if interaction.user.id != s.partner_id:
            await interaction.response.send_message("Only the person who was asked can accept.")
            return
        if s.accepted or s.done:
            await interaction.response.defer()
            return
        s.accepted = True
        self.timeout = 600                       # discord.py re-reads this the next time the view is (re)sent
        self.sync_buttons()
        await interaction.response.edit_message(embed=self.make_embed(), view=self)

    async def cancel_callback(self, interaction):
        if not self.in_trade(interaction):
            await interaction.response.send_message("This isn't your trade!")
            return
        await interaction.response.defer()
        await self.close(f"{interaction.user.display_name} cancelled the trade.")

    async def confirm_callback(self, interaction):
        s = self.session
        if not self.in_trade(interaction):
            await interaction.response.send_message("This isn't your trade!")
            return
        if s.done or not all(s.offers.values()):
            await interaction.response.defer()
            return
        s.confirmed.add(interaction.user.id)
        if len(s.confirmed) < 2:
            await interaction.response.edit_message(embed=self.make_embed(), view=self)
            return
        await interaction.response.defer()
        ok, message = self.execute()
        self.release()
        if self.message:
            await self.message.edit(embed=self.make_embed(footer=message, color=discord.Color.green() if ok else discord.Color.red()),
                                    view=None)

    def execute(self):
        """Swaps the two Pokemon in one transaction after re-checking that each still belongs to its trader. Every Pokemon
        gets a fresh id in its new trainer's own group and takes over the exact place (party slot or box slot) the other
        traded Pokemon leaves, so neither trainer's party or box layout changes. A held item is not traded: it goes back
        to its trainer's bag."""
        s = self.session
        a_id, b_id = s.starter_id, s.partner_id
        snap_a, snap_b = s.offers[a_id], s.offers[b_id]
        with db() as conn:
            ra = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (a_id, snap_a["db_id"])).fetchone()
            rb = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (b_id, snap_b["db_id"])).fetchone()
            if not ra or not rb:
                return False, "Trade failed: one of the Pokemon is no longer where it was."
            if ra["no_breed"] or rb["no_breed"]:
                return False, PASS_BOUND
            conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (a_id, ra["id"]))
            conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (b_id, rb["id"]))
            for row, new_owner, place in ((ra, b_id, rb), (rb, a_id, ra)):
                cols = dict(row)
                if cols.get("held_item") and not is_built_in(cols["held_item"]):   # the held item stays with its trainer
                                                    # (back to their bag); a plate / memory is its type: it goes along
                    add_item(conn, row["user_id"], cols["held_item"], 1)
                    cols["held_item"] = None
                cols.update(user_id=new_owner, id=allocate_id(conn, new_owner), slot=place["slot"], box_slot=place["box_slot"])
                conn.execute(f"INSERT INTO pokedex ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
        return True, f"Trade complete! {snap_a['name']} and {snap_b['name']} found new trainers."


@bot.hybrid_command(name="trade")
@not_busy()
async def trade(ctx, partner: discord.Member = None):
    """Starts a trade: `!trade @friend`, then both use `!offer` and confirm."""
    if partner is None or partner.bot or partner.id == ctx.author.id:
        await ctx.send("Pick another trainer to trade with (not yourself).")
        return
    if partner.id in ACTIVE_BATTLES or partner.id in TRADES:
        await ctx.send(f"**{partner.display_name}** is busy right now (battle or another trade).")
        return
    with db() as conn:
        for user in (ctx.author, partner):
            owned = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ?", (user.id,)).fetchone()[0]
            if not owned:
                await ctx.send(f"**{user.display_name}** has no Pokemon to trade yet.")
                return
    from pokebot.security import transfer_block
    for user in (ctx.author, partner):
        blocked = transfer_block(user.id)
        if blocked:
            await ctx.send(f"**{user.display_name}**: {blocked}")
            return
    session = TradeSession(ctx.author, partner)
    view = TradeView(session)
    session.view = view
    TRADES[ctx.author.id] = TRADES[partner.id] = session
    view.message = await ctx.send(embed=view.make_embed(), view=view)


@bot.hybrid_command(name="offer")
async def offer(ctx, *, pokemon_ref: str = None):
    """Chooses the Pokemon you put up in your open trade: `!offer 2` (party slot) or `!offer box 5`."""
    session = TRADES.get(ctx.author.id)
    if not session or session.done:
        await ctx.send("You have no open trade.")
        return
    if not session.accepted:
        await ctx.send("Wait until your partner accepts the trade first.")
        return
    ref = parse_pokemon_ref(pokemon_ref)
    if not ref:
        await ctx.send("Pick a Pokemon to offer.")
        return
    kind, n = ref
    if kind == "party":
        with db() as conn:
            row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = ? LIMIT 1",
                               (ctx.author.id, n)).fetchone()
    else:
        row = get_box_pokemon(ctx.author.id, n)
    if not row:
        await ctx.send(f"You don't have a Pokemon in {'Party Slot' if kind == 'party' else 'Box Slot #'}{n}.")
        return
    if row["no_breed"]:
        await ctx.send(PASS_BOUND)
        return
    async with ctx.typing():
        snap = await trade_snapshot(row)
    if not snap:
        await ctx.send("Couldn't load that Pokemon right now. Try again.")
        return
    session.offers[ctx.author.id] = snap
    session.confirmed.clear()
    await session.view.update()
    await ctx.send(f"**{ctx.author.display_name}** offers **{snap['name']}** (Lv {snap['level']}).")


@bot.hybrid_command(name="canceltrade")
async def canceltrade(ctx):
    """Cancels your open trade."""
    session = TRADES.get(ctx.author.id)
    if not session or session.done:
        await ctx.send("You have no open trade.")
        return
    await session.view.close(f"{ctx.author.display_name} cancelled the trade.")
