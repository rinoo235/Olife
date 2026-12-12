#!/usr/bin/env python3
"""
OLIFE — front-label concepts generator.

Builds, for each of the three concepts:
  print/    production SVG (mm units, layered: bleed / print / foil / emboss / UV / CutContour)
  display/  presentation SVG of the flat label (gradients, foil, paper grain)
  mockup/   label applied to a transparent olive-oil bottle
  closeup/  macro crop showing die-cut edge, finishes and typography

All type is converted to outlines (no live fonts in the production files).
All units are millimetres. Run:  python3 build.py
"""
import io, math, os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.misc.transform import Transform
import uharfbuzz as hb
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")


# ---------------------------------------------------------------- utilities
def fmt(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "", "-") else s


def geom_d(g):
    polys = list(g.geoms) if hasattr(g, "geoms") else [g]
    out = []
    for p in polys:
        if p.is_empty:
            continue
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)[:-1]
            out.append("M" + " L".join(f"{fmt(x)} {fmt(y)}" for x, y in c) + "Z")
    return " ".join(out)


def ellipse(cx, cy, rx, ry, rot=0.0):
    e = affinity.scale(Point(0, 0).buffer(1, quad_segs=96), rx, ry)
    if rot:
        e = affinity.rotate(e, rot, origin=(0, 0))
    return affinity.translate(e, cx, cy)


def arc_pts(cx, cy, r, a0, a1, n=80):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def soften(g, convex=0.5, concave=0.5):
    """Die-cut friendly: round every convex and concave corner."""
    if concave:
        g = g.buffer(concave, quad_segs=24).buffer(-concave, quad_segs=24)
    if convex:
        g = g.buffer(-convex, quad_segs=24).buffer(convex, quad_segs=24)
    return g


def width_at(g, y):
    seg = g.intersection(LineString([(-500, y), (500, y)]))
    if seg.is_empty:
        return 0, 0
    b = seg.bounds
    return b[0], b[2]


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


# ---------------------------------------------------------------- type
class Font:
    def __init__(self, fn):
        tt = TTFont(os.path.join(FONTS, fn))
        tt.flavor = None
        b = io.BytesIO()
        tt.save(b)
        data = b.getvalue()
        self.tt = TTFont(io.BytesIO(data))
        self.gs = self.tt.getGlyphSet()
        self.upem = self.tt["head"].unitsPerEm
        self.order = self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(data))
        bp = BoundsPen(self.gs)
        self.gs[self.tt.getBestCmap()[ord("H")]].draw(bp)
        self.cap = bp.bounds[3] / self.upem

    def em(self, cap_mm):
        return cap_mm / self.cap

    def layout(self, text, size, track=0.0):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False})
        s = size / self.upem
        x, out = 0.0, []
        for i, p in zip(buf.glyph_infos, buf.glyph_positions):
            adv = p.x_advance * s
            out.append((self.order[i.codepoint], x + p.x_offset * s, p.y_offset * s, adv))
            x += adv + track * size
        return out, (x - track * size if out else 0)

    def glyph(self, name, t):
        pen = SVGPathPen(self.gs, ntos=fmt)
        self.gs[name].draw(TransformPen(pen, t))
        return pen.getCommands()

    def text(self, text, cap, x, y, track=0.0, anchor="start", rot=0.0):
        """Outlined text. cap = cap height in mm, track in em. Baseline origin (x,y)."""
        size = self.em(cap)
        gl, w = self.layout(text, size, track)
        start = {"start": 0, "middle": -w / 2, "end": -w}[anchor]
        s = size / self.upem
        base = Transform().translate(x, y).rotate(math.radians(rot))
        d = [self.glyph(n, base.translate(start + gx, -gy).scale(s, -s)) for n, gx, gy, _ in gl]
        return " ".join(p for p in d if p), w

    def width(self, text, cap, track=0.0):
        return self.layout(text, self.em(cap), track)[1]

    def track_to(self, text, cap, target):
        w0 = self.width(text, cap)
        return (target - w0) / max(1, len(text) - 1) / self.em(cap)


CORM = Font("cormorant-garamond-latin-500-normal.woff2")
CORM_I = Font("cormorant-garamond-latin-400-italic.woff2")
BOD = Font("bodoni-moda-latin-500-normal.woff2")
BOD_I = Font("bodoni-moda-latin-400-italic.woff2")
ITAL = Font("italiana-latin-400-normal.woff2")
MAN = Font("manrope-latin-500-normal.woff2")
MAN6 = Font("manrope-latin-600-normal.woff2")


# ---------------------------------------------------------------- palette
PAL = {
    "olive_black": "#1b2015", "forest": "#11251b", "charcoal": "#151413",
    "bronze": "#8d6a43", "gold": "#b08d57", "champagne": "#d9c9a5", "earth": "#3b2a1d",
}
# print reference values (documented in the SVG + presentation)
CMYK = {
    "olive_black": "C70 M50 Y80 K85  (Pantone Black 5 C / 5743 C reference)",
    "forest": "C85 M45 Y80 K70  (Pantone 5535 C reference)",
    "charcoal": "C40 M40 Y40 K100 (rich black)",
    "champagne": "C12 M15 Y35 K0  (Pantone 7501 C reference)",
}
FOILS = {
    "foil_gold": ("Antique gold foil, satin", ["#5f4627", "#a8854f", "#e3cb95", "#b8945c", "#6d5230", "#c9aa72", "#7a5c35"]),
    "foil_champ": ("Champagne foil, matte-satin", ["#8c7b5b", "#cbb88f", "#f1e6c8", "#d2bf96", "#9e8b66", "#e4d4ad", "#a8946c"]),
    "foil_bronze": ("Dark bronze foil, satin", ["#4a3219", "#7f5a33", "#c39a69", "#93693c", "#553a1e", "#a97f4f", "#62441f"]),
    "foil_rose": ("Soft rose-gold foil, satin", ["#7d5546", "#b98a76", "#ecc9b6", "#c99d87", "#8c6252", "#dab3a0", "#9a6d5c"]),
    "foil_pale": ("Pale gold foil, matte", ["#8a7650", "#bfa877", "#eadbb2", "#c8b386", "#97835a", "#dccb9f", "#a48f63"]),
}
FLAT = {"foil_gold": "#b08d57", "foil_champ": "#d7c59c", "foil_bronze": "#8d6a43", "foil_rose": "#c99d87", "foil_pale": "#c8b386"}


