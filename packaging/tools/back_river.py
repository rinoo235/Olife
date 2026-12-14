"""Back-label options in the "river" style: a leaf break in the die-cut, a fine-line branch across the crown, a channel cut
through the label that opens into a pool holding a foil drop, contours along its banks, micro-text on the lower bank,
and a two-column "press" (nutrition, details, coding window, volume, barcode) below.

  python3 tools/build.py && python3 tools/back_river.py [slug]
writes back/river-<a|b|c|d>-<slug>.svg + .png and back/olife-back-river-<slug>.png (the front plus the four, to scale,
on a dark ground so the cuts read).

Units are 0.1 mm. Every text is outlined; colours use the base roles and are recoloured to the colourway at the end.
Copy in [brackets] is placeholder; story and tasting copy are drafts; nutrition values are typical and must be
confirmed by the producer's lab.
"""
import os, sys, subprocess, math, json
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from skimage import measure
from shapely.geometry import Polygon, LineString, MultiLineString, box, Point
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B
import colorways as CW
import back_label as BL

SLUG = sys.argv[1] if len(sys.argv) > 1 else 'eucalyptus'
_, PAL_NAME, PAL = CW.ALL[SLUG]
OUT = BL.OUT
W, H = 750, 1700                                     # 75 x 170 mm, same as the front
BL.W, BL.H = W, H                                    # the shared flow / chord helpers read these
f = B.f
BASE = CW.BASE
PAPER, INK, GOLD = BASE['paper'], BASE['ink'], BASE['gold']
SHADE, RIM = BASE['paper_lo'], BASE['rim']           # blind deboss: a shade line with a light rim beside it
M = 46                                               # side margin

serif = B.Font('cormorant-garamond-latin-500-normal.woff2')
serif_b = B.Font('cormorant-garamond-latin-600-normal.woff2')
serif_i = B.Font('cormorant-garamond-latin-600-italic.woff2')
inter_m, inter_r = B.inter_m, B.inter_r
ar_m, ar_r = BL.ar_m, BL.ar_r
cr, soften, path_of, lines_d = BL.cr, BL.soften, BL.path_of, BL.lines_d

# ---------------------------------------------------------------- copy
# Product facts are the client's own (reference/olife-back-facts.png): early harvest, Sinai (the client asked to drop "North"), harvest season 2026,
# acidity less than 0.8%, harvested and packed by OLife (client, Dec 2026), bottling date November 2026, best within 18 months,
# US-style nutrition facts per 1 tbsp (14 g). Only the two story lines are draft marketing copy.
EN_STORY = ("From the blessed land of Sinai: early-harvest olives, cold pressed into a fresh, fruity "
            "extra virgin olive oil.")
AR_STORY = ("من طبيعة سيناء المميزة، يُقطف زيتوننا في بداية موسم الحصاد ويُعصر على البارد بعناية. "
            "لتكشف كل قطرة عن نكهة فاكهية طازجة، مستوحاة من خير الأرض.")   # the client's own Arabic copy
AR_NAME = ('زيت زيتون', 'بكر ممتاز')
SUBHEAD = ['Early Harvest', 'Sinai', 'Egypt']
NET_EN, NET_AR = '1 L', '١ لتر'                     # 1 L confirmed by the client
R_POOL = 84
DETAILS = [
    ('STORAGE', 'طريقة الحفظ', 'Store in a cool, dry place away from light and direct sunlight. Close tightly after use.',
     'يحفظ في مكان بارد وجاف بعيداً عن الضوء وأشعة الشمس المباشرة، يُغلق جيداً بعد الاستعمال', False),
    ('ORIGIN', 'بلد المنشأ', 'Land of Sinai, Egypt. Harvested and packed by OLife.', 'أرض سيناء، مصر، حصاد وتعبئة أو لايف', False),
]
# Quality analysis: (EN name, AR name, EN value, AR value, confirmed). Acidity and peroxide from Agri-Lab certificate
# A 7590/2026 (reference/agri-lab-coa-a7590-2026.jpg: acid value 0.76 g/100g, peroxide 3.35 meq O2/kg). Polyphenols 420 mg/kg
# as given by the client (not on that certificate). Unconfirmed figures would show
# until then they show '??' on a highlight so they cannot be mistaken for real figures.
QUALITY = [
    ('Acidity', 'الحموضة', ('< 0.8%',), 'أقل من ٠٫٨٪', True),
    ('Peroxide value', 'رقم البيروكسيد', ('3.35', ' meq O', '2', '/kg'), '٣٫٣٥ ملي مكافئ لكل كجم', True),
    ('Polyphenols', 'البوليفينولات', ('420', ' mg/kg'), '٤٢٠ ملجم لكل كجم', True),   # client's figure
]
MICRO_EN = 'EARLY HARVEST · SINAI, EGYPT · SEASON 2026'
MICRO_AR = 'حصاد مبكر ‐ سيناء   موسم ٢٠٢٦'
# US Nutrition Facts, per serving (client's values): (name, amount, %DV, indent, bold name)
NUTRITION = [('Total Fat', '14g', '18%', 0, True),
             ('Saturated Fat', '2g', '10%', 1, False),
             ('Trans Fat', '0g', '', 1, False),
             ('Polyunsaturated Fat', '1.4g', '', 1, False),
             ('Monounsaturated Fat', '10.3g', '', 1, False),
             ('Cholesterol', '0mg', '0%', 0, True),
             ('Sodium', '0mg', '0%', 0, True),
             ('Total Carbohydrate', '0g', '0%', 0, True),
             ('Dietary Fiber', '0g', '0%', 1, False),
             ('Total Sugars', '0g', '', 1, False),
             ('Includes 0g Added Sugars', '', '0%', 2, False),
             ('Protein', '0g', '', 0, True)]
