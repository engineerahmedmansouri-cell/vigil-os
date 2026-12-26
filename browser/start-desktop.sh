#!/usr/bin/env bash
# VIGIL في المتصفح: بيشغّل شريط فيجيل ودوك فيجيل (برامج فيجيل نفسها، مش XFCE)
# على شاشة X افتراضية، وبيقدّمها على بورت واحد كصفحة noVNC.
#
# الاستخدام:  bash browser/start-desktop.sh [PORT]
#
# ليه مش جلسة XFCE كاملة: اللي أحمد عايز يشوفه هو سطح فيجيل — الشريط العلوي
# بالمساحات الأربعة وعدّاد الموارد، والدوك. دول برامج فيجيل (src/bin/vigil-bar
# وsrc/bin/vigil-dock). فمحتاجين مدير نوافذ خفيف بس عشان النوافذ تتحرك وتتقفل.
set -euo pipefail

PORT="${1:-6080}"
DISPLAY_NUM="${DISPLAY_NUM:-1}"
GEOMETRY="${GEOMETRY:-1600x900x24}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

say() { printf '%s\n' "$*" >&2; }

install_packages() {
  if [ "${VIGIL_SKIP_INSTALL:-0}" = "1" ]; then
    say "تخطّي التثبيت (VIGIL_SKIP_INSTALL=1)"
    return
  fi
  local sudo=""
  [ "$(id -u)" -ne 0 ] && sudo="sudo"
  export DEBIAN_FRONTEND=noninteractive
  $sudo apt-get update -qq
  $sudo apt-get install -y --no-install-recommends \
    xvfb openbox x11vnc novnc websockify x11-xserver-utils \
    python3-gi gir1.2-gtk-3.0 python3-cairo \
    fonts-dejavu-core fonts-noto-core
}

stage_share() {
  # نفس شجرة /usr/share/vigil اللي الـISO بيثبتها، بس من غير ما نكتب على النظام
  SHARE="$(mktemp -d /tmp/vigil-share.XXXXXX)"
  if [ -d "$REPO_ROOT/configs/desktop/usr/share/vigil" ]; then
    cp -r "$REPO_ROOT/configs/desktop/usr/share/vigil/." "$SHARE/"
  fi
  mkdir -p "$SHARE/brand"
  for size in 24 48 128; do
    if [ -f "$REPO_ROOT/brand/dist/mark-${size}.png" ] && [ ! -f "$SHARE/brand/mark-${size}.png" ]; then
      cp "$REPO_ROOT/brand/dist/mark-${size}.png" "$SHARE/brand/"
    fi
  done
  say "شجرة المشاركة: $SHARE"
}

start_x() {
  pkill -f "Xvfb :${DISPLAY_NUM}" 2>/dev/null || true
  Xvfb ":${DISPLAY_NUM}" -screen 0 "$GEOMETRY" -nolisten tcp >/tmp/vigil-xvfb.log 2>&1 &
  sleep 1
  export DISPLAY=":${DISPLAY_NUM}"
  xsetroot -solid "#0d1017" 2>/dev/null || true
  openbox >/tmp/vigil-openbox.log 2>&1 &
  sleep 2
}

start_vigil_desktop() {
  export DISPLAY=":${DISPLAY_NUM}"
  export VIGIL_SHARE="$SHARE"
  export PYTHONPATH="$REPO_ROOT/src"
  ( cd "$REPO_ROOT" && python3 src/bin/vigil-bar >/tmp/vigil-bar.log 2>&1 & )
  sleep 1
  ( cd "$REPO_ROOT" && python3 src/bin/vigil-dock >/tmp/vigil-dock.log 2>&1 & )
  sleep 2
  say "الشريط: $(pgrep -fc vigil-bar || true) عملية، الدوك: $(pgrep -fc vigil-dock || true) عملية"
}

serve_web() {
  x11vnc -display ":${DISPLAY_NUM}" -localhost -forever -shared -nopw -quiet -bg -o /tmp/vigil-x11vnc.log
  sleep 1
  local web_root="/usr/share/novnc"
  [ -d "$web_root" ] || web_root="/usr/share/novnc/app"
  websockify --web "$web_root" "$PORT" "localhost:5900" >/tmp/vigil-websockify.log 2>&1 &
  sleep 1
  say "السطح شغال. اللينك: http://localhost:${PORT}/vnc.html?autoconnect=1&resize=scale"
  if [ -n "${CODESPACE_NAME:-}" ] && [ -n "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]; then
    say "من برّه: https://${CODESPACE_NAME}-${PORT}.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}/vnc.html?autoconnect=1&resize=scale"
  fi
}

install_packages
stage_share
start_x
start_vigil_desktop
serve_web
wait
