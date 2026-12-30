#!/usr/bin/env python3
"""First run: what this machine is, then how much you want to see.

Two steps, in this order on purpose.

The first is the machine: four measured facts, with UNKNOWN printed where a
value could not be read and the reason under it. The entry screen showed the
same four before the session started; this is where they are explained rather
than glanced at, and it is the first thing a new person learns about how this
system talks - it does not print a green tick it has not measured.

The second is the question the chooser already asked: the essentials, or the
essentials plus the command line. Both pictures are drawn from the same
catalogue the launcher reads, so the choice is honest before the desktop is
open.

The answer is one value in ~/.config/vigil/view.json, which the launcher reads.
Nothing is hidden in either mode, and nothing is measured differently: READY and
NOT INSTALLED are checked the same way whichever answer is given.
"""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
try:
    gi.require_version("Pango", "1.0")
    from gi.repository import Pango  # noqa: E402
except (ValueError, ImportError):            # pragma: no cover - optional
    Pango = None
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

from . import diag, facts, motion, ui  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
STATE_COLOURS = {"ok": "#3DDC84", "warn": "#FFC53D",
                 "fail": "#FF5C5C", "unknown": "#6E7683", "na": "#8B93A1"}

CSS = b"""
window.firstrun { background-color: #0A0E14; }
.rail { background-color: #0C0F14; border-right: 1px solid #1B222C; padding: 26px 18px; }
.rail-step { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #5A626F; }
.rail-step.active { color: #FF6A00; }
.rail-name { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #98A0AD; }
.rail-name.active { color: #EDF1F6; }
.kicker { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #FF6A00; }
.head { font-size: 21px; font-weight: 700; color: #EDF1F6; }
.sub { font-size: 11px; color: #98A0AD; }
.arabic { font-family: "Noto Sans Arabic", sans-serif; font-size: 12px; color: #98A0AD; }
.fact-label { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #5A626F; }
.fact-value { font-family: "JetBrains Mono", monospace; font-size: 13px; color: #EDF1F6; }
.fact-value.warn { color: #FFC53D; }
.fact-value.fail { color: #FF5C5C; }
.fact-value.unknown { color: #6E7683; }
.fact-value.na { color: #8B93A1; }
.fact-why { font-size: 10px; color: #5A626F; }
.preview { border: 1px solid #2A3240; border-radius: 9px; background-color: #12161E; }
.card { background-image: none; background-color: #10141B; border: 1px solid #2A3240;
        border-radius: 12px; padding: 12px; box-shadow: none; }
.card:hover { border-color: #3A4453; }
.card.selected { border: 2px solid #FF6A00; background-color: #141922; }
.card .name { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #EDF1F6; font-weight: 700; }
.card.selected .name { color: #FF6A00; }
.card .what { font-size: 11px; color: #98A0AD; }
.foot { font-size: 10px; color: #5A626F; }
.foot-mono { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #4C5460; }
button.go { background-image: none; background-color: #FF6A00; color: #140A02; border: none;
            border-radius: 8px; padding: 9px 20px; font-weight: 700; font-size: 12px; }
button.go:hover { background-color: #FF7D22; }
button.back { background-image: none; background-color: transparent; border: 1px solid #2A3240;
              border-radius: 8px; padding: 8px 16px; color: #98A0AD; font-size: 11px; }
button.back:hover { color: #EDF1F6; border-color: #3A4453; }
"""

CARDS = [
    ("simple", "SIMPLE", "الاسم، وسطر بسيط بالعربي يقول الأداة بتعمل إيه، وحالة الأداة على الجهاز."),
    ("advanced", "ADVANCED", "نفس القائمة بالظبط، ومعاها سطر الأمر والحزمة والإصدار لكل أداة."),
]

STEPS = [("01", "THE MACHINE"), ("02", "HOW MUCH")]


def spaced(label, px):
    if Pango is None:
        return label
    try:
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(px * Pango.SCALE)))
        label.set_attributes(attrs)
    except (AttributeError, TypeError, ValueError) as exc:
        # letter spacing is a detail; the label is still readable without it, so
        # this is said once and never blocks the draw
        diag.warn("vigil-firstrun", "could not set letter spacing", exc)
    return label


class Dot(Gtk.DrawingArea):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self.set_size_request(9, 9)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def _draw(self, _w, cr):
        colour = STATE_COLOURS.get(self.state, STATE_COLOURS["unknown"])
        cr.set_source_rgba(int(colour[1:3], 16) / 255.0, int(colour[3:5], 16) / 255.0,
                           int(colour[5:7], 16) / 255.0, 1.0 if self.state != "unknown" else 0.75)
        cr.arc(4.5, 4.5, 3.0, 0, 6.2832)
        cr.fill()