MICROS = [('Vitamin D 0mcg', '0%', 'Calcium 0mg', '0%'), ('Iron 0mg', '0%', 'Potassium 0mg', '0%')]
FOOTNOTE = ('*The % Daily Value (DV) tells you how much a nutrient in a serving of food contributes to a daily diet. '
            '2,000 calories a day is used for general nutrition advice, but calorie needs vary.')
inter_b = B.Font('inter-latin-700-normal.woff2')
inter_s = B.Font('inter-latin-600-normal.woff2')

# ---------------------------------------------------------------- drawing state
class Art:
    def __init__(self):
        self.ink, self.gold, self.paper, self.el = [], [], [], []   # filled outlines + free SVG elements
    def text(self, font, s, x, y, size, color='ink', **kw):
        d, w = font.line(s, x, y, size, **kw)
        getattr(self, color).append(d)
        return w
    def stroke(self, d, color=INK, w=1.7, extra=''):
        self.el.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" '
                       f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')

def pts_d(p, closed=False):
    return 'M' + 'L'.join(f'{f(x)},{f(y)}' for x, y in p) + ('Z' if closed else '')

def bez(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.asarray, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3

def leaf_pts(base, tip, width, bend=0.0, n=40):
    b, t = np.array(base, float), np.array(tip, float)
    v = t - b; L = np.linalg.norm(v); u = v / L; nr = np.array([-u[1], u[0]])
    k = nr * bend * L
    side = lambda s: bez(b, b + v * .2 + s * nr * width * .95 + k * .6, b + v * .62 + s * nr * width + k, t, n)
    return np.vstack([side(1), side(-1)[::-1][1:]]), (b, t, u, nr, k, L)

def leaf_veins(geo, pairs=5, length=.55):
    b, t, u, nr, k, L = geo
    rib = bez(b + (t - b) * .04, b + (t - b) * .35 + k * .6, b + (t - b) * .7 + k, b + (t - b) * .93, 30)
    out = [pts_d(rib)]
    for i in range(pairs):
        s = .16 + i * (.66 / pairs)
        p = rib[int(s * 29)]
        for sg in (1, -1):
            q = p + u * L * .14 + sg * nr * L * .1 * length * 1.6 * (1 - s * .5)
            out.append(pts_d(bez(p, p + u * L * .03 + sg * nr * L * .03, q - u * L * .03, q, 10)))
    return ''.join(out)

def branch(art, stem_pts, leaves, olives, w=1.7):
    """Fine-line olive branch: an inked stem, outlined leaves with a midrib, foil olives."""
    stem = cr(stem_pts, 30)
    art.stroke(pts_d(stem), w=w * 1.25)
    seg = np.hypot(*np.diff(stem, axis=0).T); arc = np.r_[0, np.cumsum(seg)]
    at = lambda t: np.array([np.interp(t * arc[-1], arc, stem[:, 0]), np.interp(t * arc[-1], arc, stem[:, 1])])
    def tangent(t):
        d = at(min(t + .01, 1)) - at(max(t - .01, 0)); return d / np.linalg.norm(d)
    for t, side, length, ang in leaves:              # leaves lean toward the stem's end
        p = at(t); u = tangent(t); nr = np.array([-u[1], u[0]]) * side
        a = math.radians(ang); dirv = u * math.cos(a) + nr * math.sin(a)
        poly, geo = leaf_pts(p, p + dirv * length, length * .17, bend=-.06 * side)
        art.stroke(pts_d(poly, True), w=w)
        b_, t_, *_ = geo
        art.stroke(pts_d(bez(b_, b_ + (t_ - b_) * .3, b_ + (t_ - b_) * .6, b_ + (t_ - b_) * .86, 12)), w=w * .7)
    for t, dx, dy, rx, ry, rot in olives:
        p = at(t); c = p + np.array([dx, dy])
        art.stroke(pts_d(bez(p, p + (c - p) * .3 + [3, 0], p + (c - p) * .7, c - (c - p) / np.linalg.norm(c - p) * ry * .9, 10)), w=w)
        art.el.append(f'<ellipse cx="{f(c[0])}" cy="{f(c[1])}" rx="{rx}" ry="{ry}" '
                      f'transform="rotate({rot} {f(c[0])} {f(c[1])})" fill="url(#goldFoil)"/>')

def on_curve(font, text, curve, size, tracking=0.0, fit=None):
    """Glyphs along a curve (left to right), centred; shrinks to `fit` x curve length if needed."""
    curve = np.asarray(curve)
    seg = np.hypot(*np.diff(curve, axis=0).T); arc = np.r_[0, np.cumsum(seg)]
    g = font.shape(text) if not hasattr(font, 'font') else font.font.shape(font._fix(text))
    fnt = font.font if hasattr(font, 'font') else font
    total = lambda sz: sum(a for _, a, _, _ in g) * sz / fnt.upem + tracking * sz * (len(g) - 1)
    if fit and total(size) > fit * arc[-1]:
        size *= fit * arc[-1] / total(size)
    s = size / fnt.upem
    pos = (arc[-1] - total(size)) / 2
    d = []
    for name, adv, xo, yo in g:
        mid = pos + adv * s / 2
        i = int(np.clip(np.searchsorted(arc, mid), 1, len(curve) - 1))
        P = curve[i - 1] + (curve[i] - curve[i - 1]) * ((mid - arc[i - 1]) / max(seg[i - 1], 1e-9))
        a = math.atan2(*(curve[i] - curve[i - 1])[::-1]); ca, sa = math.cos(a), math.sin(a)
        ox, oy = -adv * s / 2 + xo * s, -yo * s
        d.append(fnt.glyph_d(name, (s * ca, s * sa, s * sa, -s * ca, P[0] + ox * ca - oy * sa, P[1] + ox * sa + oy * ca)))
        pos += adv * s + tracking * size
    return ''.join(d)

# ---------------------------------------------------------------- geometry of one option
def outline(top, bottom, leaf):
    """Body (top edge curve, straight sides, curved bottom) united with the die-cut leaf."""
    tp, bt = cr(top, 30), cr(bottom, 30)
    body = Polygon([tuple(p) for p in tp] + [tuple(p) for p in bt[::-1]])
    body = soften(body.intersection(box(0, -100, W, H)), r=58, r_in=20)
    lp, geo = leaf_pts(*leaf)
    shape = soften(unary_union([body, Polygon(lp).buffer(0)]), r=4, r_in=26)
    return shape.intersection(box(0, 0, W, H)), geo

def channel(curves, pool, R):
    """Cut: a band 3.4 to 4.2 mm wide along each curve, opening into a round pool."""
    parts = [Point(pool).buffer(R, 96)]
    for k, pts in enumerate(curves):
        c = cr(pts, 40)
        n = len(c)
        d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
        nr = np.stack([-d[:, 1], d[:, 0]], 1)
        w = 17 + 4 * np.sin(np.linspace(0, math.pi * 1.6, n) + k * 1.3)
        parts.append(Polygon(np.vstack([c + nr * w[:, None], (c - nr * w[:, None])[::-1]])).buffer(0))
    return unary_union(parts)

def field_lines(art, cut, pieces, lower_side, seed):
    """Bank contours from a softly perturbed distance-to-the-cut field: two blind-debossed lines on each bank,
    and one foil line on the lower (grove) bank."""
    st = 3
    ys, xs = np.mgrid[0:H + 1:st, 0:W + 1:st].astype(float)
    dist = shapely.distance(cut, shapely.points(xs.ravel(), ys.ravel())).reshape(xs.shape)
    rng = np.random.default_rng(seed)
    noise = gaussian_filter(rng.normal(size=xs.shape), 22); noise /= noise.std()
    def lines(levels, amp, mask):
        out = []
        for lv in levels:
            for c in measure.find_contours(dist + amp * noise, lv):
                p = np.stack([c[:, 1] * st, c[:, 0] * st], 1)
                if len(p) > 6:
                    p = np.stack([gaussian_filter(p[:, 0], 3, mode='nearest'),
                                  gaussian_filter(p[:, 1], 3, mode='nearest')], 1)
                    out.append(LineString(p))
        return MultiLineString(out).intersection(mask) if out else MultiLineString()
    inner = pieces.buffer(-6)
    for lv, amp in ((13, 2.5), (25, 5)):
        d = lines([lv], amp, inner)
        art.el.append(f'<path d="{lines_d(d)}" fill="none" stroke="{RIM}" stroke-width="2.2" transform="translate(0,1.6)"/>')
        art.el.append(f'<path d="{lines_d(d)}" fill="none" stroke="{SHADE}" stroke-width="1.9" stroke-opacity=".9"/>')
        art.el.append(f'<path d="{lines_d(d)}" fill="none" stroke="{INK}" stroke-width="1.1" stroke-opacity=".16"/>')
    d = lines([40], 3.5, inner.intersection(lower_side))
    art.el.append(f'<path d="{lines_d(d)}" fill="none" stroke="url(#goldLine)" stroke-width="1.9" stroke-linecap="round"/>')
    return dist

def bank_curve(dist, level, region, avoid):
    """The longest stretch of the iso-distance line `level` inside region, outside avoid, ordered left to right."""
    st = 3
    best = None
    for c in measure.find_contours(dist, level):
        ls = LineString(np.stack([c[:, 1] * st, c[:, 0] * st], 1)).intersection(region).difference(avoid)
        for g in getattr(ls, 'geoms', [ls]):
            if g.geom_type == 'LineString' and (best is None or g.length > best.length):
                best = g
    p = np.asarray(best.coords)
    p = np.stack([gaussian_filter(p[:, 0], 5, mode='nearest'), gaussian_filter(p[:, 1], 5, mode='nearest')], 1)
    return p if p[0, 0] < p[-1, 0] else p[::-1]

import tree_art
PRINT = '--print' in sys.argv                       # also write the CMYK print PDF (print/olife-back-<slug>-cmyk.pdf)
if PRINT:
    sys.argv.remove('--print')
MEDAL = 'tree' if '--tree' in sys.argv else 'drop'
if '--tree' in sys.argv:
    sys.argv.remove('--tree')
OLIVE_GOLD = None                                   # --olives '#hex' paints the tree's olives in that colour
if '--olives' in sys.argv:
    i = sys.argv.index('--olives'); OLIVE_GOLD = sys.argv[i + 1]; del sys.argv[i:i + 2]

def tree_medallion(art, c, R):
    """Floating disc (its own piece): paper ground, a foil ring, and the OLife olive tree in ink."""
    cx, cy = c
    disc = Point(c).buffer(R, 128)
    art.el.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{R}" fill="{PAPER}"/>')
    art.el.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{R - 6}" fill="none" stroke="url(#goldFoil)" stroke-width="2.4"/>')
    th = R * 1.4
    art.el.append(tree_art.svg(dict(dark=INK, leaf=INK, olive=OLIVE_GOLD or tree_art.OLIVE, hl=PAPER, carve=PAPER,
                                    ground=INK), cx - tree_art.W * th / tree_art.H / 2, cy - th / 2 - 2, th, 'medal-tree'))
    return disc

def medallion(art, c, r, h):
    """Floating foil drop (its own piece) with the origin reversed out in paper colour."""
    cx, cy = c
    by = cy + (h - r) / 2                              # body centre, so the drop's extent is centred on c
    drop = B.drop_poly(cx, by, r, h)
    art.el.append(f'<path d="{path_of(drop)}" fill="url(#goldFoil)"/>')
    art.text(ar_m, 'سيناء', cx, by + 2, 26, 'paper', anchor='middle')
    art.text(inter_m, 'SINAI', cx, by + 24, 10.5, 'paper', tracking=.32, anchor='middle')
    return drop

# ---------------------------------------------------------------- header + story
def header(art, align, logo_top, logo_w, shape):
    """Wordmark, Arabic product name, tracked caps, italic line with foil bullets, hairline with a diamond."""
    cx = {'left': M + logo_w / 2, 'center': W / 2, 'right': W - M - logo_w / 2}[align]
    lg, lh = BL.logo_at(cx, logo_top, logo_w)
    art.el.append(lg)
    y = logo_top + lh
    if align != 'center':                             # Arabic product name beside the wordmark
        x0, x1 = BL.chord(shape, logo_top + 40, logo_top + lh, M)
        xa, anc = (x1, 'end') if align == 'left' else (x0 + ar_m.advance(AR_NAME[0], 40), 'end')
        if align == 'right':
            xa = x0 + max(ar_m.advance(AR_NAME[0], 40), ar_m.advance(AR_NAME[1], 40))
        art.text(ar_m, AR_NAME[0], xa, logo_top + lh * .55, 40, anchor=anc)
        art.text(ar_m, AR_NAME[1], xa, logo_top + lh * .55 + 52, 40, 'gold', anchor=anc)
        y += 52
    else:
        y += 50
        art.text(ar_m, AR_NAME[0] + ' ' + AR_NAME[1], W / 2, y, 34, anchor='middle')
        y += 45
    x0, x1 = BL.chord(shape, y - 20, y, M)
    ax, anc = {'left': (x0, 'start'), 'center': (W / 2, 'middle'), 'right': (x1, 'end')}[align]
    cap = 'EXTRA VIRGIN OLIVE OIL'
    size = min(22, 22 * (x1 - x0) / inter_m.advance(cap, 22, tracking=.34))
    art.text(inter_m, cap, ax + (size * .34 if align == 'right' else 0), y, size, tracking=.34, anchor=anc)
    y += 44
    parts = SUBHEAD
    sz = 29
    ws = [serif_i.advance(p, sz) for p in parts]; gap = 26
    tot = sum(ws) + gap * 2
    x = {'left': x0, 'center': W / 2 - tot / 2, 'right': x1 - tot}[align]
    for i, (p, w) in enumerate(zip(parts, ws)):
        art.text(serif_i, p, x, y, sz)
        x += w
        if i < 2:
            art.el.append(f'<circle cx="{f(x + gap / 2)}" cy="{f(y - 7)}" r="2.6" fill="{GOLD}"/>')
            x += gap
    y += 34
    L = 210; a = {'left': x0, 'center': W / 2 - L / 2, 'right': x1 - L}[align]
    art.el.append(f'<path d="M{f(a)},{f(y)}H{f(a + L)}" stroke="{GOLD}" stroke-width="1.3"/>'
                  f'<path d="M{f(a + L / 2)},{f(y - 7)}l7,7l-7,7l-7,-7Z" fill="{GOLD}"/>')
    return y + 30

def story(art, region, y, align, arabic_first=False, k=1.0):
    fl = BL.Flow(region, y, margin=M)
    en = lambda: fl.wrap(serif, EN_STORY, (30 if not arabic_first else 26) * k, align,
                         (33 if not arabic_first else 29) * k, asc=20, desc=8)
    ar = lambda: fl.wrap(ar_m if arabic_first else ar_r, AR_STORY, (24 if not arabic_first else 27) * k,
                         'right' if align == 'left' else align, (38 if not arabic_first else 42) * k, asc=22, desc=14)
    if arabic_first:
        ar(); fl.gap(8); en()
    else:
        en(); fl.gap(10); ar()
    art.ink += fl.ink; art.gold += fl.gold; art.el += fl.extra
    return fl.y

# ---------------------------------------------------------------- the press
def nutrition(art, x0, x1, y):
    """US Nutrition Facts panel (client's values), on hairline rules, with the Arabic heading."""
    bar = lambda yy, t, a=x0: art.el.append(f'<rect x="{f(a)}" y="{f(yy)}" width="{f(x1 - a)}" height="{t}" fill="{INK}"/>')
    art.text(serif_b, 'Nutrition Facts', x0, y + 30, 32)
    art.text(ar_m, 'القيمة الغذائية', x1, y + 28, 17, anchor='end')
    y += 52
    art.text(inter_b, 'Serving size', x0, y, 14)
    art.text(inter_b, '1 tbsp (14 g)', x1, y, 14, anchor='end')
    y += 9; bar(y, 7); y += 7
    y += 15; art.text(inter_b, 'Amount per serving', x0, y, 11)
    y += 30
    art.text(serif_b, 'Calories', x0, y, 32)
    art.text(serif_b, '121', x1, y, 38, anchor='end', features={'lnum': True})
    y += 7; bar(y, 4.5); y += 4.5
    y += 15; art.text(inter_b, '% Daily Value*', x1, y, 11, anchor='end')
    fs = 13.5
    for name, amt, dv, ind, bold in NUTRITION:
        y += 3.6; bar(y, .9, x0 + (0 if ind == 0 else 18)); y += .9
        y += 14.5
        x = x0 + 18 * ind
        w = art.text(inter_b if bold else inter_r, name, x, y, fs)
        if amt:
            art.text(inter_r, amt, x + w + 5, y, fs)
        if dv:
            art.text(inter_b, dv, x1, y, fs, anchor='end')
    y += 5; bar(y, 7); y += 7
    mid = (x0 + x1) / 2
    for i, (a, da, b, db) in enumerate(MICROS):
        y += 17
        art.text(inter_r, a, x0, y, 12.5); art.text(inter_r, da, mid - 12, y, 12.5, anchor='end')
        art.text(inter_r, b, mid + 12, y, 12.5); art.text(inter_r, db, x1, y, 12.5, anchor='end')
        y += 4
        if i == 0:
            bar(y, .9)
    y += 2; bar(y, 3.5); y += 3.5
    fl = BL.Flow(box(x0, 0, x1, H), y + 13, margin=0)
    fl.wrap(inter_r, FOOTNOTE, 9.6, 'left', 12, asc=7, desc=3)
    art.ink += fl.ink
    return fl.y - 12 + 4

def details(art, x0, x1, y, items):
    for en_h, ar_h, en, ar, italic in items:
        y += 15
        art.text(inter_m, en_h, x0, y, 11.5, 'gold', tracking=.26)
        art.text(ar_m, ar_h, x1, y + 1, 15, 'gold', anchor='end')
        y += 6
        fl = BL.Flow(box(x0, 0, x1, H), y, margin=0)
        fl.gap(18).wrap(inter_r, en, 13.5, 'left', 17, asc=12, desc=4)
        fl.gap(1).wrap(ar_r, ar, 15, 'right', 20, asc=14, desc=8)
        art.ink += fl.ink
        y = fl.y - 4
    return y

def quality(art, x0, x1, y):
    """Quality analysis: acidity, peroxide value and polyphenols, one ruled row each, English left, Arabic right."""
    y += 15
    art.text(inter_m, 'QUALITY ANALYSIS', x0, y, 11.5, 'gold', tracking=.26)
    art.text(ar_m, 'تحليل الجودة', x1, y + 1, 15, 'gold', anchor='end')
    y += 10
    for i, (en_h, ar_h, en_v, ar_v, ok) in enumerate(QUALITY):
        if i:
            art.el.append(f'<path d="M{f(x0)},{f(y)}H{f(x1)}" stroke="{INK}" stroke-width=".7" stroke-dasharray="3 3"/>')
        art.text(inter_r, en_h, x0, y + 16, 11.5)
        art.text(ar_r, ar_h, x1, y + 16, 13.5, anchor='end')
        vy = y + 35
        if not ok:                                     # highlight the figures still to come from the lab
            wv = inter_b.advance(en_v[0], 14) + 8
            wa = ar_m.advance(ar_v.split(' ')[0], 15) + 8
            for hx, hw in ((x0 - 4, wv), (x1 - wa + 4, wa)):
                art.el.append(f'<rect x="{f(hx)}" y="{f(vy - 15)}" width="{f(hw)}" height="20" rx="3" fill="#F2DC6B" fill-opacity=".75"/>')
        x = x0
        for j, part in enumerate(en_v):
            if part == '2':                             # O2: a lowered, smaller 2
                x += art.text(inter_b, '2', x, vy + 3, 9.5)
            else:
                x += art.text(inter_b if j == 0 else inter_m, part, x, vy, 14 if j == 0 else 12.5) + (4 * (j == 0 and not ok))
        art.text(ar_m, ar_v, x1, vy + 1, 15, anchor='end')
        y += 44
    return y + 4

def slogan(art, x0, x1, y):
    """The brand slogan in Arabic only, as on the front sticker: calligraphy 3a (Reem Kufi, ink letters, gold
    tashkeel and diamond), right-aligned at the top of the column."""
    size = min(34, 34 * (x1 - x0) / B.slogan_width(34))
    w = B.slogan_width(size)
    y += 30
    line = np.stack([np.linspace(x1 - w, x1, 50), np.full(50, y)], 1)
    ink, gold = B.slogan_on_curve(line, size)
    art.ink.append(ink); art.gold.append(gold)
    y += 22                                            # a short foil hairline with a diamond, as in the header
    L = 120
    art.el.append(f'<path d="M{f(x1 - L)},{f(y)}H{f(x1)}" stroke="{GOLD}" stroke-width="1.1"/>'
                  f'<path d="M{f(x1 - L / 2)},{f(y - 5)}l5,5l-5,5l-5,-5Z" fill="{GOLD}"/>')
    return y + 14

def facts_row(art, x0, x1, y):
    """Net volume and harvest season, side by side, as on the client's label."""
    y += 16
    mid = (x0 + x1) / 2
    for a, (en_h, ar_h, en_v, ar_v) in ((x0, ('NET VOLUME', 'صافي الحجم', NET_EN, NET_AR)),
                                       (mid + 8, ('HARVEST SEASON', 'موسم الحصاد', '2026', '٢٠٢٦'))):
        b = a + (mid - 8 - x0)
        art.text(inter_m, en_h, a, y, 11, 'gold', tracking=.2)
        art.text(ar_m, ar_h, b, y + 18, 13.5, 'gold', anchor='end')
        art.text(serif_b, en_v, a, y + 46, 31, features={'lnum': True})
        art.text(ar_m, ar_v, b, y + 45, 18, anchor='end')
    return y + 54

def dates(art, x0, x1, y):
    """Production date and shelf life in a ruled box (date as on the client's label; inkjet it per batch if preferred)."""
    h = 106
    art.el.append(f'<rect x="{f(x0)}" y="{f(y)}" width="{f(x1 - x0)}" height="{h}" rx="5" fill="none" '
                  f'stroke="{INK}" stroke-width="1.1"/>')
    a, b = x0 + 12, x1 - 12
    art.text(inter_m, 'BOTTLING DATE', a, y + 22, 10.5, tracking=.2)
    art.text(ar_m, 'تاريخ التعبئة', b, y + 23, 14, anchor='end')
    art.text(inter_b, 'NOV 2026', a, y + 44, 14, tracking=.08)
    art.text(ar_m, 'نوفمبر ٢٠٢٦', b, y + 45, 16, anchor='end')
    art.el.append(f'<path d="M{f(a)},{f(y + 56)}H{f(b)}" stroke="{INK}" stroke-width=".7" stroke-dasharray="3 3"/>')
    art.text(inter_r, 'Consume within', a, y + 74, 12)
    art.text(inter_r, '18 months of bottling.', a, y + 92, 12)
    art.text(ar_r, 'يُستهلك خلال', b, y + 73, 14.5, anchor='end')
    art.text(ar_r, '١٨ شهراً من التعبئة', b, y + 97, 14.5, anchor='end')
    return y + h

QR_BOXES = []
def _lum(h):
    return sum(int(h[i:i + 2], 16) * w for i, w in ((1, .299), (3, .587), (5, .114)))
QR_INK = min(PAL['ink'], PAL['paper'], key=_lum)       # the darker of the colourway's ink and ground: QR stays dark on white
QR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'qr.json')))   # the client's QR (reference/olife-qr.png)

