"""Back-label design options, drawn in the same language as the front sticker.

  python3 tools/build.py && python3 tools/back_label.py [slug]
writes back/back-<a|b|c|d>.svg + .png for the colourway (default eucalyptus)
and back/olife-back-options.png: the front sticker next to the four backs, to scale.

Units are 0.1 mm; each back label is 75 x 150 mm (same width as the front). Every text is outlined. The gold contours are
drawn freshly for each design from its own smooth terrain field, so nothing repeats as a pattern.
Copy in [brackets] is placeholder text for the client to supply. Nutrition values are typical
values for extra virgin olive oil, to be confirmed by the producer's lab.
"""
import os, sys, subprocess, math
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from skimage import measure
from shapely.geometry import Polygon, LineString, MultiLineString, box, Point
from shapely import affinity
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B
import colorways as CW

ROOT = B.ROOT
OUT = os.path.join(ROOT, 'back')
os.makedirs(OUT, exist_ok=True)
SLUG = sys.argv[1] if len(sys.argv) > 1 else 'eucalyptus'
_, PAL_NAME, PAL = CW.ALL[SLUG]

W, H = 750, 1500                                   # 75 x 150 mm
SX, SY = W / 700, H / 1400                          # designs are sketched on a 700 x 1400 grid
def P(pts):
    return [(x * SX, y * SY) for x, y in pts]
PAPER, INK, GOLD = B.C['paper'], B.C['ink'], B.C['gold']   # base colours; recoloured at the end
import re
class ArabicFont:
    """HarfBuzz shapes an RTL run without the bidi algorithm, so numbers would come out reversed:
    pre-reverse each run of digits (and their separators) so they read left to right."""
    NUM = re.compile(r'[0-9٠-٩٫٬.,]+')                # ٪ stays outside the run: it then sits left of the number, as Arabic sets it
    def __init__(self, font):
        self.font = font
    def _fix(self, text):
        return self.NUM.sub(lambda m: m.group(0)[::-1], text)
    def advance(self, text, size, **kw):
        return self.font.advance(self._fix(text), size, **kw)
    def line(self, text, x, y, size, **kw):
        return self.font.line(self._fix(text), x, y, size, **kw)
# the fontsource Arabic subsets have no '.', so these copies add Noto Sans Arabic's own full stop (from its latin subset)
ar_m = ArabicFont(B.Font('noto-sans-arabic-arabic-500-punct.ttf'))
ar_r = ArabicFont(B.Font('noto-sans-arabic-arabic-400-punct.ttf'))
f = B.f

