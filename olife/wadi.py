#!/usr/bin/env python3
"""
OLIFE — "Wadi": the cream label with a flowing S-shaped see-through band, after the
reference render (left bottle). The band is cut out of the label, so the oil shows
through it like a wadi running through Sinai; gold contour lines follow it like a
topographic map. Arabic line: من أرض مباركة لحياة مباركة ("from a blessed land, for a
blessed life").

Writes to olife/wadi/: display/, print/, on-bottle/.
Run:  python3 wadi.py
"""
import math, os, tempfile
from fontTools.misc.transform import Transform
from PIL import Image
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
import build as B
import photo_mockups as PM
import palettes as PA
from build import Label, Font, soften, CORM, MAN, MAN6
from tree_word import chaikin

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "wadi")
AMIRI = Font("amiri-arabic-700-normal.ttf")

PAPER = dict(key="wadi", name="Wadi", base_name="Cream", base_hex="#f2ede2", base_cmyk="C3 M5 Y11 K0",
             ink_name="Deep olive", ink="#2c3a2c", ink_cmyk="C75 M50 Y80 K55",
             foil_key="foil_gold", foil_name="Antique gold")

W, H = 58.0, 118.0
X0, X1 = -W / 2, W / 2


def band_path():
    ctrl = [(15.5, -6), (15.0, 10), (11.5, 24), (2.5, 34), (-3.5, 42), (-1.0, 50), (7.5, 57),
            (14.5, 63), (18.5, 70), (19.5, 75)]
    return LineString(chaikin(ctrl, 5))


def text_on_path(font, text, cap, path, start, track=0.0):
    """Glyphs set left to right along path (baseline on the path), from arclength start."""
    size = font.em(cap)
    gl, w = font.layout(text, size, track)
    s = size / font.upem
    out = []
    for n, gx, gy, adv in gl:
        m = start + gx + adv / 2
        p = path.interpolate(m)
        q = path.interpolate(m + 0.3)
        a = math.atan2(q.y - p.y, q.x - p.x)
        t = (Transform().translate(p.x, p.y).rotate(a).translate(-adv / 2, -gy).scale(s, -s))
        out.append(font.glyph(n, t))
    return " ".join(d for d in out if d), w


def star(cx, cy, r=2.4):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.22
        if i in (2, 6):
            rr = r * 0.7 if i % 2 == 0 else rr
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return Polygon(pts).buffer(0.05)


def wadi():
    card = soften(box(X0, 0, X1, H), convex=3.0, concave=0)
    path = band_path()
    band = path.buffer(4.6, cap_style=1, quad_segs=24)
    # the band is open at the top edge, closed (rounded) at its lower end
    shape = soften(card.difference(band), convex=0.8, concave=0.8)
    window = card.difference(shape).intersection(card.buffer(-0.01))
    lab = Label("wadi", "Wadi · flowing band", "olive_black", shape)
    lab.holes = []                                     # the band breaks the top edge: it is part of the outline

    # wordmark and text
    lab.add("ink", CORM.text("OLife", 8.2, -23.5, 21.0, track=-0.01)[0])
    lab.add("ink", MAN6.text("EXTRA VIRGIN", 2.35, -23.0, 64.0, track=0.06)[0])
    lab.add("ink", MAN6.text("OLIVE OIL", 2.35, -23.0, 68.4, track=0.06)[0])
    lab.add("ink", MAN.text("ACIDITY MAX 0.7%", 1.55, -23.0, 72.6, track=0.08)[0])
    lab.add("ink", MAN.text(f"SINAI, EGYPT  ·  {B.VOLUME.upper()}", 1.55, 2.0, 112.0, track=0.12, anchor="middle")[0])

    # Arabic line running up beneath the lower bend of the band (reads right to left, rising)
    base = LineString(chaikin([(-24.5, 97.0), (-9.0, 93.0), (5.0, 86.5), (17.0, 79.5)], 5))
    ar = "من أرض مباركة لحياة مباركة"
    cap = 3.2
    w0 = AMIRI.width(ar, cap)
    cap *= (base.length - 1.5) / w0
    d, wa = text_on_path(AMIRI, ar, cap, base, 0.75)
    lab.add("foil_gold", d)
    arabic_zone = affinity.translate(base, 0, -2.4).buffer(4.8)
    lab.add("foil_gold", star(2.0, 102.5))

    # topographic contour lines in gold, following the band
    keep_out = unary_union([box(-30, -1, 9.0, 25), box(-30, 58, 3.5, 75), box(-12, 99, 16, 116)])
    lines = []
    for side in (-1, 1):
        for k, dd in enumerate((2.0, 3.4, 4.8, 6.3, 7.9, 9.6)):
            off = path.offset_curve(side * (4.6 + dd))
            lines.append(off)
    # a few closed rings on the left, like a hill on a map
    for r in (2.2, 4.0, 5.8, 7.6):
        lines.append(Point(-19.5, 48.0).buffer(r, quad_segs=48).exterior)
    g = unary_union([l.buffer(0.09) for l in lines])
    g = g.intersection(shape.buffer(-1.6)).difference(keep_out).difference(arabic_zone).difference(band.buffer(1.4))
    lab.add("foil_gold", g)
    return lab


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    lab = wadi()
    lab.theme = PA.theme(PAPER)
    lab.theme["grain"] = 0.55
    B.build_display(lab); B.build_print(lab)
    s = PM.PX_PER_MM * PM.SS
    svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
    sp = os.path.join(tmp, "wadi.svg")
    open(sp, "w").write(svg)
    job = dict(svg=sp, png=os.path.join(tmp, "wadi.png"), w=vw * s, h=vh * s)
    PM.render([job], tmp)
    top = 668
    comp = PM.place(clean, job["png"], ((0 - vx) * s, (lab.shape.bounds[1] - vy) * s), (PM.axis_x(top), top), face=True)
    comp = PM.sheen(clean, comp)
    comp.save(os.path.join(OUT, "on-bottle", "olife-wadi-on-marasca.jpg"), quality=92)
    comp.crop((300, 150, 860, 1560)).save(os.path.join(OUT, "olife-wadi-on-marasca-crop.jpg"), quality=92)
    b = lab.shape.bounds
    print(lab.title, round(b[2] - b[0], 1), "x", round(b[3] - b[1], 1), "mm")


if __name__ == "__main__":
    main()