def qr_box(art, x, y, s=150, quiet=2):
    """The client's QR code (opens QR['url']), traced module by module into vector, on a white box.
    The box holds a 2-module quiet zone; the pale label around it adds to that."""
    QR_BOXES.append(box(x, y, x + s, y + s))
    art.el.append(f'<rect x="{f(x)}" y="{f(y)}" width="{s}" height="{s}" rx="3" fill="#FFFFFF"/>')
    n = QR['n']; m = s / (n + 2 * quiet); ox, oy = x + quiet * m, y + quiet * m
    d = []
    for r, row in enumerate(QR['modules']):
        c = 0
        while c < n:
            if row[c]:
                c0 = c
                while c < n and row[c]:
                    c += 1
                d.append(f'M{f(ox + c0 * m)},{f(oy + r * m)}H{f(ox + c * m)}V{f(oy + (r + 1) * m)}H{f(ox + c0 * m)}Z')
            else:
                c += 1
    art.el.append(f'<path d="{"".join(d)}" fill="{QR_INK}" shape-rendering="crispEdges"/>')
    return y + s

def volume(art, x0, x1, y):
    y += 58
    w = art.text(serif, '1', x0, y, 72)
    art.text(inter_m, 'L', x0 + w + 8, y, 22)
    art.text(ar_m, '١ لتر', x1, y, 30, anchor='end')
    return y + 14

