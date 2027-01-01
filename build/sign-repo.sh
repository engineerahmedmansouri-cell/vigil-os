#!/usr/bin/env bash
# Sign the repository with the project key and verify it with gpgv.
# The key is generated once into build/keys (no passphrase: it is a build key,
# the private half never leaves the build machine).
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$KIT/build/out/repo"
# The key lives outside the checkout when the checkout is on a filesystem that
# cannot hold a unix socket: gpg-agent binds S.gpg-agent next to the keyring, and
# on a mounted work tree that bind fails with "Input/output error" and no key is
# ever made. VIGIL_GNUPGHOME names a directory that can.
export GNUPGHOME="${VIGIL_GNUPGHOME:-$KIT/build/keys}"
mkdir -p "$GNUPGHOME"; chmod 700 "$GNUPGHOME"

if ! gpg --list-secret-keys --with-colons 2>/dev/null | grep -q '^sec'; then
  echo "generating archive key…"
  gpg --batch --quiet --passphrase '' --quick-generate-key \
      "VIGIL Archive <archive@vigil.local>" rsa3072 sign never
fi

KEYID="$(gpg --list-secret-keys --with-colons | awk -F: '/^sec/{print $5; exit}')"
gpg --export --armor "$KEYID" > "$REPO/vigil-archive-keyring.asc"
gpg --export "$KEYID" > "$REPO/vigil-archive-keyring.gpg"

cd "$REPO/dists/stable"
gpg --batch --yes --local-user "$KEYID" --clearsign -o InRelease Release
gpg --batch --yes --local-user "$KEYID" --armor --detach-sign -o Release.gpg Release

echo
echo "verifying the repository signature with gpgv:"
gpgv --keyring "$REPO/vigil-archive-keyring.gpg" InRelease 2>&1 | sed 's/^/  /'
echo
echo "package checksums match the index:"
cd "$REPO"
awk '/^Filename:/{f=$2} /^SHA256:/{print $2"  "f}' dists/stable/main/binary-all/Packages | while read -r want file; do
  got=$(sha256sum "$file" | cut -d' ' -f1)
  [ "$want" = "$got" ] && echo "  ok   $file" || echo "  FAIL $file"
done
