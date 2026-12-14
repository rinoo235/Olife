"""Export the OLife tree (tools/tree.json, from the client's logo artwork via extract_tree.py) as standalone brand files in packaging/brand/.

  python3 tools/extract_tree.py && python3 tools/brand_tree.py

Writes olife-tree-<variant>.svg (vector, transparent) and .png (2000 px high, transparent) for each colour variant,
and olife-tree-sheet.png showing them on light and dark grounds.
"""
import os, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'brand')
import sys
sys.path.insert(0, HERE)
import tree_art
INK, CREAM, GOLD, OLIVE, PAPER, DARKBG = '#1F3B2E', '#EFE5CF', '#9E844A', '#8E9F4E', '#C4D2C6', '#3D4127'
GOLD_LT = '#CDAE6A'                                    # the Olive Grove gold, for dark grounds
VARIANTS = [  # name, palette, ground colour the carved lines show (transparent files: the card colour they go on)
    ('main', dict(dark=INK, leaf=INK, olive=OLIVE, hl=PAPER, carve=PAPER, ground=INK), PAPER),   # on the labels
    ('main-cream', dict(dark=INK, leaf=INK, olive=OLIVE, hl='#F4EFE3', carve='#F4EFE3', ground=INK), '#F4EFE3'),
    ('sticker', dict(dark=INK, leaf=GOLD, olive=OLIVE, hl=PAPER, carve=PAPER, ground=GOLD), PAPER),
    ('sticker-cream', dict(dark=INK, leaf=GOLD, olive=OLIVE, hl=CREAM, carve=CREAM, ground=GOLD), '#F4EFE3'),
    ('sticker-dark', dict(dark=CREAM, leaf=GOLD_LT, olive=OLIVE, hl=DARKBG, carve=DARKBG, ground=GOLD_LT), DARKBG),
    ('green-leaves', dict(dark=INK, leaf=OLIVE, olive=GOLD, hl=PAPER, carve=PAPER, ground=GOLD), PAPER),
    ('ink', dict(dark=INK, leaf=INK, olive=INK, hl=PAPER, carve=PAPER, ground=INK), PAPER),
    ('main-dark', dict(dark=CREAM, leaf=CREAM, olive=OLIVE, hl=DARKBG, carve=DARKBG, ground=CREAM), DARKBG),
    ('gold', dict(dark=GOLD, leaf=GOLD, olive=GOLD, hl='#F4EFE3', carve='#F4EFE3', ground=GOLD), '#F4EFE3'),
]
w, h = tree_art.W, tree_art.H


def svg(pal, bg=None):
    pad = 40
    back = f'<rect x="{-pad}" y="{-pad}" width="{w + 2 * pad:.0f}" height="{h + 2 * pad}" fill="{bg}"/>' if bg else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-pad} {w + 2 * pad:.0f} {h + 2 * pad}" '
            f'width="{w + 2 * pad:.0f}" height="{h + 2 * pad}"><title>OLife tree</title>{back}{tree_art.svg(pal)}</svg>')




env = dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
for name, pal, _ in VARIANTS:
    p = os.path.join(OUT, f'olife-tree-{name}.svg')
    open(p, 'w').write(svg(pal))
    subprocess.run(['node', os.path.join(HERE, 'render.js'), p, p[:-4] + '.png', '1.86', 'transparent'], check=True, env=env)
    print('wrote', os.path.basename(p))

from PIL import Image, ImageDraw, ImageFont
tiles = [(n, bg) for n, _, bg in VARIANTS]
S = 520
rows = (len(tiles) + 2) // 3
sheet = Image.new('RGB', (S * 3 + 80, rows * (S + 40) + 40), (27, 38, 32))
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 26)
d = ImageDraw.Draw(sheet)
for i, (name, bg) in enumerate(tiles):
    x, y = 20 + (i % 3) * (S + 20), 20 + (i // 3) * (S + 40)
    tile = Image.new('RGBA', (S, S), bg)
    im = Image.open(os.path.join(OUT, f'olife-tree-{name}.png')).convert('RGBA')
    im.thumbnail((S - 80, S - 80), Image.LANCZOS)
    tile.alpha_composite(im, ((S - im.width) // 2, (S - im.height) // 2))
    sheet.paste(tile.convert('RGB'), (x, y))
    d.text((x, y + S + 6), f'olife-tree-{name}', fill=(230, 222, 200), font=font)
sheet.save(os.path.join(OUT, 'olife-tree-sheet.png'))
print('wrote olife-tree-sheet.png', sheet.size)
