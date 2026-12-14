"""Draw the OLife olive tree as clean vector art (replaces the low-resolution trace of the old bottle).

  python3 tools/draw_tree.py [preview.svg]

The composition follows the client's earlier tree (reference/olife-tree-bottle.png): a flared trunk with two carved
lines and a knot, five branches, a crown of feathery olive-leaf sprays, olives among the leaves and two ground lines.
Every shape is built here from curves, so it is sharp at any size. Writes tools/tree.json in the format the label
scripts read: 'd' (even-odd path, 1000 units high), 'w', 'h', 'olives' [(x, y, tilt)], 'olive_r'.
"""
import os, sys, json, math
import numpy as np
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)


def bez(p0, p1, p2, p3, n=48):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def taper(pts, w0, w1):
    """A stroke along pts whose width runs from w0 to w1, with round ends."""
    pts = np.asarray(pts, float)
    d = np.gradient(pts, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1)[:, None]
    w = np.linspace(w0, w1, len(pts))[:, None] / 2
    poly = Polygon(np.vstack([pts + n * w, (pts - n * w)[::-1]])).buffer(0)
    return unary_union([poly, Point(pts[0]).buffer(w0 / 2), Point(pts[-1]).buffer(w1 / 2)])


def leaf(base, ang, L, W):
    """A lanceolate olive leaf: narrow at the stalk, widest a third of the way, finely pointed."""
    t = np.linspace(0, 1, 28)
    half = W / 2 * np.sin(np.pi * t ** 0.75) ** 0.9
    up = np.stack([t * L, half], 1)
    dn = np.stack([t * L, -half], 1)[::-1]
    p = np.vstack([up, dn])
    c, s = math.cos(ang), math.sin(ang)
    p = p @ np.array([[c, s], [-s, c]]) + base
    return Polygon(p).buffer(0)


def spray(base, ang, L, bend=0.0, pairs=4, leaf_len=None, side_ang=0.78):
    """An olive twig: a gently curved stem with alternate leaves angled forward, and one leaf at the tip."""
    leaf_len = leaf_len or L * 0.5
    a2 = ang + bend
    tip = np.array(base) + L * np.array([math.cos(a2), math.sin(a2)])
    mid = np.array(base) + L * 0.5 * np.array([math.cos(ang), math.sin(ang)])
    stem = bez(base, mid, mid + (tip - mid) * 0.4, tip, 40)
    parts = [taper(stem, 4.5, 2.0)]
    for i in range(pairs):
        t = 0.1 + 0.78 * i / pairs + rng.uniform(-0.03, 0.03)
        k = int(t * (len(stem) - 1))
        p = stem[k]
        dd = stem[min(k + 1, len(stem) - 1)] - stem[max(k - 1, 0)]
        sa = math.atan2(dd[1], dd[0])
        ll = leaf_len * (1.0 - 0.3 * t) * rng.uniform(0.85, 1.1)
        for side in (1, -1) if i % 2 == 0 else (-1, 1):
            parts.append(leaf(p, sa + side * side_ang * rng.uniform(0.75, 1.2), ll, ll * 0.2))
    dd = stem[-1] - stem[-4]
    parts.append(leaf(stem[-1] - dd * 0.3, math.atan2(dd[1], dd[0]), leaf_len * 0.85, leaf_len * 0.17))
    return unary_union(parts)


# ---------------------------------------------------------------- trunk (canvas: 700 wide, ground near y 660)
L_edge = bez((282, 662), (318, 610), (300, 540), (318, 478), 40)       # left contour, base to crotch
R_edge = bez((418, 662), (384, 610), (402, 540), (384, 478), 40)
trunk = Polygon(np.vstack([L_edge, R_edge[::-1]])).buffer(0)
trunk = unary_union([trunk, Polygon([(270, 664), (430, 664), (410, 650), (292, 650)])])   # root flare

# branches: (start, c1, c2, end, w0, w1)
BR = [
    ((322, 492), (296, 470), (268, 418), (214, 392), 22, 9),     # far left
    ((332, 486), (334, 430), (300, 372), (296, 300), 20, 8),     # centre left
    ((350, 482), (340, 420), (366, 330), (352, 246), 22, 9),     # centre
    ((366, 486), (370, 420), (408, 356), (414, 286), 20, 8),     # centre right
    ((378, 494), (414, 478), (432, 424), (478, 402), 22, 9),     # far right
]
wood = [trunk] + [taper(bez(a, b, c, d), w0, w1) for a, b, c, d, w0, w1 in BR]
# side shoots
wood += [taper(bez((262, 430), (236, 400), (214, 352), (196, 316)), 8, 4),
         taper(bez((440, 440), (472, 408), (500, 360), (514, 318)), 8, 4),
         taper(bez((312, 370), (290, 336), (262, 300), (240, 262)), 7, 3.5),
         taper(bez((396, 350), (420, 320), (446, 280), (466, 238)), 7, 3.5),
         taper(bez((354, 330), (338, 290), (318, 250), (300, 206)), 6, 3),
         taper(bez((354, 330), (372, 290), (392, 250), (408, 200)), 6, 3)]

