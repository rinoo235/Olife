# OLife — Back label "The Source" · 01 Eucalyptus

A die-cut back label for a 750 mL dark emerald Marasca bottle. An S-shaped channel is cut through the label, so the glass draws a river across it. The label is in three pieces:

- **A · The Grove**: the olive-drop wordmark, the line-drawn branch (one leaf breaks the outline and is part of the die-cut), the subheads and the brand story. The story is wrapped by measurement so each line stays a set distance from the cut.
- **B · The Press**: fine-line Nutrition Facts, a details column (tasting, ingredients, storage, origin), an inkjet coding window, 750 mL ℮, the EAN-13 zone and the GL 71 glass mark.
- **C · The drop**: a floating hot-foil medallion that sits in the pool where the channel widens.

| File | What it is |
|---|---|
| `olife-back-label.print.svg` | Production artwork, 72 × 192 mm artboard, 1 unit = 1 mm. Layers: `paper-E4E9DF`, `deboss-blind`, `ink-2C3A23`, `foil-hot-stamp`, `medallion-reverse`, `barcode-zone-nonprinting`, `CutContour` |
| `olife-back-label.dieline.svg` | Cut path only (3 pieces) |
| `olife-back-label.preview.svg` | Rendered look: cotton stock, brushed foil, deboss relief |
| `index.html` | Presentation: bottle mockup, anatomy, separations |
| `renders/` | `bottle@2x.png`, `flat@2x.png`, `layers.png` |
| `build.mjs` | Generator. Run `node build.mjs` to rebuild everything and run a fit check that keeps all type inside the die-cut |

**Palette:** stock `#E4E9DF` · ink `#2C3A23` · matte antique-gold foil `#B69B5C`.
**Type:** Instrument Serif (wordmark, story, italics) and Manrope (caps, data). Both are SIL OFL. Outline all type before plating.

## Before plating — confirm
- Serving size: the brief was cut off after "Serving Size: 1". This uses **1 Tbsp (15 mL)**, about 50 servings per 750 mL. The nutrition values are standard EVOO references (120 kcal, 14 g fat…) and need to be checked against the lab analysis.
- The GPS line (29.5°N 33.8°E), "MMXXVI" harvest year, GL 71 mark, importer/distributor details and the market's legal minimum type sizes. The nutrition microtype here is about 5 pt.
- The EAN-13 zone (18.4 × 10.6 mm) is a placeholder. Ask the printer to confirm barcode truncation is acceptable.
- Foil detail is down to 0.12 mm: confirm the foil supplier's minimum line weight, and the registration tolerance for applying the three pieces.
