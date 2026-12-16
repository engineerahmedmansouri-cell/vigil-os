# CHECKLIST — every rule, tool and constraint in the founder's nine screenshots

ملخص بالعربي: التسع صور اللي بعتها المؤسس مش صور تتحط جوه النظام، هي مادة مصدر فيها
قواعد وأدوات وقيود لبناء المشروع. الملف ده بيستخرج كل بند منها، بيقول هو من أي صورة،
وبيعدي على البناء الحالي بند بند: **متحقق** أو **مش متحقق** أو **مش ممكن نتحقق منه لسه**،
ومعاه الدليل. النتيجة دلوقتي: 11 بند متحقق، 47 مش متحقق، وواحد مش ممكن نتحقق منه.
الصور نفسها محفوظة خارج البناء في `/downloads/vigil-source-material/` ومش بتتشحن مع
النظام ولا مع أي حزمة.

Rule that governs this whole file: where an image shows a feature, that is a **target**, not
an instruction to fake it. Nothing below was built to match a picture; the picture set the
requirement and the build answers honestly about whether it meets it.

Sources (read 16 Dec 2026, 04:32-04:33):

| File | What it contains |
|---|---|
| `73740-201cb2a8-1ec80438.jpg` | Security Dashboard concept, with the caption "تصور مبدئي للـ Dashboard وليس لقطة من نظام تم بناؤه فعليًا" |
| `73741-b6d8704d-0bf05eae.jpg` | The 12-module list with a one-line purpose for each |
| `73742-55dd19de-9bf5e2a1.jpg` | "4. ميزات لازم تكون موجودة" — Security by Default, seven requirements |
| `73743-a2c6ee1a-ef70023b.jpg` | Tool Manager: seven capabilities |
| `73744-0a972c2e-83d849f3.jpg` | AI Assistant: seven capabilities plus the local-only, no-exfiltration constraint |
| `73745-05eea4ca-4864b395.jpg` | Lab Manager: six labs, snapshots and rollback, isolation from the internet |
| `73746-8774d51b-911cb425.jpg` | System Guardian: six duties; start of the Software Center screen |
| `73747-6e74cb36-d0ee8c3d.jpg` | Software Center: nine categories, Package Manager with five views, "Concept" badge |
| `73748-b178acb8-bbd98b6e.jpg` | The master prompt itself, and why it is in English: a build instruction for AI coding agents, not a desktop design request |

---

## A. Security by default — seven requirements (image 73742)

| Requirement (as written) | State | Evidence |
|---|---|---|
| Full disk encryption with LUKS during installation | NOT MET | No installer work exists in the kit. `build/iso/build-iso.sh` builds a live image; it does not partition or encrypt a disk. |
| Secure Boot support | CANNOT VERIFY | No signing infrastructure and no image; cannot be tested on this box at all. |
| AppArmor confinement of applications | NOT MET | Nothing configures or verifies AppArmor. The panel does not measure it either. |
| Firewall preconfigured | NOT MET | The panel measures the ruleset and reports `UNKNOWN` when nftables tooling is absent; nothing sets a policy. |
| Trusted, signed security updates | MET | Debian's signed archive plus our own signed repo (`gpgv` verified each build) and the update-review config `configs/desktop/etc/apt/apt.conf.d/51vigil-review.conf`. |
| As few open services as possible by default | NOT MET | No service hardening has been done; the panel only reports what is listening. |
| Normal user privileges separated from root | MET | The launcher runs tools as the user, with no `sudo` and no `pkexec` in any code path; a setuid binary asks before it runs. |

## B. The module list (images 73741 and 73740)

| Module | Stated purpose | State | Evidence |
|---|---|---|---|
| Sentinel Dashboard | control panel for the system | MET | `vigil-panel` is a real dashboard: six measured checks, each with a state and a printed reason. |
| Network Lab | network and protocol analysis | NOT MET | No lab code exists. |
| Web Security | web application security testing | NOT MET | No lab code exists. |
| Exploit Research | vulnerability and exploit analysis | NOT MET | No lab code exists. |
| Digital Forensics | digital forensics | NOT MET | No lab code exists. |
| Reverse Engineering | binary and file analysis | NOT MET | No lab code exists. |
| Wireless Lab | wireless network testing | NOT MET | No lab code exists. |
| Malware Analysis Sandbox | malware analysis inside a sandbox | NOT MET | No lab code exists. |
| Privacy Center | privacy and communications management | NOT MET | No code exists. |
| AI Security Lab | AI tooling and model security research | NOT MET | No code exists. |
| System Guardian | monitoring and hardening the system | NOT MET | See section F: one duty of six is measured, none is enforced. |
| Package Center | installing, removing, updating tools | NOT MET | The launcher lists and launches; it does not install or remove. |
| Lab Manager | creating and managing virtual labs | NOT MET | No virtualization code exists. |

## C. Tool Manager — seven capabilities (image 73743)

