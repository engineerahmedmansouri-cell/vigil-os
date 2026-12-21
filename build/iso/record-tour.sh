#!/usr/bin/env bash
# Record a real boot of VIGIL, from the stick to the installed system's tour.
#
# What this is: one QEMU machine, started once, running from the published image,
# with its screen captured continuously by ffmpeg from the X display QEMU draws
# into. Nothing is a screenshot turned into a frame, and nothing is staged: the
# keystrokes and clicks below go to the guest through QEMU's monitor, which is
# the same path a person's hands take.
#
# What it is not: a test. It proves nothing and asserts nothing. The proofs are
# the install and boot tests. This exists so a person can watch the thing run.
#
#   record-tour.sh <iso> <work-dir>
#   STOP_AFTER=boot|install|tour   how far to go (default: tour)
#   CAP_SECONDS=...                hard limit on the whole run
set -uo pipefail

ISO=$(readlink -f "$1"); WORK=$2
STOP_AFTER=${STOP_AFTER:-tour}
CAP_SECONDS=${CAP_SECONDS:-5400}
SCREEN=${SCREEN:-1400x900}
mkdir -p "$WORK"; cd "$WORK"

log() { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*" | tee -a record.log; }
START=$(date +%s)
over() { [ $(( $(date +%s) - START )) -ge "$CAP_SECONDS" ]; }

# ---------------------------------------------------------------- the display
Xvfb :99 -screen 0 "${SCREEN}x24" -nolisten tcp >xvfb.log 2>&1 & XVFB=$!
export DISPLAY=:99
sleep 2
# A window manager is not decoration here: without one a full-screen window is
# not resized, and the capture would be a guest drawn into a corner.
openbox >openbox.log 2>&1 & OB=$!
sleep 2

# A wired network, unlike the boot test's -net none: the bar's NET reading and
# the network panel have nothing to show on a machine with no interface at all,
# and the video is meant to show the system working.
#
# The disk the installer will write. A real 20 GB virtio disk, not a directory.
rm -f disk.qcow2
qemu-img create -f qcow2 disk.qcow2 20G >/dev/null
log "disk.qcow2 created"

# --------------------------------------------------------------- the recorder
# x11grab of the display QEMU draws into. ultrafast because the runner is one
# shared vCPU and the recording must not steal time from the emulated guest; the
# file is large on purpose and is re-encoded after.
ffmpeg -nostdin -y -loglevel warning \
  -f x11grab -framerate 8 -video_size "$SCREEN" -i :99.0 \
  -c:v libx264 -preset ultrafast -crf 24 -pix_fmt yuv420p raw.mkv >ffmpeg.log 2>&1 & FF=$!
sleep 3
if ! kill -0 $FF 2>/dev/null; then log "ffmpeg died at start:"; tail -5 ffmpeg.log; fi
log "recording started"

# ------------------------------------------------------------------ the guest
qemu-system-x86_64 \
  -machine q35 -accel tcg -smp 2 -m 2048 \
  -cdrom "$ISO" -boot d \
  -drive file=disk.qcow2,format=qcow2,if=virtio \
  -display gtk,full-screen=on,show-cursor=on \
  -serial file:serial.log \
  -monitor unix:monitor.sock,server,nowait \
  -no-reboot -nic user,model=e1000 >qemu.log 2>&1 &
QPID=$!
sleep 5
if ! kill -0 $QPID 2>/dev/null; then
  log "qemu with the gtk display did not start; falling back to sdl"
  tail -5 qemu.log
  qemu-system-x86_64 \
    -machine q35 -accel tcg -smp 2 -m 2048 \
    -cdrom "$ISO" -boot d \
    -drive file=disk.qcow2,format=qcow2,if=virtio \
    -display sdl,full-screen=on \
    -serial file:serial.log \
    -monitor unix:monitor.sock,server,nowait \
    -no-reboot -nic user,model=e1000 >qemu.log 2>&1 &
  QPID=$!
fi
log "qemu pid $QPID"

mon() { printf '%s\n' "$1" | socat - UNIX-CONNECT:monitor.sock >/dev/null 2>&1 || true; }
shot() { scrot -o "still-$1.png" >/dev/null 2>&1 || true; log "still-$1.png"; }
drawn() { [ -f "still-$1.png" ] && [ "$(stat -c %s "still-$1.png" 2>/dev/null || echo 0)" -gt 20000 ]; }

# keyboard and mouse, through the monitor, exactly as a person would
type_text() { for k in "$@"; do mon "sendkey $k"; sleep 0.15; done; }
click() { mon "mouse_move $1 $2"; sleep 0.4; mon "mouse_button 1"; sleep 0.2; mon "mouse_button 0"; sleep 0.6; }

# ------------------------------------------------------------------- phase 1
# Wait for the live session's desktop. The test that it is up is a picture with
# something on it, not a log line: a boot that reached a black screen and a boot
# that reached a desktop look the same in the log.
wait_desktop() {
  local deadline=$(( $(date +%s) + ${1:-1500} )) i=0
  while [ "$(date +%s)" -lt "$deadline" ]; do
    over && return 1
    if ! kill -0 $QPID 2>/dev/null; then log "qemu exited on its own"; return 1; fi
    i=$((i+1)); shot "$(printf '%03d' $i)"
    if drawn "$(printf '%03d' $i)"; then log "the screen has something on it (still $(printf '%03d' $i))"; return 0; fi
    sleep 20
  done
  return 1
}
log "phase 1: waiting for the live desktop"
if wait_desktop 1800; then
  sleep 45          # let the bar, dock and first-run window settle
  shot desktop-live
else
  log "the live desktop never appeared"
fi

# ------------------------------------------------------------------- phase 2
# The installer. It is started from a console, not from a menu: there is no menu
# entry for it, and a text console login is the path the boot test already uses,
# so it is the one that is known to work on an emulated machine. The window
# appears on the graphical display; the console is left with ctrl-alt-f1.
if [ "$STOP_AFTER" != "boot" ]; then
  log "phase 2: the installer"
  mon "sendkey ctrl-alt-f2"; sleep 8; shot tty2-login
  type_text u s e r ret; sleep 4
  type_text v i g i l hyphen l i v e ret; sleep 6; shot tty2-logged-in
  type_text s u d o space v i g i l hyphen i n s t a l l e r ret; sleep 4
  type_text v i g i l hyphen l i v e ret; sleep 20; shot installer-console
  mon "sendkey ctrl-alt-f1"; sleep 12; shot installer-1
fi

# ------------------------------------------------------------------- the end
log "stopping"
kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
mon quit; sleep 3; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
kill $OB $XVFB 2>/dev/null
ls -l raw.mkv still-desktop-live.png 2>/dev/null
ffprobe -v error -show_entries format=duration,size -of default=nw=1 raw.mkv 2>/dev/null || true
log "done"
