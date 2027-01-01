#!/usr/bin/env python3
"""The floating card: an avatar, a name, one line, and a close control.

Why a surface of our own and not a stock notification daemon: a desktop
notification arrives as a rectangle in the theme's font, in the corner the
daemon picked, with the buttons the daemon invented. This is one card in VIGIL's
own language - the same glass as the bar and the launcher - and it is a window of
its own, so showing it never moves the thing it is telling you about.

What it is not: it is not a claim that the machine has a notification service. It
is one card, shown by whoever has something to say (`vigil-notify`), and it
disappears on its own or when the close control is pressed.

    vigil-notify --name "Security panel" --text "Tor routing went from OK to ACTION"
"""
import os
import sys

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import diag, ui  # noqa: E402

CSS = """
window.vigilnotif { background-color: rgba(0,0,0,0); }
"""


def _initials(name):
    """One letter for the avatar: the first letter of the name, upper case."""
    for ch in (name or ""):
        if ch.strip():
            return ch.upper()
    return "V"


class Card(Gtk.Window):
    """One notification card, in its own window, above everything else."""

    def __init__(self, name, text, avatar=None, seconds=8.0, margin=24):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_accept_focus(False)
        self.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        self.get_style_context().add_class("vigilnotif")
        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual() if screen else None
        if visual is not None:
            self.set_visual(visual)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.get_style_context().add_class("notif")
        self.add(box)

        face = Gtk.Label(label=(avatar or _initials(name)))
        face.get_style_context().add_class("avatar")
        face.set_size_request(44, 44)
        face.set_valign(Gtk.Align.CENTER)
        box.pack_start(face, False, False, 0)

        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        who = Gtk.Label(label=name or "VIGIL OS")
        who.get_style_context().add_class("who")
        who.set_xalign(0)
        what = Gtk.Label(label=text or "")
        what.get_style_context().add_class("what")
        what.set_xalign(0)
        what.set_line_wrap(True)
        what.set_max_width_chars(58)
        words.pack_start(who, False, False, 0)
        words.pack_start(what, False, False, 0)
        box.pack_start(words, True, True, 0)

        close = Gtk.Button(label="\u2715")
        close.get_style_context().add_class("close")
        close.set_relief(Gtk.ReliefStyle.NONE)
        close.set_valign(Gtk.Align.CENTER)
        close.connect("clicked", lambda *_: self.close())
        box.pack_end(close, False, False, 0)

        self.connect("realize", self._place)
        # No Gtk.main_quit here: a card is shown from inside the panel as well,
        # and a card closing must not close the panel it came from. The
        # standalone process quits in main().
        if seconds and seconds > 0:
            GLib.timeout_add(int(seconds * 1000), self._expire)
        self._expired = False

    def _expire(self):
        self._expired = True
        self.close()
        return False

    def _place(self, *_):
        """Bottom right of the monitor, clear of the dock and the panel."""
        win = self.get_window()
        display = Gdk.Display.get_default()
        if win is None or display is None:
            return
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return
        geo = monitor.get_geometry()
        width, height = self.get_size()
        x = geo.x + geo.width - width - 28
        y = geo.y + geo.height - height - 28
        self.move(x, y)


def show(name, text, avatar=None, seconds=8.0):
    """Show one card and return it. The caller keeps the process alive."""
    return Card(name, text, avatar=avatar, seconds=seconds)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    name, text, avatar, seconds = "VIGIL OS", "", None, 8.0
    if "--name" in argv:
        name = argv[argv.index("--name") + 1]
    if "--text" in argv:
        text = argv[argv.index("--text") + 1]
    if "--avatar" in argv:
        avatar = argv[argv.index("--avatar") + 1]
    if "--seconds" in argv:
        try:
            seconds = float(argv[argv.index("--seconds") + 1])
        except (IndexError, ValueError):
            seconds = 8.0
    if not text:
        print("vigil-notify: nothing to say (--text is required)", file=sys.stderr)
        return 2
    if Gdk.Display.get_default() is None:
        print("vigil-notify: no display to draw on", file=sys.stderr)
        return 1
    ui.install_theme()
    card = show(name, text, avatar=avatar, seconds=seconds)
    card.connect("destroy", Gtk.main_quit)
    card.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
