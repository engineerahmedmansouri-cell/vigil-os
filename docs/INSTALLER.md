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

## Running it on the stick

The live image carries the installer. It needs root, and it needs the display it
should draw on, so from a console on the stick:

    sudo vigil-install

`vigil-install` is a three-line wrapper: it names the display and finds the
session's X authority file, because a console shell has neither and sudo drops
the environment. Typing `sudo DISPLAY=:0 vigil-installer` directly fails with
"Gtk couldn't be initialized" - that is what the 2026-12-30 recording did before
the wrapper existed.

That command is the whole install path: there is no menu entry, because the image
has no polkit and a launcher that cannot ask for the password would open nothing.

What it reads: `/opt/vigil/tree`, which the ISO build lays out in the same shape
as the checkout - `configs/desktop` for the files the installed machine gets,
`build/iso` for the helper scripts the plan runs, and the signed `.deb` files in
`/opt/vigil` for VIGIL's own packages. `installer._tree()` prefers that path when
it exists, so the same code runs from the checkout and from the stick.

Until 2026-12-30 the stick carried no installer at all: the image installed
`vigil-brand`, `vigil-panel` and `vigil-toolctl`, and `vigil-installer` answered
"command not found". The recording of a full tour is what found it, and the fix
is in `build/iso/build-iso.sh`.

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

Two different things are proven, in two different places, and they are kept
apart on purpose.

**On the build box** (rendering and planning, no install):

- All six steps render: eight captures, from a real GTK session under Xvfb, at
  1180x780 in a 1280x820 screen. They are not a booted image, and nothing here
  claims to be.
- The target list reads real block devices from `/sys/block` with their real
  sizes, and the plan renders for each path, main and flash.
- The account step refuses a mismatch: `04-account-mismatch.png` shows the two
  masked fields disagreeing, the reason in red, and the button disabled.
- The plan for the main path shows the account step in place, with `useradd`,
  `passwd` and `passwd -l root`, and no password anywhere in the text.
- Partition naming is one function (`installplan.part_name`) because NVMe and
  eMMC need a `p` and SATA and virtio do not. Getting that wrong is how an
  installer formats the wrong device.

**On a real disk, in CI** (`install-test.yml`, `cases: all`). This is the part
that is an observation rather than a design:

| Case | What it does | What proves it |
| --- | --- | --- |
| too small | a 600 MB disk | the installer refuses, and the disk's sha256 and partition table are identical afterwards |
| already has data | a 4 GB disk with a filesystem, a marker file and the disk mounted | refuses, byte-identical afterwards |
| the happy path | a 12 GB image, the installer's own plan and executor | the disk is partitioned, debootstrapped, given the packages and the catalogue's tools, the account, the bootloader |
| the installed root | mounted read-only at the partition's offset | `/usr/bin/sudo` exists; `/etc/sudoers` names the sudo group; the created account is in it; `grub.cfg` exists; `/etc/fstab` names `/` by UUID; the account is in `/etc/passwd` |
| the boot | the disk, no ISO attached, no network | the VIGIL login card is on the screen 51 s after boot; a wrong password does not open it; the password the installer set does |

The last full pass was install test 75 on `iso-20261226-2059` (run 52010862321,
26 December 2026): every step green, `auth-before` / `auth-wrong` / `auth-right`
captured as separate photographs, and the serial log showing lightdm's session.

The same job runs against the current image whenever the installer or the image
changes; a green build is not a tested installer.

**Not proven, and not claimed:**

- **A disk that already carries someone else's bootloader.** `install-test.yml`
  says it tests this, and it does not: the job creates `foreign.img` and never
  installs to it, so the happy path has only ever run on a blank disk. The claim
  was in the workflow's own header and in this file; it is here now because the
  job log says the file was made and nothing used it.
- The flash path and the VM path have plans, refusals and a window, and their
  plan text is exercised by the unit tests. Neither has been *executed*
  end-to-end in CI the way the main path has.
- No install has been performed on real hardware. Every disk so far is an image
  file on a runner.
- Secure Boot, and any machine whose firmware needs a signed bootloader, is out
  of scope: the installed system gets a plain grub EFI install.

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

1. Execute the flash path and the VM path in CI the way the main path is
   executed: a flash image with a second partition, a persistence.conf written,
   and the live system still booting from the medium afterwards.
2. One install on real hardware, because an image file on a runner cannot say
   anything about a machine's firmware, its disk naming or its EFI variables.
3. The installer's window photographed against a disk that will actually be
   written, so the last screen a person sees before a destroyed disk is evidence
   rather than a capture from a session under Xvfb.
