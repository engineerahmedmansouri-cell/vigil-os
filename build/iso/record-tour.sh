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
# The password the installer sets on the account, typed once during the install
# and again at the gate after the reboot. Lowercase, starting with a letter: the
# installer refuses anything else, and a recording that failed its own rule would
# be a recording of the refusal.
INSTALL_PASSWORD=${INSTALL_PASSWORD:-vigil2026}
mkdir -p "$WORK"; cd "$WORK"

log() { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*" | tee -a record.log; }
START=$(date +%s)
over() { [ $(( $(date +%s) - START )) -ge "$CAP_SECONDS" ]; }

# ---------------------------------------------------------------- the display
# QEMU draws into a VNC server and a viewer shows it full-screen on a virtual X
# display, which ffmpeg then captures. Two earlier attempts drew the guest with
# QEMU's own GTK and SDL windows and captured a black frame both times: whether
# that was the guest not drawing or the window never being mapped could not be
# told from the recording, and this way it can. VNC is also the path the boot
# test already uses to photograph the guest, so it is known to work here.
Xvfb :99 -screen 0 1280x800x24 -nolisten tcp >xvfb.log 2>&1 & XVFB=$!
export DISPLAY=:99
sleep 2
openbox >openbox.log 2>&1 & OB=$!
sleep 1

# The disk the installer will write. A real 20 GB virtio disk, not a directory.
rm -f disk.qcow2
qemu-img create -f qcow2 disk.qcow2 20G >/dev/null
log "disk.qcow2 created"

# --------------------------------------------------------------- the recorder
ffmpeg -nostdin -y -loglevel warning \
  -f x11grab -framerate 8 -video_size 1280x800 -i :99.0 \
  -c:v libx264 -preset ultrafast -crf 24 -pix_fmt yuv420p raw.mkv >ffmpeg.log 2>&1 & FF=$!
sleep 2
kill -0 $FF 2>/dev/null || { log "ffmpeg died at start:"; tail -5 ffmpeg.log; }

# ------------------------------------------------------------------ the guest
qemu-system-x86_64 \
  -machine q35 -accel tcg -smp 2 -m 2048 \
  -cdrom "$ISO" -boot d \
  -smbios type=1,serial=VIGIL-RECORD,product=VIGIL-RECORD \
  -drive file=disk.qcow2,format=qcow2,if=virtio \
  -display none -vnc 127.0.0.1:0 \
  -serial file:serial.log \
  -monitor unix:monitor.sock,server,nowait \
  -no-reboot -nic user,model=e1000 >qemu.log 2>&1 &
QPID=$!
sleep 5
if ! kill -0 $QPID 2>/dev/null; then
  log "qemu did not start:"; tail -10 qemu.log
fi
# The viewer. -passwd /dev/null was the first version and it is not a valid
# password file: the viewer exited before connecting and the capture was 31
# minutes of black. The server has no password (loopback only), so the security
# type is set to None and the connection is checked by looking for the window.
VIEW=""
for i in $(seq 1 20); do
  tigervncviewer -fullscreen -SecurityTypes None -AlertOnFatalError=0 \
      127.0.0.1:0 >viewer.log 2>&1 &
  VIEW=$!
  sleep 3
  if xdotool search --classname tigervnc >/dev/null 2>&1; then
    log "the viewer connected (window found)"
    break
  fi
  kill $VIEW 2>/dev/null
  VIEW=""
done
if [ -z "$VIEW" ]; then
  log "the viewer never connected; its log follows"
  tail -20 viewer.log
fi
log "viewer pid ${VIEW:-none}"
sleep 4; shot viewer-check
log "first capture: $(convert viewer-check.png -colorspace Gray -format '%[fx:mean]' info: 2>/dev/null || echo '?') mean brightness (0 is black)"
log "qemu pid $QPID"

mon() { printf '%s\n' "$1" | socat - UNIX-CONNECT:monitor.sock >/dev/null 2>&1 || true; }
shot() {
  scrot -o "still-$1.png" >/dev/null 2>&1 || log "scrot failed for still-$1"
  log "still-$1.png"
  # the guest's framebuffer, straight from qemu, as the reference the capture is
  # compared against
  mon "screendump probe-$1.ppm"
  sleep 1
  convert "probe-$1.ppm" "probe-$1.png" 2>/dev/null && rm -f "probe-$1.ppm"
}
# A dark desktop compresses to a few kilobytes, so file size cannot tell it from a
# black screen - the first attempt used a size threshold and waited half an hour
# for a desktop that was on screen the whole time. Mean brightness can: a frame
# with anything drawn on it is not uniformly black.
drawn() {
  [ -f "still-$1.png" ] || return 1
  local mean
  mean=$(convert "still-$1.png" -colorspace Gray -format "%[fx:mean]" info: 2>/dev/null || echo 0)
  awk -v m="$mean" 'BEGIN { exit !(m > 0.004) }'
}

# keyboard and mouse, through the monitor, exactly as a person would
type_text() { for k in "$@"; do mon "sendkey $k"; sleep 0.15; done; }
type_password() { local i; for ((i=0; i<${#1}; i++)); do mon "sendkey ${1:i:1}"; sleep 0.15; done; }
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
  # The wizard, page by page. Enter is the default response on each page (CONTINUE
  # is the default button), so the pages advance the way they would for someone
  # pressing Enter; the account page needs the password typed, and the confirm page
  # needs the disk's name typed back before it will write anything.
  log "phase 2b: the wizard"
  mon "sendkey ret"; sleep 10; shot wizard-paths
  mon "sendkey ret"; sleep 10; shot wizard-targets
  mon "sendkey ret"; sleep 10; shot wizard-account
  type_password "$INSTALL_PASSWORD"; sleep 2
  mon "sendkey tab"; sleep 1
  type_password "$INSTALL_PASSWORD"; sleep 3; shot wizard-account-typed
  mon "sendkey ret"; sleep 12; shot wizard-plan
  mon "sendkey ret"; sleep 12; shot wizard-confirm
  # the token is the disk's own name, typed back; vda is the virtio disk here
  type_text v d a; sleep 2; shot wizard-token
  mon "sendkey ret"; sleep 30; shot wizard-running
  sleep 240; shot wizard-running-later
fi


# ------------------------------------------------------------------- phase 3
# The installed system. The installer reboots into it by itself; the gate is the
# first thing on screen, and it is the only login card in the story because the
# live stick signs in on its own by design.
if [ "$STOP_AFTER" = "tour" ]; then
  log "phase 3: the installed system's first boot"
  # the installer's own reboot, then the gate
  deadline=$(( $(date +%s) + 1800 ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    over && break
    shot gate-check
    # the gate is a dark card with a password field: a picture with the card on it
    # is larger than the boot's black frame and smaller than the desktop's
    if drawn gate-check; then log "something is drawn"; break; fi
    sleep 25
  done
  sleep 40; shot gate
  # the account the installer made is 'vigil' and its password is the one typed
  # during the install; typing it here is the sign-in the video is about
  type_text v i g i l ret; sleep 6; shot gate-typed
  type_password "$INSTALL_PASSWORD"; sleep 3; mon "sendkey ret"; sleep 25; shot after-signin
  sleep 60; shot desktop-installed

  # ------------------------------------------------------------- the desktop
  log "phase 3b: the desktop"
  sleep 30; shot bar
  sleep 20; shot dock

  # ------------------------------------------------------------- the launcher
  log "phase 3c: the launcher"
  click 30 16; sleep 6; shot launcher-open
  click 30 16; sleep 3; shot launcher-closed

  # ------------------------------------------------- the windows that have no
  # menu entry: opened from a console, which is how a person would open them too
  log "phase 3d: the network panel and the security panel"
  mon "sendkey ctrl-alt-f2"; sleep 6
  type_text v i g i l hyphen l i v e ret; sleep 5
  type_text v i g i l hyphen n e t w o r k ret; sleep 12
  mon "sendkey ctrl-alt-f1"; sleep 8; shot network-panel
  mon "sendkey ctrl-alt-f2"; sleep 5
  type_text v i g i l hyphen p a n e l ret; sleep 12
  mon "sendkey ctrl-alt-f1"; sleep 8; shot security-panel
fi

# ------------------------------------------------------------------- the end
log "stopping"
kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
mon quit; sleep 3; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
kill $OB $XVFB 2>/dev/null
ls -l raw.mkv still-desktop-live.png 2>/dev/null
ffprobe -v error -show_entries format=duration,size -of default=nw=1 raw.mkv 2>/dev/null || true
log "done"
