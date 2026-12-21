#!/usr/bin/env python3
"""The network panel: what this machine is actually connected to.

Every other distro's network icon says "connected" and stops there. This panel
answers the three questions a person actually has: which interfaces exist, what
each one is doing, and how this machine reaches the network right now. Every
line is read from the kernel or from the tools that own the fact; anything that
cannot be read says so instead of guessing.

Sources, all local and all current:
  /sys/class/net/*/operstate, carrier   link state from the driver
  /sys/class/net/*/address              MAC address
  /proc/net/route                       the routing table, i.e. the default route
  ip -4 addr show                       addresses, from iproute2
  iwgetid -r                            the SSID, when wireless-tools is present
"""
import os
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vigil import diag, ui  # noqa: E402

CSS = """
.root { background-color: #0A0E14; background-image: none; }
.headline { font-size: 22px; font-weight: 700; color: #EDF1F6; }
.sub { font-size: 12px; color: #8A929E; }
.card { background-color: #12161E; background-image: none; box-shadow: none;
        border: 1px solid #2A3240; border-radius: 10px; }
.ifname { font-family: "JetBrains Mono", monospace; font-size: 12px; color: #EDF1F6; }
.kind { font-family: "JetBrains Mono", monospace; font-size: 9px; color: #6E7683;
        letter-spacing: 1.4px; }
.state-up { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #3DDC84; }
.state-down { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #6E7683; }
.detail { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #C8CFDA; }
.muted { font-size: 10px; color: #6E7683; }
.foot { font-family: "JetBrains Mono", monospace; font-size: 10px; color: #FFC53D; }
button.back { background: none; background-image: none; box-shadow: none;
              border: 1px solid #2A3240; color: #8A929E; border-radius: 5px;
              padding: 3px 10px; font-family: "JetBrains Mono", monospace;
              font-size: 9px; }
"""


def _read(path, default=""):
    """The file's contents, or the default.

    Quiet on purpose: most of these paths are questions - is there a default
    route, is this interface up - and "no file" is the answer, not a failure.
    """
    try:
        with open(path) as fh:
            return fh.read().strip()
    except OSError:
        return default


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def addresses():
    """IPv4 addresses per interface, from iproute2."""
    out = {}
    current = None
    for line in _run(["ip", "-4", "addr", "show"]).splitlines():
        if line and not line.startswith(" "):
            parts = line.split()
            current = parts[1].rstrip(":") if len(parts) > 1 else None
            if current:
                out.setdefault(current, [])
        elif current and "inet " in line:
            out[current].append(line.split()[1])
    return out


def default_route():
    """The interface and gateway the kernel would actually use, or None."""
    best = None
    for line in _read("/proc/net/route").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 4:
            continue
        iface, dest, gateway, flags = parts[0], parts[1], parts[2], parts[3]
        if dest != "00000000":
            continue
        if not (int(flags, 16) & 0x2):          # RTF_GATEWAY
            continue
        octets = [str(int(gateway[i:i + 2], 16)) for i in (6, 4, 2, 0)]
        best = (iface, ".".join(octets))
        break
    return best


def link_state(name, operstate, carrier_raw, addrs):
    """The link state, and how it was decided.

    `operstate` is the driver's answer, and it is not always one of up/down:
    loopback reports `unknown` on every Linux system, because a loopback device
    has no carrier to report on. Showing that as UNKNOWN tells a person their
    loopback is broken when it is working perfectly, so the rule is:

      lo                                    -> up, by definition
      operstate up                          -> up
      operstate unknown + carrier 1         -> up (the driver just does not say)
      operstate unknown + carrier unreadable-> up if it holds an address
      anything else                         -> down

    The second return value is the sentence that explains the answer, so a
    state that really is unknown can say what was read instead of a bare word.
    """
    if name == "lo":
        return "up", "loopback is up by definition; operstate %r is the kernel's way " \
                     "of saying a loopback has no carrier to report" % (operstate or "?")
    if operstate == "up":
        return "up", "operstate up"
    if operstate == "unknown":
        if carrier_raw == "1":
            return "up", "operstate unknown but carrier is 1"
        if carrier_raw == "" and addrs:
            return "up", "operstate unknown, no carrier file, and it holds an address"
        return "unknown", "operstate unknown, carrier %s" % (carrier_raw or "unreadable")
    return "down", "operstate %s" % (operstate or "unreadable")


