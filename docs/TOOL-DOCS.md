# بيانات كل أداة: المصدر الرسمي، الأمر على لينكس، وسطر بالعربي

**الحالة النهائية لهذه الليلة: 62 أداة موثّقة بأمر من مصدره، 8 أداة رسومية بلا سطر أوامر، 26 بانتظار وثائق مشروعها.**

التقسيم بالمصدر:
- **62** أمر من صفحة دليل Debian الرسمية أو من README المشروع، والرابط مسجّل في `invocation_source`.
- **8** أداة رسومية: `invocation` = null، وفي الواجهة تُكتب «أداة رسومية — تُفتح من القائمة، بلا سطر أوامر»،
  والضغط على الصف يفتح التطبيق نفسه إن كان مثبّتًا.
- **26** بانتظار وثائق المشروع: `amap`، `amass`، `bettercap`، `bulk-extractor`، `ettercap`، `exploitdb`، `foremost`، `gdb`، `hashid`، `impacket`، `jadx`، `john`، `kismet`، `metasploit-framework`، `msfvenom`، `netexec`، `nikto`، `pipal`، `pwntools`، `recon-ng`، `responder`، `seclists`، `sherlock`، `spiderfoot`، `theharvester`، `volatility3`.
  هذه مشاريع تنشر الاستخدام في ويكي أو موقع، لا في صفحة دليل ولا في README يُقرأ آليًا.
  لن تُملأ من الذاكرة.

المتبقي (42): amap، amass، autopsy، beef-xss، bettercap، bulk-extractor، burpsuite، ettercap، exploitdb، feroxbuster، foremost، gdb، ghidra، guymager، hashid، impacket، jadx، john، keepassxc، kismet، metasploit-framework، msfvenom، netexec، nikto، nuclei، objdump، pipal، pwntools، readelf، recon-ng، responder، seclists، sherlock، spiderfoot، strings، subfinder، theharvester، veracrypt، volatility3، wafw00f، wpscan، zaproxy.

الملف: `src/vigil/data/tool-docs.json` — لكل أداة أربعة حقول:

| الحقل | المعنى |
|---|---|
| `project_url` | الموقع الرسمي للمشروع (فارغ حتى يُقرأ ويُسجّل) |
| `invocation` | الأمر كما يكتبه الشخص فعلًا |
| `plain_ar` | سطر واحد بالعربي: ماذا يفعل لك |
| `invocation_source` | من أين أُخذ الأمر — صفحة دليل رسمية، لا من الذاكرة |
| `verified` | `true` فقط إذا قرأت الأمر من مصدره |

الأوامر الستة المكتملة أُخذت من صفحات الدليل الرسمية على manpages.debian.org
(فرع trixie)، وروابطها مسجّلة في `invocation_source` لكل أداة.

**ما تعلّمناه عن المسارات:** اسم الحزمة يختلف عن اسم الأمر في حالات كثيرة،
والمسار الصحيح هو `/trixie/<الحزمة>/<الأمر>.<قسم>.en.html`. أمثلة وجدناها:
`dig` في `bind9-dnsutils`، `gpg` في `gpg`، `smbclient` في `smbclient`، `fls` في `sleuthkit`،
`aircrack-ng` في `aircrack-ng`، `tshark` في `tshark`.

**عائق حقيقي ظهر أثناء الملء:** مش كل أدوات trixie لها صفحة دليل على
manpages.debian.org بالمسار المتوقّع. جرّبت ولم توجد: `feroxbuster`, `nikto`,
`nuclei`, `wpscan`, `zaproxy` (ونيكتو غير مفهرسة أصلًا لأنها في non-free).
هذه تحتاج وثائق المشروع نفسه، وتُسجّل بـ`invocation_source` كوثائق مشروع لا كصفحة دليل
Debian — الفرق مهم لأن الاثنين ليسا نفس المصدر.

القاعدة: لا أمر من الذاكرة. الأمر إما من دليل المشروع أو من صفحة الدليل في Debian،
وإلا يبقى `null` والواجهة لا تعرضه. الحقل `verified` هو ما يفرّق بين المسجّل والمُخمَّن.
