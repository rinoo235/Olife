#!/usr/bin/env python3
"""
OLife wordmark concepts: high-contrast editorial serif (the reference's left label) combined
with the oversized O and its golden olive drop (the reference's right label).

Every O and every drop is drawn here (not taken from a font); "Life" is set from a display
serif and adjusted per concept. Units: cap height of "Life" = 100, baseline y = 0, y down.

Writes marks/:
  <key>-mark.png      the wordmark alone on ivory
  <key>-detail.png    close-up of the O and drop with construction lines
  <key>-mark.svg      vector wordmark (olive + gold)
  <key>-photo.jpg     on the cream Sinai sticker (reference_print / wordmarks pipeline)
  small-sizes.png     all six at 30, 18 and 10 mm wide, on ivory and on olive

Run:  python3 olife_marks.py [keys...]
"""
import math, os, sys, json, subprocess, tempfile
import numpy as np
from PIL import Image
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import affinity
from fontTools.misc.transform import Transform
from build import Font
from tree_word import FlatPen, chaikin
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "marks")

OLIVE = "#2e3826"
GOLD = "#b8975e"
IVORY = "#f3eee2"
INK_ON_OLIVE = "#efe7d3"

BODONI = Font("HC_Bodoni_Moda_normal_28_500.ttf")
BODONI_I = Font("HC_Bodoni_Moda_italic_28_500.ttf")
PLAY = Font("HC_Playfair_Display_normal_400.ttf")
PLAY_I = Font("HC_Playfair_Display_italic_400.ttf")
PRATA = Font("HC_Prata_normal_400.ttf")
GILDA = Font("HC_Gilda_Display_normal_400.ttf")
INTER = Font("inter-latin-400-normal.ttf")
INTER5 = Font("inter-latin-500-normal.ttf")