| Capability | State | Evidence |
|---|---|---|
| Search for any tool | MET | The launcher searches name, command and description across all 96 tools. |
| Install or remove a tool | NOT MET | Deliberately not built yet; the panel never offers a button that does nothing. |
| See a tool's version and source | MET | Each row carries package, tier and the recorded basis (version and check date) in `src/vigil/data/tools.json`; advanced mode shows the command and its documented source. |
| See its dependencies | NOT MET | Not recorded per tool yet. |
| Update a tool | NOT MET | No update path beyond Debian's own apt. |
| Detect conflicting tools | NOT MET | Not implemented. |
| Pick whole tool sets by specialty | NOT MET | Sections exist; selectable sets do not. |

## D. AI Assistant — seven capabilities and one constraint (image 73744)

| Capability | State | Evidence |
|---|---|---|
| Explain terminal output | NOT MET | No assistant exists. |
| Analyse logs | NOT MET | No assistant exists. |
| Help write Python and Bash | NOT MET | No assistant exists. |
| Explain Nmap and Wireshark results | NOT MET | No assistant exists. |
| Help understand CVEs | NOT MET | No assistant exists. |
| Prepare Security Assessment reports | NOT MET | No assistant exists. |
| Suggest defensive steps for a finding | NOT MET | No assistant exists. |
| **Constraint:** local model only, optional, and no lab file or user data leaves the machine without consent | RECORDED, NOT BUILT | Nothing ships that could send data out; the constraint is now written here and in `docs/ARCHITECTURE.md` so it cannot be lost when the assistant is built. |

## E. Lab Manager — six labs plus isolation (image 73745)

| Item | State | Evidence |
|---|---|---|
| Kali Linux Lab | NOT MET | No virtualization code exists. |
| Windows Security Lab | NOT MET | No virtualization code exists. |
| Active Directory Lab | NOT MET | No virtualization code exists. |
| Web Application Lab | NOT MET | No virtualization code exists. |
| Malware Analysis Sandbox | NOT MET | No virtualization code exists. |
| Network Analysis Lab | NOT MET | No virtualization code exists. |
| Snapshots and rollback | NOT MET | Not implemented. |
| Isolation from the internet | NOT MET | Not implemented. |

## F. System Guardian — six duties (images 73745 and 73746)

| Duty | State | Evidence |
|---|---|---|
| Monitor processes | NOT MET | Not implemented. |
| Detect unusual changes | NOT MET | Not implemented. |
| Review open services | MET, read-only | The panel measures listening ports and prints them (`Listening ports` check). It reports, it does not close anything. |
| Monitor network connections | NOT MET | Not implemented. |
| Check system file integrity | NOT MET | Not implemented. |
| Alert when security updates exist | NOT MET | `apt-listchanges`/`apt-listbugs` are configured for review, but there is no alerting. |

## G. Software Center — categories, search, package views (images 73746 and 73747)

| Item | State | Evidence |
|---|---|---|
| Nine categories: Networking, Web Security, Recon, Reverse Eng., Forensics, Exploitation, Defense, AI Security, Wireless | MET, as browsing | The launcher's ten sections cover all nine (`Recon, Network, Web, Wireless, Access, Forensics, Reversing, Protection, Defence, Report`), each with a plain-language note. |
| Search security tools | MET | Same search as above. |
| Package Manager: Installed | NOT MET | State is shown per tool (`READY`/`NOT INSTALLED`), but there is no install view. |
| Package Manager: Available | NOT MET | Not implemented. |
| Package Manager: Updates | NOT MET | Not implemented. |
| Package Manager: Compatibility | NOT MET | Not implemented. |
| Package Manager: Security Verification | NOT MET | Not implemented. |

## H. Presentation rules the images themselves set

| Rule | State | Evidence |
|---|---|---|
| A concept drawing must be labelled a concept, never presented as a screenshot of a built system (image 73740 says so in its own caption; image 73747 carries a `Concept` badge) | MET | No mockup was ever presented as product. The images are no longer shipped at all; every screenshot in `docs/` is a capture of a running session, labelled as such. |
| The master prompt is a build instruction for AI coding agents, not a request for a desktop design (image 73748) | MET | The prompt's rules are audited in `docs/AUDIT.md`; the prompt itself is not shipped and not restated as product copy. |
| A feature shown in an image is a target, not permission to fake it | MET | Nothing in the build claims a feature from these images. The sections above are the honest answer: most are not built. |

---

## Tally

| State | Count |
|---|---|
| MET | 11 |
| NOT MET | 47 |
| CANNOT VERIFY | 1 |
| Total items extracted | 59 |

The one cannot-verify item is Secure Boot: it needs signing keys and a bootable image, and
neither exists here. The 47 not-met items are the real roadmap; they are not failures of
this build, they are the work it has not reached yet, and nothing above pretends otherwise.
One of the 47 is counted honestly as not met even though its rule is written down: the
AI assistant's local-only constraint is recorded, and no assistant exists to honour it yet.
