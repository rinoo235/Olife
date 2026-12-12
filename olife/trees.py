#!/usr/bin/env python3
"""
OLIFE — the olive tree, in the Vetrata language (Cipria palette).

Three ways to put the tree on the current sticker while keeping see-through windows:
  albero-vetrata  the tree is the window: canopy and trunk cut out, divided by branch bridges
  albero-foglie   the canopy is a constellation of small leaf-shaped windows, trunk in foil
  albero-o        a solid tree stands inside the O window of OLIFE; oil all around it

Run:  python3 trees.py     (writes olife/trees/)
"""
import math, os, random, tempfile
import build as B
import photo_mockups as PM
import palettes as PAL
from build import (Label, geom_d, ellipse, soften, CORM, CORM_I, MAN6,
                   Polygon, Point, LineString, box, unary_union, affinity)
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "trees")
CIPRIA = next(p for p in PAL.PALETTES if p["key"] == "cipria")


# ------------------------------------------------------------------ tree parts
CLUMPS = [(-24, 30, 11), (-12, 24, 13), (2, 20, 14), (16, 24, 12), (27, 32, 9), (-20, 40, 10),
          (-4, 36, 14), (12, 38, 12), (24, 42, 8), (-29, 40, 7)]


def canopy(scale=0.66, top=8.0, cx=0.0, clumps=False, sy=1.3):
    """A wide, low, clumpy olive crown. With clumps=True also returns each clump (same transform)."""
    raw = [Point(x, y).buffer(r, quad_segs=48) for x, y, r in CLUMPS]
    g = unary_union(raw).buffer(2.5).buffer(-2.5)
    g = affinity.scale(g, scale, scale * sy, origin=(0, 0))
    b = g.bounds
    dx, dy = cx - (b[0] + b[2]) / 2, top - b[1]
    g = affinity.translate(g, dx, dy)
    if clumps:
        return g, [affinity.translate(affinity.scale(c, scale, scale * sy, origin=(0, 0)), dx, dy) for c in raw]
    return g


def trunk(y0, y1, w_mid=2.6, w_top=4.4, w_root=9.0, twist=1.5, lean=2.4):
    """Short, gnarled, leaning olive trunk with a flared crown junction and roots."""
    def xc(y):
        u = (y - y0) / (y1 - y0)
        return twist * math.sin(u * math.pi * 1.6) + lean * (0.5 - u)
    def hw(y):
        u = (y - y0) / (y1 - y0)
        knot = 0.5 * math.sin(u * math.pi * 3.2)
        return w_mid + knot + w_top * math.exp(-(u / 0.22) ** 2) + (w_root - w_mid) * max(0, (u - 0.62) / 0.38) ** 2
    ys = [y0 + (y1 - y0) * i / 200 for i in range(201)]
    r = [(xc(y) + hw(y), y) for y in ys]
    l = [(xc(y) - hw(y), y) for y in ys]
    # roots: a soft arched base
    base = [(xc(y1) + hw(y1) * math.cos(a), y1 + 1.6 * math.sin(a)) for a in [math.pi * i / 20 for i in range(21)]]
    return Polygon(r + base + l[::-1]).buffer(0), xc


