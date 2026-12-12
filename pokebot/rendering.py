"""Pillow rendering: sprites, HUDs, badges, field effects and the animated battle scene."""

from __future__ import annotations

import io
import math
import os
import threading

from PIL import Image
from PIL import ImageDraw

from pokebot.api import normalize_name
from PIL import ImageFont
from PIL import ImageSequence

from pokebot import field_art
from pokebot.api import SPRITE_CACHE, LRUCache, get_session
from pokebot.config import FRAME_CACHE_SIZE
from pokebot.engine.ai import new_field
from pokebot.engine.core import wx
from pokebot.gamedata import GENDER_FEMALE, GENDER_MALE, STAGE_KEYS, WEATHER_NAMES
from pokebot.items import item_name


W, H = 800, 450


OPP_PLATFORM, PLAYER_PLATFORM = (480, 190, 720, 250), (80, 320, 380, 410)


OPP_ANCHOR, PLAYER_ANCHOR = (600, 230), (230, 368)


MAX_GIF_FRAMES = 24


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


_FONTS, _BG = {}, {}
_FRAME_CACHE = LRUCache(FRAME_CACHE_SIZE)          # (id(sprite), size) -> (sprite, frames)
_FRAME_LOCK = threading.Lock()                     # PIL seeks inside the image while reading frames: one reader at a time


FONT_PATHS = {
    True: ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
           "C:\\Windows\\Fonts\\arialbd.ttf"),
    False: ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "C:\\Windows\\Fonts\\arial.ttf"),
}


def get_font(size, bold=True):
    key = (size, bold)
    if key not in _FONTS:
        for path in FONT_PATHS[bold] + FONT_PATHS[True]:          # no regular weight installed: the bold one
            if os.path.exists(path):
                _FONTS[key] = ImageFont.truetype(path, size)
                break
        else:
            _FONTS[key] = ImageFont.load_default()
    return _FONTS[key]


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


def fade_sprite(frame, alpha):
    frame = frame.copy()
    frame.putalpha(frame.getchannel("A").point(lambda v: int(v * alpha)))
    return frame


# ---------------------------------------------------------------------------------------------- the battle scene
# Showdown-like: the sprites on their platforms, and for each side a small, plain status box (name, level, a thin HP
# bar, small tags for Tera / status / stat changes / effects, its side's screens and hazards). Weather is a soft tint
# and the field conditions one line of text; nothing else is drawn over the scene.
BOX_W = 252
BOX_FILL, BOX_LINE = (16, 20, 28, 205), (255, 255, 255, 46)
TEXT, MUTED, DIM = (240, 242, 246), (176, 184, 198), (128, 136, 150)
STAT_SHORT = {"atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe", "acc": "Acc", "eva": "Eva"}
WEATHER_TINT = {"rain": (40, 80, 160, 34), "sun": (255, 190, 60, 30), "sand": (190, 150, 70, 46),
                "snow": (220, 235, 255, 40), "wind": (150, 200, 190, 28)}
TAG_GREY = (88, 96, 112)
VOLATILE_TAGS = (
    ("confused", "Confused"), ("infatuated", "Infatuated"), ("seeded", "Leech Seed"),         # (Substitute: the doll)
    ("protected", "Protect"), ("endure", "Endure"), ("charging", "Charging"), ("recharge", "Recharging"),
    ("taunt", "Taunt"), ("torment", "Torment"), ("encore_turns", "Encore"), ("disable_turns", "Disable"),
    ("yawn", "Drowsy"), ("ingrain", "Ingrain"), ("aqua_ring", "Aqua Ring"), ("focus_energy", "Focus Energy"),
    ("salt_cure", "Salt Cure"), ("charged", "Charged"), ("flash_fire", "Flash Fire"), ("transform_backup", "Transformed"),
    ("ability_suppressed", "Ability off"),
)


