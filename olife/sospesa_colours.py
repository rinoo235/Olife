#!/usr/bin/env python3
"""
OLIFE — Sospesa (the hanging neck label) in nine colourways: the six soft
palettes plus Perla, Burro and Notte.

Writes to olife/sospesa-colours/: display/, print/, on-bottle/ and a contact sheet.
Run:  python3 sospesa_colours.py
"""
import os, tempfile
import build as B
import variants as V
import photo_mockups as PM
import palettes as PA
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sospesa-colours")

EXTRA = [
    dict(key="perla", name="Perla", mood="Pearl grey with charcoal and pale gold. Cool, quiet, architectural.",
         base_name="Pearl", base_hex="#c9ccca", base_cmyk="C20 M12 Y14 K0",
         ink_name="Charcoal", ink="#34352f", ink_cmyk="C60 M50 Y60 K55",
         foil_key="foil_pale", foil_name="Pale gold"),
    dict(key="burro", name="Burro", mood="Soft butter with olive ink and antique gold. Sunny, the colour of the oil itself.",
         base_name="Butter", base_hex="#ece0b8", base_cmyk="C6 M9 Y32 K0",
         ink_name="Olive", ink="#4a4a2a", ink_cmyk="C55 M45 Y90 K40",
         foil_key="foil_gold", foil_name="Antique gold"),
    dict(key="notte", name="Notte", dark=True, mood="Olive-black with champagne. The dark one: it melts into the glass and only the foil shines.",
         base_name="Olive black", base_hex="#23261d", base_cmyk="C70 M55 Y80 K70",
         ink_name="Champagne", ink="#d9c9a5", ink_cmyk="C14 M18 Y36 K0",
         foil_key="foil_champ", foil_name="Champagne"),
]
ALL = PA.PALETTES + EXTRA


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    jobs, meta = [], []
    for p in ALL:
        lab = V.sospesa()
        lab.key = f"sospesa-{p['key']}"
        lab.title = f"{lab.title} — {p['name']}"
        lab.theme = PA.theme(p)
        B.build_display(lab)
        B.build_print(lab)
        svg, (vx, vy), (vw, vh), yb = PM.neck_svg(lab, "sospesa")
        s = PM.PX_PER_MM * PM.SS
        sp = os.path.join(tmp, lab.key + ".svg")
        open(sp, "w").write(svg)
        jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
        meta.append((p, ((0 - vx) * s, (yb - vy) * s)))
    PM.render(jobs, tmp)
    ty = PM.NECK_BOTTOM + V.NECK_H * PM.PX_PER_MM + 1
    crops = []
    for (p, anchor), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=False))
        f = os.path.join(OUT, "on-bottle", f"olife-sospesa-{p['key']}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append((p, comp.crop((380, 330, 790, 1330))))
        print("wrote", f)
    w, h = crops[0][1].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    sheet = Image.new("RGB", (w * 3 + 40, (h + 44) * 3 + 10), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, (p, c) in enumerate(crops):
        x, y = 10 + (i % 3) * (w + 10), 10 + (i // 3) * (h + 44)
        sheet.paste(c, (x, y))
        d.text((x + 4, y + h + 8), p["name"].upper(), fill=(201, 175, 125), font=font)
    sheet.save(os.path.join(OUT, "olife-sospesa-colours-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
