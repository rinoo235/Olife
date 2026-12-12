#!/usr/bin/env python3
"""
OLIFE — the Sinai olive tree and the wordmark as one picture.
Four ways to join the stained-glass tree (Albero · Vetrata) to OLIFE:

  radici   the roots grow down out of the trunk and hold each letter
  seme     the O is the seed: it cracks open at the top and the tree grows out of it
  chioma   OLIFE hangs inside the crown, the letters held up by the branches
  sinai    the label's top edge is the Sinai ridge; the tree stands on the summit,
           the mountain's strata run down into the wordmark

Reference palette: warm ivory, charcoal, matte copper.
Writes to olife/tree-word/: display/, print/, on-bottle/ and a contact sheet.
Run:  python3 tree_word.py
"""
import math, os, tempfile
from fontTools.pens.basePen import BasePen
from fontTools.pens.transformPen import TransformPen
from fontTools.misc.transform import Transform
from PIL import Image, ImageDraw, ImageFont
import build as B
import photo_mockups as PM
import palettes as PA
import trees as T
import reference_palette as RP
from build import (Label, ellipse, soften, CORM, CORM_I, MAN6, Polygon, Point, LineString, box,
                   unary_union, affinity)
from shapely.geometry import MultiPolygon

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tree-word")


# ------------------------------------------------------------------ type as geometry
class FlatPen(BasePen):
    def __init__(self, gs):
        super().__init__(gs)
        self.contours, self.cur = [], []

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, 13):
            t = i / 12
            mt = 1 - t
            self.cur.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                             mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8
            mt = 1 - t
            self.cur.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                             mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


def glyph_geom(font, name, t):
    pen = FlatPen(font.gs)
    font.gs[name].draw(TransformPen(pen, t))
    g = Polygon()
    for c in pen.contours:
        g = g.symmetric_difference(Polygon(c).buffer(0))
    return g


def letters(font, text, cap, x, y, track=0.0, anchor="start"):
    """Per-letter geometry: list of (char, geom, x_left, advance). Baseline at y."""
    size = font.em(cap)
    gl, w = font.layout(text, size, track)
    start = {"start": 0, "middle": -w / 2, "end": -w}[anchor]
    s = size / font.upem
    out = []
    for ch, (n, gx, gy, adv) in zip(text, gl):
        t = Transform().translate(x + start + gx, y - gy).scale(s, -s)
        out.append((ch, glyph_geom(font, n, t), x + start + gx, adv))
    return out, w


def olife_mark(cx, base, cap=10.6, gap=1.6, track=0.10):
    """OLIFE as geometry: (O ring, O counter, [(ch, geom, x, adv)] for L I F E, total width, x0)."""
    ring_ry = cap * 0.56
    life_w = CORM.width("LIFE", cap, track)
    total = ring_ry * 0.82 * 2 + gap + life_w
    x0 = cx - total / 2
    outer, counter = T.window_o(x0 + ring_ry * 0.82, base - cap / 2, ring_ry)
    ls, _ = letters(CORM, "LIFE", cap, x0 + ring_ry * 1.64 + gap, base, track)
    return outer, counter, ls, total, x0


def descriptor(lab, cx, y, sinai=True):
    lab.add("foil_gold", box(cx - 4, y, cx + 4, y + 0.22))
    lab.add("ink", MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.55, cx, y + 5.0, 0.30, "middle")[0])
    tail = f"cold extracted · Sinai, Egypt · {B.VOLUME}" if sinai else f"cold extracted · {B.VOLUME}"
    lab.add("ink", CORM_I.text(tail, 2.1, cx, y + 10.0, 0.03, "middle")[0])


def glass_tree(can, clumps, ty0, ty1, w_mid=3.3, w_top=2.6, w_root=9.0, lean=2.4, twist=1.5, extra=()):
    """The Vetrata tree: crown + trunk window divided by tapered branch bridges."""
    tr, xc = T.trunk(ty0, ty1, w_mid=w_mid, w_top=w_top, w_root=w_root, lean=lean, twist=twist)
    window = unary_union([can, tr] + list(extra)).buffer(0.6).buffer(-0.6)
    hub = (xc(ty0 + 2), ty0 + 2)
    targets = [(c.centroid.x, c.centroid.y) for c in clumps if c.centroid.y < hub[1] - 6]
    targets = [(hub[0] + (x - hub[0]) * 1.6, hub[1] + (y - hub[1]) * 1.45) for x, y in targets]
    branches = T.branching(hub, targets, twig=0.34, spread=36)
    split = LineString([(xc(y) + 0.5 * math.sin((y - ty0) / 4), y)
                        for y in [ty0 + 6 + i * 0.5 for i in range(int((ty1 - ty0 - 7) / 0.5))]])
    bridges = unary_union([T.tapered(l, 2.2, 0.9) if i % 3 == 0 else T.tapered(l, 1.0, 0.55)
                           for i, l in enumerate(branches)] + [split.buffer(0.45, cap_style=2)])
    return window, bridges, tr, xc, hub


