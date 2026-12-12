#!/usr/bin/env python3
"""
OLife reference label -> print file + flat "photo".

The only source for this label is the user's render (reference-on-bottle/reference.webp,
left bottle), about 400 px wide. That is far too coarse to print, so the label is redrawn
as vectors that follow the image: the paper outline, the see-through band and every gold
contour line are traced from the pixels; the type is set in faces matched to it at the
measured positions. The part of the label that wraps round the bottle's left edge is
unfolded (it is seen at a steep angle in the render).

Writes reference-print/:
  olife-label-print.svg     production file, mm, layers: CUT, WHITE, PRINT, FOIL, INFO
  olife-label-print.pdf     the same artwork for proofing
  olife-label-photo.jpg     flat product photo of the printed sticker

Run:  python3 reference_print.py
"""
import math, os, sys
import numpy as np, cv2
from PIL import Image
from shapely.geometry import Polygon, LineString, MultiPolygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
from fontTools.misc.transform import Transform
import build as B
from build import Font
import reference_on_bottle as R

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reference-print")
DBG = os.environ.get("DBG")

# ------------------------------------------------------------------ unfolding
XC = 75.0          # crop x where the bottle's front face starts (the corner)
SIDE = 2.0         # how much the side part is foreshortened in the render
U = 4              # trace resolution (flat px per crop px)


def fx(x):
    """crop x -> flat x (crop px units, 0 at the corner)"""
    x = np.asarray(x, dtype=float)
    return np.where(x >= XC, x - XC, (x - XC) * SIDE)


def cx(f):
    f = np.asarray(f, dtype=float)
    return np.where(f >= 0, XC + f, XC + f / SIDE)


F0 = float(fx(28.0))                    # flat x of the canvas left edge
FW = float(fx(430.0)) - F0              # canvas width (flat px)
FH = 650.0


def unfold(img, interp=cv2.INTER_CUBIC):
    """Resample a crop-space image to flat space at U px per unit."""
    W, H = int(FW * U), int(FH * U)
    xs = cx(F0 + (np.arange(W) + 0.5) / U).astype(np.float32) - 0.5
    ys = ((np.arange(H) + 0.5) / U - 0.5).astype(np.float32)
    mx, my = np.meshgrid(xs, ys)
    return cv2.remap(img, mx, my, interp, borderMode=cv2.BORDER_REPLICATE)


def to_flat(x, y):
    """crop px -> flat px (unscaled)"""
    return float(fx(x)) - F0, float(y)


# ------------------------------------------------------------------ geometry
def contours(mask):
    """Polygons (with holes) from a binary mask in U-space -> flat px."""
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    polys = []
    if hier is None:
        return polys
    hier = hier[0]
    for i, c in enumerate(cs):
        if hier[i][3] != -1 or len(c) < 20:
            continue
        outer = c[:, 0, :] / U
        holes = []
        j = hier[i][2]
        while j != -1:
            if len(cs[j]) > 20:
                holes.append(cs[j][:, 0, :] / U)
            j = hier[j][0]
        p = Polygon(outer, holes).buffer(0)
        if p.area > 30:
            polys.append(p)
    return polys


def smooth_ring(coords, sigma=2.0, step=0.5):
    """Resample a closed ring evenly and smooth it with a circular gaussian."""
    ring = LineString(list(coords) + [coords[0]])
    n = max(16, int(ring.length / step))
    pts = np.array([ring.interpolate(i / n, normalized=True).coords[0] for i in range(n)])
    k = int(3 * sigma / step) + 1
    w = np.exp(-0.5 * (np.arange(-k, k + 1) * step / sigma) ** 2)
    w /= w.sum()
    out = np.stack([np.convolve(np.concatenate([pts[-k:, i], pts[:, i], pts[:k, i]]), w, "valid")
                    for i in range(2)], axis=1)
    return out


def smooth_poly(p, sigma=2.0):
    ext = smooth_ring(np.array(p.exterior.coords[:-1]), sigma)
    holes = [smooth_ring(np.array(h.coords[:-1]), sigma) for h in p.interiors]
    return Polygon(ext, holes).buffer(0)


def thin(img):
    """Zhang-Suen thinning of a 0/1 array."""
    im = np.pad(img.astype(np.uint8), 1)
    changed = True
    while changed:
        changed = False
        for step in range(2):
            P = [np.roll(np.roll(im, -dy, 0), -dx, 1) for dy, dx in
                 [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]]
            Bn = sum(P)
            seq = P + [P[0]]
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            p2, p4, p6, p8 = P[0], P[2], P[4], P[6]
            if step == 0:
                c = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                c = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rm = (im == 1) & (Bn >= 2) & (Bn <= 6) & (A == 1) & c
            if rm.any():
                im[rm] = 0
                changed = True
    return im[1:-1, 1:-1]


NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def trace(sk, min_len=12):
    """Skeleton -> polylines: per connected piece, peel off the longest path again and again."""
    from collections import deque
    sk = sk.astype(bool).copy()
    out = []
    n, lab = cv2.connectedComponents(sk.astype(np.uint8), connectivity=8)
    for c in range(1, n):
        comp = set(zip(*np.nonzero(lab == c)))
        while len(comp) >= min_len:
            def bfs(src):
                dist = {src: 0}; prev = {src: None}; q = deque([src]); last = src
                while q:
                    p = q.popleft(); last = p
                    y, x = p
                    for dy, dx in NB:
                        r = (y + dy, x + dx)
                        if r in comp and r not in dist:
                            dist[r] = dist[p] + 1; prev[r] = p; q.append(r)
                far = max(dist, key=dist.get)
                return far, prev, dist
            start = next(iter(comp))
            a_, _, _ = bfs(start)
            b_, prev, dist = bfs(a_)
            path = []
            p = b_
            while p is not None:
                path.append(p); p = prev[p]
            if len(path) < min_len:
                break
            out.append(path)
            # remove the path and everything within 2 px of it
            for y, x in path:
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        comp.discard((y + dy, x + dx))
            # keep the largest leftover piece only if it is still connected enough
            if comp:
                m = np.zeros(sk.shape, np.uint8)
                for y, x in comp: m[y, x] = 1
                k, l2 = cv2.connectedComponents(m, connectivity=8)
                sizes = np.bincount(l2.ravel())[1:]
                pieces = [set(zip(*np.nonzero(l2 == i + 1))) for i in range(k - 1) if sizes[i] >= min_len]
                if not pieces:
                    break
                comp = pieces[0]
                for extra in pieces[1:]:
                    out.extend(trace_piece(extra, min_len))
    return out


def trace_piece(comp, min_len):
    m = np.zeros((max(y for y, x in comp) + 3, max(x for y, x in comp) + 3), np.uint8)
    for y, x in comp: m[y, x] = 1
    return trace(m, min_len)


def smooth_line(pts, sigma=1.4, step=0.3):
    ln = LineString(pts)
    if ln.length < 1:
        return None
    n = max(4, int(ln.length / step))
    p = np.array([ln.interpolate(i / n, normalized=True).coords[0] for i in range(n + 1)])
    k = min(int(3 * sigma / step) + 1, len(p) - 1)
    w = np.exp(-0.5 * (np.arange(-k, k + 1) * step / (sigma)) ** 2)
    w /= w.sum()
    # odd reflection at the ends keeps the end points and their direction
    pad = np.vstack([2 * p[0] - p[k:0:-1], p, 2 * p[-1] - p[-2:-k - 2:-1]])
    out = np.stack([np.convolve(pad[:, i], w, "valid") for i in range(2)], axis=1)
    return LineString(out).simplify(0.04)


# text, star and arabic zones (crop px) kept out of the line trace
def text_zones():
    z = [box(120, 60, 325, 150), box(115, 330, 270, 402), box(165, 590, 330, 625), box(232, 555, 268, 596)]
    arab = LineString([(150, 572), (240, 520), (392, 405)]).buffer(26)
    z.append(arab)
    return unary_union(z)


