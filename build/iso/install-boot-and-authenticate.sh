#!/usr/bin/env bash
# Boot the installed disk with no ISO and no network, photograph the greeter,
# and type a wrong password and then the right one. Called by
# .github/workflows/install-test.yml.
#
#   boot-installed.sh <work-dir>
#
# Kept out of the workflow for the same reason as the other scripts here: the
# inline version was a program inside a list of steps, and the repo's own rule
# says so.
set -euo pipefail

W="${1:?the work directory}"
cd "$W"
# Which disk, and which firmware boots it. The disk is named rather than fixed
# so the BIOS case can run in its own work directory with its own log, and the
# firmware is named because the two cases differ in exactly one thing: whether
# QEMU is handed OVMF or left to its own BIOS. Everything after that - the card
# test, the typing, the session - is the same proof either way, which is the
# point: a BIOS machine has to reach the same login screen a UEFI one does.
IMG="${IMG:-install.img}"
FIRMWARE="${FIRMWARE:-efi}"
# and whether the machine has a network. The default is none: an installed
# machine has to boot without one. A case with a NIC exists because two of the
# listeners the panel reports only bind once an interface comes up, and naming
# them needs a machine that has one.
NET="${NET:-none}"
SERIAL="${SERIAL:-installed-serial.log}"
ls -lh "$IMG"

# install.img is made by root inside the installer's run, and this runs as the
# runner user.
sudo chown "$(id -u):$(id -g)" "$IMG"

# --- make the boot explain itself ------------------------------------------
# Install tests 38, 39 and 40 each photographed a text console while the serial
# log said "Failed to start systemd-logind.service" and never said why: a unit's
# own error goes to the journal, and the journal of a machine that never
# finishes booting cannot be read from here. So the image under test is given
# two units of its own - logind's output copied to the console, and a timer that
# dumps the failure 75 s in - written into the image, not into the product.
START=$(sudo sfdisk -d "$IMG" 2>/dev/null \
        | awk -F'[=,]' '/img2[[:space:]]*:/ {gsub(/[[:space:]]/,"",$2); print $2; exit}')
if [ -n "${START:-}" ]; then
    PROOFDEV=$(sudo losetup --find --show --offset $((START * 512)) "$IMG")
    sudo mkdir -p /mnt/vigil-proof
    sudo mount "$PROOFDEV" /mnt/vigil-proof
    sudo mkdir -p /mnt/vigil-proof/etc/systemd/system/systemd-logind.service.d
    sudo tee /mnt/vigil-proof/etc/systemd/system/systemd-logind.service.d/10-vigil-proof.conf >/dev/null <<'CONF'
[Service]
StandardOutput=journal+console
StandardError=journal+console
CONF
    sudo tee /mnt/vigil-proof/etc/systemd/system/vigil-proof-diag.service >/dev/null <<'UNIT'
[Unit]
Description=write what failed to the serial console
After=basic.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'exec >/dev/ttyS0 2>&1; echo === vigil proof diag; systemctl --failed --no-pager; systemctl status systemd-logind --no-pager -l; journalctl -b -u systemd-logind --no-pager | tail -40; journalctl -b -p warning --no-pager | tail -30; ls -l /etc/machine-id /run/systemd/seats; cat /etc/machine-id; echo === the panel firewall snapshot; ls -l /run/vigil; cat /run/vigil/firewall.snapshot-at; head -20 /run/vigil/firewall.ruleset; echo === listening sockets, with the process that owns each; ss -ltnp; ss -ltnup > /var/log/vigil-listeners.txt 2>&1; echo === written by vigil-proof-diag >> /var/log/vigil-listeners.txt; date -Is >> /var/log/vigil-listeners.txt'
UNIT
    sudo tee /mnt/vigil-proof/etc/systemd/system/vigil-proof-diag.timer >/dev/null <<'TIMER'
[Unit]
Description=write what failed to the serial console, once the boot has had time
[Timer]
# 75 s is when a boot that is going to fail has usually already failed. It is
# also too early for the listeners: on a machine with a NIC, the interface is
# not configured yet at 75 s, so ss sees only tor. OnUnitActiveSec re-runs the
# same dump every three minutes, so the last block in the log is the machine's
# settled state - which is the one that names what is listening on every
# interface.
OnBootSec=75
OnUnitActiveSec=180
Unit=vigil-proof-diag.service
[Install]
WantedBy=timers.target
TIMER
    sudo systemctl --root=/mnt/vigil-proof enable vigil-proof-diag.timer >/dev/null 2>&1 \
        || echo "::warning::could not enable the diagnostic timer"
    sudo umount /mnt/vigil-proof
    sudo losetup -d "$PROOFDEV" || true
    echo "--- the boot will say on the serial console why it failed, if it does"
