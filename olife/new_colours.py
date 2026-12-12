#!/usr/bin/env python3
"""
OLIFE — Foglia, Vetrata and Sospesa in five new colourways, none of them used in
earlier rounds: Albicocca, Oliva, Rosa antico, Petrolio, Grafite.

Writes to olife/new-colours/: display/, print/, on-bottle/ and a contact sheet
(rows = designs, columns = colourways).
Run:  python3 new_colours.py
CMYK builds are estimates for uncoated label stock: proof them on press before the run.
"""
import os, tempfile
import build as B
import variants as V
import photo_mockups as PM
import palettes as PA
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "new-colours")

NEW = [
    dict(key="albicocca", name="Albicocca", mood="Soft apricot with rust-brown ink and dark bronze. Warm and sunny, like late-afternoon light in the grove.",
         base_name="Apricot", base_hex="#ecc9a8", base_cmyk="C5 M24 Y36 K0",
         ink_name="Rust brown", ink="#5a3524", ink_cmyk="C40 M75 Y85 K50",
         foil_key="foil_bronze", foil_name="Dark bronze"),
    dict(key="oliva", name="Oliva", mood="Pale olive khaki with deep forest ink and antique gold. The colour of the fruit itself: natural and honest.",
         base_name="Olive khaki", base_hex="#b4b083", base_cmyk="C32 M22 Y55 K4",
         ink_name="Deep forest", ink="#2a3120", ink_cmyk="C70 M50 Y85 K60",
         foil_key="foil_gold", foil_name="Antique gold"),
    dict(key="rosa-antico", name="Rosa antico", mood="Dusty antique rose with plum-brown ink and dark bronze. Deeper and more vintage than Cipria.",
         base_name="Antique rose", base_hex="#c9a19c", base_cmyk="C18 M40 Y32 K3",
         ink_name="Plum brown", ink="#3f2a2c", ink_cmyk="C55 M75 Y60 K60",
         foil_key="foil_bronze", foil_name="Dark bronze"),
    dict(key="petrolio", name="Petrolio", dark=True, mood="Deep petrol teal with cream type and champagne foil. Rich and jewel-toned; it glows against the green glass.",
         base_name="Petrol teal", base_hex="#2f5254", base_cmyk="C85 M50 Y55 K35",
         ink_name="Cream", ink="#efe7d6", ink_cmyk="C4 M7 Y15 K0",
         foil_key="foil_champ", foil_name="Champagne"),
    dict(key="grafite", name="Grafite", dark=True, mood="Soft graphite with pearl type and pale gold. Modern and minimal, the most architectural.",
         base_name="Graphite", base_hex="#55575a", base_cmyk="C60 M50 Y45 K35",
         ink_name="Pearl", ink="#e6e3dc", ink_cmyk="C8 M7 Y11 K0",
         foil_key="foil_pale", foil_name="Pale gold"),
]

DESIGNS = [("foglia", B.concept_foglia, "flat", dict(axis=0.0, top=705)),
           ("vetrata", V.vetrata, "flat", dict(axis=2.75, top=720)),
           ("sospesa", V.sospesa, "neck", {})]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    jobs, meta = [], []
    s = PM.PX_PER_MM * PM.SS
    for dkey, fn, kind, opt in DESIGNS:
        for p in NEW:
            lab = fn()
            lab.key = f"{dkey}-{p['key']}"
            lab.title = f"{lab.title} — {p['name']}"
            lab.theme = PA.theme(p)
            B.build_display(lab)
            B.build_print(lab)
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
            meta.append((lab.key, anchor, ty, kind))
    PM.render(jobs, tmp)
    crops = []
    for (key, anchor, ty, kind), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=(kind == "flat")))
        f = os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append(comp.crop((380, 380, 790, 1440)))
        print("wrote", f)
    w, h = crops[0].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    n = len(NEW)
    sheet = Image.new("RGB", (w * n + 10 * (n + 1), 44 + (h + 10) * len(DESIGNS)), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, p in enumerate(NEW):
        d.text((10 + i * (w + 10) + 4, 12), p["name"].upper(), fill=(201, 175, 125), font=font)
    for i, c in enumerate(crops):
        sheet.paste(c, (10 + (i % n) * (w + 10), 44 + (i // n) * (h + 10)))
    sheet.save(os.path.join(OUT, "olife-new-colours-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
