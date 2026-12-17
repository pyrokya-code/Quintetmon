"""Breeding (breeding.py): PokeMMO's IV rule (3 direct, the rest averaged; locks count), costs that are
burned, compatibility, the parents leaving, the egg's incubator / hatch time / battle tick, and hatching into the box."""
import asyncio, json, random
from collections import Counter
from fakes import *  # noqa: F401,F403
from pokebot import api
from pokebot.database import db, init_db
init_db()
from pokebot import breeding as B
from pokebot.gamedata import STAT_KEYS

run = asyncio.run
S = STAT_KEYS
A = dict(zip(S, [31, 18, 31, 7, 24, 31]))
Bv = dict(zip(S, [12, 31, 9, 31, 31, 3]))

# ---- the IV rule: 25/50/25 with no locks, 20/60/20 with one, 12.5/75/12.5 with two (PokeMMO's table) ------------------
def dist(locks, n=40000):
    rng = random.Random(7)
    c = {s: Counter() for s in S}
    for _ in range(n):
        for s, v in B.child_ivs(A, Bv, locks, rng).items():
            c[s][v] += 1
    return {s: {v: k / n for v, k in c[s].items()} for s in S}

d = dist({})
assert abs(d["hp"][12] - .25) < .015 and abs(d["hp"][21] - .5) < .015 and abs(d["hp"][31] - .25) < .015, d["hp"]
d = dist({"speed": "a"})
assert d["speed"] == {31: 1.0} and abs(d["hp"][21] - .6) < .015 and abs(d["hp"][31] - .2) < .015
d = dist({"speed": "a", "attack": "b"})
assert d["attack"] == {31: 1.0} and abs(d["defense"][20] - .75) < .015 and abs(d["defense"][31] - .125) < .015
# exactly 3 stats come unchanged every time (no Destiny Knot any more)
rng = random.Random(3)
X, Y = dict.fromkeys(S, 0), dict.fromkeys(S, 30)                       # 0 / 30: unchanged ones are 0 or 30, averages 15
for _ in range(500):
    kid = B.child_ivs(X, Y, {}, rng)
    assert sum(v != 15 for v in kid.values()) == 3
# the same IV in both parents always passes (the pyramid)
same = dict(A, attack=31)
for _ in range(300):
    assert B.child_ivs(same, dict(Bv, speed=31), {}, rng)["attack"] == 31
    assert B.child_ivs(same, dict(Bv, speed=31), {}, rng)["speed"] == 31
# the preview's odds match
odds = B.iv_odds(A, Bv, {"speed": "a", "attack": "b"})
assert odds["speed"] == [(31, 1.0)] and odds["attack"] == [(31, 1.0)]
assert odds["hp"] == [(12, .125), (21, .75), (31, .125)]
assert B.iv_odds(A, dict(A), {})["hp"] == [(31, 1.0)]                 # equal parents: one sure outcome
print("iv rule ok")

# ---- costs, hatch hours, gender -------------------------------------------------------------------------------------
assert B.cost() == 1000 and B.cost(2, False, True) == 7000 and B.cost(1, True, True) == 8000
assert B.hatch_hours(20) == 2 and B.hatch_hours(40) == 4 and B.hatch_hours(120) == 8 and B.hatch_hours(5) == 2
assert B.gender_choosable(1) and not B.gender_choosable(0) and not B.gender_choosable(8) and not B.gender_choosable(-1)
g = Counter(B.roll_gender(1, random.Random(i)) for i in range(4000))
assert 0.09 < g["F"] / 4000 < 0.16
print("costs ok")

