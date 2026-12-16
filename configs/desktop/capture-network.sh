#!/bin/bash
# Capture the network panel and its preview-before-change dialog.
set -u
KIT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-/tmp/network}
mkdir -p "$OUT"; LOG="$OUT/network.log"; : >"$LOG"
shot() { sleep "${2:-1.2}"; scrot -o "$OUT/$1.png" >>"$LOG" 2>&1; echo "shot $1 $(date +%T)" >>"$LOG"; }
Xvfb :90 -screen 0 1100x760x24 -nolisten tcp >>"$LOG" 2>&1 &
XP=$!
sleep 2
export DISPLAY=:90
mkdir -p "$HOME/.themes"
for t in Vigil Vigil-Dark; do rm -rf "$HOME/.themes/$t"; cp -r "$KIT/configs/desktop/usr/share/themes/$t" "$HOME/.themes/" 2>>"$LOG"; done
xfconf-query -c xfwm4 -p /general/theme -s Vigil >>"$LOG" 2>&1
xfconf-query -c xsettings -p /Net/ThemeName -s Vigil-Dark >>"$LOG" 2>&1
xfwm4 --replace >>"$LOG" 2>&1 &
sleep 1.5
python3 "$KIT/configs/desktop/tour-wallpaper.py" "$KIT/brand/dist/wallpaper-1920x1080.png" >>"$LOG" 2>&1 &
sleep 1
GTK_THEME=Vigil-Dark python3 "$KIT/src/vigil/network.py" >>"$LOG" 2>&1 &
P=$!
sleep 3
xdotool search --name "VIGIL OS - Network" windowsize %1 1000 700 windowmove %1 40 20 >>"$LOG" 2>&1
shot 01-network 1.0
kill $P 2>/dev/null; sleep 0.5
GTK_THEME=Vigil-Dark python3 "$KIT/src/vigil/network.py" --preview eth0 up >>"$LOG" 2>&1 &
P=$!
sleep 3
xdotool search --name "VIGIL OS - Network" windowsize %1 1000 700 windowmove %1 40 20 >>"$LOG" 2>&1
shot 02-preview 1.2
kill $P 2>/dev/null
kill $XP 2>/dev/null
echo done >>"$LOG"
