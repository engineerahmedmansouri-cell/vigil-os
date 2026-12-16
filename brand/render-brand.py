#!/usr/bin/env python3
"""VIGIL OS brand renderer.

Mark: four flat squares on a 24 unit grid (square 11, gap 2), three in ink,
the top-right one in the accent. 24px is drawn on exact integer pixels with
no antialiasing - the way a real icon renders.

Lockup: the name in the UI face (Inter Black) with the OS suffix small beside it.

  python3 render-brand.py          # writes ./dist
  python3 render-brand.py --check  # prints the resolved strings only
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")
# mark geometry per variant: (square, gap, offsets) on the 24 unit grid
VARIANTS = {
    "base":    (11, 2, ((0, 0), (13, 0), (0, 13), (13, 13))),
    "slit":    (10, 4, ((0, 0), (14, 0), (0, 14), (14, 14))),
    "notch":   (11, 2, ((0, 0), (13, 0), (0, 13), (13, 13))),
    "step":    (10, 2, ((0, 0), (14, 2), (0, 12), (14, 14))),
    "chamfer": (11, 2, ((0, 0), (13, 0), (0, 13), (13, 13))),
}
SQ, GAP = 11, 2          # default, overwritten from brand.conf

def load_conf():
    c = {}
    for line in open(os.path.join(HERE, "brand.conf"), encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.split(" #")[0].strip().strip('"')
        c[k.strip()] = v
    return c

def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

_GEO = {"sq": 11, "offs": ((0, 0), (13, 0), (0, 13), (13, 13)), "variant": "base"}

def set_variant(name):
    sq, gap, offs = VARIANTS.get(name, VARIANTS["base"])
    _GEO.update(sq=sq, offs=offs, variant=name)

def cells(ink, accent):
    o = _GEO["offs"]
    return [(o[0], ink), (o[1], accent), (o[2], ink), (o[3], ink)]

def cuts():
    v, sq = _GEO["variant"], _GEO["sq"]
    if v == "notch":
        return [(19, 6, 5, 5)]
    if v == "chamfer":
        return [(19, 19, 5, 5)]
    return []

def mark_png(size, ink, accent, bg=None):
    sq = _GEO["sq"]
    ss = 1 if size == 24 else 8
    W = 24 * ss
    img = Image.new("RGBA", (W, W), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for (x, y), c in cells(ink, accent):
        d.rectangle([x * ss, y * ss, (x + sq) * ss - 1, (y + sq) * ss - 1], fill=c + (255,))
    for (x, y, w, h) in cuts():
        d.rectangle([x * ss, y * ss, (x + w) * ss - 1, (y + h) * ss - 1], fill=(bg or (0, 0, 0, 0)))
    if size == 24:
        return img
    return img.resize((size, size), Image.LANCZOS)

def mark_svg(ink, accent):
    c, a = "#%02X%02X%02X" % ink, "#%02X%02X%02X" % accent
    sq = _GEO["sq"]
    o = _GEO["offs"]
    cols = [c, a, c, c]
    body = "".join(
        f'  <rect x="{x}" y="{y}" width="{sq}" height="{sq}" fill="{cols[i]}"/>\n'
        for i, (x, y) in enumerate(o))
    for (x, y, w, h) in cuts():
        body += f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#000000" fill-opacity="0"/>\n'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">\n{body}</svg>\n'

def font(weight, size):
    p = os.path.join(HERE, "fonts", f"Inter-{weight}.ttf")
    if not os.path.exists(p):
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(p, size)

def _tracked(d, text, f, x, y, fill, tracking):
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += (f.getbbox(ch)[2] - f.getbbox(ch)[0]) + tracking
    return x

def _tracked_w(text, f, tracking):
    return sum((f.getbbox(ch)[2] - f.getbbox(ch)[0]) for ch in text) + tracking * (len(text) - 1)

def lockup_png(name, suffix, ink, accent, size=96):
    f = font("Black", size)
    fs = font("SemiBold", int(size * 0.30))
    track = int(size * -0.028)
    track_s = int(size * 0.06)
    wn = _tracked_w(name, f, track)
    ws = _tracked_w(suffix, fs, track_s)
    gap = int(size * 0.22)
    W = int(wn + gap + ws) + 8
    H = int(size * 1.42)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base_y = int(size * 1.02)
    _tracked(d, name, f, 4, base_y - f.getbbox("H")[3], ink + (255,), track)
    _tracked(d, suffix, fs, 4 + wn + gap, base_y - fs.getbbox("H")[3], accent + (255,), track_s)
    return img.crop(img.getbbox())

def proof(conf, name, suffix, ink_d, ink_l, accent, bg):
    W, H = 1280, 660
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    mono = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 15)
    lab = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13)
    light = (242, 244, 248)

    d.text((48, 32), f"{name} {suffix} — MARK + WORDMARK", font=mono, fill=(232, 236, 242))
    d.text((48, 54), "four flat squares · three ink + one accent · integer pixels at 24", font=lab, fill=(120, 126, 136))

    x, y = 48, 96
    for s in (24, 32, 48, 64, 128):
        m = mark_png(s, ink_d, accent)
        img.paste(m, (x, y + (128 - s) // 2), m)
        d.text((x, y + 140), f"{s}px", font=lab, fill=(120, 126, 136))
        x += s + 56
    d.line([48, 262, 1232, 262], fill=(38, 43, 51), width=1)

    d.text((48, 284), "24px, actual size", font=lab, fill=(120, 126, 136))
    m24 = mark_png(24, ink_d, accent)
    img.paste(m24, (48, 308), m24)
    d.text((48, 352), "the same 24px at 8x:", font=lab, fill=(120, 126, 136))
    big = m24.resize((192, 192), Image.NEAREST)
    img.paste(big, (48, 378), big)

    d.rectangle([330, 296, 550, 428], fill=light)
    for i, s in enumerate((24, 48)):
        m = mark_png(s, ink_l, accent)
        img.paste(m, (368 + i * 84, 362 - s // 2), m)
    d.text((330, 444), "on light — ink flips", font=lab, fill=(120, 126, 136))

    lk = lockup_png(name, suffix, light, accent, 96)
    maxw = 1232 - 600
    if lk.width > maxw:
        lk = lk.resize((maxw, int(lk.height * maxw / lk.width)), Image.LANCZOS)
    img.paste(lk, (600, 300), lk)
    d.text((600, 444), "lockup: name + OS suffix", font=lab, fill=(120, 126, 136))

    d.text((48, 610), f"ink {conf['COLOR_INK_ON_DARK']} / {conf['COLOR_INK_ON_LIGHT']}   accent {conf['COLOR_ACCENT']}   CLI: {conf['BRAND_CLI']}",
           font=lab, fill=(110, 116, 126))
    return img

def main():
    c = load_conf()
    name, suffix = c["BRAND_NAME"], c.get("BRAND_OS_SUFFIX", "OS")
    ink_d, ink_l = rgb(c["COLOR_INK_ON_DARK"]), rgb(c["COLOR_INK_ON_LIGHT"])
    accent, bg = rgb(c["COLOR_ACCENT"]), rgb(c["COLOR_BG"])
    full = f"{name} {suffix}".strip()
    set_variant(c.get("MARK_VARIANT", "base"))

    if "--check" in sys.argv:
        print("NAME:", full, "| CLI:", c["BRAND_CLI"], "| ID:", c["BRAND_CLI"])
        return 0

    os.makedirs(DIST, exist_ok=True)
    open(os.path.join(DIST, "mark.svg"), "w").write(mark_svg(ink_d, accent))
    open(os.path.join(DIST, "mark-on-light.svg"), "w").write(mark_svg(ink_l, accent))
    open(os.path.join(DIST, "mark-mono.svg"), "w").write(mark_svg(ink_d, ink_d))
    for s in (24, 32, 48, 64, 128, 256):
        mark_png(s, ink_d, accent).save(os.path.join(DIST, f"mark-{s}.png"))
        mark_png(s, ink_l, accent).save(os.path.join(DIST, f"mark-on-light-{s}.png"))
        mark_png(s, ink_d, ink_d).save(os.path.join(DIST, f"mark-mono-{s}.png"))
    lockup_png(name, suffix, ink_d, accent, 128).save(os.path.join(DIST, "lockup.png"))
    lockup_png(name, suffix, ink_l, accent, 128).save(os.path.join(DIST, "lockup-on-light.png"))
    proof(c, name, suffix, ink_d, ink_l, accent, bg).save(os.path.join(DIST, "logo-proof.png"))

    open(os.path.join(DIST, "os-release"), "w").write(
        f'PRETTY_NAME="{full} {c["BRAND_VERSION"]}"\nNAME="{full}"\n'
        f'ID={c["BRAND_CLI"]}\nID_LIKE=debian\nVERSION="{c["BRAND_VERSION"]}"\n'
        f'VERSION_ID="{c["BRAND_VERSION"]}"\n')
    with open(os.path.join(DIST, "brand.env"), "w") as f:
        for k, v in c.items():
            f.write(f'{k}="{v}"\n')
        f.write(f'BRAND_FULL="{full}"\n')
    print("wrote", DIST, "|", full)
    return 0

if __name__ == "__main__":
    sys.exit(main())
