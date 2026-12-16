# VIGIL OS: security review

Date: 16 December 2026
Commit reviewed: 9acfeb5, with fixes to 44e6934 (`main`, engineerahmedmansouri-cell/vigil-os)

## ملخص بالعربي

اتعملت مراجعة كود لكل الملفات اللي بنشحنها، وفحص لكل باكدج في الصورة ضد متتبع
الأمان بتاع دبيان نفسه لـ trixie. اللي اتلاقى مكتوب هنا بالتفصيل، وكمان اللي
مااتفحصش. مافيش في الملف ده كلمة إن النظام آمن أو إن مافيش فيه ثغرات، لأن ده
كلام ماينفعش يتقال: اللي مكتوب هو إيه اللي اتشاف، وإيه اللي اتصلح، وإيه اللي
إحنا شايفينه مقبول، وإيه اللي لسه محدش بص فيه.

## What this document is

This is a record of a review that was actually performed on a specific commit. It
does not claim the image is free of flaws, and it does not claim any part of it
has been proven safe. It states what was examined, what was found, what was
changed, what was deliberately left, and what nobody has looked at yet.

## Scope

Reviewed at commit 9acfeb5:

- Every Python file the image ships or the kit builds with: `src/vigil/checks.py`,
  `cli.py`, `firstrun.py`, `launcher.py`, `panel.py`, `pkg.py`, `toolctl.py`,
  `ui.py`, `src/bin/vigil-firstrun`, plus the build-time renderers under `brand/`,
  `base/` and `configs/desktop/`.
- Every shell script that ships: `src/bin/vigil-run`,
  `configs/desktop/usr/local/bin/vigil-sysread`. Every shell script in the kit:
  `build/*.sh`, `build/iso/*.sh`, `build/iso/minimal/*.sh`, `scripts/extras/*.sh`,
  `scripts/publish-to-github.sh`, `brand/set-name.sh`.
- Every package the image installs: the 42 entries in
  `build/iso/minimal/packages-minimal.txt` plus the three VIGIL packages and
  their declared dependencies, checked against Debian's own security tracker
  data for trixie.

Tools used: ShellCheck 0.10.0 (downloaded, version recorded below), Python's own
`ast`/manual reading, Debian security tracker JSON
(`https://security-tracker.debian.org/tracker/data/json`, fetched 16 Dec 2026),
and the trixie `Packages` indexes from `deb.debian.org` to map binary package
names to their source packages instead of guessing that mapping.

## Code review: what was found

Ordered by what would actually matter on a machine someone uses.

### 1. The panel has no privileged path at all

`src/vigil/panel.py` runs every check as the logged-in user. Where a check needs
root it returns `unknown` with the reason and shows a `sudo` command for the
person to run themselves (`FIXES` in `panel.py`). Nothing in the panel elevates,
and there is no `pkexec`, `sudo` or D-Bus call anywhere in `src/`.

Consequence, stated plainly: the designed privileged helper does not exist in
this build, so there is no privileged surface here to review. When the helper is
built it needs its own review, and the rule already decided for it (unprivileged
panel, one D-Bus-activated helper, the helper takes a catalogue tool id and never
a package name or a command) is not yet implemented and not yet tested.

### 2. Command execution paths

- `src/vigil/pkg.py:59` and `:109`: apt is invoked with an argv list, never a
  shell. The package argument reaches apt as a single argument, so shell
  metacharacters in a name do nothing. `pkg.py:21` does use
  `sh -c "command -v apt-get"`, but the string is a module constant with no
  user input in it. Left as is; it would become an injection point the day that
  constant stops being constant.
- `src/vigil/cli.py:191`: a catalogue tool's command is split on whitespace and
  the user's extra arguments are appended as separate argv elements. No shell.
  The command string comes from `src/vigil/data/tools.json`, which ships inside
  the package and is not writable by the user.
- `src/vigil/toolctl.py:56`: `apt-get install -y` with the package name from
  `tools.json`, argv list, and it refuses to run unless the caller is root.
