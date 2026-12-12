#!/usr/bin/env python3
"""
OLIFE — Foglia, Vetrata and Sospesa in the ivory / olive / copper palette from the
reference render, three colourways each, with a round neck collar like the reference's
first bottle (EST. SINAI, EGYPT · leaf · EXTRA VIRGIN OLIVE OIL).

Writes to olife/sinai/: display/, print/, on-bottle/ and a contact sheet
(rows = designs, columns = colourways).
Run:  python3 sinai.py
CMYK builds are estimates for uncoated label stock: proof them on press before the run.
"""
import math, os, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely import affinity
import build as B
import variants as V
import photo_mockups as PM
import palettes as PA
import necks as N
from build import Label, MAN6

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sinai")

# copper foil, as in the reference
B.FOILS["foil_copper"] = ("Copper foil, satin", ["#6b3f26", "#a8674a", "#e2a988", "#b9785a", "#7a4a30", "#cf9474", "#8a5538"])
B.FLAT["foil_copper"] = "#b9785a"

PALS = [
    dict(key="avorio-rame", name="Avorio & rame", mood="Ivory paper, olive-green type and copper foil: the palette of your reference.",
         base_name="Ivory", base_hex="#ece5d4", base_cmyk="C5 M7 Y17 K0",
         ink_name="Olive green", ink="#3f4a2c", ink_cmyk="C65 M45 Y90 K40",
         foil_key="foil_copper", foil_name="Copper"),
    dict(key="oliva-rame", name="Oliva & rame", dark=True, mood="The reference's olive green as the paper, with ivory type and copper foil.",
         base_name="Olive green", base_hex="#55613f", base_cmyk="C60 M40 Y85 K30",
         ink_name="Ivory", ink="#ece5d4", ink_cmyk="C5 M7 Y17 K0",
         foil_key="foil_copper", foil_name="Copper"),
    dict(key="notte-rame", name="Notte & rame", dark=True, mood="Deep olive-black paper with ivory type and copper foil. The darkest and most dramatic.",
         base_name="Olive black", base_hex="#262b1e", base_cmyk="C70 M55 Y85 K70",
         ink_name="Ivory", ink="#ece5d4", ink_cmyk="C5 M7 Y17 K0",
         foil_key="foil_copper", foil_name="Copper"),
]

# Sospesa's own neck band carries the same line
V.TW_LEFT, V.TW_BRAND, V.TW_RIGHT = "EST. SINAI, EGYPT  ·  ", "OLIFE", "  ·  EXTRA VIRGIN  ·  1 LITRE"


def leaf_icon(cx, cy, L=4.0, W=1.6, ang=-35):
    pts = [(L * (t - 0.5), W / 2 * math.sin(math.pi * t) ** 0.85) for t in np.linspace(0, 1, 40)]
    pts += [(x, -y) for x, y in pts[::-1][1:-1]]
    leaf = Polygon(pts)
    vein = box(-L * 0.42, -0.05, L * 0.38, 0.05)
    return affinity.translate(affinity.rotate(leaf.difference(vein), ang, origin=(0, 0)), cx, cy)


def collar(p):
    """Round neck band, as on the reference's first bottle."""
    C = 2 * math.pi * 15.9 + 6.0
    y0, y1 = N.Y0 + 3.5, N.Y0 + 16.5
    yc = (y0 + y1) / 2
    lab = Label(f"collar-{p['key']}", f"Collar — {p['name']}", "olive_black", box(-C / 2, y0, C / 2, y1))
    lab.add("foil_gold", leaf_icon(0, yc))
    d, _ = MAN6.text("EST. SINAI, EGYPT", 1.8, -3.6, yc + 0.9, track=0.22, anchor="end"); lab.add("ink", d)
    d, w = MAN6.text("EXTRA VIRGIN OLIVE OIL", 1.8, 3.6, yc + 0.9, track=0.22); lab.add("ink", d)
    lab.add("foil_gold", leaf_icon(3.6 + w + 3.6, yc))
    d, _ = MAN6.text("OLIFE  ·  COLD EXTRACTED", 1.8, 3.6 + w + 7.2, yc + 0.9, track=0.22); lab.add("ink", d)
    lab.add("foil_gold", leaf_icon(-3.6 - MAN6.width("EST. SINAI, EGYPT", 1.8, 0.22) - 3.6, yc))
    for yy in (y0 + 0.8, y1 - 0.8):
        lab.add("foil_gold", N.hline(-C / 2 + 1, C / 2 - 1, yy, 0.14))
    lab.theme = PA.theme(p)
    return lab


DESIGNS = [("foglia", B.concept_foglia, "flat", dict(axis=0.0, top=705)),
           ("vetrata", V.vetrata, "flat", dict(axis=2.75, top=720)),
           ("sospesa", V.sospesa, "neck", {})]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    s = PM.PX_PER_MM * PM.SS
    jobs, meta = [], []
    collars = {}
    for p in PALS:
        c = collar(p)
        B.build_display(c); B.build_print(c)
        job, vb = N.flat_render(c, tmp, prefix=f"c{p['key'][:2]}_")
        jobs.append(job); collars[p["key"]] = (job, vb)
    for dkey, fn, kind, opt in DESIGNS:
        for p in PALS:
            lab = fn()
            lab.key = f"{dkey}-{p['key']}"
            lab.title = f"{lab.title} — {p['name']}"
            lab.theme = PA.theme(p)
            B.build_display(lab); B.build_print(lab)
            if kind == "flat":
                svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
                anchor = ((opt["axis"] - vx) * s, (lab.shape.bounds[1] - vy) * s)
                ty = opt["top"]
            else:
                svg, (vx, vy), (vw, vh), yb = PM.neck_svg(lab, "sospesa")
                anchor = ((0 - vx) * s, (yb - vy) * s)
                ty = PM.NECK_BOTTOM + V.NECK_H * PM.PX_PER_MM + 1
            sp = os.path.join(tmp, lab.key + ".svg")
            open(sp, "w").write(svg)
            jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
            meta.append((lab.key, p, anchor, ty, kind))
    PM.render(jobs, tmp)
    wrapped = {}
    for k, (job, vb) in collars.items():
        im, org = N.wrap(job["png"], vb)
        pth = os.path.join(tmp, f"collar-{k}-wrapped.png")
        im.save(pth)
        wrapped[k] = (pth, org)
    crops = []
    for (key, p, anchor, ty, kind), j in zip(meta, jobs[len(PALS):]):
        comp = PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=(kind == "flat"))
        if kind == "flat":
            pth, (ox, oy) = wrapped[p["key"]]
            comp = PM.place(comp, pth, N.anchor_for(ox, oy), (PM.axis_x(PM.NECK_BOTTOM), PM.NECK_BOTTOM), face=False)
        comp = PM.sheen(clean, comp)
        f = os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append(comp.crop((380, 250, 790, 1480)))
        print("wrote", f)
    w, h = crops[0].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    n = len(PALS)
    sheet = Image.new("RGB", (w * n + 10 * (n + 1), 44 + (h + 10) * len(DESIGNS)), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, p in enumerate(PALS):
        d.text((10 + i * (w + 10) + 4, 12), p["name"].upper(), fill=(201, 175, 125), font=font)
    for i, c in enumerate(crops):
        sheet.paste(c, (10 + (i % n) * (w + 10), 44 + (i // n) * (h + 10)))
    sheet.save(os.path.join(OUT, "olife-sinai-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
