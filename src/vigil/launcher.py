#!/usr/bin/env python3
"""The VIGIL launcher: the tool panel behind the mark.

Clicking the VIGIL mark in the panel header opens this. It lists the toolkit by
section, the way a distro's application menu does, and every entry is a real
binary name.

The rule, and there is no exception to it: an entry is only shown as ready when
that binary is actually on this machine. The check runs with which() each time
the panel opens. A tool that is missing is still listed, greyed, and says so -
never hidden, never shown as if it worked.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk  # noqa: E402

from . import diag, toolctl, ui  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tools.json")
ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tool-icons.json")
DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tool-docs.json")
ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# Sections in the order they are shown. All of these come from the catalogue.
ORDER = ["Recon", "Network", "Web", "Wireless", "Access",
         "Forensics", "Reversing", "Protection", "Defence", "Automation", "Report"]

# One plain sentence per section, shown under the name in the rail. A person who
# does not know the jargon should be able to pick the right section from it.
SECTIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tools.json")

# A tool opens where the user can see it. No sudo, no pkexec, no hidden shell.
TERMINALS = [
    ("xfce4-terminal", ["--command", "\"{runner}\" {cmd}"]),
    ("x-terminal-emulator", ["--command", "\"{runner}\" {cmd}"]),
    ("gnome-terminal", ["--", "{runner}", "{cmd}"]),
    ("konsole", ["-e", "{runner}", "{cmd}"]),
    ("xterm", ["-e", "{runner}", "{cmd}"]),
]

RUNNER = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "..", "bin", "vigil-run"))

CSS = b"""
popover, popover.background, .launcher { background-color: #0C0F14; background-image: none; }
popover, popover.background { border: 1px solid #2A3240; border-radius: 10px; }
.launcher { border: none; }
.launcher viewport, .launcher scrolledwindow, .launcher scrolledwindow undershoot,
.launcher scrolledwindow overshoot { background-color: transparent; border: none; box-shadow: none; }
.launch-head { padding: 14px 18px 2px 18px; }
.launch-kicker { font-size: 10px; letter-spacing: 2.2px; font-weight: 700; color: #FF6A00; }
.launch-count { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #6E7683; }
.launcher entry { background-image: none; background-color: #12161E; border: 1px solid #2A3240;
                  border-radius: 8px; color: #EDF1F6; padding: 7px 10px; font-size: 12px;
                  box-shadow: none; }
.launcher entry image { color: #6E7683; }
.hint { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #5A626F; }
.side { padding: 2px 8px 12px 12px; }
.side button { background-image: none; background-color: transparent; border: none;
               border-radius: 7px; padding: 6px 10px; color: #98A0AD; font-size: 12px;
               box-shadow: none; outline: none; text-shadow: none; }
.side button:hover { background-color: #161B24; color: #EDF1F6; }
.side button.active { background-color: #1B2129; color: #FF6A00; }
.side .n { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #5A626F; }
.side-note { font-size: 9px; color: #4C5460; }
.toolicon { margin-right: 2px; }
.meta { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #5A626F; }
button.mode { background-image: none; background-color: #12161E; color: #98A0AD;
              border: 1px solid #2A3240; border-radius: 6px; padding: 3px 9px;
              font-family: "JetBrains Mono", monospace; font-size: 9px; letter-spacing: 1.2px; }
button.mode:hover { color: #EDF1F6; border-color: #FF6A00; }
.side button.active .n { color: #FF6A00; }
.tool { padding: 9px 14px 9px 4px; border-bottom: 1px solid #161B24; }
.tool .cmd { font-family: "JetBrains Mono", monospace; font-size: 12px; font-weight: 700; color: #EDF1F6; }
.tool .cmd.missing { color: #79808C; font-weight: 400; }
.tool .desc { font-size: 11px; color: #98A0AD; }
.tool .desc.missing { color: #4C5460; }
button.toolbtn { background-image: none; background-color: transparent; border: none;
                 border-radius: 0; padding: 0; box-shadow: none; outline: none; }
button.toolbtn:hover { background-color: #161B24; }
button.toolbtn:hover .cmd { color: #FF6A00; }
.note { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #8B93A1; }
.pill { font-family: "JetBrains Mono", monospace; font-size: 9px; letter-spacing: 1.1px; padding: 3px 7px; border-radius: 5px; }
.pill.ready { color: #3DDC84; background-color: #0E1A13; }
.pill.missing { color: #6E7683; background-color: #161B24; }
.pill.root { color: #FFB020; background-color: #1E1608; }
.launch-foot { padding: 10px 18px; border-top: 1px solid #2A3240; font-size: 10px; color: #6E7683; }
.markbtn { background-image: none; background-color: transparent; border: none; padding: 0; }
.markbtn:hover { background-color: #14181F; border-radius: 8px; }
"""


def _arithmetic(text):
    """Return the value of a plain arithmetic expression, or None.

    Only numbers and the four operators, so the field can never run anything.
    """
    import ast
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
               ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.USub, ast.UAdd)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            return None
    try:
        value = eval(compile(tree, "<field>", "eval"), {"__builtins__": {}}, {})
    except (ArithmeticError, ValueError) as exc:  # ZeroDivisionError is an ArithmeticError
        diag.warn("vigil-launcher", "could not work out %r" % (text,), exc)
        return None
    if isinstance(value, float):
        return ("%.6f" % value).rstrip("0").rstrip(".")
    return value if isinstance(value, int) else None


def _theme_icon(cmd):
    """The installed package's own icon for this command, if the theme has one."""
    name = (cmd or "").split()[0]
    if not name:
        return None
    try:
        theme = Gtk.IconTheme.get_default()
        info = theme.lookup_icon(name, 24, 0)
        if info is None and name.endswith("-ng"):
            info = theme.lookup_icon(name[:-3], 24, 0)
        return info.get_filename() if info is not None else None
    except (AttributeError, TypeError) as exc:
        # no icon theme at all is normal on a bare X server, not an error worth a
        # line for every row; anything else here is worth knowing about
        if Gtk.IconTheme.get_default() is not None:
            diag.warn("vigil-launcher", "could not look up an icon for %r" % (name,), exc)
        return None


class Launcher(Gtk.Popover):
    def __init__(self):
        super().__init__()
        self.set_position(Gtk.PositionType.BOTTOM)
        self.set_modal(False)
        self.set_border_width(1)
        self.tools = self._load()
        self.section = "All"
        self.query = ""
        # how much is shown, never what is true: READY / NOT INSTALLED is shown in
        # both modes, and no tool is hidden in either. The answer comes from the
        # first-run chooser (~/.config/vigil/view.json) and is saved when changed.
        self.advanced = ui.read_view_mode() == "advanced"
        self.states = {}
        self.side_buttons = {}
        self._build()
        self.connect("show", self._on_show)

    # -- data -------------------------------------------------------------
    def _load(self):
        try:
            with open(DATA, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            diag.warn("vigil-launcher", "could not read the catalogue at %s" % DATA, exc)
            return []
        tools = doc.get("tools", [])
        # section notes: one plain sentence per section, for the rail
        self.section_notes = {s["name"]: s.get("note", "") for s in doc.get("sections", [])}
        # icons: one per tool, from the recorded manifest; a tool with no recorded
        # icon shows none rather than an invented one
        try:
            with open(ICONS, encoding="utf-8") as fh:
                man = json.load(fh).get("tools", {})
        except (OSError, ValueError) as exc:
            diag.warn("vigil-launcher", "could not read the icon manifest at %s" % ICONS, exc)
            man = {}
        for t in tools:
            rel = (man.get(t["name"]) or {}).get("icon")
            t["icon_path"] = os.path.join(ICON_DIR, rel) if rel else None
        # per-tool documentation: the Arabic line, the invocation and its source,
        # and whether the tool is graphical (no command line to type)
        try:
            with open(DOCS, encoding="utf-8") as fh:
                docs = json.load(fh).get("tools", {})
        except (OSError, ValueError) as exc:
            diag.warn("vigil-launcher", "could not read the documentation at %s" % DOCS, exc)
            docs = {}
        for t in tools:
            d = docs.get(t["name"]) or {}
            t["ar"] = d.get("plain_ar")
            t["invocation"] = d.get("invocation")
            t["invocation_source"] = d.get("invocation_source")
            t["gui"] = bool(d.get("gui"))
        return tools

    def _check(self):
        """Which of these binaries is on this machine, right now."""
        self.states = {}
        for t in self.tools:
            cmd = t.get("command") or t.get("name")
            self.states[t["name"]] = shutil.which(cmd) is not None

    def _sections(self):
        seen = []
        for t in self.tools:
            if t["category"] not in seen:
                seen.append(t["category"])
        ordered = [c for c in ORDER if c in seen]
        ordered += [c for c in seen if c not in ordered]
        return ordered

    # -- ui ---------------------------------------------------------------
    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("launcher")
        root.set_size_request(830, 540)
        # drawn before the children, so the ghost sits behind the list instead of
        # over the rows
        root.connect("draw", self._draw_ghost)
        self.add(root)

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        head.get_style_context().add_class("launch-head")
        kick = Gtk.Label(label="TOOLKIT")
        kick.get_style_context().add_class("launch-kicker")
        kick.set_xalign(0)
        head.pack_start(kick, False, False, 0)
        self.count_lbl = Gtk.Label(label="")
        self.count_lbl.get_style_context().add_class("launch-count")
        self.count_lbl.set_xalign(1)
        head.pack_end(self.count_lbl, False, False, 0)
        self.mode_btn = Gtk.Button(label="ADVANCED" if self.advanced else "SIMPLE")
        self.mode_btn.get_style_context().add_class("mode")
        self.mode_btn.set_tooltip_text(
            "Simple shows the name and what the tool does. Advanced adds the command, "
            "the package and how it is packaged. The installed state is shown in both.")
        self.mode_btn.connect("clicked", self._toggle_mode)
        head.pack_end(self.mode_btn, False, False, 0)
        root.pack_start(head, False, False, 0)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search a tool, a command, or what it does")
        self.search.connect("search-changed", self._on_search)
        self.search.connect("key-press-event", self._on_entry_key)
        wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        wrap.set_margin_start(18)
        wrap.set_margin_end(18)
        wrap.set_margin_top(10)
        wrap.set_margin_bottom(12)
        wrap.pack_start(self.search, True, True, 0)
        hint = Gtk.Label(label="type to filter")
        hint.get_style_context().add_class("hint")
        hint.set_margin_start(10)
        wrap.pack_start(hint, False, False, 0)
        root.pack_start(wrap, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.pack_start(body, True, True, 0)

        self.side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.side.get_style_context().add_class("side")
        self.side.set_size_request(196, -1)
        body.pack_start(self.side, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_shadow_type(Gtk.ShadowType.NONE)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.list.set_margin_start(8)
        self.list.set_margin_end(14)
        scroll.add(self.list)
        body.pack_start(scroll, True, True, 0)

        foot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        foot.get_style_context().add_class("launch-foot")
        rule = Gtk.Label(
            label="Every entry is looked up on this machine with which() when this panel opens. "
                  "Missing tools stay listed and say so — none is hidden and none is shown as working.")
        rule.set_line_wrap(True)
        rule.set_xalign(0)
        foot.pack_start(rule, False, False, 0)
        runrule = Gtk.Label(
            label="A ready tool opens in a terminal as you. Nothing here runs as root, "
                  "and a setuid binary asks first.")
        runrule.set_line_wrap(True)
        runrule.set_xalign(0)
        runrule.get_style_context().add_class("note")
        foot.pack_start(runrule, False, False, 0)
        self.note_lbl = Gtk.Label(label="")
        self.note_lbl.set_xalign(0)
        self.note_lbl.get_style_context().add_class("note")
        foot.pack_start(self.note_lbl, False, False, 0)
        root.pack_start(foot, False, False, 0)
        root.show_all()

    def _draw_ghost(self, widget, cr):
        ui.paint_mark(cr, widget.get_allocated_width(), widget.get_allocated_height(),
                      mark_height=240, alpha=0.03, anchor="bottom-right", bleed=-24)
        return False

    def _build_side(self):
        for child in self.side.get_children():
            self.side.remove(child)
        self.side_buttons = {}

        counts = {}
        for t in self.tools:
            counts.setdefault(t["category"], [0, 0])
            counts[t["category"]][0] += 1
            if self.states.get(t["name"]):
                counts[t["category"]][1] += 1

        entries = [("All", len(self.tools), sum(1 for v in self.states.values() if v))]
        entries += [(c, counts[c][0], counts[c][1]) for c in self._sections()]

        for name, total, ready in entries:
            btn = Gtk.Button()
            btn.get_style_context().add_class("side-btn")
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            lbl = Gtk.Label(label=name)
            lbl.set_xalign(0)
            col.pack_start(lbl, False, False, 0)
            note = getattr(self, "section_notes", {}).get(name)
            if note:
                sub = Gtk.Label(label=note)
                sub.get_style_context().add_class("side-note")
                sub.set_xalign(0)
                sub.set_ellipsize(3)  # Pango.EllipsizeMode.END
                col.pack_start(sub, False, False, 0)
            row.pack_start(col, True, True, 0)
            n = Gtk.Label(label="%d/%d" % (ready, total))
            n.get_style_context().add_class("n")
            n.set_xalign(1)
            row.pack_end(n, False, False, 0)
            btn.add(row)
            btn.connect("clicked", lambda _b, s=name: self._select(s))
            if name == self.section:
                btn.get_style_context().add_class("active")
            self.side_buttons[name] = btn
            self.side.pack_start(btn, False, False, 0)
        self.side.show_all()

    def _select(self, section):
        self.section = section
        for name, btn in self.side_buttons.items():
            ctx = btn.get_style_context()
            if name == section:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self._fill()

    def _toggle_mode(self, _btn):
        self.advanced = not self.advanced
        self.mode_btn.set_label("ADVANCED" if self.advanced else "SIMPLE")
        # the switch writes the same value the first-run chooser writes, so the
        # next launch opens in the mode the person last chose
        ui.write_view_mode("advanced" if self.advanced else "simple")
        self._fill()

    def _on_search(self, entry):
        self.query = entry.get_text().strip()
        self._fill()

    def _on_entry_key(self, _entry, event):
        """Enter runs the first thing on the list, arrows move between rows."""
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            first = self._first_target()
            if first is not None:
                first.clicked()
            return True
        if event.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            self._step_focus(1 if event.keyval == Gdk.KEY_Down else -1)
            return True
        return False

    def _targets(self):
        out = []
        for child in self.list.get_children():
            if isinstance(child, Gtk.Button):
                out.append(child)
        return out

    def _first_target(self):
        t = self._targets()
        return t[0] if t else None

    def _step_focus(self, step):
        t = self._targets()
        if not t:
            return
        try:
            i = t.index(self.get_focus())
        except ValueError:
            i = -1
        nxt = max(0, min(len(t) - 1, i + step))
        t[nxt].grab_focus()

    def _on_show(self, *_):
        self._check()
        self._build_side()
        self._fill()
        ready = sum(1 for v in self.states.values() if v)
        self.count_lbl.set_text("%d of %d installed · checked %s"
                                % (ready, len(self.tools), time.strftime("%H:%M:%S")))
        self.search.grab_focus()

    def _fill(self):
        for child in self.list.get_children():
            self.list.remove(child)

        q = self.query.lower()
        shown = 0

        # Before the catalogue: the three things a single field owes you that a
        # list of tools cannot - a sum, a file, and our own verbs. KRunner is
        # the reference for a field that answers instead of only filtering.
        for extra in self._extras(self.query):
            self.list.pack_start(self._action_row(extra), False, False, 0)
            shown += 1

        # Two characters match almost everything in a 96-entry catalogue, so the
        # field does not filter until there are three of them.
        if len(q) < 3:
            q = ""
        for t in self.tools:
            if self.section != "All" and t["category"] != self.section:
                continue
            hay = " ".join([t["name"], t.get("command", ""), t.get("description", ""),
                            t["category"]]).lower()
            if q and q not in hay:
                continue
            self.list.pack_start(self._row(t), False, False, 0)
            shown += 1

        if shown == 0:
            empty = Gtk.Label(label="Nothing in the catalogue matches that.")
            empty.get_style_context().add_class("desc")
            empty.set_xalign(0)
            self.list.pack_start(empty, False, False, 0)
        self.list.show_all()

    def _extras(self, raw):
        """What else the field can answer: a sum, a path, one of our verbs."""
        q = (raw or "").strip()
        out = []
        if not q:
            return out

        val = _arithmetic(q)
        if val is not None:
            out.append({"kind": "sum", "label": "%s = %s" % (q, val),
                        "desc": "the field answers arithmetic; Enter copies the result",
                        "value": str(val)})

        low = q.lower()
        for verb, target, desc in (
                ("checks", "vigil-panel", "the six checks, measured now"),
                ("vigil checks", "vigil-panel", "the six checks, measured now"),
                ("panel", "vigil-panel", "the security panel"),
                ("status", "vigil status", "the same six checks in text")):
            if low == verb:
                out.append({"kind": "verb", "label": verb, "desc": desc,
                            "target": target})

        if q.startswith("/") or q.startswith("~"):
            import glob
            hits = sorted(glob.glob(os.path.expanduser(q) + "*"))[:6]
            for hit in hits:
                out.append({"kind": "file", "label": os.path.basename(hit),
                            "desc": hit, "target": hit})
        return out

    def _action_row(self, extra):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.get_style_context().add_class("tool")
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        lab = Gtk.Label(label=extra["label"])
        lab.get_style_context().add_class("cmd")
        lab.set_xalign(0)
        desc = Gtk.Label(label=extra["desc"])
        desc.get_style_context().add_class("desc")
        desc.set_xalign(0)
        left.pack_start(lab, False, False, 0)
        left.pack_start(desc, False, False, 0)
        row.pack_start(left, True, True, 0)
        btn = Gtk.Button()
        btn.get_style_context().add_class("toolbtn")
        btn.add(row)
        btn.set_relief(Gtk.ReliefStyle.NONE)
        btn.connect("clicked", lambda _b, e=extra: self._run_extra(e))
        return btn

    def _run_extra(self, extra):
        if extra["kind"] == "sum":
            try:
                clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
                clip.set_text(extra["value"], -1)
                self._note("%s - copied to the clipboard" % extra["label"])
            except (AttributeError, TypeError) as exc:
                diag.warn("vigil-launcher", "could not copy %r" % (extra["label"],), exc)
                self._note(extra["label"])
            return
        target = extra["target"]
        if extra["kind"] == "file":
            try:
                subprocess.Popen(["xdg-open", target],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self._note("opening %s" % target)
            except (OSError, ValueError) as exc:
                self._note("could not open it: %s" % exc)
            return
        try:
            subprocess.Popen(["vigil-panel"] if target == "vigil-panel" else target.split(),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._note("running %s" % target)
        except (OSError, ValueError) as exc:
            self._note("could not start it: %s" % exc)

    # -- running ----------------------------------------------------------
    def _note(self, text):
        self.note_lbl.set_text(text)

    def _terminal(self):
        for name, template in TERMINALS:
            if shutil.which(name):
                return name, template
        return None, None

    def _confirm_setuid(self, cmd, path):
        dlg = Gtk.MessageDialog(transient_for=None, flags=0,
                                message_type=Gtk.MessageType.WARNING,
                                buttons=Gtk.ButtonsType.YES_NO,
                                text="%s is setuid root" % cmd)
        dlg.format_secondary_text(
            "%s runs with elevated privilege on this machine.\n\nRun it anyway?" % path)
        answer = dlg.run()
        dlg.destroy()
        return answer == Gtk.ResponseType.YES

    def _run(self, t, lab=False):
        cmd = t.get("command") or t["name"]
        if not re.match(r"^[A-Za-z0-9._+-]+$", cmd):
            self._note("refused: %r is not a plain binary name" % cmd)
            return
        path = shutil.which(cmd)
        if not path:
            self._note("not installed: %s is not on this machine" % cmd)
            return
        try:
            mode = os.stat(path).st_mode
        except OSError:
            mode = 0
        if mode & stat.S_ISUID:
            if not self._confirm_setuid(cmd, path):
                self._note("cancelled: %s is setuid and was not run" % cmd)
                return
        # a graphical tool opens as itself; there is no command line to type
        if t.get("gui"):
            try:
                subprocess.Popen([path], close_fds=True)
            except OSError as exc:
                self._note("could not start %s: %s" % (cmd, exc))
                return
            self._note("opened %s" % cmd)
            return
        if lab:
            # a lab of its own, named after the tool: the same tool run twice
            # lands in the same lab, so the work is still there next time
            labname = "%s-lab" % re.sub(r"[^A-Za-z0-9._-]", "-", cmd)
            cmd = "vigil lab run %s %s" % (labname, cmd)
            self._note("starting %s inside lab %s" % (t.get("command") or t["name"], labname))

        term, template = self._terminal()
        if not term:
            self._note("no terminal found to run %s in" % cmd)
            return
        runner = RUNNER if os.path.exists(RUNNER) else "vigil-run"
        argv = [term] + [a.format(cmd=cmd, runner=runner) for a in template]
        try:
            subprocess.Popen(argv, close_fds=True)
        except OSError as exc:
            self._note("could not start %s: %s" % (term, exc))
            return
        self._note("started %s in %s" % (cmd, term))

    def _row(self, t):
        ready = bool(self.states.get(t["name"]))
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.get_style_context().add_class("tool")

        icon_path = t.get("icon_path")
        if not icon_path:
            # A tool that is installed carries its own icon in the icon theme.
            # That is the real mark of the real project, shipped by the package
            # itself, so nothing is drawn or invented here. A tool that is not
            # installed, or one whose package ships no icon, shows a neutral
            # glyph instead of a made-up logo.
            icon_path = _theme_icon(t.get("command") or t["name"])
        if icon_path and os.path.exists(icon_path):
            img = Gtk.Image()
            img.set_from_file(icon_path)
            img.set_pixel_size(28)
            img.set_valign(Gtk.Align.CENTER)
            img.get_style_context().add_class("toolicon")
            row.pack_start(img, False, False, 0)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        cmd = Gtk.Label(label=t.get("command") or t["name"])
        cmd.get_style_context().add_class("cmd")
        if not ready:
            cmd.get_style_context().add_class("missing")
        cmd.set_xalign(0)
        desc = Gtk.Label(label=t.get("ar") or t.get("description", ""))
        desc.get_style_context().add_class("desc")
        if not ready:
            desc.get_style_context().add_class("missing")
        desc.set_xalign(0)
        desc.set_line_wrap(True)
        left.pack_start(cmd, False, False, 0)
        left.pack_start(desc, False, False, 0)
        if self.advanced:
            if t.get("gui"):
                how = "أداة رسومية — تُفتح من القائمة، بلا سطر أوامر"
            elif t.get("invocation"):
                how = "$ %s" % t["invocation"]
            else:
                how = "لم يُسجَّل بعد أمر التشغيل من مصدره"
            howl = Gtk.Label(label=how)
            howl.get_style_context().add_class("meta")
            howl.set_xalign(0)
            howl.set_line_wrap(True)
            left.pack_start(howl, False, False, 0)
            meta = Gtk.Label(label="%s · package %s · tier %s — %s" % (
                t.get("command") or t["name"], t.get("package", "?"),
                t.get("tier", "?"), t.get("tier_basis", "")))
            meta.get_style_context().add_class("meta")
            meta.set_xalign(0)
            meta.set_line_wrap(True)
            left.pack_start(meta, False, False, 0)
        row.pack_start(left, True, True, 0)

        # Three states, because there are three: on the user's PATH and runnable
        # here; installed where only root can reach it; not on the machine.
        root_only = toolctl.needs_root(t)
        if root_only:
            pill = Gtk.Label(label="ROOT")
            pill.get_style_context().add_class("pill")
            pill.get_style_context().add_class("root")
        else:
            pill = Gtk.Label(label="READY" if ready else "NOT INSTALLED")
            pill.get_style_context().add_class("pill")
            pill.get_style_context().add_class("ready" if ready else "missing")
        pill.set_valign(Gtk.Align.CENTER)
        row.pack_end(pill, False, False, 0)

        if root_only:
            row.set_tooltip_text(
                "%s is installed at %s. It needs root, so the menu does not run "
                "it with your own privileges: run it in a terminal with sudo."
                % (t.get("command") or t["name"], toolctl.binary(t)))
            return row

        if not ready:
            row.set_tooltip_text("%s is not installed on this machine (package %s). Nothing to run."
                                 % (t.get("command") or t["name"], t.get("package", "?")))
            return row

        btn = Gtk.Button()
        btn.get_style_context().add_class("toolbtn")
        btn.add(row)
        btn.set_relief(Gtk.ReliefStyle.NONE)
        btn.set_tooltip_text("Run %s in a terminal" % (t.get("command") or t["name"]))
        btn.connect("clicked", lambda _b, tool=t: self._run(tool))
        if self.advanced:
            wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
            wrap.pack_start(btn, True, True, 0)
            lab = Gtk.Button(label="LAB")
            lab.get_style_context().add_class("toolbtn")
            lab.set_valign(Gtk.Align.CENTER)
            lab.set_tooltip_text(
                "Run %s inside a lab: a home of its own and, where the kernel "
                "allows it, no network" % (t.get("command") or t["name"]))
            lab.connect("clicked", lambda _b, tool=t: self._run(tool, lab=True))
            wrap.pack_end(lab, False, False, 0)
            return wrap
        return btn
