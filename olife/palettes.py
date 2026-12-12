#!/usr/bin/env python3
"""
OLIFE — colour studies. Six soft, minimal palettes with CMYK builds, applied to
Foglia (the signature) and Vetrata (the stained-glass leaf).

Writes to olife/palettes/:
  display/  flat labels      print/  production SVGs (CMYK + foil spot noted per layer)
  on-bottle/ composites on the 1 L Marasca photo      palettes.json  the specs
Run:  python3 palettes.py
CMYK builds are for uncoated label stock (FOGRA29-style). Proof them on press before the run.
"""
import json, os, tempfile
import build as B
import variants as V
import photo_mockups as PM
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "palettes")


def shade(hex_, f):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if f >= 1:
        r, g, b = (int(c + (255 - c) * (f - 1)) for c in (r, g, b))
    else:
        r, g, b = (int(c * f) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


PALETTES = [
    dict(key="avorio", name="Avorio", mood="Ivory and deep olive. Quiet, classic, the most timeless of the six.",
         base_name="Ivory", base_hex="#eee7d8", base_cmyk="C4 M6 Y14 K0",
         ink_name="Deep olive", ink="#3d4330", ink_cmyk="C62 M45 Y85 K45",
         foil_key="foil_gold", foil_name="Antique gold"),
    dict(key="salvia", name="Salvia", mood="Sage leaf and forest ink. Soft, botanical, the closest to the olive tree itself.",
         base_name="Sage", base_hex="#c8cdb9", base_cmyk="C22 M11 Y28 K0",
         ink_name="Forest", ink="#2e3a2c", ink_cmyk="C72 M48 Y78 K52",
         foil_key="foil_pale", foil_name="Pale gold"),
    dict(key="cipria", name="Cipria", mood="Powder rose with cocoa and rose gold. The most unexpected for olive oil, close to niche perfume.",
         base_name="Powder rose", base_hex="#e7d5ca", base_cmyk="C7 M17 Y19 K0",
         ink_name="Cocoa", ink="#4b3a34", ink_cmyk="C48 M64 Y62 K48",
         foil_key="foil_rose", foil_name="Rose gold"),
    dict(key="terra", name="Terra", mood="Soft clay with terracotta umber and bronze. Warm, sun-baked, Mediterranean.",
         base_name="Soft clay", base_hex="#dcbfa8", base_cmyk="C11 M27 Y34 K0",
         ink_name="Terracotta umber", ink="#6f4632", ink_cmyk="C32 M70 Y82 K32",
         foil_key="foil_bronze", foil_name="Dark bronze"),
    dict(key="acqua", name="Acqua", mood="Sea-glass green with deep sea-olive ink. Coastal and cool; the Mediterranean seen from the water.",
         base_name="Sea glass", base_hex="#c4d4d0", base_cmyk="C25 M6 Y17 K0",
         ink_name="Deep sea-olive", ink="#2f4440", ink_cmyk="C75 M45 Y60 K45",
         foil_key="foil_pale", foil_name="Pale gold"),
    dict(key="muschio", name="Muschio", mood="Soft moss with cream type and champagne foil. The one mid-tone: still gentle, but with more presence.",
         base_name="Moss", base_hex="#6f7359", base_cmyk="C50 M36 Y66 K24",
         ink_name="Cream", ink="#efe7d6", ink_cmyk="C4 M7 Y15 K0",
         foil_key="foil_champ", foil_name="Champagne"),
]


def theme(p):
    light = not p.get("dark") and p["key"] != "muschio"
    return dict(grad=(shade(p["base_hex"], 1.05), p["base_hex"], shade(p["base_hex"], 0.93)),
                base_hex=p["base_hex"], base_name=p["base_name"], base_cmyk=p["base_cmyk"],
                ink=p["ink"], ink_name=p["ink_name"], ink_cmyk=p["ink_cmyk"],
                foil={k: p["foil_key"] for k in B.FOILS},
                deboss=(0.45, 0.16) if light else (0.10, 0.40),
                grain=0.35 if light else 0.7)


DESIGNS = [("foglia", B.concept_foglia, dict(axis=0.0, top=705)),
           ("vetrata", V.vetrata, dict(axis=2.75, top=720))]


def main():
    B.HERE = OUT
    B.VOLUME = "1 litre"          # the 1 L Marasca
    os.makedirs(os.path.join(OUT, "on-bottle"), exist_ok=True)
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    tmp = tempfile.mkdtemp()
    jobs, meta = [], []
    for p in PALETTES:
        for dkey, fn, opt in DESIGNS:
            lab = fn()
            lab.key = f"{dkey}-{p['key']}"
            lab.title = f"{lab.title} — {p['name']}"
            lab.theme = theme(p)
            B.build_display(lab)
            B.build_print(lab)
            svg, (vx, vy), (vw, vh) = PM.flat_svg(lab)
            s = PM.PX_PER_MM * PM.SS
            sp = os.path.join(tmp, lab.key + ".svg")
            open(sp, "w").write(svg)
            jobs.append(dict(svg=sp, png=os.path.join(tmp, lab.key + ".png"), w=vw * s, h=vh * s))
            meta.append((lab.key, ((opt["axis"] - vx) * s, (lab.shape.bounds[1] - vy) * s), opt["top"]))
    PM.render(jobs, tmp)
    for (key, anchor, ty), j in zip(meta, jobs):
        comp = PM.sheen(clean, PM.place(clean, j["png"], anchor, (PM.axis_x(ty), ty), face=True))
        comp.save(os.path.join(OUT, "on-bottle", f"olife-{key}-on-marasca.jpg"), quality=90)
        print("wrote", key)
    json.dump(PALETTES, open(os.path.join(OUT, "palettes.json"), "w"), indent=2, ensure_ascii=False)
    # sheet: per palette, Foglia + Vetrata on the bottle
    for dkey, _, _ in DESIGNS:
        crops = [Image.open(os.path.join(OUT, "on-bottle", f"olife-{dkey}-{p['key']}-on-marasca.jpg")).crop((380, 560, 790, 1500)) for p in PALETTES]
        w, h = crops[0].size
        sheet = Image.new("RGB", (w * 6 + 70, h + 20), (14, 15, 11))
        for i, c in enumerate(crops):
            sheet.paste(c, (10 + i * (w + 10), 10))
        sheet.save(os.path.join(OUT, f"olife-{dkey}-palettes-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main()