# ---- compatibility --------------------------------------------------------------------------------------------------
P = lambda dex, gender, *groups: {"dex": dex, "gender": gender, "groups": list(groups)}
assert B.compatible(P(133, "F", "ground"), P(25, "M", "ground", "fairy")) is None
assert B.compatible(P(133, "F", "ground"), P(25, "F", "ground")) == "The parents need opposite genders."
assert B.compatible(P(133, "F", "ground"), P(81, "M", "mineral")) == "They don't share an egg group."
assert B.compatible(P(81, "-", "mineral"), P(132, "-", "ditto")) is None
assert B.compatible(P(81, "-", "mineral"), P(82, "M", "mineral")) == "A genderless Pokemon can only breed with Ditto."
assert B.compatible(P(132, "-", "ditto"), P(132, "-", "ditto")) == "Two Ditto can't breed."
assert B.compatible(P(150, "-", "no-eggs"), P(132, "-", "ditto")) == "That Pokemon can't breed."
assert B.mother_of(P(132, "-", "ditto"), P(25, "M", "x")) == "b" and B.mother_of(P(25, "M", "x"), P(26, "F", "x")) == "b"
print("compatibility ok")

# ---- the whole flow -------------------------------------------------------------------------------------------------
species(133, "eevee", ["Normal"], [55, 55, 50, 45, 65, 55], abil=("Run Away", "Adaptability"))
api.POKEMON_CACHE["eevee"]["hidden_abilities"] = ["Anticipation"]
species(134, "vaporeon", ["Water"], [130, 65, 60, 110, 95, 65])
species(132, "ditto", ["Normal"], [48, 48, 48, 48, 48, 48], abil=("Limber",))
species(150, "mewtwo", ["Psychic"], [106, 110, 90, 154, 90, 130])
CHAIN = "https://pokeapi.co/api/v2/evolution-chain/67/"
api.CHAIN_CACHE[CHAIN] = {"species": {"name": "eevee"}, "evolves_to": [{"species": {"name": "vaporeon"}, "evolves_to": []}]}
for name, groups, gr, legend, chain in (("eevee", ["ground"], 1, False, CHAIN), ("vaporeon", ["ground"], 1, False, CHAIN),
                                        ("ditto", ["ditto"], -1, False, None), ("mewtwo", ["no-eggs"], -1, True, None)):
    api.EGG_CACHE[name] = {"egg_groups": groups, "hatch_counter": 35, "gender_rate": gr, "legendary": legend,
                           "chain": chain, "name": name}

UID = 501
with db() as c:
    c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'Breeder', 100000)", (UID,))

def put(id_, dex, name, gender, ivs, slot=None, box=None, nature="Jolly", hidden=0, item=None, fav=0):
    with db() as c:
        c.execute("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, level, ivs, evs, nature, slot, box_slot, gender, "
                  "is_hidden_ability, ability, held_item, favorite, moves) VALUES (?,?,?,?,30,?,'{}',?,?,?,?,?,?,?,?,'[]')",
                  (UID, id_, dex, name, json.dumps(ivs), nature, slot, box, gender, hidden, "Adaptability", item, fav))

def coins():
    with db() as c:
        return c.execute("SELECT coins FROM trainers WHERE user_id = ?", (UID,)).fetchone()["coins"]

put(1, 134, "Vaporeon", "F", A, slot=1, nature="Modest", hidden=1, item="leftovers")
put(2, 132, "Ditto", "-", Bv, box=1, nature="Adamant")
put(3, 150, "Mewtwo", "-", Bv, box=2)
put(4, 133, "Eevee", "F", A, box=3, fav=1)
put(5, 134, "Vaporeon", "F", A, slot=2)

def refused(msg, *a, **k):
    try:
        run(B.breed(UID, *a, **k))
    except B.BreedError as e:
        assert str(e) == msg, (str(e), msg)
    else:
        raise AssertionError("not refused: " + msg)

refused("That Pokemon can't breed.", 3, 2)                        # legendary
refused("That's a ♥ favorite: confirm that you want to breed it (it will be gone).", 4, 2)    # only once the player said yes (favorites_ok)
refused("The parents need opposite genders.", 1, 5)
refused("Each parent has to pass a different stat.", 1, 2, locks={"a": "speed", "b": "speed"})
assert coins() == 100000

