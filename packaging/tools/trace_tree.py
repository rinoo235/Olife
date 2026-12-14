"""Trace the olive-tree emblem from the client's earlier bottle photo into vector outlines.

  python3 tools/trace_tree.py
reads reference/olife-tree-bottle.png and writes tools/tree.json: SVG path data (even-odd) in a 1000-unit-high box.
The source tree is only about 120 px tall, so the trace is good for mockups; for print, use the original artwork if
the client has it.
"""
import os, json
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from skimage import measure

HERE = os.path.dirname(os.path.abspath(__file__))
im = Image.open(os.path.join(HERE, '..', 'reference', 'olife-tree-bottle.png')).convert('RGB')
crop = im.crop((150, 600, 270, 730))
K = 10
big = np.asarray(crop.resize((crop.width * K, crop.height * K), Image.LANCZOS), float).mean(-1)
big = gaussian_filter(big, 2.2)
dark = big < 92
ys, xs = np.nonzero(dark)
y0, y1, x0, x1 = (int(v) for v in (ys.min(), ys.max(), xs.min(), xs.max()))
s = 1000 / (y1 - y0)
d = []
for c in measure.find_contours(gaussian_filter(dark.astype(float), 1.2), 0.5):
    if len(c) < 12:
        continue
    p = measure.approximate_polygon(c, 0.6)
    d.append('M' + 'L'.join(f'{(x - x0) * s:.1f},{(y - y0) * s:.1f}' for y, x in p) + 'Z')
d = [str(v) for v in d]
# olives: centres picked by eye on the 8x zoom of the crop (zoom px, tilt in degrees); radius 16 zoom px
ZOOM_OLIVES = [(262, 628, -20), (312, 652, 15), (598, 462, 10), (606, 598, -15),
               (650, 572, 25), (455, 392, 0), (588, 282, -20), (352, 352, 30)]
olives = [(round((x / 8 * K - x0) * s, 1), round((y / 8 * K - y0) * s, 1), a) for x, y, a in ZOOM_OLIVES]
json.dump({'d': ''.join(d), 'w': (x1 - x0) * s, 'h': 1000, 'olives': olives, 'olive_r': round(16 / 8 * K * s, 1)},
          open(os.path.join(HERE, 'tree.json'), 'w'))
print('paths', len(d), 'box', round((x1 - x0) * s), 1000)
