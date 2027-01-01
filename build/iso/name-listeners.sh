#!/usr/bin/env bash
# Say who is listening on an installed machine, from the boot that had a NIC.
#
#   name-listeners.sh <work-dir>
#
# The panel reports sockets on all interfaces and cannot say what owns them: an
# ordinary session sees only its own processes. The proof unit written into the
# image by install-boot-and-authenticate.sh runs `ss -ltnup` as root and writes
# it to /var/log/vigil-listeners.txt, and the workflow mounts the installed disk
# read-only afterwards and copies that file out. The file is the evidence; the
# serial console is only a copy of it that can be cut off mid-table, which is
# exactly what happened in run 53141156064: two rows in, a journal line took
# over the console and the rest of the table was never captured.
set -euo pipefail

W="${1:?the work directory}"
FILE="$W/vigil-listeners.txt"
LOG="$W/installed-serial-net.log"

# The listing is on the installed disk, so take it out of the disk. Read-only,
# noload, detached again whatever happens: this runs after the VM has stopped and
# must not leave a loop device behind for the next step.
extract_from_image() {
    IMG="$W/install.img"
    [ -f "$IMG" ] || return 1
    for l in $(sudo losetup -j "$IMG" | cut -d: -f1); do sudo losetup -d "$l" || true; done
    sudo losetup -fP "$IMG" || return 1
    LOOP=$(losetup -j "$IMG" | cut -d: -f1)
    MNT=$(mktemp -d)
    found=0
    # Not p1: a BIOS install puts the BIOS boot partition there and the root on
    # p2, which is why the first attempt died with "wrong fs type" on loop0p1.
    # Every partition is tried and the one that carries the file wins.
    for part in "$LOOP"p*; do
        if sudo mount -o ro,noload "$part" "$MNT" 2>/dev/null; then
            if sudo test -s "$MNT/var/log/vigil-listeners.txt"; then
                sudo cp "$MNT/var/log/vigil-listeners.txt" "$FILE"
                sudo chown "$(id -u):$(id -g)" "$FILE"
                echo "--- took /var/log/vigil-listeners.txt off $part"
                found=1
            fi
            sudo umount "$MNT" || true
            [ "$found" -eq 1 ] && break
        fi
    done
    if [ "$found" -eq 0 ]; then
        echo "::warning::no /var/log/vigil-listeners.txt on any partition of the installed disk"
    fi
    rmdir "$MNT" 2>/dev/null || true
    sudo losetup -d "$LOOP" 2>/dev/null || true
}

[ -s "$FILE" ] || extract_from_image || true

if [ -s "$FILE" ]; then
    echo "--- the listing, read from the installed disk itself ($FILE):"
    sed 's/\r$//' "$FILE" | head -40
    if ! grep -qE '^(LISTEN|UNCONN)' "$FILE"; then
        echo "::error::the listing on the installed disk holds no sockets at all"
        exit 1
    fi
    echo "--- every socket on all interfaces, with its owner:"
    sed 's/\r$//' "$FILE" | awk '/^(LISTEN|UNCONN)/ && ($4 ~ /^(0\.0\.0\.0|\*|\[::\]):/ || $5 ~ /^(0\.0\.0\.0|\*|\[::\]):/) {print "  " $0}' || true
    echo "--- the process behind each port:"
    grep -oE 'users:\(\("[^"]+",pid=[0-9]+' "$FILE" | sort -u | sed 's/^/  /' || true
    exit 0
fi

echo "--- no listing file on the installed disk, falling back to the serial console"
if [ ! -s "$LOG" ]; then
    echo "::error::no serial log from the networked boot ($LOG)"
    exit 1
fi

BLOCK=$(awk '/=== listening sockets/{buf=""} {buf = buf $0 "\n"} END{printf "%s", buf}' "$LOG")
printf '%s' "$BLOCK" | sed 's/\r$//' | head -20

if ! printf '%s' "$BLOCK" | grep -q '^LISTEN'; then
    echo "::error::the networked boot printed no listening sockets, so nothing was named"
    exit 1
fi

# A table whose last row is a socket is complete; a table whose last row is a
# journal line was interrupted, and the ports that matter may be the ones that
# were never printed.
LAST=$(printf '%s' "$BLOCK" | sed 's/\r$//' | grep -vE '^\s*$' | tail -1)
if ! printf '%s' "$LAST" | grep -qE '^(LISTEN|UNCONN|State)'; then
    echo "::warning::the serial table was cut off (last line: ${LAST:0:60}) - treat it as incomplete"
fi
