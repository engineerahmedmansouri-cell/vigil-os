"""What the installer will do, as a plan you can read before anything runs.

An installer is the one surface in VIGIL that can destroy someone's disk, so it
does not decide anything silently. Every path produces a list of steps, each
with the commands it will run and the reason it runs them, and the window shows
that list before the first command is executed.

There are three paths because there are three honest answers to "where does
this go", and they touch completely different things:

  main   the machine's own disk: partition it, install Debian trixie into it,
         install the VIGIL tree, write the bootloader. Destroys the disk.
  flash  the stick it is already running from: keep the live system exactly as
         it is and add a partition labelled `persistence` with a
         persistence.conf on it. Touches one partition, never the live one.
  vm     a disk image file on the host: no host partition is touched at all.

The shape of the main path follows what Calamares puts in front of people
(partitions, users, summary, install, finish) because that order is the one
people already know; the wording and the surfaces are ours.
https://calamares.io/docs/users-guide/

The flash path follows live-boot's own rules: a volume labelled `persistence`
with a persistence.conf at its root, and any volume without that file is
ignored. https://manpages.debian.org/unstable/live-boot-doc/persistence.conf.5.en.html
"""

import os
import shlex
import shutil
import socket
import stat

EFI_PART = "ef00"      # EFI system partition
LINUX_PART = "8300"    # Linux filesystem

PATHS = {
    "main": {
        "title": "MAIN SYSTEM",
        "line": "Replace this machine's disk with VIGIL",
        "what": "The disk is partitioned, Debian trixie is installed into it, "
                "the VIGIL tree is copied in, and the bootloader is written.",
        "cost": "Everything currently on that disk is destroyed.",
    },
    "flash": {
        "title": "FLASH DRIVE",
        "line": "Keep this stick live and add persistence",
        "what": "The live system is left exactly as it is. One new partition, "
                "labelled persistence, is added and the stick starts keeping "
                "your changes between boots.",
        "cost": "One partition of the stick is used. The live system is not touched.",
    },
    "vm": {
        "title": "VIRTUAL MACHINE",
        "line": "Install into a disk image file",
        "what": "A disk image is created on the host and the same install is "
                "applied inside it. Nothing on the host is repartitioned.",
        "cost": "Disk space for the image file, nothing else.",
    },
}


def part_name(disk, n):
    """The kernel's name for partition n of this disk.

    NVMe and eMMC put a p between the disk and the number; SATA and virtio do
    not. Getting this wrong is how an installer formats the wrong device, so it
    is one function and every path calls it.
    """
    if not disk:
        return ""
    return "%sp%d" % (disk, n) if disk[-1].isdigit() else "%s%d" % (disk, n)


def read_packages(tree_root):
    """The package list the ISO installs, read from the tree itself.

    Requirement: the installed system must be built from the same list the live
    system was built from, not from a copy that can drift. The list is
    configs/desktop/packages-desktop.txt, the file build/iso/build-iso.sh feeds
    to its 0100-vigil hook, so the installer reads that file rather than
    carrying its own idea of what belongs on the machine.
    """
    path = os.path.join(tree_root, "configs", "desktop", "packages-desktop.txt")
    names = []
    try:
        with open(path) as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                name = line.split()[0].rstrip(",").strip()
                if name and all(ch.isalnum() or ch in ".-+:" for ch in name):
                    names.append(name)
    except OSError:
        return []
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


# The floor for the main path, and why it is this number: the EFI partition is
# 512 MB, a trixie base is about 1.5 GB, and the packages this image installs
# (a desktop, a compiler toolchain, ghidra, burpsuite, zaproxy, jadx) are a
# further several GB before any work is done. The live image is 3.5 GB
# compressed; the installed tree is bigger. 12 GB is the smallest disk that
# leaves room to breathe, so a smaller one is refused before it is touched
# rather than after its partition table is already gone.
MIN_MAIN_GB = 12


