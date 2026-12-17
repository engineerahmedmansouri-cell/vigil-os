#!/usr/bin/env python3
"""The gate: VIGIL's entry and login screen.

Why a greeter of our own instead of lightdm-gtk-greeter with a theme: the login
screen is the only screen every session passes through, and in every security
distribution it is the weakest one. Kali puts a white dialog on a dark wallpaper,
Parrot puts a small card in a corner, BlackArch prints a bare `User:` field. None
of them tells you anything true about the machine you are about to enter.

So this screen does three things at once, in one visual grammar that continues
the boot menu and the desktop:

  1. It says the name, in our mark, at the size the entry deserves.
  2. It states four measured facts about this machine, with UNKNOWN printed
     where it could not measure - the same rule the security panel follows.
  3. It opens: the card dissolves, one accent line crosses the screen, and the
     session starts. That is the whole "loading" - no invented progress bar.

Auth is LightDM's own Greeter API (gir1.2-lightdm-1). Without it the window runs
in demo mode so the surface can be built and captured on a machine that has no
display manager; demo mode never starts a session.
"""
import math
import os
import sys
import time

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("Pango", "1.0")
    from gi.repository import Pango  # noqa: E402
except (ValueError, ImportError):            # pragma: no cover - optional
    Pango = None
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import facts, motion, ui  # noqa: E402

# The gate writes what it did to a file the installer's proof can read after the
# machine is switched off. It prints to stdout too, but a greeter's stdout goes
# wherever LightDM decided to put it, and install test 49 typed a password into
# the card and left no trace of what the card did with it. Never the password
# itself: only what was attempted and what came back.
#
# Which directory that file lives in took two install tests to get right, and
# the lesson is that a greeter cannot create one for itself. It runs as the
# lightdm user, /var/log is root's, and the lightdm package's own log directory
# is root-owned too: install test 54's gate drew the card, refused a wrong
# password and left no log anywhere, because every path it tried was either
# unwritable or on a tmpfs that the power-off threw away. So the directory is
# created for it - /var/log/vigil, by the tmpfiles.d rule this package ships -
# and the list below is the fallback order, with the path that actually worked
# printed on the first line of the log.
LOG_CANDIDATES = tuple(
    p for p in (os.environ.get("VIGIL_GREETER_LOG"),
                "/var/log/vigil/greeter.log",
                "/var/log/lightdm/vigil-greeter.log",
                "/var/lib/lightdm/vigil-greeter.log",
                "/tmp/vigil-greeter.log") if p)
LOG_PATH = None          # set by the first successful write


def note(message):
    global LOG_PATH
    line = "%s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), message)
    for path in ((LOG_PATH,) if LOG_PATH else ()) + LOG_CANDIDATES:
        try:
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)
            with open(path, "a") as fh:
                if fh.tell() == 0:
                    fh.write("# this is the VIGIL gate's own log; it writes here because "
                             "nothing else recorded what the gate did\n")
                fh.write(line)
        except OSError:
            continue
        if LOG_PATH != path:
            LOG_PATH = path
            print("logging to %s" % path)
        break
    print(message)

try:
    gi.require_version("LightDM", "1")
    from gi.repository import LightDM  # noqa: E402
    HAVE_LIGHTDM = True
except (ValueError, ImportError):
    LightDM = None
    HAVE_LIGHTDM = False

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SYSTEM_NAME = "VIGIL"

# The card names the machine, not a person, so it has no user name field - which
# means the greeter has to know whose password it is holding. Install test 54
# showed why that matters: the gate asked LightDM to authenticate the account it
# was running as ("lightdm", because that is whose process it is), so the
# password the installer set could never open the session. The account is the
# machine's operator: named in /etc/vigil/greeter-user when someone says so, and
# otherwise the single human account on the machine.
USER_FILE = os.environ.get("VIGIL_GREETER_USER_FILE", "/etc/vigil/greeter-user")
AUTH_TIMEOUT_S = 10       # how long the card waits for the login service
NOBODY_SHELLS = ("", "/bin/false", "/usr/bin/false", "/bin/sync",
                 "/sbin/nologin", "/usr/sbin/nologin", "/bin/nologin")


def human_accounts():
    """Accounts a person can log in with: a real uid, a real shell."""
    import pwd
    out = []
    try:
        entries = pwd.getpwall()
    except OSError:                              # pragma: no cover - no passwd db
        return out
    for ent in entries:
        if ent.pw_uid < 1000 or ent.pw_uid >= 60000:
            continue
        if ent.pw_name in ("lightdm", "nobody"):
            continue
        if ent.pw_shell in NOBODY_SHELLS:
            continue
        out.append(ent.pw_name)
    return sorted(out)


