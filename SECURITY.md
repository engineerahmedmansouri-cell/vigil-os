# Security

VIGIL OS is a Debian trixie system with a security surface on top. This page says
what was measured, what was found, what has changed since, and what has not been
checked at all. It is deliberately short on reassurance.

## The audit

A full audit was run on 16 December 2026 against image `1223`: every package in
the image's own `dpkg` list (598 of them, 366 source packages) compared with the
Debian security tracker's data for trixie, plus a read of the code and
configuration this project ships. The full report is issue #2 in this repository
(`Security audit, revised — known CVEs and system surface`); #1 is superseded by
it, because #1's package list was a reconstruction and #2's is the image's own.

What it found, in the order a user would meet it:

| Finding | State |
|---|---|
| The live stick booted into a session with no password, and `live-config` wrote `user ALL=(ALL) NOPASSWD: ALL` on every boot | **Fixed.** Two live-config components now set the live user's password and strip NOPASSWD; the build fails if `/etc/sudoers*` carries NOPASSWD; the credentials are printed on tty2 and in `/etc/vigil/live-credentials.txt`. |
| An installed system had no gate: nothing asked for a credential before a session | **Fixed.** The installer sets the account password and the greeter asks for it. Install test 61 proved the gate refuses 16 characters and starts a session at 15. |
| No firewall rules were shipped, so the panel's firewall check could never pass | **Fixed.** `nftables.conf` is installed and enabled; a boot-time snapshot is written for the panel to read without `CAP_NET_ADMIN`. |
| 1091 open CVEs in trixie touching 99 of the image's source packages | **Not fixed, and not fixable here.** See below. |
| Six small code-level issues in the panel, launcher and tool logic | Fixed or documented one by one in issue #2. |

## The CVEs, honestly

Two measurements of the same thing, six days apart. The audit's, on 16 December
against image 1223 (598 packages), and today's against image `iso-20261222-1509`
(658 packages), re-derived with `tools/qa/cve-report.py` from Debian's own Sources
index and the security tracker:

| | 16 December | today |
|---|---|---|
| packages in the image | 598 | 658 |
| source packages mapped | 366 | 410 (56 unmapped) |
| **open CVEs in trixie** | **1,091** | **1,649** |
| of which `unimportant` | 196 | 236 |
| of which `low` | 2 | 2 |
| of which not yet triaged | 893 | 1,411 |
| kernel | 476 | 838 |
| **resolved CVEs on the same sources** | **28,887** | **30,882** |

The open number went up and the build did not get worse. Debian's tracker listed
558 more CVEs in those six days, almost all of them kernel, and 1,995 more CVEs on
our sources are marked resolved than at the audit. The image installs the newest
candidate of every package at build time, so every fix Debian has published is in
it; what remains open is what Debian has not fixed in stable.

The largest remaining, by source package: linux 838, nvidia-graphics-drivers 91,
ffmpeg 78, curl 52, busybox 42, cups 42, mistune 30, openssh 30, python3.13 27,
bluez 22, nmap 21, xorg-server 20, libxml2 19, grub2 18, ettercap 14, tiff 14,
expat 13. Every one of the 1,649 is listed, by package and CVE id, in
`docs/remaining-cves.csv`.

To re-derive it:

```sh
dpkg-query -W -f='${Package}\n' > /tmp/pkgs.txt     # on a running VIGIL
tools/qa/cve-report.py --packages /tmp/pkgs.txt --csv /tmp/remaining.csv
```

The script fetches Debian's Sources index and the tracker itself, so the number is
whatever is true the day it runs. It reports its own limits: binary packages that
do not appear in the Sources index are counted as unmapped and contribute nothing
(true for firmware blobs and our own tools, wrong for anything the index lists
under another name), and the kernel and NVIDIA firmware are mapped by hand because
their binary names differ from their source names.

No CVE number in this repository was invented. Every one came from the tracker.
The `TEMP-` identifiers in issue #2 are Debian's temporary bug numbers for issues
that are not CVEs yet, and are counted separately.

## What has not been checked

- **No dynamic testing.** Nothing in the audit boots the image and attacks it: no
  exploitation attempt, no network scan, no fuzzing. It is tracker data, code
  reading, and measurements from boot tests.
- **The numbers move without us.** They are Debian's tracker, not our build: a
  package we did not touch can gain CVEs overnight. The date above is the date of
  the measurement, and the script is in the tree so it can be repeated.
- **No third-party review.** This is the project auditing itself.

## Reporting something

Open an issue. If it is a vulnerability you would rather not put in public, say
so in the issue without the details and a private channel will be arranged.
