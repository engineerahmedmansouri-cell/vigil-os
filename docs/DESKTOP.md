# سطح المكتب — الإعدادات الافتراضية

**الحالة: مُختبر بصريًا على صندوق اختبار (Ubuntu 22.04 + XFCE 4.16)، غير مُثبّت على trixie بعد.**
الصورة `docs/screenshot-desktop.png` مأخوذة من ذلك الصندوق، لا من trixie.

## ما يوجد الآن في الشجرة

| الملف | ماذا يفعل |
|---|---|
| `configs/desktop/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml` | الخلفية `wallpaper-1920x1080.png` على الأربع مساحات، لكل شاشة (`monitor0` و`monitorscreen`) |
| `.../xfce4-panel.xml` | شريط علوي 34px (علامة، زر لوحة VIGIL، قائمة نوافذ، مبدّل مساحات، CPU/RAM، صينية نظام، ساعة) + دوك سفلي 44px في المنتصف بخمس أيقونات (طرفية، فايرفوكس، ملفات، محرر، لوحة VIGIL) |
| `.../xsettings.xml` | ثيم GTK `Greybird-dark` وأيقونات `elementary-xfce` |
| `.../xfwm4.xml` | ثيم النوافذ `Greybird-dark`، أربع مساحات: RECON / WEB / LAB / REPORT |
| `.../xfce4-keyboard-shortcuts.xml` | Super+Return طرفية، Super+e ملفات، Super+s لوحة VIGIL، Super+t vigil-run |
| `configs/desktop/usr/share/backgrounds/vigil/wallpaper-1920x1080.png` | الخلفية (مولّدة بـ `tools/assets/wallpaper.py`) |
| `configs/desktop/usr/share/themes/Vigil/xfwm4/` | ثيم نوافذ مسطّح: شريط عنوان بلا تدرّج، حدّ 1px، أزرار Greybird معاد استخدامها |
| `configs/desktop/usr/share/backgrounds/vigil/dock-bg.png` | سطح الدوك: شريط بحدّ علوي 1px |
| `configs/desktop/packages-desktop.txt` | الحزم التي تحتاجها هذه الملفات، بنسخها في trixie |

## من أين جاءت

- **الدوك السفلي + مراقب الموارد في الشريط**: ريل «بعد أسبوع من تجربة لينكس» (Adel Mohamed) — سطح مكتبه فيه دوك سفلي بأيقونات التطبيقات، وواجهة تعرض RAM 33% وCPU 5% و48°م.
- **شريط رفيع بلا عناوين + اختصارات Super + سطح بلا أيقونات**: فيديو «عملت نظام تشغيل على مزاجي» (Gernata Dev).

## ما تحتاجه من حزم

`greybird-gtk-theme` و`xfce4-systemload-plugin` **ليستا** في تثبيت XFCE الأدنى. بدونهما: الثيم يرجع للافتراضي، والشريط يعرض أيقونة خطأ مكان عدّاد الموارد. الحزمان موجودان في trixie، ومسجّلان في `packages-desktop.txt`، و`build/iso/build-iso.sh` يثبّتهما في الخطّاف `0100-vigil`.

## ما لم يُنفَّذ وليش

- **DaVinci Resolve**: برنامج مغلق من Blackmagic، يحتاج مستودعهم — ممنوع بقاعدة «لا خلط مستودعات».
- **Remotion / HyperFrames**: أدوات Node، مش حزم Debian.
- **ذكاء اصطناعي محلي (ollama وأمثاله)**: مش في Debian. يحتاج مستودع خارجي.
- **Steam**: في قسم `non-free` في Debian، ومصادرنا تفتح `main contrib non-free-firmware` فقط — يحتاج قرارًا منفصلًا.

## كيف تُركَّب يدويًا على نظام موجود

```bash
sudo cp -r configs/desktop/xdg/* /etc/xdg/
sudo mkdir -p /usr/share/backgrounds/vigil
sudo cp configs/desktop/usr/share/backgrounds/vigil/*.png /usr/share/backgrounds/vigil/
sudo apt install greybird-gtk-theme xfce4-systemload-plugin
xfce4-panel -r && xfwm4 --replace
```

## ما لم يُتحقّق منه

- عدّاد الموارد: صندوق الاختبار فيه إصدار أقدم من `xfce4-systemload-plugin` يرسم أربعة أشرطة (cpu/mem/net/swap) رغم إطفاء net وswap في الإعداد. على trixie (1.3.2) المفروض يظهر شريطان — **لم يُختبر**.
- قياس الحرارة يحتاج `sensors-detect` مرة واحدة على الجهاز نفسه، لذلك لم يُضَف كعنصر في الشريط.

