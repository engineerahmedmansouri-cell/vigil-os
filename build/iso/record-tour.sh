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
# the live session's own account, which is what sudo asks for on the stick
LIVE_PASSWORD=${LIVE_PASSWORD:-vigil-live}
# the live session's own account name, which is what its console asks for
LIVE_USER=${LIVE_USER:-user}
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
# no title bar on the guest's window: a decorated window puts 18 pixels of border
# in every frame and the capture would be a guest with a frame around it
mkdir -p "$HOME/.config/openbox"
cat > "$HOME/.config/openbox/rc.xml" <<'RC'
<?xml version="1.0" encoding="UTF-8"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
  <applications>
    <application class="*"><decor>no</decor><maximized>false</maximized></application>
  </applications>
</openbox_config>
RC
openbox >openbox.log 2>&1 & OB=$!
sleep 1

# The disk the installer will write. A real 20 GB virtio disk, not a directory.
rm -f disk.img
qemu-img create -f raw disk.img 20G >/dev/null
log "disk.img created (raw, 20G sparse)"
log "host space: $(df -h --output=avail . | tail -1) free, host memory: $(free -m | awk '/Mem:/{print $7" MB available"}')"

# --------------------------------------------------------------- the recorder
# NO_VIDEO=1 skips the capture and keeps the stills. The capture is not free: on
# 1 January the install took 53 minutes with ffmpeg encoding the whole screen and
# had still not finished, where the same install takes about twenty on a runner
# with nothing else on it. A run that only needs the photographs says so.
FF=0
if [ "${NO_VIDEO:-0}" = "1" ]; then
  log "recording skipped (NO_VIDEO=1): the stills are still taken"
else
  ffmpeg -nostdin -y -loglevel warning \
    -f x11grab -framerate 8 -video_size 1280x800 -i :99.0 \
    -c:v libx264 -preset ultrafast -crf 24 -pix_fmt yuv420p raw.mkv >ffmpeg.log 2>&1 & FF=$!
  sleep 2
  kill -0 $FF 2>/dev/null || { log "ffmpeg died at start:"; tail -5 ffmpeg.log; }
fi

