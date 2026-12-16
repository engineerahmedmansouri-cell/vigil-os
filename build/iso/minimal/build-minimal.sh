#!/bin/sh
# VIGIL OS - build the minimal Debian trixie root filesystem.
#
# This is the smallest image that still has the VIGIL desktop and the VIGIL
# packages. It is a debootstrap build, not a live ISO: the live ISO path is
# build/iso/build-iso.sh.
#
# Written for a machine with root and network. It refuses to run anywhere else
# and says exactly what is missing.
set -eu

SUITE=trixie
ARCH=${ARCH:-amd64}
MIRROR=${MIRROR:-http://deb.debian.org/debian}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT_DIR=${ROOT_DIR:-$HERE/root}
REPO=$(cd "$HERE/../../out/repo" && pwd)
KEYRING=$REPO/vigil-archive-keyring.gpg
LIST=$HERE/packages-minimal.txt

die() { printf 'build-minimal: %s\n' "$*" >&2; exit 1; }

# --check: validate every input without needing root, so the whole plan can be
# inspected on any machine before it is run for real.
if [ "${1:-}" = "--check" ]; then
    printf 'root:        %s\n' "$(id -un) (uid $(id -u)) - $( [ "$(id -u)" -eq 0 ] && echo ok || echo 'not root: the real run will refuse here' )"
    for c in debootstrap chroot apt-get gpgv; do
        printf 'tool %-12s %s\n' "$c" "$(command -v "$c" 2>/dev/null || echo MISSING)"
    done
    printf 'repo:        %s\n' "$REPO"
    printf 'keyring:     %s %s\n' "$KEYRING" "$( [ -f "$KEYRING" ] && echo present || echo MISSING )"
    printf 'packages:    %s\n' "$(ls "$REPO"/pool/main/v/vigil-*.deb 2>/dev/null | wc -l) VIGIL debs"
    printf 'list:        %s %s entries\n' "$LIST" "$(grep -vcE '^\s*(#|$)' "$LIST" 2>/dev/null || echo 0)"
    for f in xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml \
             usr/share/backgrounds/vigil/wallpaper-1920x1080.png \
             usr/share/themes/Vigil/xfwm4/themerc \
             usr/share/vigil/dock/terminal.desktop \
             usr/local/bin/vigil-sysread \
             etc/firefox-esr/policies.json \
             etc/apt/apt.conf.d/51vigil-review.conf; do
        src="$HERE/../../../configs/desktop/$f"
        printf 'desktop %-58s %s\n' "$f" "$( [ -f "$src" ] && echo present || echo MISSING )"
    done
    exit 0
fi

# ---- 1. what this machine must be -------------------------------------
[ "$(id -u)" -eq 0 ] || die "needs root: debootstrap and chroot both require it. Re-run with sudo."
for c in debootstrap chroot apt-get gpgv; do
    command -v "$c" >/dev/null 2>&1 || die "missing $c - install debootstrap, apt, gnupg"
done
[ -f "$KEYRING" ] || die "no $KEYRING - run build/build-packages.sh and build/sign-repo.sh first"
[ -f "$LIST" ]    || die "no package list at $LIST"
DEBS=$(ls "$REPO"/pool/main/v/vigil-*.deb 2>/dev/null || true)
[ -n "$DEBS" ]    || die "no VIGIL packages in $REPO/pool/main/v"

# ---- 2. bootstrap -----------------------------------------------------
if [ -d "$ROOT_DIR" ]; then
    die "$ROOT_DIR already exists - remove it or set ROOT_DIR to a fresh path"
fi
mkdir -p "$ROOT_DIR"
printf 'build-minimal: bootstrapping %s/%s into %s\n' "$SUITE" "$ARCH" "$ROOT_DIR"
debootstrap --arch="$ARCH" --variant=minbase --include=ca-certificates,gnupg \
    "$SUITE" "$ROOT_DIR" "$MIRROR"

# ---- 3. sources, key, our repository ----------------------------------
cat > "$ROOT_DIR/etc/apt/sources.list" <<SRC
deb $MIRROR $SUITE main contrib non-free-firmware
deb $MIRROR $SUITE-updates main contrib non-free-firmware
deb http://security.debian.org/debian-security $SUITE-security main contrib non-free-firmware
SRC
mkdir -p "$ROOT_DIR/etc/apt/keyrings" "$ROOT_DIR/opt/vigil"
cp "$KEYRING" "$ROOT_DIR/etc/apt/keyrings/vigil-archive.gpg"
cp $DEBS "$ROOT_DIR/opt/vigil/"
cat > "$ROOT_DIR/etc/apt/sources.list.d/vigil.list" <<SRC
deb [signed-by=/etc/apt/keyrings/vigil-archive.gpg] file:///opt/vigil/ ./
SRC
mkdir -p "$ROOT_DIR/etc/apt/preferences.d"
cat > "$ROOT_DIR/etc/apt/preferences.d/vigil" <<'PIN'
Package: *
Pin: origin ""
Pin-Priority: 500
PIN

# ---- 4. packages ------------------------------------------------------
PKGS=$(grep -vE '^\s*(#|$)' "$LIST" | tr '\n' ' ')
printf 'build-minimal: installing %s packages\n' "$(echo $PKGS | wc -w)"
chroot "$ROOT_DIR" /bin/sh -c "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $PKGS"

# ---- 5. VIGIL itself --------------------------------------------------
chroot "$ROOT_DIR" /bin/sh -c 'dpkg -i /opt/vigil/vigil-*.deb || apt-get -f install -y'
mkdir -p "$ROOT_DIR/etc/xdg/xfce4/xfconf/xfce-perchannel-xml" "$ROOT_DIR/usr/share/backgrounds/vigil" "$ROOT_DIR/usr/share/themes"
cp "$HERE"/../../desktop/xdg/xfce4/xfconf/xfce-perchannel-xml/*.xml "$ROOT_DIR/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/"
cp "$HERE"/../../desktop/usr/share/backgrounds/vigil/*.png "$ROOT_DIR/usr/share/backgrounds/vigil/"
cp -r "$HERE"/../../desktop/usr/share/themes/Vigil "$ROOT_DIR/usr/share/themes/"
cp -r "$HERE"/../../desktop/usr/share/vigil "$ROOT_DIR/usr/share/vigil"
cp "$HERE"/../../desktop/usr/local/bin/vigil-sysread "$ROOT_DIR/usr/local/bin/vigil-sysread"
cp "$HERE"/../../desktop/etc/firefox-esr/policies.json "$ROOT_DIR/etc/firefox-esr/policies.json"
cp "$HERE"/../../desktop/etc/apt/apt.conf.d/51vigil-review.conf "$ROOT_DIR/etc/apt/apt.conf.d/"

# ---- 6. report --------------------------------------------------------
SIZE=$(du -sh "$ROOT_DIR" | cut -f1)
printf 'build-minimal: done, %s in %s\n' "$SIZE" "$ROOT_DIR"
printf 'build-minimal: this is a root filesystem, not an image. To make one:\n'
printf '  tar -C %s -cJf vigil-minimal.tar.xz .\n' "$ROOT_DIR"