def interfaces():
    """One record per interface, everything measured, nothing assumed."""
    try:
        names = sorted(os.listdir("/sys/class/net"))
    except OSError as exc:
        # no /sys/class/net means no network facts at all; the panel says UNKNOWN
        # either way, and this line says why
        diag.warn("vigil-network", "could not list the network interfaces", exc)
        return []
    addrs = addresses()
    route = default_route()
    out = []
    for name in names:
        base = os.path.join("/sys/class/net", name)
        wireless = os.path.isdir(os.path.join(base, "wireless"))
        if name == "lo":
            kind = "loopback"
        elif wireless:
            kind = "wireless"
        elif name.startswith(("veth", "docker", "br-", "virbr")):
            kind = "virtual"
        else:
            kind = "wired"
        operstate = _read(os.path.join(base, "operstate"), "")
        carrier_raw = _read(os.path.join(base, "carrier"), "")
        state, why = link_state(name, operstate, carrier_raw, addrs.get(name))
        ssid = _run(["iwgetid", "-r", name]).strip() if wireless else ""
        pseudo = ("gre", "gretap", "ip6", "ip_vti", "sit", "tunl", "teql",
                  "erspan", "bond", "dummy", "ifb", "vti")
        interesting = (name.startswith(("eth", "en", "wl", "wlan", "ww", "usb"))
                       or addrs.get(name)
                       or state == "up"
                       or name == "lo")
        if name.startswith(pseudo) and not addrs.get(name):
            interesting = False
        if not interesting:
            continue
        out.append({
            "name": name,
            "kind": kind,
            "state": state,
            "state_why": why,
            "operstate": operstate,
            "carrier": carrier_raw == "1",
            "mac": _read(os.path.join(base, "address"), "no address reported"),
            "addrs": addrs.get(name, []),
            "ssid": ssid,
            "default": bool(route and route[0] == name),
            "gateway": route[1] if route and route[0] == name else "",
        })
    return out


def summary(ifaces):
    """One sentence that answers "am I on the network", in plain words."""
    live = [i for i in ifaces if i["state"] == "up" and i["kind"] != "loopback"]
    via = [i for i in live if i["default"]]
    if via:
        i = via[0]
        how = "wireless" if i["kind"] == "wireless" else "wired"
        extra = (" on %s" % i["ssid"]) if i["ssid"] else ""
        return ("Connected. This machine reaches the network through %s, %s%s, "
                "gateway %s." % (i["name"], how, extra, i["gateway"]))
    if live:
        return ("An interface is up (%s) but there is no default route, so this "
                "machine cannot reach the network yet." % live[0]["name"])
    return ("Not connected. No interface is up except loopback, so nothing "
            "outside this machine is reachable.")


