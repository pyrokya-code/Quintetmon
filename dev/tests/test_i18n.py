import sys, re
import os as _os
_here = _os.path.dirname(_os.path.abspath(__file__)); sys.path.insert(0, _os.path.join(_here, "..", "stubs")); sys.path.insert(0, _os.path.join(_here, "..", ".."))
import os as _os; _here = _os.path.dirname(_os.path.abspath(__file__)); sys.path.insert(0, _os.path.join(_here, "..", "stubs")); sys.path.insert(0, _os.path.join(_here, "..", ".."))
import os; os.environ["POKEMON_DB"] = _os.path.join(__import__("tempfile").gettempdir(), "test_i18n.db")
from pokebot import i18n
from pokebot.locales.es_data import TEMPLATES
i18n.CATALOG.load()

bad = 0; checked = 0
for en, es in TEMPLATES.items():
    holes = sorted(set(int(h) for h in re.findall(r"\{(\d+)\}", en)))
    samples = {h: f"Zzq{h}" for h in holes}
    text = en
    for h, v in samples.items(): text = text.replace("{%d}" % h, v)
    expected = es
    for h, v in samples.items(): expected = expected.replace("{%d}" % h, v)
    got = i18n.tr(text, "es")
    checked += 1
    if got != expected:
        bad += 1
        if bad <= 25: print("MISMATCH\n  in :", repr(text), "\n  got:", repr(got), "\n  exp:", repr(expected))
print(f"{checked} templates checked, {bad} shadowed/mismatched")

# spot checks
samples = [
 "Pikachu used Thunderbolt for 13 DMG! (STAB)",
 "Pikachu used Thunderbolt for 13 DMG! It's super effective!",
 "Pikachu's Attack sharply rose!", "Zorua's Speed fell!",
 "Bought **3x Leftovers** for 6000 coins!",
 "- **Leftovers** x3", "Fire, Flying",
 "Your language is **English** (automatic). Change it with `!language en` or `!language es`; `!language auto` follows your Discord language.",
 "The **Exp. Share is ON**: the rest of your party gets half the EXP after every win (no EVs).",
 "The Exp. Share is currently **ON**. Change it with `!expshare on` or `!expshare off`.",
 "Hariyama fainted!\nPikachu gained 4 EXP!\nEVs gained: +3 HP",
 "Tower Master sent out Hariyama!",
 "Adamant Mint - 15000 coins",
 "Pikachu's nature changed from Timid to **Adamant** (+Atk / -SpA)!",
]
for s in samples: print(repr(s), "\n   ->", repr(i18n.tr(s, "es")))
