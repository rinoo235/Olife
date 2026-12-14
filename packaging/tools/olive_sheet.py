"""Sheet: back label A with the OLife tree, its olives in three golds (full label + close-up of the pool each).

  for c in '#D8BC7E' '#B48A3C' '#C9967A'; do python3 tools/back_river.py eucalyptus a --tree --olives "$c"; done
  python3 tools/olive_sheet.py
"""
import os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import colorways as CW
OUT = os.path.join(HERE, '..', 'back')
GOLDS = [('d8bc7e', 'Champagne gold', '#D8BC7E'), ('b48a3c', 'Antique gold', '#B48A3C'), ('c9967a', 'Rose gold', '#C9967A')]
# or: python3 tools/olive_sheet.py greens '#8E9F4E:Olive green' '#A9B56C:Sage olive' '#C2C98E:Pale pistachio'
TAG, TITLE = 'golden-olives', 'golden olives, three golds'
if len(sys.argv) > 2:
    TAG = sys.argv[1] + '-olives'; TITLE = sys.argv[1] + ' olives'
    GOLDS = [(a.split(':')[0].strip('#').lower(), a.split(':')[1], a.split(':')[0]) for a in sys.argv[2:]]
PX, gap, top = 9, 80, 200
cards = []
for code, name, hx in GOLDS:
    im = Image.open(os.path.join(OUT, f'river-a-eucalyptus-tree-olives-{code}.png')).convert('RGBA')
    s = 79 * PX / im.width
    full = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    z = im.crop((1530, 2360, 2130, 2960)).resize((full.width, full.width), Image.LANCZOS)
    zb = Image.new('RGBA', z.size, '#1B2620'); zb.alpha_composite(z)
    cards.append((name, hx, full, zb))
fw = cards[0][2].width
H = top + cards[0][2].height + 30 + fw + 170
out = Image.new('RGB', (gap + len(cards) * (fw + gap), H), '#16201B')
d = ImageDraw.Draw(out)
d.text((gap, 60), f'OLife — back label A with the tree · {TITLE}',
       font=CW.pil_font('cormorant-garamond-latin-600-italic.woff2', 72), fill='#E6DFC9')
nf, sf = CW.pil_font('inter-latin-500-normal.woff2', 34), CW.pil_font('inter-latin-400-normal.woff2', 24)
x = gap
for name, hx, full, zb in cards:
    out.paste(full, (x, top), full)
    y = top + full.height + 30
    out.paste(zb, (x, y), zb)
    y += zb.height + 30
    d.ellipse((x, y + 4, x + 30, y + 34), fill=hx)
    d.text((x + 44, y), name, font=nf, fill='#E6DFC9')
    d.text((x + 44, y + 50), f'{hx}  ·  ink outline', font=sf, fill='#9FA89B')
    x += fw + gap
p = os.path.join(OUT, f'olife-back-a-tree-{TAG}-eucalyptus.png')
out.save(p); print('wrote', p, out.size)
