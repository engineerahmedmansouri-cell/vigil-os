#!/usr/bin/env python3
"""Make the kernel's partition devices exist before the next step uses them.

The installer writes a GPT with sgdisk and then asks the kernel to read it back
with blockdev --rereadpt. Whether /dev/loop0p1 exists one millisecond later is
not up to the kernel: on a live system udev creates the node, and in the trixie
container the install proof runs in there is no udev watching /dev, so the node
never appears and the install stops at "test -b /dev/loop0p1 exited 1" with a
disk already partitioned.

Waiting is not enough on its own, because in a container nothing is coming. So
this waits a few seconds for the node udev would make, and if it is still not
there it makes the node itself from the major:minor the kernel published in
sysfs. That is the same thing udev does, done by the only process present.

    ensure-parts.py /dev/loop0p1 /dev/loop0p2

Exit 0 when every named device exists and is a block device, 1 otherwise, and
it says which one it could not make.
"""
import os
import stat
import sys
import time

WAIT_SECONDS = 10
POLL = 0.2


def sysfs_name(dev):
    return os.path.basename(dev)


def numbers(dev):
    """major:minor for this device, from the kernel's own view of it."""
    with open("/sys/class/block/%s/dev" % sysfs_name(dev)) as f:
        major, minor = f.read().strip().split(":")
    return int(major), int(minor)


def is_block(path):
    try:
        return stat.S_ISBLK(os.stat(path).st_mode)
    except OSError:
        return False


def main(argv):
    if len(argv) < 2:
        print("ensure-parts: give at least one device path", file=sys.stderr)
        return 2
    wanted = argv[1:]
    deadline = time.time() + WAIT_SECONDS
    while time.time() < deadline:
        if all(is_block(d) for d in wanted):
            for d in wanted:
                print("ensure-parts: %s present" % d)
            return 0
        time.sleep(POLL)

    failed = 0
    for dev in wanted:
        if is_block(dev):
            print("ensure-parts: %s present" % dev)
            continue
        try:
            major, minor = numbers(dev)
        except OSError as exc:
            print("ensure-parts: %s: the kernel has no such partition (%s)"
                  % (dev, exc.strerror or exc), file=sys.stderr)
            failed = 1
            continue
        try:
            os.mknod(dev, stat.S_IFBLK | 0o660, os.makedev(major, minor))
            print("ensure-parts: %s created from %d:%d" % (dev, major, minor))
        except FileExistsError:
            pass
        except OSError as exc:
            print("ensure-parts: %s: could not create the node (%s)"
                  % (dev, exc.strerror or exc), file=sys.stderr)
            failed = 1
            continue
        if not is_block(dev):
            print("ensure-parts: %s is still not a block device" % dev,
                  file=sys.stderr)
            failed = 1
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv))
