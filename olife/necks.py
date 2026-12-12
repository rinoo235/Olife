#!/usr/bin/env python3
"""
OLIFE — five neck pieces, each in a different style, to pair with a front label.

  1 Anello      ring collar around the neck, window O at the front
  2 Sigillo     tamper seal strip: over the capsule, down the neck, onto the shoulder
  3 Cartellino  hang tag on a gold cord tied round the neck
  4 Goccia      die-cut oil-drop medallion on the shoulder
  5 Colletto    neck band with a V tongue running down the shoulder (stacked wordmark)

All shown in Cipria with the Vetrata front label, on the 1 L Marasca photo.
Flat artworks are drawn unwrapped (x = distance round the neck from the front centre,
y = distance down the glass from the capsule edge, in mm) and are the print files.
For the photo they are wrapped onto the measured neck and shoulder profile.

Writes to olife/necks/: display/, print/, on-bottle/ and a contact sheet.
Run:  python3 necks.py
"""
import math, os, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity
import build as B
import variants as V
import photo_mockups as PM
import palettes as PA
from build import Label, fmt, geom_d, ellipse, soften, BOD, CORM, CORM_I, MAN, MAN6

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "necks")
CIPRIA = next(p for p in PA.PALETTES if p["key"] == "cipria")

Y0 = 39.2           # capsule bottom edge, in bottle mm (photo y = PM.NECK_BOTTOM)
# measured from the photo: (bottle y mm, radius mm). Capsule above Y0.
PROFILE = [(0, 17.2), (39.1, 17.2), (39.2, 15.5), (53.9, 16.5), (60.5, 21.0), (69.4, 29.0),
           (80.5, 34.5), (91.6, 36.5), (102.8, 37.0), (200, 37.0)]
PY, PR = np.array([p[0] for p in PROFILE]), np.array([p[1] for p in PROFILE])


def R(y):
    return np.interp(y, PY, PR)


# surface distance down the glass (shoulder slope makes it longer than the projected height)
_ys = np.linspace(0, 200, 4001)
_dr = np.where(_ys > Y0 + 0.05, np.gradient(R(_ys), _ys), 0.0)      # the capsule step is not glass
_s = np.concatenate([[0], np.cumsum(np.sqrt(1 + _dr[1:] ** 2) * np.diff(_ys))])
def surf(y):                       # projected y -> surface y (both measured from 0)
    return np.interp(y, _ys, _s)


def proj_x(u, y):
    """Front-view x of a point u mm round the neck at projected height y."""
    r = R(y)
    return r * math.sin(u / r)


# ------------------------------------------------------------------ shared bits
def window_o(cx, cy, ry, rot=-14):
    return V.window_o(cx, cy, ry, rot)


def hline(x0, x1, y, w=0.2):
    return box(x0, y - w / 2, x1, y + w / 2)


def theme(lab):
    lab.theme = PA.theme(CIPRIA)
    return lab


# 1 ---------------------------------------------------------------- Anello
def anello():
    C = 2 * math.pi * 15.9 + 6.0                    # wraps once, 6 mm overlap at the back
    y0, y1 = Y0 + 2.2, Y0 + 10.2
    band = box(-C / 2, y0, C / 2, y1)
    outer, counter = window_o(0, (y0 + y1) / 2, 3.0)
    lab = Label("neck-anello", "Anello · ring collar", "olive_black", band.difference(counter))
    lab.holes = [counter]
    lab.add("foil_gold", outer.difference(counter))
    d, w = BOD.text("LIFE", 3.4, 2.9, (y0 + y1) / 2 + 1.7, track=0.08)
    lab.add("foil_gold", d)
    for yy in (y0 + 0.9, y1 - 0.9):
        lab.add("foil_gold", unary_union([hline(-C / 2 + 1, -4.6, yy, 0.16), hline(2.9 + w + 1.6, C / 2 - 1, yy, 0.16)]))
    left = "EXTRA VIRGIN OLIVE OIL"
    d, wl = MAN6.text(left, 1.25, -4.6 - 2.2, (y0 + y1) / 2 + 0.62, track=0.28, anchor="end")
    lab.add("ink", d)
    d, _ = MAN6.text("HARVEST · MMXXVI", 1.25, 2.9 + w + 2.4, (y0 + y1) / 2 + 0.62, track=0.28)
    lab.add("ink", d)
    return theme(lab), "wrap"


