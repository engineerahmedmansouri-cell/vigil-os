#!/usr/bin/env python3
"""The install gate: can this tool come into a Debian trixie image, honestly?

Route for a tool that is not in Debian: its .debs and any non-Debian
dependencies go into VIGIL's own repository, and the install is simulated
against trixie alone before anything is added. This module runs that
simulation and decides.

A tool is refused when:
  - apt cannot resolve it from the sources this image has (no foreign source is
    ever added to find it), or
  - installing it would upgrade a base package: libc, systemd, the kernel, dpkg,
    apt and anything Debian marks required or important. That is the line between
    adding a tool and turning the image into a half-Kali system, and it is the
    line the specification draws.

Every verdict, allowed or refused, is written to the catalogue data that ships
in the image, so the launcher can say why a tool is not there instead of leaving
a gap.

The simulation is `apt-get install -s`: it resolves and prints what it would do
without touching the machine. Nothing here installs anything.
"""
import json
import os
import re
import subprocess
import sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OUT_PATH = os.path.join(DATA, "tool-install.json")

# Packages whose version may never move to install a tool. Debian's own Priority
# field covers most of it; these are the ones that matter and are not marked.
BASE_NAMES = {
    "libc6", "libc-bin", "dpkg", "apt", "systemd", "systemd-sysv", "udev",
    "init", "init-system-helpers", "libssl3", "libssl3t64", "libgcrypt20",
    "libsystemd0", "libudev1", "bash", "coreutils", "util-linux", "login",
    "passwd", "perl-base", "tar", "gzip", "xz-utils", "zlib1g", "libpam0g",
    "libpam-modules", "libpam-runtime", "openssl", "ca-certificates",
}
BASE_PREFIXES = ("linux-image", "linux-headers", "linux-base", "linux-libc-dev")

INST_RE = re.compile(r"^Inst (\S+)(?: \[(\S+)\])? \(([^ )]+) (\S+?) ?(\[[^]]*\])?\)")
ERR_RE = re.compile(r"^E: (.+)$")

# apt prints what it could not satisfy in the line above its E: lines, in the
# shape "package : Depends: name (>= version) but 1.2-3 is to be installed".
# That line is the reason a person can read; the E: lines under it are apt
# talking to itself ("Unable to correct problems, you have held broken
# packages") and the solver block is not a sentence at all.
UNMET_RE = re.compile(r"^(\S+) : (Depends|Breaks|Conflicts|Replaces): (.+)$")
NOISE = ("solver", "the following information", "reached two conflicting",
         "unable to correct problems", "held broken packages")


def is_base(name):
    return name in BASE_NAMES or any(name.startswith(p) for p in BASE_PREFIXES)


def parse_simulation(text):
    """What `apt-get install -s` said it would do.

    Returns (installs, upgrades, errors) where installs and upgrades are lists of
    (name, new_version, origin).
    """
    installs, upgrades, errors = [], [], []
    for line in text.splitlines():
        m = INST_RE.match(line.strip())
        if m:
            name, old, new, origin = m.group(1), m.group(2), m.group(3), m.group(4)
            if old:
                upgrades.append((name, new, origin))
            else:
                installs.append((name, new, origin))
            continue
        e = ERR_RE.match(line.strip())
        if e:
            errors.append(e.group(1).strip())
    return installs, upgrades, errors


def unmet_lines(text):
    """The lines where apt names the package and the dependency it cannot meet."""
    out = []
    for line in text.splitlines():
        m = UNMET_RE.match(line.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3).strip()))
    return out


def best_error(errors):
    """The most useful E: line: not apt's solver narration, and if possible the
    one that names a dependency problem."""
    useful = [e for e in errors if not any(n in e.lower() for n in NOISE)]
    for e in useful:
        low = e.lower()
        if any(w in low for w in ("depend", "breaks", "replaces", "conflict", "unmet")):
            return e
    if useful:
        return useful[0]
    return errors[-1] if errors else ""


def explain_unmet(unmet, installed):
    """A refusal sentence for unmet dependencies, in words, with this image's
    version where apt reported one."""
    parts = []
    for package, kind, dep in unmet[:3]:
        m = re.match(r"^(\S+)\s*(?:\(\s*([<>=]+)?\s*([^)]*?)\s*\))?"
                     r"\s*(?:but\s+(.+?)\s+is to be installed)?$", dep)
        if not m:
            parts.append("%s needs %s" % (package, dep))
            continue
        name = m.group(1)
        op, version, have = m.group(2) or "", (m.group(3) or "").strip(), (m.group(4) or "").strip()
        label = plain_name(name)
        if label != name:
            label = "%s (%s)" % (label, name)
        if version and op in (">=", ">>"):
            version = "%s or newer" % version
        elif version and op in ("<=", "<<"):
            version = "%s or older" % version
        elif version and op in ("=", "=="):
            version = "exactly %s" % version
        if kind != "Depends":
            parts.append("it %s %s %s" % (kind.lower(), label, version or name))
        elif have:
            parts.append("it needs %s %s and this image has %s"
                         % (label, version or name, have))
        else:
            parts.append("it needs %s %s, which this image does not have"
                         % (label, version or name))
    sentence = "; ".join(parts)
    if len(unmet) > 3:
        sentence += "; and %d more" % (len(unmet) - 3)
    return ("%s. Nothing is added to the sources to find it: a tool that needs "
            "packages from outside Debian is not installed." % sentence)