def recycle(art, x, y):
    r = 19; cx, cy = x + r, y + r
    art.el.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{r}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    V = [(cx + 10.5 * math.cos(a), cy + 1.5 + 10.5 * math.sin(a)) for a in (-math.pi / 2, math.pi / 6, 5 * math.pi / 6)]
    for i in range(3):
        a, b = np.array(V[i]), np.array(V[(i + 1) % 3])
        p, q = a + (b - a) * .2, a + (b - a) * .8
        u = (q - p) / np.linalg.norm(q - p); n = np.array([-u[1], u[0]])
        art.stroke(f'M{f(p[0])},{f(p[1])}L{f(q[0])},{f(q[1])}', w=1.4)
        h1, h2 = q - u * 4.5 + n * 3, q - u * 4.5 - n * 3
        art.el.append(f'<path d="M{f(q[0])},{f(q[1])}L{f(h1[0])},{f(h1[1])}L{f(h2[0])},{f(h2[1])}Z" fill="{INK}"/>')
    art.text(inter_m, 'GLASS · GL 71', x + 2 * r + 12, y + 16, 11.5, tracking=.18)
    art.text(inter_m, 'RECYCLABLE', x + 2 * r + 12, y + 33, 11.5, tracking=.18)
    art.text(ar_m, 'قابل لإعادة التدوير', x + 2 * r + 12, y + 53, 14)

