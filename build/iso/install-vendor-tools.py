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
        rc = subprocess.call(["chroot", args.root, "apt-get", "install", "-y",
                              "--no-install-recommends"] + DPKG_CONF
                             + ["/var/tmp/vigil-vendor/" + os.path.basename(local)])
        try:
            os.remove(target)
        except OSError:
            pass
        if rc != 0:
            print("failed: %s: apt-get install returned %d" % (name, rc))
            failed.append(name)
        else:
            print("ok: %s: installed from %s (sha256 %s)" % (name, source, want[:12]))

    if failed:
        print("the installed machine is missing %d of the tools the live image "
              "carries: %s. The install does not finish without them."
              % (len(failed), " ".join(failed)))
        return 1
    print("every tool the manifest pins is on the installed machine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
