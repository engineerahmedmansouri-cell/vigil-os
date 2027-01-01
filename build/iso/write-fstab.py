#!/usr/bin/env python3
"""Write the installed system's /etc/fstab, which the installer never did.

Without an fstab the machine boots with the root filesystem mounted read-only
and stays that way: systemd-remount-fs has no entry to act on, so nothing ever
remounts it read-write, and every unit that writes under /var fails.

    systemd-logind.service: Failed to set up special execution directory in
    /var/lib: Read-only file system
    systemd-logind.service: Failed at step STATE_DIRECTORY spawning
    /usr/lib/systemd/systemd-logind: Read-only file system

That is what install tests 38 to 45 died of, five runs after I decided it was a
machine-id problem. It was not. logind could not write its own state directory
because the whole filesystem was read-only, and the login screen could never
appear because lightdm cannot open a seat without logind.

    write-fstab.py --root /mnt --root-part /dev/loop0p2 --efi-part /dev/loop0p1

The partitions are named by their UUIDs, not their device names: the disk the
machine is installed to is not the disk it boots from (install test 21 booted
with no ISO attached and the kernel named the same filesystem vda2).

Exit 0 when the file is written, 1 when a UUID cannot be read.
"""
import argparse
import os
import subprocess
import sys


def uuid_of(part):
    """The filesystem UUID of a partition, or ''."""
    for tool in (["blkid", "-s", "UUID", "-o", "value", part],
                 ["blkid", "-o", "value", "-s", "UUID", part]):
        try:
            done = subprocess.run(tool, capture_output=True, text=True)
        except OSError:
            return ""
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip().splitlines()[0].strip()
    return ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="the installed system's root, e.g. /mnt")
    ap.add_argument("--root-part", required=True)
    # optional: a BIOS install has no EFI partition to name. The argument was
    # required until a BIOS disk existed, and a required argument that has no
    # value on half the installs is a step that cannot run there at all.
    ap.add_argument("--efi-part", default="")
    args = ap.parse_args(argv)

    root_uuid = uuid_of(args.root_part)
    efi_uuid = uuid_of(args.efi_part) if args.efi_part else ""
    if not root_uuid:
        print("write-fstab: no filesystem UUID on %s, so no fstab is written"
              % args.root_part, file=sys.stderr)
        return 1
    if args.efi_part and not efi_uuid:
        print("write-fstab: no filesystem UUID on %s, so no fstab is written"
              % args.efi_part, file=sys.stderr)
        return 1

    path = os.path.join(args.root, "etc", "fstab")
    text = (
        "# /etc/fstab: written by the VIGIL installer.\n"
        "#\n"
        "# The root entry is not decoration. The kernel mounts the root filesystem\n"
        "# read-only and systemd remounts it read-write from this file; with no\n"
        "# entry, nothing does, and every unit that writes under /var fails - which\n"
        "# is how this machine came to have no login screen at all.\n"
        "UUID=%s / ext4 defaults 0 1\n" % root_uuid
        + ("UUID=%s /boot/efi vfat umask=0077 0 1\n" % efi_uuid
           if efi_uuid else ""))
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text)
    except OSError as exc:
        print("write-fstab: cannot write %s: %s" % (path, exc), file=sys.stderr)
        return 1
    if efi_uuid:
        print("ok: %s names the root by UUID %s and the EFI partition by UUID %s"
              % (path, root_uuid[:8], efi_uuid[:8]))
    else:
        print("ok: %s names the root by UUID %s, and no EFI partition: this "
              "install has none" % (path, root_uuid[:8]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