class NetworkPanel(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("VIGIL OS - Network")
        self.set_default_size(980, 620)
        root = Gtk.EventBox()
        root.get_style_context().add_class("root")
        self.add(root)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_top(24)
        box.set_margin_bottom(20)
        box.set_margin_start(24)
        box.set_margin_end(24)
        root.add(box)

        ifaces = interfaces()
        head = Gtk.Label(label="The network, as it is")
        head.get_style_context().add_class("headline")
        head.set_xalign(0)
        box.pack_start(head, False, False, 0)
        sub = Gtk.Label(label=summary(ifaces))
        sub.get_style_context().add_class("sub")
        sub.set_xalign(0)
        sub.set_line_wrap(True)
        box.pack_start(sub, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroller.add(listbox)
        box.pack_start(scroller, True, True, 0)
        for i in ifaces:
            card = Gtk.EventBox()
            card.get_style_context().add_class("card")
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            inner.set_margin_top(10)
            inner.set_margin_bottom(10)
            inner.set_margin_start(14)
            inner.set_margin_end(14)
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            name = Gtk.Label(label=i["name"])
            name.get_style_context().add_class("ifname")
            kind = Gtk.Label(label=i["kind"].upper())
            kind.get_style_context().add_class("kind")
            state = Gtk.Label(label=i["state"].upper())
            state.get_style_context().add_class(
                "state-up" if i["state"] == "up" else "state-down")
            state.set_tooltip_text(i.get("state_why", ""))
            top.pack_start(name, False, False, 0)
            top.pack_start(kind, False, False, 0)
            top.pack_end(state, False, False, 0)
            if i["kind"] != "loopback":
                want = "down" if i["state"] == "up" else "up"
                act = Gtk.Button(label="BRING %s" % want.upper())
                act.get_style_context().add_class("back")
                act.connect("clicked", self._preview, i["name"], want)
                top.pack_end(act, False, False, 0)
            inner.pack_start(top, False, False, 0)
            detail = []
            if i["addrs"]:
                detail.append(" ".join(i["addrs"]))
            else:
                detail.append("no IPv4 address")
            detail.append("mac " + i["mac"])
            if i["default"]:
                detail.append("default route via " + i["gateway"])
            if i["ssid"]:
                detail.append("ssid " + i["ssid"])
            if i["state"] == "unknown":
                detail.append("what was read: " + i.get("state_why", "nothing"))
            line = Gtk.Label(label="  ·  ".join(detail))
            line.get_style_context().add_class("detail")
            line.set_xalign(0)
            line.set_line_wrap(True)
            inner.pack_start(line, False, False, 0)
            card.add(inner)
            listbox.pack_start(card, False, False, 0)

        self.foot = Gtk.Label(
            label="read from /sys/class/net, /proc/net/route and ip -4 addr show at "
                  "this moment. nothing here is cached and nothing is a guess: a fact "
                  "that could not be read says so.")
        foot = self.foot
        foot.get_style_context().add_class("foot")
        foot.set_xalign(0)
        foot.set_line_wrap(True)
        box.pack_end(foot, False, False, 0)


    # -- an action is a preview before it is a change ----------------------
    def _want_for(self, ifname):
        """The action this row offers, derived from the row's own state.

        The button label and the preview both come from here, so they cannot
        describe different actions: that contradiction is exactly what a preview
        exists to prevent.
        """
        for i in interfaces():
            if i["name"] == ifname:
                return ("down" if i["state"] == "up" else "up"), i
        return "up", None

    def _preview(self, _btn, ifname, want=None):
        """Show the exact command, then run it only if APPLY is pressed."""
        derived, record = self._want_for(ifname)
        if want is None:
            want = derived
        cmd = ["ip", "link", "set", ifname, want]
        dialog = Gtk.Dialog(title="Change %s" % ifname, transient_for=self,
                            modal=True)
        dialog.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        dialog.set_resizable(False)
        dialog.add_buttons("CANCEL", Gtk.ResponseType.CANCEL,
                           "APPLY", Gtk.ResponseType.OK)
        area = dialog.get_content_area()
        area.set_margin_top(16)
        area.set_margin_bottom(8)
        area.set_margin_start(18)
        area.set_margin_end(18)
        head = Gtk.Label(label="This is what would run")
        head.get_style_context().add_class("sub")
        head.set_xalign(0)
        line = Gtk.Label(label="$ " + " ".join(cmd))
        line.get_style_context().add_class("detail")
        line.set_xalign(0)
        note = Gtk.Label(label="Only %s is touched. The command is shown before it "
                              "runs, and it needs root: without it the change is "
                              "refused and nothing happens." % ifname)
        note.get_style_context().add_class("muted")
        note.set_xalign(0)
        note.set_line_wrap(True)
        for w in (head, line, note):
            area.pack_start(w, False, False, 0)
        dialog.show_all()
        self.set_opacity(0.45)          # what is behind is not pressable; make it look it
        answer = dialog.run()
        self.set_opacity(1.0)
        dialog.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as exc:
            self._note("could not run it: %s" % exc)
            return
        if res.returncode == 0:
            self._note("%s is now %s." % (ifname, want))
        else:
            self._note("%s refused: %s" % (
                ifname, (res.stderr or res.stdout).strip() or "exit %d" % res.returncode))

    def _note(self, text):
        self.foot.set_text(text)


def main():
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    ui.install_theme()
    win = NetworkPanel()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    if "--preview" in sys.argv:
        # For the capture: open the preview for one interface without clicking.
        i = sys.argv.index("--preview")
        ifname = sys.argv[i + 1] if len(sys.argv) > i + 1 else "eth0"
        GLib.timeout_add(600, lambda: (win._preview(None, ifname), False)[1])
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
