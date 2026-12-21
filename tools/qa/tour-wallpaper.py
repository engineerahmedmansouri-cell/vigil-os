#!/usr/bin/env python3
"""Put the VIGIL wallpaper on the screen as a window that stays behind.

The session sets its backdrop through xfdesktop + xfconf. This box has no
xfconfd, so the honest way to show the desktop's own wallpaper is the wallpaper
file itself, painted full screen and kept below every real window.
"""
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GdkPixbuf  # noqa: E402

path = sys.argv[1]
w = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
w.set_decorated(False)
w.set_accept_focus(False)
w.set_keep_below(True)
w.set_skip_taskbar_hint(True)
w.fullscreen()
pb = GdkPixbuf.Pixbuf.new_from_file(path)
img = Gtk.Image.new_from_pixbuf(pb)
w.add(img)
w.show_all()
Gtk.main()