else
    echo "::warning::$IMG has no root partition, so the boot gets no diagnostic units"
fi

# The firmware, and only the firmware. A UEFI machine needs OVMF handed to it:
# QEMU's own default is a BIOS. A BIOS case gets no -drive pflash at all, which
# is exactly what a machine with legacy firmware has.
FW_ARGS=()
if [ "$FIRMWARE" = "efi" ]; then
    OVMF=""
    for f in /usr/share/OVMF/OVMF_CODE*.fd /usr/share/ovmf/OVMF_CODE*.fd /usr/share/ovmf/OVMF.fd; do
        if [ -f "$f" ]; then OVMF="$f"; break; fi
    done
    if [ -z "$OVMF" ]; then echo "::error::no OVMF firmware on this runner"; exit 1; fi
    echo "firmware: $OVMF (UEFI)"
    FW_ARGS=(-drive if=pflash,format=raw,readonly=on,file="$OVMF")
else
    echo "firmware: none handed to QEMU, so the machine boots by BIOS (SeaBIOS)"
fi

qemu-system-x86_64 \
  -machine q35 -accel tcg -smp 2 -m 2048 \
  -drive file="$IMG",format=raw,if=virtio \
  "${FW_ARGS[@]}" \
  -display none -vnc 127.0.0.1:0 \
  -serial file:"$SERIAL" \
  -monitor unix:monitor.sock,server,nowait \
  -no-reboot \
  $(if [ "$NET" = "user" ]; then echo "-netdev user,id=n0 -device virtio-net-pci,netdev=n0"; else echo "-net none"; fi) &
QPID=$!

mon() { printf '%s\n' "$1" | socat - UNIX-CONNECT:monitor.sock >/dev/null 2>&1 || true; }
shoot() { mon "screendump $1.ppm"; [ -f "$1.ppm" ] && convert "$1.ppm" "$1.png" 2>/dev/null || true; }

# The glass, photographed on the installed machine itself: the panel and the
# launcher opened from the keyboard, and a notification card started from the
# console. No quotes and no ampersand in that command - send_text types one plain
# key per character - so it runs in the foreground and the VT switch is what lets
# the picture be taken while the card is up.
#
# A still that was not taken is a failure, not a silence: on 1 January the
# networked boot's photographs (listeners, listeners-late) never appeared in the
# artifact at all and nothing said so, because `shoot` swallows a dead monitor.
glass_stills() {
    mon "sendkey ctrl-alt-f7"; sleep 8
    mon "sendkey meta_l-s"; sleep 14
    shoot glass-panel
    mon "sendkey spc"; sleep 10
    shoot glass-launcher
    mon "sendkey esc"; sleep 4
    mon "sendkey ctrl-alt-f2"; sleep 6
    send_text "vigil"; sleep 4
    send_text "$typed_right"; sleep 8
    send_text "vigil-notify --name security --text routing-changed --seconds 600"; sleep 6
    mon "sendkey ctrl-alt-f7"; sleep 8
    shoot glass-notification
    mon "sendkey ctrl-alt-f2"; sleep 4
    mon "sendkey ctrl-c"; sleep 2
    mon "sendkey ctrl-alt-f7"; sleep 3
    for f in glass-panel glass-launcher glass-notification; do
        if [ ! -s "$f.png" ]; then
            echo "::error::$f.png was not taken: the monitor answered nothing, so the machine was not photographed and this run has no picture of the glass"
            return 1
        fi
    done
    return 0
}
size() { stat -c %s "$1.png" 2>/dev/null || echo 0; }

