"""Per-trainer ids, stored box slots and trading."""
import asyncio, json, os, sqlite3, tempfile
from fakes import *
from discord.ext import commands as dcmds
from pokebot.database import init_db, db
init_db()
import pokebot.app as app
app.load_features()
from pokebot.bot import bot
from pokebot.ownership import add_pokemon, get_box_pokemon, first_free_box_slot


class Ctx(dcmds.Context):
    def __init__(self, uid, name="t"):
        self.author = Obj(id=uid, name=name, display_name=name); self.guild = None; self.sent = []
    def typing(self):
        class T:
            async def __aenter__(s): return s
            async def __aexit__(s, *a): return False
        return T()
    def text(self):
        return "\n".join(str(c) for c, _ in self.sent if c)


def call(name, ctx, *a, **k):
    return bot.get_command(name).callback(ctx, *a, **k)


def fake(name, pid=25):
    return {"id": pid, "name": name, "level": 5, "exp": 100, "moves": [{"slug": "tackle"}], "ivs": {"hp": 1}, "evs": {},
            "nature": "Hardy", "shiny": False, "ability": "Static", "is_hidden_ability": False, "gender": "Male"}


def box_layout(uid):
    with db() as c:
        return {r["box_slot"]: r["pokemon_name"] for r in c.execute(
            "SELECT box_slot, pokemon_name FROM pokedex WHERE user_id = ? AND box_slot IS NOT NULL", (uid,))}


def party_layout(uid):
    with db() as c:
        return {r["slot"]: r["pokemon_name"] for r in c.execute(
            "SELECT slot, pokemon_name FROM pokedex WHERE user_id = ? AND slot IS NOT NULL", (uid,))}


