#!/usr/bin/env bash
# set-name.sh "The Name He Picks"
# writes it into brand.conf, re-renders every asset. one edit, everything follows.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ $# -ge 1 ] || { echo 'usage: set-name.sh "New Name"'; exit 1; }
python3 - "$1" <<'PY'
import re, sys
p = "brand.conf"
s = open(p, encoding="utf-8").read()
s = re.sub(r'^BRAND_NAME=.*$', 'BRAND_NAME="%s"' % sys.argv[1].replace('"', ''), s, flags=re.M)
open(p, "w", encoding="utf-8").write(s)
PY
python3 render-brand.py
echo "done — name is now: $1"