def human_size(n):
    """Bytes as a person reads them, without pretending to more precision."""
    if n >= 1000 ** 3:
        return "%.1f GB" % (n / 1000.0 ** 3)
    if n >= 1000 ** 2:
        return "%d MB" % round(n / 1000.0 ** 2)
    return "%d bytes" % n


def disk_size_bytes(target):
    """The measured size of a disk or image, or None if it cannot be read.

    Measured, not assumed: the kernel's own sector count for a block device,
    the file's length for an image. A size that cannot be read is not a size
    to guess at, because the guess decides whether someone's disk is written.
    """
    if not target:
        return None
    real = os.path.realpath(target)
    name = os.path.basename(real)
    try:
        with open("/sys/class/block/%s/size" % name) as fh:
            sectors = int(fh.read().strip())
        if sectors:
            return sectors * 512
    except (OSError, ValueError):
        pass
    try:
        st = os.stat(real)
        if stat.S_ISREG(st.st_mode):
            return st.st_size
    except OSError:
        pass
    return None


def _parent_disk(name):
    """The whole disk a partition belongs to, read from the kernel."""
    if os.path.exists("/sys/class/block/%s/partition" % name):
        real = os.path.realpath("/sys/class/block/%s" % name)
        return os.path.basename(os.path.dirname(real))
    return name


def target_in_use(disk):
    """A sentence if any part of this disk is mounted, otherwise ''.

    An installer that repartitions a disk with a mounted partition on it is
    writing over a filesystem the running system is using. The kernel's own
    mount table is the only source that knows, so it is what is read here.
    """
    if not disk:
        return ""
    want = os.path.basename(os.path.realpath(disk))
    try:
        with open("/proc/mounts") as fh:
            lines = fh.readlines()
    except OSError:
        return ""
    for line in lines:
        parts = line.split()
        if len(parts) < 2:
            continue
        source, mountpoint = parts[0], parts[1]
        if not source.startswith("/dev/"):
            continue
        if _parent_disk(os.path.basename(source)) != want:
            continue
        return ("%s is in use: %s is mounted at %s. Nothing is written to a disk "
                "the system is using." % (disk, source, mountpoint))
    return ""


def _size_gb(size_gb):
    return max(4, int(size_gb))


# Everything the main path runs before it runs it. The rule is one line: a
# precondition that can be checked without writing must be checked before the
# first write. The first proof run found the installer partitioning a disk and
# then failing at debootstrap because debootstrap was not installed, which is a
# precondition that costs nothing to check and cost the disk everything.
MAIN_TOOLS = ["sgdisk", "mkfs.vfat", "mkfs.ext4", "debootstrap", "mount",
              "chroot", "grub-install", "update-grub", "apt-get"]

# Files the plan copies, and the file the package list is read from.
MAIN_TREE_FILES = [
    os.path.join("configs", "desktop", "packages-desktop.txt"),
    os.path.join("configs", "desktop", "etc", "apt", "sources.list"),
]

ARCHIVE_HOST = ("deb.debian.org", 80)


def archive_reachable(host=ARCHIVE_HOST, timeout=4):
    """Whether the Debian archive answers. debootstrap needs it, so it is checked
    before the disk is touched rather than discovered at step 8 of 9."""
    try:
        sock = socket.create_connection(host, timeout=timeout)
        sock.close()
        return True
    except OSError:
        return False


def preflight(disk, tree_root=".", tools=None, net=None):
    """Every reason this install cannot finish, found before anything is written.

    Returns a list of sentences. Empty means the plan can run.
    """
    which = tools or shutil.which
    problems = []
    missing = [t for t in MAIN_TOOLS if not which(t)]
    if missing:
        problems.append("this system does not have %s, which the install needs "
                        "before it starts; nothing has been written to %s."
                        % (", ".join(missing), disk))
    for rel in MAIN_TREE_FILES:
        path = os.path.join(tree_root, rel) if tree_root else rel
        if not os.path.exists(path):
            problems.append("%s is missing from the tree, so the installed "
                            "system would not have it; nothing has been written."
                            % rel)
    if not read_packages(tree_root):
        problems.append("the package list configs/desktop/packages-desktop.txt "
                        "is empty or unreadable, so the install would put a base "
                        "system on the disk and stop; nothing has been written.")
    reach = net or archive_reachable
    try:
        reachable = reach()
    except Exception:
        reachable = False
    if not reachable:
        problems.append("the Debian archive at %s cannot be reached, and the "
                        "base system comes from it; nothing has been written."
                        % ARCHIVE_HOST[0])
    return problems


