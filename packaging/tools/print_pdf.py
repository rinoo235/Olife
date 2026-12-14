"""Print-ready CMYK sticker PDF for one colourway.

  python3 tools/print_pdf.py [slug] [--width-mm 75] [--height-mm 170]
writes print/olife-sticker-<slug>-cmyk.pdf (send this to the printer) and
print/olife-sticker-<slug>-proof.png: how the sticker looks once cut (no cut line, no bleed).

* A height that changes the label's proportions stretches only the organic parts: the die-cut
  silhouette and the gold contours. The wordmark, type, star and Arabic keep their true
  proportions and move to the same places on the taller shape. Pass --height-mm 0 to scale uniformly.
* Vector only: every letter is outlined. There is no transparency, RGB or image anywhere.
* Colours are converted from the design's sRGB values to ISO Coated v2 300% (ECI, FOGRA39)
  with relative colorimetric intent. Translucent highlights are pre-blended into solid colours.
  The profile is embedded as the PDF OutputIntent.
* The background and gold contours run 2 mm past the cut (bleed). TrimBox is the die-cut's bounding box.
* The cut line is a separate spot colour named "CutContour" (100% magenta preview), 0.25 pt, overprinting.
"""
import argparse, os, re, sys, io
import numpy as np
from PIL import ImageCms
from shapely.geometry import Polygon
from shapely.ops import unary_union
from reportlab.pdfgen import canvas
from reportlab.lib.colors import CMYKColor, CMYKColorSep
from reportlab.lib.units import mm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B          # geometry of the label (importing writes nothing)
import colorways as CW     # palettes

ICC = '/usr/share/color/icc/ISOcoated_v2_300_eci.icc'
ap = argparse.ArgumentParser()
ap.add_argument('slug', nargs='?', default='eucalyptus')
ap.add_argument('--width-mm', type=float, default=75.0, help='width of the die-cut label')
ap.add_argument('--height-mm', type=float, default=170.0, help='height of the die-cut label (0 = keep proportions)')
ap.add_argument('--bleed-mm', type=float, default=2.0)
ap.add_argument('--cut-png', help='also write the cut sticker as a transparent PNG (for bottle mockups)')
args = ap.parse_args()
slug, name, pal = CW.ALL[args.slug]
OUT = os.path.join(B.ROOT, 'print')
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- colour: sRGB -> ISO Coated v2 300%
srgb = ImageCms.createProfile('sRGB')
cmyk_prof = ImageCms.getOpenProfile(ICC)
to_cmyk = ImageCms.buildTransform(srgb, cmyk_prof, 'RGB', 'CMYK',
                                  renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
from PIL import Image
def cmyk(hex_):
    im = Image.new('RGB', (1, 1), hex_)
    c = ImageCms.applyTransform(im, to_cmyk).getpixel((0, 0))
    return tuple(round(v / 255 * 100) for v in c)        # whole percents
def over(top, bottom, a):
    return CW.mix(bottom, top, a)                        # top colour at opacity a, pre-blended
SWATCH = {}
def col(role, hex_):
    v = cmyk(hex_)
    SWATCH[role] = (hex_, v)
    return CMYKColor(*[x / 100 for x in v])

OLIVE_MID = '#8F8644'
C = dict(
    paper=col('Paper', pal['paper']),
    ink=col('Ink (logo, type, leaves)', pal['ink']),
    gold=col('Gold (contours, Arabic tashkeel and diamond, drop, tree leaves)', pal['gold']),
    vein=col('Leaf vein', over(pal['vein'], pal['leaf'], .55)),
    olive=col('Olive fruit', OLIVE_MID),
    tree_olive=col('Tree olives', B.TREE_OLIVE),
    olive_hl=col('Olive highlight', over('#F3EBCF', OLIVE_MID, .85)),
    drop_hl=col('Drop highlight', over('#FBF3DC', pal['drop_b'], .85)),
)
CUT = CMYKColorSep(0, 1, 0, 0, spotName='CutContour', density=1)

# ---------------------------------------------------------------- SVG path data -> reportlab
TOK = re.compile(r'[MLHVCQZmlhvcqz]|-?\d*\.?\d+(?:e-?\d+)?')
def rl_path(c, d, fy=None):
    fy = fy or (lambda y: y)
    p = c.beginPath()
    toks = TOK.findall(d)
    i, cmd, cur, start = 0, None, (0, 0), (0, 0)
    num = lambda: float(toks[i])
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz':
                p.close(); cur = start
            continue
        if cmd == 'M':
            cur = start = (float(toks[i]), fy(float(toks[i + 1]))); i += 2
            p.moveTo(*cur); cmd = 'L'
        elif cmd == 'L':
            cur = (float(toks[i]), fy(float(toks[i + 1]))); i += 2
            p.lineTo(*cur)
        elif cmd == 'H':
            cur = (float(toks[i]), cur[1]); i += 1
            p.lineTo(*cur)
        elif cmd == 'V':
            cur = (cur[0], fy(float(toks[i]))); i += 1
            p.lineTo(*cur)
        elif cmd == 'C':
            v = [float(x) for x in toks[i:i + 6]]; i += 6
            v[1], v[3], v[5] = fy(v[1]), fy(v[3]), fy(v[5])
            p.curveTo(*v); cur = (v[4], v[5])
        elif cmd == 'Q':
            qx, qy, x, y = [float(x) for x in toks[i:i + 4]]; i += 4
            qy, y = fy(qy), fy(y)
            c1 = (cur[0] + 2 / 3 * (qx - cur[0]), cur[1] + 2 / 3 * (qy - cur[1]))
            c2 = (x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y))
            p.curveTo(*c1, *c2, x, y); cur = (x, y)
        else:
            raise ValueError(f'unsupported path command {cmd}')
    return p

