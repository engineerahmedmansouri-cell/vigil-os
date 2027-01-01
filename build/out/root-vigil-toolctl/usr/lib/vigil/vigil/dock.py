#!/usr/bin/env python3
"""VIGIL's dock: the five places you start from, on the left edge.

The entries are the tree's own dock launchers (usr/share/vigil/dock/*.desktop),
each drawn with the icon that ships with it. The dock is a dock, not a panel: no
labels, no menus, just the five things a session starts with, in our own shape.
"""
import os
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib  # noqa: E402

from vigil import diag  # noqa: E402
from vigil import ui  # noqa: E402

CSS = """
window.vigildock { background-color: rgba(0,0,0,0); }
button.dockbtn { background: none; border: none; padding: 7px; border-radius: 8px; box-shadow: none; }
button.dockbtn:hover { background-color: #161B24; }
.runmark { background-color: #1B222C; border-radius: 2px; }
.runmark.on { background-color: #FF6A00; }
"""


def entries(dock_dir):
    out = []
    try:
        names = sorted(os.listdir(dock_dir))
    except OSError:
        return out
    for name in names:
        if not name.endswith(".desktop"):
            continue
        icon, label, exe = None, name[:-8], ""
        try:
            with open(os.path.join(dock_dir, name)) as fh:
                for line in fh:
                    if line.startswith("Icon="):
                        icon = line.split("=", 1)[1].strip()
                    elif line.startswith("Name="):
                        label = line.split("=", 1)[1].strip()
                    elif line.startswith("Exec="):
                        exe = line.split("=", 1)[1].strip()
        except OSError:
            continue
        out.append((label, icon, exe))
    return out


def running(name):
    """Is a process with this program name alive right now?

    Read from /proc rather than from a window list: the dock marks what is
    actually running, including a tool with no window of its own.
    """
    want = os.path.basename(name or "")
    if not want:
        return False
    try:
        pids = os.listdir("/proc")
    except OSError:
        return False
    for pid in pids:
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/comm" % pid) as fh:
                if fh.read().strip() == want[:15]:
                    return True
        except OSError:
            continue
    return False


class Dock(Gtk.Window):
    def __init__(self, dock_dir, icon_root, size=52, count=5):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_accept_focus(False)
        self.get_style_context().add_class("vigildock")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        col.set_margin_top(8)
        col.set_margin_bottom(8)
        col.set_margin_start(4)
        col.set_margin_end(4)
        self.add(col)
        self.marks = []
        for label, icon, exe in entries(dock_dir):
            btn = Gtk.Button()
            btn.get_style_context().add_class("dockbtn")
            btn.set_tooltip_text("%s - click to open, right-click for its manual" % label)
            path = None
            if icon:
                cand = icon.replace("/usr/share/vigil/brand/dock/", icon_root + "/")
                if os.path.exists(cand):
                    path = cand
            if path:
                btn.add(Gtk.Image.new_from_pixbuf(
                    GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 26, 26, True)))
            else:
                btn.set_label(label[:2].upper())
            btn.connect("clicked", self._launch, exe)
            btn.connect("button-press-event", self._on_press, exe)
            mark = Gtk.Box()
            mark.get_style_context().add_class("runmark")
            mark.set_size_request(20, 3)
            mark.set_halign(Gtk.Align.CENTER)
            self.marks.append((mark, exe))
            holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            holder.pack_start(btn, False, False, 0)
            holder.pack_start(mark, False, False, 0)
            col.pack_start(holder, False, False, 0)
        self.set_default_size(size, 60)
        GLib.timeout_add_seconds(2, self._tick)

    # -- what a click does -------------------------------------------------
    def _launch(self, _btn, exe):
        """Left click opens the tool. Nothing else, no menu."""
        if not exe:
            return
        try:
            subprocess.Popen(exe.split(), stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except (OSError, ValueError) as exc:
            # a dock button that does nothing is the worst outcome here: the
            # person clicked and the machine said nothing anywhere
            diag.warn("vigil-dock", "could not start %r" % (exe,), exc)

    def _on_press(self, _btn, event, exe):
        """Right click offers the one extra thing a tool has: its manual."""
        if event.button != 3 or not exe:
            return False
        cmd = exe.split()[0]
        for term in (["xfce4-terminal", "-x", "sh", "-c",
                      "man %s || %s --help; exec sh" % (cmd, cmd)],
                     ["x-terminal-emulator", "-e", "man %s" % cmd]):
            try:
                subprocess.Popen(term, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return True
            except FileNotFoundError:
                continue
        return False

    def _tick(self):
        for mark, exe in self.marks:
            ctx = mark.get_style_context()
            if running(exe.split()[0] if exe else ""):
                ctx.add_class("on")
            else:
                ctx.remove_class("on")
        return True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    dock_dir = argv[argv.index("--entries") + 1] if "--entries" in argv else "."
    icon_root = argv[argv.index("--icons") + 1] if "--icons" in argv else ""
    x, y = 10, 420
    if "--at" in argv:
        xs, ys = argv[argv.index("--at") + 1].split(",")
        x, y = int(xs), int(ys)
    # The shared stylesheet carries the glass for the dock as well; the inline
    # string above stays as the fallback for when the file cannot be read.
    if not ui.install_theme():
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    dock = Dock(dock_dir, icon_root)
    dock.connect("destroy", Gtk.main_quit)
    dock.show_all()
    dock.move(x, y)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
