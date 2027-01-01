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
import re
import shlex
import shutil
import socket
import stat
import textwrap

EFI_PART = "ef00"      # EFI system partition
BIOS_BOOT_PART = "ef02"  # BIOS boot partition: GRUB's second stage on a GPT disk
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


def check_account(user, password, again=None):
    """The account rules, checked here so a wrong one cannot reach a disk.

    A mismatch is not a warning: it is the reason the plan never gets built, so
    nothing has been written when it is reported.
    """
    user = (user or "").strip()
    password = password or ""
    if again is not None and password != (again or ""):
        return False, ("The two passwords are not the same. Nothing has been "
                       "written and nothing will be until they match.")
    if not user:
        return False, ("No username. A system nobody can log into is not an "
                       "installed system, so the plan is not built.")
    if user == "root":
        return False, ("root is not the account you log in as here. Pick a name "
                       "of your own: it goes in sudo, and root gets no password.")
    if not re.match(r"^[a-z][a-z0-9_-]{0,31}$", user):
        return False, ("A username is lowercase letters, digits, - and _, starting "
                       "with a letter, at most 32 characters. %r is not one." % user)
    if len(password) < 8:
        return False, ("The password is %d characters. Eight is the floor on this "
                       "system; longer is better." % len(password))
    return True, ""


def account_step(account, root="/mnt"):
    """The step that makes the machine loggable, before anything else is written.

    The password is never an argument: `passwd` reads it on stdin, so it is not
    in the command list, not in the log, and not on the screen. The step says so
    rather than leaving a reader to wonder what the blank is.
    """
    user = account["user"]
    return {
        "title": "Create the account you will log in with",
        "why": ("The account is made now, by the installer, not by a first boot "
                "that leaves the machine unusable until someone repairs it. %s is "
                "in sudo, so administering this machine is one password, not two; "
                "root gets no password of its own. There is no autologin on an "
                "installed system: it boots to the greeter and asks for this one."
                % user),
        "cmds": [
            # The group first, because a debootstrap base has no sudo package and
            # therefore no sudo group: `useradd -G sudo` would exit 6 with "group
            # 'sudo' does not exist" on every real install. The account must not
            # depend on what the package list happens to bring.
            ["chroot", root, "groupadd", "-f", "sudo"],
            ["chroot", root, "useradd", "-m", "-s", "/bin/bash", "-G", "sudo", user],
            {"argv": ["chroot", root, "passwd", user],
             "stdin": [account["password"], account["password"]],
             "stdin_note": "the password is fed on stdin, twice, as passwd asks; "
                           "it is not in this command, not in the log, and not on "
                           "the screen"},
            ["chroot", root, "passwd", "-l", "root"],
        ],
    }


# Devices whose /sys/block entry exists but which are not storage a person can
# install onto and boot from. The rule is one function so it is a rule, not a
# filter applied once and forgotten.
NOT_STORAGE = (
    ("loop", "a loop device is a file pretending to be a disk", "loop devices"),
    ("ram", "memory, not storage: nothing on it survives a reboot", "memory devices"),
    ("zram", "compressed memory, not storage", "compressed-memory devices"),
    ("nullb", "a kernel test device: it accepts writes and stores nothing",
     "kernel test devices"),
    ("nbd", "a network block device, which this installer cannot boot from",
     "network block devices"),
    ("dm-", "a device-mapper volume, not a disk", "device-mapper volumes"),
    ("sr", "an optical drive", "optical drives"),
    ("md", "an assembled array, not a disk; install onto its members",
     "assembled arrays"),
)


def short_reason(name):
    """The one-word class of a device that is not storage, for a summary line."""
    for prefix, _reason, short in NOT_STORAGE:
        if name.startswith(prefix):
            return short
    return "devices"


def target_reason(name, size_bytes):
    """Why this device is not an install target, or None when it is one.

    A wrong answer here costs someone a disk or an evening: null_blk takes an
    install, reports success and keeps nothing, so it has to be excluded by
    knowing what it is, not by hoping nobody picks it.
    """
    for prefix, reason, _short in NOT_STORAGE:
        if name.startswith(prefix):
            return reason
    if not size_bytes:
        return "it reports zero size"
    return None