# 2 ---------------------------------------------------------------- Sigillo
def sigillo():
    w = 12.0
    top, bot = 2.0, 88.0                              # surface y: over the capsule edge down to the shoulder
    body = box(-w / 2, top, w / 2, bot - 8)
    point = Polygon([(-w / 2, bot - 8.01), (w / 2, bot - 8.01), (0, bot)])
    shape = soften(unary_union([body, point]), 0.8, 0.0)
    lab = Label("neck-sigillo", "Sigillo · seal strip", "olive_black", shape)
    # vertical OLIFE reading upward, on capsule + neck
    d, tw = BOD.text("OLIFE", 4.6, 1.75, 52, track=0.16, rot=-90)
    lab.add("foil_gold", d)
    lab.add("foil_gold", unary_union([hline(-w / 2 + 1.0, w / 2 - 1.0, 55.0, 0.18), hline(-w / 2 + 1.0, w / 2 - 1.0, 74.6, 0.18)]))
    d, _ = MAN6.text("Nº", 1.2, 0, 59.6, track=0.2, anchor="middle"); lab.add("ink", d)
    d, _ = CORM.text("0001", 2.4, 0, 64.4, track=0.04, anchor="middle"); lab.add("ink", d)
    d, _ = MAN6.text("MMXXVI", 1.05, 0, 68.4, track=0.3, anchor="middle"); lab.add("ink", d)
    d, _ = MAN6.text("LOT 01", 1.05, 0, 71.4, track=0.3, anchor="middle"); lab.add("ink", d)
    # tear line where the capsule meets the glass: blind-debossed dashes
    lab.add("deboss", unary_union([box(x, Y0 + 1.2, x + 0.7, Y0 + 1.5) for x in np.arange(-w / 2 + 0.5, w / 2 - 0.5, 1.2)]))
    leaf = Polygon([(0, 77.2)] + [(1.6 * math.sin(math.pi * t), 77.2 + 6.0 * t) for t in np.linspace(0, 1, 30)][1:] +
                   [(-1.6 * math.sin(math.pi * t), 77.2 + 6.0 * t) for t in np.linspace(1, 0, 30)][1:-1])
    lab.add("foil_gold", leaf)
    return theme(lab), "wrap"


# 3 ---------------------------------------------------------------- Cartellino (hang tag)
def cartellino_tag():
    w, h = 22.0, 36.0
    r = w / 2
    arch = unary_union([box(-r, r, r, h), Point(0, r).buffer(r, quad_segs=48)])
    shape = soften(arch, 0.8, 0)
    hole = Point(0, 4.2).buffer(1.25, quad_segs=24)
    lab = Label("neck-cartellino", "Cartellino · hang tag", "olive_black", shape.difference(hole))
    lab.holes = [hole]
    lab.add("foil_gold", Point(0, 4.2).buffer(1.9, quad_segs=24).difference(Point(0, 4.2).buffer(1.25, quad_segs=24)))
    lab.add("foil_gold", shape.buffer(-1.2).exterior.buffer(0.09))
    outer, counter = window_o(0, 13.6, 4.4)
    lab.add("foil_gold", outer.difference(counter))
    d, wl = BOD.text("LIFE", 2.9, 0, 22.4, track=0.14, anchor="middle"); lab.add("foil_gold", d)
    lab.add("foil_gold", hline(-3.2, 3.2, 24.6, 0.16))
    d, _ = MAN6.text("EXTRA VIRGIN", 1.05, 0, 27.4, track=0.26, anchor="middle"); lab.add("ink", d)
    d, _ = MAN6.text("OLIVE OIL", 1.05, 0, 29.4, track=0.26, anchor="middle"); lab.add("ink", d)
    d, _ = CORM_I.text("raccolto 2026 · lotto 01", 1.5, 0, 32.8, anchor="middle"); lab.add("ink", d)
    # back-side counter shows through: make it a printed O (tag is free hanging, no window needed)
    lab.add("ink", counter)
    return theme(lab)


