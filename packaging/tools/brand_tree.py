"""Export the OLife tree (tools/tree.json, drawn by draw_tree.py) as standalone brand files in packaging/brand/.

  python3 tools/draw_tree.py && python3 tools/brand_tree.py

Writes olife-tree-<variant>.svg (vector, transparent) and .png (2000 px high, transparent) for each colour variant,
and olife-tree-sheet.png showing them on light and dark grounds.
"""
import os, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'brand')
os.makedirs(OUT, exist_ok=True)
T = json.load(open(os.path.join(HERE, 'tree.json')))
INK, CREAM, GOLD, OLIVE = '#1F3B2E', '#EFE5CF', '#9E844A', '#8E9F4E'
VARIANTS = [  # name, tree colour, olive fill (None: olives cut out in the tree colour's silhouette)
    ('ink-olives', INK, OLIVE), ('ink', INK, INK), ('cream-olives', CREAM, OLIVE),
    ('cream', CREAM, CREAM), ('gold', GOLD, GOLD), ('black', '#000000', '#000000'),
]
w, h, r = T['w'], T['h'], T['olive_r'] * 1.9


def svg(tree, olive, bg=None):
    ol = ''.join(f'<ellipse cx="{x}" cy="{y}" rx="{r * .8:.1f}" ry="{r:.1f}" transform="rotate({a} {x} {y})" '
                 f'fill="{olive}" stroke="{tree}" stroke-width="5"/>' for x, y, a in T['olives'])
    pad = 40
    back = f'<rect x="{-pad}" y="{-pad}" width="{w + 2 * pad:.0f}" height="{h + 2 * pad}" fill="{bg}"/>' if bg else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-pad} {w + 2 * pad:.0f} {h + 2 * pad}" '
            f'width="{w + 2 * pad:.0f}" height="{h + 2 * pad}"><title>OLife tree</title>{back}'
            f'<path d="{T["d"]}" fill="{tree}" fill-rule="evenodd"/>{ol}</svg>')


env = dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
for name, tree, olive in VARIANTS:
    p = os.path.join(OUT, f'olife-tree-{name}.svg')
    open(p, 'w').write(svg(tree, olive))
    subprocess.run(['node', os.path.join(HERE, 'render.js'), p, p[:-4] + '.png', '1.86', 'transparent'], check=True, env=env)
    print('wrote', os.path.basename(p))

from PIL import Image, ImageDraw, ImageFont
tiles = [('ink-olives', '#C4D2C6'), ('ink', '#F4EFE3'), ('gold', '#F4EFE3'),
         ('cream-olives', '#3D4127'), ('cream', INK), ('black', '#FFFFFF')]
S = 520
sheet = Image.new('RGB', (S * 3 + 80, S * 2 + 120), (27, 38, 32))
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
