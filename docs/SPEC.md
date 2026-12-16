<!-- Copied verbatim from the user's message of 16 Dec 2026, 02:35 (chat event at 2026-12-16T02:35:46+02:00). -->
<!-- The tool list in this document is SUPERSEDED by docs/MASTER-PROMPT-TOOLS.md, generated from the catalogue we actually ship. -->

تمام، دي نفس الكتابة بالظبط، بس غيرت اسم المشروع لـ *VIGIL OS*:

---

*MASTER PROJECT PROMPT — VIGIL OS*

*Project Identity*

You are acting as a senior Linux distribution architect, Linux kernel engineer, cybersecurity engineer, DevOps engineer, desktop environment developer, and operating-system security researcher.

Your mission is to design and build a new independent Linux distribution named:

*VIGIL OS*

*Brand:* Anonymous VIGIL
*Founder / Project Creator:* Ahmed Al-Mansouri
*Category:* Cybersecurity & Security Engineering Operating System
*Tagline:* Beyond Security. Built for Control.

This must become a real, bootable, installable, maintainable Linux operating system, not just a desktop theme, mockup, application, or collection of scripts.

*1. Core Architecture*

Use Debian Stable as the primary operating-system foundation.

Build a modular cybersecurity platform inspired by selected capabilities from:

- Kali Linux
- Parrot Security OS
- BlackArch Linux
- Debian
- Fedora Security Lab

Do NOT merge their repositories indiscriminately.

Instead:

1. Use Debian Stable repositories for the operating-system foundation.
2. Select compatible Kali security tools and package them safely.
3. Select compatible Parrot tools and security configurations.
4. Evaluate BlackArch tools individually.
5. Run incompatible Arch-based tools in isolated Arch containers.
6. Use Flatpak, AppImage, containers, and native Debian packages where appropriate.
7. Create a dedicated VIGIL package repository.
8. Maintain reproducible builds and signed packages.

The operating system must prioritize stability, security, maintainability, and performance.

*2. Operating System Features*

Implement the following subsystems:

*A. VIGIL Desktop Environment*

Create a professional, futuristic cybersecurity desktop experience.

Visual identity:

- Dark navy and black interface.
- Electric blue and cyan accents.
- Subtle purple accents.
- Professional typography.
- Custom VIGIL icons.
- Custom wallpapers.
- Smooth but lightweight animations.
- Clean layouts.
- Terminal-inspired visual elements.

Default desktop: XFCE or KDE Plasma, selected according to hardware requirements and stability.

Create a custom VIGIL theme and desktop configuration.

*B. VIGIL Security Center*

Create a centralized security dashboard featuring:

- System security status.
- Firewall status.
- Disk encryption status.
- Secure Boot status.
- AppArmor status.
- System updates.
- Network activity.
- Running processes.
- Security alerts.
- System integrity information.

All displayed statuses must come from real system checks, not simulated values.

*C. VIGIL Tool Manager*

Develop a dedicated graphical and command-line package manager interface.

Required features:

- Search security tools.
- Install and uninstall packages.
- Update packages.
- Display versions.
- Display package sources.
- Verify package signatures.
- Display dependencies.
- Detect package conflicts.
- Categorize tools.
- Track installed applications.
- Support rollback where technically possible.

Create categories:

1. OSINT and Reconnaissance
2. Network Security
3. Web Application Security
4. Vulnerability Assessment
5. Exploit Research
6. Digital Forensics
7. Reverse Engineering
8. Malware Analysis
9. Wireless Security
10. Cryptography
11. Password Auditing
12. Cloud Security
13. Active Directory Security
14. AI Security
15. Defensive Security

*D. VIGIL AI Assistant*

Build an optional AI-powered assistant integrated into the desktop.

Capabilities:

