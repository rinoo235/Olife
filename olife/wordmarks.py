#!/usr/bin/env python3
"""
OLife wordmark studies for the Sinai sticker (reference_print.py). Only the wordmark in the
top panel changes; everything else on the sticker stays as it is.

  kontur  the O is a set of topographic rings in gold, like the contour lines below it
  goccia  the O becomes a drop of oil, with a gold highlight
  wadi    a flowing gold seam (the band in miniature) runs through the letters
  stella  the i is dotted with the Sinai star and the f's tail runs on as a gold swash
  orbit   one wide gold O ring, with "Life" in italic crossing through it

Writes wordmarks/: <key>-photo.jpg, <key>-print.svg, and wordmarks-sheet.jpg
Run:  python3 wordmarks.py
"""
import math, os, copy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity
from fontTools.misc.transform import Transform
import reference_print as RP
from tree_word import glyph_geom, chaikin

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "wordmarks")
P = RP.P
GAR, GAR_I = RP.GAR, RP.GAR_I

CAP, BASE, X0, X1 = 51.5, 134.0, 144.0, 307.0       # the current wordmark (crop px)
LW = RP.LINE_W / RP.MM                              # gold line width in crop px


def d_of(g):
    return RP.path_d(g, 1) if g is not None and not g.is_empty else ""


def run(parts, x, base, sx=1.0):
    """parts: [(font, text, cap)] set one after another from x (crop px) -> list of (char, geom)."""
    ox, oy = P(x, base)
    out, pen = [], 0.0
    for font, text, cap in parts:
        size = font.em(cap)
        k = size / font.upem
        gl, w = font.layout(text, size)
        for (n, gx, gy, adv), ch in zip(gl, text):
            t = Transform().translate(ox, oy).scale(sx, 1).translate(pen + gx, -gy).scale(k, -k)
            out.append((ch, glyph_geom(font, n, t), (pen + gx) * sx + ox, adv * sx))
        pen += w
    return out, pen * sx


def width_of(parts):
    return sum(f.width(t, c) for f, t, c in parts)


def taper(pts, w0, w1, wmid=None):
    """Polygon along a polyline whose width runs w0 -> (wmid) -> w1."""
    pts = np.asarray(pts, float)
    n = len(pts)
    left, right = [], []
    for i in range(n):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        v = b - a; v /= (np.linalg.norm(v) or 1)
        nrm = np.array([-v[1], v[0]])
        t = i / (n - 1)
        w = (w0 + (w1 - w0) * t) if wmid is None else (
            w0 + (wmid - w0) * (t / 0.5) if t < 0.5 else wmid + (w1 - wmid) * ((t - 0.5) / 0.5))
        left.append(pts[i] + nrm * w / 2); right.append(pts[i] - nrm * w / 2)
    return Polygon(left + right[::-1]).buffer(0)


def wobble_ring(c, rx, ry, seed, amp=0.06, n=220):
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 2 * math.pi, 3)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = 1 + amp * (0.6 * math.sin(2 * a + ph[0]) + 0.3 * math.sin(3 * a + ph[1]) + 0.15 * math.sin(5 * a + ph[2]))
        pts.append((c[0] + rx * r * math.cos(a), c[1] + ry * r * math.sin(a)))
    return LineString(pts + [pts[0]])


def life_parts(cap=CAP):
    return [(GAR, "L", cap), (GAR_I, "ife", cap)]


# ------------------------------------------------------------------ the five studies
def kontur():
    """O as topographic rings, then 'Life' as now."""
    o_w = GAR.width("O", CAP)
    total = o_w + width_of(life_parts()) - 0.02 * GAR.em(CAP)
    sx = (X1 - X0) / total
    cx, cy = P(X0 + o_w * sx / 2, BASE - CAP / 2 - 0.5)
    gold = []
    rings = 5
    for i in range(rings):
        f = 1 - i / rings * 0.86
        # inner rings drift up-right, like a summit off centre
        c = (cx + (1 - f) * 4.0, cy - (1 - f) * 3.0)
        r = wobble_ring(c, o_w * sx / 2 * f, (CAP / 2 + 1.2) * f, seed=11 + i, amp=0.05 + 0.04 * (1 - f))
        gold.append(r.buffer(LW * (1.35 if i == 0 else 1.0) / 2))
    gold.append(Point(cx + 3.6, cy - 2.7).buffer(1.5))
    letters, w = run(life_parts(), X0 + o_w * sx + 3.0, BASE, sx)
    ink = unary_union([g for _, g, _, _ in letters])
    return ink, unary_union(gold)