def barcode(art, x, y, bw=300, bh=210):
    art.el.append(f'<rect x="{f(x)}" y="{f(y)}" width="{bw}" height="{bh}" rx="5" fill="#FFFFFF"/>')
    d, _ = inter_r.line('EAN-13', x + bw / 2, y + bh / 2 + 5, 14, tracking=.2, anchor='middle')
    art.el.append(f'<path d="{d}" fill="#B9B9B9"/>')
    return y + bh

def col_top(excl, x0, x1, floor=0):
    g = excl.intersection(box(x0, 0, x1, H))
    return max(floor, g.bounds[3] if not g.is_empty else 0)

QR_SIZE = 140                                          # 14 mm: 0.42 mm modules, scans from a phone

def press(art, excl, nut_side, floor=0, split=330, gap=24):
    """Nutrition Facts, then the QR code and recycling mark, in one column; ingredients, acidity, storage, origin,
    net volume / harvest and the dates box in the other. Each column starts just under the cut's clearance across
    its own width, so the press follows the river."""
    if nut_side == 'left':
        n0, n1 = M, M + split; d0, d1 = n1 + gap, W - M
    else:
        d0, d1 = M, W - M - split - gap; n0, n1 = d1 + gap, W - M
    yn = col_top(excl, n0, n1, floor) + 10
    yd = col_top(excl, d0, d1, floor) + 2
    yn = nutrition(art, n0, n1, yn)
    yd = slogan(art, d0, d1, yd)
    yd = quality(art, d0, d1, yd)
    yd = details(art, d0, d1, yd, DETAILS)
    yd = facts_row(art, d0, d1, yd)
    yd = dates(art, d0, d1, yd + 12)
    q = QR_SIZE                                        # QR + recycling mark close the shorter column
    if yn <= yd:                                       # mark on the left, QR on the right: clear of the round corner
        recycle(art, n0, yn + 14 + q / 2 - 19); qr_box(art, n1 - q, yn + 14, q); yn += 14 + q
    else:
        recycle(art, d0, yd + 14 + q / 2 - 19); qr_box(art, d1 - q, yd + 14, q); yd += 14 + q
    return max(yn, yd)