def battle_tags(p):
    """(text, colour) tags under a Pokemon's HP bar: Tera, status, stat changes, then other effects."""
    tags = []
    if p.get("terastallized"):
        tags.append((f"Tera {p['tera_type']}", TYPE_COLORS.get(p["tera_type"], TAG_GREY)))
    st = p.get("status")
    if st:
        tags.append((STATUS_LABELS.get(st, st.upper()), STATUS_COLORS.get(st, TAG_GREY)))
    for stat in STAGE_KEYS:
        v = p["stat_stages"].get(stat, 0)
        if v:
            tags.append((f"{v:+d} {STAT_SHORT.get(stat, stat)}", (46, 112, 196) if v > 0 else (184, 64, 64)))
    px = p.get("paradox_stat")                            # Quark Drive / Protosynthesis: which stat it boosts
    if px and normalize_name(p.get("ability") or "") in ("quark-drive", "protosynthesis"):
        name = "Quark Drive" if normalize_name(p["ability"]) == "quark-drive" else "Protosynthesis"
        tags.append((f"{name}: {STAT_SHORT.get(px, px)}", (214, 160, 20)))
    for key, text in VOLATILE_TAGS:
        if p.get(key):
            tags.append((text, TAG_GREY))
    if p.get("perish", 0) > 0:
        tags.append((f"Perish {p['perish']}", (170, 40, 60)))
    if p.get("trapped_turns", 0) > 0 or p.get("no_escape"):
        tags.append(("Trapped", TAG_GREY))
    return tags


def side_lines(side):
    """One side's timed effects with the turns they have left: "Reflect (4)", "Tailwind (2)"... Hazards have no
    turns and are drawn on the field, so they are not repeated here."""
    return [f"{name} ({side[key]})" for key, name in (("reflect", "Reflect"), ("light-screen", "Light Screen"),
                                                       ("aurora-veil", "Aurora Veil"), ("tailwind", "Tailwind"),
                                                       ("safeguard", "Safeguard"), ("mist", "Mist")) if side.get(key)]


def field_items(field):
    """The field's lasting effects by kind ("weather", "terrain", "trick_room", "gravity") -> their text with the
    turns left, in the order they are shown."""
    out = {}
    w = field.get("weather")
    if w:
        text = WEATHER_NAMES[w] if field.get("primal") else f"{WEATHER_NAMES[w]} ({field['weather_turns']})"
        out["weather"] = text + (" (suppressed)" if wx(field) is None else "")
    if field.get("terrain"):
        out["terrain"] = f"{WEATHER_NAMES[field['terrain']]} ({field['terrain_turns']})"
    if field.get("trick_room"):
        out["trick_room"] = f"Trick Room ({field['trick_room']})"
    if field.get("gravity"):
        out["gravity"] = f"Gravity ({field['gravity']})"
    return out


def field_lines(field):
    return list(field_items(field).values())


class StatBox:
    """One side's status box. `details`: exact HP, ability and item (your own Pokemon). `ability`: the ability alone (the
    opponent in wild, boss and gym battles; hidden in trainer battles)."""

    def __init__(self, poke, details, ability=False, party=(), side=None, exp_pct=None):
        self.poke, self.details, self.ability = poke, details, ability or details
        self.party, self.side, self.exp_pct = list(party), side or {}, exp_pct


def _wrap_tags(draw, tags, width, font):
    rows, row, used = [], [], 0
    for text, color in tags:
        w = int(draw.textlength(text, font=font)) + 10
        if row and used + w > width:
            rows.append(row)
            row, used = [], 0
        row.append((text, color, w))
        used += w + 4
    if row:
        rows.append(row)
    return rows


