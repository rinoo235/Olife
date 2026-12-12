#!/usr/bin/env python3
"""
OLIFE — Foglia, Vetrata and Sospesa in the exact palette of the reference render:
warm ivory paper, matte copper foil, charcoal type and the seal-strip olive green.
Three combinations per design, each with the round Sinai neck collar:
  1 Avorio        ivory label, ivory collar           (reference bottle 1)
  2 Avorio·Verde  ivory label, olive-green collar
  3 Verde         olive-green label, ivory collar

Writes to olife/reference-palette/: display/, print/, on-bottle/ and a contact sheet.
Run:  python3 reference_palette.py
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

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reference-palette")

B.FOILS["foil_copper_matte"] = ("Copper foil, matte", ["#7a4e36", "#a56f52", "#d29d7c", "#ad7857", "#8a5a40", "#c08a6a", "#946247"])
B.FLAT["foil_copper_matte"] = "#ad7857"

IVORY = dict(key="ivory", name="Ivory", base_name="Warm ivory", base_hex="#ede6d5", base_cmyk="C5 M7 Y16 K0",
             ink_name="Charcoal", ink="#34342f", ink_cmyk="C60 M55 Y60 K55",
             foil_key="foil_copper_matte", foil_name="Matte copper")
GREEN = dict(key="green", name="Olive green", dark=True, base_name="Olive green", base_hex="#4e5a3a", base_cmyk="C65 M45 Y85 K35",
             ink_name="Warm ivory", ink="#ede6d5", ink_cmyk="C5 M7 Y16 K0",
             foil_key="foil_copper_matte", foil_name="Matte copper")

COMBOS = [("avorio", "Avorio", IVORY, IVORY),
          ("avorio-verde", "Avorio · Verde", IVORY, GREEN),
          ("verde", "Verde", GREEN, IVORY)]

DESIGNS = S.DESIGNS


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    s = PM.PX_PER_MM * PM.SS
    jobs, collars = [], {}
    for pal in (IVORY, GREEN):
        c = S.collar(pal)
        B.build_display(c); B.build_print(c)
        job, vb = N.flat_render(c, tmp, prefix=f"c{pal['key'][:2]}_")
        jobs.append(job); collars[pal["key"]] = (job, vb)
    meta = []
    for dkey, fn, kind, opt in DESIGNS:
        for ckey, cname, lp, cp in COMBOS:
            lab = fn()
            lab.key = f"{dkey}-{ckey}"
            lab.title = f"{lab.title} — {cname}"
            lab.theme = PA.theme(lp)
            lab.collar_theme = PA.theme(cp)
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
            meta.append((lab.key, cp, anchor, ty, kind))
    PM.render(jobs, tmp)
    wrapped = {}
    for k, (job, vb) in collars.items():
        im, org = N.wrap(job["png"], vb)
        pth = os.path.join(tmp, f"collar-{k}-wrapped.png")
        im.save(pth)
        wrapped[k] = (pth, org)
    crops = []
    for (key, cp, anchor, ty, kind), j in zip(meta, jobs[2:]):
        comp = PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=(kind == "flat"))
        if kind == "flat":
            pth, (ox, oy) = wrapped[cp["key"]]
            comp = PM.place(comp, pth, N.anchor_for(ox, oy), (PM.axis_x(PM.NECK_BOTTOM), PM.NECK_BOTTOM), face=False)
        comp = PM.sheen(clean, comp)
        f = os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg")
        comp.save(f, quality=90)
        crops.append(comp.crop((380, 250, 790, 1480)))
        print("wrote", f)
    w, h = crops[0].size
    font = ImageFont.truetype("DejaVuSans.ttf", 20)
    n = len(COMBOS)
    sheet = Image.new("RGB", (w * n + 10 * (n + 1), 44 + (h + 10) * len(DESIGNS)), (14, 15, 11))
    d = ImageDraw.Draw(sheet)
    for i, (_, cname, _, _) in enumerate(COMBOS):
        d.text((10 + i * (w + 10) + 4, 12), cname.upper(), fill=(201, 175, 125), font=font)
    for i, c in enumerate(crops):
        sheet.paste(c, (10 + (i % n) * (w + 10), 44 + (i // n) * (h + 10)))
    sheet.save(os.path.join(OUT, "olife-reference-palette-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
