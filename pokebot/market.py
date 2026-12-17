"""The market: players sell items, and Pokemon, to each other for coins (there is no shop; items drop in battles, loot.py).

A listing takes the items out of the seller's bag at once (they can't be used or sold twice) and comes back if it is
cancelled or nobody buys it within LISTING_HOURS. Anyone else can buy some or all of it at the asked price. Each sale
pays a TAX that goes to the lottery pool (the weekly draw, missions.py); the seller gets the rest.
Every sale is recorded (market_sales): the last prices shown to players, and a trail for spotting odd trades.

Pokemon work the same way: a listed Pokemon leaves the seller's party / box at once (its whole row waits in
market_pokemon, so it can't be used, traded or listed twice) and its held item goes back to the seller's bag. Bought, it
goes to the buyer's box; cancelled or expired, back to the seller's box. Custom Pokemon can't be sold, nor the last one
in a party.
"""

from __future__ import annotations

import time

from pokebot.database import db
from pokebot.items import ITEMS, add_item, is_built_in, item_name, remove_item
from pokebot.loot import RARITIES, RARITY

TAX = 0.05
LISTING_HOURS = 48
MAX_PRICE = 100_000_000
POOL_KEY = "lottery_pool"


class MarketError(Exception):
    """A refused market action; the message is shown to the player."""


QUICK_SELL = {"poke-ball": 5, "great-ball": 10}       # coins each when sold straight to the shop from the bag


def tradable(slug):
    """Items with a rarity (every item that drops, balls included), never Quintetos: guild storage takes these."""
    return slug in RARITY and slug in ITEMS and ITEMS[slug]["category"] != "currency"


def sellable(slug):
    """Can be listed on the market: tradable, except the QUICK_SELL balls (sold straight to the shop instead)."""
    return tradable(slug) and slug not in QUICK_SELL




def quick_sell(user_id, slug, qty):
    """Sells `qty` of a QUICK_SELL item from the bag to the shop at once (no listing, no tax): returns the coins paid."""
    price = QUICK_SELL.get(slug)
    if not price:
        raise MarketError("That item can't be sold to the shop.")
    if qty is None or qty < 1:
        raise MarketError("Write a quantity.")
    with db() as conn:
        if not remove_item(conn, user_id, slug, qty):
            raise MarketError("You don't have that many.")
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (qty * price, user_id))
    return qty * price


def tax_of(total):
    return int(total * TAX)


def pool():
    with db() as conn:
        row = conn.execute("SELECT value FROM market_meta WHERE key = ?", (POOL_KEY,)).fetchone()
    return row["value"] if row else 0


def expire(now=None):
    """Gives back the items (and Pokemon) of every listing past its time. Returns how many listings ended."""
    import json
    now = int(now or time.time())
    with db() as conn:
        rows = conn.execute("SELECT * FROM market_listings WHERE expires_at <= ?", (now,)).fetchall()
        for r in rows:
            add_item(conn, r["seller_id"], r["item_slug"], r["quantity"])
        conn.execute("DELETE FROM market_listings WHERE expires_at <= ?", (now,))
        mons = conn.execute("SELECT * FROM market_pokemon WHERE expires_at <= ?", (now,)).fetchall()
        for r in mons:                                          # unsold Pokemon: back to the seller's box
            conn.execute("DELETE FROM market_pokemon WHERE id = ?", (r["id"],))
            _to_box(conn, r["seller_id"], json.loads(r["data"]))
    return len(rows) + len(mons)