class FirstRun(Gtk.Window):
    def __init__(self):
        super().__init__(title="VIGIL OS")
        self.set_wmclass("vigil-firstrun", "VIGIL OS")
        self.set_default_size(980, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(0)
        self.get_style_context().add_class("firstrun")
        self.mode = "simple"
        self.cards = {}
        self.step = 0
        self._build()
        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self._on_key)

    # -- build ------------------------------------------------------------
    def _build(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(outer)
        outer.pack_start(self._rail(), False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        body.set_border_width(28)
        outer.pack_start(body, True, True, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(motion.EXIT_MS)
        body.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._machine_page(), "machine")
        self.stack.add_named(self._mode_page(), "mode")

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        body.pack_start(foot, False, False, 6)

        note = Gtk.Label(label="المعاينة مرسومة من نفس كتالوج الأدوات اللي القائمة بتقراه — مش صورة من نظام تاني.")
        note.get_style_context().add_class("foot-mono")
        note.set_xalign(0)
        note.set_line_wrap(True)
        foot.pack_start(note, True, True, 0)

        self.back = Gtk.Button(label="رجوع")
        self.back.get_style_context().add_class("back")
        self.back.connect("clicked", self._on_back)
        foot.pack_end(self.back, False, False, 0)

        self.go = Gtk.Button(label="التالي")
        self.go.get_style_context().add_class("go")
        self.go.connect("clicked", self._on_go)
        foot.pack_end(self.go, False, False, 0)

        self._paint()

    def _rail(self):
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        rail.get_style_context().add_class("rail")
        rail.set_size_request(210, -1)

        brand = Gtk.Label(label="VIGIL OS")
        brand.get_style_context().add_class("kicker")
        spaced(brand, 2.4)
        brand.set_xalign(0)
        rail.pack_start(brand, False, False, 0)

        sub = Gtk.Label(label="أول تشغيل")
        sub.get_style_context().add_class("arabic")
        sub.set_xalign(0)
        rail.pack_start(sub, False, False, 18)

        self.rail_items = []
        for i, (num, name) in enumerate(STEPS):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.set_margin_bottom(14)
            n = Gtk.Label(label=num)
            n.get_style_context().add_class("rail-step")
            n.set_size_request(22, -1)
            n.set_xalign(0)
            row.pack_start(n, False, False, 0)
            nm = Gtk.Label(label=name)
            nm.get_style_context().add_class("rail-name")
            spaced(nm, 1.6)
            nm.set_xalign(0)
            row.pack_start(nm, False, False, 0)
            rail.pack_start(row, False, False, 0)
            self.rail_items.append((n, nm))

        tail = Gtk.Label(label="two steps, then the desktop")
        tail.get_style_context().add_class("foot-mono")
        tail.set_xalign(0)
        tail.set_line_wrap(True)
        tail.set_max_width_chars(26)
        rail.pack_end(tail, False, False, 0)
        return rail

    def _machine_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        kick = Gtk.Label(label="VIGIL OS  ·  أول تشغيل")
        kick.get_style_context().add_class("kicker")
        spaced(kick, 2.6)
        kick.set_xalign(0)
        page.pack_start(kick, False, False, 0)

        head = Gtk.Label(label="الجهاز ده، قبل ما تبدأ")
        head.get_style_context().add_class("head")
        head.set_xalign(0)
        page.pack_start(head, False, False, 8)

        sub = Gtk.Label()
        sub.set_text("أربع حاجات متقاسة دلوقتي على الجهاز اللي انت عليه. أي حاجة مقدرتش أقيسها "
                     "بتظهر UNKNOWN ومعاها السبب — مش علامة خضرا.")
        sub.get_style_context().add_class("arabic")
        sub.set_xalign(0)
        sub.set_line_wrap(True)
        sub.set_max_width_chars(64)
        page.pack_start(sub, False, False, 6)

        grid = Gtk.Grid()
        grid.set_row_spacing(10)
        grid.set_column_spacing(14)
        grid.set_margin_top(22)
        for i, f in enumerate(facts.entry_facts()):
            dot = Dot(f["state"])
            grid.attach(dot, 0, i * 2, 1, 1)

            lab = Gtk.Label(label=f["label"])
            lab.get_style_context().add_class("fact-label")
            spaced(lab, 2.0)
            lab.set_xalign(0)
            lab.set_valign(Gtk.Align.CENTER)
            lab.set_size_request(70, -1)
            grid.attach(lab, 1, i * 2, 1, 1)

            val = Gtk.Label(label=f["value"])
            ctx = val.get_style_context()
            ctx.add_class("fact-value")
            if f["state"] in ("warn", "fail", "unknown"):
                ctx.add_class(f["state"])
            val.set_xalign(0)
            val.set_line_wrap(True)
            val.set_max_width_chars(46)
            grid.attach(val, 2, i * 2, 1, 1)

            if f["why"]:
                why = Gtk.Label(label=f["why"])
                why.get_style_context().add_class("fact-why")
                why.set_xalign(0)
                why.set_line_wrap(True)
                why.set_max_width_chars(54)
                grid.attach(why, 2, i * 2 + 1, 1, 1)
        page.pack_start(grid, False, False, 0)

        tail = Gtk.Label(label="read without root · the full six checks live in the security panel (vigil checks)")
        tail.get_style_context().add_class("foot-mono")
        tail.set_xalign(0)
        tail.set_margin_top(18)
        page.pack_start(tail, False, False, 0)
        return page

    def _mode_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        kick = Gtk.Label(label="VIGIL OS  ·  أول تشغيل")
        kick.get_style_context().add_class("kicker")
        spaced(kick, 2.6)
        kick.set_xalign(0)
        page.pack_start(kick, False, False, 0)

        head = Gtk.Label(label="تحب تشوف قد إيه؟")
        head.get_style_context().add_class("head")
        head.set_xalign(0)
        page.pack_start(head, False, False, 8)

        sub = Gtk.Label()
        sub.set_markup("دي مش إعدادات مخفية. <b>نفس الأدوات كلها</b> موجودة في الوضعين، والفرق في قد إيه معلومة "
                       "بتظهر جانب كل أداة. تقدر تغيّرها في أي وقت من زر SIMPLE / ADVANCED جوه القائمة.")
        sub.get_style_context().add_class("arabic")
        sub.set_xalign(0)
        sub.set_line_wrap(True)
        sub.set_max_width_chars(62)
        page.pack_start(sub, False, False, 6)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        row.set_homogeneous(True)
        row.set_margin_top(16)
        page.pack_start(row, True, True, 0)
        for mode, name, what in CARDS:
            row.pack_start(self._card(mode, name, what), True, True, 0)
        return page

    def _card(self, mode, name, what):
        btn = Gtk.Button()
        btn.get_style_context().add_class("card")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        path = os.path.join(DATA, "firstrun-%s.png" % mode)
        if os.path.exists(path):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 360, 245, True)
            pic = Gtk.Image.new_from_pixbuf(pb)
            pic.get_style_context().add_class("preview")
            box.pack_start(pic, False, False, 0)
        else:
            miss = Gtk.Label(label="المعاينة مش موجودة على الجهاز")
            miss.get_style_context().add_class("foot")
            box.pack_start(miss, False, False, 0)

        lbl = Gtk.Label(label=name)
        lbl.get_style_context().add_class("name")
        spaced(lbl, 1.8)
        lbl.set_xalign(0)
        box.pack_start(lbl, False, False, 0)

        desc = Gtk.Label(label=what)
        desc.get_style_context().add_class("what")
        desc.set_xalign(0)
        desc.set_line_wrap(True)
        desc.set_max_width_chars(44)
        box.pack_start(desc, False, False, 0)

        btn.add(box)
        btn.connect("clicked", self._on_pick, mode)
        self.cards[mode] = btn
        return btn

    # -- state ------------------------------------------------------------
    def _paint(self):
        for i, (num, name) in enumerate(self.rail_items):
            active = (i == self.step)
            for lbl, cls in ((num, "rail-step"), (name, "rail-name")):
                ctx = lbl.get_style_context()
                if active:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")
        for mode, btn in self.cards.items():
            ctx = btn.get_style_context()
            if mode == self.mode:
                ctx.add_class("selected")
            else:
                ctx.remove_class("selected")
        if self.step == 0:
            self.go.set_label("التالي")
            self.back.set_visible(False)
        else:
            self.go.set_label("ابدأ بـ %s" % self.mode.upper())
            self.back.set_visible(True)
        self.stack.set_visible_child_name("machine" if self.step == 0 else "mode")

    def _on_pick(self, _btn, mode):
        self.mode = mode
        self._paint()

    def _on_back(self, _btn):
        self.step = 0
        self._paint()

    def _on_go(self, _btn):
        if self.step == 0:
            self.step = 1
            self._paint()
            return
        self._finish()

    def _on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self._finish()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._on_go(None)
            return True
        return False

    def _finish(self):
        ok = ui.write_view_mode(self.mode)
        ui.mark_firstrun_done()
        print("view mode: %s (%s)" % (self.mode, "saved" if ok else "NOT saved"))
        Gtk.main_quit()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in argv
    if ui.firstrun_done() and not force:
        print("first run already answered; nothing to ask")
        return 0
    if "--print" in argv:
        print(ui.read_view_mode())
        return 0
    win = FirstRun()
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win.show_all()
    # show_all() re-shows every child, including the back button the first step
    # deliberately hides. Paint once after it so step 01 has no back arrow.
    win._paint()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