def _wrap_words(draw, words, width, font, sep=" · "):
    lines, line = [], ""
    for word in words:
        cand = f"{line}{sep}{word}" if line else word
        if line and draw.textlength(cand, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = cand
    if line:
        lines.append(line)
    return lines


def box_layout(draw, box):
    """(height, tag rows, side lines) of a status box."""
    inner = BOX_W - 20
    h = 50 + TYPE_ROW                                         # name row, types, HP bar, HP line
    if box.ability:
        h += 16
    if box.details and box.exp_pct is not None:
        h += 6
    rows = _wrap_tags(draw, battle_tags(box.poke), inner, get_font(11))
    h += len(rows) * 18 + (4 if rows else 0)
    sides = _wrap_words(draw, side_lines(box.side), inner, get_font(11, bold=False))
    h += len(sides) * 15 + (2 if sides else 0)
    return h + 8, rows, sides


TYPE_ROW = 18                                                 # the row of type chips under the name


def draw_types(draw, x, y, types, font):
    """The Pokemon's types as small colored chips (its current types: a Terastallized one shows its Tera Type)."""
    for t in types:
        label = t.upper()
        w = int(draw.textlength(label, font=font)) + 10
        draw.rounded_rectangle([x, y, x + w, y + 13], radius=3, fill=tuple(TYPE_COLORS.get(t, (110, 110, 110))) + (235,))
        draw.text((x + 5, y), label, font=font, fill=(255, 255, 255))
        x += w + 4


def draw_statbox(draw, x, y, box, layout):
    height, rows, sides = layout
    poke, inner = box.poke, BOX_W - 20
    draw.rounded_rectangle([x, y, x + BOX_W, y + height], radius=8, fill=BOX_FILL, outline=BOX_LINE, width=1)
    name_f, small, tiny, plain = get_font(15), get_font(12, bold=False), get_font(11), get_font(11, bold=False)

    lvl = f"Lv {poke['level']}"
    lvl_w = draw.textlength(lvl, font=small)
    name = poke["label"]
    while name and draw.textlength(name, font=name_f) > inner - lvl_w - 34:
        name = name[:-1]
    draw.text((x + 10, y + 7), name, font=name_f, fill=TEXT)
    nx = x + 10 + int(draw.textlength(name, font=name_f)) + 5
    gender = poke.get("gender")
    if gender in (GENDER_MALE, GENDER_FEMALE):
        draw.text((nx, y + 8), gender, font=get_font(13), fill=(110, 165, 255) if gender == GENDER_MALE else (255, 130, 180))
        nx += 14
    if poke.get("shiny"):
        draw.polygon(star_points(nx + 6, y + 16, 6, 3, 5), fill=(255, 215, 60))
    draw.text((x + BOX_W - 10 - lvl_w, y + 9), lvl, font=small, fill=MUTED)
    draw_types(draw, x + 10, y + 27, poke.get("types") or [], get_font(10))
    y += TYPE_ROW                                             # everything below moves down by the types row

    pct = max(0.0, min(1.0, poke["current_hp"] / max(1, poke["max_hp"])))
    bx, by, bw = x + 10, y + 29, inner
    draw.rounded_rectangle([bx, by, bx + bw, by + 7], radius=3, fill=(46, 52, 64))
    if pct > 0:
        color = (64, 200, 96) if pct > 0.5 else (232, 184, 48) if pct > 0.2 else (226, 70, 70)
        draw.rounded_rectangle([bx, by, bx + max(4, int(bw * pct)), by + 7], radius=3, fill=color)
    hp = f"{poke['current_hp']}/{poke['max_hp']} HP" if box.details else f"{int(round(pct * 100))}%"
    draw.text((x + 10, y + 39), hp, font=small, fill=TEXT)
    if len(box.party) > 1:                                    # the team, as small balls at the right of the HP line
        r, step = 5, 13
        cx = x + BOX_W - 10 - r - step * (len(box.party) - 1)
        for i, mon in enumerate(box.party):
            draw_ball(draw, cx + i * step, y + 46, mon, r)

    ry = y + 56
    if box.ability:
        text = poke.get("ability") or "-"
        if poke.get("is_hidden_ability") and poke.get("ability") and poke.get("ability") == poke.get("original_ability"):
            text += " (HA)"                                  # its own Hidden Ability (not one gained by Trace, a Mega...)
        if poke.get("ability_suppressed"):
            text += " (off)"
        if box.details:
            text += "  ·  " + (item_name(poke["held_item"]) if poke.get("held_item") else "No item")
        draw.text((x + 10, ry), _fit(draw, text, plain, inner), font=plain, fill=MUTED)
        ry += 16
    if box.details and box.exp_pct is not None:
        draw.rounded_rectangle([x + 10, ry, x + 10 + inner, ry + 2], radius=1, fill=(46, 52, 64))
        if box.exp_pct:
            draw.rounded_rectangle([x + 10, ry, x + 10 + max(3, int(inner * box.exp_pct)), ry + 2], radius=1,
                                   fill=(88, 160, 255))
        ry += 6
    if rows:
        ry += 2
        for row in rows:
            cx = x + 10
            for text, color, w in row:
                draw.rounded_rectangle([cx, ry, cx + w, ry + 15], radius=4, fill=tuple(color) + (230,))
                draw.text((cx + 5, ry + 1), text, font=tiny, fill=(255, 255, 255))
                cx += w + 4
            ry += 18
        ry += 2
    for line in sides:
        draw.text((x + 10, ry), line, font=plain, fill=(214, 190, 120))
        ry += 15


def draw_field_line(draw, field):
    """The weather, terrain, Trick Room and Gravity as one quiet line at the top right."""
    lines = _wrap_words(draw, field_lines(field), 360, get_font(12, bold=False))
    y = 12
    for line in lines:
        font = get_font(12, bold=False)
        w = int(draw.textlength(line, font=font)) + 16
        draw.rounded_rectangle([W - 12 - w, y, W - 12, y + 20], radius=6, fill=BOX_FILL, outline=BOX_LINE, width=1)
        draw.text((W - 12 - w + 8, y + 3), line, font=font, fill=TEXT)
        y += 24


def sprite_variant(frame, poke, fainted):
    """Fainted Pokemon fade out; one flying high or underground (Fly, Dig...) is drawn faint."""
    if fainted:
        return fade_sprite(frame, 0.3)
    if poke.get("invulnerable"):
        return fade_sprite(frame, 0.45)
    return frame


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


BALL_R = 9


def draw_ball(draw, cx, cy, mon, r=BALL_R):
    """One party ball: red and white while the Pokemon can battle (a coloured button if it has a status), grey once fainted."""
    box = [cx - r, cy - r, cx + r, cy + r]
    line = 1 if r < 7 else 2
    if mon["current_hp"] <= 0:                             # fainted: a plain dark dot
        draw.ellipse(box, fill=(70, 76, 90, 235), outline=(110, 116, 130), width=1)
        return
    if r < 7:                                              # small (battle boxes): a clean two-tone dot
        draw.ellipse(box, fill=(240, 240, 240))
        draw.pieslice(box, 180, 360, fill=(222, 58, 58))
        if mon.get("status"):
            draw.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=STATUS_COLORS.get(mon["status"], (255, 255, 255)))
        return
    draw.ellipse(box, fill=(245, 245, 245), outline=(25, 25, 30), width=line)
    draw.pieslice(box, 180, 360, fill=(226, 52, 52), outline=(25, 25, 30), width=line)
    draw.line([(cx - r, cy), (cx + r, cy)], fill=(25, 25, 30), width=line)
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