# ---------------------------------------------------------------- the four options
OPTIONS = {}
def option(fn):
    OPTIONS[fn.__name__[-1]] = fn
    return fn

def through(art, shape, cut, logo_pt, clear_up=58, clear_low=96):
    """Pieces either side of a through-cut: the upper takes the story, the lower the press."""
    pieces = shape.difference(cut)
    pieces = unary_union([soften(g, r=9, r_in=0) for g in getattr(pieces, 'geoms', [pieces]) if g.area > 400])
    up = [g for g in pieces.geoms if g.contains(Point(logo_pt))][0]
    low = unary_union([g for g in pieces.geoms if g is not up])
    return pieces, up.difference(cut.buffer(clear_up)), low, cut.buffer(clear_low)

def make(name, top, bottom, leaf, stem, leaves, olives, curves, pool, align, story_y_gap=12,
         arabic_first=False, micro='en', micro_region=None, micro_avoid=True, nut_side='left', seed=0,
         logo_top=262, logo_w=240, through_cut=True, foil_side=None, story_k=1.0, dy=0):
    art = Art()
    shape, lg = outline(top, bottom, leaf)
    art.stroke(leaf_veins(lg), w=1.6)
    branch(art, stem, leaves, olives)
    cut = channel(curves, pool, R_POOL)
    y = None
    if through_cut:
        pieces, up, low, excl = through(art, shape, cut, (W / 2, 500))
        floor = 0
    else:
        pieces = shape.difference(cut)
        pieces = soften(pieces, r=9, r_in=0)
        up, excl = pieces.difference(cut.buffer(58)), cut.buffer(96)
    field_lines(art, cut, pieces, foil_side if foil_side is not None else box(0, 0, W, H), seed=seed)
    y = header(art, align, logo_top, logo_w, shape)
    end_story = story(art, up, y + story_y_gap, align, arabic_first, story_k)
    if up.bounds[3] < end_story - 20:
        print(f'  ! {name}: story runs past its piece ({end_story:.0f} > {up.bounds[3]:.0f})')
    if not through_cut:
        floor = end_story + 6
    st = 3
    ys, xs = np.mgrid[0:H + 1:st, 0:W + 1:st].astype(float)
    dist = shapely.distance(cut, shapely.points(xs.ravel(), ys.ravel())).reshape(xs.shape)
    region = pieces.buffer(-10)
    if micro_region is not None:
        region = region.intersection(micro_region)
    curve = bank_curve(dist, 66, region, Point(pool).buffer(R_POOL + 66 + 40) if micro_avoid else Point(-999, -999).buffer(1))
    if micro == 'en':
        art.gold.append(on_curve(inter_m, MICRO_EN, curve, 12.5, tracking=.24, fit=.9))
    else:
        art.gold.append(on_curve(ar_m, MICRO_AR, curve, 17, tracking=.02, fit=.9))
    medal = tree_medallion(art, pool, R_POOL - 14) if MEDAL == 'tree' else medallion(art, pool, 36, 94)
    end = press(art, excl.union(LineString(curve).buffer(26)), nut_side, floor)
    return name, art, shape, pieces, medal, end, end_story

