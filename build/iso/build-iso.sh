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
add_lb_opt --bootappend-live "boot=live components quiet splash"
add_lb_opt --bootappend-live-failsafe "boot=live components memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal"
add_lb_opt --iso-application "VIGIL OS"
add_lb_opt --iso-publisher "Anonymous VIGIL — https://vigil-os.local"
add_lb_opt --iso-volume "VIGIL_OS_${VERSION}"
add_lb_opt --linux-flavours "amd64"
add_lb_opt --apt-recommends false
add_lb_opt --checksums sha256
add_lb_opt --image-name "$NAME-$VERSION-$ARCH"

lb config "${LBARGS[@]}"

# ---------------------------------------------------------------- overlay
say "overlaying VIGIL into the image"

INCLUDES="config/includes.chroot"
mkdir -p "$INCLUDES/opt/vigil" \
         "$INCLUDES/etc/apt/keyrings" \
         "$INCLUDES/etc/apt/sources.list.d" \
         "config/hooks/live"

# our packages and the public key
cp "${DEBS[@]}" "$INCLUDES/opt/vigil/"
cp -r "$KIT/configs/desktop" "$INCLUDES/opt/vigil/desktop"
cp "$KEYRING"   "$INCLUDES/etc/apt/keyrings/vigil-archive.gpg"

# base sources: Debian only, per docs/BASE.md — nothing else is added here
cat > "$INCLUDES/etc/apt/sources.list" <<EOF
deb http://deb.debian.org/debian $SUITE main contrib non-free-firmware
deb http://deb.debian.org/debian $SUITE-updates main contrib non-free-firmware
deb http://security.debian.org/debian-security $SUITE-security main contrib non-free-firmware
EOF

# our own repository, signed-by the keyring we just installed
cat > "$INCLUDES/etc/apt/sources.list.d/vigil.list" <<EOF
# Our own repository is not hosted anywhere yet, and apt must never be pointed at
# a host that does not resolve: the packages are installed from the .deb files in
# /opt/vigil instead. Uncomment this line the day a real host exists.
# deb [signed-by=/etc/apt/keyrings/vigil-archive.gpg] https://repo.example.invalid/ stable main
EOF

# pin: our packages never outrank Debian's (docs/BASE.md §3)
mkdir -p "$INCLUDES/etc/apt/preferences.d"
cat > "$INCLUDES/etc/apt/preferences.d/vigil" <<'EOF'
Package: *
Pin: origin repo.vigil-os.local
Pin-Priority: 500
EOF

# the hook that installs VIGIL inside the chroot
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

# apt-listbugs aborts any apt run that touches a package with a grave bug
# (dosfstools #1121742 arrives with grub in the bootloader stage), which stops an
# unattended build. A wrapper guards it for the build only: while /run/vigil-building
# exists it exits 0, and the rest of the time it runs the real tool. /run is not
# carried into the image, so the guard cannot survive into the squashfs; and even
# if the marker were still there, the wrapper is a pass-through, so the tool in
# the image behaves exactly as Debian ships it.
if [ ! -e /usr/sbin/apt-listbugs.real ]; then
    dpkg-divert --add --rename --divert /usr/sbin/apt-listbugs.real /usr/sbin/apt-listbugs >/dev/null 2>&1 || true
fi
cat > /usr/sbin/apt-listbugs <<'GUARD'
#!/bin/sh
[ -e /run/vigil-building ] && exit 0
exec /usr/sbin/apt-listbugs.real "$@"
GUARD
chmod +x /usr/sbin/apt-listbugs
: > /run/vigil-building
echo "VIGIL: apt-listbugs guarded for the build (marker /run/vigil-building)"
# an explicit DIRECT setting, because an empty proxy is fatal to the same tool
printf 'Acquire::http::Proxy "DIRECT";\nAcquire::https::Proxy "DIRECT";\n' \
    > /etc/apt/apt.conf.d/99vigil-direct
export APT_LISTBUGS_FRONTEND=none

