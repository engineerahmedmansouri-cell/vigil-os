"""vigil - the VIGIL OS command.

  vigil                 same as: vigil status
  vigil status          system line plus the six measured checks
  vigil checks [--json] the six checks only
  vigil tools list      the catalogue, by category
  vigil tools search Q  search names and descriptions
  vigil tools info NAME what it is, which package, how to run it
  vigil tools install N install it from the pinned Kali repository
  vigil pkg plan install N  show what apt would change, and change nothing
  vigil pkg install N   show the plan, ask, then install
  vigil pkg remove N    show the plan, ask, then remove
  vigil pkg update      show what upgrading would change, ask, then update
  vigil run NAME ...    run a catalogued tool
  vigil lab list        the labs on this machine, newest first
  vigil lab new NAME    make a lab: a home of its own, and no network if the kernel allows
  vigil lab run NAME CMD...  run a command inside a lab (created if it is not there)
  vigil lab destroy NAME     delete a lab and everything in it
"""
import json
import os
import subprocess
import sys

from . import checks as chk
from . import pkg
from . import sandbox
from . import toolctl

C = {
    "ok": "\033[38;5;40m", "warn": "\033[38;5;214m", "fail": "\033[38;5;196m",
    "unknown": "\033[38;5;244m", "dim": "\033[38;5;242m", "acc": "\033[38;5;208m",
    "b": "\033[1m", "0": "\033[0m",
}


TIERS = {0: "already in Debian trixie", 1: "rebuild against trixie",
         2: "repackage unchanged", 3: "container only, or not redistributable"}


def colour(state, text):
    if not sys.stdout.isatty():
        return text
    return C.get(state, "") + text + C["0"]


def status():
    info = chk.system_info()
    if sys.stdout.isatty():
        print()
        print("  %sVIGIL%s %sOS%s   %s" % (C["acc"], C["0"], C["dim"], C["0"], info["os"]))
        print("  %s%s@%s | kernel %s | up %s%s" % (C["dim"], info["user"], info["hostname"],
                                                   info["kernel"], info["uptime"], C["0"]))
        print()
    else:
        print("VIGIL OS | %s | %s@%s | kernel %s | up %s"
              % (info["os"], info["user"], info["hostname"], info["kernel"], info["uptime"]))
        print()

    results = chk.run_all()
    for r in results:
        state = r["state"]
        print("  %-8s %-20s %s" % (colour(state, state.upper()), r["title"], r["detail"]))
        if state == chk.UNKNOWN and r["reason"]:
            print("  %s         why: %s%s" % (C["dim"], r["reason"], C["0"]))
    counts = {}
    for r in results:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    print()
    print("  %smeasured %s | %s%s" % (
        C["dim"],
        " | ".join("%d %s" % (v, k) for k, v in sorted(counts.items())),
        "unknown is not a pass", C["0"]))
    print()
    return 0


def checks_cmd(as_json):
    results = chk.run_all()
    if as_json:
        print(json.dumps({"system": chk.system_info(), "checks": results}, indent=2))
        return 0
    for r in results:
        print("%s\t%s\t%s" % (r["id"], r["state"], r["detail"]))
    return 0


def tools_cmd(args):
    cat = toolctl.catalog()
    if not args or args[0] == "list":
        current = None
        for t in cat["tools"]:
            if t["category"] != current:
                current = t["category"]
                print("\n%s%s%s" % (C["b"] if sys.stdout.isatty() else "", current.upper(),
                                    C["0"] if sys.stdout.isatty() else ""))
            mark = "*" if toolctl.installed(t) else " "
            print("  %s %-22s %s" % (mark, t["name"], t["description"]))
        print("\n%d tools. * = already installed." % len(cat["tools"]))
        return 0

    sub = args[0]
    if sub == "search":
        term = " ".join(args[1:])
        hits = toolctl.search(term)
        if not hits:
            print("nothing matches %r" % term)
            return 1
        for t in hits:
            print("%-22s %-18s %s" % (t["name"], t["category"], t["description"]))
        return 0

    if sub == "info":
        t = toolctl.find(" ".join(args[1:]))
        if not t:
            print("no such tool")
            return 1
        print("%s  (%s)" % (t["name"], t["category"]))
        print("  %s" % t["description"])
        print("  package: %s" % t["package"])
        print("  runs as: %s" % t["command"])
        print("  installed here: %s" % ("yes" if toolctl.installed(t) else "no"))
        tier = t.get("tier")
        print("  tier: %s (%s)" % (tier if tier is not None else "?", TIERS.get(tier, "unclassified")))
        if t.get("tier_basis"):
            print("        %s" % t["tier_basis"])
        return 0

    if sub == "install":
        t = toolctl.find(" ".join(args[1:]))
        if not t:
            print("no such tool")
            return 1
        ok, msg = pkg.apply("install", t["package"], assume_yes="--yes" in args)
        print(msg)
        return 0 if ok else 1

    print(__doc__)
    return 2


