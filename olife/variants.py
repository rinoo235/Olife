#!/usr/bin/env python3
"""
OLIFE — Foglia evolutions. Three variations on concept I (the window-O leaf):

  Ramo     — a one-piece olive sprig: window-O leaf, two side leaves, and an olive whose flesh is oil.
  Vetrata  — a dark stele whose crown is a leaf of stained glass: the whole leaf is a window,
             split into cells by die-cut vein bridges; OLIFE (with a window O) on the base.
  Sospesa  — an olive twig wraps the neck; a long stem lets the window-O leaf hang over the shoulder.

Re-uses the type, rendering and print pipeline of build.py. Output goes to olife/variants/.
Run:  python3 variants.py
"""
import math, os
import build as B
from build import (Label, geom_d, ellipse, soften, width_at, CORM, CORM_I, MAN6, ITAL, BOD_I,
                   Polygon, Point, LineString, box, unary_union, affinity, Transform, fmt, PAL)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "variants")
B.HERE = OUT     # redirect build.py writers


# ------------------------------------------------------------------ leaf toolkit
class Leaf:
    """Leaf in a local frame: u = distance from the tip (0) to the base (L)."""
    def __init__(self, base, ang, L, W, bend=1.2, asym=0.08, peak=0.45, N=600):
        self.base, self.L, self.W = base, L, W
        self.d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))   # base → tip
        self.n = (-self.d[1], self.d[0])
        self.ang, self.bend = ang, bend
        p = math.log(0.5) / math.log(peak)
        self.p, self.q = p, 1 / p
        right, left = [], []
        for i in range(N + 1):
            u = L * i / N
            a = asym * math.sin(math.pi * u / L)
            cx, cy = self.axis(u)
            h = self.hw(u)
            right.append((cx + self.n[0] * h * (1 - a), cy + self.n[1] * h * (1 - a)))
            left.append((cx - self.n[0] * h * (1 + a), cy - self.n[1] * h * (1 + a)))
        self.poly = Polygon(right + left[::-1]).buffer(0)

    def axis(self, u):
        s = self.L - u
        off = self.bend * math.sin(2 * math.pi * u / self.L)
        return (self.base[0] + s * self.d[0] + off * self.n[0], self.base[1] + s * self.d[1] + off * self.n[1])

    def hw(self, u):
        t = max(0.0, min(1.0, u / self.L))
        return (math.sin(math.pi * t ** self.p)) ** self.q * self.W / 2

    def rib(self, u0, u1, w0, w1, n=160):
        r, l = [], []
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            w = w0 + (w1 - w0) * i / n
            x, y = self.axis(u)
            r.append((x + self.n[0] * w, y + self.n[1] * w))
            l.append((x - self.n[0] * w, y - self.n[1] * w))
        return Polygon(r + l[::-1]).buffer(0)

    def veins(self, step=7.0, reach=0.82, rise=8.0, w=0.09, u_from=6, u_to=None, lines=False):
        u_to = u_to or self.L - 6
        out = []
        for side in (-1, 1):
            u0 = u_from + (step / 2 if side > 0 else 0)
            while u0 < u_to:
                pts = []
                for i in range(41):
                    k = i / 40
                    u = u0 - rise * k ** 1.4
                    x, y = self.axis(u)
                    h = self.hw(u) * reach * k
                    pts.append((x + side * self.n[0] * h, y + side * self.n[1] * h))
                out.append(LineString(pts) if lines else LineString(pts).buffer(w, cap_style=1))
                u0 += step
        return out if lines else unary_union(out)


