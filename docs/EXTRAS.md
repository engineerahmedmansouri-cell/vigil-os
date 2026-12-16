# المكوّنات الخارجة عن Debian

**الحالة: مواصفة وسكربتات. لم تُثبَّت ولم تُختبر على trixie.** الثلاثة خارج Debian وخارج توقيعنا.

قرار أحمد (2:55 صباح 16 ديسمبر، «اعملو») بثلاث قواعد:

1. كل واحد مكوّن منفصل ومُعلَّم، ينطفي بكلمة واحدة. مش مدموج في أساس Debian.
2. ولا واحد منهم داخل مسار التحديث التلقائي. يتحدّث لما هو يطلب.
3. DaVinci Resolve مش بيتحمّل تلقائيًا: Blackmagic بتطلب تحميل يدوي وقبول EULA. السكربت يثبّت الملف بعد ما ينزّله هو.

## ما هو موجود في trixie وما هو مش موجود (تحقّقت 16 ديسمبر 2026 من api.ftp-master.debian.org)

| المكوّن | الحالة | الطريقة |
|---|---|---|
| Steam | `steam-installer` 1:1.0.0.83~ds-3 في trixie، قسم `non-free` | فتح قسم `non-free` + `apt install steam-installer` |
| Ollama | **مش في Debian إطلاقًا** | سكربت التثبيت الرسمي من ollama.com، أو حزمة `.deb` منهم |
| DaVinci Resolve | **مش في Debian**، برنامج مغلق من Blackmagic | تحميل يدوي من موقعهم + السكربت يثبّت الملف |
| llama.cpp (بديل محلي مفتوح) | في testing فقط (1:1.1.0+dfsg-2)، **مش في trixie** | لا يُستخدم الليلة |

## السكربتات

```
scripts/extras/enable-nonfree.sh        # يفتح قسم non-free في sources.list (خطوة واحدة، قابلة للعكس)
scripts/extras/install-steam.sh         # steam-installer + apt-mark hold
scripts/extras/install-ollama.sh        # يتحقق من التوقيع، يثبّت، apt-mark hold
scripts/extras/install-davinci-resolve.sh /path/to/DaVinci_Resolve_*.zip
```

كلها تتطلّب root، وتسأل قبل أي تغيير، وتضع الحزمة على `apt-mark hold` في آخر خطوة حتى لا تدخل مسار التحديث التلقائي.

## ما يجب أن يظهر في الوثائق وفي اللوحة

- أي حزمة من هذه الثلاثة تظهر في اللوحة بوسم **خارج Debian / خارج التوقيع**، لا كجزء من النظام.
- `BUILD-STATUS.md` يذكرها في قسم منفصل.
