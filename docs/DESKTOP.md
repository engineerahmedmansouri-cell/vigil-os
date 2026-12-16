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
| `configs/desktop/usr/share/backgrounds/vigil/wallpaper-1920x1080.png` | الخلفية (مولّدة بـ `configs/desktop/wallpaper.py`) |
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

Preview images (`src/vigil/data/firstrun-simple.png`, `firstrun-advanced.png`) are drawn by `configs/desktop/render-previews.py` from `tools.json` and `tool-docs.json` — the same catalogue and the same Arabic lines the list shows. One deliberate difference: the state column is a dash, because the real state is measured on the machine when the list opens, and a preview that printed READY would be claiming a measurement that has not happened.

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