VOLUME = "500 ml"     # set per bottle (e.g. "1 litre")


class Label:
    def __init__(self, key, title, base, shape):
        self.key, self.title, self.base, self.shape = key, title, base, shape
        self.el = []            # (layer, d)
        self.holes = []         # interior die-cuts (windows)

    def add(self, layer, d):
        if not isinstance(d, str):
            d = geom_d(d)
        if d:
            self.el.append((layer, d))


# ================================================================ CONCEPT I
def concept_foglia():
    """I · FOGLIA — an olive leaf whose 'O' is a window onto the oil."""
    L, W = 150.0, 46.0
    p = math.log(0.5) / math.log(0.45)
    q = 1 / p

    def xc(y):
        t = y / L
        return 1.4 * math.sin(2 * math.pi * t) + 3.6 * max(0.0, (0.22 - t) / 0.22) ** 2.2

    right, left = [], []
    N = 900
    for i in range(N + 1):
        t = i / N
        y = t * L
        hw = (math.sin(math.pi * t ** p)) ** q * W / 2
        a = 0.085 * math.sin(math.pi * t) * (1 - 0.6 * t)
        right.append((xc(y) + hw * (1 - a), y))
        left.append((xc(y) - hw * (1 + a), y))
    leaf = Polygon(right + left[::-1]).buffer(0)
    # petiole: a short stalk, part of the die-cut
    stalk = []
    for i in range(41):
        u = i / 40
        stalk.append((xc(L) - 0.4 * u - 1.6 * u * u, L - 3 + 10.5 * u))
    leaf = leaf.union(LineString(stalk).buffer(0.95, cap_style=1, quad_segs=24))
    leaf = soften(leaf, convex=0.9, concave=1.2)

    # the O — a Garalde-stress letter whose counter is cut out of the label
    oy, ox = 53.0, xc(53.0)
    outer = ellipse(ox, oy, 15.2, 18.6)
    counter = ellipse(ox, oy, 8.4, 17.0, rot=-14)
    window = counter
    shape = leaf.difference(window)

    lab = Label("foglia", "I · Foglia", "olive_black", shape)
    lab.holes = [window]
    lab.add("foil_gold", outer.difference(counter.buffer(-0.5)))   # foil runs 0.5 mm into the cut

    # LIFE
    cap = 9.6
    y_base = 93.0
    lx0, lx1 = width_at(leaf, y_base - cap)
    target = (lx1 - lx0) * 0.78
    tr = min(0.16, CORM.track_to("LIFE", cap, target))
    d, _ = CORM.text("LIFE", cap, xc(y_base - cap / 2), y_base, tr, "middle")
    lab.add("foil_gold", d)

    # descriptor
    for txt, yb in (("EXTRA VIRGIN", 104.2), ("OLIVE OIL", 108.6)):
        d, _ = MAN6.text(txt, 1.75, xc(yb), yb, 0.34, "middle")
        lab.add("ink", d)
    for txt, yb in (("cold extracted", 114.6), (VOLUME, 118.6)):
        d, _ = CORM_I.text(txt, 2.2, xc(yb), yb, 0.03, "middle")
        lab.add("ink", d)

    # tapered midrib, foil
    def rib(y0, y1, w0, w1):
        r, l = [], []
        for i in range(161):
            y = y0 + (y1 - y0) * i / 160
            w = w0 + (w1 - w0) * i / 160
            r.append((xc(y) + w, y))
            l.append((xc(y) - w, y))
        return Polygon(r + l[::-1])
    lab.add("foil_gold", unary_union([rib(3.0, 33.0, 0.05, 0.22), rib(122.0, 152.0, 0.22, 0.10)]))

    # blind-debossed secondary veins
    keep_out = unary_union([outer.buffer(2.4), box(-30, 82, 30, 121), leaf.exterior.buffer(2.0)])
    veins = []
    for side in (-1, 1):
        for k, y0 in enumerate([10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108, 115, 122, 129, 136]):
            y0 = y0 + (3.5 if side > 0 else 0)
            lx, rx = width_at(leaf, y0 - 6)
            hwid = (rx - lx) / 2
            if hwid < 3:
                continue
            pts = []
            for i in range(41):
                u = i / 40
                x = xc(y0) + side * hwid * 0.82 * u
                y = y0 - 9.0 * u ** 1.4 - 1.0 * u
                pts.append((x, y))
            veins.append(LineString(pts).buffer(0.09, cap_style=1))
    v = unary_union(veins).difference(keep_out).intersection(leaf)
    lab.add("deboss", v)
    lab.meta = dict(size=(46, 150))
    return lab