# ------------------------------------------------------------------ drawing kit
def ellipse(cx, cy, rx, ry, rot=0.0, n=360, p=2.0):
    """Superellipse (p=2 is an ellipse), rotated by rot degrees."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = rx * math.copysign(abs(c) ** (2 / p), c)
        y = ry * math.copysign(abs(s) ** (2 / p), s)
        pts.append((x, y))
    g = Polygon(pts)
    g = affinity.rotate(g, rot, origin=(0, 0))
    return affinity.translate(g, cx, cy)


def ring_O(cx, cy, rx, ry, thick, thin, stress=0.0, rot=0.0, p=2.0, shift=(0.0, 0.0)):
    """A contrast O: outer oval minus a narrower inner oval (thick sides, thin top and bottom).
    stress tilts the inner oval (calligraphic axis); shift moves it (to weight one side)."""
    outer = ellipse(cx, cy, rx, ry, rot, p=p)
    inner = ellipse(cx + shift[0], cy + shift[1], rx - thick, ry - thin, rot + stress, p=p)
    return outer.difference(inner), inner


def drop(tip_x, tip_y, h, w, rot=0.0, m=1.25, n=240):
    """Olive-oil drop, point up: tip at (tip_x, tip_y), height h, width w. rot turns it about the tip."""
    pts = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        x = math.sin(t) * abs(math.sin(t / 2)) ** m
        y = (1 - math.cos(t)) / 2
        pts.append((x, y))
    xs = np.array([p[0] for p in pts])
    k = (w / 2) / xs.max()
    g = Polygon([(tip_x + x * k, tip_y + y * h) for x, y in pts]).buffer(0)
    return affinity.rotate(g, rot, origin=(tip_x, tip_y)) if rot else g


def taper(pts, widths):
    pts = np.asarray(pts, float)
    n = len(pts)
    L, R = [], []
    for i in range(n):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        v = b - a; v /= (np.linalg.norm(v) or 1)
        nrm = np.array([-v[1], v[0]])
        w = np.interp(i / (n - 1), np.linspace(0, 1, len(widths)), widths)
        L.append(pts[i] + nrm * w / 2); R.append(pts[i] - nrm * w / 2)
    return Polygon(L + R[::-1]).buffer(0)


def setw(font, text, cap, x, base=0.0, track=0.0, sx=1.0):
    """Set text: list of (char, geom, left x, advance). cap = cap height in units."""
    size = font.em(cap)
    k = size / font.upem
    gl, w = font.layout(text, size, track)
    out = []
    for (n, gx, gy, adv), ch in zip(gl, text):
        t = Transform().translate(x, base).scale(sx, 1).translate(gx, -gy).scale(k, -k)
        out.append((ch, glyph_geom(font, n, t), x + gx * sx, adv * sx))
    return out, w * sx


def glyph_geom(font, name, t):
    """Glyph outline as geometry; overlapping contours (variable-font instances) are merged by winding."""
    pen = FlatPen(font.gs)
    font.gs[name].draw(TransformPen(pen, t))
    cs = [c for c in pen.contours if len(c) > 2]
    if not cs:
        return Polygon()

    def area(c):
        a = np.array(c)
        return 0.5 * np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])
    ar = [area(c) for c in cs]
    sgn = np.sign(ar[int(np.argmax(np.abs(ar)))])
    pos = unary_union([Polygon(c).buffer(0) for c, a in zip(cs, ar) if np.sign(a) == sgn])
    neg = unary_union([Polygon(c).buffer(0) for c, a in zip(cs, ar) if np.sign(a) != sgn])
    return pos.difference(neg) if not neg.is_empty else pos


def union(gs):
    return unary_union([g for g in gs if g is not None and not g.is_empty])


def split_i_dot(geom):
    """i glyph -> (stem, dot): the dot is the part whose bottom is highest."""
    parts = sorted(getattr(geom, "geoms", [geom]), key=lambda p: p.bounds[3])
    return union(parts[1:]), parts[0]


# ------------------------------------------------------------------ the concepts
# Each returns dict(ink=geom, gold=geom, guides=[geoms], notes=[(x, y, text)], focus=(x0,y0,x1,y1))

def lacrima():
    """Bodoni-contrast O, half again as tall as Life; a gold drop hangs from its top hairline."""
    rx, ry = 62, 76
    cx, cy = rx, -ry
    O, inner = ring_O(cx, cy, rx, ry, thick=19, thin=3.4)
    top_in = cy - (ry - 3.4)
    d = drop(cx, top_in - 1.2, 50, 29)
    life, w = setw(BODONI, "Life", 100, cx + rx + 7)
    ink = union([O] + [g for _, g, _, _ in life])
    return dict(ink=ink, gold=d,
                guides=[ellipse(cx, cy, rx, ry).exterior, inner.exterior,
                        LineString([(cx, cy - ry - 14), (cx, 14)])],
                notes=[(cx + 16, top_in + 22, "the drop hangs from the top hairline, as if forming"), (cx + rx - 9, cy, "Bodoni contrast: a 19 stroke against a 3.4 hairline"), (cx - rx + 6, cy - ry + 10, "the O rises to 1.52 × the cap height of Life")],
                focus=(-10, -2 * ry - 18, 2 * rx + 14, 14))


def seme():
    """A heavy olive-shaped O whose counter is a drop: the gold drop sits inside like a seed."""
    rx, ry = 57, 71
    cx, cy = rx, -ry
    outer = ellipse(cx, cy, rx, ry, p=2.08)
    cnt = drop(cx, cy - ry + 17, 2 * ry - 30, 58, m=1.15)
    O = outer.difference(cnt)
    gold = cnt.buffer(-4.2)
    life, w = setw(PLAY, "Life", 100, cx + rx + 8)
    ink = union([O] + [g for _, g, _, _ in life])
    return dict(ink=ink, gold=gold,
                guides=[outer.exterior, cnt.exterior, LineString([(cx, cy - ry - 12), (cx, 12)])],
                notes=[(cx, cy - ry + 19, "the counter is cut as a drop, point up"), (cx + 14, cy + 22, "a gold seed inside it, with a 4.2 ivory margin"), (cx - rx + 9, cy, "heavy, olive-shaped outer contour")],
                focus=(-10, -2 * ry - 16, 2 * rx + 14, 14))


def legato():
    """Italic O tied to the L; the L's foot runs on under the word and ends in a gold drop."""
    rx, ry = 47, 70
    cx, cy = rx + 10, -ry
    O, inner = ring_O(cx, cy, rx, ry, thick=15, thin=3.0, stress=-5, rot=14)
    life, w = setw(PLAY_I, "Life", 100, cx + rx - 21)
    L = life[0][1]
    lb = L.bounds
    end_x = life[-1][2] + life[-1][3] + 4
    ctrl = [(lb[2] - 6, -1.2), (lb[2] + 12, 3.5), (life[2][2] + 10, 8.5), (end_x - 22, 8.0), (end_x - 4, 3.0),
            (end_x + 4, -1.0)]
    sw = taper(chaikin(ctrl, 5), [4.5, 3.4, 2.2, 1.3, 1.0])
    tip = ctrl[-1]
    d = drop(tip[0] + 0.5, tip[1] - 0.6, 31, 18)
    ink = union([O, sw] + [g for _, g, _, _ in life])
    return dict(ink=ink, gold=d,
                guides=[LineString([(cx - 40 * math.sin(math.radians(14)) * 3, cy + 100), (cx + 40 * math.sin(math.radians(14)) * 3, cy - 100)]),
                        LineString([(-10, 0), (end_x + 20, 0)])],
                notes=[(cx + rx - 14, cy - ry * 0.45, "the O and the L meet in one stroke"), (life[2][2] + 6, 8, "the L's foot runs on under the word as a hairline"), (end_x + 4, 20, "and gathers into a gold drop at the end")],
                focus=(-6, -2 * ry - 14, end_x + 26, 40))


