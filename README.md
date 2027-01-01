# VIGIL OS

**A Debian 13 security workstation with its own desktop, its own top bar, and a launcher that tells you what is actually installed.**

[![unit tests](https://github.com/engineerahmedmansouri-cell/vigil-os/actions/workflows/tests.yml/badge.svg)](https://github.com/engineerahmedmansouri-cell/vigil-os/actions/workflows/tests.yml)

![VIGIL OS live session](docs/screenshot-desktop.png)

*The live image `iso-20261226-1949`, photographed by the boot test itself ([run 52001331276](https://github.com/engineerahmedmansouri-cell/vigil-os/actions/runs/52001331276)): our bar across the top, our wallpaper, our dock at the left edge. Nothing in this page is a mock-up.*

VIGIL OS is a security Linux distribution. Debian 13 (trixie) is the base; everything a person sees and touches is built on top of it: a top bar with RECON, WEB, LAB and REPORT workspaces and live cpu / mem / net / swap readings, a dock, a tool launcher driven by a catalogue file, a security panel that measures six things and refuses to guess, an installer with three install paths, and a `vigil` command that ties the pieces together. The image ships as a live USB system and is published as GitHub releases.

I set the requirements and the design, review every build, and publish the images. The repository is the whole system: base configuration, desktop code, packages, ISO build, and the tests that pin the behaviour.

## Why it exists

Most security distributions are a tool collection with a desktop bolted on. Two things I wanted to fix:

1. **The system should tell the truth about itself.** A check that cannot measure something returns `unknown` and prints the reason. It never turns green because it could not read a file. The panel's last line counts it out loud: `measured 3 unknown | 3 warn | unknown is not a pass`.
2. **The tool menu should describe the machine, not a wish list.** A tool shows as READY only when `which()` finds it at the moment the launcher opens. Everything else says NOT INSTALLED and names the missing package, and cannot be clicked. A READY row opens the tool in your own terminal, with your own privileges, with no sudo and no pkexec prompt in the middle.

![Security panel and first-run chooser](docs/screenshot-firstrun.png)

*The first-run chooser, same boot: it says what the machine is and what it could not measure, and it does not guess.*

## The parts

| Part | What it does |
| --- | --- |
| Top bar | Our own program, not the stock XFCE panel: the mark, RECON / WEB / LAB / REPORT, the clock, and live cpu / mem / swap / net readings |
| Launcher | Built from one catalogue file: 97 tools in 11 sections, availability from `which()` at open time |
| Security panel | Six measured checks: disk encryption, firewall, Tor routing, MAC randomisation, listening ports, security updates. Every state is `ok`, `warn`, `fail` or `unknown`, and every non-ok state carries its reason |
| Installer | Three paths (main system, flash persistence, virtual machine). It shows the exact commands it will run before it runs any of them, and an installed system never autologins |
| `vigil` command | `vigil status`, `vigil tools info <name>`, and the system state in one place |
| Packages | Three `.deb` packages (`vigil-brand`, `vigil-panel`, `vigil-toolctl`) served from a signed apt repository |

## The tool catalogue

97 tools across eleven sections: Recon, Network, Web, Wireless, Access, Forensics, Reversing, Protection, Defence, Automation, Report.

Every tool carries an entry path, so the build knows how it reaches the image:

| Tier | Meaning | Tools |
| --- | --- | --- |
| 0 | Already in Debian trixie, nothing to build | 50 |
| 1 | Needs a rebuild against trixie | 24 |
| 2 | Repackaged unchanged (Go static, Python, Java, Ruby, data) | 20 |
| 3 | Not ours to redistribute, install instructions only | 2 |

`vigil tools info <name>` prints the tier and the reason for it, so nothing in the catalogue is a mystery six months later.

## Numbers

- 96 tools catalogued, in 10 sections
- 171 test methods across 22 test files, run by CI on every push and every pull request
- 3 `.deb` packages in a signed repository, signature checked with `gpgv` before any image is built
- 6 measured security checks, with `unknown` counted as not a pass

## Get it

The newest image is on the [releases page](https://github.com/engineerahmedmansouri-cell/vigil-os/releases). It is published split into parts, because GitHub refuses a single asset over 2 GB:

```bash
TAG=<tag>                      # any tag from the releases page, e.g. iso-20261226-1806
gh release download "$TAG" --repo engineerahmedmansouri-cell/vigil-os \
   --pattern 'part-*' --pattern 'PARTS.sha256' --pattern 'join-parts.sh'
bash join-parts.sh             # writes vigil-os-<tag>.iso and checks it against PARTS.sha256
sudo dd if=vigil-os-<tag>.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

`/dev/sdX` is the stick, not a partition. The image is hybrid: it boots from USB and from a DVD, and balenaEtcher writes it just as well. Boot the stick and the live session comes up by itself; the live user has no password.

What the image is known to do is written down with the evidence behind it: `BUILD-STATUS.md`, and the boot test that produced the screenshots in this README is [a workflow run](https://github.com/engineerahmedmansouri-cell/vigil-os/actions/workflows/boot-test.yml) whose artifacts are the serial log and the photographs.


## Build it

Needs a Linux machine, sudo, internet, and about 30 GB of space.

```bash
sudo apt install -y live-build debootstrap squashfs-tools xorriso

cd vigil-os
sudo ./build/iso/build-iso.sh
./build/iso/verify-iso.sh build/iso/images/vigil-os-0.1.0-amd64.hybrid.iso
```

The build script does the checks itself before it starts: it verifies the signature on our own repository with `gpgv`, confirms `deb.debian.org` answers for `trixie`, writes a Debian-only `sources.list`, pins our repository, installs our packages inside the image through a hook, and then runs `lb build`. It stops rather than continuing when a prerequisite is missing.

## Layout

```
base/           base distribution config; base/base.conf is the whole base in one line
brand/          name, colours and logo in one config; regenerates every derived asset
src/vigil/      panel, launcher, security checks, installer, planner, executor, CLI
build/          package build, signed apt repository, ISO build and verification
configs/        desktop, live session and lightdm configuration
tests/          unit suite, run with python3 -m unittest discover -s tests
docs/           architecture, decisions, installer, testing, the security review, and the screenshots
```

## Status

Working today: the live image boots, and the top of the screen is our own bar - the mark, four workspaces, the clock, live cpu / mem / swap / net readings and the security state - with our dock at the left edge. The boot test fails a run where the top thirty pixels are one flat colour, where the bar's own window does not say it is mapped, or where there is no desktop under it, so this is a claim a machine checks rather than a photograph to be trusted. The launcher opens from the logo and runs tools, the security panel reports real measurements, the packages build and the repository verifies, and the unit suite runs in CI.

The installer installs to a disk from its own window, reboots into the disk it wrote and reaches the sign-in gate, and that is measured on two disks in one run - one for a UEFI machine and one for a BIOS machine - where the right password starts a session for the account the installer made (`install-test` run 53094089555). The whole story is also recorded from the screen, once, with no cuts except the hour the install takes: boot, installer, reboot, sign-in, desktop, launcher, security panel, the six checks in text. Nothing in that recording is a mock-up; the file is sent on request because it is 4 MB of video, not because it is staged.

In progress: the installer on real hardware (everything above is measured on a disk image inside QEMU), the remaining catalogue tools, a network panel inside the system, and moving the base packages forward to cut open CVEs.

`docs/SECURITY-REVIEW.md` records what the six checks actually reported on an installed machine, what each finding means, and which ones are still open. It is a review, not a clearance: it lists what it did not look at.

Not measured at all: Wi-Fi. There is no wireless card here and QEMU does not emulate one, so the Wi-Fi path has never been run against real hardware. It says so here rather than showing a tick it did not earn.

`BUILD-STATUS.md` and `HANDOVER.md` are written to be read by whoever picks the project up next: what was measured, with what evidence, and what is still missing. Where a claim is not backed by a run, the file says so.

## License

GPL-3.0. The full text is in `LICENSE`.
