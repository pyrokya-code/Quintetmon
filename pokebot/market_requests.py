"""Market requests: a trainer asks for an item, or a Pokemon with given IVs / ability / nature / gender / shiny, and
offers coins for it; anyone else who has it delivers it and gets paid.

The reward is held at once (taken from the requester's coins when the request is posted), so a delivery is always
paid. An item request can be filled in parts (several trainers, several deliveries); a Pokemon request takes one.
Each delivery pays the reward minus the market TAX (to the lottery pool, like a sale) and is recorded in market_sales.
Cancelled or past REQUEST_HOURS, the request ends and what is left of the reward goes back to the requester.

Delivering follows the market's rules for what can change hands (`market.sellable` items; no custom, reward, favorite
or last-party Pokemon; `security.transfer_block` for the one who gives). A delivered Pokemon goes to the requester's
box; its held item stays with the one who delivered it.
"""

from __future__ import annotations

import json
import time

from pokebot.database import db
from pokebot.gamedata import NATURES, STAT_KEYS
from pokebot.items import ITEMS, add_item, is_built_in, item_name, remove_item
from pokebot.market import KEPT, MAX_PRICE, POOL_KEY, MarketError, _is_custom, _to_box, sellable, tax_of

REQUEST_HOURS = 7 * 24
MAX_OPEN = 10                   # open requests per trainer
MAX_QTY = 99                    # items in one request
GENDERS = ("M", "F")              # (GENDER_MALE / GENDER_FEMALE, as the pokedex stores them)



def _norm(text):
    from pokebot.api import normalize_name
    return normalize_name(text or "")


def _open_count(conn, user_id, now):
    return conn.execute("SELECT COUNT(*) FROM market_requests WHERE user_id = ? AND expires_at > ?",
                        (user_id, now)).fetchone()[0]


def _hold(conn, user_id, total, now):
    """Checks the open-requests limit and takes the reward from the requester's coins."""
    if _open_count(conn, user_id, now) >= MAX_OPEN:
        raise MarketError(f"You can have at most {MAX_OPEN} open requests.")
    coins = conn.execute("SELECT coins FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    if coins is None or coins["coins"] < total:
        raise MarketError(f"You need {total:,} coins for that.")
    conn.execute("UPDATE trainers SET coins = coins - ? WHERE user_id = ?", (total, user_id))


def _check_reward(reward, qty=1):
    if not isinstance(reward, int) or reward < 1 or reward * qty > MAX_PRICE:
        raise MarketError(f"The reward must be between 1 and {MAX_PRICE:,} coins.")


def create_item_request(user_id, slug, quantity, reward, now=None):
    """Asks for `quantity` of an item at `reward` coins each (all of it held now). Returns the request id."""
    now = int(now or time.time())
    if not sellable(slug):
        raise MarketError("That item can't be traded on the market.")
    if not isinstance(quantity, int) or not 1 <= quantity <= MAX_QTY:
        raise MarketError(f"The quantity must be between 1 and {MAX_QTY}.")
    _check_reward(reward, quantity)
    with db() as conn:
        _hold(conn, user_id, reward * quantity, now)
        cur = conn.execute("INSERT INTO market_requests (user_id, kind, item_slug, quantity, reward, created_at, expires_at) "
                           "VALUES (?, 'item', ?, ?, ?, ?, ?)",
                           (user_id, slug, quantity, reward, now, now + REQUEST_HOURS * 3600))
        request_id = cur.lastrowid
    from pokebot.announce import notify                                 # the official Discord's channel
    notify("request", user=user_id, item=slug, qty=quantity, reward=reward)
    return request_id


def clean_wants(wants, base):
    """The asked-for traits, checked against the species (`base`: get_pokemon_base's dict). Raises MarketError."""
    wants = wants or {}
    ivs = {}
    for stat in STAT_KEYS:
        try:
            v = int((wants.get("ivs") or {}).get(stat) or 0)
        except (TypeError, ValueError):
            v = 0
        if not 0 <= v <= 31:
            raise MarketError("Each IV goes from 0 to 31.")
        if v:
            ivs[stat] = v
    out = {"ivs": ivs}
    nature = (wants.get("nature") or "").strip().title()
    if nature:
        if nature not in NATURES:
            raise MarketError("That nature doesn't exist.")
        out["nature"] = nature
    ability = (wants.get("ability") or "").strip()
    if ability:
        std, hidden = base.get("std_abilities") or [], base.get("hidden_abilities") or []
        match = next((a for a in [*std, *hidden] if _norm(a) == _norm(ability)), None)
        if match is None:
            raise MarketError("That Pokemon can't have that ability.")
        out["ability"] = match
        out["hidden"] = match in hidden and match not in std
    gender = (wants.get("gender") or "").strip().upper()
    if gender:
        if gender not in GENDERS:
            raise MarketError("Pick a gender: male, female or any.")
        out["gender"] = gender
    if wants.get("shiny"):
        out["shiny"] = True
    return out


def create_pokemon_request(user_id, base, wants, reward, now=None):
    """Asks for one Pokemon of a species (`base`: get_pokemon_base's dict) with the traits in `wants` (see clean_wants).
    Returns the request id."""
    now = int(now or time.time())
    if not base or int(base.get("id") or 0) >= 90000:
        raise MarketError("That Pokemon can't be requested.")
    _check_reward(reward)
    clean = clean_wants(wants, base)
    with db() as conn:
        _hold(conn, user_id, reward, now)
        cur = conn.execute("INSERT INTO market_requests (user_id, kind, pokemon_id, pokemon_name, wants, reward, created_at, "
                           "expires_at) VALUES (?, 'pokemon', ?, ?, ?, ?, ?, ?)",
                           (user_id, int(base["id"]), base["name"], json.dumps(clean), reward, now,
                            now + REQUEST_HOURS * 3600))
        request_id = cur.lastrowid
    from pokebot.announce import notify
    notify("request", user=user_id, species=base["name"], dex=int(base["id"]), wants=clean, reward=reward)
    return request_id


def _refund(conn, row):
    left = row["reward"] * (row["quantity"] - row["filled"])
    if left > 0:
        conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (left, row["user_id"]))
    conn.execute("DELETE FROM market_requests WHERE id = ?", (row["id"],))
    return left


