"""Security: request rate limits for the web server, new-account rules against alt farming, and an abuse log.

Rate limits (web.py's middleware): a token bucket per key. Logged-in requests count per session (Discord's proxy may
put many players behind one IP); the others count per IP. A key that keeps going over is blocked for BLOCK_SECONDS.
Logging in and the assistant have their own, stricter buckets.

New accounts: a trainer registered less than NEW_ACCOUNT_DAYS ago can't give Pokemon away, sell on the market or
trade: alt accounts can't funnel what they farm to a main one right away. Beta Testers (registered before point zero)
are exempt.

Abuse log (security_log): every gift and every market sale far under the usual price, plus many gifts to one trainer
in a day. Developers read it with `!abuselog`.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from pokebot.config import LOGGER
from pokebot.database import db

NEW_ACCOUNT_DAYS = float(os.getenv("NEW_ACCOUNT_DAYS", "3"))      # (the tests set 0: their trainers are brand new)
CHEAP_SALE = 0.25                  # a sale under 25% of the item's recent median price is logged
MANY_GIFTS = 5                     # this many gifts to one trainer within a day is logged

# bucket name -> (capacity, refill per second)
LIMITS = {
    "session": (60, 8.0),          # a logged-in player: bursts of 60, 8 a second after that
    "ip": (40, 3.0),               # not logged in (page, config): per IP
    "media": (400, 40.0),          # pictures, sounds, the client's files: per IP (an <img> carries no session), never blocks
    "login": (10, 0.2),            # /api/token: 10 at once, then one every 5 s
    "assistant": (3, 1 / 3),       # asking the assistant: one every 3 s
}
STRIKES_TO_BLOCK = 100             # refused requests within STRIKE_WINDOW before a block
STRIKE_WINDOW = 60
BLOCK_SECONDS = 120

_BUCKETS = {}                      # (name, key) -> [tokens, last time]
_STRIKES = {}                      # key -> [count, window start]
_BLOCKED = {}                      # key -> until
_LAST_PRUNE = [0.0]


def _prune(now):
    if now - _LAST_PRUNE[0] < 300:
        return
    _LAST_PRUNE[0] = now
    for k in [k for k, (tokens, last) in _BUCKETS.items() if now - last > 600]:
        del _BUCKETS[k]
    for k in [k for k, until in _BLOCKED.items() if until < now]:
        del _BLOCKED[k]
    for k in [k for k, (n, start) in _STRIKES.items() if now - start > STRIKE_WINDOW]:
        del _STRIKES[k]


def allow(name, key, now=None):
    """True if the request may go on (and takes a token). A key over its limit too often gets blocked for a while
    (not for "media": a page full of pictures is normal, and one IP may be many players behind Discord's proxy)."""
    now = time.monotonic() if now is None else now
    _prune(now)
    if name != "media" and _BLOCKED.get(key, 0) > now:
        return False
    capacity, rate = LIMITS[name]
    tokens, last = _BUCKETS.get((name, key), (capacity, now))
    tokens = min(capacity, tokens + (now - last) * rate)
    if tokens >= 1:
        _BUCKETS[(name, key)] = [tokens - 1, now]
        return True
    _BUCKETS[(name, key)] = [tokens, now]
    if name == "media":
        return False
    count, start = _STRIKES.get(key, (0, now))
    if now - start > STRIKE_WINDOW:
        count, start = 0, now
    count += 1
    _STRIKES[key] = [count, start]
    if count >= STRIKES_TO_BLOCK:
        _BLOCKED[key] = now + BLOCK_SECONDS
        LOGGER.warning("Security: %s blocked for %ss (too many requests)", key, BLOCK_SECONDS)
    return False


def reset_limits():
    _BUCKETS.clear(), _STRIKES.clear(), _BLOCKED.clear()


# ---- new accounts ---------------------------------------------------------------------------------------------------
def account_age_days(user_id, now=None):
    with db() as conn:
        row = conn.execute("SELECT registration_date FROM trainers WHERE user_id = ?", (user_id,)).fetchone()
    if not row or not row["registration_date"]:
        return 0.0
    try:
        when = datetime.strptime(str(row["registration_date"])[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return 0.0
    now = time.time() if now is None else now
    return max(0.0, (now - when.timestamp()) / 86400)


def transfer_block(user_id, now=None):
    """The reason a trainer can't give, sell or trade yet, or None. Beta Testers (registered before point zero) are
    trusted: the point-zero reset makes every account new again, and they'd all wait otherwise."""
    with db() as conn:
        if conn.execute("SELECT 1 FROM cosmetics WHERE user_id = ? AND key = 'title:beta'", (user_id,)).fetchone():
            return None
    age = account_age_days(user_id, now)
    if age < NEW_ACCOUNT_DAYS:
        left = NEW_ACCOUNT_DAYS - age
        return (f"New accounts can't give, sell or trade for their first {NEW_ACCOUNT_DAYS} days "
                f"({max(1, round(left * 24))} h left).")
    return None


# ---- the abuse log --------------------------------------------------------------------------------------------------
def log(kind, user_id, other_id=None, detail="", now=None):
    now = int(time.time() if now is None else now)
    try:
        with db() as conn:
            conn.execute("INSERT INTO security_log (at, kind, user_id, other_id, detail) VALUES (?, ?, ?, ?, ?)",
                         (now, kind, user_id, other_id, str(detail)[:300]))
    except Exception as e:                       # logging must never break a sale or a gift
        LOGGER.warning("security log failed: %s", e)


def recent(limit=20):
    with db() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM security_log ORDER BY id DESC LIMIT ?", (limit,))]


def check_sale(slug, price, seller_id, buyer_id, now=None):
    """Logs an item sale far under the usual price (the median of the last sales of that item)."""
    with db() as conn:
        prices = sorted(r["price"] for r in conn.execute(
            "SELECT price FROM market_sales WHERE item_slug = ? AND NOT (seller_id = ? AND buyer_id = ?) "
            "ORDER BY id DESC LIMIT 20", (slug, seller_id, buyer_id)))
    if len(prices) >= 3:
        median = prices[len(prices) // 2]
        if price < median * CHEAP_SALE:
            log("cheap_sale", seller_id, buyer_id, f"{slug} at {price} (usual {median})", now)


def check_gift(giver, friend, poke_name, now=None):
    now = int(time.time() if now is None else now)
    log("gift", giver, friend, poke_name, now)
    with db() as conn:
        n = conn.execute("SELECT COUNT(*) FROM security_log WHERE kind = 'gift' AND other_id = ? AND at > ?",
                         (friend, now - 86400)).fetchone()[0]
    if n == MANY_GIFTS:
        log("many_gifts", friend, None, f"{n} gifts received in a day", now)
