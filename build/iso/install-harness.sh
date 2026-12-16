#!/usr/bin/env bash
# The disk half of the installer proof, and nothing else.
#
# It builds disk images, records what is on them in a way that can be compared
# later, runs a command against one, and records them again. "The disk was not
# touched" is then bytes and a partition table, not the installer's own claim.
#
# It is deliberately ignorant of the installer: it runs whatever command it is
# given, so it can hold the real installer, a stub, or nothing at all. That is
# why it could be written before the installer arrived.
#
#   install-harness.sh make   <img> <size> [bootloader]
#   install-harness.sh snap   <img> <label>       -> <label>.sfdisk, <label>.sha256
#   install-harness.sh diff   <label-a> <label-b> -> exit 0 identical, 1 different
#   install-harness.sh run    <img> <log> -- <command...>
#
# Every subcommand needs root: it uses loop devices, sfdisk and grub.
set -euo pipefail

die() { echo "harness: $*" >&2; exit 1; }

need_root() {
    [ "$(id -u)" -eq 0 ] || die "this needs root (loop devices and partitioning)"
}

cmd_make() {
    need_root
    local img="$1" size="$2" bootloader="${3:-none}"
    rm -f "$img"
    truncate -s "$size" "$img"
    # one partition, the whole disk, plus a BIOS boot area: the same shape an
    # installer would expect to find on a real machine
    parted -s "$img" mklabel msdos
    parted -s "$img" mkpart primary ext4 1MiB 100%
    parted -s "$img" set 1 boot on
    local loop
    loop=$(losetup --find --show --partscan "$img")
    trap 'losetup -d "$loop" 2>/dev/null || true' RETURN
    mkfs.ext4 -q "${loop}p1"
    if [ "$bootloader" = "bootloader" ]; then
        # someone else's bootloader, so the installer has to replace it rather
        # than leave a machine that boots the old system
        mkdir -p /mnt/vigil-harness
        mount "${loop}p1" /mnt/vigil-harness
        mkdir -p /mnt/vigil-harness/boot/grub
        printf 'set default=0\n' > /mnt/vigil-harness/boot/grub/grub.cfg
        printf 'PRE-EXISTING-BOOTLOADER-MARKER\n' > /mnt/vigil-harness/boot/pre-existing-marker
        umount /mnt/vigil-harness
        grub-install --target=i386-pc --boot-directory=/mnt/vigil-harness/boot "$loop" >/dev/null 2>&1 \
            || echo "harness: grub-install failed; the marker file is the evidence instead"
    fi
    echo "harness: made $img ($size, bootloader=$bootloader)"
}

cmd_snap() {
    need_root
    local img="$1" label="$2"
    sfdisk -d "$img" > "$label.sfdisk" 2>/dev/null || echo "(no partition table)" > "$label.sfdisk"
    sha256sum "$img" | cut -d' ' -f1 > "$label.sha256"
    echo "harness: $label $(cat "$label.sha256" | cut -c1-16)"
}

cmd_diff() {
    local a="$1" b="$2" rc=0
    if ! diff -q "$a.sfdisk" "$b.sfdisk" >/dev/null 2>&1; then
        echo "harness: partition table CHANGED"
        diff -u "$a.sfdisk" "$b.sfdisk" || true
        rc=1
    else
        echo "harness: partition table identical"
    fi
    if [ "$(cat "$a.sha256")" != "$(cat "$b.sha256")" ]; then
        echo "harness: disk bytes CHANGED"
        rc=1
    else
        echo "harness: disk bytes identical"
    fi
    return $rc
}

cmd_run() {
    local img="$1" log="$2"; shift 2
    [ "${1:-}" = "--" ] && shift
    [ "$#" -gt 0 ] || die "run needs a command"
    echo "harness: running: $*"
    set +e
    "$@" > "$log" 2>&1
    local rc=$?
    set -e
    echo "harness: command exited $rc; its own log is $log"
    tail -20 "$log" || true
    return $rc
}

case "${1:-}" in
    make) shift; cmd_make "$@" ;;
    snap) shift; cmd_snap "$@" ;;
    diff) shift; cmd_diff "$@" ;;
    run)  shift; cmd_run  "$@" ;;
    *) die "unknown subcommand '${1:-}' — use make, snap, diff or run" ;;
esac
