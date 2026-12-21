# The installer

Release 1 wants three install paths (VM, flash, main system) and a network
panel, and it wants both tested before anyone sees them. This is the installer:
three paths, a plan that is read before anything runs, an account made during the
install, and an executor that runs the plan and says what happened when it stops.

    src/vigil/installer.py      the window: WHERE, TARGET, ACCOUNT, PLAN, CONFIRM, RUN
    src/vigil/installplan.py    the planner: paths, steps, exact commands, account rules
    src/vigil/executor.py       running the plan, the log, the failure sentence
    src/bin/vigil-installer     the entry point
    tools/qa/capture-installer.sh   the eight captures

## Why three paths and not one

Because "install VIGIL" means three different things and they touch three
different sets of hardware:

| Path | What it does | What it touches |
|---|---|---|
| MAIN SYSTEM | partitions the disk, installs Debian trixie into it, makes the account, copies the tree in, writes the bootloader | the whole disk, destroyed |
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
commands it will actually run, before it does any of it. The plan step is not a
progress bar, it is the plan: every command, in order, with the reason next to
it, wrapped so it can be read without scrolling sideways. The footer on every
screen before the run reads "nothing has been written yet. the plan is shown
before any command runs."

## The account, and why it is made here

The installer makes the account, in its own step, before the disk is touched.
A machine that boots into an unusable state and then asks you to fix it is worse
than a machine that asks you one more question before it writes.

Four decisions, each with the reason it was made:

- **The installer creates the account, not first boot.** The step sits between
  TARGET and PLAN, so the plan a person reads already contains the account
  commands. Nothing about the machine is decided after the fact.
- **No autologin on an installed system, ever.** This is enforced by the tree
  split rather than by the installer remembering to delete a file: autologin
  lives in `configs/desktop-live/`, and the installer copies only
  `configs/desktop/`. See `configs/README.md`.
- **No root password.** `passwd -l root` is in the plan as a command, and the
  user is in `sudo` (`useradd -m -s /bin/bash -G sudo <user>`). One password to
  remember on a fresh install is the honest default; a second one nobody can
  remember is how machines get locked out.
- **The step shows what it creates and what it does not.** "THIS STEP CREATES:
  ahmed, in sudo, with /home/ahmed and /bin/bash. One password, and it is the one
  the greeter asks for on the first boot." "IT DOES NOT: a root password,
  autologin of any kind, a second administrator, or anything on the disk."

A wrong account never becomes a plan. `installplan.check_account()` refuses a
missing username, `root` as a login name, capitals, a leading digit, a password
under eight characters, and two passwords that disagree; the refusal names the
rule, the step shows it in red, and the CONTINUE button stays disabled. The gate
is also in `_on_next`, so the step cannot be walked past with a keyboard.

### The password never gets written down

`passwd` reads the password on stdin. So:

- the command list shows `chroot /mnt passwd ahmed` and, under it, "(the password
  is fed on stdin, twice, as passwd asks; it is not in this command, not in the
  log, and not on the screen)";
- the executor's log line for that command reads
  `$ chroot /mnt passwd ahmed   (input on stdin, not shown)`;
- every line that reaches the log or the screen passes through `Run._scrub()`,
  which replaces any occurrence of the secret with `********`, so even a program
  that echoes what it was given cannot put it in the log;
- both fields are masked, and the demo value the captures use lives in
  `installer.py` as `DEMO_PASSWORD`, not on a command line, so it cannot land in
  a shell history or the capture log either.

`tests/test_account.py` checks all of that, including the echoing-program case.

## One tree, two consumers

`configs/desktop/` is what an installed system gets. `configs/desktop-live/` is
what only makes sense on the live image: autologin and the serial-console probe.
The ISO build copies both; the installer copies only `configs/desktop/`. One
tree, two consumers, no exclusion list that grows. The rule is written down in
`configs/README.md`, and the consequence is that an installed VIGIL has no
autologin because autologin is in a tree the installer does not copy.

## What is proven, and how

Proven on the build box:

- All six steps render: eight captures in the message, from a real GTK session
  under Xvfb, at 1180x780 in a 1280x820 screen. They are not a booted image, and
  nothing here claims to be.
- The target list reads real block devices from `/sys/block` with their real
  sizes, and the plan renders for each path, main and flash.
- The account step refuses a mismatch: `04-account-mismatch.png` shows the two
  masked fields disagreeing, the reason in red, and the button disabled.
- The plan for the main path shows the account step in place, with `useradd`,
  `passwd` and `passwd -l root`, and no password anywhere in the text.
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
- The failure path, on a device that cannot exist: the run stops at the first
  command, says what is and is not on the disk, lists the commands not reached,
  and shows the log path (`08-run-failed.png`).

Not proven, and not claimed:

- No install has been performed. `debootstrap` and `qemu-img` are not on the
  build box, so the main and VM paths stop at the plan. The real install into a
  loop device belongs on a machine that has `debootstrap`.
- The installed system has not been booted, so "it boots to the greeter and asks
  for this password" is the design, not an observation.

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
become a second command. The two file writes in the plan (hostname,
persistence.conf) are `{"write": path, "text": ...}` steps for the same reason.

## What the tests prove

    python3 tests/test_executor.py     ->  16 passed, 0 failed
    python3 tests/test_account.py      ->  23 passed, 0 failed

The executor suite, against a real image file in /tmp with no root: the
confirmation accepts the disk's name and refuses everything else (including
`/dev/nvme0n1`, which is not what is asked for); a clean plan runs to the end and
the partitions it promised exist on the image afterwards; a failing command stops
the run, the command after it is never run, the state sentence names what is and
is not on the disk, and the report carries the log path; a missing binary stops
the run as "not on this system" (127) rather than as a permission problem; and a
dry run creates no file at all.

The account suite: every rule above, the refusal of a plan with no account, the
account step's place in the order, the plan text containing no password, the log
containing no password, and a program that echoes the secret being scrubbed
before the line is written.

## Next

1. A real install into a loop device on a machine that has `debootstrap`,
   because a plan that has been executed against an image file is not the same as
   a machine that boots.
2. The first boot of that machine: it should reach the greeter, and the password
   typed there should be the one this step created. That is the proof the
   greeter's authentication has not had yet.