async def main():
    A, B = 1001, 2002
    with db() as c:
        for uid in (A, B):
            c.execute("INSERT INTO trainers (user_id, name, coins) VALUES (?, 'x', 0)", (uid,))
        # trainer A: 6 in the party, then Box 1..5 ; trainer B: one in the party, two in the box
        for n in range(1, 12):
            add_pokemon(c, A, fake(f"A{n}"))
        for n in range(1, 4):
            add_pokemon(c, B, fake(f"B{n}"))
    # ---- ids are per trainer
    with db() as c:
        ids_a = [r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ? ORDER BY id", (A,))]
        ids_b = [r["id"] for r in c.execute("SELECT id FROM pokedex WHERE user_id = ? ORDER BY id", (B,))]
    assert ids_a == list(range(1, 12)) and ids_b == [1, 2, 3], (ids_a, ids_b)
    assert party_layout(A) == {i: f"A{i}" for i in range(1, 7)}
    assert box_layout(A) == {i: f"A{i + 6}" for i in range(1, 6)}, box_layout(A)
    print("per-trainer ids ok")

    # ---- releasing box slot 2 does NOT move slot 3
    with db() as c:
        c.execute("DELETE FROM pokedex WHERE user_id = ? AND box_slot = 2", (A,))
    assert get_box_pokemon(A, 3)["pokemon_name"] == "A9" and get_box_pokemon(A, 2) is None
    assert box_layout(A) == {1: "A7", 3: "A9", 4: "A10", 5: "A11"}
    # the hole is filled by the next Pokemon that goes to the box
    with db() as c:
        assert first_free_box_slot(c, A) == 2
        _, slot, box_slot = add_pokemon(c, A, fake("New"))
    assert (slot, box_slot) == (None, 2) and box_layout(A)[2] == "New"
    print("stable box slots ok")

    # ---- the box command shows stored slot numbers; infobox / swap use them
    with db() as c:
        c.execute("DELETE FROM pokedex WHERE user_id = ? AND box_slot = 4", (A,))
    ctx = Ctx(A); await call("box", ctx)
    text = "\n".join(str(f.value) for _, kw in ctx.sent for f in (kw.get("embed").fields if kw.get("embed") else [])) + \
           "\n".join(str(kw.get("embed").description) for _, kw in ctx.sent if kw.get("embed"))
    assert "Box Slot #5" in text and "Box Slot #4" not in text and "A11" in text, text
    # swap party 1 with box 5: the party mon takes over box slot 5, nothing else moves
    ctx = Ctx(A); await call("swap", ctx, party_slot=1, box_slot=5)
    assert party_layout(A)[1] == "A11" and box_layout(A)[5] == "A1" and box_layout(A)[3] == "A9", (party_layout(A), box_layout(A))
    # deposit party 2 -> lowest free box slot (4), party closes up
    ctx = Ctx(A); await call("deposit", ctx, party_slot=2)
    assert box_layout(A)[4] == "A2" and party_layout(A) == {1: "A11", 2: "A3", 3: "A4", 4: "A5", 5: "A6"}, (party_layout(A), box_layout(A))
    # withdraw box 3 -> first free party slot (6); slot 3 stays empty
    ctx = Ctx(A); await call("withdraw", ctx, box_slot=3)
    assert party_layout(A)[6] == "A9" and 3 not in box_layout(A) and box_layout(A)[5] == "A1"
    # reorder two party slots
    ctx = Ctx(A); await call("reorder", ctx, slot_a=1, slot_b=6)
    assert party_layout(A)[1] == "A9" and party_layout(A)[6] == "A11"
    print("box / swap / deposit / withdraw / reorder ok")

    # ---- other trainers are never touched
    assert party_layout(B) == {1: "B1", 2: "B2", 3: "B3"} and box_layout(B) == {}
    with db() as c:
        c.execute("UPDATE pokedex SET level = 50 WHERE user_id = ? AND id = 1", (A,))
        assert c.execute("SELECT level FROM pokedex WHERE user_id = ? AND id = 1", (B,)).fetchone()["level"] == 5

    # ---- the constraints refuse impossible layouts
    for bad in ("INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, slot, box_slot) VALUES (1001, 900, 1, 'x', 1, NULL)",
                "INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, slot, box_slot) VALUES (1001, 901, 1, 'x', NULL, NULL)",
                "INSERT INTO pokedex (user_id, id, pokemon_id, pokemon_name, slot, box_slot) VALUES (1001, 902, 1, 'x', 1, 7)"):
        try:
            with db() as c:
                c.execute(bad)
        except sqlite3.IntegrityError:
            continue
        raise AssertionError("constraint missing: " + bad)
    print("constraints ok")

    # ---- trading: fresh ids in the new group, the other mon's place is taken over
    from pokebot.trading import TradeView
    view = TradeView.__new__(TradeView)
    # A trades its party slot 2 (A3); B trades B3 (party slot 3)... then a box one
    with db() as c:
        ra = c.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot = 2", (A,)).fetchone()["id"]
        rb = c.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot = 3", (B,)).fetchone()["id"]
        next_b = c.execute("SELECT next_poke_id FROM trainers WHERE user_id = ?", (B,)).fetchone()["next_poke_id"]
        c.execute("UPDATE pokedex SET held_item = 'leftovers' WHERE user_id = ? AND id = ?", (A, ra))
    view.session = Obj(starter_id=A, partner_id=B, offers={A: {"db_id": ra, "name": "A3"}, B: {"db_id": rb, "name": "B3"}})
    ok, msg = view.execute(); assert ok, msg
    from pokebot.items import get_inventory
    with db() as c:                                                 # the held item stayed with A, in the bag
        assert c.execute("SELECT held_item FROM pokedex WHERE user_id = ? AND pokemon_name = 'A3'", (B,)).fetchone()[0] is None
    assert get_inventory(A).get("leftovers") == 1 and not get_inventory(B).get("leftovers")
    assert party_layout(A)[2] == "B3" and party_layout(B)[3] == "A3", (party_layout(A), party_layout(B))
    with db() as c:
        new_id = c.execute("SELECT id FROM pokedex WHERE user_id = ? AND pokemon_name = 'A3'", (B,)).fetchone()["id"]
    assert new_id == next_b, (new_id, next_b)                       # next id of B's own group
    ok, msg = view.execute(); assert not ok                         # the old ids no longer exist: no double trade
    # trade a boxed mon for a party mon
    with db() as c:
        ra = c.execute("SELECT id FROM pokedex WHERE user_id = ? AND box_slot = 5", (A,)).fetchone()["id"]
        rb = c.execute("SELECT id FROM pokedex WHERE user_id = ? AND slot = 1", (B,)).fetchone()["id"]
    view.session = Obj(starter_id=A, partner_id=B, offers={A: {"db_id": ra, "name": "A1"}, B: {"db_id": rb, "name": "B1"}})
    ok, msg = view.execute(); assert ok, msg
    assert box_layout(A)[5] == "B1" and party_layout(B)[1] == "A1", (box_layout(A), party_layout(B))
    print("trade ok")

    # ---- routes: a type name is exactly that type
    from pokebot.wild import find_route
    for word, types in (("fairy", ["Fairy"]), ("psychic", ["Psychic"]), ("ghost", ["Ghost"]), ("grass", ["Grass"]),
                        ("rock", ["Rock"]), ("ground", ["Ground"]), ("hada", ["Fairy"]), ("psiquico", ["Psychic"]),
                        ("fantasma", ["Ghost"]), ("planta", ["Grass"]), ("bicho", ["Bug"]), ("flying", ["Flying"]),
                        ("dark", ["Dark"]), ("normal", ["Normal"]), ("fire", ["Fire"]), ("fuego", ["Fire"]),
                        ("water", ["Water"]), ("agua", ["Water"]), ("dragon", ["Dragon"]), ("Dragón", ["Dragon"])):
        assert find_route(word)["types"] == types, (word, find_route(word))
    for gone in ("ruins", "ruinas", "meadow", "lake", "volcano", "lago"):   # no named routes, no two-type routes
        assert find_route(gone) is None, gone
    assert find_route("nonsense") is None and find_route(None)["key"] == "wild-area"
    assert all(find_route(w)["key"] == "wild-area" and find_route(w)["types"] is None for w in ("all", "Todos", "wild-area"))
    from pokebot.config import ROUTES
    assert list(ROUTES) == ["wild-area"]
    from pokebot.locales.aliases_es import TYPE_NAMES_ES
    for english, spanish in TYPE_NAMES_ES.items():          # every name the hints show works when typed
        assert find_route(spanish)["types"] == [english] and find_route(english.lower())["types"] == [english], spanish
    from pokebot.i18n import tr
    assert tr(find_route("hada")["name"], "es") == "Sendero Hada" and tr("Psychic Trail", "es") == "Sendero Psíquico"
    from pokebot.config import RARITY_WEIGHTS
    total = sum(RARITY_WEIGHTS.values())
    assert 0.10 <= RARITY_WEIGHTS["very_rare"] / total <= 0.15 and RARITY_WEIGHTS["legendary"] / total <= 0.01
    # regions (National Dex ranges, every species in exactly one) and egg-group routes (prefixed: "water" stays the type)
    from pokebot import wild as W
    kanto = find_route("kanto"); assert kanto == find_route("region-kanto") and kanto["dex"] == (1, 151)
    assert tr(kanto["name"], "es") == "Región de Kanto"
    covered = [i for _k, _n, lo, hi in W.REGION_ROUTES for i in range(lo, hi + 1)]
    assert covered == list(range(1, 1026))
    assert await W.route_pool(find_route("paldea")) == list(range(906, 1026))
    assert find_route("water")["types"] == ["Water"] and find_route("egg-water-1")["egg_groups"] == ("water1",)
    assert sorted(g for _k, gs in W.EGG_ROUTES for g in gs) == sorted(("monster", "water1", "bug", "flying", "ground", "fairy",
        "plant", "humanshape", "water3", "mineral", "indeterminate", "water2", "dragon"))   # all but Undiscovered and Ditto, once
    assert len(W.EGG_ROUTES) == 13 and all(len(gs) == 1 for _k, gs in W.EGG_ROUTES)
    assert find_route("egg-water-2")["name"] == "Water 2 Egg Group" and find_route("egg-field")["name"] == "Field Egg Group"
    assert tr(find_route("egg-human-like")["name"], "es") == "Grupo Huevo Humanoide"
    assert find_route("egg-ditto") is None and W.egg_route_label(find_route("egg-amorphous")["egg_groups"]) == "Amorphous"
    assert find_route("egg-human-amorphous")["key"] == "egg-human-like" and find_route("egg-water")["key"] == "egg-water-1"
    assert find_route("egg-grass-mineral-ditto")["key"] == "egg-grass" and find_route("egg-water-flying-amorphous")["key"] == "egg-water-3"
    assert not any("no-eggs" in gs for _k, gs in W.EGG_ROUTES)
    assert find_route("egg-undiscovered") is None
    eggs_fake = {"bug": [1, 2, 10, 11]}
    async def fake_pool(g): return eggs_fake.get(g, [])
    real, W.egg_group_pool = W.egg_group_pool, fake_pool
    from pokebot.config import ALL_LEGENDARY_MYTHICAL_SET as _LEGS
    _bug = await W.route_pool(find_route("egg-bug"))      # the group, Ditto, and every legend as a surprise
    assert {1, 2, 10, 11, 132, 150, 793, 1009} <= set(_bug) and set(_bug) - {1, 2, 10, 11, 132} <= _LEGS, _bug
    try:
        await W.route_pool(find_route("egg-field")); raise AssertionError("an egg group that didn't load must not widen the pool")
    except RuntimeError:
        pass
    W.egg_group_pool = real
    print("routes + rarity ok")


asyncio.run(main())


print("STORAGE TESTS PASSED")
