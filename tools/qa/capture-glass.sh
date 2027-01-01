#!/bin/sh
# Capture the glass surfaces from the real code: the bar's plate, the launcher's
# tool tiles, and a notification card.
#
#   ./tools/qa/capture-glass.sh [outdir]
#
# Everything here is the shipped widget tree running in a real X session
# (Xvfb) and photographed with scrot. Nothing is drawn for the photograph.
# What it does not show: a booted image. This machine has no VM, so the stills
# are the surfaces, not the handover from lightdm.
set -u
OUT=${1:-/tmp/vigil-glass}
KIT=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$OUT"
export KIT OUT
: >"$OUT/glass.log"

exec dbus-run-session -- bash -c '
set -u
export DISPLAY=:94 HOME=/tmp/glass-home
export XDG_CONFIG_DIRS=/etc/xdg XDG_DATA_DIRS=/usr/local/share:/usr/share
export XDG_CURRENT_DESKTOP=XFCE PYTHONPATH="$KIT/src"
mkdir -p "$HOME/.config"
LOG="$OUT/glass.log"
shot() { sleep "${2:-1.2}"; scrot -o "$OUT/$1.png" >>"$LOG" 2>&1; echo "shot $1 $(date +%T)" >>"$LOG"; }

Xvfb :94 -screen 0 1920x1080x24 -nolisten tcp >>"$LOG" 2>&1 &
sleep 2
python3 "$KIT/tools/qa/tour-wallpaper.py" "$KIT/brand/dist/wallpaper-1920x1080.png" >>"$LOG" 2>&1 &
sleep 1
mkdir -p "$HOME/.themes"
for t in Vigil Vigil-Dark; do rm -rf "$HOME/.themes/$t"; cp -r "$KIT/configs/desktop/usr/share/themes/$t" "$HOME/.themes/" 2>>"$LOG"; done
xfconf-query -c xfwm4 -p /general/theme -s Vigil >>"$LOG" 2>&1
xfconf-query -c xsettings -p /Net/ThemeName -s Vigil-Dark >>"$LOG" 2>&1
xfwm4 --replace >>"$LOG" 2>&1 &
sleep 2
# 1920x38 is the bar the image ships (bar.py default); the plate needs the height
python3 "$KIT/src/vigil/bar.py" --size 1920x38 --mark "$KIT/brand/dist/mark-24.png" >>"$LOG" 2>&1 &
python3 "$KIT/src/vigil/dock.py" --entries "$KIT/configs/desktop/usr/share/vigil/dock" --icons "$KIT/configs/desktop/usr/share/vigil/brand/dock" --at 12,430 >>"$LOG" 2>&1 &
sleep 4
shot 01-bar 1.0
convert "$OUT/01-bar.png" -crop 1920x90+0+0 +repage "$OUT/01-bar-crop.png" 2>>"$LOG"

place() {
  for i in $(seq 1 40); do
    w=$(xdotool search --name "Security" 2>/dev/null | tail -1)
    if [ -n "$w" ]; then xdotool windowmove "$w" 380 60; xdotool windowsize "$w" 1320 950; return 0; fi
    sleep 0.1
  done
}

python3 "$KIT/tools/qa/tour-launcher.py" >>"$LOG" 2>&1 &
P=$!
sleep 3
place
xdotool mousemove 1880 1060
sleep 1
# a query with real hits, so the tiles are the thing in the picture
xdotool search --name "Security" windowactivate --sync >>"$LOG" 2>&1
sleep 0.4
xdotool type --delay 90 "recon" >>"$LOG" 2>&1
sleep 1.2
shot 02-launcher-tiles 1.0
kill $P 2>/dev/null
sleep 0.6

python3 "$KIT/src/bin/vigil-notify" --name "Security panel" --text "Tor routing went from OK to ACTION on this machine." --seconds 12 >>"$LOG" 2>&1 &
N=$!
sleep 2.5
shot 03-notification 1.0
convert "$OUT/03-notification.png" -crop 900x260+1000+760 +repage "$OUT/03-notification-crop.png" 2>>"$LOG"
kill $N 2>/dev/null
sleep 0.4

# the panel itself, with the shared stylesheet, so the change is not only the
# three surfaces: this is the window the six checks are read in
python3 -m vigil.panel >>"$LOG" 2>&1 &
PN=$!
sleep 3
for i in $(seq 1 40); do
  w=$(xdotool search --name "VIGIL" 2>/dev/null | tail -1)
  if [ -n "$w" ]; then xdotool windowmove "$w" 300 80; xdotool windowsize "$w" 1320 900; break; fi
  sleep 0.1
done
xdotool mousemove 1900 1070
sleep 1.5
shot 04-panel 1.0
kill $PN 2>/dev/null
sleep 0.4

echo "done" >>"$LOG"
# the stills are taken; nothing here should hold the session open
pkill -x xfwm4 2>/dev/null
pkill -f "vigil/bar.py" 2>/dev/null
pkill -f "vigil/dock.py" 2>/dev/null
pkill -x Xvfb 2>/dev/null
exit 0
'