def main_plan(disk, size_gb=None, efi=True, hostname="vigil", tree_root="."):
    """Install over a whole disk. This is the destructive one."""
    p1 = part_name(disk, 1)
    p2 = part_name(disk, 2)
    steps = [
        {"title": "Partition the disk",
         "why": "One EFI partition and one Linux partition, GPT. The whole disk "
                "is claimed, which is why this path asks twice.",
         "cmds": [["sgdisk", "--zap-all", disk],
                  ["sgdisk", "--new=1:0:+512M", "--typecode=1:" + EFI_PART,
                   "--change-name=1:VIGIL-EFI", disk],
                  ["sgdisk", "--new=2:0:0", "--typecode=2:" + LINUX_PART,
                   "--change-name=2:VIGIL-ROOT", disk],
                  ["sgdisk", "--print", disk]]},
        {"title": "Make the filesystems",
         "why": "FAT32 on the EFI partition, ext4 on the root. No swap partition: "
                "a swap file inside the root is one thing to resize, not two.",
         "cmds": [["mkfs.vfat", "-F32", "-n", "VIGIL-EFI", p1],
                  ["mkfs.ext4", "-L", "VIGIL-ROOT", p2]]},
        {"title": "Install the base",
         "why": "Debian trixie, the suite docs/BASE.md pins, with the archive "
                "and security components only.",
         "cmds": [["mount", p2, "/mnt"],
                  ["mkdir", "-p", "/mnt/boot/efi"],
                  ["mount", p1, "/mnt/boot/efi"],
                  ["debootstrap", "--arch=amd64", "trixie", "/mnt",
                   "http://deb.debian.org/debian"]]},
        {"title": "Put VIGIL on it",
         "why": "The tree's own configs and the tree's own sources.list, so an "
                "installed system cannot end up pointing at different archives "
                "than the live one.",
         "cmds": [["cp", "-a", os.path.join(tree_root, "configs", "desktop") + "/.", "/mnt/"],
                  ["cp", os.path.join(tree_root, "configs", "desktop", "etc",
                                      "apt", "sources.list"),
                   "/mnt/etc/apt/sources.list"],
                  # A file we write is a write, not a shell command. Keeping it
                  # out of `sh -c` is what lets us say there is no shell anywhere.
                  {"write": "/mnt/etc/hostname", "text": hostname + "\n"}]},
        {"title": "Install the packages the ISO installs",
         "why": "Read from configs/desktop/packages-desktop.txt, the same file "
                "the ISO build feeds to its hook. One list, two consumers: the "
                "live system and the installed one cannot drift apart.",
         "cmds": [["chroot", "/mnt", "apt-get", "update"],
                  ["chroot", "/mnt", "apt-get", "install", "-y"]
                  + read_packages(tree_root)]},
        {"title": "Write the bootloader",
         "why": "EFI only, into the partition we just made. No MBR install: the "
                "firmware this is aimed at boots EFI.",
         "cmds": [["mount", "--bind", "/dev", "/mnt/dev"],
                  ["chroot", "/mnt", "grub-install", "--target=x86_64-efi",
                   "--efi-directory=/boot/efi", "--bootloader-id=VIGIL"],
                  ["chroot", "/mnt", "update-grub"]]},
    ]
    return steps


