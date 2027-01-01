#!/usr/bin/env python3
"""VIGIL OS security panel.

Shows the six checks. Every row is a measurement taken on this machine at the
time printed next to it. A check that could not measure says UNKNOWN and shows
why - it never shows a protection the system has not confirmed.
"""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk, GLib  # noqa: E402

from . import checks as chk  # noqa: E402
from . import diag  # noqa: E402
from . import summary  # noqa: E402
from . import ui  # noqa: E402
from .launcher import CSS as LAUNCHER_CSS, Launcher  # noqa: E402

CSS = b"""
* { outline: none; font-family: "Inter", "Ubuntu", sans-serif; }
window, .root { background-color: #080A0E; }
.header { background-color: #0C0F14; border-bottom: 1px solid #2A3240; padding: 14px 22px; }
.brand { font-family: "Inter", "Ubuntu", sans-serif; font-weight: 900; font-size: 19px;
         letter-spacing: 1.6px; color: #F2F4F8; }
.brand-os { font-weight: 600; font-size: 11px; letter-spacing: 2.4px; color: #FF6A00; }
.sect { font-size: 11px; letter-spacing: 1.4px; color: #6E7683; }
.host { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #6E7683; }
.vigil-head { background-color: #0C0F14; color: #EDF1F6; border-bottom: 1px solid #1B222C; }
.vigil-head .title { color: #EDF1F6; font-family: "JetBrains Mono", monospace; font-size: 10px; letter-spacing: 1.6px; }
.vigil-head button { color: #6E7683; }
.vigil-head button:hover { color: #FF6A00; }
.card { background-color: #12161E; border: 1px solid #2A3240; border-radius: 12px; }
.summary { padding: 18px 20px; }
.sum-state { font-size: 21px; font-weight: 800; letter-spacing: .2px; }
.sum-sub { font-size: 12px; color: #8B93A1; }
.sum-time { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #5A626F; }
button.primary { background-image: none; background-color: #FF6A00; color: #140A02;
                 border: none; border-radius: 8px; padding: 8px 16px; font-weight: 700; font-size: 12px; }
button.primary:hover { background-color: #FF7E1F; }
button.ghost { background-image: none; background-color: #161B24; color: #C9D1DB;
               border: 1px solid #2A3240; border-radius: 8px; padding: 8px 14px; font-size: 12px; }
.row { padding: 14px 20px; border-bottom: 1px solid #1E242F; }
.row:last-child { border-bottom: none; }
.title { font-size: 14px; font-weight: 600; color: #EDF1F6; }
.detail { font-size: 12px; color: #98A0AD; }
.reason { font-size: 11px; color: #6E7683; }
.state { font-family: "JetBrains Mono", monospace; font-size: 10px; letter-spacing: 1.2px; }
.t { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #5A626F; }
.foot { padding: 12px 22px; font-size: 11px; color: #6E7683; border-top: 1px solid #2A3240; }
"""

COLOURS = {"ok": "#3DDC84", "warn": "#FFC53D", "fail": "#FF5C5C", "unknown": "#6E7683",
           "na": "#8B93A1"}
WORDS = {"ok": "OK", "warn": "ACTION", "fail": "RISK", "unknown": "UNKNOWN",
         "na": "N/A"}
FIXES = {
    "tor": "sudo systemctl start tor",
    "disk": "install with LUKS2, or enable encrypted persistence",
    "firewall": "sudo nft list ruleset   # needs root to read",
    "mac": "nmcli con modify <name> wifi.cloned-mac-address random",
}


# Faint mark behind the content, the way a distro puts its own face on a screen.
# It is a ghost, not a decoration: neutral grey at very low alpha, never colour -
# the eye is the only orange in this system. Placement is one constant so it can
# be flipped without touching the drawing code.
WATERMARK = {
    "path": os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mark-256.png"),
    "alpha": 0.10,     # peak, at the anchored corner; it fades to nothing across the mark
    "height": 300,     # px
    "anchor": "bottom-right",   # bottom-right | top-right | centre
    "bleed": -26,      # px the mark runs past the window edge (negative = inside)
}


class Panel(Gtk.Window):
    def __init__(self):
        super().__init__(title="VIGIL OS — Security")
        self.set_default_size(1040, 764)
        # Our own title bar, in our own colours. A stock grey decoration bar on a
        # black desktop is the one thing that makes a screen read as unfinished,
        # and it is also the one part of the window the system does not control
        # unless the window draws it.
        hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        hb.set_title("VIGIL OS  ·  Security")
        hb.get_style_context().add_class("vigil-head")
        self.set_titlebar(hb)
        self.set_border_width(0)
        self.results = []
        self._build()

    # -- ui ---------------------------------------------------------------
    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.set_size_request(880, -1)   # the launcher popover is 830 wide; the window may never be narrower
        root.get_style_context().add_class("root")
        self.add(root)
        root.connect_after("draw", self._watermark)

        root.pack_start(self._header(), False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.set_border_width(20)
        root.pack_start(body, True, True, 0)

        body.pack_start(self._summary(), False, False, 0)

        listcard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        listcard.get_style_context().add_class("card")
        body.pack_start(listcard, True, True, 0)
        self.rows_box = listcard

        root.pack_start(self._footer(), False, False, 0)

    def _header(self):
        h = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        h.get_style_context().add_class("header")
        mark = Gtk.Image()
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mark-48.png")
        if os.path.exists(path):
            mark.set_from_file(path)
        self.mark_btn = Gtk.Button()
        self.mark_btn.get_style_context().add_class("markbtn")
        self.mark_btn.set_tooltip_text("VIGIL toolkit")
        self.mark_btn.add(mark)
        self.launcher = Launcher()
        # anchor the popover to the full-width header, not the 48px button, so it
        # opens inside the window at any width instead of clipping at the left edge
        self.launcher.set_relative_to(h)
        self.launcher.set_position(Gtk.PositionType.BOTTOM)
        self.launcher.set_constrain_to(Gtk.PopoverConstraint.WINDOW)
        self.mark_btn.connect("clicked", lambda _b: (self.launcher.show_all(), self.launcher.popup()))
        h.pack_start(self.mark_btn, False, False, 0)
        name = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = Gtk.Label(label="VIGIL")
        lbl.get_style_context().add_class("brand")
        os_lbl = Gtk.Label(label="OS")
        os_lbl.get_style_context().add_class("brand-os")
        name.pack_start(lbl, False, False, 0)
        name.pack_start(os_lbl, False, False, 0)
        h.pack_start(name, False, False, 0)
        sec = Gtk.Label(label="SECURITY")
        sec.get_style_context().add_class("sect")
        h.pack_start(sec, False, False, 0)
        info = chk.system_info()
        host = Gtk.Label(label="%s · %s · kernel %s" % (info["user"], info["hostname"], info["kernel"]))
        host.get_style_context().add_class("host")
        h.pack_end(host, False, False, 0)
        return h

    def _summary(self):
        c = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        c.get_style_context().add_class("card")
        c.get_style_context().add_class("summary")
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.state_lbl = Gtk.Label(label="CHECKING…")
        self.state_lbl.get_style_context().add_class("sum-state")
        self.state_lbl.set_xalign(0)
        self.sub_lbl = Gtk.Label(label="")
        self.sub_lbl.get_style_context().add_class("sum-sub")
        self.sub_lbl.set_xalign(0)
        left.pack_start(self.state_lbl, False, False, 0)
        left.pack_start(self.sub_lbl, False, False, 0)
        c.pack_start(left, True, True, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.time_lbl = Gtk.Label(label="")
        self.time_lbl.get_style_context().add_class("sum-time")
        self.time_lbl.set_xalign(1)
        btn = Gtk.Button(label="Check again")
        btn.get_style_context().add_class("primary")
        btn.connect("clicked", lambda *_: self.refresh())
        right.pack_start(self.time_lbl, False, False, 0)
        right.pack_start(btn, False, False, 0)
        c.pack_end(right, False, False, 0)
        return c

    def _footer(self):
        f = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        f.get_style_context().add_class("foot")
        lbl = Gtk.Label(
            label="Every state above was measured on this machine at the time shown. "
                  "UNKNOWN means the check could not measure — it is not a pass.")
        lbl.set_line_wrap(True)
        f.pack_start(lbl, True, True, 0)
        cmd = Gtk.Label(label="vigil checks --json")
        cmd.get_style_context().add_class("t")
        f.pack_end(cmd, False, False, 0)
        return f

    def _row(self, r):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        box.get_style_context().add_class("row")

        dot = Gtk.Label(label="●")
        dot.set_markup('<span foreground="%s" size="large">●</span>' % COLOURS[r["state"]])
        box.pack_start(dot, False, False, 0)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label=r["title"])
        title.get_style_context().add_class("title")
        title.set_xalign(0)
        detail = Gtk.Label(label=r["detail"])
        detail.get_style_context().add_class("detail")
        detail.set_xalign(0)
        detail.set_line_wrap(True)
        text.pack_start(title, False, False, 0)
        text.pack_start(detail, False, False, 0)
        if r["state"] in ("unknown", "na") and r.get("reason"):
            why = Gtk.Label(label="why: " + r["reason"])
            why.get_style_context().add_class("reason")
            why.set_xalign(0)
            why.set_line_wrap(True)
            text.pack_start(why, False, False, 0)
        elif r["state"] in ("warn", "fail") and r["id"] in FIXES:
            fix = Gtk.Label(label="fix: " + FIXES[r["id"]])
            fix.get_style_context().add_class("reason")
            fix.set_xalign(0)
            fix.set_line_wrap(True)
            text.pack_start(fix, False, False, 0)
        box.pack_start(text, True, True, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        st = Gtk.Label()
        st.set_markup('<span foreground="%s" font_family="monospace" size="small">%s</span>'
                      % (COLOURS[r["state"]], WORDS[r["state"]]))
        st.set_xalign(1)
        t = Gtk.Label(label=r["measured_at"])
        t.get_style_context().add_class("t")
        t.set_xalign(1)
        right.pack_start(st, False, False, 0)
        right.pack_start(t, False, False, 0)
        box.pack_end(right, False, False, 0)
        return box

    # -- watermark --------------------------------------------------------
    def _watermark(self, widget, cr):
        ui.paint_mark(cr, widget.get_allocated_width(), widget.get_allocated_height(),
                      mark_height=WATERMARK["height"], alpha=WATERMARK["alpha"],
                      anchor=WATERMARK["anchor"], bleed=WATERMARK["bleed"],
                      path=WATERMARK["path"])
        return False

    def _notify(self, before, after):
        """One card, in the corner, saying what changed and from what."""
        try:
            from . import notify
            card = notify.show("Security panel",
                               "The verdict changed from %s to %s." % (before, after),
                               seconds=9)
            card.show_all()
        except Exception as exc:                 # noqa: BLE001
            # a card that cannot be drawn is not a reason for the panel to stop
            diag.warn("vigil-panel", "could not show the notification card", exc)

    # -- data -------------------------------------------------------------
    def refresh(self):
        for child in self.rows_box.get_children():
            self.rows_box.remove(child)
        self.results = chk.run_all()
        for r in self.results:
            self.rows_box.pack_start(self._row(r), False, False, 0)

        s = summary.summarise(self.results)
        # A verdict that changed between two runs is the one thing on this panel
        # worth interrupting someone for, so it gets a card - in the panel's own
        # language, in the corner, and only when it actually changed.
        before = getattr(self, "_last_state", None)
        self._last_state = s["text"]
        if before is not None and before != s["text"]:
            self._notify(before, s["text"])
        self.state_lbl.set_markup('<span foreground="%s">%s</span>'
                                  % (s["colour"], s["text"]))
        self.sub_lbl.set_text(s["sub"])
        self.time_lbl.set_text("last checked " + __import__("time").strftime("%H:%M:%S"))
        self.rows_box.show_all()


def main():
    # One stylesheet for the panel, the launcher and the first-run chooser. The
    # inline strings stay only as a fallback for the case where the file cannot
    # be read at all.
    if not ui.install_theme():
        for data in (CSS, LAUNCHER_CSS):
            provider = Gtk.CssProvider()
            provider.load_from_data(data)
            Gtk.StyleContext.add_provider_for_screen(
                Gdk.Screen.get_default(), provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = Panel()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    win.refresh()
    # The keyboard lands on the mark, which is the one control this window opens
    # with: the panel is reachable by shortcut (Super+s), and once it is up a
    # press of space has to be able to open the launcher without hunting for it
    # with Tab.
    win.mark_btn.grab_focus()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