## First run: how much do you want to see (built, captured 16 Dec 04:12)

The first thing a person meets is one question with two pictures, not a settings tree.

- `src/vigil/firstrun.py` + `src/bin/vigil-firstrun` — a window with two cards, SIMPLE and ADVANCED, each showing a preview of the real list. SIMPLE is preselected. Escape or Enter accepts what is selected.
- The answer is one value, `~/.config/vigil/view.json` `{"mode": "simple"|"advanced"}`. `~/.config/vigil/firstrun.done` marks that the question was answered, so the autostart entry (`configs/desktop/etc/xdg/autostart/vigil-firstrun.desktop`) asks once and then stays quiet. `--force` asks again; `--print` prints the saved mode.
- The launcher reads that value at startup and the SIMPLE/ADVANCED button inside the list writes it back, so the two controls are one setting.
- Nothing is hidden in either mode and nothing is measured differently: READY and NOT INSTALLED come from `which()` in both.

Preview images (`src/vigil/data/firstrun-simple.png`, `firstrun-advanced.png`) are drawn by `tools/assets/render-previews.py` from `tools.json` and `tool-docs.json` — the same catalogue and the same Arabic lines the list shows. One deliberate difference: the state column is a dash, because the real state is measured on the machine when the list opens, and a preview that printed READY would be claiming a measurement that has not happened.

## Dark surface (built, captured 16 Dec 04:12)

- `configs/desktop/usr/share/themes/Vigil-Dark/` — a self-contained GTK3 dark theme (plus a GTK2 fallback) in the VIGIL palette: field #0C0F14, surface #12161E, line #2A3240, ink #EDF1F6, one accent #FF6A00. `xsettings.xml` now names `Vigil-Dark` instead of `Greybird-dark`, which was never installed on the machine and was falling back to light Adwaita. That fallback was the light frame around the dark panel.
- Window titlebars default to the `Vigil` xfwm4 theme (`xfwm4.xml`, `general/theme`).
- The dock strip is a solid 16x64 `#0C0F14` tile (`configs/desktop/usr/share/backgrounds/vigil/dock-bg.png`) instead of a 100-byte placeholder.
- The ghost mark in the launcher is drawn before its children and at 0.03 alpha, so it stays behind the rows.

## Package changes: plan, then confirm (built 16 Dec 04:38)

`src/vigil/pkg.py` and `vigil pkg` exist so that no package change happens without the
person seeing what it does first.

- `vigil pkg plan install <tool>` / `vigil pkg plan remove <tool>` prints apt's own
  simulation (`apt-get -s`): what would be installed, upgraded, removed, and the size lines
  apt itself prints. Nothing is changed and no root is needed.
- `vigil pkg install|remove <tool>` prints that same plan, then asks `Proceed? [y/N]`. With
  no terminal to ask on it refuses and says so; `--yes` is the explicit scripted consent.
- Without root it stops after the plan and prints the exact command to run:
  `sudo vigil pkg install <tool>`.
- `vigil pkg update` plans an upgrade the same way.
- `vigil tools install <name>` now goes through the same plan-and-confirm path instead of
  calling apt directly.

Measured on this machine: `vigil pkg plan remove dig` printed
`remove 2: dnsutils bind9-dnsutils` from apt; `vigil pkg plan install nmap` printed
`cannot plan: E: Unable to locate package nmap`, which is apt's answer here, not ours.
The change step itself could not be run: this box has no root.

## Entry and login

The screen before the session is `src/vigil/greeter.py`, wired in as the
greeter by `configs/desktop/etc/lightdm/lightdm.conf.d/60-vigil-greeter.conf`.
It states four measured facts about the machine before you type a password, and
opens with a wipe that leaves from the card's own edge. On the live image
autologin still wins (it ships in `configs/desktop-live/`, which the installer
does not copy); the gate is what an installed system shows, and the password it
asks for is the one the installer created. The design
decisions, the source for each one, and what is and is not proven are in
`docs/ENTRY.md`. Capture it with `tools/qa/capture-entry.sh`.

## The bar, the dock, the decorations

Three surfaces are VIGIL's own rather than the session's defaults, and all
three are programs in the tree:

- `src/vigil/bar.py` - the top bar, 30px, a dock-type window pinned above the
  rest. Mark, `VIGIL OS`, numbered workspaces 01-04 with the live one in
  accent, and CPU / MEM / NET / WATCH on the right. WATCH is not a decoration:
  it runs the six checks and prints their verdict. Start it with
  `python3 src/vigil/bar.py --size 1920x30 --mark brand/dist/mark-24.png`.
- `src/vigil/dock.py` - the left-edge launcher. It reads
  `usr/share/vigil/dock/*.desktop` and takes its icons from
  `configs/desktop/usr/share/vigil/brand/dock`. It shows only tools that are
  installed and start here; it is not padded to look complete.
- `configs/desktop/usr/share/themes/Vigil/xfwm4` - a dark window-decoration
  theme, written because no dark xfwm4 theme on the build box was usable. Mono
  titles, centred, our own buttons. `Vigil-Dark` covers GTK itself.

Our own GTK windows draw their own title bar as well (the `headerbar` rules in
`src/vigil/data/theme/vigil.css`), which is what removes the stock grey bar
from the security panel. The two approaches do not conflict: xfwm4 decorates
windows that do not draw their own, the CSS covers the ones that do.

Reproduce the whole tour, eight captures at 1920x1080, on any box with Xvfb:

    tools/qa/capture-tour.sh /tmp/tour
    # writes 01-desktop 02-launcher 03-terminal 04-gate 05-gate-refused
    #        06-gate-opening 07-firstrun-machine 08-firstrun-how-much

This is a real GTK session, not a booted image. No claim is made about the ISO.

### Known and not fixed

- `configs/desktop/usr/share/themes/` still carries `Kali-Dark` and
  `Kali-Orange-Dark`, i.e. Kali's own artwork in our session defaults. It
  contradicts the rule that VIGIL takes behaviour and not artwork. Removing
  them changes the session's default theme, so it is proposed rather than done.
- The gate says "demo auth" in every capture because `gir1.2-lightdm-1` is not
  installed on the build box. On an installed system it is the real prompt.

## Navigation, the field, and the dock's behaviour

Five changes, in the order they were approved.

**One theme, and it is ours.** `configs/desktop/usr/share/themes/` no longer
carries `Kali-Dark` or `Kali-Orange-Dark`; both are deleted and
`xsettings.xml` names `Vigil-Dark`. The session used to default to Kali's own
GTK theme, which was the one piece of their artwork left in the tree.

**Motion, written down.** `src/vigil/motion.py` holds the table every surface
now reads: 400ms entering, 200ms leaving, 500ms for the full-screen move, 300ms
for a state change. The gate's opening used to be 0.95s, a first-run step 160ms,
a refused password 420ms - three guesses made one screen at a time. The table is
Material 3's easing-and-duration guidance
(https://m3.material.io/styles/motion/easing-and-duration). The mark being drawn
in over 1.15s is deliberately not in the table: it is the pause before the
prompt, not a transition.

**Workspace shortcuts that match the bar.** `Super+1..4` goes straight to a
workspace, `Super+Page Up/Down` and `Ctrl+Alt+Left/Right` step between them, in
`xfce4-keyboard-shortcuts.xml` under the `xfwm4` channel. The bindings are
GNOME's documented ones
(https://help.gnome.org/gnome-help/shell-workspaces-switch.html). The numbers in
the bar are now buttons too: clicking 03 goes to 03, and each carries the
workspace's own name from xfconf as a tooltip, so the bar and the window manager
cannot disagree about what workspace 3 is.

**One field, not a menu.** The launcher's field filters the catalogue from the
third character - two characters match almost everything in 96 entries - and
before the catalogue it answers three things a list of tools cannot: a sum
(8*7 = 56, Enter copies it), a path (typing `/` lists matches, Enter opens), and
our own verbs (`checks`, `panel`, `status`). Enter runs the first row, Up and
Down move between rows. The reference is KRunner
(https://docs.kde.org/stable_kf6/en/plasma-desktop/plasma-desktop/krunner.html):
one field covering apps, files, calculations and actions rather than a menu per
kind.

**The dock stays a launcher.** Left click opens the tool. A running tool is
marked with an accent underline under its icon, read from `/proc`, not from a
window list. Right click offers the one extra thing a tool has - its manual - and
nothing else: no context menu, no submenus. That is KRunner's desktop-actions
idea applied to the strip.

Terminal profiles per tool are next but not done: they are the largest of the
five and worth less than the installer.