- `src/vigil/launcher.py:378`: before anything is started, the command must match
  `^[A-Za-z0-9._+-]+$`, then it is resolved with `shutil.which`. A setuid binary
  is only run after a dialog says so. The dialog is a prompt, not a policy: it
  informs, it does not prevent.

### 3. Argument injection through a package name (fixed at 44e6934)

`vigil pkg install <name>` passed `<name>` straight to apt, so a name starting
with `-` was read as an apt option, for example `vigil pkg install
--allow-unauthenticated`. Fixed at commit `44e6934`: `pkg.plan_cmd` and
`pkg.apply_cmd` place `--` before the package argument, so such a name is passed
through literally and apt simply does not find it. Four cases in
`tests/test_pkg.py` pin it, including `-y`, `--force-yes` and a bare `--`.

### 3a. The panel could report a clean machine it had not measured (fixed at 44e6934)

`panel.py` decided its summary line inline, and anything that was not `warn` or
`fail` fell through to a green `NO ACTION NEEDED`. A run of three measured checks
and three unmeasured ones therefore read as clean. Fixed at `44e6934`: the
decision moved to `src/vigil/summary.py`, a mixed run reports `PARTIALLY
MEASURED` in grey, and green is reserved for a run where every check measured
and none warned. `tests/test_summary.py` pins it with six cases, including one ok
plus one unknown.

### 4. File writes and temporary files

- `src/vigil/ui.py:84`: the view-mode file is written to a fixed name
  (`view.json.tmp`) in the user's own `~/.config/vigil`, then `os.replace`d. The
  window for a symlink attack exists only for someone who can already write that
  directory, which means they already have the account. Accepted, with the reason
  recorded rather than assumed.
- `src/bin/vigil-firstrun`: puts the directory above the script first on
  `sys.path`. Installed, that is `/usr/local/bin/..`, owned by root. A copy run
  from a user-writable directory would import modules from there; that is a
  property of running an unpacked copy, and the installed path is what ships.

### 5. Reading the machine

- `src/vigil/checks.py:120` and `:125` build a path from an interface name
  (`/sys/class/net/<iface>/address`). The name comes from `ip route` or from
  `/sys/class/net` itself, and the kernel does not allow `/` in an interface
  name, so the path cannot be walked out of. Accepted.
- `checks.py:15` runs commands with argv lists, a timeout, and returns `unknown`
  with the reason on any failure. It does not swallow a failure into an "ok".

### 6. Shell scripts

ShellCheck 0.10.0 over all of them. The shipped scripts are clean:

- `src/bin/vigil-run`: no findings. It refuses anything that is not a plain
  binary name, quotes `"$cmd"`, and checks the command exists before running it.
- `configs/desktop/usr/local/bin/vigil-sysread`: no findings. It reads `/proc`
  and does integer arithmetic; no external input reaches it.
- `src/bin/vigil-firstrun` is Python, not shell; ShellCheck's complaints about it
  are because it was pointed at a file with no shebang-level shell.

Findings in kit-only scripts (not installed in the image):

- `build/iso/minimal/build-minimal.sh:74` and `:87`: unquoted `$PKGS` and `$DEBS`.
  Word splitting is intended there (a package list becomes several arguments),
  and the values are built from the kit's own files, not from anything external.
  Recorded, not changed.
- `build/iso/verify-iso.sh`: seven `A && B || C` notes. They are deliberate
  one-line checks whose failure mode is printing a "no" line; none of them can
  silently pass.
- `brand/set-name.sh:5`: unused variable.
- `scripts/extras/install-ollama.sh:10-13`: downloads a vendor installer over
  HTTPS, prints its SHA-256, then runs it as root after a prompt. Printing a hash
  is not verifying one: there is no pinned value to compare against. This is
  remote code from outside Debian and outside our signature, by design, opt-in,
  and it says so on screen before it runs. Recorded as accepted risk with that
  reason; the improvement is a pinned hash, which needs a vendor release to pin.
- `scripts/extras/enable-nonfree.sh:10-11`: `$1` is interpolated into a `sed`
  pattern without validation. It requires root to run and its only effect is
  editing the apt sources line with a backup taken first. Recorded.