# 4 ---------------------------------------------------------------- Goccia (oil drop on the shoulder)
def goccia():
    cy, rr, top = 82.0, 11.8, 57.5                      # surface coords
    pts = []
    for t in np.linspace(-math.pi / 2, 3 * math.pi / 2, 240):
        pts.append((rr * math.cos(t), cy + rr * math.sin(t)))
    circ = Polygon(pts)
    cone = Polygon([(0, top), (rr * 0.92, cy - rr * 0.38), (-rr * 0.92, cy - rr * 0.38)])
    drop = soften(unary_union([circ, cone]), 0.0, 3.0)
    drop = unary_union([drop, Point(0, top + 1.0).buffer(0.9)]).convex_hull.intersection(drop.buffer(0.8)).buffer(0)
    outer, counter = window_o(0, cy - 2.2, 5.2)
    lab = Label("neck-goccia", "Goccia · shoulder drop", "olive_black", drop.difference(counter))
    lab.holes = [counter]
    lab.add("foil_gold", drop.buffer(-1.0).exterior.buffer(0.1))
    lab.add("foil_gold", outer.difference(counter))
    d, _ = BOD.text("LIFE", 2.3, 0, cy + 6.6, track=0.2, anchor="middle"); lab.add("foil_gold", d)
    d, _ = MAN6.text("MMXXVI", 1.0, 0, cy + 9.0, track=0.34, anchor="middle"); lab.add("ink", d)
    return theme(lab), "wrap"


# 5 ---------------------------------------------------------------- Colletto (V collar)
def colletto():
    C = 2 * math.pi * 15.9 + 6.0
    y0, y1 = Y0 + 3.0, Y0 + 8.4
    band = box(-C / 2, y0, C / 2, y1)
    tip = 98.0
    side = [(9.0 * (1 - t) ** 1.25 + 0.0, y1 - 0.5 + (tip - y1 + 0.5) * t) for t in np.linspace(0, 1, 60)]
    tongue = Polygon(side + [(-x, y) for x, y in side[::-1]])
    shape = soften(unary_union([band, tongue]), 0.5, 2.0)
    lab = Label("neck-colletto", "Colletto · V collar", "olive_black", shape)
    lab.add("foil_gold", unary_union([hline(-C / 2 + 1, C / 2 - 1, y0 + 0.9, 0.16), hline(-C / 2 + 1, -9.5, y1 - 0.9, 0.16),
                                      hline(9.5, C / 2 - 1, y1 - 0.9, 0.16)]))
    lab.add("foil_gold", shape.intersection(box(-12, y1 + 0.2, 12, 200)).buffer(-1.0).exterior.buffer(0.09)
            .intersection(box(-12, y1 + 1.5, 12, 200)))
    yy = y1 + 7.0
    for ch in "OLIFE":
        cap = 4.0 if ch == "O" else 3.2
        d, _ = BOD.text(ch, cap, 0, yy + cap / 2, anchor="middle")
        lab.add("foil_gold", d)
        yy += cap + 2.6
    d, _ = MAN6.text("EVO", 1.0, 0, yy + 2.2, track=0.4, anchor="middle"); lab.add("ink", d)
    d, _ = MAN6.text("EXTRA VIRGIN OLIVE OIL  ·  PRIMA SPREMITURA A FREDDO  ·  MMXXVI", 1.1, 12.5, (y0 + y1) / 2 + 0.55, track=0.3)
    lab.add("ink", d)
    d, _ = MAN6.text("OLIFE  ·  MMXXVI  ·  LOT 01", 1.1, -12.5, (y0 + y1) / 2 + 0.55, track=0.3, anchor="end")
    lab.add("ink", d)
    return theme(lab), "wrap"


# ------------------------------------------------------------------ rendering
SRC = 24.0            # px per mm for flat renders
OUTS = PM.PX_PER_MM * PM.SS


def flat_render(lab, tmp, prefix="f_"):
    x0, y0, x1, y1 = lab.shape.bounds
    m = 1.0
    vb = (x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m)
    body = f"<defs>{B.grad_defs(prefix)}</defs>" + B.label_group(lab, prefix, detail=0.8)
    svg = B.svg_doc(" ".join(fmt(v) for v in vb), vb[2], vb[3], body)
    p = os.path.join(tmp, lab.key + "-flat.svg")
    open(p, "w").write(svg)
    return dict(svg=p, png=os.path.join(tmp, lab.key + "-flat.png"), w=vb[2] * SRC, h=vb[3] * SRC), vb


