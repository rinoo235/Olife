#!/usr/bin/env python3
"""
OLIFE — place the label designs on a real bottle photo (1 L square Marasca, antique-green glass).

  python3 photo_mockups.py <bottle-photo> [out_dir]

Steps: remove the existing sticker from the glass, render each label at true scale
(transparent PNG via headless Chromium), rotate it to the bottle's axis, match it to the
photo's light and grain, and composite. Windows in the labels stay transparent, so the
real glass and oil of the photo show through them.
"""
import json, math, os, subprocess, sys, tempfile
import numpy as np
import cv2
from PIL import Image, ImageFilter, ImageChops, ImageEnhance

import build as B
import variants as V
from build import Label, box, fmt

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- bottle geometry measured on the photo (1200 × 1600 px) ----------------------------
PX_PER_MM = 4.5                    # 1 L Marasca body ≈ 77 mm ≈ 346 px
AXIS_X0, AXIS_Y0, AXIS_SLOPE = 576.0, 700.0, 0.045   # bottle axis: x = X0 + (y - Y0)·slope
TILT_DEG = math.degrees(math.atan(AXIS_SLOPE))          # bottom of bottle leans right
FACE = (442, 717)                  # flat front face at y=700 (px)
NECK_BOTTOM = 414                  # bottom of the gold capsule (px)
STICKER = (458, 838, 692, 962)     # region to clean (x0, y0, x1, y1)


def axis_x(y):
    return AXIS_X0 + (y - AXIS_Y0) * AXIS_SLOPE


def remove_sticker(img):
    """Fill the sticker area column by column from the glass above and below, then blend."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    x0, y0, x1, y1 = STICKER
    top = a[y0 - 14:y0 - 2].mean(axis=0)          # (W,3)
    bot = a[y1 + 2:y1 + 14].mean(axis=0)
    out = a.copy()
    rng = np.random.default_rng(3)
    for y in range(y0, y1):
        t = (y - y0) / (y1 - y0)
        row = top * (1 - t) + bot * t
        out[y, x0:x1] = row[x0:x1] + rng.normal(0, 2.2, (x1 - x0, 3))
    # soft seam
    mask = np.zeros(a.shape[:2], np.float32)
    mask[y0:y1, x0:x1] = 1
    mask = cv2.GaussianBlur(mask, (0, 0), 6)
    hard = np.zeros_like(mask); hard[y0 + 4:y1 - 4, x0 + 4:x1 - 4] = 1
    mask = np.maximum(mask, hard)[..., None]
    blended = a * (1 - mask) + out * mask
    return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8))


# ---- label renders ----------------------------------------------------------------------
def flat_svg(lab, extra_top=None):
    """Display SVG of a label in its own mm space; returns (svg, viewBox origin, size mm)."""
    x0, y0, x1, y1 = lab.shape.bounds
    m = 2
    vx, vy, vw, vh = x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m
    body = f"<defs>{B.grad_defs('d_')}</defs>\n" + B.label_group(lab, "d_")
    return B.svg_doc(f"{fmt(vx)} {fmt(vy)} {fmt(vw)} {fmt(vh)}", vw, vh, body), (vx, vy), (vw, vh)


def neck_svg(lab, kind):
    """Collar (front projection) + the part that runs down the bottle, in bottle mm space.
    Label y=0 sits at the collar's lower edge."""
    yb = 46.2 if kind == "goccia" else V.NECK_Y0 + V.NECK_H
    lower = Label(lab.key, lab.title, lab.base, lab.shape.intersection(box(-60, -0.3, 60, 260)))
    lower.el = list(lab.el)
    if getattr(lab, "theme", None):
        lower.theme = lab.theme
    band = B.collar_mockup("n_", lab) if kind == "goccia" else V.twig_front("n_", lab)
    x0, y0, x1, y1 = lower.shape.bounds
    vx, vy = min(x0, -17) - 2, yb - 12.5
    vw, vh = max(x1, 17) + 2 - vx, (yb + y1) + 2 - vy
    body = (f"<defs>{B.grad_defs('n_')}{B.grad_defs('d_')}</defs>"
            f'<g transform="translate(0 {fmt(yb)})">{B.label_group(lower, "d_")}</g>{band}')
    return B.svg_doc(f"{fmt(vx)} {fmt(vy)} {fmt(vw)} {fmt(vh)}", vw, vh, body), (vx, vy), (vw, vh), yb


