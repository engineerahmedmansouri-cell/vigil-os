#!/bin/bash
# Capture the installer's three steps. Real GTK session under Xvfb, not a mock.
# Usage: configs/desktop/capture-installer.sh /tmp/installer
set -u
KIT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-/tmp/installer}
mkdir -p "$OUT"
LOG="$OUT/installer.log"
: >"$LOG"
shot() { sleep "${2:-1.2}"; scrot -o "$OUT/$1.png" >>"$LOG" 2>&1; echo "shot $1 $(date +%T)" >>"$LOG"; }

Xvfb :92 -screen 0 1280x820x24 -nolisten tcp >>"$LOG" 2>&1 &
XP=$!
sleep 2
export DISPLAY=:92
mkdir -p "$HOME/.themes"
for t in Vigil Vigil-Dark; do rm -rf "$HOME/.themes/$t"; cp -r "$KIT/configs/desktop/usr/share/themes/$t" "$HOME/.themes/" 2>>"$LOG"; done
xfconf-query -c xfwm4 -p /general/theme -s Vigil >>"$LOG" 2>&1
xfconf-query -c xsettings -p /Net/ThemeName -s Vigil-Dark >>"$LOG" 2>&1
xfwm4 --replace >>"$LOG" 2>&1 &
sleep 1.5
python3 "$KIT/configs/desktop/tour-wallpaper.py" "$KIT/brand/dist/wallpaper-1920x1080.png" >>"$LOG" 2>&1 &
sleep 1

run() { GTK_THEME=Vigil-Dark python3 "$KIT/src/vigil/installer.py" "$@" >>"$LOG" 2>&1 & P=$!; sleep 2.6; }

run --step 0
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
shot 01-where 1.0
kill $P 2>/dev/null; sleep 0.4

run --step 1 --path main
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
shot 02-target 1.0
kill $P 2>/dev/null; sleep 0.4

run --step 2 --path flash --target /dev/sdb
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
shot 03-plan-flash 1.0
kill $P 2>/dev/null; sleep 0.4

run --step 2 --path main --target /dev/nvme0n1
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
shot 04-plan-main 1.0
kill $P 2>/dev/null

run --step 3 --path flash --target /dev/vigil-demo-not-a-disk
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
xdotool type --delay 60 "sdb" >>"$LOG" 2>&1
sleep 0.8
shot 05-confirm-wrong 1.0
kill $P 2>/dev/null; sleep 0.4

# The failure path, on a device that cannot exist, so nothing is touched.
run --step 3 --path flash --target /dev/vigil-demo-not-a-disk
xdotool search --name "VIGIL OS - Install" windowsize %1 1180 780 windowmove %1 40 20 >>"$LOG" 2>&1
xdotool type --delay 40 "vigil-demo-not-a-disk" >>"$LOG" 2>&1
sleep 0.5
xdotool key Return >>"$LOG" 2>&1
sleep 2.5
shot 06-run-failed 1.0
kill $P 2>/dev/null

kill $XP 2>/dev/null
echo "done" >>"$LOG"
