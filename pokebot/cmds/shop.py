"""Shop, bag, held items, training items and EV commands."""

from __future__ import annotations

import json
import math

import discord

from pokebot.i18n import LocalizedView
from pokebot.api import get_pokemon_base, normalize_name
from pokebot.bot import bot
from pokebot.builder import safe_json
from pokebot.checks import not_busy
from pokebot.database import db
from pokebot.evs import clean_evs, remove_evs
from pokebot.gamedata import MAX_EV_PER_STAT, MAX_EV_TOTAL, STAT_KEYS, STAT_LABELS
from pokebot.items import (
    CATEGORY_ALIASES,
    HELD_ITEMS,
    ITEMS,
    FREE_BALL,
    ITEM_CATEGORIES,
    add_item,
    find_item_slug,
    get_inventory,
    item_name,
    remove_item,
    shop_items,
    shop_sort_key,
)
from pokebot.ownership import party_target
from pokebot.training import (
    fold_word, lower_iv, split_stat_arg, use_ability_capsule, use_ability_patch, use_gold_cap, use_mint, use_silver_cap,
    use_tera_shard,
)


def split_item_words(words):
    """['adamant', 'mint', 'pikachu'] -> ('adamant-mint', 'pikachu'): the longest leading run of words that names an item
    wins, so multi-word names work without quotes. Returns (None, None) when no item matches."""
    for take in range(min(4, len(words)), 0, -1):
        slug = find_item_slug(" ".join(words[:take]))
        if slug:
            return slug, " ".join(words[take:]) or None
    return None, None


class ShopView(LocalizedView):
    """Browse item categories with buttons; each category is paginated (Discord allows at most
    25 embed fields, and some categories - held items in particular - have far more than that)."""
    PER_PAGE = 8

    def __init__(self, owner_id, category=None):
        super().__init__(timeout=120)
        self.owner_id = owner_id
        self.category = category
        self.page = 0
        self.cat_buttons = {}
        for i, (key, label) in enumerate(ITEM_CATEGORIES.items()):
            btn = discord.ui.Button(label=label, row=i // 4,
                                    style=discord.ButtonStyle.primary if key == category else discord.ButtonStyle.secondary)
            btn.callback = self.make_pick(key)
            self.cat_buttons[key] = btn
            self.add_item(btn)
        self.prev_btn = discord.ui.Button(label="< Prev", style=discord.ButtonStyle.secondary, row=2)
        self.next_btn = discord.ui.Button(label="Next >", style=discord.ButtonStyle.secondary, row=2)
        self.prev_btn.callback = self.make_flip(-1)
        self.next_btn.callback = self.make_flip(1)
        self.add_item(self.prev_btn)
        self.add_item(self.next_btn)
        self.sync_nav()

    def category_items(self):
        return shop_items(self.category)          # most used first (see items.SHOP_ORDER)

    def sync_nav(self):
        items = self.category_items() if self.category else []
        pages = max(1, math.ceil(len(items) / self.PER_PAGE))
        self.page = max(0, min(self.page, pages - 1))
        self.prev_btn.disabled = not self.category or self.page <= 0
        self.next_btn.disabled = not self.category or self.page >= pages - 1

    def make_embed(self):
        if not self.category:
            embed = discord.Embed(title="PokeMart", description="Pick a category below, or `!shop <category>`.",
                                  color=discord.Color.gold())
            for key, label in ITEM_CATEGORIES.items():
                count = sum(1 for m in ITEMS.values() if m["category"] == key)
                embed.add_field(name=label, value=f"{count} items - `!shop {key}`", inline=True)
            return embed
        items = self.category_items()
        pages = max(1, math.ceil(len(items) / self.PER_PAGE))
        chunk = items[self.page * self.PER_PAGE:(self.page + 1) * self.PER_PAGE]
        embed = discord.Embed(title=f"PokeMart - {ITEM_CATEGORIES[self.category]}",
                              description="Buy with `!buy <item> [quantity]`.", color=discord.Color.gold())
        for meta in chunk:
            embed.add_field(name=f"{meta['name']} - {meta['price']} coins", value=meta["desc"], inline=False)
        embed.set_footer(text=f"Page {self.page + 1}/{pages} - {len(items)} items")
        return embed

    def make_pick(self, key):
        async def callback(interaction):
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message("This isn't your shop visit!")
                return
            self.category, self.page = key, 0
            for ckey, btn in self.cat_buttons.items():
                btn.style = discord.ButtonStyle.primary if ckey == key else discord.ButtonStyle.secondary
            self.sync_nav()
            await interaction.response.edit_message(embed=self.make_embed(), view=self)
        return callback

    def make_flip(self, delta):
        async def callback(interaction):
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message("This isn't your shop visit!")
                return
            self.page += delta
            self.sync_nav()
            await interaction.response.edit_message(embed=self.make_embed(), view=self)
        return callback


