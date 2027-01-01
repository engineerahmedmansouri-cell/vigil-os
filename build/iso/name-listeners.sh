#!/usr/bin/env bash
# Say who is listening on an installed machine, from the boot that had a NIC.
#
#   name-listeners.sh <work-dir>
#
# The panel reports sockets on all interfaces and cannot say what owns them: an
# ordinary session sees only its own processes. The proof unit written into the
# image by install-boot-and-authenticate.sh runs `ss -ltnp` as root and prints it
# to the serial console, and it re-runs every three minutes, so the machine's
# settled state is the last block in that log, not the first.
set -euo pipefail

W="${1:?the work directory}"
LOG="$W/installed-serial-net.log"

echo "--- who is listening on the installed machine, with a network:"
if [ ! -s "$LOG" ]; then
    echo "::error::no serial log from the networked boot ($LOG)"
    exit 1
fi

# the last dump in the log: everything from the last marker to the end
awk '/=== listening sockets/{buf=""} {buf = buf $0 "\n"} END{printf "%s", buf}' "$LOG" \
    | head -14

if ! grep -q 'LISTEN' "$LOG"; then
    echo "::error::the networked boot printed no listening sockets, so nothing was named"
    exit 1
fi

# and say plainly what was found on every interface, so the next reader does not
# have to parse the table above
echo "--- on every interface:"
grep -oE '0\.0\.0\.0:[0-9]+|\[::\]:[0-9]+' "$LOG" | sort -u | sed 's/^/  /' || true
