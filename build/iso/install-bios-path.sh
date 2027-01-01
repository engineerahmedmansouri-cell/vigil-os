#!/usr/bin/env bash
# Install onto a disk for a machine that boots by BIOS, and check the disk is
# what such a machine needs.
#
#   install-bios-path.sh <kit> <work-dir>
#
# The UEFI path has its own proof. This one exists because docs/HARDWARE.md
# admitted for weeks that the installed disk booted on UEFI only: a machine with
# legacy firmware could start the stick, run the whole install, read the
# installer say the machine was written and ready to boot, and then not start it.
# The installer now asks which firmware it is running under and writes that
# bootloader. This proves the BIOS half, on a disk, with the same plan and
# executor the window calls.
#
# The disk checks here are the ones that can be made from outside the machine.
# Whether it actually starts is answered by install-boot-and-authenticate.sh with
# FIRMWARE=bios, which boots this same image with QEMU's own BIOS.
set -euo pipefail

KIT="${1:?the kit directory}"
W="${2:?the work directory}"
mkdir -p "$W"

T="$W/host-trace"
echo "start $(date -Is) uid=$(id -u)" > "$T"

sudo bash -euxo pipefail -c '
    KIT="$1"; W="$2"; T="$W/host-trace"
    if ! bash "$KIT/build/build-packages.sh" >"$W/build-packages.log" 2>&1; then
        echo "::error::build-packages.sh failed; the tail of its log follows"
        tail -30 "$W/build-packages.log"
        exit 1
    fi
    cd "$W"
    rm -f install.img install.log
    truncate -s 12G install.img
    LOOP=$(losetup --find --show --partscan install.img)
    echo "loop: $LOOP" >> "$T"
    echo "loop: $LOOP"
    set +e
    PYTHONUNBUFFERED=1 python3 "$KIT/build/iso/install-drive.py" \
        --disk "$LOOP" --tree "$KIT" --confirm "$(basename "$LOOP")" \
        --firmware bios \
        --debs-dir "$KIT/build/out/repo/pool/main/v" \
        --log "$W/install.log"
    rc=$?
    set -e
    echo "installer-exit=$rc" >> "$T"
    echo "installer-exit=$rc"
    losetup -d "$LOOP" || true
    exit "$rc"
' _ "$KIT" "$W"

echo "install trace:"; cat "$W/host-trace" || true

fail=0

# 1. the run reached the bootloader and did not stop before it
if grep -q '== Write the bootloader' "$W/install.log" 2>/dev/null; then
    echo "ok: the install reached the bootloader"
else
    echo "::error::the installer never reached the bootloader; its log says:"
    tail -20 "$W/install.log" 2>/dev/null || echo "  (no log)"
    exit 1
fi

# 2. the bootloader it wrote is the BIOS one, not the EFI one
if grep -q -- '--target=i386-pc' "$W/install.log" 2>/dev/null; then
    echo "ok: grub-install ran for i386-pc, which is the BIOS target"
else
    echo "::error::the install never ran grub-install --target=i386-pc; a BIOS machine cannot start this disk"
    grep -a 'grub-install' "$W/install.log" | tail -5 || true
    fail=1
fi

# 3. the disk has a partition for GRUB's second stage, of the right type
if sudo sgdisk -i 1 "$W/install.img" 2>/dev/null | grep -q 'BIOS boot'; then
    echo "ok: partition 1 is a BIOS boot partition (ef02)"
else
    echo "::error::partition 1 is not a BIOS boot partition, so core.img has nowhere to live"
    sudo sgdisk -p "$W/install.img" 2>&1 | head -12
    fail=1
fi

# 4. and it is not empty: core.img is tens of kilobytes, and a partition of
#    zeros is a partition nothing was written to
FIRST=$(sudo sgdisk -i 1 "$W/install.img" 2>/dev/null \
        | awk '/First sector:/{print $3; exit}')
if [ -n "${FIRST:-}" ]; then
    BYTES=$(sudo dd if="$W/install.img" bs=512 skip="$FIRST" count=2048 2>/dev/null \
            | tr -d '\0' | wc -c)
    if [ "${BYTES:-0}" -gt 1000 ]; then
        echo "ok: the BIOS boot partition carries $BYTES bytes of GRUB's second stage"
    else
        echo "::error::the BIOS boot partition is empty ($BYTES bytes): nothing was written there"
        fail=1
    fi
else
    echo "::error::could not read partition 1's first sector"
    fail=1
fi

# 5. the MBR carries boot code, which is what the firmware jumps to first
MBR=$(sudo dd if="$W/install.img" bs=440 count=1 2>/dev/null | tr -d '\0' | wc -c)
SIG=$(sudo dd if="$W/install.img" bs=1 skip=510 count=2 2>/dev/null | od -An -tx1 | tr -d ' \n')
if [ "${MBR:-0}" -gt 100 ] && [ "$SIG" = "55aa" ]; then
    echo "ok: the MBR carries $MBR bytes of boot code and the 0x55AA signature"
else
    echo "::error::the MBR is not a boot sector (code $MBR bytes, signature $SIG)"
    fail=1
fi

# 6. and the installed system has a grub configuration to hand over to
START=$(sudo sfdisk -d "$W/install.img" 2>/dev/null \
        | awk -F'[=,]' '/img2[[:space:]]*:/ {gsub(/[[:space:]]/,"",$2); print $2; exit}')
if [ -n "${START:-}" ]; then
    ROOTDEV=$(sudo losetup --find --show --offset $((START * 512)) "$W/install.img")
    sudo mkdir -p /mnt/vigil-bios-root
    if sudo mount -o ro "$ROOTDEV" /mnt/vigil-bios-root; then
        if sudo test -s /mnt/vigil-bios-root/boot/grub/grub.cfg; then
            echo "ok: the root partition carries /boot/grub/grub.cfg"
        else
            echo "::error::no grub.cfg on the installed root, so GRUB would stop at a prompt"
            fail=1
        fi
        if sudo test -s /mnt/vigil-bios-root/boot/grub/i386-pc/normal.mod; then
            echo "ok: the i386-pc modules are on the installed root"
        else
            echo "::error::the installed root has no i386-pc modules: grub-pc-bin did not go on"
            fail=1
        fi
        sudo umount /mnt/vigil-bios-root
    else
        echo "::error::could not mount the installed root read-only"
        fail=1
    fi
    sudo losetup -d "$ROOTDEV" || true
else
    echo "::error::no root partition on the installed disk"
    fail=1
fi

if [ "$fail" -ne 0 ]; then
    echo "::error::the BIOS install path is not sound; the disk is not bootable by BIOS"
    exit 1
fi
echo "the BIOS disk is written the way a BIOS machine needs it"