def wrap(png, vb):
    """Wrap a flat render (x = u round the neck, y = surface distance) onto the photo profile.
    Returns an RGBA image in front-view mm space at OUTS px/mm and its origin (x0, y0) in mm."""
    src = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32)
    sh, sw = src.shape[:2]
    ux0, uy0, uw, uh = vb
    # projected y range that covers the surface range
    py0 = float(np.interp(uy0, _s, _ys)) - 2
    py1 = float(np.interp(uy0 + uh, _s, _ys)) + 3
    rmax = float(R(np.linspace(py0, py1, 50)).max()) + 1
    W, H = int(2 * rmax * OUTS), int((py1 - py0) * OUTS)
    xs = (np.arange(W) + 0.5) / OUTS - rmax
    ys = (np.arange(H) + 0.5) / OUTS + py0
    X, Y = np.meshgrid(xs, ys)
    r = R(Y)
    inside = np.abs(X) < r * 0.997
    th = np.arcsin(np.clip(X / r, -1, 1))
    e = 0.07 * r
    Yv = Y + e * (1 - np.cos(th))
    u = r * th
    v = surf(Yv)
    sx = (u - ux0) * SRC - 0.5
    sy = (v - uy0) * SRC - 0.5
    x0f, y0f = np.floor(sx).astype(int), np.floor(sy).astype(int)
    fx, fy = (sx - x0f)[..., None], (sy - y0f)[..., None]
    def at(yy, xx):
        ok = (xx >= 0) & (xx < sw) & (yy >= 0) & (yy < sh)
        out = np.zeros(xx.shape + (4,), np.float32)
        out[ok] = src[yy[ok], xx[ok]]
        return out
    col = (at(y0f, x0f) * (1 - fx) * (1 - fy) + at(y0f, x0f + 1) * fx * (1 - fy) +
           at(y0f + 1, x0f) * (1 - fx) * fy + at(y0f + 1, x0f + 1) * fx * fy)
    col[~inside] = 0
    # roundness: light falls off towards the limbs; a soft highlight left of centre
    c = np.cos(th)
    shade = (0.50 + 0.50 * c ** 0.7) * (1 + 0.10 * np.exp(-((th + 0.45) / 0.22) ** 2))
    col[..., :3] *= shade[..., None]
    # premultiplied-ish edge fade so the limb doesn't look cut out
    col[..., 3] *= np.clip((np.pi / 2 - np.abs(th)) / 0.12, 0, 1)
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)), (-rmax, py0)


def tag_scene(tag, tmp):
    """Cord tied round the neck plus the hanging tag, drawn directly in front-view mm."""
    yc = Y0 + 7.5
    r = float(R(yc)) + 0.35
    e = 0.07 * r
    front = [(r * math.sin(t), yc + e * (math.cos(t) - 1)) for t in np.linspace(-math.pi / 2, math.pi / 2, 90)]
    cord = " ".join(f"{'M' if i == 0 else 'L'}{fmt(x)} {fmt(y)}" for i, (x, y) in enumerate(front))
    kx, ky = -3.6, yc + e * (math.cos(math.asin(-3.6 / r)) - 1)
    tag_top = (1.4, 70.0)            # where the tag's hole hangs (front-view mm)
    ang = -5.0
    hole = (tag_top[0], tag_top[1])
    # the tag sits so its hole (0, 4.2) lands on tag_top
    T = f"translate({fmt(hole[0])} {fmt(hole[1])}) rotate({ang}) translate(0 -4.2)"
    strands = (f"M{fmt(kx)} {fmt(ky)} C{fmt(kx - 1.2)} {fmt(ky + 8)} {fmt(hole[0] - 1.6)} {fmt(hole[1] - 9)} {fmt(hole[0] - 0.4)} {fmt(hole[1] - 0.6)}"
               f" M{fmt(kx)} {fmt(ky)} C{fmt(kx + 1.6)} {fmt(ky + 7)} {fmt(hole[0] + 1.8)} {fmt(hole[1] - 10)} {fmt(hole[0] + 0.5)} {fmt(hole[1] - 0.5)}"
               f" M{fmt(kx)} {fmt(ky)} c-1.2 1.6 -2.6 4.4 -2.2 7.6 M{fmt(kx)} {fmt(ky)} c0.6 1.8 0.4 4.6 -0.6 7.2")
    vb = (-20.0, Y0 - 1, 40.0, 75.0)
    body = (f"<defs>{B.grad_defs('t_')}{B.grad_defs('c_')}"
            f'<linearGradient id="cordg" x1="0" x2="1"><stop offset="0" stop-color="#6e4c3c"/><stop offset="0.45" stop-color="#e4bfaa"/>'
            f'<stop offset="0.7" stop-color="#b78b75"/><stop offset="1" stop-color="#5a3c30"/></linearGradient></defs>'
            f'<path d="{cord}" fill="none" stroke="url(#cordg)" stroke-width="0.75" stroke-linecap="round"/>'
            f'<path d="{cord}" fill="none" stroke="#fff3e6" stroke-opacity="0.35" stroke-width="0.25" stroke-dasharray="0.5 0.5"/>'
            f'<path d="{strands}" fill="none" stroke="#b98a76" stroke-width="0.55" stroke-linecap="round"/>'
            f'<circle cx="{fmt(kx)}" cy="{fmt(ky)}" r="0.95" fill="#c99d87"/>'
            f'<g transform="{T}"><g transform="translate(0.5 0.8)" opacity="0.35"><path fill="#000" d="{geom_d(tag.shape)}"/></g>'
            f'{B.label_group(tag, "t_", detail=0.8)}</g>')
    svg = B.svg_doc(" ".join(fmt(v) for v in vb), vb[2], vb[3], body)
    p = os.path.join(tmp, "tag-scene.svg")
    open(p, "w").write(svg)
    return dict(svg=p, png=os.path.join(tmp, "tag-scene.png"), w=vb[2] * OUTS, h=vb[3] * OUTS), vb