def sample(d, step=1.5):
    """Path data -> list of polygons (for bleed geometry)."""
    polys, pts, cur = [], [], (0, 0)
    toks = TOK.findall(d); i = 0; cmd = None
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz' and pts:
                polys.append(pts); pts = []
            continue
        if cmd == 'M':
            if pts: polys.append(pts)
            cur = (float(toks[i]), float(toks[i + 1])); pts = [cur]; i += 2; cmd = 'L'
        elif cmd == 'L':
            cur = (float(toks[i]), float(toks[i + 1])); pts.append(cur); i += 2
        elif cmd in 'HV':
            cur = (float(toks[i]), cur[1]) if cmd == 'H' else (cur[0], float(toks[i]))
            pts.append(cur); i += 1
        elif cmd == 'C':
            v = np.array([cur] + [tuple(map(float, toks[i + k:i + k + 2])) for k in (0, 2, 4)]); i += 6
            for s in np.linspace(0, 1, 12)[1:]:
                pts.append(tuple((1 - s) ** 3 * v[0] + 3 * (1 - s) ** 2 * s * v[1] + 3 * (1 - s) * s * s * v[2] + s ** 3 * v[3]))
            cur = pts[-1]
    if pts: polys.append(pts)
    return [Polygon(p) for p in polys if len(p) > 2]

# ---------------------------------------------------------------- geometry
from shapely import affinity
base_poly = unary_union([p.buffer(0) for p in sample(B.LABEL)])
ux0, uy0, ux1, uy1 = base_poly.bounds
K = 1.0                                                   # vertical stretch of the organic parts
if args.height_mm:
    K = (args.height_mm / args.width_mm) / ((uy1 - uy0) / (ux1 - ux0))
Y = lambda y: uy0 + (y - uy0) * K                         # silhouette / contour mapping
label_poly = affinity.scale(base_poly, 1, K, origin=(0, uy0))
bx0, by0, bx1, by1 = label_poly.bounds
# placed elements keep their shape and move with the part of the label they sit in
DY_LOGO = Y(300) - 300                                    # wordmark in the head
DY_BLOCK = Y(750) - 750                                   # EXTRA VIRGIN / OLIVE OIL / ACIDITY
DY_STAR = Y(1124) - 1124                                  # the tree sits where the star was
DY_FOOT = Y(uy1) - uy1                                    # footer keeps its margin above the base
ARABIC_INK, ARABIC_GOLD = B.slogan_on_curve(np.stack([B.TAG_CURVE[:, 0], Y(B.TAG_CURVE[:, 1])], 1), B.SLOGAN_SIZE)
s = args.width_mm * mm / (bx1 - bx0)                     # points per label unit
bleed_u = args.bleed_mm * mm / s
bleed_poly = label_poly.buffer(bleed_u, join_style=1)
bleed_d = B.poly_path(bleed_poly.simplify(0.05))
trim_w, trim_h = (bx1 - bx0) * s, (by1 - by0) * s
pad = (args.bleed_mm + 7) * mm                           # bleed plus a slug for crop marks
page_w, page_h = trim_w + 2 * pad, trim_h + 2 * pad

