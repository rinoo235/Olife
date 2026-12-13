"""Trace the label silhouette and gold topographic contours from the reference.

Writes tools/traced.json, consumed by build.py. Run once; output is committed.
"""
import json, os, sys
import cv2, numpy as np
from skimage.morphology import skeletonize

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, '..', 'reference', 'reference.png')

im = cv2.imread(REF)
H, W = im.shape[:2]
gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)

# ---- label silhouette (cream vs olive background)
m = (gray > 140).astype(np.uint8) * 255
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
cs = sorted([c for c in cs if cv2.contourArea(c) > 5000], key=lambda c: cv2.boundingRect(c)[0])
shapes = [c[:, 0, :].tolist() for c in cs]
mask = np.zeros_like(m)
cv2.drawContours(mask, cs, -1, 255, -1)

# ---- gold contour lines: warmer than the local paper colour
a = im.astype(int)
warm = a[..., 2] - a[..., 0]
bg = cv2.medianBlur(warm.clip(0, 255).astype(np.uint8), 21).astype(int)
inside = cv2.erode(mask, np.ones((7, 7), np.uint8)) > 0
gm = ((warm - bg) > 14) & inside
ex = np.zeros((H, W), np.uint8)               # logo, tagline and star are drawn separately
ex[:430, 470:720] = 1
cv2.fillPoly(ex, [np.array([[430, 1080], [440, 1020], [830, 840], [860, 880], [470, 1080]])], 1)
ex[1090:1160, 560:640] = 1
ex[920:990, 660:770] = 1
gm &= ex == 0
gm = cv2.morphologyEx(gm.astype(np.uint8), cv2.MORPH_CLOSE,
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
sk = skeletonize(gm)
pts = set(zip(*np.nonzero(sk)))

def nb(p):
    y, x = p
    return [(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
            if (dy or dx) and (y + dy, x + dx) in pts]

used = set()
def walk(s):
    path, cur = [s], s
    used.add(s)
    while True:
        n = [q for q in nb(cur) if q not in used]
        if not n:
            return path
        n.sort(key=lambda q: abs(q[0] - cur[0]) + abs(q[1] - cur[1]))
        cur = n[0]
        used.add(cur)
        path.append(cur)

paths = []
for e in sorted(p for p in pts if len(nb(p)) == 1):
    if e not in used:
        paths.append(walk(e))
for p in sorted(pts):
    if p not in used:
        paths.append(walk(p))
lines = [[[int(x), int(y)] for y, x in p] for p in paths if len(p) > 25]

# distance of every pixel to the label edge, so build.py can extend lines that reach the edge
dist = cv2.distanceTransform((mask > 0).astype(np.uint8), cv2.DIST_L2, 5)
ends = [[float(dist[l[0][1], l[0][0]]), float(dist[l[-1][1], l[-1][0]])] for l in lines]

json.dump({'size': [W, H], 'shapes': shapes, 'lines': lines, 'line_end_edge_dist': ends},
          open(os.path.join(HERE, 'traced.json'), 'w'))
print(f'{len(shapes)} shapes, {len(lines)} lines')
