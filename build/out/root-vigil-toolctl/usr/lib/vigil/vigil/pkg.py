"""Package changes, shown before they happen.

The rule this module exists to keep: nothing here changes the machine without
first printing what apt itself says will change, and then getting an explicit
yes. The plan is apt's own simulation (`apt-get -s`), so the numbers are apt's,
not ours. If apt cannot simulate, nothing is changed and the reason is printed.

Nothing here runs as root by itself. When a change needs root it prints the exact
command for the person to run, and stops.
"""
import os
import re
import subprocess
import sys

APT = "apt-get"
ACTIONS = ("install", "remove", "upgrade")


def _have_apt():
    return subprocess.call(["sh", "-c", "command -v %s" % APT],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0


def plan_cmd(action, package=None):
    """The exact argv used to ask apt what it would do.

    The `--` matters: without it apt reads a package name that starts with `-`
    as one of its own options, so `vigil pkg install --allow-unauthenticated`
    would change apt's behaviour instead of naming a package. With it, such a
    name is passed through literally and apt simply does not find it.
    """
    return [APT, "-s", action] + (["--", package] if package else [])


def apply_cmd(action, package=None):
    """The exact argv used to make the change. Same `--` rule as plan_cmd."""
    return [APT, action, "-y"] + (["--", package] if package else [])


def parse_simulation(text):
    """Read apt's simulated transaction. Returns what apt says it would do."""
    install, remove, upgrade = [], [], []
    sizes = []
    # "Inst name [old] (new) [arch]" is an upgrade; "Inst name (new) [arch]" is new.
    # The arch bracket at the end is not a version, so it cannot decide this.
    up = re.compile(r"^Inst\s+(\S+)\s+\[")
    fresh = re.compile(r"^Inst\s+(\S+)\s+\(")
    rem = re.compile(r"^Remv\s+(\S+)")
    for line in text.splitlines():
        line = line.strip()
        m = up.match(line)
        if m:
            upgrade.append(m.group(1))
            continue
        m = fresh.match(line)
        if m:
            install.append(m.group(1))
            continue
        m = rem.match(line)
        if m:
            remove.append(m.group(1))
            continue
        if line.startswith("Need to get") or line.startswith("After this operation"):
            sizes.append(line)
    return {"install": install, "upgrade": upgrade, "remove": remove, "size": sizes}


def plan(action, package=None):
    """What apt would change. Read-only: apt-get -s changes nothing."""
    if action not in ACTIONS:
        return {"ok": False, "error": "unknown action %r" % action}
    if not _have_apt():
        return {"ok": False, "error": "apt-get is not on this machine, so nothing can be planned"}
    cmd = plan_cmd(action, package)
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0:
        tail = [l for l in out.strip().splitlines() if l.strip()]
        return {"ok": False, "action": action, "package": package,
                "error": tail[-1] if tail else "apt-get -s failed",
                "command": " ".join(cmd)}
    parsed = parse_simulation(out)
    parsed.update({"ok": True, "action": action, "package": package,
                   "command": " ".join(cmd)})
    return parsed


def describe(p):
    """One readable block. Every number here came from apt, not from us."""
    if not p.get("ok"):
        return "cannot plan: %s" % p.get("error", "unknown error")
    lines = ["apt would %s%s:" % (p["action"], (" " + p["package"]) if p.get("package") else "")]
    if p["install"]:
        lines.append("  install %d: %s" % (len(p["install"]), " ".join(p["install"][:12])
                                            + (" ..." if len(p["install"]) > 12 else "")))
    if p["upgrade"]:
        lines.append("  upgrade %d: %s" % (len(p["upgrade"]), " ".join(p["upgrade"][:12])))
    if p["remove"]:
        lines.append("  remove  %d: %s" % (len(p["remove"]), " ".join(p["remove"][:12])))
    for s in p["size"]:
        lines.append("  %s" % s)
    if not (p["install"] or p["upgrade"] or p["remove"]):
        lines.append("  nothing to change")
    return "\n".join(lines)


def apply(action, package=None, assume_yes=False, out=print):
    """Print the plan, ask, then change. Returns (ok, message)."""
    p = plan(action, package)
    out(describe(p))
    if not p.get("ok"):
        return False, "not changed"
    if not (p["install"] or p["upgrade"] or p["remove"]):
        return True, "nothing to do"
    if not assume_yes:
        if not sys.stdin.isatty():
            return False, "not changed: no terminal to confirm on (pass --yes to confirm in a script)"
        answer = input("Proceed? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            return False, "not changed: you said no"
    if os.geteuid() != 0:
        return False, "needs root: sudo vigil pkg %s%s" % (
            action, (" " + package) if package else "")
    p2 = subprocess.run(apply_cmd(action, package))
    return p2.returncode == 0, ("done" if p2.returncode == 0
                                else "apt failed with code %d" % p2.returncode)
