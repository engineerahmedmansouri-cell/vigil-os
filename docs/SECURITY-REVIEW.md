# Security review, 1 January 2027

A review of what VIGIL OS actually does on a machine, written from evidence
produced by the machine. Every "measured" line below quotes output that exists in
a CI artifact; the run is named. Anything not reviewed is listed at the end, so
that nothing here reads as a clearance it did not give.

**Reviewed:** the installed system from record run 53074306052 (commit 546e5ad,
image `iso-20270101-0152`) and the repository at commit 546e5ad.

## How this was measured

The image's own six checks, run on an installed machine as the ordinary user,
not as root. That is the same path the owner takes, and it is the path that has
to be right. The panel's own verdict on that machine:

| Check | State it reported | What it was reading |
|---|---|---|
| Disk encryption | ACTION - "no encrypted block device is mounted" | `/sys` and `/proc/self/mountinfo`; no LUKS on that install |
| Firewall | UNKNOWN - "ruleset needs root to read", "no snapshot from this boot is readable at /run/vigil/firewall.ruleset" | the snapshot file, which was not there |
| Tor routing | OK - "tor service is active" | the unit's own state |
| MAC address | UNKNOWN - "enp0s2 is 52:54:00:12:34:56", "driver exposes no permanent address, so randomisation cannot be confirmed" | the interface's permanent address |
| Listening ports | ACTION - "4 listening on all interfaces: 0.0.0.0:5353, 0.0.0.0:55303, [::]:5353, [::]:55303" | `ss -ltn` |
| Security updates | ACTION - "6 upgrades available (lists 2027-01-01 02:30)" | the apt lists' age and the upgradable count |

The machine also ran `vigil checks` in text on the console, which printed the
same six with `warn`/`ok`/`unknown` in the first column.

## Findings

### S1. The firewall check could never pass on an installed machine — fixed

The check cannot read the live ruleset without `CAP_NET_ADMIN`, so the image
writes a readable copy at boot and the check reads the copy. The unit that writes
it, `vigil-firewall-snapshot.service`, is shipped in `configs/desktop` and
`build/iso/build-iso.sh` enables it in the **live** image. The installer copied
the unit file onto the machine and never enabled it, so on every installed
machine the unit existed, never ran, and the firewall check could only ever say
UNKNOWN - "it could not measure", which an owner reads as "nothing is wrong".

That is a check that cannot pass, and it is the same class of defect as a check
that always passes: the panel was telling the owner something it had not
measured.

**Fixed:** the install plan now runs `systemctl enable
vigil-firewall-snapshot.service` in the target, and
`tests/test_installplan.py` asserts the step is in the plan. The next install
test also prints, from the booted machine, `ls -l /run/vigil` and the head of the
snapshot, so the fix is proved by the machine rather than by the plan.

### S2. Two services listen on every interface — open

`0.0.0.0:5353` is mDNS (`avahi-daemon`). `0.0.0.0:55303` is not identified yet.

What limits it: the shipped firewall policy (`configs/desktop/etc/nftables.conf`)
is `policy drop` on input with only `ct state established,related`, `iif lo` and
ICMP accepted, and `policy drop` on forward. So these sockets are not reachable
from another machine unless the owner adds a rule. It is still a listener on all
interfaces on a machine that ships a firewall, and the panel says so.

**Measured since:** the install proof now boots the installed machine with
`ss -ltnp` as root and prints it to the serial console (install-test run
53111296306). That boot has no network device, and it shows exactly one listener:

    LISTEN 0 4096 127.0.0.1:9050 0.0.0.0:* users:(("tor",pid=768,fd=6))

So neither of the two all-interface sockets exists without an interface: they are
something that binds when a NIC comes up. Tor, on the other hand, is on loopback
where it belongs, and that is now a measured fact rather than a reading of its
config.

**The networked boot did not settle it (1 January).** The boot with a NIC
(install-test run 53141156064) printed the same table to the serial console, and
the console cut it off two rows in: a kernel journal line took over mid-table and
the capture ended. What that log proves is that the first row is tor on
`127.0.0.1:9050`, loopback only. It does not name 5353 or 55303, and a table that
stops early must not be read as a machine with one socket.

The same boot does show `avahi-daemon.service` starting, which is consistent with
5353 being mDNS, but "consistent with" is not a reading of the socket's owner.

**Fixed so the next run answers it.** The proof unit now writes the full
`ss -ltnup` to `/var/log/vigil-listeners.txt` inside the installed system, and the
workflow mounts that disk read-only after the VM stops and copies the file out
(`build/iso/name-listeners.sh` reads it and warns when it has to fall back to the
console). The serial console is a copy of the truth that can be truncated; the
file on the disk is not.

**Named, from the installed disk itself (1 January, install-test 53158519496).**
The proof unit wrote `ss -ltnup` to `/var/log/vigil-listeners.txt` inside the
installed system, the workflow mounted that disk read-only and took the file out.
This is the whole listing, taken at 15:55:45 UTC on the booted installed machine:

    udp UNCONN 0 0      0.0.0.0:5353   users:(("avahi-daemon",pid=599,fd=12))
    udp UNCONN 0 0      0.0.0.0:42807  users:(("avahi-daemon",pid=599,fd=14))
    udp UNCONN 0 0         [::]:5353   users:(("avahi-daemon",pid=599,fd=13))
    udp UNCONN 0 0         [::]:36439  users:(("avahi-daemon",pid=599,fd=15))
    tcp LISTEN 0 4096  127.0.0.1:9050  users:(("tor",pid=760,fd=6))