def goccia():
    """O as a drop of oil (dark olive) with a gold highlight."""
    o_w = GAR.width("O", CAP)
    total = o_w + width_of(life_parts()) - 0.02 * GAR.em(CAP)
    sx = (X1 - X0) / total
    w = o_w * sx * 0.92
    h = CAP + 7
    cx = P(X0 + o_w * sx / 2, 0)[0]
    by = P(0, BASE + 1.2)[1]
    # drop: round belly, pointed top, the sides drawn in as gentle curves
    r = w / 2
    belly = (cx, by - r)
    apex = (cx, by - h)
    pts = []
    for i in range(241):
        t = i / 240                       # 0 = apex, going round the left side, back to the apex
        a = 2 * math.pi * t
        # polar about the belly centre with a radius that stretches toward the apex
        up = max(0.0, math.cos(a))        # 1 at the top
        rr = r * (1 + (h - 2 * r) / r * up ** 2.4)
        pts.append((belly[0] - math.sin(a) * r * (1 - 0.18 * up ** 1.5), belly[1] - math.cos(a) * rr))
    drop = Polygon(pts).buffer(0)
    cnt = affinity.scale(drop, 0.46, 0.5, origin=(cx, by - r * 0.95)).buffer(0)
    ink = drop.difference(cnt)
    hl = Point(0, 0).buffer(1, quad_segs=32)
    hl = affinity.scale(hl, r * 0.16, r * 0.42)
    hl = affinity.rotate(affinity.translate(hl, cx - r * 0.55, by - r * 1.25), 20)
    hl = hl.difference(affinity.translate(hl, 1.8, 0.6)).intersection(drop.buffer(-1.2)).difference(cnt.buffer(1.2))
    ink = ink.difference(hl.buffer(0.9))
    letters, _ = run(life_parts(), X0 + o_w * sx - 0.02 * GAR.em(CAP) * sx, BASE, sx)
    ink = unary_union([ink] + [g for _, g, _, _ in letters])
    return ink, hl


def full_word(cap=CAP, x0=X0, x1=X1, base=BASE):
    parts = [(GAR, "OL", cap), (GAR_I, "ife", cap)]
    total = width_of(parts) - 0.02 * GAR.em(cap)
    sx = (x1 - x0) / total
    a, _ = run(parts[:1], x0, base, sx)
    b, _ = run(parts[1:], x0 + (GAR.width("OL", cap) - 0.02 * GAR.em(cap)) * sx, base, sx)
    return a + b, sx


def wadi():
    """The word split by a flowing gap (the band in miniature) with a gold thread in it."""
    letters, sx = full_word()
    word = unary_union([g for _, g, _, _ in letters])
    x0, _ = P(X0 - 14, 0); x1, _ = P(X1 + 12, 0)
    ym = P(0, BASE - CAP * 0.47)[1]
    xs = np.linspace(x0, x1, 200)
    ys = ym + 7.0 * np.sin((xs - x0) / (x1 - x0) * 2 * math.pi * 1.0 + 0.4) - (xs - x0) * 0.04
    path = LineString(np.stack([xs, ys], 1))
    gap = path.buffer(2.2, cap_style=2)
    # kintsugi: the letters are cut by the flowing line and the cut is filled with gold
    ink = word.difference(gap.buffer(0.7))
    thread = word.intersection(gap)
    return ink, thread


def stella():
    """Sinai star for the i dot; the f's tail runs on as a gold swash under the word."""
    letters, sx = full_word()
    ink_parts = []
    star_at = None
    for ch, g, xl, adv in letters:
        if ch == "i":
            gs = sorted(getattr(g, "geoms", [g]), key=lambda p: p.bounds[1])
            dot = gs[0]
            star_at = dot.centroid
            g = unary_union(gs[1:])
        ink_parts.append(g)
        if ch == "f":
            f_geom = g
    ink = unary_union(ink_parts)
    # star (same drawing as the one above SINAI, EGYPT, a little larger)
    r = 9.0
    pts = []
    for i in range(16):
        a = math.pi / 8 * i - math.pi / 2
        rr = r if i % 4 == 0 else (r * 0.46 if i % 2 == 0 else r * 0.13)
        pts.append((star_at.x + rr * math.cos(a), star_at.y - 1.0 + rr * math.sin(a)))
    star = Polygon(pts)
    # swash from the f's descender, sweeping left under 'OL'
    fb = f_geom.bounds
    tail = (fb[0] + 2.0, fb[3] - 1.0)
    base_y = P(0, BASE)[1]
    ctrl = [tail, (tail[0] - 10, tail[1] + 3.5), (tail[0] - 40, base_y + 18), (P(X0 + 40, 0)[0], base_y + 15),
            (P(X0 + 4, 0)[0], base_y + 9.5), (P(X0 - 8, 0)[0], base_y + 5.5)]
    swash = taper(chaikin(ctrl, 5), 2.4, 0.25, wmid=1.7)
    swash = swash.difference(ink.buffer(1.2))
    return ink, unary_union([star, swash])