def pkg_cmd(args):
    """Every package change goes through here: plan first, then an explicit yes."""
    if not args:
        print("usage: vigil pkg plan|install|remove|update [tool] [--yes]")
        return 2
    action, rest = args[0], [a for a in args[1:] if a != "--yes"]
    yes = "--yes" in args
    if action == "update":
        p = pkg.plan("upgrade")
        print(pkg.describe(p))
        if not p.get("ok"):
            return 1
        if yes:
            ok, msg = pkg.apply("upgrade", None, assume_yes=True)
        else:
            ok, msg = pkg.apply("upgrade", None, assume_yes=False)
        print(msg)
        return 0 if ok else 1
    if action not in ("plan", "install", "remove"):
        print("usage: vigil pkg plan install|remove <tool> | vigil pkg install|remove <tool> | vigil pkg update")
        return 2
    # "plan" takes the action it should plan for, so nothing is inferred from the
    # machine: vigil pkg plan install dig
    if action == "plan":
        if not rest or rest[0] not in ("install", "remove"):
            print("usage: vigil pkg plan install|remove <tool>")
            return 2
        what, name = rest[0], " ".join(rest[1:])
        t = toolctl.find(name)
        package = t["package"] if t else name
        if not package:
            print("name a tool from the catalogue, or a package")
            return 2
        print(pkg.describe(pkg.plan(what, package)))
        return 0
    name = " ".join(rest)
    t = toolctl.find(name)
    package = t["package"] if t else name
    if not package:
        print("name a tool from the catalogue, or a package")
        return 2
    ok, msg = pkg.apply(action, package, assume_yes=yes)
    print(msg)
    return 0 if ok else 1


def run_cmd(args):
    t = toolctl.find(args[0])
    if not t:
        print("no such tool: %s" % args[0])
        return 1
    if not toolctl.installed(t):
        print("%s is not installed. install it with: vigil tools install %s" % (t["name"], t["name"]))
        return 1
    # the same containment the launcher uses: no tool starts outside the guard
    guard = "/usr/local/bin/vigil-guard"
    cmd = [guard if os.path.exists(guard) else "vigil-guard", t["command"].split()[0]]
    try:
        return subprocess.call(cmd + args[1:])
    except FileNotFoundError:
        print("%s is not installed" % t["name"])
        return 1


def lab_cmd(args):
    if not args or args[0] == "list":
        found = sandbox.labs()
        if not found:
            print("no labs yet. make one with: vigil lab new NAME")
            return 0
        for lab in found:
            print("%-20s %8s  %s" % (lab["name"], sandbox_human(lab["size"]),
                                     lab["tool"] or "-"))
        print("\nlabs live in %s" % sandbox.lab_root())
        return 0
    sub = args[0]
    if sub == "new":
        if len(args) < 2:
            print("usage: vigil lab new NAME")
            return 2
        ok, why = sandbox.create(args[1], tool=(args[2] if len(args) > 2 else ""))
        print(why)
        return 0 if ok else 1
    if sub == "destroy":
        if len(args) < 2:
            print("usage: vigil lab destroy NAME")
            return 2
        ok, why = sandbox.destroy(args[1])
        print(why)
        return 0 if ok else 1
    if sub == "run":
        if len(args) < 3:
            print("usage: vigil lab run NAME COMMAND [ARGS...]")
            return 2
        rc, why = sandbox.run(args[1], args[2:], tool=args[2])
        print(why)
        return rc
    print("unknown lab command: %s" % sub)
    return 2


def sandbox_human(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024 or unit == "G":
            return ("%d%s" % (n, unit)) if unit == "B" else ("%.1f%s" % (n, unit))
        n /= 1024.0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] == "status":
        return status()
    cmd, rest = argv[0], argv[1:]
    if cmd == "checks":
        return checks_cmd("--json" in rest)
    if cmd == "tools":
        return tools_cmd(rest)
    if cmd == "pkg":
        return pkg_cmd(rest)
    if cmd == "run":
        return run_cmd(rest) if rest else 2
    if cmd == "lab":
        return lab_cmd(rest)
    if cmd in ("version", "-v", "--version"):
        print("VIGIL OS 0.1 - vigil 0.1")
        return 0
    if cmd in ("help", "-h", "--help"):
        print(__doc__)
        return 0
    print("unknown command: %s\n" % cmd)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
