#!/usr/bin/env bash
# The installer's happy path, run for real against a 12 GB image file.
#
# It used to run inside `docker run --privileged debian:trixie`, to match the
# container the ISO is built in. Install tests 21, 22 and 23 all ended that
# container two seconds after the loop device was named - with a trace on /work
# that stopped at exactly that line, no output, and an exit status of zero - so
# the proof spent three runs measuring the container rather than the installer.
# The installer is the thing under test: it runs on the runner now, under sudo,
# with the tools the workflow already asserts are present.
#
#   install-happy-path.sh <kit> <work-dir>
#
# It installs into a 12 GB image with the installer's own plan and executor,
# which is the same code the window calls. The disk is thrown away with the job.
set -euo pipefail

KIT="${1:?the kit directory}"
W="${2:?the work directory}"
mkdir -p "$W"

# the trace starts here, outside sudo, so a sudo that never gets going is not
# an empty file with no explanation (install test 26)
T="$W/host-trace"
echo "start $(date -Is) uid=$(id -u)" > "$T"
echo "running: sudo bash install-happy-path inner" >> "$T"

sudo bash -euxo pipefail -c '
    KIT="$1"; W="$2"
    T="$W/host-trace"
    echo "inside sudo $(date -Is)" >> "$T"

    # the plan refuses without the VIGIL packages, because an installed machine
    # with our configuration and none of our programs has no panel, no greeter
    # and no login screen
    if ! bash "$KIT/build/build-packages.sh" >"$W/build-packages.log" 2>&1; then
        echo "::error::build-packages.sh failed; the tail of its log follows"
        tail -30 "$W/build-packages.log"
        exit 1
    fi
    ls -l "$KIT"/build/out/repo/pool/main/v/*.deb
    echo "packages built" >> "$T"

    cd "$W"
    rm -f install.log install-ran
    truncate -s 12G install.img

    # A disk that already carries someone else bootloader. The installer must
    # replace it, not leave a machine that boots the old system. The workflow
    # header has claimed this case since it was written and never ran it: the
    # job made a foreign.img and installed to a blank one. The disk is prepared
    # here, on the image the install actually uses, so the claim and the run are
    # the same thing.
    FLOOP=$(losetup --find --show --partscan install.img)
    parted -s "$FLOOP" mklabel gpt
    parted -s "$FLOOP" mkpart ESP fat32 1MiB 100MiB
    sgdisk --typecode=1:ef00 "$FLOOP" >/dev/null 2>&1 || true
    mkfs.vfat -F32 -n FOREIGN "${FLOOP}p1" >/dev/null
    # mount first, then make the directories: a mount hides whatever was under
    # it, so a mkdir before the mount leaves the mounted filesystem empty.
    mkdir -p /mnt/foreign-esp
    mount "${FLOOP}p1" /mnt/foreign-esp
    mkdir -p /mnt/foreign-esp/EFI/BOOT
    # No single quotes in here: this whole block is one single-quoted argument to
    # bash -c, and an apostrophe ends it. That is exactly how the container step
    # in build-iso.yml broke once.
    echo "SOMEONE ELSE BOOTLOADER" > /mnt/foreign-esp/EFI/BOOT/BOOTX64.EFI
    echo "keep-me" > /mnt/foreign-esp/KEEP-ME.txt
    umount /mnt/foreign-esp
    losetup -d "$FLOOP"
    echo "foreign bootloader written to install.img" >> "$T"

    LOOP=$(losetup --find --show --partscan install.img)
    echo "loop: $LOOP" >> "$T"
    echo "loop: $LOOP"

    echo "running the installer against $LOOP" >> "$T"
    echo "running the installer against $LOOP"
    PYTHONUNBUFFERED=1 python3 "$KIT/build/iso/install-drive.py" \
        --disk "$LOOP" --tree "$KIT" --confirm "$(basename "$LOOP")" \
        --debs-dir "$KIT/build/out/repo/pool/main/v" \
        --log "$W/install.log"
    rc=$?
    echo "installer-exit=$rc" >> "$T"
    echo "installer-exit=$rc"
    losetup -d "$LOOP" || true
    exit "$rc"
' _ "$KIT" "$W"
echo "sudo exit=$?" >> "$T"

# the proof, on the host, after the installer has run: the trace says where it
# got to, the status file says how it ended, and the log has to say it finished.
# install test 21 passed the step with no log and no installer output at all.
if [ -f "$W/host-trace" ]; then echo "install trace:"; cat "$W/host-trace"; fi
# The evidence, not the bookkeeping: install test 27 completed all eight steps -
# its log ends with the bootloader's last umount and the step log says "driver:
# finished" - and failed only because this check read the wrong file. What is
# checked now is what the install produced: a disk with the root partition on
# it, and a log that reached the bootloader.
if ! grep -q '== Write the bootloader' "$W/install.log" 2>/dev/null; then
    echo "::error::the installer never reached the bootloader; its log says:"
    tail -20 "$W/install.log" 2>/dev/null || echo "  (no log)"
    exit 1
fi
if ! sudo sfdisk -d "$W/install.img" 2>/dev/null | grep -q 'img2'; then
    echo "::error::install.img has no root partition after the install"
    exit 1
fi
echo "the install reached the bootloader and the disk is partitioned"

# The foreign bootloader is gone, and it is gone because the installer made its
# own table rather than adding to the old one: the partition names are VIGIL's,
# and the ESP no longer carries the file the foreign system left on it.
if sudo sfdisk -d "$W/install.img" 2>/dev/null | grep -q 'name="VIGIL-EFI"'; then
    echo "ok: the partition table is VIGIL's, not the foreign one"
else
    echo "::error::the disk still carries the foreign partition table"
    sudo sfdisk -d "$W/install.img" 2>&1 | head -10
    exit 1
fi
ESPSTART=$(sudo sfdisk -d "$W/install.img" 2>/dev/null \
           | awk -F'[=,]' '/img1[[:space:]]*:/ {gsub(/[[:space:]]/,"",$2); print $2; exit}')
if [ -z "$ESPSTART" ]; then
    echo "::error::no EFI partition on the installed disk, so the foreign file cannot be checked"
    exit 1
fi
# Absolute path: this runs in the outer shell, whose working directory is not
# the work directory. A relative install.img made losetup fail here, and the
# failure was read as "the check could not run" instead of "the disk is wrong".
if ! ESPDEV=$(sudo losetup --find --show --offset $((ESPSTART * 512)) "$W/install.img" 2>&1); then
    echo "::error::could not attach the EFI partition to check it: $ESPDEV"
    exit 1
fi
sudo mkdir -p /mnt/vigil-esp
if ! sudo mount -o ro "$ESPDEV" /mnt/vigil-esp; then
    echo "::error::could not mount the EFI partition read-only, so the foreign file is unchecked"
    sudo losetup -d "$ESPDEV" || true
    exit 1
fi
if sudo test -f /mnt/vigil-esp/KEEP-ME.txt; then
    echo "::error::the foreign system's files are still on the EFI partition"
    sudo umount /mnt/vigil-esp; sudo losetup -d "$ESPDEV" || true
    exit 1
fi
echo "ok: the foreign bootloader's own file is gone from the EFI partition"
sudo umount /mnt/vigil-esp
sudo losetup -d "$ESPDEV" || true

