#!/bin/sh
# VIGIL OS - install DaVinci Resolve from a file the user downloaded himself.
# Blackmagic requires a manual download and an EULA acceptance; nothing here
# fetches it, and nothing here accepts the EULA on his behalf.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
FILE="${1:-}"
[ -n "$FILE" ] && [ -f "$FILE" ] || { echo "usage: $0 /path/to/DaVinci_Resolve_*_Linux.zip"; exit 1; }
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
case "$FILE" in
  *.zip) unzip -q "$FILE" -d "$TMP" ;;
  *.run) cp "$FILE" "$TMP/installer.run"; chmod +x "$TMP/installer.run"; ;;
  *) echo "expected a .zip or .run from Blackmagic"; exit 1 ;;
esac
RUN=$(find "$TMP" -maxdepth 2 -name '*.run' -type f | head -1)
[ -n "$RUN" ] || { echo "no installer inside $FILE"; exit 1; }
echo "installer: $RUN"
printf 'This is Blackmagic'"'"'s proprietary installer; installing it means accepting their EULA.\nContinue? [y/N] '; read -r a
[ "$a" = y ] || exit 1
chmod +x "$RUN"
SKIP_PACKAGE_CHECK=1 "$RUN"
echo "done. DaVinci Resolve is outside Debian and outside the VIGIL signature."