def place_front(photo, tmp):
    lab = V.vetrata()
    lab.theme = PA.theme(CIPRIA)
    svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
    p = os.path.join(tmp, "front.svg")
    open(p, "w").write(svg)
    job = dict(svg=p, png=os.path.join(tmp, "front.png"), w=vw * OUTS, h=vh * OUTS)
    PM.render([job], tmp)
    anchor = ((2.75 - vx) * OUTS, (lab.shape.bounds[1] - vy) * OUTS)
    return PM.place(photo, job["png"], anchor, (PM.axis_x(720), 720), face=True)


def anchor_for(x0, y0):
    return ((0 - x0) * OUTS, (Y0 - y0) * OUTS)


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    base = place_front(clean, tmp)
    designs = [anello(), sigillo(), ("TAG", None), goccia(), colletto()]
    tag = cartellino_tag()
    jobs, metas = [], []
    for item in designs:
        if item[0] == "TAG":
            B.build_display(tag); B.build_print(tag)
            job, vb = tag_scene(tag, tmp)
            jobs.append(job); metas.append(("cartellino", "scene", vb))
            continue
        lab, kind = item
        B.build_display(lab); B.build_print(lab)
        job, vb = flat_render(lab, tmp)
        jobs.append(job); metas.append((lab.key.split("-")[1], kind, vb))
    PM.render(jobs, tmp)
    outs = []
    for (key, kind, vb), j in zip(metas, jobs):
        if kind == "wrap":
            im, (ox, oy) = wrap(j["png"], vb)
            p = os.path.join(tmp, key + "-wrapped.png")
            im.save(p)
        else:
            p, (ox, oy) = j["png"], (vb[0], vb[1])
        # place() downsizes by SS, so hand it an SS-scale image
        comp = PM.place(base, p, anchor_for(ox, oy), (PM.axis_x(PM.NECK_BOTTOM), PM.NECK_BOTTOM), face=False)
        comp = PM.sheen(clean, comp)
        f = os.path.join(OUT, "on-bottle", f"olife-neck-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        outs.append((key, comp))
        print("wrote", f)
    names = {"anello": "1 · ANELLO", "sigillo": "2 · SIGILLO", "cartellino": "3 · CARTELLINO", "goccia": "4 · GOCCIA", "colletto": "5 · COLLETTO"}
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    # sheet: neck close-ups on top, full bottles below
    close = [c.crop((395, 220, 755, 700)).resize((360 * 1, 480 * 1)) for _, c in outs]
    full = [c.crop((380, 200, 790, 1500)).resize((360, int(1300 * 360 / 410))) for _, c in outs]
    w = 360
    hc, hf = close[0].height, full[0].height
    sheet = Image.new("RGB", (w * 5 + 60, 44 + hc + 10 + hf + 10), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, (key, _) in enumerate(outs):
        x = 10 + i * (w + 10)
        d.text((x + 4, 12), names[key], fill=(201, 175, 125), font=font)
        sheet.paste(close[i], (x, 44))
        sheet.paste(full[i], (x, 44 + hc + 10))
    sheet.save(os.path.join(OUT, "olife-necks-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
