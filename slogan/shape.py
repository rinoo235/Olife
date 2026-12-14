import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

class Font:
    def __init__(self, path, wght=None):
        self.tt = TTFont(path)
        self.upem = self.tt['head'].unitsPerEm
        data = open(path, 'rb').read()
        self.hbf = hb.Font(hb.Face(data))
        self.loc = {}
        if wght is not None:
            self.hbf.set_variations({'wght': wght}); self.loc = {'wght': wght}
        self.gs = self.tt.getGlyphSet(location=self.loc or None)
        self.order = self.tt.getGlyphOrder()
        gdef = self.tt['GDEF'].table if 'GDEF' in self.tt else None
        self.cls = gdef.GlyphClassDef.classDefs if gdef and gdef.GlyphClassDef else {}

    def shape(self, text, size, features=None):
        """Returns (glyphs, width). glyphs: list of (name, x, y, is_mark) in px, visual LTR order."""
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(self.hbf, buf, features or {})
        s = size / self.upem; x = 0; out = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = self.order[info.codepoint]
            if name == '.notdef': raise SystemExit(f'missing glyph in {text!r}')
            out.append((name, (x + pos.x_offset) * s, pos.y_offset * s, self.cls.get(name) == 3))
            x += pos.x_advance
        return out, x * s

    def paths(self, glyphs, size, ox, oy, marks_separate=False):
        s = size / self.upem
        body, marks = SVGPathPen(self.gs, lambda v: f'{v:.1f}'.rstrip('0').rstrip('.')), SVGPathPen(self.gs, lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
        bp = BoundsPen(self.gs); 
        for name, x, y, is_mark in glyphs:
            pen = marks if (marks_separate and is_mark) else body
            t = (s, 0, 0, -s, ox + x, oy - y)
            self.gs[name].draw(TransformPen(pen, t))
            self.gs[name].draw(TransformPen(bp, t))
        return body.getCommands(), marks.getCommands(), bp.bounds
