#!/usr/bin/env bash
# Boot the image in QEMU, watch it, and photograph it. Called by
# .github/workflows/boot-test.yml.
#
# Kept out of the workflow because inline shell in YAML is a string inside a
# string inside a string, and that shape has cost this project three failures
# today. A script in a file can be read, run by hand, and tested.
#
#   boot-and-watch.sh <iso> <work-dir>
#
# Needs qemu-system-x86_64, socat and imagemagick on PATH.
set -euo pipefail

ISO="${1:?the image}"
WORK="${2:?the work directory}"
mkdir -p "$WORK"
cd "$WORK"
export ISO
ls -lh "$ISO"
# The hog test is asked for by the machine's own serial number, which
# every user can read, and by a 16-byte disk as a second trigger. The
# disk alone was not enough: reading a block device needs root, and
# the session's sudo asks for a password on purpose, so the guest saw
# no trigger at all on iso-20261216-1700 and the hog test never ran.
# The original reason for a disk over typing into the boot menu still
# holds: a keysym the menu rejects is a silent skip.
# into the boot menu. Typing depended on a keysym the menu accepts and
# on the menu still being open; when either failed the test silently
# did not run, and a green run then meant nothing. A disk is either
# attached or not, and the guest reports which trigger it saw.
printf 'VIGIL-HOGTEST-1\n' > flag.img
ls -l flag.img

# The trigger the guest reads is product_name, not product_serial:
# /sys/class/dmi/id/product_serial is mode 0400, so the session user -
# who is not root - cannot read it, and the marker has to be somewhere
# any user can read. Both are set, and the guest says which it saw.
# TCG, no KVM: -accel tcg. -no-reboot so a panic loop cannot run forever.
# set before the array is built: with set -u, reading it inside the array before
# it is assigned aborted the whole boot test at line 49, and the run failed before
# qemu ever started.
# fw_cfg is kept as a second carrier for the hog test, but it is not the one the
# guest sees: /sys/firmware/qemu_fw_cfg needs the qemu_fw_cfg module, and the live
# image does not load it. The boot test on iso-20261222-1509 proved that in the
# guest's own words - the hog test armed through SMBIOS while the soak, reading
# fw_cfg, printed "not armed".
# The soak request travels in the SMBIOS strings, because fw_cfg never appears in
# the guest: /sys/firmware/qemu_fw_cfg needs the qemu_fw_cfg module, and the live
# image does not load it. product_version is world-readable, so the session user
# can arm the soak without root. "soak=600" carries the duration with the trigger.
SMBIOS_VERSION="VIGIL"
if [ -n "${SOAK_SECONDS:-}" ]; then
  SMBIOS_VERSION="soak=${SOAK_SECONDS}"
fi
HOGTEST_FLAG="1"
if [ -n "${SOAK_SECONDS:-}" ]; then
  HOGTEST_FLAG="1;soak=${SOAK_SECONDS}"
fi
QEMU_ARGS=(
  -machine q35 -accel tcg -smp 2 -m 2048
  -cdrom "$ISO" -boot d
  -smbios "type=1,serial=VIGIL-HOGTEST-1,product=VIGIL-HOGTEST-1,version=${SMBIOS_VERSION}"
  -fw_cfg "name=opt/vigil/hogtest,string=${HOGTEST_FLAG}"
  -drive file=flag.img,format=raw,if=virtio,readonly=on
  -display none -vnc 127.0.0.1:0
  -serial file:serial.log
  -monitor unix:monitor.sock,server,nowait
  -no-reboot \
  -netdev user,id=n0 -device virtio-net-pci,netdev=n0
)
echo "qemu argv: ${QEMU_ARGS[*]}"
qemu-system-x86_64 "${QEMU_ARGS[@]}" &
QPID=$!
echo "qemu pid $QPID"

mon() { printf '%s\n' "$1" | socat - UNIX-CONNECT:monitor.sock >/dev/null 2>&1 || true; }

shoot() {
  mon "screendump $1.ppm"
  if [ -f "$1.ppm" ]; then convert "$1.ppm" "$1.png" 2>/dev/null || true; fi
}

# A blank 1280x800 frame compresses to a few hundred bytes; anything
# with a desktop on it is tens of kilobytes. That is the difference
# between "X started" and "something is actually drawn", and the last
# run was fooled by shooting while the screen was still black.
drawn() {
  [ -f "$1.png" ] && [ "$(stat -c %s "$1.png" 2>/dev/null || echo 0)" -gt 4000 ]
}