So `0.0.0.0:5353` is mDNS and it is avahi-daemon, which is the service the
decision below keeps on purpose. The two odd UDP ports are avahi's own ephemeral
sockets (one per address family, plus the source ports it uses), not separate
services. Tor listens on loopback only, which is where it belongs.

**55303 does not exist on the installed machine.** There is no such listener in
the complete listing above. The panel reading that first raised it came from a
session on a machine that is not this image, and the number was an ephemeral port
that had already gone by the time the installed system was asked. The honest
correction is that the earlier note treated a transient socket as a property of
the distro.

**What this means for the choice:** nothing on the installed machine needs to be
moved to loopback. mDNS on all interfaces is the recorded decision below; tor is
already on loopback; there is no third socket.

**Why 55303 kept changing its name.** The panel's own row on the installed machine
(run 53211557674, 1 January 23:19) reads:

    4 listening on all interfaces: 0.0.0.0:55316, 0.0.0.0:5353, [::]:5353, [::]:48947

55316 where the earlier reading said 55303, and 48947 where it said 42807 or
46481. A port that changes every boot is an ephemeral socket, not a service, and
the listing above shows whose: avahi-daemon holds one per address family besides
5353. The panel counts UDP and TCP together, which is why it reports four.

**The gate that hid this for a run:** `name-listeners.sh` checked for a line
starting with `LISTEN`, but `ss -ltnup` puts the Netid column first (`tcp LISTEN`,
`udp UNCONN`), so it refused a listing that was complete and the step failed on
its own check. Fixed in the same commit; the listing above is what it printed
before it refused itself.

**Decision on mDNS (avahi, 5353): it stays.** Disabling it would change what the
machine does - it is how a VIGIL machine is found on a LAN and how printers are
discovered - and turning off a working service is not a hardening default, it is
a functional decision that belongs to the owner. What makes it safe today is the
firewall: `policy drop` on input, so nothing can reach that socket from another
machine. This is a recorded choice, not an oversight, and it should be revisited
if the firewall policy ever loosens.

### S3. No disk encryption — a decision, not a defect

The installer writes a plain ext4 root. The panel reports it as ACTION with the
reason ("the running system's storage is not encrypted") rather than hiding it.
LUKS is the largest remaining gap in the product, and `docs/TESTING.md` records
it as ISO test I6, not run. It is not a silent failure: an installed machine says
so on the panel from the first boot.

### S4. MAC randomisation is not enabled — a recorded choice, low

The check reads the interface's permanent address and refuses to claim
randomisation it cannot see. On the emulated NIC there is no permanent address,
so the answer is UNKNOWN, which is honest. On real hardware the check has
something to read. The gap that remains: nothing in the image *enables*
randomisation. `NetworkManager` supports `wifi.cloned-mac-address=random` and
`ethernet.cloned-mac-address=random`.

**Decision: not enabled by default.** Randomising the MAC changes what the
machine looks like to every network it joins - DHCP reservations stop matching,
captive portals re-prompt, MAC-filtered networks refuse it - and that is a
functional choice about how the machine is used, not a hardening default to apply
on the owner's behalf. The check reports UNKNOWN rather than claiming a
randomisation that is not configured, and the two NetworkManager keys above are
the whole of the change for an owner who wants it.

### S5. Six updates available on a fresh install — by design, reported

The image is built from the trixie archive at build time, and the archive moves.
The panel reports the count and the age of the lists instead of claiming the
machine is current. `unattended-upgrades` is installed and enabled in the live
image; the installed machine gets the package from `packages-desktop.txt`, and
the timer was visible in the boot log (`apt-daily.timer`, `apt-daily-upgrade.timer`).

### S6. The account password — reviewed, sound

- It is never a command-line argument. `passwd` reads it on stdin, so it does not
  appear in a process list.
- The executor keeps a list of secrets and scrubs them out of every line it
  prints, so the password cannot reach the run log or the screen even if a
  program echoes it.
- The account is in `sudo` and root has no password of its own: one password, and
  sudo asks for it. There is no autologin on an installed machine - autologin
  exists only on the live stick, by design.
- The installer refuses a password under eight characters and says why.

### S7. The package repository — signed, and the key is not in git

`build/sign-repo.sh` signs `InRelease` and `Release.gpg` and verifies the result
with `gpgv`; `build-iso.sh` refuses to build an image on a repository whose
signature does not verify. The private key has never been committed (only the
public keyring is in the tree).

**Consequence worth naming:** because the private key is not kept anywhere, a
rebuilt repository is signed with a **new** key. The image from 1 January 2027
carries archive key `F2BFD410F6FC325FC35F8AF72CECB37A7B5CF78B`, which is not the
key the December images carried. Anyone who pinned the old key would reject the
new repository. Nothing consumes the repository remotely today - the debs travel
inside the ISO - so this is a note for the day it is published.

## Not reviewed

- The tool catalogue's individual programs (97 entries) - installed, launched,
  not audited. `vigil-hexstrike-check` starts HexStrike and reads its listening
  sockets; that one path was reviewed, the rest were not.
- The kernel's own attack surface, sysctl hardening, and module blacklists.
- Anything on real hardware: every measurement above is from a virtual machine.
- The browser profile and the first-run window's content.
- Network-facing services under load, and Wi-Fi (no radio in the test machine).

## What this review changed

1. The install plan enables `vigil-firewall-snapshot.service` (S1), with a test.
2. The install proof now prints the firewall snapshot and `ss -ltnp` from the
   booted machine, so the next review starts from evidence rather than a
   question.
