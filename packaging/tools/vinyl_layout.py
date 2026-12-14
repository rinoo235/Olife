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


def sheet(w_mm, h_mm, margin=5, out=None):
    """Whole stickers on a fixed sheet: fronts only, backs only, and the best equal front+back mix
    (front columns on the left, back columns on the right)."""
    global MARGIN, LEN
    MARGIN, LEN = margin, h_mm
    tmp = tempfile.mkdtemp(); cut = os.path.join(tmp, 'front.png')
    subprocess.run([sys.executable, os.path.join(HERE, 'print_pdf.py'), 'eucalyptus', '--cut-png', cut],
                   check=True, capture_output=True)
    S = os.path.join(ROOT, 'print')
    shapes = {'front': shape(cut, 75, 170), 'back': shape(os.path.join(S, 'olife-back-eucalyptus-proof.png'), 75, 169.1)}
    art = {'front': Image.open(cut).convert('RGBA'), 'back': Image.open(os.path.join(S, 'olife-back-eucalyptus-proof.png')).convert('RGBA')}
    nests = {k: best_nest(m) for k, m in shapes.items()}
    usable_h = (h_mm - 2 * margin) * PX

    def place(name, x0, x1):
        """Positions (x px, y px, turned) of whole stickers of one kind between x0 and x1 (px, usable area)."""
        F, R, py, (pair, dy, d1, d2) = nests[name]
        pos, x, turn = [], x0, False
        while x + F.shape[1] <= x1:
            off = dy if turn else 0
            r = 0
            while off + r * py + F.shape[0] <= usable_h:
                pos.append((x, off + r * py, turn)); r += 1
            x += d1 if not turn else d2
            turn = not turn
        return pos

    W = (w_mm - 2 * margin) * PX
    res = {'front': place('front', 0, W), 'back': place('back', 0, W)}
    best = None
    for split in range(0, int(W) + 1, 2):
        f = place('front', 0, split)
        if not f:
            continue
        fx = max(x for x, y, t in f) + nests['front'][0].shape[1]
        b = place('back', fx, W)
        if best is None or min(len(f), len(b)) > min(len(best[0]), len(best[1])):
            best = (f, b)
    res['mixed'] = best
    if out:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
        fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
        K = 1.6                                           # px per mm in the picture
        panels = [('Fronts only', [('front', p) for p in res['front']]),
                  ('Backs only', [('back', p) for p in res['back']]),
                  ('Front + back sets', [('front', p) for p in best[0]] + [('back', p) for p in best[1]])]
        pw, ph = int(w_mm * K), int(h_mm * K); pad = 60
        sh = Image.new('RGB', (pad + 3 * (pw + pad), ph + 230), (233, 228, 218)); d = ImageDraw.Draw(sh)
        for i, (title, items) in enumerate(panels):
            im = Image.new('RGB', (pw, ph), (250, 250, 247))
            for name, (x, y, t) in items:
                F = nests[name][0]
                a = art[name].resize((int((F.shape[1] / PX - 2 * GAP) * K), int((F.shape[0] / PX - 2 * GAP) * K)), Image.LANCZOS)
                if t:
                    a = a.rotate(180)
                im.paste(a, (int((margin + x / PX + GAP) * K), int((margin + y / PX + GAP) * K)), a)
            X = pad + i * (pw + pad)
            sh.paste(im, (X, 140)); d.rectangle((X, 140, X + pw - 1, 140 + ph - 1), outline=(150, 150, 140))
            nf = sum(1 for n, _ in items if n == 'front'); nb = len(items) - nf
            label = f'{nf} fronts' if nb == 0 else f'{nb} backs' if nf == 0 else f'{nf} fronts + {nb} backs'
            d.text((X, 40), title, fill=(40, 50, 44), font=font); d.text((X, 88), label, fill=(90, 90, 80), font=fs)
        d.text((pad, ph + 165), f'Sheet {w_mm / 10:g} x {h_mm / 10:g} cm, {margin} mm margin, 4 mm between cut lines '
               f'(2 mm bleed each). Stickers 7.5 x 17 cm, nested.', fill=(90, 90, 80), font=fs)
        sh.save(out)
    return {k: (len(v) if k != 'mixed' else (len(v[0]), len(v[1]))) for k, v in res.items()}


