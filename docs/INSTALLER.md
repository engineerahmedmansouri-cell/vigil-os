# The installer

Release 1 wants three install paths (VM, flash, main system) and a network
panel, and it wants both tested before anyone sees them. This is the first slice:
the three paths exist as a real screen and a real plan, and nothing is executed
yet. The window says so on every step rather than letting the reader assume.

    src/vigil/installer.py      the window: WHERE, TARGET, PLAN
    src/vigil/installplan.py    the planner: paths, steps, exact commands
    src/bin/vigil-installer     the entry point
    configs/desktop/capture-installer.sh   the four captures

## Why three paths and not one

Because "install VIGIL" means three different things and they touch three
different sets of hardware:

| Path | What it does | What it touches |
|---|---|---|
| MAIN SYSTEM | partitions the disk, installs Debian trixie into it, copies the tree in, writes the bootloader | the whole disk, destroyed |
| FLASH DRIVE | leaves the live system alone and adds one partition labelled `persistence` | one partition, never the live one |
| VIRTUAL MACHINE | creates a disk image file and installs into it | host disk space only |

## Where the shape comes from

The main path follows the order Calamares puts in front of people - partitions,
users, summary, install, finish - because that order is the one people already
know, and an installer that surprises people is a liability.
https://calamares.io/docs/users-guide/

The flash path follows live-boot's own contract: a volume labelled
`persistence`, with a `persistence.conf` at its root, and any volume without
that file is ignored by live-boot. The file's custom-mount format is
`DIR [OPTION]...`; one line, `/ union`, makes the whole filesystem persistent.
https://manpages.debian.org/unstable/live-boot-doc/persistence.conf.5.en.html

## The rule the window is built on

An installer that can destroy a disk says what it is going to do, in the
commands it will actually run, before it does any of it. The last step is
therefore not a progress bar, it is the plan: every command, in order, with the
reason next to it. The footer on every screen reads "nothing has been written.
this build reads the machine and plans; it does not execute."

## What is proven, and how

Proven on the build box:

- The three paths render, the target list reads real block devices from
  `/sys/block` (`/dev/nullb0` and `/dev/vda` here, with their real sizes), and
  the plan renders for each path. Four captures in the message.
- The partitioning commands are not invented: the same `sgdisk` invocations the
  plan prints were run against a 256 MB image file and produced exactly the two
  partitions the plan claims:

      truncate -s 256M disk.img
      sgdisk --zap-all disk.img
      sgdisk --new=1:0:+64M --typecode=1:ef00 --change-name=1:VIGIL-EFI disk.img
      sgdisk --new=2:0:0 --typecode=2:8300 --change-name=2:VIGIL-ROOT disk.img
      sgdisk --print disk.img

      Number  Start (sector)    End (sector)  Size       Code  Name
         1            2048          133119   64.0 MiB    EF00  VIGIL-EFI
         2          133120          524254   191.0 MiB   8300  VIGIL-ROOT

- Partition naming is one function (`installplan.part_name`) because NVMe and
  eMMC need a `p` and SATA and virtio do not. Getting that wrong is how an
  installer formats the wrong device.

Not proven, and not claimed:

- No install has been performed. `debootstrap` and `qemu-img` are not on the
  build box, so the main and VM paths stop at the plan.
- The executor does not exist yet. Nothing in this build runs a command.
- The network panel is not written.

## The executor

`src/vigil/executor.py` runs the plan, and it was built to four requirements,
each one from something that goes wrong in real installers.

**1. The confirmation is the disk's own name, typed.** `confirm_token()` is the
disk's basename, so the person types `nvme0n1`, not `yes`. There is no
autocomplete on the field. A wrong answer is answered with both halves: "That is
not this disk. You typed sdb, the disk asked for is nvme0n1. Nothing has been
run." The message appears as it is typed, not only when a disabled button
refuses to be pressed, and the gate is enforced in `_paint_run` as well as on the
screen, so entering the run step without a confirmation does not run anything.

**2. A failure states the disk's state in plain words.** `state_sentence()`
knows how far the plan got and what that means: stopped before anything was
written; or partitioned but nothing installed, so it will not boot; or a system
partly installed with no bootloader. The screen then lists the commands that were
not reached. Silence after a failure is how someone reboots into a broken
machine.

**3. The whole run is written to a file, and its path is on the screen.** The log
goes to `/var/log/vigil/install-YYYYmmdd-HHMMSS.log`, falling back to
`~/.local/state/vigil` and then `/tmp` when that is not writable. The path is in
the log's own header and in the report on the last screen.

**4. The base is the base we build.** `read_packages()` parses
`configs/desktop/packages-desktop.txt` - the same file `build/iso/build-iso.sh`
feeds to its `0100-vigil` hook - and the plan installs exactly that list, with
`configs/desktop/etc/apt/sources.list` (new in the tree) copied in as the
installed system's sources. One list and one sources file, two consumers, so the
installed system and the live system cannot drift apart.

No shell: every command is an argv list, so nothing in a path or a hostname can
become a second command.

## What the executor's tests prove

    python3 tests/test_executor.py     ->  14 passed, 0 failed

Against a real image file in /tmp, with no root: the confirmation accepts the
disk's name and refuses everything else (including `/dev/nvme0n1`, which is not
what is asked for); a clean plan runs to the end and the partitions it promised
exist on the image afterwards; a failing command stops the run, the command
after it is never run, the state sentence names what is and is not on the disk,
and the report carries the log path; a missing binary stops the run as "not on
this system" (127) rather than as a permission problem; and a dry run creates no
file at all.

## Next

1. The network panel: interface list, wired and wireless, with what each is
   actually connected to rather than an icon that says "connected".
2. A real install into a loop device on a machine that has `debootstrap`,
   because a plan that has been executed against an image file is not the same
   as a machine that boots.
