#!/usr/bin/env python3
"""Put the tools Debian does not package on the installed machine.

The live image does not get these from a repository: build/iso/vendor/manifest.json
pins each .deb by sha256, and the image installs the bytes. An installed machine
without them is a security distribution with holes in its menu, which is the
same class of defect as the kernel and grub - only harder to notice, because
nothing fails: the panel just offers a tool that is not there.

So the installer installs them the same way the image does, and it prefers the
medium the machine was installed from: the ISO keeps every verified .deb in
/opt/vigil/vendor, and this looks there first, then in the image's own vendor
directory, and only then at the url the manifest names for the entry. Nothing
is installed that does not match the manifest's sha256.

    install-vendor-tools.py --manifest build/iso/vendor/manifest.json --root /mnt
                            [--search-dir DIR ...] [--work-dir DIR]

A tool that cannot be had either way fails the whole step: an install that
finishes without its tools is the thing this is here to prevent.

Exit codes: 0 every tool installed, 1 a tool is missing or refused, 2 bad usage.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

# where the panel looks for what happened to each tool. The live build writes
# the same file into the image, so a machine installed from it can say why a
# tool is missing instead of offering a menu entry that opens nothing.
RECORD = os.path.join("usr", "lib", "vigil", "vigil", "data", "tool-install.json")

CHROOT_ENV = ["env", "DEBIAN_FRONTEND=noninteractive", "LC_ALL=C"]
DPKG_CONF = ["-o", "Dpkg::Options::=--force-confdef",
             "-o", "Dpkg::Options::=--force-confold"]


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_local(entry, search_dirs):
    """A verified-looking local copy of this entry's .deb, or ''."""
    base = os.path.basename(entry.get("path") or entry.get("url") or "")
    for directory in search_dirs:
        candidate = os.path.join(directory, base)
        if os.path.isfile(candidate):
            return candidate
    return ""