@bot.hybrid_command(name="shop", aliases=["mart"])
async def shop(ctx, *, category: str = None):
    """Browse the PokeMart. `!shop` for all categories, or `!shop <ball/held/evolution/training/mega>`."""
    key = CATEGORY_ALIASES.get(normalize_name(category)) if category else None
    if category and not key:
        await ctx.send(f"Unknown category. Try: {', '.join(ITEM_CATEGORIES)}.")
        return
    view = ShopView(ctx.author.id, key)
    await ctx.send(embed=view.make_embed(), view=view)


@bot.hybrid_command(name="buy", aliases=["purchase"])
async def buy(ctx, *, order: str):
    """Buys an item from the shop, e.g. `!buy leftovers` or `!buy adamant mint`."""
    words = order.split()
    quantity = 1
    if len(words) > 1 and words[-1].isdigit():
        quantity = int(words.pop())
    item = " ".join(words)
    if quantity < 1:
        await ctx.send("Quantity must be at least 1.")
        return
    slug = find_item_slug(item)
    if not slug and normalize_name(item) in (FREE_BALL, "pokeball"):
        await ctx.send("Poke Balls aren't for sale: you already have **infinite** Poke Balls. Pick one with the Catch button!")
        return
    if not slug:
        await ctx.send(f"No item called **{item}**. Check `!shop` for what's available.")
        return
    meta = ITEMS[slug]
    if meta.get("not_for_sale"):
        await ctx.send(f"**{meta['name']}** can't be bought in the shop.")
        return
    cost = meta["price"] * quantity
    with db() as conn:
        trainer = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (ctx.author.id,)).fetchone()
        if not trainer:
            await ctx.send("You are not registered yet. Use `!starter <name>` to begin.")
            return
        if trainer["coins"] < cost:
            await ctx.send(f"You need {cost} coins but only have {trainer['coins']}.")
            return
        conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ?", (cost, ctx.author.id))
        add_item(conn, ctx.author.id, slug, quantity)
    await ctx.send(f"Bought **{quantity}x {meta['name']}** for {cost} coins!")


def chunk_lines(lines, limit=1000):
    """Joins lines into pieces of at most `limit` characters (a Discord embed field holds 1024), never splitting a line."""
    chunks, buf = [], ""
    for line in lines:
        if buf and len(buf) + len(line) + 1 > limit:
            chunks.append(buf)
            buf = ""
        buf += ("\n" if buf else "") + line
    return chunks + [buf] if buf else chunks


@bot.hybrid_command(name="bag", aliases=["inventory", "items"])
async def bag(ctx):
    """Shows your item inventory, grouped by category."""
    inv = get_inventory(ctx.author.id)
    if not inv:
        await ctx.send(f"**{ctx.author.name}**, your bag is empty. Visit `!shop` to buy something!")
        return
    embed = discord.Embed(title=f"{ctx.author.name}'s Bag", color=discord.Color.blue())
    for key, label in ITEM_CATEGORIES.items():
        owned = sorted((slug for slug in inv if slug in ITEMS and ITEMS[slug]["category"] == key), key=lambda s: shop_sort_key(ITEMS[s]))
        for i, chunk in enumerate(chunk_lines([f"- **{ITEMS[slug]['name']}** x{inv[slug]}" for slug in owned])):
            embed.add_field(name=label if i == 0 else f"{label} (cont.)", value=chunk, inline=False)
    if not embed.fields:                                  # only items that no longer exist (they are refunded on startup)
        await ctx.send(f"**{ctx.author.name}**, your bag is empty. Visit `!shop` to buy something!")
        return
    await ctx.send(embed=embed)