# crown: sprays (base, angle in degrees, length, bend)
D = math.radians
SPRAYS = [
    ((214, 392), 200, 118, -0.15), ((214, 392), 160, 110, 0.12), ((206, 380), 228, 96, 0.1),
    ((196, 316), 205, 104, -0.1), ((196, 316), 240, 100, 0.12), ((196, 316), 172, 92, -0.08),
    ((240, 262), 235, 106, -0.1), ((240, 262), 262, 96, 0.08), ((240, 262), 205, 86, 0.1),
    ((300, 206), 252, 108, -0.08), ((300, 206), 280, 96, 0.06), ((296, 300), 250, 92, 0.06),
    ((352, 246), 270, 104, 0.05), ((352, 246), 300, 90, -0.06), ((352, 246), 238, 88, 0.08),
    ((408, 200), 288, 104, 0.08), ((408, 200), 260, 92, -0.06), ((414, 286), 300, 92, -0.05),
    ((466, 238), 300, 106, 0.08), ((466, 238), 330, 96, -0.06), ((466, 238), 272, 86, -0.08),
    ((514, 318), 335, 104, 0.1), ((514, 318), 300, 98, -0.1), ((514, 318), 8, 92, 0.08),
    ((478, 402), 340, 116, 0.14), ((478, 402), 20, 108, -0.12), ((486, 392), 312, 94, -0.1),
    ((330, 330), 215, 84, 0.06), ((380, 330), 325, 84, -0.06), ((300, 260), 225, 76, 0.06),
    ((420, 250), 318, 78, -0.06), ((350, 300), 275, 70, 0.0),
    ((296, 372), 205, 80, 0.1), ((408, 360), 335, 80, -0.1),
]
crown = unary_union([spray(np.array(b, float), D(a), L, bend, pairs=6) for b, a, L, bend in SPRAYS])

tree = unary_union(wood + [crown])
# carved lines on the trunk and the knot (cut through to the paper)
carve = unary_union([
    taper(bez((318, 640), (330, 600), (322, 560), (332, 516)), 4.2, 2.2),
    taper(bez((382, 640), (370, 600), (378, 560), (368, 516)), 4.2, 2.2),
    affinity.scale(Point(352, 590).buffer(1), 6, 10),
])
tree = tree.difference(carve)
# ground: two hand-drawn lines
ground = unary_union([taper(bez((130, 664), (260, 652), (420, 672), (566, 652)), 5, 4),
                      taper(bez((176, 690), (300, 680), (420, 696), (520, 684)), 4, 3)])
art = unary_union([tree, ground]).simplify(0.25)

# olives (x, y, tilt): hung from the sprays, in small groups as on the client's tree
OLIVES = [(206, 418, -15), (222, 430, 12), (284, 318, 20), (300, 330, -10), (392, 222, 10),
          (440, 300, -20), (456, 312, 15), (262, 236, -8), (496, 426, 18), (512, 436, -12), (338, 262, 8)]
OLIVE_R = 12.5 / 1.9                                   # the label scripts draw ry = olive_r * 1.9, rx = 0.8 ry

# ---------------------------------------------------------------- normalise to 1000 units high
x0, y0, x1, y1 = art.bounds
s = 1000 / (y1 - y0)


def ring(c):
    c = np.asarray(c)[:-1]
    return 'M' + 'L'.join(f'{(x - x0) * s:.1f},{(y - y0) * s:.1f}' for x, y in c) + 'Z'


polys = art.geoms if hasattr(art, 'geoms') else [art]
d = ''.join(ring(p.exterior.coords) + ''.join(ring(r.coords) for r in p.interiors) for p in polys)
out = {'d': d, 'w': (x1 - x0) * s, 'h': 1000,
       'olives': [[round((x - x0) * s, 1), round((y - y0) * s, 1), a] for x, y, a in OLIVES],
       'olive_r': round(OLIVE_R * s, 1)}
json.dump(out, open(os.path.join(HERE, 'tree.json'), 'w'))
print('tree.json: %d shapes, %.0f x 1000, %d KB' % (len(polys), out['w'], len(d) // 1024))

if len(sys.argv) > 1:
    r = out['olive_r'] * 1.9
    ol = ''.join(f'<ellipse cx="{x}" cy="{y}" rx="{r * .8:.1f}" ry="{r:.1f}" transform="rotate({a} {x} {y})" '
                 f'fill="#8E9F4E" stroke="#1F3B2E" stroke-width="5"/>' for x, y, a in out['olives'])
    open(sys.argv[1], 'w').write(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-60 -60 {out["w"] + 120:.0f} 1120" width="{out["w"] + 120:.0f}" height="1120">'
        f'<rect x="-60" y="-60" width="100%" height="100%" fill="#C4D2C6"/>'
        f'<path d="{d}" fill="#1F3B2E" fill-rule="evenodd"/>{ol}</svg>')
