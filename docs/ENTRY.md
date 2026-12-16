# The entry: greeter, login, first run

Two surfaces, in this order:

1. `src/vigil/greeter.py` + `src/bin/vigil-greeter` — the gate. What you see
   before the session: the mark, four measured facts about this machine, the
   password, then the opening.
2. `src/vigil/firstrun.py` — the chooser, now two numbered steps: `01 THE
   MACHINE` (the same four facts, so the number you were shown at the gate is
   the number you are shown again) and `02 HOW MUCH` (the SIMPLE / ADVANCED
   cards that were already there).

`configs/desktop/usr/share/xgreeters/vigil-greeter.desktop` and
`configs/desktop/etc/lightdm/lightdm.conf.d/60-vigil-greeter.conf` make it the
session's greeter. Authentication is LightDM's own Greeter API
(`gir1.2-lightdm-1`); the greeter never handles the password itself.

## What the five distributions actually show

| System | What the entry looks like | Source |
|---|---|---|
| Kali 2026.1 | A white `lightdm-gtk-greeter` dialog with an avatar circle and two fields, floating on the release's wallpaper. The release note says the annual theme refresh covers "the boot menu, the installer to the login display, and a fresh set of desktop wallpapers". | https://www.kali.org/blog/kali-linux-2026-1-release/ |
| Kali install | Debian installer: "Select a language", blue, boxed KALI mark in the header. | https://www.kali.org/docs/installation/hard-disk-install/ |
| BlackArch | `lxdm`: a bare `User:` field and a huge mark over a wall of tool names. GRUB is the same wall of names behind a framed logo. | https://blackarch.org/ |
| Parrot | A small login card in the top-left corner over a node-network wallpaper. The live session puts a single "Install Parrot" icon on the desktop; the installer is Calamares with a numbered left rail (Welcome, Location, Keyboard, Partitions, Users, Summary, Install, Finish). | https://parrotsec.org/docs/installation/installation-parrot/ |
| Parrot 7.5 | Release notes; no entry screen shown. | https://parrotsec.org/blog/2026-12-05-parrot-7.5-release-notes |
| Fedora Security Lab | The lab page's only screenshot is a padlock graphic. No entry, no installer, no login is shown. | https://labs.fedoraproject.org/security/ |
| Debian 13 | Release announcement; installer is Calamares (framework, branding and Python modules). | https://www.debian.org/News/2025/20250809 , https://calamares.io/about/ |

What that adds up to: three of the five show a *static login dialog* and nothing
else. None of them show a transition from login to desktop, and none of them
tell you anything about the machine you are about to enter. The material is
thinner than it looks, which is why most of the design below is ours.

## The decisions, and where each one came from

**1. Our own greeter, not a themed `lightdm-gtk-greeter`.**
Kali's entry *is* the stock greeter with a wallpaper behind it; Parrot's is the
stock greeter moved to a corner. The theme is the whole entry in both, so there
is nothing to build on. Ours is a GTK3 window that draws its own surface and
authenticates through the same LightDM API the stock greeter uses.

**2. Four measured facts on the entry screen.**
None of the five tells you what you are logging into. `src/vigil/facts.py` reads
HOST, KERNEL, DISK (encryption, from `checks.check_disk_encryption`) and TOOLS
(catalogue count) at the moment the gate opens, and prints `UNKNOWN` with the
reason when it cannot measure. This follows the kit's own rule in
`docs/ARCHITECTURE.md`: `checks.py` is the only place that decides a state, and
an unmeasured state is `unknown`, never green. The footer says it out loud:
"read without root · the full six checks live in the security panel".

**3. The mark drawn in from the left over 1.15s.**
Parrot's wallpaper is a static node network, BlackArch's is a static wall of tool
names. The reveal is ours: the mark is clipped in from the left edge, and one
accent pixel lights at the eye when it lands.

**4. The opening is a wipe that leaves from the gate's own edge.**
Kali's greeter hands over to a wallpaper; there is no transition to copy. The
card's x is measured at the moment of login and the accent line starts there, so
the thing you were looking at is what opens the room. Eased (smoothstep) so the
pause reads as a decision and the crossing as a release, and the room fades to
black behind it after 55%. Measured from the frozen frames: line at x=1221
(25%), 615 (55%), 87 (85%) on a 1920-wide screen.

**5. First run is numbered steps with a left rail.**
Taken from Calamares, which both Parrot and Debian use: a numbered rail on the
left, one question per step, a back button. Ours has two steps instead of eight
because there are only two questions worth asking on first boot.

**6. Session and power sit on the card, not in a panel.**
`lightdm-gtk-greeter` and SDDM put the session chooser and power in a panel;
GDM puts them in a top bar. Ours sits at the foot of the card, because on this
screen the card is the only object and a panel would be a second one. The
keyboard layout stays in the top strip, where it is visible before you type.

**7. A missing command names the package that provides it.**
`configs/desktop/etc/profile.d/vigil-prompt.sh` adds a
`command_not_found_handle`: one line saying the command is not installed, one
line naming the package and the `apt install` that gets it, then the normal
exit 127. Nothing is read until a command is missing. This behaviour came from
the tool-category walkthrough the user sent, not from any booted system, and is
labelled as such.

## Disagreements, stated

- **Autologin versus the gate.** `configs/desktop-live/etc/lightdm/lightdm.conf.d/50-vigil-autologin.conf`
  logs the live image straight in, so on the stick the gate is skipped and the
  entry is carried by the boot menu plus the opening sweep of the session. The
  gate is what an *installed* system shows, and it is not a matter of deleting a
  file: autologin lives in `configs/desktop-live/`, which the installer never
  copies, so an installed system cannot have it. `60-vigil-greeter.conf` and
  `configs/README.md` both say so.
- **The playlist is not a source for entry visuals.** It has no boot, no
  installer, no login, no splash and no loading pause in it. Only its two
  behaviours were taken (the numbered tool categories already in the launcher,
  and the missing-command answer above).
- **Fedora Security Lab has no entry material at all.** The lab page shows a
  padlock. Nothing was taken from it, and nothing is claimed about it.
- **YouTube frames could not be pulled.** Every player client answered "Sign in
  to confirm you're not a bot", so the video evidence is thumbnails only. No
  frame-level claim is made anywhere above.

## Proven, and not proven

Proven: the stills from `tools/qa/capture-entry.sh` are the real GTK3
surfaces from this tree, rendered at 1920x1080 in Xvfb, from the same code path
the running greeter uses
(`--state open` calls the same `_open()` a real login calls).

Not proven: **this is not a booted image.** No ISO on this machine is the current
build, so nothing here is a claim about the release asset. The LightDM
authentication path is guarded but unexercised — `gir1.2-lightdm-1` is not
installed here, so every capture is the demo path, and the demo note says so on
the card.

## Reproduce

```sh
./tools/qa/capture-entry.sh /tmp/shots
```

Xvfb at 1920x1080, then `scrot` at each state: idle, typing, refused, three
frozen points of the opening, and both first-run steps. The greeter takes
`--demo --state idle|typing|fail|open --freeze SECS --user U --as NAME`. It is
`--as`, not `--name`: GTK's own option parser claims `--name` (it is the X11
program name) and eats it before `main()` sees `argv`.