def lower_of(curve_pts, extra=()):
    """The side of a channel centre line below it (for the foil bank line and the micro-text)."""
    return Polygon([(-80, H + 80)] + list(curve_pts) + list(extra) + [(W + 80, H + 80)])

BRANCH_R = ([(560, 190), (470, 204), (370, 214), (262, 216), (176, 210)],
            [(.08, 1, 60, 48), (.2, -1, 64, 40), (.34, 1, 58, 46), (.47, -1, 62, 38), (.6, 1, 56, 44),
             (.73, -1, 54, 40), (.86, 1, 48, 44), (.99, -1, 42, 20)],
            [(.3, 4, 30, 11, 14, -12), (.45, -2, 32, 11, 14, 8), (.62, 6, 26, 10, 13, -4)])
def mirror_branch(br):
    stem, leaves, olives = br
    return ([(W - x, y) for x, y in stem], [(t, -s, l, a) for t, s, l, a in leaves],
            [(t, -dx, dy, rx, ry, -r) for t, dx, dy, rx, ry, r in olives])
TOP_R = [(-10, 150), (170, 112), (380, 102), (520, 128), (600, 190), (760, 238)]
TOP_L = [(W - x, y) for x, y in TOP_R[::-1]]
LEAF_R = ((548, 205), (742, 6), 64, -.04)
LEAF_L = ((W - 548, 205), (W - 742, 6), 64, .04)
BOT = [(-10, 1660), (260, 1702), (520, 1700), (760, 1668)]

@option
def design_a():
    """The River: leaf break top right; the channel falls right to left, the pool on the right."""
    pool = (592, 862)
    c = [(800, 786), (690, 830), pool, (440, 888), (220, 908), (-60, 924)]
    return make('The River', TOP_R, BOT, LEAF_R, *BRANCH_R, [c], pool, 'left', seed=21,
                foil_side=lower_of(c[::-1]), micro_region=lower_of(c[::-1]), nut_side='left',
                logo_w=225, story_k=.95)

@option
def design_b():
    """The Spring: leaf break top left; an inlet from the left edge ends in a pool, the label stays one piece."""
    pool = (196, 900)
    c = [(-70, 846), (40, 856), (120, 878), pool]
    return make('The Spring', TOP_L, BOT, LEAF_L, *mirror_branch(BRANCH_R), [c], pool, 'center', seed=5,
                through_cut=False, micro_region=box(0, pool[1] - 10, 330, H), micro_avoid=False,
                foil_side=box(0, pool[1] - 30, W, H), nut_side='right', logo_w=210, logo_top=256, story_k=.92)

@option
def design_c():
    """The Wadi: Arabic first; leaf break top left; the channel falls left to right from a pool on the left."""
    pool = (168, 846)
    c = [(-70, 772), (70, 806), pool, (320, 908), (540, 950), (820, 980)]
    return make('The Wadi', TOP_L, BOT, LEAF_L, *mirror_branch(BRANCH_R), [c], pool, 'right', seed=8,
                arabic_first=True, micro='ar', foil_side=lower_of(c), micro_region=lower_of(c), nut_side='left')

@option
def design_d():
    """The Confluence: two streams from either edge meet in a central pool under a centred header."""
    pool = (375, 860)
    l = [(-70, 782), (120, 806), (262, 840), pool]
    r = [(820, 790), (630, 812), (488, 842), pool]
    v = l[:-1] + [pool] + r[:-1][::-1]
    return make('The Confluence', TOP_R, BOT, LEAF_R, *BRANCH_R, [l, r], pool, 'center', seed=13,
                foil_side=lower_of(v), micro_region=lower_of(v), micro_avoid=False, nut_side='left',
                logo_w=190, logo_top=246, story_k=.83, story_y_gap=0)