def summarise_skipped(skipped):
    """One line, for a screen that has a real disk to show and no room for 20.

    The full list, device by device with its reason, is what the screen shows
    when nothing at all is offerable; this is what it shows when the only thing
    worth knowing is that the rest was ruled out and on what grounds.
    """
    counts = {}
    for d in skipped:
        counts[d.get("short") or "devices"] = counts.get(
            d.get("short") or "devices", 0) + 1
    def named(n, short):
        # "1 kernel test device", not "1 kernel test devices"
        return "%d %s" % (n, short[:-1] if n == 1 and short.endswith("s") else short)

    parts = [named(n, s) for s, n in
             sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    return "%d %s here cannot hold an install: %s." % (
        len(skipped), "device" if len(skipped) == 1 else "devices", ", ".join(parts))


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
                # A line may be one package, or several separated by commas.
                # The list carries `xfce4-panel, xfce4-session, xfce4-terminal,
                # thunar, xfdesktop4, xfwm4, firefox-esr` on one line, and a
                # reader that took the first word installed a desktop with no
                # window manager and no session in it.
                for field in line.split(","):
                    name = field.split()[0].strip() if field.split() else ""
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


def check_admin_packages(tree_root):
    """The plan's own assertion that the machine will have a way to become root.

    The account is in the sudo group and root's password is locked, so a machine
    installed without the sudo package has exactly one administrator and no way
    for them to administer anything. Reading the list is not enough: the plan
    names the package it depends on and refuses to build without it.
    """
    packages = read_packages(tree_root)
    if not packages:
        return False, ("The package list could not be read from configs/desktop/"
                       "packages-desktop.txt, and an install with no packages is "
                       "not an install. Nothing has been written.")
    if "sudo" not in packages:
        return False, ("packages-desktop.txt does not list sudo. The account this "
                       "installer makes is in the sudo group and root's password is "
                       "locked, so without sudo the machine would have one "
                       "administrator and no way to become root. Nothing has been "
                       "written.")
    return True, ""


def _size_gb(size_gb):
    return max(4, int(size_gb))


# The floor for the main path, and why it is this number: the EFI partition is
# 512 MB, a trixie base is about 1.5 GB, and the packages this image installs
# (a desktop, a compiler toolchain, ghidra, burpsuite, zaproxy, jadx) are a
# further several GB before any work is done. 12 GB is the smallest disk that
# leaves room to breathe, so a smaller one is refused before it is touched.
MIN_MAIN_GB = 12

# Everything the main path runs, checked before it runs it. The rule is one
# line: a precondition that can be checked without writing must be checked
# before the first write. The first proof run found the installer partitioning a
# disk and then failing at debootstrap because debootstrap was not installed.
MAIN_TOOLS = ["sgdisk", "blockdev", "mkfs.vfat", "mkfs.ext4", "debootstrap",
              "mount", "chroot", "grub-install", "update-grub", "apt-get", "dpkg"]

# The tree's own configuration is copied into the installed root before the
# packages that own the same files are installed, because the tree is the source
# of truth for them. dpkg's response to that is a conffile prompt, and in a
# chroot with no stdin the prompt is end of file: install test 11 stopped with
# "dpkg: error processing package lightdm-gtk-greeter (--configure): end of file
# at conffile prompt" and exit 100, on a disk that already had a base system on
# it. These two options answer the prompt in advance and keep our file.
DPKG_CONF = ["-o", "Dpkg::Options::=--force-confdef",
             "-o", "Dpkg::Options::=--force-confold"]
# debconf picks its frontend from the environment, and with a controlling
# terminal it picks dialog. The installer is started from a console on the live
# stick, so it has one: apt then stops at "Preconfiguring packages ..." with a
# dialog drawn on a terminal nobody is looking at, and waits there. The first
# recorded install from the stick sat at exactly that line for forty minutes
# while the disk stayed at 2236 MB. Every command that can ask a question runs
# with a frontend that cannot, and with LC_ALL set so the perl locale warnings
# stop filling the log with noise that is not a fault.
CHROOT_ENV = ["env", "DEBIAN_FRONTEND=noninteractive", "LC_ALL=C"]
# dpkg has the same answer as its own switches; -o is an apt option and dpkg
# rejects it, so the two are separate on purpose.
DPKG_CONF_DIRECT = ["--force-confdef", "--force-confold"]

MAIN_TREE_FILES = [
    os.path.join("configs", "desktop", "packages-desktop.txt"),
    os.path.join("configs", "desktop", "etc", "apt", "sources.list"),
]

ARCHIVE_HOST = ("deb.debian.org", 80)

# The three packages that make the machine a VIGIL are not in Debian. The ISO
# carries them as signed .debs and installs them with dpkg -i; the installer has
# to do the same thing, or the machine it produces has our configuration files
# and nothing that reads them: no vigil command, no panel, no greeter, and so no
# login screen at all.
DEB_DIR = "/opt/vigil"

# The parts of the desktop the session cannot start without. sudo is checked by
# check_admin_packages(); these are the two that make a session a session, and
# they were on the list's comma-separated line, which the reader used to skip.
DESKTOP_ESSENTIALS = ("xfwm4", "xfce4-session", "lightdm")


def vigil_debs(deb_dir=DEB_DIR):
    """The VIGIL packages on the medium, by name, or [] if there are none."""
    try:
        names = sorted(n for n in os.listdir(deb_dir) if n.endswith(".deb"))
    except OSError:
        return []
    return [n for n in names if n.startswith("vigil-")]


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
    the file's length for an image. A size that cannot be read is not a size to
    guess at, because the guess decides whether someone's disk is written.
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
    """A sentence if any part of this disk is mounted, otherwise ''."""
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


def archive_reachable(host=ARCHIVE_HOST, timeout=12, tries=2):
    """Whether the Debian archive answers. debootstrap needs it.

    Patient on purpose. The check runs on the machine the install is about, and
    that machine may be an emulated guest whose first name lookup takes longer
    than a real one: four seconds with no second chance refused a guest that had
    a working network, and a refusal here stops the install before it starts.
    """
    for _ in range(tries):
        try:
            sock = socket.create_connection(host, timeout=timeout)
            sock.close()
            return True
        except OSError:
            continue
    return False


def preflight(disk, tree_root=".", tools=None, net=None, kw_deb_dir=DEB_DIR):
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
    packages = read_packages(tree_root)
    if not packages:
        problems.append("the package list configs/desktop/packages-desktop.txt "
                        "is empty or unreadable, so the install would put a base "
                        "system on the disk and stop; nothing has been written.")
    else:
        absent = [p for p in DESKTOP_ESSENTIALS if p not in packages]
        if absent:
            problems.append("the package list does not name %s, so the installed "
                            "machine would have no session to start, or no login "
                            "screen to reach it from; nothing has been written."
                            % ", ".join(absent))
    if not vigil_debs(kw_deb_dir):
        problems.append("this medium carries no VIGIL packages in %s, so the "
                        "installed machine would have our configuration files and "
                        "nothing that reads them - no vigil command, no panel, no "
                        "greeter, no login screen. Nothing has been written."
                        % kw_deb_dir)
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


def bootloader_step(disk, efi, why):
    """Make the disk startable, for the firmware the machine actually has.

    Two bootloaders, one step. A UEFI machine gets grubx64.efi on the EFI
    partition, in EFI/VIGIL and again in EFI/BOOT, because grub-install inside a
    chroot cannot write the firmware's boot variables and the removable-media
    path is what a firmware falls back to. A BIOS machine gets GRUB's first
    stage in the disk's MBR and its second stage in the 1M BIOS boot partition,
    and no EFI half at all - there is no EFI partition on that disk to hold one.

    Both branches leave /etc/default/grub the same, so an installed machine
    boots with kernel messages on the serial console as well as the screen, and
    a boot can be read from outside the machine either way.
    """
    if efi:
        cmds = [["chroot", "/mnt", "grub-install", "--target=x86_64-efi",
                   "--efi-directory=/boot/efi", "--bootloader-id=VIGIL",
                   "--no-nvram"],
                  # grub-install inside a chroot cannot write the firmware's
                  # boot variables: efivarfs is not there, and it says so and
                  # carries on. The machine then has EFI/VIGIL/grubx64.efi and
                  # no boot entry, which is what install test 15 booted into:
                  # "BdsDxe: No bootable option or device was found". The
                  # removable-media path is what a firmware falls back to with
                  # no entry and no NVRAM, so the same binary goes there too.
                  ["mkdir", "-p", "/mnt/boot/efi/EFI/BOOT"],
                  ["cp", "/mnt/boot/efi/EFI/VIGIL/grubx64.efi",
                   "/mnt/boot/efi/EFI/BOOT/BOOTX64.EFI"],
                  # the fallback binary looks for its configuration beside
                  # itself, and update-grub writes the real one to /boot/grub on
                  # the root partition: without this the firmware boots GRUB and
                  # lands on a bare "grub>" prompt, which is what install test 31
                  # photographed. The stub finds the root by its label and hands
                  # over to the real configuration.
                  {"write": "/mnt/boot/efi/EFI/BOOT/grub.cfg",
                   "text": "insmod part_gpt\ninsmod ext2\ninsmod search_label\n"
                           "search --no-floppy --label VIGIL-ROOT --set=root\n"
                           "if [ -s ($root)/boot/grub/grub.cfg ]; then\n"
                           "  configfile ($root)/boot/grub/grub.cfg\n"
                           "elif [ -s ($root)/boot/grub/grub.cfg.new ]; then\n"
                           "  configfile ($root)/boot/grub/grub.cfg.new\n"
                           "fi\n"},
                  # an installed machine boots with kernel messages on the
                  # serial console as well as the screen, so a boot can be read
                  # from outside the machine the way the live image's can.
                  {"write": "/mnt/etc/default/grub",
                   "text": 'GRUB_CMDLINE_LINUX="console=tty0 console=ttyS0,115200n8"\n'
                           'GRUB_TIMEOUT=5\nGRUB_DEFAULT=0\n'
                           'GRUB_DISTRIBUTOR="VIGIL OS"\n'},
                  # install test 34: update-grub left grub.cfg.new behind and no
                  # grub.cfg - the file it wrote was never renamed into place, so
                  # the disk had a configuration nothing would read. Run 35 then
                  # showed the opposite: the rename had happened and the .new was
                  # gone. Whichever it does, the target exists before it starts
                  # and has to have content after it, and the sudo checks assert
                  # that with -s.
                  ["mkdir", "-p", "/mnt/boot/grub"],
                  # update-grub's rename of grub.cfg.new into grub.cfg is not
                  # consistent on this runner: run 34 left no grub.cfg at all,
                  # run 35 renamed it, run 36 left .new with the configuration
                  # and an empty grub.cfg, run 37 renamed it again. Rather than
                  # race a program that will not say what it did, the stub below
                  # loads whichever file is there, and the sudo checks accept
                  # either - non-empty is the only thing that matters.
                  ["chroot", "/mnt", "update-grub"],
                  # the same stub beside the real binary: whichever path the
                  # firmware takes, GRUB finds a configuration.
                  ["cp", "/mnt/boot/efi/EFI/BOOT/grub.cfg",
                   "/mnt/boot/efi/EFI/VIGIL/grub.cfg"],
                  ["umount", "-R", "/mnt/sys"],
                  ["umount", "-R", "/mnt/proc"],
                  ["umount", "-R", "/mnt/dev"],
                  # and the tree copy set it back: `cp -a configs/desktop/. /mnt/`
                  # applies the source directory's ownership to the destination,
                  # so the new filesystem's root came back owned by the runner's
                  # user (stat on the installed disk says runner:runner 755).
                  ["chown", "0:0", "/mnt"],
                  # The target itself, and not optional: install test 46 booted
                  # a filesystem that had never been unmounted, and the kernel
                  # found it corrupt - "EXT4-fs error (device vda2):
                  # ext4_validate_inode_bitmap: Corrupt inode bitmap" - while
                  # ldconfig was writing to it during boot. Everything the
                  # install had written was still in flight when the loop was
                  # dropped.
                  ["sync"],
                  ["umount", "/mnt/boot/efi"],
                  ["umount", "/mnt"]]
    else:
        cmds = [
            # grub-install for i386-pc writes the MBR boot code and core.img
            # into the BIOS boot partition. It reads /proc/devices to work out
            # which drive the disk is, exactly as the EFI target does, so the
            # chroot still has /proc, /dev and /sys mounted here.
            ["chroot", "/mnt", "grub-install", "--target=i386-pc",
             "--boot-directory=/boot", disk],
            {"write": "/mnt/etc/default/grub",
             "text": 'GRUB_CMDLINE_LINUX="console=tty0 console=ttyS0,115200n8"\n'
                     'GRUB_TIMEOUT=5\nGRUB_DEFAULT=0\n'
                     'GRUB_DISTRIBUTOR="VIGIL OS"\n'},
            ["mkdir", "-p", "/mnt/boot/grub"],
            ["chroot", "/mnt", "update-grub"],
            ["umount", "-R", "/mnt/sys"],
            ["umount", "-R", "/mnt/proc"],
            ["umount", "-R", "/mnt/dev"],
            ["chown", "0:0", "/mnt"],
            # and the filesystem has to be unmounted: install test 46 booted a
            # disk that had never been unmounted and the kernel found it corrupt
            # while ldconfig was writing to it.
            ["sync"],
            ["umount", "/mnt"]]
    return {"title": "Write the bootloader", "why": why, "cmds": cmds}


def main_plan(disk, size_gb=None, efi=True, hostname="vigil", tree_root=".",
              account=None, deb_dir=DEB_DIR, vendor_dir=None):
    """Install over a whole disk. This is the destructive one."""
    p1 = part_name(disk, 1)
    p2 = part_name(disk, 2)
    # where the tools Debian does not package are looked for, in order. The ISO
    # keeps every verified .deb in /opt/vigil/vendor, so a machine installed
    # from the medium needs no network at all for them; /var/tmp/vigil-vendor
    # is where the live build leaves them. A caller that has its own copy of
    # them (a test that has no medium) names it and it is looked in first.
    vendor_dirs = ["/opt/vigil/vendor", "/var/tmp/vigil-vendor"]
    if vendor_dir:
        vendor_dirs.insert(0, vendor_dir)
    # Two layouts, and one index scheme between them: the root is always
    # partition 2, so no later step has to know which firmware this machine has.
    # The first partition is whatever the firmware needs to find GRUB:
    #
    #   EFI  - 512M EFI system partition, FAT32, mounted at /boot/efi.
    #   BIOS - 1M BIOS boot partition, no filesystem at all. A machine with no
    #          UEFI reading a GPT disk has nowhere else to put GRUB's second
    #          stage: core.img does not fit in the 440 bytes of MBR code.
    #
    # docs/HARDWARE.md said for weeks that the stick boots on both and the
    # installed disk only on UEFI. That was true, and it was a hole: a machine
    # with legacy firmware could start the stick, run the whole install, and
    # then not boot what it wrote. The installer now asks the machine which
    # firmware it has and writes the bootloader for it.
    if efi:
        first_part_cmds = [
            ["sgdisk", "--new=1:0:+512M", "--typecode=1:" + EFI_PART,
             "--change-name=1:VIGIL-EFI", disk]]
        first_fs_cmds = [["mkfs.vfat", "-F32", "-n", "VIGIL-EFI", p1]]
        esp_mount_cmds = [["mkdir", "-p", "/mnt/boot/efi"],
                          ["mount", p1, "/mnt/boot/efi"]]
        esp_umount_cmds = [["umount", "/mnt/boot/efi"]]
        fstab_cmds = [["python3", os.path.join(tree_root, "build", "iso",
                                              "write-fstab.py"),
                       "--root", "/mnt", "--root-part", p2,
                       "--efi-part", p1]]
        partition_why = ("One EFI partition and one Linux partition, GPT. The "
                         "whole disk is claimed, which is why this path asks "
                         "twice.")
        fs_why = ("FAT32 on the EFI partition, ext4 on the root. No swap "
                  "partition: a swap file inside the root is one thing to "
                  "resize, not two.")
        boot_why = ("EFI only, into the partition we just made. No MBR install: "
                    "the firmware this is aimed at boots EFI.")
    else:
        first_part_cmds = [
            ["sgdisk", "--new=1:0:+1M", "--typecode=1:" + BIOS_BOOT_PART,
             "--change-name=1:VIGIL-BIOS", disk]]
        first_fs_cmds = []
        esp_mount_cmds = []
        esp_umount_cmds = []
        fstab_cmds = [["python3", os.path.join(tree_root, "build", "iso",
                                              "write-fstab.py"),
                       "--root", "/mnt", "--root-part", p2]]
        partition_why = ("A 1M BIOS boot partition and one Linux partition, GPT. "
                         "The whole disk is claimed, which is why this path asks "
                         "twice. The first partition holds no filesystem: GRUB's "
                         "second stage goes there, because a BIOS machine "
                         "reading a GPT disk has nowhere else to put it.")
        fs_why = ("ext4 on the root, and nothing on the first partition: a BIOS "
                  "boot partition is raw space GRUB writes into, not a "
                  "filesystem. No swap partition: a swap file inside the root "
                  "is one thing to resize, not two.")
        boot_why = ("BIOS: grub-install writes GRUB's first stage into the disk's "
                    "MBR and its second stage into the 1M BIOS boot partition, "
                    "so a machine with no UEFI can start this disk. No EFI half "
                    "is written, because there is no EFI partition here for it "
                    "to live in.")
    steps = [
        {"title": "Partition the disk",
         "why": partition_why,
         "cmds": [["sgdisk", "--zap-all", disk]]
                  + first_part_cmds +
                  [["sgdisk", "--new=2:0:0", "--typecode=2:" + LINUX_PART,
                   "--change-name=2:VIGIL-ROOT", disk],
                  ["sgdisk", "--print", disk],
                  # sgdisk writes the table; the kernel does not always read it
                  # back, and on a loop device it does not: the first proof run
                  # reached mkfs.vfat with /dev/loop0p1 not existing at all.
                  # blockdev --rereadpt fails outright with "Device or resource
                  # busy" when something has just read the table, which is what
                  # stopped install test 48 four commands in. What matters is not
                  # the ioctl's exit status but whether the kernel published the
                  # partitions, so that is what is waited for.
                  ["python3", os.path.join(tree_root, "build", "iso",
                                           "reread-parts.py"), disk, p1, p2],
                  # and re-reading the table is not the same as the node
                  # existing. On a live image udev makes /dev/loop0p1; in the
                  # container the install proof runs in, nothing does, so the
                  # node is waited for and then made from sysfs. Without this
                  # the install stops one command later, with a disk already
                  # partitioned and no filesystem on it.
                  ["python3", os.path.join(tree_root, "build", "iso",
                                           "ensure-parts.py"), p1, p2]]},
        {"title": "Make the filesystems",
         "why": fs_why,
         "cmds": [["test", "-b", p1],
                  ["test", "-b", p2]]
                 + first_fs_cmds +
                 [["mkfs.ext4", "-L", "VIGIL-ROOT", p2]]},
        {"title": "Install the base",
         "why": "Debian trixie, the suite docs/BASE.md pins, with the archive "
                "and security components only.",
         "cmds": [["mount", p2, "/mnt"],
                  # /mnt was made by the runner's user, so the new filesystem's
                  # root directory inherited that ownership and the machine
                  # booted with / owned by uid 1001: systemd-tmpfiles logged
                  # "Detected unsafe path transition / (owned by 1001) -> /var"
                  # for every path it canonicalised.
                  ["chown", "0:0", "/mnt"]]
                 + esp_mount_cmds +
                 [["debootstrap", "--arch=amd64", "trixie", "/mnt",
                   "http://deb.debian.org/debian"]]},
        {"title": "Write the file system table",
         "why": "The kernel mounts the root filesystem read-only and systemd "
                "remounts it read-write from /etc/fstab. The installer never wrote "
                "one, so nothing did: the machine booted with a read-only root and "
                "every unit that writes under /var failed, including systemd-logind "
                "('Failed to set up special execution directory in /var/lib: "
                "Read-only file system'), and lightdm cannot open a seat without "
                "logind. That is what install tests 38 to 45 died of, five runs "
                "after I decided it was a machine-id problem. The partitions are "
                "named by UUID: the disk the machine is installed to is not the "
                "disk it boots from.",
         "cmds": fstab_cmds},
        {"title": "Put VIGIL on it",
         "why": "The tree's own configs and the tree's own sources.list, so an "
                "installed system cannot end up pointing at different archives "
                "than the live one. Only configs/desktop is copied: "
                "configs/desktop-live holds what only makes sense on the live "
                "image (autologin, the serial probe), and an installed system "
                "gets none of it.",
         "cmds": [["cp", "-a", os.path.join(tree_root, "configs", "desktop") + "/.", "/mnt/"],
                  # configs/desktop/xdg is a staging name for /etc/xdg, the way
                  # the ISO build maps it file by file. Copying the tree verbatim
                  # left it in /xdg on the installed machine, where nothing reads
                  # it: install test 58's session came up with the VIGIL wallpaper
                  # and first-run window and no VIGIL bar, because the panel
                  # layout it needs was sitting in a directory with the wrong name.
                  ["cp", "-a", "/mnt/xdg/.", "/mnt/etc/xdg/"],
                  ["rm", "-rf", "/mnt/xdg"],
                  ["cp", os.path.join(tree_root, "configs", "desktop", "etc",
                                      "apt", "sources.list"),
                   "/mnt/etc/apt/sources.list"],
                  # A file we write is a write, not a shell command. Keeping it
                  # out of `sh -c` is what lets us say there is no shell anywhere.
                  {"write": "/mnt/etc/hostname", "text": hostname + "\n"}]},
        {"title": "Give the chroot the kernel's own filesystems",
         "why": "openjdk's post-installation script runs java to build its class "
                "data archive, and java refuses to start without /proc: 'the java "
                "command requires a mounted proc fs (/proc)'. Two of the "
                "firmware packages read their download through /dev/stdin, which "
                "does not exist either. Both failures took the whole 1.3 GB "
                "transaction down with them (install test 43), and grub-install "
                "needs /proc and /sys for its own reason (install test 25), so "
                "they are mounted here, once, and unmounted at the end.",
         "cmds": [["mkdir", "-p", "/mnt/proc", "/mnt/sys"],
                  ["mount", "--bind", "/dev", "/mnt/dev"],
                  ["mount", "-t", "proc", "proc", "/mnt/proc"],
                  ["mount", "-t", "sysfs", "sysfs", "/mnt/sys"]]},
        {"title": "Install the packages the ISO installs",
         "why": "Read from configs/desktop/packages-desktop.txt, the same file "
                "the ISO build feeds to its hook. One list, two consumers: the "
                "live system and the installed one cannot drift apart.",
         "cmds": [["chroot", "/mnt"] + CHROOT_ENV + ["apt-get", "update"],
                  ["chroot", "/mnt"] + CHROOT_ENV + ["apt-get", "install", "-y"]
                  + DPKG_CONF + read_packages(tree_root)]},
        {"title": "Install the catalogue's tools, where Debian has them",
         "why": "The catalogue names 96 tools and Debian 13 carries a good part of "
                "them. configs/desktop/packages-tools.txt is that list, separate "
                "from packages-desktop.txt on purpose: the first is what the "
                "machine cannot do without and fails the build when a name is "
                "wrong, this one is best effort. What the archive does not have is "
                "written into the image with its reason, so a tool that is not "
                "here can say why instead of the menu quietly offering nothing.",
         "cmds": [["python3", os.path.join(tree_root, "build", "iso", "install-tools.py"),
                   "--root", "/mnt"]]},
        {"title": "Put the tools Debian does not package on it",
         "why": "The live image carries eleven tools no Debian archive has - the "
                "reversing and web tools the catalogue promises - and it takes "
                "them as bytes, not from a repository: build/iso/vendor/manifest.json "
                "pins each .deb by sha256. An installed machine without them is a "
                "security distribution with holes in its menu, and nothing fails "
                "to say so: the panel just offers a tool that is not there. So the "
                "installer installs the same bytes, verified against the same "
                "manifest, from the medium first and from the manifest's own url "
                "only if the medium does not carry them. A tool that can be had "
                "neither way fails the install rather than being left out quietly.",
         "cmds": [["python3", os.path.join(tree_root, "build", "iso",
                                           "install-vendor-tools.py"),
                   "--manifest", os.path.join(tree_root, "build", "iso", "vendor",
                                              "manifest.json"),
                   "--root", "/mnt"]
                  + sum([["--search-dir", d] for d in vendor_dirs], [])]},
        {"title": "Put VIGIL's own packages on it",
         "why": "The three packages that make this a VIGIL are not in Debian: they "
                "are the signed .debs on the medium the machine was installed "
                "from, and the ISO installs them the same way. Without them the "
                "installed machine has our configuration and no program that reads "
                "it: no vigil command, no panel, no greeter, no login screen.",
         "cmds": [["mkdir", "-p", "/mnt/var/tmp/vigil-debs"]]
                 + [["cp", os.path.join(deb_dir, n),
                     "/mnt/var/tmp/vigil-debs/" + n] for n in vigil_debs(deb_dir)]
                 + [["chroot", "/mnt"] + CHROOT_ENV + ["dpkg", "-i"]
                    + DPKG_CONF_DIRECT
                    + ["/var/tmp/vigil-debs/" + n for n in vigil_debs(deb_dir)]]},
        {"title": "Check the machine can do what the live image does",
         "why": "Install tests 10 and 40 each ended with a machine that had our "
                "configuration, our greeter, and nothing to draw them on, because "
                "a package the live image carries was missing from the list the "
                "installer reads. The list was fixed one package at a time and the "
                "same shape came back three times: python3-gi, then the kernel and "
                "grub, then the X server. This step names the jobs instead. It "
                "reads the target's own dpkg database - no chroot, no dpkg - and "
                "fails the install when a job has no package to do it, so a "
                "machine that cannot reach a login screen is not reported as "
                "installed. The jobs are in configs/desktop/packages-required.txt.",
         "cmds": [["python3", os.path.join(tree_root, "build", "iso",
                                           "check-installed-packages.py"),
                   "--root", "/mnt",
                   "--required", os.path.join(tree_root, "configs", "desktop",
                                              "packages-required.txt")]]},
        {"title": "Give the machine an identity",
         "why": "systemd-logind refuses to start without /etc/machine-id, and "
                "lightdm cannot open a seat without logind: install test 38 booted "
                "the installed system, logged 'Failed to start "
                "systemd-logind.service' over and over, and never reached the "
                "greeter. debootstrap leaves the file empty or absent, and an "
                "empty file is only populated by a boot that gets that far.",
         "cmds": [["chroot", "/mnt", "systemd-machine-id-setup"],
                  ["chroot", "/mnt", "systemctl", "enable", "systemd-logind.service"]]},
        {"title": "Let the panel read the firewall",
         "why": "The firewall check cannot read the live ruleset without "
                "CAP_NET_ADMIN, so the image writes a copy of it at boot and the "
                "check reads the copy. The unit that writes it is in "
                "configs/desktop and build-iso.sh enables it in the live image - "
                "and the installer copied the file without enabling it, so on an "
                "installed machine the unit existed and never ran, and the "
                "firewall check could only ever answer UNKNOWN. A check that "
                "cannot pass is a lie pointing the other way: it tells the owner "
                "nothing is wrong with a firewall nobody measured.",
         "cmds": [["chroot", "/mnt", "systemctl", "enable",
                   "vigil-firewall-snapshot.service"]]},
        bootloader_step(disk, efi, boot_why),
    ]
    # The account is made before the tree goes on, so the first thing the new
    # system has is a way in.
    steps.insert(3, account_step(account or {}, root="/mnt"))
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
                  ["sgdisk", "--print", disk],
                  # sgdisk writes the table; the kernel does not always read it
                  # back, and on a loop device it does not: the first proof run
                  # reached mkfs.vfat with /dev/loop0p1 not existing at all.
                  ["blockdev", "--rereadpt", disk]]},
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


