#!/bin/sh
# VIGIL OS - Ollama as a separate, held component. Not in Debian: this fetches
# the vendor installer over HTTPS. It is outside Debian and outside our signature.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
printf 'Ollama is NOT from Debian and NOT covered by the VIGIL signature.\nContinue? [y/N] '; read -r a
[ "$a" = y ] || exit 1
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
curl -fsSL https://ollama.com/install.sh -o "$TMP/install.sh"
echo "--- checksum of what was downloaded:"; sha256sum "$TMP/install.sh"
printf 'Run this script? It installs a systemd service and downloads a model runtime. [y/N] '; read -r b
[ "$b" = y ] || exit 1
sh "$TMP/install.sh"
apt-mark hold ollama 2>/dev/null || echo "note: ollama is not a dpkg package; it does not enter apt at all"
