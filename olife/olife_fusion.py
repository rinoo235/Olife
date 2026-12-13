#!/usr/bin/env python3
"""
OLife "Fusione": one wordmark from the three references in the user's picture.
  - the O of the third label: a tall contrast O whose bottom hairline lets go of a gold drop
  - the type of the first label: high-contrast editorial serif with ball terminals (Playfair Display 500)
  - the sprig of the second label: olive leaves and one olive above the L
Two versions: A with the upright L, B with the L's foot running on as a swash (as on the first label).

Writes marks/fusione-a-*, marks/fusione-b-* (mark, detail, photo, print) and marks/fusione-overview.jpg
Run:  python3 olife_fusion.py
"""
import math, os
import numpy as np
from PIL import Image
from shapely.geometry import Polygon, LineString, Point
from shapely import affinity
from build import Font
from tree_word import chaikin
import olife_marks as M
from olife_marks import ring_O, drop, taper, setw, union, ellipse

PLAY5 = Font("HC_Playfair_Display_normal_500.ttf")
CORM_I6 = Font("Cormorant_Garamond_italic_600.ttf")
LIFE_FONT = CORM_I6
CAP = 96


def leaf(base, ang, length, width, bend=0.12, rib=True):
    """Slender olive leaf from base at angle ang (degrees, 0 = right, y down), pointed both ends."""
    a = math.radians(ang)
    d = np.array([math.cos(a), math.sin(a)]); n = np.array([-d[1], d[0]])
    ts = np.linspace(0, 1, 60)
    axis = [np.array(base) + d * t * length + n * bend * length * math.sin(math.pi * t) for t in ts]
    hw = [width / 2 * (math.sin(math.pi * t) ** 0.85) * (1 - 0.25 * t) for t in ts]
    L = [p + n * w for p, w in zip(axis, hw)]
    R = [p - n * w for p, w in zip(axis, hw)]
    g = Polygon(L + R[::-1]).buffer(0)
    if rib:
        rib_line = LineString(axis[8:46])
        g = g.difference(rib_line.buffer(0.45))
    return g


def olive(c, rx, ry, rot):
    g = ellipse(c[0], c[1], rx, ry, rot)
    hl = affinity.rotate(ellipse(c[0] - rx * 0.35, c[1] - ry * 0.35, rx * 0.26, ry * 0.16, rot), 0)
    return g.difference(hl)


def sprig(Lb):
    """Olive sprig rising from the top of the L: stem, three leaves, one olive."""
    x0 = Lb[0] + (Lb[2] - Lb[0]) * 0.30          # over the L's stem
    y0 = Lb[1] - 1
    stem_pts = chaikin([(x0, y0 + 4), (x0 + 2, y0 - 14), (x0 + 12, y0 - 30), (x0 + 30, y0 - 44)], 5)
    stem = taper(stem_pts, [2.6, 2.0, 1.4, 0.9])
    path = LineString(stem_pts)
    p = lambda t: np.array(path.interpolate(t, normalized=True).coords[0])
    leaves = [
        leaf(p(0.28), -150, 38, 9.0, bend=-0.10),
        leaf(p(0.55), -100, 34, 8.4, bend=0.10),
        leaf(p(1.0), -38, 40, 9.4, bend=-0.08),
        leaf(p(0.78), -5, 28, 7.4, bend=0.12),
    ]
    # one olive hanging under the stem
    hang = p(0.62)
    ost = taper([hang, hang + np.array([3.5, 6]), hang + np.array([6, 10])], [1.2, 0.9, 0.8])
    fruit = olive(hang + np.array([9, 17]), 6.6, 8.6, -22)
    return union([stem, ost, fruit] + leaves)


def fusione(swash=False):
    rx, ry = 52, 76
    cx, cy = rx, -ry
    O, inner = ring_O(cx, cy, rx, ry, thick=14.5, thin=2.8)
    pts = chaikin([(cx - 11, -1.4), (cx - 3.5, 0.5), (cx, 4.6), (cx + 3.5, 0.5), (cx + 11, -1.4)], 4)
    pinch = Polygon(pts + [(cx + 11, -4), (cx - 11, -4)]).buffer(0)
    d = drop(cx, 8.0, 32, 20)
    life, w = setw(LIFE_FONT, "Life", CAP, cx + rx + 4)
    L = life[0][1]
    Lb = L.bounds
    parts = [O, pinch] + [g for _, g, _, _ in life]
    sw = None
    if swash:
        end_x = life[-1][2] + life[-1][3]
        ctrl = [(Lb[2] - 6, -1.8), (Lb[2] + 16, 4.5), (life[2][2] + 10, 11.0), (end_x - 22, 11.5), (end_x + 4, 4.0),
                (end_x + 13, -8.0), (end_x + 8, -17.0), (end_x - 1, -12.0)]
        sw = taper(chaikin(ctrl, 5), [5.6, 4.4, 3.0, 2.0, 1.4, 1.0, 0.8])
        parts.append(sw)
    sp = sprig(Lb)
    ink = union(parts + [sp])
    notes = [(cx, 2.4, "the O of the third label: the hairline gathers and lets go of a gold drop"),
             (Lb[0] + 30, Lb[1] - 40, "olive leaves and one olive grow from the top of the L"),
             (life[3][2] + 14, -CAP * 0.62, "the calligraphic Garamond italic of the first label")]
    if swash:
        notes.append((life[2][2] + 18, 7.5, "the L's foot runs on under the word as a hairline swash"))
    x1 = max(union([ink, d]).bounds[2], 0)
    return dict(ink=ink, gold=d, guides=[LineString([(cx, cy - ry - 10), (cx, 48)]),
                                         LineString([(-10, 0), (x1 + 10, 0)])],
                notes=notes, focus=(-12, -CAP - 70, x1 + 14, 50))


VERSIONS = [("fusione-a", "Fusione A", "upright L", lambda: fusione(False)),
            ("fusione-b", "Fusione B", "swash L", lambda: fusione(True))]


def main():
    os.makedirs(M.OUT, exist_ok=True)
    jobs = []
    C = {}
    for key, name, note, fn in VERSIONS:
        c = fn(); C[key] = c
        jobs.append((M.mark_svg(c, 900, 560), os.path.join(M.OUT, f"{key}-mark.png"), 900, 560))
        jobs.append((M.detail_svg(c, 900, 640), os.path.join(M.OUT, f"{key}-detail.png"), 900, 640))
        jobs.append((M.mark_svg(c, 900, 560, bg=M.OLIVE, ink=M.INK_ON_OLIVE), os.path.join(M.OUT, f"{key}-olive.png"), 900, 560))
        open(os.path.join(M.OUT, f"{key}-mark.svg"), "w").write(M.mark_svg(c, 1200, 760, bg=None, fill=0.9))
    M.chromium(jobs)
    import reference_print as RP
    A0 = RP.build()
    for key, *_ in VERSIONS:
        M.on_sticker(C[key], A0, os.path.join(M.OUT, f"{key}-photo.jpg"))
        print(key)


if __name__ == "__main__":
    main()