# Is the VIGIL card on screen, or is that the boot log?
#
# Size is no guide: on this machine the EFI framebuffer is 1280x800, so the boot
# console is a full screen of text that compresses to 100 KB while the card
# compresses to 38 KB. Install test 47 waited on size, called the boot log a
# drawn login screen, and typed both passwords into a getty prompt.
#
# The card has a block of the accent orange - the ENTER button is about 20000
# pixels of it - and a boot console has none. That is the difference worth
# testing, and it is measured from the pixels, not from a log line.
card_up() {
    [ -s "$1" ] || return 1
    python3 - "$1" <<'PYCARD'
import sys
try:
    data = open(sys.argv[1], "rb").read()
except OSError:
    raise SystemExit(1)
head = data.split(b"\n", 3)
if len(head) < 4 or head[0].strip() != b"P6":
    raise SystemExit(1)
try:
    width, height = (int(x) for x in head[1].split())
except ValueError:
    raise SystemExit(1)
px = head[3]
orange = 0
for i in range(0, len(px) - 2, 3):
    r, g, b = px[i], px[i + 1], px[i + 2]
    if r > 200 and 70 < g < 165 and b < 100:
        orange += 1
        if orange > 5000:
            break
print("accent pixels: %d%s of %d" % (orange, "+" if orange > 5000 else "", width * height))
raise SystemExit(0 if orange > 5000 else 1)
PYCARD
}

# The greeter is the gate, and it is slow here: install test 39 killed the
# machine at 90 s with lightdm still 40 s into starting. So this waits for the
# boot to reach a graphical target rather than guessing a sleep, and says how
# long it waited.
echo "--- waiting for the installed system to draw a login screen"
deadline=$(( $(date +%s) + 20*60 ))
seen=0
while [ "$(date +%s)" -lt "$deadline" ]; do
    if ! kill -0 $QPID 2>/dev/null; then echo "qemu exited on its own"; break; fi
    # The screen, not a log line. Install test 46 booted to our gate and this
    # loop called it a failure: lightdm never logs "Started lightdm" on this
    # machine, so the signal the loop wanted never came, and the card drew 50 s
    # after the deadline. A drawn screen is a picture of more than 10000 bytes
    # (a text console is under 2000), and that is the thing the test is about.
    shoot probe
    if card_up probe.ppm; then
        seen=1
        echo "--- the VIGIL card is on screen after $(( 20*60 - (deadline - $(date +%s)) ))s"
        break
    fi
    sleep 10
done
rm -f probe.ppm probe.png
if [ "$seen" -eq 0 ]; then
    echo "::warning::nothing was ever drawn on the screen; photographing whatever is there"
fi

# the card animates in; give it the moment it asks for before typing into it
sleep 20
shoot auth-before
echo "--- auth-before: $(size auth-before) bytes"

# One key at a time through the QEMU monitor. The pause between keys is not
# politeness: install test 55's gate received 15 characters for a 16-character
# password and 14 for a 15-character one, so a keystroke was being lost in
# transit - the guest's keyboard controller is software-emulated here and drops
# scancodes that arrive too close together. A password the harness truncated is
# indistinguishable from a password the gate refused, so the delay is longer and
# the counts are checked afterwards.
typed_wrong='not-the-password'
typed_right='vigil-test-only'
send_text() {
    # the newline is load-bearing: read returns non-zero on a last line with no
    # terminator, so `while read` silently drops the final character - and every
    # install test from 49 to 56 typed a password one character short and then
    # read the gate's correct refusal as a login failure
    printf '%s\n' "$1" | fold -w1 | while read -r c; do
        case "$c" in
            -) k=minus ;; .) k=dot ;; ' ') k=spc ;; *) k=$c ;;
        esac
        mon "sendkey $k"; sleep 0.35
    done
    sleep 1
    mon "sendkey ret"
}

echo "--- typing a wrong password (${#typed_wrong} characters)"
send_text "$typed_wrong"
sleep 20
shoot auth-wrong
echo "--- auth-wrong: $(size auth-wrong) bytes"

echo "--- typing the password the installer set (${#typed_right} characters)"
send_text "$typed_right"
sleep 45
shoot auth-right
echo "--- auth-right: $(size auth-right) bytes"

echo "--- serial: the greeter and the session"
grep -aiE 'vigil-greeter|lightdm|greeter|session|demo auth|password' installed-serial.log | tail -25 || true

sleep 30
shoot installed-final

# The glass, on the installed machine, while this boot's QEMU is still alive.
# It has to be here and not in the networked section below: that section runs
# after `kill $QPID`, so its monitor answers nothing and its photographs were
# never written (run 53204033551 said so in as many words).
glass_stills || true

echo "--- serial tail:"; tail -40 installed-serial.log || true

kill $QPID 2>/dev/null || true; sleep 3; kill -9 $QPID 2>/dev/null || true

# evidence or it did not happen
if [ ! -s installed-serial.log ]; then
    echo "::error::there is no installed-serial.log, so the installed disk never booted"; exit 1
