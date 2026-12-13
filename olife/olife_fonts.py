"""Fusione A set in five typefaces: same O, drop and sprig, only "Life" changes."""
import os
from PIL import Image, ImageDraw, ImageFont
import olife_marks as M
import olife_fusion as F
from build import Font

OUT = os.path.join(M.OUT, "fonts")
FACES = [
    ("cormorant", "Cormorant Garamond (Italic)", "Cormorant_Garamond_italic_600.ttf", "as on your first label"),
    ("canela", "Canela-style (Gloock)", "Gloock_normal_400.ttf", "free stand-in for Canela"),
    ("ivypresto", "IvyPresto-style (Instrument Serif Italic)", "Instrument_Serif_italic_400.ttf", "free stand-in for IvyPresto Display"),
    ("didot", "Didot (GFS Didot)", "GFS_Didot_normal_400.ttf", "the free Didot cut"),
    ("bodoni", "Bodoni Moda (Italic)", "HC_Bodoni_Moda_italic_28_500.ttf", ""),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    C, jobs = {}, []
    for key, name, fn, _ in FACES:
        F.LIFE_FONT = Font(fn)
        c = F.fusione(False); C[key] = c
        jobs.append((M.mark_svg(c, 900, 560), os.path.join(OUT, f"{key}-mark.png"), 900, 560))
        jobs.append((M.mark_svg(c, 900, 560, bg=M.OLIVE, ink=M.INK_ON_OLIVE), os.path.join(OUT, f"{key}-olive.png"), 900, 560))
        open(os.path.join(OUT, f"{key}-mark.svg"), "w").write(M.mark_svg(c, 1200, 760, bg=None, fill=0.9))
    M.chromium(jobs)
    import reference_print as RP
    A0 = RP.build()
    for key, *_ in FACES:
        M.on_sticker(C[key], A0, os.path.join(OUT, f"{key}-photo.jpg"))
    # overview: one row per face — label, mark on ivory, on olive, on the sticker
    lab = ImageFont.truetype(os.path.join(M.HERE, "fonts", "inter-latin-500-normal.ttf"), 30)
    sub = ImageFont.truetype(os.path.join(M.HERE, "fonts", "inter-latin-400-normal.ttf"), 22)
    rh, W = 470, 2120
    S = Image.new("RGB", (W, rh * len(FACES)), "#ebe5d6"); d = ImageDraw.Draw(S)
    for i, (key, name, fn, note) in enumerate(FACES):
        y = i * rh
        n1, _, n2 = name.partition(" (")
        d.text((40, y + 40), f"{i+1}. {n1}", font=lab, fill="#2e3826")
        yy = y + 84
        if n2: d.text((40, yy), "(" + n2, font=lab, fill="#2e3826"); yy += 44
        if note: d.text((40, yy), note, font=sub, fill="#8a6f42")
        a = Image.open(os.path.join(OUT, f"{key}-mark.png")).convert("RGB").resize((660, 410))
        b = Image.open(os.path.join(OUT, f"{key}-olive.png")).convert("RGB").resize((660, 410))
        p = Image.open(os.path.join(OUT, f"{key}-photo.jpg")).convert("RGB")
        p = p.resize((int(p.width * 410 / p.height), 410))
        S.paste(a, (440, y + 30)); S.paste(b, (1120, y + 30)); S.paste(p, (1800, y + 30))
    S.save(os.path.join(OUT, "fonts-overview.jpg"), quality=90)


if __name__ == "__main__":
    main()
