#!/bin/bash
# Is there a bar on the screen, or only a process that says there is one?
#
# iso-20261223-2009 booted with `python3 /usr/local/bin/vigil-bar` in the process
# list and a completely black top thirty pixels in the photograph. The soak
# counted `bar=1` because it counted processes, so the run reported PASS on a
# screen with no bar on it. Two questions, asked separately, both from evidence:
#
#   1. the bar's own window says it is mapped, at the screen's width and at 0,0
#      (printed to the serial console by vigil-session from bar-state.txt)
#   2. the top thirty pixels of the photograph are not one flat colour
#
# Either one failing fails the run. A screenshot alone cannot tell a bar from a
# black strip; a log line alone cannot tell a window from a wish.
#
# usage: bar-verdict.sh <work-dir>
set -uo pipefail

WORK="${1:?usage: bar-verdict.sh <work-dir>}"
cd "$WORK" || exit 1

fail=0

echo "=== bar verdict"

if [ ! -f desktop.png ]; then
    echo "::error::no desktop.png: there is no photograph to judge the bar by"
    exit 1
fi

WIDTH=$(identify -format '%w' desktop.png 2>/dev/null || echo 0)
echo "--- photograph is ${WIDTH} px wide"

# --- 2. the pixels -------------------------------------------------------
# A bar that is drawn has text, a mark and a 1px rule in it: many colours. The
# root window without a wallpaper and without a bar is one colour.
COLORS=$(convert desktop.png -crop "${WIDTH}x30+0+0" +repage -format '%k' info: 2>/dev/null || echo 0)
echo "--- top 30 rows hold ${COLORS} distinct colours"
if [ "${COLORS:-0}" -le 2 ]; then
    echo "::error::the top 30 pixels of the screen are ${COLORS} colours: nothing is drawn there. A bar process exists but the bar is not on the screen."
    fail=1
fi

# --- 1. the window's own report -----------------------------------------
if ! grep -q '=== bar state' serial.log 2>/dev/null; then
    echo "::error::the session never printed the bar's state to the serial console, so nothing here says the bar's window exists"
    fail=1
else
    sed -n '/=== bar state/,/=== end bar state/p' serial.log | sed 's/^/    /'
    # The state file is a timeline and its first line is written before the
    # window exists, so it always says mapped=0. The question is what the window
    # was doing by the end: the last line is the answer. This gate read the first
    # line on iso-20261226-1806 and failed a boot whose bar was on the screen.
    STATE=$(sed -n '/=== bar state/,/=== end bar state/p' serial.log | grep 'mapped=' | tail -1)
    if [ -z "$STATE" ]; then
        echo "::error::the bar's state block carries no mapped= line: it never wrote bar-state.txt"
        fail=1
    else
        # the line is a timeline entry: a time, the event, then the fields, so
        # the match cannot be anchored at the start of the line
        case "$STATE" in
            *mapped=1*) echo "--- the bar's window says it is mapped" ;;
            *) echo "::error::the bar's window is not mapped ($STATE)"; fail=1 ;;
        esac
        GEOM=$(printf '%s' "$STATE" | sed -n 's/.*geom=\([0-9]*x[0-9]*+[0-9]*+[0-9]*\).*/\1/p')
        GW=$(printf '%s' "$GEOM" | cut -dx -f1)
        GH=$(printf '%s' "$GEOM" | cut -dx -f2 | cut -d+ -f1)
        GX=$(printf '%s' "$GEOM" | cut -d+ -f2)
        GY=$(printf '%s' "$GEOM" | cut -d+ -f3)
        echo "--- geometry ${GEOM:-none} (width $GW height $GH at $GX,$GY)"
        if [ "${GH:-0}" -lt 20 ] || [ "${GH:-0}" -gt 60 ]; then
            echo "::error::the bar's window is ${GH} px tall; the bar is 30"
            fail=1
        fi
        if [ "${GY:-1}" -ne 0 ]; then
            echo "::error::the bar's window sits at y=$GY, not at the top edge"
            fail=1
        fi
        if [ "${WIDTH:-0}" -gt 0 ] && [ "${GW:-0}" -lt $(( WIDTH - 8 )) ]; then
            echo "::error::the bar's window is ${GW} px wide on a ${WIDTH} px screen: it does not reach across"
            fail=1
        fi
    fi
    XFWM=$(sed -n '/=== bar state/,/=== end bar state/p' serial.log | sed -n 's/^--- xfwm4: *//p' | head -1)
    if [ "${XFWM:-0}" = "0" ]; then
        echo "::error::no window manager is running: nothing has a titlebar and a dock-type window's position is nobody's job"
        fail=1
    fi
    # The desktop itself: iso-20261226-1806 had the bar drawn above a black
    # screen with a "Session Manager Error" dialog in the middle of it, because
    # xfce4-session started nothing. A bar over an empty screen is not a desktop.
    XFDS=$(sed -n '/=== bar state/,/=== end bar state/p' serial.log | sed -n 's/^--- xfdesktop: *//p' | head -1)
    if [ "${XFDS:-0}" = "0" ]; then
        echo "::error::no desktop process (xfdesktop) is running: there is nothing to draw the wallpaper or the desktop, and the screen is a bar over black"
        fail=1
    fi
    # pgrep -c prints 0 and exits non-zero, so the line can carry a second "0"
    # from the fallback echo: take the first field and nothing else
    XFSESS=$(sed -n '/=== bar state/,/=== end bar state/p' serial.log | sed -n 's/^--- xfce4-session: *//p' | head -1 | awk '{print $1}')
    case "${XFSESS:-0}" in ''|0|0*) XFSESS=0 ;; esac
    if [ "${XFSESS:-0}" != "0" ]; then
        echo "::warning::xfce4-session is running; it is the program that could not load a session, and the desktop is not started by it any more"
    fi
    WALL=$(sed -n '/=== bar state/,/=== end bar state/p' serial.log | sed -n 's/^--- wallpaper: *//p' | head -1)
    echo "--- wallpaper log: ${WALL:-nothing}"
    case "$WALL" in
        *"could not"*) echo "::error::the wallpaper was not set: ${WALL}"; fail=1 ;;
    esac
fi

if [ "$fail" -ne 0 ]; then
    echo "=== bar verdict: FAILED"
    exit 1
fi
echo "=== bar verdict: PASSED — the window is mapped and the top of the screen has a bar drawn on it"
