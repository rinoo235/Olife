#!/usr/bin/env python3
"""
Put the user's own reference label (left bottle of reference-on-bottle/reference.webp)
onto the 1 L Marasca photo exactly as designed: the label is cut out of the reference
pixel for pixel (the see-through band shows this bottle's glass), scaled to this bottle,
tilted to its axis, and laid on with a soft contact shadow. Nothing in the design is redrawn.

Run:  python3 reference_on_bottle.py
"""
import os
import numpy as np
from PIL import Image, ImageFilter
import photo_mockups as PM

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "reference-on-bottle")

CROP = (540, 360, 990, 1010)           # the left bottle's label area in the reference
REF_BODY = (25, 435)                   # reference bottle body edges inside the crop (px)
OUR_BODY = (402, 750)                  # this bottle's body edges at y=700 (px)
TOP = 688                              # where the label's top lands on this bottle (px)


# text corrections, in reference-crop pixels: (x0, x1, y0, y1) area to clear, new text, its
# baseline, the width the original occupied (to match the size), and the original text
FIXES = [
    dict(area=(177, 223, 381, 398), text="< 0.8%", x=180, base=394.4, ref="≤ 0.7%", ref_w=40.0),
    dict(area=(278, 322, 598, 619), text="1 L", x=281, base=616.0, ref="500 ml", ref_w=36.5),
]
INK = (57, 54, 39)
FONT = os.path.join(HERE, "fonts", "inter-latin-400-normal.ttf")


def retouch(im):
    """Replace the acidity and volume text; everything else stays as designed."""
    from PIL import ImageDraw, ImageFont
    a = np.asarray(im).astype(np.float32).copy()
    rng = np.random.default_rng(3)
    for f in FIXES:
        x0, x1, y0, y1 = f["area"]
        left, right = a[y0:y1, x0 - 2:x0].mean(axis=1), a[y0:y1, x1:x1 + 2].mean(axis=1)
        t = np.linspace(0, 1, x1 - x0)[None, :, None]
        fill = left[:, None, :] * (1 - t) + right[:, None, :] * t
        paper = a[y0 - 14:y0 - 4, x0:x1]
        noise = rng.normal(0, 1.4, fill.shape[:2])[..., None]
        a[y0:y1, x0:x1] = fill + noise
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    S = 8
    for f in FIXES:
        # size the new text so the original string would have had the original width
        size = 40
        ft = ImageFont.truetype(FONT, size * S)
        w_ref = ft.getlength(f["ref"]) / S
        size = size * f["ref_w"] / w_ref
        ft = ImageFont.truetype(FONT, round(size * S))
        w = int(ft.getlength(f["text"])) + 4 * S
        h = int(size * 1.6 * S)
        layer = Image.new("L", (w, h), 0)
        asc = ft.getmetrics()[0]
        ImageDraw.Draw(layer).text((2 * S, h - int(0.35 * size * S) - asc), f["text"], font=ft, fill=255)
        layer = layer.resize((w // S, h // S), Image.LANCZOS)
        ox = f["x"] - 2
        oy = round(f["base"] - (h // S) + 0.35 * size)
        col = Image.new("RGB", layer.size, INK)
        out.paste(col, (ox, oy), layer)
    return out


def label_rgba():
    im = retouch(Image.open(os.path.join(OUT, "reference.webp")).convert("RGB").crop(CROP))
    im.save(os.path.join(OUT, "label-corrected-crop.png"))
    a = np.asarray(im).astype(np.float32)
    lum = a.mean(axis=2)
    sat = a.max(axis=2) - a.min(axis=2)
    paper = (lum > 112) & (sat < 80) & ((a[..., 0] - a[..., 2]) < 60)
    paper[:, :33] = False                   # wall and bottle edge left of the label
    paper[:, 421:] = False                  # bottle edge and wall right of the label
    m = Image.fromarray((paper * 255).astype(np.uint8))
    # close over the type and the gold lines, but not across the band
    m = m.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(13))
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    # keep the largest blob (the label)
    arr = np.asarray(m) > 127
    from collections import deque
    lab = np.zeros(arr.shape, np.int32)
    best, best_n, cur = 0, 0, 0
    H, W = arr.shape
    for y in range(0, H, 4):
        for x in range(0, W, 4):
            if arr[y, x] and not lab[y, x]:
                cur += 1
                q = deque([(y, x)]); lab[y, x] = cur; n = 0
                while q:
                    yy, xx = q.popleft(); n += 1
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = yy + dy, xx + dx
                        if 0 <= ny < H and 0 <= nx < W and arr[ny, nx] and not lab[ny, nx]:
                            lab[ny, nx] = cur; q.append((ny, nx))
                if n > best_n:
                    best, best_n = cur, n
    sizes = np.bincount(lab.ravel())
    keep = [i for i in range(1, len(sizes)) if sizes[i] > 0.02 * arr.size]
    mask = Image.fromarray((np.isin(lab, keep) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    rgba = im.convert("RGBA")
    rgba.putalpha(mask)
    return rgba


def main():
    clean = Image.open(os.path.join(HERE, "on-bottle", "bottle-clean.jpg")).convert("RGB")
    lab = label_rgba()
    lab.save(os.path.join(OUT, "label-cutout.png"))
    k = (OUR_BODY[1] - OUR_BODY[0]) / (REF_BODY[1] - REF_BODY[0])
    bb = lab.getchannel("A").getbbox()
    lab = lab.crop(bb)
    lab = lab.resize((round(lab.width * k), round(lab.height * k)), Image.LANCZOS)
    # left edge of the label relative to the reference body edge, carried across
    x_left = OUR_BODY[0] + (bb[0] - REF_BODY[0]) * k
    pad = 40
    big = Image.new("RGBA", (lab.width + 2 * pad, lab.height + 2 * pad))
    big.paste(lab, (pad, pad))
    big = big.rotate(PM.TILT_DEG, resample=Image.BICUBIC, center=(pad + lab.width / 2, pad))
    ox = int(round(x_left - pad + (PM.axis_x(TOP) - PM.axis_x(700))))
    oy = TOP - pad
    base = clean.convert("RGBA")
    sh = big.getchannel("A").filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: int(v * 0.4))
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0)); shadow.putalpha(sh)
    base.alpha_composite(shadow, (ox + 1, oy + 2))
    base.alpha_composite(big, (ox, oy))
    comp = PM.sheen(clean, base.convert("RGB"))
    comp.save(os.path.join(OUT, "olife-reference-label-on-marasca.jpg"), quality=93)
    comp.crop((300, 150, 860, 1560)).save(os.path.join(OUT, "olife-reference-label-on-marasca-crop.jpg"), quality=93)


if __name__ == "__main__":
    main()
