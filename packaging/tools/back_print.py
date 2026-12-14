"""Print-ready CMYK PDF of a back label, to the same specs as the front (print_pdf.py).

Called by back_river.py with --print. The label is designed in units of 0.1 mm.
* Vector: Chromium prints the SVG to PDF, then every colour operator is rewritten to DeviceCMYK with the same
  sRGB -> ISO Coated v2 300% (FOGRA39) relative-colorimetric transform as the front, so the builds match exactly. Gold foil gradients are flattened to the flat gold used on the front, and translucent
  strokes are pre-blended into solid colours, so there is no transparency.
* The ground colour runs 2 mm past the cut (bleed). TrimBox is the die-cut's bounding box.
* The cut line (every piece of the die, the floating medallion included) is a separate spot colour "CutContour"
  (100% magenta preview), 0.25 pt, overprinting. Crop marks in K only, outside the bleed.
"""
import os, re, subprocess, tempfile
import pikepdf
from reportlab.pdfgen import canvas
from reportlab.lib.colors import CMYKColor, CMYKColorSep
from reportlab.lib.units import mm
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ICC = '/usr/share/color/icc/ISOcoated_v2_300_eci.icc'
BLEED, SLUG_MM = 2.0, 7.0
U = 0.1                                             # mm per design unit


def _mix(a, b, t):                                  # a over ... : (1 - t) * a + t * b
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x * (1 - t) + y * t):02X}' for x, y in zip(a, b))


def flatten(svg, pal):
    """No gradients, no transparency: flat gold, solid pre-blended tints over the ground colour."""
    for gid, col in (('goldFoil', pal['gold']), ('goldLine', pal['gold']), ('dropGrad', pal['gold']),
                     ('oliveGrad', '#8F8644'), ('leafGrad', pal['ink'])):
        svg = svg.replace(f'url(#{gid})', col)
    def blend(m):
        tag = m.group(0)
        for attr in ('stroke', 'fill'):
            op = re.search(rf'{attr}-opacity="([\d.]+)"', tag) or re.search(r'\sopacity="([\d.]+)"', tag)
            col = re.search(rf'\s{attr}="(#[0-9A-Fa-f]{{6}})"', tag)
            if op and col:
                tag = tag.replace(col.group(0), f' {attr}="{_mix(pal["paper"], col.group(1), float(op.group(1)))}"')
        return re.sub(r'\s(?:stroke-|fill-)?opacity="[\d.]+"', '', tag)
    return re.sub(r'<(?:path|circle|ellipse|rect)\b[^>]*opacity="[^"]*"[^>]*>', blend, svg)


