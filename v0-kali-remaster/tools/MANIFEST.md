# حزمة الأدوات — Dark Nexus OS 1.0

كلها من مستودع كالي الرسمي، كلها مجانية ومفتوحة المصدر، مفيش ولا أداة محتاجة حساب أو فلوس.
الأدوات نفسها بتتثبت من غير ما تفتح حاجة: المجموعة كلها بتتحط في الـ ISO وبتشتغل من غير نت.

---

## 1. ويب — Web application
الأساس اللي بيبدأ بيه أي شغل ويب.

`burpsuite (community)` `zaproxy` `ffuf` `gobuster` `feroxbuster` `dirb` `sqlmap` `nuclei`
`nikto` `whatweb` `wpscan` `dalfox` `arjun` `commix` `httpx-toolkit` `subfinder` `amass`
`mitmproxy` `wapiti` `wafw00f`

**ليه:** بروكسي للاعتراض + فحص حقن + اكتشاف مسارات مخفية + قوالب CVEs جاهزة. المجموعة دي لوحدها تغطي 80% من شغل الويب.

## 2. شبكات — Network & infrastructure
`nmap` `masscan` `netdiscover` `arp-scan` `responder` `netexec` `enum4linux-ng` `smbclient`
`wireshark` `tcpdump` `bettercap` `impacket-scripts` `evil-winrm` `chisel` `proxychains4`
`dnsutils` `traceroute` `hping3` `socat` `netcat-traditional`

**ليه:** تكتشف الأجهزة، تفحص البورتات والخدمات، تشوف الترافيك، وتتحرك جوه الشبكة بعد ما تدخل.

## 3. واي فاي — Wireless
`aircrack-ng` `wifite` `bettercap` `hcxtools` `hcxdumptool` `kismet` `reaver` `bully`
`pixiewps` `mdk4`

**ليه:** الواي فاي محتاج أدوات مخصوصة وكارت شبكة بيقبل وضع المراقبة. `wifite` لوحده بيغطي أغلب الحالات بأوامر بسيطة.

## 4. باسوردات — Passwords & hashes
`hashcat` `john` `hydra` `medusa` `crunch` `cewl` `seclists` `hashid` `fcrackzip` `pdfcrack`

**ليه:** `seclists` لوحده فيه كل الـ wordlists اللي هتحتاجها. hashcat و john للهاشات، hydra و medusa للتجربة على الخدمات.

## 5. فورنسكس وتحليل — Forensics
`autopsy` `sleuthkit` `volatility3` `binwalk` `foremost` `scalpel` `bulk-extractor`
`libimage-exiftool-perl` `guymager` `dc3dd` `yara`

**ليه:** تفتح صورة ديسك أو رام وتطلع منها اللي حصل. `binwalk` و `foremost` بيطلعوا الملفات المخفية جوه أي ملف.

## 6. هندسة عكسية — Reverse engineering
`ghidra` `radare2` `rizin` `cutter` `gdb` `binwalk` `apktool` `jadx` `dex2jar` `strace`
`ltrace` `objdump` `ropper` `upx-ucl`

**ليه:** `ghidra` مجاني بالكامل وبيقارن بأدوات بفلوس. `apktool` و `jadx` لأي تطبيق أندرويد عايز تفككه.

## 7. استغلال — Exploitation
`metasploit-framework` `exploitdb` `set` `beef-xss` `python3-pwntools` `ropper` `netexec`

**ليه:** `searchsploit` بيدور في 45 ألف exploit محلياً، والميتاسبلويت بيجمع كل حاجة في مكان واحد.

## 8. استخبارات مفتوحة — OSINT
`theharvester` `recon-ng` `spiderfoot` `sherlock` `dnsrecon` `dnsenum` `fierce` `metagoofil`
`whois` `exiftool`

**ليه:** تعرف مين صاحب الدومين، إيه الإيميلات والأسماء المتاحة، وإيه اللي مكشوف عن الهدف قبل ما تلمسه.

## 9. خصوصية وإخفاء — Privacy (الجزء اللي جاي من Parrot و Tails)
`tor` `torsocks` `torbrowser-launcher` `onionshare` `dnscrypt-proxy` `macchanger`
`proxychains4` `wireguard-tools` `openvpn` `keepassxc` `gnupg` `cryptsetup` `mat2`
`bleachbit` `firejail` `seahorse`

**ليه:** دي اللي بتخلي النظام "نظام خصوصية" مش بس نظام اختراق:
- `tor` + `torsocks` + `dnscrypt-proxy`: الترافيك يخرج من عقدة تانية والـ DNS مش بيتسرب.
- `macchanger`: عنوان الكارت بيتغير كل boot.
- `cryptsetup` (LUKS2): الديسك متشفر — حد ياخد اللابتوب ميقدرش يقرأ حاجة.
- `mat2` + `bleachbit`: تشيل الميتاداتا وآثار الشغل من أي ملف.
- `keepassxc` + `gnupg`: الباسوردات والتوقيع.
- `firejail`: أي برنامج مش موثوق تشغله في صندوق مقفول.

## 10. تقارير وشغل يومي — Reporting & daily use
`cherrytree` `libreoffice` `flameshot` `obsidian` `gedit` `kitty` `zsh` `tmux` `fzf`
`bat` `ripgrep` `fd-find` `eza` `rofi` `picom` `fastfetch`

**ليه:** الشغل الحقيقي نصه تقرير. `cherrytree` بيمسك ملاحظات كل engagement بشجرة، و`flameshot` بيصوّر ويعلّم على الصور.

## 11. هاردوير — Hardware
`arduino` `binwalk` `openocd` `flashrom` `sigrok` `ubertooth` `gnuradio`

**ليه:** داخل معاك في الأردوينو والـ ESP من قبل كده، فالأدوات دي هتفيدك في أي شغل على بوردات.

---

## اللي شيلناه من كالي الافتراضي وليه
- `kali-linux-default` كامل = أكتر من 600 أداة، صورة 4+ جيجا، وأغلبها مش هتستخدمه. استبدلناه بمجموعات محددة.
- الأدوات اللي بتحتاج GPU أو سيرفر (كسر WPA بكواد جوجل، إلخ) سيبنها اختيارية.
- مفيش أي أداة بفلوس. Burp Pro مش موجود — الـ Community بس.

## لو عايز تزوّد أداة
افتح `build/kali-config/common/package-lists/dnx-tools.list.chroot` وزوّد اسم الحزمة في سطر لوحده.
اسم الحزمة لازم يكون موجود في كالي: دور عليه في https://www.kali.org/tools/