# Vaporeon (F, hidden ability, Leftovers) x Ditto: locks Spe from a, Atk from b, her nature, a female baby
egg = run(B.breed(UID, 1, 2, locks={"a": "speed", "b": "attack"}, nature="a", gender="F", rng=random.Random(5), now=1000))
assert coins() == 100000 - 10000                                    # 1000 + 2x2000 + 3000 + 2000, all gone
with db() as c:
    left = {r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ?", (UID,))}
    party = [r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot IS NOT NULL ORDER BY slot", (UID,))]
    from pokebot.items import get_inventory
    assert get_inventory(UID).get("leftovers") == 1               # her item came back to the bag
    row = c.execute("SELECT * FROM eggs WHERE id = ?", (egg,)).fetchone()
assert left == {2, 3, 4, 5} and party == [5]                      # Vaporeon gone, the Ditto stays; the party closed its gap
with db() as c:
    assert c.execute("SELECT pokemon_id FROM pokedex WHERE user_id = ? AND id = 2", (UID,)).fetchone()[0] == 132
data = json.loads(row["data"])
assert row["species"] == "eevee" and row["dex_id"] == 133           # the first stage of her line
assert data["ivs"]["speed"] == 31 and data["ivs"]["attack"] == 31 and data["nature"] == "Modest" and data["gender"] == "F"
assert row["hatch_at"] == 1000 + 4 * 3600                          # hatch_counter 35 -> 4 h
eggs = B.eggs_of(UID, now=1000)
assert len(eggs) == 1 and not eggs[0]["ready"]
f = eggs[0]["facts"]                                                 # the rolled stats, shown while it incubates
assert f["ivs"] == data["ivs"] and f["nature"] == "Modest" and f["gender"] == "F" and "shiny" not in f

# a battle won: 5 minutes closer
from pokebot import battlepass
battlepass.event(UID, "wild_win")
assert B.eggs_of(UID, now=1000)[0]["hatch_at"] == 1000 + 4 * 3600 - 300
battlepass.event(UID, "catch", types=("Normal",))                       # a catch counts as a win
assert B.eggs_of(UID, now=1000)[0]["hatch_at"] == 1000 + 4 * 3600 - 600
with db() as c:
    c.execute("UPDATE eggs SET hatch_at = hatch_at + 300 WHERE user_id = ?", (UID,))
# a ranked win: 15 minutes; Flame Body (or Magma Armor) in the party doubles both
from pokebot import ranked
ranked.ensure_season()
with db() as c:
    c.execute("INSERT OR IGNORE INTO ranked (user_id) VALUES (?)", (UID,)); c.execute("INSERT OR IGNORE INTO ranked (user_id) VALUES (9)")
ranked.record_result(UID, 9, UID)
assert B.eggs_of(UID, now=1000)[0]["hatch_at"] == 1000 + 4 * 3600 - 300 - 900
with db() as c:
    assert not B.warm_party(c, UID)
    c.execute("UPDATE pokedex SET ability = 'Flame Body' WHERE user_id = ? AND slot IS NOT NULL", (UID,))
    assert B.warm_party(c, UID) and B.battle_minutes(c, UID) == 10 and B.battle_minutes(c, UID, ranked=True) == 30
battlepass.event(UID, "trainer_win")
ranked.record_result(UID, 9, UID)
assert B.eggs_of(UID, now=1000)[0]["hatch_at"] == 1000 + 4 * 3600 - 300 - 900 - 600 - 1800
with db() as c:
    c.execute("UPDATE pokedex SET ability = 'Adaptability' WHERE user_id = ? AND slot IS NOT NULL", (UID,))
    c.execute("UPDATE eggs SET hatch_at = ? WHERE user_id = ?", (1000 + 4 * 3600, UID))
B.battle_tick(12345)                                                   # no eggs: nothing to do, no error
# the battle screens' egg progress: 4 h left at 5 min a win = 48 wins; 3 ranked ones; ready at the end
inc = B.incubator_status(UID, "en", now=1000)
assert inc["per_win"] == 5 and inc["eggs"][0]["wins"] == 48 and inc["eggs"][0]["pct"] == 0 and not inc["eggs"][0]["ready"], inc
assert B.incubator_status(UID, ranked=True, now=1000)["eggs"][0]["wins"] == 16
done = B.incubator_status(UID, now=1000 + 4 * 3600)["eggs"][0]
assert done["ready"] and done["wins"] == 0 and done["pct"] == 100
assert B.incubator_status(12345) is None
print("incubator status ok")

# not ready yet; then hatched into the box (party room or not)
try:
    run(B.hatch(UID, egg, now=2000)); raise AssertionError("hatched early")
except B.BreedError as e:
    assert str(e) == "That egg isn't ready yet."
baby = run(B.hatch(UID, egg, now=1000 + 4 * 3600))
assert baby["name"] == "Eevee" and baby["slot"] is None and baby["box_slot"] and baby["ivs"]["speed"] == 31
with db() as c:
    r = c.execute("SELECT * FROM pokedex WHERE user_id = ? AND id = ?", (UID, baby["id"])).fetchone()
    assert r["level"] == 1 and r["gender"] == "F" and r["nature"] == "Modest" and json.loads(r["ivs"])["attack"] == 31
    assert c.execute("SELECT COUNT(*) FROM eggs").fetchone()[0] == 0
    assert c.execute("SELECT 1 FROM dex_entries WHERE user_id = ? AND pokemon_id = 133 AND caught = 1", (UID,)).fetchone()
try:
    run(B.hatch(UID, egg, now=10 ** 9)); raise AssertionError("hatched twice")
except B.BreedError:
    pass

# a shiny hatch reaches Home's feed only when it was luck: one kept from a shiny parent doesn't (another trainer)
SH = UID + 7777
def shiny_egg(kept):
    data = {"ivs": {}, "nature": "Modest", "gender": "F", "ability": "Adaptability", "hidden": False, "shiny": True,
            "shiny_kept": kept, "hours": 1, "parents": ["Eevee", "Ditto"], "paid": 0}
    with db() as c:
        return c.execute("INSERT INTO eggs (user_id, species, dex_id, data, created_at, hatch_at) VALUES (?, 'eevee', 133, ?, 0, 0)",
                         (SH, json.dumps(data))).lastrowid
def feed_hatches():
    with db() as c:
        has = c.execute("SELECT 1 FROM sqlite_master WHERE name = 'feed'").fetchone()
        return c.execute("SELECT COUNT(*) FROM feed WHERE kind = 'hatch'").fetchone()[0] if has else 0
n0 = feed_hatches()
run(B.hatch(SH, shiny_egg(True), now=10))
assert feed_hatches() == n0
run(B.hatch(SH, shiny_egg(False), now=10))
assert feed_hatches() == n0 + 1
with db() as c:                                       # only the lucky one counts for the titles (shiny_luck.py)
    assert c.execute("SELECT n FROM title_stats WHERE user_id = ? AND key = 'hatch_shiny'", (SH,)).fetchone()["n"] == 1
    assert [r["lucky_shiny"] for r in c.execute("SELECT lucky_shiny FROM pokedex WHERE user_id = ? ORDER BY id", (SH,))] == [0, 1]
print("shiny hatch feed ok")

# two incubators at most; the last party Pokemon stays; no coins, no egg
put(6, 132, "Ditto", "-", Bv, box=504); put(7, 132, "Ditto", "-", Bv, box=505); put(8, 133, "Eevee", "M", A, box=506)
put(9, 133, "Eevee", "F", A, box=507)
# in a battle: boxed parents breed (a battle only holds the party), a party one waits
from pokebot.checks import ACTIVE_BATTLES as _AB
_AB.add(UID)
refused("Your party is in a battle: breed Pokemon from your Box, or finish the battle first.", 5, 6)        # Vaporeon is in the party
run(B.breed(UID, 6, 8, now=1))                                     # Ditto + Eevee, both boxed
_AB.discard(UID)
print("breeding mid-battle ok")
run(B.breed(UID, 7, 9, now=1))
put(10, 132, "Ditto", "-", Bv, box=508); put(11, 133, "Eevee", "M", A, box=509)
refused("Both incubators are busy: hatch an egg first.", 10, 11)
with db() as c:
    c.execute("DELETE FROM eggs")
    c.execute("UPDATE pokedex SET box_slot = 1000 + id, slot = NULL WHERE user_id = ? AND slot IS NOT NULL", (UID,))
    c.execute("UPDATE pokedex SET slot = 1, box_slot = NULL WHERE user_id = ? AND id = 11", (UID,))
refused("Keep at least one Pokemon in your party.", 10, 11)
with db() as c:
    c.execute("UPDATE trainers SET coins = 500 WHERE user_id = ?", (UID,))
    c.execute("UPDATE pokedex SET slot = 2, box_slot = NULL WHERE user_id = ? AND id = 5", (UID,))
refused("You don't have enough coins.", 10, 11)
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM pokedex WHERE user_id = ? AND id IN (10, 11)", (UID,)).fetchone()[0] == 2
    assert c.execute("SELECT coins FROM trainers WHERE user_id = ?", (UID,)).fetchone()["coins"] == 500

# the hidden ability: always when the mother has hers (both parents are lost: nothing left to chance)
with db() as c:
    c.execute("UPDATE trainers SET coins = 10000000 WHERE user_id = ?", (UID,))
hits = n = 0
for i in range(20):
    put(100 + 2 * i, 133, "Eevee", "F", A, box=200 + 2 * i, hidden=1); put(101 + 2 * i, 132, "Ditto", "-", Bv, box=201 + 2 * i)
    e = run(B.breed(UID, 100 + 2 * i, 101 + 2 * i, rng=random.Random(i)))
    with db() as c:
        hits += json.loads(c.execute("SELECT data FROM eggs WHERE id = ?", (e,)).fetchone()["data"])["hidden"]
        c.execute("DELETE FROM eggs")
    n += 1
assert hits == n, (hits, n)
# her regular ability too: the same one, or the one in the same slot of the baby's species
assert B.inherit_ability("Lightning Rod", ["Static", "Lightning Rod"], ["Static", "Lightning Rod"]) == "Lightning Rod"
assert B.inherit_ability("Rough Skin", ["Sand Veil", "Rough Skin"], ["Sand Veil", "Zap"]) == "Zap"
assert B.inherit_ability("Nope", ["A"], ["B"]) is None and B.inherit_ability("A", ["A"], []) is None
api.POKEMON_CACHE["eevee"]["std_abilities"] = ["Run Away", "Adaptability"]
put(400, 133, "Eevee", "F", A, box=400); put(401, 132, "Ditto", "-", Bv, box=401)
e = run(B.breed(UID, 400, 401, rng=random.Random(5)))
with db() as c:
    egg = json.loads(c.execute("SELECT data FROM eggs WHERE id = ?", (e,)).fetchone()["data"])
    c.execute("DELETE FROM eggs")
assert egg["ability"] == "Adaptability" and not egg["hidden"], egg
print("flow ok")

# ---- the box's egg group filter (egg:field, huevo:campo) ------------------------------------------------------------
from pokebot import boxfilter as BF
f = BF.parse_box_args("huevo:campo 2")
assert f.egg == "ground" and f.page == 2 and f.active and "egg group ground" in f.describe()
assert BF.parse_box_args("egg:Human-Like").egg == "humanshape" and BF.parse_box_args("egg:water 1").egg is None
assert BF.parse_box_args("egg:agua1").egg == "water1" and BF.parse_box_args("egg:wat").bad_egg == "wat"
rows = [{"pokemon_id": 133, "pokemon_name": "eevee", "shiny": 0}, {"pokemon_id": 132, "pokemon_name": "ditto", "shiny": 0},
        {"pokemon_id": 150, "pokemon_name": "mewtwo", "shiny": 0}]
rows = run(BF.attach_egg_groups(rows))
assert [r["egg_groups"] for r in rows] == [("ground",), ("ditto",), ("no-eggs",)]
assert [r["pokemon_name"] for r in rows if BF.matches(r, BF.parse_box_args("egg:field"))] == ["eevee"]
assert [r["pokemon_name"] for r in rows if BF.matches(r, BF.parse_box_args("huevo:desconocido"))] == ["mewtwo"]
assert not BF.matches({"pokemon_id": 1, "pokemon_name": "x", "shiny": 0}, BF.parse_box_args("egg:monster"))   # no groups attached
print("egg group filter ok")

# the point-zero wipe takes eggs with it
from pokebot import point_zero
assert "eggs" in point_zero.WIPED
# a ♥ Ditto can breed (it stays); a ♥ partner still can't
with db() as c:
    c.execute("DELETE FROM eggs WHERE user_id = ?", (UID,))
    c.execute("UPDATE pokedex SET favorite = 1 WHERE user_id = ? AND id = 2", (UID,))
    c.execute("UPDATE trainers SET coins = 100000 WHERE user_id = ?", (UID,))
put(40, 134, "Vaporeon", "F", A, box=40)
run(B.breed(UID, 40, 2, rng=random.Random(1), now=5000))
with db() as c:
    ids = {r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ?", (UID,))}
assert 2 in ids and 40 not in ids
put(41, 132, "Ditto", "-", Bv, box=41)
try:
    run(B.breed(UID, 2, 41, now=6000)); raise SystemExit("two Ditto bred")
except B.BreedError as e:
    assert str(e) == "Two Ditto can't breed."
with db() as c:
    assert c.execute("SELECT COUNT(*) FROM eggs WHERE user_id = ?", (UID,)).fetchone()[0] == 1
print("favorite ditto ok")
# a ♥ partner goes in only once the player confirmed (favorites_ok), and then it's gone like any parent
put(42, 134, "Vaporeon", "F", A, box=42, fav=1)
refused("That's a ♥ favorite: confirm that you want to breed it (it will be gone).", 42, 2, now=7000)
run(B.breed(UID, 42, 2, rng=random.Random(2), now=7000, favorites_ok=True))
with db() as c:
    ids = {r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ?", (UID,))}
assert 2 in ids and 42 not in ids
print("confirmed favorite ok")
# a shiny parent that leaves, of the egg's family, makes the egg shiny; a shiny Ditto (it stays) or another family doesn't
_ev = "https://pokeapi.co/api/v2/evolution-chain/67/"
_f = lambda dex, chain: {"dex": dex, "chain": chain}
assert B.shiny_kept({"a": {"shiny": 1}, "b": {"shiny": 0}}, {"a": _f(134, _ev), "b": _f(132, None)}, {"chain": _ev})
assert B.shiny_kept({"a": {"shiny": 0}, "b": {"shiny": 1}}, {"a": _f(134, _ev), "b": _f(136, _ev)}, {"chain": _ev})    # the father, same line
assert not B.shiny_kept({"a": {"shiny": 0}, "b": {"shiny": 1}}, {"a": _f(134, _ev), "b": _f(132, None)}, {"chain": _ev})  # a shiny Ditto
assert not B.shiny_kept({"a": {"shiny": 0}, "b": {"shiny": 1}}, {"a": _f(134, _ev), "b": _f(25, "x/10/")}, {"chain": _ev})  # another family
assert not B.shiny_kept({"a": {"shiny": 1}, "b": {"shiny": 0}}, {"a": _f(134, None), "b": _f(132, None)}, {"chain": None})
with db() as c:
    c.execute("DELETE FROM eggs WHERE user_id = ?", (UID,))
put(42, 134, "Vaporeon", "F", A, box=42)
with db() as c:
    c.execute("UPDATE pokedex SET shiny = 1 WHERE user_id = ? AND id = 42", (UID,))
class _NoShiny(random.Random):
    def randint(self, a, b): return b                     # the wild roll never hits
_egg = run(B.breed(UID, 42, 2, rng=_NoShiny(3), now=7000))
with db() as c:
    _d = json.loads(c.execute("SELECT data FROM eggs WHERE id = ?", (_egg,)).fetchone()["data"])
    assert _d["shiny"] is True and _d["kept_lucky"] is False          # (that parent wasn't a lucky find of theirs)
print("shiny kept ok")
# the picker / preview: the baby's ability with this one as the mother
from pokebot.activity_api import _breed_candidate
_row = {"id": 1, "pokemon_id": 26, "pokemon_name": "raichu", "nickname": None, "shiny": 0, "level": 30, "gender": "F",
        "nature": "Jolly", "ability": "Lightning Rod", "is_hidden_ability": 0, "ivs": json.dumps({"hp": 31}), "favorite": 0, "slot": None}
_known = {"facts": {"species": "raichu", "groups": ["field"]}, "std": ["Static", "Lightning Rod"],
          "baby": {"name": "Pichu", "std": ["Static", "Lightning Rod"], "hidden_name": "Surge Surfer"}}
_c = _breed_candidate(_row, _known, "en")
assert _c["baby"]["ability"] == "Lightning Rod" and not _c["baby"]["ability_hidden"], _c["baby"]
_c = _breed_candidate({**_row, "is_hidden_ability": 1, "ability": "Lightning Rod"}, _known, "en")
assert _c["baby"]["ability"] == "Surge Surfer" and _c["baby"]["ability_hidden"]
_c = _breed_candidate({**_row, "ability": "Something Else"}, _known, "en")
assert _c["baby"]["ability"] is None and _c["baby"]["ability_options"] == ["Static", "Lightning Rod"]
print("baby ability preview ok")
# a regional-only evolution passes its region to the egg (Clodsire -> Paldean Wooper); the normal line doesn't
_chain = {"species": {"name": "wooper"}, "evolves_to": [
    {"species": {"name": "quagsire"}, "evolution_details": [{"min_level": 20}], "evolves_to": []},
    {"species": {"name": "clodsire"}, "evolution_details": [{"min_level": 20, "required_pokemon_form": {"name": "wooper-paldea"}}],
     "evolves_to": []}]}
assert B._line_region(_chain, "clodsire") == "paldea" and B._line_region(_chain, "quagsire") is None
assert B._line_region(_chain, "wooper") is None
# an evolution that also comes from the normal form (PokeAPI's Slowpoke line: a level or a trade, or Galarica items from
# Galarian Slowpoke) passes nothing: a Kanto Slowbro / Slowking lays Kanto Slowpokes
_slow = {"species": {"name": "slowpoke"}, "evolves_to": [
    {"species": {"name": "slowbro"}, "evolution_details": [{"min_level": 37}, {"item": {"name": "galarica-cuff"},
     "required_pokemon_form": {"name": "slowpoke-galar"}}], "evolves_to": []},
    {"species": {"name": "slowking"}, "evolution_details": [{"trigger": {"name": "trade"}}, {"item": {"name": "galarica-wreath"},
     "required_pokemon_form": {"name": "slowpoke-galar"}}], "evolves_to": []}]}
assert B._line_region(_slow, "slowbro") is None and B._line_region(_slow, "slowking") is None
_meow = {"species": {"name": "meowth"}, "evolves_to": [
    {"species": {"name": "persian"}, "evolution_details": [{"min_level": 28}, {"required_pokemon_form": {"name": "meowth-alola"}}], "evolves_to": []},
    {"species": {"name": "perrserker"}, "evolution_details": [{"min_level": 28, "required_pokemon_form": {"name": "meowth-galar"}}], "evolves_to": []}]}
assert B._line_region(_meow, "persian") is None and B._line_region(_meow, "perrserker") == "galar"
print("regional babies ok")
print("BREEDING TESTS PASSED")
