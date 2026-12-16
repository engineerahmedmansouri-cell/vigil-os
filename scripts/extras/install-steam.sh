#!/bin/sh
# VIGIL OS - Steam as a separate, held component.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
grep -q 'non-free' /etc/apt/sources.list || { echo "run enable-nonfree.sh first"; exit 1; }
printf 'Install steam-installer from Debian non-free? [y/N] '; read -r a
[ "$a" = y ] || exit 1
apt-get install -y --no-install-recommends steam-installer
apt-mark hold steam-installer
echo "held: $(apt-mark showhold | tr '\n' ' ')"
