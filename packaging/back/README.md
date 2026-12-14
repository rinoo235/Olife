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