@bot.hybrid_command(name="hold")
@not_busy()
async def hold(ctx, item: str, *, slot: str = None):
    """Equips a held item on a party Pokemon from your bag, e.g. `!hold leftovers` or `!hold leftovers 3`."""
    slug, rest = split_item_words([item] + (slot or "").split())
    if slug:
        slot = rest
    if not slug or slug not in HELD_ITEMS:
        await ctx.send(f"**{item}** isn't a held item. Check `!shop held`.")
        return
    row = await party_target(ctx, slot)
    if not row:
        return
    if not row["slot"]:
        await ctx.send("Only party Pokemon can hold items. Use `!withdraw` first.")
        return
    with db() as conn:
        if not remove_item(conn, ctx.author.id, slug, 1):
            await ctx.send(f"You don't have any {item_name(slug)}.")
            return
        old = row["held_item"]
        if old:
            add_item(conn, ctx.author.id, old, 1)
        conn.execute("UPDATE pokedex SET held_item = ? WHERE user_id = ? AND id = ?", (slug, ctx.author.id, row["id"]))
    swap_note = f" (returned its **{item_name(old)}** to your bag)" if old else ""
    await ctx.send(f"**{row['pokemon_name']}** is now holding a **{item_name(slug)}**{swap_note}!")


@bot.hybrid_command(name="unhold", aliases=["takeitem"])
@not_busy()
async def unhold(ctx, *, slot: str = None):
    """Takes a held item back to your bag: `!unhold [party slot]`, or from stored Pokemon: `!unhold box 5`,
    `!unhold box 3 7 12` or `!unhold box all`."""
    words = (slot or "").replace(",", " ").split()
    if words and words[0].lower() in BOX_WORDS:
        await unhold_box(ctx, words[1:])
        return
    row = await party_target(ctx, slot)
    if not row:
        return
    if not row["held_item"]:
        await ctx.send(f"**{row['pokemon_name']}** isn't holding anything.")
        return
    with db() as conn:
        add_item(conn, ctx.author.id, row["held_item"], 1)
        name = item_name(row["held_item"])
        conn.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = ?", (ctx.author.id, row["id"]))
    await ctx.send(f"Took the **{name}** back from **{row['pokemon_name']}**.")


BOX_WORDS = {"box", "caja", "b"}
EVERY_WORDS = {"all", "todo", "todos", "todas"}


async def unhold_box(ctx, words):
    """!unhold box <slots...> / !unhold box all: the held items of stored Pokemon go back to the bag."""
    uid = ctx.author.id
    if not words or not (all(w.isdigit() for w in words) or (len(words) == 1 and words[0].lower() in EVERY_WORDS)):
        await ctx.send("Usage: `!unhold box <box slot> [more box slots...]` or `!unhold box all`.")
        return
    with db() as conn:
        if words[0].lower() in EVERY_WORDS:
            rows = conn.execute("SELECT id, box_slot, pokemon_name, held_item FROM pokedex WHERE user_id = ? AND "
                                "box_slot IS NOT NULL AND held_item IS NOT NULL ORDER BY box_slot", (uid,)).fetchall()
            if not rows:
                await ctx.send("No Pokemon in your Storage Box is holding an item.")
                return
        else:
            slots = list(dict.fromkeys(int(w) for w in words))
            marks = ",".join("?" * len(slots))
            found = {r["box_slot"]: r for r in conn.execute(
                f"SELECT id, box_slot, pokemon_name, held_item FROM pokedex WHERE user_id = ? AND box_slot IN ({marks})",
                (uid, *slots))}
            missing = [s for s in slots if s not in found]
            if missing:
                await ctx.send(f"Nothing at Box Slot {', '.join(f'#{s}' for s in missing)}. Check `!box`.")
                return
            rows = [found[s] for s in slots if found[s]["held_item"]]
            if not rows:
                await ctx.send("None of those Pokemon is holding an item.")
                return
        for r in rows:
            add_item(conn, uid, r["held_item"], 1)
            conn.execute("UPDATE pokedex SET held_item = NULL WHERE user_id = ? AND id = ?", (uid, r["id"]))
    if len(rows) == 1:
        r = rows[0]
        await ctx.send(f"Took the **{item_name(r['held_item'])}** back from **{r['pokemon_name']}** (Box Slot #{r['box_slot']}).")
        return
    counts = {}
    for r in rows:
        counts[item_name(r["held_item"])] = counts.get(item_name(r["held_item"]), 0) + 1
    listed = ", ".join(f"{n}x {name}" if n > 1 else name for name, n in counts.items())
    await ctx.send(f"Took back **{len(rows)} items** from your Storage Box: {listed}.")


def current_form_key(row):
    """What to look up for a stored Pokemon: its current form (Landorus-Therian, Calyrex-Shadow...) or its species."""
    from pokebot.formchange import form_slug
    return (form_slug(row["pokemon_id"], row.get("form")) if row.get("form") else None) or row["pokemon_id"]


