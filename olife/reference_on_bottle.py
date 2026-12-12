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


def label_rgba():
    im = Image.open(os.path.join(OUT, "reference.webp")).convert("RGB").crop(CROP)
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