def extract():
    rgba = np.asarray(R.label_rgba()).astype(np.float32)
    a, al = rgba[..., :3], rgba[..., 3]
    lum = a.mean(2)
    bg = cv2.medianBlur(a.astype(np.uint8), 11).astype(np.float32)
    d = bg.mean(2) - lum
    warm = a[..., 0] - a[..., 2]
    # ---- paper: the shaded part round the bottle's edge needs its own threshold
    sat = a.max(2) - a.min(2)
    side = ((cv2.GaussianBlur(lum, (0, 0), 1.5) > 124) & (sat < 60)).astype(np.uint8)
    side[:, :34] = 0
    side[:, 100:] = 0
    side = cv2.morphologyEx(side, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    side = cv2.morphologyEx(side, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(side, connectivity=4)
    keep = np.zeros_like(side)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 800:
            keep[lab == i] = 1
    al = np.maximum(al, cv2.GaussianBlur(keep.astype(np.float32) * 255, (0, 0), 1.0))
    al[:, :34] = 0
    A = unfold(cv2.GaussianBlur(al, (0, 0), 1.2))
    paper_mask = A > 127
    polys = [smooth_poly(p, 1.6) for p in contours(paper_mask)]
    # the side part is traced from a shadowed, foreshortened view: smooth it much harder
    rough = unary_union([smooth_poly(p, 10.0) for p in contours(paper_mask)])
    xs = float(fx(100.0)) - F0
    left = box(-50, -50, xs, FH + 50)
    right = box(xs, -50, FW + 50, FH + 50)
    mixed = unary_union([unary_union(polys).intersection(right), rough.intersection(left)]).buffer(0.6).buffer(-0.6)
    paper = unary_union([smooth_poly(p, 1.6) for p in getattr(mixed, "geoms", [mixed]) if p.area > 30])
    # ---- gold line strength
    zones = text_zones()
    zm = np.zeros(lum.shape, np.uint8)
    for g in getattr(zones, "geoms", [zones]):
        cv2.fillPoly(zm, [np.array(g.exterior.coords, np.int32)], 1)
    s = np.clip(d, 0, 60) * ((warm > 12) & (zm == 0) & (al > 250))
    # the side part is in shadow: its lines are weaker, boost them
    gain = np.where(np.arange(s.shape[1]) < XC + 4, 1.9, 1.0)[None, :]
    s = s * gain
    S = unfold(s.astype(np.float32))
    inner = cv2.erode(paper_mask.astype(np.uint8), np.ones((4 * U // 2 * 2 + 1,) * 2, np.uint8))
    S = S * inner
    S = cv2.GaussianBlur(S, (0, 0), 0.9 * U / 2)
    line_mask = (S > 7.0).astype(np.uint8)
    line_mask = cv2.morphologyEx(line_mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    sk = thin(line_mask)
    raw = trace(sk)
    lines = []
    for p in raw:
        arr = np.array([(x / U, y / U) for y, x in p], float)
        if len(arr) < 2:
            continue
        ln = LineString(arr)
        if ln.length < 3:
            continue
        lines.append(ln)
    return dict(paper=paper, lines=lines, A=A, S=S, line_mask=line_mask, sk=sk, rgba=rgba)


def link(lines, paper, gap=7.0, ang=50):
    """Join line pieces whose ends meet head to tail, drop stubs, run ends off the paper edge."""
    L = [np.array(l.coords) for l in lines]

    def end(a, first):
        p = a[0] if first else a[-1]
        q = a[min(6, len(a) - 1)] if first else a[max(-7, -len(a))]
        v = p - q
        n = np.linalg.norm(v)
        return p, (v / n if n else v)

    merged = True
    while merged:
        merged = False
        best = None
        for i in range(len(L)):
            for j in range(len(L)):
                if i == j:
                    continue
                for fi in (False, True):
                    for fj in (True, False):
                        p, v = end(L[i], fi)
                        q, w = end(L[j], fj)
                        dd = np.linalg.norm(q - p)
                        if dd > gap or dd < 1e-6:
                            if dd < 1e-6:
                                pass
                            else:
                                continue
                        c1 = np.dot(v, (q - p) / dd) if dd > 1e-6 else 1
                        c2 = -np.dot(v, w)
                        if c1 < math.cos(math.radians(ang)) or c2 < math.cos(math.radians(ang)):
                            continue
                        score = dd * (2 - c1 - c2 + 0.2)
                        if best is None or score < best[0]:
                            best = (score, i, j, fi, fj)
        if best:
            _, i, j, fi, fj = best
            a = L[i][::-1] if fi else L[i]
            b = L[j] if fj else L[j][::-1]
            L[i] = np.vstack([a, b])
            del L[j]
            merged = True
    out = []
    edge = paper.boundary
    for a in L:
        ln = LineString(a)
        if ln.length < 14:
            continue
        # extend ends that stop near the paper edge so they run cleanly off it
        sm = smooth_line(a)
        if sm is None:
            continue
        a = np.array(sm.coords)
        for first in (True, False):
            p, v = end(a, first)
            ray = LineString([p, p + v * 16])
            hit = ray.intersection(edge)
            if edge.distance(Point(p)) < 3 or not hit.is_empty:
                ext = p + v * 18
                a = np.vstack([ext, a]) if first else np.vstack([a, ext])
        out.append(LineString(a))
    return out


def debug(ex, lines, name):
    A = ex["A"]
    H, W = A.shape
    img = np.full((H, W, 3), 255, np.uint8)
    img[A > 127] = (220, 232, 236)
    for g in getattr(ex["paper"], "geoms", [ex["paper"]]):
        for r in [g.exterior] + list(g.interiors):
            cv2.polylines(img, [np.int32(np.array(r.coords) * U)], True, (255, 0, 255), 1)
    for i, l in enumerate(lines):
        col = tuple(int(c) for c in np.random.default_rng(i).integers(0, 200, 3))
        cv2.polylines(img, [np.int32(np.array(l.coords) * U)], False, col, 2)
    cv2.imwrite(name, img)


# ------------------------------------------------------------------ artwork
MM = 0.1886                       # mm per crop px on the front face (same scale as the bottle photo)
BLEED = 1.5                       # mm, cream runs past the cut where the cut follows the paper
LINE_W = 0.24                     # mm, gold contour lines
COL = dict(paper="#eee8da", ink="#2f3428", word="#2b3326", gold="#b6955f", clear="none")
CMYK = dict(paper="C4 M6 Y14 K0 on opaque white", ink="C65 M50 Y75 K60", word="C70 M50 Y80 K65",
            gold="Antique gold foil, satin (flat reference #b6955f)")

GAR = Font("EB_Garamond_normal_500.ttf")
GAR_I = Font("EB_Garamond_italic_500.ttf")
INTER5 = Font("inter-latin-500-normal.ttf")
INTER4 = Font("inter-latin-400-normal.ttf")
PLEX = Font("IBM_Plex_Sans_Arabic_normal_500.ttf")


def P(x, y):
    """crop px (front face) -> flat px"""
    return float(x) - XC - F0, float(y)


def fit_text(font, text, cap_px, x, base, width=None):
    """Outlined text in flat px: cap height, left x and baseline in crop px; tracked to width."""
    fxp, fy = P(x, base)
    if width:                                  # natural spacing, size set by the measured width
        cap_px = cap_px * width / font.width(text, cap_px)
    return font.text(text, cap_px, fxp, fy)[0]


def wordmark():
    """'OL' roman + 'ife' italic, fitted to the traced wordmark box."""
    cap, base, x0, x1 = 51.5, 134.0, 144.0, 307.0
    s1 = GAR.em(cap)
    gl1, w1 = GAR.layout("OL", s1)
    s2 = s1
    gl2, w2 = GAR_I.layout("ife", s2)
    kern = -0.02 * s1
    total = w1 + kern + w2
    # the reference is set a touch tighter/wider than the font: scale x to the box
    sx = (x1 - x0) / total
    ox, oy = P(x0, base)
    out = []
    for font, gl, start, size in ((GAR, gl1, 0.0, s1), (GAR_I, gl2, w1 + kern, s2)):
        k = size / font.upem
        for n, gx, gy, _ in gl:
            t = Transform().translate(ox, oy).scale(sx, 1).translate(start + gx, -gy).scale(k, -k)
            out.append(font.glyph(n, t))
    return " ".join(d for d in out if d)


def arabic():
    """The Arabic line on the curve it follows in the reference."""
    c = [-8.93452042e-04, -1.22059377e-01, 5.98960840e+02]
    xs = np.linspace(120, 420, 400)
    ys = np.polyval(c, xs)
    # centre line -> baseline: shift toward the descender side
    sl = np.polyval(np.polyder(c), xs)
    nx, ny = -sl / np.sqrt(1 + sl ** 2), 1 / np.sqrt(1 + sl ** 2)
    off = ARAB_OFF
    pts = [P(x + off * a, y + off * b) for x, y, a, b in zip(xs, ys, nx, ny)]
    path = LineString(pts)
    # text extent along the curve
    a0 = path.project(Point(P(156 + off * nx[0], np.polyval(c, 156))))
    a1 = path.project(Point(P(379, np.polyval(c, 379))))
    text = "من أرض مباركة لحياة مباركة"
    size = PLEX.em(10)
    gl, w = PLEX.layout(text, size)
    size *= (a1 - a0) * ARAB_FILL / w * ARAB_SCALE
    gl, w = PLEX.layout(text, size)
    # the reference line is set with wider word spaces: open the spaces (never the letters)
    sp = [i for i, g in enumerate(gl) if g[0] in ("space", "uni0020")]
    extra = ((a1 - a0) * ARAB_FILL - w) / max(1, len(sp))
    shift, out_gl = 0.0, []
    for i, (n, gx, gy, adv) in enumerate(gl):
        out_gl.append((n, gx + shift, gy, adv))
        if i in sp:
            shift += extra
    gl, w = out_gl, w + shift
    start = (a0 + a1) / 2 - w / 2
    k = size / PLEX.upem
    out = []
    for n, gx, gy, adv in gl:
        m = start + gx + adv / 2
        p = path.interpolate(m); q = path.interpolate(m + 0.3)
        ang = math.atan2(q.y - p.y, q.x - p.x)
        t = Transform().translate(p.x, p.y).rotate(ang).translate(-adv / 2, -gy).scale(k, -k)
        out.append(PLEX.glyph(n, t))
    return " ".join(d for d in out if d)


ARAB_OFF = 4.0       # crop px from the fitted centre line to the baseline
ARAB_FILL = 0.97    # share of the traced extent the set line spans
ARAB_SCALE = 0.88    # letter size relative to a line that fills the extent with no extra word space


def star():
    cx_, cy_ = P(248.5, 576.5)
    r = 12.8
    pts = []
    for i in range(16):
        ang = math.pi / 8 * i - math.pi / 2
        if i % 4 == 0:
            rr = r                      # the four long points
        elif i % 2 == 0:
            rr = r * 0.48               # the four short diagonal points
        else:
            rr = r * 0.14
        pts.append((cx_ + rr * math.cos(ang), cy_ + rr * math.sin(ang)))
    return Polygon(pts)


def path_d(g, sc):
    gs = getattr(g, "geoms", [g])
    out = []
    for p in gs:
        for r in [p.exterior] + list(p.interiors):
            c = np.array(r.coords) * sc
            out.append("M" + " L".join("%.3f %.3f" % tuple(v) for v in c[:-1]) + " Z")
    return " ".join(out)


def line_d(ls, sc):
    out = []
    for l in getattr(ls, "geoms", [ls]):
        c = np.array(l.coords) * sc
        out.append("M" + " L".join("%.3f %.3f" % tuple(v) for v in c))
    return " ".join(out)


def film_outline(paper):
    """Clear film = both paper pieces + the band between them, bridged at its two open ends."""
    pieces = sorted(getattr(paper, "geoms", [paper]), key=lambda g: -g.area)
    closed = paper.buffer(34, quad_segs=32).buffer(-34, quad_segs=32)
    extra = closed.difference(paper.buffer(0.01))
    keep = [g for g in getattr(extra, "geoms", [extra])
            if len(pieces) < 2 or (g.distance(pieces[0]) < 0.5 and g.distance(pieces[1]) < 0.5)]
    film = unary_union([paper] + keep).buffer(0.3).buffer(-0.3)
    film = Polygon(max(getattr(film, "geoms", [film]), key=lambda g: g.area).exterior)
    return smooth_poly(film, 1.0)


def build():
    ex = extract()
    paper = ex["paper"]
    lines = link(ex["lines"], paper)
    film = film_outline(paper)
    band = film.difference(paper.buffer(0.5))
    band = max(getattr(band, "geoms", [band]), key=lambda g: g.area).buffer(0.5).intersection(film).difference(paper)
    sc = MM
    # move to a mm frame with the bleed margin
    minx, miny, maxx, maxy = film.bounds
    m = BLEED + 2.0
    def T(g):
        return affinity.translate(affinity.scale(g, sc, sc, origin=(0, 0)), -minx * sc + m, -miny * sc + m)
    W_, H_ = (maxx - minx) * sc + 2 * m, (maxy - miny) * sc + 2 * m
    paper_m, film_m, band_m = T(paper), T(film), T(band)
    cream = unary_union([paper_m, film_m.buffer(BLEED, join_style=2).difference(film_m).intersection(paper_m.buffer(BLEED + 0.01)).difference(band_m.buffer(BLEED + 0.2))]).difference(band_m)
    cream = cream.buffer(0.05).buffer(-0.05)
    cream = unary_union([p for p in getattr(cream, 'geoms', [cream]) if p.area > 1.0])
    cream = unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 0.5])
                         for p in getattr(cream, "geoms", [cream])])
    lines_m = unary_union([T(l) for l in lines]).intersection(cream.buffer(-LINE_W / 2 * 0))
    tx = Transform().translate(-minx * sc + m, -miny * sc + m).scale(sc)

    def tpath(d):
        # re-emit an SVG path given in flat px into mm via a group transform
        return d

    text = dict(
        word=wordmark(),
        extra=fit_text(INTER5, "EXTRA VIRGIN", 13.6, 125.3, 350.4, width=249 - 125.3),
        olive=fit_text(INTER5, "OLIVE OIL", 13.6, 124.6, 372.4, width=212 - 124.6),
        acid=fit_text(INTER4, "ACIDITY", 10.9, 124.6, 394.9, width=175 - 124.6),
        acidv=fit_text(INTER4, "< 0.8%", 7.4, 181.0, 395.0),
        sinai=fit_text(INTER4, "SINAI, EGYPT", 11.4, 178.4, 615.3, width=260 - 178.4),
        vol=fit_text(INTER4, "1 L", 7.4, 282.0, 615.6),
    )
    dot = Point(P(269.6, 608.6)).buffer(1.55, quad_segs=16)
    arab = arabic()
    st = star()
    return dict(paper=paper_m, film=film_m, band=band_m, cream=cream, lines=lines_m, text=text,
                dot=T(dot), arab=arab, star=T(st), W=W_, H=H_, tx=tx, ex=ex, raw_lines=lines, film_px_min=(minx, miny))


def svg(A, mode):
    """mode: 'print' (layered production file) or 'display' (what the printed sticker looks like)."""
    t = A["tx"]
    g = "matrix(%g 0 0 %g %g %g)" % (t.xx, t.yy, t.dx, t.dy)
    ink_d = " ".join(A["text"][k] for k in ("extra", "olive", "acid", "acidv", "sinai", "vol"))
    lw = LINE_W
    W_, H_ = A["W"], A["H"]
    if mode == "display":
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W_:.2f}mm" height="{H_:.2f}mm" viewBox="0 0 {W_:.3f} {H_:.3f}">
<defs><clipPath id="pp"><path d="{path_d(A['paper'], 1)}"/></clipPath></defs>
<path d="{path_d(A['paper'], 1)}" fill="{COL['paper']}"/>
<g clip-path="url(#pp)"><path d="{line_d(A['lines'], 1)}" fill="none" stroke="{COL['gold']}" stroke-width="{lw}" stroke-linecap="round"/></g>
<g transform="{g}"><path d="{A['text']['word']}" fill="{COL['word']}"/><path d="{ink_d}" fill="{COL['ink']}"/>
<path d="{A['arab']}" fill="{COL['gold']}"/><path d="{A.get('word_gold', '')}" fill="{COL['gold']}"/></g>
<path d="{path_d(A['dot'], 1)}" fill="{COL['ink']}"/><path d="{path_d(A['star'], 1)}" fill="{COL['gold']}"/>
</svg>"""
    info = (f"OLife · Sinai label · flat size {A['film'].bounds[2]-A['film'].bounds[0]:.1f} x "
            f"{A['film'].bounds[3]-A['film'].bounds[1]:.1f} mm · clear gloss BOPP, permanent adhesive · "
            f"WHITE = opaque white underlay (spot 'White') · PRINT = CMYK cream {CMYK['paper']}, type {CMYK['ink']} · "
            f"FOIL = {CMYK['gold']} · CutContour = die line (spot, 100% magenta, do not print) · "
            f"band inside the cut stays clear (no white, no ink) · bleed {BLEED} mm where the cut follows the cream")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{W_:.2f}mm" height="{H_:.2f}mm" viewBox="0 0 {W_:.3f} {H_:.3f}">
<title>OLife Sinai label - production artwork</title>
<desc>{info}</desc>
<g id="WHITE" inkscape:groupmode="layer" inkscape:label="WHITE (opaque white underlay)" style="display:none">
  <path d="{path_d(A['cream'], 1)}" fill="#ffffff"/>
</g>
<g id="PRINT_CMYK" inkscape:groupmode="layer" inkscape:label="PRINT (CMYK)">
  <path d="{path_d(A['cream'], 1)}" fill="{COL['paper']}"/>
  <g transform="{g}"><path d="{A['text']['word']}" fill="{COL['word']}"/><path d="{ink_d}" fill="{COL['ink']}"/></g>
  <path d="{path_d(A['dot'], 1)}" fill="{COL['ink']}"/>
</g>
<g id="FOIL_GOLD" inkscape:groupmode="layer" inkscape:label="FOIL antique gold">
  <path d="{line_d(A['lines'], 1)}" fill="none" stroke="{COL['gold']}" stroke-width="{lw}" stroke-linecap="round"/>
  <g transform="{g}"><path d="{A['arab']}" fill="{COL['gold']}"/><path d="{A.get('word_gold', '')}" fill="{COL['gold']}"/></g>
  <path d="{path_d(A['star'], 1)}" fill="{COL['gold']}"/>
</g>
<g id="CUTCONTOUR" inkscape:groupmode="layer" inkscape:label="CutContour (die line)">
  <path d="{path_d(A['film'], 1)}" fill="none" stroke="#ec008c" stroke-width="0.25"/>
</g>
</svg>"""


def layer_svg(A, which):
    """Single layers for the photo: paper (cream + ink), gold (foil mask), film (whole sticker)."""
    t = A["tx"]
    g = "matrix(%g 0 0 %g %g %g)" % (t.xx, t.yy, t.dx, t.dy)
    W_, H_ = A["W"], A["H"]
    ink_d = " ".join(A["text"][k] for k in ("extra", "olive", "acid", "acidv", "sinai", "vol"))
    if which == "paper":
        body = (f'<path d="{path_d(A["paper"], 1)}" fill="{COL["paper"]}"/>'
                f'<g transform="{g}"><path d="{A["text"]["word"]}" fill="{COL["word"]}"/><path d="{ink_d}" fill="{COL["ink"]}"/></g>'
                f'<path d="{path_d(A["dot"], 1)}" fill="{COL["ink"]}"/>')
    elif which == "gold":
        body = (f'<defs><clipPath id="pp"><path d="{path_d(A["paper"], 1)}"/></clipPath></defs>'
                f'<g clip-path="url(#pp)"><path d="{line_d(A["lines"], 1)}" fill="none" stroke="#fff" stroke-width="{LINE_W}" stroke-linecap="round"/></g>'
                f'<g transform="{g}"><path d="{A["arab"]}" fill="#fff"/><path d="{A.get("word_gold", "")}" fill="#fff"/></g><path d="{path_d(A["star"], 1)}" fill="#fff"/>')
    else:
        body = f'<path d="{path_d(A["film"], 1)}" fill="#fff"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_:.3f}mm" height="{H_:.3f}mm" '
            f'viewBox="0 0 {W_:.3f} {H_:.3f}">{body}</svg>')


