# VIGIL mark files

Two marks, on purpose. Real OS marks do the same thing.

## Which file where

| File | Use |
|---|---|
| `mark-256.png` … `mark-48.png` (`-on-light` for light backgrounds) | Full mark. Crest of three points, open jaw, two teeth, accent eye. 48px and up. |
| `mark-32.png` (`-on-light`) | Full mark at 32. Crest points are still separate; the teeth read as a jagged lip. |
| `mark-small-24.png`, `mark-small-16.png` (`-on-light`) | Simplified mark: crest reduced to two points, no teeth, heavier mass. Use at 16 and 24 only: app icons, tray, favicon, small UI. A `mark-small-32.png` exists only as a spare for testing; the full mark is what ships at 32. |
| `silhouette-*.png` | The mark with no accent and no colour. The test shape. Not for shipping. |
| `lockup.png`, `lockup-on-light.png` | Mark plus VIGIL OS wordmark. |
| `*.svg` | Vector sources, 24x24 grid, integer-pixel friendly. |

## The rule

Never use the small mark above 32px and never use the full mark below 32px. The full mark loses its teeth and crest separation under 32; the small mark has no teeth by design.

Colours come from `brand/brand.conf`: ink #F2F4F8, ink on light #0B0D11, accent #FF6A00, background #07080A.
