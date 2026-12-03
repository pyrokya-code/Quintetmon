"""security.py: rate limits and blocks, the new-account rule, the abuse log; the dev login only from this computer."""
import os
os.environ["NEW_ACCOUNT_DAYS"] = "3"
from fakes import *  # noqa: F401,F403  (stubs + temporary database)
from pokebot.database import db, init_db
init_db()
import pokebot.app as app
app.load_features()
from pokebot import security as SEC
from pokebot import market as MK, friends as FR
from pokebot.items import add_item
from pokebot.activity_api import is_local_request
from types import SimpleNamespace as NS

assert SEC.NEW_ACCOUNT_DAYS == 3
# ---- rate limits: bursts, refill, then a block for whoever keeps going ----
SEC.reset_limits()
t = 1000.0
assert all(SEC.allow("assistant", "s:a", now=t) for _ in range(3)) and not SEC.allow("assistant", "s:a", now=t)
assert SEC.allow("assistant", "s:a", now=t + 3.1)                      # one every 3 s after the burst
assert all(SEC.allow("session", "s:b", now=t) for _ in range(60)) and not SEC.allow("session", "s:b", now=t)
assert SEC.allow("session", "s:c", now=t)                              # someone else isn't affected
for _ in range(SEC.STRIKES_TO_BLOCK):
    SEC.allow("session", "s:b", now=t + 0.001)
assert not SEC.allow("session", "s:b", now=t + 30)                     # blocked even after the bucket refilled
assert SEC.allow("session", "s:b", now=t + SEC.BLOCK_SECONDS + 1)
print("limits ok")
# pictures and sounds: a roomy bucket per IP that never blocks (the trainer picker asks for 60+ at once)
SEC.reset_limits()
assert all(SEC.allow("media", "ip:1", now=t) for _ in range(400)) and not SEC.allow("media", "ip:1", now=t)
for _ in range(500):
    SEC.allow("media", "ip:1", now=t + 0.0001)
assert SEC.allow("media", "ip:1", now=t + 1) and SEC.allow("ip", "ip:1", now=t + 1)     # never blocked for it
import pokebot.web as W
assert "/api/trainer/".startswith(W.MEDIA_PATHS) and not "/api/breed".startswith(W.MEDIA_PATHS)
print("media limits ok")

# ---- new accounts can't give, sell or trade ----
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins, registration_date) VALUES (801, 'Nuevo', 0, datetime('now')), "
              "(802, 'Viejo', 5000, datetime('now', '-10 days')), (803, 'Otro', 500000, datetime('now', '-10 days')), (804, 'Rico', 500000, datetime('now', '-10 days'))")
    add_item(c, 801, "poke-ball", 5); add_item(c, 802, "ability-capsule", 5)
assert SEC.account_age_days(801) < 0.1 and SEC.account_age_days(802) > 9
assert SEC.transfer_block(802) is None and SEC.transfer_block(801).startswith("New accounts can't give, sell or trade")
with db() as c:                                     # a Beta Tester (registered before point zero) isn't held back,
    c.execute("INSERT INTO cosmetics (user_id, key) VALUES (801, 'title:beta')")   # even with a fresh account
assert SEC.transfer_block(801) is None
with db() as c:
    c.execute("DELETE FROM cosmetics WHERE user_id = 801")
try:
    MK.create_listing(801, "poke-ball", 1, 10); raise SystemExit("a new account sold")
except MK.MarketError as e:
    assert "New accounts" in str(e)
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (801, 1, 25, 'Pikachu', 5, 1, '{}', '{}', '[]'), (801, 2, 26, 'Raichu', 5, 2, '{}', '{}', '[]')")
FR.request(801, 802); FR.accept(802, 801)
try:
    FR.gift(801, 802, 2); raise SystemExit("a new account gave a Pokemon")
except FR.FriendError as e:
    assert "New accounts" in str(e)
print("new accounts ok")

# ---- the abuse log: gifts, and a sale far under the usual price ----
with db() as c:
    c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, slot, ivs, evs, moves) VALUES (802, 1, 1, 'Bulbasaur', 5, 1, '{}', '{}', '[]'), (802, 2, 4, 'Charmander', 5, 2, '{}', '{}', '[]')")
with db() as c:
    c.execute("UPDATE trainers SET next_poke_id = 10 WHERE user_id IN (801, 802)")
FR.gift(802, 801, 2)
log = SEC.recent()
assert log[0]["kind"] == "gift" and log[0]["user_id"] == 802 and log[0]["other_id"] == 801 and log[0]["detail"] == "Charmander"
for price in (30000, 32000, 28000):                                    # the usual price
    lid = MK.create_listing(802, "ability-capsule", 1, price); MK.buy(804, lid, 1)   # (another buyer)
lid = MK.create_listing(802, "ability-capsule", 1, 500); MK.buy(803, lid, 1)
cheap = SEC.recent()[0]
assert cheap["kind"] == "cheap_sale" and cheap["user_id"] == 802 and cheap["other_id"] == 803 and "500" in cheap["detail"]
print("abuse log ok")

# ---- the test login: only straight from this computer ----
assert is_local_request(NS(remote="127.0.0.1", headers={}))
assert not is_local_request(NS(remote="127.0.0.1", headers={"X-Forwarded-For": "1.2.3.4"}))     # through Funnel
assert not is_local_request(NS(remote="127.0.0.1", headers={"Tailscale-Funnel-Request": "?1"}))
assert not is_local_request(NS(remote="203.0.113.5", headers={}))
print("SECURITY TESTS PASSED")
