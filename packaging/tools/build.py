"""Build the OLife extra-virgin olive oil label as fully outlined vector artwork.

Outputs (in packaging/):
  olife-label.svg        presentation render: olive board, die-cut label, paper grain, soft shadow
  olife-label-print.svg  flat print artwork: no effects, separate DIELINE layer
  olife-logo.svg         the OLife wordmark on its own

Every piece of type is converted to outlines (HarfBuzz shaping + fontTools glyph
outlines), so the SVGs need no fonts installed to render identically.
"""
import json, math, os, base64
import numpy as np
from scipy.ndimage import gaussian_filter1d
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from shapely.geometry import Polygon, Point
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
FONTS = os.path.join(ROOT, 'fonts')
T = json.load(open(os.path.join(HERE, 'traced.json')))
W, H = T['size']

# ------------------------------------------------------------------ palette
C = dict(
    board='#56533A', board_dark='#3E3C27',
    paper='#ECE2CD', paper_shade='#E2D5BC',
    ink='#3B3C22',                     # deep olive wordmark / type
    leaf='#3F4024',
    gold='#C4A158', gold_lo='#A8853A', gold_hi='#DCBE7C',
    olive_lo='#7C7334', olive_hi='#ADA25E',
)

def f(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.')

# ------------------------------------------------------------------ geometry helpers
def resample(p, step, closed):
    p = np.asarray(p, float)
    if closed:
        p = np.vstack([p, p[:1]])
    seg = np.hypot(*np.diff(p, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(int(s[-1] / step), 4)
    t = np.linspace(0, s[-1], n, endpoint=not closed)
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1)

def catmull(p, closed, tension=1 / 6):
    """Smooth path through points as cubic Béziers."""
    p = np.asarray(p, float)
    n = len(p)
    out = [f'M{f(p[0][0])},{f(p[0][1])}']
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = p[(i - 1) % n] if closed or i > 0 else p[0]
        p1, p2 = p[i], p[(i + 1) % n]
        p3 = p[(i + 2) % n] if closed or i + 2 < n else p[-1]
        c1 = p1 + (p2 - p0) * tension
        c2 = p2 - (p3 - p1) * tension
        out.append(f'C{f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(p2[0])},{f(p2[1])}')
    if closed:
        out.append('Z')
    return ''.join(out)

def poly_path(geom):
    """Shapely polygon(s) -> SVG path (dense polyline, sub-pixel segments)."""
    geoms = getattr(geom, 'geoms', [geom])
    d = []
    for g in geoms:
        for ring in [g.exterior, *g.interiors]:
            xy = np.asarray(ring.coords)[:-1]
            d.append('M' + 'L'.join(f'{f(x)},{f(y)}' for x, y in xy) + 'Z')
    return ''.join(d)

# ------------------------------------------------------------------ label silhouette
shape_paths = []
for s in T['shapes']:
    p = np.asarray(s, float)
    p = np.stack([gaussian_filter1d(p[:, 0], 2.2, mode='wrap'),
                  gaussian_filter1d(p[:, 1], 2.2, mode='wrap')], 1)
    shape_paths.append(catmull(resample(p, 7, True), True))
LABEL = ' '.join(shape_paths)

# ------------------------------------------------------------------ gold topographic lines
def line_path(pts, ext0, ext1):
    p = resample(pts, 3, False)
    p = np.stack([gaussian_filter1d(p[:, 0], 3, mode='nearest'),
                  gaussian_filter1d(p[:, 1], 3, mode='nearest')], 1)
    p = resample(p, 9, False)
    def extend(a, b, L):
        d = a - b
        d /= np.linalg.norm(d) + 1e-9
        return [a + d * L * k / 3 for k in (1, 2, 3)]
    if ext0:
        p = np.vstack([extend(p[0], p[3], 40)[::-1], p])
    if ext1:
        p = np.vstack([p, extend(p[-1], p[-4], 40)])
    return catmull(p, False)

GOLD_LINES = []
for pts, (d0, d1) in zip(T['lines'], T['line_end_edge_dist']):
    GOLD_LINES.append(line_path(pts, d0 < 30, d1 < 30))

# ------------------------------------------------------------------ type -> outlines
class Font:
    def __init__(self, fname):
        path = os.path.join(FONTS, fname)
        self.tt = TTFont(path)
        self.tt.flavor = None
        from io import BytesIO
        buf = BytesIO(); self.tt.save(buf)
        self.hbfont = hb.Font(hb.Face(buf.getvalue()))
        self.upem = self.tt['head'].unitsPerEm
        self.gs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()

    def shape(self, text, features=None, direction=None):
        b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
        if direction:
            b.direction = direction
        hb.shape(self.hbfont, b, features or {})
        return [(self.order[i.codepoint], p.x_advance, p.x_offset, p.y_offset)
                for i, p in zip(b.glyph_infos, b.glyph_positions)]

    def glyph_d(self, name, m):
        """Glyph outline under affine m=(a,b,c,d,e,f), font units -> page."""
        pen = SVGPathPen(self.gs, ntos=f)
        self.gs[name].draw(TransformPen(pen, m))
        return pen.getCommands()

    def advance(self, text, size, tracking=0, **kw):
        g = self.shape(text, **kw)
        return sum(a for _, a, _, _ in g) * size / self.upem + tracking * size * (len(g) - 1)

    def line(self, text, x, y, size, tracking=0.0, anchor='start', **kw):
        g = self.shape(text, **kw)
        s = size / self.upem
        total = sum(a for _, a, _, _ in g) * s + tracking * size * (len(g) - 1)
        if anchor == 'middle':
            x -= total / 2
        elif anchor == 'end':
            x -= total
        d = []
        for name, adv, xo, yo in g:
            d.append(self.glyph_d(name, (s, 0, 0, -s, x + xo * s, y - yo * s)))
            x += adv * s + tracking * size
        return ''.join(d), total

    def on_curve(self, text, curve, size, word_space=0.0, **kw):
        """Set a run along a parametric curve (array of points), centred on it."""
        g = [(n, a + (word_space * self.upem if n == 'space' else 0), xo, yo)
             for n, a, xo, yo in self.shape(text, **kw)]
        s = size / self.upem
        seg = np.hypot(*np.diff(curve, axis=0).T)
        arc = np.concatenate([[0], np.cumsum(seg)])
        total = sum(a for _, a, _, _ in g) * s
        pos = (arc[-1] - total) / 2
        d = []
        for name, adv, xo, yo in g:
            mid = pos + adv * s / 2
            i = min(np.searchsorted(arc, mid), len(curve) - 1)
            i = max(i, 1)
            P = curve[i - 1] + (curve[i] - curve[i - 1]) * ((mid - arc[i - 1]) / max(seg[i - 1], 1e-9))
            ang = math.atan2(*(curve[i] - curve[i - 1])[::-1])
            ca, sa = math.cos(ang), math.sin(ang)
            # glyph-local origin sits half an advance before the anchor point
            ox, oy = -adv * s / 2 + xo * s, -yo * s
            tx = P[0] + ox * ca - oy * sa
            ty = P[1] + ox * sa + oy * ca
            d.append(self.glyph_d(name, (s * ca, s * sa, s * sa, -s * ca, tx, ty)))
            pos += adv * s
        return ''.join(d)

garamond = Font('cormorant-garamond-latin-700-italic.woff2')
inter_m = Font('inter-latin-500-normal.woff2')
inter_r = Font('inter-latin-400-normal.woff2')
arabic = Font('noto-sans-arabic-arabic-400-normal.woff2')

# ------------------------------------------------------------------ the OLife mark
def drop_poly(cx, cy, r, h, n=160):
    """Oil drop: circular body (centre cx,cy radius r) rising to a fine tip h above."""
    pts = []
    for k in range(n + 1):                 # body: from right tangent point round the bottom
        a = -0.18 + (math.pi + 0.36) * k / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    def bez(p0, p1, p2, p3, m=60):
        return [tuple((1 - t) ** 3 * np.array(p0) + 3 * (1 - t) ** 2 * t * np.array(p1)
                      + 3 * (1 - t) * t * t * np.array(p2) + t ** 3 * np.array(p3))
                for t in np.linspace(0, 1, m)[1:]]
    L, R = pts[-1], pts[0]
    tip = (cx, cy - h)
    pts += bez(L, (L[0] + 0.5, L[1] - r * 0.75), (cx - r * 0.32, cy - h * 0.62), tip)
    pts += bez(tip, (cx + r * 0.32, cy - h * 0.62), (R[0] - 0.5, R[1] - r * 0.75), R)
    return Polygon(pts)

def ellipse(cx, cy, rx, ry, rot=0, n=720):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    p = Polygon(np.stack([cx + rx * np.cos(t), cy + ry * np.sin(t)], 1))
    return affinity.rotate(p, rot, origin=(cx, cy)) if rot else p

# O: oversized, near-circular ring; thick/thin contrast on a vertical stress,
# opened at the base where the oil drop falls from it.
O_CX, O_CY = 511, 296.5
outer = ellipse(O_CX, O_CY, 81, 69.5)
inner = ellipse(O_CX, O_CY - 2.5, 55.5, 63)
ring = outer.difference(inner)
DROP = drop_poly(513, 389, 20, 55)
wedge = Polygon([(513 - 44, 318), (513 + 44, 318), (513, 405)])
ring = ring.difference(wedge)
# keep only the two big arcs of the ring (drop any slivers the cut leaves)
geoms = sorted(getattr(ring, 'geoms', [ring]), key=lambda g: -g.area)
from shapely.ops import unary_union
O_RING = unary_union([g for g in geoms if g.area > 50]).simplify(0.05)

# L: calligraphic capital, hairline entry stroke at top, long swash foot
L_PATH = (
    'M613,265'
    'C622,257 634,246 647.5,235'               # hairline entry up to the head of the stem
    'C644,262 635,316 628.5,352'               # right edge of the stem
    'C650,358 680,363 702,364'                 # swash, upper edge, running right
    'C711,364.5 718,365 724,363.5'             # into the tail
    'C717,372 703,380.5 684,381'               # underside of the tail
    'C656,382 627,371.5 598,372'
    'C580,372.5 566,377 552,385.5'             # thin left entry of the swash
    'C565,372 583,363.5 604.5,359.5'
    'C609,329 619,285 630,253.5'             # left edge of the stem
    'C625,257 619,261 613,265Z'
)

# ife: Cormorant Garamond Italic, outlined
IFE_SIZE = 150
ife_d, ife_w = garamond.line('ife', 640, 352.5, IFE_SIZE, tracking=-0.012)

# olive branch growing out of the L: twig, three lanceolate leaves, one olive
def leaf(base, tip, width, bend=0.0):
    b, t = np.array(base, float), np.array(tip, float)
    v = t - b; L = np.linalg.norm(v); u = v / L; nrm = np.array([-u[1], u[0]])
    mid = b + v * 0.45 + nrm * bend * L
    a1 = b + v * 0.18 + nrm * width * 0.9 + nrm * bend * L * 0.6
    a2 = b + v * 0.62 + nrm * width + nrm * bend * L
    c1 = b + v * 0.18 - nrm * width * 0.9 + nrm * bend * L * 0.6
    c2 = b + v * 0.62 - nrm * width + nrm * bend * L
    P = lambda p: f'{f(p[0])},{f(p[1])}'
    body = f'M{P(b)}C{P(a1)} {P(a2)} {P(t)}C{P(c2)} {P(c1)} {P(b)}Z'
    vein_end = b + v * 0.82 + nrm * bend * L * 0.7
    vein = f'M{P(b + v * 0.12)}Q{P(mid)} {P(vein_end)}'
    return body, vein

TWIG = ('M597,268.5C610,253 626.5,236 642,222C654,211.5 666,205 679,201'
        'C668,208.5 656,216 645.5,225.5C630.5,239 613,255.5 597,268.5Z')
LEAVES = [leaf((617, 246), (632.5, 173), 7.6, 0.03),
          leaf((642, 223), (717, 153), 13.5, -0.05),
          leaf((659, 211), (732, 206.5), 10.5, -0.05)]
OLIVE_STEM = 'M651,224.5C659,222 668,223 674,228.5'
OLIVE = dict(cx=671.5, cy=240.5, rx=21, ry=15.5, rot=20)

DROP_HL = [('M502.5,379C499,387 499.5,397 505,403.5', .9, 2.4),     # (path, opacity, width)
           ('M524.5,397C523.5,401 521,404 518,405.5', .75, 1.6)]
def olive_hl(o):
    return (f'M{o["cx"]-9},{o["cy"]-9.5}C{o["cx"]-3},{o["cy"]-13} {o["cx"]+8},{o["cy"]-12} '
            f'{o["cx"]+13},{o["cy"]-5}')

def logo_group(stroke_halo=False):
    g = []
    g.append(f'<path d="{poly_path(O_RING)}" fill="{C["ink"]}"/>')
    g.append(f'<path d="{L_PATH}" fill="{C["ink"]}"/>')
    g.append(f'<clipPath id="ifeClip"><rect x="600" y="100" width="250" height="276"/></clipPath>')
    g.append(f'<path d="{ife_d}" fill="{C["ink"]}" clip-path="url(#ifeClip)"/>')
    g.append(f'<path d="{TWIG}" fill="{C["leaf"]}"/>')
    g.append(f'<path d="{OLIVE_STEM}" fill="none" stroke="{C["leaf"]}" stroke-width="2" stroke-linecap="round"/>')
    for body, vein in LEAVES:
        g.append(f'<path d="{body}" fill="url(#leafGrad)"/>')
        g.append(f'<path d="{vein}" fill="none" stroke="#C9C39A" stroke-opacity=".55" stroke-width=".9" stroke-linecap="round"/>')
    o = OLIVE
    g.append(f'<g transform="rotate({o["rot"]} {o["cx"]} {o["cy"]})">'
             f'<ellipse cx="{o["cx"]}" cy="{o["cy"]}" rx="{o["rx"]}" ry="{o["ry"]}" fill="url(#oliveGrad)"/>'
             f'<path d="{olive_hl(o)}" '
             f'fill="none" stroke="#F3EBCF" stroke-opacity=".85" stroke-width="2.2" stroke-linecap="round"/>'
             f'<circle cx="{o["cx"]+15}" cy="{o["cy"]+6}" r="1.2" fill="#F3EBCF" opacity=".7"/></g>')
    g.append(f'<path d="{poly_path(DROP)}" fill="url(#dropGrad)"/>')
    for d, op, w in DROP_HL:
        g.append(f'<path d="{d}" fill="none" stroke="#FBF3DC" stroke-opacity="{op}" '
                 f'stroke-width="{w}" stroke-linecap="round"/>')
    return '\n'.join(g)

# ------------------------------------------------------------------ typography on the label
ink_type = []
d, _ = inter_m.line('EXTRA VIRGIN', 399, 722.5, 30.5, tracking=0.016); ink_type.append(d)
d, _ = inter_m.line('OLIVE OIL', 399, 758.5, 30.5, tracking=0.03); ink_type.append(d)
def le_line(font, before, after, x, y, size, tracking=0.0):
    """Text with a '≤' between before and after (the fonts have no ≤ glyph): a '<' with a rule under it."""
    d1, w1 = font.line(before, x, y, size, tracking=tracking)
    lt_x = x + w1 + tracking * size
    d2, w2 = font.line('<', lt_x, y - size * 0.1, size, tracking=tracking)
    lsb = size * 0.09; wb = font.advance('<', size) - 2 * lsb
    t = size * 0.075
    y0 = y + size * 0.03
    bar = f'M{f(lt_x + lsb)},{f(y0)}H{f(lt_x + lsb + wb)}V{f(y0 + t)}H{f(lt_x + lsb)}Z'
    d3, _ = font.line(after, lt_x + w2 + tracking * size, y, size, tracking=tracking)
    return d1 + d2 + bar + d3
d, _ = inter_r.line('ACIDITY < 0.8%', 397.5, 799.5, 20.5, tracking=0.035); ink_type.append(d)   # client: less than 0.8%
FOOT = 'SINAI, EGYPT • 1L'
foot_size = 18 * 189 / inter_r.advance(FOOT, 18, tracking=0.04)
d, _ = inter_r.line(FOOT, 587.5, 1192, foot_size, tracking=0.04, anchor='middle'); ink_type.append(d)
INK_TYPE = ''.join(ink_type)
TYPE_BLOCK, TYPE_FOOT = ''.join(ink_type[:3]), ink_type[3]   # used separately by print_pdf.py

# Arabic tagline on a gentle rising curve
def quad(p0, p1, p2, n=400):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t ** 2 * np.array(p2)
TAG_CURVE = quad((446, 1072), (630, 1006), (852, 866))
TAGLINE, TAG_SIZE, TAG_SPACE = 'من أرض مباركة لحياة مباركة', 40, 0.16

# The slogan as the client's chosen calligraphy "3a" (from the slogan studies): Reem Kufi 500, minimal tashkeel,
# two phrases with a foil diamond between them; letters in ink, tashkeel marks and diamond in gold foil.
KUFI_FILE = 'ReemKufi-500.ttf'
if not os.path.exists(os.path.join(FONTS, KUFI_FILE)):          # static instance of the variable font (OFL)
    from fontTools.varLib import instancer
    _vf = TTFont(os.path.join(FONTS, 'ReemKufi-wght.ttf'))
    instancer.instantiateVariableFont(_vf, {'wght': 500}, inplace=True)
    _vf.save(os.path.join(FONTS, KUFI_FILE))
kufi = Font(KUFI_FILE)
SLOGAN_3A = ('من أرضٍ مباركة', 'لحياةٍ مباركة')
SLOGAN_GAP = 110 / 84                                            # gap between phrases, in em (as in 3a)

def slogan_width(size):
    return (kufi.advance(SLOGAN_3A[0], size) + kufi.advance(SLOGAN_3A[1], size) + SLOGAN_GAP * size)

def slogan_on_curve(curve, size):
    """Lay 3a along a curve drawn left to right (the first phrase reads first, so it sits on the right).
    Returns (ink path, gold path)."""
    curve = np.asarray(curve, float)
    seg = np.hypot(*np.diff(curve, axis=0).T); arc = np.concatenate([[0], np.cumsum(seg)])
    s = size / kufi.upem
    def at(dist):
        i = int(np.clip(np.searchsorted(arc, dist), 1, len(curve) - 1))
        P = curve[i - 1] + (curve[i] - curve[i - 1]) * ((dist - arc[i - 1]) / max(seg[i - 1], 1e-9))
        return P, math.atan2(*(curve[i] - curve[i - 1])[::-1])
    ink, gold = [], []
    pos = (arc[-1] - slogan_width(size)) / 2
    def shaped(text):                                            # glyphs + whether each comes from a haraka
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        hb.shape(kufi.hbfont, buf, {})
        return [(kufi.order[i.codepoint], p.x_advance, p.x_offset, p.y_offset, '\u064b' <= text[i.cluster] <= '\u0652')
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
    def run(text, pos):
        for name, adv, xo, yo, haraka in shaped(text):
            mid = pos + adv * s / 2
            P, ang = at(mid); ca, sa = math.cos(ang), math.sin(ang)
            ox, oy = -adv * s / 2 + xo * s, -yo * s
            d = kufi.glyph_d(name, (s * ca, s * sa, s * sa, -s * ca, P[0] + ox * ca - oy * sa, P[1] + ox * sa + oy * ca))
            (gold if haraka else ink).append(d)
            pos += adv * s
        return pos
    pos = run(SLOGAN_3A[1], pos)
    P, ang = at(pos + SLOGAN_GAP * size / 2)                     # diamond, 26/84 em above the baseline
    nx, ny = math.sin(ang), -math.cos(ang)
    cx, cy = P[0] + nx * size * 26 / 84, P[1] + ny * size * 26 / 84
    r = size * 7 / 84 * math.sqrt(2)
    pts = [(cx + r * math.cos(ang + k * math.pi / 2), cy + r * math.sin(ang + k * math.pi / 2)) for k in range(4)]
    gold.append('M' + 'L'.join(f'{f(x)},{f(y)}' for x, y in pts) + 'Z')
    run(SLOGAN_3A[0], pos + SLOGAN_GAP * size)
    return ''.join(ink), ''.join(gold)

SLOGAN_SIZE = TAG_SIZE * (arabic.advance(TAGLINE, TAG_SIZE) + TAGLINE.count(' ') * TAG_SPACE * TAG_SIZE) / slogan_width(TAG_SIZE)
ARABIC_INK, ARABIC_GOLD = slogan_on_curve(TAG_CURVE, SLOGAN_SIZE)

# four-point star
def star(cx, cy, rx, ry, w):
    return (f'M{cx},{cy-ry}C{cx+w*0.35},{cy-w*1.2} {cx+w*1.2},{cy-w*0.35} {cx+rx},{cy}'
            f'C{cx+w*1.2},{cy+w*0.35} {cx+w*0.35},{cy+w*1.2} {cx},{cy+ry}'
            f'C{cx-w*0.35},{cy+w*1.2} {cx-w*1.2},{cy+w*0.35} {cx-rx},{cy}'
            f'C{cx-w*1.2},{cy-w*0.35} {cx-w*0.35},{cy-w*1.2} {cx},{cy-ry}Z')
STAR = star(596, 1124, 20.5, 27, 3.9)
SPARK = ''.join(star(596 + 5.5 * dx, 1124 + 5.5 * dy, 2.2, 2.2, 0.7) for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)))

# the client's olive tree (traced into tools/tree.json) replaces the star above the footer
TREE_CX, TREE_TOP, TREE_H = 596, 1072, 82
TREE_OLIVE = '#8E9F4E'                                   # olive green, lighter than the ink
TREE_OLIVE_STROKE = 5                                    # in tree units
def _tree():
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tree.json')))
    k = TREE_H / T['h']; x0 = TREE_CX - T['w'] * k / 2
    nums = iter(float(v) for v in __import__('re').findall(r'-?\d*\.?\d+', T['d']))
    def xy(m):
        x, y = float(m.group(1)), float(m.group(2))
        return f'{x0 + x * k:.2f},{TREE_TOP + y * k:.2f}'
    d = __import__('re').sub(r'(-?\d*\.?\d+)[ ,](-?\d*\.?\d+)', xy, T['d'])
    r = T['olive_r'] * 1.9
    olives = []
    for x, y, a in T['olives']:
        e = affinity.rotate(affinity.scale(Point(x, y).buffer(1, 32), r * .8, r), a, origin=(x, y))
        e = affinity.translate(affinity.scale(e, k, k, origin=(0, 0)), x0, TREE_TOP)
        olives.append('M' + 'L'.join(f'{px:.2f},{py:.2f}' for px, py in list(e.exterior.coords)[:-1]) + 'Z')
    return d, ''.join(olives), TREE_OLIVE_STROKE * k
TREE_D, TREE_OLIVES_D, TREE_OLIVE_W = _tree()

# ------------------------------------------------------------------ assemble
DEFS = f'''
  <linearGradient id="goldFoil" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{C['gold_hi']}"/>
    <stop offset=".35" stop-color="{C['gold']}"/>
    <stop offset=".7" stop-color="{C['gold_lo']}"/>
    <stop offset="1" stop-color="{C['gold']}"/>
  </linearGradient>
  <linearGradient id="goldLine" gradientUnits="userSpaceOnUse" x1="150" y1="150" x2="950" y2="1100">
    <stop offset="0" stop-color="{C['gold_hi']}"/>
    <stop offset=".4" stop-color="{C['gold']}"/>
    <stop offset=".75" stop-color="#C9AA68"/>
    <stop offset="1" stop-color="{C['gold_lo']}"/>
  </linearGradient>
  <linearGradient id="dropGrad" x1="0" y1="0" x2=".4" y2="1">
    <stop offset="0" stop-color="#9E8040"/>
    <stop offset=".55" stop-color="#B99A57"/>
    <stop offset="1" stop-color="#CDB173"/>
  </linearGradient>
  <radialGradient id="oliveGrad" cx=".38" cy=".32" r=".8">
    <stop offset="0" stop-color="{C['olive_hi']}"/>
    <stop offset=".6" stop-color="#8F8644"/>
    <stop offset="1" stop-color="{C['olive_lo']}"/>
  </radialGradient>
  <linearGradient id="leafGrad" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0" stop-color="#3A3B20"/>
    <stop offset="1" stop-color="#4C4C2C"/>
  </linearGradient>
  <clipPath id="labelClip"><path d="{LABEL}"/></clipPath>
'''

def label_art(gold_fill='url(#goldFoil)', line_fill='url(#goldLine)'):
    lines = '\n'.join(f'<path d="{d}"/>' for d in GOLD_LINES)
    return f'''
  <g id="topography" clip-path="url(#labelClip)" fill="none" stroke="{line_fill}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
{lines}
  </g>
  <g id="logo">
{logo_group()}
  </g>
  <g id="type" fill="{C['ink']}">
    <path d="{INK_TYPE}"/>
    <path d="{ARABIC_INK}"/>
  </g>
  <g id="tree">
    <path d="{TREE_D}" fill="{C['ink']}" fill-rule="evenodd"/>
    <path d="{TREE_OLIVES_D}" fill="{TREE_OLIVE}" stroke="{C['ink']}" stroke-width="{TREE_OLIVE_W:.2f}"/>
  </g>
  <g id="gold-foil" fill="{gold_fill}">
    <path d="{ARABIC_GOLD}"/>
  </g>'''

presentation = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<title>OLife — Extra Virgin Olive Oil label</title>
<defs>{DEFS}
  <radialGradient id="boardGrad" cx=".5" cy=".45" r=".75">
    <stop offset="0" stop-color="{C['board']}"/>
    <stop offset="1" stop-color="{C['board_dark']}"/>
  </radialGradient>
  <linearGradient id="paperLight" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#F1E8D5"/>
    <stop offset=".55" stop-color="{C['paper']}"/>
    <stop offset="1" stop-color="{C['paper_shade']}"/>
  </linearGradient>
  <filter id="boardGrain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4" result="n"/>
    <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .09 0"/>
    <feComposite in2="SourceGraphic" operator="in"/>
  </filter>
  <filter id="paperGrain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency="1.1 .8" numOctaves="3" seed="11" result="n"/>
    <feDiffuseLighting in="n" lighting-color="#fff" surfaceScale="1.1" result="lit">
      <feDistantLight azimuth="235" elevation="58"/>
    </feDiffuseLighting>
    <feColorMatrix in="lit" type="matrix" values="0 0 0 0 .35  0 0 0 0 .3  0 0 0 0 .2  -.9 -.9 -.9 0 2.45" result="g"/>
    <feComposite in="g" in2="SourceGraphic" operator="in"/>
  </filter>
  <filter id="dieShadow" x="-10%" y="-10%" width="120%" height="120%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="9"/>
    <feOffset dx="5" dy="9" result="b"/>
    <feFlood flood-color="#1b1a0e" flood-opacity=".55"/>
    <feComposite in2="b" operator="in" result="s1"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="2"/>
    <feOffset dx="1.5" dy="2.5" result="b2"/>
    <feFlood flood-color="#1b1a0e" flood-opacity=".45"/>
    <feComposite in2="b2" operator="in" result="s2"/>
    <feMerge><feMergeNode in="s1"/><feMergeNode in="s2"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
<rect width="{W}" height="{H}" fill="url(#boardGrad)"/>
<rect width="{W}" height="{H}" fill="#000" filter="url(#boardGrain)"/>
<g id="label">
  <path d="{LABEL}" fill="url(#paperLight)" filter="url(#dieShadow)"/>
  <path d="{LABEL}" fill="#000" filter="url(#paperGrain)" opacity=".22"/>
  <path d="{LABEL}" fill="none" stroke="#FBF6EA" stroke-opacity=".55" stroke-width="1.2"/>
{label_art()}
</g>
</svg>
'''

print_art = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<title>OLife — label print artwork (flat, outlined)</title>
<defs>{DEFS}</defs>
<g id="background"><rect width="{W}" height="{H}" fill="{C['board']}"/></g>
<g id="substrate"><path d="{LABEL}" fill="{C['paper']}"/></g>
<g id="artwork">{label_art()}</g>
<g id="DIELINE"><path d="{LABEL}" fill="none" stroke="#EC008C" stroke-width="1"/></g>
</svg>
'''

lx0, ly0, lw, lh = 410, 130, 360, 300
logo_only = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lx0} {ly0} {lw} {lh}" width="{lw*2}" height="{lh*2}">
<title>OLife wordmark</title>
<defs>{DEFS}</defs>
<rect x="{lx0}" y="{ly0}" width="{lw}" height="{lh}" fill="{C['paper']}"/>
{logo_group()}
</svg>
'''

if __name__ == '__main__':
    for name, svg in [('olife-label.svg', presentation), ('olife-label-print.svg', print_art),
                      ('olife-logo.svg', logo_only)]:
        open(os.path.join(ROOT, name), 'w').write(svg)
        print('wrote', name, f'{len(svg)/1024:.0f} KB')
