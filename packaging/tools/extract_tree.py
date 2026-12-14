"""Take the OLife tree from the client's logo artwork (reference/olife-logo-options.pdf, page 1, "Black on ivory")
as vector, split into colour layers so the labels can paint it in the sticker's colours.

  python3 tools/extract_tree.py

Needs pdftocairo (poppler) and svgelements. Writes tools/tree.json, 1000 units high:
  dark      fills: trunk, branches and the dark leaves (black in the artwork)
  strokes   [d, width, cap]: branch and twig strokes, dark
  leaf      fills: the light leaves (gold in the artwork)
  olives    [cx, cy, rx, ry]: the olives (gradient-filled in the artwork; here plain ellipses in their boxes)
  hl        fills: the small highlight on each olive
  carve     [d, width]: the light lines carved into the trunk, as strokes; knot: its fill
  ground    [d, width]: the two ground lines
"""
import os, json, subprocess, tempfile
from svgelements import SVG, Shape, Path, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = os.path.join(HERE, '..', 'reference', 'olife-logo-options.pdf')
REGION = (175, 205, 330, 315)                     # the ivory card's tree, in PDF points
tmp = tempfile.mkdtemp()
svgp = os.path.join(tmp, 'p1.svg')
subprocess.run(['pdftocairo', '-svg', '-f', '1', '-l', '1', PDF, svgp], check=True)

items = []
for e in SVG.parse(svgp).elements():
    if not isinstance(e, Shape):
        continue
    bb = e.bbox()
    if not bb:
        continue
    if bb[0] >= REGION[0] and bb[2] <= REGION[2] and bb[1] >= REGION[1] and bb[3] <= REGION[3]:
        items.append((Path(e), str(e.fill), str(e.stroke), float(e.stroke_width or 0),
                      e.values.get('stroke-linecap', 'butt'), bb))
xs = [v for *_, bb in items for v in (bb[0], bb[2])]
ys = [v for *_, bb in items for v in (bb[1], bb[3])]
x0, y0 = min(xs), min(ys)
k = 1000 / (max(ys) - y0)
M = Matrix(f'translate({-x0},{-y0})') * Matrix(f'scale({k})')


def d_of(p):
    q = p * M
    q.reify()
    return q.d()


out = {'dark': [], 'strokes': [], 'leaf': [], 'olives': [], 'hl': [], 'carve': [], 'knot': [], 'ground': []}
boxes = []
for p, fill, stroke, w, cap, bb in items:
    if fill == '#14120f':
        out['dark'].append(d_of(p))
    elif stroke == '#14120f':
        out['strokes'].append([d_of(p), round(w * k, 2), cap])
    elif fill == '#9c7a2c':
        out['leaf'].append(d_of(p))
    elif fill == '#000000':                       # gradient box of an olive
        boxes.append(bb)
        cx, cy = ((bb[0] + bb[2]) / 2 - x0) * k, ((bb[1] + bb[3]) / 2 - y0) * k
        out['olives'].append([round(cx, 2), round(cy, 2), round((bb[2] - bb[0]) / 2 * k, 2), round((bb[3] - bb[1]) / 2 * k, 2)])
    elif stroke == '#000000':                     # gradient-stroked ground lines
        out['ground'].append([d_of(p), round(w * k, 2)])
    elif stroke == '#f4eee1':
        out['carve'].append([d_of(p), round(w * k, 2)])
    elif fill == '#f4eee1':
        inside = any(b[0] <= bb[0] and bb[2] <= b[2] and b[1] <= bb[1] and bb[3] <= b[3] for b in boxes) or \
                 (bb[2] - bb[0]) < 1.2
        (out['hl'] if inside else out['knot']).append(d_of(p))
out = {key: (''.join(v) if key in ('dark', 'leaf', 'hl', 'knot') else v) for key, v in out.items()}
out['w'] = round((max(xs) - x0) * k, 1)
out['h'] = 1000
json.dump(out, open(os.path.join(HERE, 'tree.json'), 'w'))
print({key: (len(v) if isinstance(v, (list, str)) else v) for key, v in out.items()})