def render_pngs(jobs, ppm):
    """jobs: {name: svg text} -> {name: RGBA array} at ppm px/mm, via headless Chromium."""
    import subprocess, tempfile, json
    tmp = tempfile.mkdtemp()
    items = []
    for name, s in jobs.items():
        p = os.path.join(tmp, name + ".svg")
        open(p, "w").write(s)
        items.append(dict(svg=p, png=os.path.join(tmp, name + ".png")))
    W = round(A_CACHE["W"] * ppm)
    H = round(A_CACHE["H"] * ppm)
    js = os.path.join(tmp, "r.js")
    open(js, "w").write("""const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const items=%s;
for(const it of items){const p=await b.newPage({viewport:{width:%d,height:%d},deviceScaleFactor:1});
require('fs').writeFileSync(it.png+'.html',`<html><body style="margin:0;background:transparent"><img src="file://${it.svg}" style="width:%dpx;height:%dpx;display:block"></body></html>`);await p.goto('file://'+it.png+'.html');
await p.waitForTimeout(200);await p.screenshot({path:it.png,omitBackground:true,clip:{x:0,y:0,width:%d,height:%d}});}
await b.close();})();""" % (json.dumps(items), W, H, W, H, W, H))
    subprocess.run(["node", js], check=True)
    return {n: np.asarray(Image.open(os.path.join(tmp, n + ".png")).convert("RGBA")).astype(np.float32) / 255
            for n in jobs}