# ================================================================ CONCEPT II
def concept_portico():
    """II · PORTICO — a Rationalist building profile: tower, cove, plinth, quarter-arch."""
    pts = [(0, 0), (11, 0), (11, 7), (20, 7), (20, 82)]
    pts += arc_pts(36, 82, 16, 180, 90)            # cove (concave)
    pts += [(40, 98)]
    pts += arc_pts(40, 120, 22, 270, 360)          # quarter arch (convex)
    pts += [(62, 128), (0, 128)]
    body = soften(Polygon(pts).buffer(0), convex=0.6, concave=0.6)

    # an arched window in the tower — the oil glows through like a lit facade
    aw = unary_union([box(7.5, 15.5, 12.5, 22.5), Point(10, 15.5).buffer(2.5, quad_segs=48)])
    shape = body.difference(aw)
    lab = Label("portico", "II · Portico", "forest", shape)
    lab.holes = [aw]

    # spot-gloss column vs soft-touch plinth
    lab.add("uv", box(0, 0, 20, 128).intersection(body))

    # vertical wordmark
    span_top, span_bot = 30.0, 123.0
    cap = 13.6
    tr = BOD.track_to("OLIFE", cap, span_bot - span_top)
    d, _ = BOD.text("OLIFE", cap, 10 + cap / 2, (span_top + span_bot) / 2, tr, "middle", rot=-90)
    lab.add("foil_champ", d)

    # arch hairlines (bronze)
    ring = lambda cx, cy, r, a0, a1, w: LineString(arc_pts(cx, cy, r, a0, a1, 120)).buffer(w / 2, cap_style=2)
    lab.add("foil_bronze", unary_union([
        ring(40, 120, 18.6, 272, 358, 0.22),
        ring(10, 15.5, 4.0, 180, 360, 0.18),
        LineString([(6, 15.5), (6, 24.2)]).buffer(0.09, cap_style=2),
        LineString([(14, 15.5), (14, 24.2)]).buffer(0.09, cap_style=2),
        LineString([(5.4, 24.3), (14.6, 24.3)]).buffer(0.09, cap_style=2),
    ]))

    x0 = 24.0
    for txt, yb, fnt, c, tr2 in (("EXTRA VIRGIN", 108.6, MAN6, 2.05, 0.30), ("OLIVE OIL", 113.2, MAN6, 2.05, 0.30)):
        d, _ = fnt.text(txt, c, x0, yb, tr2)
        lab.add("ink", d)
    lab.add("foil_bronze", box(x0, 116.6, x0 + 9, 116.85))
    d, _ = MAN.text("COLD EXTRACTED  ·  500 ML", 1.25, x0, 121.4, 0.26)
    lab.add("ink", d)
    d, _ = BOD_I.text("Raccolto MMXXVI", 2.2, x0, 125.6, 0.02)
    lab.add("ink", d)
    lab.meta = dict(size=(62, 128))
    return lab


# ================================================================ CONCEPT III
NECK_R_TOP, NECK_R_BOT, COLLAR_H = 14.0, 16.0, 10.0
_SL = math.hypot(COLLAR_H, NECK_R_BOT - NECK_R_TOP)
R_OUT = NECK_R_BOT * _SL / (NECK_R_BOT - NECK_R_TOP)
R_IN = NECK_R_TOP * _SL / (NECK_R_BOT - NECK_R_TOP)
OVERLAP = 6.0
PHI = (2 * math.pi * NECK_R_BOT + OVERLAP) / R_OUT / 2
APEX_Y = -R_OUT
COLLAR_LEFT = "SINGLE ESTATE  ·  HARVEST MMXXVI  ·  "
COLLAR_RIGHT = "  ·  COLD EXTRACTED  ·  500 ML"
COLLAR_CAP = 1.9


def collar_glyphs(r_base):
    """Glyph placements along one wrap of the collar. Returns [(font, name, s_center, adv, is_brand)]."""
    C = 2 * math.pi * NECK_R_BOT * (r_base / R_OUT)
    size = MAN6.em(COLLAR_CAP)
    text = COLLAR_LEFT + "OLIFE" + COLLAR_RIGHT
    nl = len(COLLAR_LEFT)
    out = []
    for tr in [0.40 - 0.005 * k for k in range(80)]:
        gl, w = MAN6.layout(text, size, tr)
        s_brand = (gl[nl][1] + gl[nl + 4][1] + gl[nl + 4][3]) / 2
        if max(s_brand, w - s_brand) <= C / 2 - 4.5:
            break
    for i, (name, gx, gy, adv) in enumerate(gl):
        out.append((name, gx + adv / 2 - s_brand, adv, nl <= i < nl + 5))
    return out, C, size


