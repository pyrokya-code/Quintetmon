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
    """The Substitute doll: a stitched cloth figure with a big round head, two pointed ears and a small body.
    `back` draws it from behind (your own side)."""
    def make():
        W = H = size * SS
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cloth, shade, rim = (226, 206, 168), (186, 162, 124), (92, 74, 54)
        # shadow
        d.ellipse([W * 0.24, H * 0.88, W * 0.76, H * 0.98], fill=(0, 0, 0, 60))
        # body
        d.ellipse([W * 0.30, H * 0.52, W * 0.70, H * 0.94], fill=cloth + (255,), outline=rim + (255,), width=2 * SS)
        d.ellipse([W * 0.30, H * 0.70, W * 0.70, H * 0.94], fill=shade + (255,))
        d.ellipse([W * 0.30, H * 0.52, W * 0.70, H * 0.94], outline=rim + (255,), width=2 * SS)
        # ears
        for side in (-1, 1):
            ex = W / 2 + side * W * 0.17
            d.polygon([(ex - W * 0.08, H * 0.24), (ex + side * W * 0.05, H * 0.03), (ex + W * 0.08, H * 0.24)],
                      fill=cloth + (255,), outline=rim + (255,))
        # head
        d.ellipse([W * 0.22, H * 0.12, W * 0.78, H * 0.62], fill=cloth + (255,), outline=rim + (255,), width=2 * SS)
        d.chord([W * 0.22, H * 0.12, W * 0.78, H * 0.62], 20, 160, fill=shade + (255,))
        d.ellipse([W * 0.22, H * 0.12, W * 0.78, H * 0.62], outline=rim + (255,), width=2 * SS)
        if not back:
            for side in (-1, 1):                              # eyes, and a stitched mouth
                ex = W / 2 + side * W * 0.11
                d.ellipse([ex - W * 0.035, H * 0.31, ex + W * 0.035, H * 0.40], fill=(40, 30, 26, 255))
                d.ellipse([ex - W * 0.012, H * 0.32, ex + W * 0.012, H * 0.345], fill=(255, 255, 255, 230))
            d.arc([W * 0.40, H * 0.40, W * 0.60, H * 0.50], 20, 160, fill=rim + (255,), width=SS * 2)
            for k in range(4):
                x = W * (0.42 + 0.05 * k)
                d.line([(x, H * 0.465), (x, H * 0.505)], fill=rim + (255,), width=SS)
        else:                                                 # the seam down the back of its head
            d.line([(W / 2, H * 0.14), (W / 2, H * 0.58)], fill=rim + (200,), width=SS * 2)
            for k in range(5):
                y = H * (0.20 + 0.08 * k)
                d.line([(W / 2 - W * 0.02, y), (W / 2 + W * 0.02, y)], fill=rim + (200,), width=SS)
        return _down(img.filter(ImageFilter.GaussianBlur(SS * 0.2)), (size, size))
    return _cached(("substitute", back, size), make)


def mega_stone(size=96):
    """A custom Mega Stone with no base stone to borrow a picture from: a glowing orb with the Mega symbol (a twisted
    double helix), a golden aura and sparks - it should look like the strongest thing in the bag."""
    def make():
        n = size * SS
        img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        c, r = n / 2, n * 0.30
        aura = Image.new("RGBA", (n, n), (0, 0, 0, 0))                     # the aura: gold into violet, blurred
        ad = ImageDraw.Draw(aura)
        for k in range(14, 0, -1):
            t = k / 14
            col = _mix((255, 214, 90), (170, 70, 255), t) + (int(120 * (1 - t) + 30),)
            rr = r * (1 + 0.45 * t)
            ad.ellipse((c - rr, c - rr, c + rr, c + rr), fill=col)
        img.alpha_composite(aura.filter(ImageFilter.GaussianBlur(n * 0.04)))
        d = ImageDraw.Draw(img)
        for k in range(10):                                                # rays of light
            a = k * math.pi / 5 + math.pi / 10
            x1, y1 = c + math.cos(a) * r * 1.05, c + math.sin(a) * r * 1.05
            x2, y2 = c + math.cos(a) * r * 1.55, c + math.sin(a) * r * 1.55
            d.line((x1, y1, x2, y2), fill=(255, 240, 170, 200), width=max(2, n // 90))
        orb = Image.new("RGBA", (n, n), (0, 0, 0, 0))                      # the orb: deep violet with a bright core
        od = ImageDraw.Draw(orb)
        for k in range(24, 0, -1):
            t = k / 24
            col = _mix((255, 245, 200), (90, 20, 160), t)
            rr = r * t
            ox, oy = c - r * 0.18 * (1 - t), c - r * 0.22 * (1 - t)
            od.ellipse((ox - rr, oy - rr, ox + rr, oy + rr), fill=col + (255,))
        img.alpha_composite(orb)
        d = ImageDraw.Draw(img)
        d.ellipse((c - r, c - r, c + r, c + r), outline=(255, 215, 80, 255), width=max(3, n // 60))
        # the Mega symbol: two strands twisting around each other, with rungs
        pts_a, pts_b = [], []
        for i in range(41):
            t = i / 40
            y = c - r * 0.62 + t * r * 1.24
            x = c + math.sin(t * math.pi * 2.2) * r * 0.32
            pts_a.append((x, y))
            pts_b.append((2 * c - x, y))
        for i in range(4, 40, 6):
            d.line((pts_a[i], pts_b[i]), fill=(255, 250, 220, 230), width=max(2, n // 110))
        for pts, col in ((pts_a, (255, 120, 60, 255)), (pts_b, (90, 200, 255, 255))):
            d.line(pts, fill=col, width=max(3, n // 45), joint="curve")
        rng = random.Random(7)                                             # sparks around it
        for _ in range(9):
            a, dist = rng.random() * 2 * math.pi, r * (1.15 + rng.random() * 0.3)
            x, y, s = c + math.cos(a) * dist, c + math.sin(a) * dist, n * (0.012 + rng.random() * 0.014)
            d.polygon([(x, y - s * 2.4), (x + s * 0.6, y), (x, y + s * 2.4), (x - s * 0.6, y)], fill=(255, 250, 210, 255))
            d.polygon([(x - s * 2.4, y), (x, y - s * 0.6), (x + s * 2.4, y), (x, y + s * 0.6)], fill=(255, 250, 210, 255))
        return _down(img, (size, size))
    return _cached(("mega-stone", size), make)
