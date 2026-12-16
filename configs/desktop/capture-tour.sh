#!/bin/sh
# The tour: every surface VIGIL puts on screen, captured from this tree at
# 1920x1080, one file per screen.
#
# Nothing here is drawn for the photograph. The bar and the dock are
# src/vigil/bar.py and src/vigil/dock.py, the wallpaper is the brand file, the
# security panel, the launcher, the gate and the first run are the real widget
# trees, and the terminal is a real terminal running the real CLI.
#
#   ./configs/desktop/capture-tour.sh /tmp/tour
set -u
OUT=${1:-/tmp/tour}
KIT=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$OUT"
export KIT OUT
: >"$OUT/tour.log"

exec dbus-run-session -- bash -c '
set -u
export DISPLAY=:93 HOME=/tmp/tour-home
export XDG_CONFIG_DIRS=/etc/xdg XDG_DATA_DIRS=/usr/local/share:/usr/share
export XDG_CURRENT_DESKTOP=XFCE PYTHONPATH="$KIT/src"
mkdir -p "$HOME/.config"
LOG="$OUT/tour.log"
shot() { sleep "${2:-1.4}"; scrot -o "$OUT/$1.png" >>"$LOG" 2>&1; echo "shot $1 $(date +%T)" >>"$LOG"; }

Xvfb :93 -screen 0 1920x1080x24 -nolisten tcp >>"$LOG" 2>&1 &
sleep 2
python3 "$KIT/configs/desktop/tour-wallpaper.py" "$KIT/brand/dist/wallpaper-1920x1080.png" >>"$LOG" 2>&1 &
sleep 1
mkdir -p "$HOME/.themes"
for t in Vigil Vigil-Dark; do rm -rf "$HOME/.themes/$t"; cp -r "$KIT/configs/desktop/usr/share/themes/$t" "$HOME/.themes/" 2>>"$LOG"; done
xfconf-query -c xfwm4 -p /general/theme -s Vigil >>"$LOG" 2>&1
xfconf-query -c xfwm4 -p /general/title_font -s "JetBrains Mono Medium 9" >>"$LOG" 2>&1
xfconf-query -c xsettings -p /Net/ThemeName -s Vigil-Dark >>"$LOG" 2>&1
xfwm4 --replace >>"$LOG" 2>&1 &
sleep 2
python3 "$KIT/src/vigil/bar.py" --size 1920x30 --mark "$KIT/brand/dist/mark-24.png" >>"$LOG" 2>&1 &
python3 "$KIT/src/vigil/dock.py" --entries "$KIT/configs/desktop/usr/share/vigil/dock" --icons "$KIT/configs/desktop/usr/share/vigil/brand/dock" --at 12,430 >>"$LOG" 2>&1 &
sleep 4

place() { # the panel is our own window; put it where the shot wants it
  for i in $(seq 1 40); do
    w=$(xdotool search --name "Security" 2>/dev/null | tail -1)
    if [ -n "$w" ]; then xdotool windowmove "$w" 380 40; xdotool windowsize "$w" 1320 950; return 0; fi
    sleep 0.1
  done
}

python3 "$KIT/configs/desktop/tour-panel.py" >>"$LOG" 2>&1 &
P=$!
sleep 3.5
place
sleep 0.4
shot 01-desktop 1.0
kill $P 2>/dev/null
sleep 0.5

python3 "$KIT/configs/desktop/tour-launcher.py" >>"$LOG" 2>&1 &
P=$!
sleep 3
place
xdotool mousemove 1880 1060
sleep 1
sleep 0.4
shot 02-launcher 1.0
# The field answers arithmetic as well as filtering, so show it doing that.
xdotool search --name "Security" windowactivate --sync >>"$LOG" 2>&1
sleep 0.3
xdotool type --delay 90 "8*7" >>"$LOG" 2>&1
sleep 0.8
shot 09-launcher-field 1.0
kill $P 2>/dev/null
sleep 0.5

mkdir -p /tmp/tour-bin
printf "#!/bin/sh\nexec python3 %s/src/bin/vigil \"\$@\"\n" "$KIT" > /tmp/tour-bin/vigil
chmod +x /tmp/tour-bin/vigil
printf ". %s/configs/desktop/etc/profile.d/vigil-prompt.sh\nexport PATH=/tmp/tour-bin:\$PATH\ncd /tmp\nclear\n" "$KIT" > /tmp/tour-rc.sh
xfce4-terminal --fullscreen --disable-server --command="bash --rcfile /tmp/tour-rc.sh -i" >>"$LOG" 2>&1 &
T=$!
sleep 4.5
xdotool search --class xfce4-terminal windowactivate --sync >>"$LOG" 2>&1
sleep 0.6
xdotool type --delay 40 "vigil status" >>"$LOG" 2>&1
xdotool key Return >>"$LOG" 2>&1
sleep 2.2
xdotool type --delay 40 "nmap -sV 127.0.0.1" >>"$LOG" 2>&1
xdotool key Return >>"$LOG" 2>&1
sleep 2.2
shot 03-terminal 1.0
kill $T 2>/dev/null; pkill -x xfce4-terminal 2>/dev/null
sleep 0.5

gate() { python3 "$KIT/src/bin/vigil-greeter" "$@" >>"$LOG" 2>&1 & echo $!; }
G=$(gate --demo --freeze 3 --user vigil); sleep 3; shot 04-gate 1.0; kill "$G" 2>/dev/null; sleep 0.5
G=$(gate --demo --state fail --user vigil); sleep 3; shot 05-gate-refused 1.0; kill "$G" 2>/dev/null; sleep 0.5
G=$(gate --demo --state open --freeze 0.55 --user vigil); sleep 3; shot 06-gate-opening 1.0; kill "$G" 2>/dev/null; sleep 0.5

rm -f "$HOME/.config/vigil/firstrun.done"
python3 "$KIT/src/bin/vigil-firstrun" --force >>"$LOG" 2>&1 &
F=$!
sleep 3.5
shot 07-firstrun-machine 1.0
xdotool search --name "VIGIL" windowactivate --sync >>"$LOG" 2>&1
xdotool key Return >>"$LOG" 2>&1
sleep 1.5
shot 08-firstrun-how-much 1.0
kill $F 2>/dev/null
sleep 0.5
echo done >>"$LOG"
'
