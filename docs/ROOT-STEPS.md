# بناء الصورة المصغّرة على جهاز بصلاحيات root

الملف المسؤول: `build/iso/minimal/build-minimal.sh`
قائمة الحزم: `build/iso/minimal/packages-minimal.txt` (41 حزمة، كلها من Debian trixie)

## ما تم إثباته هنا (بدون root)

```
build-minimal: needs root: debootstrap and chroot both require it. Re-run with sudo.
```
هذا هو الفحص الحقيقي: السكربت يرفض العمل بدون root ويقول السبب.
و`build-minimal.sh --check` يفحص كل المدخلات بدون root ويطبع:
المستودع موجود، مفتاح التوقيع موجود، 3 حزم VIGIL، 41 حزمة في القائمة،
وكل ملفات سطح المكتب السبعة موجودة. على هذا الجهاز `debootstrap` غير مثبّت،
وهو أول شيء ينقص.

## الخطوات على جهاز فيه root وإنترنت

1. **جهّز الأدوات**
   ```
   sudo apt install debootstrap gnupg
   ```
2. **ابنِ الحزم ووقّع المستودع** (على نفس الجهاز أو انسخ `build/out/repo` كاملًا)
   ```
   bash build/build-packages.sh
   bash build/sign-repo.sh
   ```
3. **افحص المدخلات أولًا**
   ```
   ./build/iso/minimal/build-minimal.sh --check
   ```
   لازم يطلع: `3 VIGIL debs`، `41 entries`، وكل `desktop ... present`.
4. **شغّل البناء**
   ```
   sudo ./build/iso/minimal/build-minimal.sh
   ```
   يعمل debootstrap لـ trixie (minbase)، يضيف مستودعنا بمفتاحه، يثبّت 41 حزمة،
   يثبّت حزم VIGIL الثلاث، ينسخ إعدادات سطح المكتب والثيم والأيقونات وسياسة فايرفوكس،
   ثم يطبع الحجم النهائي.
5. **اختبار سريع للجذر قبل أي شيء آخر**
   ```
   sudo chroot build/iso/minimal/root /bin/sh -c 'vigil-run --help; vigil-panel --version 2>/dev/null; ls /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/'
   ```
6. **صورة أرشيفية**
   ```
   sudo tar -C build/iso/minimal/root -cJf vigil-minimal.tar.xz .
   ```
   هذه صورة أرشيفية للنظام، تُفكّ على قسم أو في حاوية. ليست ISO إقلاعية.
7. **ISO إقلاعية** (مسار آخر، جاهز مكتوبًا وغير مُشغَّل): `build/iso/build-iso.sh`

## ما لا يفعله هذا السكربت

- لا يقسم أقراصًا ولا يثبّت مدير إقلاع. لو أردت قرصًا يُقلع: فكّ الأرشيف على قسم،
  ثبّت `grub` يدويًا، واضبط `/etc/fstab` — أو استخدم مسار الـ ISO.
- لا يشغّل `sensors-detect` (يحتاج عتادًا حقيقيًا).
- لا يفتح `non-free` ولا يثبّت Steam أو Ollama أو DaVinci — تلك في `docs/EXTRAS.md`
  وخارج هذه القائمة عن قصد.
