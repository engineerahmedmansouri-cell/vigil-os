# DARK NEXUS OS 1.0 — من الصور للفلاشة

ده فولدر واحد فيه كل اللي محتاجه عشان تطلع نظامك انت، مبني على كالي:
الشكل بتاعه، اسمه، والخلفية، والأدوات اللي جواه.

**مفيش حاجة بفلوس. مفيش حساب مطور. مفيش سيرفر.**

---

## اللي في الفولدر

| المسار | إيه ده |
|---|---|
| `branding/wallpaper-1920x1080.png` | خلفية النظام |
| `branding/logo.svg` | شعار النظام (ملف SVG، تعدّل فيه براحتك) |
| `branding/previews/` | صور الشكل: الديسكتوب، القائمة، شاشة الأدوات |
| `tools/MANIFEST.md` | كل أداة وليه موجودة، مقسمة بالفايدة |
| `build/apply-dnx.sh` | سكربت واحد بيبني الـ ISO |
| `build/kali-config/` | إعدادات البناء: الأدوات، الاسم، الخلفية، شكل Xfce |

---

## الخطوات

### 1. جهّز
- كالي لينكس (أو أوبونتو/ديبيان) — على جهازك أو جوه VirtualBox. **مش ويندوز.**
- 25 جيجا مساحة فاضية على الأقل.
- نت.

### 2. ابني
```bash
cd build
chmod +x apply-dnx.sh
./apply-dnx.sh
```
السكربت هينزّل سكربتات كالي الرسمية، يحط عليهم إعداداتك، ويبدأ البناء.
**من 30 لـ 60 دقيقة.** سيب التيرمنال مفتوح.

### 3. خد الـ ISO
آخر السكربت بيطبع المسار، وهتلاقيه في:
```
~/dnx-build/kali-live/images/kali-linux-rolling-live-amd64.iso
```

### 4. جرّبه الأول في VirtualBox
اعمله boot في جهاز وهمي قبل الفلاشة. لو ظهر بالشكل اللي في الصور، اطلع بيه.

### 5. اكتبه على فلاشة
```bash
lsblk                      # عشان تعرف اسم الفلاشة، مثلاً /dev/sdb
sudo dd if=~/dnx-build/kali-live/images/kali-linux-rolling-live-amd64.iso \
        of=/dev/sdb bs=4M status=progress oflag=sync
```
⚠️ `/dev/sdb` ده مثال. لو كتبت اسم الهارد بتاعك، الهارد بيتمسح. راجع `lsblk` مرتين.

---

## عايز تغيّر حاجة

| عايز تغيّر | تروح فين |
|---|---|
| اسم النظام | `build/kali-config/common/hooks/live/dnx-branding.chroot` — أول سطرين |
| الخلفية | استبدل `branding/wallpaper-1920x1080.png` بواحدة بنفس الاسم |
| الشعار | `branding/logo.svg` |
| الأدوات | `build/kali-config/common/package-lists/dnx-tools.list.chroot` |
| شكل الترمنال والبرومبت | `build/kali-config/common/includes.chroot/etc/skel/.zshrc` |
| أمر `dnx` | `build/kali-config/common/includes.chroot/usr/local/bin/dnx` |

بعد أي تعديل، شغّل `./apply-dnx.sh` تاني.

---

## لو حصلت مشكلة

- **`No space left on device`** → المساحة اللي في `/var/cache/live-build` اتملت. فضّيها: `sudo rm -rf /var/cache/live-build/*`
- **خطأ `debootstrap`** → إنت مش على كالي. اتبع قسم "Non-Kali" في دوكيومنت كالي، أو اشتغل من كالي.
- **البناء بطيء جداً** → النت هو السبب. لو عندك ميرور قريب: `echo "http://mirror/kali/" > ~/dnx-build/kali-live/.mirror`
- **الـ ISO طلع كبير** → شيل `kali-tools-hardware` و `kali-tools-sdr` من `dnx-tools.list.chroot`.

---

## حاجات لازم تعرفها

- الصور اللي في `branding/previews/` **تصميم للشكل**، مش سكرين شوت من نظام شغال. الشكل ده بيطلع حقيقي لما تبني الـ ISO.
- الأساس كالي رولينج، والديسكتوب Xfce (خفيف، بيشتغل على أجهزة قديمة).
- كل الأدوات من مستودع كالي الرسمي — مفيش أي حاجة من مصدر مش موثوق.
- الأدوات دي للشغل المصرح بيه بس: سيرفراتك، أو هدف مكتوب بإذن. غير كده ده جريمة في مصر وفي أي مكان.
