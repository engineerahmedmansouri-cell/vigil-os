#!/usr/bin/env python3
"""Generate the VIGIL OS wallpaper (1920x1080).

Composition: near-black field, a 64px instrument grid, the mark as a ghost on
the right, and the wordmark block bottom-left. Nothing in the centre, so the
desktop stays readable with windows open.

Fonts: Inter (UI) and JetBrains Mono (labels) - both ship in Debian as
fonts-inter and fonts-jetbrains-mono (see packages-desktop.txt).
"""
import sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
BG_TOP, BG_BOT = (6, 8, 11), (10, 13, 18)
GRID = (15, 19, 25)
TEXT, DIM, FAINT = (242, 244, 248), (124, 134, 151), (69, 76, 90)
ACCENT = (255, 106, 0)  # brand.conf COLOR_ACCENT

INTER = "/usr/share/fonts/truetype/inter/Inter-SemiBold.ttf"
INTER_M = "/usr/share/fonts/truetype/inter/Inter-Medium.ttf"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf"
MONO_M = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf"
MARK = "brand/dist/mark-256.png"


def load(path, size, fallback="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.truetype(fallback, size)


def tracked(draw, xy, text, font, fill, tracking=0):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking
    return x


def main(out):
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):  # vertical gradient
        t = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
    for x in range(0, W, 64):  # instrument grid
        d.line([(x, 0), (x, H)], fill=GRID)
    for y in range(0, H, 64):
        d.line([(0, y), (W, y)], fill=GRID)

    # the mark as a flat ghost: single colour, alpha only, no brand colour inside it
    src = Image.open(MARK).convert("RGBA").resize((1220, 1220), Image.LANCZOS)
    ghost = Image.new("RGBA", src.size, (18, 22, 29, 255))
    ghost.putalpha(src.getchannel("A").point(lambda v: int(v * 0.30)))
    img.paste(ghost, (1010, -60), ghost)

    x0 = 96
    d.rectangle([x0, 792, x0 + 44, 795], fill=ACCENT)  # accent rule above the wordmark
    f_word = load(INTER, 58)
    end = tracked(d, (x0, 820), "VIGIL", f_word, TEXT, tracking=12)
    d.text((end + 14, 845), "OS", font=load(INTER_M, 22), fill=ACCENT)

    d.rectangle([x0, 918, x0 + 96, 919], fill=(38, 44, 54))
    tracked(d, (x0, 936), "SECURITY ENGINEERING", load(MONO_M, 14), DIM, tracking=6)
    tracked(d, (x0, 972), "DEBIAN 13 TRIXIE   /   BUILD 0.1", load(MONO, 12), FAINT, tracking=3)

    img.save(out, "PNG")
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "configs/desktop/usr/share/backgrounds/vigil/wallpaper-1920x1080.png")