def create_listing(seller_id, slug, quantity, price, now=None):
    """Puts `quantity` of an item from the seller's bag up for sale at `price` coins each. Returns the listing id."""
    now = int(now or time.time())
    if not sellable(slug):
        raise MarketError("That item can't be sold on the market.")
    if not isinstance(quantity, int) or quantity < 1:
        raise MarketError("The quantity must be at least 1.")
    if not isinstance(price, int) or not 1 <= price <= MAX_PRICE:
        raise MarketError(f"The price must be between 1 and {MAX_PRICE:,} coins.")
    from pokebot.security import transfer_block
    blocked = transfer_block(seller_id)
    if blocked:
        raise MarketError(blocked)
    with db() as conn:
        if not remove_item(conn, seller_id, slug, quantity):
            raise MarketError(f"You don't have {quantity} {item_name(slug)} in your bag.")
        cur = conn.execute("INSERT INTO market_listings (seller_id, item_slug, quantity, price, created_at, expires_at) "
                           "VALUES (?, ?, ?, ?, ?, ?)", (seller_id, slug, quantity, price, now, now + LISTING_HOURS * 3600))
        listing_id = cur.lastrowid
    from pokebot.announce import notify                                 # the official Discord's channel
    notify("market", user=seller_id, item=slug, qty=quantity, price=price)
    return listing_id


def cancel_listing(user_id, listing_id):
    """Takes the seller's own listing down; what is left goes back to the bag."""
    with db() as conn:
        row = conn.execute("SELECT * FROM market_listings WHERE id = ?", (listing_id,)).fetchone()
        if row is None or row["seller_id"] != user_id:
            raise MarketError("That listing isn't yours or is already gone.")
        add_item(conn, user_id, row["item_slug"], row["quantity"])
        conn.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
    return row["item_slug"], row["quantity"]


