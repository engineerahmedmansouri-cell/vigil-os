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

The number is large and it is not a scandal: it is what "Debian stable, as
shipped today" looks like. Of those 1091:

- **196** are marked `unimportant` by Debian, which means Debian will not fix
  them (they need a configuration nobody runs, or a threat model the package does
  not have).
- **2** are `low`.
- **893** are `not yet assigned`: a CVE exists, Debian has not triaged it.
- **476** are the kernel, **83** the NVIDIA firmware blob.

Against that, 28,887 CVEs on the same packages are **resolved** in trixie and
this image carries the fixed versions, because it is built from the repository at
build time and installs the newest candidate of every package. The image ships
the newest kernel in `trixie-security`; the open kernel CVEs are the ones Debian
has not fixed in stable.

What that means: **upgrading further does not remove these.** There is no newer
kernel in trixie-security to move to, and no newer library in trixie than the one
installed. The remaining exposure is closed by Debian's stable update stream,
which the image follows automatically (`unattended-upgrades` is enabled for the
security suite), or by running something other than stable.

No CVE number in this repository was invented. Every one came from the tracker.
The `TEMP-` identifiers in issue #2 are Debian's temporary bug numbers for issues
that are not CVEs yet, and are counted separately.

## What has not been checked

- **No dynamic testing.** Nothing in the audit boots the image and attacks it: no
  exploitation attempt, no network scan, no fuzzing. It is tracker data, code
  reading, and measurements from boot tests.
- **The numbers are from 16 December 2026** and were not re-measured after the
  packages added since (`network-manager` and the tool catalogue). Treat them as
  the shape of the problem, not as a current count.
- **No third-party review.** This is the project auditing itself.

## Reporting something

Open an issue. If it is a vulnerability you would rather not put in public, say
so in the issue without the details and a private channel will be arranged.