def write_pdf(svg_path, pdf_path, W_, H_):
    import subprocess, tempfile
    js = os.path.join(tempfile.mkdtemp(), "pdf.js")
    open(js, "w").write("""const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
const h='%s.html';require('fs').writeFileSync(h,`<html><head><style>@page{size:%.3fmm %.3fmm;margin:0}html,body{margin:0}</style></head><body><img src="file://%s" style="width:%.3fmm;height:%.3fmm;display:block"></body></html>`);await p.goto('file://'+h);
await p.waitForTimeout(300);await p.pdf({path:'%s',width:'%.3fmm',height:'%.3fmm',printBackground:true,pageRanges:'1'});
await b.close();})();""" % (pdf_path, W_, H_, svg_path, W_, H_, pdf_path, W_, H_))
    subprocess.run(["node", js], check=True)


A_CACHE = {}


def photo(A, path, ppm=22):
    """Flat product photo: the printed clear sticker lying on warm stone, soft daylight from the top left."""
    A_CACHE.update(A)
    L = render_pngs({k: layer_svg(A, k) for k in ("paper", "gold", "film")}, ppm)
    paper, gold, film = L["paper"], L["gold"][..., 3], L["film"][..., 3]
    h, w = film.shape
    rng = np.random.default_rng(7)

    # sticker texture: felt paper grain and a satin foil with a diagonal sheen
    grain = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 0.8)
    grain2 = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 3.0)
    rgb = paper[..., :3] * (1 + 0.018 * grain[..., None] + 0.02 * grain2[..., None])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (xx / w * 0.8 + yy / h * 0.6)
    sheen = 0.5 + 0.5 * np.sin(t * 7.0 + 0.6)
    dark = np.array([0.53, 0.40, 0.22]); light = np.array([0.95, 0.84, 0.58])
    foil = dark + (light - dark) * (0.35 + 0.65 * sheen[..., None] ** 1.6)
    foil = foil * (1 + 0.04 * grain[..., None])
    rgb = rgb * (1 - gold[..., None]) + foil * gold[..., None]
    pa = paper[..., 3]

    # canvas
    pad = int(26 * ppm)
    H2, W2 = h + 2 * pad, w + 2 * pad
    Y, X = np.mgrid[0:H2, 0:W2].astype(np.float32)
    base = np.array([0.30, 0.30, 0.235])
    low = cv2.resize(rng.normal(0, 1, (H2 // 90 + 2, W2 // 90 + 2)).astype(np.float32), (W2, H2), interpolation=cv2.INTER_CUBIC)
    mid = cv2.GaussianBlur(rng.normal(0, 1, (H2, W2)).astype(np.float32), (0, 0), 6)
    fine = cv2.GaussianBlur(rng.normal(0, 1, (H2, W2)).astype(np.float32), (0, 0), 0.9)
    light_grad = 1.06 - 0.16 * ((X / W2) * 0.6 + (Y / H2) * 0.8)
    bg = base[None, None, :] * (light_grad * (1 + 0.03 * low + 0.02 * mid + 0.035 * fine))[..., None]
    bg = bg * np.array([1.0, 0.995, 0.985])

    # place the sticker with a slight turn
    ang = -3.5
    M = cv2.getRotationMatrix2D((W2 / 2, H2 / 2), ang, 1.0)

    def place(img, interp=cv2.INTER_LINEAR):
        canvas = np.zeros((H2, W2) + img.shape[2:], np.float32)
        canvas[pad:pad + h, pad:pad + w] = img
        return cv2.warpAffine(canvas, M, (W2, H2), flags=interp)

    F = place(film); Pa = place(pa); RGB = place(rgb * pa[..., None])
    RGB = RGB / np.maximum(Pa, 1e-4)[..., None]
    # shadow under the whole sticker (thin film, lies flat)
    sh = cv2.GaussianBlur(Pa, (0, 0), 0.9 * ppm)
    sh = np.roll(np.roll(sh, int(0.5 * ppm), 0), int(0.25 * ppm), 1)
    sh2 = cv2.GaussianBlur(Pa, (0, 0), 0.25 * ppm)
    out = bg * (1 - 0.35 * sh[..., None] - 0.15 * sh2[..., None])
    # clear film: a faint gloss and a slightly cooler cast where there is no paper
    film_only = np.clip(F - Pa, 0, 1)[..., None]
    gloss = np.clip(0.5 + 0.5 * np.sin((X / W2 * 1.2 - Y / H2 * 0.9) * 5.0), 0, 1)[..., None] ** 3
    out = out * (1 - film_only * 0.04) + film_only * (0.10 * gloss + 0.03)
    # paper on top: the shared light falls on it too, and a hairline edge highlight
    lit = (light_grad[..., None] * 0.97 + 0.03)
    out = out * (1 - Pa[..., None]) + RGB * lit * Pa[..., None]
    edge = np.clip(F - cv2.erode(F, np.ones((3, 3), np.uint8)), 0, 1)[..., None]
    out = out + edge * 0.10
    # gentle vignette and tone
    v = 1 - 0.10 * (((X / W2 - 0.5) ** 2 + (Y / H2 - 0.5) ** 2) * 2.2)
    out = np.clip(out * v[..., None], 0, 1) ** 0.98
    Image.fromarray((out * 255).astype(np.uint8)).save(path, quality=93)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    A = build()
    for mode, fn in (("print", "olife-label-print.svg"), ("display", "olife-label-display.svg")):
        open(os.path.join(OUT, fn), "w").write(svg(A, mode))
    write_pdf(os.path.join(OUT, "olife-label-print.svg"), os.path.join(OUT, "olife-label-print.pdf"), A["W"], A["H"])
    photo(A, os.path.join(OUT, "olife-label-photo.jpg"))
    print("size %.1f x %.1f mm" % (A["film"].bounds[2] - A["film"].bounds[0], A["film"].bounds[3] - A["film"].bounds[1]))