def curve(p0, p1, bend=0.25, n=60):
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = -(y1 - y0), (x1 - x0)
    cx, cy = mx + nx * bend, my + ny * bend
    return LineString([((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                        (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1) for t in [i / n for i in range(n + 1)]])


def branching(hub, targets, twig=0.42, spread=34):
    """Main branches from the hub to each target, each with two sub-twigs."""
    out = []
    for t in targets:
        side = 1 if t[0] < hub[0] else -1
        b = curve(hub, t, bend=0.10 * side)
        out.append(b)
        L = b.length
        for frac, rot in ((0.55, spread), (0.72, -spread)):
            p = b.interpolate(frac * L)
            q = b.interpolate(min(L, frac * L + 0.5))
            ang = math.atan2(q.y - p.y, q.x - p.x) + math.radians(rot)
            ln = L * twig * (1 - frac * 0.4)
            out.append(curve((p.x, p.y), (p.x + ln * math.cos(ang), p.y + ln * math.sin(ang)), bend=0.15 * side))
    return out


def tapered(line, w0, w1):
    pts = list(line.coords)
    n = len(pts) - 1
    parts = []
    for i in range(n):
        w = w0 + (w1 - w0) * i / n
        parts.append(LineString(pts[i:i + 2]).buffer(w / 2, cap_style=1, quad_segs=8))
    return unary_union(parts)


def leaf_window(x, y, ang, L=6.6, W=2.3):
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((L * (t - 0.5), W / 2 * math.sin(math.pi * t) ** 0.9))
    pts += [(px, -py) for px, py in reversed(pts[1:-1])]
    g = Polygon(pts)
    g = affinity.rotate(g, ang, origin=(0, 0))
    return affinity.translate(g, x, y)


def window_o(cx, cy, ry, rot=-12):
    return ellipse(cx, cy, ry * 0.82, ry), ellipse(cx, cy, ry * 0.45, ry * 0.915, rot=rot)


def wordmark(lab, base_y, cx=0.0, cap=10.6):
    """OLIFE with a window O, descriptor and volume, as on the current sticker."""
    ring_ry = cap * 0.56
    life_w = CORM.width("LIFE", cap, 0.10)
    gap = 1.6
    total = ring_ry * 0.82 * 2 + gap + life_w
    x0 = cx - total / 2
    outer, counter = window_o(x0 + ring_ry * 0.82, base_y - cap / 2, ring_ry)
    lab.add("foil_gold", outer.difference(counter.buffer(-0.5)))
    lab.add("foil_gold", CORM.text("LIFE", cap, x0 + ring_ry * 1.64 + gap, base_y, 0.10)[0])
    lab.add("foil_gold", box(cx - 4, base_y + 3.6, cx + 4, base_y + 3.82))
    lab.add("ink", MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.55, cx, base_y + 8.6, 0.30, "middle")[0])
    lab.add("ink", CORM_I.text(f"cold extracted · {B.VOLUME}", 2.1, cx, base_y + 13.6, 0.03, "middle")[0])
    return counter


def stele(crown, bottom=150.0, half=28.3, slab_top=40.0):
    outer = unary_union([crown, box(-half, slab_top, half, bottom)])
    return soften(outer, convex=1.6, concave=5.0)


def lead(window, bridges_lines, w=0.28):
    edge = window.buffer(1.0).difference(window.buffer(-0.5))
    came = unary_union([l.buffer(w / 2, cap_style=2) for l in bridges_lines]).intersection(window)
    return unary_union([edge, came])


# ================================================================== A · stained-glass tree
def albero_vetrata():
    can, clumps = canopy(clumps=True)
    cb = can.bounds
    ty0, ty1 = cb[3] - 6, 70.0
    tr, xc = trunk(ty0, ty1, w_mid=3.3, w_top=2.6, w_root=9.0)
    window = unary_union([can, tr]).buffer(0.6).buffer(-0.6)
    hub = (xc(ty0 + 2), ty0 + 2)
    cents = [c.centroid for c in clumps]
    targets = [(p.x, p.y) for p in cents if p.y < hub[1] - 6]
    targets = [(hub[0] + (x - hub[0]) * 1.6, hub[1] + (y - hub[1]) * 1.45) for x, y in targets]
    branches = branching(hub, targets, twig=0.34, spread=36)
    arcs = []
    split = LineString([(xc(y) + 0.5 * math.sin((y - ty0) / 4), y) for y in [ty0 + 6 + i * 0.5 for i in range(int((ty1 - ty0 - 7) / 0.5))]])
    lines = branches + arcs + [split]
    bridges = unary_union([tapered(l, 2.2, 0.9) if i % 3 == 0 else tapered(l, 1.0, 0.55)
                           for i, l in enumerate(branches)] + [split.buffer(0.45, cap_style=2)]).intersection(window.buffer(0.5))
    cells = window.buffer(-0.15).difference(bridges)
    cells = unary_union([c.buffer(-0.35).buffer(0.35) for c in getattr(cells, "geoms", [cells]) if c.area > 3])
    outer = stele(can.buffer(5.6, quad_segs=48), bottom=128.0, slab_top=34.0)
    lab = Label("albero-vetrata", "Albero · Vetrata", "olive_black", outer)
    counter = wordmark(lab, 106.0)
    lab.shape = outer.difference(cells).difference(counter)
    lab.holes = list(getattr(cells, "geoms", [cells])) + [counter]
    lab.add("foil_gold", unary_union([window.buffer(1.0).difference(window.buffer(-0.5)), bridges.intersection(window.buffer(0.3))]))
    lab.add("foil_gold", box(-15, ty1 + 3.0, 15, ty1 + 3.22))
    rings = unary_union([window.buffer(r).exterior.buffer(0.07) for r in (2.6, 3.7)]).intersection(outer.buffer(-1.6))
    lab.add("deboss", rings.difference(box(-40, ty1 + 2, 40, 160)))
    return lab


# ================================================================== B · leaf constellation
def albero_foglie():
    can, clumps = canopy(clumps=True)
    cb = can.bounds
    ty0, ty1 = cb[3] - 7, 70.0
    tr, xc = trunk(ty0, ty1, w_mid=2.6, w_top=0.9, w_root=7.8)
    hub = (xc(ty0 + 2), ty0 + 2)
    targets = [(c.centroid.x, c.centroid.y) for c in clumps if c.centroid.y < hub[1] - 5]
    branches = [b.intersection(can.buffer(-2.5)) for b in branching(hub, targets, twig=0.36)]
    rng = random.Random(11)
    zone = can.buffer(-1.8)
    leaves = []
    y = cb[1] + 3
    row = 0
    while y < cb[3] - 4:
        x = cb[0] + (3.3 if row % 2 else 0)
        while x < cb[2]:
            px, py = x + rng.uniform(-1.1, 1.1), y + rng.uniform(-1.0, 1.0)
            if zone.contains(Point(px, py)):
                a = math.degrees(math.atan2(py - hub[1], px - hub[0])) + rng.uniform(-28, 28)
                lw = leaf_window(px, py, a, L=rng.uniform(4.8, 6.0), W=rng.uniform(1.8, 2.2))
                if all(lw.distance(o) > 1.15 for o in leaves) and lw.distance(tr) > 1.2:
                    leaves.append(lw)
            x += 5.6
        y += 4.6
        row += 1
    leaves_g = unary_union(leaves)
    outer = stele(can.buffer(5.6, quad_segs=48), bottom=128.0, slab_top=34.0)
    lab = Label("albero-foglie", "Albero · Foglie", "olive_black", outer)
    counter = wordmark(lab, 106.0)
    lab.shape = outer.difference(leaves_g).difference(counter)
    lab.holes = leaves + [counter]
    lab.add("foil_gold", unary_union([tr] + [tapered(b, 1.0, 0.3) if b.geom_type == "LineString" else b.buffer(0.3).difference(leaves_g.buffer(0.6)) for b in branches]))
    lab.add("foil_gold", leaves_g.buffer(0.32).difference(leaves_g.buffer(-0.45)))
    lab.add("foil_gold", box(-15, ty1 + 3.0, 15, ty1 + 3.22))
    lab.add("deboss", can.exterior.buffer(0.07).difference(leaves_g.buffer(1.0)))
    return lab


# ================================================================== C · the tree inside the O
def albero_o():
    oc = (0.0, 50.0)
    O_out = ellipse(*oc, 24.6, 30.0)
    O_in = ellipse(*oc, 15.4, 27.4, rot=-9)
    can = canopy(scale=0.36, top=40.0, cx=0.3)
    cb = can.bounds
    tr, xc = trunk(cb[3] - 3, 80.5, w_mid=2.2, w_top=1.4, w_root=6.6, twist=0.9, lean=1.4)
    tree = unary_union([can, tr]).buffer(0.5).buffer(-0.5)
    # a few see-through leaves inside the canopy
    rng = random.Random(4)
    hub = (xc(cb[3] - 1), cb[3] - 1)
    leaves = []
    for (px, py) in [(-8, 47), (-2.5, 45), (3.5, 45.5), (8.5, 48), (-5.5, 51.5), (0.5, 50.5), (6, 52), (-10.2, 52.5), (-2.5, 56), (4, 56.5)]:
        a = math.degrees(math.atan2(py - hub[1], px - hub[0])) + rng.uniform(-20, 20)
        lw = leaf_window(px + 0.3, py, a, L=3.9, W=1.5)
        if can.buffer(-1.0).contains(lw):
            leaves.append(lw)
    leaves_g = unary_union(leaves)
    window = O_in.difference(tree)
    crown = O_out.buffer(5.2, quad_segs=48)
    outer = stele(crown, bottom=134.0, half=27.0, slab_top=52.0)
    shape = outer.difference(window).difference(leaves_g)
    lab = Label("albero-o", "Albero · nell'O", "olive_black", shape)
    lab.holes = [window] + leaves
    lab.add("foil_gold", O_out.difference(O_in.buffer(-0.5)))
    lab.add("foil_gold", tree.buffer(0.5).difference(tree.buffer(-0.35)).intersection(O_in.buffer(0.2)))
    lab.add("foil_gold", leaves_g.buffer(0.25).difference(leaves_g.buffer(-0.4)))
    cap = 9.6
    lab.add("foil_gold", CORM.text("LIFE", cap, 0, 98.0, 0.17, "middle")[0])
    lab.add("foil_gold", box(-4, 101.8, 4, 102.02))
    lab.add("ink", MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.55, 0, 107.6, 0.30, "middle")[0])
    lab.add("ink", CORM_I.text(f"cold extracted · {B.VOLUME}", 2.1, 0, 112.8, 0.03, "middle")[0])
    rings = unary_union([O_out.buffer(r).exterior.buffer(0.07) for r in (2.4, 3.4)]).intersection(outer.buffer(-1.6))
    lab.add("deboss", rings.difference(box(-40, 82, 40, 160)))
    return lab


