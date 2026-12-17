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

sudo bash -euxo pipefail -c '
    KIT="$1"; W="$2"
    T="$W/host-trace"
    echo "start $(date -Is)" > "$T"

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
