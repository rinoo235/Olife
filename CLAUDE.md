# OLife project notes

## Bottle mockups: always use the client's bottle
Whenever the label, logo or any packaging is shown "on the bottle", use the client's real bottle:
`packaging/reference/bottle-marasca-1l.png`. It is a 1 L square (Marasca) bottle in antique-green glass with a gold aluminium cap.
Never draw or substitute a generic bottle.

- Generate it with `python3 packaging/tools/build.py && python3 packaging/tools/bottle.py`. This writes `packaging/olife-bottle.png`.
- `bottle.py` puts the die-cut label on the bottle's flat front face, matching the photo's perspective and its ~3° lean. It also removes the shop's green price sticker and matches the label to the room's warm lighting.
- To move or resize the label on the bottle, change `TOP_Y` and `FILL` in `bottle.py`.
- To put any colourway on the bottle, run `python3 packaging/tools/bottle.py packaging/colorways/<slug>.svg <out.png>`.
- To compare several colourways flat and on the bottle, run `python3 packaging/tools/compare.py <slug> <slug> …`.
- To make a print-ready CMYK sticker PDF of a colourway, run `python3 packaging/tools/print_pdf.py <slug>`. It writes to `packaging/print/`, and its README there lists the specs.
- To show the print sticker on the bottle at true size, run `python3 packaging/tools/print_pdf.py <slug> --cut-png /tmp/cut.png` then `python3 packaging/tools/bottle.py /tmp/cut.png <out.png> --width-mm 75 --height-mm 170`. It assumes the bottle is 76 mm wide with 8 mm corner radius; edges past the flat face wrap round the corners.
- To build the four back-label options for a colourway (75×150 mm, bilingual, with a to-scale sheet beside the front), run `python3 packaging/tools/back_label.py <slug>`. It writes to `packaging/back/`. Back labels go on the rear face, so they are not composited onto the bottle photo, which shows the front.
- For the "river" back-label options (leaf break, a channel cut into a pool with a foil drop, a two-column press; 75×170 mm), run `python3 packaging/tools/back_river.py <slug>`. It writes `packaging/back/river-*.svg/png` and `olife-back-river-<slug>.png`.
- The OLife tree is the client's own logo tree, taken as vector from `packaging/reference/olife-logo-options.pdf` by `tools/extract_tree.py` (writes `tools/tree.json`) and painted by `tools/tree_art.py` all in ink (trunk, leaves, ground) with olive-green #8E9F4E olives, on the front and back stickers. Never redraw or substitute it. It replaces the gold star on the front sticker and sits in the back label's medallion. Brand files in all colours: `python3 packaging/tools/brand_tree.py` writes `packaging/brand/`.
- Confirmed by the client: the labels are for the 1 L bottle, there is no barcode and no packer address.
- Print PDFs of the back labels (design A, tree medallion): `python3 packaging/tools/back_river.py <slug> a --tree --olives '#8E9F4E' --print` writes `packaging/print/olife-back-<slug>-cmyk.pdf`. The four files for the printer are the front and back PDFs of eucalyptus and olive-grove in `packaging/print/`.
- Vinyl yield (real die shapes nested, 4 mm between cuts, 15 mm roll margins): `python3 packaging/tools/vinyl_layout.py [roll_width_mm ...]` writes `packaging/print/olife-vinyl-<width>.png`.
- Fixed vinyl sheet (the client's earlier job, 88 stickers of 4.2 × 12 cm, points to a ~50 × 100 cm sheet): `python3 -c "import sys; sys.path.insert(0,'packaging/tools'); import vinyl_layout as V; print(V.sheet(500, 1000, 5, 'packaging/print/olife-vinyl-sheet-50x100.png'))"`
- Profile logo for WhatsApp / Instagram (tree, OLife wordmark, slogan 3a, inside the circle crop): `python3 packaging/tools/profile_logo.py` writes `packaging/brand/profile/` (SVG, 1080 and 2048 px PNGs per colourway, and a circle-crop preview).