def mixed_sheet(w_mm, h_mm, margin=5, og_rows=2, out=None):
    """The front + back sheet with its last og_rows rows (in every column) in Olive Grove, the rest Eucalyptus."""
    global MARGIN, LEN
    MARGIN, LEN = margin, h_mm
    tmp = tempfile.mkdtemp()
    S = os.path.join(ROOT, 'print')
    art = {}
    for slug in ('eucalyptus', 'olive-grove'):
        cut = os.path.join(tmp, f'{slug}.png')
        subprocess.run([sys.executable, os.path.join(HERE, 'print_pdf.py'), slug, '--cut-png', cut],
                       check=True, capture_output=True)
        art[('front', slug)] = Image.open(cut).convert('RGBA')
        art[('back', slug)] = Image.open(os.path.join(S, f'olife-back-{slug}-proof.png')).convert('RGBA')
    shapes = {'front': shape(os.path.join(tmp, 'eucalyptus.png'), 75, 170),
              'back': shape(os.path.join(S, 'olife-back-eucalyptus-proof.png'), 75, 169.1)}
    nests = {k: best_nest(m) for k, m in shapes.items()}
    usable_h = (h_mm - 2 * margin) * PX

    def place(name, x0, x1):
        F, R, py, (pair, dy, d1, d2) = nests[name]
        cols, x, turn = [], x0, False
        while x + F.shape[1] <= x1:
            off = dy if turn else 0
            n = int((usable_h - off - F.shape[0]) // py) + 1 if usable_h >= off + F.shape[0] else 0
            cols.append([(x, off + r * py, turn, r, n) for r in range(n)])
            x += d1 if not turn else d2
            turn = not turn
        return [p for c in cols for p in c]

    W = (w_mm - 2 * margin) * PX
    best = None
    for split in range(0, int(W) + 1, 2):
        f = place('front', 0, split)
        if not f:
            continue
        fx = max(p[0] for p in f) + nests['front'][0].shape[1]
        b = place('back', fx, W)
        if best is None or min(len(f), len(b)) > min(len(best[0]), len(best[1])):
            best = (f, b)
    items = [('front', p) for p in best[0]] + [('back', p) for p in best[1]]
    K = 2.4
    pw, ph = int(w_mm * K), int(h_mm * K)
    im = Image.new('RGB', (pw, ph), (250, 250, 247))
    tally = {}
    for name, (x, y, t, r, n) in items:
        slug = 'olive-grove' if r >= n - og_rows else 'eucalyptus'
        tally[(name, slug)] = tally.get((name, slug), 0) + 1
        F = nests[name][0]
        a = art[(name, slug)].resize((int((F.shape[1] / PX - 2 * GAP) * K), int((F.shape[0] / PX - 2 * GAP) * K)), Image.LANCZOS)
        if t:
            a = a.rotate(180)
        im.paste(a, (int((margin + x / PX + GAP) * K), int((margin + y / PX + GAP) * K)), a)
    if out:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 40)
        fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 28)
        pad = 70
        sh = Image.new('RGB', (pw + 2 * pad + 620, ph + 2 * pad), (233, 228, 218)); d = ImageDraw.Draw(sh)
        sh.paste(im, (pad, pad)); d.rectangle((pad, pad, pad + pw - 1, pad + ph - 1), outline=(150, 150, 140))
        X = pad * 2 + pw; y = pad
        d.text((X, y), 'One sheet', fill=(40, 50, 44), font=font); y += 60
        d.text((X, y), f'{w_mm / 10:g} x {h_mm / 10:g} cm', fill=(90, 90, 80), font=fs); y += 80
        for slug, title in (('eucalyptus', 'Eucalyptus'), ('olive-grove', 'Olive Grove')):
            d.text((X, y), title, fill=(40, 50, 44), font=font); y += 56
            d.text((X, y), f'{tally.get(("front", slug), 0)} fronts', fill=(60, 60, 55), font=fs); y += 40
            d.text((X, y), f'{tally.get(("back", slug), 0)} backs', fill=(60, 60, 55), font=fs); y += 80
        d.text((X, y), f'Last {og_rows} rows: Olive Grove.', fill=(90, 90, 80), font=fs); y += 40
        d.text((X, y), '4 mm between cut lines,', fill=(90, 90, 80), font=fs); y += 36
        d.text((X, y), f'{margin} mm sheet margin.', fill=(90, 90, 80), font=fs)
        sh.save(out)
    return tally