async def use_training_item(ctx, slug, meta, rest):
    """Mints, Ability Capsule, Ability Patch and Bottle Caps. The pure rules live in pokebot/training.py."""
    kind, stat, slot = meta["kind"], None, rest
    if kind == "silver-cap":
        stat, slot = split_stat_arg(rest)
        if not stat:
            await ctx.send("Pick the stat to max out: `!use silver-bottle-cap <stat> [party slot]` "
                           "(hp, attack, defense, special-attack, special-defense or speed).")
            return
    row = await party_target(ctx, slot)
    if not row:
        return
    name = row["pokemon_name"]
    if not get_inventory(ctx.author.id).get(slug):
        await ctx.send(f"You don't have any {item_name(slug)}.")
        return
    if kind == "mint":
        ok, msg, changes = use_mint(row["nature"], meta["nature"], name)
    elif kind == "capsule":
        ability, hidden = row["ability"], bool(row["is_hidden_ability"])
        base = await get_pokemon_base(current_form_key(row))      # the abilities of the form it is in now
        ok, msg, changes = use_ability_capsule(base, ability, hidden, name)
    elif kind == "patch":
        base = await get_pokemon_base(current_form_key(row))      # the abilities of the form it is in now
        ok, msg, changes = use_ability_patch(base, row["ability"], bool(row["is_hidden_ability"]), name)
    elif kind == "silver-cap":
        ok, msg, changes = use_silver_cap(safe_json(row["ivs"]), stat, name)
    elif kind == "tera-shard":
        base = await get_pokemon_base(row["pokemon_id"])
        ok, msg, changes = use_tera_shard(row.get("tera_type"), meta["tera_type"], name, (base or {}).get("species"))
    else:
        ok, msg, changes = use_gold_cap(safe_json(row["ivs"]), name)
    if not ok:
        await ctx.send(msg)
        return
    columns = {k: (json.dumps(v) if k == "ivs" else v) for k, v in changes.items()}
    with db() as conn:
        if not remove_item(conn, ctx.author.id, slug, 1):
            await ctx.send(f"You don't have any {item_name(slug)}.")
            return
        conn.execute(f"UPDATE pokedex SET {', '.join(f'{k} = ?' for k in columns)} WHERE id = ? AND user_id = ?",
                     (*columns.values(), row["id"], ctx.author.id))
    await ctx.send(f"Used 1x **{item_name(slug)}**. {msg}")


@bot.hybrid_command(name="use")
@not_busy()
async def use_item(ctx, item: str, *, options: str = None):
    """Uses a training item (mint, Ability Capsule, Ability Patch, Bottle Cap): `!use adamant-mint 2`, `!use ability-patch`,
    `!use silver-bottle-cap speed 2`. EVs are removed for free with `!lowerevs`."""
    slug, rest = split_item_words([item] + (options or "").split())
    meta = ITEMS.get(slug) if slug else None
    if not meta or meta["category"] != "training":
        await ctx.send(f"**{item}** can't be used here. Training items are listed in `!shop training`.")
        return
    await use_training_item(ctx, slug, meta, rest)


@bot.hybrid_command(name="loweriv", aliases=["lowiv"])
@not_busy()
async def loweriv(ctx, *, args: str = ""):
    """Lowers one IV of a Pokemon to a smaller value than it has now: `!loweriv speed 0 2`. It can never raise an IV."""
    usage = "Usage: `!loweriv <stat> <new value> [party slot]`, e.g. `!loweriv speed 0` or `!loweriv attack 10 3`."
    stat, rest = split_stat_arg(args)
    words = (rest or "").split()
    if not stat or not words or not words[0].lstrip("-").isdigit():
        await ctx.send(usage)
        return
    value, slot = int(words[0]), " ".join(words[1:]) or None
    row = await party_target(ctx, slot)
    if not row:
        return
    ok, msg, changes = lower_iv(safe_json(row["ivs"]), stat, value, row["pokemon_name"])
    if not ok:
        await ctx.send(msg)
        return
    with db() as conn:
        conn.execute("UPDATE pokedex SET ivs = ? WHERE id = ? AND user_id = ?", (json.dumps(changes["ivs"]), row["id"], ctx.author.id))
    await ctx.send(msg)


ALL_WORDS = {"all", "todo", "todos", "todas", "everything"}