def cells_of(window, bridges):
    cells = window.buffer(-0.15).difference(bridges)
    return unary_union([c.buffer(-0.35).buffer(0.35) for c in getattr(cells, "geoms", [cells]) if c.area > 3])


def parts(g):
    return list(getattr(g, "geoms", [g]))


def finish(lab, outer, cells, extra_holes=(), window=None, rings_cut=None):
    holes = parts(cells) + list(extra_holes)
    shape = outer
    for h in holes:
        shape = shape.difference(h)
    lab.shape = shape
    lab.holes = holes
    if window is not None:
        rings = unary_union([window.buffer(r).exterior.buffer(0.07) for r in (2.6, 3.7)]).intersection(outer.buffer(-1.6))
        if rings_cut is not None:
            rings = rings.difference(rings_cut)
        lab.add("deboss", rings)
    return lab


# 1 ---------------------------------------------------------------- Radici
def radici():
    can, clumps = T.canopy(clumps=True)
    cb = can.bounds
    ty0, ty1 = cb[3] - 6, 62.0
    window, bridges, tr, xc, hub = glass_tree(can, clumps, ty0, ty1, w_root=7.4, lean=1.6)
    cap, base = 10.6, 94.0
    # place the word so the I sits right under the trunk
    outer_o, counter, ls, total, x0 = olife_mark(0, base, cap)
    i_ch = [l for l in ls if l[0] == "I"][0]
    i_cx = i_ch[1].centroid.x
    dx = 0.0
    outer_o, counter = affinity.translate(outer_o, dx), affinity.translate(counter, dx)
    ls = [(c, affinity.translate(g, dx), x + dx, a) for c, g, x, a in ls]
    top = base - cap
    root0 = (xc(ty1), ty1 + 1.2)
    targets = []
    ob = outer_o.bounds
    targets.append(((ob[0] + ob[2]) / 2 + 1.0, ob[1] + 0.3))
    for c, g, x, a in ls:
        b = g.bounds
        if c == "L":
            targets.append((b[0] + 1.3, b[1] + 0.2))
        elif c == "I":
            targets.append(((b[0] + b[2]) / 2, b[1] + 0.2))
        elif c == "F":
            targets.append((b[0] + 1.3, b[1] + 0.2))
        elif c == "E":
            targets.append((b[0] + 1.3, b[1] + 0.2))
    roots = []
    for tx, ty in targets:
        side = 1 if tx < root0[0] else -1
        if abs(tx - root0[0]) < 0.6:
            roots.append(T.tapered(LineString([root0, (tx, ty)]), 1.6, 0.9))
            continue
        start = (root0[0] - side * 1.6, root0[1])
        line = T.curve(start, (tx, ty), bend=0.22 * side)
        roots.append(T.tapered(line, 1.5, 0.35))
        # a rootlet off each main root
        L = line.length
        p = line.interpolate(0.55 * L)
        roots.append(T.tapered(T.curve((p.x, p.y), (p.x - side * 3.0, p.y + 5.5), bend=0.2 * side), 0.6, 0.2))
    roots_g = unary_union(roots)
    crown = can.buffer(5.6, quad_segs=48)
    outer = T.stele(crown, bottom=118.0, slab_top=34.0)
    lab = Label("tree-radici", "Radici · the roots hold the word", "olive_black", outer)
    cells = cells_of(window, bridges)
    finish(lab, outer, cells, [counter], window, rings_cut=box(-40, ty1 - 1, 40, 200))
    lab.add("foil_gold", unary_union([window.buffer(1.0).difference(window.buffer(-0.5)),
                                      bridges.intersection(window.buffer(0.3))]))
    lab.add("foil_gold", roots_g.difference(counter))
    lab.add("foil_gold", outer_o.difference(counter.buffer(-0.5)))
    for c, g, x, a in ls:
        lab.add("foil_gold", g)
    descriptor(lab, 0, base + 3.6)
    return lab