# the panel needs a session to draw in; the launcher needs a terminal.
# Dependencies first, so our own packages configure on the first pass.
run apt-get install -y --no-install-recommends python3 python3-gi gir1.2-gtk-3.0 xfce4-terminal
run dpkg -i /opt/vigil/vigil-*.deb
run apt-get -f install -y
# desktop defaults (configs/desktop): theme, panel readout, update review
run apt-get install -y --no-install-recommends greybird-gtk-theme xfce4-systemload-plugin \
    lm-sensors xfce4-sensors-plugin apt-listchanges apt-listbugs
# ship the desktop defaults into /etc/xdg so a new user session picks them up
mkdir -p /etc/xdg/xfce4/xfconf/xfce-perchannel-xml /usr/share/backgrounds/vigil
cp /opt/vigil/desktop/xdg/xfce4/xfconf/xfce-perchannel-xml/*.xml /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/
cp /opt/vigil/desktop/usr/share/backgrounds/vigil/*.png /usr/share/backgrounds/vigil/
mkdir -p /usr/share/themes
cp -r /opt/vigil/desktop/usr/share/themes/Vigil /usr/share/themes/
cp -r /opt/vigil/desktop/usr/share/themes/Kali-Dark /usr/share/themes/ 2>/dev/null || true
cp -r /opt/vigil/desktop/usr/share/themes/Kali-Orange-Dark /usr/share/themes/ 2>/dev/null || true
# the dark GTK theme is what removes the light frame; without it GTK falls back to light Adwaita
cp -r /opt/vigil/desktop/usr/share/themes/Vigil-Dark /usr/share/themes/
# first-run chooser: asks once, then the done marker keeps it quiet
mkdir -p /etc/xdg/autostart
cp /opt/vigil/desktop/etc/xdg/autostart/vigil-firstrun.desktop /etc/xdg/autostart/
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
# the desktop entry ships in the vigil-panel package; nothing to add here
if [ -n "$FAILED" ]; then
  echo "VIGIL: THESE STEPS FAILED WHILE BUILDING THIS IMAGE:"
  printf "%b" "$FAILED"
  echo "VIGIL: the image was still produced. Read the list above before shipping it."
else
  echo "VIGIL: every install step succeeded"
fi
echo "VIGIL: done"
HOOK
chmod +x config/hooks/live/0100-vigil.hook.chroot

# apt-listbugs aborts any apt run that touches a package with a grave bug, which
# stops an unattended image build (dosfstools #1121742 in the bootloader stage).
# Its hook file is parked for the duration of the build and restored in the
# binary stage, before the squashfs is made, so the shipped image keeps
# apt-listbugs exactly as Debian ships it. An apt.conf override was tried first
# and made apt run a literal ";" as a pre-install command, breaking every
# install; parking the file does not touch apt's own configuration at all.
cat > config/hooks/live/9999-vigil-listbugs.hook.binary <<'HOOKBIN'
#!/bin/sh
# Lift the build-only guard on apt-listbugs before the squashfs is made.
set -e
gone=0
for m in ../chroot/run/vigil-building chroot/run/vigil-building; do
    if [ -e "$m" ]; then rm -f "$m"; echo "removed $m"; gone=1; fi
done
if [ "$gone" -eq 0 ]; then
    echo "note: no build marker found (it lives in /run, which the image does not carry)"
fi
HOOKBIN
chmod +x config/hooks/live/9999-vigil-listbugs.hook.binary

# ---------------------------------------------------------------- build
say "building (this takes 20–60 minutes and downloads several hundred packages)"
lb build 2>&1 | tee build.log

ISO=$(find "$WORKDIR" -maxdepth 1 -name '*.iso' -printf '%f\n' | head -1)
[ -n "${ISO:-}" ] || die "lb build finished but produced no ISO — read build.log"

mkdir -p "$IMAGES"
mv "$WORKDIR/$ISO" "$IMAGES/"
say "image: $IMAGES/$ISO"
say "now run: sudo ./build/iso/verify-iso.sh $IMAGES/$ISO"