RENDER_JS = r"""
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const jobs=JSON.parse(fs.readFileSync(process.argv[2]));const b=await chromium.launch();
for(const j of jobs){const p=await b.newPage({viewport:{width:Math.ceil(j.w),height:Math.ceil(j.h)},deviceScaleFactor:1});
await p.setContent(`<html><body style="margin:0;background:transparent"><img id=i src="data:image/svg+xml;base64,${fs.readFileSync(j.svg).toString('base64')}" style="width:${j.w}px;height:${j.h}px;display:block"></body></html>`);
await p.waitForFunction(()=>document.getElementById('i').complete);await p.waitForTimeout(150);
await p.screenshot({path:j.png,omitBackground:true,clip:{x:0,y:0,width:Math.ceil(j.w),height:Math.ceil(j.h)}});await p.close();}
await b.close();})();
"""


def render(jobs, tmp):
    js = os.path.join(tmp, "r.js")
    open(js, "w").write(RENDER_JS)
    jf = os.path.join(tmp, "jobs.json")
    json.dump(jobs, open(jf, "w"))
    subprocess.run(["node", js, jf], check=True)


# ---- compositing ------------------------------------------------------------------------
SS = 2  # supersampling


def integrate(lab_img):
    """Match the label to the photo: slight softness, warm cast, lower contrast, sensor grain."""
    rgb, alpha = lab_img.convert("RGB"), lab_img.getchannel("A")
    rgb = rgb.filter(ImageFilter.GaussianBlur(0.55))
    rgb = ImageEnhance.Contrast(rgb).enhance(0.93)
    warm = Image.new("RGB", rgb.size, (255, 242, 222))
    rgb = ImageChops.multiply(rgb, warm)
    a = np.asarray(rgb).astype(np.float32)
    a += np.random.default_rng(1).normal(0, 2.0, a.shape)
    rgb = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.GaussianBlur(0.45))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def face_light(img_size, region):
    """Light falloff across the square bottle's face: brighter centre-left, darker toward the corners."""
    W, H = img_size
    xs = np.arange(W, dtype=np.float32)
    left, right = region
    u = np.clip((xs - left) / (right - left), 0, 1)
    prof = 0.80 + 0.26 * np.exp(-((u - 0.42) / 0.33) ** 2)
    prof = np.where((xs < left) | (xs > right), 0.62, prof)
    return np.tile(prof, (H, 1))


def place(photo, lab_png, anchor_px, target, face=True):
    """anchor_px: point in the label render that lands on target (photo px); rotated by the bottle tilt."""
    im = Image.open(lab_png).convert("RGBA")
    im = im.resize((im.width // SS, im.height // SS), Image.LANCZOS)
    ax, ay = anchor_px[0] / SS, anchor_px[1] / SS
    # rotate about the anchor (expand canvas so nothing clips)
    pad = int(max(im.size) * 0.1)
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad))
    big.paste(im, (pad, pad))
    big = big.rotate(TILT_DEG, resample=Image.BICUBIC, center=(ax + pad, ay + pad))
    big = integrate(big)
    ox, oy = int(round(target[0] - ax - pad)), int(round(target[1] - ay - pad))
    # soft contact shadow
    sh = big.getchannel("A").filter(ImageFilter.GaussianBlur(1.6))
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    shadow.putalpha(sh.point(lambda v: int(v * 0.45)))
    base = photo.convert("RGBA")
    base.alpha_composite(shadow, (ox + 1, oy + 2))
    # light across the face
    if face:
        L = face_light(base.size, (FACE[0] - 8, FACE[1] + 18))
        L = L[oy:oy + big.height, ox:ox + big.width] if oy >= 0 and ox >= 0 else None
        if L is not None and L.shape[:2] == (big.height, big.width):
            arr = np.asarray(big).astype(np.float32)
            arr[..., :3] *= L[..., None]
            big = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    base.alpha_composite(big, (ox, oy))
    # glass reflections continue faintly over the (matte) label
    return base.convert("RGB")


