# Tool list of the master prompt

Generated from `src/vigil/data/tools.json` — do not edit by hand. This is the list the
master prompt must name; if a tool is not here, the distro does not ship it.

Total: 96 tools in 10 sections.

## Recon (10) — Who and what is out there

- `amap` — amap — Identifies services on non-standard ports by fingerprinting. (package `amap`, tier 3)
- `amass` — amass — Maps an organisation's external footprint. (package `amass`, tier 2)
- `dig` — dig — Asks DNS directly: records, mail, delegation. (package `bind9-dnsutils`, tier 0)
- `dnsrecon` — dnsrecon — Enumerates DNS records and finds zone transfers. (package `dnsrecon`, tier 0)
- `recon-ng` — recon-ng — A shell for recon modules with a workspace per target. (package `recon-ng`, tier 0)
- `sherlock` — sherlock — Finds a username across hundreds of sites. (package `sherlock`, tier 0)
- `spiderfoot` — spiderfoot — Automated OSINT collection across many sources. (package `spiderfoot`, tier 2)
- `subfinder` — subfinder — Finds subdomains from public sources, fast. (package `subfinder`, tier 2)
- `theHarvester` — theharvester — Collects emails, hosts and names about an organisation. (package `theharvester`, tier 2)
- `whois` — whois — Registration and ownership for a domain or IP. (package `whois`, tier 0)

## Network (17) — What is open and what is talking

- `arp-scan` — arp-scan — Lists every device answering on the local network. (package `arp-scan`, tier 1)
- `bettercap` — bettercap — MITM, sniffing and network recon in one shell. (package `bettercap`, tier 0)
- `ettercap` — ettercap — Classic LAN interception and ARP work. (package `ettercap-text-only`, tier 0)
- `hping3` — hping3 — Builds custom TCP/IP packets by hand: probes, firewalking, timing. (package `hping3`, tier 1)
- `macchanger` — macchanger — Changes a network card's MAC address. (package `macchanger`, tier 1)
- `masscan` — masscan — Scans the whole internet in minutes. For big ranges, not single hosts. (package `masscan`, tier 0)
- `nc` — nc — Reads and writes raw TCP and UDP by hand. (package `netcat-traditional`, tier 0)
- `netdiscover` — netdiscover — Passive and active ARP discovery of hosts around you. (package `netdiscover`, tier 1)
- `netexec` — netexec — Talks to Windows and SMB hosts: shares, users, logins. (package `netexec`, tier 2)
- `nmap` — nmap — Port and service scanner. The first thing you run on any target. (package `nmap`, tier 0)
- `responder` — responder — Answers broadcast name lookups on a LAN to catch credentials. (package `responder`, tier 2)
- `smbclient` — smbclient — Talks to Windows shares from the terminal: list, read, upload. (package `smbclient`, tier 1)
- `socat` — socat — Relays between two sockets or devices. (package `socat`, tier 0)
- `ssh` — ssh — Logs into and tunnels through remote hosts. (package `openssh-client`, tier 0)
- `tcpdump` — tcpdump — Captures traffic from the terminal. Works over SSH. (package `tcpdump`, tier 0)
- `tcpflow` — tcpflow — Reassembles TCP sessions into files you can read. (package `tcpflow`, tier 1)
- `wireshark` — wireshark — Opens packet captures and shows what actually went over the wire. (package `wireshark`, tier 0)

## Web (13) — Sites, their parts and their holes