def expire(now=None):
    """Ends every request past its time, giving back what is left of each reward. Returns how many ended."""
    now = int(now or time.time())
    with db() as conn:
        rows = conn.execute("SELECT * FROM market_requests WHERE expires_at <= ?", (now,)).fetchall()
        for r in rows:
            _refund(conn, r)
    return len(rows)


def cancel(user_id, request_id):
    """Takes the requester's own request down. Returns the coins given back."""
    with db() as conn:
        row = conn.execute("SELECT * FROM market_requests WHERE id = ?", (request_id,)).fetchone()
        if row is None or row["user_id"] != user_id:
            raise MarketError("That request isn't yours or is already gone.")
        return _refund(conn, row)


def requests(user_id=None, exclude_user=None, now=None):
    """Open requests, newest first, `wants` as a dict."""
    now = int(now or time.time())
    sql, args = "SELECT * FROM market_requests WHERE expires_at > ?", [now]
    if user_id is not None:
        sql += " AND user_id = ?"
        args.append(user_id)
    if exclude_user is not None:
        sql += " AND user_id != ?"
        args.append(exclude_user)
    with db() as conn:
        rows = conn.execute(sql + " ORDER BY created_at DESC, id DESC", args).fetchall()
    return [{**dict(r), "wants": json.loads(r["wants"] or "{}")} for r in rows]


def _ivs_of(row):
    value = row["ivs"] if "ivs" in row.keys() else None
    try:
        return json.loads(value or "{}") or {}
    except (TypeError, ValueError):
        return {}


def mon_matches(row, req):
    """True when a pokedex row has everything the request asks for (species, IVs at least, nature, ability, gender,
    shiny)."""
    wants = req["wants"] if isinstance(req["wants"], dict) else json.loads(req["wants"] or "{}")
    if row["pokemon_id"] != req["pokemon_id"]:
        return False
    ivs = _ivs_of(row)
    if any(int(ivs.get(s) or 0) < v for s, v in (wants.get("ivs") or {}).items()):
        return False
    if wants.get("nature") and (row["nature"] or "") != wants["nature"]:
        return False
    if wants.get("ability") and _norm(row["ability"]) != _norm(wants["ability"]):
        return False
    if wants.get("gender") and (row["gender"] or "") != wants["gender"]:
        return False
    if wants.get("shiny") and not row["shiny"]:
        return False
    return True


def block_reason(row):
    """Why one of the trainer's Pokemon can't be delivered (the market's rules), or None."""
    if _is_custom(row):
        return "Custom Pokemon can't be traded on the market."
    if row["no_breed"]:
        return "Reward Pokemon (battle pass, first-win prizes) stay with their trainer: they can't be traded, given away or sold."
    if row["favorite"]:
        return "Favorites can't be delivered (unmark the ♥ first)."
    return None


def candidates(user_id, request_id, now=None):
    """The trainer's own Pokemon (party and box rows) that fit a request, each with `blocked` (a reason or None)."""
    now = int(now or time.time())
    with db() as conn:
        req = conn.execute("SELECT * FROM market_requests WHERE id = ? AND expires_at > ?", (request_id, now)).fetchone()
        if req is None or req["kind"] != "pokemon":
            raise MarketError("That request is gone (filled, cancelled or expired).")
        rows = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND pokemon_id = ? ORDER BY slot IS NULL, slot, box_slot",
                            (user_id, req["pokemon_id"])).fetchall()
    req = {**dict(req), "wants": json.loads(req["wants"] or "{}")}
    return [(r, block_reason(r)) for r in rows if mon_matches(r, req)]