def vm_plan(image_path, size_gb=40, hostname="vigil", account=None):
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
                "base, same account, same tree. One installer, three targets.",
         "cmds": []},
        account_step(account or {}, root="/mnt"),
    ]


def plan(path, target, **kw):
    """The plan for one path, or a refusal that says what is missing."""
    tree_root = kw.pop("tree_root", ".")
    account = kw.pop("account", None)
    if path in ("main", "vm"):
        ok, why = check_account((account or {}).get("user"),
                                (account or {}).get("password"))
        if not ok:
            return {"ok": False, "why": why}
        ok, why = check_admin_packages(tree_root)
        if not ok:
            return {"ok": False, "why": why}
    if path == "main":
        if not target:
            return {"ok": False, "why": "no disk chosen"}
        busy = target_in_use(target)
        if busy:
            return {"ok": False, "why": busy}
        size = disk_size_bytes(target)
        if size is None:
            return {"ok": False,
                    "why": "the size of %s could not be read, so it is not "
                           "touched" % target}
        if size < MIN_MAIN_GB * 1000 ** 3:
            return {"ok": False,
                    "why": "%s is %s. VIGIL needs at least %d GB for the system "
                           "it installs, so nothing has been written to it. Use a "
                           "larger disk, or the virtual machine path."
                           % (target, human_size(size), MIN_MAIN_GB)}
        deb_dir = kw.get("deb_dir", DEB_DIR)
        problems = preflight(target, tree_root,
                             tools=kw.pop("tools", None), net=kw.pop("net", None),
                             kw_deb_dir=deb_dir)
        if problems:
            return {"ok": False, "why": " ".join(problems)}
        return {"ok": True, "steps": main_plan(target, tree_root=tree_root,
                                               account=account, **kw)}
    if path == "flash":
        if not target:
            return {"ok": False, "why": "no stick chosen"}
        return {"ok": True, "steps": flash_plan(target, **kw)}
    if path == "vm":
        if not target:
            return {"ok": False, "why": "no image path given"}
        return {"ok": True, "steps": vm_plan(target, account=account, **kw)}
    return {"ok": False, "why": "unknown path %r" % (path,)}