DESIGNS = [(albero_vetrata, 780), (albero_foglie, 780), (albero_o, 790)]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    jobs, meta, labs = [], [], []
    for fn, top in DESIGNS:
        lab = fn()
        lab.theme = PAL.theme(CIPRIA)
        B.build_display(lab)
        B.build_print(lab)
        svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
        s = PM.PX_PER_MM * PM.SS
        sp = os.path.join(tmp, lab.key + ".svg")
        open(sp, "w").write(svg)
        jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
        meta.append((lab.key, ((0 - vx) * s, (lab.shape.bounds[1] - vy) * s), top))
        b = lab.shape.bounds
        print(lab.title, round(b[2] - b[0], 1), "x", round(b[3] - b[1], 1), "mm,", len(lab.holes), "windows")
    PM.render(jobs, tmp)
    outs = []
    for (key, anchor, ty), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=True))
        p = os.path.join(OUT, "on-bottle", f"olife-{key}-cipria-on-marasca.jpg")
        comp.save(p, quality=90)
        outs.append(p)
    crops = [Image.open(p).crop((380, 560, 790, 1500)) for p in outs]
    w, h = crops[0].size
    sheet = Image.new("RGB", (w * 3 + 40, h + 20), (14, 15, 11))
    for i, c in enumerate(crops):
        sheet.paste(c, (10 + i * (w + 10), 10))
    sheet.save(os.path.join(OUT, "olife-trees-cipria-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
