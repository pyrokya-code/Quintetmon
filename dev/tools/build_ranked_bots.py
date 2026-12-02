"""Builds pokebot/data/ranked_bot_teams.json: the teams ranked bots play, from Smogon's sample teams
(github.com/pkmn/smogon, data/teams/<format>.json), as Showdown team exports.

    python dev/tools/build_ranked_bots.py gen9nationaldexubers.json gen9anythinggoes.json gen9championsou.json \
        gen9ubers.json gen9nationaldex.json gen9nationaldexuu.json

Each file's format is read from its name. A team the bot can't build (a form or move it doesn't know) is skipped when
the bot picks one (ranked_bots.py), so nothing here needs to be perfect.
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "pokebot" / "data" / "ranked_bot_teams.json"
LABELS = {"gen9nationaldexubers": "National Dex Ubers", "gen9anythinggoes": "Anything Goes",
          "gen9nationaldexag": "National Dex AG", "gen9championsou": "Champions OU", "gen9ubers": "Ubers",
          "gen9nationaldex": "National Dex OU", "gen9nationaldexuu": "National Dex UU",
          "gen9nationaldexmonotype": "National Dex Monotype"}
# (no Monotype teams: each bot plays standard formats; the teams sort themselves out by rating, playing each other)
# each team is one bot trainer with its own username, styled like a player's (made up from a first name; matches
# still say it's a bot and show a robot next to it)
NAMES = """Valentina Mateo Lucía Thiago Camila Benjamín Martina Joaquín Sofía Lautaro Emma Bautista Julieta Felipe
Catalina Tomás Renata Santino Olivia Ignacio Mía Facundo Abril Gael Bianca Nicolás Delfina Agustín Pilar Ramiro Zoe
Bruno Alma Franco Jazmín Lisandro Malena Dante Ámbar Ezequiel Luna Iván Ariana Gonzalo Paz Simón Lola Elías Kiara
Maximiliano Bianca Ciro Morena Lorenzo Aitana Rafael Vera Gaspar Nina Leandro Clara Matías Ema Tobías Juana Marcos
Antonia Enzo Florencia Hugo Milagros Axel Celeste Damián Guadalupe Esteban Ludmila Fabián Romina Germán Selene Hernán
Tamara Iker Uma Julián Violeta Kevin Xiomara León Yanina Marco Zaira Nahuel Brisa Octavio Carla Pablo Dana Quimey Eva
Rodrigo Fiona Sebastián Gala Teo Helena Ulises Inés Valentín Jimena Walter Kenia Xavier Lara Yamil Mara Zacarías Noelia
Alan Oriana Bastián Priscila Cristian Rocío Darío Sabrina""".split()

STAT = {"hp": "HP", "atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe"}


def export(mon):
    lines = [mon["species"] + (f" @ {mon['item']}" if mon.get("item") else "")]
    if mon.get("ability"):
        lines.append(f"Ability: {mon['ability']}")
    if mon.get("teraType"):
        lines.append(f"Tera Type: {mon['teraType']}")
    if mon.get("evs"):
        lines.append("EVs: " + " / ".join(f"{v} {STAT[k]}" for k, v in mon["evs"].items() if v))
    if mon.get("nature"):
        lines.append(f"{mon['nature']} Nature")
    if mon.get("ivs"):
        lines.append("IVs: " + " / ".join(f"{v} {STAT[k]}" for k, v in mon["ivs"].items()))
    lines += [f"- {m}" for m in mon.get("moves", [])]
    return "\n".join(lines)


def main(paths):
    teams = []
    for path in paths:
        fmt = Path(path).stem
        for t in json.loads(Path(path).read_text()):
            if len(t.get("data", [])) != 6:
                continue
            teams.append({"format": LABELS.get(fmt, fmt), "name": t.get("name") or "Sample team",
                          "team": "\n\n".join(export(m) for m in t["data"])})
    import random
    import unicodedata
    rng = random.Random(7)                              # the same usernames every build
    plain = lambda n: "".join(c for c in unicodedata.normalize("NFKD", n) if not unicodedata.combining(c))
    styles = (lambda n: n.lower() + "_gg", lambda n: n + str(rng.choice([k for k in range(1, 100) if k != 69])), lambda n: "xX" + n + "Xx",
              lambda n: n.lower()[:5] + "." + rng.choice(("exe", "ttv", "ok", "mon", "dex")), lambda n: "Not" + n,
              lambda n: n + rng.choice(("RZ", "TV", "Pkmn", "Smash", "VGC")), lambda n: n.lower() + rng.choice(("7", "10", "22", "2k9")),
              lambda n: "the_" + n.lower(), lambda n: n[:4].upper() + "_" + str(rng.choice([k for k in range(10, 1000) if k not in (69, 420, 666)])), lambda n: n.lower() + "lol")
    names, used = list(dict.fromkeys(NAMES)), set()
    for i, t in enumerate(teams):
        base = plain(names[i % len(names)])
        while True:
            tag = rng.choice(styles)(base)
            if tag not in used:
                used.add(tag)
                break
        t["bot"] = tag
    sprites = [l.strip() for l in (OUT.parents[1] / "trainer_sprites.txt").read_text().splitlines() if l.strip()]
    for t, sprite in zip(teams, rng.sample(sprites, len(teams))):
        t["avatar"] = sprite                            # a random trainer sprite each, like a player's choice
    OUT.write_text(json.dumps({"source": "Smogon sample teams (github.com/pkmn/smogon)", "teams": teams},
                              ensure_ascii=False, indent=1))
    print(f"{len(teams)} teams -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