def stem(pts, w0, w1, n=160):
    """A tapered stem along a cubic Bézier."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts
    P = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        P.append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
    r, l = [], []
    for i, (x, y) in enumerate(P):
        j0, j1 = max(0, i - 1), min(n, i + 1)
        tx, ty = P[j1][0] - P[j0][0], P[j1][1] - P[j0][1]
        m = math.hypot(tx, ty) or 1
        nx, ny = -ty / m, tx / m
        w = (w0 + (w1 - w0) * i / n) / 2
        r.append((x + nx * w, y + ny * w))
        l.append((x - nx * w, y - ny * w))
    return Polygon(r + l[::-1]).buffer(0), P


def window_o(cx, cy, ry, rot=-14):
    """The OLIFE window-O: outer ring (foil) and counter (die-cut window)."""
    outer = ellipse(cx, cy, ry * 0.82, ry)
    counter = ellipse(cx, cy, ry * 0.45, ry * 0.915, rot=rot)
    return outer, counter


def axis_text(font, text, cap, cx, cy, ang, track):
    """Text centred on (cx,cy), running along angle ang, kept readable."""
    r = ang
    while r > 90:
        r -= 180
    while r <= -90:
        r += 180
    rad = math.radians(r)
    down = (-math.sin(rad), math.cos(rad))
    return font.text(text, cap, cx + down[0] * cap / 2, cy + down[1] * cap / 2, track, "middle", rot=r)[0]


def fit_cap(font, text, cap, track, maxw):
    while font.width(text, cap, track) > maxw and cap > 1.2:
        cap -= 0.05
    return cap


# ================================================================== A · RAMO
def ramo():
    main = Leaf((0, 108), -90, 108, 41, bend=1.4, asym=0.08, peak=0.45)
    STEM = [(0, 104), (0.8, 118), (-1.2, 134), (-6.0, 147)]
    sp, P = stem(STEM, 2.0, 1.4)
    left = Leaf(P[40], 160, 31, 13.5, bend=0.8, asym=0.10)
    right = Leaf(P[92], 22, 29, 12.5, bend=-0.8, asym=0.10)
    # the olive: a fruit whose flesh is a window onto the oil
    fruit_c = (-8.0, 153.6)
    fruit = ellipse(*fruit_c, 5.6, 7.4, rot=18)
    fruit_win = ellipse(*fruit_c, 3.7, 5.5, rot=18)
    oy = 42.0
    ox, _ = main.axis(oy)
    O_outer, O_counter = window_o(ox, oy, 17.0)

    leaves = [soften(l.poly, convex=0.8, concave=0) for l in (main, left, right)]
    shape = unary_union(leaves + [sp, fruit])
    shape = soften(shape, convex=0, concave=1.4)
    shape = shape.difference(O_counter).difference(fruit_win)
    lab = Label("ramo", "Foglia · Ramo", "olive_black", shape)
    lab.holes = [O_counter, fruit_win]

    lab.add("foil_gold", O_outer.difference(O_counter.buffer(-0.5)))
    lab.add("foil_gold", fruit.difference(fruit_win.buffer(-0.5)))
    lab.add("foil_gold", Point(fruit_c[0] + 1.2, fruit_c[1] - 7.6).buffer(0.55))
    # LIFE
    yb = 76.0
    lx0, lx1 = width_at(main.poly, yb - 8.8)
    cap = 8.8
    tr = min(0.17, CORM.track_to("LIFE", cap, (lx1 - lx0) * 0.78))
    lab.add("foil_gold", CORM.text("LIFE", cap, main.axis(yb - 4.4)[0], yb, tr, "middle")[0])
    for txt, y in (("cold extracted", 85.2), (B.VOLUME, 89.0)):
        lab.add("ink", CORM_I.text(txt, 2.0, main.axis(y)[0], y, 0.03, "middle")[0])
    # side leaves carry the descriptor along their axis
    for lf, txt in ((left, "EXTRA VIRGIN"), (right, "OLIVE OIL")):
        cx, cy = lf.axis(lf.L * 0.52)
        cap2 = fit_cap(MAN6, txt, 1.55, 0.26, lf.L * 0.70)
        lab.add("ink", axis_text(MAN6, txt, cap2, cx, cy, lf.ang, 0.26))
        lab.add("foil_gold", unary_union([lf.rib(1.5, lf.L * 0.2, 0.03, 0.09), lf.rib(lf.L * 0.84, lf.L - 0.5, 0.09, 0.12)]))
    # midrib + stem in foil
    lab.add("foil_gold", unary_union([main.rib(2.5, 23.2, 0.05, 0.2), main.rib(93, 107, 0.2, 0.26),
                                      stem([(0, 107), (0.8, 118), (-1.2, 134), (-6.0, 146.6)], 0.5, 0.34)[0]]))
    keep = unary_union([O_outer.buffer(2.3), box(-30, 64, 30, 93), main.poly.exterior.buffer(2.0)])
    lab.add("deboss", main.veins(step=7, u_from=8, u_to=100).difference(keep).intersection(main.poly))
    return lab


# ================================================================== B · VETRATA
def vetrata():
    lf = Leaf((4.5, 110), -88.5, 104, 34, bend=1.3, asym=0.07, peak=0.47)
    slab = box(-25.5, 60, 31, 152)
    outer = unary_union([lf.poly.buffer(6.2, quad_segs=48), slab])
    outer = soften(outer, convex=1.6, concave=5.0)
    # bridges: midrib + secondary veins (die-cut stays one piece, oil fills the cells)
    mid = lf.rib(-2, lf.L + 2, 0.62, 0.62)
    veins = lf.veins(step=15.5, reach=1.25, rise=11, u_from=13, u_to=96, lines=True)
    vb = unary_union([v.buffer(0.55, cap_style=2) for v in veins])
    cells = lf.poly.buffer(-0.2).difference(unary_union([mid, vb]))
    cells = unary_union([c.buffer(-0.35).buffer(0.35) for c in getattr(cells, "geoms", [cells]) if c.area > 4])
    # OLIFE on the base: a window O, then LIFE
    cap = 10.6
    base_y = 132.0
    ring_ry = cap * 0.56
    life_w = CORM.width("LIFE", cap, 0.10)
    gap = 1.6
    total = ring_ry * 0.82 * 2 + gap + life_w
    x0 = 2.75 - total / 2
    O_outer, O_counter = window_o(x0 + ring_ry * 0.82, base_y - cap / 2, ring_ry, rot=-12)
    shape = outer.difference(cells).difference(O_counter)
    lab = Label("vetrata", "Foglia · Vetrata", "olive_black", shape)
    lab.holes = list(getattr(cells, "geoms", [cells])) + [O_counter]

    # foil: the leading around the glass (runs 0.5 mm into the cells), and the O
    lead = lf.poly.buffer(1.15).difference(lf.poly.buffer(-0.5))
    came = unary_union([lf.rib(0, lf.L, 0.18, 0.18)] + [v.buffer(0.14, cap_style=2) for v in veins]).intersection(lf.poly)
    lab.add("foil_gold", unary_union([lead, came]))
    lab.add("foil_gold", O_outer.difference(O_counter.buffer(-0.5)))
    lab.add("foil_gold", CORM.text("LIFE", cap, x0 + ring_ry * 1.64 + gap, base_y, 0.10)[0])
    lab.add("ink", MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.55, 2.75, 140.6, 0.30, "middle")[0])
    lab.add("ink", CORM_I.text(f"cold extracted · {B.VOLUME}", 2.1, 2.75, 145.6, 0.03, "middle")[0])
    lab.add("foil_gold", box(-1.25, 135.6, 6.75, 135.82))
    # tonal stone texture: blind-debossed growth lines around the leaf
    rings = unary_union([lf.poly.buffer(r).exterior.buffer(0.07) for r in (2.6, 3.7)]).intersection(outer.buffer(-1.6))
    lab.add("deboss", rings.difference(box(-40, 112, 40, 160)))
    return lab


# ================================================================== C · SOSPESA
NECK_Y0, NECK_H = 39.2, 7.0                       # collar band on the neck (bottle coords)
def _r(y):
    return B.bottle_radius(y)
R_TOP, R_BOT = _r(NECK_Y0), _r(NECK_Y0 + NECK_H)
SL = math.hypot(NECK_H, R_BOT - R_TOP)
RO = R_BOT * SL / (R_BOT - R_TOP)
RI = R_TOP * SL / (R_BOT - R_TOP)
PHI = (2 * math.pi * R_BOT + 6.0) / RO / 2
APEX = -RO
TW_LEFT, TW_BRAND, TW_RIGHT = "SINGLE ESTATE  ·  HARVEST MMXXVI  ·  ", "OLIFE", "  ·  COLD EXTRACTED  ·  500 ML"
TW_CAP = 1.45


def twig_glyphs(r_b):
    C = 2 * math.pi * R_BOT * (r_b / RO)
    size = MAN6.em(TW_CAP)
    text = TW_LEFT + TW_BRAND + TW_RIGHT
    nl = len(TW_LEFT)
    for tr in [0.36 - 0.005 * k for k in range(70)]:
        gl, w = MAN6.layout(text, size, tr)
        sb = (gl[nl][1] + gl[nl + 4][1] + gl[nl + 4][3]) / 2
        if max(sb, w - sb) <= C / 2 - 4.5:
            break
    return [(n, gx + adv / 2 - sb, adv, nl <= i < nl + 5) for i, (n, gx, gy, adv) in enumerate(gl)], C, size


def sospesa():
    sector = Polygon(B.arc_pts(0, APEX, RO, 90 - math.degrees(PHI), 90 + math.degrees(PHI), 300)
                     + B.arc_pts(0, APEX, RI, 90 + math.degrees(PHI), 90 - math.degrees(PHI), 300))
    sp, P = stem([(0, -0.6), (7.5, 16), (-9, 40), (-4.6, 64)], 2.6, 1.7)
    lf = Leaf(P[-1], 82, 132, 44, bend=-1.6, asym=0.09, peak=0.58)
    # content is set upright; the leaf hangs at 8°
    oc = lf.axis(lf.L * 0.70)
    O_outer, O_counter = window_o(oc[0], oc[1], 17.6)
    shape = unary_union([sector, sp, lf.poly])
    shape = soften(shape, convex=0.7, concave=2.6).difference(O_counter)
    lab = Label("sospesa", "Foglia · Sospesa", "olive_black", shape)
    lab.holes = [O_counter]
    lab.add("foil_gold", O_outer.difference(O_counter.buffer(-0.5)))
    lc = lf.axis(lf.L * 0.445)
    cap = 9.0
    yb = lc[1] + cap / 2
    lx0, lx1 = width_at(lf.poly, yb - cap)
    tr = min(0.17, CORM.track_to("LIFE", cap, (lx1 - lx0) * 0.74))
    lab.add("foil_gold", CORM.text("LIFE", cap, lf.axis(lf.L * 0.445)[0], yb, tr, "middle")[0])
    for txt, uu in (("EXTRA VIRGIN", 0.335), ("OLIVE OIL", 0.30)):
        x, y = lf.axis(lf.L * uu)
        lab.add("ink", MAN6.text(txt, 1.7, x, y, 0.32, "middle")[0])
    lab.add("foil_gold", unary_union([lf.rib(3, lf.L * 0.205, 0.05, 0.19), lf.rib(lf.L * 0.86, lf.L, 0.22, 0.26),
                                      stem([(0, 0.4), (7.5, 16), (-9, 40), (-4.6, 63.5)], 0.5, 0.32)[0]]))
    keep = unary_union([O_outer.buffer(2.3), lf.poly.exterior.buffer(2.0),
                        box(-40, lf.axis(lf.L * 0.5)[1], 40, lf.axis(lf.L * 0.21)[1])])
    lab.add("deboss", lf.veins(step=7.5, u_from=8, u_to=lf.L - 8).difference(keep).intersection(lf.poly))
    # the twig: bark texture as fine foil hairlines + type
    r_b = RO - (RO - RI) / 2 + TW_CAP / 2
    gl, C, size = twig_glyphs(r_b)
    s = size / MAN6.upem
    gold, ink = [], []
    for name, sc, adv, br in gl:
        ph = sc / r_b
        t = Transform().translate(r_b * math.sin(ph), APEX + r_b * math.cos(ph)).rotate(-ph).translate(-adv / 2, 0).scale(s, -s)
        (gold if br else ink).append(MAN6.glyph(name, t))
    lab.add("foil_gold", " ".join(gold))
    lab.add("ink", " ".join(ink))
    for r in (RI + 1.0, RO - 1.0):
        a = math.degrees(PHI) - math.degrees(4.0 / r)
        lab.add("foil_gold", LineString(B.arc_pts(0, APEX, r, 90 - a, 90 + a, 300)).buffer(0.07, cap_style=2))
    lab.twig = (gl, C, size, r_b)
    return lab


def twig_front(prefix, lab):
    y_bot = NECK_Y0 + NECK_H
    e = 1.05
    rr = lambda y: B.bottle_radius(y) + 0.15
    def edge(y0):
        return [(rr(y0) * math.sin(th), y0 + e * (math.cos(th) - 1))
                for th in [-math.pi / 2 + math.pi * i / 80 for i in range(81)]]
    band = Polygon(edge(NECK_Y0) + edge(y_bot)[::-1])
    gl, C, size, r_b = lab.twig
    s = size / MAN6.upem
    yb0 = y_bot - (RO - r_b)
    gold, ink = [], []
    for name, sc, adv, br in gl:
        th = sc / C * 2 * math.pi
        if abs(th) > math.radians(78):
            continue
        r = rr(yb0)
        x, y = r * math.sin(th), yb0 + e * (math.cos(th) - 1)
        slope = math.degrees(math.atan2(-e * math.sin(th), r * math.cos(th)))
        t = Transform().translate(x, y).rotate(math.radians(slope)).scale(math.cos(th), 1).translate(-adv / 2, 0).scale(s, -s)
        (gold if br else ink).append(MAN6.glyph(name, t))
    lines = unary_union([LineString(edge(NECK_Y0 + o)[6:-6]).buffer(0.07) for o in (1.0, NECK_H - 1.0)])
    th_ = getattr(lab, "collar_theme", None) or getattr(lab, "theme", None)
    band_c = th_["base_hex"] if th_ else "#1b2015"
    ink_c = th_["ink"] if th_ else PAL["champagne"]
    foil = th_["foil"].get("foil_gold", "foil_gold") if th_ else "foil_gold"
    return (f'<path d="{geom_d(band)}" fill="{band_c}"/>'
            f'<path d="{geom_d(lines)}" fill="url(#{prefix}{foil})"/>'
            f'<path d="{" ".join(ink)}" fill="{ink_c}" opacity="0.9"/>'
            f'<path d="{" ".join(gold)}" fill="url(#{prefix}{foil})"/>'
            f'<path d="{geom_d(band)}" fill="url(#{prefix}tws)"/>'
            f'<defs><linearGradient id="{prefix}tws" gradientUnits="userSpaceOnUse" x1="-15.5" x2="15.5" y1="0" y2="0">'
            f'<stop offset="0" stop-color="#000" stop-opacity="0.7"/><stop offset="0.3" stop-color="#fff" stop-opacity="0.08"/>'
            f'<stop offset="0.5" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.75"/></linearGradient></defs>')


# ------------------------------------------------------------------ scenes
SCENE = {
    "ramo": dict(scene="stone", cap="#1b1f16", place=(0, 126), close="-30 205 56 72"),
    "vetrata": dict(scene="noir", cap="#1b1f16", place=(-2.75, 142), close="-28 140 56 76"),
    "sospesa": dict(scene="travertine", cap="#1b1f16", place=(0, NECK_Y0 + NECK_H), close="-26 30 52 120"),
}


def scene(lab, prefix):
    cfg = SCENE[lab.key]
    tx, ty = cfg["place"]
    if lab.key == "sospesa":
        body = Label(lab.key, lab.title, lab.base, lab.shape.intersection(box(-60, -0.3, 60, 260)))
        body.el, body.holes = list(lab.el), []
        labels = B.placed_label(body, prefix, tx, ty)
        collar = twig_front(prefix, lab)
    else:
        labels = B.placed_label(lab, prefix, tx, ty)
        collar = ""
    return B.bottle_svg(prefix, cfg["scene"], cfg["cap"], labels, collar)


def build_all():
    labs = [ramo(), vetrata(), sospesa()]
    for lab in labs:
        B.build_print(lab)
        B.build_display(lab)
        body = scene(lab, "m_")
        B.write(os.path.join(OUT, "mockup", f"olife-{lab.key}-mockup.svg"), B.svg_doc("-70 -18 140 340", 140, 340, body))
        x, y, w, h = map(float, SCENE[lab.key]["close"].split())
        cb = scene(lab, "c_") + (
            f'<defs><linearGradient id="rake" gradientUnits="userSpaceOnUse" x1="{fmt(x)}" y1="{fmt(y)}" x2="{fmt(x+w)}" y2="{fmt(y+h)}">'
            f'<stop offset="0" stop-color="#fff2cf" stop-opacity="0.10"/><stop offset="0.5" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0.25"/></linearGradient></defs>'
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="url(#rake)"/>')
        B.write(os.path.join(OUT, "closeup", f"olife-{lab.key}-closeup.svg"), B.svg_doc(f"{fmt(x)} {fmt(y)} {fmt(w)} {fmt(h)}", w, h, cb))
        b = lab.shape.bounds
        print(lab.title, "→", round(b[2] - b[0], 1), "×", round(b[3] - b[1], 1), "mm")
    # lineup: original Foglia + the three evolutions
    parts = []
    orig = B.concept_foglia()
    B.HERE = os.path.dirname(OUT)
    parts.append(B.bottle_svg("o_", "stone", "#1b1f16", B.placed_label(orig, "o_", 0, 133)))
    B.HERE = OUT
    for i, lab in enumerate(labs):
        parts.append(scene(lab, f"l{i}_"))
    svg = "\n".join(f'<svg x="{i*140 - 70}" y="-18" width="140" height="340" viewBox="-70 -18 140 340">{p}</svg>' for i, p in enumerate(parts))
    B.write(os.path.join(OUT, "mockup", "olife-foglia-family.svg"), B.svg_doc("-70 -18 560 340", 560, 340, svg))


if __name__ == "__main__":
    build_all()
