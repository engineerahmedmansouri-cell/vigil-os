# VIGIL OS — Hardware requirements

> **خلاصة بالعربي:** الحد الأدنى للتشغيل الحقيقي: معالج 64-bit، 4 جيجا رام، 32 جيجا
> مساحة. للاستخدام الجاد: 8–16 جيجا رام و 120 جيجا SSD، ومهم جدًا تشغيل
> الـ virtualization من الـ BIOS. المختبرات (VMs) هي اللي بتاكل الرام والمساحة،
> مش النظام نفسه.

Numbers below are requirements for the base system as designed. They are not
measurements of a built image, because no image has been built yet (see
`ARCHITECTURE.md` §7). They will be replaced with measured figures after Phase 2.

---

## 1. Minimum, to run the system and its panel

| Component | Minimum | Notes |
|---|---|---|
| CPU | x86_64, 2 cores, SSE2 | any CPU from the last 12 years |
| RAM | 4 GB | XFCE + panel + one browser tab |
| Disk | 32 GB | 20 GB system, 12 GB free |
| Display | 1280×720 | the panel is designed at 1040×764 |
| Network | wired or Wi-Fi with `non-free-firmware` | needed for updates and tools |
| Firmware | UEFI, 64-bit | the stick boots on UEFI and on legacy BIOS; the installed system boots on UEFI only, because the installer writes an EFI bootloader and no BIOS one (see §4) |

## 2. Recommended, for security work

| Component | Recommended | Why |
|---|---|---|
| CPU | 4–8 cores, VT-x/AMD-V enabled in firmware | VMs need hardware virtualisation; without it the lab manager is useless |
| RAM | 16 GB | 8 GB is workable; two VMs plus a browser eats 16 fast |
| Disk | 240 GB SSD | 120 GB for the system, tools and wordlists, the rest for images |
| GPU | anything with a working free driver | no GPU compute is assumed anywhere |
| Second disk | optional, 500 GB+ | evidence storage and VM images, kept off the system disk |

## 4. What the boot path actually does

Measured on the 2026-12-30 image, not assumed:

| Where | BIOS (legacy) | UEFI |
|---|---|---|
| the stick (the ISO) | boots | boots, from the El Torito EFI image, after `--bootloaders "syslinux,grub-efi"` was added |
| the installed disk | **does not boot**: the installer writes `grub-install --target=x86_64-efi` and nothing for BIOS | boots |

So a machine with only legacy BIOS can start the stick and run the installer,
and the disk it produces will not start on that machine. Until the installer
writes a BIOS bootloader as well, the supported path is: UEFI machine, stick,
install, boot. This is a known gap, not a claim.

## 3. Disk layout (installer target)

```
/boot/efi    512 MB   FAT32, ESP
/boot        1 GB     ext4
[LUKS2 container, the rest of the disk]
  LVM
    /        40 GB    ext4
    /home    remainder
    swap     8–16 GB  inside LUKS, or zram if RAM ≥ 16 GB
```

LUKS2 is offered by the installer, never forced. If full-disk encryption is
chosen, the panel's `disk` check will report it as measured; if it is not
chosen, the panel says `WARN — no encrypted block device is mounted`, which is
the truth, not a nag.

## 4. Virtualisation for the labs

- CPU virtualisation extensions must be enabled in firmware. `vigil status`
  cannot see them yet; the lab manager must check `/proc/cpuinfo` for `vmx`/`svm`
  before offering to create a lab.
- KVM/QEMU is the primary backend. VirtualBox is a fallback for Windows
  evaluation images, and only when its kernel modules build against the shipped
  kernel.
- Memory rule: never allocate more than half the machine's RAM to running labs.

## 5. What is explicitly not supported

- 32-bit x86. No 32-bit ISO is produced.
- Machines with less than 4 GB RAM: the system may boot, but the panel, browser
  and any lab cannot coexist, and we will not pretend otherwise.
- Secure Boot with our own keys: not designed yet. Secure Boot status is one of
  the checks the Security Center will report; signing our bootloader with a
  Microsoft-signed shim is a Phase 5 decision, not a Phase 1 assumption.
