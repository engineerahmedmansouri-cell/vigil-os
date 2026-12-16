#!/usr/bin/env python3
"""VIGIL OS — mark exploration. Four flat squares, one accent, one distinguishing move.
Renders every variant at the sizes that matter, plus 24px magnified 8x so the move is judgeable."""
import os
from PIL import Image, ImageDraw, ImageFont

INK_DARK_BG = (242, 244, 248)
INK_LIGHT_BG = (11, 13, 17)
ACCENT = (255, 106, 0)
BG = (7, 8, 10)
LIGHT = (242, 244, 248)

# each variant returns a list of (x, y, w, h, colour_key) on a 24 unit grid
def v_base():
    s, g = 11, 2
    return [((0, 0, s, s), "ink"), ((13, 0, s, s), "accent"),
            ((0, 13, s, s), "ink"), ((13, 13, s, s), "ink")], []

def v_notch():
    s, g = 11, 2
    rects = [((0, 0, s, s), "ink"), ((13, 0, s, s), "accent"),
             ((0, 13, s, s), "ink"), ((13, 13, s, s), "ink")]
    return rects, [(19, 6, 5, 5)]          # cut from the accent's outer corner

def v_slit():
    s, g = 10, 4
    return [((0, 0, s, s), "ink"), ((14, 0, s, s), "accent"),
            ((0, 14, s, s), "ink"), ((14, 14, s, s), "ink")], []

def v_step():
    s = 10
    return [((0, 0, s, s), "ink"), ((14, 2, s, s), "accent"),
            ((0, 12, s, s), "ink"), ((14, 14, s, s), "ink")], []

def v_chamfer():
    s, g = 11, 2
    return [((0, 0, s, s), "ink"), ((13, 0, s, s), "accent"),
            ((0, 13, s, s), "ink"), ((13, 13, s, s), "ink")], [(19, 19, 5, 5)]

VARIANTS = [("BASE  (no move)", v_base), ("A  NOTCH", v_notch),
            ("B  SLIT", v_slit), ("C  STEP", v_step), ("D  CHAMFER", v_chamfer)]

def draw(size, variant, ink, bg=None, ss=None):
    rects, cuts = variant()
    scale = size / 24.0
    if size in (24, 48, 96, 192):        # integer-friendly: draw direct at 24, supersample otherwise
        pass
    ss = ss or (8 if scale != 1 else 1)
    W = 24 * ss
    img = Image.new("RGBA", (W, W), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for (x, y, w, h), key in rects:
        c = ink if key == "ink" else ACCENT
        d.rectangle([x * ss, y * ss, (x + w) * ss - 1, (y + h) * ss - 1], fill=c + (255,))
    for (x, y, w, h) in cuts:
        d.rectangle([x * ss, y * ss, (x + w) * ss - 1, (y + h) * ss - 1], fill=(bg or (0, 0, 0, 0)))
    if ss == 1:
        return img
    return img.resize((size, size), Image.LANCZOS)

def sheet():
    ROW = 205
    W = 900
    H = 96 + ROW * len(VARIANTS)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 16)
    f_lab = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
    d.text((40, 28), "VIGIL OS — MARK VARIANTS", font=f_title, fill=(232, 236, 242))
    d.text((40, 50), "left: 24px actual · middle: the same 24px at 8x · right: 24 and 48 on light", font=f_lab, fill=(120, 126, 136))

    y = 96
    for label, variant in VARIANTS:
        d.text((40, y + 92), label, font=f_lab, fill=(158, 164, 174))
        d.line([40, y + ROW - 14, W - 40, y + ROW - 14], fill=(26, 30, 36), width=1)
        m = draw(24, variant, INK_DARK_BG, bg=BG, ss=1)
        img.paste(m, (200, y + 84), m)
        big = draw(24, variant, INK_DARK_BG, bg=BG, ss=1).resize((192, 192), Image.NEAREST)
        img.paste(big, (250, y + 2), big)
        lx = 500
        d.rectangle([lx, y + 48, lx + 300, y + 148], fill=LIGHT)
        for i, sz in enumerate((24, 48)):
            mm = draw(sz, variant, INK_LIGHT_BG, bg=LIGHT)
            img.paste(mm, (lx + 48 + i * 110, y + 98 - sz // 2), mm)
        y += ROW
    return img

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
    os.makedirs(out, exist_ok=True)
    sheet().save(os.path.join(out, "mark-variants.png"))
    for label, v in VARIANTS:
        name = label.split()[0].lower() if label.startswith("BASE") else label.split()[1].lower()
        for s in (24, 48, 128, 256):
            draw(s, v, INK_DARK_BG, bg=BG).save(os.path.join(out, f"mark-{name}-{s}.png"))
    print("wrote", out)
