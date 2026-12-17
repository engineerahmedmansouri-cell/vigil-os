#!/usr/bin/env bash
# The installer's happy path, run inside the trixie container the image is built
# in. Called by .github/workflows/install-test.yml; kept out of the workflow
# because it was inline there and a comment with an apostrophe in it ended the
# container's quoted string, so the runner executed the rest of the container's
# script itself. A script in a file cannot be quoted twice.
#
#   install-happy-path.sh <kit> <work-dir>
#
# It installs into a 12 GB image with the installer's own plan and executor,
# which is the same code the window calls. The disk is thrown away with the job.
set -euo pipefail

KIT="${1:?the kit directory}"
W="${2:?the work directory}"
mkdir -p "$W"

docker pull debian:trixie >/dev/null

# the same container shape the ISO build uses: privileged, because a loop
# device, a mount and a chroot are what installing actually is
docker run --rm --privileged \
    -v "$KIT:/kit" -v "$W:/work" -w /work \
    debian:trixie bash -euxo pipefail -c '
      apt-get update
      apt-get install -y --no-install-recommends \
          debootstrap gdisk dosfstools e2fsprogs util-linux python3 udev \
          grub-efi-amd64-bin grub-common grub2-common linux-image-amd64

      # the plan refuses without the VIGIL packages, because an installed
      # machine with our configuration and none of our programs has no panel,
      # no greeter and no login screen
      if ! bash /kit/build/build-packages.sh >/work/build-packages.log 2>&1; then
          echo "::error::build-packages.sh failed; the tail of its log follows"
          tail -30 /work/build-packages.log
          exit 1
      fi
      ls -l /kit/build/out/repo/pool/main/v/*.deb

      # A bare container has no udev, so when the installer partitions the loop
      # device the kernel creates loop0p1 and nothing creates /dev/loop0p1: the
      # install stopped at "test -b /dev/loop0p1 exited 1" twice. On the live
      # image udev is running and does this; the harness has to provide the same
      # thing or it is testing a machine nobody has.
      /lib/systemd/systemd-udevd --daemon || udevd --daemon || echo "no udevd"
      udevadm trigger --settle || true
      udevadm settle --timeout=30 || true

      # A trace on /work, appended after every phase, because install tests 21
      # and 22 both ended the container two seconds after the loop device was
      # named with nothing on stdout and nothing to explain it. What is on /work
      # outlives the container.
      T=/work/container-trace
      echo "start $(date -Is)" > "$T"
      truncate -s 12G install.img && echo "truncated" >> "$T"
      LOOP=$(losetup --find --show --partscan install.img) && echo "loop: $LOOP" >> "$T"
      echo "loop: $LOOP"
      # the installer's status is the step's status. install tests 15 and 16
      # were green here while the install had stopped before the bootloader,
      # because this line swallowed the failure with || echo.
      #
      # install test 21 then ended the container two seconds after the loop
      # device was named, with no driver output and no /work/install.log at all,
      # and the step still passed. So the run is announced before it starts and
      # its status is written down, and the workflow asserts both afterwards:
      # a step that cannot say the installer ran is not a step that passed.
      rm -f /work/install.log /work/install-ran
      echo "running the installer against $LOOP" >> "$T"
      echo "running the installer against $LOOP"
      PYTHONUNBUFFERED=1 python3 /kit/build/iso/install-drive.py \
          --disk "$LOOP" --tree /kit --confirm "$(basename "$LOOP")" \
          --debs-dir /kit/build/out/repo/pool/main/v \
          --log /work/install.log
      rc=$?
      echo "installer-exit=$rc" >> "$T"
      echo "installer-exit=$rc"
      echo "$rc" > /work/install-ran
      exit "$rc"
      losetup -d "$LOOP" || true
    '