### 7. Build and release path

- The VIGIL apt key is installed as `/etc/apt/keyrings/vigil-archive.gpg` and the
  repository line pins it with `signed-by=`
  (`build/iso/build-iso.sh:102`, `:113`). It is not dropped into
  `trusted.gpg.d`, so the key signs for that repository only.
- The build workflow runs with `permissions: contents: write`, which it needs to
  attach the ISO to a release, and nothing else. It uses the job's own
  `GITHUB_TOKEN`; no long-lived credential is stored in the repository.
- The ISO is verified against the signed `InRelease` with `gpgv` before use
  (`build/iso/build-iso.sh:48`).

## Packages: what Debian's own tracker says for trixie

Every package the image installs, resolved to its source package using the trixie
`Packages` index, then looked up in the tracker's data. "CVEs open" means the
tracker records the issue as still open for trixie on 16 Dec 2026; "resolved"
means fixed in the version trixie ships.

| package | source | trixie version | CVEs resolved | CVEs open |
|---|---|---|---|---|
| apt-listbugs | apt-listbugs | 0.1.47 | 1 | 0 |
| apt-listchanges | apt-listchanges | 4.8 | 1 | 0 |
| apt-utils | apt | 3.0.4 | 22 | 1 |
| ca-certificates | ca-certificates | 20250419+deb13u1 | 0 | 0 |
| console-setup | console-setup | 1.242~deb13u1 | 0 | 0 |
| curl | curl | 8.14.1-2+deb13u7 | 208 | 52 |
| firefox-esr | firefox-esr | 153.5.1esr-1~deb13u1 | 1791 | 2 |
| firmware-iwlwifi | firmware-nonfree | 20250410-2 | 36 | 6 |
| firmware-linux-free | firmware-free | 20241210-2 | 0 | 0 |
| fonts-inter | fonts-inter | 4.1+ds-1 | 0 | 0 |
| fonts-jetbrains-mono | fonts-jetbrains-mono | 2.304+ds-5 | 0 | 0 |
| gir1.2-gtk-3.0 | gtk+3.0 | 3.24.49-3 | 3 | 0 |
| gnupg | gnupg2 | 2.4.7-21+deb13u1 | 30 | 5 |
| gpgv | gnupg2 | 2.4.7-21+deb13u1+b5 | 30 | 5 |
| greybird-gtk-theme | greybird-gtk-theme | 3.23.3-1 | 0 | 0 |
| gvfs | gvfs | 1.57.2-2+deb13u1 | 7 | 5 |
| initramfs-tools | initramfs-tools | 0.148.4 | 1 | 1 |
| less | less | 668-1 | 6 | 1 |
| lightdm | lightdm | 1.32.0-6+b2 | 11 | 0 |
| lightdm-gtk-greeter | lightdm-gtk-greeter | 2.0.9-1 | 1 | 0 |
| linux-image-amd64 | linux-signed-amd64 | 6.12.117-1 | 0 | 0 |
| lm-sensors | lm-sensors | 1:3.6.2-2 | 1 | 0 |
| locales | glibc | 2.41-12+deb13u5 | 183 | 11 |
| nano | nano | 8.4-1+deb13u1 | 5 | 1 |
| papirus-icon-theme | papirus-icon-theme | 20250501-1 | 0 | 0 |
| python3 | python3-defaults | 3.13.5-1 | 0 | 0 |
| python3-gi | pygobject | 3.50.0-4+b1 | 0 | 0 |
| sudo | sudo | 1.9.16p2-3+deb13u5 | 52 | 4 |
| thunar | thunar | 4.20.2-1+deb13u1 | 2 | 2 |
| thunar-volman | thunar-volman | 4.20.0-1 | 0 | 0 |
| tzdata | tzdata | 2026f-0+deb13u1 | 0 | 0 |
| xfce4 | xfce4 | 4.20.1 | 0 | 0 |
| xfce4-panel | xfce4-panel | 4.20.4-1 | 1 | 0 |
| xfce4-sensors-plugin | xfce4-sensors-plugin | 1.4.4-1+b1 | 0 | 0 |
| xfce4-session | xfce4-session | 4.20.2-2 | 0 | 0 |
| xfce4-systemload-plugin | xfce4-systemload-plugin | 1.3.2-2+b3 | 0 | 0 |
| xfce4-terminal | xfce4-terminal | 1.1.4-1 | 1 | 0 |
| xfdesktop4 | xfdesktop4 | 4.20.1-1 | 0 | 0 |
| xfwm4 | xfwm4 | 4.20.0-1 | 0 | 0 |
| xorg | xorg | 1:7.7+24+deb13u1 | 4 | 0 |
| xserver-xorg-input-libinput | xserver-xorg-input-libinput | 1.5.0-1 | 0 | 0 |
| xserver-xorg-video-intel | xserver-xorg-video-intel | 2:2.99.917+git20210115-1 | 1 | 0 |

