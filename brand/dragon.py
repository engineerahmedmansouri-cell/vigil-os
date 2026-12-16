#!/usr/bin/env python3
"""VIGIL OS - dragon mark directions. Three original silhouettes, judged at 24px.

Flat shapes only, integer pixels at 24, one colour plus one accent.
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

INK_D = (242, 244, 248)
INK_L = (11, 13, 17)
ACC = (255, 106, 0)
BG = (7, 8, 10)
LIGHT = (242, 244, 248)

# --- direction A: the eye -------------------------------------------------
# An almond eye with a vertical slit pupil, and a brow slash above it.
A = [
    ([(2, 13), (7, 8.4), (12, 7.2), (17, 8.4), (22, 13), (17, 17.6), (12, 18.8), (7, 17.6)], "ink"),
    ([(11.1, 9.6), (12.9, 9.6), (13.5, 13), (12.9, 16.4), (11.1, 16.4), (10.5, 13)], "acc"),
    ([(3.2, 5.4), (13.6, 2.2), (14.4, 4.1), (4.0, 7.3)], "acc"),
]

# --- direction B: head in profile, facing right ---------------------------
B = [
    ([(3.4, 8.6), (10.5, 5.2), (15.2, 5.9), (18.6, 8.0), (21.6, 12.2), (18.2, 14.6),
      (16.4, 18.2), (11.0, 18.6), (5.2, 15.6), (3.0, 12.0)], "ink"),
    ([(15.2, 5.9), (17.6, 1.8), (19.4, 6.9)], "acc"),          # horn
    ([(13.2, 9.4), (15.4, 9.4), (15.4, 11.6), (13.2, 11.6)], "acc"),  # eye
    ([(4.6, 12.6), (9.8, 14.6), (9.2, 16.4), (4.2, 14.2)], "bg"),     # jaw notch
]

# --- direction C: coiled body that reads as a shield ----------------------
C = [
    ([(12, 1.8), (21.4, 5.4), (21.4, 12.2), (12, 22.4), (2.6, 12.2), (2.6, 5.4)], "ink"),
    ([(12, 6.2), (17.4, 8.2), (17.4, 11.6), (12, 17.0), (6.6, 11.6), (6.6, 8.2)], "bg"),
    ([(12, 9.0), (14.6, 10.4), (14.6, 12.0), (12, 14.6), (9.4, 12.0), (9.4, 10.4)], "acc"),
]

DIRECTIONS = [("A  THE EYE", A), ("B  HEAD IN PROFILE", B), ("C  COILED SHIELD", C)]


def draw(polys, size, ink, bg, ss=None):
    scale = size / 24.0
    ss = ss or (1 if size == 24 else 8)
    W = int(24 * ss)
    img = Image.new("RGBA", (W, W), bg + (255,) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for pts, key in polys:
        col = ink if key == "ink" else ACC if key == "acc" else bg
        if col is None:
            continue
        d.polygon([(x * ss, y * ss) for x, y in pts], fill=col + (255,))
    if ss == 1:
        return img
    return img.resize((size, size), Image.LANCZOS)


def sheet():
    ROW = 210
    W, H = 940, 100 + ROW * 3 + 20
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 16)
    fl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
    d.text((40, 28), "VIGIL OS — DRAGON DIRECTIONS", font=ft, fill=(232, 236, 242))
    d.text((40, 50), "24 actual · same 24 at 8x · 48 · 128 · on light", font=fl, fill=(120, 126, 136))
    y = 100
    for label, polys in DIRECTIONS:
        d.text((40, y + 92), label, font=fl, fill=(158, 164, 174))
        d.line([40, y + ROW - 14, W - 40, y + ROW - 14], fill=(26, 30, 36), width=1)
        m = draw(polys, 24, INK_D, BG, ss=1)
        img.paste(m, (240, y + 82), m)
        big = m.resize((192, 192), Image.NEAREST)
        img.paste(big, (290, y + 0), big)
        for i, s in enumerate((48, 128)):
            mm = draw(polys, s, INK_D, BG)
            img.paste(mm, (510 + i * 150, y + 100 - s // 2), mm)
        d.rectangle([810, y + 52, 900, y + 148], fill=LIGHT)
        for i, s in enumerate((48,)):
            mm = draw(polys, s, INK_L, LIGHT)
            img.paste(mm, (810 + 50 - s // 2, y + 100 - s // 2), mm)
        y += ROW
    return img


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
    os.makedirs(out, exist_ok=True)
    sheet().save(os.path.join(out, "dragon-directions.png"))
    print("wrote", out)