def concept_goccia():
    """III · GOCCIA — a single drop of oil that runs from a collar at the neck."""
    sector = Polygon(arc_pts(0, APEX_Y, R_OUT, 90 - math.degrees(PHI), 90 + math.degrees(PHI), 200)
                     + arc_pts(0, APEX_Y, R_IN, 90 + math.degrees(PHI), 90 - math.degrees(PHI), 200))
    right, left = [], []
    Ly = 138.0
    for i in range(700):
        y = -1.0 + (Ly + 1.0) * i / 699
        if y < 12:
            hw = 8.6 + 5.6 * (1 - max(y, 0) / 12) ** 2.4
        else:
            hw = 8.6 + 0.45 * math.sin((y - 12) / 10.5)
        u = smooth((y - 112) / 24)
        hw = hw * (1 - u) + 5.2 * u
        right.append((hw, y))
        left.append((-hw, y))
    ribbon = Polygon(right + left[::-1])
    drop = Point(0, 160.5).buffer(16.8, quad_segs=96)
    lower = ribbon.intersection(box(-40, 95, 40, 200)).union(drop)
    lower = lower.buffer(9, quad_segs=48).buffer(-9, quad_segs=48)
    g = unary_union([sector, ribbon, lower])
    g = soften(g, convex=0.7, concave=3.2)
    lab = Label("goccia", "III · Goccia", "charcoal", g)

    # wordmark down the ribbon, editorial Didone
    cap = 12.4
    top, bot = 15.0, 118.0
    tr = ITAL.track_to("OLIFE", cap, bot - top)
    d, _ = ITAL.text("OLIFE", cap, -cap / 2, (top + bot) / 2, tr, "middle", rot=90)
    lab.add("foil_gold", d)

    # collar text
    r_b = R_OUT - (R_OUT - R_IN) / 2 + COLLAR_CAP / 2
    gl, C, size = collar_glyphs(r_b)
    s = size / MAN6.upem
    brand, rest = [], []
    for name, sc, adv, is_brand in gl:
        ph = sc / r_b
        t = Transform().translate(r_b * math.sin(ph), APEX_Y + r_b * math.cos(ph)).rotate(-ph).translate(-adv / 2, 0).scale(s, -s)
        (brand if is_brand else rest).append(MAN6.glyph(name, t))
    lab.add("foil_gold", " ".join(brand))
    lab.add("ink", " ".join(rest))
    # hairlines on collar
    for r in (R_IN + 1.3, R_OUT - 1.3):
        a = math.degrees(PHI) - math.degrees(4.5 / r)
        lab.add("foil_gold", LineString(arc_pts(0, APEX_Y, r, 90 - a, 90 + a, 240)).buffer(0.08, cap_style=2))

    # the drop
    lab.add("foil_gold", ellipse(0, 149.6, 1.1, 1.5).union(Point(0, 148.4).buffer(0.5)))
    lab.add("foil_gold", Polygon([(0, 146.6), (0.75, 149.0), (-0.75, 149.0)]))
    for txt, yb in (("EXTRA VIRGIN", 156.6), ("OLIVE OIL", 160.9)):
        d, _ = MAN6.text(txt, 1.7, 0, yb, 0.32, "middle")
        lab.add("ink", d)
    lab.add("foil_gold", box(-3.5, 164.0, 3.5, 164.2))
    d, _ = BOD_I.text("500 ml", 2.3, 0, 169.2, 0.02, "middle")
    lab.add("ink", d)
    lab.meta = dict(size=(round(g.bounds[2] - g.bounds[0], 1), round(g.bounds[3] - g.bounds[1], 1)))
    return lab


# ================================================================ rendering
def grad_defs(prefix):
    out = []
    for k, (_, stops) in FOILS.items():
        st = "".join(f'<stop offset="{i/(len(stops)-1):.3f}" stop-color="{c}"/>' for i, c in enumerate(stops))
        out.append(f'<linearGradient id="{prefix}{k}" gradientUnits="objectBoundingBox" x1="0" y1="0" x2="1" y2="0.9">{st}</linearGradient>')
    out.append(f'''<filter id="{prefix}foilfx" x="-5%" y="-5%" width="110%" height="110%">
  <feDropShadow dx="0.06" dy="0.09" stdDeviation="0.05" flood-color="#000" flood-opacity="0.75"/>
  <feDropShadow dx="-0.04" dy="-0.05" stdDeviation="0.02" flood-color="#fff6dc" flood-opacity="0.22"/></filter>
<filter id="{prefix}grain" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="3.2 4.0" numOctaves="2" seed="7"/>
  <feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 0.95  0 0 0 0 0.85  0 0 0 -1.9 1.05"/>
  <feComposite in2="SourceGraphic" operator="in"/></filter>
<filter id="{prefix}grain2" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.35 3.5" numOctaves="2" seed="2"/>
  <feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -2.2 1.15"/>
  <feComposite in2="SourceGraphic" operator="in"/></filter>''')
    return "\n".join(out)


BASE_GRAD = {
    "olive_black": ("#262d1d", "#1b2015", "#12160d"),
    "forest": ("#1a3326", "#11251b", "#0a1811"),
    "charcoal": ("#232120", "#161514", "#0c0b0b"),
}


def label_group(lab, prefix, grain=True, detail=1.0):
    """Presentation rendering of a label (to be placed inside an SVG in mm units)."""
    cut = geom_d(lab.shape)
    th = getattr(lab, "theme", None)
    a, b, c = th["grad"] if th else BASE_GRAD[lab.base]
    ink = th["ink"] if th else PAL["champagne"]
    fmap = th["foil"] if th else {}
    deb = th.get("deboss", (0.07, 0.55)) if th else (0.07, 0.55)
    detail = detail * (th.get("grain", 1.0) if th else 1.0)
    bx0, by0, bx1, by1 = lab.shape.bounds
    out = [f'''<defs>
<radialGradient id="{prefix}base" gradientUnits="userSpaceOnUse" cx="{fmt((bx0+bx1)/2 - (bx1-bx0)*0.15)}" cy="{fmt(by0 + (by1-by0)*0.35)}" r="{fmt(max(bx1-bx0, by1-by0)*0.75)}">
<stop offset="0" stop-color="{a}"/><stop offset="0.55" stop-color="{b}"/><stop offset="1" stop-color="{c}"/></radialGradient>
<clipPath id="{prefix}clip"><path clip-rule="evenodd" d="{cut}"/></clipPath>
<linearGradient id="{prefix}uv" gradientUnits="userSpaceOnUse" x1="{fmt(bx0)}" y1="{fmt(by0)}" x2="{fmt(bx0+20)}" y2="{fmt(by0+60)}">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.45" stop-color="#fff" stop-opacity="0.10"/><stop offset="0.55" stop-color="#fff" stop-opacity="0.02"/><stop offset="1" stop-color="#fff" stop-opacity="0.07"/></linearGradient>
</defs>''']
    out.append(f'<path fill-rule="evenodd" fill="url(#{prefix}base)" d="{cut}"/>')
    g = []
    if grain:
        g.append(f'<rect x="{fmt(bx0-1)}" y="{fmt(by0-1)}" width="{fmt(bx1-bx0+2)}" height="{fmt(by1-by0+2)}" fill="#000" opacity="{0.20*detail:.2f}" filter="url(#{prefix}grain)"/>')
        g.append(f'<rect x="{fmt(bx0-1)}" y="{fmt(by0-1)}" width="{fmt(bx1-bx0+2)}" height="{fmt(by1-by0+2)}" fill="#000" opacity="{0.12*detail:.2f}" filter="url(#{prefix}grain2)"/>')
    for layer, d in lab.el:
        if layer == "uv":
            g.append(f'<path fill="url(#{prefix}uv)" d="{d}"/>')
        elif layer == "deboss":
            g.append(f'<path fill="#ffffff" opacity="{deb[0]}" transform="translate(0.07 0.09)" d="{d}"/>')
            g.append(f'<path fill="#000" opacity="{deb[1]}" d="{d}"/>')
        elif layer == "ink":
            g.append(f'<path fill="{ink}" opacity="0.94" d="{d}"/>')
    for layer, d in lab.el:
        if layer.startswith("foil"):
            g.append(f'<path fill="url(#{prefix}{fmap.get(layer, layer)})" filter="url(#{prefix}foilfx)" d="{d}"/>')
    out.append(f'<g clip-path="url(#{prefix}clip)">' + "".join(g) + "</g>")
    # die-cut edge: a hair of light on the paper edge
    out.append(f'<path fill="none" stroke="#fff" stroke-opacity="0.10" stroke-width="0.12" d="{cut}"/>')
    return "\n".join(out)


