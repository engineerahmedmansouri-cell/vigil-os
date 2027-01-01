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
| Firmware | UEFI, 64-bit | the stick boots on UEFI and on legacy BIOS, and so does the installed system: the installer asks the machine which firmware it booted from and writes that bootloader (see §4) |

## 2. Recommended, for security work

| Component | Recommended | Why |
|---|---|---|
| CPU | 4–8 cores, VT-x/AMD-V enabled in firmware | VMs need hardware virtualisation; without it the lab manager is useless |
| RAM | 16 GB | 8 GB is workable; two VMs plus a browser eats 16 fast |
| Disk | 240 GB SSD | 120 GB for the system, tools and wordlists, the rest for images |
| GPU | anything with a working free driver | no GPU compute is assumed anywhere |
| Second disk | optional, 500 GB+ | evidence storage and VM images, kept off the system disk |

## 4. What the boot path actually does

Measured, not assumed:

| Where | BIOS (legacy) | UEFI |
|---|---|---|
| the stick (the ISO) | boots | boots, from the El Torito EFI image, after `--bootloaders "syslinux,grub-efi"` was added |
| the installed disk | boots | boots |

The installer writes one bootloader, and which one is not a preference: it is
what the firmware can start. It reads `/sys/firmware/efi` and plans accordingly.
A UEFI machine gets a 512M EFI system partition and `grub-install
--target=x86_64-efi`, as before. A BIOS machine gets a 1M BIOS boot partition
(sgdisk type `ef02` - GRUB's `core.img` does not fit in the MBR's 440 bytes, so a
GPT disk booted by BIOS needs somewhere to put it), no FAT on it, no `/boot/efi`,
no EFI line in `/etc/fstab`, and `grub-install --target=i386-pc`.

Until 1 January 2027 the installed disk booted on UEFI only: a machine with
legacy firmware could start the stick, run the whole install, read the installer
say the machine was ready to boot, and then not boot it. That is closed, and the
proof is a machine, not a plan - install-test run 53094089555 installs two disks
and boots each one with the firmware it was written for:

    ok: grub-install ran for i386-pc, which is the BIOS target
    ok: partition 1 is a BIOS boot partition (ef02)
    ok: the BIOS boot partition carries 56489 bytes of GRUB's second stage
    ok: the MBR carries 317 bytes of boot code and the 0x55AA signature
    firmware: none handed to QEMU, so the machine boots by BIOS (SeaBIOS)
    the gate was on screen, it was ours, and the right password started a session
      for the account the installer made

and the same four lines again with `firmware: OVMF (UEFI)` for the UEFI disk in
the same run.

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