def stilla():
    """The right-hand reference, refined: the O's bottom hairline gathers to a point and a gold drop falls from it."""
    rx, ry = 60, 74
    cx, cy = rx, -ry
    O, inner = ring_O(cx, cy, rx, ry, thick=18, thin=3.4)
    # the hairline gathers into a small point under the O
    pts = chaikin([(cx - 13, -1.5), (cx - 4, 0.6), (cx, 5.2), (cx + 4, 0.6), (cx + 13, -1.5)], 4)
    pinch = Polygon(pts + [(cx + 13, -4), (cx - 13, -4)]).buffer(0)
    d = drop(cx, 8.6, 34, 21)
    life, w = setw(PRATA, "Life", 100, cx + rx + 8)
    ink = union([O, pinch] + [g for _, g, _, _ in life])
    return dict(ink=ink, gold=d,
                guides=[ellipse(cx, cy, rx, ry).exterior, LineString([(cx, cy - ry - 12), (cx, 48)]),
                        LineString([(cx - rx - 10, 0), (cx + rx + 10, 0)])],
                notes=[(cx, 2.5, "the bottom hairline gathers to a point"), (cx, 26, "a gold drop falls below the baseline"), (cx + rx - 9, cy, "upright, quiet contrast throughout")],
                focus=(-10, -2 * ry - 14, 2 * rx + 14, 52))


def oliva():
    """The O as an olive on the tree: tilted oval with a hairline stalk; the i is dotted with a drop."""
    rx, ry = 44, 60
    cx, cy = rx + 6, -ry - 4
    O, inner = ring_O(cx, cy, rx, ry, thick=13, thin=3.2, rot=-18, stress=0)
    tp = affinity.rotate(Point(cx, cy - ry), -18, origin=(cx, cy))
    top = (tp.x, tp.y)
    stalk_pts = chaikin([(top[0], top[1] + 3), (top[0] + 1.5, top[1] - 8), (top[0] + 6, top[1] - 16),
                         (top[0] + 13, top[1] - 21)], 5)
    stalk = taper(stalk_pts, [3.4, 2.4, 1.4, 0.8])
    life, w = setw(GILDA, "Life", 100, cx + rx + 12, track=0.05)
    gs = []
    gold = None
    for ch, g, xl, adv in life:
        if ch == "i":
            stem, dot = split_i_dot(g)
            c = dot.centroid
            gold = drop(c.x + 0.5, c.y - 12, 24, 15)
            g = stem
        gs.append(g)
    ink = union([O, stalk] + gs)
    return dict(ink=ink, gold=gold,
                guides=[affinity.rotate(LineString([(cx, cy - ry - 20), (cx, cy + ry + 14)]), -18, origin=(cx, cy))],
                notes=[(top[0] + 8, top[1] - 14, "a single hairline stalk"), (cx, cy, "the O tilted 18°, like an olive on the branch"), (gold.centroid.x, gold.centroid.y, "the i is dotted with a drop of oil")],
                focus=(-8, cy - ry - 46, 2 * rx + 70, 14))


