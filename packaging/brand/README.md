# OLife brand tree

The OLife olive tree is the client's own tree from their logo artwork (`reference/olife-logo-options.pdf`, page 1,
"Black on ivory"). `tools/extract_tree.py` takes it out of the PDF as vector and splits it into colour layers
(`tools/tree.json`); `tools/tree_art.py` paints it in any palette. On the labels it is all in ink `#1F3B2E` (trunk,
branches, leaves, ground lines) with olive-green `#8E9F4E` olives, and the carved lines in the label's ground colour.

It is used on the front sticker (in place of the old gold star), in the back label's medallion, and in these files.

Rebuild: `python3 tools/extract_tree.py && python3 tools/brand_tree.py`, then rebuild the labels
(`build.py`, `colorways.py`, `bottle.py`, `print_pdf.py`, `back_river.py`).

| File | Use |
| --- | --- |
| `olife-tree-main` | **Main version, as on the front and back stickers**: all ink `#1F3B2E` (trunk, leaves, ground) with olive-green `#8E9F4E` olives; on the sage label colour |
| `olife-tree-main-cream`, `olife-tree-main-dark` | The main version on cream, and in cream on dark grounds |
| `olife-tree-sticker` | Alternative: ink with gold leaves and ground, olive-green olives |
| `olife-tree-sticker-cream` | The same on cream or white grounds |
| `olife-tree-sticker-dark` | On dark grounds (Olive Grove): cream trunk, light gold leaves |
| `olife-tree-green-leaves` | Alternative: olive-green leaves with gold olives |
| `olife-tree-ink`, `olife-tree-gold` | One colour, for stamps, embossing, hot-foil gold |

Each comes as `.svg` (vector, transparent) and `.png` (about 2000 px high, transparent). The carved lines on the trunk
and the olive highlights are painted in the ground colour named in `brand_tree.py`, so use each file on that ground.
