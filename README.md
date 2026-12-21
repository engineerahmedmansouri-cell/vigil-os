# VIGIL OS

A security workstation that tells you what it measured, and says UNKNOWN when it
could not measure.

VIGIL is a Debian 13 (trixie) based security distribution with its own entry
screen, its own desktop shell and its own containment for the tools it launches.
It is built the way a security tool should be built: every number it shows was
taken on the machine in front of you, at the time printed next to it, and
anything it could not measure says so instead of showing a reassuring green.

**بالعربي:** فيجيل نظام أمني مبني على دبيان 13، بشاشته الخاصة للدخول وسطح مكتب
خاص به. كل رقم على الشاشة متقاس على الجهاز نفسه، وأي حاجة مش قادر يقيسها بتظهر
UNKNOWN بسببها بدل ما تدّي علامة خضراء كذّابة. الأدوات اللي بتشتغل من اللانشر
بتتنفّذ داخل حدود ذاكرة، ولو اتوقفت بيتكتب سجل باسم الأداة والسقف وأعلى استهلاك
متقاس.

---

## What it does that Kali and Parrot do not

**1. The entry screen states four measured facts before you log in.** Host,
kernel, whether the running system's storage is encrypted, and how many tools the
catalogue holds - read without root, printed on the gate itself. A machine that
cannot answer shows UNKNOWN with the reason under it, on the login screen, before
anyone types a password.

**2. The security panel never shows a tick it did not earn.** Six checks - disk
encryption, firewall, Tor routing, MAC address, listening ports, security updates
- each measured at the moment shown beside it. A check that cannot measure prints
UNKNOWN and the reason. There is no "probably fine" state in the UI.

**3. Every tool runs inside a memory ceiling, and a kill is recorded.** Tools are
started through one script, `vigil-guard`, in a systemd scope with `MemoryHigh`
and `MemoryMax` set as a percentage of the machine's RAM and swap capped at zero.
When a tool hits the ceiling the kernel stops it inside its own cgroup, the
session keeps running, and a record names the tool, the ceiling and the measured
peak. A tool that eats the machine does not take the desktop with it.

**4. One launch path, so the ceiling cannot be skipped.** The tool menu, the
security panel and the dock all launch through the same guard. There is no second
way to start a tool that quietly bypasses the limit.

**5. The installer is proven by evidence, not by a green tick.** CI installs to a
real disk image, boots it with no ISO attached and no network, photographs the
login screen, types a wrong password (which must be refused), types the right one
(which must open a session), and then reads the greeter's own log and the
session's log off the installed disk afterwards. The installer also has to refuse
a disk that is too small, a disk with someone else's data, and a disk with another
system's bootloader - byte-identical afterwards.

---

## Screenshots

Each one is captioned with how it was produced. None of them is a mockup.

| | |
|---|---|
| ![The gate](docs/images/gate.png) | **The gate, on a machine installed from the ISO.** Photographed by the install test over QEMU's monitor, 61 seconds into the boot, before any password was typed. |
| ![A refused password](docs/images/gate-refused.png) | **A wrong password, refused.** Same run, after the test typed 16 characters: the card keeps the field and says "wrong password". |
| ![The installed desktop](docs/images/desktop-installed.png) | **The installed desktop, 45 seconds after the right password.** The bar, the dock, the wallpaper and the first-run window are VIGIL's; the session was started by the gate for the account the installer created. |
| ![The tool menu](docs/images/tool-menu.png) | **The tool menu.** Rendered by `tools/qa/capture-tour.sh` from the shipped code under Xvfb, not from a booted machine. "14 of 96 installed" is this machine's measurement. |
| ![The security panel](docs/images/security-panel.png) | **The security panel.** Same capture method. Every row shows the time it was measured and prints UNKNOWN with a reason where it could not measure. |

---

## Security

The audit, the numbers, what was fixed and what was not: [SECURITY.md](SECURITY.md).

## What works, and what does not

Honest list, kept current. If something here says it works, there is a test run
behind it.

**Works, proven on a booted machine:**

- The ISO builds in CI from a pinned Debian trixie base, as a squashfs live
  system with a UEFI bootloader.
- The installer partitions a disk, debootstraps the base, installs the package
  set, installs VIGIL's own three packages, writes the bootloader, and leaves the
  target unmounted and owned by root.
- The installed machine boots with no ISO and no network, reaches VIGIL's own
  greeter, refuses a wrong password, accepts the right one, and starts the VIGIL
  session for the account the installer made.
- The live image boots to VIGIL's desktop, autologged in as the live user.
- Containment: a tool that tries to take three gigabytes on a two-gigabyte
  machine is stopped inside its own cgroup at the ceiling, the session survives,
  and the stop is recorded with a measured peak. The last run: reason `oom-kill`,
  the cgroup's own `oom_kill=1`, peak 517357568 bytes against a 25% ceiling on a
  1974 MB machine, and the session still answered afterwards.

