#!/usr/bin/env python3
"""The security panel with its launcher open, so the applications menu can be
photographed as the real popover rather than described."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib  # noqa: E402
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vigil import panel as panel_mod, ui  # noqa: E402


def main():
    ui.install_theme()
    win = panel_mod.Panel()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    win.refresh()

    def open_launcher():
        win.launcher.show_all()
        win.launcher.popup()
        return False

    GLib.timeout_add(1200, open_launcher)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
