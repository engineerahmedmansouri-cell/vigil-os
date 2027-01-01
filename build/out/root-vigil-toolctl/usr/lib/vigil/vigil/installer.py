#!/usr/bin/env python3
"""The installer: three paths, and a plan you read before anything runs.

The rule this window is built on: an installer that destroys a disk must say
what it is going to do, in the commands it will actually run, before it does
any of it. So the last step is not a progress bar, it is the plan.

This build stops there. It reads the machine, it builds the plan, and it runs
nothing: there is no executor yet, and the footer says so on every screen
rather than letting the window imply otherwise.
"""
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vigil import executor, installplan, ui  # noqa: E402

CSS = """
.root { background-color: #0A0E14; background-image: none; }
.rail { background-color: #0C0F14; border-right: 1px solid #1B222C; }
.stepno { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #6E7683; letter-spacing: 2px; }
.steplabel { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #8A929E; letter-spacing: 1.4px; }
.steplabel.on { color: #EDF1F6; }
.steplabel.done { color: #5C6673; }
.steplabel.skipped { color: #4A5260; }
.headline { font-size: 22px; font-weight: 700; color: #EDF1F6; }
.sub { font-size: 12px; color: #8A929E; }
.card { background-color: #12161E; background-image: none; box-shadow: none;
        border: 1px solid #2A3240; border-radius: 10px; }
.card:hover { border-color: #3A4354; }
/* Keyboard focus, in its own colour: orange is "this is the choice", amber is
   "the keyboard is here". Two meanings, two colours, so a card can be both. */
.card:focus { border-color: #FFC53D; }
.card.on { border: 2px solid #FF6A00; }
.cardtitle { font-family: "JetBrains Mono", monospace; font-size: 11px; font-weight: 700;
             color: #EDF1F6; letter-spacing: 1.8px; }
.cardline { font-size: 13px; color: #EDF1F6; }
.cardbody { font-size: 11px; color: #8A929E; }
.cardcost { font-size: 11px; color: #FFC53D; }
.dev { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #EDF1F6; }
.devmeta { font-size: 10px; color: #6E7683; }
.plan { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #C8CFDA; }
.foot { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #FFC53D; }
.flabel { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #6E7683; letter-spacing: 1.6px; }
.field { background-color: #0C0F14; background-image: none; border: 1px solid #2A3240;
         border-radius: 6px; color: #EDF1F6; font-family: "JetBrains Mono", monospace;
         font-size: 13px; padding: 7px 10px; }
.field:focus { border-color: #FF6A00; }
.makes { font-size: 12px; color: #EDF1F6; }
.notmakes { font-size: 12px; color: #8A929E; }
.bad { font-family: "JetBrains Mono", monospace; font-size: 11px; color: #FF5C5C; }
button.go { background-color: #FF6A00; background-image: none; box-shadow: none;
            color: #0A0E14; font-weight: 700;
            border: none; border-radius: 6px; padding: 7px 18px; }
button.go:disabled { background-color: #2A3240; color: #6E7683; }
button.back { background: none; background-image: none; box-shadow: none;
              border: 1px solid #2A3240; color: #8A929E;
              border-radius: 6px; padding: 6px 14px; }
"""


def block_devices():
    """Disks that could hold an install, and the ones that cannot with the reason.

    `installplan.target_reason()` decides; this only reads /sys/block. A device
    that is not storage is still reported, because "why is my disk not here" is a
    question the screen should answer without a terminal.
    """
    offer, skipped = [], []
    try:
        names = sorted(os.listdir("/sys/block"))
    except OSError:
        return offer, skipped
    for name in names:
        base = os.path.join("/sys/block", name)
        try:
            with open(os.path.join(base, "size")) as fh:
                sectors = int(fh.read().strip())
        except (OSError, ValueError):
            sectors = 0
        size_bytes = sectors * 512
        reason = installplan.target_reason(name, size_bytes)
        if reason:
            skipped.append({"dev": "/dev/" + name, "reason": reason,
                            "short": installplan.short_reason(name)})
            continue
        model = ""
        for cand in ("device/model", "device/name"):
            try:
                with open(os.path.join(base, cand)) as fh:
                    model = fh.read().strip()
                break
            except OSError:
                continue
        try:
            removable = open(os.path.join(base, "removable")).read().strip() == "1"
        except OSError:
            removable = False
        offer.append({"dev": "/dev/" + name, "size_gb": size_bytes / (1000 ** 3),
                      "model": model, "removable": removable})
    return offer, skipped


