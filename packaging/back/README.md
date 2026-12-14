# OLife back label: design options (Eucalyptus)

`olife-back-options-eucalyptus.png` shows the front sticker beside four back-label designs, all to scale.
Each back is **75 × 150 mm**, the same width as the front. `back-<a|b|c|d>-eucalyptus.svg` holds each one as outlined vector artwork.

| | Design | Idea |
| --- | --- | --- |
| A | **River Edge** | The left edge flows like the S on the front, with the gold contours running along it. Text is left-aligned in English and right-aligned in Arabic. |
| B | **Sinai Ridge** | The top edge is a mountain line, with the front's star over the peak. Terrain contours sit under the ridge around the wordmark, and the text is centred. |
| C | **Oil Drop** | The whole label is the drop from the wordmark, with a hill of contours filling its tip. |
| D | **Echo** | A main panel plus a separate tall strip of contours, echoing the front's two pieces. |

Each design gets its own contours, drawn from a smooth terrain unique to it, so none of them is a repeating pattern.

## Copy: draft, the client must confirm
- The story lines in English and Arabic are draft marketing copy.
- Nutrition values are **typical values for extra virgin olive oil per 100 g**. They must be confirmed by the producer's lab analysis.
- `[Packer name, address]` / `اسم وعنوان المعبئ` is a placeholder.
- The batch and best-before lines are blank write-in lines for inkjet coding on the filling line.
- The white box is the barcode area for an EAN-13 at 80% (30 × 21 mm, the smallest recommended size). Put the real GS1 barcode there.
- Check the final text against Egyptian food-labelling rules (NFSA) before printing.

## Rebuild
```bash
python3 tools/back_label.py eucalyptus      # any colourway slug
```

# River options (inspired by the leaf-break / river reference)

`olife-back-river-eucalyptus.png` shows the front beside four more back labels, all to scale and on a dark ground so the cuts read.
These backs are **75 × 170 mm**, the same size as the front. `river-<a|b|c|d>-eucalyptus.svg` holds each one as outlined vector artwork.

