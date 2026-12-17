#!/usr/bin/env python3
"""Refuse an installed system that cannot do the jobs the live image does.

    check-installed-packages.py --root /mnt --required configs/desktop/packages-required.txt

Reads the target's own dpkg database (root/var/lib/dpkg/status, no chroot and
no dpkg needed) and checks it against a file of jobs, one job per line. A job
whose packages are not all installed is a failure, and the message names the
packages rather than the job, because the package is what gets fixed.

This is the check that would have caught all three of the defects that cost
install tests 10 through 40: python3-gi, the kernel and grub, and the X server
were each a package the live image carried and the installed machine did not.
Exit codes: 0 every job has its packages, 1 something is missing, 2 bad usage.
"""
import argparse
import os
import sys


def installed_packages(root):
    """Every package dpkg says is installed on the target, by name."""
    status = os.path.join(root, "var", "lib", "dpkg", "status")
    names = set()
    try:
        with open(status, errors="replace") as fh:
            stanza = {}
            for line in fh:
                if not line.strip():
                    stanza = {}
                    continue
                key, _, value = line.partition(":")
                stanza[key.strip()] = value.strip()
                if key.strip() == "Package":
                    package = value.strip().split(":")[0]
                    # the Status field comes after Package in a dpkg stanza, so
                    # the decision waits for the blank line that ends it
                    stanza["_package"] = package
                if key.strip() == "Status":
                    if value.strip().endswith(" installed") and stanza.get("_package"):
                        names.add(stanza["_package"])
    except OSError as exc:
        raise SystemExit("check-installed-packages: cannot read %s: %s" % (status, exc))
    return names


def read_required(path):
    """The jobs, in file order: [(job, [package, ...]), ...]."""
    jobs = []
    try:
        with open(path) as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                job, _, packages = line.partition(":")
                names = [p.strip() for p in packages.split(",") if p.strip()]
                if job.strip() and names:
                    jobs.append((job.strip(), names))
    except OSError as exc:
        raise SystemExit("check-installed-packages: cannot read %s: %s" % (path, exc))
    return jobs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="the installed system's root, e.g. /mnt")
    ap.add_argument("--required", required=True, help="the file of jobs")
    args = ap.parse_args(argv)

    if not os.path.isdir(args.root):
        print("check-installed-packages: %s is not a directory" % args.root, file=sys.stderr)
        return 2

    have = installed_packages(args.root)
    jobs = read_required(args.required)
    if not jobs:
        print("check-installed-packages: %s names no jobs, so it proves nothing"
              % args.required, file=sys.stderr)
        return 2
    if not have:
        print("check-installed-packages: %s has no dpkg database, so nothing is installed"
              % args.root, file=sys.stderr)
        return 1

    missing_total = 0
    for job, packages in jobs:
        missing = [p for p in packages if p not in have]
        if missing:
            missing_total += len(missing)
            print("missing: %s: %s" % (job, " ".join(missing)))
        else:
            print("ok: %s: %s" % (job, " ".join(packages)))

    if missing_total:
        print("the installed system cannot do %d of the jobs the live image does: "
              "%d package(s) missing. Fix the list the installer reads, or the step "
              "that installs what is not in Debian, not this check."
              % (sum(1 for job, packages in jobs
                     if any(p not in have for p in packages)), missing_total))
        return 1
    print("the installed system has every package the live image's jobs need")
    return 0


if __name__ == "__main__":
    sys.exit(main())
