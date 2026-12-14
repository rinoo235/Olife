"""Alternative colourways of the die-cut label, shown flat (no bottle).

  python3 tools/build.py && python3 tools/colorways.py
writes colorways/<name>.svg + .png for each colourway, plus one comparison sheet per set:
colorways/olife-colorways.png, olife-colorways-soft.png and olife-colorways-soft-2.png
(muted light papers, like Sage Mist).
"""
import os, re, subprocess, tempfile
from io import BytesIO
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
OUT = os.path.join(ROOT, 'colorways')
os.makedirs(OUT, exist_ok=True)

def hx(c): return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
def mix(a, b, t):
    a, b = hx(a), hx(b)
    return '#%02X%02X%02X' % tuple(round(x + (y - x) * t) for x, y in zip(a, b))

# colour families used by build.py, by role
BASE = dict(
    paper_hi='#F1E8D5', paper='#ECE2CD', paper_lo='#E2D5BC', rim='#FBF6EA',
    ink='#3B3C22', leaf='#3F4024', leaf_a='#3A3B20', leaf_b='#4C4C2C', vein='#C9C39A',
    gold_hi='#DCBE7C', gold='#C4A158', gold_mid='#C9AA68', gold_lo='#A8853A',
    drop_a='#9E8040', drop_b='#B99A57', drop_c='#CDB173',
)

def palette(paper, ink, gold, leaf=None, vein=None, drop=None):
    leaf = leaf or ink
    drop = drop or gold
    return dict(
        paper_hi=mix(paper, '#FFFFFF', .12), paper=paper, paper_lo=mix(paper, '#000000', .06),
        rim=mix(paper, '#FFFFFF', .4),
        ink=ink, leaf=leaf, leaf_a=mix(leaf, '#000000', .08), leaf_b=mix(leaf, '#FFFFFF', .1),
        vein=vein or mix(leaf, paper, .55),
        gold_hi=mix(gold, '#FFFFFF', .3), gold=gold, gold_mid=mix(gold, '#FFFFFF', .08),
        gold_lo=mix(gold, '#000000', .18),
        drop_a=mix(drop, '#000000', .2), drop_b=drop, drop_c=mix(drop, '#FFFFFF', .2),
    )

COLORWAYS = [
    ('noir-gold',        'Noir & Gold',          palette('#1D1D19', '#D9BE84', '#C9A35A', vein='#7A6A45')),
    ('olive-grove',      'Olive Grove',          palette('#3D4127', '#EFE5CF', '#CDAE6A', vein='#8E8B66')),
    ('sage-mist',        'Sage Mist',            palette('#CDD1B6', '#2E3520', '#A88A48', drop='#B4924C')),
    ('sinai-terracotta', 'Sinai Terracotta',     palette('#B8613F', '#F6EBD8', '#F0D39A', drop='#F0CF8A', vein='#D9A285')),
    ('ivory-emerald',    'Ivory & Emerald',      palette('#FAF7F0', '#1E4A37', '#B8924A', vein='#8FB0A0')),
]

# soft set: muted light papers with deep ink and antique gold, in the Sage Mist family
SOFT = [
    ('dusty-rose',     'Dusty Rose',     palette('#E3CFC6', '#4A2E2A', '#A6824A')),
    ('desert-sand',    'Desert Sand',    palette('#E2D2B4', '#43361F', '#9E7C3A')),
    ('powder-blue',    'Powder Blue',    palette('#C9D4D8', '#22384A', '#A08750')),
    ('lavender-haze',  'Lavender Haze',  palette('#D6D0DE', '#3A3050', '#A3864E')),
    ('pistachio',      'Pistachio',      palette('#D8DEB5', '#34441B', '#A1853F')),
    ('apricot-clay',   'Apricot Clay',   palette('#EDCDB2', '#5A321E', '#A2763A')),
    ('stone-grey',     'Stone Grey',     palette('#D4D1C9', '#2B2B27', '#A4874C')),
]

# soft set, part two
SOFT2 = [
    ('eucalyptus',     'Eucalyptus',     palette('#C4D2C6', '#1F3B2E', '#9E844A')),
    ('seafoam',        'Seafoam',        palette('#C6DCD6', '#1C4440', '#A0874E')),
    ('butter-cream',   'Butter Cream',   palette('#EFE3B8', '#3F3A1C', '#A0803A')),
    ('dusty-coral',    'Dusty Coral',    palette('#E6C2B6', '#5B2B25', '#A27A44')),
    ('mauve',          'Mauve',          palette('#D9C3CC', '#4A2A3A', '#A2814C')),
    ('fog-blue',       'Fog Blue',       palette('#CFD5DD', '#2A3440', '#A2874E')),
    ('oat-linen',      'Oat Linen',      palette('#E4DCCB', '#3A3328', '#A08244')),
    ('matcha',         'Matcha',         palette('#CBD4A4', '#2F3D14', '#9C803A')),
]

