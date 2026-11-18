"""Pillow rendering: sprites, HUDs, badges, field effects and the animated battle scene."""

from __future__ import annotations

import io
import math
import os
import random
import threading

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFont
from PIL import ImageSequence

from pokebot.api import SPRITE_CACHE, LRUCache, get_session
from pokebot.config import FRAME_CACHE_SIZE
from pokebot.engine.ai import new_field
from pokebot.engine.core import wx
from pokebot.gamedata import FORM_BADGES, GENDER_FEMALE, GENDER_MALE, STAGE_KEYS, STAT_LABELS, WEATHER_NAMES
from pokebot.items import item_name


W, H = 800, 450


OPP_PLATFORM, PLAYER_PLATFORM = (480, 190, 720, 250), (80, 320, 380, 410)


OPP_ANCHOR, PLAYER_ANCHOR = (600, 230), (230, 368)


PLATFORMS = {"opp": OPP_PLATFORM, "player": PLAYER_PLATFORM}


MAX_GIF_FRAMES = 24


FX_FRAMES = 10               # frames used to animate effects when the sprites themselves are static


HUD_W = 360


ARENA_THEMES = [
    {"sky": ((100, 170, 235), (205, 235, 250)), "ground": (112, 186, 112), "platform": (92, 162, 92)},
    {"sky": ((235, 160, 100), (252, 222, 175)), "ground": (210, 150, 90), "platform": (182, 122, 62)},
    {"sky": ((60, 115, 190), (160, 200, 235)), "ground": (80, 130, 185), "platform": (62, 112, 152)},
    {"sky": ((95, 70, 140), (215, 155, 195)), "ground": (140, 100, 140), "platform": (110, 72, 112)},
]


TYPE_THEME = {"Water": 2, "Ice": 2, "Fire": 1, "Ground": 1, "Rock": 1, "Fighting": 1,
              "Ghost": 3, "Psychic": 3, "Dark": 3, "Poison": 3, "Fairy": 3}


TYPE_COLORS = {
    "Stellar": (64, 170, 220),
    "Normal": (168, 168, 120), "Fire": (240, 128, 48), "Water": (104, 144, 240), "Electric": (248, 208, 48),
    "Grass": (120, 200, 80), "Ice": (152, 216, 216), "Fighting": (192, 48, 40), "Poison": (160, 64, 160),
    "Ground": (224, 192, 104), "Flying": (168, 144, 240), "Psychic": (248, 88, 136), "Bug": (168, 184, 32),
    "Rock": (184, 160, 56), "Ghost": (112, 88, 152), "Dragon": (112, 56, 248), "Dark": (112, 88, 72),
    "Steel": (184, 184, 208), "Fairy": (238, 153, 172), "Typeless": (120, 120, 120),
}


STATUS_LABELS = {"par": "PAR", "brn": "BRN", "psn": "PSN", "tox": "TOX", "slp": "SLP", "frz": "FRZ"}


STATUS_COLORS = {"par": (214, 174, 24), "brn": (224, 86, 40), "psn": (164, 64, 184),
                 "tox": (120, 34, 152), "slp": (112, 124, 140), "frz": (70, 170, 224)}


STATUS_TINTS = {"brn": (255, 80, 20), "psn": (150, 60, 190), "tox": (110, 30, 150),
                "slp": (90, 110, 180), "frz": (130, 210, 255)}


FIELD_COLORS = {"rain": (70, 120, 220), "sun": (230, 160, 40), "sand": (190, 150, 70), "snow": (130, 190, 230),
                "electric": (230, 200, 40), "grassy": (80, 170, 80), "psychic": (220, 100, 180),
                "misty": (230, 170, 230), "trick-room": (150, 80, 220), "wind": (150, 200, 190), "gravity": (120, 90, 160)}


SCREEN_COLORS = {"reflect": (255, 170, 60), "light-screen": (255, 110, 200), "aurora-veil": (90, 230, 200)}


_FONTS, _BG = {}, {}
_FRAME_CACHE = LRUCache(FRAME_CACHE_SIZE)          # (id(sprite), size) -> (sprite, frames)
_FRAME_LOCK = threading.Lock()                     # PIL seeks inside the image while reading frames: one reader at a time


def get_font(size):
    if size not in _FONTS:
        for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "C:\\Windows\\Fonts\\arialbd.ttf"):
            if os.path.exists(path):
                _FONTS[size] = ImageFont.truetype(path, size)
                break
        else:
            _FONTS[size] = ImageFont.load_default()
    return _FONTS[size]


def get_background(idx):
    if idx in _BG:
        return _BG[idx]
    t = ARENA_THEMES[idx]
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    horizon = 260
    (r1, g1, b1), (r2, g2, b2) = t["sky"]
    for y in range(horizon):
        f = y / horizon
        d.line([(0, y), (W, y)], fill=(int(r1 + (r2 - r1) * f), int(g1 + (g2 - g1) * f), int(b1 + (b2 - b1) * f)))
    for y in range(horizon, H):
        shade = 1 - 0.2 * (y - horizon) / (H - horizon)
        d.line([(0, y), (W, y)], fill=tuple(int(c * shade) for c in t["ground"]))
    edge = tuple(int(c * 0.7) for c in t["platform"])
    for x0, y0, x1, y1 in (OPP_PLATFORM, PLAYER_PLATFORM):
        d.ellipse([x0, y0 + 8, x1, y1 + 8], fill=edge)
        d.ellipse([x0, y0, x1, y1], fill=t["platform"], outline=edge, width=3)
    _BG[idx] = img
    return img


async def load_sprite(url):
    if not url:
        return None
    cached = SPRITE_CACHE.get(url)
    if cached is not None:
        return cached
    s = await get_session()
    try:
        async with s.get(url) as r:
            if r.status == 200:
                img = Image.open(io.BytesIO(await r.read()))
                SPRITE_CACHE.put(url, img)
                return img
    except Exception:
        pass
    return None


