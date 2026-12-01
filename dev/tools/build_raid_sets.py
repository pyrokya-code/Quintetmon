"""Builds pokebot/data/raid_sets.json: a competitive set for every species of the raids' legendary pool (legendary,
mythical, paradox and Ultra Beast Pokemon: config.ALL_LEGENDARY_MYTHICAL_IDS), used by the 5th floor of a raid.

    python dev/tools/build_raid_sets.py <gen9 sets.json> <moves.json> <learnsets.json> <pokedex.json>

Sources: Smogon's Gen 9 sets (github.com/pkmn/smogon, data/sets/gen9.json) and Pokemon Showdown's data (MIT):
play.pokemonshowdown.com/data/{moves,learnsets,pokedex}.json.

Each species gets the first usable Smogon set, doubles formats first (they are built around spread moves), then the
singles tiers. In a set:
  - moves that make no sense for a raid boss go: healing and draining (Recover, Roost, Giga Drain, Leech Seed...),
    Protect and its kind, ally support, switching, hazards, moves that cost a share of its HP (its HP is the raid pool),
    item moves (raid bosses hold nothing) and moves that fail against raids; a slash option, another set's move or
    the best attack it learns takes the place;
  - a single-target attack becomes a spread attack of the same type and category when the species learns one that
    keeps at least SPREAD_KEEP of its power (accuracy counted): Flamethrower -> Heat Wave, Stone Edge -> Rock Slide;
    priority moves and attacks with a special rule stay;
  - the set's nature and EVs; IVs are all 31 and there is no item (raids.py).
Species with no Smogon set get one built here: STAB and coverage attacks of their better attacking stat (spread
ones when they keep the power), a setup move when they learn one, a nature and EVs for that stat and their speed.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "pokebot"
OUT = ROOT / "data" / "raid_sets.json"


def legendary_pool():
    """The dex numbers in config.ALL_LEGENDARY_MYTHICAL_IDS (read from the file: no bot imports needed)."""
    text = (ROOT / "config.py").read_text(encoding="utf-8")
    block = text[text.index("ALL_LEGENDARY_MYTHICAL_IDS = ["):]
    block = block[:block.index("]")]
    return {int(n) for n in re.findall(r"\b\d+\b", re.sub(r"#.*", "", block))}
SPREAD_KEEP = 0.75
NO_BABIES = {772, 789, 790, 803, 808, 891}      # raids.RAID_NO_BABIES: Type: Null, Cosmog, Cosmoem, Poipole, Meltan, Kubfu

FORMATS = ("vgc2025", "vgc2024", "vgc2023", "doublesou", "nationaldexdoubles",
           "ubers", "ou", "uu", "ru", "nu", "pu", "zu", "nationaldexubers", "nationaldex", "nationaldexuu",
           "nationaldexru", "ubersuu", "battlestadiumsingles", "1v1", "monotype", "nationaldexmonotype",
           "anythinggoes", "nfe", "lc")

# moves a raid boss never uses (besides every move with Showdown's "heal" flag or a "drain")
BANNED = {
    "protect", "detect", "spikyshield", "kingsshield", "banefulbunker", "silktrap", "burningbulwark", "obstruct",
    "maxguard", "endure", "wideguard", "quickguard", "craftyshield", "matblock",
    "helpinghand", "followme", "ragepowder", "allyswitch", "coaching", "decorate", "aromaticmist", "spotlight",
    "afteryou", "instruct", "quash", "holdhands", "lifedew", "junglehealing", "lunarblessing", "pollenpuff",
    "partingshot", "teleport", "batonpass", "shedtail", "chillyreception", "roar", "whirlwind",
    "stealthrock", "spikes", "toxicspikes", "stickyweb", "defog", "courtchange", "tidyup",
    "substitute", "bellydrum", "filletaway", "clangoroussoul", "mindblown", "steelbeam", "chloroblast",
    "explosion", "selfdestruct", "mistyexplosion", "memento", "finalgambit", "healingwish", "lunardance",
    "perishsong", "destinybond", "painsplit", "powersplit", "guardsplit", "superfang", "ruination",
    "naturesmadness", "endeavor", "fissure", "horndrill", "guillotine", "sheercold",
    "trick", "switcheroo", "bestow", "fling", "naturalgift", "recycle", "belch", "stuffcheeks", "teatime",
    "rest", "sleeptalk", "snore", "wish", "leechseed", "ingrain", "aquaring", "strengthsap",
    "fakeout", "firstimpression", "lastresort", "spitup", "stockpile", "swallow", "counter", "mirrorcoat",
    "metalburst", "comeuppance", "bide", "dreameater", "synchronoise", "focuspunch", "skyattack", "solarbeam",
    "solarblade", "meteorbeam", "electroshot", "hyperbeam", "gigaimpact", "blastburn", "frenzyplant",
    "hydrocannon", "rockwrecker", "roaroftime", "prismaticlaser", "eternabeam", "burnup", "doubleshock",
    "present", "magnitude", "beatup", "round", "echoedvoice", "furycutter", "trumpcard", "retaliate",
    "rollout", "iceball", "uproar", "hiddenpower", "return", "frustration", "camouflage", "transform",
    "imprison", "allyswitch", "snatch", "magiccoat", "celebrate", "splash", "happyhour", "struggle",
    "terablast", "revivalblessing", "shoreup", "curse", "steelroller", "aurawheel", "dreameater",
}
# single-target attacks that keep their own rule (priority ones stay as they are too)
KEEP = {"bodypress", "foulplay", "acrobatics", "knockoff", "uturn", "voltswitch", "flipturn", "suckerpunch",
        "thunderclap", "pursuit", "facade", "weatherball", "ragingbull", "ivycudgel", "terastarstorm",
        "photongeyser", "lightthatburnsthesky", "collisioncourse", "electrodrift", "psyblade", "hydrosteam",
        "expandingforce", "risingvoltage", "grassyglide", "mistyexplosion", "poltergeist", "lashout",
        "tripleaxel", "populationbomb", "ragefist", "lastrespects", "saltcure", "makeitrain", "spinout",
        "stoneaxe", "ceaselessedge", "rapidspin", "mortalspin", "dragondarts", "glaiverush", "bloodmoon"}
SETUP = ("swordsdance", "dragondance", "nastyplot", "quiverdance", "calmmind", "bulkup", "shellsmash", "coil",
         "shiftgear", "victorydance", "tailglow", "geomancy", "agility", "rockpolish", "workup", "growth",
         "honeclaws", "torchsong")
SPREAD = ("allAdjacentFoes", "allAdjacent")
BAD_NONSTANDARD = {"Gigantamax", "Max", "CAP", "LGPE", "Custom", "Future", "Unobtainable"}
STAT_KEYS = {"hp": "hp", "atk": "attack", "def": "defense", "spa": "special-attack", "spd": "special-defense",
             "spe": "speed"}


def tid(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def slug(name):
    text = unicodedata.normalize("NFKD", str(name).strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.replace(" ", "-").replace(".", "").replace("'", "").replace(":", "")


class Data:
    def __init__(self, moves, learnsets, dex):
        self.moves, self.learnsets, self.dex = moves, learnsets, dex

    def learns(self, key):
        """Every move the species (or an earlier stage, or its base form) learns."""
        out, cur, seen = set(), key, set()
        while cur and cur not in seen:
            seen.add(cur)
            entry = self.learnsets.get(cur, {}).get("learnset")
            if entry is None:
                base = self.dex.get(cur, {}).get("changesFrom") or self.dex.get(cur, {}).get("baseSpecies")
                entry = self.learnsets.get(tid(base), {}).get("learnset") if base else None
            out |= set(entry or {})
            cur = tid(self.dex.get(cur, {}).get("prevo") or "") or None
        return out

    def ok(self, mid):
        m = self.moves.get(mid)
        if not m or mid in BANNED or m.get("isZ") or m.get("isMax") or m.get("isNonstandard") in BAD_NONSTANDARD:
            return False
        if m.get("flags", {}).get("heal") or m.get("drain") or m.get("selfdestruct") or m.get("ohko"):
            return False
        if m.get("flags", {}).get("charge") or m.get("flags", {}).get("recharge"):
            return False
        return True

    def attack(self, mid):
        m = self.moves.get(mid) or {}
        return m.get("category") in ("Physical", "Special") and (m.get("basePower") or 0) > 0

    def power(self, mid):
        """Expected power per target: base power x hits x accuracy."""
        m = self.moves[mid]
        bp = m.get("basePower") or 0
        hits = m.get("multihit")
        if isinstance(hits, list):
            bp *= 3.1 if hits == [2, 5] else sum(hits) / 2
        elif isinstance(hits, int):
            bp *= hits
        acc = m.get("accuracy")
        return bp * (acc / 100 if isinstance(acc, int) else 1)

    def spread_for(self, mid, known, have):
        """A spread attack of the same type and category for this single-target attack, or None."""
        m = self.moves[mid]
        if m.get("target") in SPREAD or m.get("priority", 0) or mid in KEEP or m.get("multihit") and mid == "scaleshot":
            return None
        best = None
        for cand in known:
            c = self.moves.get(cand)
            if (not c or cand in have or not self.ok(cand) or c.get("target") not in SPREAD
                    or c.get("type") != m.get("type") or c.get("category") != m.get("category")
                    or not c.get("basePower") or c.get("priority", 0)):
                continue
            if self.power(cand) >= SPREAD_KEEP * self.power(mid) and (best is None or self.power(cand) > self.power(best)):
                best = cand
        return best


def first_option(slot, data, known, have):
    for name in (slot if isinstance(slot, list) else [slot]):
        mid = tid(name)
        if mid in known and data.ok(mid) and mid not in have:
            return mid
    return None


def best_attacks(data, key, known, category, have, count):
    """The best attacks it learns of one category: STAB first, then coverage of new types, spread ones favoured."""
    types = data.dex[key]["types"]
    scored = []
    for mid in known:
        m = data.moves.get(mid)
        if not m or mid in have or not data.ok(mid) or not data.attack(mid) or m["category"] != category:
            continue
        if m.get("priority", 0) > 0 or mid in KEEP and mid not in ("knockoff", "uturn", "voltswitch", "flipturn"):
            continue
        acc = m.get("accuracy")
        if isinstance(acc, int) and acc < 75:
            continue
        score = data.power(mid) * (1.5 if m["type"] in types else 1) * (1.15 if m.get("target") in SPREAD else 1)
        if m.get("self", {}).get("boosts") and any(v < 0 for v in m["self"]["boosts"].values()):
            score *= 0.9
        if m.get("recoil"):
            score *= 0.95
        scored.append((score, mid))
    scored.sort(reverse=True)
    out, seen_types = [], {data.moves[m]["type"] for m in have if m in data.moves and data.attack(m)}
    for score, mid in scored:
        t = data.moves[mid]["type"]
        if t in seen_types:
            continue
        out.append(mid)
        seen_types.add(t)
        if len(out) == count:
            break
    return out


def finish(data, key, known, moves, category):
    """Converts single-target attacks to spread ones and fills the set to four moves (two attacks at least)."""
    have = []
    for mid in moves:
        if data.attack(mid):
            spread_types = {data.moves[m]["type"] for m in set(have) | set(moves)
                            if data.attack(m) and data.moves[m].get("target") in SPREAD}
            if data.moves[mid]["type"] not in spread_types:
                mid = data.spread_for(mid, known, set(have) | set(moves)) or mid
        if mid not in have:
            have.append(mid)
    attacks = [m for m in have if data.attack(m)]
    if len(attacks) < 2 or len(have) < 4:
        need = max(4 - len(have), 2 - len(attacks))
        extra = best_attacks(data, key, known, category, set(have), need)
        if len(extra) < need:
            other = "Special" if category == "Physical" else "Physical"
            extra += best_attacks(data, key, known, other, set(have) | set(extra), need - len(extra))
        while len(have) + len(extra) > 4:
            drop = next((m for m in reversed(have) if not data.attack(m)), None)
            if drop is None:
                break
            have.remove(drop)
        have += extra
    return have[:4]


def main_category(data, key, moves):
    phys = sum(1 for m in moves if data.attack(m) and data.moves[m]["category"] == "Physical")
    spec = sum(1 for m in moves if data.attack(m) and data.moves[m]["category"] == "Special")
    if phys != spec:
        return "Physical" if phys > spec else "Special"
    st = data.dex[key]["baseStats"]
    return "Physical" if st["atk"] > st["spa"] else "Special"


def from_smogon(data, key, known, sets):
    """The first Smogon set (FORMATS order) that keeps at least 3 attacks, else the one that keeps the most."""
    best = None
    for fmt in FORMATS:
        for name, s in (sets.get(fmt) or {}).items():
            moves, have = [], set()
            for slot in s.get("moves", []):
                mid = first_option(slot, data, known, have)
                if mid:
                    moves.append(mid)
                    have.add(mid)
            attacks = sum(1 for m in moves if data.attack(m))
            if not attacks:
                continue
            rank = (attacks >= 3, attacks >= 2 and len(moves) >= 3, attacks, len(moves))
            if best is None or rank > best[0]:
                best = (rank, fmt, name, s, moves)
            if rank[0]:
                break
        if best and best[0][0]:                       # a boss wants attacks: the first set with 3 of them
            break
    if best is None:
        return None
    _, fmt, name, s, moves = best
    # the moves this set dropped are filled from the species' other sets' attacks before anything else
    for other_fmt in FORMATS:
        for other in (sets.get(other_fmt) or {}).values():
            for slot in other.get("moves", []):
                if len(moves) >= 4:
                    break
                mid = first_option(slot, data, known, set(moves))
                if mid and data.attack(mid):
                    moves.append(mid)
    category = main_category(data, key, moves)
    moves = finish(data, key, known, moves, category)
    ability = s.get("ability")
    ability = ability[0] if isinstance(ability, list) else ability
    if tid(ability or "") not in {tid(a) for a in data.dex[key]["abilities"].values()}:
        ability = data.dex[key]["abilities"].get("0")          # (a Mega's ability in a National Dex set)
    nature = s.get("nature")
    nature = nature[0] if isinstance(nature, list) else nature
    evs = s.get("evs")
    evs = evs[0] if isinstance(evs, list) else (evs or {})
    return {"moves": moves, "ability": ability, "nature": nature or ("Adamant" if category == "Physical" else "Modest"),
            "evs": evs, "from": f"{fmt}: {name}"}


def generated(data, key, known):
    st = data.dex[key]["baseStats"]
    category = "Physical" if st["atk"] > st["spa"] else "Special"
    fast = st["spe"] >= 80
    moves = best_attacks(data, key, known, category, set(), 3)
    setup = next((s for s in SETUP if s in known and data.ok(s)), None)
    moves += [setup] if setup else best_attacks(data, key, known, category, set(moves), 1)
    moves = finish(data, key, known, moves, category)
    stat = "atk" if category == "Physical" else "spa"
    nature = {("Physical", True): "Jolly", ("Physical", False): "Adamant",
              ("Special", True): "Timid", ("Special", False): "Modest"}[(category, fast)]
    evs = {stat: 252, ("spe" if fast else "hp"): 252, ("hp" if fast else "spd"): 4}
    ability = data.dex[key]["abilities"].get("0")
    return {"moves": moves, "ability": ability, "nature": nature, "evs": evs, "from": "generated"}


def main(sets_path, moves_path, learnsets_path, dex_path):
    smogon = json.loads(Path(sets_path).read_text())
    data = Data(json.loads(Path(moves_path).read_text()), json.loads(Path(learnsets_path).read_text()),
                json.loads(Path(dex_path).read_text()))
    by_name = {tid(k): v for k, v in smogon.items()}
    out, pool = {}, legendary_pool()
    for key, entry in data.dex.items():
        num = entry.get("num", 0)
        if num not in pool or num in NO_BABIES or entry.get("evos") or entry.get("forme") or entry.get("baseSpecies") or str(num) in out:
            continue                      # (evos: no baby legendaries in raids, raids.RAID_NO_BABIES)
        known = data.learns(key)
        s = from_smogon(data, key, known, by_name.get(key, {})) if key in by_name else None
        s = s or generated(data, key, known)
        if not any(data.attack(m) for m in s["moves"]):
            continue                      # (Ditto, Wobbuffet...: the game's own moves for it)
        s["moves"] = [slug(data.moves[m]["name"]) for m in s["moves"]]
        s["evs"] = {STAT_KEYS[k]: int(v) for k, v in (s.get("evs") or {}).items() if k in STAT_KEYS}
        out[str(num)] = {"species": entry["name"], **s}
    OUT.write_text(json.dumps({"source": "Smogon sets (pkmn/smogon) + Pokemon Showdown data (MIT)", "sets": out},
                              ensure_ascii=False, separators=(",", ":")))
    smog = sum(1 for v in out.values() if v["from"] != "generated")
    print(f"{len(out)} species, {smog} from Smogon sets -> {OUT}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