# Phase 1: wait for the graphical target.
deadline=$(( $(date +%s) + 30*60 ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  if ! kill -0 $QPID 2>/dev/null; then echo "qemu exited on its own"; break; fi
  if grep -qiE 'Reached target graphical|lightdm' serial.log 2>/dev/null; then
    echo "graphical target reached in the serial log"
    break
  fi
  sleep 20
done

# Phase 2: wait for the screen to have something on it. X, then a
# session, then the panel and the first-run window are three separate
# things under software emulation, and they take their time.
desk=0
n=0
deadline=$(( $(date +%s) + 20*60 ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  if ! kill -0 $QPID 2>/dev/null; then echo "qemu exited on its own"; break; fi
  n=$(( n + 1 ))
  frame=$(printf 'frame-%03d' "$n")
  shoot "$frame"
  if drawn "$frame"; then
    echo "frame $n has content"
    desk=1
    break
  fi
  sleep 20
done

if [ "$desk" -eq 1 ]; then
  sleep 60                      # let the panel and first-run window settle
  mon 'sendkey shift'           # wake the screen if it blanked
  shoot session
  sleep 30
  shoot session-later

  # Close the first-run chooser the way a person would (it closes on
  # Escape) and photograph the desktop without it, so the wallpaper
  # and the panel can be judged on their own.
  mon 'sendkey esc'
  sleep 15
  shoot desktop

  # The live user has no password. Prove a stray Log In click cannot
  # strand him: switch to tty2 and log in as user with an empty
  # password. The picture either shows a shell prompt or "Login
  # incorrect", and both are answers.
  mon 'sendkey ctrl-alt-f2'
  sleep 6
  for k in u s e r; do mon "sendkey $k"; sleep 1; done
  mon 'sendkey ret'
  sleep 4
  mon 'sendkey ret'
  sleep 6
  shoot tty2-login

  # And then ask the machine itself what it is running. Three counts inside the
  # soak said the bar and the dock were gone while the screenshot of the same
  # boot showed a bar and a dock; "pgrep -af vigil" then showed no such process at
  # all, so the next question is the plain one: the whole process list, and
  # whether the binaries are even there. Typed as keysyms because that is all the
  # monitor offers, and photographed because the serial console does not belong
  # to this login.
  type_text() {
    local text="$1" ch key
    for (( i=0; i<${#text}; i++ )); do
      ch="${text:$i:1}"
      case "$ch" in
        " ") key=spc ;;
        ".") key=dot ;;
        "/") key=slash ;;
        "-") key=minus ;;
        "*") key=asterisk ;;
        ":") key=colon ;;
        "_") key=underscore ;;
        *)   key="$ch" ;;
      esac
      mon "sendkey $key"
      sleep 0.4
    done
    mon 'sendkey ret'
  }
  type_text "ps ax"
  sleep 5
  shoot tty2-processes
  type_text "ls /usr/bin/vigil*"
  sleep 4
  shoot tty2-vigil-binaries
  # and what the bar itself said: it is started with its output in bar.log, and a
  # window that draws nothing is either an exception or a theme it could not read
  type_text "cat .cache/vigil/bar.log"
  sleep 4
  shoot tty2-bar-log
  # and what the bar says its own window is doing, which is a different claim
  # from "the process is running"
  type_text "cat .cache/vigil/bar-state.txt"
  sleep 4
  shoot tty2-bar-state
  # Why a tool that Debian trixie has is recorded as "no candidate": the answer
  # is the image's own sources and their priorities, asked on the image itself
  # rather than in the build chroot where the install ran.
  type_text "apt-cache policy"
  sleep 6
  shoot tty2-apt-policy
  type_text "apt-cache policy cherrytree"
  sleep 6
  shoot tty2-apt-cherrytree
  # WATCH says ACTION RECOMMENDED when any of the six checks warns or fails. Which
  # one, and why, is what this asks the image itself.
  # The six checks shell out to apt on an emulated machine; 8 s photographed an
  # empty prompt twice. Give them long enough to finish and say something.
  type_text "timeout 60 vigil checks"
  sleep 45
  shoot tty2-checks
  # The bar reads NET from /proc/net/dev, so a machine with no interface reads
  # "--" and always will. This one now has a virtio NIC; pull something through it
  # so the readout has a rate to show rather than an idle zero.
  type_text "ip -brief addr"
  sleep 4
  shoot tty2-ip
  # A 9 MB file pulled over the NIC: the bar's NET readout has something to
  # measure only while bytes are actually moving, so the photograph is taken
  # during the transfer, twice, and both are kept.
  type_text "curl -s -o /dev/null http://deb.debian.org/debian/dists/trixie/main/binary-amd64/Packages.gz"
  sleep 1
  # vt7, not vt1: the X session runs on vt7 and ctrl-alt-f1 is the text console,
  # which is what iso-20261229-2114's first attempt photographed by mistake.
  mon 'sendkey ctrl-alt-f7'
  sleep 2
  # the first-run window is modal and sits over the desktop on a fresh session;
  # esc dismisses it so the photograph is of the desktop the bar is on
  mon 'sendkey esc'
  sleep 2
  shoot desktop-net
  sleep 3
  shoot desktop-net-2
  mon 'sendkey ctrl-alt-f2'
  sleep 2
else
  echo "nothing was ever drawn on the screen"
  shoot last-state
fi

# The hog test starts with the session and can take several minutes on
# an emulated machine. Killing QEMU before it ends is how a run would
# come back with no verdict at all.
deadline=$(( $(date +%s) + 15*60 ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  if grep -q '=== end hogtest' serial.log 2>/dev/null; then
    echo "hog test finished"
    break
  fi
  if ! kill -0 $QPID 2>/dev/null; then echo "qemu exited on its own"; break; fi
  sleep 15
done

# The soak runs for as long as it was asked to. Waiting for its own end line is
# the only way to know the verdict is real: killing qemu early leaves a run that
# reports nothing and looks like a pass to anything that only greps for failure.
if [ -n "${SOAK_SECONDS:-}" ]; then
  soak_deadline=$(( $(date +%s) + SOAK_SECONDS + 15*60 ))
  while [ "$(date +%s)" -lt "$soak_deadline" ]; do
    if grep -q '=== end soak' serial.log 2>/dev/null; then
      echo "soak finished"
      break
    fi
    if ! kill -0 $QPID 2>/dev/null; then echo "qemu exited on its own during the soak"; break; fi
    sleep 20
  done
fi

echo "--- serial tail:"; tail -60 serial.log || true
kill $QPID 2>/dev/null || true
sleep 3
kill -9 $QPID 2>/dev/null || true