def sheen(photo_clean, composed):
    """Bring back a little of the photo's specular highlights over the labels (varnish)."""
    p = np.asarray(photo_clean).astype(np.float32)
    c = np.asarray(composed).astype(np.float32)
    lum = p.mean(axis=2, keepdims=True)
    hi = np.clip((lum - 150) / 90, 0, 1) * 0.35
    return Image.fromarray(np.clip(c * (1 - hi) + p * hi, 0, 255).astype(np.uint8))


# ---- the designs ------------------------------------------------------------------------
def designs():
    return [
        ("foglia", B.concept_foglia(), "flat", dict(axis=0.0, top=705)),
        ("portico", B.concept_portico(), "flat", dict(axis=31.0, top=800, scale=58 / 62)),
        ("goccia", B.concept_goccia(), "neck", {}),
        ("ramo", V.ramo(), "flat", dict(axis=0.0, top=690)),
        ("vetrata", V.vetrata(), "flat", dict(axis=2.75, top=720)),
        ("sospesa", V.sospesa(), "neck", {}),
    ]


def main(photo_path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    photo = Image.open(photo_path).convert("RGB")
    clean = remove_sticker(photo)
    clean.save(os.path.join(out_dir, "bottle-clean.jpg"), quality=92)
    tmp = tempfile.mkdtemp()
    jobs, meta = [], []
    for key, lab, kind, opt in designs():
        if kind == "flat":
            svg, (vx, vy), (vw, vh) = flat_svg(lab)
            s = PX_PER_MM * opt.get("scale", 1.0) * SS
            anchor = ((opt["axis"] - vx) * s, (lab.shape.bounds[1] - vy) * s)
            target_y = opt["top"]
        else:
            svg, (vx, vy), (vw, vh), yb = neck_svg(lab, key)
            s = PX_PER_MM * SS
            # anchor = the collar's lower front edge; it sits one collar-height under the capsule
            anchor = ((0 - vx) * s, (yb - vy) * s)
            collar_h = 10.0 if key == "goccia" else V.NECK_H
            target_y = NECK_BOTTOM + collar_h * PX_PER_MM + 1
        p_svg = os.path.join(tmp, f"{key}.svg")
        open(p_svg, "w").write(svg)
        jobs.append(dict(svg=p_svg, png=os.path.join(tmp, f"{key}.png"), w=vw * s, h=vh * s))
        meta.append((key, anchor, target_y, kind))
    render(jobs, tmp)
    outs = []
    for (key, anchor, ty, kind), j in zip(meta, jobs):
        comp = place(clean, j["png"], anchor, (axis_x(ty), ty), face=(kind == "flat"))
        comp = sheen(clean, comp)
        p = os.path.join(out_dir, f"olife-{key}-on-marasca.jpg")
        comp.save(p, quality=90)
        outs.append(p)
        print("wrote", p)
    # contact sheet: crop each to the bottle, 3 × 2
    crops = [Image.open(p).crop((330, 140, 830, 1600)) for p in outs]
    w, h = crops[0].size
    sheet = Image.new("RGB", (w * 3 + 40, h * 2 + 30), (14, 15, 11))
    for i, c in enumerate(crops):
        sheet.paste(c, (10 + (i % 3) * (w + 10), 10 + (i // 3) * (h + 10)))
    sheet.save(os.path.join(out_dir, "olife-all-on-marasca.jpg"), quality=88)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "on-bottle"))
