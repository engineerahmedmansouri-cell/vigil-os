#!/usr/bin/env python3
"""First run: how much do you want to see?

The first thing a person meets is not a settings tree, it is one question with
two pictures: the essentials, or the essentials plus the command line. Both
pictures are drawn from the same catalogue the launcher reads, so the choice is
honest before the desktop is even open.

The answer is one value in ~/.config/vigil/view.json, which the launcher reads.
Nothing is hidden in either mode, and nothing is measured differently: READY and
NOT INSTALLED are checked the same way whichever answer is given.
"""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

from . import ui  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CSS = b"""
window.firstrun { background-color: #0C0F14; }
.kicker { font-family: "JetBrains Mono", monospace; font-size: 9px; letter-spacing: 2.4px; color: #FF6A00; }
.head { font-size: 22px; font-weight: 700; color: #EDF1F6; }
.sub { font-size: 11px; color: #98A0AD; }
.preview { border: 1px solid #2A3240; border-radius: 9px; background-color: #12161E; }
.card { background-image: none; background-color: #10141B; border: 1px solid #2A3240;
        border-radius: 12px; padding: 12px; box-shadow: none; }
.card:hover { border-color: #3A4453; }
.card.selected { border: 2px solid #FF6A00; background-color: #141922; }
.card .name { font-family: "JetBrains Mono", monospace; font-size: 11px; letter-spacing: 1.8px; color: #EDF1F6; font-weight: 700; }
.card.selected .name { color: #FF6A00; }
.card .what { font-size: 11px; color: #98A0AD; }
.foot { font-size: 10px; color: #5A626F; }
.foot-mono { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #4C5460; }
button.go { background-image: none; background-color: #FF6A00; color: #10130A; border: none;
            border-radius: 8px; padding: 9px 20px; font-weight: 700; font-size: 12px; }
button.go:hover { background-color: #FF7D22; }
"""

CARDS = [
    ("simple", "SIMPLE", "الاسم، وسطر بسيط بالعربي يقول الأداة بتعمل إيه، وحالة الأداة على الجهاز."),
    ("advanced", "ADVANCED", "نفس القائمة بالظبط، ومعاها سطر الأمر والحزمة والإصدار لكل أداة."),
]


class FirstRun(Gtk.Window):
    def __init__(self):
        super().__init__(title="VIGIL OS")
        self.set_wmclass("vigil-firstrun", "VIGIL OS")
        self.set_default_size(1060, 650)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_border_width(0)
        self.get_style_context().add_class("firstrun")
        self.mode = "simple"
        self.cards = {}
        self._build()
        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self._on_key)

    # -- build ------------------------------------------------------------
    def _build(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_border_width(30)
        self.add(outer)

        kick = Gtk.Label(label="VIGIL OS  ·  أول تشغيل")
        kick.get_style_context().add_class("kicker")
        kick.set_xalign(0)
        outer.pack_start(kick, False, False, 0)

        head = Gtk.Label(label="تحب تشوف قد إيه؟")
        head.get_style_context().add_class("head")
        head.set_xalign(0)
        outer.pack_start(head, False, False, 8)

        sub = Gtk.Label()
        sub.set_markup("دي مش إعدادات مخفية. <b>نفس الأدوات كلها</b> موجودة في الوضعين، والفرق في قد إيه معلومة "
                       "بتظهر جانب كل أداة. تقدر تغيّرها في أي وقت من زر SIMPLE / ADVANCED جوه القائمة.")
        sub.get_style_context().add_class("sub")
        sub.set_xalign(0)
        sub.set_line_wrap(True)
        sub.set_max_width_chars(96)
        outer.pack_start(sub, False, False, 4)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        row.set_homogeneous(True)
        outer.pack_start(row, True, True, 18)

        for mode, name, what in CARDS:
            row.pack_start(self._card(mode, name, what), True, True, 0)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        outer.pack_start(foot, False, False, 6)

        note = Gtk.Label(label="المعاينة مرسومة من نفس كتالوج الأدوات اللي القائمة بتقراه — مش صورة من نظام تاني.")
        note.get_style_context().add_class("foot-mono")
        note.set_xalign(0)
        note.set_line_wrap(True)
        foot.pack_start(note, True, True, 0)

        self.go = Gtk.Button(label="ابدأ بـ SIMPLE")
        self.go.get_style_context().add_class("go")
        self.go.connect("clicked", self._on_go)
        foot.pack_end(self.go, False, False, 0)
        self._paint()

    def _card(self, mode, name, what):
        btn = Gtk.Button()
        btn.get_style_context().add_class("card")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        path = os.path.join(DATA, "firstrun-%s.png" % mode)
        if os.path.exists(path):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 470, 320, True)
            pic = Gtk.Image.new_from_pixbuf(pb)
            pic.get_style_context().add_class("preview")
            box.pack_start(pic, False, False, 0)
        else:
            miss = Gtk.Label(label="المعاينة مش موجودة على الجهاز")
            miss.get_style_context().add_class("foot")
            box.pack_start(miss, False, False, 0)

        lbl = Gtk.Label(label=name)
        lbl.get_style_context().add_class("name")
        lbl.set_xalign(0)
        box.pack_start(lbl, False, False, 0)

        desc = Gtk.Label(label=what)
        desc.get_style_context().add_class("what")
        desc.set_xalign(0)
        desc.set_line_wrap(True)
        desc.set_max_width_chars(48)
        box.pack_start(desc, False, False, 0)

        btn.add(box)
        btn.connect("clicked", self._on_pick, mode)
        self.cards[mode] = btn
        return btn

    # -- state ------------------------------------------------------------
    def _paint(self):
        for mode, btn in self.cards.items():
            ctx = btn.get_style_context()
            if mode == self.mode:
                ctx.add_class("selected")
            else:
                ctx.remove_class("selected")
        self.go.set_label("ابدأ بـ %s" % self.mode.upper())

    def _on_pick(self, _btn, mode):
        self.mode = mode
        self._paint()

    def _on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self._finish()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._finish()
            return True
        return False

    def _on_go(self, _btn):
        self._finish()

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
    if not ui.install_theme():
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = FirstRun()
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