def buy(buyer_id, listing_id, quantity, now=None):
    """Buys `quantity` from a listing. Returns {"slug", "quantity", "total", "tax", "seller_id"}."""
    now = int(now or time.time())
    if not isinstance(quantity, int) or quantity < 1:
        raise MarketError("The quantity must be at least 1.")
    with db() as conn:
        row = conn.execute("SELECT * FROM market_listings WHERE id = ? AND expires_at > ?", (listing_id, now)).fetchone()
        if row is None:
            raise MarketError("That listing is gone (sold, cancelled or expired).")
        if row["seller_id"] == buyer_id:
            raise MarketError("That's your own listing.")
        if quantity > row["quantity"]:
            raise MarketError(f"Only {row['quantity']} left in that listing.")
        total = row["price"] * quantity
        tax = tax_of(total)
        coins = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (buyer_id,)).fetchone()
        if coins is None or coins["coins"] < total:
            raise MarketError(f"You need {total:,} coins for that.")
        conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ?", (total, buyer_id))
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (total - tax, row["seller_id"]))
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = value + ?",
                     (POOL_KEY, tax, tax))
        add_item(conn, buyer_id, row["item_slug"], quantity)
        if quantity == row["quantity"]:
            conn.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
        else:
            conn.execute("UPDATE market_listings SET quantity = quantity - ? WHERE id = ?", (quantity, listing_id))
        conn.execute("INSERT INTO market_sales (listing_id, seller_id, buyer_id, item_slug, quantity, price, tax, sold_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (listing_id, row["seller_id"], buyer_id, row["item_slug"], quantity, row["price"], tax, now))
    from pokebot.security import check_sale
    check_sale(row["item_slug"], row["price"], row["seller_id"], buyer_id, now)
    from pokebot.titles import track
    track(row["seller_id"], "market_sale"), track(buyer_id, "market_buy")
    return {"slug": row["item_slug"], "quantity": quantity, "total": total, "tax": tax, "seller_id": row["seller_id"]}


def last_prices(slugs=None):
    """slug -> the unit price of its latest sale."""
    with db() as conn:
        rows = conn.execute("SELECT item_slug, price FROM market_sales s WHERE id = "
                            "(SELECT MAX(id) FROM market_sales WHERE item_slug = s.item_slug)").fetchall()
    out = {r["item_slug"]: r["price"] for r in rows}
    return out if slugs is None else {s: out[s] for s in slugs if s in out}


def listings(search=None, rarity=None, seller_id=None, exclude_seller=None, now=None):
    """Open listings, cheapest first within each item. `search` matches the item's name or slug."""
    now = int(now or time.time())
    sql, args = "SELECT * FROM market_listings WHERE expires_at > ?", [now]
    if seller_id is not None:
        sql += " AND seller_id = ?"
        args.append(seller_id)
    if exclude_seller is not None:
        sql += " AND seller_id != ?"
        args.append(exclude_seller)
    with db() as conn:
        rows = conn.execute(sql + " ORDER BY price ASC, created_at ASC", args).fetchall()
    out = []
    needle = (search or "").strip().lower()
    for r in rows:
        slug = r["item_slug"]
        if needle and needle not in item_name(slug).lower() and needle not in slug:
            continue
        if rarity and RARITY.get(slug) != rarity:
            continue
        out.append(dict(r))
    order = {t: i for i, t in enumerate(RARITIES)}
    out.sort(key=lambda r: (-order.get(RARITY.get(r["item_slug"]), 0), item_name(r["item_slug"]), r["price"]))
    return out


KEPT = ("pokemon_id", "pokemon_name", "level", "exp", "moves", "ivs", "evs", "nature", "friendship", "shiny", "ability",
        "is_hidden_ability", "gender", "nickname", "form", "tera_type", "battle_level", "fused_with", "capture_date",
        "ot_id", "ot_name", "no_breed", "met", "lucky_shiny")


def _is_custom(row):
    from pokebot.custom.registry import CUSTOM_POKEMON
    return row["pokemon_id"] >= 90000 or row["pokemon_name"] in CUSTOM_POKEMON or (row["form"] or "") in CUSTOM_POKEMON


def _to_box(conn, user_id, data):
    """A listed Pokemon's row back into a trainer's box (a fresh id of theirs, the first free box slot)."""
    from pokebot.ownership import allocate_id, first_free_box_slot
    cols = {k: data.get(k) for k in KEPT if k in data}
    if is_built_in(data.get("held_item")):                # Arceus' plate / Silvally's memory: its type comes along
        cols["held_item"] = data["held_item"]
    cols.update(user_id=user_id, id=allocate_id(conn, user_id), slot=None, box_slot=first_free_box_slot(conn, user_id))
    conn.execute(f"INSERT INTO pokedex ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values()))
    return cols["id"]


def list_pokemon(seller_id, mon_id, price, now=None):
    """Puts one of the seller's Pokemon (its id) up for sale. Returns the listing id."""
    import json
    from pokebot.checks import ACTIVE_BATTLES, TRADES
    from pokebot.ownership import close_party_gaps
    now = int(now or time.time())
    if not isinstance(price, int) or not 1 <= price <= MAX_PRICE:
        raise MarketError(f"The price must be between 1 and {MAX_PRICE:,} coins.")
    if seller_id in ACTIVE_BATTLES or seller_id in TRADES:
        raise MarketError("Finish your battle or trade first.")
    from pokebot.security import transfer_block
    blocked = transfer_block(seller_id)
    if blocked:
        raise MarketError(blocked)
    with db() as conn:
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (seller_id, mon_id)).fetchone()
        if row is None:
            raise MarketError("That Pokemon isn't yours.")
        if _is_custom(row):
            raise MarketError("Custom Pokemon can't be sold on the market.")
        if row["no_breed"]:
            raise MarketError("Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold.")
        if row["favorite"]:
            raise MarketError("Favorites can't be sold (unmark the ♥ first).")
        if row["slot"] is not None and conn.execute(
                "SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (seller_id,)).fetchone()[0] <= 1:
            raise MarketError("You can't sell the last Pokemon in your party.")
        data = {k: row[k] for k in KEPT if k in row.keys()}
        if is_built_in(row["held_item"]):                           # a plate / memory is its type: it goes along
            data["held_item"] = row["held_item"]
        elif row["held_item"]:                                      # the held item stays with the seller
            add_item(conn, seller_id, row["held_item"], 1)
        conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (seller_id, mon_id))
        if row["slot"] is not None:
            close_party_gaps(conn, seller_id)
        cur = conn.execute("INSERT INTO market_pokemon (seller_id, data, pokemon_id, pokemon_name, level, shiny, price, "
                           "created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (seller_id, json.dumps(data), row["pokemon_id"], row["pokemon_name"], row["level"],
                            row["shiny"] or 0, price, now, now + LISTING_HOURS * 3600))
        listing_id = cur.lastrowid
    from pokebot.announce import notify                                 # the official Discord's channel
    try:
        ivs = json.loads(row["ivs"]) if isinstance(row["ivs"], str) else row["ivs"]
    except (TypeError, ValueError):
        ivs = None
    notify("market", user=seller_id, species=row["pokemon_name"], dex=row["pokemon_id"], level=row["level"],
           shiny=bool(row["shiny"]), price=price, ivs=ivs, nature=row["nature"], ability=row["ability"],
           hidden=bool(row["is_hidden_ability"]))
    return listing_id