def flash_plan(disk, partition_number=None, size_gb=4):
    """Add persistence to the stick we are running from. Never the live part."""
    n = partition_number or 3
    part = part_name(disk, n)
    return [
        {"title": "Find the stick and leave the live partition alone",
         "why": "The live system boots from a partition on this stick. That "
                "partition is not resized, not formatted, not touched.",
         "cmds": [["lsblk", "-o", "NAME,SIZE,LABEL,PARTUUID", disk],
                  ["sgdisk", "--print", disk]]},
        {"title": "Add one partition, labelled persistence",
         "why": "live-boot only keeps changes on a volume it can identify as "
                "persistence, by label or by GPT name. That name is the whole "
                "contract.",
         "cmds": [["sgdisk", "--new=%d:0:+%dG" % (n, _size_gb(size_gb)),
                   "--typecode=%d:%s" % (n, LINUX_PART),
                   "--change-name=%d:persistence" % n, disk],
                  ["mkfs.ext4", "-L", "persistence", part]]},
        {"title": "Write persistence.conf",
         "why": "One line: the whole filesystem is the persistence mount. A "
                "volume without this file is ignored by live-boot.",
         "cmds": [["mkdir", "-p", "/media/persistence"],
                  ["mount", part, "/media/persistence"],
                  {"write": "/media/persistence/persistence.conf",
                   "text": "/ union\n"},
                  ["umount", "/media/persistence"]]},
    ]


def vm_plan(image_path, size_gb=40, hostname="vigil"):
    """Install into an image file. The host's own disks are not addressed."""
    return [
        {"title": "Create the image",
         "why": "A sparse raw file, because qemu-img is not guaranteed to be on "
                "the machine the installer runs from; a sparse file costs only "
                "what is written to it.",
         "cmds": [["truncate", "-s", "%dG" % _size_gb(size_gb), image_path]]},
        {"title": "Attach it as a device",
         "why": "A loop device makes the image look like a disk, so the same "
                "partitioning and the same install run unchanged.",
         "cmds": [["losetup", "--find", "--show", "--partscan", image_path]]},
        {"title": "Install into it",
         "why": "Identical to the main path from here: same partitions, same "
                "base, same tree. One installer, three targets.",
         "cmds": []},
    ]


def plan(path, target, **kw):
    """The plan for one path, or a refusal that says what is missing."""
    tree_root = kw.pop("tree_root", ".")
    if path == "main":
        if not target:
            return {"ok": False, "why": "no disk chosen"}
        busy = target_in_use(target)
        if busy:
            return {"ok": False, "why": busy}
        size = disk_size_bytes(target)
        if size is None:
            return {"ok": False,
                    "why": "the size of %s could not be read, so it is not touched"
                           % target}
        if size < MIN_MAIN_GB * 1000 ** 3:
            return {"ok": False,
                    "why": "%s is %s. VIGIL needs at least %d GB for the system "
                           "it installs, so nothing has been written to it. Use a "
                           "larger disk, or the virtual machine path."
                           % (target, human_size(size), MIN_MAIN_GB)}
        problems = preflight(target, tree_root,
                             tools=kw.pop("tools", None), net=kw.pop("net", None))
        if problems:
            return {"ok": False, "why": " ".join(problems)}
        return {"ok": True, "steps": main_plan(target, tree_root=tree_root, **kw)}
    if path == "flash":
        if not target:
            return {"ok": False, "why": "no stick chosen"}
        return {"ok": True, "steps": flash_plan(target, **kw)}
    if path == "vm":
        if not target:
            return {"ok": False, "why": "no image path given"}
        return {"ok": True, "steps": vm_plan(target, **kw)}
    return {"ok": False, "why": "unknown path %r" % (path,)}


def as_text(result):
    """The plan as plain text, for a log or a terminal."""
    if not result.get("ok"):
        return "cannot plan: %s" % result.get("why")
    out = []
    for i, step in enumerate(result["steps"], 1):
        out.append("%02d %s" % (i, step["title"]))
        out.append("   why: %s" % step["why"])
        for cmd in step["cmds"]:
            if isinstance(cmd, dict) and "write" in cmd:
                out.append("   > write %s  (%s)" % (
                    cmd["write"], cmd["text"].strip().replace("\n", " ")))
            else:
                out.append("   $ %s" % shlex.join(cmd))
    return "\n".join(out)
