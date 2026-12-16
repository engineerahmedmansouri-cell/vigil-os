#!/usr/bin/env python3
"""VIGIL's security panel, placed as a window on the desktop."""
import sys, os
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vigil import panel as panel_mod, ui  # noqa: E402


def main():
    ui.install_theme()
    win = panel_mod.Panel()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    win.refresh()
    win.move(80, 60)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