def star_points(cx, cy, r_out, r_in, n):
    pts = []
    for k in range(n * 2):
        r = r_out if k % 2 == 0 else r_in
        a = math.pi * k / n - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def draw_heart(d, cx, cy, s, fill):
    d.ellipse([cx - s, cy - s, cx, cy], fill=fill)
    d.ellipse([cx, cy - s, cx + s, cy], fill=fill)
    d.polygon([(cx - s, cy - s // 3), (cx + s, cy - s // 3), (cx, cy + s)], fill=fill)


def tint_sprite(frame, color, strength):
    """Blends `color` over the visible pixels of an RGBA sprite."""
    if strength <= 0:
        return frame
    overlay = Image.new("RGBA", frame.size, tuple(color) + (0,))
    overlay.putalpha(frame.getchannel("A").point(lambda v: int(v * strength)))
    return Image.alpha_composite(frame, overlay)


def fade_sprite(frame, alpha):
    frame = frame.copy()
    frame.putalpha(frame.getchannel("A").point(lambda v: int(v * alpha)))
    return frame


def volatile_badges(p):
    """Text badges for non-status effects currently affecting the Pokemon."""
    out = []
    form = p.get("form", "base")
    if form != "base":
        primal = form == "mega" and (p.get("mega_info") or {}).get("kind") == "primal"
        out.append(("PRIMAL" if primal else FORM_BADGES.get(form, form.upper()), (150, 90, 200)))
    if p.get("confused", 0) > 0:
        out.append(("CONFUSED", (200, 160, 40)))
    if p.get("infatuated"):
        out.append(("INFATUATED", (220, 90, 150)))
    if p.get("seeded"):
        out.append(("SEEDED", (70, 160, 70)))
    if p.get("substitute", 0) > 0:
        out.append(("SUBSTITUTE", (130, 130, 150)))
    if p.get("protected"):
        out.append(("PROTECTED", (60, 170, 200)))
    if p.get("endure"):
        out.append(("ENDURING", (60, 170, 200)))
    if p.get("invulnerable"):
        out.append(("SEMI-INVULNERABLE", (110, 110, 200)))
    elif p.get("charging"):
        out.append(("CHARGING", (200, 140, 60)))
    if p.get("recharge"):
        out.append(("RECHARGING", (160, 120, 80)))
    if p.get("taunt", 0) > 0:
        out.append(("TAUNTED", (190, 70, 70)))
    if p.get("torment"):
        out.append(("TORMENTED", (150, 60, 90)))
    if p.get("encore_turns", 0) > 0:
        out.append(("ENCORE", (190, 110, 60)))
    if p.get("disable_turns", 0) > 0:
        out.append(("DISABLED", (150, 90, 90)))
    if p.get("yawn", 0) > 0:
        out.append(("DROWSY", (120, 130, 170)))
    if p.get("perish", 0) > 0:
        out.append((f"PERISH {p['perish']}", (170, 40, 60)))
    if p.get("trapped_turns", 0) > 0 or p.get("no_escape"):
        out.append(("TRAPPED", (150, 90, 60)))
    if p.get("ingrain"):
        out.append(("ROOTED", (70, 140, 70)))
    if p.get("aqua_ring"):
        out.append(("AQUA RING", (70, 130, 200)))
    if p.get("focus_energy"):
        out.append(("FOCUSED", (200, 120, 50)))
    if p.get("salt_cure"):
        out.append(("SALT CURE", (180, 150, 150)))
    if p.get("charged"):
        out.append(("CHARGED", (220, 190, 40)))
    if p.get("flash_fire"):
        out.append(("FLASH FIRE", (220, 100, 40)))
    if p.get("transform_backup"):
        out.append(("TRANSFORMED", (150, 100, 190)))
    if p.get("ability_suppressed"):
        out.append(("ABILITY OFF", (110, 110, 110)))
    return out


def build_badges(p):
    """(text, color, arrow) tuples: status first, then volatile effects, then stat stages with arrows."""
    badges = []
    if p.get("terastallized"):                 # Terastallized: a badge in the Tera Type's colour, before everything else
        badges.append((f"TERA {p['tera_type'].upper()}", TYPE_COLORS.get(p["tera_type"], (120, 120, 120)), 0))
    st = p.get("status")
    if st:
        badges.append((STATUS_LABELS.get(st, st.upper()), STATUS_COLORS.get(st, (100, 100, 100)), 0))
    badges += [(text, color, 0) for text, color in volatile_badges(p)]
    for stat in STAGE_KEYS:
        v = p["stat_stages"].get(stat, 0)
        if v:
            badges.append((f"{STAT_LABELS[stat].upper()} {v:+d}", (46, 110, 190) if v > 0 else (170, 58, 58), 1 if v > 0 else -1))
    return badges


def badge_width(draw, text, font, arrow):
    return int(draw.textlength(text, font=font)) + 14 + (13 if arrow else 0)


def draw_badge(draw, x, y, text, color, arrow, font):
    w = badge_width(draw, text, font, arrow)
    draw.rounded_rectangle([x, y, x + w, y + 19], radius=6, fill=tuple(color) + (235,), outline=(255, 255, 255, 90))
    tx = x + 7
    if arrow:
        cy = y + 9
        pts = [(x + 6, cy + 4), (x + 15, cy + 4), (x + 10, cy - 4)] if arrow > 0 else \
              [(x + 6, cy - 4), (x + 15, cy - 4), (x + 10, cy + 4)]
        draw.polygon(pts, fill=(255, 255, 255, 245))
        tx = x + 20
    draw.text((tx, y + 2), text, font=font, fill=(255, 255, 255))


def layout_badges(draw, badges, x, y, max_w, render):
    """Wraps badges into rows. Returns the height used (relative to y)."""
    font = get_font(12)
    cx, cy, row_h = x, y, 19
    for text, color, arrow in badges:
        w = badge_width(draw, text, font, arrow)
        if cx + w > x + max_w and cx > x:
            cx, cy = x, cy + row_h + 5
        if render:
            draw_badge(draw, cx, cy, text, color, arrow, font)
        cx += w + 5
    return cy + row_h - y


def draw_hp_bar(draw, x, y, w, h, pct):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=(26, 30, 42), outline=(255, 255, 255, 70))
    if pct > 0:
        fw = max(h, int(w * pct))
        color = (70, 215, 90) if pct > 0.5 else (240, 190, 40) if pct > 0.2 else (235, 65, 65)
        draw.rounded_rectangle([x, y, x + fw, y + h], radius=h // 2, fill=color)
        draw.rounded_rectangle([x + 3, y + 2, x + fw - 3, y + h // 2], radius=max(1, h // 4), fill=(255, 255, 255, 70))
    for q in (0.25, 0.5, 0.75):
        qx = x + int(w * q)
        draw.line([(qx, y + 3), (qx, y + h - 3)], fill=(0, 0, 0, 90), width=1)


SIDE_CHIP_COLORS = {"reflect": (255, 170, 60), "light-screen": (255, 110, 200), "aurora-veil": (90, 230, 200),
                    "tailwind": (150, 210, 255), "safeguard": (255, 230, 120), "mist": (220, 230, 240),
                    "stealth-rock": (200, 160, 100), "spikes": (190, 190, 200), "toxic-spikes": (190, 110, 220),
                    "sticky-web": (200, 220, 90)}
SIDE_CHIP_NAMES = {"reflect": "REFLECT", "light-screen": "LIGHT SCREEN", "aurora-veil": "AURORA VEIL",
                   "tailwind": "TAILWIND", "safeguard": "SAFEGUARD", "mist": "MIST", "stealth-rock": "STEALTH ROCK",
                   "spikes": "SPIKES", "toxic-spikes": "TOXIC SPIKES", "sticky-web": "STICKY WEB"}


def side_chips(side):
    """What lies on one side of the field, with turns left: screens, Tailwind, Safeguard, Mist and the entry hazards."""
    chips = []
    for key in ("reflect", "light-screen", "aurora-veil", "tailwind", "safeguard", "mist"):
        if side.get(key):
            chips.append((f"{SIDE_CHIP_NAMES[key]} {side[key]}", SIDE_CHIP_COLORS[key]))
    if side.get("stealth-rock"):
        chips.append((SIDE_CHIP_NAMES["stealth-rock"], SIDE_CHIP_COLORS["stealth-rock"]))
    for key in ("spikes", "toxic-spikes"):
        n = int(side.get(key) or 0)
        if n:
            chips.append((f"{SIDE_CHIP_NAMES[key]}{f' x{n}' if n > 1 else ''}", SIDE_CHIP_COLORS[key]))
    if side.get("sticky-web"):
        chips.append((SIDE_CHIP_NAMES["sticky-web"], SIDE_CHIP_COLORS["sticky-web"]))
    return chips


def layout_side_chips(draw, chips, x, y, max_w, render):
    """Side conditions as outlined chips (they belong to the side, not the Pokemon). Returns the height used."""
    font = get_font(11)
    cx, cy, row_h = x, y, 17
    for text, color in chips:
        w = int(draw.textlength(text, font=font)) + 14
        if cx + w > x + max_w and cx > x:
            cx, cy = x, cy + row_h + 4
        if render:
            draw.rounded_rectangle([cx, cy, cx + w, cy + row_h], radius=8, fill=(20, 24, 36, 230),
                                   outline=tuple(color) + (255,), width=2)
            draw.text((cx + 7, cy + 2), text, font=font, fill=tuple(color))
        cx += w + 5
    return cy + row_h - y


class HudInfo:
    """What one side's HUD box shows. `details`: exact HP, ability and item (your own Pokemon). `ability`: the
    ability only (the opponent in wild, boss and gym battles; hidden in trainer battles). `first`: it moves first."""

    def __init__(self, poke, is_player, details, ability=False, party=(), side=None, first=False, exp_pct=None):
        self.poke, self.is_player, self.details, self.ability = poke, is_player, details, ability or details
        self.party, self.side, self.first, self.exp_pct = list(party), side or {}, first, exp_pct


def hud_metrics(draw, info):
    """(height, badges, badge_y, chips, chip_y) of a HUD box."""
    y = 102                                            # under the HP numbers
    if info.ability:
        y += 18
    if info.details and info.exp_pct is not None:
        y += 10
    badges = build_badges(info.poke)
    badge_y = y + 4
    bh = layout_badges(draw, badges, 0, 0, HUD_W - 32, False) if badges else 0
    chips = side_chips(info.side)
    chip_y = badge_y + (bh + 6 if badges else 0)
    ch = layout_side_chips(draw, chips, 0, 0, HUD_W - 32, False) if chips else 0
    height = chip_y + (ch + 10 if chips else (4 if badges else 0))
    return max(height, 104), badges, badge_y, chips, chip_y


def draw_hud(draw, x, y, info, metrics):
    poke = info.poke
    height, badges, badge_y, chips, chip_y = metrics
    accent = TYPE_COLORS.get(poke["types"][0], (120, 120, 120))
    big, mid, small, tiny = get_font(20), get_font(16), get_font(13), get_font(12)
    draw.rounded_rectangle([x + 3, y + 5, x + HUD_W + 3, y + height + 5], radius=16, fill=(0, 0, 0, 70))
    draw.rounded_rectangle([x, y, x + HUD_W, y + height], radius=16, fill=(14, 18, 30, 222),
                           outline=tuple(accent) + (210,), width=2)
    draw.rounded_rectangle([x + 16, y + 6, x + HUD_W - 16, y + 8], radius=1, fill=tuple(accent) + (150,))

    # name row: name, gender, shiny star ... level
    lvl = f"Lv {poke['level']}"
    lvl_w = draw.textlength(lvl, font=big)
    name = poke["label"]
    while name and draw.textlength(name, font=big) > HUD_W - 72 - lvl_w:
        name = name[:-1]
    draw.text((x + 16, y + 12), name, font=big, fill=(255, 255, 255))
    nx = x + 16 + int(draw.textlength(name, font=big)) + 8
    gender = poke.get("gender")
    if gender in (GENDER_MALE, GENDER_FEMALE):
        draw.text((nx, y + 15), gender, font=mid, fill=(100, 160, 255) if gender == GENDER_MALE else (255, 125, 175))
        nx += 20
    if poke.get("shiny"):
        draw.polygon(star_points(nx + 8, y + 24, 9, 4, 5), fill=(255, 215, 60), outline=(255, 245, 190))
    draw.text((x + HUD_W - 16 - lvl_w, y + 12), lvl, font=big, fill=(240, 240, 170))

    # types (left) ... party balls (right)
    cx = x + 16
    for t in poke["types"]:
        col = TYPE_COLORS.get(t, (110, 110, 110))
        w = int(draw.textlength(t.upper(), font=tiny)) + 14
        draw.rounded_rectangle([cx, y + 42, cx + w, y + 60], radius=8, fill=tuple(col) + (235,), outline=(255, 255, 255, 80))
        draw.text((cx + 7, y + 44), t.upper(), font=tiny, fill=(255, 255, 255))
        cx += w + 5
    if len(info.party) > 1:
        r, step = 7, 17
        bx = x + HUD_W - 16 - r - step * (len(info.party) - 1)
        for i, mon in enumerate(info.party):
            draw_ball(draw, bx + i * step, y + 51, mon, r)

    # HP bar, then "HP" ... the "moves first" mark ... the HP numbers
    pct = max(0.0, min(1.0, poke["current_hp"] / max(1, poke["max_hp"])))
    draw_hp_bar(draw, x + 16, y + 66, HUD_W - 32, 14, pct)
    hp_text = f"{poke['current_hp']}/{poke['max_hp']}" if info.details else f"{int(round(pct * 100))}%"
    draw.text((x + 16, y + 84), "HP", font=small, fill=(255, 200, 80))
    if info.first:
        tag = "MOVES FIRST"
        tw = int(draw.textlength(tag, font=tiny)) + 22
        draw.rounded_rectangle([x + 44, y + 83, x + 44 + tw, y + 100], radius=8, fill=(255, 210, 70, 235))
        draw.polygon([(x + 51, y + 85), (x + 57, y + 85), (x + 54, y + 91), (x + 59, y + 91), (x + 50, y + 99),
                      (x + 52, y + 93), (x + 48, y + 93)], fill=(40, 30, 10))
        draw.text((x + 63, y + 84), tag, font=tiny, fill=(30, 24, 10))
    draw.text((x + HUD_W - 16 - draw.textlength(hp_text, font=small), y + 84), hp_text, font=small, fill=(235, 235, 235))

    ry = y + 104
    if info.ability:
        ability = poke.get("ability") or "-"
        if poke.get("ability_suppressed"):
            ability += " (off)"
        draw.text((x + 16, ry), ability, font=tiny, fill=(170, 200, 255))
        if info.details:
            item = item_name(poke["held_item"]) if poke.get("held_item") else "No item"
            draw.text((x + HUD_W - 16 - draw.textlength(item, font=tiny), ry), item, font=tiny, fill=(205, 205, 205))
        ry += 18
    if info.details and info.exp_pct is not None:
        draw.rounded_rectangle([x + 16, ry, x + HUD_W - 16, ry + 5], radius=3, fill=(40, 46, 62))
        if info.exp_pct:
            draw.rounded_rectangle([x + 16, ry, x + 16 + max(6, int((HUD_W - 32) * info.exp_pct)), ry + 5],
                                   radius=3, fill=(90, 170, 255))
    if badges:
        layout_badges(draw, badges, x + 16, y + badge_y, HUD_W - 32, True)
    if chips:
        layout_side_chips(draw, chips, x + 16, y + chip_y, HUD_W - 32, True)


def has_visual_effects(p):
    return bool(p.get("status") or p.get("confused") or p.get("infatuated") or p.get("seeded")
                or p.get("protected") or p.get("substitute") or p.get("invulnerable")
                or any(p["stat_stages"].values()))


def sprite_variant(frame, poke, fainted, t):
    alpha = 1.0
    if fainted:
        alpha = 0.3
    elif poke.get("invulnerable"):
        alpha = 0.45
    elif poke.get("substitute", 0) > 0:
        alpha = 0.18
    st = poke.get("status")
    if st in STATUS_TINTS and not fainted:
        frame = tint_sprite(frame, STATUS_TINTS[st], 0.45 if st == "frz" else 0.28)
    elif st == "par" and not fainted:
        frame = tint_sprite(frame, (255, 230, 60), 0.12 + 0.12 * (0.5 + 0.5 * math.sin(t * 1.3)))
    if alpha < 1.0:
        frame = fade_sprite(frame, alpha)
    return frame


def draw_effects(d, poke, box, t):
    x0, y0, x1, y1 = box
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    cx = (x0 + x1) // 2
    st = poke.get("status")

    if st == "brn":
        for i in range(6):
            ph = ((t * 6 + i * 17) % 60) / 60.0
            px = x0 + w * (0.12 + 0.76 * ((i * 37) % 100) / 100.0) + math.sin(t * 0.6 + i) * 4
            py = y1 - ph * h * 0.85
            r = max(2, int(8 * (1 - ph)))
            d.ellipse([px - r, py - r, px + r, py + r], fill=(255, int(150 + 80 * ph), 40, int(230 * (1 - ph))))
    elif st in ("psn", "tox"):
        col = (170, 70, 200) if st == "psn" else (120, 30, 160)
        for i in range(5):
            ph = ((t * 3 + i * 23) % 70) / 70.0
            px = x0 + w * (0.15 + 0.7 * ((i * 53) % 100) / 100.0) + math.sin(t * 0.4 + i * 2) * 5
            py = y1 - ph * h * 0.9
            r = 4 + (i % 3) * 2
            d.ellipse([px - r, py - r, px + r, py + r], fill=col + (int(70 * (1 - ph)),),
                      outline=col + (int(230 * (1 - ph)),), width=2)
    elif st == "par":
        if t % 3 != 2:
            rng = random.Random(t // 2)
            for _ in range(2):
                px, py = x0 + rng.random() * w, y0 + rng.random() * h * 0.3
                pts = [(px, py)]
                for _k in range(5):
                    px += rng.uniform(-14, 14)
                    py += h * 0.16
                    pts.append((px, py))
                d.line(pts, fill=(255, 235, 80, 235), width=3)
                d.line(pts, fill=(255, 255, 230, 255), width=1)
    elif st == "slp":
        for i in range(3):
            ph = ((t * 2 + i * 8) % 24) / 24.0
            d.text((x1 - 14 + i * 10 + ph * 6, y0 + 6 - i * 16 - ph * 10), "Z", font=get_font(12 + i * 4),
                   fill=(210, 225, 255, int(255 * (1 - ph * 0.6))))
    elif st == "frz":
        for i, (fx, fy) in enumerate(((0.1, 0.25), (0.85, 0.35), (0.3, 0.85), (0.7, 0.8))):
            px, py, r = x0 + w * fx, y0 + h * fy, 9 + (i % 2) * 4
            d.polygon([(px, py - r), (px + r * 0.6, py), (px, py + r), (px - r * 0.6, py)],
                      fill=(190, 235, 255, 150), outline=(255, 255, 255, 220))

    if poke.get("confused", 0) > 0:
        for i in range(3):
            a = t * 0.45 + i * 2.094
            sx, sy = cx + math.cos(a) * w * 0.32, y0 + 4 + math.sin(a) * 7
            d.polygon(star_points(sx, sy, 7, 3, 4), fill=(255, 225, 70, 240), outline=(255, 255, 255, 200))
    if poke.get("infatuated"):
        for i in range(2):
            ph = ((t * 3 + i * 15) % 30) / 30.0
            draw_heart(d, cx - 16 + i * 32, int(y0 + 8 - ph * 22), 6, (255, 110, 170, int(240 * (1 - ph * 0.6))))
    if poke.get("seeded"):
        d.line([(x0, y1 - 3), (x1, y1 - 3)], fill=(60, 150, 60, 200), width=3)
        for i in range(5):
            px, pulse = x0 + w * (0.1 + 0.2 * i), 3 + 2 * math.sin(t * 0.5 + i)
            d.ellipse([px - pulse, y1 - pulse - 2, px + pulse, y1 + pulse - 2], fill=(90, 190, 80, 210))
    if poke.get("protected"):
        d.ellipse([x0 - 14, y0 - 14, x1 + 14, y1 + 10], fill=(120, 215, 255, 38), outline=(170, 235, 255, 210), width=3)
        d.arc([x0 - 8, y0 - 8, x1 + 8, y1 + 4], 200, 260, fill=(255, 255, 255, 220), width=3)
    if poke.get("substitute", 0) > 0:
        bw = min(70, w)
        by0 = y1 - int(bw * 0.9)
        d.rounded_rectangle([cx - bw // 2, by0, cx + bw // 2, y1], radius=bw // 3,
                            fill=(176, 160, 138, 245), outline=(110, 96, 80, 255), width=3)
        ey = by0 + int(bw * 0.3)
        d.ellipse([cx - 15, ey, cx - 9, ey + 6], fill=(30, 30, 30, 255))
        d.ellipse([cx + 9, ey, cx + 15, ey + 6], fill=(30, 30, 30, 255))
        d.line([(cx - 10, ey + 18), (cx + 10, ey + 18)], fill=(80, 66, 54, 255), width=2)

    stages = list(poke["stat_stages"].values())
    for kind, count, x_edge, col in ((1, min(3, max(stages + [0])), x0 - 16, (80, 220, 110)),
                                     (-1, min(3, -min(stages + [0])), x1 + 16, (235, 80, 80))):
        for i in range(count):
            ph = ((t * 4 + i * 22) % 66) / 66.0
            ay = (y1 - 10 - ph * (h - 10)) if kind > 0 else (y0 + 10 + ph * (h - 10))
            fade = int(235 * (1 - ph * 0.7))
            pts = [(x_edge - 8, ay + 6), (x_edge + 8, ay + 6), (x_edge, ay - 8)] if kind > 0 else \
                  [(x_edge - 8, ay - 6), (x_edge + 8, ay - 6), (x_edge, ay + 8)]
            d.polygon(pts, fill=col + (fade,), outline=(255, 255, 255, fade))


def draw_weather(img, weather):
    if not weather:
        return img
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    if weather == "rain":
        d.rectangle([0, 0, W, H], fill=(20, 50, 120, 40))
        for _ in range(35):
            x, y = random.randint(0, W), random.randint(0, H)
            d.line([(x, y), (x - 6, y + 18)], fill=(180, 210, 255, 160), width=2)
    elif weather == "sun":
        d.rectangle([0, 0, W, H], fill=(255, 200, 50, 35))
        d.ellipse([W - 150, -70, W + 70, 150], fill=(255, 235, 130, 120))
    elif weather == "sand":
        d.rectangle([0, 0, W, H], fill=(190, 150, 70, 60))
        for _ in range(26):
            x, y = random.randint(0, W), random.randint(0, H)
            d.line([(x, y), (x + random.randint(30, 80), y + 2)], fill=(225, 195, 120, 130), width=2)
    elif weather == "snow":
        d.rectangle([0, 0, W, H], fill=(220, 235, 255, 35))
        for _ in range(40):
            x, y = random.randint(0, W), random.randint(0, H)
            d.ellipse([x, y, x + 4, y + 4], fill=(255, 255, 255, 200))
    elif weather == "wind":
        d.rectangle([0, 0, W, H], fill=(150, 200, 190, 30))
        for _ in range(28):
            x, y = random.randint(0, W), random.randint(0, H)
            d.line([(x, y), (x + random.randint(50, 110), y - 4)], fill=(235, 250, 245, 150), width=2)
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def draw_field_floor(img, field):
    """Terrain tint and entry hazards, drawn on the platforms BEHIND the sprites."""
    terrain = field.get("terrain")
    if not terrain and not any(any(field["sides"][k][h] for h in ("spikes", "toxic-spikes", "stealth-rock", "sticky-web"))
                               for k in ("player", "opp")):
        return img
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for key, (x0, y0, x1, y1) in PLATFORMS.items():
        if terrain:
            col = FIELD_COLORS[terrain]
            d.ellipse([x0, y0, x1, y1], fill=col + (75,), outline=col + (200,), width=3)
            if terrain == "electric":
                for k in range(5):
                    px = x0 + 30 + k * (x1 - x0 - 60) / 4
                    d.line([(px, y0 + 12), (px - 8, y0 + 24), (px + 6, y0 + 32), (px - 4, y0 + 44)], fill=(255, 245, 140, 220), width=2)
            elif terrain == "grassy":
                for k in range(14):
                    px = x0 + 20 + k * (x1 - x0 - 40) / 13
                    py = y0 + (y1 - y0) * (0.35 + 0.3 * ((k * 7) % 5) / 5)
                    d.line([(px, py), (px - 2, py - 9)], fill=(60, 150, 60, 230), width=2)
                    d.line([(px, py), (px + 3, py - 8)], fill=(60, 150, 60, 230), width=2)
            elif terrain == "psychic":
                for k in range(1, 4):
                    d.ellipse([x0 + k * 22, y0 + k * 7, x1 - k * 22, y1 - k * 7], outline=col + (190,), width=2)
            elif terrain == "misty":
                for k in range(3):
                    d.ellipse([x0 - 10 + k * 10, y0 - 6 + k * 14, x1 + 10 - k * 10, y0 + 24 + k * 14], fill=(255, 255, 255, 45))
        s = field["sides"][key]
        ym = y0 + int((y1 - y0) * 0.72)
        for k in range(s["spikes"]):
            px = x0 + 36 + k * 30
            d.polygon([(px, ym + 12), (px + 14, ym + 12), (px + 7, ym - 7)], fill=(205, 205, 215, 240), outline=(90, 90, 100, 255))
        for k in range(s["toxic-spikes"]):
            px = x1 - 80 - k * 30
            d.polygon([(px, ym + 14), (px + 14, ym + 14), (px + 7, ym - 5)], fill=(160, 70, 190, 240), outline=(70, 20, 90, 255))
        if s["stealth-rock"]:
            for k in range(3):
                px = x0 + 70 + k * 52
                d.polygon([(px, ym + 4), (px + 10, ym - 10), (px + 24, ym - 4), (px + 28, ym + 10), (px + 8, ym + 14)],
                          fill=(150, 125, 95, 240), outline=(70, 55, 40, 255))
        if s["sticky-web"]:
            c = ((x0 + x1) // 2, ym)
            for ang in range(0, 180, 30):
                dx, dy = math.cos(math.radians(ang)) * 70, math.sin(math.radians(ang)) * 16
                d.line([(c[0] - dx, c[1] - dy), (c[0] + dx, c[1] + dy)], fill=(245, 245, 245, 210), width=1)
            for rr in (20, 40, 60):
                d.ellipse([c[0] - rr, c[1] - rr // 4, c[0] + rr, c[1] + rr // 4], outline=(245, 245, 245, 190), width=1)
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def draw_field_front(img, field, t):
    """Screens, Safeguard / Mist, Tailwind and Trick Room, drawn IN FRONT of the sprites."""
    d = ImageDraw.Draw(img, "RGBA")
    if field.get("trick_room"):
        col = FIELD_COLORS["trick-room"]
        for k in range(0, W + 1, 50):
            d.line([(W // 2, H // 2), (k, 0)], fill=col + (38,), width=1)
            d.line([(W // 2, H // 2), (k, H)], fill=col + (38,), width=1)
        for k in range(0, H + 1, 50):
            d.line([(W // 2, H // 2), (0, k)], fill=col + (38,), width=1)
            d.line([(W // 2, H // 2), (W, k)], fill=col + (38,), width=1)
        d.rectangle([0, 0, W - 1, H - 1], outline=col + (150,), width=4)
    for key, (x0, y0, x1, y1) in PLATFORMS.items():
        s = field["sides"][key]
        n = 0
        for name, col in SCREEN_COLORS.items():
            if s[name] > 0:
                off = n * 5
                d.rounded_rectangle([x0 - 10 - off, y0 - 135, x1 + 10 + off, y1 + 6], radius=20,
                                    fill=col + (24,), outline=col + (150,), width=2)
                n += 1
        if s["safeguard"] > 0:
            d.ellipse([x0 - 16, y0 - 16, x1 + 16, y1 + 16], outline=(255, 245, 170, 175), width=3)
        if s["mist"] > 0:
            d.ellipse([x0 - 6, y0 - 34, x1 + 6, y1 + 8], fill=(255, 255, 255, 45))
        if s["tailwind"] > 0:
            for k in range(6):
                sx = x0 - 20 + ((t * 18 + k * 53) % (x1 - x0 + 60))
                sy = y0 - 90 + k * 24
                d.line([(sx, sy), (sx + 34, sy)], fill=(235, 245, 255, 190), width=2)


def draw_field_labels(draw, field):
    labels = []
    w = field.get("weather")
    if w:
        text = WEATHER_NAMES[w] if field.get("primal") else f"{WEATHER_NAMES[w]} {field['weather_turns']}"
        if wx(field) is None:
            text += " (suppressed)"
        labels.append((text.upper(), FIELD_COLORS[w]))
    if field.get("terrain"):
        labels.append((f"{WEATHER_NAMES[field['terrain']]} {field['terrain_turns']}".upper(), FIELD_COLORS[field["terrain"]]))
    if field.get("trick_room"):
        labels.append((f"TRICK ROOM {field['trick_room']}", FIELD_COLORS["trick-room"]))
    if field.get("gravity"):
        labels.append((f"GRAVITY {field['gravity']}", FIELD_COLORS["gravity"]))
    font = get_font(11)
    y = 12
    for text, col in labels:
        w_ = int(draw.textlength(text, font=font)) + 16
        draw.rounded_rectangle([W - 24 - w_, y, W - 24, y + 20], radius=8, fill=tuple(col) + (225,), outline=(255, 255, 255, 110))
        draw.text((W - 24 - w_ + 8, y + 3), text, font=font, fill=(255, 255, 255))
        y += 25


def _resize(f, max_size):
    w, h = f.size
    if w > 0 and h > 0:
        scale = min(max_size / w, max_size / h)
        resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
        f = f.resize((max(1, int(w * scale)), max(1, int(h * scale))), resample)
    return f


def extract_sprite_frames(sprite, max_size):
    """Resized RGBA frames of a (possibly animated) sprite. Cached - sprites are reused every turn.
    Only the first MAX_GIF_FRAMES are kept: a battle image never shows more (animated sprites often have 30-80)."""
    if not sprite:
        return []
    key = (id(sprite), max_size)
    hit = _FRAME_CACHE.get(key)
    if hit is not None and hit[0] is sprite:          # same object (an id can be reused after a sprite was forgotten)
        return hit[1]
    with _FRAME_LOCK:
        try:
            frames = []
            for fr in ImageSequence.Iterator(sprite):
                frames.append(_resize(fr.convert("RGBA"), max_size))
                if len(frames) >= MAX_GIF_FRAMES:
                    break
        except Exception:
            frames = [_resize(sprite.convert("RGBA"), max_size)]
        finally:
            try:
                sprite.seek(0)
            except Exception:
                pass
    _FRAME_CACHE.put(key, (sprite, frames))
    return frames


def field_is_animated(field):
    return any(field["sides"][k]["tailwind"] for k in ("player", "opp"))


# ---- party balls and team preview ----------------------------------------------------------------------------
BALL_R = 9


def draw_ball(draw, cx, cy, mon, r=BALL_R):
    """One party ball: red and white while the Pokemon can battle (a coloured button if it has a status), grey once fainted."""
    box = [cx - r, cy - r, cx + r, cy + r]
    if mon["current_hp"] <= 0:
        draw.ellipse(box, fill=(70, 74, 86, 235), outline=(30, 32, 40), width=2)
        draw.line([(cx - r + 3, cy - r + 3), (cx + r - 3, cy + r - 3)], fill=(150, 150, 160), width=2)
        return
    draw.ellipse(box, fill=(245, 245, 245), outline=(25, 25, 30), width=2)
    draw.pieslice(box, 180, 360, fill=(226, 52, 52), outline=(25, 25, 30), width=2)
    draw.line([(cx - r, cy), (cx + r, cy)], fill=(25, 25, 30), width=2)
    button = STATUS_COLORS.get(mon.get("status"), (255, 255, 255))
    b = max(2, r // 3)
    draw.ellipse([cx - b, cy - b, cx + b, cy + b], fill=button, outline=(25, 25, 30), width=1)


def _fit(draw, text, font, max_w):
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "...", font=font) > max_w:
        text = text[:-1]
    return text + "..."


def _preview_card(img, draw, x, y, w, h, mon, sprite, detail, lead):
    accent = TYPE_COLORS.get(mon["types"][0], (120, 120, 120))
    outline = (255, 210, 70) if lead else tuple(accent) + (210,)
    draw.rounded_rectangle([x + 2, y + 4, x + w + 2, y + h + 4], radius=14, fill=(0, 0, 0, 70))
    draw.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=(14, 18, 30, 222), outline=outline, width=4 if lead else 2)
    frames = extract_sprite_frames(sprite, 78)
    if frames:
        fr = frames[0]
        img.paste(fr, (x + (w - fr.size[0]) // 2, y + 6 + (78 - fr.size[1])), fr)
    name, small, tiny = get_font(14), get_font(12), get_font(10)
    label = _fit(draw, mon.get("label") or mon["name"], name, w - 12)
    draw.text((x + (w - draw.textlength(label, font=name)) / 2, y + 88), label, font=name, fill=(255, 255, 255))
    lvl = f"Lv {mon['level']}"
    draw.text((x + (w - draw.textlength(lvl, font=small)) / 2, y + 106), lvl, font=small, fill=(240, 240, 170))
    chips = [(t.upper(), TYPE_COLORS.get(t, (110, 110, 110))) for t in mon["types"]]
    total = sum(int(draw.textlength(t, font=tiny)) + 10 for t, _ in chips) + 4 * (len(chips) - 1)
    cx = x + (w - total) // 2
    for t, col in chips:
        cw = int(draw.textlength(t, font=tiny)) + 10
        draw.rounded_rectangle([cx, y + 123, cx + cw, y + 137], radius=6, fill=tuple(col) + (235,))
        draw.text((cx + 5, y + 124), t, font=tiny, fill=(255, 255, 255))
        cx += cw + 4
    if detail:
        item = _fit(draw, item_name(mon["held_item"]) if mon.get("held_item") else "-", tiny, w - 10)
        draw.text((x + (w - draw.textlength(item, font=tiny)) / 2, y + 143), item, font=tiny, fill=(200, 200, 200))
    if lead:
        tag = "LEAD"
        tw = int(draw.textlength(tag, font=tiny)) + 12
        draw.rounded_rectangle([x + w - tw - 6, y + 6, x + w - 6, y + 21], radius=7, fill=(255, 210, 70))
        draw.text((x + w - tw, y + 7), tag, font=tiny, fill=(30, 24, 10))


def render_team_preview(mine, rival, my_sprites, rival_sprites, theme_idx, my_title, rival_title, lead=None):
    """Team preview before a trainer / boss battle: the rival's team on top (species, level, types: no items), yours below
    (with held items), the chosen lead outlined in gold. Returns a PNG in a BytesIO."""
    img = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(img, "RGBA")
    (r1, g1, b1), (r2, g2, b2) = ARENA_THEMES[theme_idx]["sky"]           # the arena's sky, darkened, without platforms
    for y in range(H):
        f = y / H
        draw.line([(0, y), (W, y)], fill=(int((r1 + (r2 - r1) * f) * 0.45), int((g1 + (g2 - g1) * f) * 0.45),
                                          int((b1 + (b2 - b1) * f) * 0.45), 255))
    title = get_font(17)
    cw, ch, gap = 120, 160, 8
    for team, sprites, ty, label, detail in ((rival, rival_sprites, 10, rival_title, False),
                                            (mine, my_sprites, 230, my_title, True)):
        draw.text((24, ty), label, font=title, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        x0 = (W - (cw * len(team) + gap * (len(team) - 1))) // 2
        for i, mon in enumerate(team):
            _preview_card(img, draw, x0 + i * (cw + gap), ty + 28, cw, ch if detail else ch - 14, mon,
                          sprites[i] if i < len(sprites) else None, detail, detail and lead == i)
    vs = get_font(22)
    draw.text(((W - draw.textlength("VS", font=vs)) / 2, 198), "VS", font=vs, fill=(255, 210, 70),
              stroke_width=3, stroke_fill=(0, 0, 0))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def moves_first(player, opp, field):
    """"player" / "opp": who moves first with ordinary moves (Speed, Tailwind, paralysis, Trick Room...), None on a tie
    or when one has fainted. Priority moves can still change it."""
    from pokebot.engine.damage import effective_speed
    if player["current_hp"] <= 0 or opp["current_hp"] <= 0:
        return None
    try:
        ps, os_ = effective_speed(player, field), effective_speed(opp, field)
    except Exception:
        return None
    if ps == os_:
        return None
    return ("player" if ps > os_ else "opp") if not field.get("trick_room") else ("player" if ps < os_ else "opp")


def render_battle_scene(player, opp, p_sprite, o_sprite, theme_idx, p_exp_pct, field=None):
    """Returns (BytesIO, extension). Animated (GIF) when sprites or effects move, otherwise a static PNG."""
    field = field or new_field([player], opp)
    base = draw_weather(get_background(theme_idx).copy(), wx(field))
    base = draw_field_floor(base, field)
    hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))          # the HUD is its own layer, drawn over the sprites
    draw = ImageDraw.Draw(hud, "RGBA")
    pvp = bool(field.get("pvp"))          # in trainer battles neither HUD shows exact HP, ability or item
    first = moves_first(player, opp, field)
    parties, sides = field.get("parties", {}), field.get("sides", {})
    opp_info = HudInfo(opp, False, False, ability=not pvp and not field.get("hide_foe"), party=parties.get("opp", ()),
                       side=sides.get("opp"), first=first == "opp")
    pl_info = HudInfo(player, True, not pvp, party=parties.get("player", ()), side=sides.get("player"),
                      first=first == "player", exp_pct=p_exp_pct)
    opp_m, pl_m = hud_metrics(draw, opp_info), hud_metrics(draw, pl_info)
    draw_hud(draw, 24, 14, opp_info, opp_m)
    draw_hud(draw, W - HUD_W - 24, H - 12 - pl_m[0], pl_info, pl_m)
    draw_field_labels(draw, field)

    o_frames = extract_sprite_frames(o_sprite, 170)
    p_frames = extract_sprite_frames(p_sprite, 200)
    is_anim = bool((o_sprite and getattr(o_sprite, "is_animated", False)) or (p_sprite and getattr(p_sprite, "is_animated", False)))
    fx = has_visual_effects(player) or has_visual_effects(opp) or field_is_animated(field)
    if is_anim:
        n_frames = min(MAX_GIF_FRAMES, max(len(o_frames), len(p_frames), FX_FRAMES if fx else 1))
    else:
        n_frames = FX_FRAMES if fx else 1
    duration = max(40, min(100, (getattr(o_sprite, "info", {}) or {}).get("duration", 60) or 60)) if is_anim else 90

    compiled = []
    o_faint, p_faint = opp["current_hp"] <= 0, player["current_hp"] <= 0
    for i in range(n_frames):
        frame_img = base.copy()
        for poke, frames, anchor, faint in ((opp, o_frames, OPP_ANCHOR, o_faint), (player, p_frames, PLAYER_ANCHOR, p_faint)):
            if not frames:
                continue
            fr = sprite_variant(frames[i % len(frames)], poke, faint, i)
            w_, h_ = fr.size
            box = (anchor[0] - w_ // 2, anchor[1] - h_, anchor[0] + w_ // 2, anchor[1])
            frame_img.paste(fr, (box[0], box[1]), fr)
            if not faint:
                draw_effects(ImageDraw.Draw(frame_img, "RGBA"), poke, box, i)
        draw_field_front(frame_img, field, i)
        frame_img.paste(hud, (0, 0), hud)                    # boxes and labels always stay readable
        compiled.append(frame_img)

    buf = io.BytesIO()
    if len(compiled) > 1:
        compiled[0].save(buf, format="GIF", save_all=True, append_images=compiled[1:], duration=duration, loop=0, disposal=2)
        ext = "gif"
    else:
        compiled[0].save(buf, format="PNG")
        ext = "png"
    buf.seek(0)
    return buf, ext