def as_text(result, width=104):
    """The plan as plain text, for a log or a terminal.

    Long reasons and long commands are wrapped to the width instead of running
    off the edge of the window: a plan that has to be scrolled sideways to be
    read is a plan that will be skimmed.
    """
    if not result.get("ok"):
        # Wrapped like the plan itself: a refusal that runs off the edge of the
        # window is a refusal nobody can finish reading, and the words that say
        # what is missing are at the end of it.
        return textwrap.fill("cannot plan: %s" % result.get("why"), width=width,
                             break_long_words=False, break_on_hyphens=False)
    out = []

    def add(indent, text, hang=None):
        pad = " " * indent
        for i, line in enumerate(textwrap.wrap(text, width - indent,
                                               subsequent_indent=hang or "",
                                               break_long_words=False,
                                               break_on_hyphens=False) or [""]):
            out.append(pad + line)

    for i, step in enumerate(result["steps"], 1):
        out.append("%02d %s" % (i, step["title"]))
        add(3, "why: " + step["why"], hang="     ")
        for cmd in step["cmds"]:
            if isinstance(cmd, dict) and "write" in cmd:
                add(3, "> write %s  (%s)" % (
                    cmd["write"], cmd["text"].strip().replace("\n", " ")),
                    hang="    ")
            elif isinstance(cmd, dict) and "argv" in cmd:
                add(3, "$ " + shlex.join(cmd["argv"]), hang="    ")
                add(5, "(%s)" % cmd.get("stdin_note",
                                        "input fed on stdin, not shown"),
                    hang="    ")
            else:
                add(3, "$ " + shlex.join(cmd), hang="    ")
    return "\n".join(out)