from PIL import ImageCms
_T = ImageCms.buildTransform(ImageCms.createProfile('sRGB'), ImageCms.getOpenProfile(ICC), 'RGB', 'CMYK',
                             renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
SWATCH = {}


def cmyk_of(r, g, b):
    """Whole-percent CMYK of an sRGB colour (0-1 floats), as print_pdf.py computes it."""
    key = tuple(round(v * 255) for v in (r, g, b))
    if key not in SWATCH:
        im = Image.new('RGB', (1, 1), key)
        SWATCH[key] = tuple(round(v / 255 * 100) for v in ImageCms.applyTransform(im, _T).getpixel((0, 0)))
    return SWATCH[key]


def to_cmyk(src, dst):
    """Rewrite every RGB fill/stroke colour in the page and its forms to DeviceCMYK. Refuses gradients, images and
    transparency, which the flattened label must not contain."""
    pdf = pikepdf.open(src)
    seen = set()
    def fix(obj):
        if obj.objgen in seen and obj.objgen != (0, 0):
            return
        seen.add(obj.objgen)
        out = []
        for operands, op in pikepdf.parse_content_stream(obj):
            o = str(op)
            if o in ('rg', 'RG'):
                c = cmyk_of(*(float(v) for v in operands))
                out.append(([v / 100 for v in c], pikepdf.Operator('k' if o == 'rg' else 'K')))
            elif o in ('g', 'G'):
                c = cmyk_of(*(float(operands[0]),) * 3)
                out.append(([v / 100 for v in c], pikepdf.Operator('k' if o == 'g' else 'K')))
            elif o in ('sh', 'BI', 'cs', 'CS', 'sc', 'scn', 'SC', 'SCN'):
                raise SystemExit(f'back_print: unexpected colour operator {o} (gradient or pattern left in the label)')
            else:
                out.append((operands, op))
        data = pikepdf.unparse_content_stream(out)
        if isinstance(obj, pikepdf.Page):
            obj.obj.Contents = pdf.make_stream(data)
        else:
            obj.write(data)
        res = obj.obj.get('/Resources') if isinstance(obj, pikepdf.Page) else obj.get('/Resources')
        if res is not None:
            for gsd in (res.get('/ExtGState') or {}).values():
                for k in ('/ca', '/CA'):
                    if k in gsd and float(gsd[k]) < 1:
                        raise SystemExit('back_print: transparency left in the label')
                if '/SMask' in gsd and gsd.SMask != pikepdf.Name.None_:
                    raise SystemExit('back_print: soft mask left in the label')
            for x in (res.get('/XObject') or {}).values():
                if x.get('/Subtype') == '/Image':
                    raise SystemExit('back_print: image in the label')
                fix(x)
    fix(pdf.pages[0])
    pdf.save(dst)


def ring_d(coords, ox, oy):
    pts = list(coords)
    return [((x - ox) * U * mm, (y - oy) * U * mm) for x, y in pts]


def make(svg_print, die, pal, out_pdf, proof_png):
    """svg_print: the label SVG whose viewBox already includes bleed and slug, i.e. starts at
    (die.bounds[0] - (BLEED + SLUG_MM) / U, die.bounds[1] - ...). die: shapely geometry of the cut, design units."""
    bx0, by0, bx1, by1 = die.bounds
    pad_u = (BLEED + SLUG_MM) / U
    ox, oy = bx0 - pad_u, by0 - pad_u
    pw_mm, ph_mm = (bx1 - bx0) * U + 2 * (BLEED + SLUG_MM), (by1 - by0) * U + 2 * (BLEED + SLUG_MM)
    tmp = tempfile.mkdtemp()
    svg_p, rgb_pdf, cmyk_pdf, ovl = (os.path.join(tmp, n) for n in ('b.svg', 'rgb.pdf', 'cmyk.pdf', 'ovl.pdf'))
    open(svg_p, 'w').write(flatten(svg_print, pal))
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    subprocess.run(['node', os.path.join(HERE, 'svg2pdf.js'), svg_p, rgb_pdf, f'{pw_mm:.3f}', f'{ph_mm:.3f}'],
                   check=True, env=env)
    to_cmyk(rgb_pdf, cmyk_pdf)
    # overlay: CutContour spot line + crop marks (reportlab, y up)
    W, H = pw_mm * mm, ph_mm * mm
    c = canvas.Canvas(ovl, pagesize=(W, H))
    cut = CMYKColorSep(0, 1, 0, 0, spotName='CutContour', density=1)
    c.setStrokeOverprint(True); c.setStrokeColor(cut); c.setLineWidth(0.25); c.setLineJoin(1)
    for poly in getattr(die, 'geoms', [die]):
        for r in [poly.exterior] + list(poly.interiors):
            pts = ring_d(r.coords, ox, oy)
            p = c.beginPath(); p.moveTo(pts[0][0], H - pts[0][1])
            for x, y in pts[1:]:
                p.lineTo(x, H - y)
            p.close(); c.drawPath(p, stroke=1, fill=0)
    c.setStrokeOverprint(False)
    c.setStrokeColor(CMYKColor(0, 0, 0, 1)); c.setLineWidth(0.25)
    pad = (BLEED + SLUG_MM) * mm; tw, th = (bx1 - bx0) * U * mm, (by1 - by0) * U * mm
    off, ln = BLEED * mm + 1 * mm, 3 * mm
    for x, y, dx, dy in [(pad, pad, -1, -1), (pad + tw, pad, 1, -1), (pad, pad + th, -1, 1), (pad + tw, pad + th, 1, 1)]:
        c.line(x + dx * off, y, x + dx * (off + ln), y)
        c.line(x, y + dy * off, x, y + dy * (off + ln))
    c.showPage(); c.save()
    pdf = pikepdf.open(cmyk_pdf)
    src = pikepdf.open(ovl)
    pdf.pages.append(src.pages[0])
    pg = pdf.pages[0]
    pg.add_overlay(pdf.pages[1])
    del pdf.pages[1]
    bl = BLEED * mm
    pg.obj.MediaBox = pikepdf.Array([0, 0, W, H])
    pg.obj.TrimBox = pikepdf.Array([pad, pad, pad + tw, pad + th])
    pg.obj.BleedBox = pikepdf.Array([pad - bl, pad - bl, pad + tw + bl, pad + th + bl])
    icc = pikepdf.Stream(pdf, open(ICC, 'rb').read()); icc.N = 4
    pdf.Root.OutputIntents = pikepdf.Array([pikepdf.Dictionary(
        Type=pikepdf.Name.OutputIntent, S=pikepdf.Name.GTS_PDFX, OutputConditionIdentifier='FOGRA39',
        RegistryName='http://www.color.org', Info='ISO Coated v2 300% (ECI)', DestOutputProfile=icc)])
    pdf.docinfo['/Title'] = os.path.basename(out_pdf)[:-4]
    pdf.save(out_pdf)
    # proof: as it looks once cut
    base = os.path.join(tmp, 'p')
    subprocess.run(['pdftoppm', '-r', '400', '-png', '-singlefile', out_pdf, base], check=True)
    im = Image.open(base + '.png').convert('RGB')
    k = im.width / W
    mask = Image.new('L', im.size, 0); md = ImageDraw.Draw(mask)
    for poly in getattr(die, 'geoms', [die]):
        md.polygon([(x * k, y * k) for x, y in ring_d(poly.exterior.coords, ox, oy)], fill=255)
        for r in poly.interiors:
            md.polygon([(x * k, y * k) for x, y in ring_d(r.coords, ox, oy)], fill=0)
    mask = mask.filter(ImageFilter.MinFilter(5))
    proof = Image.new('RGBA', im.size, (0, 0, 0, 0)); proof.paste(im, (0, 0), mask)
    proof.crop((int(pad * k), int(pad * k), int((pad + tw) * k), int((pad + th) * k))).save(proof_png)
    return tw / mm, th / mm, pw_mm, ph_mm
