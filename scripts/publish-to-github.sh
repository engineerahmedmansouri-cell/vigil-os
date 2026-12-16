#!/usr/bin/env bash
# Publish this kit to a private GitHub repository and start the ISO build.
#
# Run it yourself, or let an agent run it once `gh auth status` shows an account
# with repo scope. It never prints a token and never writes one to disk.
#
#   ./scripts/publish-to-github.sh                 # repo: vigil-os, private
#   OWNER=someone REPO=other ./scripts/publish-to-github.sh
#
# What it does, in order: checks gh is authenticated, creates the private repo if
# it does not exist, pushes main, and watches the build-iso workflow once.
set -euo pipefail

OWNER="${OWNER:-engineerahmedmansouri-cell}"
REPO="${REPO:-vigil-os}"
KIT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KIT"

command -v gh >/dev/null || { echo "gh is not installed"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "gh is not signed in. Run: gh auth login"; exit 1; }

# nothing secret may leave this machine
if [ -d build/keys ] && git ls-files --error-unmatch build/keys >/dev/null 2>&1; then
  echo "refusing: build/keys is tracked by git"; exit 1
fi
for f in $(git ls-files | grep -E '\.(gpg|key)$' || true); do
  echo "refusing: $f looks like a key"; exit 1
done

if [ ! -d .git ]; then
  git init -q
  git symbolic-ref HEAD refs/heads/main
fi
git add -A
git -c user.name="VIGIL OS" -c user.email="build@vigil.local" \
    commit -q -m "VIGIL OS: kit, packages, desktop, docs and the ISO workflow" || true

if gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  echo "repository $OWNER/$REPO already exists"
else
  gh repo create "$OWNER/$REPO" --private --source . --remote origin \
     --description "VIGIL OS — a security engineering distribution built on Debian"
fi
git remote get-url origin >/dev/null 2>&1 || \
  git remote add origin "https://github.com/$OWNER/$REPO.git"
git push -u origin main

echo "pushed. starting the workflow:"
gh workflow run build-iso.yml --ref main || true
sleep 5
gh run list --workflow=build-iso.yml --limit 1
echo
echo "watch it with: gh run watch"
echo "the ISO lands as a Release asset, not an artifact."
