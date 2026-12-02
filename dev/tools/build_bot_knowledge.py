"""Builds pokebot/data/bot_knowledge.json: what the ranked bots know from Smogon's high ladder (smogon.com/stats, the
1760+ rating cut of one month), for the formats their teams come from.

    python dev/tools/build_bot_knowledge.py <month> <dir with the downloaded files>
    (files: <format>-chaos.json from stats/<month>/chaos/<format>-1760.json and <format>-leads.txt from
     stats/<month>/leads/<format>-1760.txt)

For every Pokemon used by at least MIN_USAGE of the teams there:
    usage      how common it is (share of teams)
    lead       how often it leads (share of leads)
    counters   the Pokemon that beat it in real games: Smogon's "Checks and Counters" (for each pair of Pokemon that met,
               how often this one was KOed or forced out), as a score p - 4 * std (Smogon's own ranking), the best ones
    moves      its most used moves (share), and teammates: its most common partners
The formats are merged, weighted by battles. Names are slugs (the bot's own species names).
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "pokebot" / "data" / "bot_knowledge.json"
FORMATS = ("gen9nationaldexubers", "gen9anythinggoes", "gen9championsou", "gen9ubers", "gen9nationaldex",
           "gen9nationaldexuu")
MIN_USAGE = 0.01
MIN_MEETINGS = 15
TOP_COUNTERS, TOP_MOVES, TOP_MATES = 14, 8, 8


def slug(name):
    text = unicodedata.normalize("NFKD", str(name).strip().lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9-]", "", text.replace(" ", "-").replace(".", "").replace("'", "").replace(":", ""))


def leads(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        m = re.match(r"\|\s*\d+\s*\|\s*(.+?)\s*\|\s*([\d.]+)%", line)
        if m:
            out[slug(m.group(1))] = float(m.group(2)) / 100
    return out


def main(month, folder):
    folder = Path(folder)
    merged = {}                                  # species -> sums weighted by battles
    for fmt in FORMATS:
        chaos = json.loads((folder / f"{fmt}-chaos.json").read_text())
        battles = chaos["info"]["number of battles"]
        lead = leads(folder / f"{fmt}-leads.txt")
        for name, d in chaos["data"].items():
            usage = d.get("usage", 0)
            if usage < MIN_USAGE:
                continue
            s = slug(name)
            e = merged.setdefault(s, {"w": 0.0, "usage": 0.0, "lead": 0.0, "counters": {}, "moves": {}, "mates": {}})
            w = battles * usage
            e["w"] += w
            e["usage"] += usage * battles
            e["lead"] += lead.get(s, 0.0) * battles
            raw_moves = d.get("Moves") or {}
            total = sum(raw_moves.values()) / 4 or 1
            for mv, c in raw_moves.items():
                if mv:
                    e["moves"][mv] = e["moves"].get(mv, 0.0) + w * c / total
            raw_mates = d.get("Teammates") or {}
            for mate, c in raw_mates.items():
                e["mates"][slug(mate)] = e["mates"].get(slug(mate), 0.0) + w * c
            for other, cc in (d.get("Checks and Counters") or {}).items():
                if isinstance(cc, dict):
                    n, p, sd = cc["n"], cc["p"], cc["d"]
                else:
                    n, p, sd = cc[0], cc[1], cc[2]
                if n < MIN_MEETINGS:
                    continue
                score = p - 4 * sd
                old = e["counters"].get(slug(other))
                e["counters"][slug(other)] = (old[0] + score * n, old[1] + n) if old else (score * n, n)
    battles_total = sum(json.loads((folder / f"{fmt}-chaos.json").read_text())["info"]["number of battles"]
                        for fmt in FORMATS)
    species = {}
    for s, e in merged.items():
        counters = {o: round(v / n, 3) for o, (v, n) in e["counters"].items() if v / n > 0.3}
        top = dict(sorted(counters.items(), key=lambda x: -x[1])[:TOP_COUNTERS])
        moves = sorted(e["moves"].items(), key=lambda x: -x[1])[:TOP_MOVES]
        mates = sorted(e["mates"].items(), key=lambda x: -x[1])[:TOP_MATES]
        species[s] = {"usage": round(e["usage"] / battles_total, 4), "lead": round(e["lead"] / battles_total, 4),
                      "counters": top,
                      "moves": {slug(m): round(v / e["w"], 3) for m, v in moves},
                      "teammates": [m for m, _ in mates]}
    OUT.write_text(json.dumps({"source": f"smogon.com/stats/{month} (1760+), {', '.join(FORMATS)}",
                               "species": species}, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(species)} Pokemon -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
