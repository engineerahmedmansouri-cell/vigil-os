#!/bin/sh
# Download the published image for a tag and check it against its published hash.
#
#   fetch-release-iso.sh <tag> <dir>   -> prints the ISO's path on stdout
#
# An image over 2 GiB is published in parts, because GitHub refuses a single
# asset that large; both shapes are accepted. The test for "is there one ISO" is
# the file being on disk: `gh release download --pattern '*.iso'` exits 0 when
# only ISO.sha256 matched, which is how boot test 15 took the wrong branch and
# found no image at all.
#
# Only the path goes to stdout: the caller reads it with $(...), and a progress
# line captured into ISO makes "ISO=<three lines>" an invalid workflow command.
# Everything else is written to stderr.
set -eu
TAG=$1
W=$2
mkdir -p "$W"
cd "$W"
gh release download "$TAG" --repo "$GITHUB_REPOSITORY" --pattern 'ISO.sha256'
if ! gh release download "$TAG" --repo "$GITHUB_REPOSITORY" --pattern '*.iso' 2>/dev/null \
   || ! ls ./*.iso >/dev/null 2>&1; then
    echo "--- the release holds the image in parts" >&2
    gh release download "$TAG" --repo "$GITHUB_REPOSITORY" --pattern 'part-*' --pattern 'PARTS.sha256'
    n=$(ls part-* | wc -l)
    cat part-* > vigil-os-joined.iso
    echo "--- joined $n parts into vigil-os-joined.iso ($(stat -c %s vigil-os-joined.iso) bytes)" >&2
fi
ISO=$(ls *.iso | head -1)
PUB=$(awk '{print $1}' ISO.sha256)
GOT=$(sha256sum "$ISO" | awk '{print $1}')
if [ "$PUB" != "$GOT" ]; then
    echo "::error::hash mismatch: published $PUB, got $GOT" >&2
    exit 1
fi
echo "$W/$ISO"