def orbit():
    """One wide gold ring for the O; 'Life' in italic crossing through it."""
    cap = CAP * 0.86
    parts = [(GAR_I, "Life", cap)]
    w = width_of(parts)
    R = CAP * 0.78
    cxp = X0 + R + 2
    cyp = BASE - CAP * 0.5
    ring = Point(P(cxp, cyp)).buffer(R).exterior.buffer(LW * 1.4 / 2)
    start = cxp + R * 0.08
    letters, _ = run(parts, start, BASE - 2, 1.0)
    ink = unary_union([g for _, g, _, _ in letters])
    ring = ring.difference(ink.buffer(2.0))
    # a small olive-gold dot on the ring, like a sun over the word
    dot = Point(P(cxp - R * math.cos(math.radians(50)), cyp - R * math.sin(math.radians(50)))).buffer(2.4)
    return ink, unary_union([ring, dot])


STUDIES = [
    ("kontur", "Kontur", "the O drawn as gold contour rings", kontur),
    ("goccia", "Goccia", "the O becomes a drop of oil", goccia),
    ("wadi", "Wadi", "a flowing gold seam runs through the letters", wadi),
    ("stella", "Stella", "Sinai star over the i, gold swash from the f", stella),
    ("orbit", "Orbit", "one gold ring as the O, italic Life through it", orbit),
]


def main(keys=None):
    os.makedirs(OUT, exist_ok=True)
    A0 = RP.build()
    shots = []
    for key, name, note, fn in STUDIES:
        if keys and key not in keys:
            continue
        ink, gold = fn()
        A = dict(A0)
        A["text"] = dict(A0["text"]); A["text"]["word"] = d_of(ink)
        A["word_gold"] = d_of(gold)
        open(os.path.join(OUT, f"{key}-print.svg"), "w").write(RP.svg(A, "print"))
        photo = os.path.join(OUT, f"{key}-photo.jpg")
        RP.photo(A, photo)
        shots.append((key, name, note, photo))
        print(key)
    if keys:
        return
    sheet(shots)


def sheet(shots):
    ims = [Image.open(p) for *_, p in shots]
    w, h = ims[0].size
    cw = 760
    ch = int(h * cw / w)
    zw = cw
    pad, lab = 40, 120
    W = pad + len(ims) * (cw + pad)
    zoom_h = int(zw * 0.55)
    H = pad + ch + pad // 2 + zoom_h + lab + pad
    S = Image.new("RGB", (W, H), (240, 236, 228))
    dr = ImageDraw.Draw(S)
    f1 = ImageFont.truetype(os.path.join(RP.HERE, "fonts", "EB_Garamond_normal_500.ttf"), 46)
    f2 = ImageFont.truetype(os.path.join(RP.HERE, "fonts", "inter-latin-400-normal.ttf"), 22)
    for i, ((key, name, note, _), im) in enumerate(zip(shots, ims)):
        x = pad + i * (cw + pad)
        S.paste(im.resize((cw, ch), Image.LANCZOS), (x, pad))
        # close-up of the wordmark panel
        zx0, zy0 = int(w * 0.30), int(h * 0.19)
        zx1 = int(w * 0.72); zy1 = zy0 + int((zx1 - zx0) * 0.55)
        S.paste(im.crop((zx0, zy0, zx1, zy1)).resize((zw, zoom_h), Image.LANCZOS), (x, pad + ch + pad // 2))
        ty = pad + ch + pad // 2 + zoom_h + 22
        dr.text((x, ty), f"{i + 1}  {name}", font=f1, fill=(43, 51, 38))
        dr.text((x, ty + 58), note, font=f2, fill=(90, 90, 80))
    S.save(os.path.join(OUT, "wordmarks-sheet.jpg"), quality=90)


if __name__ == "__main__":
    import sys
    main(sys.argv[1:] or None)