mon() { printf '%s\n' "$1" | socat - UNIX-CONNECT:monitor.sock >/dev/null 2>&1 || true; }
shot() {
  scrot -o "still-$1.png" >/dev/null 2>&1 || log "scrot failed for still-$1"
  log "still-$1.png"
  mon "screendump probe-$1.ppm"
  sleep 1
  convert "probe-$1.ppm" "probe-$1.png" 2>/dev/null && rm -f "probe-$1.ppm"
}
# A dark desktop compresses to a few kilobytes, so file size cannot tell it from a
# black screen - the first attempt used a size threshold and waited half an hour
# for a desktop that was on screen the whole time. Mean brightness can: a frame
# with anything drawn on it is not uniformly black.
# Two pictures are the same picture when their signatures match. The pixel count
# from compare was tried first and its output ran together into nonsense numbers.
sig() { identify -format '%#' "still-$1.png" 2>/dev/null || echo none; }
drawn() {
  [ -f "still-$1.png" ] || return 1
  local orange
  # the fraction of pixels within reach of VIGIL's own orange (#FF6A00). A kernel
  # boot is white on black and scores zero; the desktop's bar and buttons score
  # above zero from the first frame the session draws.
  orange=$(convert "still-$1.png" -fuzz 18% -fill white -opaque "#FF6A00" \
             -fill black +opaque white -colorspace Gray -format "%[fx:mean]" info: 2>/dev/null || echo 0)
  awk -v o="$orange" 'BEGIN { exit !(o > 0.0004) }'
}
# keyboard and mouse, through the monitor, exactly as a person would
type_text() { for k in "$@"; do mon "sendkey $k"; sleep 0.15; done; }
# A whole line as a string. sendkey takes key names, so the characters with
# their own names are mapped, and a capital letter is shift-<letter>: sending
# "D" is not a key, and an unknown name is dropped without an error, which is
# how a command once arrived as "=0vigilnetwork".
type_str() {
  local text="$1" ch key lower
  for (( i=0; i<${#text}; i++ )); do
    ch="${text:$i:1}"
    case "$ch" in
      " ") key=spc ;;
      "-") key=minus ;;
      ".") key=dot ;;
      "/") key=slash ;;
      "_") key=underscore ;;
      ":") key=shift-semicolon ;;
      "=") key=equal ;;
      ";") key=semicolon ;;
      "'") key=apostrophe ;;
      ",") key=comma ;;
      "!") key=shift-1 ;;
      "*") key=shift-8 ;;
      ">") key=shift-period ;;
      "<") key=shift-comma ;;
      "?") key=shift-slash ;;
      [A-Z]) lower=$(printf %s "$ch" | tr A-Z a-z); key="shift-$lower" ;;
      *)   key="$ch" ;;
    esac
    mon "sendkey $key"
    sleep 0.3
  done
}
type_line() { type_str "$1"; mon "sendkey ret"; }
type_password() { local i; for ((i=0; i<${#1}; i++)); do mon "sendkey ${1:i:1}"; sleep 0.15; done; }
# The monitor's mouse_move is a delta, and a delta that is added to an unknown
# starting point drifts: the first click landed on the card and the next one
# missed a button 20 pixels below the pointer's real position. So every click is
# made absolute by parking the pointer in the top-left corner first - the tablet
# clamps at the edge, so after a large negative move the pointer is at (0,0) and
# the move that follows is exact.
click() {
  mon "mouse_move -3000 -3000"; sleep 0.3
  mon "mouse_move $1 $2"; sleep 0.4
  mon "mouse_button 1"; sleep 0.2; mon "mouse_button 0"; sleep 0.8
}

# The installer's own button, bottom right of a window that is 1180x780 on a
# 1280x800 screen. Three clicks eight pixels apart cover the button's height; a
# click on the foot text does nothing, and a second click after the page has
# already advanced lands on a button that is still insensitive.
click_next() {
  click 1163 770; sleep 2
  click 1163 762; sleep 2
  click 1163 778; sleep 2
}

# ------------------------------------------------------------------ the guest
# UEFI, not SeaBIOS. The installer writes an EFI bootloader and no BIOS one, so a
# disk installed under BIOS cannot start; the firmware is the same for the live
# stick and for the installed disk, which is also what a real machine does.
OVMF_CODE=""
for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd \
         /usr/share/ovmf/OVMF_CODE_4M.fd /usr/share/ovmf/OVMF.fd; do
  [ -f "$f" ] && { OVMF_CODE=$f; break; }
done
if [ -z "$OVMF_CODE" ]; then log "no OVMF firmware on this runner: cannot record a UEFI boot"; fi
# the variables store must be writable and must match the code image's size:
# a 4 MB code file with a 2 MB vars file is a firmware that will not start.
for v in "$(dirname "$OVMF_CODE")/OVMF_VARS_4M.fd" "$(dirname "$OVMF_CODE")/OVMF_VARS.fd"; do
  [ -f "$v" ] && { cp "$v" OVMF_VARS.fd; break; }
done
if [ ! -f OVMF_VARS.fd ]; then log "no OVMF variables file next to $OVMF_CODE"; truncate -s 4M OVMF_VARS.fd; fi
log "firmware: $OVMF_CODE"
qemu-system-x86_64 \
  -machine q35 -accel tcg -smp 2 -m 4096 \
  -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
  -drive if=pflash,format=raw,file=OVMF_VARS.fd \
  -cdrom "$ISO" -boot d \
  -smbios type=1,serial=VIGIL-RECORD,product=VIGIL-RECORD \
  -drive file=disk.img,format=raw,if=virtio \
  -display gtk,show-menubar=off,zoom-to-fit=off \
  -serial file:serial.log \
  -monitor unix:monitor.sock,server,nowait \
  -usb -device usb-tablet \
  -netdev user,id=n0 -device virtio-net-pci,netdev=n0 >qemu.log 2>&1 &
QPID=$!
sleep 5
kill -0 $QPID 2>/dev/null || { log "qemu did not start:"; tail -10 qemu.log; }
# The guest's own window, at 0,0 and sized to its resolution, so the capture is the
# guest and nothing else. A VNC viewer was tried three times and never connected:
# the binary is not called tigervncviewer on every distribution, and QEMU's own
# window is one less moving part.
WIN=""
for i in $(seq 1 20); do
  WIN=$(xdotool search --class qemu 2>/dev/null | head -1)
  [ -n "$WIN" ] && break
  sleep 2
done
if [ -n "$WIN" ]; then
  xdotool windowmove "$WIN" 0 0 2>/dev/null
  xdotool windowsize "$WIN" 1280 800 2>/dev/null
  log "guest window $WIN at 0,0 1280x800"
else
  log "no qemu window found; the capture is whatever is on the display"
fi
log "qemu pid $QPID"

# ------------------------------------------------------------------- phase 1
# Wait for the live session's desktop. The test that it is up is a picture with
# something on it, not a log line: a boot that reached a black screen and a boot
# that reached a desktop look the same in the log.
wait_desktop() {
  local deadline=$(( $(date +%s) + ${1:-1500} )) n
  # The proof is the session's own line on the serial console, not a picture.
  # Pictures lied twice: the firmware's splash and the boot menu are orange and
  # still, and the live desktop never is - its bar carries a clock and a CPU
  # reading that change every second, so "unchanged for 36 seconds" can never be
  # true on the screen this wait is looking for. What the session writes is
  #     vigil login: session: running /usr/local/bin/vigil-session as user
  # and that is a fact, not a likeness.
  local presses=0
  while [ "$(date +%s)" -lt "$deadline" ]; do
    over && return 1
    if ! kill -0 $QPID 2>/dev/null; then log "qemu exited on its own"; return 1; fi
    # The UEFI boot menu waits for a key on some runs and not on others, and a
    # run that sat at the menu for thirty minutes photographed nothing. Enter
    # picks the default entry; before the session is up it can reach nothing
    # else.
    presses=$(( presses + 1 ))
    mon "sendkey ret"
    if [ "$presses" -eq 12 ]; then
      log "three minutes in and the serial has: $(tail -2 serial.log 2>/dev/null | tr '\n' '|')"
    fi
    if grep -q 'running /usr/local/bin/vigil-session' serial.log 2>/dev/null; then
      sleep 12
      mon "sendkey ctrl-alt-f7"; sleep 5
      shot desktop-live
      log "the session is up (serial: vigil-session started) and the screen is photographed"
      return 0
    fi
    sleep 10
  done
  return 1
}
# The session draws on VT7 and the autologin shell is on VT1; until something
# switches, the machine shows VT1 and every test of "is the desktop up" is a test
# of a console. This is the switch that was missing.
mon "sendkey ctrl-alt-f7"; sleep 3
log "phase 1: waiting for the live desktop"
if wait_desktop 1800; then
  # the guest sets its own mode when the session starts, so the window is placed
  # again once there is a desktop in it
  [ -n "$WIN" ] && xdotool windowmove "$WIN" 0 0 2>/dev/null && xdotool windowsize "$WIN" 1280 800 2>/dev/null
  sleep 45          # let the bar, dock and first-run window settle
  shot desktop-live
else
  log "the live desktop never appeared: nothing after this would be a recording of the session"
  shot last-state
  log "stopping"
  kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
  mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
  kill $OB $XVFB 2>/dev/null
  log "done"
  exit 1
fi


# ------------------------------------------------------- input diagnostics
# Does anything the harness sends actually reach the guest? Each action is
# measured by how many pixels changed, so the log answers instead of a guess:
# a VT switch changes the whole frame, a launcher opening changes a large region,
# and a click that lands nowhere changes almost nothing.
if [ "${PROBE_INPUT:-}" = "1" ]; then
  log "input probe: starting from the desktop"
  shot probe-before
  mon "sendkey ctrl-alt-f2"; sleep 4; shot probe-after-f2
  mon "sendkey ctrl-alt-f7"; sleep 4; shot probe-after-f7
  mon "mouse_move 30 16"; sleep 1; shot probe-before-click
  mon "mouse_button 1"; sleep 0.2; mon "mouse_button 0"; sleep 4; shot probe-after-click
  for pair in "probe-before probe-after-f2" "probe-after-f7 probe-before-click" \
              "probe-before-click probe-after-click"; do
    set -- $pair
    if [ -f "still-$1.png" ] && [ -f "still-$2.png" ]; then
      d=$(compare -metric AE "still-$1.png" "still-$2.png" null: 2>&1 | tr -dc '0-9')
      log "changed pixels $1 -> $2: ${d:-unknown}"
    fi
  done
fi

# ------------------------------------------------------------------- phase 2
# The installer, driven the way a person drives it: started from a console
# because it has no menu entry, then clicked through. The window is 1180x780 on
# a 1280x800 screen, so it is centred at (50,10) and every control has a known
# place; the clicks below are measured from the installer's own pages.
if [ "$STOP_AFTER" != "boot" ]; then
  log "phase 2: the installer"
  # The live session opens its own first-run window when the desktop comes up.
  # It is a real feature and it is photographed here, then dismissed, because it
  # is modal: the installer has to be the window the clicks land on.
  mon "sendkey ctrl-alt-f7"; sleep 5; shot firstrun
  mon "sendkey esc"; sleep 3; shot desktop-before-installer
  mon "sendkey ctrl-alt-f2"; sleep 6; shot tty2-login
  # the live session signs in on its own; this types nothing at a login prompt
  type_line "sudo vigil-install"; sleep 3
  type_str "$LIVE_PASSWORD"; sleep 1; mon "sendkey ret"; sleep 25; shot installer-console
  mon "sendkey ctrl-alt-f7"; sleep 8; shot installer-1
  # The installer must actually be on screen before anything is clicked: two
  # runs clicked a wizard that was never opened and called it an install.
  if [ "$(sig installer-1)" = "$(sig desktop-before-installer)" ]; then
    log "the installer did not open: the console command did not run"
    mon "sendkey ctrl-alt-f2"; sleep 5; shot tty2-after-installer
    type_line "sudo vigil-install"; sleep 3
    type_str "$LIVE_PASSWORD"; sleep 1; mon "sendkey ret"; sleep 25
    mon "sendkey ctrl-alt-f7"; sleep 8; shot installer-1
  else
    log "the installer window is on screen"
  fi
  # The wizard is driven from the keyboard, not from the pointer. Three runs
  # clicked a window that was on screen and nothing happened: no card was picked,
  # no page advanced, and the install never wrote a byte - disk.img stayed at
  # 4.0K. The wizard answers the keys a person would use: space picks the focused
  # card or disk, Enter continues, Enter walks the account fields. So the tour
  # presses those, and a page that does not change is a run that stops here.
  mon "sendkey spc"; sleep 3; shot wizard-paths
  if [ "$(sig wizard-paths)" = "$(sig installer-1)" ]; then
    # Once, with Tab first: a window that did not take the focus on the way up
    # gets it on the first key it sees, and the press that follows lands.
    mon "sendkey tab"; sleep 1; mon "sendkey spc"; sleep 3; shot wizard-paths
  fi
  if [ "$(sig wizard-paths)" = "$(sig installer-1)" ]; then
    log "space changed nothing: the installer is not taking input, so this run cannot be a tour"
    shot last-state
    log "stopping"
    kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
    mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
    kill $OB $XVFB 2>/dev/null
    log "done"
    exit 1
  fi

  log "phase 2b: the wizard"
  # 01 WHERE: the first card is the main-system path and it holds the focus when
  # the page is painted; CONTINUE takes the focus the moment the card is picked.
  mon "sendkey ret"; sleep 4; shot wizard-targets
  # 02 TARGET: the one disk offered, then the plan
  mon "sendkey spc"; sleep 3; shot wizard-target-picked
  mon "sendkey ret"; sleep 4; shot wizard-account
  # 03 ACCOUNT: Enter walks the fields, so the text cannot land between two of
  # them; the last Enter hands the keyboard to BUILD THE PLAN.
  type_str "vigil"; sleep 1; mon "sendkey ret"; sleep 1
  type_str "$INSTALL_PASSWORD"; sleep 1; mon "sendkey ret"; sleep 1
  type_str "$INSTALL_PASSWORD"; sleep 2; shot wizard-account-typed
  mon "sendkey ret"; sleep 1
  mon "sendkey ret"; sleep 5; shot wizard-plan
  # 04 PLAN -> 05 CONFIRM: the plan is read, then the disk's own name typed back
  mon "sendkey ret"; sleep 5; shot wizard-confirm
  type_str "vda"; sleep 2; shot wizard-token
  mon "sendkey ret"; sleep 20; shot wizard-running

  # The run is real and it is long, and it is not timed by the picture: X blanks
  # the screen after ten minutes on its own, and an install takes longer than
  # that, so a black frame is what a working install looks like. The disk is the
  # evidence - it is being written - so the wait ends when the disk has stopped
  # growing, and a disk that stops below a gigabyte is a run that never wrote.
  log "waiting for the install to finish"
  # The end of the install is read from the installer, not from the picture and
  # not from the disk. The picture blanks, or sits on a page that is not
  # scrolling; the disk goes quiet while debootstrap and apt download. Both were
  # read as "the install stopped" while it was working. The installer writes its
  # verdict to the system console when the run ends, and that is what this waits
  # for - with a size check left as the last resort for a run that never gets
  # there.
  tries=0; grew=0; prev_alloc=""
  while [ "$(date +%s)" -lt "$(( START + CAP_SECONDS - 1800 ))" ]; do
    tries=$(( tries + 1 ))
    if ! kill -0 $QPID 2>/dev/null; then
      log "the guest is gone during the install; its serial log ends:"
      tail -20 serial.log 2>/dev/null
      break
    fi
    shot install-poll
    # The installer's own verdict, on the console it writes to when the run ends.
    # Every other signal was wrong: the picture blanks or sits still while the
    # work continues, and the disk goes quiet while apt downloads. This one is
    # the installer saying what it did.
    if grep -q "VIGIL-INSTALL:" serial.log 2>/dev/null; then
      log "the installer's verdict: $(grep 'VIGIL-INSTALL:' serial.log | tail -1 | tr -d '\r')"
      break
    fi
    allocated_mb=$(du -m disk.img 2>/dev/null | cut -f1)
    log "install frame $tries: disk.img ${allocated_mb:-0} MB allocated (was ${prev_alloc:-none})"
    if [ -n "$prev_alloc" ] && [ "${allocated_mb:-0}" = "$prev_alloc" ]; then
      grew=$(( grew + 1 ))
    else
      grew=0
    fi
    if [ "${allocated_mb:-0}" -lt 1200 ] && [ "$grew" -ge 20 ]; then
      log "the disk has not grown past ${allocated_mb:-0} MB in ten minutes and the installer has said nothing: nothing was written, so this run cannot be a tour"
      shot last-state
      log "stopping"
      kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
      mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
      kill $OB $XVFB 2>/dev/null
      log "done"
      exit 1
    fi
    prev_alloc="$allocated_mb"
    sleep 30
  done
  sleep 10; shot wizard-finished
  if grep -q "VIGIL-INSTALL:" serial.log 2>/dev/null; then
    log "the install is over after $tries frames"
  else
    # The loop above ends when the recording's own clock runs out. That is not
    # the installer finishing: on 1 January the tour stopped here at 30 frames
    # while dpkg was still unpacking firmware, and the next line called it a
    # finished install that left no boot loader. A run that ran out of time says
    # so, and stops; it does not photograph a desktop that was never installed.
    log "the recording ran out of time after $tries frames and the installer never wrote VIGIL-INSTALL: this is not a finished install"
    shot install-out-of-time
    log "stopping"
    kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
    mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
    kill $OB $XVFB 2>/dev/null
    log "done"
    exit 1
  fi

  # The installer's own log is in the guest, on a tmpfs that goes with it. Its
  # last line is on the serial console already: the verdict it writes when the
  # run ends, which is what this tour waits for above.

  # Before rebooting into it, ask the disk itself whether it carries a bootloader.
  # A finished-looking screen is not a verdict: the install can end with a failure
  # line, and a black screen is what a dead guest looks like too.
  ESPLOOP=$(sudo losetup --find --show --partscan disk.img 2>/dev/null || true)
  log "the disk's own table, as the host reads it:"
  sudo sfdisk -l disk.img 2>&1 | sed -n '1,12p' | while read -r line; do log "  $line"; done
  if [ -n "$ESPLOOP" ]; then
    sleep 3
    sudo partprobe "$ESPLOOP" 2>/dev/null || true
    sleep 2
    log "  loop devices: $(ls -1 ${ESPLOOP}* 2>/dev/null | tr '\n' ' ')"
    log "  blkid: $(sudo blkid ${ESPLOOP}* 2>&1 | tr '\n' '|')"
    sudo mkdir -p /mnt/esp
    if sudo mount -o ro "${ESPLOOP}p1" /mnt/esp 2>/tmp/esp.err; then
      if sudo test -f /mnt/esp/EFI/BOOT/BOOTX64.EFI; then
        log "the disk carries EFI/BOOT/BOOTX64.EFI"
      else
        log "the disk has no EFI/BOOT/BOOTX64.EFI: the install did not finish, so there is nothing to boot"
        sudo find /mnt/esp -maxdepth 3 | head -20
        sudo umount /mnt/esp || true
        shot last-state
        log "stopping"
        kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
        mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
        kill $OB $XVFB 2>/dev/null
        log "done"
        exit 1
      fi
      sudo umount /mnt/esp
    else
      log "could not mount the disk's EFI partition: $(tr '\n' ' ' </tmp/esp.err)"
    fi
    sudo losetup -d "$ESPLOOP" || true
  fi
fi


# What the installed system says about its own gate.
#
# The tour can photograph a text console for half an hour and learn nothing from
# it: on 31 December it did exactly that and then typed the password into the
# console. The machine has written the reason to its own disk, and the disk is
# here on the host, so the four files that name the failure are read from it
# instead of guessed at: lightdm's own log, its X server's log, the gate's own
# log, and Xorg's.
dump_installed_logs() {
  local loop root p f
  loop=$(sudo losetup --find --show --partscan disk.img 2>/dev/null || true)
  [ -n "$loop" ] || { log "the disk could not be looped, so its logs cannot be read"; return; }
  root=""
  for p in "${loop}"p*; do
    [ -b "$p" ] || continue
    sudo mkdir -p /mnt/installed-root
    if sudo mount -o ro "$p" /mnt/installed-root 2>/dev/null; then
      if [ -d /mnt/installed-root/etc/lightdm ]; then root=/mnt/installed-root; break; fi
      sudo umount /mnt/installed-root 2>/dev/null
    fi
  done
  if [ -z "$root" ]; then
    log "no partition on the disk carries /etc/lightdm"
    sudo losetup -d "$loop" 2>/dev/null
    return
  fi
  log "--- the installed system's own account of the gate"
  sudo grep -h "greeter-session" "$root"/etc/lightdm/lightdm.conf.d/*.conf 2>/dev/null \
    | while IFS= read -r f; do log "  told to run: $f"; done
  for f in /usr/bin/vigil-greeter /usr/share/xgreeters/vigil-greeter.desktop \
           /usr/bin/lightdm-gtk-greeter /usr/bin/Xorg /usr/lib/xorg/Xorg; do
    if sudo test -e "$root$f"; then log "  present: $f"; else log "  MISSING: $f"; fi
  done
  for f in var/log/lightdm/lightdm.log var/log/lightdm/x-0.log \
           var/log/vigil/greeter.log var/log/Xorg.0.log; do
    log "--- $f"
    if sudo test -s "$root/$f"; then
      sudo tail -40 "$root/$f" 2>/dev/null | while IFS= read -r p; do log "  $p"; done
    else
      log "  (empty or absent)"
    fi
  done
  sudo umount "$root" 2>/dev/null
  sudo losetup -d "$loop" 2>/dev/null
  log "--- end of the installed system's own account"
}

# ------------------------------------------------------------------- phase 3
# The installed system. The installer reboots into it by itself; the gate is the
# first thing on screen, and it is the only login card in the story because the
# live stick signs in on its own by design.
if [ "$STOP_AFTER" = "tour" ]; then
  log "phase 3: the installed system's first boot"
  # The machine must come back from the disk. Under UEFI the boot order lives in
  # the firmware's own variables, so asking the monitor to eject the CD was not
  # enough: the reset came back into the live image, and the six checks in that
  # recording said so ("this is a live session"). The guest is stopped and started
  # again with no CD attached, so there is nothing to fall back to. The capture is
  # of the screen, not of a window, so it keeps recording through the restart.
  log "restarting the guest with no CD, to boot what was installed"
  mon quit; sleep 3; kill $QPID 2>/dev/null; wait $QPID 2>/dev/null
  rm -f monitor.sock
  qemu-system-x86_64 \
    -machine q35 -accel tcg -smp 2 -m 4096 \
    -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
    -drive if=pflash,format=raw,file=OVMF_VARS.fd \
    -drive file=disk.img,format=raw,if=virtio \
    -smbios type=1,serial=VIGIL-RECORD,product=VIGIL-RECORD \
    -display gtk,show-menubar=off,zoom-to-fit=off \
    -serial file:serial-installed.log \
    -monitor unix:monitor.sock,server,nowait \
    -usb -device usb-tablet \
    -netdev user,id=n0 -device virtio-net-pci,netdev=n0 >qemu2.log 2>&1 &
  QPID=$!
  sleep 5
  WIN2=""
  for i in $(seq 1 20); do
    WIN2=$(xdotool search --class qemu 2>/dev/null | tail -1)
    [ -n "$WIN2" ] && break
    sleep 2
  done
  if [ -n "$WIN2" ]; then
    xdotool windowmove "$WIN2" 0 0 2>/dev/null
    xdotool windowsize "$WIN2" 1280 800 2>/dev/null
    log "second guest window $WIN2 at 0,0 1280x800"
  fi
  log "second guest pid $QPID"
  # The gate draws on VT7, exactly as the live session does, and until something
  # switches, the machine shows VT1 - a console. Phase 1 learned this; phase 3
  # never did, and it is the first thing that can make a working gate look dead.
  sleep 20; mon "sendkey ctrl-alt-f7"
  # the gate is up when something is drawn AND the picture has stopped changing:
  # a boot in progress changes every second, a login card waits.
  gate_up=0; gate_wait=1500
  stable=0; prevsig=""; deadline=$(( $(date +%s) + gate_wait ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    over && break
    shot gate-check
    now=$(sig gate-check)
    # and the same rule as the live boot: the picture is not the proof. The
    # installed system's own serial says lightdm started; the firmware's boot
    # menu looks drawn and steady too, and clicking at it would be the same
    # mistake in a second place.
    # lightdm says the boot reached the display manager; the greeter's card does
    # not tick, so the picture can be steady - unlike the live desktop, whose bar
    # carries a clock. The firmware's own boot menu cannot hold for 30 seconds.
    if drawn gate-check && grep -q 'lightdm' serial-installed.log 2>/dev/null \
       && [ -n "$prevsig" ] && [ "$now" = "$prevsig" ]; then
      stable=$(( stable + 1 ))
    else
      stable=0
    fi
    log "boot frame: signature $now, stable $stable"
    [ "$stable" -ge 2 ] && { log "the gate is drawn and steady"; gate_up=1; break; }
    prevsig=$now
    sleep 15
  done
  if [ "$gate_up" -eq 0 ]; then
    # No orange on that screen means it is a console, not the gate. Install test
    # 47 typed both passwords into a getty prompt and called a boot log a drawn
    # login screen; this tour did the same thing on 31 December at 21:47 - it
    # typed the password at a text console and then photographed a desktop that
    # was never there, and every still after it was the same console frame. So a
    # run that never drew the card types nothing. It stops, and the installed
    # system's own logs go into the record so the reason is named, not guessed.
    log "the installed system never drew its gate in ${gate_wait}s: not typing a password at a console"
    shot gate-missing
    dump_installed_logs
    log "stopping"
    kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
    mon quit; sleep 2; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
    kill $OB $XVFB 2>/dev/null
    log "done"
    exit 1
  fi
  sleep 40; shot gate
  # The card names the machine, not a person: one password field, and the account
  # is the one the installer made. This is the sign-in the video is about.
  type_str "$INSTALL_PASSWORD"; sleep 3; shot gate-typed
  mon "sendkey ret"; sleep 25; shot after-signin
  sleep 60; shot desktop-installed

  # ------------------------------------------------------------- the desktop
  log "phase 3b: the desktop"
  sleep 30; shot bar
  sleep 20; shot dock

  # ------------------------------------------------------------- the launcher
  log "phase 3c: the launcher"
  # Opened from the keyboard, not the pointer: Super+s is the panel's own
  # shortcut, and the mark button holds the focus when the panel comes up, so one
  # press of space opens the launcher the mark opens. The pointer is not used
  # anywhere in this tour any more - in the live guest it delivered no click to
  # the window under it, which is how a run recorded a wizard nobody drove.
  mon "sendkey meta_l-s"; sleep 20; shot security-panel-early
  mon "sendkey spc"; sleep 8; shot launcher-open
  if [ "$(sig launcher-open)" = "$(sig security-panel-early)" ]; then
    log "the launcher did not open on space: the panel is on screen but the popover is not"
  else
    log "the launcher opened"
  fi
  mon "sendkey esc"; sleep 5; shot launcher-closed

  # ------------------------------------------------------- the security panel,
  # the bar's network reading, and the six checks in text
  log "phase 3d: the security panel, the network reading and the six checks"
  sleep 40; shot security-panel
  mon "sendkey esc"; sleep 4
  # The bar reads NET from the interfaces, so it only has a rate to show while
  # bytes are moving: a file is pulled over the NIC and the bar is photographed
  # during the transfer, on the display, from the console that started it.
  mon "sendkey ctrl-alt-f2"; sleep 6
  # The installed system has no autologin - that lives in the live image only - so
  # the console asks for the account before it gives a shell.
  type_str "vigil"; sleep 1; mon "sendkey ret"; sleep 3; shot tty2-login-installed
  type_str "$INSTALL_PASSWORD"; sleep 1; mon "sendkey ret"; sleep 5
  type_line "curl -s -o /dev/null http://deb.debian.org/debian/dists/trixie/main/binary-amd64/Packages.gz"
  sleep 1
  mon "sendkey ctrl-alt-f7"; sleep 2
  shot bar-net; sleep 3; shot bar-net-2
  # and the six checks in full, in text, where every line can be read
  mon "sendkey ctrl-alt-f2"; sleep 4
  type_line "timeout 60 vigil checks"; sleep 45; shot tty2-checks
  # and who is listening on every interface, with the process named. The panel
  # reports four sockets and cannot say what owns them: an ordinary session sees
  # only its own processes. sudo asks for the password on the terminal and does
  # not echo it, so this shows the answer and nothing secret.
  # the notification card, on the machine and photographed there: started from
  # the console that is already signed in, so no click is needed, and the display
  # is photographed while the card is up.
  type_line "vigil-notify --name \"Security panel\" --text \"Tor routing went from OK to ACTION on this machine.\" --seconds 30 &"
  sleep 3
  mon "sendkey ctrl-alt-f7"; sleep 4; shot notification-card
  mon "sendkey ctrl-alt-f2"; sleep 4
  type_line "sudo ss -ltnp"; sleep 6
  type_str "$INSTALL_PASSWORD"; sleep 1; mon "sendkey ret"; sleep 10
  shot tty2-listeners
fi

# ------------------------------------------------------------------- the end
log "stopping"
kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
mon quit; sleep 3; kill $QPID 2>/dev/null; kill -9 $QPID 2>/dev/null
kill $OB $XVFB 2>/dev/null
ls -l raw.mkv still-desktop-live.png 2>/dev/null
ffprobe -v error -show_entries format=duration,size -of default=nw=1 raw.mkv 2>/dev/null || true
log "done"
