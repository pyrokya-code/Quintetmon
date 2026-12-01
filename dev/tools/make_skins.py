"""Draws the battle pass skins (first drafts, meant to be touched up in LibreSprite / Piskel) from Showdown's Gen 5
sprites:  python dev/tools/make_skins.py <folder with cinderace-gen5.png, cinderace-gen5-back.png, corviknight-...>
Writes pokebot/activity/skins/<skin>-front.png and -back.png."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[2] / "pokebot" / "activity" / "skins"
SKY, SKY_SHADE = (117, 170, 219), (86, 136, 186)
WHITE = {(248, 248, 248), (252, 252, 252)}
WHITE_SHADE = {(190, 182, 183)}
RED = {(222, 72, 29), (175, 39, 20)}
RED_SHADE = {(115, 26, 13)}
SHORTS, SHORTS_SHADE = (44, 44, 54), (26, 26, 32)
OUTLINE = (16, 16, 16)


def recolor(im, box, red_from_y, stripe=3):
    """Argentina's shirt: sky-blue stripes on the white of the chest (box), black shorts below red_from_y."""
    px = im.load()
    x0, y0, x1, y1 = box
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if not a:
                continue
            c = (r, g, b)
            if x0 <= x <= x1 and y0 <= y <= y1 and ((x - x0) // stripe) % 2 == 0:
                if c in WHITE:
                    px[x, y] = (*SKY, 255)
                elif c in WHITE_SHADE:
                    px[x, y] = (*SKY_SHADE, 255)
            if y >= red_from_y:
                if c in RED:
                    px[x, y] = (*SHORTS, 255)
                elif c in RED_SHADE:
                    px[x, y] = (*SHORTS_SHADE, 255)
    return im


DIGITS = {"1": ["01", "11", "01", "01", "01"], "0": ["111", "101", "101", "101", "111"]}


def number(im, text, x, y, color=OUTLINE):
    px = im.load()
    for ch in text:
        rows = DIGITS[ch]
        for dy, row in enumerate(rows):
            for dx, bit in enumerate(row):
                if bit == "1":
                    px[x + dx, y + dy] = (*color, 255)
        x += len(rows[0]) + 1


def gaucho(im, head_x, head_y, scarf_box):
    """A gaucho's flat-brimmed hat (chambergo) on the head and a red neck scarf (panuelo) painted over the body only."""
    body = im.copy()
    d = ImageDraw.Draw(im)
    brown, brown_dark, band, line = (96, 62, 38, 255), (66, 42, 26, 255), (20, 20, 20, 255), (1, 1, 1, 255)
    d.rectangle([head_x - 7, head_y - 6, head_x + 7, head_y], fill=brown, outline=line)          # crown
    d.line([head_x - 6, head_y - 5, head_x + 6, head_y - 5], fill=brown_dark)
    d.line([head_x - 6, head_y - 1, head_x + 6, head_y - 1], fill=band)                         # hat band
    d.rectangle([head_x - 12, head_y, head_x + 12, head_y + 2], fill=brown, outline=line)        # brim
    red, red_dark, dot = (205, 30, 30, 255), (140, 16, 16, 255), (240, 240, 240, 255)
    x0, y0, x1, y1 = scarf_box
    px, src = im.load(), body.load()
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if src[x, y][3]:                     # only where the bird is: it follows the neck
                edge = y in (y0, y1)
                px[x, y] = red_dark if edge else (dot if (x + y) % 4 == 0 else red)
    return im


def main(src):
    src = Path(src)
    OUT.mkdir(parents=True, exist_ok=True)
    front = recolor(Image.open(src / "cinderace-gen5.png").convert("RGBA"), (38, 37, 56, 52), 53)
    front.save(OUT / "messi-front.png")
    back = recolor(Image.open(src / "cinderace-gen5-back.png").convert("RGBA"), (38, 40, 51, 53), 50)
    number(back, "10", 41, 44, color=(20, 40, 90))
    back.save(OUT / "messi-back.png")
    corv = Image.open(src / "corviknight-gen5.png").convert("RGBA")
    gaucho(corv, 40, 20, (31, 32, 52, 36)).save(OUT / "gaucho-front.png")
    corv_b = Image.open(src / "corviknight-gen5-back.png").convert("RGBA")
    gaucho(corv_b, 70, 23, (58, 33, 76, 37)).save(OUT / "gaucho-back.png")
    print("written to", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