def write(path, s):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(s)


def svg_doc(vb, w_mm, h_mm, body, extra_ns=""):
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" {extra_ns}width="{fmt(w_mm)}mm" height="{fmt(h_mm)}mm" '
            f'viewBox="{vb}">\n{body}\n</svg>\n')


def build_display(lab):
    x0, y0, x1, y1 = lab.shape.bounds
    m = 6
    vb = f"{fmt(x0-m)} {fmt(y0-m)} {fmt(x1-x0+2*m)} {fmt(y1-y0+2*m)}"
    body = f"<defs>{grad_defs('d_')}</defs>\n" + label_group(lab, "d_")
    write(os.path.join(HERE, "display", f"olife-{lab.key}.svg"), svg_doc(vb, x1 - x0 + 2 * m, y1 - y0 + 2 * m, body))


def build_print(lab):
    x0, y0, x1, y1 = lab.shape.bounds
    m = 14
    W, H = x1 - x0 + 2 * m, y1 - y0 + 2 * m
    vb = f"{fmt(x0-m)} {fmt(y0-m)} {fmt(W)} {fmt(H)}"
    ext = Polygon(lab.shape.exterior) if lab.shape.geom_type == "Polygon" else lab.shape
    bleed = ext.buffer(2.0, quad_segs=24)
    for h in lab.holes:
        hb_ = h.buffer(-2.0)
        if not hb_.is_empty:
            bleed = bleed.difference(hb_)
    lay = lambda i, name, inner, extra="": f'<g id="{i}" inkscape:groupmode="layer" inkscape:label="{name}" {extra}>\n{inner}\n</g>'
    th = getattr(lab, "theme", None)
    groups = {k: [] for k in ["ink", "deboss", "uv"] + list(FOILS)}
    for layer, d in lab.el:
        if th and layer.startswith("foil"):
            layer = th["foil"].get(layer, layer)
        groups[layer].append(d)
    base_hex = th["base_hex"] if th else PAL[lab.base]
    base_txt = f'{th["base_name"]}: {th["base_cmyk"]}' if th else f"{lab.base}: {CMYK[lab.base]}"
    ink_hex = th["ink"] if th else PAL["champagne"]
    ink_txt = f'{th["ink_name"]}: {th["ink_cmyk"]}' if th else f'champagne: {CMYK["champagne"]}'
    parts = []
    parts.append(f'<!-- OLIFE {lab.title} — production artwork. Units: mm. Scale 1:1.\n'
                 f'     Base colour {base_txt}\n'
                 f'     Ink {ink_txt}\n'
                 f'     Bleed 2.0 mm outside the cut and inside every window. Safe area 2.5 mm.\n'
                 f'     CutContour = spot colour, 100% magenta, 0.25 pt, overprint. All type outlined. -->')
    parts.append(lay("BLEED_BACKGROUND", f"Background (bleed 2mm) — {base_txt}",
                     f'<path fill="{base_hex}" fill-rule="evenodd" d="{geom_d(bleed)}"/>'))
    if groups["ink"]:
        parts.append(lay("PRINT_INK", f"Print — ink {ink_txt}", f'<path fill="{ink_hex}" d="{" ".join(groups["ink"])}"/>'))
    if groups["deboss"]:
        parts.append(lay("BLIND_DEBOSS", "Blind deboss (no ink) — plate artwork", f'<path fill="#000000" opacity="0.6" d="{" ".join(groups["deboss"])}"/>'))
    if groups["uv"]:
        parts.append(lay("SPOT_UV", "Spot gloss UV (rest of label: soft-touch matte)", f'<path fill="#00a0e9" opacity="0.18" d="{" ".join(groups["uv"])}"/>'))
    for k in FOILS:
        if groups[k]:
            parts.append(lay(k.upper(), f"Hot foil — {FOILS[k][0]} (spot)", f'<path fill="{FLAT[k]}" d="{" ".join(groups[k])}"/>'))
    parts.append(lay("CUTCONTOUR", "CutContour (die line)",
                     f'<path fill="none" stroke="#ec008c" stroke-width="0.088" fill-rule="evenodd" d="{geom_d(lab.shape)}"/>'))
    # info layer (non printing)
    info = [f'<path fill="none" stroke="#00aeef" stroke-width="0.08" stroke-dasharray="0.6 0.6" d="{geom_d(bleed)}"/>',
            f'<g font-family="Helvetica, Arial, sans-serif" font-size="2.4" fill="#555">',
            f'<text x="{fmt(x0)}" y="{fmt(y0-8)}">OLIFE — {lab.title} · die-cut front label · {x1-x0:.1f} × {y1-y0:.1f} mm</text>',
            f'<text x="{fmt(x0)}" y="{fmt(y0-4.5)}" font-size="1.8">magenta = cut · cyan dashed = bleed · hide this layer for output</text>',
            f'</g>',
            f'<path stroke="#555" stroke-width="0.1" d="M{fmt(x0)} {fmt(y1+6)}H{fmt(x1)}M{fmt(x0)} {fmt(y1+4.5)}V{fmt(y1+7.5)}M{fmt(x1)} {fmt(y1+4.5)}V{fmt(y1+7.5)}'
            f'M{fmt(x1+6)} {fmt(y0)}V{fmt(y1)}M{fmt(x1+4.5)} {fmt(y0)}H{fmt(x1+7.5)}M{fmt(x1+4.5)} {fmt(y1)}H{fmt(x1+7.5)}"/>',
            f'<text font-family="Helvetica, Arial" font-size="2.2" fill="#555" x="{fmt((x0+x1)/2)}" y="{fmt(y1+10)}" text-anchor="middle">{x1-x0:.1f} mm</text>',
            f'<text font-family="Helvetica, Arial" font-size="2.2" fill="#555" transform="translate({fmt(x1+10)} {fmt((y0+y1)/2)}) rotate(90)" text-anchor="middle">{y1-y0:.1f} mm</text>']
    parts.append(lay("INFO_NONPRINTING", "Info — do not print", "\n".join(info), 'sodipodi:insensitive="true"'))
    ns = 'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
    write(os.path.join(HERE, "print", f"olife-{lab.key}-print.svg"), svg_doc(vb, W, H, "\n".join(parts), ns))
    # a clean cut-only file too
    write(os.path.join(HERE, "print", f"olife-{lab.key}-dieline.svg"),
          svg_doc(vb, W, H, f'<path fill="none" stroke="#ec008c" stroke-width="0.088" d="{geom_d(lab.shape)}"/>'))