def _pay(conn, req, giver_id, quantity, label, now):
    """Pays the giver `quantity` x the reward (held already) minus the tax, records the sale. Returns (total, tax)."""
    total = req["reward"] * quantity
    tax = tax_of(total)
    conn.execute("UPDATE trainers SET coins = coins + ? WHERE user_id = ?", (total - tax, giver_id))
    conn.execute("INSERT INTO market_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = value + ?",
                 (POOL_KEY, tax, tax))
    conn.execute("INSERT INTO market_sales (listing_id, seller_id, buyer_id, item_slug, quantity, price, tax, sold_at) "
                 "VALUES (NULL, ?, ?, ?, ?, ?, ?, ?)", (giver_id, req["user_id"], label, quantity, req["reward"], tax, now))
    if req["filled"] + quantity >= req["quantity"]:
        conn.execute("DELETE FROM market_requests WHERE id = ?", (req["id"],))
    else:
        conn.execute("UPDATE market_requests SET filled = filled + ? WHERE id = ?", (quantity, req["id"]))
    return total, tax


def _open_request(conn, request_id, giver_id, kind, now):
    req = conn.execute("SELECT * FROM market_requests WHERE id = ? AND expires_at > ?", (request_id, now)).fetchone()
    if req is None or req["kind"] != kind:
        raise MarketError("That request is gone (filled, cancelled or expired).")
    if req["user_id"] == giver_id:
        raise MarketError("That's your own request.")
    return req


def fill_item(giver_id, request_id, quantity, now=None):
    """Delivers `quantity` items from the giver's bag to an item request. Returns
    {"slug", "quantity", "total", "tax", "requester_id"}."""
    now = int(now or time.time())
    if not isinstance(quantity, int) or quantity < 1:
        raise MarketError("The quantity must be at least 1.")
    from pokebot.security import transfer_block
    blocked = transfer_block(giver_id)
    if blocked:
        raise MarketError(blocked)
    with db() as conn:
        req = _open_request(conn, request_id, giver_id, "item", now)
        left = req["quantity"] - req["filled"]
        if quantity > left:
            raise MarketError(f"That request only needs {left} more.")
        if not remove_item(conn, giver_id, req["item_slug"], quantity):
            raise MarketError(f"You don't have {quantity} {item_name(req['item_slug'])} in your bag.")
        add_item(conn, req["user_id"], req["item_slug"], quantity)
        total, tax = _pay(conn, req, giver_id, quantity, req["item_slug"], now)
    from pokebot.titles import track
    track(giver_id, "market_sale"), track(req["user_id"], "market_buy")
    return {"slug": req["item_slug"], "quantity": quantity, "total": total, "tax": tax, "requester_id": req["user_id"]}


def fill_pokemon(giver_id, request_id, mon_id, now=None):
    """Delivers one of the giver's Pokemon (its id) to a Pokemon request: it goes to the requester's box, its held item
    stays in the giver's bag. Returns {"name", "total", "tax", "requester_id"}."""
    from pokebot.checks import ACTIVE_BATTLES, TRADES
    from pokebot.ownership import close_party_gaps
    from pokebot.security import transfer_block
    now = int(now or time.time())
    if giver_id in ACTIVE_BATTLES or giver_id in TRADES:
        raise MarketError("Finish your battle or trade first.")
    blocked = transfer_block(giver_id)
    if blocked:
        raise MarketError(blocked)
    with db() as conn:
        req = _open_request(conn, request_id, giver_id, "pokemon", now)
        row = conn.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (giver_id, mon_id)).fetchone()
        if row is None:
            raise MarketError("That Pokemon isn't yours.")
        if not mon_matches(row, {**dict(req), "wants": json.loads(req["wants"] or "{}")}):
            raise MarketError("That Pokemon doesn't have what the request asks for.")
        reason = block_reason(row)
        if reason:
            raise MarketError(reason)
        if row["slot"] is not None and conn.execute(
                "SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (giver_id,)).fetchone()[0] <= 1:
            raise MarketError("You can't give away the last Pokemon in your party.")
        data = {k: row[k] for k in KEPT if k in row.keys()}
        if is_built_in(row["held_item"]):                           # a plate / memory is its type: it goes along
            data["held_item"] = row["held_item"]
        elif row["held_item"] and row["held_item"] in ITEMS:        # the held item stays with the giver
            add_item(conn, giver_id, row["held_item"], 1)
        conn.execute("DELETE FROM pokedex WHERE user_id = ? AND id = ?", (giver_id, mon_id))
        if row["slot"] is not None:
            close_party_gaps(conn, giver_id)
        _to_box(conn, req["user_id"], data)
        total, tax = _pay(conn, req, giver_id, 1, f"pokemon:{row['pokemon_name']}", now)
    from pokebot.titles import track
    track(giver_id, "market_sale"), track(req["user_id"], "market_buy")
    return {"name": row["pokemon_name"], "total": total, "tax": tax, "requester_id": req["user_id"]}
