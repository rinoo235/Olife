#!/usr/bin/env python3
"""
OLIFE — Vetrata (with its round Sinai collar) in six light papers, off-white to beige.
Only the paper changes: charcoal type and matte copper foil stay the same.

Writes to olife/light-colours/: display/, print/, on-bottle/ and a contact sheet.
Run:  python3 light_colours.py
CMYK builds are estimates for uncoated label stock: proof them on press before the run.
"""
import os, tempfile
from PIL import Image, ImageDraw, ImageFont
import build as B
import variants as V
import photo_mockups as PM
import palettes as PA
import necks as N
import sinai as S
import reference_palette as RP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "light-colours")

INK = dict(ink_name="Charcoal", ink="#34342f", ink_cmyk="C60 M55 Y60 K55",
           foil_key="foil_copper_matte", foil_name="Matte copper")
PAPERS = [
    dict(key="latte", name="Latte", base_name="Milk white", base_hex="#f7f5ef", base_cmyk="C1 M1 Y5 K0",
         mood="The palest: a soft milk white, barely warm."),
    dict(key="avorio", name="Avorio", base_name="Warm ivory", base_hex="#efe7d4", base_cmyk="C4 M7 Y17 K0",
         mood="Your reference ivory."),
    dict(key="crema", name="Crema", base_name="Cream", base_hex="#f2e0b8", base_cmyk="C4 M11 Y32 K0",
         mood="Richer and more yellow: buttery cream."),
    dict(key="lino", name="Lino", base_name="Linen", base_hex="#dcd7cb", base_cmyk="C14 M12 Y18 K0",
         mood="A cooler, greyer beige, like natural linen."),
    dict(key="sabbia", name="Sabbia", base_name="Light sand", base_hex="#e5cda7", base_cmyk="C9 M20 Y36 K0",
         mood="Sun-warmed sand: the warmest of the light ones."),
    dict(key="biscotto", name="Biscotto", base_name="Warm beige", base_hex="#d4b893", base_cmyk="C17 M28 Y44 K1",
         mood="The deepest beige, still soft; the copper reads most clearly on it."),
]
BETWEEN = [PAPERS[0],
           dict(key="gesso", name="Gesso", base_name="Chalk", base_hex="#f0eee6", base_cmyk="C4 M4 Y8 K0",
                mood="Chalk white: a breath of grey in the milk white."),
           dict(key="seta", name="Seta", base_name="Silk", base_hex="#eae6dd", base_cmyk="C7 M6 Y11 K0",
                mood="Raw silk: exactly halfway between Latte and Lino."),
           dict(key="nuvola", name="Nuvola", base_name="Cloud", base_hex="#e3dfd4", base_cmyk="C11 M9 Y15 K0",
                mood="Soft cloud grey-beige, one step lighter than Lino."),
           PAPERS[3]]
for p in PAPERS + BETWEEN[1:-1]:
    p.update(INK)


def main(papers=None, sheet_name="olife-vetrata-light-colours-on-marasca.jpg"):
    PAPERS_ = papers or PAPERS
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    s = PM.PX_PER_MM * PM.SS
    jobs, collars, meta = [], [], []
    for p in PAPERS_:
        c = S.collar(p)
        B.build_display(c); B.build_print(c)
        job, vb = N.flat_render(c, tmp, prefix=f"c{p['key'][:3]}_")
        jobs.append(job); collars.append(vb)
    for p in PAPERS_:
        lab = V.vetrata()
        lab.key = f"vetrata-{p['key']}"
        lab.title = f"{lab.title} — {p['name']}"
        lab.theme = PA.theme(p)
        B.build_display(lab); B.build_print(lab)
        svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
        sp = os.path.join(tmp, lab.key + ".svg")
        open(sp, "w").write(svg)
        jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
        meta.append((lab.key, ((2.75 - vx) * s, (lab.shape.bounds[1] - vy) * s)))
    PM.render(jobs, tmp)
    n = len(PAPERS_)
    crops = []
    for i, (p, (key, anchor)) in enumerate(zip(PAPERS_, meta)):
        comp = PM.place(clean, jobs[n + i]["png"], anchor, (PM.axis_x(720), 720), face=True)
        im, (ox, oy) = N.wrap(jobs[i]["png"], collars[i])
        pth = os.path.join(tmp, f"collar-{p['key']}-w.png")
        im.save(pth)
        comp = PM.place(comp, pth, N.anchor_for(ox, oy), (PM.axis_x(PM.NECK_BOTTOM), PM.NECK_BOTTOM), face=False)
        comp = PM.sheen(clean, comp)
        f = os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append((p, comp.crop((380, 250, 790, 1400))))
    w, h = crops[0][1].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    sheet = Image.new("RGB", (w * n + 10 * (n + 1), h + 54 + 110), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    small = ImageFont.truetype("DejaVuSans.ttf", 16)
    for i, (p, c) in enumerate(crops):
        x = 10 + i * (w + 10)
        d.text((x + 4, 12), p["name"].upper(), fill=(201, 175, 125), font=font)
        sheet.paste(c, (x, 44))
        # true paper colour, off the bottle
        hx = p["base_hex"].lstrip("#")
        d.rectangle((x, 44 + h + 10, x + w - 1, 44 + h + 70), fill=tuple(int(hx[k:k + 2], 16) for k in (0, 2, 4)))
        d.text((x + 4, 44 + h + 78), f'{p["base_hex"]}  ·  {p["base_cmyk"]}', fill=(170, 160, 140), font=small)
    sheet.save(os.path.join(OUT, sheet_name), quality=88)


if __name__ == "__main__":
    import sys
    if "--between" in sys.argv:
        main(BETWEEN, "olife-vetrata-latte-to-lino-on-marasca.jpg")
    else:
        main()
