#!/usr/bin/env python3
"""
OLIFE — the three olive-tree labels (Vetrata, Foglie, nell'O) in four new colourways.

Writes to olife/trees-colours/: display/, print/, on-bottle/ and a contact sheet
(rows = designs, columns = colourways).
Run:  python3 trees_colours.py
CMYK builds are estimates for uncoated label stock: proof them on press before the run.
"""
import os, tempfile
import build as B
import photo_mockups as PM
import palettes as PA
import trees as T
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "trees-colours")

NEW = [
    dict(key="pistacchio", name="Pistacchio", mood="Soft pistachio with deep olive and antique gold. Fresh, green, the young oil.",
         base_name="Pistachio", base_hex="#d2d8b0", base_cmyk="C18 M6 Y36 K0",
         ink_name="Deep olive", ink="#3a4126", ink_cmyk="C62 M42 Y92 K48",
         foil_key="foil_gold", foil_name="Antique gold"),
    dict(key="sabbia", name="Sabbia", mood="Warm sand with espresso ink and dark bronze. Earthy and grounded, like grove soil in the sun.",
         base_name="Sand", base_hex="#e0d2b8", base_cmyk="C10 M15 Y30 K0",
         ink_name="Espresso", ink="#3d2f26", ink_cmyk="C50 M65 Y72 K60",
         foil_key="foil_bronze", foil_name="Dark bronze"),
    dict(key="nebbia", name="Nebbia", mood="Morning-mist blue-grey with slate ink and champagne. Cool, calm and unexpected.",
         base_name="Mist", base_hex="#bac8d3", base_cmyk="C28 M12 Y8 K0",
         ink_name="Slate", ink="#2f3a44", ink_cmyk="C78 M58 Y42 K40",
         foil_key="foil_champ", foil_name="Champagne"),
    dict(key="lavanda", name="Lavanda", mood="Faded lavender with aubergine ink and pale gold. Soft and perfumed, the most unusual of the four.",
         base_name="Faded lavender", base_hex="#d0c4dc", base_cmyk="C18 M24 Y4 K0",
         ink_name="Aubergine", ink="#3e3040", ink_cmyk="C65 M75 Y48 K48",
         foil_key="foil_pale", foil_name="Pale gold"),
]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    jobs, meta = [], []
    for fn, top in T.DESIGNS:
        for p in NEW:
            lab = fn()
            dkey = lab.key
            lab.key = f"{dkey}-{p['key']}"
            lab.title = f"{lab.title} — {p['name']}"
            lab.theme = PA.theme(p)
            B.build_display(lab)
            B.build_print(lab)
            svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
            s = PM.PX_PER_MM * PM.SS
            sp = os.path.join(tmp, lab.key + ".svg")
            open(sp, "w").write(svg)
            jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
            meta.append((lab.key, p, ((0 - vx) * s, (lab.shape.bounds[1] - vy) * s), top))
    PM.render(jobs, tmp)
    crops = []
    for (key, p, anchor, ty), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=True))
        f = os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append((p, comp.crop((380, 640, 790, 1440))))
        print("wrote", f)
    w, h = crops[0][1].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    n = len(NEW)
    sheet = Image.new("RGB", (w * n + 10 * (n + 1), 44 + (h + 10) * len(T.DESIGNS)), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, p in enumerate(NEW):
        d.text((10 + i * (w + 10) + 4, 12), p["name"].upper(), fill=(201, 175, 125), font=font)
    for i, (p, c) in enumerate(crops):
        sheet.paste(c, (10 + (i % n) * (w + 10), 44 + (i // n) * (h + 10)))
    sheet.save(os.path.join(OUT, "olife-trees-colours-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
