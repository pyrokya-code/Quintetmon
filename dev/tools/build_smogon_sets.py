"""Builds pokebot/data/smogon_sets.json: what each Pokemon usually carries on Smogon's ladder (smogon.com/stats, the
chaos files of one month), so the AI can guess the parts of a player's Pokemon it hasn't seen yet (planner.ai_view).

    python dev/tools/build_smogon_sets.py <month> <dir with the downloaded files>
    (files: <format>.json from stats/<month>/chaos/<format>-1500.json, or -0.json where there is no 1500 cut)

For every Pokemon seen at least MIN_COUNT times (weighted) across FORMATS:
    moves       its most used moves, slugs as the game names them, share of sets (0..1)
    abilities   its abilities by share (Showdown ids: letters and digits only)
    items       its most held items by share (Showdown ids; "nothing" left out)
The formats are summed by their weighted counts. Names are slugs (the game's species names).
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "pokebot" / "data" / "smogon_sets.json"
FORMATS = ("gen9ou", "gen9ubers", "gen9uu", "gen9ru", "gen9nu", "gen9pu", "gen9zu", "gen9lc", "gen9nationaldex",
           "gen9nationaldexubers", "gen9nationaldexuu", "gen9nationaldexmonotype", "gen9monotype", "gen9anythinggoes",
           "gen9championsou", "gen9championsuu", "gen9championsnationaldex")
MIN_COUNT = 30
TOP_MOVES, TOP_ABILITIES, TOP_ITEMS = 10, 3, 4
MIN_SHARE = 0.03


def slug(name):
    text = unicodedata.normalize("NFKD", str(name).strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9-]", "", text.replace(" ", "-").replace(".", "").replace("'", "").replace(":", ""))


def top(counts, n, scale):
    out = sorted(((k, v / scale) for k, v in counts.items() if k and k != "nothing"), key=lambda x: -x[1])
    return {k: round(v, 3) for k, v in out[:n] if v >= MIN_SHARE}


def main(month, folder):
    folder = Path(folder)
    dex = json.loads((ROOT / "pokebot" / "data" / "dexinfo.json").read_text())
    move_slug = {m["id"]: slug(m["name"]) for m in dex["moves"]}
    merged = {}
    for fmt in FORMATS:
        path = folder / f"{fmt}.json"
        if not path.exists():
            print(f"(no {path.name})")
            continue
        for name, d in json.loads(path.read_text())["data"].items():
            e = merged.setdefault(slug(name), {"moves": {}, "abilities": {}, "items": {}})
            for field, key in (("moves", "Moves"), ("abilities", "Abilities"), ("items", "Items")):
                for k, v in (d.get(key) or {}).items():
                    if field == "moves":
                        k = move_slug.get(k)
                    if k:
                        e[field][k] = e[field].get(k, 0.0) + v
    species = {}
    for s, e in merged.items():
        count = sum(e["abilities"].values())
        if count < MIN_COUNT:
            continue
        species[s] = {"moves": top(e["moves"], TOP_MOVES, count),
                      "abilities": top(e["abilities"], TOP_ABILITIES, count),
                      "items": top(e["items"], TOP_ITEMS, sum(e["items"].values()) or 1)}
    OUT.write_text(json.dumps({"source": f"smogon.com/stats/{month}, {', '.join(FORMATS)}", "species": species},
                              ensure_ascii=False, separators=(",", ":")))
    print(f"{len(species)} Pokemon -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