pdf_path = os.path.join(OUT, f'olife-sticker-{slug}-cmyk.pdf')
c = canvas.Canvas(pdf_path, pagesize=(page_w, page_h), pageCompression=1)
c.setTitle(f'OLife sticker — {name} — CMYK print')
c.setAuthor('OLife'); c.setSubject('Extra Virgin Olive Oil label, die-cut sticker')
c.saveState()
c.translate(pad, page_h - pad)
c.scale(s, -s)
c.translate(-bx0, -by0)

NZ = 1   # reportlab FILL_NON_ZERO
def fill(d, color, nonzero=True, fy=None):
    c.setFillColor(color)
    c.drawPath(rl_path(c, d, fy), stroke=0, fill=1, fillMode=NZ if nonzero else 0)
def stroke(d, color, w, cap=1, fy=None):
    c.setStrokeColor(color); c.setLineWidth(w); c.setLineCap(cap); c.setLineJoin(1)
    c.drawPath(rl_path(c, d, fy), stroke=1, fill=0)

# 1. paper colour, to the bleed
fill(bleed_d, C['paper'], nonzero=False)
# 2. gold topographic contours, clipped to the bleed
c.saveState()
c.clipPath(rl_path(c, bleed_d), stroke=0, fill=0, fillMode=0)
for d in B.GOLD_LINES:
    stroke(d, C['gold'], 2, fy=Y)
c.restoreState()
# 3. wordmark
c.saveState(); c.translate(0, DY_LOGO)
fill(B.poly_path(B.O_RING), C['ink'], nonzero=False)
fill(B.L_PATH, C['ink'])
c.saveState()                                             # f's descender ends inside the swash
p = c.beginPath(); p.rect(600, 100, 250, 276); c.clipPath(p, stroke=0, fill=0)
fill(B.ife_d, C['ink'])
c.restoreState()
fill(B.TWIG, C['ink'])
stroke(B.OLIVE_STEM, C['ink'], 2)
for body, vein in B.LEAVES:
    fill(body, C['ink'])
    stroke(vein, C['vein'], .9)
o = B.OLIVE
c.saveState()
c.translate(o['cx'], o['cy']); c.rotate(o['rot'])
c.setFillColor(C['olive'])
c.ellipse(-o['rx'], -o['ry'], o['rx'], o['ry'], stroke=0, fill=1)
c.translate(-o['cx'], -o['cy'])
stroke(B.olive_hl(o), C['olive_hl'], 2.2)
c.setFillColor(C['olive_hl']); c.circle(o['cx'] + 15, o['cy'] + 6, 1.2, stroke=0, fill=1)
c.restoreState()
fill(B.poly_path(B.DROP), C['gold'], nonzero=False)
for d, op, w in B.DROP_HL:
    stroke(d, C['drop_hl'], w)
c.restoreState()
# 4. type
for d, dy, color in [(B.TYPE_BLOCK, DY_BLOCK, C['ink']), (B.TYPE_FOOT, DY_FOOT, C['ink']),
                     ]:
    c.saveState(); c.translate(0, dy); fill(d, color); c.restoreState()
c.saveState(); c.translate(0, DY_STAR)                    # 4b. the OLife tree in the sticker's colours
B.tree_art.pdf(c, rl_path, dict(dark=C['ink'], leaf=C['gold'], olive=C['tree_olive'], hl=C['paper'],
                                carve=C['paper'], ground=C['gold']), B.TREE_X, B.TREE_TOP, B.TREE_H)