def livello():
    """The O holds the oil: gold fills the lower counter with a meniscus; italic Life leans in."""
    rx, ry = 66, 78
    cx, cy = rx, -ry
    O, inner = ring_O(cx, cy, rx, ry, thick=19, thin=3.4)
    level = cy + ry * 0.18
    xs = np.linspace(cx - rx, cx + rx, 120)
    surface = [(x, level - 0.0016 * (x - cx) ** 2 * 1.0) for x in xs]
    oil_area = Polygon(surface + [(cx + rx, cy + ry + 5), (cx - rx, cy + ry + 5)])
    gold = inner.buffer(-3.6).intersection(oil_area)
    life, w = setw(BODONI_I, "Life", 100, cx + rx - 3)
    ink = union([O] + [g for _, g, _, _ in life])
    return dict(ink=ink, gold=gold,
                guides=[LineString([(cx - rx - 14, level), (cx + rx + 14, level)]), inner.exterior],
                notes=[(cx, level + 20, "gold oil fills 41% of the counter"), (cx + rx * 0.62, level - 2, "a slight meniscus where oil meets glass"), (cx + rx - 1, cy - ry * 0.45, "italic Life leans into the O")],
                focus=(-10, -2 * ry - 16, 2 * rx + 24, 14))


CONCEPTS = [
    ("lacrima", "Lacrima", "The drop forming",
     "A Bodoni-contrast O, half again as tall as the rest of the word, with a single gold drop "
     "hanging from its top hairline: the moment oil leaves the press. Life is set close and upright, "
     "so the O reads as both letter and symbol.", lacrima),
    ("seme", "Seme", "The seed",
     "A heavy olive-shaped O whose counter is cut as a drop, with a gold drop set inside it like the "
     "stone in the fruit. The strongest symbol of the six: it works alone as a seal, a cap top or a favicon.",
     seme),
    ("legato", "Legato", "One continuous stroke",
     "The most calligraphic. An italic O shares its stroke with the L, and the L's foot runs on under "
     "the word, thins to a hairline and gathers into a gold drop at the end, like oil running down a bottle.",
     legato),
    ("stilla", "Stilla", "The first drop",
     "Your right-hand reference, refined. The O's bottom hairline gathers into a point and a gold drop "
     "falls from it, below the baseline, as if the letter itself had been pressed. Life is upright and calm, "
     "so the drop is the one moment of movement.", stilla),
    ("oliva", "Oliva", "From fruit to oil",
     "The O is an olive, turned on its axis with a single hairline stalk, and the i is dotted with a gold "
     "drop: fruit at the start of the word, oil inside it. Lighter and more spacious, with a Mediterranean feel.",
     oliva),
    ("livello", "Livello", "The O holds the oil",
     "The O as a vessel: gold oil fills the lower counter, with a slight meniscus where it meets the glass. "
     "Italic Life leans into the O, as in the left-hand reference.", livello),
]


# ------------------------------------------------------------------ rendering
def d_of(g, k=1.0, dx=0.0, dy=0.0):
    if g is None or g.is_empty:
        return ""
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type != "Polygon":
            continue
        for r in [p.exterior] + list(p.interiors):
            c = np.array(r.coords)
            out.append("M" + " L".join("%.2f %.2f" % (x * k + dx, y * k + dy) for x, y in c[:-1]) + " Z")
    return " ".join(out)


def ld_of(g, k=1.0, dx=0.0, dy=0.0):
    out = []
    for l in getattr(g, "geoms", [g]):
        if l.geom_type == "Polygon":
            l = l.exterior
        c = np.array(l.coords)
        out.append("M" + " L".join("%.2f %.2f" % (x * k + dx, y * k + dy) for x, y in c))
    return " ".join(out)


def bounds(c):
    return union([c["ink"], c["gold"]]).bounds


