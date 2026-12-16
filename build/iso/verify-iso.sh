#!/usr/bin/env bash
#
# VIGIL OS — verify a built ISO without trusting the build.
#
#   ./build/iso/verify-iso.sh build/iso/images/vigil-os-0.1.0-amd64.hybrid.iso
#
# Runs without root where it can: unsquashfs -l lists the live filesystem, so
# we can prove VIGIL is inside the image without mounting anything. Root is only
# needed for the boot test, which is a separate, manual step.
#
set -euo pipefail

ISO="${1:-}"
[ -n "$ISO" ] || { echo "usage: $0 <iso>" >&2; exit 2; }
[ -f "$ISO" ] || { echo "no such file: $ISO" >&2; exit 2; }

fail=0
ok()   { printf '  \033[38;5;40mok\033[0m   %s\n' "$*"; }
bad()  { printf '  \033[38;5;196mFAIL\033[0m %s\n' "$*"; fail=1; }
info() { printf '  --   %s\n' "$*"; }

echo "==> $ISO"
info "size: $(du -h "$ISO" | cut -f1)"
info "sha256: $(sha256sum "$ISO" | cut -d' ' -f1)"

# 1. it is an ISO with a boot record
if command -v xorriso >/dev/null 2>&1; then
    xorriso -indev "$ISO" -report_el_torito plain 2>/dev/null | grep -qi 'El Torito' \
        && ok "El Torito boot record present" || bad "no El Torito boot record"
    xorriso -indev "$ISO" -find / -maxdepth 2 -name '*.efi' 2>/dev/null | grep -qi efi \
        && ok "EFI boot image present" || bad "no EFI image found"
else
    info "xorriso missing, skipped boot-record checks"
fi

# 2. the live filesystem contains VIGIL
if command -v unsquashfs >/dev/null 2>&1; then
    LIST=$(unsquashfs -l "$ISO" 2>/dev/null || true)
    if [ -z "$LIST" ]; then
        bad "could not list the live filesystem (unsquashfs found no squashfs)"
    else
        echo "$LIST" | grep -q 'squashfs-root/usr/bin/vigil'          && ok "vigil CLI in the image"      || bad "vigil CLI missing from the image"
        echo "$LIST" | grep -q 'squashfs-root/usr/share/vigil'        && ok "VIGIL data in the image"     || bad "VIGIL data missing"
        echo "$LIST" | grep -q 'vigil-archive-keyring.gpg'            && ok "repository key in the image" || bad "repository key missing"
        echo "$LIST" | grep -q 'usr/lib/vigil'                        && ok "library files present"       || bad "library files missing"
        # nothing from Kali, Parrot or Arch may be inside
        if echo "$LIST" | grep -qiE 'kali|parrot|blackarch'; then
            bad "image contains Kali/Parrot/BlackArch paths — the no-mixing rule was broken"
        else
            ok "no Kali/Parrot/BlackArch paths"
        fi
    fi
else
    info "unsquashfs missing, skipped content checks"
fi

# 3. the repository we shipped verifies against the key we shipped
if [ -d build/out/repo ]; then
    gpgv --keyring build/out/repo/vigil-archive-keyring.gpg \
         build/out/repo/dists/stable/InRelease >/dev/null 2>&1 \
        && ok "repository signature verifies" || bad "repository signature does not verify"
fi

echo
if [ "$fail" -eq 0 ]; then
    echo "static checks passed. This is NOT a boot test."
    echo "Next, by hand, on a machine with KVM:"
    echo "  qemu-system-x86_64 -m 4096 -enable-kvm -cdrom $ISO -boot d"
    echo "and with UEFI firmware:"
    echo "  qemu-system-x86_64 -m 4096 -enable-kvm -bios /usr/share/OVMF/OVMF_CODE.fd -cdrom $ISO"
else
    echo "static checks FAILED — do not publish this image."
    exit 1
fi