# 2 ---------------------------------------------------------------- Seme
def seme():
    cap, base = 11.0, 92.0
    outer_o, counter, ls, total, x0 = olife_mark(0, base, cap, gap=1.7)
    oc = counter.centroid
    can, clumps = T.canopy(scale=0.62, top=12.0, cx=-0.5, clumps=True)
    cb = can.bounds
    hub = (-5.0, cb[3] - 5)
    # the trunk sprouts from the top of the O counter and rises, curving, into the crown
    start = (oc.x + 0.4, counter.bounds[1] + 3.5)
    # a windswept, gnarled olive trunk leaning up out of the seed
    def at(t):
        x = start[0] + (hub[0] - start[0]) * t + 2.6 * math.sin(math.pi * t * 1.6)
        y = start[1] + (hub[1] - start[1]) * t
        return x, y
    ts = [i / 160 for i in range(161)]
    path = LineString([at(t) for t in ts])
    def hw(t):
        return 2.1 + 0.9 * math.sin(t * math.pi) - 0.6 * t + 0.5 * math.sin(t * math.pi * 3.4) + 2.4 * math.exp(-((1 - t) / 0.12) ** 2)
    L, R_ = [], []
    for i, t in enumerate(ts):
        x, y = at(t)
        x2, y2 = at(min(1, t + 0.01)) if t < 1 else at(t)
        x1, y1 = at(max(0, t - 0.01))
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1
        nx, ny = -dy / n, dx / n
        L.append((x + nx * hw(t), y + ny * hw(t)))
        R_.append((x - nx * hw(t), y - ny * hw(t)))
    trunk = Polygon(L + R_[::-1]).buffer(0.6).buffer(-0.6)
    window = unary_union([can, trunk, counter]).buffer(0.6).buffer(-0.6)
    targets = [(c.centroid.x, c.centroid.y) for c in clumps if c.centroid.y < hub[1] - 6]
    targets = [(hub[0] + (x - hub[0]) * 1.6, hub[1] + (y - hub[1]) * 1.45) for x, y in targets]
    branches = T.branching(hub, targets, twig=0.34, spread=36)
    split = path.parallel_offset(0.2, "left") if False else path
    split_l = LineString(list(path.coords)[8:-6])
    bridges = unary_union([T.tapered(l, 2.2, 0.9) if i % 3 == 0 else T.tapered(l, 1.0, 0.55)
                           for i, l in enumerate(branches)] + [split_l.buffer(0.4, cap_style=2)])
    crown = can.buffer(5.6, quad_segs=48)
    outer = T.stele(crown, bottom=114.0, slab_top=30.0)
    lab = Label("tree-seme", "Seme · the tree grows from the O", "olive_black", outer)
    cells = cells_of(window, bridges)
    finish(lab, outer, cells, [], window, rings_cut=box(-40, cb[3] + 4, 40, 200))
    lab.add("foil_gold", unary_union([window.buffer(1.0).difference(window.buffer(-0.5)),
                                      bridges.intersection(window.buffer(0.3))]))
    # the O ring, opened at the top where the tree sprouts
    lab.add("foil_gold", outer_o.difference(counter.buffer(-0.5)).difference(trunk.buffer(0.7)))
    for c, g, x, a in ls:
        lab.add("foil_gold", g)
    descriptor(lab, 0, base + 3.8)
    return lab


