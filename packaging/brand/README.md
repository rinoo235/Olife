# OLife brand tree

The OLife olive tree, drawn as clean vector art by `tools/draw_tree.py` after the client's earlier tree
(`reference/olife-tree-bottle.png`): a flared trunk with two carved lines and a knot, five branches, a crown of
olive-leaf sprays, olives and two ground lines. It is used everywhere the brand shows a tree: on the front sticker
(in place of the old gold star), in the back label's medallion, and in these standalone files.

Rebuild: `python3 tools/draw_tree.py && python3 tools/brand_tree.py`, then rebuild the labels
(`build.py`, `colorways.py`, `bottle.py`, `print_pdf.py`, `back_river.py`).

| File | Use |
| --- | --- |
| `olife-tree-ink-olives` | Main version: dark green `#1F3B2E` with olive-green `#8E9F4E` olives, on light grounds |
| `olife-tree-cream-olives` | On dark grounds: cream `#EFE5CF` with olive-green olives |
| `olife-tree-ink`, `olife-tree-cream` | One colour, for single-colour print, stamps, embossing |
| `olife-tree-gold` | Gold `#9E844A`, or as the shape for hot-foil gold |
| `olife-tree-black` | Pure black, for the printer's artwork, engraving, laser marking |

Each comes as `.svg` (vector, transparent) and `.png` (about 2000 px high, transparent).
Keep clear space around the tree of at least the width of its trunk. The smallest recommended print size is 8 mm high;
below that, use a one-colour version.