# made on request for the comparison: a warm grey with a green undertone
EXTRA = [
    ('stone-green',    'Stone Green',    palette('#CDD0C1', '#2C3624', '#A2864A')),
]
ALL = {slug: (slug, name, pal) for slug, name, pal in COLORWAYS + SOFT + SOFT2 + EXTRA}

# ---------------------------------------------------------------- label artwork, die-cut, no board
svg0 = open(os.path.join(ROOT, 'olife-label.svg')).read()
svg0 = re.sub(r'<rect width="\d+" height="\d+" fill="(url\(#boardGrad\)|#000)"[^>]*/>\n', '', svg0)
LX, LY, LW, LH = 140, 100, 816, 1150
svg0 = re.sub(r'viewBox="[^"]+" width="\d+" height="\d+"',
              f'viewBox="{LX} {LY} {LW} {LH}" width="{LW}" height="{LH}"', svg0, count=1)
svg0 = svg0.replace('flood-opacity=".55"', 'flood-opacity=".28"').replace('flood-opacity=".45"', 'flood-opacity=".25"')

def recolor(svg, pal):
    for role, old in BASE.items():
        svg = re.sub(re.escape(old), pal[role], svg, flags=re.I)
    return svg

env = dict(os.environ)
env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())

def render_set(colorways):
    pngs = []
    for slug, name, pal in colorways:
        svg = recolor(svg0, pal).replace('OLife — Extra Virgin Olive Oil label', f'OLife label — {name}')
        p_svg, p_png = os.path.join(OUT, f'{slug}.svg'), os.path.join(OUT, f'{slug}.png')
        open(p_svg, 'w').write(svg)
        subprocess.run(['node', os.path.join(HERE, 'render.js'), p_svg, p_png, '2', '1'], check=True, env=env)
        pngs.append((name, pal, p_png))
        print('wrote', slug)
    return pngs

def pil_font(woff2, size):
    f = TTFont(os.path.join(ROOT, 'fonts', woff2)); f.flavor = None
    b = BytesIO(); f.save(b); b.seek(0)
    return ImageFont.truetype(b, size)

def sheet(pngs, title, out_name, per_row=5, out_dir=OUT):
    cell_w, cell_h, pad, cap = 820, 1220, 70, 170
    rows = (len(pngs) + per_row - 1) // per_row
    cols = min(per_row, len(pngs))
    img = Image.new('RGB', (pad + cols * (cell_w + pad), 190 + rows * (cell_h + cap)), '#E9E5DD')
    d = ImageDraw.Draw(img)
    title_f = pil_font('cormorant-garamond-latin-600-italic.woff2', 76)
    name_f = pil_font('inter-latin-500-normal.woff2', 34)
    hex_f = pil_font('inter-latin-400-normal.woff2', 22)
    d.text((pad, 60), title, font=title_f, fill='#2E2F1E')
    for i, (name, pal, p) in enumerate(pngs):
        r, c = divmod(i, per_row)
        n_in_row = min(per_row, len(pngs) - r * per_row)
        off = (cols - n_in_row) * (cell_w + pad) // 2          # centre a short last row
        cx = pad + off + c * (cell_w + pad)
        y = 190 + r * (cell_h + cap)
        im = Image.open(p).convert('RGBA')
        im.thumbnail((cell_w, cell_h - 40), Image.LANCZOS)
        img.paste(im, (cx + (cell_w - im.width) // 2, y), im)
        ty = y + im.height + 30
        d.text((cx, ty), f'{i + 1:02d}  {name}', font=name_f, fill='#2E2F1E')
        for k, role in enumerate(('paper', 'ink', 'gold')):
            sx = cx + k * 230
            d.rounded_rectangle((sx, ty + 62, sx + 40, ty + 102), 8, fill=pal[role], outline='#00000022')
            d.text((sx + 52, ty + 70), f'{role.capitalize()} {pal[role]}', font=hex_f, fill='#5A5A4A')
    img.save(os.path.join(out_dir, out_name))
    print('wrote', out_name, img.size)

if __name__ == '__main__':
    sheet(render_set(COLORWAYS), 'OLife — label colourways', 'olife-colorways.png')
    sheet(render_set(SOFT), 'OLife — soft colourways', 'olife-colorways-soft.png', per_row=4)
    sheet(render_set(SOFT2), 'OLife — soft colourways II', 'olife-colorways-soft-2.png', per_row=4)
    render_set(EXTRA)
