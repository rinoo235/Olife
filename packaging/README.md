# OLife — Extra Virgin Olive Oil label

| File | What it is |
| --- | --- |
| `olife-label.svg` / `olife-label.png` | Presentation render: olive board, die-cut label, paper grain, soft shadow |
| `olife-label-print.svg` | Flat print artwork: background, substrate, artwork, and a separate magenta `DIELINE` layer |
| `olife-logo.svg` / `olife-logo.png` | The OLife wordmark on its own |
| `colorways/` | Five alternative label colourways (SVG + PNG each) and `olife-colorways.png` comparison sheet |
| `compare/` | Chosen colourways side by side, flat and on the bottle (`tools/compare.py <slugs…>`) |
| `olife-bottle.png` | The label on the client's own 1 L square (Marasca) bottle, from `reference/bottle-marasca-1l.png` |

All type is converted to outlines, so the SVGs render the same without any fonts installed.

## The wordmark
- **O**: an oversized, near-circular ring with vertical-stress thick/thin contrast. It opens at the base where a champagne-gold oil drop falls from it.
- **L**: a calligraphic capital with a hairline entry stroke and a long swash foot. The descender of the *f* runs into the swash.
- **ife**: Cormorant Garamond Italic (Bold), outlined.
- **Olive branch**: a twig with three lanceolate leaves and one olive, growing up from the head of the L.

## Typefaces (SIL Open Font License, in `fonts/`)
- Cormorant Garamond Italic for the wordmark
- Inter 500/400 for the label copy
- Noto Sans Arabic for the tagline «من أرض مباركة لحياة مباركة», set along a curve

## Palette
Paper `#ECE2CD` · Ink olive `#3B3C22` · Gold `#C4A158` (foil gradient `#DCBE7C` → `#A8853A`) · Board `#56533A`

## Rebuild
```bash
pip install numpy scipy shapely fonttools brotli uharfbuzz   # opencv-python-headless scikit-image only to re-trace
python3 tools/trace_reference.py   # optional: re-trace silhouette + contour lines from reference/reference.png
python3 tools/build.py             # writes the three SVGs
node tools/render.js olife-label.svg olife-label.png 2      # needs playwright
python3 tools/colorways.py        # five label colourways, flat
python3 tools/bottle.py           # label on the client's bottle photo (needs opencv-python-headless)
```