def mark_svg(c, w_px, h_px, bg=IVORY, ink=OLIVE, gold=GOLD, fill=0.62):
    x0, y0, x1, y1 = bounds(c)
    k = min(w_px * fill / (x1 - x0), h_px * fill / (y1 - y0))
    dx = w_px / 2 - (x0 + x1) / 2 * k
    dy = h_px / 2 - (y0 + y1) / 2 * k
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" viewBox="0 0 {w_px} {h_px}">'
            + (f'<rect width="100%" height="100%" fill="{bg}"/>' if bg else "")
            + f'<path d="{d_of(c["ink"], k, dx, dy)}" fill="{ink}" fill-rule="evenodd"/>'
            f'<path d="{d_of(c["gold"], k, dx, dy)}" fill="{gold}" fill-rule="evenodd"/></svg>')


def label(text, x, y, cap, font=INTER, anchor="start"):
    return font.text(text, cap, x, y, anchor=anchor)[0]


def detail_svg(c, w_px, h_px):
    """Close-up of the O: the mark large, construction lines in pale gold, numbered notes below."""
    band = 30 + 22 * len(c["notes"])
    ah = h_px - band
    fx0, fy0, fx1, fy1 = c["focus"]
    k = min(w_px / (fx1 - fx0), ah / (fy1 - fy0)) * 0.84
    dx = w_px / 2 - (fx0 + fx1) / 2 * k
    dy = ah / 2 - (fy0 + fy1) / 2 * k
    gd = " ".join(ld_of(g, k, dx, dy) for g in c["guides"])
    marks, legend = [], []
    for i, (x, y, t) in enumerate(c["notes"]):
        px, py = x * k + dx, y * k + dy
        px = min(max(px, 16), w_px - 16); py = min(max(py, 16), ah - 10)
        marks.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="10" fill="#f6f1e5" stroke="#9c7b46" stroke-width="1"/>'
                     f'<path d="{label(str(i + 1), px, py + 4.2, 8.6, INTER5, anchor="middle")}" fill="#7a5f33"/>')
        ly = ah + 26 + 22 * i
        legend.append(f'<path d="{label(str(i + 1), 28, ly, 8.6, INTER5, anchor="middle")}" fill="#7a5f33"/>'
                      f'<circle cx="28" cy="{ly - 4.3:.1f}" r="9" fill="none" stroke="#9c7b46" stroke-width="1"/>'
                      f'<path d="{label(t[0].upper() + t[1:], 46, ly, 9.4)}" fill="#5f5846"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" viewBox="0 0 {w_px} {h_px}">'
            f'<defs><clipPath id="cl"><rect width="{w_px}" height="{ah}"/></clipPath></defs>'
            f'<rect width="100%" height="100%" fill="#ece5d5"/><g clip-path="url(#cl)">'
            f'<path d="{d_of(c["ink"], k, dx, dy)}" fill="{OLIVE}" fill-rule="evenodd"/>'
            f'<path d="{d_of(c["gold"], k, dx, dy)}" fill="{GOLD}" fill-rule="evenodd"/>'
            f'<path d="{gd}" fill="none" stroke="#b08d57" stroke-width="1" stroke-dasharray="5 4" opacity="0.85"/>'
            f'<path d="{d_of(c["ink"], k, dx, dy)} {d_of(c["gold"], k, dx, dy)}" fill="none" stroke="#c9ae7c" stroke-width="0.8" opacity="0.9"/>'
            + "".join(marks) + f'</g><path d="M0 {ah} H{w_px}" stroke="#d6cbb3" stroke-width="1"/>' + "".join(legend) + "</svg>")


def chromium(jobs):
    """jobs: list of (svg text, png path, width, height)."""
    tmp = tempfile.mkdtemp()
    items = []
    for i, (s, png, w, h) in enumerate(jobs):
        p = os.path.join(tmp, f"{i}.svg")
        open(p, "w").write(s)
        hp = os.path.join(tmp, f"{i}.html")
        open(hp, "w").write(f'<html><body style="margin:0"><img src="file://{p}" style="width:{w}px;height:{h}px;display:block"></body></html>')
        items.append(dict(html=hp, png=png, w=w, h=h))
    js = os.path.join(tmp, "r.js")
    open(js, "w").write("""const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const items=%s;
for(const it of items){const p=await b.newPage({viewport:{width:it.w,height:it.h},deviceScaleFactor:2});
await p.goto('file://'+it.html);await p.waitForTimeout(120);await p.screenshot({path:it.png,clip:{x:0,y:0,width:it.w,height:it.h}});await p.close();}
await b.close();})();""" % json.dumps(items))
    subprocess.run(["node", js], check=True)


