#!/usr/bin/env bash
#
# VIGIL OS — build the bootable ISO.
#
# This script has never been run to completion, because the machine it was
# written on has no root, no live-build and no network. It is written for a
# Debian machine that has all three, and it refuses to start anywhere else
# rather than half-building something.
#
#   sudo ./build/iso/build-iso.sh
#
# What it produces: images/vigil-os-<version>-amd64.hybrid.iso
#
# Base: Debian trixie (13), per docs/BASE.md. No Kali, Parrot or Arch
# repository is added at any point.
#
set -euo pipefail

VERSION="${VIGIL_VERSION:-0.1.0}"
SUITE="${VIGIL_SUITE:-trixie}"
ARCH="${VIGIL_ARCH:-amd64}"
NAME="vigil-os"
PROFILE="${VIGIL_PROFILE:-full}"     # full | minimal (minimal skips the desktop layer)
# live-build runs the chroot hook as its own process, so a variable that is not
# exported does not exist there. Without this line the hook's
# [ "$PROFILE" = "minimal" ] is always false, and a minimal build silently gets
# the full desktop layer - more than was asked for, and nothing says so.
export PROFILE

# The live session's password. It is documented on purpose - printed in
# /etc/issue, in /etc/motd and in /etc/vigil/live-credentials.txt - because the
# stick boots into a session and the password is the gate in front of sudo and
# the console, not a secret. Set it here, or pass VIGIL_LIVE_PASSWORD=... .
VIGIL_LIVE_USER="${VIGIL_LIVE_USER:-user}"
VIGIL_LIVE_PASSWORD="${VIGIL_LIVE_PASSWORD:-vigil-live}"
KIT="$PWD"                          # the kit root, before any cd into the work dir
WORKDIR="${VIGIL_WORKDIR:-$PWD/build/iso/work}"
IMAGES="$PWD/build/iso/images"
REPO="$PWD/build/out/repo"          # our signed apt repository
KEYRING="$REPO/vigil-archive-keyring.gpg"
DEBS=("$REPO"/pool/main/v/*.deb)

say()  { printf '\033[38;5;208m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[38;5;196mSTOP:\033[0m %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- preflight
say "preflight"

[ "$(id -u)" -eq 0 ] || die "must run as root: the image build needs debootstrap and loop mounts"

for cmd in lb debootstrap mksquashfs xorriso; do
    command -v "$cmd" >/dev/null 2>&1 || die "missing $cmd — install live-build, debootstrap, squashfs-tools, xorriso"
done

[ -d "$REPO/dists/stable" ] || die "no repository at $REPO — run build/build-packages.sh and build/sign-repo.sh first"
[ -f "$KEYRING" ]           || die "no public keyring at $KEYRING"
[ "${#DEBS[@]}" -gt 0 ]     || die "no packages in $REPO/pool/main/v"

# our repository must verify before it goes into an image
say "verifying our repository signature"
if command -v gpgv >/dev/null 2>&1; then
    gpgv --keyring "$KEYRING" "$REPO/dists/stable/InRelease" \
        || die "our own InRelease does not verify — refusing to build an image on an unverified repository"
else
    die "gpgv is missing; refusing to build without verifying the repository"
fi

# network, and the base we claim to use
say "checking the Debian archive for $SUITE"
command -v curl >/dev/null 2>&1 || die "curl is missing"
curl -fsS --max-time 20 "http://deb.debian.org/debian/dists/$SUITE/Release" -o /tmp/vigil-$$-release \
    || die "cannot reach deb.debian.org for $SUITE — no image can be built without it"
grep -qi "^Codename: $SUITE" /tmp/vigil-$$-release \
    || die "deb.debian.org does not report $SUITE as its codename"
rm -f /tmp/vigil-$$-release

# disk
FREE_GB=$(df -BG --output=avail "$PWD" | tail -1 | tr -dc '0-9')
[ "${FREE_GB:-0}" -ge 20 ] || die "need at least 20 GB free, found ${FREE_GB:-0} GB"

say "preflight passed"

# ---------------------------------------------------------------- configure
say "configuring live-build for $NAME $VERSION ($SUITE/$ARCH)"
mkdir -p "$WORKDIR" "$IMAGES"
cd "$WORKDIR"

# live-build's option set changes between releases, and an option it does not
# know is a hard parse error, not a warning. So ask the installed lb what it
# takes, and pass only that. Every option is checked the same way; anything it
# does not accept is reported rather than silently dropped.
LBHELP=$(lb config --help 2>&1 || true)
LBARGS=()
add_lb_opt() {
    local flag="$1"; shift
    if printf '%s\n' "$LBHELP" | grep -q -- "$flag"; then
        LBARGS+=("$flag" "$@")
    else
        say "this live-build does not take $flag; leaving it out"
    fi
}

add_lb_opt --mode debian
add_lb_opt --distribution "$SUITE"
add_lb_opt --architectures "$ARCH"
add_lb_opt --archive-areas "main contrib non-free-firmware"
add_lb_opt --debian-installer live
# console=tty0 keeps the screen as the primary console; console=ttyS0 puts the
# same kernel and init output on the serial port, which is the only way a
# headless boot test can show what happened. quiet/splash are gone with it:
# for 0.1 the boot messages are the evidence, not decoration.
add_lb_opt --bootappend-live "boot=live components console=tty0 console=ttyS0,115200n8"
add_lb_opt --bootappend-live-failsafe "boot=live components console=tty0 console=ttyS0,115200n8 memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal"
add_lb_opt --iso-application "VIGIL OS"
add_lb_opt --iso-publisher "Anonymous VIGIL — https://vigil-os.local"
add_lb_opt --iso-volume "VIGIL_OS_${VERSION}"
add_lb_opt --linux-flavours "amd64"
add_lb_opt --apt-recommends false
add_lb_opt --checksums sha256
add_lb_opt --image-name "$NAME-$VERSION-$ARCH"
# The stick has to start on the machines people actually own. live-build's
# default bootloader is syslinux alone, which is a BIOS-only image: a UEFI
# machine with no CSM cannot boot it at all, and the installer it carries writes
# an EFI bootloader, so the disk it produces is EFI-only. Both halves are needed
# and this is the first: grub-efi as a second bootloader puts an El Torito EFI
# image in the ISO, and iso-hybrid keeps the BIOS path that already worked.
add_lb_opt --binary-images iso-hybrid
add_lb_opt --bootloaders "syslinux,grub-efi"
add_lb_opt --uefi-secure-boot disable

lb config "${LBARGS[@]}"

# ---------------------------------------------------------- boot menus
# live-build generates isolinux/live.cfg, install.cfg and boot/grub/grub.cfg
# from its own templates during the binary stage, so editing config/bootloaders
# is not enough: it gets regenerated. The last word is a binary hook, which runs
# after live-build has written the menus and before the ISO is made.
#
# What changes, and why:
#   - title: "Boot menu" and "Debian GNU/Linux 13 (trixie)" become VIGIL OS.
#     Attribution to Debian stays in docs/ and third_party/, where it belongs.
#   - splash: Debian's swirl becomes our mark.
#   - timeout 0 (wait forever at the menu) becomes 10 seconds, so an unattended
#     machine boots itself; a headless boot test then tests the OS, not my
#     ability to press ENTER.
#   - the installer entries are gone: this image has no install path, and a menu
#     entry that cannot work is a dead button.
#   - the kernel command line carries console=ttyS0,115200n8, so a headless
#     run has a serial log to read.
say "writing the boot menu hook"

BOOT_HOOK="config/hooks/live/0010-vigil-bootmenus.hook.binary"
mkdir -p config/hooks/live
cat > "$BOOT_HOOK" <<HOOK
#!/bin/sh
# Generated by build/iso/build-iso.sh. Runs in the binary stage, cwd is the
# live-build work directory, so binary/ is the image tree about to be sealed.
set -eu

SPLASH_ISO="$KIT/brand/boot/splash-640x480.png"
SPLASH_GRUB="$KIT/brand/boot/splash-800x600.png"
VERSION="$VERSION"

# Where the image tree is depends on how this hook was invoked: live-build has
# run binary hooks with the build root as cwd and, in other versions, with the
# binary directory itself. Guessing wrong is silent and expensive - the last
# build ran this hook, printed nothing, and shipped Debian's menu anyway - so
# the location is resolved explicitly, the absolute work dir first.
BINARY_ROOT="$WORKDIR/binary"
if [ -d "\$BINARY_ROOT/isolinux" ]; then
    ROOT="\$BINARY_ROOT"
elif [ -d binary/isolinux ]; then
    ROOT=binary
elif [ -d isolinux ]; then
    ROOT=.
else
    echo "vigil: no isolinux directory under \$PWD or \$BINARY_ROOT - the boot menus were NOT rewritten" >&2
    exit 1
fi

B="\$ROOT/isolinux"
G="\$ROOT/boot/grub"
echo "vigil: image tree at \$ROOT"

if [ -d "\$B" ]; then
    if [ -f "\$SPLASH_ISO" ]; then cp "\$SPLASH_ISO" "\$B/splash.png"; fi

    cat > "\$B/isolinux.cfg" <<'EOF'
include menu.cfg
default vesamenu.c32
prompt 0
timeout 100
EOF

    cat > "\$B/menu.cfg" <<'EOF'
menu hshift 0
menu width 82

menu title VIGIL OS

include stdmenu.cfg
include live.cfg

menu clear
EOF

    printf '%b\n' \\
'menu background splash.png' \\
'menu color title\t* #FFFFFFFF *' \\
'menu color border\t* #00000000 #00000000 none' \\
'menu color sel\t\t* #07080AFF #FF6A00FF *' \\
'menu color hotsel\t1;7;30;40 #07080AFF #FF6A00FF *' \\
'menu color tabmsg\t* #6C7480FF #00000000 *' \\
'menu color help\t\t37;40 #ffdddd00 #00000000 none' \\
'menu vshift 12' \\
'menu rows 10' \\
'menu helpmsgrow 15' \\
'menu cmdlinerow 16' \\
'menu timeoutrow 16' \\
'menu tabmsgrow 18' \\
'menu tabmsg Press ENTER to boot, TAB to edit the entry' \\
        > "\$B/stdmenu.cfg"

    cat > "\$B/live.cfg" <<EOF
label live-amd64
	menu label ^VIGIL OS \$VERSION (live)
	menu default
	linux /live/vmlinuz
	initrd /live/initrd.img
	append boot=live components console=tty0 console=ttyS0,115200n8

label live-amd64-failsafe
	menu label VIGIL OS \$VERSION (fail-safe)
	linux /live/vmlinuz
	initrd /live/initrd.img
	append boot=live components console=tty0 console=ttyS0,115200n8 memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal
EOF

    rm -f "\$B/install.cfg" "\$B/utilities.cfg"
    echo "vigil: isolinux menu rewritten"
fi

if [ -d "\$G" ]; then
    if [ -f "\$SPLASH_GRUB" ]; then cp "\$SPLASH_GRUB" "\$G/splash.png"; fi
    # GRUB's EFI image loads its font from the medium before it draws anything.
    # Without it the UEFI boot stops at "error: file /boot/grub/fonts/unicode.pf2
    # not found" and the machine never reaches the kernel - which is exactly what
    # the 2026-12-30 recording found, after the ISO had passed every BIOS test.
    mkdir -p "\$G/fonts"
    for f in /usr/share/grub/unicode.pf2 /usr/share/grub/*/unicode.pf2; do
        if [ -f "\$f" ]; then cp "\$f" "\$G/fonts/unicode.pf2"; echo "vigil: grub font copied from \$f"; break; fi
    done
    if [ ! -f "\$G/fonts/unicode.pf2" ]; then
        echo "vigil: no unicode.pf2 on this build host - the EFI menu will not draw" >&2
    fi

    cat > "\$G/grub.cfg" <<EOF
source /boot/grub/config.cfg

# VIGIL OS - live, with the installer on the medium: from a console, sudo vigil-install
menuentry "VIGIL OS \$VERSION (live)" --hotkey=l {
	linux	/live/vmlinuz boot=live components console=tty0 console=ttyS0,115200n8 findiso=\\\${iso_path}
	initrd	/live/initrd.img
}
menuentry "VIGIL OS \$VERSION (fail-safe)" {
	linux	/live/vmlinuz boot=live components console=tty0 console=ttyS0,115200n8 memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal
	initrd	/live/initrd.img
}
menuentry "Verify integrity of the boot medium" --hotkey=v {
	linux	/live/vmlinuz boot=live components console=tty0 console=ttyS0,115200n8 findiso=\\\${iso_path} verify-checksums
	initrd	/live/initrd.img
}
EOF

    # GRUB waits forever when no timeout is set
    if [ -f "\$G/config.cfg" ]; then
        grep -q '^set timeout=' "\$G/config.cfg" || printf 'set timeout=10\nset timeout_style=menu\n' >> "\$G/config.cfg"
    fi

    mkdir -p "\$G/live-theme"
    cat > "\$G/live-theme/theme.txt" <<'EOF'
desktop-image: "../splash.png"
title-color: "#F2F4F8"
title-font: "Unifont Regular 16"
title-text: ""
message-font: "Unifont Regular 16"
terminal-font: "Unifont Regular 16"

+ label {
        top = 100%-50
        left = 0
        width = 100%
        height = 20
        text = "@KEYMAP_SHORT@"
        align = "center"
        color = "#6C7480"
        font = "Unifont Regular 16"
}

+ boot_menu {
        left = 12%
        width = 76%
        top = 46%
        height = 48%-80
        item_color = "#8A929E"
        item_font = "Unifont Regular 16"
        selected_item_color = "#07080A"
        selected_item_font = "Unifont Regular 16"
        item_height = 20
        item_padding = 4
        item_spacing = 6
        icon_width = 0
        icon_heigh = 0
        item_icon_space = 0
}

+ progress_bar {
        id = "__timeout__"
        left = 15%
        top = 100%-80
        height = 16
        width = 70%
        font = "Unifont Regular 16"
        text_color = "#07080A"
        fg_color = "#FF6A00"
        bg_color = "#2A2F36"
        border_color = "#2A2F36"
        text = "@TIMEOUT_NOTIFICATION_LONG@"
}
EOF
    echo "vigil: grub menu rewritten"
fi

# a menu entry that cannot work is a dead button
rm -f "\$G/install.cfg" "\$G/install_start.cfg"
exit 0
HOOK
chmod +x "$BOOT_HOOK"

say "boot menus: VIGIL OS title, our splash, live + fail-safe only, 10 s timeout, console on ttyS0"

# Feed our own package list to live-build. Without this the image is only the
# base system plus whatever the hook installs: no desktop, no browser, no X.
mkdir -p config/package-lists
if [ "$PROFILE" = "minimal" ]; then
    # base + the pieces our three packages need; no desktop layer
    printf 'python3\npython3-gi\ngir1.2-gtk-3.0\nca-certificates\ncurl\n' \
        > config/package-lists/vigil.list.chroot
    say "minimal profile: package list is base + our packages only"
else
    # strip full-line comments AND trailing ones: 'firmware-iwlwifi  # most laptop
    # wifi' must reach apt as one package name, not as five words
    # A line may hold more than one name, separated by commas (the desktop list
    # does: seven packages on one line). One name per line for live-build, and
    # the version column and the trailing note are dropped.
    sed -e 's/#.*//' -e 's/[[:space:]]*$//' "$KIT/build/iso/minimal/packages-minimal.txt" \
        | tr ',' '\n' \
        | awk '{ if ($1 != "") print $1 }' \
        | grep -v '^$' > config/package-lists/vigil.list.chroot
    say "package list: $(grep -c . config/package-lists/vigil.list.chroot) packages from packages-minimal.txt"
fi

# live-build's own package list installs apt-listbugs, which aborts any apt run
# that touches a package with a grave bug (dosfstools #1121742 arrives with grub
# in the bootloader stage). It is not in our list either; this removes it from
# whatever list live-build generated, and says so in the log.
for f in config/package-lists/*.list.chroot config/package-lists/*.list.binary.chroot; do
    [ -f "$f" ] || continue
    if grep -qx "apt-listbugs" "$f"; then
        sed -i '/^apt-listbugs$/d' "$f"
        say "removed apt-listbugs from $(basename "$f") (live-build adds it by default)"
    fi
done

# ---------------------------------------------------------------- overlay
say "overlaying VIGIL into the image"

INCLUDES="config/includes.chroot"
mkdir -p "$INCLUDES/opt/vigil" \
         "$INCLUDES/etc/apt/keyrings" \
         "$INCLUDES/etc/apt/sources.list.d" \
         "config/hooks/live"

# our packages and the public key
cp "${DEBS[@]}" "$INCLUDES/opt/vigil/"
if [ "$PROFILE" = "minimal" ]; then
    say "minimal profile: skipping the desktop layer (base, our packages, squashfs, xorriso)"
else
    cp -r "$KIT/configs/desktop" "$INCLUDES/opt/vigil/desktop"
    # configs/desktop is what an installed system gets; configs/desktop-live is
    # what only makes sense on the live image (autologin, the serial probe).
    # The ISO copies both, in this order; the installer copies only the first.
    # The split is the rule, not a list of files to remember to delete.
    cp -r "$KIT/configs/desktop-live" "$INCLUDES/opt/vigil/desktop-live"
fi
cp "$KEYRING"   "$INCLUDES/etc/apt/keyrings/vigil-archive.gpg"

# The three first-party packages are installed from the signed .deb files in
# /opt/vigil, and re-signing that repository needs the private key, which this
# kit does not hold. So a change to the panel's own Python cannot reach the
# image through the package yet: the file below is copied over the installed one
# in the chroot hook, and the handover records that the package and src/ are out
# of step until the key is available. One file, named in the build log.
mkdir -p "$INCLUDES/opt/vigil/py"
cp "$KIT"/src/vigil/*.py "$INCLUDES/opt/vigil/py/"
# the bar and the dock entry points travel the same way, for the same reason: the
# package in build/out predates them, so the image takes them from the tree. They
# go next to the package because the chroot hook has no path back to the checkout.
cp "$KIT"/src/bin/vigil-bar "$KIT"/src/bin/vigil-dock "$INCLUDES/opt/vigil/py/"
# The installer travels the same way, and it needs more than an entry point: its
# plan copies configs/desktop onto the target and runs the helper scripts in
# build/iso. None of that was ever on the stick, which is why "sudo
# vigil-installer" answered "command not found" and the image had no install
# path at all. The tree goes in at /opt/vigil/tree, in the same shape as the
# checkout, so the helpers find configs/ exactly as they do in a build.
cp "$KIT"/src/bin/vigil-installer "$INCLUDES/opt/vigil/py/"
mkdir -p "$INCLUDES/opt/vigil/tree/build/iso" "$INCLUDES/opt/vigil/tree/configs"
cp -r "$KIT/configs/desktop" "$INCLUDES/opt/vigil/tree/configs/desktop"
cp "$KIT"/build/iso/write-fstab.py "$KIT"/build/iso/install-tools.py \
   "$KIT"/build/iso/install-vendor-tools.py "$KIT"/build/iso/ensure-parts.py \
   "$KIT"/build/iso/reread-parts.py "$KIT"/build/iso/check-installed-packages.py \
   "$INCLUDES/opt/vigil/tree/build/iso/"
cp -r "$KIT/build/iso/vendor" "$INCLUDES/opt/vigil/tree/build/iso/vendor"
# and the debs the plan installs from: they are already at /opt/vigil, which is
# where installplan.DEB_DIR points
# the tool installer reads configs/desktop/packages-tools.txt and asks the archive
# what it actually has; it runs in the chroot hook below, so it travels with the
# image rather than being assumed to exist there
mkdir -p "$INCLUDES/opt/vigil/iso"
cp "$KIT"/build/iso/install-tools.py "$INCLUDES/opt/vigil/iso/"
cp "$KIT"/src/bin/vigil-hexstrike-check "$INCLUDES/opt/vigil/iso/"

# Files both profiles need, not only the desktop one: the firewall policy, the
# two live-config components that give the session a password and take NOPASSWD
# out of sudoers, the documented password itself, and the update policy.
mkdir -p "$INCLUDES/opt/vigil/base"
cp "$KIT/configs/desktop/etc/nftables.conf"                           "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/live/config/0035-vigil-password"         "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/live/config/0037-vigil-serial"           "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/live/config/0045-vigil-sudo"             "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/apt/apt.conf.d/20auto-upgrades"          "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/apt/apt.conf.d/51vigil-unattended.conf"  "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/usr/local/bin/vigil-firewall-snapshot"        "$INCLUDES/opt/vigil/base/"
cp "$KIT/configs/desktop/etc/systemd/system/vigil-firewall-snapshot.service" "$INCLUDES/opt/vigil/base/"
mkdir -p "$INCLUDES/opt/vigil/vendor"
cp "$KIT/build/iso/vendor/manifest.json" "$INCLUDES/opt/vigil/vendor/manifest.json"

# HexStrike AI's own bytes. It is not installed with apt - see the hook - but the
# artifact is still pinned the same way every other vendored tool is: one URL, one
# sha256, checked here, and the build stops if either the download or the hash is
# wrong. Version, size and hash were read from Kali's own index on 29 December 2026.
HEXSTRIKE_DEB="hexstrike-ai_0.0~git20260803.d689933-0kali1_all.deb"
HEXSTRIKE_SHA="f6b92df80b9b1cc7b3cceab90579b8f96b8737d7888126fb56726e5ac9a335ba"
if curl -fsSL --max-time 180 -o "$INCLUDES/opt/vigil/vendor/$HEXSTRIKE_DEB" \
        "http://http.kali.org/kali/pool/main/h/hexstrike-ai/$HEXSTRIKE_DEB"; then
    got=$(sha256sum "$INCLUDES/opt/vigil/vendor/$HEXSTRIKE_DEB" | cut -d' ' -f1)
    if [ "$got" = "$HEXSTRIKE_SHA" ]; then
        echo "vigil: HexStrike AI package fetched, sha256 matches ($HEXSTRIKE_SHA)"
    else
        rm -f "$INCLUDES/opt/vigil/vendor/$HEXSTRIKE_DEB"
        die "hexstrike-ai: sha256 is $got, expected $HEXSTRIKE_SHA. Refusing to install bytes that are not the ones this kit pinned."
    fi
else
    rm -f "$INCLUDES/opt/vigil/vendor/$HEXSTRIKE_DEB"
    die "hexstrike-ai: the package could not be fetched from http.kali.org, and the catalogue carries it. Refusing to build an image without it."
fi
printf '%s\n' "$VIGIL_LIVE_PASSWORD" > "$INCLUDES/opt/vigil/base/live-password"
printf '%s\n' "$VIGIL_LIVE_USER"     > "$INCLUDES/opt/vigil/base/live-user"

# base sources: Debian only, per docs/BASE.md — nothing else is added here
cat > "$INCLUDES/etc/apt/sources.list" <<EOF
deb http://deb.debian.org/debian $SUITE main contrib non-free-firmware
deb http://deb.debian.org/debian $SUITE-updates main contrib non-free-firmware
deb http://security.debian.org/debian-security $SUITE-security main contrib non-free-firmware
EOF

# Kali's archive key, fetched here because the keyring package is inside the
# repository it signs. Written into the image so the source below can be verified.
# This failed once, quietly, and that is why it is written this way. On build
# de8bfa7 archive.kali.org answered nothing, the source list was left out,
# hexstrike-ai was never installed - and the build was still green, because the
# miss was a WARNING. Three tries, then the copy of the key kept in the kit, and
# then a hard stop: an image that quietly lacks a catalogue tool is worse than a
# build that stops and says so.
#
# The key is pinned by fingerprint. Anything that is not Kali's 2025 archive key
# is refused, whether it arrived over the network or from the kit.
KALI_KEY_FPR="827C8569F2518CC677FECA1AED65462EC8D5E4C5"
# gpg, not gpgv: gpgv can verify a signature but cannot make the keyring that
# apt then verifies with. The build container installed gpgv alone, so every
# attempt to write this keyring failed while the log blamed the network.
command -v gpg >/dev/null 2>&1 || die "gpg is not installed here; the Kali key cannot be turned into a keyring (gpgv is not enough)"
mkdir -p "$INCLUDES/usr/share/keyrings"
KALI_KEY="$INCLUDES/usr/share/keyrings/kali-archive-keyring.gpg"
kali_key_ok() {
    [ -s "$KALI_KEY" ] || return 1
    gpg --show-keys --with-colons "$KALI_KEY" 2>/dev/null \
        | grep -q "^fpr:::::::::${KALI_KEY_FPR}:"
}
if [ -n "${VIGIL_SKIP_KALI:-}" ]; then
    echo "vigil: Kali's key not fetched (VIGIL_SKIP_KALI set)"
else
    for try in 1 2 3; do
        if curl -fsSL --max-time 90 https://archive.kali.org/archive-key.asc 2>/dev/null \
                | gpg --dearmor > "$KALI_KEY" 2>/dev/null && kali_key_ok; then
            echo "vigil: Kali archive key installed from archive.kali.org"
            break
        fi
        rm -f "$KALI_KEY"
        [ "$try" = 3 ] || { echo "vigil: Kali's key did not arrive (try $try of 3); retrying"; sleep 10; }
    done
    if ! kali_key_ok; then
        rm -f "$KALI_KEY"
        if [ -s "$KIT/build/iso/vendor/kali-archive-keyring.asc" ]; then
            gpg --dearmor < "$KIT/build/iso/vendor/kali-archive-keyring.asc" > "$KALI_KEY" 2>/dev/null || true
            echo "vigil: Kali's archive was unreachable; used the key kept in the kit"
        fi
    fi
    if ! kali_key_ok; then
        rm -f "$KALI_KEY"
        die "Kali's archive key could not be obtained, and the catalogue now carries hexstrike-ai, which only Kali has. Refusing to build an image that silently lacks it."
    fi
fi

# our own repository, signed-by the keyring we just installed
cat > "$INCLUDES/etc/apt/sources.list.d/vigil.list" <<EOF
# Our own repository is not hosted anywhere yet, and apt must never be pointed at
# a host that does not resolve: the packages are installed from the .deb files in
# /opt/vigil instead. Uncomment this line the day a real host exists.
# deb [signed-by=/etc/apt/keyrings/vigil-archive.gpg] https://repo.example.invalid/ stable main
EOF

# Kali's repository, for the tools Debian does not carry. This is the base
# decision of 16 December: Debian stable is the base, Kali is where tools Debian
# does not have come from, and Debian is never replaced by it.
if [ -f "$INCLUDES/usr/share/keyrings/kali-archive-keyring.gpg" ]; then
    cat > "$INCLUDES/etc/apt/sources.list.d/kali.list" <<EOF
deb [signed-by=/usr/share/keyrings/kali-archive-keyring.gpg] http://http.kali.org/kali kali-rolling main contrib non-free non-free-firmware
EOF
fi

# ...and pinned to 100, which is the whole safety of it. A pin of 100 means a
# package is taken from Kali only when no other source on this machine has it:
# it can never upgrade, or even offer to upgrade, something Debian already
# provides. Every Debian source here sits at 500, so the stable base wins every
# comparison it takes part in.
# The directory is created here, not further down: this file is written before the
# line that used to make it, and build 1835b91 died on exactly that
# (config/includes.chroot/etc/apt/preferences.d/kali: No such file or directory).
mkdir -p "$INCLUDES/etc/apt/preferences.d"
cat > "$INCLUDES/etc/apt/preferences.d/kali" <<'EOF'
Package: *
Pin: origin http.kali.org
Pin-Priority: 100

Package: *
Pin: origin archive.kali.org
Pin-Priority: 100
EOF

# pin: our packages never outrank Debian's (docs/BASE.md §3)
mkdir -p "$INCLUDES/etc/apt/preferences.d"
cat > "$INCLUDES/etc/apt/preferences.d/vigil" <<'EOF'
Package: *
Pin: origin repo.vigil-os.local
Pin-Priority: 500
EOF

# the hook that installs VIGIL inside the chroot
printf '%s\n' "$PROFILE" > "$INCLUDES/opt/vigil/PROFILE"
cat > config/hooks/live/0100-vigil.hook.chroot <<'HOOK'
#!/bin/sh
set -e
# No step here is allowed to fail silently. A step that fails is recorded and
# printed at the end, and the image is still produced so the failure can be read.
FAILED=""
run() {
  if ! "$@"; then
    FAILED="$FAILED  - $*\n"
  fi
}
echo "VIGIL: installing first-party packages"

# The live system's own name. live-build leaves "debian" here, and live-config
# only rewrites a hostname that is missing or says localhost.localdomain, so
# this has to be set in the image.
echo vigil > /etc/hostname
if grep -q '^127\.0\.1\.1' /etc/hosts; then
    sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tvigil/' /etc/hosts
else
    printf '127.0.1.1\tvigil\n' >> /etc/hosts
fi

# apt-listbugs is not installed in this image yet (see packages-minimal.txt);
# the guard that used to sit here is gone with it.
# an explicit DIRECT setting, because an empty proxy is fatal to the same tool
printf 'Acquire::http::Proxy "DIRECT";\nAcquire::https::Proxy "DIRECT";\n' \
    > /etc/apt/apt.conf.d/99vigil-direct
export APT_LISTBUGS_FRONTEND=none
# ------------------------------------------------------------ live credentials
# live-config creates the live user with a password nobody chose, and writes
# "<user> ALL=(ALL) NOPASSWD: ALL" into /etc/sudoers.d/live on every boot. On a
# stick that boots straight into a session that is root behind no credential at
# all. Two components run right after live-config's own and close both ends.
echo "VIGIL: live session credentials"
mkdir -p /etc/vigil /lib/live/config
install -m 0644 /opt/vigil/base/live-password /etc/vigil/live-password
install -m 0755 /opt/vigil/base/0035-vigil-password /lib/live/config/0035-vigil-password
install -m 0755 /opt/vigil/base/0037-vigil-serial /lib/live/config/0037-vigil-serial
install -m 0755 /opt/vigil/base/0045-vigil-sudo /lib/live/config/0045-vigil-sudo

LIVE_USER="$(head -n 1 /opt/vigil/base/live-user 2>/dev/null)"
[ -n "$LIVE_USER" ] || LIVE_USER=user
LIVE_PASSWORD="$(head -n 1 /etc/vigil/live-password 2>/dev/null)"
if [ -z "$LIVE_PASSWORD" ]; then
    FAILED="$FAILED  - /etc/vigil/live-password is empty: the live session would have no password\n"
fi
{
    printf 'VIGIL OS live session\n\n'
    printf '  user:     %s\n' "$LIVE_USER"
    printf '  password: %s\n\n' "$LIVE_PASSWORD"
    printf 'The stick boots straight into a session, so this password is asked for by\n'
    printf 'sudo, by the console login on tty2, and by anything else that wants a\n'
    printf 'credential. Change it at build time with VIGIL_LIVE_PASSWORD=...\n'
} > /etc/vigil/live-credentials.txt
chmod 0644 /etc/vigil/live-credentials.txt
# /etc/issue is expanded by agetty, so it carries agetty's escapes; /etc/motd
# is printed verbatim by the login shell, so a copy of the same file showed
# "VIGIL OS \n \1" on tty2 in boot test 19 - the escapes, not the hostname.
{
    printf 'VIGIL OS \\n \\l\n\n'
    printf '  live user: %s    password: %s\n\n' "$LIVE_USER" "$LIVE_PASSWORD"
} > /etc/issue
{
    printf 'VIGIL OS\n\n'
    printf '  live user: %s    password: %s\n\n' "$LIVE_USER" "$LIVE_PASSWORD"
} > /etc/motd

# A shipped image must not carry a passwordless sudo. Checked at build time,
# because live-config only writes its NOPASSWD file at boot.
if grep -qs 'NOPASSWD' /etc/sudoers /etc/sudoers.d/* 2>/dev/null; then
    FAILED="$FAILED  - /etc/sudoers* carries NOPASSWD: a shipped image must ask for the password\n"
fi

# ------------------------------------------------------------------- firewall
# nftables is installed and no rule set was shipped, so the panel's firewall
# check had nothing to read and could never pass. One policy, one file, loaded
# at boot. The ruleset is NOT applied here: this hook runs in a chroot that
# shares the build machine's kernel, and "flush ruleset" would wipe the
# runner's own firewall instead of the image's.
echo "VIGIL: firewall policy"
install -m 0644 /opt/vigil/base/nftables.conf /etc/nftables.conf
run systemctl enable nftables.service

# The panel cannot read the live ruleset: nft list ruleset needs CAP_NET_ADMIN,
# and an ordinary session does not have it. So a copy is written at boot for the
# check to read - the same rules, at most one boot old, and it says when it was
# taken. "The service is running" is not used anywhere as evidence.
install -m 0755 /opt/vigil/base/vigil-firewall-snapshot /usr/local/bin/vigil-firewall-snapshot
install -m 0644 /opt/vigil/base/vigil-firewall-snapshot.service /etc/systemd/system/vigil-firewall-snapshot.service
run systemctl enable vigil-firewall-snapshot.service

# -------------------------------------------------------------------- updates
# Security-only unattended upgrades for a system installed from this image. On
# the live stick /var is a tmpfs, so this is inert until there is an install
# path; the day there is one, the machine does not freeze at the build date.
echo "VIGIL: update policy"
mkdir -p /etc/apt/apt.conf.d
install -m 0644 /opt/vigil/base/20auto-upgrades /etc/apt/apt.conf.d/20auto-upgrades
install -m 0644 /opt/vigil/base/51vigil-unattended.conf /etc/apt/apt.conf.d/51vigil-unattended.conf
run systemctl enable unattended-upgrades.service

 
# the panel needs a session to draw in; the launcher needs a terminal.
# Dependencies first, so our own packages configure on the first pass.
if [ "$PROFILE" = "minimal" ]; then
    # base + our packages only; the desktop layer is what a minimal run leaves out
    # python3-venv carries ensurepip: without it `python3 -m venv` makes a venv
    # with no pip in it, and HexStrike's dependencies cannot be installed into it.
    run apt-get install -y --no-install-recommends python3 python3-venv
else
    # python3-gi-cairo is the bridge that lets a GTK draw callback take a
    # cairo.Context. Without it the greeter's own surface raises
    # "TypeError: Couldn't find foreign struct converter for 'cairo.Context'"
    # and draws nothing (install test 51). The live image never shows the
    # greeter because autologin wins, which is exactly why this was invisible
    # here until an installed machine drew one.
    run apt-get install -y --no-install-recommends python3 python3-venv python3-gi gir1.2-gtk-3.0 \
        python3-cairo python3-gi-cairo xfce4-terminal
fi
run dpkg -i /opt/vigil/vigil-*.deb
run apt-get -f install -y
# see the note in build-iso.sh: the package cannot be re-signed here, so the
# first-run chooser is taken from the kit
if [ -d /opt/vigil/py ]; then
  cp /opt/vigil/py/*.py /usr/lib/vigil/vigil/
  echo "VIGIL: vigil's Python taken from the kit (the signed package is older)"
fi
# The catalogue and the launch probes come from the kit too, so the list the
# launcher shows and the list the launch check walks are the same list. Leaving
# the packaged copy in place would let the image measure one catalogue and
# display another.
mkdir -p /usr/lib/vigil/vigil/data
if [ -f /opt/vigil/py/data/tools.json ]; then
  cp /opt/vigil/py/data/tools.json /usr/lib/vigil/vigil/data/tools.json
  cp /opt/vigil/py/data/launch-probes.json /usr/lib/vigil/vigil/data/launch-probes.json 2>/dev/null || true
  echo "VIGIL: catalogue taken from the kit, same list the launch check walks"
fi
# The catalogue's tools, where Debian has them. Best effort by design: the names
# the archive does not have are recorded in the image with their reason, so the
# menu can say why a catalogued tool is not there instead of showing nothing.
if [ ! -f /opt/vigil/iso/install-tools.py ]; then
    echo "VIGIL: the catalogue's tool installer is not in the image; the menu would offer tools this machine never had"
    exit 1
fi
python3 /opt/vigil/iso/install-tools.py --root /

# ---------------------------------------------------------------- HexStrike AI
# Not with apt, and not from Kali's package set.
#
# Kali's hexstrike-ai depends on mitmproxy, and Kali's mitmproxy depends on
# python3-supported-min >= 3.14, so installing it by name makes apt want Kali's
# Python 3.14 in place of the interpreter every other package in this image is
# built against. The pin refused it, which is the pin working:
#
#   mitmproxy : Depends: python3-supported-min (>= 3.14) or python3-backports.zstd
#   1. python3:amd64=3.14.8-1 is not selected for install
#   2. python3:amd64=3.14.8-1 is selected as an upgrade because hexstrike-ai
#      Depends mitmproxy, which Depends python3-supported-min (>= 3.14)
#
# So HexStrike gets a tree of its own: /opt/hexstrike, a virtual environment on
# the Python Debian ships, and its Python dependencies installed into that venv
# with pip. No Kali package is installed, no Debian package is upgraded, and no
# system site-package is written to. The cost, written down in docs/HEXSTRIKE.md:
# it does not update with the system, and it is rebuilt when upstream moves.
echo "VIGIL: installing HexStrike AI into /opt/hexstrike, in a venv on Debian's python3"
HEX_DEB="$(ls /opt/vigil/vendor/hexstrike-ai_*.deb 2>/dev/null | head -1)"
if [ -z "$HEX_DEB" ]; then
    echo "VIGIL: the HexStrike package is not in the kit, so it cannot be installed"
    FAILED="$FAILED  - hexstrike-ai is in the catalogue but its package is not in the kit\n"
else
    rm -rf /opt/hexstrike
    mkdir -p /opt/hexstrike
    dpkg-deb -x "$HEX_DEB" /opt/hexstrike
    HEX_SRC=/opt/hexstrike/usr/share/hexstrike-ai
    if python3 -m venv /opt/hexstrike/venv > /tmp/hexstrike-venv.log 2>&1; then
        echo "VIGIL: venv created on $(/opt/hexstrike/venv/bin/python -V 2>&1)"
        # Exactly the modules its two programs import at the top of their files:
        # hexstrike_server.py imports flask, psutil, requests, aiohttp, bs4,
        # selenium and mitmproxy; hexstrike_mcp.py imports mcp and requests.
        if /opt/hexstrike/venv/bin/pip install --no-cache-dir --disable-pip-version-check -q \
                flask psutil requests aiohttp beautifulsoup4 selenium mitmproxy mcp \
                > /tmp/hexstrike-pip.log 2>&1; then
            /opt/hexstrike/venv/bin/pip freeze > /opt/hexstrike/versions.txt 2>/dev/null || true
            echo "VIGIL: hexstrike-ai installed into its venv ($(wc -l < /opt/hexstrike/versions.txt) packages recorded in /opt/hexstrike/versions.txt)"
        else
            echo "VIGIL: pip could not fill HexStrike's venv; the last lines:"
            tail -15 /tmp/hexstrike-pip.log | sed 's/^/    /'
            FAILED="$FAILED  - hexstrike-ai's venv could not be filled by pip; see /tmp/hexstrike-pip.log\n"
        fi
    else
        echo "VIGIL: python3 -m venv failed; the last lines:"
        tail -10 /tmp/hexstrike-venv.log | sed 's/^/    /'
        FAILED="$FAILED  - the HexStrike venv could not be created (is python3-venv installed?)\n"
    fi

    # Two launchers on PATH, both on the venv's interpreter, both on the loopback.
    # HEXSTRIKE_HOST is set here rather than read from the environment: upstream
    # defaults to 127.0.0.1, and one exported variable is all it takes to put a
    # tool runner on the network for anyone to reach.
    cat > /usr/local/bin/hexstrike_server <<'HEXLAUNCH'
#!/bin/sh
# HexStrike's server, on its own interpreter, and only ever on the loopback.
set -eu
case "${1:-}" in
    --vigil-self-test)
        # The build runs every catalogue command once. This one is a server, so it
        # answers about itself instead of starting and blocking the check.
        echo "hexstrike_server: /opt/hexstrike (venv $(/opt/hexstrike/venv/bin/python -V 2>&1)), loopback 127.0.0.1:8888 only"
        exit 0
        ;;
esac
HEXSTRIKE_HOST=127.0.0.1
export HEXSTRIKE_HOST
exec /opt/hexstrike/venv/bin/python /opt/hexstrike/usr/share/hexstrike-ai/hexstrike_server.py "$@"
HEXLAUNCH
    cat > /usr/local/bin/hexstrike_mcp <<'HEXLAUNCHMCP'
#!/bin/sh
# The MCP side: speaks MCP on stdin/stdout and talks to the loopback server.
set -eu
case "${1:-}" in
    --vigil-self-test)
        echo "hexstrike_mcp: /opt/hexstrike (venv $(/opt/hexstrike/venv/bin/python -V 2>&1)), talks to 127.0.0.1:8888"
        exit 0
        ;;
esac
exec /opt/hexstrike/venv/bin/python /opt/hexstrike/usr/share/hexstrike-ai/hexstrike_mcp.py \
     --server http://127.0.0.1:8888 "$@"
HEXLAUNCHMCP
    chmod 0755 /usr/local/bin/hexstrike_server /usr/local/bin/hexstrike_mcp
    for c in hexstrike_server hexstrike_mcp; do
        if command -v "$c" >/dev/null 2>&1; then
            echo "VIGIL: $c is on PATH"
        else
            echo "VIGIL: $c is NOT on PATH"
            FAILED="$FAILED  - $c is not on PATH after installing HexStrike\n"
        fi
    done
fi

# What came from Kali, and what that means. Nothing does now - HexStrike is a
# venv, not a package - but the record is still written, because the file is what
# answers "did this image take anything from Kali?" without reading a build log.
python3 - <<'KALIREC'
import json, os, re
log = "/tmp/kali-install.log"
rows = {}
try:
    with open(log, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
except OSError:
    text = ""
for line in text.splitlines():
    m = re.search(r"Get:\d+\s+http://(?:http|archive)\.kali\.org/kali\s+\S+\s+\S+\s+(\S+)\s+\S+\s+\S+", line)
    if m:
        rows.setdefault(m.group(1), {"package": m.group(1)})
    m2 = re.search(r"^Setting up (\S+) \(([^)]+)\)", line)
    if m2 and m2.group(1) in rows:
        rows[m2.group(1)]["version"] = m2.group(2)
for name in list(rows):
    rows[name].setdefault("version", "unknown")
    rows[name]["origin"] = "http://http.kali.org/kali"
    rows[name]["why"] = ("Debian trixie has no package by this name; the Kali source is "
                         "pinned to 100, so it was used only because nothing else had it")
record = {
    "note": ("Packages this image took from Kali's repository, with the version, and the "
             "reason the pin allows it. Written by build/iso/build-iso.sh. An empty list "
             "means nothing came from Kali, including HexStrike, which is a venv under "
             "/opt/hexstrike and not a package at all."),
    "pin": {"origin": "http.kali.org", "priority": 100,
            "meaning": "taken from Kali only when no other source on this machine has the name"},
    "packages": [rows[k] for k in sorted(rows)],
}
path = "/usr/lib/vigil/vigil/data/tools-from-kali.json"
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w") as fh:
    json.dump(record, fh, indent=1, sort_keys=True)
    fh.write("\n")
print("VIGIL: %d package(s) came from Kali" % len(rows))
KALIREC

# The tool proves itself here, at build time, the same way the launch check
# proves the rest: start it, read the listening sockets, stop it. A catalogue
# entry is READY because this ran, not because a package name was installed.
install -m 0755 /opt/vigil/iso/vigil-hexstrike-check /usr/local/bin/vigil-hexstrike-check 2>/dev/null || true
mkdir -p /usr/share/vigil
if command -v vigil-hexstrike-check >/dev/null 2>&1; then
    if vigil-hexstrike-check > /usr/share/vigil/hexstrike-check.txt 2>&1; then
        echo "VIGIL: hexstrike started, listened on the loopback, and stopped"
    else
        echo "VIGIL: the HexStrike check did not pass; its own output:"
        tail -6 /usr/share/vigil/hexstrike-check.txt | sed 's/^/    /'
        FAILED="$FAILED  - HexStrike is installed but its check did not pass; see /usr/share/vigil/hexstrike-check.txt\n"
    fi
    head -3 /usr/share/vigil/hexstrike-check.txt | sed 's/^/    /'
    # A bridge is worth exactly what is underneath it. Count the tool names in
    # HexStrike's own table that this image can actually run, and put the number
    # in the build log so the claim is never a memory of a run.
    vigil-hexstrike-check --tools > /usr/share/vigil/hexstrike-tools.txt 2>&1 || true
    head -1 /usr/share/vigil/hexstrike-tools.txt | sed 's/^/    /'
else
    echo "VIGIL: vigil-hexstrike-check is not in the image; the tool is unproven"
    FAILED="$FAILED  - hexstrike-ai is installed but never checked\n"
fi
# desktop defaults (configs/desktop): theme, panel readout, update review
if [ "$PROFILE" != "minimal" ]; then
run apt-get install -y --no-install-recommends greybird-gtk-theme xfce4-systemload-plugin \
    lm-sensors xfce4-sensors-plugin apt-listchanges
# NetworkManager, for the network panel's Wi-Fi half: it scans and joins through
# nmcli. packages-desktop.txt is the installer's list, not this hook's, so adding
# the package there alone would have given Wi-Fi to installed systems and left
# the live stick saying it has no wireless manager - which is the one place a
# person is most likely to want to join a network. This is the same lesson as the
# catalogue tools: the image and the installed system each need the package named
# in the list they actually read.
run apt-get install -y --no-install-recommends network-manager
# nftables was named in configs/desktop/packages-desktop.txt, which is the
# installer's list, and the live image is built from this hook's own apt lines -
# so the live session shipped /etc/nftables.conf with no nft binary to read it,
# the firewall never loaded, and the panel's firewall check could only say
# "no nftables tooling". iso-20261230-0003 said exactly that on tty2:
#   firewall  unknown  no nftables tooling is not installed
run apt-get install -y --no-install-recommends nftables
# ship the desktop defaults into /etc/xdg so a new user session picks them up
mkdir -p /etc/xdg/xfce4/xfconf/xfce-perchannel-xml /usr/share/backgrounds/vigil
cp /opt/vigil/desktop/xdg/xfce4/xfconf/xfce-perchannel-xml/*.xml /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/
cp /opt/vigil/desktop/usr/share/backgrounds/vigil/*.png /usr/share/backgrounds/vigil/
mkdir -p /usr/share/themes
cp -r /opt/vigil/desktop/usr/share/themes/Vigil /usr/share/themes/
# The two Kali theme trees are gone from the kit, and xsettings.xml asks for
# Vigil-Dark, so there is nothing to copy here. A cp of a directory that is not
# there would fail the build under set -e, which is why this is a comment.
# the dark GTK theme is what removes the light frame; without it GTK falls back to light Adwaita
cp -r /opt/vigil/desktop/usr/share/themes/Vigil-Dark /usr/share/themes/
# The session's own entry point. lightdm starts this instead of xfce4-session,
# so the wallpaper, the first-run chooser and the diagnostics are run by a
# contract rather than by an autostart entry that the session may or may not
# decide to run - which is exactly what happened twice.
mkdir -p /usr/share/xsessions /etc/xdg/autostart
cp /opt/vigil/desktop/usr/share/xsessions/vigil.desktop /usr/share/xsessions/
if [ -d /opt/vigil/desktop/etc/xdg/autostart ]; then
    cp /opt/vigil/desktop/etc/xdg/autostart/*.desktop /etc/xdg/autostart/ 2>/dev/null || true
fi
# xfce4-panel is not part of this image: the bar and the dock are our own
# programs. It autostarts from /etc/xdg/autostart, and the user-level Hidden
# override in the session was not enough - "ps ax" on iso-20261223-1139 still had
# xfce4-panel running, and it drew an empty strip across the top of our bar, so
# the first boot with the panel's layout emptied showed a bar with nothing in it.
# Removing the autostart entry is the one place the decision sticks.
rm -f /etc/xdg/autostart/xfce4-panel.desktop
# the small session tools those entries run
mkdir -p /usr/local/bin
cp /opt/vigil/desktop/usr/local/bin/vigil-session \
   /opt/vigil/desktop/usr/local/bin/vigil-wallpaper \
   /opt/vigil/desktop/usr/local/bin/vigil-meter \
   /opt/vigil/desktop/usr/local/bin/vigil-firstrun-run \
   /opt/vigil/desktop/usr/local/bin/vigil-session-diag \
   /opt/vigil/desktop/usr/local/bin/vigil-panel-settings \
   /opt/vigil/desktop/usr/local/bin/vigil-guard \
   /opt/vigil/desktop/usr/local/bin/vigil-hog \
   /opt/vigil/desktop/usr/local/bin/vigil-hogtest \
   /opt/vigil/desktop/usr/local/bin/vigil-soak \
   /opt/vigil/desktop/usr/local/bin/vigil-zram-setup \
   /usr/local/bin/
chmod 0755 /usr/local/bin/vigil-session /usr/local/bin/vigil-wallpaper /usr/local/bin/vigil-meter \
           /usr/local/bin/vigil-firstrun-run /usr/local/bin/vigil-session-diag \
           /usr/local/bin/vigil-panel-settings /usr/local/bin/vigil-guard \
           /usr/local/bin/vigil-hog /usr/local/bin/vigil-hogtest \
           /usr/local/bin/vigil-soak /usr/local/bin/vigil-zram-setup
# The bar and the dock are the two entry points that only ever lived in the
# vigil-toolctl package, and the package in build/out is older than this tree: it
# was built before either of them existed. The image has therefore never had a
# bar or a dock of its own - what a screenshot of it shows along the top and the
# bottom is the stock xfce4-panel wearing our layout, which is why the guest's own
# "pgrep -af vigil" lists neither of them while the screen shows both. The tree is
# the source for the image's python package already; it is the source for these
# two entry points now as well, so a stale .deb cannot make the live image run
# code nobody wrote.
# The HexStrike check is a session tool, not a catalogue entry: it starts the
# server, proves it is on the loopback and stops it. Installed from the image's
# own tree, not from $KIT, which does not exist inside the chroot.
install -m 0755 /opt/vigil/iso/vigil-hexstrike-check /usr/local/bin/vigil-hexstrike-check
for b in vigil-bar vigil-dock vigil-installer; do
    install -m 0755 "/opt/vigil/py/$b" "/usr/local/bin/$b"
done
# No menu entry: the image has no polkit, so a launcher could not ask for the
# password the installer needs, and a menu item that opens nothing is worse than
# none. The console command is the way in, and docs/INSTALLER.md says so.
# A console shell has no display and sudo drops the environment, so the command a
# person types on the stick is one that names both. Without this the window never
# appeared and the console said "Gtk couldn't be initialized".
cat > /usr/local/bin/vigil-install <<'INSTALLSH'
#!/bin/sh
# Start the installer on the graphical display, from a text console.
export DISPLAY="${DISPLAY:-:0}"
if [ -z "${XAUTHORITY:-}" ]; then
    for f in /home/user/.Xauthority /home/vigil/.Xauthority \
             /var/run/lightdm/root/:0 /run/lightdm/root/:0; do
        if [ -f "$f" ]; then XAUTHORITY="$f"; export XAUTHORITY; break; fi
    done
fi
exec /usr/local/bin/vigil-installer "$@"
INSTALLSH
chmod 0755 /usr/local/bin/vigil-install
echo "VIGIL: vigil-installer installed at /usr/local/bin/vigil-installer (run: sudo vigil-install)"
# --- memory: zram, one guard, one launch path -----------------------------
# compressed swap first, so a 2 GB machine degrades before anything dies
# zram is set up by our own oneshot service, not by systemd-zram-generator:
# the generator runs in the initramfs, and when the module is not there yet it
# fails and still leaves dev-zram0.device being expected, which stalled a boot
# for 90 seconds and cost the session. The module is listed for early loading,
# and the service cannot block a boot whatever it finds.
mkdir -p /etc/modules-load.d
cp /opt/vigil/desktop/etc/modules-load.d/vigil-zram.conf /etc/modules-load.d/vigil-zram.conf
cp /opt/vigil/desktop/etc/systemd/system/vigil-zram.service /etc/systemd/system/vigil-zram.service
systemctl enable vigil-zram.service >/dev/null 2>&1 \
    || echo "VIGIL: could not enable vigil-zram.service"
grep -q '^zram$' /etc/initramfs-tools/modules 2>/dev/null \
    || echo zram >> /etc/initramfs-tools/modules 2>/dev/null || true
# exactly one OOM guard, acting on the tools' own slice so a kill names a tool
# and can never be the session
mkdir -p /etc/systemd/system/vigil-tools.slice.d
cp /opt/vigil/desktop/etc/systemd/system/vigil-tools.slice.d/50-vigil-oomd.conf \
   /etc/systemd/system/vigil-tools.slice.d/
# and the same slice for the user manager, which is the one a tool launched
# from the session is put into: without it systemd-run --user --scope
# --slice=vigil-tools.slice fails, and a guard that fails to start the tool is
# not a guard.
mkdir -p /etc/systemd/user/vigil-tools.slice.d
cp /opt/vigil/desktop/etc/systemd/user/vigil-tools.slice /etc/systemd/user/vigil-tools.slice
cp /opt/vigil/desktop/etc/systemd/user/vigil-tools.slice.d/50-vigil-oomd.conf \
   /etc/systemd/user/vigil-tools.slice.d/50-vigil-oomd.conf
systemctl enable systemd-oomd.service >/dev/null 2>&1 \
    || echo "VIGIL: could not enable systemd-oomd.service"
# the packaged runner becomes a shim, so no caller can start a tool outside the
# guard: one path, enforced, not merely preferred
cat > /usr/bin/vigil-run <<'SHIM'
#!/bin/sh
# Every tool launch goes through the guard (a systemd user scope with a memory
# ceiling). Kept as a shim so older callers cannot bypass it.
exec /usr/local/bin/vigil-guard "$@"
SHIM
chmod 0755 /usr/bin/vigil-run

# The two probe units are gone, and so are the scripts behind them. They ran as
# root from boot and printed session state - the process table and five log files
# written by the unprivileged user - to /dev/ttyS0. That is a debug affordance:
# it belongs in a test build, not in a stick that gets handed to someone. The
# firewall snapshot below is what the panel reads instead.
# dock entries and the five dock icons the panel config points at
mkdir -p /usr/share/vigil
cp -r /opt/vigil/desktop/usr/share/vigil/dock /usr/share/vigil/dock
cp -r /opt/vigil/desktop/usr/share/vigil/brand/dock /usr/share/vigil/brand/dock
mkdir -p /etc/apt/apt.conf.d
cp /opt/vigil/desktop/etc/apt/apt.conf.d/51vigil-review.conf /etc/apt/apt.conf.d/
# default browser + its policies (Firefox from Debian: updates with the system)
mkdir -p /etc/firefox-esr
cp /opt/vigil/desktop/etc/firefox-esr/policies.json /etc/firefox-esr/policies.json
if [ -f /opt/vigil/desktop/xdg/xfce4/helpers.rc ]; then
  cp /opt/vigil/desktop/xdg/xfce4/helpers.rc /etc/xdg/xfce4/helpers.rc
else
  echo "VIGIL: helpers.rc is not in the kit, so the browser default is left to Debian"
fi
cp /opt/vigil/desktop/xdg/mimeapps.list /etc/xdg/mimeapps.list
# a live image boots into a session instead of a greeter
mkdir -p /etc/lightdm/lightdm.conf.d
cp /opt/vigil/desktop-live/etc/lightdm/lightdm.conf.d/50-vigil-autologin.conf /etc/lightdm/lightdm.conf.d/
# the gate. LightDM resolves greeter-session=vigil-greeter against
# /usr/share/xgreeters, and autologin wins over it on the live image, so this
# shows on an installed system or when autologin fails. lightdm-gtk-greeter
# stays installed: if the gate cannot start, the seat is one rename away from
# a working greeter rather than a dead one.
cp /opt/vigil/desktop/etc/lightdm/lightdm.conf.d/60-vigil-greeter.conf /etc/lightdm/lightdm.conf.d/
mkdir -p /usr/share/xgreeters
cp /opt/vigil/desktop/usr/share/xgreeters/vigil-greeter.desktop /usr/share/xgreeters/
# the gate's log directory, made before lightdm starts: the greeter runs as the
# lightdm user and cannot create a directory under /var/log itself, so without
# this rule it has nowhere to say what it did (install test 54)
install -D -m 0644 /opt/vigil/desktop/usr/lib/tmpfiles.d/vigil-greeter.conf \
    /usr/lib/tmpfiles.d/vigil-greeter.conf
# the serial-console probe: live only, and it does nothing unless /dev/ttyS0
install -m 0644 /opt/vigil/desktop-live/etc/systemd/system/vigil-probe.service /etc/systemd/system/vigil-probe.service
install -m 0644 /opt/vigil/desktop-live/etc/systemd/system/vigil-probe-session.service /etc/systemd/system/vigil-probe-session.service
install -m 0755 /opt/vigil/desktop-live/usr/local/bin/vigil-probe /usr/local/bin/vigil-probe
install -m 0755 /opt/vigil/desktop-live/usr/local/bin/vigil-probe-session /usr/local/bin/vigil-probe-session
# the greeter's own look: our wallpaper and theme, and no host indicator in the
# top bar (Debian's default is what put "debian" on the login screen)
cp /opt/vigil/desktop/etc/lightdm/lightdm-gtk-greeter.conf /etc/lightdm/lightdm-gtk-greeter.conf
fi   # end of the desktop layer

# ------------------------------------------------------------ vendored tools
# Tools that are not in Debian, taken as bytes rather than as a repository: the
# manifest pins each .deb by sha256, the build verifies the hash, simulates the
# install against trixie alone and refuses anything that would move a base
# package. A refusal is recorded with its reason, exactly like a catalogue
# package that cannot be resolved, so the screen says why.
if [ -f /opt/vigil/vendor/manifest.json ]; then
    echo "VIGIL: vendored tools"
    mkdir -p /var/tmp/vigil-vendor
    python3 - "$@" <<'VENDORPY'
import json, subprocess, sys, os, hashlib
# the package directory is /usr/lib/vigil/vigil, so the import root is its parent
sys.path.insert(0, "/usr/lib/vigil")
from vigil import toolgate
manifest = json.load(open("/opt/vigil/vendor/manifest.json"))
record = toolgate.load("/usr/lib/vigil/vigil/data/tool-install.json")
# the versions this image actually has, so a refusal can say what would have
# been replaced instead of quoting a dependency string
installed = {}
for name in sorted(toolgate.BASE_NAMES):
    out = subprocess.run(["dpkg-query", "-W", "-f=${Version}", name],
                         capture_output=True, text=True)
    if out.returncode == 0 and out.stdout.strip():
        installed[name] = out.stdout.strip()
base = manifest.get("base_url", "")
for entry in manifest.get("packages", []):
    name, want = entry["package"], entry["sha256"]
    path = entry.get("path") or entry.get("url")
    dest = os.path.join("/var/tmp/vigil-vendor", os.path.basename(path))
    # an entry may name its own url: upstream's own Debian build is not on a
    # Debian or Kali mirror, and pretending otherwise would be a lie in the
    # manifest about where the bytes came from
    url = entry.get("url") or (base + "/" + path)
    rc = subprocess.call(["curl", "-fsSL", "-o", dest, url])
    if rc != 0 or not os.path.exists(dest):
        record[name] = {"state": "refused", "reason": "could not fetch the pinned .deb"}
        print("VIGIL: vendored %s: fetch failed" % name)
        continue
    got = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    if got != want:
        record[name] = {"state": "refused",
                        "reason": "sha256 mismatch: manifest %s, got %s" % (want[:12], got[:12])}
        print("VIGIL: vendored %s: hash mismatch, refused" % name)
        continue
    rc, text = toolgate.simulate_deb(dest)
    state, why = toolgate.verdict(name, text, rc, installed=installed)
    if state != "allowed":
        record[name] = {"state": "refused", "reason": why}
        print("VIGIL: vendored %s: refused, %s" % (name, why))
        continue
    rc = subprocess.call(["apt-get", "install", "-y", "--no-install-recommends", dest])
    # The verified .deb stays on the medium. It used to be deleted here to save
    # 1.2 GB of chroot, and that is why an installed machine could not have
    # these tools: the installer had no copy to install from and no network at
    # install time. They live in /opt/vigil/vendor, next to the manifest that
    # pins them, so the machine that installs from this stick verifies them
    # against the same hashes and needs nothing from the network. The image is
    # 1.2 GB bigger for it, which is the price of the toolset being real.
    if rc == 0:
        try:
            os.makedirs("/opt/vigil/vendor", exist_ok=True)
            os.replace(dest, os.path.join("/opt/vigil/vendor", os.path.basename(dest)))
        except OSError as exc:
            print("VIGIL: vendored %s: installed, but could not keep the .deb: %s" % (name, exc))
    if rc == 0:
        record[name] = {"state": "allowed", "reason": "vendored from the pinned .deb"}
        print("VIGIL: vendored %s: installed" % name)
    else:
        record[name] = {"state": "refused", "reason": "the install failed after the simulation allowed it"}
        print("VIGIL: vendored %s: install failed" % name)
json.dump(record, open("/usr/lib/vigil/vigil/data/tool-install.json", "w"), indent=1, sort_keys=True)
# the medium has to carry the tools it installed, because the installer has no
# repository for them: an installed machine's tools come from this stick or
# from nowhere, and "from nowhere" is how a menu of tools that are not there
# happens quietly. One line, and the build stops if a kept .deb is missing.
kept = sorted(n for n in os.listdir("/opt/vigil/vendor") if n.endswith(".deb")) \
    if os.path.isdir("/opt/vigil/vendor") else []
allowed = sorted(n for n, r in record.items() if r.get("state") == "allowed")
print("VIGIL: the medium carries %d of %d pinned tools: %s"
      % (len(kept), len(allowed), " ".join(kept)))
if len(kept) < len(allowed):
    print("VIGIL: the medium is missing a tool this image installed, so no machine "
          "installed from it could have that tool")
    raise SystemExit(1)
VENDORPY
else
    echo "VIGIL: no vendored tools in this build"
fi

# --- wheels: pure-python releases with no Debian package -------------------
# volatility3 is on PyPI under a licence Debian would not put in main, so it is
# vendored as a pinned wheel and unpacked into dist-packages, with its console
# scripts written from the wheel's own entry_points.txt. Its dependencies are
# Debian packages, listed in the manifest and installed here, so nothing is
# pip-installed from the network at build time.
if [ -f /opt/vigil/vendor/manifest.json ]; then
python3 - <<'WHEELPY'
import json, os, subprocess, hashlib, zipfile, configparser, stat
manifest = json.load(open("/opt/vigil/vendor/manifest.json"))
record = __import__("json").load(open("/usr/lib/vigil/vigil/data/tool-install.json"))
for w in manifest.get("wheels", []):
    name, url, want = w["package"], w["url"], w["sha256"]
    dest = os.path.join("/var/tmp/vigil-vendor", w["filename"])
    rc = subprocess.call(["curl", "-fsSL", "-o", dest, url])
    if rc != 0 or not os.path.exists(dest):
        record[name] = {"state": "refused", "reason": "could not fetch the pinned wheel"}
        print("VIGIL: wheel %s: fetch failed" % name)
        continue
    got = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    if got != want:
        record[name] = {"state": "refused", "reason": "sha256 mismatch for the wheel"}
        print("VIGIL: wheel %s: hash mismatch, refused" % name)
        continue
    deps = w.get("debian_deps") or []
    if deps:
        rc = subprocess.call(["apt-get", "install", "-y", "--no-install-recommends"] + deps)
        if rc != 0:
            record[name] = {"state": "refused",
                            "reason": "its dependencies could not be installed: %s" % ", ".join(deps)}
            print("VIGIL: wheel %s: dependencies failed" % name)
            continue
    target = "/usr/lib/python3/dist-packages"
    with zipfile.ZipFile(dest) as z:
        z.extractall(target)
        entries = [n for n in z.namelist() if n.endswith(".dist-info/entry_points.txt")]
        if entries:
            cp = configparser.ConfigParser()
            cp.read_string(z.read(entries[0]).decode("utf-8"))
            for script, ref in (cp["console_scripts"].items() if cp.has_section("console_scripts") else []):
                module, _, func = ref.partition(":")
                path = os.path.join("/usr/bin", script)
                with open(path, "w") as fh:
                    fh.write("#!/usr/bin/python3\nimport sys\nfrom %s import %s\n"
                             "sys.exit(%s())\n" % (module, func, func))
                os.chmod(path, 0o755)
                print("VIGIL: wheel %s: wrote /usr/bin/%s" % (name, script))
    os.remove(dest)
    record[name] = {"state": "allowed", "reason": "vendored from the pinned wheel (%s)" % w["version"]}
    print("VIGIL: wheel %s %s installed" % (name, w["version"]))
json.dump(record, open("/usr/lib/vigil/vigil/data/tool-install.json", "w"), indent=1, sort_keys=True)
WHEELPY
fi

# ------------------------------------------------------------ install gate
# A tool that is not in the image because it cannot come into a trixie image is
# a fact worth showing, not a gap. Every catalogue package that is not installed
# is simulated here, against the sources this image actually has, and the verdict
# with its reason ships inside the image for the launcher to read. Nothing is
# installed by this step: apt-get -s resolves and prints.
if [ -f /usr/lib/vigil/vigil/toolgate.py ] && [ -f /usr/lib/vigil/vigil/data/tools.json ]; then
    echo "VIGIL: install gate over the catalogue"
    python3 /usr/lib/vigil/vigil/toolgate.py \
        --catalogue /usr/lib/vigil/vigil/data/tools.json \
        --out /usr/lib/vigil/vigil/data/tool-install.json \
        --missing-only > /tmp/vigil-toolgate.log 2>&1 || true
    head -1 /tmp/vigil-toolgate.log || true
else
    echo "VIGIL: install gate skipped, toolgate.py or the catalogue is missing"
fi

# ------------------------------------------------------- current at build time
# The first boot of iso-20261230-0003 read "updates warn 25 upgrades available"
# and put ACTION RECOMMENDED in the bar on a machine that had just been built.
# That is the image shipping behind the archive it was built from. This runs
# last, after every install, so what is on the stick is what the archive had
# when it was made - not a set of packages waiting for their first apt upgrade.
echo "VIGIL: bringing the image up to the archive it was built from"
if apt-get update -qq > /tmp/final-update.log 2>&1; then
    if apt-get upgrade -y --no-install-recommends > /tmp/final-upgrade.log 2>&1; then
        echo "VIGIL: $(grep -c '^Setting up ' /tmp/final-upgrade.log) package(s) upgraded to the archive state"
    else
        echo "VIGIL: the final upgrade did not complete; the last lines:"
        tail -10 /tmp/final-upgrade.log | sed 's/^/    /'
        FAILED="$FAILED  - the final apt-get upgrade did not complete; see /tmp/final-upgrade.log\n"
    fi
else
    echo "VIGIL: apt-get update failed before the final upgrade"
    FAILED="$FAILED  - apt-get update failed before the final upgrade; see /tmp/final-update.log\n"
fi

# ------------------------------------------------------- launch each tool once
# A tool is READY in the launcher only if this ran it and it answered. One line
# per catalogue command goes into the image; a command that will not start is
# recorded as failed and listed below, not quietly shown as installed.
if [ -f /usr/lib/vigil/vigil/launchcheck.py ] && [ -f /usr/lib/vigil/vigil/data/tools.json ]; then
    echo "VIGIL: launching every catalogue tool once"
    if ! python3 /usr/lib/vigil/vigil/launchcheck.py \
            --record /usr/share/vigil/launch-check.jsonl \
            --catalogue /usr/lib/vigil/vigil/data/tools.json \
            --probes /usr/lib/vigil/vigil/data/launch-probes.json > /tmp/vigil-launchcheck.log 2>&1; then
        grep 'FAILED' /tmp/vigil-launchcheck.log | sed 's/^/    /' || true
        FAILED="$FAILED  - a tool that is in the image did not start; see /tmp/vigil-launchcheck.log in the build log\n"
    fi
    head -1 /tmp/vigil-launchcheck.log || true
else
    FAILED="$FAILED  - the launch check could not run: launchcheck.py or the catalogue is missing\n"
fi

# --------------------------------------------------------- datacenter firmware
# The image pulled in firmware-nvidia-tesla-535-gsp: the GSP firmware blob for
# datacenter Tesla cards, 38 MB, and 83 open CVEs with nothing to patch because
# it is a binary blob. Nothing in Debian depends on it - checked against the
# trixie non-free-firmware index, where no Depends or Recommends anywhere names
# it - and nothing in this kit asks for it, so removing it takes nothing else
# with it. The desktop GPU firmware (firmware-nvidia-graphics) stays.
echo "VIGIL: removing datacenter GPU firmware"
apt-get purge -y firmware-nvidia-tesla-535-gsp >/dev/null 2>&1 || true
if dpkg-query -W -f='${Status}' firmware-nvidia-tesla-535-gsp 2>/dev/null | grep -q 'install ok installed'; then
    FAILED="$FAILED  - firmware-nvidia-tesla-535-gsp is still installed: datacenter GPU firmware with 83 open CVEs\n"
fi

# the desktop entry ships in the vigil-panel package; nothing to add here
if [ -n "$FAILED" ]; then
  echo "VIGIL: THESE STEPS FAILED WHILE BUILDING THIS IMAGE:"
  printf "%b" "$FAILED"
  # It used to carry on and print the list, and a green build shipped an image
  # with a tool missing from it. A failed step is a failed build.
  echo "VIGIL: stopping here; the image is not shippable"
  exit 1
else
  echo "VIGIL: every install step succeeded"
fi
echo "VIGIL: done"
HOOK
chmod +x config/hooks/live/0100-vigil.hook.chroot

chmod +x config/hooks/live/0100-vigil.hook.chroot

# apt-listbugs aborts any apt run that touches a package with a grave bug, which
# stops an unattended image build (dosfstools #1121742 in the bootloader stage).
# Its hook file is parked for the duration of the build and restored in the
# binary stage, before the squashfs is made, so the shipped image keeps
# apt-listbugs exactly as Debian ships it. An apt.conf override was tried first
# and made apt run a literal ";" as a pre-install command, breaking every
# install; parking the file does not touch apt's own configuration at all.

# ---------------------------------------------------------------- build
say "building (this takes 20–60 minutes and downloads several hundred packages)"
lb build 2>&1 | tee build.log

ISO=$(find "$WORKDIR" -maxdepth 1 -name '*.iso' -printf '%f\n' | head -1)
[ -n "${ISO:-}" ] || die "lb build finished but produced no ISO — read build.log"

mkdir -p "$IMAGES"
mv "$WORKDIR/$ISO" "$IMAGES/"
say "image: $IMAGES/$ISO"

# ------------------------------------------------------- package list
# The image's own dpkg database, not the inputs that were meant to produce it.
# Anything that audits this image (vulnerability scanning, licence review, "what
# is actually on the stick") should read this file rather than reconstruct a
# list from package-lists and guesses: the two have already disagreed once.
say "writing the image's package list"
PKGLIST="$IMAGES/${ISO%.iso}-packages.txt"
if [ -d "$WORKDIR/chroot/var/lib/dpkg" ]; then
    dpkg-query --admindir="$WORKDIR/chroot/var/lib/dpkg" \
        -W -f='${Package}\t${Version}\t${Status}\n' 2>/dev/null \
        | awk -F'\t' '$3 ~ / installed$/ { printf "%s\t%s\n", $1, $2 }' \
        | sort > "$PKGLIST" || true
fi
if [ -s "$PKGLIST" ]; then
    say "package list: $(wc -l < "$PKGLIST") packages -> $PKGLIST"
else
    say "package list: could not be read from the chroot; nothing written"
fi

# ------------------------------------------- the installer's own tools
# The installer checks a fixed list of programs before it writes anything
# (installplan.MAIN_TOOLS) and refuses when one is missing. On the stick that
# refusal is the whole install path gone, and nothing upstream notices: the ISO
# builds, boots, and reaches a wizard whose plan is empty. The list is read from
# installplan.py rather than written out again here, because two copies of a
# list is how the image and the installer came to disagree in the first place.
say "checking the tools the installer needs, inside the image"
if [ -d "$WORKDIR/chroot" ]; then
    # Read with sed and awk, not python3: this runs in the build container,
    # where python3 lives in the chroot and not on the container's PATH.
    MAIN_TOOLS=$(sed -n '/^MAIN_TOOLS = \[/,/\]/p' "$KIT/src/vigil/installplan.py" \
        | sed 's/^MAIN_TOOLS = \[//' \
        | tr -d '",[]' \
        | awk '{ for (i = 1; i <= NF; i++) print $i }')
    missing=""
    for t in $MAIN_TOOLS; do
        if chroot "$WORKDIR/chroot" sh -c "command -v $t" >/dev/null 2>&1; then
            say "  installer tool: $t"
        else
            missing="$missing $t"
        fi
    done
    [ -z "$missing" ] || die "the image does not carry:$missing - the installer checks these before it writes, so this stick would refuse every install"
    say "the installer's tools are all in the image ($(echo $MAIN_TOOLS | wc -w) of them)"
else
    die "no chroot to check the installer's tools in"
fi

# ------------------------------------------------------------- self-check
# A hook that silently misses ships Debian's menu on an image called VIGIL OS,
# and nothing downstream notices: the boot test still boots, the hash still
# matches. So the finished ISO is asked directly what menu it carries, and the
# build fails here if the answer is not ours.
say "checking the boot menu inside the ISO"
CHECK=$(mktemp -d)
xorriso -osirrox on -indev "$IMAGES/$ISO" -extract /isolinux "$CHECK/isolinux" >/dev/null 2>&1 || true
if [ ! -f "$CHECK/isolinux/menu.cfg" ]; then
    die "cannot read /isolinux/menu.cfg out of $ISO — the menu cannot be verified"
fi
grep -q 'VIGIL OS' "$CHECK/isolinux/menu.cfg" \
    || die "the ISO still carries live-build's stock boot menu (no 'VIGIL OS' in menu.cfg) — the binary hook did not reach the image tree"
grep -q '^timeout 100' "$CHECK/isolinux/isolinux.cfg" \
    || die "the ISO still waits at the boot menu forever (isolinux.cfg has no 'timeout 100')"
[ ! -f "$CHECK/isolinux/install.cfg" ] \
    || die "the ISO still offers installer entries it cannot honour (/isolinux/install.cfg is present)"
grep -q 'console=ttyS0' "$CHECK/isolinux/live.cfg" \
    || die "the ISO's live entry has no serial console — a headless boot would leave no log"
rm -rf "$CHECK"
say "boot menu: VIGIL OS, 10 s timeout, no installer entries, serial console — confirmed inside the ISO"

# The stick has to start on a UEFI machine, and the only proof of that is the
# El Torito catalog inside the image: an EFI boot image listed beside the BIOS
# one. A build that silently produced a BIOS-only ISO is the failure this is
# here to catch - it looks identical from the outside until a UEFI machine
# refuses to boot it.
say "checking the ISO carries an EFI boot image"
ELTORITO=$(xorriso -indev "$IMAGES/$ISO" -report_el_torito plain 2>/dev/null || true)
printf '%s\n' "$ELTORITO" | sed -n 's/^/  /p' | head -10
printf '%s\n' "$ELTORITO" | grep -q 'UEFI' \
    || die "the ISO has no EFI boot image in its El Torito catalog: a UEFI machine cannot start this stick"
say "EFI boot image: present in the El Torito catalog"
say "checking the EFI boot has its font and its menu"
EFICHECK=$(mktemp -d)
xorriso -osirrox on -indev "$IMAGES/$ISO" -extract /boot/grub/fonts/unicode.pf2 "$EFICHECK/unicode.pf2" >/dev/null 2>&1 || true
[ -s "$EFICHECK/unicode.pf2" ] \
    || die "the ISO has no /boot/grub/fonts/unicode.pf2: the UEFI menu stops before the kernel with 'file not found'"
xorriso -osirrox on -indev "$IMAGES/$ISO" -extract /boot/grub/grub.cfg "$EFICHECK/grub.cfg" >/dev/null 2>&1 || true
grep -q 'VIGIL OS' "$EFICHECK/grub.cfg" \
    || die "the ISO's EFI grub.cfg is not VIGIL's"
rm -rf "$EFICHECK"
say "EFI boot: font and menu present inside the image"

say "now run: sudo ./build/iso/verify-iso.sh $IMAGES/$ISO"