# 3 ---------------------------------------------------------------- Chioma
def chioma():
    can, clumps = T.canopy(scale=0.74, top=8.0, clumps=True, sy=1.28)
    cb = can.bounds
    ty0, ty1 = cb[3] - 6, 68.0
    tr, xc = T.trunk(ty0, ty1, w_mid=3.4, w_top=2.6, w_root=8.6, lean=1.8)
    window = unary_union([can, tr]).buffer(0.6).buffer(-0.6)
    hub = (xc(ty0 + 2), ty0 + 2)
    # OLIFE floats in the crown; letters are paper islands faced in copper
    cap, base = 9.0, (cb[1] + cb[3]) / 2 + 2.0
    outer_o, counter, ls, total, x0 = olife_mark(0.4, base, cap, gap=1.3, track=0.12)
    word = unary_union([outer_o] + [g.buffer(0.32) for _, g, _, _ in ls])
    islands = word.buffer(0.5)
    # branches: one to the foot of each letter, plus the outer crown branches
    feet = [((outer_o.bounds[0] + outer_o.bounds[2]) / 2, outer_o.bounds[3] - 0.4)]
    for c, g, x, a in ls:
        b = g.bounds
        feet.append(((b[0] + (1.3 if c != "I" else (b[2] - b[0]) / 2)), b[3] - 0.3))
    lines = []
    for f in feet:
        side = 1 if f[0] < hub[0] else -1
        lines.append(T.curve(hub, f, bend=0.08 * side))
    outer_targets = [(cb[0] + 3, cb[1] + 14), (cb[2] - 3, cb[1] + 14), (cb[0] + 9, base + 6), (cb[2] - 8, base + 6),
                     (cb[0] + 12, cb[1] - 1), (cb[2] - 11, cb[1] - 1), (0.5, cb[1] - 2)]
    up = T.branching(hub, outer_targets, twig=0.3, spread=34)
    # twigs above the word reaching for the crown edge
    tops = [((outer_o.bounds[0] + outer_o.bounds[2]) / 2, outer_o.bounds[1]), (ls[1][1].centroid.x, ls[1][1].bounds[1]),
            (ls[3][1].bounds[2] - 1.0, ls[3][1].bounds[1])]
    twigs = []
    for i, (tx, ty) in enumerate(tops):
        twigs.append(T.curve((tx, ty + 0.3), (tx + (-4, 1, 5)[i], cb[1] + 1.0), bend=0.12 * (-1, 1, -1)[i]))
    split = LineString([(xc(y) + 0.5 * math.sin((y - ty0) / 4), y)
                        for y in [ty0 + 6 + i * 0.5 for i in range(int((ty1 - ty0 - 7) / 0.5))]])
    bridges = unary_union([T.tapered(l, 2.0, 0.9) for l in lines] + [T.tapered(l, 1.8, 0.7) if i % 3 == 0 else T.tapered(l, 0.9, 0.5) for i, l in enumerate(up)]
                          + [T.tapered(l, 0.9, 0.5) for l in twigs] + [split.buffer(0.45, cap_style=2)]).difference(islands)
    stock_in = unary_union([bridges, islands.difference(counter)])
    cells = window.buffer(-0.15).difference(stock_in)
    cells = unary_union([c.buffer(-0.35).buffer(0.35) for c in parts(cells) if c.area > 2])
    crown = can.buffer(5.6, quad_segs=48)
    outer = T.stele(crown, bottom=98.0, slab_top=40.0)
    lab = Label("tree-chioma", "Chioma · the word in the crown", "olive_black", outer)
    finish(lab, outer, cells, [], window, rings_cut=box(-40, ty1 - 1, 40, 200))
    lab.add("foil_gold", unary_union([window.buffer(1.0).difference(window.buffer(-0.5)),
                                      bridges.intersection(window.buffer(0.3)),
                                      islands.difference(counter).exterior.buffer(0.18) if islands.geom_type == "Polygon" else
                                      unary_union([p.exterior.buffer(0.18) for p in parts(islands)])]).difference(counter.buffer(-0.01)))
    lab.add("foil_gold", outer_o.difference(counter.buffer(-0.5)))
    for c, g, x, a in ls:
        lab.add("foil_gold", g)
    lab.add("foil_gold", box(-15, ty1 + 3.0, 15, ty1 + 3.22))
    lab.add("ink", MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.55, 0, ty1 + 9.4, 0.30, "middle")[0])
    lab.add("ink", CORM_I.text(f"cold extracted · Sinai, Egypt · {B.VOLUME}", 2.1, 0, ty1 + 14.6, 0.03, "middle")[0])
    return lab


# 4 ---------------------------------------------------------------- Sinai
def chaikin(pts, n=4):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1])
        pts = out
    return pts


def ridge_pts(sx, sy, half):
    """Mount Sinai: the summit, a shoulder peak each side, falling to the label edges."""
    ctrl = [(-half, sy + 26), (-22, sy + 16), (-17, sy + 19), (-11, sy + 8), (-6.5, sy + 10.5), (sx - 2.2, sy + 0.6),
            (sx + 2.2, sy + 0.6), (8, sy + 9), (13, sy + 6.5), (19, sy + 15), (24, sy + 13), (half, sy + 24)]
    return chaikin(ctrl, 4)


