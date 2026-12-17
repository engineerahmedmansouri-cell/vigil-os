"""Shared drawing for VIGIL surfaces.

One thing lives here: the faint mark that sits behind a window, the way a distro
puts its own face on a screen. It is a ghost, not a decoration - neutral grey at
low alpha, never colour, because the eye is the only orange in this system.
"""
import json
import os

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

from . import diag  # noqa: E402

MARK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mark-256.png")
THEME = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "data", "theme", "vigil.css")


def install_theme():
    """Load the shared stylesheet for every VIGIL surface.

    One file, loaded once per process. Returns True when it was applied, so a
    caller can fall back to its own inline styling instead of drawing unstyled.
    """
    try:
        provider = Gtk.CssProvider()
        provider.load_from_path(THEME)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        return True
    except (OSError, GLib.Error) as exc:
        # the theme is a file; a surface that cannot read it still draws, in the
        # default GTK look, and this line is how anyone finds out why it looks
        # wrong
        diag.warn("vigil-ui", "could not load the theme at %s" % THEME, exc)
        return False


def paint_mark(cr, width, height, mark_height=300, alpha=0.10,
               anchor="bottom-right", bleed=-26, path=None):
    """Paint the mark as a ghost, faded to nothing at its edges."""
    path = path or MARK
    if not os.path.exists(path):
        return
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
    except (OSError, GLib.Error) as exc:
        # a missing mark is a product defect, not a machine state: say it
        diag.warn("vigil-ui", "could not load the mark at %s" % path, exc)
        return

    scale = mark_height / float(pb.get_height())
    dw, dh = pb.get_width() * scale, pb.get_height() * scale

    if anchor == "centre":
        x, y = (width - dw) / 2.0, (height - dh) / 2.0
    elif anchor == "top-right":
        x, y = width - dw + bleed, -bleed
    else:  # bottom-right
        x, y = width - dw + bleed, height - dh + bleed

    surface = Gdk.cairo_surface_create_from_pixbuf(pb, 0, None)
    cr.save()
    cr.push_group()
    cr.translate(x, y)
    cr.scale(scale, scale)
    cr.set_source_rgba(0.82, 0.86, 0.92, 1.0)
    cr.mask_surface(surface, 0, 0)
    cr.pop_group_to_source()

    cx, cy = x + dw / 2.0, y + dh / 2.0
    grad = cairo.RadialGradient(cx, cy, min(dw, dh) * 0.08,
                                cx, cy, max(dw, dh) * 0.60)
    grad.add_color_stop_rgba(0.00, 1, 1, 1, alpha)
    grad.add_color_stop_rgba(0.60, 1, 1, 1, alpha * 0.72)
    grad.add_color_stop_rgba(1.00, 1, 1, 1, 0.0)
    cr.mask(grad)
    cr.restore()


# -- how much is shown -------------------------------------------------------
# One setting, read by the first-run chooser and by the launcher. It decides how
# much of each row is displayed. It never decides what is true: READY and
# NOT INSTALLED are measured the same way in both modes.
VIEW_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or
                        os.path.join(os.path.expanduser("~"), ".config"), "vigil")
VIEW_FILE = os.path.join(VIEW_DIR, "view.json")
FIRSTRUN_MARK = os.path.join(VIEW_DIR, "firstrun.done")
VIEW_MODES = ("simple", "advanced")


def read_view_mode(default="simple"):
    try:
        with open(VIEW_FILE, encoding="utf-8") as fh:
            mode = (json.load(fh) or {}).get("mode", default)
        return mode if mode in VIEW_MODES else default
    except (OSError, ValueError) as exc:
        diag.warn("vigil-ui", "could not read the view mode; using %r" % default, exc)
        return default


def write_view_mode(mode):
    if mode not in VIEW_MODES:
        return False
    try:
        os.makedirs(VIEW_DIR, exist_ok=True)
        tmp = VIEW_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"mode": mode}, fh)
            fh.write("\n")
        os.replace(tmp, VIEW_FILE)
        return True
    except OSError as exc:
        # a preference that silently does not save is a lie to the person who set
        # it, so the failure gets a line even though the caller only sees False
        diag.warn("vigil-ui", "could not save the view mode to %s" % VIEW_FILE, exc)
        return False


def firstrun_done():
    return os.path.exists(FIRSTRUN_MARK)


def mark_firstrun_done():
    try:
        os.makedirs(VIEW_DIR, exist_ok=True)
        with open(FIRSTRUN_MARK, "w", encoding="utf-8") as fh:
            fh.write("1\n")
        return True
    except OSError as exc:
        diag.warn("vigil-ui", "could not mark the first run as done at %s" % FIRSTRUN_MARK, exc)
        return False