def login_account():
    """(account, why). account is None when the machine cannot say."""
    try:
        with open(USER_FILE) as fh:
            named = fh.read().strip()
    except OSError:
        named = ""
    if named:
        return named, "%s names it" % USER_FILE
    accounts = human_accounts()
    if len(accounts) == 1:
        return accounts[0], "the only human account on this machine"
    if not accounts:
        return None, "no human account exists"
    return None, "%d human accounts (%s) and no %s" % (
        len(accounts), ", ".join(accounts), USER_FILE)

BG = (0.039, 0.055, 0.078)          # #0A0E14
LINE = (0.106, 0.133, 0.172)        # #1B222C
ACCENT = (1.0, 0.416, 0.0)          # #FF6A00
STATE_COLOURS = {"ok": "#3DDC84", "warn": "#FFC53D",
                 "fail": "#FF5C5C", "unknown": "#6E7683"}

CSS = b"""
window.gate { background-color: #0A0E14; }
.strip { border-bottom: 1px solid #1B222C; padding: 0 22px; min-height: 34px; }
.strip .brand { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #6E7683; }
.strip .clock { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #98A0AD; }
button.stripbtn { background-image: none; background-color: transparent; border: none;
                  border-radius: 4px; padding: 2px 6px; color: #6E7683;
                  font-family: "JetBrains Mono", monospace; font-size: 9px; }
button.stripbtn:hover { color: #EDF1F6; background-color: #14181F; }
.kicker { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #FF6A00; }
.head { font-size: 21px; font-weight: 700; color: #EDF1F6; }
.sub { font-size: 11px; color: #98A0AD; }
.arabic { font-family: "Noto Sans Arabic", sans-serif; font-size: 12px; color: #98A0AD; }
.fact-label { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #5A626F; }
.fact-value { font-family: "JetBrains Mono", monospace; font-size: 13px; color: #EDF1F6; }
.fact-value.warn { color: #FFC53D; }
.fact-value.fail { color: #FF5C5C; }
.fact-value.unknown { color: #6E7683; }
.fact-why { font-size: 10px; color: #4C5460; }
.card { background-color: #10141B; border: 1px solid #2A3240; border-radius: 14px; padding: 24px; }
.who-name { font-size: 17px; font-weight: 600; color: #EDF1F6; }
.who-login { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #6E7683; }
.avatar { background-color: #161B24; border: 1px solid #2A3240; border-radius: 999px; }
.avatar label { font-size: 19px; font-weight: 700; color: #FF6A00; }
.field-label { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #5A626F; }
entry.pw { background-image: none; background-color: #0C0F14; border: 1px solid #2A3240;
           border-radius: 8px; padding: 10px 12px; color: #EDF1F6;
           font-family: "JetBrains Mono", monospace; font-size: 14px; caret-color: #FF6A00;
           box-shadow: none; }
entry.pw:focus { border-color: #FF6A00; }
entry.pw.bad { border-color: #FF5C5C; }
button.enter { background-image: none; background-color: #FF6A00; color: #140A02;
               border: none; border-radius: 8px; padding: 12px; font-weight: 800; font-size: 12px; }
button.enter:hover { background-color: #FF7E1F; }
button.mini { background-image: none; background-color: transparent;
              border: 1px solid #202834; border-radius: 5px; padding: 0 10px;
              min-height: 26px; color: #8892A0; letter-spacing: 0.8px;
              font-family: "JetBrains Mono", monospace; font-size: 9px; }
button.mini:hover { color: #EDF1F6; border-color: #3A4557; }
.err { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #FF5C5C; }
.rule { background-color: #1B222C; }
.card.refused { border-color: #FF5C5C; }
.hint { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #4C5460; }
.lock-name { font-size: 26px; font-weight: 800; color: #F2F4F8; }
.lock-os { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #FF6A00; }
.lock-sub { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #5A626F; }
popover { background-color: #10141B; border: 1px solid #2A3240; border-radius: 10px; }
popover button { background-image: none; background-color: transparent; border: none;
                 border-radius: 6px; padding: 7px 14px; color: #C9D1DB; font-size: 11px; }
popover button:hover { background-color: #161B24; color: #FF6A00; }
"""


def spaced(label, px):
    """Letter spacing, which GTK3 CSS cannot do."""
    if Pango is None:
        return label
    try:
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(px * Pango.SCALE)))
        label.set_attributes(attrs)
    except Exception:                            # noqa: BLE001
        pass
    return label


class Dot(Gtk.DrawingArea):
    """One measured state, as a dot. Colour is the only signal; no text badge."""

    def __init__(self, state):
        super().__init__()
        self.state = state
        self.set_size_request(9, 9)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def set_state(self, state):
        self.state = state
        self.queue_draw()

    def _draw(self, _w, cr):
        colour = STATE_COLOURS.get(self.state, STATE_COLOURS["unknown"])
        r = int(colour[1:3], 16) / 255.0
        g = int(colour[3:5], 16) / 255.0
        b = int(colour[5:7], 16) / 255.0
        cr.set_source_rgba(r, g, b, 1.0 if self.state != "unknown" else 0.75)
        cr.arc(4.5, 4.5, 3.0, 0, 2 * math.pi)
        cr.fill()


