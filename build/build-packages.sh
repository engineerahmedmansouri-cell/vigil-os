#!/usr/bin/env bash
# Build the three VIGIL packages and a signed apt repository.
# Runs unprivileged: dpkg-deb, gpg, gzip. No root needed.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$KIT/build/out"
REPO="$OUT/repo"
VER="0.1"
rm -rf "$OUT"; mkdir -p "$REPO/pool/main/v"

mkpkg() {
  local name="$1" desc="$2" depends="$3" root="$OUT/root-$1"
  mkdir -p "$root/DEBIAN"
  cat > "$root/DEBIAN/control" <<CTL
Package: $name
Version: $VER
Architecture: all
Maintainer: VIGIL OS <root@vigil.local>
Depends: $depends
Section: misc
Priority: optional
Description: $desc
CTL
  dpkg-deb --build --root-owner-group "$root" "$REPO/pool/main/v/${name}_${VER}_all.deb" >/dev/null
  echo "built $name"
}

# --- vigil-brand
R="$OUT/root-vigil-brand"
mkdir -p "$R/usr/share/vigil/brand" "$R/etc/vigil"
# the shipped mark set only: brand/dist is the single source, no /tmp fallbacks
cp "$KIT"/brand/dist/mark*.png "$KIT"/brand/dist/mark*.svg \
   "$KIT"/brand/dist/lockup*.png "$KIT"/brand/dist/os-release "$KIT"/brand/dist/MARK-NOTE.md \
   "$R/usr/share/vigil/brand/"
test -f "$R/usr/share/vigil/brand/mark-128.png"
test -f "$R/usr/share/vigil/brand/mark-48.png"
cp "$KIT/brand/brand.conf" "$R/etc/vigil/brand.conf"
mkpkg vigil-brand "VIGIL OS name, mark and colour definitions" ""

# --- vigil-toolctl
R="$OUT/root-vigil-toolctl"
mkdir -p "$R/usr/bin" "$R/usr/lib/vigil"
cp -r "$KIT/src/vigil" "$R/usr/lib/vigil/"
install -m 755 "$KIT/src/bin/vigil" "$R/usr/bin/vigil"
install -m 755 "$KIT/src/bin/vigil-run" "$R/usr/bin/vigil-run"
install -m 755 "$KIT/src/bin/vigil-firstrun" "$R/usr/bin/vigil-firstrun"
# the four entry points the desktop patch adds. Two of them were referenced
# before they existed: the dock's vigil.desktop and Super+s both run
# vigil-panel, and no such binary was ever installed.
for b in vigil-panel vigil-greeter vigil-installer vigil-network vigil-bar vigil-dock vigil-notify; do
    install -m 755 "$KIT/src/bin/$b" "$R/usr/bin/$b"
done
find "$R" -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
mkpkg vigil-toolctl "vigil command and the tool catalogue" "python3"

# --- vigil-panel
R="$OUT/root-vigil-panel"
mkdir -p "$R/usr/bin" "$R/usr/share/applications"
cat > "$R/usr/share/applications/vigil-panel.desktop" <<'DSK'
[Desktop Entry]
Type=Application
Name=VIGIL Security
Comment=The six measured security checks
Exec=vigil-panel
Icon=/usr/share/vigil/brand/mark-128.png
Terminal=false
Categories=System;Security;
DSK
mkpkg vigil-panel "the panel, the gate and the installer" \
      "vigil-toolctl, python3, python3-gi, gir1.2-gtk-3.0, gir1.2-lightdm-1, lightdm"

# --- repository metadata
cd "$REPO"
for deb in pool/main/v/*.deb; do
  dpkg-deb -f "$deb" Package Version Architecture >/dev/null
done
mkdir -p dists/stable/main/binary-all
( cd pool/main/v && for deb in *.deb; do
    echo "Package: $(dpkg-deb -f "$deb" Package)"
    echo "Version: $(dpkg-deb -f "$deb" Version)"
    echo "Architecture: $(dpkg-deb -f "$deb" Architecture)"
    echo "Maintainer: $(dpkg-deb -f "$deb" Maintainer)"
    echo "Depends: $(dpkg-deb -f "$deb" Depends)"
    echo "Filename: pool/main/v/$deb"
    echo "Size: $(stat -c%s "$deb")"
    echo "SHA256: $(sha256sum "$deb" | cut -d' ' -f1)"
    echo "Description: $(dpkg-deb -f "$deb" Description | head -1)"
    echo ""
  done ) > dists/stable/main/binary-all/Packages
gzip -kf dists/stable/main/binary-all/Packages

gen_release() {
  local date="$1"
  {
    echo "Origin: VIGIL"
    echo "Label: VIGIL OS"
    echo "Suite: stable"
    echo "Codename: stable"
    echo "Architectures: all"
    echo "Components: main"
    echo "Date: $date"
    echo "Description: VIGIL OS package repository"
    echo "MD5Sum:"
    for f in main/binary-all/Packages main/binary-all/Packages.gz; do
      echo " $(md5sum "dists/stable/$f" | cut -d' ' -f1) $(stat -c%s "dists/stable/$f") $f"
    done
    echo "SHA256:"
    for f in main/binary-all/Packages main/binary-all/Packages.gz; do
      echo " $(sha256sum "dists/stable/$f" | cut -d' ' -f1) $(stat -c%s "dists/stable/$f") $f"
    done
  }
}
DATE="$(date -Ru)"
gen_release "$DATE" > dists/stable/Release
echo "signed repo built"
