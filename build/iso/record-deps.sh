#!/bin/sh
# What the recording needs on the runner.
#
# qemu-system-gui is the package that carries the GTK and SDL displays. Without
# it qemu-system-x86 starts, finds no display to draw into, and exits before the
# guest boots: the first recording run produced 69 seconds of an empty desktop
# and nothing else.
#
# openbox is not decoration either: without a window manager a full-screen window
# is never resized, and the capture would be a guest drawn into a corner.
# socat is the monitor, ffmpeg is x11grab, x11-utils is xdpyinfo for the check.
# tigervnc-viewer shows the guest: QEMU's own GTK and SDL windows captured a black
# frame twice, and whether that was the guest or the window could not be told.
# scrot takes the stills that decide "is anything drawn", imagemagick measures
# them: a dark desktop is a few kilobytes, so size proves nothing.
#
# The python3-gi and gir1.2-gtk-3.0 packages are for MODE=apps: without them the
# panel and the launcher exit with "Namespace Gtk not available" and the recording
# is of an empty desktop.
set -eu
apt-get update
apt-get install -y --no-install-recommends \
    qemu-system-x86 qemu-system-gui qemu-utils socat ffmpeg xvfb openbox x11-utils \
    scrot imagemagick xdotool \
    python3-gi gir1.2-gtk-3.0 python3-cairo python3-gi-cairo \
    fonts-jetbrains-mono fonts-noto-core ovmf
