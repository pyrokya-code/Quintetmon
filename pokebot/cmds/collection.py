"""Party / box management commands, including !release."""

from __future__ import annotations

import discord

from pokebot.i18n import LocalizedView
from pokebot.bot import bot
from pokebot.boxfilter import EGG_GROUPS, SORTS, attach_needed, matches, parse_box_args, sort_rows
from pokebot.api import normalize_name, species_label
from pokebot.builder import OWNED_COLS, gender_tag, held_form_info, safe_json, shown_name
from pokebot.checks import ACTIVE_BATTLES, TRADES, not_busy
from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET
from pokebot.database import db
from pokebot.items import add_item, item_name
from pokebot.ownership import (
    close_party_gaps,
    find_owned,
    first_free_slot,
    get_box_pokemon,
    party_slot,
    send_to_box,
    swap_party_box,
    swap_party_slots,
    take_from_box,
)
from pokebot.views.collection import BoxView
from pokebot.views.summary import render_pokemon_summary


@bot.hybrid_command(name="info", aliases=["stats", "summary"])
async def info(ctx, slot: int = 1):
    """Shows summary for a Pokemon in your active Party (slots 1-6)."""
    if not (1 <= slot <= 6):
        await ctx.send("Party slots must be between 1 and 6.")
        return
    with db() as conn:
        row = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot = ? LIMIT 1",
                           (ctx.author.id, slot)).fetchone()
    if not row:
        await ctx.send(f"Your Party Slot {slot} is empty!")
        return
    await render_pokemon_summary(ctx, row)


@bot.hybrid_command(name="infobox", aliases=["boxinfo"])
async def infobox(ctx, box_slot: int):
    """Shows summary for a Pokemon stored in your Storage Box by its Box Slot (1, 2, 3...)."""
    row = get_box_pokemon(ctx.author.id, box_slot)
    if not row:
        await ctx.send(f"Could not find any Pokemon in your Storage Box at Box Slot #{box_slot}!")
        return
    await render_pokemon_summary(ctx, row)


def battle_level_note(row):
    cap = row.get("battle_level")
    return f" (battles at Lv.{cap})" if cap and cap < row["level"] else ""


HELD_FORM_ABILITIES = {"groudon-primal": "Desolate Land", "kyogre-primal": "Primordial Sea", "rayquaza-mega": "Delta Stream"}


@bot.hybrid_command(name="party", aliases=["team"])
async def party(ctx):
    with db() as conn:
        rows = conn.execute(
            "SELECT id, pokemon_id, pokemon_name, nickname, level, nature, friendship, slot, shiny, ability, is_hidden_ability, gender, "
            "battle_level, held_item, moves FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
            (ctx.author.id,)).fetchall()
    if not rows:
        await ctx.send(f"**{ctx.author.name}**, your Party is empty. Choose a starter first!")
        return
    embed = discord.Embed(title=f"{ctx.author.name}'s Party", color=discord.Color.blue())
    for r in rows:
        held_form = held_form_info({"species": normalize_name(r["pokemon_name"]), "held_item": r["held_item"],
                                    "moves": [{"slug": s} for s in safe_json(r["moves"], [])]})
        shown = shown_name(r["nickname"], r["pokemon_name"])
        ability = f"**{r['ability'] or 'Unknown'}**{' [HA]' if r['is_hidden_ability'] else ''}"
        if held_form:                                  # Primal Groudon / Kyogre: the form they battle in
            shown = f"{r['nickname']} ({held_form['label']})" if r["nickname"] else held_form["label"]
            ability = f"**{HELD_FORM_ABILITIES.get(held_form['form'], r['ability'] or 'Unknown')}**"
        details = f" | {r['nature']} | Ability: {ability}"
        embed.add_field(
            name=f"Slot {r['slot']}: #{r['pokemon_id']} {shown} {gender_tag(r['gender'])}{' [SHINY]' if r['shiny'] else ''}",
            value=f"Level {r['level']}{battle_level_note(r)}{details}",
            inline=False)
    await ctx.send(embed=embed)