class Gate(Gtk.Window):
    """The entry window. One screen, three states: closed, opening, open."""

    INTRO = 1.15          # seconds for the mark to be drawn in
    OPEN = motion.SWEEP_S   # seconds for the gate to open; see vigil/motion.py

    def __init__(self, demo=None, freeze=None, state=None, user=None, name=None):
        super().__init__(title="VIGIL OS")
        self.set_wmclass("vigil-greeter", "VIGIL OS")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.get_style_context().add_class("gate")
        self.set_app_paintable(True)

        self.freeze = freeze
        self.demo = HAVE_LIGHTDM is False if demo is None else demo
        self.greeter = None
        self.login_user, self.login_why = login_account()
        if user:
            self.login_user, self.login_why = user, "named on the command line"
        self.pending_secret = None
        # LightDM's conversation state: a prompt has to be waiting before a
        # password can be handed over, and the refusal text arrives as a message.
        self.prompt_waiting = False
        self.last_message = ""
        self.display_name = name or facts.greeting_name()[0]
        self.t0 = time.monotonic()
        self.phase = "intro"
        self.phase_t0 = self.t0
        self.progress = 0.0

        self._build()
        self._load_facts()
        self._size_to_screen()
        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self._on_key)
        GLib.timeout_add(16, self._tick)
        GLib.timeout_add(1000, self._clock_tick)

    def _size_to_screen(self):
        """Fill the screen, with or without a window manager.

        A greeter runs before the session exists, so there is no window manager
        to honour a fullscreen request on a bare X server; asking for the
        screen's own size is what actually fills it.
        """
        try:
            scr = Gdk.Screen.get_default()
            w, h = scr.get_width(), scr.get_height()
        except Exception:                        # noqa: BLE001
            w, h = 1920, 1080
        self.set_default_size(w, h)
        self.bg.set_size_request(w, h)
        self.move(0, 0)

    # -- construction ------------------------------------------------------
    def _build(self):
        overlay = Gtk.Overlay()
        self.add(overlay)

        self.bg = Gtk.DrawingArea()
        self.bg.connect("draw", self._draw_bg)
        overlay.add(self.bg)

        ui_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        overlay.add_overlay(ui_box)
        self.ui_box = ui_box

        ui_box.pack_start(self._strip(), False, False, 0)
        ui_box.pack_start(self._middle(), True, True, 0)
        ui_box.pack_start(self._bottom(), False, False, 0)

    def _strip(self):
        strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        strip.get_style_context().add_class("strip")

        mark = os.path.join(DATA, "mark-24.png")
        if os.path.exists(mark):
            img = Gtk.Image.new_from_file(mark)
            strip.pack_start(img, False, False, 0)

        brand = Gtk.Label(label="VIGIL OS")
        brand.get_style_context().add_class("brand")
        spaced(brand, 2.2)
        strip.pack_start(brand, False, False, 0)

        self.clock = Gtk.Label(label="")
        self.clock.get_style_context().add_class("clock")
        strip.pack_end(self.clock, False, False, 0)

        self.layout_btn = Gtk.Button(label=self._layout_label())
        self.layout_btn.get_style_context().add_class("stripbtn")
        self.layout_btn.set_tooltip_text("keyboard layout")
        self.layout_btn.connect("clicked", self._cycle_layout)
        strip.pack_end(self.layout_btn, False, False, 6)
        return strip

    def _middle(self):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=48)
        row.set_margin_start(72)
        row.set_margin_end(72)
        row.set_margin_top(26)
        row.set_margin_bottom(26)
        row.pack_start(self._left_column(), True, True, 0)
        row.pack_end(self._card(), False, False, 0)
        return row

    def _left_column(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        col.set_valign(Gtk.Align.CENTER)
        col.set_halign(Gtk.Align.START)

        kick = Gtk.Label(label="THE WATCH")
        kick.get_style_context().add_class("kicker")
        spaced(kick, 3.0)
        kick.set_xalign(0)
        col.pack_start(kick, False, False, 0)

        head = Gtk.Label(label="This machine, right now")
        head.get_style_context().add_class("head")
        head.set_xalign(0)
        col.pack_start(head, False, False, 6)

        ar = Gtk.Label()
        ar.set_text("كل رقم هنا متقاس على الجهاز ده دلوقتي.")
        ar.get_style_context().add_class("arabic")
        ar.set_xalign(0)
        ar.set_line_wrap(True)
        ar.set_max_width_chars(60)
        col.pack_start(ar, False, False, 10)

        self.facts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.facts_box.set_margin_top(12)
        col.pack_start(self.facts_box, False, False, 0)

        foot = Gtk.Label(label="read without root · the full six checks live in the security panel (vigil checks)")
        foot.get_style_context().add_class("hint")
        foot.set_xalign(0)
        foot.set_margin_top(14)
        col.pack_start(foot, False, False, 0)
        return col

    def _card(self):
        """The gate: what you are entering, one password field, one way in.

        Four pieces, because a hundred lines in one function is a hundred lines
        nobody can check: the identity block, the account row, the password
        field, and the footer with the session and the way out.
        """
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("card")
        card.set_size_request(400, -1)
        card.set_valign(Gtk.Align.CENTER)
        self.card = card
        self._card_identity(card)
        self._card_account(card)
        self._card_password(card)
        self._card_footer(card)
        return card

    def _field_label(self, text, spacing=2.4):
        """A small capitalised label above a field, spaced the same way each time."""
        label = Gtk.Label(label=text)
        label.get_style_context().add_class("field-label")
        spaced(label, spacing)
        label.set_xalign(0)
        return label

    def _card_identity(self, card):
        """The card names the system, not a person.

        No avatar, no initial, no personal name anywhere on this screen: the
        thing you are logging into is VIGIL, and the only field is the password
        under it.
        """
        who = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.name_label = Gtk.Label(label=SYSTEM_NAME)
        self.name_label.get_style_context().add_class("who-name")
        self.name_label.set_xalign(0)
        spaced(self.name_label, 5.0)
        who.pack_start(self.name_label, False, False, 0)
        self.login_label = Gtk.Label(label="SECURITY ENGINEERING")
        self.login_label.get_style_context().add_class("who-login")
        self.login_label.set_xalign(0)
        spaced(self.login_label, 2.4)
        who.pack_start(self.login_label, False, False, 0)
        card.pack_start(who, False, False, 0)

    def _card_account(self, card):
        """The login row, which exists only when the machine cannot answer for it.

        One account - what the installer makes - and the card stays a password
        field. More than one, and nothing saying which one this card belongs to,
        and the person is asked, because a gate that guesses the account is a
        gate that refuses the right password.
        """
        self.user_label = self._field_label("LOGIN")
        card.pack_start(self.user_label, False, False, 4)
        self.user_entry = Gtk.Entry()
        self.user_entry.get_style_context().add_class("pw")
        self.user_entry.set_placeholder_text("account")
        self.user_entry.set_text(self.login_user or "")
        self.user_entry.connect("activate", lambda _e: self.entry.grab_focus())
        card.pack_start(self.user_entry, False, False, 0)
        if self.login_user:
            # no_show_all, or show_all() puts the row back on the card
            for widget in (self.user_label, self.user_entry):
                widget.set_no_show_all(True)
                widget.hide()

    def _card_password(self, card):
        card.pack_start(self._field_label("PASSWORD"), False, False, 4)
        self.entry = Gtk.Entry()
        self.entry.get_style_context().add_class("pw")
        self.entry.set_visibility(False)
        self.entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.entry.set_placeholder_text("password")
        self.entry.connect("activate", self._on_submit)
        card.pack_start(self.entry, False, False, 0)

        self.err = Gtk.Label(label="")
        self.err.get_style_context().add_class("err")
        self.err.set_xalign(0)
        self.err.set_no_show_all(True)
        card.pack_start(self.err, False, False, 0)

        self.enter_btn = Gtk.Button(label="ENTER")
        self.enter_btn.get_style_context().add_class("enter")
        if self.enter_btn.get_child() is not None:
            spaced(self.enter_btn.get_child(), 3.2)
        self.enter_btn.connect("clicked", self._on_submit)
        card.pack_start(self.enter_btn, False, False, 2)

        sep = Gtk.Box()
        sep.get_style_context().add_class("rule")
        sep.set_size_request(-1, 1)
        card.pack_start(sep, False, False, 4)

    def _card_footer(self, card):
        """The session you are about to enter, and the way out.

        The keyboard layout lives in the top strip, where it is visible before
        you type, so it is not repeated here.
        """
        mini = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        mini.set_margin_top(4)
        self.session_btn = Gtk.Button(label=self._session_label())
        self.session_btn.get_style_context().add_class("mini")
        self.session_btn.set_tooltip_text("session")
        mini.pack_start(self.session_btn, False, False, 0)

        self.power_btn = Gtk.Button(label="power")
        self.power_btn.get_style_context().add_class("mini")
        self.power_btn.connect("clicked", self._show_power)
        mini.pack_end(self.power_btn, False, False, 0)
        card.pack_start(mini, False, False, 0)

        self.mode_note = Gtk.Label(label="")
        self.mode_note.get_style_context().add_class("hint")
        self.mode_note.set_xalign(0)
        card.pack_start(self.mode_note, False, False, 0)
        if self.demo:
            self.mode_note.set_text("demo auth · no session will start · password: vigil")

    def _bottom(self):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        row.set_margin_start(72)
        row.set_margin_end(72)
        row.set_margin_bottom(34)

        lock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        dash = Gtk.DrawingArea()
        dash.set_size_request(28, 2)
        dash.connect("draw", self._draw_dash)
        lock.pack_start(dash, False, False, 0)

        line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        name = Gtk.Label(label="VIGIL")
        name.get_style_context().add_class("lock-name")
        spaced(name, 6.0)
        line.pack_start(name, False, False, 0)
        os_lbl = Gtk.Label(label="OS")
        os_lbl.get_style_context().add_class("lock-os")
        spaced(os_lbl, 2.6)
        os_lbl.set_valign(Gtk.Align.END)
        os_lbl.set_margin_bottom(5)
        line.pack_start(os_lbl, False, False, 0)
        lock.pack_start(line, False, False, 0)

        sub = Gtk.Label(label="SECURITY ENGINEERING")
        sub.get_style_context().add_class("lock-sub")
        spaced(sub, 2.6)
        sub.set_xalign(0)
        lock.pack_start(sub, False, False, 2)

        build = Gtk.Label(label=facts.build_string())
        build.get_style_context().add_class("lock-sub")
        spaced(build, 2.0)
        build.set_xalign(0)
        lock.pack_start(build, False, False, 0)
        row.pack_start(lock, False, False, 0)

        hint = Gtk.Label(label="ENTER to open  ·  ESC for power")
        hint.get_style_context().add_class("hint")
        row.pack_end(hint, False, False, 0)
        return row

    # -- facts -------------------------------------------------------------
    def _load_facts(self):
        """Four rows, aligned: label in a fixed column, value beside it.

        The `why` line only appears when a state needs explaining, so a healthy
        machine reads as four clean lines and an unhealthy one explains itself.
        """
        for child in self.facts_box.get_children():
            self.facts_box.remove(child)
        self.fact_rows = []
        grid = Gtk.Grid()
        grid.set_row_spacing(9)
        grid.set_column_spacing(14)
        for i, f in enumerate(facts.entry_facts()):
            dot = Dot(f["state"])
            grid.attach(dot, 0, i * 2, 1, 1)

            lab = Gtk.Label(label=f["label"])
            lab.get_style_context().add_class("fact-label")
            spaced(lab, 2.0)
            lab.set_xalign(0)
            lab.set_valign(Gtk.Align.CENTER)
            lab.set_size_request(64, -1)
            grid.attach(lab, 1, i * 2, 1, 1)

            val = Gtk.Label(label=f["value"])
            ctx = val.get_style_context()
            ctx.add_class("fact-value")
            if f["state"] in ("warn", "fail", "unknown"):
                ctx.add_class(f["state"])
            val.set_xalign(0)
            val.set_line_wrap(True)
            val.set_max_width_chars(44)
            grid.attach(val, 2, i * 2, 1, 1)

            why = Gtk.Label(label="")
            why.get_style_context().add_class("fact-why")
            why.set_xalign(0)
            why.set_line_wrap(True)
            why.set_max_width_chars(52)
            if f["why"]:
                why.set_text(f["why"])
                grid.attach(why, 2, i * 2 + 1, 1, 1)
            self.fact_rows.append((dot, val, why, f))
        self.facts_box.pack_start(grid, False, False, 0)
        self.facts_box.show_all()

    # -- drawing -----------------------------------------------------------
    def _draw_dash(self, w, cr):
        cr.set_source_rgb(*ACCENT)
        cr.rectangle(0, 0, w.get_allocated_width(), 2)
        cr.fill()

    def _draw_bg(self, w, cr):
        width = w.get_allocated_width()
        height = w.get_allocated_height()
        cr.set_source_rgb(*BG)
        cr.paint()

        cr.set_line_width(1)
        cr.set_source_rgba(1, 1, 1, 0.028)
        step = 64
        x = 0
        while x < width:
            cr.move_to(x + 0.5, 0)
            cr.line_to(x + 0.5, height)
            x += step
        y = 0
        while y < height:
            cr.move_to(0, y + 0.5)
            cr.line_to(width, y + 0.5)
            y += step
        cr.stroke()

        # The grid stops behind the type: a rule crossing a word reads as a
        # strikethrough, and this screen cannot afford to look like it is
        # crossing anything out.
        fade = cairo.LinearGradient(0, 0, width * 0.46, 0)
        fade.add_color_stop_rgba(0, BG[0], BG[1], BG[2], 0.94)
        fade.add_color_stop_rgba(1, BG[0], BG[1], BG[2], 0.0)
        cr.set_source(fade)
        cr.rectangle(0, 0, width * 0.46, height)
        cr.fill()

        # The mark, drawn in from the left: this is the "dragon opening". It is
        # a reveal, not a scan - nothing is being checked while it plays.
        intro = 1.0 if self.phase != "intro" else self._intro_progress()
        reveal = max(0.02, intro)
        mh = min(height * 0.62, 660)
        mx = (width - mh) / 2.0 + width * 0.10
        my = (height - mh) / 2.0
        cr.save()
        cr.rectangle(0, 0, width * reveal, height)
        cr.clip()
        cr.save()
        cr.translate(width * 0.10, 0)
        ui.paint_mark(cr, width, height, mark_height=mh,
                      alpha=0.045 + 0.025 * intro, anchor="centre", bleed=0)
        cr.restore()
        # The eye. One accent pixel in a room of grey, at the mark's own eye.
        eye_a = max(0.0, min(1.0, (intro - 0.55) / 0.45))
        if eye_a > 0:
            cr.set_source_rgba(ACCENT[0], ACCENT[1], ACCENT[2], 0.55 * eye_a)
            cr.arc(mx + mh * 0.4375, my + mh * 0.371, 3.2, 0, 2 * math.pi)
            cr.fill()
        cr.restore()

        if 0.02 < intro < 0.995:
            cr.set_source_rgba(ACCENT[0], ACCENT[1], ACCENT[2], 0.55)
            cr.set_line_width(1.5)
            cr.move_to(width * reveal, height * 0.18)
            cr.line_to(width * reveal, height * 0.82)
            cr.stroke()

        # Opening: one accent line crosses the room, then the room goes dark.
        if self.phase == "open":
            p = self.progress
            start = getattr(self, "sweep_from", None) or width * 0.72
            # Ease-in: the line gathers speed as it crosses, so the pause at the
            # gate reads as a decision and the crossing as a release.
            e = p * p * (3.0 - 2.0 * p)
            x = start * (1.0 - e)
            # Trail behind the line (the side it has already crossed), so the
            # room reads as being wiped rather than lit from nowhere.
            grad = cairo.LinearGradient(min(width, x + 300), 0, x, 0)
            grad.add_color_stop_rgba(0, ACCENT[0], ACCENT[1], ACCENT[2], 0.0)
            grad.add_color_stop_rgba(1, ACCENT[0], ACCENT[1], ACCENT[2], 0.20)
            cr.set_source(grad)
            cr.rectangle(x, 0, max(0.0, min(300.0, width - x)), height)
            cr.fill()
            cr.set_source_rgba(ACCENT[0], ACCENT[1], ACCENT[2], 0.95)
            cr.set_line_width(2)
            cr.move_to(x, 0)
            cr.line_to(x, height)
            cr.stroke()
            if p > 0.55:
                fade = min(1.0, (p - 0.55) / 0.45)
                cr.set_source_rgba(BG[0], BG[1], BG[2], fade)
                cr.paint()
        return False

    def _intro_progress(self):
        """Seconds since the window opened, as a 0..1 reveal.

        A frozen clock is how a still frame is captured: the animation is the
        same code path, stopped at a known point, not a different renderer.
        """
        if self.freeze is not None:
            return max(0.0, min(1.0, self.freeze / self.INTRO))
        return max(0.0, min(1.0, (time.monotonic() - self.t0) / self.INTRO))

    # -- ticking -----------------------------------------------------------
    def _tick(self):
        if self.phase == "intro":
            self.bg.queue_draw()
            if self._intro_progress() >= 1.0:
                self.phase = "ready"
                self.bg.queue_draw()
                self.entry.grab_focus()
        elif self.phase == "open":
            if self.freeze is not None:
                self.progress = max(0.0, min(1.0, self.freeze))
            else:
                now = time.monotonic()
                self.progress = max(0.0, min(1.0, (now - self.phase_t0) / self.OPEN))
            self.ui_box.set_opacity(max(0.0, 1.0 - self.progress * 1.6))
            self.bg.queue_draw()
            if self.progress >= 1.0 and not getattr(self, "_opened", False):
                self._opened = True
                self._after_open()
        return True

    def _clock_tick(self):
        self.clock.set_text(time.strftime("%a %d %b  %H:%M"))
        return True

    # -- helpers -----------------------------------------------------------
    def _layout_label(self):
        try:
            import subprocess
            out = subprocess.run(["setxkbmap", "-query"], capture_output=True,
                                 text=True, timeout=2).stdout
            for line in out.splitlines():
                if line.startswith("layout:"):
                    return line.split(":", 1)[1].strip().split(",")[0].upper()
        except Exception:                        # noqa: BLE001
            pass
        return "US"

    def _cycle_layout(self, *_a):
        try:
            import subprocess
            cur = self._layout_label().lower()
            nxt = "eg" if cur != "eg" else "us"
            subprocess.run(["setxkbmap", nxt], timeout=2)
            label = nxt.upper()
        except Exception:                        # noqa: BLE001
            label = self._layout_label()
        self.layout_btn.set_label(label)

    def _session_key(self):
        """The session LightDM should start: ours, by the name of its entry.

        start_session_sync(None) means "the default", and the default on an
        installed machine is whatever LightDM picked - stock XFCE. Install test
        57 authenticated correctly, the gate opened, and Debian's desktop
        appeared: the gate worked and the session was somebody else's. So the
        entry is named here, and named in the lightdm drop-in as well, because a
        greeter that dies mid-call must not be the only thing holding it.
        """
        try:
            for entry in sorted(os.listdir("/usr/share/xsessions")):
                if entry.startswith("vigil") and entry.endswith(".desktop"):
                    return entry[: -len(".desktop")]
        except OSError:
            pass
        return None

    def _session_label(self):
        return "VIGIL · XFCE" if self._session_key() else "VIGIL"

    def _show_power(self, btn):
        pop = Gtk.Popover.new(btn)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_border_width(6)
        for label, action in (("Restart", "restart"), ("Shut down", "shutdown"),
                              ("Suspend", "suspend"), ("Log out", "logout")):
            b = Gtk.Button(label=label)
            b.connect("clicked", lambda _b, a=action: self._power(a, pop))
            box.pack_start(b, False, False, 0)
        box.show_all()
        pop.add(box)
        pop.set_relative_to(btn)
        pop.show()

    def _power(self, action, pop=None):
        if pop is not None:
            pop.popdown()
        if self.greeter is not None:
            getattr(self.greeter, action, lambda: None)()
            return
        print("power: %s (demo: nothing to act on)" % action)
        if action in ("shutdown", "restart", "logout"):
            Gtk.main_quit()

    def _on_prompt(self, _greeter, text, prompt_type):
        """LightDM is asking for something. A secret prompt is the password."""
        if prompt_type != LightDM.PromptType.SECRET:
            # A visible prompt is the login name, which the card already holds.
            note("lightdm asked for a visible answer: %r" % (text,))
            return ""
        self.prompt_waiting = True
        secret = self.pending_secret
        if secret is not None:
            self.pending_secret = None
            GLib.idle_add(self._send_pending, secret)
        return 0

    def _on_message(self, _greeter, text, _message_type):
        """What LightDM wants the person to be told - a refusal lives here."""
        self.last_message = text or ""
        if self.phase == "auth" and text:
            note("lightdm message: %s" % text)

    def _on_key(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self._show_power(self.power_btn)
            return True
        return False

    # -- auth --------------------------------------------------------------
    def _on_submit(self, *_a):
        if self.phase in ("auth", "open"):
            return
        secret = self.entry.get_text()
        if not secret:
            self._fail("empty password")
            return
        if self.greeter is None:
            self.phase = "auth"
            note("submit: %d characters, no lightdm connection, demo result"
                 % len(secret))
            GLib.timeout_add(motion.STANDARD_MS, self._demo_result, secret)
            return
        user = self.login_user or self.user_entry.get_text().strip()
        if not user:
            self._fail("no account to open")
            return
        self.phase = "auth"
        self.err.hide()
        # Every attempt starts a new authentication. LightDM ends the
        # conversation when it refuses one, and install test 54 typed a wrong
        # password and then the right one: the second attempt was answered with
        # "the login service is not ready" because the first conversation was
        # already closed, so the right password was never tried at all.
        self.prompt_waiting = False
        self.pending_secret = secret
        note("submit: %d characters for %r; starting an authentication (%s)"
             % (len(secret), user, self.login_why))
        try:
            self.greeter.authenticate(user)
        except Exception as exc:                 # noqa: BLE001
            note("authenticate(%r) raised: %s" % (user, exc))
            self._fail("the login service refused the attempt")
            return
        GLib.timeout_add_seconds(AUTH_TIMEOUT_S, self._auth_timeout)

    def _demo_result(self, secret):
        if secret == os.environ.get("VIGIL_DEMO_PASSWORD", "vigil"):
            self._open()
        else:
            self._fail("wrong password")
        return False

    def _send_pending(self, secret):
        """Hand the password over as soon as LightDM asks for it."""
        if self.greeter is not None and self.prompt_waiting:
            self.prompt_waiting = False
            self.greeter.respond(secret)
        return False

    def _fail(self, message):
        note("refused: %s" % message)
        self.phase = "ready"
        self.pending_secret = None
        self.prompt_waiting = False
        self.err.set_text(message)
        self.err.show()
        ctx = self.entry.get_style_context()
        ctx.add_class("bad")
        self.entry.set_text("")
        self.entry.grab_focus()
        self._flash()

    def _flash(self):
        """A refused password is a state change, not a shove.

        Moving the card fights the box allocator (GTK warns and drops frames);
        a red edge on the same card says the same thing without moving anything.
        """
        ctx = self.card.get_style_context()
        ctx.add_class("refused")
        GLib.timeout_add(motion.ENTER_MS, self._unflash)

    def _unflash(self):
        self.card.get_style_context().remove_class("refused")
        self.entry.get_style_context().remove_class("bad")
        return False

    def _open(self):
        """Remember where the card is, so the line leaves from the gate itself."""
        try:
            self.sweep_from = float(self.card.get_allocation().x)
        except Exception:                        # noqa: BLE001
            self.sweep_from = None
        self.phase = "open"
        self.phase_t0 = time.monotonic()
        self.entry.set_sensitive(False)
        self.enter_btn.set_sensitive(False)

    def _after_open(self):
        if self.greeter is not None:
            # said before the call, not after: LightDM stops this greeter's X
            # server as the session starts, so the process is gone by the time
            # start_session_sync returns and a line written afterwards is a line
            # nobody ever reads
            key = self._session_key()
            note("asking lightdm to start session %r for %r" % (key, self.login_user))
            try:
                self.greeter.start_session_sync(key)
                note("start_session_sync returned")
                return
            except Exception as exc:             # noqa: BLE001
                note("start_session failed: %s" % exc)
        print("gate open · demo mode · the session would start here")
        Gtk.main_quit()

    # -- lightdm -----------------------------------------------------------
    def connect_lightdm(self):
        if not HAVE_LIGHTDM:
            note("no lightdm greeter library on this machine; demo mode, no session will start")
            return False
        try:
            self.greeter = LightDM.Greeter()
            self.greeter.connect_to_daemon_sync()
            self.greeter.connect_sync()
            self.greeter.connect("authentication-complete", self._on_auth_complete)
            # The failure text comes from the prompt conversation, not from a
            # getter: LightDM's Greeter has no get_authentication_failure in this
            # version, and calling it raised AttributeError inside the
            # authentication-complete handler - so the gate could never open a
            # session and could never show a refusal, whatever the password was
            # (install test 52).
            self.greeter.connect("show-prompt", self._on_prompt)
            self.greeter.connect("show-message", self._on_message)
            note("lightdm connected; the card will open %r (%s)"
                 % (self.login_user, self.login_why))
            return True
        except Exception as exc:                 # noqa: BLE001
            note("lightdm unavailable: %s" % exc)
            self.greeter = None
            return False

    def _auth_timeout(self):
        if self.phase == "auth":
            note("no answer from the login service after %ds" % AUTH_TIMEOUT_S)
            self._fail("no answer from the login service")
        return False

    def _on_auth_complete(self, _greeter):
        if self.greeter is None:
            return
        ok = self.greeter.get_is_authenticated()
        note("authentication-complete: authenticated=%s message=%r"
             % (ok, self.last_message))
        if ok:
            self._open()
        else:
            self._fail(self.last_message or "wrong password")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    demo = "--demo" in argv
    freeze = None
    if "--freeze" in argv:
        try:
            freeze = float(argv[argv.index("--freeze") + 1])
        except (IndexError, ValueError):
            freeze = None
    state = None
    if "--state" in argv:
        try:
            state = argv[argv.index("--state") + 1]
        except IndexError:
            state = None
    name = None
    # Not --name: GTK's own option parser claims --name (it is the X11 program
    # name) and eats it before main() sees argv. Anything we add here must not
    # collide with a GTK option, so the display name is --as.
    if "--as" in argv:
        try:
            name = argv[argv.index("--as") + 1]
        except IndexError:
            name = None
    user = None
    if "--user" in argv:
        try:
            user = argv[argv.index("--user") + 1]
        except IndexError:
            user = None

    # The window is built first: creating a widget is what opens the display,
    # and a greeter that dies on a CSS call before its first window is a greeter
    # nobody can log in through.
    win = Gate(demo=demo, freeze=freeze, state=state, user=user, name=name)

    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    screen = Gdk.Screen.get_default()
    if screen is not None:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    if not win.demo:
        win.connect_lightdm()
    if state == "fail":
        win._fail("wrong password")
    elif state == "typing":
        win.entry.grab_focus()
    win.show_all()
    win.fullscreen()
    if state == "open":
        # After fullscreen, so the card has a real allocation: the sweep leaves
        # from the gate's own x, exactly as a real login does.
        win._open()
        if freeze is not None:
            win.progress = max(0.0, min(1.0, freeze))
            win.ui_box.set_opacity(max(0.0, 1.0 - win.progress * 1.6))
        win.bg.queue_draw()
    if state == "fail":
        win.err.show()
    win.present()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