# ---------------------------------------------------------------- bottle
def bottle_radius(y):
    if y < 26:
        return 16.4
    if y < 58:
        return 14.0 + 2.0 * (y - 26) / 32
    if y < 130:
        u = (y - 58) / 72
        return 16.0 + 20.0 * (1 - math.cos(math.pi * u)) / 2
    return 36.0


def bottle_outline(y_top=26, y_bot=300):
    r, l = [], []
    ys = [y_top + (y_bot - 4 - y_top) * i / 400 for i in range(401)]
    for y in ys:
        r.append((bottle_radius(y), y))
    r += arc_pts(32, y_bot - 4, 4, 0, 90, 16)
    pts = r + [(-x, y) for x, y in reversed(r)]
    return Polygon(pts)


def bottle_svg(prefix, scene, cap_color, labels_svg, collar_svg=""):
    glass = bottle_outline()
    oil = glass.intersection(box(-50, 66, 50, 295.5))
    gd, od = geom_d(glass), geom_d(oil)
    bg = {
        "stone": ("#d6cdbb", "#b7ad98", "#8e846f"),
        "travertine": ("#ddd3bf", "#c4b89f", "#988b71"),
        "noir": ("#5b4a36", "#2c231a", "#130f0b"),
    }[scene]
    defs = f'''<defs>
<radialGradient id="{prefix}bg" cx="0.45" cy="0.32" r="0.85"><stop offset="0" stop-color="{bg[0]}"/><stop offset="0.6" stop-color="{bg[1]}"/><stop offset="1" stop-color="{bg[2]}"/></radialGradient>
<linearGradient id="{prefix}oil" gradientUnits="userSpaceOnUse" x1="-36" y1="0" x2="36" y2="0">
<stop offset="0" stop-color="#3f420c"/><stop offset="0.16" stop-color="#7b7414"/><stop offset="0.38" stop-color="#c2a32f"/>
<stop offset="0.55" stop-color="#d8b843"/><stop offset="0.78" stop-color="#94861c"/><stop offset="1" stop-color="#3a3b0b"/></linearGradient>
<linearGradient id="{prefix}oilv" gradientUnits="userSpaceOnUse" x1="0" y1="66" x2="0" y2="296">
<stop offset="0" stop-color="#e9d36a" stop-opacity="0.35"/><stop offset="0.25" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#1d1c05" stop-opacity="0.45"/></linearGradient>
<linearGradient id="{prefix}glass" gradientUnits="userSpaceOnUse" x1="-36" y1="0" x2="36" y2="0">
<stop offset="0" stop-color="#2a3324" stop-opacity="0.55"/><stop offset="0.1" stop-color="#eef3e6" stop-opacity="0.10"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.04"/>
<stop offset="0.9" stop-color="#eef3e6" stop-opacity="0.10"/><stop offset="1" stop-color="#2a3324" stop-opacity="0.55"/></linearGradient>
<linearGradient id="{prefix}shade" gradientUnits="userSpaceOnUse" x1="-36" y1="0" x2="36" y2="0">
<stop offset="0" stop-color="#000" stop-opacity="0.62"/><stop offset="0.2" stop-color="#000" stop-opacity="0.18"/>
<stop offset="0.36" stop-color="#fff" stop-opacity="0.07"/><stop offset="0.5" stop-color="#000" stop-opacity="0"/>
<stop offset="0.8" stop-color="#000" stop-opacity="0.22"/><stop offset="1" stop-color="#000" stop-opacity="0.66"/></linearGradient>
<linearGradient id="{prefix}cap" gradientUnits="userSpaceOnUse" x1="-17" y1="0" x2="17" y2="0">
<stop offset="0" stop-color="#000"/><stop offset="0.3" stop-color="{cap_color}"/><stop offset="0.42" stop-color="#6b6660" stop-opacity="0.9"/><stop offset="0.55" stop-color="{cap_color}"/><stop offset="1" stop-color="#000"/></linearGradient>
<radialGradient id="{prefix}caustic" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#f3d36a" stop-opacity="0.75"/><stop offset="0.5" stop-color="#c79a2a" stop-opacity="0.25"/><stop offset="1" stop-color="#c79a2a" stop-opacity="0"/></radialGradient>
<radialGradient id="{prefix}shadow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#000" stop-opacity="0.55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<filter id="{prefix}blur"><feGaussianBlur stdDeviation="1.6"/></filter>
<clipPath id="{prefix}glassclip"><path d="{gd}"/></clipPath>
{grad_defs(prefix)}
</defs>'''
    wall = ""
    if scene == "travertine":
        wall = f'<path d="M-90 -40 L40 -40 L-20 340 L-90 340Z" fill="#6b5f4a" opacity="0.16"/><path d="M-90 312 H90 V340 H-90Z" fill="#8d806a" opacity="0.35"/>'
    elif scene == "stone":
        wall = f'<path d="M-90 312 H90 V340 H-90Z" fill="#7a705d" opacity="0.30"/>'
    else:
        wall = f'<path d="M-90 312 H90 V340 H-90Z" fill="#000" opacity="0.35"/>'
    body = f'''{defs}
<rect x="-90" y="-40" width="180" height="380" fill="url(#{prefix}bg)"/>
{wall}
<ellipse cx="3" cy="301" rx="46" ry="5" fill="url(#{prefix}shadow)"/>
<ellipse cx="22" cy="307" rx="42" ry="7" fill="url(#{prefix}caustic)"/>
<path d="{od}" fill="url(#{prefix}oil)"/>
<path d="{od}" fill="url(#{prefix}oilv)"/>
<ellipse cx="0" cy="66" rx="{fmt(bottle_radius(66))}" ry="1.1" fill="#f1dc7c" opacity="0.55"/>
<path d="{gd}" fill="url(#{prefix}glass)" stroke="#20261b" stroke-opacity="0.45" stroke-width="0.35"/>
<path d="M-36 286 H36 V296 Q36 300 32 300 H-32 Q-36 300 -36 296Z" fill="#f4f1d8" opacity="0.10"/>
<ellipse cx="0" cy="291" rx="30" ry="2.2" fill="#fff" opacity="0.12"/>
<g clip-path="url(#{prefix}glassclip)" filter="url(#{prefix}blur)">
<rect x="-29" y="60" width="3.2" height="236" fill="#fff" opacity="0.38"/>
<rect x="-23.5" y="90" width="1.1" height="200" fill="#fff" opacity="0.22"/>
<rect x="27" y="110" width="2.2" height="180" fill="#fff" opacity="0.20"/>
<rect x="-10" y="26" width="2" height="40" fill="#fff" opacity="0.4"/>
</g>
<g>{labels_svg}</g>
{collar_svg}
<path d="M-16.4 2 Q-16.4 0 -14.4 0 H14.4 Q16.4 0 16.4 2 V26 H-16.4Z" fill="url(#{prefix}cap)"/>
<rect x="-16.4" y="22.8" width="32.8" height="0.6" fill="url(#{prefix}foil_gold)"/>
<rect x="-16.4" y="0.8" width="32.8" height="0.35" fill="#fff" opacity="0.15"/>'''
    return body