- Explain terminal output.
- Explain security vulnerabilities.
- Analyze logs.
- Help write Python, Bash, and PowerShell scripts.
- Explain network traffic.
- Interpret security assessment results.
- Assist with technical documentation.
- Generate defensive remediation recommendations.
- Help organize penetration-testing reports.

Support local inference through compatible local model runtimes.

Protect user privacy. Never upload private files, credentials, or lab data to external AI services without explicit consent.

*E. VIGIL System Guardian*

Create a defensive security subsystem.

Features:

- Firewall management.
- AppArmor integration.
- Process monitoring.
- Service monitoring.
- File integrity monitoring.
- Suspicious activity alerts.
- Security audit reports.
- Update verification.
- Vulnerability notifications.
- System hardening recommendations.

Use established Linux security technologies rather than implementing untested cryptographic or kernel-security mechanisms from scratch.

*F. VIGIL Lab Manager*

Build a graphical laboratory management application.

Support:

- Kali Linux virtual machines.
- Windows evaluation environments.
- Active Directory laboratories.
- Web security laboratories.
- Network analysis laboratories.
- Isolated malware analysis environments.

Integrate with suitable virtualization technologies such as KVM/QEMU and VirtualBox where available.

Support:

- Snapshot creation.
- Snapshot restoration.
- Lab isolation.
- Network configuration.
- Resource allocation.
- Lab templates.
- Safe deletion.

Never allow an analysis environment to execute potentially malicious samples on the host system.

*3. Security Tool Integration*

Build a curated and tested collection of cybersecurity tools.

Potential integrations include:

Network:
Nmap, Wireshark, tcpdump, Masscan.

Web Security:
Burp Suite, OWASP ZAP, sqlmap, ffuf, Gobuster.

Reconnaissance:
theHarvester, Amass, Subfinder, httpx.

Forensics:
Autopsy, Sleuth Kit, Volatility.

Reverse Engineering:
Ghidra, Radare2, GDB, Binwalk.

Wireless:
Aircrack-ng, Kismet, Bettercap.

Password Auditing:
John the Ripper, Hashcat.

Defensive Security:
Lynis, ClamAV, YARA, auditd.

AI Security:
Tools for local model testing, prompt security research, model evaluation, and AI application security.

These are candidate integrations, not a requirement to install every tool by default.

Verify compatibility, licensing, dependencies, maintenance status, and package authenticity before integrating each tool.

Only provide offensive testing capabilities for authorized environments and controlled laboratories.

*4. VIGIL Command-Line Interface*

Create a custom command named:

*vigil*

Examples:

vigil help
vigil status
vigil update
vigil tools list
vigil tools search nmap
vigil tools install nmap
vigil tools remove nmap
vigil security audit
vigil security hardening
vigil lab list
vigil lab create
vigil system info

Implement proper argument validation, permissions, error handling, and logging.

Do not execute arbitrary commands with elevated privileges without explicit authorization.

*5. Installation and System Boot*

Create a complete installation experience.

Requirements:

- Bootable ISO.
- UEFI support.
- BIOS compatibility where feasible.
- GRUB bootloader.
- Disk partitioning.
- LUKS full-disk encryption option.
- User account creation.
- Secure default configuration.
- Network configuration.
- Hardware detection.
- Installation progress.
- Recovery options.
- Live environment.

Use established installation components such as Debian Installer or Calamares where appropriate.

*6. Stability and Update Engineering*

Stability is a core requirement.

Implement:

- Signed package repositories.
- Reproducible ISO builds.
- Package compatibility testing.
- Dependency conflict detection.
- Automated build tests.
- Automated installation tests.
- Security update testing.
- Versioned release management.
- Recovery documentation.
- System rollback strategy.

Never mix Debian Stable, Debian Testing, Kali Rolling, and Arch repositories directly into the host package manager.

Create isolated environments for incompatible packages.

*7. Visual Applications*

Develop the following original VIGIL applications:

1. VIGIL Control Center.
2. VIGIL Security Center.
3. VIGIL Tool Manager.
4. VIGIL AI Assistant.
5. VIGIL Lab Manager.
6. VIGIL Network Monitor.
7. VIGIL System Guardian.
8. VIGIL Terminal.
9. VIGIL Update Manager.
10. VIGIL Settings.

All applications must share a consistent visual identity.

*8. Project Structure*

Organize the source code professionally:

vigil-os/
http://README.md
LICENSE
http://CONTRIBUTING.md
docs/
build/
iso/
packaging/
repository/
kernel/
desktop/
themes/
icons/
applications/
security-center/
tool-manager/
ai-assistant/
lab-manager/
network-monitor/
system-guardian/
update-manager/
cli/
security/
tests/
scripts/
configs/
releases/

Adjust the structure when engineering requirements justify it.

*9. Development Strategy*

Build the operating system in clearly defined phases.

PHASE 1 — Architecture:

- Inspect the development environment.
- Select the Debian Stable base.
- Define the architecture.
- Define hardware requirements.
- Design the package strategy.
- Document all technical decisions.

PHASE 2 — Base OS:

- Build the minimal Debian-based image.
- Configure bootloader.
- Configure kernel.
- Configure networking.
- Configure security defaults.
- Verify boot and installation.

PHASE 3 — Security Arsenal:

- Integrate selected security tools.
- Build VIGIL package management.
- Implement tool categorization.
- Test dependencies and conflicts.

PHASE 4 — Desktop:

- Implement the VIGIL desktop theme.
- Create the control center.
- Build the security dashboard.
- Integrate desktop applications.

PHASE 5 — Security Engineering:

- Implement System Guardian.
- Implement hardening controls.
- Implement system auditing.
- Implement package verification.

PHASE 6 — AI and Labs:

- Implement the local AI assistant.
- Build Lab Manager.
- Add isolated laboratory environments.

PHASE 7 — ISO and Testing:

- Generate a bootable ISO.
- Test in QEMU/KVM or VirtualBox.
- Test installation.
- Test upgrades.
- Test recovery.
- Test security configurations.
- Fix all critical errors.

PHASE 8 — Release:

- Produce versioned release artifacts.
- Publish checksums.
- Document installation.
- Document known limitations.
- Create a release roadmap.

*10. Engineering Rules*

These rules are mandatory:

- Do not pretend that a feature is implemented when it is only designed.
- Do not create fake dashboards with fabricated system information.
- Do not leave critical functionality as placeholder buttons.
- Do not overwrite or modify the host operating system without explicit permission.
- Do not execute destructive disk operations automatically.
- Do not install unverified packages.
- Do not weaken host security to make tools work.
- Do not silently ignore errors.
- Do not compromise the Debian base for convenience.
- Write maintainable and documented code.
- Test every important component.
- Prefer secure, established implementations over reinventing security-critical components.

If the full system cannot be built in one session, implement the first complete working milestone and clearly document the remaining work.

*11. Required First Deliverables*

Start by producing:

1. Complete architecture document.
2. Technical design decisions.
3. Debian base selection.
4. Hardware requirements.
5. Development roadmap.
6. Project directory structure.
7. Initial bootable-image build scripts.
8. First working minimal VIGIL system.
9. Initial VIGIL visual identity.
10. Testing and validation plan.

Before implementing the entire project, inspect the available development environment and explain which operations are possible.

Do not claim that the ISO is bootable until it has actually been built and tested.

*Final Mission*

Build VIGIL OS into an independent, professional, modular Linux cybersecurity operating system.

The objective is not to clone Kali Linux or Parrot OS.

The objective is to create an original security engineering platform with its own identity, architecture, tools management, desktop experience, defensive security systems, AI capabilities, and isolated research laboratories.

*Project Creator:* Ahmed Al-Mansouri
*Project:* VIGIL OS
*Tagline:* Beyond Secur ؟ بوص خود برضو برومبت ده امشي عليه
