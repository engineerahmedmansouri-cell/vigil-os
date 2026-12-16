#!/bin/bash
# Capture the entry and the first-run flow from the real code, at 1920x1080.
#
#   ./configs/desktop/capture-entry.sh [outdir]
#
# What it proves and what it does not: these are the shipped GTK surfaces,
# running in a real X session (Xvfb), captured with scrot. They are not a
# booted ISO - this machine has no VM and no qemu - so the stills show the
# window, not the handover from lightdm.
set -u
KIT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-/tmp/vigil-entry}
mkdir -p "$OUT"
export HOME=${VIGIL_CAPTURE_HOME:-/tmp/vigil-capture-home}
mkdir -p "$HOME"
export DISPLAY=:99

pkill -9 -x Xvfb 2>/dev/null
sleep 0.4
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp >/tmp/vigil-xvfb.log 2>&1 &
sleep 1.2

shot() { scrot -o "$OUT/$1.png"; }
gate() { python3 "$KIT/src/bin/vigil-greeter" "$@" >/tmp/vigil-gate.log 2>&1 & echo $!; }

cd "$KIT" || exit 1

APP=$(gate --demo --freeze 3 --user vigil)
sleep 3
xdotool search --sync --name "VIGIL OS" >/tmp/vigil-wids.txt 2>/dev/null
shot 01-entry
W=$(head -1 /tmp/vigil-wids.txt)
xdotool windowactivate --sync "$W" 2>/dev/null
xdotool mousemove 1400 460 click 1
sleep 0.4
xdotool type --delay 45 "wrongpass"
sleep 0.4
shot 02-entry-typing
xdotool key Return
sleep 0.9
shot 03-entry-refused
kill "$APP" 2>/dev/null
sleep 0.4

A=$(gate --demo --state open --freeze 0.25 --user vigil); sleep 2.6; shot 04-gate-opening-025; kill "$A" 2>/dev/null; sleep 0.3
A=$(gate --demo --state open --freeze 0.55 --user vigil); sleep 2.6; shot 05-gate-opening-055; kill "$A" 2>/dev/null; sleep 0.3
A=$(gate --demo --state open --freeze 0.85 --user vigil); sleep 2.6; shot 06-gate-opening-085; kill "$A" 2>/dev/null; sleep 0.3

rm -f "$HOME/.config/vigil/firstrun.done"
python3 "$KIT/src/bin/vigil-firstrun" --force >/tmp/vigil-firstrun.log 2>&1 &
FR=$!
sleep 2.5
shot 07-firstrun-machine
xdotool key Return
sleep 0.8
shot 08-firstrun-how-much
xdotool key Return
sleep 0.6
kill "$FR" 2>/dev/null

pkill -9 -x Xvfb 2>/dev/null
ls -l "$OUT"