- `burpsuite` — burpsuite — Community edition proxy suite: repeater, intruder, decoder. (package `burpsuite`, tier 3)
- `curl` — curl — Sends any HTTP request you can describe. (package `curl`, tier 0)
- `feroxbuster` — feroxbuster — Recursive content discovery. Follows directories on its own. (package `feroxbuster`, tier 2)
- `ffuf` — ffuf — Finds hidden paths and parameters by fuzzing a wordlist. (package `ffuf`, tier 0)
- `gobuster` — gobuster — Directory, DNS and vhost brute force with plain flags. (package `gobuster`, tier 0)
- `nikto` — nikto — Old but still the fastest check for known web server problems. (package `nikto`, tier 2)
- `nuclei` — nuclei — Runs thousands of community templates for known CVEs. (package `nuclei`, tier 2)
- `sqlmap` — sqlmap — Finds and exploits SQL injection, then reads the database. (package `sqlmap`, tier 0)
- `sslscan` — sslscan — Reads a TLS setup: protocols, ciphers, expired or weak certificates. (package `sslscan`, tier 1)
- `wafw00f` — wafw00f — Tells you which web application firewall is in front of a site. (package `wafw00f`, tier 1)
- `whatweb` — whatweb — Tells you what a site is built on: CMS, server, libraries. (package `whatweb`, tier 0)
- `wpscan` — wpscan — WordPress version, plugin and user enumeration. (package `wpscan`, tier 2)
- `zaproxy` — zaproxy — Free intercepting proxy and scanner. The open Burp alternative. (package `zaproxy`, tier 2)

## Wireless (4) — The radio around you

- `aircrack-ng` — aircrack-ng — Captures and cracks Wi-Fi handshakes. (package `aircrack-ng`, tier 0)
- `hcxdumptool` — hcxdumptool — Captures the newer WPA3 handshake formats. (package `hcxdumptool`, tier 0)
- `kismet` — kismet — Passive wireless discovery: what is broadcasting around you. (package `kismet`, tier 1)
- `wifite` — wifite — Wraps the wireless tools so you pick a network and it does the rest. (package `wifite`, tier 0)

## Access (10) — Getting in with what you found

- `beef-xss` — beef-xss — Hooks browsers and controls them from a panel. (package `beef-xss`, tier 2)
- `searchsploit` — exploitdb — Searches 45,000 exploits offline, from the terminal. (package `exploitdb`, tier 2)
- `hashcat` — hashcat — GPU hash cracking. Fast, and it uses the graphics card. (package `hashcat`, tier 0)
- `hydra` — hydra — Tries logins against services: ssh, ftp, http, and many more. (package `hydra`, tier 0)
- `impacket-smbserver` — impacket — Python toolkit for SMB, Kerberos and Windows protocols. (package `python3-impacket`, tier 1)
- `john` — john — CPU hash cracking with automatic format detection. (package `john`, tier 0)
- `msfconsole` — metasploit-framework — The exploitation framework: find, configure and run a module. (package `metasploit-framework`, tier 2)
- `msfvenom` — msfvenom — Builds payloads for the Metasploit handler. (package `metasploit-framework`, tier 2)
- `pwn` — pwntools — Python framework for writing exploits and talking to processes. (package `python3-pwntools`, tier 1)
- `ls` — seclists — The wordlists every other tool expects. Installed at /usr/share/seclists. (package `seclists`, tier 2)

## Forensics (11) — What a disk or a memory image holds

- `autopsy` — autopsy — Graphical disk forensics: timeline, files, deleted data. (package `autopsy`, tier 0)
- `binwalk` — binwalk — Finds and extracts files hidden inside other files. (package `binwalk`, tier 0)
- `bulk-extractor` — bulk-extractor — Pulls mail, URLs and credit cards out of an image. (package `bulk-extractor`, tier 1)
- `dcfldd` — dcfldd — Disk imaging with hashing and progress, the forensics dd. (package `dcfldd`, tier 1)
- `exiftool` — exiftool — Reads and strips metadata: where a photo was taken, by what. (package `libimage-exiftool-perl`, tier 0)
- `fls` — fls — Lists files and deleted entries inside an image. (package `sleuthkit`, tier 0)
- `foremost` — foremost — Carves files out of raw disk images. (package `foremost`, tier 0)
- `guymager` — guymager — Images a disk with a hash on every block. (package `guymager`, tier 0)
- `photorec` — photorec — Carves photos and documents out of damaged media. (package `testdisk`, tier 1)
- `testdisk` — testdisk — Recovers lost partitions and boot sectors. (package `testdisk`, tier 1)
- `vol` — volatility3 — Reads a memory dump and reconstructs what was running. (package `volatility3`, tier 2)