c.restoreState()
fill(ARABIC_INK, C['ink'])
fill(ARABIC_GOLD, C['gold'])
# 5. cut line: spot colour, overprint, hairline
c.setStrokeOverprint(True)
c.setStrokeColor(CUT); c.setLineWidth(0.25 / s); c.setLineJoin(1)
c.drawPath(rl_path(c, B.LABEL, Y), stroke=1, fill=0)
c.restoreState()

# crop marks at the trim corners, in registration-safe K only, outside the bleed
c.setStrokeColor(CMYKColor(0, 0, 0, 1)); c.setLineWidth(0.25)
off, ln = args.bleed_mm * mm + 1 * mm, 3 * mm
for x, y, dx, dy in [(pad, pad, -1, -1), (pad + trim_w, pad, 1, -1),
                     (pad, pad + trim_h, -1, 1), (pad + trim_w, pad + trim_h, 1, 1)]:
    c.line(x + dx * off, y, x + dx * (off + ln), y)
    c.line(x, y + dy * off, x, y + dy * (off + ln))
c.showPage()
c.save()

# ---------------------------------------------------------------- boxes + output intent
import pikepdf
pdf = pikepdf.open(pdf_path, allow_overwriting_input=True)
pg = pdf.pages[0]
bl = args.bleed_mm * mm
pg.obj.TrimBox = pikepdf.Array([pad, pad, pad + trim_w, pad + trim_h])
pg.obj.BleedBox = pikepdf.Array([pad - bl, pad - bl, pad + trim_w + bl, pad + trim_h + bl])
icc = pikepdf.Stream(pdf, open(ICC, 'rb').read())
icc.N = 4
pdf.Root.OutputIntents = pikepdf.Array([pikepdf.Dictionary(
    Type=pikepdf.Name.OutputIntent, S=pikepdf.Name.GTS_PDFX,
    OutputConditionIdentifier='FOGRA39', RegistryName='http://www.color.org',
    Info='ISO Coated v2 300% (ECI)', DestOutputProfile=icc)])
pdf.save(pdf_path)

# ---------------------------------------------------------------- clean proof: as it looks once cut
import subprocess, tempfile
tmp = tempfile.mkdtemp()
subprocess.run(['pdftoppm', '-r', '600', '-png', '-singlefile', pdf_path, os.path.join(tmp, 'p')], check=True)
im = Image.open(os.path.join(tmp, 'p.png')).convert('RGB')
k = im.width / page_w                                     # px per pt
from PIL import ImageDraw
mask = Image.new('L', im.size, 0)
md = ImageDraw.Draw(mask)
for poly in getattr(label_poly, 'geoms', [label_poly]):
    xy = [((x - bx0) * s * k + pad * k, (y - by0) * s * k + pad * k) for x, y in poly.exterior.coords]
    md.polygon(xy, fill=255)
# shrink the mask by ~0.15 mm so the magenta cut line itself is trimmed off
from PIL import ImageFilter
mask = mask.filter(ImageFilter.MinFilter(5))
proof = Image.new('RGB', im.size, 'white')
proof.paste(im, (0, 0), mask)
proof = proof.crop((int(pad * k) - 40, int(pad * k) - 40, int((pad + trim_w) * k) + 40, int((pad + trim_h) * k) + 40))
proof.save(os.path.join(OUT, f'olife-sticker-{slug}-proof.png'))
if args.cut_png:
    cut = im.copy(); cut.putalpha(mask)
    cut.crop((int(pad * k), int(pad * k), int((pad + trim_w) * k), int((pad + trim_h) * k))).save(args.cut_png)

print(f'wrote {os.path.relpath(pdf_path, B.ROOT)} and the proof PNG')
print(f'die-cut size {trim_w / mm:.1f} x {trim_h / mm:.1f} mm, bleed {args.bleed_mm} mm, page {page_w / mm:.1f} x {page_h / mm:.1f} mm')
for role, (hx, v) in SWATCH.items():
    print(f'  {role:38s} {hx}  C{v[0]} M{v[1]} Y{v[2]} K{v[3]}  (total {sum(v)}%)')
