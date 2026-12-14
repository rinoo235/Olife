"""Side-by-side comparison of chosen colourways: flat, and on the client's bottle.

  python3 tools/compare.py eucalyptus dusty-coral ...
writes compare/olife-compare-flat.png and compare/olife-compare-bottle.png
(plus compare/bottle-<slug>.png for each colourway).
"""
import os, subprocess, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colorways as cw

DEFAULT = ['eucalyptus', 'dusty-coral', 'dusty-rose', 'apricot-clay',
           'stone-grey', 'stone-green', 'sage-mist', 'olive-grove']
slugs = sys.argv[1:] or DEFAULT
OUT = os.path.join(cw.ROOT, 'compare')
os.makedirs(OUT, exist_ok=True)

chosen = [cw.ALL[s] for s in slugs]
pngs = cw.render_set(chosen)
cw.sheet(pngs, 'OLife — colourway comparison', 'olife-compare-flat.png', per_row=4, out_dir=OUT)

# on the bottle
shots = []
for slug, name, pal in chosen:
    out = os.path.join(OUT, f'bottle-{slug}.png')
    subprocess.run([sys.executable, os.path.join(cw.HERE, 'bottle.py'),
                    os.path.join(cw.OUT, f'{slug}.svg'), out], check=True)
    shots.append((name, pal, out))

CROP = (600, 300, 1760, 3190)                      # the bottle, cap to base, in the 2x photo
cw_, ch_ = CROP[2] - CROP[0], CROP[3] - CROP[1]
cell_w, cell_h, pad, cap = 700, int(700 * ch_ / cw_), 50, 150
per_row = 4
rows = (len(shots) + per_row - 1) // per_row
img = Image.new('RGB', (pad + per_row * (cell_w + pad), 190 + rows * (cell_h + cap)), '#E9E5DD')
d = ImageDraw.Draw(img)
d.text((pad, 60), 'OLife — colourways on the bottle', font=cw.pil_font('cormorant-garamond-latin-600-italic.woff2', 76), fill='#2E2F1E')
name_f = cw.pil_font('inter-latin-500-normal.woff2', 32)
hex_f = cw.pil_font('inter-latin-400-normal.woff2', 21)
for i, (name, pal, p) in enumerate(shots):
    r, c = divmod(i, per_row)
    x, y = pad + c * (cell_w + pad), 190 + r * (cell_h + cap)
    im = Image.open(p).convert('RGB').crop(CROP).resize((cell_w, cell_h), Image.LANCZOS)
    img.paste(im, (x, y))
    d.text((x, y + cell_h + 22), f'{i + 1:02d}  {name}', font=name_f, fill='#2E2F1E')
    for k, role in enumerate(('paper', 'ink', 'gold')):
        sx = x + k * 225
        d.rounded_rectangle((sx, y + cell_h + 76, sx + 36, y + cell_h + 112), 7, fill=pal[role], outline='#00000022')
        d.text((sx + 46, y + cell_h + 83), f'{role.capitalize()} {pal[role]}', font=hex_f, fill='#5A5A4A')
img.save(os.path.join(OUT, 'olife-compare-bottle.png'))
print('wrote compare/olife-compare-bottle.png', img.size)