# ---------------------------------------------------------------- geometry helpers
def cr(pts, n=24, closed=False):
    """Catmull-Rom spline through pts, sampled densely."""
    p = np.asarray(pts, float)
    if closed:
        p = np.vstack([p[-1:], p, p[:2]])
    else:
        p = np.vstack([p[:1], p, p[-1:]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(p[-2])
    return np.array(out)

def soften(poly, r=30, r_in=18):
    """Round convex corners by r and concave corners by r_in."""
    return poly.buffer(-r, join_style=1).buffer(r + r_in, join_style=1).buffer(-r_in, join_style=1)

def path_of(geom):
    return B.poly_path(geom.simplify(0.15))

def lines_d(geom):
    gs = getattr(geom, 'geoms', [geom])
    d = []
    for g in gs:
        if g.length < 25:
            continue
        xy = np.asarray(g.coords)
        d.append('M' + 'L'.join(f'{f(x)},{f(y)}' for x, y in xy))
    return ''.join(d)

def terrain(bumps, seed, rough=0.10, step=4):
    """Smooth height field: gaussian hills plus gentle large-scale noise."""
    ys, xs = np.mgrid[0:H + 1:step, 0:W + 1:step].astype(float)
    z = np.zeros_like(xs)
    for cx, cy, sx, sy, a in bumps:
        z += a * np.exp(-(((xs - cx) / sx) ** 2 + ((ys - cy) / sy) ** 2))
    rng = np.random.default_rng(seed)
    z += rough * gaussian_filter(rng.normal(size=z.shape), 18) * 40
    return xs, ys, z, step

def contours(field, levels, mask, smooth=2.0):
    xs, ys, z, step = field
    out = []
    for lv in levels:
        for c in measure.find_contours(z, lv):
            pts = np.stack([c[:, 1] * step, c[:, 0] * step], 1)
            if len(pts) < 6:
                continue
            pts = np.stack([gaussian_filter(pts[:, 0], smooth, mode='nearest'),
                            gaussian_filter(pts[:, 1], smooth, mode='nearest')], 1)
            out.append(LineString(pts))
    clipped = MultiLineString([g for g in out]).intersection(mask)
    return lines_d(clipped)

# ---------------------------------------------------------------- text helpers (outlined)
_LAST = [(100, 600)]
def chord(shape, y0, y1, margin):
    """Usable x-range of shape for a line occupying y0..y1 (past the shape: the last range seen)."""
    lo, hi = -1e9, 1e9
    for y in (y0, (y0 + y1) / 2, y1):
        seg = LineString([(-50, y), (W + 50, y)]).intersection(shape)
        if seg.is_empty:
            return _LAST[0]
        parts = sorted(getattr(seg, 'geoms', [seg]), key=lambda g: -g.length)
        a, _, b, _ = parts[0].bounds
        lo, hi = max(lo, a), min(hi, b)
    _LAST[0] = (lo + margin, hi - margin)
    return _LAST[0]

class Flow:
    """Lays blocks top-down inside a silhouette; each line is fitted to the chord at its height."""
    def __init__(self, shape, y, margin=46):
        self.shape, self.y, self.m = shape, y, margin
        self.ink, self.gold, self.extra = [], [], []

    def _place(self, font, text, size, align, asc, desc, tracking=0.0, color='ink', **kw):
        span = chord(self.shape, self.y - asc, self.y + desc, self.m)
        x0, x1 = span
        w = font.advance(text, size, tracking=tracking, **kw)
        x = {'left': x0, 'right': x1 - w, 'center': (x0 + x1 - w) / 2}[align]
        d, _ = font.line(text, x, self.y, size, tracking=tracking, **kw)
        (self.ink if color == 'ink' else self.gold).append(d)
        return x0, x1

    def wrap(self, font, text, size, align, lh, asc=None, desc=None, tracking=0.0, color='ink', rtl=False):
        asc = asc if asc is not None else size * 0.75
        desc = desc if desc is not None else size * 0.25
        words = text.split(' ')
        while words:
            x0, x1 = chord(self.shape, self.y - asc, self.y + desc, self.m)
            line = words[0]; k = 1
            while k < len(words):
                trial = line + ' ' + words[k]
                if font.advance(trial, size, tracking=tracking) > x1 - x0:
                    break
                line = trial; k += 1
            self._place(font, line, size, align, asc, desc, tracking, color)
            words = words[k:]
            self.y += lh
        return self

    def gap(self, h):
        self.y += h
        return self

    def rule(self, width_frac=1.0, align='center', w=1.6):
        x0, x1 = chord(self.shape, self.y - 2, self.y + 2, self.m)
        L = (x1 - x0) * width_frac
        a = {'left': x0, 'right': x1 - L, 'center': (x0 + x1 - L) / 2}[align]
        self.extra.append(f'<path d="M{f(a)},{f(self.y)}H{f(a + L)}" stroke="{GOLD}" stroke-width="{w}" stroke-linecap="round"/>')
        return self

    def bilingual(self, en, ar, size_en=19, size_ar=21, lh=32, en_font=None, ar_font=None, color='ink'):
        """English left and Arabic right on one line; stacked on two lines if they don't fit."""
        en_font = en_font or B.inter_r; ar_font = ar_font or ar_r
        x0, x1 = chord(self.shape, self.y - 18, self.y + 8, self.m)
        if en_font.advance(en, size_en) + ar_font.advance(ar, size_ar) + 30 <= x1 - x0:
            self._place(en_font, en, size_en, 'left', 18, 8, color=color)
            self._place(ar_font, ar, size_ar, 'right', 18, 8, color=color)
            self.y += lh
        else:
            self._place(en_font, en, size_en, 'left', 18, 8, color=color); self.y += lh - 4
            self._place(ar_font, ar, size_ar, 'right', 18, 8, color=color); self.y += lh
        return self

    def field(self, en, ar, size_en=18, size_ar=20, lh=34):
        """A write-in line for inkjet coding: EN label, a gold line, AR label."""
        x0, x1 = chord(self.shape, self.y - 18, self.y + 8, self.m)
        we, wa = B.inter_r.advance(en, size_en), ar_r.advance(ar, size_ar)
        rule = lambda a, b: self.extra.append(f'<path d="M{f(a)},{f(self.y + 2)}H{f(b)}" stroke="{GOLD}" stroke-width="1.2"/>')
        if we + wa + 28 + 90 <= x1 - x0:                    # room for a write-in line of 9 mm or more
            d, _ = B.inter_r.line(en, x0, self.y, size_en); self.ink.append(d)
            d, _ = ar_r.line(ar, x1, self.y, size_ar, anchor='end'); self.ink.append(d)
            rule(x0 + we + 14, x1 - wa - 14)
            self.y += lh
        else:                                               # EN label + line, then line + AR label
            d, _ = B.inter_r.line(en, x0, self.y, size_en); self.ink.append(d)
            rule(x0 + we + 14, x1); self.y += lh - 6
            d, _ = ar_r.line(ar, x1, self.y, size_ar, anchor='end'); self.ink.append(d)
            rule(x0, x1 - wa - 14); self.y += lh
        return self

    def nutrition(self, max_w=470):
        x0, x1 = chord(self.shape, self.y - 30, self.y + 330, self.m)
        if x1 - x0 > max_w:
            c = (x0 + x1) / 2; x0, x1 = c - max_w / 2, c + max_w / 2
        tw = x1 - x0
        t = self.ink
        def put(font, text, size, x, y, anchor):
            d, _ = font.line(text, x, y, size, anchor=anchor); t.append(d)
        y = self.y
        put(B.inter_m, 'Nutrition facts', 22, x0, y, 'start')
        put(ar_m, 'القيمة الغذائية', 24, x1, y, 'end')
        y += 28
        put(B.inter_r, 'Typical values per 100 g', 19, x0, y, 'start')
        put(ar_r, 'لكل ١٠٠ جم', 21, x1, y, 'end')
        y += 14
        self.extra.append(f'<path d="M{f(x0)},{f(y)}H{f(x1)}" stroke="{GOLD}" stroke-width="2.2"/>')
        rows = [('Energy', '3700 kJ / 900 kcal', 'الطاقة', False),
                ('Fat', '100 g', 'الدهون', False),
                ('saturates', '14 g', 'مشبعة', True),
                ('mono-unsaturates', '73 g', 'أحادية غير مشبعة', True),
                ('poly-unsaturates', '11 g', 'متعددة غير مشبعة', True),
                ('Carbohydrate', '0 g', 'الكربوهيدرات', False),
                ('Protein', '0 g', 'البروتين', False),
                ('Salt', '0 g', 'الملح', False)]
        for fs in (20, 19, 18, 17):                      # shrink a little if the label is narrow here
            en_w = max(B.inter_r.advance(('of which ' + e) if i == 2 else e, fs) + (16 if sb else 0)
                       for i, (e, _, _, sb) in enumerate(rows))
            ar_w = max(ar_r.advance(a, fs + 1) + (14 if sb else 0) for _, _, a, sb in rows)
            if tw - en_w - ar_w >= B.inter_m.advance('3700 kJ / 900 kcal', fs) + 30:
                break
        vx = (x0 + en_w + x1 - ar_w) / 2                 # values centred in the free middle column
        for i, (en, val, ar, sub) in enumerate(rows):
            y += 23
            label = 'of which ' + en if i == 2 else en
            put(B.inter_r, label, fs, x0 + (16 if sub else 0), y, 'start')
            put(B.inter_m, val, fs, vx, y, 'middle')
            put(ar_r, ar, fs + 1, x1 - (14 if sub else 0), y, 'end')
            y += 7
            if i < len(rows) - 1:
                self.extra.append(f'<path d="M{f(x0)},{f(y)}H{f(x1)}" stroke="{GOLD}" stroke-width=".8" stroke-opacity=".7"/>')
        self.extra.append(f'<path d="M{f(x0)},{f(y)}H{f(x1)}" stroke="{GOLD}" stroke-width="2.2"/>')
        self.y = y + 34
        return self

def footer(fl, bw=300, bh=210):
    """Origin, packer and inkjet write-in lines, plus the barcode area (EAN-13 at 80%: 30 x 21 mm).
    Side by side when the label is wide enough there, otherwise stacked."""
    x0, x1 = chord(fl.shape, fl.y - 10, fl.y + bh, fl.m)
    def barcode(bx, by):
        fl.extra.append(f'<rect x="{f(bx)}" y="{f(by)}" width="{bw}" height="{bh}" rx="6" fill="#FFFFFF"/>')
        d, _ = B.inter_r.line('BARCODE  EAN-13', bx + bw / 2, by + bh / 2 + 6, 16, tracking=0.1, anchor='middle')
        fl.extra.append(f'<path d="{d}" fill="#B9B9B9"/>')
    fl.bilingual('[Packer name, address]', 'اسم وعنوان المعبئ', lh=34)
    x0, x1 = chord(fl.shape, fl.y - 10, fl.y + bh, fl.m)
    if (x1 - x0) - bw - 24 >= 236:
        top = fl.y - 4
        barcode(x0, top)
        sub = Flow(box(x0 + bw + 24 - fl.m, top - 40, x1 + fl.m, top + bh + 40), top + 40, margin=fl.m)
        sub.bilingual('Product of Egypt', 'إنتاج مصر', en_font=B.inter_m, ar_font=ar_m, lh=34)
        sub.gap(16).field('Batch', 'التشغيلة', lh=44).field('Best before', 'يفضل استهلاكه قبل', lh=44)
        fl.ink += sub.ink; fl.extra += sub.extra
        fl.y = top + bh
    else:
        fl.bilingual('Product of Egypt', 'إنتاج مصر', en_font=B.inter_m, ar_font=ar_m, lh=30)
        fl.gap(6).field('Batch', 'التشغيلة').field('Best before', 'يفضل استهلاكه قبل')
        fl.gap(6)
        x0, x1 = chord(fl.shape, fl.y, fl.y + bh, fl.m)
        barcode((x0 + x1 - bw) / 2, fl.y)
        fl.y += bh

# ---------------------------------------------------------------- copy (draft: client to confirm)
EN_STORY = "Grown under the Sinai sun and cold-pressed to keep the olive's fresh, fruity character."
AR_TITLE = 'زيت زيتون بكر ممتاز'
AR_STORY = 'زيتون من أرض سيناء المباركة، معصور على البارد ليحتفظ بنكهته الطازجة'
# (the Arabic font has no Latin punctuation, so Arabic lines avoid . : [ ] and ·)

def body(fl, en_align, ar_align, title_size=50, nutrition=True):
    fl.wrap(B.garamond, 'Extra Virgin Olive Oil', title_size, en_align, title_size * 1.1, asc=36, desc=12)
    fl.gap(4).wrap(B.inter_r, EN_STORY, 22, en_align, 32)
    fl.gap(18).wrap(ar_m, AR_TITLE, 36, ar_align, 50, asc=30, desc=14)
    fl.wrap(ar_r, AR_STORY, 24, ar_align, 40, asc=22, desc=14)
    fl.gap(14).bilingual('Ingredients: 100% extra virgin olive oil', 'المكونات  زيت زيتون بكر ممتاز ١٠٠٪')
    fl.bilingual('Acidity max. 0.8%  ·  Net 1 L', 'الحموضة ٠٫٨٪ كحد أقصى   ١ لتر')
    fl.bilingual('Store in a cool, dark place.', 'يحفظ في مكان بارد ومظلم')
    if nutrition:
        fl.gap(24).nutrition()
    fl.gap(8)
    footer(fl)

def logo_at(cx, top, width):
    """The front wordmark (O, swash L, branch, drop) scaled to `width`, centred on cx."""
    x0, y0, x1, y1 = 428, 148, 762, 410            # wordmark bounds in label units
    s = width / (x1 - x0)
    return (f'<g transform="translate({f(cx - width / 2)},{f(top)}) scale({f(s)}) '
            f'translate({-x0},{-y0})">{B.logo_group()}</g>'), (y1 - y0) * s

def star_at(cx, cy, scale=1.0):
    t = f'translate({f(cx)},{f(cy)}) scale({scale}) translate(-596,-1124)'
    return f'<g transform="{t}" fill="{GOLD}"><path d="{B.STAR}"/><path d="{B.SPARK}"/></g>'

# ---------------------------------------------------------------- the four designs
def design_a():
    """River edge: the left side flows like the front's S; contours run along it."""
    edge = cr(P([(130, -10), (55, 250), (135, 580), (45, 960), (110, 1410)]), 40)
    poly = Polygon([(700, 0), (700, H)] + [tuple(p) for p in edge[::-1]])
    shape = soften(poly.intersection(box(0, 0, W, H)))
    ex = lambda y: np.interp(y, edge[:, 1], edge[:, 0])
    content = shape.intersection(Polygon([(ex(y) + 105, y) for y in np.linspace(0, H, 80)] + [(W, H), (W, 0)]))
    xs, ys, z, st = terrain([(90, 380, 130, 210, 110), (60, 1150, 120, 240, 90), (140, 820, 90, 120, 50)],
                            seed=3, rough=0.0)
    z = (xs - ex(ys)) * 0.7 - z + 90 * gaussian_filter(np.random.default_rng(5).normal(size=xs.shape), 30) * 6
    levels = np.cumsum(np.random.default_rng(4).uniform(9, 24, 9)) - 40
    lines = contours((xs, ys, z, st), levels, shape.difference(content.buffer(14)))
    art = [f'<path d="{lines}" fill="none" stroke="{GOLD}" stroke-width="1.9" stroke-linecap="round"/>']
    lg, lh_ = logo_at(450, 55, 175)
    fl = Flow(content, 55 + lh_ + 60, margin=30)
    body(fl, 'left', 'right')
    return 'River Edge', shape, art + [lg], fl

def design_b():
    """Sinai ridge: the top edge is a mountain line; the terrain's contours sit under it."""
    ridge = cr(P([(-10, 210), (80, 160), (170, 180), (265, 95), (335, 125), (425, 40), (520, 125),
                  (610, 100), (710, 170)]), 30)
    poly = Polygon([tuple(p) for p in ridge] + [(W, H), (0, H)])
    shape = soften(poly.intersection(box(0, 0, W, H)))
    field = terrain([(455, 60, 130, 190, 1.0), (285, 110, 95, 160, .75), (655, 120, 85, 130, .6),
                     (140, 200, 95, 140, .45)], seed=11, rough=0.05)
    lg, lh_ = logo_at(W / 2, 236, 200)
    logo_box = affinity.scale(Point(W / 2, 236 + lh_ / 2).buffer(1, 64), 145, lh_ / 2 + 32)
    mask = shape.intersection(box(0, 0, W, 405)).difference(logo_box)
    lines = contours(field, np.linspace(.12, 1.05, 11), mask)
    art = [f'<path d="{lines}" fill="none" stroke="{GOLD}" stroke-width="1.9" stroke-linecap="round"/>', lg,
           star_at(455, 135, 0.8)]
    content = shape.intersection(box(0, 405, W, H))
    fl = Flow(content, 452)
    body(fl, 'center', 'center')
    return 'Sinai Ridge', shape, art, fl

def design_c():
    """Oil drop: the whole label is the drop from the wordmark; a hill of contours fills its tip."""
    pts = P([(350, 0), (450, 130), (605, 330), (692, 570), (700, 880), (694, 1180), (620, 1352),
             (350, 1400), (80, 1352), (6, 1180), (0, 880), (8, 570), (95, 330), (250, 130)])
    shape = soften(Polygon(cr(pts, 30, closed=True)), r=10, r_in=10).intersection(box(0, 0, W, H))
    field = terrain([(350, 150, 170, 180, 1.0), (470, 300, 120, 90, .35)], seed=7, rough=0.06)
    lg, lh_ = logo_at(W / 2, 175, 185)
    logo_box = affinity.scale(Point(W / 2, 175 + lh_ / 2).buffer(1, 64), 128, lh_ / 2 + 30)
    mask = shape.intersection(box(0, 0, W, 365)).difference(logo_box)
    lines = contours(field, np.linspace(.15, 1.0, 10), mask)
    art = [f'<path d="{lines}" fill="none" stroke="{GOLD}" stroke-width="1.9" stroke-linecap="round"/>']
    content = shape.intersection(box(0, 370, W, H))
    fl = Flow(content, 416, margin=44)
    body(fl, 'center', 'center', title_size=46)
    return 'Oil Drop', shape, art + [lg], fl

def design_d():
    """Echo: a main panel and a separate tall strip, like the front's two pieces."""
    left = cr(P([(40, -10), (0, 320), (40, 720), (4, 1100), (36, 1410)]), 30)
    right = cr(P([(560, -10), (628, 270), (548, 580), (528, 870), (604, 1160), (630, 1410)]), 30)
    main = Polygon([tuple(p) for p in left] + [tuple(p) for p in right[::-1]])
    strip = Polygon([(x + 34, y) for x, y in right] + [(W, H), (W, 0)])
    main = soften(main.intersection(box(0, 0, W, H)))
    strip = soften(strip.intersection(box(0, 0, W, H)), r=26)
    shape = unary_union([main, strip])
    rx = lambda y: np.interp(y, right[:, 1], right[:, 0])
    xs, ys, z, st = terrain([(700, 300, 90, 180, 50), (690, 1050, 80, 260, 40)], seed=2, rough=0.0)
    z = (xs - rx(ys)) * 0.85 + z + 60 * 6 * gaussian_filter(np.random.default_rng(9).normal(size=xs.shape), 26)
    levels = np.cumsum(np.random.default_rng(8).uniform(10, 22, 9)) + 30
    lines = contours((xs, ys, z, st), levels, strip.buffer(-1))
    art = [f'<path d="{lines}" fill="none" stroke="{GOLD}" stroke-width="1.9" stroke-linecap="round"/>']
    lg, lh_ = logo_at(300, 55, 175)
    fl = Flow(main, 55 + lh_ + 60, margin=40)
    body(fl, 'left', 'right')
    return 'Echo', shape, art + [lg], fl

# ---------------------------------------------------------------- write + render
def svg_doc(name, shape, art, fl):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 {W + 40} {H + 40}" width="{W + 40}" height="{H + 40}">
<title>OLife back label — {name} — {PAL_NAME}</title>
<defs>{B.DEFS}</defs>
<g id="substrate"><path d="{path_of(shape)}" fill="{PAPER}"/></g>
<g id="art">{''.join(art)}</g>
<g id="type-ink" fill="{INK}"><path d="{''.join(fl.ink)}"/></g>
<g id="type-gold" fill="{GOLD}"><path d="{''.join(fl.gold)}"/></g>
<g id="rules">{''.join(fl.extra)}</g>
<g id="DIELINE" display="none"><path d="{path_of(shape)}" fill="none" stroke="#EC008C" stroke-width="1"/></g>
</svg>
'''

def main():
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    results = []
    for key, fn in zip('abcd', [design_a, design_b, design_c, design_d]):
        name, shape, art, fl = fn()
        if fl.y > H - 30:
            print(f'  ! back-{key}: content runs to y={fl.y:.0f} (> {H - 30})')
        svg = CW.recolor(svg_doc(name, shape, art, fl), PAL)
        p_svg = os.path.join(OUT, f'back-{key}-{SLUG}.svg')
        p_png = os.path.join(OUT, f'back-{key}-{SLUG}.png')
        open(p_svg, 'w').write(svg)
        subprocess.run(['node', os.path.join(HERE, 'render.js'), p_svg, p_png, '3', '1'], check=True, env=env)
        results.append((key, name, p_png))
        print(f'wrote back-{key}-{SLUG}  ({name}, content ends y={fl.y:.0f})')

    # ---------------------------------------------------------------- comparison sheet, to scale
    PX_MM = 9                                           # sheet pixels per mm
    front = os.path.join(ROOT, 'print', f'olife-sticker-{SLUG}-proof.png')
    items = []
    if os.path.exists(front):
        im = Image.open(front).convert('RGBA')
        # proof has a 40px margin at 600 dpi around 75 mm; trim to the sticker and scale to mm
        k = 600 / 25.4
        im = im.crop((40, 40, im.width - 40, im.height - 40))
        im = im.resize((int(75 * PX_MM), int(170 * PX_MM)), Image.LANCZOS)
        bg = Image.new('RGBA', im.size, (0, 0, 0, 0))
        px = np.array(im); white = (px[..., :3] > 250).all(-1); px[white, 3] = 0
        items.append(('Front', '75 × 170 mm', Image.fromarray(px)))
    for key, name, p in results:
        im = Image.open(p).convert('RGBA')
        s = (W + 40) / 10 * PX_MM / im.width
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        items.append((f'Back {key.upper()} — {name}', '75 × 150 mm', im))
    gap, top = 70, 200
    sw = gap + sum(i[2].width + gap for i in items)
    sh = top + max(i[2].height for i in items) + 160
    sheet = Image.new('RGB', (sw, sh), '#E9E5DD')
    d = ImageDraw.Draw(sheet)
    d.text((gap, 60), f'OLife — back label options · {PAL_NAME}', font=CW.pil_font('cormorant-garamond-latin-600-italic.woff2', 76), fill='#2E2F1E')
    nf, sf = CW.pil_font('inter-latin-500-normal.woff2', 32), CW.pil_font('inter-latin-400-normal.woff2', 24)
    x = gap
    for title, size, im in items:
        sheet.paste(im, (x, top + (1530 - im.height if title == 'Front' else 0)), im)
        yb = top + max(i[2].height for i in items) + 30
        d.text((x, yb), title, font=nf, fill='#2E2F1E')
        d.text((x, yb + 46), size, font=sf, fill='#6A6A58')
        x += im.width + gap
    sheet.save(os.path.join(OUT, f'olife-back-options-{SLUG}.png'))
    print('wrote', f'back/olife-back-options-{SLUG}.png', sheet.size)


if __name__ == '__main__':
    main()