@bot.hybrid_command(name="box", aliases=["storage"])
async def box(ctx, *, args: str = None):
    """Browse your Storage Box: `!box [page] [filters] [sort:<order>]`. Filters: species names or `#dex` numbers (comma
    separated), `-name` to exclude, `shiny`, `legendary`, `item` / `noitem` / `item:leftovers` (held items), `move:earthquake` (can learn it), `egg:field`
    (egg group). Orders: level,
    dex, name, nature, ability, iv, ev, shiny, item, recent (add `:asc` or `:desc` to flip it). Examples: `!box pikachu`,
    `!box #25`, `!box shiny`, `!box item:orb`, `!box sort:level`, `!box sort:iv 2`."""
    flt = parse_box_args(args)
    if flt.bad_sort:
        await ctx.send(f"I can't sort by **{flt.bad_sort}**. Orders: {', '.join(f'`{k}`' for k in SORTS if k != 'slot')} "
                       "(add `:asc` or `:desc`), e.g. `sort:level`.")
        return
    with db() as conn:
        rows = conn.execute(
            "SELECT id, box_slot, pokemon_id, pokemon_name, nickname, level, nature, shiny, ability, is_hidden_ability, gender, "
            "ivs, evs, held_item FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL ORDER BY box_slot ASC",
            (ctx.author.id,)
        ).fetchall()

    if not rows:
        await ctx.send(
            f"**{ctx.author.name}**, your Storage Box is empty!"
        )
        return

    total = len(rows)                                    # every row carries its stored box_slot, so filters never renumber
    if flt.bad_egg:
        await ctx.send(f"I don't know the egg group **{flt.bad_egg}**. Groups: "
                       f"{', '.join(f'`{g}`' for g in EGG_GROUPS)}, e.g. `egg:field`.")
        return
    rows = await attach_needed(rows, flt)
    if flt.active:
        rows = [r for r in rows if matches(r, flt)]
        if not rows:
            await ctx.send(f"No Pokemon in your Storage Box match **{flt.describe()}**.")
            return
    rows = sort_rows(rows, flt)

    view = BoxView(
        ctx.author.id,
        ctx.author.name,
        rows,
        start_page=flt.page,
        filter_text=flt.describe() if flt.active else None,
        total=total,
        sort_text=flt if flt.sort else None
    )

    await ctx.send(
        embed=view.make_embed(),
        view=view
    )


@bot.hybrid_command(name="swap", aliases=["switchpoke"])
@not_busy()
async def swap(ctx, party_slot: int, box_slot: int):
    """Swaps a Pokemon in your Party (slot 1-6) with a Pokemon in your Storage Box (slot 1, 2, 3...)."""
    if not (1 <= party_slot <= 6):
        await ctx.send("Party slot must be between 1 and 6.")
        return
    box_poke = get_box_pokemon(ctx.author.id, box_slot)
    if not box_poke:
        await ctx.send(f"No stored Box Pokemon found at Box Slot #{box_slot}.")
        return
    with db() as conn:
        party_poke = conn.execute("SELECT id, pokemon_name FROM pokedex WHERE user_id = ? AND slot = ?",
                                  (ctx.author.id, party_slot)).fetchone()
        if party_poke:
            swap_party_box(conn, ctx.author.id, party_poke["id"], party_slot, box_poke["id"], box_slot)
            msg = f"Swapped **{party_poke['pokemon_name']}** (Party Slot {party_slot}) with **{box_poke['pokemon_name']}** (Box Slot #{box_slot})!"
        else:
            take_from_box(conn, ctx.author.id, box_poke["id"], party_slot)
            msg = f"Moved **{box_poke['pokemon_name']}** from Box Slot #{box_slot} to Party Slot {party_slot}!"
    await ctx.send(msg)


@bot.hybrid_command(name="reorder", aliases=["lead"])
@not_busy()
async def reorder(ctx, slot_a: int, slot_b: int):
    """Swaps two Pokemon inside your party, e.g. `!reorder 1 3` (slot 1 is your lead)."""
    if not (1 <= slot_a <= 6 and 1 <= slot_b <= 6) or slot_a == slot_b:
        await ctx.send("Pick two different party slots between 1 and 6.")
        return
    with db() as conn:
        rows = {r["slot"]: r for r in conn.execute(
            "SELECT id, pokemon_name, slot FROM pokedex WHERE user_id = ? AND slot IN (?, ?)", (ctx.author.id, slot_a, slot_b))}
        for s in (slot_a, slot_b):
            if s not in rows:
                await ctx.send(f"Party slot {s} is empty.")
                return
        a, b = rows[slot_a], rows[slot_b]
        swap_party_slots(conn, ctx.author.id, (a["id"], slot_a), (b["id"], slot_b))
    await ctx.send(f"Swapped **{a['pokemon_name']}** (Slot {slot_a}) with **{b['pokemon_name']}** (Slot {slot_b})!")