# ---------------------------------------------------------------- write + render
def svg_doc(name, shape, pieces, art, medal, bleed=None):
    """The label SVG. With bleed=(mm, slug mm) it is the print version: the ground runs past the cut and the
    viewBox takes in bleed and slug around the die's bounding box."""
    die = unary_union([pieces, medal])
    ground = pieces
    vb = (-20, -20, W + 40, H + 40)
    if bleed:
        ground = die.buffer(bleed[0] * 10, join_style=1)
        x0, y0, x1, y1 = die.bounds
        m = (bleed[0] + bleed[1]) * 10
        vb = (x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:.2f} {vb[1]:.2f} {vb[2]:.2f} {vb[3]:.2f}" width="{vb[2]:.0f}" height="{vb[3]:.0f}">
<title>OLife back label — {name} — {PAL_NAME}</title>
<defs>{B.DEFS}</defs>
<g id="substrate"><path d="{path_of(ground)}" fill="{PAPER}"/></g>
<g id="art">{''.join(art.el)}</g>
<g id="type-ink" fill="{INK}"><path d="{''.join(art.ink)}"/></g>
<g id="type-gold" fill="{GOLD}"><path d="{''.join(art.gold)}"/></g>
<g id="type-reversed" fill="{PAPER}"><path d="{''.join(art.paper)}"/></g>
<g id="DIELINE" display="none"><path d="{path_of(die)}" fill="none" stroke="#EC008C" stroke-width="1"/></g>
</svg>
'''

NAMES = {}
def main():
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    keys = sys.argv[2:] or sorted(OPTIONS)
    made = []
    for k in keys:
        QR_BOXES.clear()
        name, art, shape, pieces, medal, end, end_story = OPTIONS[k]()
        if not pieces.buffer(-12).contains(QR_BOXES[-1]):
            print(f'  ! river-{k}: QR box comes within 1.2 mm of the die-line')
        if end > H - 40:
            print(f'  ! river-{k}: press runs to y={end:.0f} (> {H - 40})')
        svg = CW.recolor(svg_doc(name, shape, pieces, art, medal), PAL)
        p = os.path.join(OUT, f'river-{k}-{SLUG}' + ('-tree' if MEDAL == 'tree' else '')
                         + (f'-olives-{OLIVE_GOLD.strip("#").lower()}' if OLIVE_GOLD else ''))
        open(p + '.svg', 'w').write(svg)
        subprocess.run(['node', os.path.join(HERE, 'render.js'), p + '.svg', p + '.png', '3', '1'], check=True, env=env)
        print(f'wrote river-{k}-{SLUG} ({name}), story ends y={end_story:.0f}, press ends y={end:.0f}')
        if PRINT:
            import back_print as BP
            die = unary_union([pieces, medal])
            pdf = os.path.join(B.ROOT, 'print', f'olife-back-{SLUG}-cmyk.pdf')
            sp = CW.recolor(svg_doc(name, shape, pieces, art, medal, bleed=(BP.BLEED, BP.SLUG_MM)), PAL)
            tw, th, pw, ph = BP.make(sp, die, PAL, pdf, os.path.join(B.ROOT, 'print', f'olife-back-{SLUG}-proof.png'))
            print(f'wrote {os.path.relpath(pdf, B.ROOT)}: die-cut {tw:.1f} x {th:.1f} mm, page {pw:.1f} x {ph:.1f} mm')
        made.append((k, name, p + '.png'))
    if len(made) == 4 and MEDAL == 'drop':
        sheet(made)

CAPTIONS = {
    'a': 'Leaf break top right · the river falls to the left',
    'b': 'An inlet ends in a spring · one piece',
    'c': 'Arabic first · the wadi falls to the right',
    'd': 'Two streams meet under a centred header',
}
def sheet(made):
    """Front proof and the four backs at 9 px/mm on a dark ground (like the glass), so the cuts read."""
    PX = 9
    items = []
    front = os.path.join(B.ROOT, 'print', f'olife-sticker-{SLUG}-proof.png')
    if os.path.exists(front):
        im = Image.open(front).convert('RGBA')
        im = im.crop((40, 40, im.width - 40, im.height - 40)).resize((75 * PX, 170 * PX), Image.LANCZOS)
        px = np.array(im); px[(px[..., :3] > 250).all(-1), 3] = 0
        items.append(('Front', '75 × 170 mm', Image.fromarray(px)))
    for k, name, p in made:
        im = Image.open(p).convert('RGBA')
        s = (W + 40) / 10 * PX / im.width
        items.append((f'{k.upper()} · {name}', CAPTIONS[k] + '  ·  75 × 170 mm',
                      im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)))
    gap, top = 80, 230
    sw = gap + sum(i[2].width + gap for i in items)
    sh = top + max(i[2].height for i in items) + 190
    out = Image.new('RGB', (sw, sh), '#16201B')
    d = ImageDraw.Draw(out)
    d.text((gap, 64), f'OLife — back label, river options · {PAL_NAME}',
           font=CW.pil_font('cormorant-garamond-latin-600-italic.woff2', 80), fill='#E6DFC9')
    nf = CW.pil_font('inter-latin-500-normal.woff2', 34); sf = CW.pil_font('inter-latin-400-normal.woff2', 24)
    x = gap
    for title, sub, im in items:
        oy = top + (36 if title == 'Front' else 18)          # backs carry a 2 mm margin in their PNG
        out.paste(im, (x, oy), im)
        yb = top + max(i[2].height for i in items) + 40
        d.text((x, yb), title, font=nf, fill='#E6DFC9')
        d.text((x, yb + 50), sub, font=sf, fill='#9FA89B')
        x += im.width + gap
    p = os.path.join(OUT, f'olife-back-river-{SLUG}.png')
    out.save(p)
    print('wrote', os.path.relpath(p, B.ROOT), out.size)

if __name__ == '__main__':
    main()
