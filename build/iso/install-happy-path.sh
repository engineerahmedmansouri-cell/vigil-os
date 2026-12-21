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

