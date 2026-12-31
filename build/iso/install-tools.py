#!/usr/bin/env python3
"""Install the catalogue's tools, where the archive has them, and record the rest.

The catalogue names 96 tools. Debian 13 carries many of them and none of the
Kali-only ones, and an image that silently dropped the difference would be
promising a toolkit it does not have - the same shape as a security panel that
prints a green tick it did not measure.

So this runs in two places with one rule: read configs/desktop/packages-tools.txt,
ask the archive which names it actually has, install those, and write every name
it could not install into /usr/lib/vigil/vigil/data/tools-unavailable.json with
the reason. The launcher already checks each tool's binary at the moment the menu
opens, so the menu is the measurement; this file is what the menu can say when a
tool is missing, and what the README can state without guessing.

Usage:
    install-tools.py --root /mnt      # an installed target, through chroot
    install-tools.py --root /         # the image being built
Exit codes: 0 everything available was installed, 1 nothing could be installed at
all, 2 bad usage. A partial install is success: this is the best-effort list.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(HERE))

# The list lives in two layouts: the repository (build/iso/../../configs/...) and
# the image (/opt/vigil/iso next to /opt/vigil/desktop). Both are searched, in
# that order, because a script that silently finds no list would install nothing
# and say the archive had nothing.
LIST_CANDIDATES = (
    os.path.join(ROOT_DIR, "configs", "desktop", "packages-tools.txt"),
    os.path.join(os.path.dirname(HERE), "desktop", "packages-tools.txt"),
    "/opt/vigil/desktop/packages-tools.txt",
)
RECORD = os.path.join("usr", "lib", "vigil", "vigil", "data", "tools-unavailable.json")


def read_list(path):
    """(package, tool) pairs, in file order, comments ignored."""
    pairs = []
    with open(path) as fh:
        for line in fh:
            line = line.split("#", 1)
            name = line[0].strip()
            if not name:
                continue
            tool = line[1].strip() if len(line) > 1 else name
            pairs.append((name, tool or name))
    return pairs


def run(argv, root, timeout=1800):
    """A command inside the target, or on this machine when the root is /.

    No stdin, no debconf frontend and a timeout, because this script runs inside
    an install that is being watched from a console: an apt that can ask a
    question asks it on that console and waits for an answer nobody gives. The
    recorded install from the stick stopped exactly here - at "the batch install
    failed; trying each name alone" - and sat for thirty minutes with the disk
    unchanged. A command that cannot finish must fail and be recorded, not hang
    the whole install.
    """
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive", LC_ALL="C")
    full = argv if root in ("/", "") else ["chroot", root] + argv
    try:
        return subprocess.run(full, capture_output=True, text=True, env=env,
                              stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(full, 124, "",
                                           "timed out after %d s" % timeout)


def candidate_version(package, root):
    """The version apt would install, or None when the archive has no such name."""
    out = run(["apt-cache", "policy", package], root).stdout or ""
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("Candidate:"):
            value = line.split(":", 1)[1].strip()
            return None if value in ("", "(none)") else value
    return None


def main(argv):
    root = "/"
    if "--root" in argv:
        try:
            root = argv[argv.index("--root") + 1]
        except IndexError:
            print("install-tools: --root needs a path", file=sys.stderr)
            return 2
    if "--list" in argv:
        source = argv[argv.index("--list") + 1]
    else:
        source = next((p for p in LIST_CANDIDATES if os.path.exists(p)), None)
    if not source:
        print("install-tools: no packages-tools.txt found (looked in %s)"
              % ", ".join(LIST_CANDIDATES), file=sys.stderr)
        return 2
    pairs = read_list(source)
    if not pairs:
        print("install-tools: %s lists nothing" % source, file=sys.stderr)
        return 2

    available, missing = [], []
    for package, tool in pairs:
        version = candidate_version(package, root)
        if version:
            available.append(package)
        else:
            missing.append((package, tool))

    installed = []
    if available:
        result = run(["apt-get", "install", "-y", "--no-install-recommends"] + available, root)
        if result.returncode != 0:
            # one bad name must not take the whole list with it: retry one at a
            # time, and record the ones that still refuse
            print("install-tools: the batch install failed; trying each name alone",
                  file=sys.stderr)
            for package in available:
                one = run(["apt-get", "install", "-y", "--no-install-recommends", package], root)
                if one.returncode == 0:
                    installed.append(package)
                else:
                    missing.append((package, package))
        else:
            installed = list(available)

    # Why a name was not installed, asked rather than assumed. "The archive has
    # no package by that name" was the reason recorded for every miss, and it was
    # wrong for cherrytree: Debian trixie has it at 1.2.0+dfsg-1, the image's list
    # names it, and the record still said the archive did not. A reason that is a
    # constant is not a reason; these are the two things apt can tell us.
    def why(package):
        policy = (run(["apt-cache", "policy", package], root).stdout or "").strip()
        shown = (run(["apt-cache", "show", package], root).stdout or "").strip()
        if not shown:
            return "apt-cache show has no such package in this image's sources"
        cand = [ln.strip() for ln in policy.splitlines() if ln.strip().startswith("Candidate:")]
        if cand and cand[0].split(":", 1)[1].strip() in ("", "(none)"):
            return ("apt knows the name but has no candidate to install: %s"
                    % " ".join(policy.splitlines()[:4]).replace("\n", " ")[:300])
        return "the package is known and has a candidate but the install refused: %s" % (
            policy.splitlines()[0][:200] if policy else "no apt output")

    record = {
        "note": ("The catalogue's tools this machine could not install, and why. "
                 "Written by build/iso/install-tools.py; the launcher measures "
                 "which binaries exist every time the menu opens."),
        "installed": sorted(installed),
        "unavailable": [{"package": p, "tool": t, "reason": why(p)}
                        for p, t in sorted(missing)],
    }
    target = os.path.join(root.rstrip("/"), RECORD) if root != "/" else "/" + RECORD
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w") as fh:
            json.dump(record, fh, indent=1, sort_keys=True)
            fh.write("\n")
    except OSError as exc:
        print("install-tools: could not write %s: %s" % (target, exc), file=sys.stderr)

    print("VIGIL: catalogue tools installed from the archive: %d" % len(installed))
    if missing:
        print("VIGIL: catalogue tools the archive does not have: %d (%s)"
              % (len(missing), ", ".join(t for _p, t in sorted(missing)[:8])))
    return 0 if installed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