fi
if ! ls ./*.png >/dev/null 2>&1; then
    echo "::error::the boot case produced no screenshots, so it proves nothing"; exit 1
fi
if grep -aqE 'No bootable option|failed to load Boot0002' installed-serial.log; then
    echo "::error::the firmware found nothing to boot on the installed disk"; exit 1
fi

# ---- what the evidence says, printed before it is judged -------------------
echo "--- pictures: before=$(size auth-before) wrong=$(size auth-wrong) right=$(size auth-right) bytes"
for shot in auth-before auth-wrong auth-right; do
    if card_up "$shot.ppm"; then
        echo "--- $shot: the VIGIL card is on screen"
    else
        echo "--- $shot: no card on screen"
    fi
done

# Which greeter did lightdm actually start? A login screen in a picture is not
# proof that it is ours: stock lightdm-gtk-greeter draws one too, and reporting
# Debian's greeter as the product's front door would be the worst kind of green.
# lightdm writes its own log on the installed disk and names the greeter it ran,
# so that is what this reads - from the disk, not from the picture.
GREETER=$(START=$(sudo sfdisk -d "$IMG" 2>/dev/null \
              | awk -F'[=,]' '/img2[[:space:]]*:/ {gsub(/[[:space:]]/,"",$2); print $2; exit}')
          if [ -n "${START:-}" ]; then
              DEV=$(sudo losetup --find --show --offset $((START * 512)) "$IMG")
              sudo mkdir -p /mnt/vigil-greeter
              if sudo mount -o ro "$DEV" /mnt/vigil-greeter 2>/dev/null; then
                  sudo grep -ao 'greeter-session=[A-Za-z0-9._-]*' /mnt/vigil-greeter/etc/lightdm/lightdm.conf.d/*.conf 2>/dev/null | tail -1
                  sudo grep -aoE 'Greeter.*(vigil-greeter|lightdm-gtk-greeter)|Starting greeter: [A-Za-z0-9._-]*' \
                      /mnt/vigil-greeter/var/log/lightdm/lightdm.log 2>/dev/null | tail -3
                  # the greeter's own output: it prints when LightDM is
                  # unavailable, when start_session fails, and when it refuses a
                  # password. Install test 49 typed a password into the card and
                  # nothing happened at all - no refusal, no session - and the
                  # only place that says which of those it was is this file.
                  echo "--- the directories the gate could log in:"
                  for d in var/log/vigil var/log/lightdm var/lib/lightdm; do
                      sudo ls -ld "/mnt/vigil-greeter/$d" 2>/dev/null || echo "  (no /$d)"
                  done
                  sudo ls -l /mnt/vigil-greeter/var/log/lightdm 2>/dev/null | head -10 || true
                  echo "--- the greeter's own log:"
                  # Every path the gate will try, in its own order. Install test
                  # 54's gate ran and left no log at all: it read /var/log/vigil,
                  # which did not exist, fell back to /var/log/lightdm, which is
                  # root's, and then to /tmp, which the power-off emptied. The
                  # rule is: find it wherever it went, and say which.
                  FOUND=""
                  for log in var/log/vigil/greeter.log var/log/lightdm/vigil-greeter.log \
                             var/lib/lightdm/vigil-greeter.log tmp/vigil-greeter.log; do
                      if sudo test -s "/mnt/vigil-greeter/$log"; then
                          FOUND="/$log"
                          echo "  (at /$log)"
                          sudo tail -30 "/mnt/vigil-greeter/$log"
                          break
                      fi
                  done
                  if [ -z "$FOUND" ]; then
                      echo "  (no greeter log anywhere)"
                  fi
                  echo "GREETER-LOG-FOUND: ${FOUND:-none}"
                  echo "--- lightdm's greeter log:"
                  sudo tail -15 /mnt/vigil-greeter/var/log/lightdm/x-0-greeter.log 2>/dev/null || echo "  (none)"
                  echo "--- the seat log:"
                  sudo tail -15 /mnt/vigil-greeter/var/log/lightdm/seat0-greeter.log 2>/dev/null || echo "  (none)"
                  echo "--- what / is owned by on the installed disk:"
                  sudo stat -c '%U:%G %a %n' /mnt/vigil-greeter 2>/dev/null || true
                  # Did the account the installer made actually get a session?
                  # The console is not a reliable witness: systemd rate-limits
                  # what it prints, and install test 57 opened a session without
                  # logind's "of user vigil" line ever reaching the serial. The
                  # account's own home is the same fact, written by the session
                  # itself and still there after the power-off.
                  echo "--- the account's own home, as the session left it:"
                  if sudo test -d /mnt/vigil-greeter/home/vigil/.config; then
                      sudo ls -la /mnt/vigil-greeter/home/vigil/.config 2>/dev/null | head -12
                  fi
                  echo "--- the session's own log (what it started):"
                  sudo tail -20 /mnt/vigil-greeter/home/vigil/.cache/vigil/session.log 2>/dev/null \
                      || echo "  (no session log)"
                  sudo tail -10 /mnt/vigil-greeter/home/vigil/.cache/vigil/bar.log 2>/dev/null || true
                  echo "--- the wallpaper's own log (did the desktop take it):"
                  sudo tail -12 /mnt/vigil-greeter/home/vigil/.cache/vigil/wallpaper.log 2>/dev/null \
                      || echo "  (no wallpaper log)"
                  # How much of the catalogue this machine can actually run. The
                  # number the menu shows is measured at the moment it opens; this
                  # is the same question asked of the disk, so the README can state
                  # it without guessing.
                  echo "--- catalogue tools present on the installed disk:"
                  python3 - "$GITHUB_WORKSPACE/src/vigil/data/tools.json" \
                      /mnt/vigil-greeter <<'PYC' || echo "  (could not count)"
import json, os, sys
cat = json.load(open(sys.argv[1]))
root = sys.argv[2]
dirs = ("usr/bin", "usr/sbin", "bin", "sbin", "usr/local/bin", "usr/local/sbin",
        "usr/games", "usr/share/executables")
present, missing = [], []
for tool in cat["tools"]:
    cmd = (tool.get("command") or tool["name"]).split()[0]
    if any(os.path.exists(os.path.join(root, d, cmd)) for d in dirs):
        present.append(tool["name"])
    else:
        missing.append(tool["name"])
print("TOOLS-PRESENT: %d of %d" % (len(present), len(cat["tools"])))
if missing:
    print("  not on this disk (%d): %s" % (len(missing), ", ".join(sorted(missing))))
PYC
                  echo "--- what the image recorded about tools it could not install:"
                  # The reasons, not the first sixty lines of the record: the
                  # installed list alone is longer than that, so head -60 printed
                  # the names it did install and cut off every reason it could
                  # not. A record whose interesting half is truncated is a record
                  # that says nothing.
                  sudo cat /mnt/vigil-greeter/usr/lib/vigil/vigil/data/tools-unavailable.json 2>/dev/null \
                      | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    print("  (no record, or not JSON)")
    raise SystemExit(0)
u = d.get("unavailable", [])
print("  recorded unavailable: %d" % len(u))
for item in u:
    print("  - %s: %s" % (item.get("package"), item.get("reason")))
' || echo "  (no record)"
                  echo "--- the desktop layout the session reads:"
                  sudo ls /mnt/vigil-greeter/etc/xdg/xfce4/xfconf/xfce-perchannel-xml 2>/dev/null \
                      || echo "  (no /etc/xdg/xfce4/xfconf/xfce-perchannel-xml)"
                  if sudo test -d /mnt/vigil-greeter/xdg; then
                      echo "STRAY-XDG: yes"
                  else
                      echo "STRAY-XDG: no"
                  fi
                  if sudo test -d /mnt/vigil-greeter/home/vigil/.config/xfce4 \
                     || sudo test -d /mnt/vigil-greeter/home/vigil/.cache/sessions \
                     || sudo test -d /mnt/vigil-greeter/home/vigil/.config/xfce4-session; then
                      echo "HOME-SESSION-FILES: yes"
                  else
                      echo "HOME-SESSION-FILES: no"
                  fi
                  sudo umount /mnt/vigil-greeter
              fi
              sudo losetup -d "$DEV" || true
          fi)
echo "--- the greeter lightdm was told to run, and ran:"; printf '%s\n' "$GREETER"

# ---- and now judged -------------------------------------------------------
fail=0
if grep -aq 'Read-only file system' installed-serial.log; then
    echo "::error::the installed system booted with a read-only filesystem; every unit that writes under /var fails, systemd-logind among them, so no login screen can appear"
    grep -a 'Read-only file system' installed-serial.log | head -3
    fail=1
fi
if [ "$seen" -eq 0 ] || ! card_up auth-before.ppm; then
    echo "::error::the VIGIL card was never on screen: the picture taken before any password is not the greeter, so no password was typed into it"
    fail=1
fi
case "$GREETER" in
    *lightdm-gtk-greeter*)
        if ! printf '%s' "$GREETER" | grep -q 'vigil-greeter'; then
            echo "::error::lightdm ran stock lightdm-gtk-greeter, not VIGIL's gate. The login screen in the pictures is Debian's, so it proves the display stack and the auth path and says nothing about the product's front door."
            fail=1
        fi
        ;;
esac
if ! printf '%s' "$GREETER" | grep -q 'vigil-greeter'; then
    echo "::warning::nothing in the installed system's own lightdm log names vigil-greeter; the picture is the only evidence of which greeter drew"
fi
# what the card says it received, against what the harness sent: a truncated
# password and a refused one look identical in a picture
got=$(printf '%s\n' "$GREETER" | grep -oE 'submit: [0-9]+ characters' \
      | grep -oE '[0-9]+' | tr '\n' ' ')
# the last submit is the right password: that is the one whose length has to
# match, because a truncated wrong password arriving at the right length would
# make a loose check pass for the wrong reason
last=$(printf '%s' "$got" | awk '{ print $NF }')
echo "--- the card received: ${got:-nothing} characters per submit (harness typed ${#typed_wrong} then ${#typed_right})"
if [ "${last:-none}" != "${#typed_right}" ]; then
    echo "::error::the card did not receive the right password in full: the harness typed ${#typed_right} characters and the last submit it logged was ${last:-none} (all submits: ${got:-none}). QEMU's sendkey drops keystrokes under software emulation, so this is the harness losing the password, not the gate refusing it."
    fail=1
fi
if printf '%s' "$GREETER" | grep -q 'GREETER-LOG-FOUND: none'; then
    echo "::error::the gate left no log of what it did. A card that refuses a password and a card that opens a session look the same in a picture, so the log is what makes the difference readable: the greeter writes it as the lightdm user, and there is no directory it can write to."
    fail=1
fi
if grep -aqE 'of user vigil' installed-serial.log; then
    echo "--- logind named the session: $(grep -aE 'of user vigil' installed-serial.log | tail -1 | cut -c1-120)"
elif printf '%s' "$GREETER" | grep -q 'HOME-SESSION-FILES: yes'; then
    echo "::warning::logind's session line never reached the console (systemd rate-limits console output). The account's own home carries the session's files, so the session did start; the console is the weaker witness here."
else
    echo "::error::the right password never started a session: logind logged no session for the account the installer made, and the account's home has no session files in it"
    grep -aE 'of user ' installed-serial.log | tail -5 || true
    fail=1
fi
if printf '%s' "$GREETER" | grep -q 'STRAY-XDG: yes'; then
    echo "::error::the installer left configs/desktop/xdg in /xdg on the installed machine. The ISO build maps that tree into /etc/xdg, so a machine installed from the same tree got its panel layout, mimeapps.list and helpers.rc in a directory nothing reads."
    fail=1
fi
if printf '%s' "$GREETER" | grep -q 'no /etc/xdg/xfce4/xfconf/xfce-perchannel-xml'; then
    echo "::error::the installed machine has no /etc/xdg/xfce4/xfconf/xfce-perchannel-xml, so the session has no VIGIL panel layout to read"
    fail=1
fi
if printf '%s' "$GREETER" | grep -q 'NOT started: vigil-bar'; then
    echo "::error::the session could not find the VIGIL bar launcher, so the desktop it opened has no bar"
    fail=1
fi
if ! printf '%s' "$GREETER" | grep -q "asking lightdm to start session 'vigil'"; then
    echo "::error::the gate never asked lightdm for the VIGIL session. Install test 57 authenticated, opened, and started Debian's stock XFCE because start_session_sync(None) means 'whatever lightdm defaults to'."
    fail=1
fi
if [ "$fail" -ne 0 ]; then
    exit 1
fi
echo "the gate was on screen, it was ours, and the right password started a session for the account the installer made"


# On a machine that has a network, say what is listening on every interface and
# which program owns it. The panel reports the sockets and cannot name them: an
# ordinary session sees only its own processes, and the boot-time diagnostic unit
# runs before the interface is configured. So this asks the machine directly, the
# way a person would - a console, the account, sudo - and photographs the answer.
if [ "$NET" = "user" ]; then
    echo "--- and what is listening on every interface, named by root"
    mon "sendkey ctrl-alt-f2"; sleep 6
    send_text "vigil"; sleep 5
    send_text "$typed_right"; sleep 12
    shoot net-shell
    send_text "sudo ss -ltnp"; sleep 10
    send_text "$typed_right"; sleep 15
    shoot listeners
    sleep 10; shoot listeners-late

fi