Reading the table honestly:

- 96 open entries across 12 source packages. None of them is recorded by the
  tracker as `vulnerable` for trixie at this moment; they are recorded as `open`,
  which in the tracker's own vocabulary means not fixed in that release.
- Almost all of the open entries carry the tracker's urgency `not yet assigned`.
  That means Debian has not finished triaging them for trixie. It does not mean
  they do not apply, and it does not mean they do.
- The largest counts sit in `curl` (52), `glibc` via `locales` (11), `gvfs` (5),
  `gnupg2` via `gnupg`/`gpgv` (5 each), `sudo` (4) and `firmware-nonfree` (6).
  The `gvfs` and `firmware-nonfree` entries are in code paths this image does not
  put in front of the user by default (SFTP/AFP/MTP backends, Intel NPU
  firmware), which is a statement about exposure, not about the flaw.
- Three packages could not be resolved because they are ours: `vigil-brand`,
  `vigil-panel`, `vigil-toolctl`. They are not in Debian and are covered by the
  code review above, not by a CVE feed.
- `python3-apt`, `python3-dbus`, `polkitd`, `nftables`, `apparmor`, `udisks2`,
  `systemd-container`, `podman`, `qemu-system-x86`, `libvirt-daemon-system`,
  `bubblewrap`, `pkexec` and `python3-pytest` are **not** installed by this image
  today. They were checked for presence in trixie but not reviewed as shipped
  packages, because they are not shipped. They enter this document the day they
  enter a control file.

## Not reviewed at all

Written down because an honest gap list is worth more than a clean one:

- The catalogue's 96 tools (`src/vigil/data/tools.json`). They are offered for
  the person to install; the image does not install them, and none of them has
  been reviewed here.
- The running system. No image built from this tree has been booted, so nothing
  in this document describes behaviour observed on a booted VIGIL system. Every
  finding is from reading code and data.
- The kernel beyond Debian's packaging, the firmware blobs themselves, and
  microcode.
- live-build, debootstrap and the ISO assembly steps beyond reading the scripts.
- The desktop's behaviour on XFCE 4.20 / GTK 3.24.49 (what trixie ships). The
  visual work was captured on 4.16; that is a correctness gap, not a security
  one, and it is recorded in `HANDOVER.md` as well.
- No fuzzing, no static analysis beyond ShellCheck and reading, no dynamic
  testing, no privilege-escalation testing on a live system.
- The GitHub account, the runner and the release pipeline's own configuration
  beyond what is described above.

## How to repeat this

```
curl -sS -o tracker.json https://security-tracker.debian.org/tracker/data/json
curl -sS -o Packages.xz http://deb.debian.org/debian/dists/trixie/main/binary-amd64/Packages.xz
python3 /tmp/pkgsec.py          # maps binary -> source, then tracker status per package
shellcheck -f gcc src/bin/vigil-run configs/desktop/usr/local/bin/vigil-sysread
```

ShellCheck 0.10.0, from
`https://github.com/koalaman/shellcheck/releases/download/v0.10.0/shellcheck-v0.10.0.linux.x86_64.tar.xz`.
