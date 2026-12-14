"""How many front and back stickers fit on a vinyl roll: real die shapes, nested, with bleed spacing.

  python3 tools/vinyl_layout.py [roll_width_mm ...]
Uses the cut-sticker images (print proofs) at 2 px/mm. Each sticker keeps its 2 mm bleed clear of its neighbours
(4 mm between cut lines) and the roll keeps a 15 mm margin each side for the printer's grip and the cutter's marks.
Columns alternate upright / turned 180°, slid up or down to interlock, which is how the printer will nest them.
Writes print/olife-vinyl-<width>.png (a 1 m length of roll) and prints the counts per running metre.
"""
import os, sys, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_dilation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
PX = 2                                  # px per mm
GAP = 2.0                               # bleed each side: 4 mm between cut lines
MARGIN = 15                             # mm each side of the roll
LEN = 1000                              # mm of roll shown


def shape(png, w_mm, h_mm):
    a = np.array(Image.open(png).convert('RGBA').resize((round(w_mm * PX), round(h_mm * PX)), Image.LANCZOS))[..., 3] > 40
    return a


def footprint(m):
    r = int(GAP * PX)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return binary_dilation(np.pad(m, r), structure=(xx ** 2 + yy ** 2) <= r * r)


def overlaps(A, B, dx, dy):
    """Do footprints A at (0,0) and B at (dx,dy) (px) overlap?"""
    h1, w1 = A.shape; h2, w2 = B.shape
    x0, y0 = max(0, dx), max(0, dy); x1, y1 = min(w1, dx + w2), min(h1, dy + h2)
    if x0 >= x1 or y0 >= y1:
        return False
    return (A[y0:y1, x0:x1] & B[y0 - dy:y1 - dy, x0 - dx:x1 - dx]).any()


def min_dx(A, B, dy, py):
    """Smallest x step for B (shifted dy) to the right of a column of A repeating every py."""
    for dx in range(0, A.shape[1] + 1):
        if not any(overlaps(A, B, dx, dy + k * py) for k in (-2, -1, 0, 1, 2)):
            return dx
    return A.shape[1]


def best_nest(S):
    """Columns: upright, turned, upright ... ; rows repeat every py. Returns (px per pair of columns, py, shift)."""
    F = footprint(S); R = F[::-1, ::-1]
    py = F.shape[0]                               # rows simply stacked (footprints touch)
    best = (2 * F.shape[1], 0, F.shape[1], F.shape[1])
    for dy in range(0, py, 4):
        d1 = min_dx(F, R, dy, py)                 # upright -> turned
        d2 = min_dx(R, F, -dy, py)                # turned -> upright
        if d1 + d2 < best[0]:
            best = (d1 + d2, dy, d1, d2)
    return F, R, py, best


def count(width_mm, F, R, py, nest):
    pair, dy, d1, d2 = nest
    usable = (width_mm - 2 * MARGIN) * PX
    cols, x, turn = [], 0, False
    while x + F.shape[1] <= usable:
        cols.append((x, turn))
        x += d1 if not turn else d2
        turn = not turn
    rows = int((LEN * PX) // py)
    return cols, rows


def main():
    widths = [float(w) for w in sys.argv[1:]] or [1270, 1370, 1520]
    S = os.path.join(ROOT, 'print')
    tmp = tempfile.mkdtemp()
    cut = os.path.join(tmp, 'front.png')
    subprocess.run([sys.executable, os.path.join(HERE, 'print_pdf.py'), 'eucalyptus', '--cut-png', cut],
                   check=True, capture_output=True)
    front = shape(cut, 75, 170)
    back = shape(os.path.join(S, 'olife-back-eucalyptus-proof.png'), 75, 169.1)
    art = {'front': Image.open(cut).convert('RGBA'),
           'back': Image.open(os.path.join(S, 'olife-back-eucalyptus-proof.png')).convert('RGBA')}
    res = {}
    for name, m in (('front', front), ('back', back)):
        F, R, py, nest = best_nest(m)
        res[name] = (F, R, py, nest)
        print(f'{name}: footprint {F.shape[1] / PX:.0f} x {F.shape[0] / PX:.0f} mm, nested column pitch '
              f'{nest[2] / PX:.1f} / {nest[3] / PX:.1f} mm (shift {nest[1] / PX:.0f} mm)')
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
    fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 24)
    for w in widths:
        out = {}
        for name in ('front', 'back'):
            F, R, py, nest = res[name]
            cols, rows = count(w, F, R, py, nest)
            out[name] = (cols, rows, len(cols) * rows)
        # picture: left half of the metre fronts, right half backs? -> two panels: all-front and all-back metres
        panels = []
        for name in ('front', 'back'):
            F, R, py, nest = res[name]
            cols, rows, n = out[name]
            k = 0.5                                       # draw at 1 px/mm
            im = Image.new('RGB', (int(w), LEN), (245, 245, 242))
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, MARGIN, LEN), fill=(225, 225, 220)); d.rectangle((w - MARGIN, 0, w, LEN), fill=(225, 225, 220))
            a = art[name]
            sm = a.resize((F.shape[1] // PX - int(2 * GAP), F.shape[0] // PX - int(2 * GAP)), Image.LANCZOS)
            smr = sm.rotate(180)
            for x, turn in cols:
                for r in range(-1, rows + 1):
                    y = r * py / PX + (nest[1] / PX if turn else 0)
                    if y + F.shape[0] / PX < 0 or y > LEN:
                        continue
                    im.paste(smr if turn else sm, (int(MARGIN + x / PX + GAP), int(y + GAP)), smr if turn else sm)
            panels.append((name, im, out[name]))
        pad = 60
        sheet = Image.new('RGB', (pad * 3 + 2 * int(w), LEN + 260), (233, 228, 218))
        d = ImageDraw.Draw(sheet)
        for i, (name, im, (cols, rows, n)) in enumerate(panels):
            X = pad + i * (int(w) + pad)
            n_real = round(len(cols) * LEN / (res[name][2] / PX))    # per running metre of a continuous roll
            out[name] = (cols, rows, n_real)
            sheet.paste(im, (X, 150))
            d.rectangle((X, 150, X + int(w) - 1, 150 + LEN - 1), outline=(150, 150, 140))
            d.text((X, 40), f'{name.upper()}: {n_real} per metre', fill=(40, 50, 44), font=font)
            d.text((X, 92), f'{len(cols)} across, {int(w)} mm wide roll, 1 m long', fill=(90, 90, 80), font=fs)
        d.text((pad, LEN + 175), f'Grey bands: {MARGIN} mm roll margins. 4 mm between cut lines (2 mm bleed each). '
               f'Drawn at 1 px = 1 mm.', fill=(90, 90, 80), font=fs)
        p = os.path.join(S, f'olife-vinyl-{int(w)}.png')
        sheet.save(p)
        f, b = out['front'][2], out['back'][2]
        print(f'{int(w)} mm roll, per metre: {f} fronts or {b} backs; '
              f'{min(f, b) and round(1 / (1 / f + 1 / b), 1)} front+back sets; wrote {os.path.relpath(p, ROOT)}')


if __name__ == '__main__':
    main()