## Reversing (11) — Taking a program apart

- `apktool` — apktool — Unpacks and repacks Android applications. (package `apktool`, tier 0)
- `checksec` — checksec — Reports which binary protections are on: NX, PIE, canary, RELRO. (package `checksec`, tier 1)
- `gdb` — gdb — Steps through a binary, watches registers and memory. (package `gdb`, tier 0)
- `ghidra` — ghidra — Disassembles and decompiles binaries. Free, and it rivals paid tools. (package `ghidra`, tier 2)
- `jadx` — jadx — Turns Android bytecode back into readable Java. (package `jadx`, tier 2)
- `ltrace` — ltrace — Shows library calls a program makes. (package `ltrace`, tier 0)
- `objdump` — objdump — Disassembles and dumps sections of an ELF. (package `binutils`, tier 0)
- `r2` — radare2 — Terminal binary analysis and patching. (package `radare2`, tier 1)
- `readelf` — readelf — Reads ELF headers, sections and symbols. (package `binutils`, tier 0)
- `strace` — strace — Shows every system call a program makes. (package `strace`, tier 0)
- `strings` — strings — Prints the readable text inside a binary. (package `binutils`, tier 0)

## Protection (11) — Keeping your own work private

- `age` — age — Small modern file encryption, one key per file. (package `age`, tier 0)
- `cryptsetup` — cryptsetup — Creates and opens LUKS encrypted volumes. (package `cryptsetup`, tier 0)
- `gpg` — gpg — Encrypts and signs files and mail. (package `gnupg`, tier 0)
- `hashid` — hashid — Tells you which algorithm produced a hash. (package `hashid`, tier 0)
- `keepassxc` — keepassxc — Local password database. No cloud, no account. (package `keepassxc`, tier 0)
- `mat2` — mat2 — Removes metadata from files before you send them. (package `mat2`, tier 0)
- `onionshare` — onionshare — Shares a file through a temporary onion address. (package `onionshare`, tier 0)
- `openssl` — openssl — Keys, certificates, hashes, ciphers. The base of it all. (package `openssl`, tier 0)
- `tor` — tor — Routes traffic through the Tor network. (package `tor`, tier 0)
- `torsocks` — torsocks — Runs any single command through Tor. (package `torsocks`, tier 0)
- `veracrypt` — veracrypt — Encrypted containers with plausible deniability. (package `veracrypt`, tier 1)

## Defence (6) — Checking your own machine for holes

- `aide` — aide — Takes a hash baseline of the filesystem and reports what changed. (package `aide`, tier 1)
- `chkrootkit` — chkrootkit — Second opinion rootkit check, different signatures from rkhunter. (package `chkrootkit`, tier 1)
- `clamscan` — clamav — Open source antivirus: scans files and mail. (package `clamav`, tier 1)
- `lynis` — lynis — Audits a machine's hardening and prints what to fix. (package `lynis`, tier 1)
- `rkhunter` — rkhunter — Looks for rootkits, hidden files and changed binaries. (package `rkhunter`, tier 1)
- `yara` — yara — Matches files against rules that describe malware families. (package `yara`, tier 1)

## Report (3) — Turning findings into something you can hand over

- `cherrytree` — cherrytree — Notes in a tree, per engagement. Where the report starts. (package `cherrytree`, tier 0)
- `flameshot` — flameshot — Screenshot and annotate, for findings that need a picture. (package `flameshot`, tier 0)
- `pipal` — pipal — Reads a password dump and reports the patterns. (package `pipal`, tier 2)

