"""Builds pokebot/data/learners.json for the Info tab: which Pokemon can learn each move and which can have each
ability, from Pokemon Showdown's data (MIT): data/learnsets.json and data/pokedex.json.

    python dev/tools/build_learners.py <learnsets.json> <pokedex.json>

A move counts when the species or one of its earlier stages learns it in any generation (forms without their own
learnset use their base species'). Species are stored once ("species": [names]) and referred to by index."""
import json
import sys
from pathlib import Path

SKIP = {"CAP", "Custom", "LGPE", "Future"}


def main(learnsets_path, pokedex_path):
    learnsets = json.loads(Path(learnsets_path).read_text())
    dex = json.loads(Path(pokedex_path).read_text())
    keep = {k: v for k, v in dex.items() if v.get("num", 0) > 0 and v.get("isNonstandard") not in SKIP}
    names = sorted(keep, key=lambda k: (keep[k]["num"], k))
    index = {k: i for i, k in enumerate(names)}

    def own_moves(key):
        entry = learnsets.get(key, {}).get("learnset")
        if entry is None:
            base = dex.get(key, {}).get("changesFrom") or dex.get(key, {}).get("baseSpecies")
            base = base and base.lower().replace(" ", "").replace("-", "").replace(".", "").replace("'", "")
            entry = learnsets.get(base, {}).get("learnset") if base else None
        return set(entry or {})

    moves, abilities = {}, {}
    for key in names:
        known, cur, seen = set(), key, set()
        while cur and cur not in seen:                    # its own moves and its earlier stages'
            seen.add(cur)
            known |= own_moves(cur)
            prevo = dex.get(cur, {}).get("prevo")
            cur = prevo and prevo.lower().replace(" ", "").replace("-", "").replace(".", "").replace("'", "")
        for m in known:
            moves.setdefault(m, []).append(index[key])
        for slot, ab in keep[key].get("abilities", {}).items():
            aid = "".join(ch for ch in ab.lower() if ch.isalnum())
            abilities.setdefault(aid, []).append([index[key], 1 if slot == "H" else 0])
    out = Path(__file__).resolve().parents[2] / "pokebot" / "data" / "learners.json"
    out.write_text(json.dumps({"source": "Pokemon Showdown (MIT)", "species": [keep[k]["name"] for k in names],
                               "nums": [keep[k]["num"] for k in names],
                               "moves": moves, "abilities": abilities}, separators=(",", ":")), encoding="utf-8")
    print(len(names), "species,", len(moves), "moves,", len(abilities), "abilities ->", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
