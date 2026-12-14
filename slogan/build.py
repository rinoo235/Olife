import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import uharfbuzz as hb
from shape import Font
F = os.environ.get('FONTS', '/tmp/claude-0/s/508573895010/scratchpad/fonts/')
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
INK, GOLD = '#2C3022', '#A68A56'
HARAKAT = set(chr(c) for c in range(0x064B, 0x0653))

def shape(f, text, size):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
    hb.shape(f.hbf, buf, {})
    s = size / f.upem; x = 0; out = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = f.order[info.codepoint]
        assert name != '.notdef', text
        out.append((name, (x + pos.x_offset) * s, pos.y_offset * s, text[info.cluster] in HARAKAT))
        x += pos.x_advance
    return out, x * s

class Line:
    def __init__(s, font, text, size, color=INK, mark_color=None):
        s.f, s.t, s.size, s.color, s.mc = font, text, size, color, mark_color
        s.g, s.w = shape(font, text, size)
    def place(s, x, y):  # x = left edge, y = baseline
        b, m, bounds = s.f.paths(s.g, s.size, x, y, marks_separate=s.mc is not None)
        s.bounds = bounds; BB.append(s)
        out = f'<path fill="{s.color}" d="{b}"/>'
        if m: out += f'<path fill="{s.mc}" d="{m}"/>'
        return out

BB = []
def svg(name, title, mx, my, body, extra=()):
    xs = [b for l in BB for b in (l.bounds[0], l.bounds[2])] + [e[0] for e in extra]
    ys = [b for l in BB for b in (l.bounds[1], l.bounds[3])] + [e[1] for e in extra]
    x0, y0 = min(xs) - mx, min(ys) - my
    w, h = round(max(xs) + mx - x0), round(max(ys) + my - y0)
    BB.clear()
    doc = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">'
           f'<title>{title}</title>{body}</svg>\n')
    open(os.path.join(OUT, name), 'w').write(doc)

TITLE = 'من أرض مباركة لحياة مباركة'
amiri = Font(F + 'Amiri-Bold.ttf')
gulzar = Font(F + 'Gulzar-Regular.ttf')
kufi = Font(F + 'ReemKufi%5Bwght%5D.ttf', 500)
markazi = Font(F + 'MarkaziText%5Bwght%5D.ttf', 500)

# 1 Classic editorial stack
W, H = 800, 1000
L = [Line(amiri, 'من أرض', 92, GOLD), Line(amiri, 'مباركة', 140, INK),
     Line(amiri, 'لحيــــــاة', 92, GOLD), Line(amiri, 'مباركة', 140, INK)]
ys = [300, 470, 650, 820]
body = ''.join(l.place((W - l.w) / 2, y) for l, y in zip(L, ys))
svg('01-classic-editorial-stack.svg', TITLE, 150, 130, body)

# 2 Organic flowing lockup (Nastaliq, gold tashkeel, staggered & interlocking)
W, H = 1100, 720
a = Line(gulzar, 'مِنْ أَرْضٍ مُبَارَكَةٍ', 120, INK, GOLD)
b = Line(gulzar, 'لِحَيَاةٍ مُبَارَكَةٍ', 120, INK, GOLD)
body = a.place(W - a.w, 300) + b.place(W - a.w - 0.42 * b.w, 505)
svg('02-organic-flowing-lockup.svg', TITLE, 120, 110, body)

# 3 Geometric Kufic-Naskh hybrid, one line for a label band
W, H = 1400, 420
a = Line(kufi, 'من أرض مباركة', 84, INK)
b = Line(kufi, 'لحياة مباركة', 84, INK)
gap = 110; total = a.w + gap + b.w; x0 = (W - total) / 2; base = 235
# RTL reading: first phrase on the right
body = a.place(x0 + b.w + gap, base) + b.place(x0, base)
cx = x0 + b.w + gap / 2; cy = base - 26
body += f'<rect x="{cx-7:.1f}" y="{cy-7:.1f}" width="14" height="14" transform="rotate(45 {cx:.1f} {cy:.1f})" fill="{GOLD}"/>'
svg('03-geometric-kufic-hybrid.svg', TITLE, 170, 150, body)

# 4 Minimal horizontal emblem
W, H = 1000, 640
a = Line(markazi, 'من أرضٍ مباركة', 104, INK, GOLD)
b = Line(markazi, 'لحياةٍ مباركة', 104, INK, GOLD)
body = a.place((W - a.w) / 2, 285) + b.place((W - b.w) / 2, 430)
rw = max(a.w, b.w) + 80; rx = (W - rw) / 2
for y in (150, 505):
    body += f'<rect x="{rx:.1f}" y="{y}" width="{rw/2-16:.1f}" height="1" fill="{GOLD}"/><rect x="{W/2+16:.1f}" y="{y}" width="{rw/2-16:.1f}" height="1" fill="{GOLD}"/>'
    body += f'<rect x="{W/2-4:.1f}" y="{y-3.5:.1f}" width="8" height="8" transform="rotate(45 {W/2:.1f} {y+0.5:.1f})" fill="{GOLD}"/>'
svg('04-minimal-horizontal-emblem.svg', TITLE, 70, 80, body, [(rx, 150), (rx + rw, 505)])
print('ok')

# 3a-c Geometric Kufic hybrid at three tashkeel levels (marks in gold)
LEVELS = [
    ('03a-kufic-tashkeel-minimal.svg', 'من أرضٍ مباركة', 'لحياةٍ مباركة'),
    ('03b-kufic-tashkeel-medium.svg', 'مِن أرضٍ مُبارَكةٍ', 'لِحياةٍ مُبارَكةٍ'),
    ('03c-kufic-tashkeel-full.svg', 'مِنْ أَرْضٍ مُبَارَكَةٍ', 'لِحَيَاةٍ مُبَارَكَةٍ'),
]
for fname, t1, t2 in LEVELS:
    a = Line(kufi, t1, 84, INK, GOLD)
    b = Line(kufi, t2, 84, INK, GOLD)
    gap = 110; total = a.w + gap + b.w; x0 = (1400 - total) / 2; base = 235
    body = a.place(x0 + b.w + gap, base) + b.place(x0, base)
    cx = x0 + b.w + gap / 2; cy = base - 26
    body += f'<rect x="{cx-7:.1f}" y="{cy-7:.1f}" width="14" height="14" transform="rotate(45 {cx:.1f} {cy:.1f})" fill="{GOLD}"/>'
    svg(fname, TITLE, 170, 150, body)
print('variants ok')
