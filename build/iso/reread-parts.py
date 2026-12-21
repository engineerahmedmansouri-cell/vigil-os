#!/usr/bin/env python3
"""Make the kernel read the partition table back, and say what it found.

sgdisk writes a table; whether the kernel notices is a separate question, and
the answer is not always "yes". The plan asked with `blockdev --rereadpt`, which
fails outright when the device is busy:

    blockdev: ioctl error on BLKRRPART: Device or resource busy

That is what stopped install test 48 four commands in, with the disk already
partitioned. A busy device usually means something else has just read the table
and the partitions are on their way - udev does this on its own - so the honest
check is not the ioctl's exit status but whether the partitions are there.

    reread-parts.py /dev/loop0 /dev/loop0p1 /dev/loop0p2

Waits up to ten seconds, asking the kernel again if it has not published them,
and exits 0 only when every named partition exists in /sys/class/block.
"""
import os
import subprocess
import sys
import time

WAIT_SECONDS = 10
POLL = 0.5


def visible(part):
    name = os.path.basename(part)
    return os.path.exists(os.path.join("/sys/class/block", name))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print("reread-parts: give the disk and at least one partition", file=sys.stderr)
        return 2
    disk, parts = argv[0], argv[1:]
    deadline = time.time() + WAIT_SECONDS
    last = ""
    while time.time() < deadline:
        if all(visible(p) for p in parts):
            print("reread-parts: %s is published with %d partition(s)"
                  % (disk, len(parts)))
            return 0
        done = subprocess.run(["blockdev", "--rereadpt", disk],
                              capture_output=True, text=True)
        if done.returncode != 0:
            last = (done.stderr or done.stdout).strip()
        time.sleep(POLL)
    missing = [p for p in parts if not visible(p)]
    print("reread-parts: %s did not publish %s in %d s%s"
          % (disk, " ".join(missing), WAIT_SECONDS,
             (": " + last) if last else ""), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
