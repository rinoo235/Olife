# OLife sticker — print files

## `olife-sticker-eucalyptus-cmyk.pdf`
| | |
| --- | --- |
| Die-cut size | **75 × 170 mm** (7.5 × 17 cm): the outline's bounding box, the PDF TrimBox |
| Bleed | 2 mm past the cut, the PDF BleedBox. Crop marks sit outside the bleed. |
| Colour | CMYK only, converted to **ISO Coated v2 300% (FOGRA39)**, which is embedded as the OutputIntent. No RGB, no transparency, no images. |
| Type | All text converted to outlines. No fonts needed. |
| Cut line | Spot colour **`CutContour`** (shows as magenta), 0.25 pt, set to overprint. It is a separate plate, so it never prints. |
| Pieces | The sticker is **two die-cut pieces**, the S-shaped panel and the tall right strip. Kiss-cut both on one backing so they go on the bottle in register. |

At 75 × 170 mm the label is taller than the original artwork. Only the die-cut silhouette and the gold contours
are stretched. The wordmark, type, olive tree and Arabic keep their true proportions.

### Colour builds
| Element | Design colour | CMYK |
| --- | --- | --- |
| Background (paper) | `#C4D2C6` | C27 M10 Y24 K2 |
| Logo, type, leaves | `#1F3B2E` | C84 M34 Y75 K77 |
| Gold: contours, Arabic tashkeel and diamond, drop | `#9E844A` | C24 M35 Y74 K31 |
| Leaf vein | `#51695C` | C63 M32 Y54 K44 |
| Olive fruit | `#8F8644` | C31 M25 Y78 K35 |
| Tree olives | `#8E9F4E` | C43 M13 Y80 K21 |
| Olive / drop highlights | `#E4DCBA` / `#EDE2C6` | C12 M10 Y32 K2 / C9 M10 Y26 K0 |

Maximum total ink is 270%.

### Notes for the printer
- Recommended stock: white **coated paper or white PP/BOPP film** with permanent adhesive, matte or soft-touch finish. The background colour is printed, so the stock must be white.
- In CMYK, the gold prints as a flat antique bronze. For metallic gold, run the gold elements as **hot foil** instead. Ask for the foil version of this file.
- The smallest type (ACIDITY, SINAI, EGYPT • 1L) is about 5 pt in a 4-colour dark green. Ask for a tight-registration proof.
- `olife-sticker-eucalyptus-proof.png` shows the sticker as it looks once cut: no cut line, no bleed. In the PDF, the magenta line is the cut path for the cutter. It is on its own `CutContour` plate and never prints, and everything outside it, including the bleed, is cut away.

`olife-sticker-eucalyptus-on-bottle.png` shows the sticker at true size on the client's bottle.

## `olife-sticker-olive-grove-cmyk.pdf`
Same size and specs as Eucalyptus: 75 × 170 mm, 2 mm bleed, FOGRA39, CutContour. Proof: `…-olive-grove-proof.png`. On the bottle: `…-olive-grove-on-bottle.png`.

| Element | Design colour | CMYK |
| --- | --- | --- |
| Background | `#3D4127` | C56 M38 Y88 K75 |
| Logo, type, leaves (cream) | `#EFE5CF` | C7 M9 Y22 K0 |
| Gold: contours, Arabic tashkeel and diamond, drop | `#CDAE6A` | C15 M26 Y64 K12 |
| Leaf vein | `#BAB495` | C26 M20 Y42 K11 |
| Olive fruit | `#8F8644` | C31 M25 Y78 K35 |
| Tree olives | `#8E9F4E` | C43 M13 Y80 K21 |

Maximum total ink is 257%. The cream type is reversed out of a 4-colour dark background, and the smallest lines are about 5.5 pt, so ask for a tight-registration proof. If the printer allows it, a white or cream spot colour for the type removes that risk.

## Back labels: `olife-back-eucalyptus-cmyk.pdf`, `olife-back-olive-grove-cmyk.pdf`
Design A ("The River"), with the OLife tree in the medallion. Built by `python3 tools/back_river.py <slug> a --tree --olives '#8E9F4E' --print`
(`tools/back_print.py`). Same specs as the fronts:
- Die-cut 75 × 169.1 mm in several pieces: the upper panel, the lower panel and the floating tree medallion. The
  CutContour line runs round every piece. The gaps between the pieces are waste: the bottle shows through there.
- 2 mm bleed round every piece, crop marks, FOGRA39 OutputIntent, vector only, all text outlined.
- Every colour is converted with the same sRGB → ISO Coated v2 300% transform as the front, so the ink, ground and gold
  builds are identical on front and back. Gold foil gradients print as the flat gold; there is no transparency.
- The QR code prints in the colourway's darkest colour on a white box (dark green on Eucalyptus, dark olive on
  Olive Grove), so it scans on both. Test-scan the printed proof.
- Proofs: `olife-back-<slug>-proof.png`.

## Files for the printer
| Sticker | File |
| --- | --- |
| Eucalyptus front | `print/olife-sticker-eucalyptus-cmyk.pdf` |
| Eucalyptus back | `print/olife-back-eucalyptus-cmyk.pdf` |
| Olive Grove front | `print/olife-sticker-olive-grove-cmyk.pdf` |
| Olive Grove back | `print/olife-back-olive-grove-cmyk.pdf` |

`olife-printer-files.png` shows all four exactly as they are, with bleed, cut lines and crop marks.

## Rebuild / other colourways
```bash
python3 tools/print_pdf.py eucalyptus              # any slug from tools/colorways.py
python3 tools/print_pdf.py eucalyptus --width-mm 75 --height-mm 170   # the default size
python3 tools/print_pdf.py eucalyptus --width-mm 68 --height-mm 0     # original proportions
```
Needs: `reportlab`, `pikepdf`, `shapely`, and the ECI profile at `/usr/share/color/icc/ISOcoated_v2_300_eci.icc` (Debian/Ubuntu package `icc-profiles`).

## Slogan: calligraphy 3a
The front slogan "من أرض مباركة لحياة مباركة" is set in calligraphy **3a** from the slogan studies (`slogan/03a-kufic-tashkeel-minimal.svg` on the slogan branch):
- **Typeface:** Reem Kufi, weight 500 (OFL; `fonts/ReemKufi-wght.ttf` and the static instance `fonts/ReemKufi-500.ttf`).
- **Tashkeel:** minimal: ٍ on أرض and on حياة.
- **Phrases:** the two phrases sit either side of a small diamond.
- **Colour:** the letters are in ink (K-rich dark green on Eucalyptus); the tashkeel and the diamond are in gold.
- **Curve:** it follows the same rising curve as the old tagline, and its size matches the old tagline's length.

The back sticker's slogan uses the same 3a lettering, set straight.

## Previews: the OLife tree on the front
`olife-front-tree-preview-eucalyptus.png` shows the OLife tree (ink, olive-green olives) in the empty space under "من أرضٍ مباركة", before/after, close-up and on the bottle. Source: `colorways/preview-eucalyptus-tree.svg`. Not used: the tree went in place of the star instead (below).
`olife-front-tree-for-star-preview-eucalyptus.png` shows the tree in place of the gold star above the footer. **This is now applied**: the client's olive tree (ink, with olive-green #8E9F4E olives outlined in ink) replaces the gold star on the main sticker, in `build.py` (`TREE_CX`, `TREE_TOP`, `TREE_H`) and in the print PDFs. The tree is the client's own logo tree (vector, from `reference/olife-logo-options.pdf`) all in ink (trunk, leaves, ground lines) with olive-green #8E9F4E olives. Standalone files are in `packaging/brand/`.
