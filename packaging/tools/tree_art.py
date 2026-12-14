"""Paint the OLife tree (tools/tree.json, from extract_tree.py) in a palette: as an SVG group or onto a reportlab canvas.

Palette roles: dark (trunk, branches, dark leaves), leaf (light leaves), olive (fruit), hl (olive highlight),
carve (lines carved into the trunk and the knot: normally the ground colour), ground (the two ground lines).
"""
import os, json

T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tree.json')))
W, H = T['w'], T['h']
INK, GOLD, PAPER, OLIVE = '#1F3B2E', '#9E844A', '#C4D2C6', '#8E9F4E'
STICKER = dict(dark=INK, leaf=GOLD, olive=OLIVE, hl=PAPER, carve=PAPER, ground=GOLD)


def _ell(cx, cy, rx, ry):
    k = 0.5523
    return (f'M{cx + rx:.2f},{cy:.2f}C{cx + rx:.2f},{cy + ry * k:.2f} {cx + rx * k:.2f},{cy + ry:.2f} {cx:.2f},{cy + ry:.2f}'
            f'C{cx - rx * k:.2f},{cy + ry:.2f} {cx - rx:.2f},{cy + ry * k:.2f} {cx - rx:.2f},{cy:.2f}'
            f'C{cx - rx:.2f},{cy - ry * k:.2f} {cx - rx * k:.2f},{cy - ry:.2f} {cx:.2f},{cy - ry:.2f}'
            f'C{cx + rx * k:.2f},{cy - ry:.2f} {cx + rx:.2f},{cy - ry * k:.2f} {cx + rx:.2f},{cy:.2f}Z')


OLIVES_D = ''.join(_ell(cx, cy, rx * 0.92, ry * 0.92) for cx, cy, rx, ry in T['olives'])


def svg(pal, x=0, y=0, h=H, gid='tree'):
    """An SVG <g> drawing the tree h units high with its top-left at (x, y)."""
    s = h / H
    p = dict(STICKER, **pal)
    g = [f'<g id="{gid}" transform="translate({x:.2f},{y:.2f}) scale({s:.5f})">',
         ''.join(f'<path d="{d}" fill="none" stroke="{p["ground"]}" stroke-width="{w}" stroke-linecap="round"/>'
                 for d, w in T['ground']),
         ''.join(f'<path d="{d}" fill="none" stroke="{p["dark"]}" stroke-width="{w}" stroke-linecap="{cap}" '
                 f'stroke-linejoin="round"/>' for d, w, cap in T['strokes']),
         f'<path d="{T["dark"]}" fill="{p["dark"]}"/>',
         f'<path d="{T["leaf"]}" fill="{p["leaf"]}"/>',
         ''.join(f'<path d="{d}" fill="none" stroke="{p["carve"]}" stroke-width="{w}" stroke-linecap="round"/>'
                 for d, w in T['carve']),
         f'<path d="{T["knot"]}" fill="{p["carve"]}"/>',
         f'<path d="{OLIVES_D}" fill="{p["olive"]}"/>',
         f'<path d="{T["hl"]}" fill="{p["hl"]}"/>',
         '</g>']
    return ''.join(g)


def pdf(c, rl_path, pal, x, y, h):
    """Draw the tree on a reportlab canvas whose user space is y-down label units (as in print_pdf.py).
    pal maps the roles to reportlab colours; rl_path(c, d) builds a path from SVG path data."""
    s = h / H
    c.saveState()
    c.translate(x, y); c.scale(s, s)
    c.setLineJoin(1)
    def stroke(d, col, w, cap=1):
        c.setStrokeColor(col); c.setLineWidth(w); c.setLineCap(cap)
        c.drawPath(rl_path(c, d), stroke=1, fill=0)
    def fill(d, col):
        c.setFillColor(col)
        c.drawPath(rl_path(c, d), stroke=0, fill=1, fillMode=1)
    for d, w in T['ground']:
        stroke(d, pal['ground'], w)
    for d, w, cap in T['strokes']:
        stroke(d, pal['dark'], w, 1 if cap == 'round' else 0)
    fill(T['dark'], pal['dark'])
    fill(T['leaf'], pal['leaf'])
    for d, w in T['carve']:
        stroke(d, pal['carve'], w)
    fill(T['knot'], pal['carve'])
    fill(OLIVES_D, pal['olive'])
    fill(T['hl'], pal['hl'])
    c.restoreState()