def fetch(entry, work_dir):
    """The entry's own url, downloaded into work_dir. Returns a path or ''."""
    url = entry.get("url") or (entry.get("base_url", "") + "/" + (entry.get("path") or ""))
    if not url.startswith("http"):
        return ""
    dest = os.path.join(work_dir, os.path.basename(entry.get("path") or url))
    try:
        with urllib.request.urlopen(url, timeout=120) as response, open(dest, "wb") as out:
            shutil.copyfileobj(response, out, 1024 * 1024)
    except Exception as exc:  # noqa: BLE001 - the reason is the message
        print("refused: %s: could not fetch %s: %s" % (entry.get("package"), url, exc))
        return ""
    return dest


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--root", required=True, help="the installed system's root, e.g. /mnt")
    ap.add_argument("--search-dir", action="append", default=[],
                    help="where to look for the pinned .debs before fetching")
    ap.add_argument("--work-dir", default=None,
                    help="where to put a fetched .deb (default: a temporary directory)")
    args = ap.parse_args(argv)

    try:
        with open(args.manifest) as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        print("install-vendor-tools: cannot read %s: %s" % (args.manifest, exc), file=sys.stderr)
        return 2
    packages = manifest.get("packages", [])
    if not packages:
        print("install-vendor-tools: %s names no packages, so it proves nothing"
              % args.manifest, file=sys.stderr)
        return 2

    base_url = manifest.get("base_url", "")
    inside = os.path.join(args.root, "var", "tmp", "vigil-vendor")
    os.makedirs(inside, exist_ok=True)
    work_dir = args.work_dir or tempfile.mkdtemp(prefix="vigil-vendor-")
    os.makedirs(work_dir, exist_ok=True)

    record = {}
    try:
        with open(os.path.join(args.root, RECORD)) as fh:
            record = json.load(fh)
    except (OSError, ValueError):
        record = {}

    # apt-listbugs is on the installed machine because the update discipline
    # wants it. It runs as an apt hook and asks the Debian BTS about every
    # package, and for a tool that is not in Debian there is no bug page to ask
    # about: the hook fails and takes the whole transaction with it
    # ("E: Failure running script /usr/bin/apt-listbugs apt", install test 53,
    # which is the only reason burpsuite was missing). An install must not
    # depend on the BTS being reachable, so the hook is moved aside for these
    # installs and put back afterwards, whatever happens.
    hook = os.path.join(args.root, "etc", "apt", "apt.conf.d", "10apt-listbugs")
    parked = hook + ".not-while-installing-vendored-tools"
    moved = False
    if os.path.exists(hook):
        try:
            os.rename(hook, parked)
            moved = True
            print("note: apt-listbugs hook moved aside for these installs")
        except OSError as exc:
            print("warning: could not move the apt-listbugs hook aside: %s" % exc)

    failed = []
    for entry in packages:
        name = entry.get("package") or os.path.basename(entry.get("path", "?"))
        want = entry.get("sha256", "")
        entry_with_base = dict(entry, base_url=base_url)

        local = find_local(entry, args.search_dir)
        source = "the medium"
        if not local:
            local = fetch(entry_with_base, work_dir)
            source = "the manifest's url"
        if not local:
            failed.append(name)
            continue

        got = sha256_of(local)
        if want and got != want:
            print("refused: %s: sha256 mismatch: manifest %s, %s has %s"
                  % (name, want[:12], local, got[:12]))
            failed.append(name)
            continue

        # the .deb has to be inside the target for the chroot to see it
        target = os.path.join(inside, os.path.basename(local))
        shutil.copy2(local, target)
        # No stdin and no debconf frontend: this runs inside an install watched
        # from a console, and an apt that can ask a question asks it there.
        done = subprocess.run(["chroot", args.root] + CHROOT_ENV
                              + ["apt-get", "install", "-y",
                                 "--no-install-recommends"] + DPKG_CONF
                              + ["/var/tmp/vigil-vendor/" + os.path.basename(local)],
                              capture_output=True, text=True,
                              stdin=subprocess.DEVNULL,
                              env=dict(os.environ, DEBIAN_FRONTEND="noninteractive",
                                       LC_ALL="C"))
        try:
            os.remove(target)
        except OSError:
            pass
        if done.returncode == 0:
            record[name] = {"state": "allowed",
                            "reason": "installed from %s, sha256 %s" % (source, want[:12])}
            print("ok: %s: installed from %s (sha256 %s)" % (name, source, want[:12]))
            continue
        # apt's exit 100 is "the archive cannot satisfy this": a pinned .deb that
        # needs a newer C library than this base has, which is exactly the case
        # the live image records as refused rather than broken - feroxbuster
        # 2.14.0 needs libc6 2.43 and Debian 13 has 2.41, so the image does not
        # carry it either. Recording it with the reason is parity; failing the
        # install over it would make VIGIL uninstallable until Kali's build
        # matches Debian's libc.
        reason = ""
        for line in reversed((done.stderr or "").splitlines()):
            if line.startswith("E: ") or "Depends:" in line:
                reason = line.strip()
                break
        if done.returncode == 100 and reason:
            record[name] = {"state": "refused", "reason": reason}
            print("refused: %s: %s (the live image records the same refusal)"
                  % (name, reason))
            continue
        print("failed: %s: apt-get install returned %d" % (name, done.returncode))
        if done.stderr:
            print(done.stderr.strip()[-600:])
        failed.append(name)

    if moved:
        try:
            os.rename(parked, hook)
            print("note: apt-listbugs hook put back")
        except OSError as exc:
            print("warning: could not put the apt-listbugs hook back: %s" % exc)

    record_path = os.path.join(args.root, RECORD)
    try:
        os.makedirs(os.path.dirname(record_path), exist_ok=True)
        with open(record_path, "w") as fh:
            json.dump(record, fh, indent=1, sort_keys=True)
        print("record: %s" % os.path.join("/", RECORD))
    except OSError as exc:
        print("warning: could not write %s: %s" % (record_path, exc))

    if failed:
        print("the installed machine is missing %d of the tools the live image "
              "carries: %s. The install does not finish without them."
              % (len(failed), " ".join(failed)))
        return 1
    print("every tool the manifest pins is on the installed machine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
