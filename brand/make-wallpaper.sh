#!/bin/sh
# Build the desktop wallpaper. Reproducible, no stock art, no external assets
# beyond the mark that brand/mark already holds.
#
# The first wallpaper this project shipped was near-black: the VIGIL mark was
# barely visible and the desktop read as an empty dark rectangle. This one keeps
# the dark base, because the panel and white text have to sit on it, and puts
# the mark large in the upper right where a centred dialog does not cover it.
#
#   ./brand/make-wallpaper.sh out.png
#
set -eu
OUT="${1:-wallpaper-1920x1080.png}"
MARK="$(dirname "$0")/mark/mark-256.png"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

magick -size 1920x1200 xc:'#080b10' "$TMP/base.png"
magick -size 1500x1500 radial-gradient:'#1d2936ff'-'#080b1000' "$TMP/glow.png"
magick "$TMP/base.png" "$TMP/glow.png" -geometry +880-360 -compose over -composite "$TMP/b1.png"
magick -size 1920x1200 radial-gradient:'#ffffff'-'#3a3a3a' "$TMP/vignette.png"
magick "$TMP/b1.png" "$TMP/vignette.png" -compose multiply -composite "$TMP/b2.png"

# hairline grid, 4% white, 48 px
magick -size 1920x1200 xc:none -stroke '#ffffff0a' -strokewidth 1 -draw "$(
    awk 'BEGIN { for (x = 0; x < 1920; x += 48) printf "line %d,0 %d,1200 ", x, x
                 for (y = 0; y < 1200; y += 48) printf "line 0,%d 1920,%d ", y, y }'
)" "$TMP/grid.png"
magick "$TMP/b2.png" "$TMP/grid.png" -compose over -composite "$TMP/b3.png"

magick "$TMP/b3.png" \
    \( "$MARK" -resize 470x470 \) -geometry +1240+190 -compose over -composite \
    -fill '#ff6a00' -draw 'rectangle 1240,712 1384,716' \
    -font DejaVu-Sans -pointsize 21 -kerning 2 -fill '#8b93a1' -annotate +1240+756 'the watch kept overnight' \
    -font DejaVu-Sans-Bold -pointsize 58 -kerning 10 -fill '#f2f4f8' -annotate +96+1086 'VIGIL OS' \
    -font DejaVu-Sans -pointsize 20 -kerning 3 -fill '#5c6470' -annotate +98+1124 'SECURITY  WORKSTATION' \
    "$OUT"
echo "wrote $OUT"
