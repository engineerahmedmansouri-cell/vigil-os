#!/usr/bin/env python3
"""Render the two previews the first-run chooser shows.

The previews are drawn from the same catalogue and the same per-tool docs the
launcher reads: same rows, same Arabic line, same command line. SIMPLE and
ADVANCED differ only in how much of each row is shown.

One deliberate difference from the live list: the state column shows a dash, not
READY or NOT INSTALLED, because the real state is measured on the machine when
the list opens. A preview that printed READY would be claiming a measurement
that has not happened.

Output: src/vigil/data/firstrun-simple.png and firstrun-advanced.png (2x scale).
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(KIT, "src", "vigil", "data")
OUT = DATA
S = 2

INK = (237, 241, 246)
DIM = (152, 160, 173)
FAINT = (90, 98, 111)
ACC = (255, 106, 0)
SURF = (18, 22, 30)
LINE = (42, 50, 64)

FONTS = {
    "inter": "/tmp/wpfonts/inter/Inter-SemiBold.ttf",
    "mono": "/tmp/wpfonts/jetbrains-mono/JetBrainsMono-Regular.ttf",
    "arabic": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
}


def font(kind, size):
    for path in (FONTS[kind], "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size * S)
        except OSError:
            continue
    return ImageFont.load_default()


def load():
    doc = json.load(open(os.path.join(DATA, "tools.json"), encoding="utf-8"))
    try:
        docs = json.load(open(os.path.join(DATA, "tool-docs.json"), encoding="utf-8")).get("tools", {})
    except Exception:
        docs = {}
    tools = doc.get("tools", [])
    for t in tools:
        d = docs.get(t["name"]) or {}
        t["ar"] = d.get("plain_ar")
        t["invocation"] = d.get("invocation")
        t["gui"] = bool(d.get("gui"))
    return tools, [s["name"] for s in doc.get("sections", [])]


def render(advanced):
    tools, sections = load()
    W, H = 440 * S, 300 * S
    img = Image.new("RGB", (W, H), SURF)
    d = ImageDraw.Draw(img)
    f_kick = font("mono", 6)
    f_name = font("inter", 9)
    f_ar = font("arabic", 7)
    f_meta = font("mono", 6)

    d.text((12 * S, 9 * S), "VIGIL", font=f_kick, fill=ACC)
    d.text((12 * S, 19 * S), "TOOLKIT", font=f_kick, fill=DIM)

    y = 36 * S
    for i, name in enumerate(sections[:9]):
        d.text((12 * S, y), name, font=f_ar if False else f_kick, fill=INK if i == 0 else DIM)
        y += 13 * S

    row_h = (34 if advanced else 28) * S
    y = 10 * S
    x = 80 * S
    right = W - 16 * S
    for t in tools[:7]:
        d.text((x, y), (t.get("name") or "")[:20], font=f_name, fill=INK)
        # state column: a dash, because the state is measured on the machine
        d.line([right - 14 * S, y + 5 * S, right - 4 * S, y + 5 * S], fill=LINE, width=1 * S)
        ar = (t.get("ar") or t.get("description") or "")
        if len(ar) > 54:
            ar = ar[:54].rsplit(" ", 1)[0] + "…"
        rtl = bool(t.get("ar"))
        if rtl:
            d.text((right - 22 * S, y + 10 * S), ar, font=f_ar, fill=DIM, anchor="ra")
        else:
            d.text((x, y + 11 * S), ar, font=f_ar, fill=DIM)
        if advanced:
            inv = t.get("invocation")
            if inv:
                d.text((x, y + 21 * S), ("$ %s" % inv)[:52], font=f_meta, fill=FAINT)
            else:
                how = "أداة رسومية — تُفتح من القائمة" if t.get("gui") else "لم يُسجَّل بعد أمر التشغيل من مصدره"
                d.text((right - 22 * S, y + 21 * S), how, font=f_ar, fill=FAINT, anchor="ra")
        y += row_h
    name = "advanced" if advanced else "simple"
    path = os.path.join(OUT, "firstrun-%s.png" % name)
    img.save(path, "PNG")
    return path


if __name__ == "__main__":
    for adv in (False, True):
        print(render(adv))