@bot.hybrid_command(name="deposit", aliases=["store"])
@not_busy()
async def deposit(ctx, party_slot: int):
    """Sends a party Pokemon to your Storage Box, e.g. `!deposit 2`."""
    if not (1 <= party_slot <= 6):
        await ctx.send("Party slot must be between 1 and 6.")
        return
    with db() as conn:
        mons = conn.execute("SELECT id, pokemon_name, slot FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6 ORDER BY slot",
                            (ctx.author.id,)).fetchall()
        target = next((m for m in mons if m["slot"] == party_slot), None)
        if not target:
            await ctx.send(f"Party Slot {party_slot} is empty.")
            return
        if len(mons) == 1:
            await ctx.send("You cannot deposit your last party Pokemon!")
            return
        stored_at = send_to_box(conn, ctx.author.id, target["id"])
        close_party_gaps(conn, ctx.author.id)
    await ctx.send(f"Moved **{target['pokemon_name']}** from Party Slot {party_slot} into your Storage Box (Box Slot #{stored_at})!")


@bot.hybrid_command(name="withdraw", aliases=["retrieves"])
@not_busy()
async def withdraw(ctx, box_slot: int):
    """Takes a Pokemon out of your Storage Box into the first free Party slot."""
    box_poke = get_box_pokemon(ctx.author.id, box_slot)
    if not box_poke:
        await ctx.send(f"No stored Box Pokemon found at Box Slot #{box_slot}.")
        return
    with db() as conn:
        slot = first_free_slot(conn, ctx.author.id)
        if slot is None:
            await ctx.send("Your party is full (6/6). Send one to the Box first.")
            return
        take_from_box(conn, ctx.author.id, box_poke["id"], slot)
    await ctx.send(f"**{box_poke['pokemon_name']}** joined your party in Party Slot {slot}!")


RELEASE_MAX_AT_ONCE = 10


