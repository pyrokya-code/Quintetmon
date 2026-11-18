"""Field graphics drawn by the bot itself (no third-party art): the entry hazards, the screens and the Substitute doll,
in a plain, shaded style that sits well next to the sprites.

Every piece is drawn at SS times its size and scaled down (smooth edges, soft shading), then cached: a battle image
only pastes ready-made pictures. rendering.render_battle_scene places them on the field.
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFilter

SS = 4                                   # supersampling factor
_CACHE = {}


def _cached(key, make):
    if key not in _CACHE:
        _CACHE[key] = make()
    return _CACHE[key]


def _down(img, size):
    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
    return img.resize(size, resample)


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------------------------------------- Stealth Rock
def rock(seed, w=34, h=34):
    """A pointed, faceted rock: light top faces, dark lower faces, a thin dark rim."""
    def make():
        rnd = random.Random(seed)
        W, H = w * SS, h * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx, cy = W / 2, H * 0.56
        n = 7
        pts = []
        for k in range(n):
            a = -math.pi / 2 + 2 * math.pi * k / n + rnd.uniform(-0.25, 0.25)
            r = (0.46 if k == 0 else rnd.uniform(0.30, 0.42)) * min(W, H)
            pts.append((cx + r * math.cos(a) * 0.9, cy + r * math.sin(a) * (1.25 if k == 0 else 0.85)))
        light, dark = (196, 176, 146), (78, 64, 52)
        for k in range(n):                                   # one triangle per face, shaded by the face's direction
            p1, p2 = pts[k], pts[(k + 1) % n]
            mid_y = (p1[1] + p2[1]) / 2 - cy
            t = max(0.0, min(1.0, 0.5 + mid_y / (H * 0.5)))
            d.polygon([(cx, cy - H * 0.06), p1, p2], fill=_mix(light, dark, t) + (255,))
        d.polygon(pts, outline=(52, 42, 34, 255), width=SS)
        d.line([(cx, cy - H * 0.06), pts[0]], fill=_mix(light, (255, 255, 255), 0.4) + (200,), width=SS)
        img = img.filter(ImageFilter.GaussianBlur(SS * 0.3))
        return _down(img, (w, h))
    return _cached(("rock", seed, w, h), make)


# ---------------------------------------------------------------------------------------------- Spikes / Toxic Spikes
def caltrop(color=(170, 176, 190), w=22, h=18):
    """A metal caltrop seen slightly from above: four shaded spikes around a hub, with a soft shadow."""
    def make():
        W, H = w * SS, h * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx, cy = W / 2, H * 0.62
        d.ellipse([cx - W * 0.42, cy + H * 0.08, cx + W * 0.42, cy + H * 0.34], fill=(0, 0, 0, 70))
        dark, light = _mix(color, (20, 20, 30), 0.55), _mix(color, (255, 255, 255), 0.45)
        spikes = ((-0.40, 0.12), (0.40, 0.12), (0.0, 0.30), (0, -0.50))      # the upright one is drawn last
        for i, (dx, dy) in enumerate(spikes):
            tip = (cx + dx * W, cy + dy * H)
            ang = math.atan2(tip[1] - cy, tip[0] - cx) + math.pi / 2
            ox, oy = math.cos(ang) * W * 0.14, math.sin(ang) * W * 0.14
            d.polygon([(cx + ox, cy + oy), tip, (cx - ox, cy - oy)], fill=(light if i == 3 else color) + (255,))
            d.polygon([(cx, cy), tip, (cx - ox, cy - oy)], fill=dark + (255,))
        d.ellipse([cx - W * 0.09, cy - W * 0.09, cx + W * 0.09, cy + W * 0.09], fill=light + (255,))
        return _down(img.filter(ImageFilter.GaussianBlur(SS * 0.25)), (w, h))
    return _cached(("caltrop", color, w, h), make)


TOXIC = (104, 28, 140)


# ---------------------------------------------------------------------------------------------- Sticky Web
def web(w, h):
    """A thin silk web lying on the platform (an ellipse in perspective)."""
    def make():
        W, H = w * SS, h * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cx, cy = W / 2, H / 2
        silk = (245, 245, 255, 150)
        spokes = 10
        for k in range(spokes):
            a = 2 * math.pi * k / spokes
            d.line([(cx, cy), (cx + math.cos(a) * W * 0.48, cy + math.sin(a) * H * 0.48)], fill=silk, width=SS)
        for ring in range(1, 6):
            r = ring / 5.6
            pts = [(cx + math.cos(2 * math.pi * k / spokes) * W * 0.48 * r,
                    cy + math.sin(2 * math.pi * k / spokes) * H * 0.48 * r) for k in range(spokes)]
            d.line(pts + [pts[0]], fill=silk, width=SS)
        return _down(img, (w, h))
    return _cached(("web", w, h), make)


# ---------------------------------------------------------------------------------------------- screens
SCREEN_COLORS = {"reflect": (226, 230, 238), "light-screen": (255, 128, 178), "aurora-veil": (120, 230, 220)}


def screen(kind, w, h):
    """A translucent wall: faint tinted glass, brighter edges and one diagonal sheen."""
    def make():
        color = SCREEN_COLORS[kind]
        W, H = w * SS, h * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        r = 10 * SS
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=color + (38,))
        d.rounded_rectangle([SS, SS, W - 1 - SS, H - 1 - SS], radius=r, outline=color + (150,), width=2 * SS)
        sheen = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sheen)
        sd.polygon([(W * 0.18, 0), (W * 0.34, 0), (W * 0.10, H), (-W * 0.06, H)], fill=(255, 255, 255, 46))
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=255)
        img.alpha_composite(Image.composite(sheen, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask))
        return _down(img, (w, h))
    return _cached(("screen", kind, w, h), make)


# ---------------------------------------------------------------------------------------------- Substitute
def substitute(back=False, size=120):
    """The Substitute: an original plush doll in the "fumo" style (big round head, small sitting body): a short mint
    bob with a yellow star clip and a navy dress. `back` draws it from behind (your own side)."""
    def make():
        W = H = size * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        line = SS * 2
        skin, hair, hair_dk = (255, 228, 212), (150, 222, 196), (104, 180, 154)
        navy, collar, shoe, rim, star = (52, 70, 128), (246, 246, 250), (70, 52, 44), (60, 70, 86), (255, 210, 70)

        def ell(box, fill, outline=rim, width=line):
            d.ellipse([W * box[0], H * box[1], W * box[2], H * box[3]], fill=fill + (255,), outline=outline + (255,),
                      width=width)

        d.ellipse([W * 0.20, H * 0.90, W * 0.80, H * 0.99], fill=(0, 0, 0, 60))                    # shadow
        # sitting body: dress with a white collar, arms, shoes
        ell((0.27, 0.58, 0.73, 0.94), navy)
        if not back:
            d.polygon([(W * 0.36, H * 0.62), (W * 0.50, H * 0.70), (W * 0.64, H * 0.62)], fill=collar + (255,),
                      outline=rim + (255,))
        ell((0.20, 0.64, 0.34, 0.82), skin)
        ell((0.66, 0.64, 0.80, 0.82), skin)
        ell((0.32, 0.86, 0.46, 0.96), shoe)
        ell((0.54, 0.86, 0.68, 0.96), shoe)
        # head with a short bob
        ell((0.13, 0.10, 0.87, 0.66), hair)                                   # the bob, a little wider than the face
        if back:
            d.chord([W * 0.13, H * 0.10, W * 0.87, H * 0.66], 15, 165, fill=hair_dk + (255,))
            d.ellipse([W * 0.13, H * 0.10, W * 0.87, H * 0.66], outline=rim + (255,), width=line)
        else:
            ell((0.22, 0.24, 0.78, 0.68), skin)                               # the face, framed by the bob
            d.chord([W * 0.20, H * 0.16, W * 0.80, H * 0.62], 180, 360, fill=hair + (255,))   # straight fringe
            d.line([(W * 0.22, H * 0.39), (W * 0.78, H * 0.39)], fill=hair_dk + (255,), width=SS)
            for ex in (0.38, 0.62):                                           # round eyes, blush, a small smile
                ell((ex - 0.05, 0.44, ex + 0.05, 0.55), (60, 96, 140), (40, 50, 70), SS)
                ell((ex - 0.026, 0.455, ex - 0.002, 0.485), (255, 255, 255), (255, 255, 255), 1)
                d.ellipse([W * (ex - 0.055), H * 0.565, W * (ex + 0.035), H * 0.595], fill=(255, 160, 170, 140))
            d.arc([W * 0.46, H * 0.55, W * 0.54, H * 0.60], 20, 160, fill=rim + (255,), width=SS)
        # a yellow star clip on one side of the hair
        d.polygon([(W * x, H * y) for x, y in _star(0.76 if not back else 0.24, 0.24, 0.07, 0.03)],
                  fill=star + (255,), outline=(180, 130, 30, 255))
        return _down(img.filter(ImageFilter.GaussianBlur(SS * 0.25)), (size, size))
    return _cached(("substitute", back, size), make)


def _star(cx, cy, r_out, r_in, n=5):
    pts = []
    for k in range(n * 2):
        r = r_out if k % 2 == 0 else r_in
        a = math.pi * k / n - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts
