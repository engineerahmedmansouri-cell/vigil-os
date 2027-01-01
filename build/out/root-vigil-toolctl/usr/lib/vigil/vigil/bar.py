#!/usr/bin/env python3
"""VIGIL's bar: one resident process that owns the top of the screen.

Why our own and not xfce4-panel: the panel is a container for plugins, and what
it shows is a row of stock boxes - four grey "Workspace 1..4" frames, plugin
labels in the theme's font, an applications button wearing whatever icon the
theme hands it. Nothing in that row is VIGIL's. This bar is our own grammar: the mark, numbered
workspaces with the live one in the accent, and on the right the four readouts
the system actually measures plus the clock - drawn on a floating plate of its
own (data/theme/vigil.css, .barplate) rather than as a flat strip.

Everything it prints is measured here and now, or it prints UNKNOWN.
"""
import os
import subprocess
import sys
import threading
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vigil import checks, diag, summary, ui  # noqa: E402

ACCENT = "#FF6A00"
DIM = "#6E7683"

CSS = """
window.vigilbar { background-color: #0A0E14; border-bottom: 1px solid #1B222C; }
.ws { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #6E7683;
      padding: 2px 7px; border-radius: 4px; letter-spacing: 1.2px; }
.ws.on { color: #0A0E14; background-color: #FF6A00; font-weight: 700; }
.ro { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #6E7683; }
.clock { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #EDF1F6; }
.word { font-size: 11px; font-weight: 800; color: #EDF1F6; }
button.flat { background: none; border: none; padding: 0; box-shadow: none; }
button.flat:hover { background-color: #161B24; border-radius: 4px; }
.vsep { background-color: #1B222C; }
"""


def _read(path, key):
    try:
        with open(path) as fh:
            for line in fh:
                if line.startswith(key):
                    return line.split(":", 1)[1].split()
    except OSError:
        pass
    return None


class Bar(Gtk.Window):
    def __init__(self, width=1920, height=30, icons=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_accept_focus(False)
        self.set_default_size(width, height)
        self.set_resizable(False)
        self.move(0, 0)
        # The window is moved again after it is shown (see main), because a
        # DOCK window moved before it exists is a request to a window manager,
        # and the live image has had boots where nothing was running to honour
        # it. This is the direct one, applied to the X window once it is mapped.
        self.connect("map-event", self._on_map)
        self.get_style_context().add_class("vigilbar")
        self.icons = icons or {}
        self.prev_net = self._net_bytes()
        self.prev_t = time.monotonic()

        # The plate: the bar's own surface, inset from the window's edges so it
        # reads as a floating panel and not as a strip painted onto the screen.
        # The window behind it is the same dark as the desktop's top edge, so
        # the rounded corners look the same whether or not a compositor is
        # running - which is the difference between a look and a look that
        # disappears on the machine it was not built on.
        self.plate = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.plate.get_style_context().add_class("barplate")
        self.plate.set_margin_start(6)
        self.plate.set_margin_end(6)
        self.plate.set_margin_top(4)
        self.plate.set_margin_bottom(4)
        self.add(self.plate)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.set_margin_start(14)
        row.set_margin_end(14)
        self.plate.add(row)

        self.menu_btn = Gtk.Button()
        self.menu_btn.get_style_context().add_class("flat")
        self.menu_btn.set_tooltip_text("applications")
        if self.icons.get("mark"):
            self.menu_btn.add(Gtk.Image.new_from_pixbuf(self.icons["mark"]))
        else:
            self.menu_btn.set_label("V")
        row.pack_start(self.menu_btn, False, False, 0)

        word = Gtk.Label()
        word.set_markup('VIGIL <span foreground="#FF6A00" size="8000">OS</span>')
        word.get_style_context().add_class("word")
        row.pack_start(word, False, False, 0)

        sep = Gtk.Box()
        sep.set_size_request(1, 14)
        sep.get_style_context().add_class("vsep")
        row.pack_start(sep, False, False, 8)

        self.ws_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        row.pack_start(self.ws_box, False, False, 0)
        self.ws_labels = []
        screen = Gdk.Screen.get_default()
        n = 0
        try:
            n = screen.get_number_of_workspaces() or 0
        except (AttributeError, TypeError) as exc:
            diag.warn("vigil-bar", "could not count the workspaces; showing four", exc)
            n = 0
        total = n or 4
        names = self._workspace_names(total)
        for i in range(total):
            lab = Gtk.Label(label="%02d" % (i + 1))
            lab.get_style_context().add_class("ws")
            # The number is the shortcut and the target: clicking 03 goes to 03,
            # the same as Super+3. A readout you cannot press is a decoration.
            box = Gtk.EventBox()
            box.set_visible_window(False)
            box.add(lab)
            box.set_tooltip_text(names[i] if i < len(names) else "workspace %d" % (i + 1))
            box.connect("button-press-event", self._on_ws_click, i)
            self.ws_box.pack_start(box, False, False, 0)
            self.ws_labels.append(lab)

        self.readouts = {}
        right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        for key, label in (("cpu", "CPU"), ("mem", "MEM"), ("swap", "SWAP"),
                           ("net", "NET"), ("watch", "WATCH")):
            lab = Gtk.Label(label="%s --" % label)
            lab.get_style_context().add_class("ro")
            self.readouts[key] = lab
            right.pack_start(lab, False, False, 0)
        row.pack_end(right, False, False, 0)

        self.clock = Gtk.Label(label="")
        self.clock.get_style_context().add_class("clock")
        row.pack_end(self.clock, False, False, 16)

        self._tick()
        GLib.timeout_add_seconds(2, self._tick)
        GLib.timeout_add_seconds(3, self._checks)

    # -- what the machine can check ----------------------------------------
    def _state_path(self):
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache")
        return os.path.join(base, "vigil", "bar-state.txt")

    def _write_state(self, event="tick"):
        """Say, in a file, what the bar's own window is doing.

        The boot test can only photograph the screen and read the process list,
        and both of those said the bar was fine on a boot where the top of the
        screen was black. A bar that is running is not a bar that is drawn.

        Appended, with the time and the event that caused it, and never more than
        forty lines: iso-20261226-1712 wrote this file once, at the tick before
        the window existed, and then stopped writing it at all, which said the
        process had stopped iterating its main loop without saying where. A
        timeline says where.
        """
        geom = "none"
        mapped = 0
        try:
            win = self.get_window()
            if win is not None:
                # is_viewable() rather than the MAPPED flag: this PyGObject does
                # not expose Gdk.WindowState.MAPPED at all, and a check that
                # raises is a check that says nothing
                mapped = 1 if win.is_viewable() else 0
                g = win.get_geometry()
                geom = "%dx%d+%d+%d" % (g.width, g.height, g.x, g.y)
        except Exception as exc:                     # noqa: BLE001
            diag.warn("vigil-bar", "could not read its own window geometry", exc)
        screen = Gdk.Screen.get_default()
        path = self._state_path()
        line = "%s %s mapped=%d geom=%s screen=%s ticks=%d\n" % (
            time.strftime("%H:%M:%S"), event, mapped, geom,
            "%dx%d" % (screen.get_width(), screen.get_height()) if screen else "none",
            getattr(self, "_ticks", 0))
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            lines = []
            try:
                with open(path) as fh:
                    lines = fh.readlines()[-39:]
            except OSError:
                lines = []
            with open(path, "w") as fh:
                fh.writelines(lines + [line])
        except OSError as exc:
            diag.warn("vigil-bar", "could not write %s" % path, exc)

    def _on_map(self, _widget, _event):
        win = self.get_window()
        if win is not None:
            g = win.get_geometry()
            diag.warn("vigil-bar", "mapped at %dx%d+%d+%d" % (
                g.width, g.height, g.x, g.y))
            # the move is put on the idle queue: a map handler that talks to X
            # while the window is being mapped is a handler that can wait for a
            # window manager that is not there yet
            GLib.idle_add(self._settle, win)
        self._write_state("map")
        return False

    def _settle(self, win):
        try:
            win.move(0, 0)
        except Exception as exc:                     # noqa: BLE001
            diag.warn("vigil-bar", "could not move its window to the top edge", exc)
        self._write_state("settle")
        return False

    # -- measurement -------------------------------------------------------
    def _net_bytes(self):
        """Every interface that is not loopback, added up.

        This used to read eth0 and then any name starting with "en", which is a
        guess about what the machine calls its network: the live image's Wi-Fi
        interface is wlan0 and a VM's is often ens3, so the readout sat at "--"
        on the very machines it was built for. /proc/net/dev lists them all, and
        summing the ones that are not lo is both simpler and true.
        """
        total = None
        try:
            with open("/proc/net/dev") as fh:
                for line in fh:
                    name, _, rest = line.partition(":")
                    name = name.strip()
                    if not name or name == "lo" or name == "Inter-|":
                        continue
                    fields = rest.split()
                    if len(fields) < 9:
                        continue
                    total = (total or 0) + int(fields[0]) + int(fields[8])
        except (OSError, ValueError) as exc:
            diag.warn("vigil-bar", "could not read the network counters", exc)
            return None
        return total

    def _swap(self):
        """Swap in use, as a percentage, or None when the machine has none."""
        info = {}
        try:
            with open("/proc/meminfo") as fh:
                for line in fh:
                    k, v = line.split(":", 1)
                    info[k] = int(v.split()[0])
        except (OSError, ValueError) as exc:
            diag.warn("vigil-bar", "could not read swap usage", exc)
            return None
        total = info.get("SwapTotal") or 0
        if total <= 0:
            # a machine with no swap is not "0% used", it has nothing to report,
            # and the bar says so rather than drawing a reassuring zero
            return None
        free = info.get("SwapFree") or 0
        return 100.0 * (total - free) / total

    def _cpu_load(self):
        try:
            with open("/proc/stat") as fh:
                parts = [int(x) for x in fh.readline().split()[1:]]
        except OSError:
            return None
        idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
        total = sum(parts)
        prev = getattr(self, "_prev_cpu", None)
        self._prev_cpu = (idle, total)
        if not prev:
            return None
        di, dt = idle - prev[0], total - prev[1]
        if dt <= 0:
            return None
        return max(0.0, min(100.0, 100.0 * (1.0 - di / dt)))

    def _mem(self):
        info = {}
        try:
            with open("/proc/meminfo") as fh:
                for line in fh:
                    k, v = line.split(":", 1)
                    info[k] = int(v.split()[0])
        except OSError:
            return None
        total = info.get("MemTotal")
        avail = info.get("MemAvailable")
        if not total or not avail:
            return None
        return 100.0 * (total - avail) / total

    def _checks(self):
        """Start the security readout, and never on the drawing thread.

        The six checks shell out (apt, nft, the firewall record). On an emulated
        machine they are seconds of work, and a bar whose main loop is inside
        them is a bar that is not drawing - which is indistinguishable, on a
        photograph, from a bar that is not there. One at a time, in the
        background, with the answer put back on the drawing thread.
        """
        if getattr(self, "_checking", False):
            return True
        self._checking = True
        threading.Thread(target=self._checks_work, daemon=True).start()
        return True

    def _checks_work(self):
        try:
            s = summary.summarise(checks.run_all())
        except (OSError, ValueError, KeyError) as exc:
            # the bar keeps drawing; the readout says it could not measure rather
            # than showing a stale or invented state
            diag.warn("vigil-bar", "could not read the security summary", exc)
            GLib.idle_add(self.readouts["watch"].set_text, "WATCH ?")
        else:
            colour = s.get("colour") or DIM
            GLib.idle_add(self.readouts["watch"].set_markup,
                          'WATCH <span foreground="%s">%s</span>'
                          % (colour, s.get("text", "")))
        finally:
            self._checking = False

    @staticmethod
    def _workspace_names(count):
        """The names the session gives its workspaces, if it names them.

        They come from xfconf rather than being hardcoded here, so the bar and
        the window manager cannot disagree about what workspace 3 is called.
        """
        try:
            out = subprocess.run(
                ["xfconf-query", "-c", "xfwm4", "-p", "/general/workspace_names"],
                capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            # a machine without xfconf names its workspaces 01, 02, 03; that is a
            # normal state, so this is said once, and not at all when the tool is
            # simply not installed
            if not isinstance(exc, FileNotFoundError):
                diag.warn("vigil-bar", "could not read the workspace names", exc)
            return []
        names = [ln.strip() for ln in out.splitlines()
                 if ln.strip() and not ln.startswith("Value is an array")]
        return names[-count:] if len(names) >= count else names

    def _on_ws_click(self, _widget, event, index):
        if event.button != 1:
            return False
        for cmd in (["xdotool", "set_desktop", str(index)],
                    ["wmctrl", "-s", str(index)]):
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return True
            except FileNotFoundError:
                continue
        return True

    def _tick(self):
        self._ticks = getattr(self, "_ticks", 0) + 1
        if self._ticks <= 3 or self._ticks % 10 == 0:
            self._write_state("tick")
        cpu = self._cpu_load()
        self.readouts["cpu"].set_markup(
            'CPU <span foreground="#EDF1F6">%s</span>'
            % ("--" if cpu is None else "%d%%" % round(cpu)))
        mem = self._mem()
        self.readouts["mem"].set_markup(
            'MEM <span foreground="#EDF1F6">%s</span>'
            % ("--" if mem is None else "%d%%" % round(mem)))
        swap = self._swap()
        self.readouts["swap"].set_markup(
            'SWAP <span foreground="#EDF1F6">%s</span>'
            % ("--" if swap is None else "%d%%" % round(swap)))
        now_net = self._net_bytes()
        now = time.monotonic()
        rate = None
        if now_net is not None and self.prev_net is not None and now > self.prev_t:
            rate = (now_net - self.prev_net) / (now - self.prev_t) / 1024.0
        self.prev_net, self.prev_t = now_net, now
        self.readouts["net"].set_markup(
            'NET <span foreground="#EDF1F6">%s</span>'
            % ("--" if rate is None else "%.0fK" % rate))

        self.clock.set_text(time.strftime("%a %d %b  %H:%M"))
        try:
            active = Gdk.Screen.get_default().get_active_workspace().get_number()
            for i, lab in enumerate(self.ws_labels):
                ctx = lab.get_style_context()
                if i == active:
                    ctx.add_class("on")
                else:
                    ctx.remove_class("on")
        except (AttributeError, TypeError) as exc:
            diag.warn("vigil-bar", "could not mark the active workspace", exc)
        return True


def main(argv=None):
    # A stack, forty-five seconds in, whether or not anything is wrong. The boot
    # of iso-20261226-1712 mapped the bar's window and then never ran another
    # tick, and there was no way to tell from the log whether it was waiting on
    # X, on a font, or on a check that shells out.
    try:
        import faulthandler
        faulthandler.enable()
        faulthandler.dump_traceback_later(45, exit=False)
    except Exception:                                # noqa: BLE001
        pass
    argv = list(sys.argv[1:] if argv is None else argv)
    width, height = 1920, 38
    if "--size" in argv:
        w, h = argv[argv.index("--size") + 1].split("x")
        width, height = int(w), int(h)
    icons = {}
    if "--mark" in argv:
        try:
            icons["mark"] = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                argv[argv.index("--mark") + 1], 18, 18, True)
        except (OSError, ValueError) as exc:
            diag.warn("vigil-bar", "could not load the mark at %r" % (argv[argv.index("--mark") + 1],), exc)
    screen = Gdk.Screen.get_default()
    if screen is None:
        # no display: say so in one line instead of dying inside GTK, where the
        # traceback names a stylesheet and not the thing that is missing
        print("vigil-bar: no display to draw on", file=sys.stderr)
        return 1
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    # the shared theme after the inline one, so the bar's plate, the workspace
    # chips and the hover states come from the same file as every other surface
    # instead of being a second, drifting copy of the look
    ui.install_theme()
    bar = Bar(width=width, height=height, icons=icons)
    bar.connect("destroy", Gtk.main_quit)
    bar.show_all()
    # After the window exists, not before: see the note in Bar.__init__. The dock
    # has always done it this way and has always been on screen.
    bar.move(0, 0)
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