@bot.hybrid_command(name="lowerevs", aliases=["resetevs", "clearevs"])
@not_busy()
async def lowerevs(ctx, *, args: str = ""):
    """Removes EVs from a Pokemon for free: `!lowerevs speed` (all its Speed EVs), `!lowerevs speed 20 3` (just 20, from party
    slot 3) or `!lowerevs all [party slot]` (every EV). To pick another party slot after a stat, write the amount too:
    `!lowerevs speed all 2`."""
    usage = ("Usage: `!lowerevs <stat> [amount] [party slot]` or `!lowerevs all [party slot]`, e.g. `!lowerevs speed`, "
             "`!lowerevs attack 20 3` or `!lowerevs all`.")
    words = args.split()
    if not words:
        await ctx.send(usage)
        return
    stat, amount = None, None
    if fold_word(words[0]) in ALL_WORDS:
        rest = words[1:]
    else:
        stat, remaining = split_stat_arg(args)
        if not stat:
            await ctx.send(usage)
            return
        rest = (remaining or "").split()
        if rest and (rest[0].isdigit() or fold_word(rest[0]) in ALL_WORDS):
            amount = int(rest[0]) if rest[0].isdigit() else None
            if amount == 0:
                await ctx.send("The amount must be at least 1.")
                return
            rest = rest[1:]
    slot = " ".join(rest) or None
    row = await party_target(ctx, slot)
    if not row:
        return
    name = row["pokemon_name"]
    evs = clean_evs(safe_json(row["evs"]))
    if stat:
        if evs[stat] <= 0:
            await ctx.send(f"**{name}** has no {STAT_LABELS[stat]} EVs to remove.")
            return
        removed = remove_evs(evs, stat, amount if amount is not None else evs[stat])
        text = f"**{name}** lost {removed} {STAT_LABELS[stat]} EVs ({evs[stat]} left)."
    else:
        removed = sum(evs.values())
        if not removed:
            await ctx.send(f"**{name}** has no EVs to remove.")
            return
        evs = {k: 0 for k in STAT_KEYS}
        text = f"**{name}** lost all of its EVs (-{removed})."
    with db() as conn:
        conn.execute("UPDATE pokedex SET evs = ? WHERE user_id = ? AND id = ?", (json.dumps(evs), ctx.author.id, row["id"]))
    await ctx.send(text)


@bot.hybrid_command(name="setevs")
@not_busy()
async def setevs(ctx, *, args: str = ""):
    """Sets a stat's EVs, for free: `!setevs speed 252 [party slot]`. 0-252 per stat and 510 in total; battles give no
    EVs, this is the way to train them (Training in the Activity)."""
    usage = "Usage: `!setevs <stat> <0-252> [party slot]`, e.g. `!setevs speed 252 2`."
    stat, remaining = split_stat_arg(args)
    rest = (remaining or "").split()
    if not stat or not rest or not rest[0].isdigit():
        await ctx.send(usage)
        return
    value = int(rest[0])
    if value > MAX_EV_PER_STAT:
        await ctx.send(f"A stat can have at most {MAX_EV_PER_STAT} EVs.")
        return
    row = await party_target(ctx, " ".join(rest[1:]) or None)
    if not row:
        return
    name = row["pokemon_name"]
    evs = clean_evs(safe_json(row["evs"]))
    room = MAX_EV_TOTAL - (sum(evs.values()) - evs[stat])
    if value > room:
        await ctx.send(f"**{name}** can only have {room} {STAT_LABELS[stat]} EVs: {MAX_EV_TOTAL} in total at most. "
                       "Lower another stat first.")
        return
    evs[stat] = value
    with db() as conn:
        conn.execute("UPDATE pokedex SET evs = ? WHERE user_id = ? AND id = ?", (json.dumps(evs), ctx.author.id, row["id"]))
    await ctx.send(f"**{name}** now has {value} {STAT_LABELS[stat]} EVs ({sum(evs.values())}/{MAX_EV_TOTAL} in total).")


@bot.hybrid_command(name="evs", aliases=["ev"])
async def evs_cmd(ctx, *, slot: str = None):
    """Shows the EV spread of a party Pokemon: `!evs [party slot]`."""
    row = await party_target(ctx, slot)
    if not row:
        return
    evs = clean_evs(safe_json(row["evs"]))
    lines = []
    for k in STAT_KEYS:
        filled = evs[k] * 12 // MAX_EV_PER_STAT
        lines.append(f"{STAT_LABELS[k]:<4} {evs[k]:>3}/{MAX_EV_PER_STAT}  [{'#' * filled}{'.' * (12 - filled)}]")
    lines.append(f"Total {sum(evs.values()):>3}/{MAX_EV_TOTAL}")
    await ctx.send(f"**{row['pokemon_name']}'s EVs**\n```{chr(10).join(lines)}```")
