"""Builds pokebot/data/dexinfo.json, the move / ability list of the Activity's Info tab, from Pokemon Showdown's data
(MIT licensed): data/moves.ts (as JSON) and data/text/moves.ts + data/text/abilities.ts.

    python dev/tools/build_dexinfo.py <moves.json> <abilities.json> <text_moves.ts> <text_abilities.ts>
"""
import json
import re
import sys
from pathlib import Path

FLAGS = ("contact", "sound", "punch", "bite", "slicing", "bullet", "pulse", "wind", "powder", "dance", "heal")
SKIP = {"CAP", "LGPE", "Custom", "Future"}
RISING = {"tripleaxel": 20 + 40 + 60, "triplekick": 10 + 20 + 30}      # each hit stronger than the last


def texts(path):
    """{id: shortDesc (or desc)} of a Showdown data/text/*.ts file: the entry's own lines (two tabs deep)."""
    out, cur, short, long_ = {}, None, None, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r'^\t"?([a-z0-9]+)"?: \{$', line)
        if m:
            cur, short, long_ = m.group(1), None, None
            continue
        if cur and line == "\t},":
            out[cur] = short or long_ or ""
            cur = None
            continue
        m = re.match(r'^\t\t(shortDesc|desc): "(.*)",$', line)
        if cur and m:
            val = json.loads(f'"{m.group(2)}"')
            if m.group(1) == "shortDesc":
                short = val
            else:
                long_ = val
    return out


def main(moves_json, abilities_json, text_moves, text_abilities):
    mt, at = texts(text_moves), texts(text_abilities)
    moves = []
    for mid, m in json.loads(Path(moves_json).read_text()).items():
        if m.get("isNonstandard") in SKIP or m.get("isMax") or m.get("num", 0) <= 0 \
                or (mid.startswith("hiddenpower") and mid != "hiddenpower"):        # one Hidden Power, not 17
            continue
        hits = m.get("multihit")
        lo, hi = (hits if isinstance(hits, list) else [hits, hits]) if hits else (1, 1)
        power = m.get("basePower") or 0
        top = RISING.get(mid, power * hi)                                    # the most it can do in one use
        moves.append({
            "id": mid, "name": m["name"], "type": m["type"], "cat": m["category"].lower(),
            "power": m.get("basePower") or 0, "acc": None if m.get("accuracy") is True else m.get("accuracy"),
            "pp": m.get("pp"), "prio": m.get("priority", 0), "desc": mt.get(mid, ""),
            "flags": [f for f in FLAGS if (m.get("flags") or {}).get(f)], "z": bool(m.get("isZ")),
            "past": m.get("isNonstandard") == "Past", "hits": [lo, hi], "max_power": top,
        })
    abilities = []
    for aid, a in json.loads(Path(abilities_json).read_text()).items():
        if a.get("isNonstandard") in SKIP or a.get("num", 0) <= 0:
            continue
        abilities.append({"id": aid, "name": a["name"], "desc": at.get(aid, ""), "past": a.get("isNonstandard") == "Past"})
    moves.sort(key=lambda x: x["name"])
    abilities.sort(key=lambda x: x["name"])
    out = Path(__file__).resolve().parents[2] / "pokebot" / "data" / "dexinfo.json"
    out.write_text(json.dumps({"source": "Pokemon Showdown (MIT)", "moves": moves, "abilities": abilities},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(moves), "moves,", len(abilities), "abilities ->", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