def render_hall_of_fame(party, sprites, trainer, when):
    """The Hall of Fame: the party that beat the Elite Four and the Champion, on gold, with the trainer and the date.
    Returns a PNG in a BytesIO."""
    img = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(img, "RGBA")
    for y in range(H):                                     # a deep blue to gold glow
        f = y / H
        draw.line([(0, y), (W, y)], fill=(int(24 + 120 * f), int(22 + 80 * f), int(60 - 30 * f), 255))
    for i in range(14):                                    # light rays from the top
        x = 40 + i * 58
        draw.polygon([(W // 2, -40), (x - 10, H), (x + 10, H)], fill=(255, 225, 120, 18))
    title, sub = get_font(34), get_font(16)
    text = "HALL OF FAME"
    draw.text(((W - draw.textlength(text, font=title)) / 2, 22), text, font=title, fill=(255, 214, 80),
              stroke_width=3, stroke_fill=(40, 24, 0))
    line = f"{trainer}  ·  {when}"
    draw.text(((W - draw.textlength(line, font=sub)) / 2, 70), line, font=sub, fill=(255, 255, 255),
              stroke_width=2, stroke_fill=(0, 0, 0))
    party = list(party)[:6]
    cw, ch, gap = 120, 146, 8
    rows = [party[:3], party[3:]] if len(party) > 3 else [party]
    y = 104 if len(rows) == 2 else 180
    k = 0
    for row in rows:
        x0 = (W - (cw * len(row) + gap * (len(row) - 1))) // 2
        for i, mon in enumerate(row):
            _preview_card(img, draw, x0 + i * (cw + gap), y, cw, ch, {**mon, "label": mon.get("nickname") or mon["name"]},
                          sprites[k] if k < len(sprites) else None, False, False)
            k += 1
        y += ch + 14
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


# where each side's field graphics go: (platform centre, scale)
SIDE_SPOTS = {"opp": ((600, 220), 1.0), "player": ((230, 365), 1.45)}
ROCK_SPOTS = ((-112, -52, 1), (104, -34, 2), (-62, 22, 3))         # Stealth Rock: floating around the platform
# Spikes and Toxic Spikes: one caltrop per layer, in a row along the platform's front rim (Spikes from the left,
# Toxic Spikes from the right), so the number of layers can be counted at a glance
CALTROP_ROW = ((-104, 12), (-62, 19), (-21, 23), (21, 23), (62, 19), (104, 12))


def draw_ground_hazards(img, field):
    """Sticky Web and Stealth Rock on each side, under the sprites."""
    for side_name, ((cx, cy), k) in SIDE_SPOTS.items():
        side = field.get("sides", {}).get(side_name) or {}
        if side.get("sticky-web"):
            w = int(200 * k)
            img.alpha_composite(field_art.web(w, int(w * 0.24)), (cx - w // 2, cy - int(w * 0.12)))
        if side.get("stealth-rock"):
            for dx, dy, seed in ROCK_SPOTS:
                r = field_art.rock(seed, int(30 * k), int(30 * k))
                img.alpha_composite(r, (int(cx + dx * k - r.width / 2), int(cy + dy * k - r.height / 2)))


def draw_caltrops(img, field):
    """Spikes / Toxic Spikes: drawn in front of the Pokemon so no layer is ever hidden behind it."""
    for side_name, ((cx, cy), k) in SIDE_SPOTS.items():
        side = field.get("sides", {}).get(side_name) or {}
        spikes, toxic = int(side.get("spikes") or 0), int(side.get("toxic-spikes") or 0)
        spots = [(dx, dy, None) for dx, dy in CALTROP_ROW[:spikes]] + \
                [(dx, dy, field_art.TOXIC) for dx, dy in CALTROP_ROW[::-1][:toxic]]
        for dx, dy, color in spots:
            c = field_art.caltrop(color or (176, 182, 196), int(40 * k), int(32 * k))
            img.alpha_composite(c, (int(cx + dx * k - c.width / 2), int(cy + dy * k - c.height / 2)))


SCREEN_BOXES = {"opp": (505, 58, 190, 190), "player": (98, 150, 264, 255)}


def draw_screens(img, field):
    """Reflect, Light Screen and Aurora Veil: translucent walls in front of the side they protect."""
    for side_name, (x, y, w, h) in SCREEN_BOXES.items():
        side = field.get("sides", {}).get(side_name) or {}
        up = [k for k in ("reflect", "light-screen", "aurora-veil") if side.get(k)]
        for i, kind in enumerate(up):
            img.alpha_composite(field_art.screen(kind, w, h), (x + 8 * i, y + 6 * i))


def reveal_abilities(mons, lines):
    """The rival's ability and held item stay hidden until they show themselves, as in the games. A battle log line
    naming the ability ("Gyarados's Intimidate...", "Gardevoir traced...") marks it as seen for the rest of the battle;
    one naming its item ("Snorlax's Leftovers restored HP", "Pikachu is hurt by its Life Orb", "Heatran floats in the
    air with its Air Balloon", "Gengar obtained Choice Scarf") marks that item (item_revealed = its slug: an item it
    gets later is hidden again until it shows)."""
    from pokebot.items import item_name
    lines = list(lines or ())
    for mon in mons:
        if not mon:
            continue
        label = mon.get("label") or mon.get("name") or ""
        if not mon.get("ability_revealed") and mon.get("ability"):
            marks = (f"{label}'s {mon['ability']}", f"{label} traced ")
            if any(m in line for line in lines for m in marks):
                mon["ability_revealed"] = True
        held = mon.get("held_item")
        if held and mon.get("item_revealed") != held:
            name = item_name(held)
            if any(f"{label}'s {name}" in line or (line.startswith(label) and name in line) for line in lines):
                mon["item_revealed"] = held


def render_battle_scene(player, opp, p_sprite, o_sprite, theme_idx, p_exp_pct, field=None):
    """Returns (BytesIO, extension): a GIF when a sprite is animated, otherwise a PNG."""
    field = field or new_field([player], opp)
    base = get_background(theme_idx).copy().convert("RGBA")
    tint = WEATHER_TINT.get(wx(field))
    if tint:
        base.alpha_composite(Image.new("RGBA", (W, H), tint))
    draw_ground_hazards(base, field)
    hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))            # the boxes: a layer drawn over the sprites
    draw = ImageDraw.Draw(hud, "RGBA")
    pvp = bool(field.get("pvp"))
    parties, sides = field.get("parties", {}), field.get("sides", {})
    opp_box = StatBox(opp, False, ability=not pvp and bool(opp.get("ability_revealed")), party=parties.get("opp", ()),
                      side=sides.get("opp"))
    pl_box = StatBox(player, not pvp, party=parties.get("player", ()), side=sides.get("player"), exp_pct=p_exp_pct)
    opp_l, pl_l = box_layout(draw, opp_box), box_layout(draw, pl_box)
    draw_statbox(draw, 12, 12, opp_box, opp_l)
    draw_statbox(draw, W - BOX_W - 12, H - 12 - pl_l[0], pl_box, pl_l)
    draw_field_line(draw, field)

    o_frames = extract_sprite_frames(o_sprite, 180)
    p_frames = extract_sprite_frames(p_sprite, 210)
    animated = bool((o_sprite and getattr(o_sprite, "is_animated", False)) or (p_sprite and getattr(p_sprite, "is_animated", False)))
    n_frames = min(MAX_GIF_FRAMES, max(len(o_frames), len(p_frames), 1)) if animated else 1
    duration = max(40, min(100, (getattr(o_sprite, "info", {}) or {}).get("duration", 60) or 60))

    compiled = []
    for i in range(n_frames):
        frame = base.copy()
        for poke, frames, anchor, back in ((opp, o_frames, OPP_ANCHOR, False), (player, p_frames, PLAYER_ANCHOR, True)):
            if poke.get("substitute", 0) > 0 and poke["current_hp"] > 0:      # the doll stands in for it
                fr = field_art.substitute(back, 150 if back else 118)
            elif not frames:
                continue
            else:
                fr = sprite_variant(frames[i % len(frames)], poke, poke["current_hp"] <= 0)
            frame.alpha_composite(fr, (max(0, anchor[0] - fr.size[0] // 2), max(0, anchor[1] - fr.size[1])))
        draw_caltrops(frame, field)
        draw_screens(frame, field)
        frame.alpha_composite(hud)
        compiled.append(frame.convert("RGB"))

    buf = io.BytesIO()
    if len(compiled) > 1:
        # one palette for the whole animation, made from the first frame and reused for the others: Pillow would
        # otherwise work out a new one for every frame, the slowest part of a battle picture by far
        first = compiled[0].quantize(colors=256)
        rest = [frame.quantize(palette=first, dither=Image.Dither.NONE) for frame in compiled[1:]]
        first.save(buf, format="GIF", save_all=True, append_images=rest, duration=duration, loop=0, disposal=2)
        ext = "gif"
    else:
        compiled[0].save(buf, format="PNG")
        ext = "png"
    buf.seek(0)
    return buf, ext
