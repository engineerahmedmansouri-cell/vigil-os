#!/bin/sh
# VIGIL OS - open Debian's non-free component (needed only for Steam).
# Reversible: the same line without "non-free" restores the default.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
SUITE="${1:-trixie}"
F=/etc/apt/sources.list
[ -f "$F" ] || { echo "no $F"; exit 1; }
cp "$F" "$F.vigil-backup"
sed -i "s|^\(deb http://deb.debian.org/debian $SUITE main.*\)$|\1 non-free|" "$F"
sed -i "s|^\(deb http://deb.debian.org/debian $SUITE-updates main.*\)$|\1 non-free|" "$F"
echo "--- $F now:"; grep -v '^#' "$F"
echo "backup at $F.vigil-backup"
apt-get update