def on_sticker(c, A0, path):
    """Place the concept in the sticker's top panel and render the sticker photo."""
    import reference_print as RP
    x0, y0, x1, y1 = bounds(c)
    k = min(166 / (x1 - x0), 96 / (y1 - y0))
    cxp, cyp = 219.0, 108.0
    ox = cxp - (x0 + x1) / 2 * k
    oy = cyp - (y0 + y1) / 2 * k

    def T(g):
        g = affinity.scale(g, k, k, origin=(0, 0))
        g = affinity.translate(g, ox, oy)
        fx, fy = RP.P(0, 0)
        return affinity.translate(g, fx, fy)
    A = dict(A0)
    A["text"] = dict(A0["text"])
    A["text"]["word"] = RP.path_d(T(c["ink"]), 1)
    A["word_gold"] = RP.path_d(T(c["gold"]), 1)
    RP.photo(A, path)
    open(path.replace("-photo.jpg", "-print.svg"), "w").write(RP.svg(A, "print"))


def small_sizes(concepts, path):
    """Each mark at 30, 18 and 10 mm wide (at 4 px/mm, i.e. about 100 dpi screen size), ivory and olive."""
    rows = []
    W, rh = 960, 92
    y = 64
    parts = []
    hx = 170
    for bgname in ('on ivory', 'on olive'):
        for mm in (30, 18, 10):
            parts.append(f'<path d="{label(f"{mm} mm", hx, 34, 8.5)}" fill="#7d745f"/>')
            hx += mm * 4.2 + 48
        hx += 30
    for key, name, *_ in concepts:
        c = CACHE[key]
        x = 170
        for bg, ink in ((IVORY, OLIVE), (OLIVE, INK_ON_OLIVE)):
            for mm in (30, 18, 10):
                wpx = mm * 4.2
                x0, y0, x1, y1 = bounds(c)
                k = wpx / (x1 - x0)
                hh = (y1 - y0) * k
                parts.append(f'<rect x="{x - 12}" y="{y - 6}" width="{wpx + 24}" height="{rh - 12}" fill="{bg}"/>')
                parts.append(f'<path d="{d_of(c["ink"], k, x - x0 * k, y + (rh - 12) / 2 - 6 - (y0 + y1) / 2 * k)}" fill="{ink}" fill-rule="evenodd"/>')
                parts.append(f'<path d="{d_of(c["gold"], k, x - x0 * k, y + (rh - 12) / 2 - 6 - (y0 + y1) / 2 * k)}" fill="{GOLD}" fill-rule="evenodd"/>')
                x += wpx + 48
            x += 30
        parts.append(f'<path d="{label(name, 24, y + 46, 15, INTER5)}" fill="{OLIVE}"/>')
        y += rh
    H = y + 30
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
         f'<rect width="100%" height="100%" fill="#e6dfcf"/>' + "".join(parts) + "</svg>")
    chromium([(s, path, W, H)])


CACHE = {}


def main(keys=None):
    os.makedirs(OUT, exist_ok=True)
    jobs = []
    for key, name, idea, text, fn in CONCEPTS:
        if keys and key not in keys:
            continue
        c = fn()
        CACHE[key] = c
        jobs.append((mark_svg(c, 900, 560), os.path.join(OUT, f"{key}-mark.png"), 900, 560))
        jobs.append((detail_svg(c, 900, 560), os.path.join(OUT, f"{key}-detail.png"), 900, 560))
        open(os.path.join(OUT, f"{key}-mark.svg"), "w").write(mark_svg(c, 1200, 700, bg=None, fill=0.9))
    chromium(jobs)
    if "--quick" in sys.argv:
        return
    small_sizes([c for c in CONCEPTS if c[0] in CACHE], os.path.join(OUT, "small-sizes.png"))
    import reference_print as RP
    A0 = RP.build()
    for key, *_ in CONCEPTS:
        if key in CACHE:
            on_sticker(CACHE[key], A0, os.path.join(OUT, f"{key}-photo.jpg"))
            print(key)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if not a.startswith("--")] or None)
