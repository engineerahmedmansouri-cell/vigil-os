#!/bin/bash
# Record VIGIL's own surfaces running on a normal Linux machine.
#
# Every window here is the real code from src/: the panel, the launcher, the
# network panel, the gate, the first-run window. Nothing is drawn for the camera
# and nothing is a still. What it is not: a booted VIGIL image. That is a separate
# recording, and the video says which part is which.
set -u
KIT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-${OUT:-/tmp/apps-recording}}
mkdir -p "$OUT"
LOG="$OUT/record.log"
: >"$LOG"
export DISPLAY=:94 HOME=/tmp/rec-home XDG_CONFIG_DIRS=/etc/xdg \
       XDG_DATA_DIRS=/usr/local/share:/usr/share XDG_CURRENT_DESKTOP=XFCE \
       PYTHONPATH="$KIT/src"
mkdir -p "$HOME/.config"

log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$LOG"; }

Xvfb :94 -screen 0 1280x800x24 -nolisten tcp >>"$LOG" 2>&1 & XVFB=$!
sleep 2
openbox >>"$LOG" 2>&1 & OB=$!
sleep 1

python3 "$KIT/tools/qa/tour-wallpaper.py" "$KIT/brand/dist/wallpaper-1920x1080.png" >>"$LOG" 2>&1 &
sleep 1
mkdir -p "$HOME/.themes"
for t in Vigil Vigil-Dark; do rm -rf "$HOME/.themes/$t"; cp -r "$KIT/configs/desktop/usr/share/themes/$t" "$HOME/.themes/" 2>>"$LOG"; done

ffmpeg -nostdin -y -loglevel warning -f x11grab -framerate 15 -video_size 1280x800 \
  -i :94.0 -c:v libx264 -preset ultrafast -crf 22 -pix_fmt yuv420p "$OUT/raw.mkv" >"$OUT/ffmpeg.log" 2>&1 & FF=$!
sleep 2
log "recording started"

python3 "$KIT/src/vigil/bar.py" --size 1280x30 --mark "$KIT/brand/dist/mark-24.png" >>"$LOG" 2>&1 &
python3 "$KIT/src/vigil/dock.py" --entries "$KIT/configs/desktop/usr/share/vigil/dock" \
   --icons "$KIT/configs/desktop/usr/share/vigil/brand/dock" --at 12,430 >>"$LOG" 2>&1 &
sleep 4
log "bar and dock up"

# the first-run window: the machine page, then the view-mode page
python3 "$KIT/src/vigil/firstrun.py" >>"$LOG" 2>&1 &
FR=$!
sleep 6
log "first run on screen"
kill $FR 2>/dev/null; sleep 1

# the security panel, then the launcher inside it
python3 "$KIT/tools/qa/tour-panel.py" >>"$LOG" 2>&1 &
P=$!
sleep 5
for i in $(seq 1 40); do
  w=$(xdotool search --name "Security" 2>/dev/null | tail -1)
  [ -n "$w" ] && { xdotool windowmove "$w" 120 40; xdotool windowsize "$w" 1040 720; break; }
  sleep 0.2
done
sleep 5
log "panel on screen"
kill $P 2>/dev/null; sleep 1

python3 "$KIT/tools/qa/tour-launcher.py" >>"$LOG" 2>&1 &
P=$!
sleep 6
for i in $(seq 1 40); do
  w=$(xdotool search --name "Security" 2>/dev/null | tail -1)
  [ -n "$w" ] && { xdotool windowmove "$w" 120 40; xdotool windowsize "$w" 1040 720; break; }
  sleep 0.2
done
sleep 5
log "launcher on screen"
xdotool search --name "Security" windowactivate --sync >>"$LOG" 2>&1
sleep 1
xdotool type --delay 90 "nmap" >>"$LOG" 2>&1
sleep 4
log "launcher filtered to nmap"
kill $P 2>/dev/null; sleep 1

# the network panel
python3 "$KIT/src/vigil/network.py" >>"$LOG" 2>&1 &
N=$!
sleep 7
log "network panel on screen"
kill $N 2>/dev/null; sleep 1

kill $FF 2>/dev/null; sleep 2; kill -9 $FF 2>/dev/null
kill $OB $XVFB 2>/dev/null
ls -l "$OUT/raw.mkv" 2>/dev/null
log "done"