def sinai():
    half = 29.3
    can, clumps = T.canopy(scale=0.5, top=8.0, clumps=True, sy=1.3)
    cb = can.bounds
    summit_y = cb[3] + 12.0
    ty0, ty1 = cb[3] - 5, summit_y - 0.5
    window, bridges, tr, xc, hub = glass_tree(can, clumps, ty0, ty1, w_mid=2.5, w_top=2.0, w_root=5.6, lean=1.2, twist=1.0)
    rpts = ridge_pts(xc(ty1), summit_y + 1.0, half)
    mountain = Polygon([(-half, 200)] + rpts + [(half, 200)]).intersection(box(-half, 0, half, 124.0))
    crown = unary_union([can.buffer(5.0, quad_segs=48), tr.buffer(4.0)])
    outer = soften(unary_union([crown, mountain]), convex=1.4, concave=3.2)
    lab = Label("tree-sinai", "Sinai · the tree on the summit", "olive_black", outer)
    cells = cells_of(window, bridges)
    finish(lab, outer, cells, [], window, rings_cut=box(-40, ty1 - 3, 40, 200))
    lab.add("foil_gold", unary_union([window.buffer(1.0).difference(window.buffer(-0.5)),
                                      bridges.intersection(window.buffer(0.3))]))
    # strata: the ridge echoed down the mountain, converging into the wordmark rule
    cap, base = 10.6, 101.0
    outer_o, counter, ls, total, x0 = olife_mark(0, base, cap)
    strata = []
    for k, off in enumerate((5.0, 11.5, 19.0)):
        pts = []
        for x, y in rpts:
            u = abs(x - xc(ty1)) / half
            pts.append((x, y + off * (0.7 + 0.3 * u)))
        ln = LineString(pts).simplify(0.05).intersection(outer.buffer(-2.4))
        strata.append(ln.buffer(0.08 + 0.03 * (2 - k)))
    # the trunk's roots run into the first stratum
    for dxr, ang in ((-1.8, -1), (1.8, 1)):
        p0 = (xc(ty1) + dxr * 0.6, ty1 + 1.6)
        strata.append(T.tapered(T.curve(p0, (p0[0] + ang * 6.5, p0[1] + 5.2), bend=0.2 * ang), 0.9, 0.2))
    lab.add("foil_gold", unary_union(strata).difference(box(-40, base - cap - 2.5, 40, 200)))
    lab.shape = lab.shape.difference(counter)
    lab.holes.append(counter)
    lab.add("foil_gold", outer_o.difference(counter.buffer(-0.5)))
    for c, g, x, a in ls:
        lab.add("foil_gold", g)
    descriptor(lab, 0, base + 3.6)
    return lab


DESIGNS = [(radici, 735), (seme, 725), (chioma, 745), (sinai, 725)]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    s = PM.PX_PER_MM * PM.SS
    jobs, meta = [], []
    for fn, top in DESIGNS:
        lab = fn()
        lab.theme = PA.theme(RP.IVORY)
        B.build_display(lab); B.build_print(lab)
        svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
        sp = os.path.join(tmp, lab.key + ".svg")
        open(sp, "w").write(svg)
        jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
        meta.append((lab, ((0 - vx) * s, (lab.shape.bounds[1] - vy) * s), top))
        b = lab.shape.bounds
        print(lab.title, round(b[2] - b[0], 1), "x", round(b[3] - b[1], 1), "mm,", len(lab.holes), "windows")
    PM.render(jobs, tmp)
    crops = []
    for (lab, anchor, ty), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=True))
        f = os.path.join(OUT, "on-bottle", f"olife-{lab.key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append((lab, comp.crop((380, 620, 790, 1400))))
    w, h = crops[0][1].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    sheet = Image.new("RGB", (w * len(crops) + 10 * (len(crops) + 1), h + 54), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, (lab, c) in enumerate(crops):
        x = 10 + i * (w + 10)
        d.text((x + 4, 12), f"{i + 1} · {lab.key.split('-')[1].upper()}", fill=(201, 175, 125), font=font)
        sheet.paste(c, (x, 44))
    sheet.save(os.path.join(OUT, "olife-tree-word-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
