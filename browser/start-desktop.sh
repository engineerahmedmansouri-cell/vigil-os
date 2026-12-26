#!/usr/bin/env bash
# VIGIL في المتصفح: بيشغّل سطح مكتب فيجيل (XFCE بنفس إعدادات الريبو) على جهاز
# Linux من غير شاشة، وبيقدمه على بورت واحد كصفحة noVNC.
#
# الاستخدام:  bash browser/start-desktop.sh [PORT]
# الافتراضي PORT=6080. السكربت بيطبع اللينك اللي يتفتح في المتصفح.
#
# ملاحظات صريحة:
# - ده سطح مكتب فيجيل الحقيقي (نفس configs/desktop)، مش الـISO جوّا المتصفح.
# - الجهاز لازم يفضل شغال؛ لو الجهاز نام أو اتقفل، اللينك بيموت.
# - البورت لازم يكون عام (public) عشان اللينك يفتح من أي متصفح من غير تسجيل دخول.
set -euo pipefail

PORT="${1:-6080}"
DISPLAY_NUM="${DISPLAY_NUM:-1}"
GEOMETRY="${GEOMETRY:-1600x900x24}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

say() { printf '%s\n' "$*" >&2; }

need_root() {
  if [ "$(id -u)" -ne 0 ]; then
    say "محتاج صلاحية root للتثبيت (sudo). بجرّب sudo…"
    exec sudo -E bash "$0" "$@"
  fi
}

install_packages() {
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y --no-install-recommends \
    xvfb x11vnc novnc websockify \
    xfce4-session xfce4-panel xfwm4 xfdesktop4 xfce4-terminal \
    xfce4-systemload-plugin thunar mousepad \
    greybird-gtk-theme elementary-xfce-icon-theme dbus-x11
}

apply_desktop_configs() {
  # نفس ملفات الإعداد اللي الـISO بيحطها في /etc/xdg
  if [ -d "$REPO_ROOT/configs/desktop/xdg" ]; then
    cp -r "$REPO_ROOT/configs/desktop/xdg/." /etc/xdg/
    say "اتنسخت إعدادات سطح المكتب من الريبو إلى /etc/xdg"
  else
    say "تحذير: configs/desktop/xdg مش موجودة، السطح هيطلع بإعداد XFCE الافتراضي"
  fi
  if [ -d "$REPO_ROOT/configs/desktop/usr/share/backgrounds/vigil" ]; then
    mkdir -p /usr/share/backgrounds/vigil
    cp -r "$REPO_ROOT/configs/desktop/usr/share/backgrounds/vigil/." /usr/share/backgrounds/vigil/
  fi
  if [ -d "$REPO_ROOT/configs/desktop/usr/share/themes/Vigil" ]; then
    mkdir -p /usr/share/themes
    cp -r "$REPO_ROOT/configs/desktop/usr/share/themes/Vigil" /usr/share/themes/ 2>/dev/null || true
  fi
}

start_x() {
  pkill -f "Xvfb :${DISPLAY_NUM}" 2>/dev/null || true
  Xvfb ":${DISPLAY_NUM}" -screen 0 "$GEOMETRY" -nolisten tcp &
  sleep 1
  export DISPLAY=":${DISPLAY_NUM}"
  # جلسة سطح المكتب
  dbus-launch --exit-with-session xfce4-session >/tmp/vigil-session.log 2>&1 &
  sleep 3
  x11vnc -display ":${DISPLAY_NUM}" -localhost -forever -shared -nopw -quiet -bg -o /tmp/vigil-x11vnc.log
  sleep 1
}

serve_web() {
  local web_root="/usr/share/novnc"
  [ -d "$web_root" ] || web_root="/usr/share/novnc/app"
  websockify --web "$web_root" "$PORT" "localhost:5900" >/tmp/vigil-websockify.log 2>&1 &
  sleep 1
  say "السطح شغال. اللينك: http://localhost:${PORT}/vnc.html?autoconnect=1&resize=scale"
  if [ -n "${CODESPACE_NAME:-}" ] && [ -n "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]; then
    say "من برّه: https://${CODESPACE_NAME}-${PORT}.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}/vnc.html?autoconnect=1&resize=scale"
  fi
}

need_root "$@"
if [ "${VIGIL_SKIP_INSTALL:-0}" = "1" ]; then
  say "تخطّي التثبيت (VIGIL_SKIP_INSTALL=1)"
else
  install_packages
fi
apply_desktop_configs
start_x
serve_web
wait