# The reason a tool is not in the image is read by a person on a row in the
# launcher, not by a package manager. So the sentence says what would have
# happened, in words, and names the version this image has.
PLAIN = {
    "libc6": "the system's C library",
    "libc-bin": "the system's C library",
    "libssl3": "the system's TLS library",
    "libssl3t64": "the system's TLS library",
    "systemd": "the service manager",
    "dpkg": "the package manager",
    "apt": "the package manager",
    "bash": "the shell",
    "perl-base": "perl",
}


def plain_name(name):
    return PLAIN.get(name, name)


def verdict(package, text, rc, installed=None):
    """(state, reason) from one simulation. state is 'allowed' or 'refused'.

    `installed` maps package names to the versions this image has, so a refusal
    can say "2.41 now, 2.43 needed" instead of quoting a dependency string.
    """
    installs, upgrades, errors = parse_simulation(text)
    if rc != 0 or errors:
        unmet = unmet_lines(text)
        if unmet:
            return "refused", explain_unmet(unmet, installed or {})
        why = best_error(errors) or "apt could not resolve it (exit %d)" % rc
        return "refused", why
    moved = [u for u in upgrades if is_base(u[0])]
    if moved:
        parts = []
        for name, new, _ in moved:
            have = (installed or {}).get(name)
            label = plain_name(name)
            if label != name:
                label = "%s (%s)" % (label, name)
            if have:
                parts.append("it would replace %s %s with %s" % (label, have, new))
            else:
                parts.append("it would replace %s with %s" % (label, new))
        return "refused", ("%s. A tool does not get to change the system's own "
                           "libraries, so it is not installed." % ", and ".join(parts))
    if not installs and not upgrades:
        return "allowed", "already satisfied by the image"
    return "allowed", "%d package(s) from %s" % (
        len(installs) + len(upgrades),
        ", ".join(sorted({o for _, _, o in installs + upgrades}))[:120])


def simulate_deb(path, root="/"):
    """Simulate installing a local .deb, resolving its dependencies.

    `apt-get install -s ./file.deb` is the same question as for a named package:
    what would this do to the machine? For a vendored tool it is the only honest
    question, because the answer depends on the dependencies this image actually
    has rather than on the ones the .deb was built against.
    """
    env = dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive")
    cmd = ["apt-get", "install", "-s", "--no-install-recommends", os.path.abspath(path)]
    if root != "/":
        cmd = ["chroot", root] + cmd
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "E: could not run apt-get: %s" % exc
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def simulate(package, root="/"):
    """Run the simulation for one package. Returns (rc, output)."""
    env = dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive")
    cmd = ["apt-get", "install", "-s", "--no-install-recommends", package]
    if root != "/":
        cmd = ["chroot", root] + cmd
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "E: could not run apt-get: %s" % exc
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def gate(packages, out_path=None, simulate_fn=None, seed=None):
    """Simulate each package and write the record. Returns the record dict.

    `seed` is an existing record to keep: the build writes vendored-tool verdicts
    first, and the catalogue pass must add to them rather than replace them.
    """
    simulate_fn = simulate_fn or simulate
    record = dict(seed or {})
    for pkg in packages:
        rc, text = simulate_fn(pkg)
        state, reason = verdict(pkg, text, rc)
        record[pkg] = {"state": state, "reason": reason}
    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(record, fh, ensure_ascii=False, indent=1, sort_keys=True)
    return record


def load(path=None):
    """The install record that ships in the image, or {}."""
    path = path or os.environ.get("VIGIL_TOOL_INSTALL") or OUT_PATH
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def refusal_reason(package, record):
    """The sentence to show for a package that is not in the image, or None."""
    row = (record or {}).get(package)
    if not row or row.get("state") != "refused":
        return None
    return row.get("reason") or "refused"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default
    catalogue = opt("--catalogue")
    out = opt("--out", OUT_PATH)
    only_missing = "--missing-only" in argv
    if not catalogue:
        print("toolgate: --catalogue is required", file=sys.stderr)
        return 2
    with open(catalogue, encoding="utf-8") as fh:
        tools = json.load(fh).get("tools", [])
    pkgs = []
    for t in tools:
        p = t.get("package")
        if p and p not in pkgs:
            pkgs.append(p)
    if only_missing:
        import shutil
        pkgs = [p for p in pkgs if not shutil.which(t_cmd(tools, p))]
    record = gate(pkgs, out_path=out, seed=load(out))
    allowed = [p for p, r in record.items() if r["state"] == "allowed"]
    refused = [(p, r["reason"]) for p, r in record.items() if r["state"] == "refused"]
    print("toolgate: %d allowed, %d refused of %d packages"
          % (len(allowed), len(refused), len(record)))
    for p, why in refused[:40]:
        print("toolgate: refused %-24s %s" % (p, why))
    return 0


def t_cmd(tools, package):
    for t in tools:
        if t.get("package") == package:
            return t.get("command") or t.get("name")
    return package


if __name__ == "__main__":
    sys.exit(main())