def placed_label(lab, prefix, tx, ty):
    """Label on the bottle, with cylindrical shading clipped to its die-cut."""
    cut = geom_d(lab.shape)
    return (f'<g transform="translate({fmt(tx)} {fmt(ty)})">'
            f'<defs>{grad_defs(prefix + "L_")}</defs>'
            f'<g filter="url(#{prefix}lshadow)">{label_group(lab, prefix + "L_")}</g></g>'
            f'<g clip-path="url(#{prefix}lclip)"><rect x="-40" y="0" width="80" height="320" fill="url(#{prefix}shade)"/>'
            f'<rect x="-15.5" y="0" width="1.6" height="320" fill="#fff" opacity="0.07"/></g>'
            f'<defs><clipPath id="{prefix}lclip"><path clip-rule="evenodd" transform="translate({fmt(tx)} {fmt(ty)})" d="{cut}"/></clipPath>'
            f'<filter id="{prefix}lshadow" x="-10%" y="-10%" width="120%" height="120%"><feDropShadow dx="0.15" dy="0.25" stdDeviation="0.25" flood-opacity="0.45"/></filter></defs>')


def collar_mockup(prefix, lab):
    """Front projection of the wrap-around neck collar of concept III."""
    y_bot = 46.2
    y_top = y_bot - COLLAR_H
    e = 1.1
    def edge(y0, x_r):
        pts = []
        for i in range(81):
            th = -math.pi / 2 + math.pi * i / 80
            pts.append((x_r(y0) * math.sin(th), y0 + e * (math.cos(th) - 1)))
        return pts
    rr = lambda y: bottle_radius(y) + 0.15
    top = edge(y_top, rr)
    bot = edge(y_bot, rr)
    band = Polygon(top + bot[::-1])
    r_b = R_OUT - (R_OUT - R_IN) / 2 + COLLAR_CAP / 2
    gl, C, size = collar_glyphs(r_b)
    s = size / MAN6.upem
    yb0 = y_bot - (R_OUT - r_b)
    gold, ink = [], []
    for name, sc, adv, is_brand in gl:
        th = sc / C * 2 * math.pi
        if abs(th) > math.radians(78):
            continue
        r = rr(yb0)
        x = r * math.sin(th)
        y = yb0 + e * (math.cos(th) - 1)
        slope = math.degrees(math.atan2(-e * math.sin(th), r * math.cos(th)))
        t = Transform().translate(x, y).rotate(math.radians(slope)).scale(math.cos(th), 1).translate(-adv / 2, 0).scale(s, -s)
        (gold if is_brand else ink).append(MAN6.glyph(name, t))
    lines = []
    for off in (1.3, COLLAR_H - 1.3):
        pts = edge(y_top + off, rr)
        lines.append(LineString(pts[6:-6]).buffer(0.08))
    p = prefix + "C_"
    return (f'<path d="{geom_d(band)}" fill="#141312"/>'
            f'<path d="{geom_d(unary_union(lines))}" fill="url(#{prefix}foil_gold)"/>'
            f'<path d="{" ".join(ink)}" fill="{PAL["champagne"]}" opacity="0.9"/>'
            f'<path d="{" ".join(gold)}" fill="url(#{prefix}foil_gold)"/>'
            f'<path d="{geom_d(band)}" fill="url(#{prefix}collarshade)"/>'
            f'<defs><linearGradient id="{prefix}collarshade" gradientUnits="userSpaceOnUse" x1="-15.5" x2="15.5" y1="0" y2="0">'
            f'<stop offset="0" stop-color="#000" stop-opacity="0.7"/><stop offset="0.3" stop-color="#fff" stop-opacity="0.08"/>'
            f'<stop offset="0.5" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.75"/></linearGradient></defs>')