def pokemon_listings(seller_id=None, exclude_seller=None, search=None, now=None):
    """Open Pokemon listings, newest first, each with its stored row (`data`)."""
    import json
    now = int(now or time.time())
    sql, args = "SELECT * FROM market_pokemon WHERE expires_at > ?", [now]
    if seller_id is not None:
        sql += " AND seller_id = ?"
        args.append(seller_id)
    if exclude_seller is not None:
        sql += " AND seller_id != ?"
        args.append(exclude_seller)
    with db() as conn:
        rows = conn.execute(sql + " ORDER BY created_at DESC", args).fetchall()
    needle = (search or "").strip().lower()
    out = []
    for r in rows:
        data = json.loads(r["data"])
        if needle and needle not in r["pokemon_name"].lower() and needle not in (data.get("nickname") or "").lower():
            continue
        out.append({**dict(r), "data": data})
    return out


def buy_pokemon(buyer_id, listing_id, now=None):
    """Buys a listed Pokemon: it goes to the buyer's box. Returns {"name", "total", "tax", "seller_id", "box_id"}."""
    import json
    now = int(now or time.time())
    with db() as conn:
        row = conn.execute("SELECT * FROM market_pokemon WHERE id = ? AND expires_at > ?", (listing_id, now)).fetchone()
        if row is None:
            raise MarketError("That listing is gone (sold, cancelled or expired).")
        if row["seller_id"] == buyer_id:
            raise MarketError("That's your own listing.")
        total, tax = row["price"], tax_of(row["price"])
        coins = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (buyer_id,)).fetchone()
        if coins is None or coins["coins"] < total:
            raise MarketError(f"You need {total:,} coins for that.")
        conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ?", (total, buyer_id))
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (total - tax, row["seller_id"]))
        conn.execute("INSERT INTO market_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = value + ?",
                     (POOL_KEY, tax, tax))
        conn.execute("DELETE FROM market_pokemon WHERE id = ?", (listing_id,))
        box_id = _to_box(conn, buyer_id, json.loads(row["data"]))
        conn.execute("INSERT INTO market_sales (listing_id, seller_id, buyer_id, item_slug, quantity, price, tax, sold_at) "
                     "VALUES (?, ?, ?, ?, 1, ?, ?, ?)", (listing_id, row["seller_id"], buyer_id,
                                                          f"pokemon:{row['pokemon_name']}", total, tax, now))
    from pokebot.titles import track
    track(row["seller_id"], "market_sale"), track(buyer_id, "market_buy")
    return {"name": row["pokemon_name"], "total": total, "tax": tax, "seller_id": row["seller_id"], "box_id": box_id}


def cancel_pokemon(user_id, listing_id):
    """Takes the seller's own Pokemon listing down: it goes back to their box. Returns its species name."""
    import json
    with db() as conn:
        row = conn.execute("SELECT * FROM market_pokemon WHERE id = ?", (listing_id,)).fetchone()
        if row is None or row["seller_id"] != user_id:
            raise MarketError("That listing isn't yours or is already gone.")
        conn.execute("DELETE FROM market_pokemon WHERE id = ?", (listing_id,))
        _to_box(conn, user_id, json.loads(row["data"]))
    return row["pokemon_name"]
