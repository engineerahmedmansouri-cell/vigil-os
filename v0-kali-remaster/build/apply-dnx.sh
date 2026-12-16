#!/usr/bin/env bash
## Dark Nexus OS — put this overlay on top of the official Kali live-build scripts
## Run it from a Kali (or Debian/Ubuntu) machine, NOT from Windows.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${WORK:-$HOME/dnx-build}"

echo "[1/5] installing build dependencies (asks for your password)"
sudo apt update
sudo apt install -y git live-build cdebootstrap curl

echo "[2/5] fetching the official Kali live build scripts into $WORK/kali-live"
mkdir -p "$WORK"
if [ ! -d "$WORK/kali-live/.git" ]; then
  git clone --depth 1 https://gitlab.com/kalilinux/build-scripts/kali-live.git "$WORK/kali-live"
else
  git -C "$WORK/kali-live" pull --ff-only
fi

echo "[3/5] copying the Dark Nexus overlay in"
cp -r "$HERE/kali-config/." "$WORK/kali-live/kali-config/"
install -Dm644 "$HERE/../branding/wallpaper-1920x1080.png" \
  "$WORK/kali-live/kali-config/common/includes.chroot/usr/share/backgrounds/dnx/dnx-wallpaper.png"
chmod 755 "$WORK/kali-live/kali-config/common/hooks/live/dnx-branding.chroot"
chmod 755 "$WORK/kali-live/kali-config/common/includes.chroot/usr/local/bin/dnx"

echo "[4/5] checking the overlay landed where it should"
for f in kali-config/common/package-lists/dnx-tools.list.chroot \
         kali-config/common/hooks/live/dnx-branding.chroot \
         kali-config/variant-xfce/package-lists/kali.list.chroot \
         kali-config/common/includes.chroot/usr/share/backgrounds/dnx/dnx-wallpaper.png ; do
  if [ -e "$WORK/kali-live/$f" ]; then echo "   ok  $f"; else echo "   MISSING $f"; exit 1; fi
done

echo "[5/5] building. 30-60 minutes. do not close the terminal."
cd "$WORK/kali-live"
./build.sh --variant xfce --verbose

echo
echo "done. your ISO:"
find "$WORK/kali-live/images" -name '*.iso' -printf '  %p  (%s bytes)\n'