class ReleaseConfirmView(LocalizedView):
    """Confirmation prompt for !release. Nothing is deleted until the owner presses the red button."""

    def __init__(self, ctx, rows, where):
        super().__init__(timeout=60)
        self.ctx, self.rows, self.where = ctx, rows, where
        self.message = None
        self.done = False
        yes = discord.ui.Button(label=f"Release {len(rows)}" if len(rows) > 1 else "Release", style=discord.ButtonStyle.danger)
        yes.callback = self.confirm
        no = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary)
        no.callback = self.cancel
        self.add_item(yes)
        self.add_item(no)

    async def confirm(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("This isn't your Pokemon!")
            return
        if self.done:
            await interaction.response.defer()
            return
        self.done = True
        self.stop()
        uid = self.ctx.author.id
        if uid in TRADES or (uid in ACTIVE_BATTLES and self.where != "box"):     # (a battle only holds the party)
            await interaction.response.edit_message(content="You're busy with a battle or trade - release cancelled.", view=None)
            return
        ids = [r["id"] for r in self.rows]
        with db() as conn:
            marks = ",".join("?" * len(ids))
            current = conn.execute(f"SELECT id, held_item, slot, favorite, no_breed, pokemon_name FROM pokedex WHERE user_id = ? AND id IN ({marks})",
                                   (uid, *ids)).fetchall()
            if any(r["no_breed"] for r in current):
                await interaction.response.edit_message(content="Reward Pokemon 🎁 stay with their trainer: they can't be released.", view=None)
                return
            favs = [r["pokemon_name"] for r in current if r["favorite"]]
            if favs:                                             # ★ favorites are never released by mistake
                await interaction.response.edit_message(content="Favorites can't be released (unmark the ♥ first) - release cancelled.",
                                                        view=None)
                return
            if len(current) != len(ids):
                await interaction.response.edit_message(content="Something changed in your party/box - release cancelled. "
                                                                "Check the slots and try again.", view=None)
                return
            party_total = conn.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (uid,)).fetchone()[0]
            leaving = sum(1 for r in current if r["slot"])
            if party_total - leaving < 1:
                await interaction.response.edit_message(content="You must keep at least one Pokemon in your party - release cancelled.",
                                                        view=None)
                return
            for r in current:                                    # held items go back to the bag
                if r["held_item"]:
                    add_item(conn, uid, r["held_item"], 1)
            conn.execute(f"DELETE FROM pokedex WHERE user_id = ? AND id IN ({marks})", (uid, *ids))
            close_party_gaps(conn, uid)                          # the party stays 1, 2, 3...; box slots never shift
        names = ", ".join(f"**{r['pokemon_name']}**" for r in self.rows)
        await interaction.response.edit_message(content=f"You released {names}. Bye-bye!", view=None)

    async def cancel(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("This isn't your Pokemon!")
            return
        self.done = True
        self.stop()
        await interaction.response.edit_message(content="Release cancelled.", view=None)

    async def on_timeout(self):
        if not self.done and self.message:
            try:
                await self.message.edit(content="Release cancelled (no answer).", view=None)
            except discord.HTTPException:
                pass


@bot.hybrid_command(name="release", aliases=["free"])
@not_busy()
async def release(ctx, where: str = None, *, slots: str = ""):
    """Releases Pokemon for good: `!release party 3` or `!release box 5 8 12` (up to 10 box slots at once)."""
    where = (where or "").lower()
    usage = "Pick the Pokemon to release."
    words = str(slots or "").replace(",", " ").split()
    if where not in ("party", "box") or not words or not all(w.isdigit() for w in words):
        await ctx.send(usage)
        return
    slots = list(dict.fromkeys(int(w) for w in words))
    if len(slots) > RELEASE_MAX_AT_ONCE:
        await ctx.send(f"You can release at most {RELEASE_MAX_AT_ONCE} Pokemon at once.")
        return
    uid = ctx.author.id
    with db() as conn:
        if where == "party":
            if not all(1 <= s <= 6 for s in slots):
                await ctx.send("Party slots must be between 1 and 6.")
                return
            owned = {r["slot"]: r for r in conn.execute(
                f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND slot BETWEEN 1 AND 6", (uid,))}
            party_total = len(owned)
        else:
            boxed = conn.execute(f"SELECT {OWNED_COLS} FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL "
                                 "ORDER BY box_slot", (uid,)).fetchall()
            owned = {r["box_slot"]: r for r in boxed}
            party_total = None
    missing = [s for s in slots if s not in owned]
    if missing:
        await ctx.send(f"Nothing at {where} slot{'s' if len(missing) > 1 else ''} "
                       f"{', '.join(f'#{s}' for s in missing)}. Check `!{'party' if where == 'party' else 'box'}`.")
        return
    if where == "party" and party_total - len(slots) < 1:
        await ctx.send("You must keep at least one Pokemon in your party. Withdraw another one first.")
        return
    rows = [owned[s] for s in slots]
    if any(r.get("no_breed") for r in rows):          # a reward (battle pass, first-win prize): kept for good
        await ctx.send("Reward Pokemon 🎁 stay with their trainer: they can't be released.")
        return
    fused = [r for r in rows if r.get("fused_with")]
    if fused:                                          # its partner is inside: unfuse first, so nothing is lost
        await ctx.send(f"**{fused[0]['pokemon_name']}** is fused with another Pokemon. Unfuse them first, "
                       "then release it.")
        return
    lines, warnings = [], []
    for s, r in zip(slots, rows):
        tags = (" [SHINY]" if r["shiny"] else "") + (" [LEGENDARY]" if r["pokemon_id"] in ALL_LEGENDARY_MYTHICAL_SET else "")
        held = f" (holding {item_name(r['held_item'])} - goes back to your bag)" if r["held_item"] else ""
        lines.append(f"{where.title()} {s}: **{r['pokemon_name']}** Lv.{r['level']}{tags}{held}")
        if r["shiny"] or r["pokemon_id"] in ALL_LEGENDARY_MYTHICAL_SET:
            warnings.append(r["pokemon_name"])
    text = "Release these Pokemon? **This can't be undone.**\n" + "\n".join(lines)
    if warnings:
        text += f"\nDouble-check: {', '.join(dict.fromkeys(warnings))} {'is' if len(set(warnings)) == 1 else 'are'} rare!"
    view = ReleaseConfirmView(ctx, rows, where)
    view.message = await ctx.send(text, view=view)


NICKNAME_MAX = 16
NICKNAME_PUNCT = " '-.!?"


def clean_nickname(text):
    """The tidied nickname, or None when it isn't allowed: 1-16 letters / digits / spaces / ' - . ! ? (no markdown, no
    mentions, no emoji)."""
    text = " ".join(text.split())
    if not text or len(text) > NICKNAME_MAX:
        return None
    if not all(c.isalnum() or c in NICKNAME_PUNCT for c in text) or not any(c.isalnum() for c in text):
        return None
    return text


@bot.hybrid_command(name="nickname", aliases=["nick", "rename"])
async def nickname(ctx, *, args: str = ""):
    """Gives one of your Pokemon a nickname (`reset` removes it)."""
    usage = ("Use `reset` as the nickname to remove it. Nicknames are 1-%d characters: letters, numbers, spaces and ' - . ! ?"
             % NICKNAME_MAX)
    parts = args.split()
    if len(parts) < 2:
        await ctx.send(usage)
        return
    if parts[0].lower() == "box":
        if len(parts) < 3 or not parts[1].isdigit():
            await ctx.send(usage)
            return
        row = get_box_pokemon(ctx.author.id, int(parts[1]))
        new = " ".join(parts[2:])
    else:
        from pokebot.ownership import party_target
        row = await party_target(ctx, parts[0])
        if not row:
            return
        new = " ".join(parts[1:])
    if not row:
        await ctx.send("You don't have a Pokemon there.")
        return
    species = species_label(row["pokemon_name"])
    if new.lower() in ("reset", "clear", "remove"):
        value = None
    else:
        value = clean_nickname(new)
        if value is None:
            await ctx.send("That nickname isn't allowed.\n" + usage)
            return
    with db() as conn:
        conn.execute("UPDATE pokedex SET nickname = ? WHERE user_id = ? AND id = ?", (value, ctx.author.id, row["id"]))
    if value is None:
        await ctx.send(f"**{species}** no longer has a nickname.")
    else:
        await ctx.send(f"Your **{species}** is now called **{value}**!")


@bot.hybrid_command(name="set", aliases=["setlevel", "battlelevel"])
async def set_level(ctx, level: str = None, slot: str = None):
    """Battle at a lower level: `!set 50 2` makes party slot 2 fight at Lv.50 (only below its real level). `!set off 2`
    undoes it; `!set` alone shows your party's battle levels. Its real level is kept; it gains no EXP while set."""
    if level is None:
        with db() as conn:
            rows = conn.execute("SELECT slot, pokemon_name, nickname, level, battle_level FROM pokedex WHERE user_id = ? "
                                "AND slot BETWEEN 1 AND 6 ORDER BY slot", (ctx.author.id,)).fetchall()
        capped = [f"Slot {r['slot']}: {shown_name(r['nickname'], r['pokemon_name'])} Lv.{r['level']} -> battles at "
                  f"Lv.{r['battle_level']}" for r in rows if r["battle_level"] and r["battle_level"] < r["level"]]
        await ctx.send("\n".join(capped) if capped else
                       "Every Pokemon in your party battles at its real level.")
        return
    row = find_owned(ctx.author.id, slot)
    if not row:
        await ctx.send(f"Your party slot {slot or 1} is empty." if party_slot(slot) else
                       f"**{slot}** isn't a party slot: use a number from 1 to 6 (slot 1 is your lead).")
        return
    name = shown_name(row["nickname"], row["pokemon_name"])
    if normalize_name(level) in ("off", "reset", "clear", "normal", "quitar", "no") or (level.isdigit() and int(level) == row["level"]):
        with db() as conn:
            conn.execute("UPDATE pokedex SET battle_level = NULL WHERE user_id = ? AND id = ?", (ctx.author.id, row["id"]))
        await ctx.send(f"{name} battles at its real level again (Lv.{row['level']}).")
        return
    if not level.isdigit() or not 1 <= int(level) < row["level"]:
        await ctx.send(f"Choose a level from 1 to {row['level'] - 1}: {name} is Lv.{row['level']} and can only battle "
                       "below its current level." if row["level"] > 1 else f"{name} is Lv.1: it can't battle any lower.")
        return
    with db() as conn:
        conn.execute("UPDATE pokedex SET battle_level = ? WHERE user_id = ? AND id = ?", (int(level), ctx.author.id, row["id"]))
    await ctx.send(f"{name} (Lv.{row['level']}) will battle at **Lv.{level}**. It keeps its real level and gains no EXP "
                   "while set.")