**Works, not yet proven on a booted machine:** the code-quality pass and the
smaller fixes since the last published image (see the commit log).

**Does not work yet, or is limited:**

- **Labs are one layer, not a virtual machine.** `vigil lab new/run/list/destroy`
  (and the LAB button in the launcher's advanced view) run a tool with its own
  home and, where the kernel allows an unprivileged user namespace, no network.
  `docs/LABS.md` lists exactly what is on and what is not, and every run prints
  which layers were in force. There is no snapshot, no rollback and no guest
  kernel; the six-VM Lab Manager from the source material is not built. Tested
  (15 unit tests and a real run on the build machine), not proven on a booted
  image.
- **Wi-Fi settings exist but have not been proven on a booted machine.** The
  network panel scans and joins networks through `nmcli` (NetworkManager is now
  in the package list), and says so plainly when there is no wireless manager or
  no wireless device. The parsing and the failure sentences are unit-tested
  against a stand-in `nmcli`; the install and boot tests have no wireless
  hardware, so the scan itself has only ever been rendered, never used to join a
  real network.
- **No disk encryption option.** The gate reports "no encrypted block device is
  mounted" because that is the truth on a default install.
- **The catalogue is larger than the installed set, and says so.** 96 tools are
  catalogued. A machine installed from `iso-20261221-1155` carries **78 of the
  96** commands - the install test counts them on the installed disk and prints
  the number, rather than the README guessing it. The build takes 68 of them from
  the Debian 13 archive and 11 from the medium (the tools no Debian archive has,
  each pinned by sha256). What is missing is named in
  `/usr/lib/vigil/vigil/data/tools-unavailable.json` on the image itself, with the
  reason, and the menu shows each one as NOT INSTALLED.
- **A few catalogued tools are refused with a sentence.** `feroxbuster` needs
  `libc6 2.43` and Debian 13 ships `2.41-12+deb13u6`; the build says exactly that
  and does not add a foreign repository to get around it.
- **Verification runs in software emulation (QEMU TCG), not on hardware.** Every
  boot proof in this repository is from an emulated machine. No claim here is a
  promise about a specific laptop, GPU or Wi-Fi chipset.
- **No 2 GB hardware stress test yet.** The test machine has 1974 MB of RAM and
  the containment test passes there; a dedicated low-memory soak is on the list.

---

## Get it

Releases are published as an ISO split into parts, with checksums, because the
image is larger than a single release asset:

1. Download `part-00`, `part-01`, `part-02`, `join-parts.sh`, `PARTS.sha256` and
   `ISO.sha256` from the release you want.
2. `sh join-parts.sh` - it checks each part against `PARTS.sha256` and writes the
   ISO.
3. `sha256sum -c ISO.sha256`.

### Write it to a USB stick

```sh
# replace /dev/sdX with the whole stick, not a partition - this erases it
sudo dd if=vigil-os.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

Or use balenaEtcher or GNOME Disks ("Restore Disk Image"). The image is a
hybrid ISO: it boots UEFI, and on a stick with a persistence partition it keeps
changes between boots.

**Live image:** boots straight into a session as the live user, no password. That
is what a stick you hand to someone should do.

**Installed system:** boots to the gate and asks for the password the installer
created. There is no autologin on an installed machine.

---

## How it is built

- `configs/desktop/` - everything an installed system gets: the greeter, the
  session, the bar, the dock, the panel, the guard, the catalogue.
- `configs/desktop-live/` - what only makes sense on the live medium: autologin,
  the serial probe.
- `src/vigil/` - the Python behind every surface, plus the installer's plan and
  runner.
- `build/iso/` - the ISO build, the install harness, the vendor tool installer,
  and the checks that refuse an install that cannot draw a login screen.
- `tests/` - 139 unit tests, run on every push.
- The boot test can also soak the image: ten minutes of ordinary desktop at
  2 GB, sampling memory, swap and whether the session's own processes are still
  there, and printing a PASS or FAIL verdict with the reason. It runs when the
  dispatch asks for it (`soak_seconds`), and the job fails if the soak never
  started or never produced a verdict, because a soak that did not run is not
  a pass.
- `docs/` - architecture, base, installer, entry, network, CI, decisions, and an
  audit of what each surface claims.

The rule the whole tree is built on: **a screen may say UNKNOWN, but it may never
say OK about something it did not measure.**

---

## Releases

Every release is an ISO built by CI from a commit on this repository, with the
boot and install proofs for that commit in its workflow run. The release list is
on the right-hand side of the repository page.

---

## Licence and intent

Built as a personal security workstation, published because the ideas in it -
measured facts on the login screen, a ceiling on every tool, UNKNOWN instead of a
lie - are worth more in the open than in a private folder.