class Installer(Gtk.Window):
    STEP_NAMES = (("01", "WHERE"), ("02", "TARGET"), ("03", "ACCOUNT"),
                  ("04", "PLAN"), ("05", "CONFIRM"), ("06", "RUN"))

    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("VIGIL OS - Install")
        self.set_default_size(1180, 780)
        self.path = None
        self.target = None
        self.image_size = 40
        self.step = 0
        self.run = None
        self.queue = []
        self.typed = ""
        self.mismatch = ""
        self.user = ""
        self.pw1 = ""
        self.pw2 = ""
        self.account_why = ""

        self.get_style_context().add_class("installer")
        # An EventBox paints its own background, so the surface is our colour and
        # not whatever the session's GTK theme thinks a window should be.
        root = Gtk.EventBox()
        root.get_style_context().add_class("root")
        self.add(root)
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        root.add(outer)

        # -- left rail: where you are, and nothing else ---------------------
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        rail.get_style_context().add_class("rail")
        rail.set_size_request(240, -1)
        rail.set_margin_top(28)
        rail.set_margin_bottom(24)
        rail.set_margin_start(24)
        rail.set_margin_end(20)
        word = Gtk.Label()
        word.set_markup('<span size="x-large" weight="800">VIGIL</span> '
                        '<span foreground="#FF6A00" size="small" weight="700">OS</span>')
        word.set_xalign(0)
        rail.pack_start(word, False, False, 0)
        self.step_labels = []
        for no, label in self.STEP_NAMES:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            n = Gtk.Label(label=no)
            n.get_style_context().add_class("stepno")
            lab = Gtk.Label(label=label)
            lab.get_style_context().add_class("steplabel")
            lab.set_xalign(0)
            row.pack_start(n, False, False, 0)
            row.pack_start(lab, False, False, 0)
            rail.pack_start(row, False, False, 0)
            self.step_labels.append(lab)
        rail.pack_end(Gtk.Label(label=""), False, False, 0)
        outer.pack_start(rail, False, False, 0)

        # -- right side: the step itself ------------------------------------
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        right.set_margin_top(28)
        right.set_margin_bottom(20)
        right.set_margin_start(28)
        right.set_margin_end(28)
        outer.pack_start(right, True, True, 0)

        self.headline = Gtk.Label(label="")
        self.headline.get_style_context().add_class("headline")
        self.headline.set_xalign(0)
        right.pack_start(self.headline, False, False, 0)
        self.sub = Gtk.Label(label="")
        self.sub.get_style_context().add_class("sub")
        self.sub.set_xalign(0)
        self.sub.set_line_wrap(True)
        right.pack_start(self.sub, False, False, 0)

        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.pack_start(self.body, True, True, 0)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.back = Gtk.Button(label="BACK")
        self.back.get_style_context().add_class("back")
        self.back.connect("clicked", self._on_back)
        nav.pack_start(self.back, False, False, 0)
        self.foot = Gtk.Label(label="nothing has been written. this build reads the "
                                    "machine and plans; it does not execute.")
        self.foot.get_style_context().add_class("foot")
        self.foot.set_xalign(0)
        nav.pack_start(self.foot, True, True, 0)
        self.next = Gtk.Button(label="CONTINUE")
        self.next.get_style_context().add_class("go")
        self.next.connect("clicked", self._on_next)
        nav.pack_end(self.next, False, False, 0)
        right.pack_end(nav, False, False, 0)

        self._paint()

    # -- drawing -----------------------------------------------------------
    def _clear(self):
        for child in self.body.get_children():
            self.body.remove(child)

    FOOT_NOT_YET = ("nothing has been written yet. the plan is shown before any "
                    "command runs.")
    FOOT_RUN = "commands run as root. every line is also in the log named below."

    def _paint(self):
        self.foot.set_text(self.FOOT_RUN if self.step == 5 else self.FOOT_NOT_YET)
        for i, lab in enumerate(self.step_labels):
            ctx = lab.get_style_context()
            for cls in ("on", "done", "skipped"):
                ctx.remove_class(cls)
            if i == 2 and self.path == "flash":
                # Struck through as well as dimmed: a skipped step has to read as
                # skipped at a glance, not as the next thing that will happen.
                lab.set_markup("<span size=\"small\"><s>%s</s>  not on this path"
                               "</span>" % self.STEP_NAMES[i][1])
                ctx.add_class("skipped")
            else:
                lab.set_text(self.STEP_NAMES[i][1])
                if i == self.step:
                    ctx.add_class("on")
                elif i < self.step:
                    ctx.add_class("done")
        self._clear()
        self.back.set_sensitive(self.step > 0)
        if self.step == 0:
            self._paint_paths()
        elif self.step == 1:
            self._paint_targets()
        elif self.step == 2:
            self._paint_account()
        elif self.step == 3:
            self._paint_plan()
        elif self.step == 4:
            self._paint_confirm()
        else:
            self._paint_run()
        self.body.show_all()
        self._focus_first()

    def _focus_first(self):
        """Where the keyboard starts on this page.

        A page that paints and leaves the focus nowhere makes Tab the only way
        in, and a person who pressed Tab at the wrong moment ends up back at the
        window's first widget. Each page says which control it wants.
        """
        if self.step == 0 and getattr(self, "path_cards", None):
            self.path_cards[0].grab_focus()
        elif self.step == 1 and getattr(self, "device_rows", None):
            self.device_rows[0].grab_focus()
        elif self.step == 1 and getattr(self, "image_entry", None):
            self.image_entry.grab_focus()
        elif self.step == 2 and getattr(self, "user_entry", None):
            self.user_entry.grab_focus()
        elif self.step == 4 and getattr(self, "confirm_entry", None):
            self.confirm_entry.grab_focus()
        elif self.step in (3, 5) and self.next.get_sensitive():
            self.next.grab_focus()

    def _paint_paths(self):
        self.path_cards = []
        self.headline.set_text("Where does this go?")
        self.sub.set_text("Three answers, three different things touched. Pick one; "
                          "the next screen shows the disk or the file it will use.")
        self.next.set_label("CONTINUE")
        self.next.set_sensitive(True)
        for key in ("main", "flash", "vm"):
            info = installplan.PATHS[key]
            card = Gtk.EventBox()
            card.get_style_context().add_class("card")
            if key == self.path:
                card.get_style_context().add_class("on")
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            inner.set_margin_top(12)
            inner.set_margin_bottom(12)
            inner.set_margin_start(14)
            inner.set_margin_end(14)
            title = Gtk.Label(label=info["title"])
            title.get_style_context().add_class("cardtitle")
            title.set_xalign(0)
            line = Gtk.Label(label=info["line"])
            line.get_style_context().add_class("cardline")
            line.set_xalign(0)
            what = Gtk.Label(label=info["what"])
            what.get_style_context().add_class("cardbody")
            what.set_xalign(0)
            what.set_line_wrap(True)
            cost = Gtk.Label(label=info["cost"])
            cost.get_style_context().add_class("cardcost")
            cost.set_xalign(0)
            cost.set_line_wrap(True)
            for w in (title, line, what, cost):
                inner.pack_start(w, False, False, 0)
            card.add(inner)
            card.connect("button-press-event", self._on_pick, self._pick_path, key)
            # The same choice from the keyboard: an installer that only answers
            # a pointer cannot be used on a machine without one.
            card.set_can_focus(True)
            card.connect("key-press-event", self._on_key, self._pick_path, key)
            self.path_cards.append(card)
            self.body.pack_start(card, False, False, 0)

    def _paint_targets(self):
        self.device_rows = []
        self.image_entry = None
        self.next.set_label("BUILD THE PLAN")
        info = installplan.PATHS[self.path]
        self.headline.set_text("Which one?")
        self.sub.set_text("%s. Nothing on this screen is touched until you have read "
                          "the plan and confirmed it." % info["line"])
        if self.path == "vm":
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            lab = Gtk.Label(label="image file")
            lab.get_style_context().add_class("devmeta")
            lab.set_xalign(0)
            entry = Gtk.Entry()
            self.image_entry = entry
            entry.set_text(self.target or "/var/lib/vigil/vigil-os.raw")
            entry.connect("changed", self._on_image_path)
            box.pack_start(lab, False, False, 0)
            box.pack_start(entry, False, False, 0)
            hint = Gtk.Label(label="A sparse file. Its size is what it can grow to, "
                                   "not what it costs now.")
            hint.get_style_context().add_class("devmeta")
            hint.set_xalign(0)
            box.pack_start(hint, False, False, 0)
            self.body.pack_start(box, False, False, 0)
            if not self.target:
                self.target = entry.get_text()
        else:
            devices, skipped = block_devices()
            if not devices:
                # Every device was ruled out. Say which and why, in words: an
                # empty list with no explanation reads as a broken window.
                lines = ["No device on this machine can hold an install:"]
                for d in skipped:
                    lines.append("    %s - %s" % (d["dev"], d["reason"]))
                lines.append("Attach a disk, or use the image-file path, which "
                             "needs no device at all.")
                empty = Gtk.Label(label="\n".join(lines))
                empty.get_style_context().add_class("cardbody")
                empty.set_xalign(0)
                empty.set_line_wrap(True)
                self.body.pack_start(empty, False, False, 0)
            for d in devices:
                row = Gtk.EventBox()
                row.get_style_context().add_class("card")
                if self.target == d["dev"]:
                    row.get_style_context().add_class("on")
                inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
                inner.set_margin_top(10)
                inner.set_margin_bottom(10)
                inner.set_margin_start(14)
                inner.set_margin_end(14)
                name = Gtk.Label(label=d["dev"])
                name.get_style_context().add_class("dev")
                # No model is not a fact worth a sentence: a virtio disk simply
                # has no model file, and "no model reported" reads as a fault.
                bits = ["removable" if d["removable"] else "fixed",
                        "%.0f GB" % d["size_gb"]]
                if d["model"]:
                    bits.append(d["model"])
                meta = Gtk.Label(label="  ".join(bits))
                meta.get_style_context().add_class("devmeta")
                meta.set_xalign(0)
                inner.pack_start(name, False, False, 0)
                inner.pack_start(meta, False, False, 0)
                row.add(inner)
                row.connect("button-press-event", self._on_pick, self._pick_target, d["dev"])
                row.set_can_focus(True)
                row.connect("key-press-event", self._on_key, self._pick_target, d["dev"])
                self.device_rows.append(row)
                self.body.pack_start(row, False, False, 0)
            if skipped:
                notoff = Gtk.Label(label="not offered: "
                                   + installplan.summarise_skipped(skipped))
                notoff.get_style_context().add_class("devmeta")
                notoff.set_xalign(0)
                notoff.set_line_wrap(True)
                self.body.pack_start(notoff, False, False, 0)
            warn = Gtk.Label(label="A disk that holds this running system is not a "
                                   "target: the plan would be writing to the device "
                                   "it is reading from.")
            warn.get_style_context().add_class("devmeta")
            warn.set_xalign(0)
            warn.set_line_wrap(True)
            self.body.pack_start(warn, False, False, 0)
        self.next.set_sensitive(bool(self.target))

    def _paint_account(self):
        self.headline.set_text("The account you will log in with")
        self.sub.set_text(
            "Made by this installer, before the disk is touched, so the machine is "
            "finished when it boots: it comes up to the greeter and asks for this "
            "password. Nothing is written while you type.")
        self.next.set_label("BUILD THE PLAN")

        fields = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        fields.set_margin_top(14)
        fields.set_margin_bottom(14)
        fields.set_margin_start(16)
        fields.set_margin_end(16)

        def labelled(text, value, secret):
            lab = Gtk.Label(label=text)
            lab.get_style_context().add_class("flabel")
            lab.set_xalign(0)
            entry = Gtk.Entry()
            entry.get_style_context().add_class("field")
            entry.set_text(value)
            entry.set_width_chars(28)
            if secret:
                entry.set_visibility(False)
                entry.set_invisible_char("*")
            entry.connect("changed", self._on_account_typed)
            fields.pack_start(lab, False, False, 0)
            fields.pack_start(entry, False, False, 0)
            return entry

        self.user_entry = labelled("USERNAME", self.user, False)
        self.pw1_entry = labelled("PASSWORD", self.pw1, True)
        self.pw2_entry = labelled("PASSWORD, AGAIN", self.pw2, True)
        # Enter after a field means "done with this one", the way it does in
        # every other form: the next field, and from the last one the button.
        self.user_entry.connect("activate", lambda _e: self.pw1_entry.grab_focus())
        self.pw1_entry.connect("activate", lambda _e: self.pw2_entry.grab_focus())
        self.pw2_entry.connect("activate", self._on_last_field_enter)
        rules = Gtk.Label(label="lowercase, starting with a letter, up to 32 "
                                "characters; eight characters minimum for the "
                                "password. Both fields are masked and neither is "
                                "written anywhere. Enter moves to the next field.")
        rules.get_style_context().add_class("devmeta")
        rules.set_xalign(0)
        rules.set_line_wrap(True)
        fields.pack_start(rules, False, False, 0)
        card = Gtk.EventBox()
        card.get_style_context().add_class("card")
        card.add(fields)
        self.body.pack_start(card, False, False, 0)

        # The preview: what this step creates, and what it deliberately does not.
        prev = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        prev.set_margin_top(12)
        prev.set_margin_bottom(12)
        prev.set_margin_start(16)
        prev.set_margin_end(16)
        self.makes_lbl = Gtk.Label(label="")
        self.makes_lbl.get_style_context().add_class("makes")
        self.makes_lbl.set_xalign(0)
        self.makes_lbl.set_line_wrap(True)
        self.not_lbl = Gtk.Label(label="")
        self.not_lbl.get_style_context().add_class("notmakes")
        self.not_lbl.set_xalign(0)
        self.not_lbl.set_line_wrap(True)
        head_a = Gtk.Label(label="THIS STEP CREATES")
        head_a.get_style_context().add_class("flabel")
        head_a.set_xalign(0)
        head_b = Gtk.Label(label="IT DOES NOT")
        head_b.get_style_context().add_class("flabel")
        head_b.set_xalign(0)
        for w in (head_a, self.makes_lbl, head_b, self.not_lbl):
            prev.pack_start(w, False, False, 0)
        pcard = Gtk.EventBox()
        pcard.get_style_context().add_class("card")
        pcard.add(prev)
        self.body.pack_start(pcard, False, False, 0)

        self.account_lbl = Gtk.Label(label=self.account_why)
        self.account_lbl.get_style_context().add_class("bad")
        self.account_lbl.set_xalign(0)
        self.account_lbl.set_line_wrap(True)
        self.body.pack_start(self.account_lbl, False, False, 0)

        self._refresh_account()

    def _refresh_account(self):
        """One place where the typed account becomes the preview and the gate."""
        user = self.user or "(no name yet)"
        self.makes_lbl.set_text(
            "%s, in sudo, with /home/%s and /bin/bash. One password, and it is the "
            "one the greeter asks for on the first boot."
            % (user, self.user or "..."))
        self.not_lbl.set_text(
            "a root password, autologin of any kind, a second administrator, or "
            "anything on the disk. This screen writes nothing.")
        ok, why = installplan.check_account(self.user, self.pw1,
                                           self.pw2 if self.pw2 else None)
        if not self.pw2 and ok is False and "not the same" in why:
            ok, why = installplan.check_account(self.user, self.pw1)
        # Nothing typed yet is not an error: the rules are already on screen.
        if not self.user and not self.pw1 and not self.pw2:
            ok, why = False, ""
        self.account_why = "" if ok else why
        self.account_lbl.set_text(self.account_why)
        self.next.set_sensitive(ok)

    def _on_last_field_enter(self, _entry):
        # The button may be disabled (a mismatch, a short password); focusing it
        # then would put the keyboard somewhere that cannot answer.
        if self.next.get_sensitive():
            self.next.grab_focus()

    def _on_account_typed(self, _entry):
        self.user = self.user_entry.get_text().strip()
        self.pw1 = self.pw1_entry.get_text()
        self.pw2 = self.pw2_entry.get_text()
        self._refresh_account()

    def _paint_plan(self):
        self.headline.set_text("This is what would run")
        self.next.set_label("CONFIRM")
        self.next.set_sensitive(True)
        # The same tree the run uses. Without it the plan is built against the
        # process's own directory, which on the stick is a home directory: the
        # page then refuses with "the package list could not be read" for a tree
        # that is sitting at /opt/vigil/tree, and the plan that would have run is
        # not the plan on screen.
        result = installplan.plan(self.path, self.target,
                                  tree_root=self._tree(),
                                  account=self._account(),
                                  efi=self.firmware())
        self.sub.set_text("Read it. Every line is a command that would run as root, "
                          "in this order.")
        view = Gtk.ScrolledWindow()
        view.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        text = Gtk.Label(label=installplan.as_text(result))
        text.get_style_context().add_class("plan")
        text.set_xalign(0)
        text.set_yalign(0)
        text.set_line_wrap(False)
        text.set_selectable(True)
        text.set_margin_top(10)
        text.set_margin_bottom(10)
        text.set_margin_start(12)
        text.set_margin_end(12)
        view.add(text)
        self.body.pack_start(view, True, True, 0)

    def _paint_confirm(self):
        token = executor.confirm_token(self.target)
        self.headline.set_text("Type the disk's name")
        self.next.set_label("RUN")
        self.next.set_sensitive(self.typed.strip() == token)
        self.sub.set_text("Not a checkbox and not a yes: the disk's own name. "
                          "This is the last screen before anything is written.")
        card = Gtk.EventBox()
        card.get_style_context().add_class("card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_margin_top(14)
        inner.set_margin_bottom(14)
        inner.set_margin_start(16)
        inner.set_margin_end(16)
        want = Gtk.Label(label=token)
        want.get_style_context().add_class("headline")
        want.set_xalign(0)
        ask = Gtk.Label(label="type exactly this, then press RUN")
        ask.get_style_context().add_class("devmeta")
        ask.set_xalign(0)
        self.confirm_entry = Gtk.Entry()
        self.confirm_entry.set_text(self.typed)
        self.confirm_entry.set_placeholder_text(token)
        self.confirm_entry.set_width_chars(32)
        self.confirm_entry.connect("changed", self._on_confirm_typed)
        self.confirm_entry.connect("activate", self._on_confirm_enter)
        inner.pack_start(want, False, False, 0)
        inner.pack_start(ask, False, False, 0)
        inner.pack_start(self.confirm_entry, False, False, 0)
        # The answer to a wrong name appears as it is typed, not only when a
        # disabled button refuses to be pressed.
        self.mismatch_lbl = Gtk.Label(label=self.mismatch)
        self.mismatch_lbl.get_style_context().add_class("foot")
        self.mismatch_lbl.set_xalign(0)
        self.mismatch_lbl.set_line_wrap(True)
        inner.pack_start(self.mismatch_lbl, False, False, 0)
        card.add(inner)
        self.body.pack_start(card, False, False, 0)
        self.confirm_entry.grab_focus()

    def _on_confirm_typed(self, entry):
        self.typed = entry.get_text()
        ok, why = executor.check_confirmation(self.target, self.typed)
        self.next.set_sensitive(ok)
        if hasattr(self, "mismatch_lbl"):
            self.mismatch_lbl.set_text("" if ok or not self.typed else why)

    def _on_confirm_enter(self, _entry):
        if self.next.get_sensitive():
            self.next.clicked()

    def _paint_run(self):
        ok, why = executor.check_confirmation(self.target, self.typed)
        if not ok:
            # The confirmation is a gate in the code, not only on the screen.
            self.headline.set_text("Not confirmed")
            self.sub.set_text(why)
            self.next.set_label("BACK")
            self.next.set_sensitive(True)
            return
        self.headline.set_text("Running")
        self.next.set_label("DONE")
        self.next.set_sensitive(False)
        self.sub.set_text("Every line below is also being written to the log.")
        view = Gtk.ScrolledWindow()
        view.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.run_text = Gtk.TextView()
        self.run_text.set_editable(False)
        self.run_text.set_monospace(True)
        self.run_text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.run_text.get_style_context().add_class("plan")
        view.add(self.run_text)
        self.run_view = view
        self.body.pack_start(view, True, True, 0)
        self.verdict = Gtk.Label(label="")
        self.verdict.get_style_context().add_class("foot")
        self.verdict.set_xalign(0)
        self.verdict.set_line_wrap(True)
        self.body.pack_start(self.verdict, False, False, 0)
        if self.run is None:
            self._start_run()
        else:
            self._drain()

    def _start_run(self):
        import threading
        self.refusal = ""
        try:
            result = installplan.plan(self.path, self.target, tree_root=self._tree(),
                                      account=self._account(), efi=self.firmware())
        except Exception as exc:                 # noqa: BLE001
            self.refusal = "the plan could not be built: %s" % exc
            self.queue.append("!! %s" % self.refusal)
            self.queue.append("!! nothing has been run.")
            self._run_thread = None
            return
        if not result.get("ok"):
            # A refusal is the most useful line this page can carry, so it is
            # carried: "nothing ran" without the reason is a dead end for the
            # person reading it, and for whoever has to fix it.
            self.refusal = result.get("why") or "the plan was refused"
            self.queue.append("!! the plan refused: %s" % self.refusal)
            self.queue.append("!! nothing has been run, and nothing was written.")
            self._run_thread = None
            return
        steps = result.get("steps") or []
        self.run = executor.Run(steps, on_line=self.queue.append,
                                secrets=[self.pw1])
        self.run.steps = steps
        self._run_thread = threading.Thread(target=self.run.start, daemon=True)
        self._run_thread.start()
        GLib.timeout_add(120, self._drain)

    def _account(self):
        return {"user": self.user, "password": self.pw1}

    @staticmethod
    def firmware():
        """True when this machine booted by UEFI, False when it booted by BIOS.

        The installer writes one bootloader, and which one is not a preference:
        it is what the firmware can start. /sys/firmware/efi exists only on a
        UEFI boot. A machine with legacy firmware that was given an EFI-only
        disk got a full install it could never start - docs/HARDWARE.md said so
        in writing for weeks, and the installer said nothing.
        """
        return os.path.isdir("/sys/firmware/efi")

    @staticmethod
    def _tree():
        """Where configs/ and build/iso live.

        In the checkout that is three directories up from this file. On the live
        image it is /opt/vigil/tree, which the ISO build lays out in the same
        shape - the installer runs from the stick, where there is no checkout.
        """
        env = os.environ.get("VIGIL_TREE")
        if env:
            return env
        for candidate in ("/opt/vigil/tree",):
            if os.path.isdir(os.path.join(candidate, "configs", "desktop")):
                return candidate
        return os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))

    def _drain(self):
        buf = self.run_text.get_buffer()
        while self.queue:
            line = self.queue.pop(0)
            buf.insert(buf.get_end_iter(), line.rstrip("\n") + "\n")
        # Follow the newest line. A log that keeps showing the top of the run
        # looks like a run that has stopped: the recorded install sat on its
        # first page for a minute while debootstrap was working, and the only
        # way to tell was the disk file on the host.
        if getattr(self, "run_view", None) is not None and self.queue == []:
            adj = self.run_view.get_vadjustment()
            adj.set_value(max(adj.get_lower(), adj.get_upper() - adj.get_page_size()))
        if self.run is None:
            # The plan could not be built at all, so there is no run to ask about
            # its state: the lines above are the whole story.
            self.verdict.set_text("Nothing ran: %s"
                                  % (getattr(self, "refusal", "")
                                     or "the plan could not be built, so nothing "
                                        "was written."))
            self.next.set_sensitive(True)
            return False
        if getattr(self, "_run_thread", None) and self._run_thread.is_alive():
            return True
        if not self.queue:
            sentence = self.run.state_sentence(self.target, self.path)
            self.verdict.set_text(sentence + "\n" + self.run.report())
            # The log is what someone reads afterwards, on a machine that may not
            # be this one: the commands alone do not say whether the install
            # finished, so the verdict goes in it too, once.
            if not getattr(self, "_verdict_logged", False):
                self._verdict_logged = True
                try:
                    self.run._write("VIGIL-INSTALL: " + sentence)
                except Exception:                # noqa: BLE001
                    pass
                self._announce(sentence)
            self.next.set_sensitive(True)
            return False
        return True

    def _announce(self, text):
        """Say the verdict on the system console, not only in the window.

        An install can be started from a console and watched from there, and a
        machine installed over a serial line has no window to read. Both console
        devices are tried; a machine with neither is not an error.
        """
        line = "VIGIL-INSTALL: %s\n" % text
        for dev in ("/dev/console", "/dev/ttyS0"):
            try:
                with open(dev, "w") as fh:
                    fh.write(line)
            except OSError:
                continue

    # -- input -------------------------------------------------------------
    def _on_pick(self, _widget, event, handler, value):
        """One place where a click on a card becomes a choice."""
        if event.button == 1:
            handler(None, value)
            return True
        return False

    def _on_key(self, _widget, event, handler, value):
        """A card or a disk row, chosen from the keyboard.

        Space and Enter are what a focused button answers, so a card that is
        offered as a choice answers them too. Everything else is left to the
        window's own key handling, which is how Tab keeps moving.
        """
        if event.keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            handler(None, value)
            return True
        return False

    def _pick_path(self, _btn, key):
        self.path = key
        self.target = None
        self._paint()
        # The pick is made, so the next keystroke should reach the button that
        # leaves this page rather than a card that has already answered.
        self.next.grab_focus()

    def _pick_target(self, _btn, dev):
        self.target = dev
        self._paint()
        self.next.grab_focus()

    def _on_image_path(self, entry):
        self.target = entry.get_text().strip()
        self.next.set_sensitive(bool(self.target))

    def _on_next(self, _btn):
        if self.step == 0 and self.path:
            self.step = 1
        elif self.step == 1 and self.target:
            # The flash path keeps the live system's own user; there is no
            # account to make, so the step is skipped rather than shown empty.
            self.step = 3 if self.path == "flash" else 2
        elif self.step == 2:
            ok, why = installplan.check_account(self.user, self.pw1,
                                               self.pw2 if self.pw2 else None)
            if not ok:
                self.account_why = why
                self._paint()
                return
            self.step = 3
        elif self.step == 3 and self.target:
            ok, why = executor.check_confirmation(self.target, self.typed)
            self.mismatch = "" if ok else why
            self.step = 4
        elif self.step == 4:
            ok, why = executor.check_confirmation(self.target, self.typed)
            if not ok:
                self.mismatch = why
                self._paint()
                return
            self.step = 5
        self._paint()

    def _on_back(self, _btn):
        if self.step > 0:
            if self.step == 3 and self.path == "flash":
                self.step = 1
            else:
                self.step -= 1
            self._paint()


DEMO_PASSWORD = "demo-password-not-a-real-one"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    if not ui.install_theme():
        pass
    win = Installer()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    # Started from a console it opens behind whatever is already up, and a window
    # that is not focused takes no keystrokes: the first press of space then goes
    # to the desktop and the wizard sits on its first page looking driven.
    win.present()
    if "--step" in argv:
        want = int(argv[argv.index("--step") + 1])
        if "--path" in argv:
            win.path = argv[argv.index("--path") + 1]
        if "--target" in argv:
            win.target = argv[argv.index("--target") + 1]
        # Captures need a filled-in account. It is a demo value from this file,
        # not an argument, so no password ever appears on a command line or in
        # the capture log.
        if "--demo-account" in argv:
            win.user = "ahmed"
            win.pw1 = DEMO_PASSWORD
            win.pw2 = DEMO_PASSWORD if "--demo-mismatch" not in argv else "not-it"
        win.step = want
        win._paint()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