All four share these elements:
- **Leaf break:** the die-cut grows into a leaf with inked veins.
- **Crown:** a fine-line olive branch runs across it, with three foil olives.
- **Header:** the wordmark, then the Arabic product name, tracked caps, an italic line with foil bullets, and a hairline with a diamond.
- **Story:** EN "From the blessed land of Sinai: early-harvest olives, cold pressed into a fresh, fruity extra virgin olive oil." / AR (the client's own copy) "من طبيعة سيناء المميزة، يُقطف زيتوننا في بداية موسم الحصاد ويُعصر على البارد بعناية. لتكشف كل قطرة عن نكهة فاكهية طازجة، مستوحاة من خير الأرض." The Arabic back text uses `fonts/noto-sans-arabic-arabic-400/500-punct.ttf`: the fontsource subsets with Noto Sans Arabic's own full stop added.
- **Channel:** a cut 3.4 to 4.2 mm wide, through which the glass shows. It opens into a pool about 17 mm across, holding a separate foil drop with "سيناء · SINAI" reversed out.
- **Banks:** each bank has two blind-debossed contours, and the lower bank adds one foil line.
- **Micro-text:** foil type follows the lower bank: EARLY HARVEST · SINAI · EGYPT · HARVEST SEASON 2026. On C it is in Arabic.
- **The press:**
  - US-style Nutrition Facts per 1 tbsp (14 g), with the client's values.
  - Ingredients, acidity, storage and origin, in English and Arabic.
  - Net volume and harvest season.
  - Production date and shelf life in a ruled box.
  - QR code, 14 mm (29×29 modules, 0.42 mm each, 2-module white quiet zone).
  - GL 71 green-glass recycling mark.

| | Design | Idea |
| --- | --- | --- |
| A | **The River** | Leaf top right. The channel falls from right to left, with the pool on the right. Closest to the reference. |
| B | **The Spring** | Leaf top left. An inlet from the left edge ends in a spring, so the label stays one piece. Centred header, with micro-text around the pool. |
| C | **The Wadi** | Arabic first: the Arabic story leads and the header is right-aligned. The channel falls from left to right out of a pool on the left. |
| D | **The Confluence** | Two streams run in from both edges and meet in a central pool under a centred header. The micro-text arcs under the drop. |

**Production notes:**
- On A, C and D the channel cuts all the way through, so the label is two pieces plus the drop. They are applied together from one backing sheet.
- The cut channel and pool show the bottle's green glass.
- All product facts come from the client's own label (`reference/olife-back-facts.png`):
  - Nutrition facts per 1 tbsp (14 g).
  - Early harvest, North Sinai, harvest season 2026.
  - Acidity: the client later set it to less than 0.8%, which is also what the front says.
  - Produced and packed by OLife.
  - Production date November 2026; best within 18 months.
- Only the two story lines are draft copy.
- **Net volume:** the client's facts sheet says 500 ml, but the bottle here is 1 L, so the label shows 1 L (`NET_EN`/`NET_AR` in `tools/back_river.py`). Confirm which is right.
- **QR code:** the client's own code (`reference/olife-qr.png`), opening https://olife-store.pages.dev/ig. It is traced module by module into vector (`tools/qr.json`), printed in ink on white, and checked to decode on every design. Test-scan the printed proof before the full run.
- **Barcode:** the client's facts have no EAN barcode. Add one if the oil is sold through supermarkets.

```bash
python3 tools/back_river.py eucalyptus        # all four + sheet; add a b c d to build only some
```

## Variant: A with the OLife tree
`olife-back-a-tree-vs-drop-eucalyptus.png` shows two versions of design A side by side: the foil oil drop, and the olive tree from the client's earlier label. In the tree version, the tree sits on its own round piece in the pool: paper ground, a foil ring, and the tree in ink.

The tree is traced from a small photo (about 120 px tall) by `tools/trace_tree.py`, so it is good enough for mockups only. For print, use the original vector artwork of the tree.

```bash
python3 tools/back_river.py eucalyptus a --tree   # writes river-a-eucalyptus-tree.svg/png
```

### Golden olives on the tree
`olife-back-a-tree-golden-olives-eucalyptus.png` shows design A with the tree's olives in three golds: Champagne #D8BC7E, Antique #B48A3C and Rose #C9967A. Each one appears as the full label plus a close-up of the pool.
- The olive positions follow the olives in the client's original tree, set in `tools/trace_tree.py`.
- They are drawn about twice the size they are in the photo, so they still read at 9 mm.
```bash
for c in '#D8BC7E' '#B48A3C' '#C9967A'; do python3 tools/back_river.py eucalyptus a --tree --olives "$c"; done
python3 tools/olive_sheet.py
```

### Green olives on the tree
`olife-back-a-tree-green-olives-eucalyptus.png` shows the tree's olives in three greens, each lighter than the dark tree: Olive green #8E9F4E, Sage olive #A9B56C and Pale pistachio #C2C98E.
```bash
for c in '#8E9F4E' '#A9B56C' '#C2C98E'; do python3 tools/back_river.py eucalyptus a --tree --olives "$c"; done
python3 tools/olive_sheet.py green '#8E9F4E:Olive green' '#A9B56C:Sage olive' '#C2C98E:Pale pistachio'
```

## Chosen: A · The River, with the tree and olive-green olives
`olife-back-final-eucalyptus.png` (from `river-a-eucalyptus-tree-olives-8e9f4e.svg`) is the chosen back label: design A, with the OLife tree in the pool and its olives in olive green #8E9F4E.

Wording pass:
- **Story:** EN "From the blessed land of Sinai: early-harvest olives, pressed into a fresh, fruity extra virgin olive oil." / AR "من أرض سيناء المباركة، زيت زيتون بكر ممتاز من حصاد مبكر بنكهة طازجة غنية".
- **Acidity:** "Less than 0.8%, as oleic acid." / "أقل من ٠٫٨٪ محسوبة كحمض الأوليك". Free acidity is measured as oleic acid. The front shows the same: ACIDITY < 0.8%.
- **Client changes:**
  - The slogan "من أرض مباركة لحياة مباركة" replaces Ingredients. It is in Arabic only, with no heading, set like the front's tagline: Noto Sans Arabic 400 in gold foil with the same word spacing, plus a short foil hairline with a diamond.
  - Origin reads "Land of Sinai, Egypt. Harvested and packed by OLife." / "أرض سيناء، مصر، حصاد وتعبئة أو لايف".
  - The date box is now BOTTLING DATE / تاريخ التعبئة, with "Consume within 18 months of bottling."
- **Origin:** "مصر، إنتاج وتعبئة أو لايف". Net volume / harvest season, and "Consume within 18 months of production." / "يُستهلك خلال ١٨ شهراً من الإنتاج".
- **Recycling:** "GLASS · GL 71 · RECYCLABLE / قابل لإعادة التدوير".
- **Micro-text:** "EARLY HARVEST · SINAI, EGYPT · SEASON 2026", so "harvest" is not repeated.

Still open:
- 1 L or 500 ml.
- The packer's address, which food-labelling rules normally require next to "Produced and packed by OLife".

```bash
python3 tools/back_river.py eucalyptus a --tree --olives '#8E9F4E'
```

- With the longer Arabic story, option C (The Wadi) no longer fits its story piece; A, the chosen design, fits.
- **Quality analysis** (replaces the acidity entry): acidity < 0.8% (as oleic acid), peroxide value (meq O₂/kg) and polyphenols (mg/kg). The peroxide and polyphenol figures show "??" on a yellow highlight until the client sends the lab results; set them in `QUALITY` in `tools/back_river.py` and mark the row `True` to drop the highlight.
- **Lab figures:** Agri-Lab certificate A 7590/2026 (`reference/agri-lab-coa-a7590-2026.jpg`, approved 6-12-2026): acid value 0.76 g/100g (label keeps "< 0.8%"), peroxide 3.35 meq O₂/kg (on the label). Polyphenols: 420 mg/kg, as given by the client (not on that certificate; keep the lab report on file). These are batch figures: update them per batch.