MOCK = {
    "foglia": dict(scene="stone", cap="#1b1f16", place=(0, 133)),
    "portico": dict(scene="travertine", cap="#10231a", place=(-33, 146)),
    "goccia": dict(scene="noir", cap="#151413", place=(0, 46.2)),
}


def build_mockup(lab, prefix="m_", vb="-70 -18 140 340", fname=None):
    cfg = MOCK[lab.key]
    tx, ty = cfg["place"]
    if lab.key == "goccia":
        # on the bottle we only see the ribbon below the collar; the collar is drawn in projection
        ribbon = Label(lab.key, lab.title, lab.base, lab.shape.intersection(box(-40, -0.4, 40, 200)))
        ribbon.el = [(l, d) for l, d in lab.el]
        ribbon.holes = []
        labels = placed_label(ribbon, prefix, tx, ty)
        collar = collar_mockup(prefix, lab)
    else:
        labels = placed_label(lab, prefix, tx, ty)
        collar = ""
    body = bottle_svg(prefix, cfg["scene"], cfg["cap"], labels, collar)
    x, y, w, h = map(float, vb.split())
    doc = svg_doc(vb, w, h, body)
    write(os.path.join(HERE, "mockup", fname or f"olife-{lab.key}-mockup.svg"), doc)
    return body


CLOSE = {"foglia": "-24 160 48 66", "portico": "-36 212 68 66", "goccia": "-25 24 50 62"}


def build_closeup(lab):
    cfg = MOCK[lab.key]
    tx, ty = cfg["place"]
    x, y, w, h = map(float, CLOSE[lab.key].split())
    # close-up re-uses the full bottle scene, cropped, with a raking light
    if lab.key == "goccia":
        ribbon = Label(lab.key, lab.title, lab.base, lab.shape.intersection(box(-40, -0.4, 40, 200)))
        ribbon.el = list(lab.el)
        labels = placed_label(ribbon, "c_", tx, ty)
        collar = collar_mockup("c_", lab)
    else:
        labels = placed_label(lab, "c_", tx, ty)
        collar = ""
    body = bottle_svg("c_", cfg["scene"], cfg["cap"], labels, collar)
    body += (f'<defs><linearGradient id="rake" gradientUnits="userSpaceOnUse" x1="{fmt(x)}" y1="{fmt(y)}" x2="{fmt(x+w)}" y2="{fmt(y+h)}">'
             f'<stop offset="0" stop-color="#fff2cf" stop-opacity="0.10"/><stop offset="0.5" stop-color="#fff" stop-opacity="0"/>'
             f'<stop offset="1" stop-color="#000" stop-opacity="0.25"/></linearGradient></defs>'
             f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" fill="url(#rake)"/>')
    write(os.path.join(HERE, "closeup", f"olife-{lab.key}-closeup.svg"), svg_doc(f"{fmt(x)} {fmt(y)} {fmt(w)} {fmt(h)}", w, h, body))


def build_lineup(labs):
    parts = []
    for i, lab in enumerate(labs):
        body = build_mockup(lab, prefix=f"l{i}_", vb="-70 -18 140 340", fname=f"_tmp_{lab.key}.svg")
        os.remove(os.path.join(HERE, "mockup", f"_tmp_{lab.key}.svg"))
        parts.append(f'<svg x="{i*140 - 70}" y="-18" width="140" height="340" viewBox="-70 -18 140 340">{body}</svg>')
    write(os.path.join(HERE, "mockup", "olife-lineup.svg"), svg_doc("-70 -18 420 340", 420, 340, "\n".join(parts)))


if __name__ == "__main__":
    labs = [concept_foglia(), concept_portico(), concept_goccia()]
    for lab in labs:
        build_print(lab)
        build_display(lab)
        build_mockup(lab)
        build_closeup(lab)
        b = lab.shape.bounds
        lab.meta["size"] = (round(b[2] - b[0], 1), round(b[3] - b[1], 1))
        print(lab.title, "→", lab.meta["size"], "mm,", sum(len(d) for _, d in lab.el) // 1024, "KB art")
    build_lineup(labs)
