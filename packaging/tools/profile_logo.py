"""OLife profile logo: the tree, the OLife wordmark and the slogan (calligraphy 3a), for WhatsApp and Instagram.

  python3 tools/profile_logo.py
writes packaging/brand/profile/olife-profile-<colourway>.svg and .png (1080 x 1080 and 2048 x 2048), plus
olife-profile-preview.png showing each one as the apps crop it (a circle).

Everything sits inside the circle the apps show, with a margin, so nothing is cut off. All type is outlined.
"""
import os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B
import colorways as CW
import tree_art

OUT = os.path.join(B.ROOT, 'brand', 'profile')
os.makedirs(OUT, exist_ok=True)
S = 1000                                       # canvas, square
C = B.C


def svg():
    """In the base palette (recoloured per colourway afterwards)."""
    cx = S / 2
    # tree
    th = 330
    tw = tree_art.W * th / tree_art.H
    ty = 140
    tree = tree_art.svg(dict(dark=C['ink'], leaf=C['ink'], olive=tree_art.OLIVE, hl=C['paper'], carve=C['paper'],
                             ground=C['ink']), cx - tw / 2, ty, th, 'tree')
    # wordmark: logo_group is drawn in label units; its ink sits in x 430-764, y 153-409
    wx0, wy0, ww, wh = 430, 153, 334, 256
    ws = 370 / ww
    wy = ty + th + 22
    word = (f'<g transform="translate({cx - ww * ws / 2:.2f},{wy:.2f}) scale({ws:.4f}) translate({-wx0},{-wy0})">'
            f'{B.logo_group()}</g>')
    # slogan, straight, centred, with the gold diamond between the phrases
    size = 46
    sw = B.slogan_width(size)
    sy = wy + wh * ws + 70
    line = np.stack([np.linspace(cx - sw / 2, cx + sw / 2, 50), np.full(50, sy)], 1)
    ink, gold = B.slogan_on_curve(line, size)
    ring = (f'<circle cx="{cx}" cy="{cx}" r="452" fill="none" stroke="{C["gold"]}" stroke-width="3"/>'
            f'<circle cx="{cx}" cy="{cx}" r="440" fill="none" stroke="{C["gold"]}" stroke-width="1"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}">'
            f'<title>OLife</title><defs>{B.DEFS}</defs>'
            f'<rect width="{S}" height="{S}" fill="{C["paper"]}"/>{ring}{tree}{word}'
            f'<path d="{ink}" fill="{C["ink"]}"/><path d="{gold}" fill="{C["gold"]}"/></svg>')


EU = CW.ALL['eucalyptus'][2]
VARIANTS = [('eucalyptus', 'Eucalyptus', EU),
            ('cream', 'Cream', CW.palette('#F4EFE3', EU['ink'], EU['gold'])),
            ('olive-grove', 'Olive Grove', CW.ALL['olive-grove'][2])]


def main():
    env = dict(os.environ)
    env.setdefault('NODE_PATH', subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    base = svg()
    made = []
    for slug, name, pal in VARIANTS:
        s = CW.recolor(base, pal)
        p = os.path.join(OUT, f'olife-profile-{slug}')
        open(p + '.svg', 'w').write(s)
        for px in (1080, 2048):
            subprocess.run(['node', os.path.join(HERE, 'render.js'), p + '.svg', f'{p}-{px}.png', str(px / S)],
                           check=True, env=env)
        print('wrote', os.path.relpath(p, B.ROOT) + '.svg / -1080.png / -2048.png')
        made.append((name, f'{p}-1080.png'))
    # preview: each as the apps crop it
    D = 560; pad = 60
    sheet = Image.new('RGB', (pad + len(made) * (D + pad), D + 190), (245, 243, 238))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 28)
    for i, (name, p) in enumerate(made):
        im = Image.open(p).convert('RGB').resize((D, D), Image.LANCZOS)
        mask = Image.new('L', (D * 4, D * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, D * 4 - 1, D * 4 - 1), fill=255)
        mask = mask.resize((D, D), Image.LANCZOS)
        x = pad + i * (D + pad)
        sheet.paste(im, (x, pad), mask)
        d.text((x, pad + D + 30), name, fill=(60, 60, 55), font=font)
    sheet.save(os.path.join(OUT, 'olife-profile-preview.png'))
    print('wrote', os.path.relpath(os.path.join(OUT, 'olife-profile-preview.png'), B.ROOT))


if __name__ == '__main__':
    main()
