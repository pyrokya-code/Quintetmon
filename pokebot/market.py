"""The market: players sell items to each other for coins (there is no shop; items drop in battles, loot.py).

A listing takes the items out of the seller's bag at once (they can't be used or sold twice) and comes back if it is
cancelled or nobody buys it within LISTING_HOURS. Anyone else can buy some or all of it at the asked price. Each sale
pays a TAX that goes to the lottery pool (a weekly draw, coming with the weekly missions); the seller gets the rest.
Every sale is recorded (market_sales): the last prices shown to players, and a trail for spotting odd trades.
"""

from __future__ import annotations

import time

from pokebot.database import db
from pokebot.items import ITEMS, add_item, item_name, remove_item
from pokebot.loot import RARITIES, RARITY, RARITY_NAMES

TAX = 0.05
LISTING_HOURS = 48
MAX_PRICE = 100_000_000
POOL_KEY = "lottery_pool"


class MarketError(Exception):
    """A refused market action; the message is shown to the player."""


def sellable(slug):
    """Only items with a rarity (every item that drops) can be sold. The free Poke Ball isn't an item."""
    return slug in RARITY and slug in ITEMS


def tax_of(total):
    return int(total * TAX)


def pool():
    with db() as conn:
        row = conn.execute("SELECT value FROM market_meta WHERE key = ?", (POOL_KEY,)).fetchone()
    return row["value"] if row else 0


def expire(now=None):
    """Gives back the items of every listing past its time. Returns how many listings ended."""
    now = int(now or time.time())
    with db() as conn:
        rows = conn.execute("SELECT * FROM market_listings WHERE expires_at <= ?", (now,)).fetchall()
        for r in rows:
            add_item(conn, r["seller_id"], r["item_slug"], r["quantity"])
        conn.execute("DELETE FROM market_listings WHERE expires_at <= ?", (now,))
    return len(rows)


def create_listing(seller_id, slug, quantity, price, now=None):
    """Puts `quantity` of an item from the seller's bag up for sale at `price` coins each. Returns the listing id."""
    now = int(now or time.time())
    if not sellable(slug):
        raise MarketError("That item can't be sold on the market.")
    if not isinstance(quantity, int) or quantity < 1:
        raise MarketError("The quantity must be at least 1.")
    if not isinstance(price, int) or not 1 <= price <= MAX_PRICE:
        raise MarketError(f"The price must be between 1 and {MAX_PRICE:,} coins.")
    with db() as conn:
        if not remove_item(conn, seller_id, slug, quantity):
            raise MarketError(f"You don't have {quantity} {item_name(slug)} in your bag.")
        cur = conn.execute("INSERT INTO market_listings (seller_id, item_slug, quantity, price, created_at, expires_at) "
                           "VALUES (?, ?, ?, ?, ?, ?)", (seller_id, slug, quantity, price, now, now + LISTING_HOURS * 3600))
        return cur.lastrowid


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


def rarity_label(slug):
    tier = RARITY.get(slug)
    return RARITY_NAMES.get(tier, "")
