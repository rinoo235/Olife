// OLife — Back label "The Source" · 01 Eucalyptus colourway
// Generates the die-cut back label as layered vector artwork.
//   node build.mjs           -> writes SVGs + index.html + renders/*.png
// Units: 1 SVG user unit = 1 mm. Artboard 72 × 192 mm.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const DIR = path.dirname(fileURLToPath(import.meta.url));
const C = { paper: '#E4E9DF', ink: '#2C3A23', foil: '#B69B5C', cut: '#EC008C' };
const W = 72, H = 192;
const f2 = (n) => +n.toFixed(2);
const P = (x, y) => `${f2(x)},${f2(y)}`;

/* ------------------------------------------------------------------ fonts */
const FONTS = [
  ['Instrument Serif', 'normal', 400, 'instrument-serif-latin-400-normal.woff2'],
  ['Instrument Serif', 'italic', 400, 'instrument-serif-latin-400-italic.woff2'],
  ['Manrope', 'normal', 400, 'manrope-latin-400-normal.woff2'],
  ['Manrope', 'normal', 500, 'manrope-latin-500-normal.woff2'],
  ['Manrope', 'normal', 600, 'manrope-latin-600-normal.woff2'],
].map(([family, style, weight, file]) => ({
  family, style, weight,
  b64: fs.readFileSync(path.join(DIR, 'fonts', file)).toString('base64'),
}));
const fontCSS = FONTS.map(f =>
  `@font-face{font-family:"${f.family}";font-style:${f.style};font-weight:${f.weight};src:url(data:font/woff2;base64,${f.b64}) format("woff2")}`).join('');

/* ---------------------------------------------------------- geometry kit */
function catmull(pts, closed = false) {
  // Catmull-Rom -> cubic Bézier, returns path data without the initial M.
  let d = '';
  const n = pts.length;
  for (let i = 0; i < n - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C${P(...c1)} ${P(...c2)} ${P(...p2)}`;
  }
  return d;
}
function sampleCatmull(pts, per = 24) {
  const out = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    for (let k = 0; k < per; k++) {
      const t = k / per, t2 = t * t, t3 = t2 * t;
      const f = (a, b, c, d) => 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
      out.push([f(p0[0], p1[0], p2[0], p3[0]), f(p0[1], p1[1], p2[1], p3[1])]);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}
const bez = (p0, p1, p2, p3, t) => {
  const u = 1 - t;
  return [0, 1].map(i => u * u * u * p0[i] + 3 * u * u * t * p1[i] + 3 * u * t * t * p2[i] + t * t * t * p3[i]);
};
const bezT = (p0, p1, p2, p3, t) => {
  const u = 1 - t;
  return [0, 1].map(i => 3 * u * u * (p1[i] - p0[i]) + 6 * u * t * (p2[i] - p1[i]) + 3 * t * t * (p3[i] - p2[i]));
};
const norm = (v) => { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; };
// value of a sampled curve y at a given x (curve monotone in x)
const yAt = (pts, x) => {
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    if ((x >= a[0] && x <= b[0]) || (x <= a[0] && x >= b[0])) {
      const t = (x - a[0]) / ((b[0] - a[0]) || 1);
      return a[1] + t * (b[1] - a[1]);
    }
  }
  return x < pts[0][0] ? pts[0][1] : pts[pts.length - 1][1];
};

/* --------------------------------------------------- the river (the cut) */
// Centre line of the S-curve channel that splits the label in two, running
// from the lower-left up to the right edge, swelling into a "pool" where the
// detached olive-drop medallion floats.
const LEFT = 4, RIGHT = 66;
const POOL = { x: 52, amp: 6.6, sig: 4.6 };
const river = sampleCatmull([
  [-2, 112], [6, 114], [15, 112], [24, 106], [33, 100.5], [43, 97.1],
  [52, 95.7], [60, 93], [68, 88.7], [74, 86],
], 40);
const halfW = (x) => 1.75 + 0.35 * Math.sin(x / 7) + POOL.amp * Math.exp(-((x - POOL.x) ** 2) / (2 * POOL.sig ** 2));
function bank(side) { // side -1 = upper bank, +1 = lower bank
  const out = [];
  for (let i = 0; i < river.length; i++) {
    const a = river[Math.max(0, i - 1)], b = river[Math.min(river.length - 1, i + 1)];
    const t = norm([b[0] - a[0], b[1] - a[1]]);
    const n = [-t[1], t[0]]; // points "down"
    const p = river[i], w = halfW(p[0]);
    out.push([p[0] + n[0] * w * side, p[1] + n[1] * w * side]);
  }
  return out;
}
function clipX(pts, x0, x1) {
  const res = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    if (a[0] >= x0 && a[0] <= x1) res.push(a);
    for (const xc of [x0, x1]) {
      if ((a[0] - xc) * (b[0] - xc) < 0) {
        const t = (xc - a[0]) / (b[0] - a[0]);
        res.push([xc, a[1] + t * (b[1] - a[1])]);
      }
    }
  }
  return res.sort((p, q) => p[0] - q[0]);
}
const thin = (pts, step = 1.6) => {
  const out = [pts[0]];
  for (const p of pts.slice(1, -1)) {
    const q = out[out.length - 1];
    if (Math.hypot(p[0] - q[0], p[1] - q[1]) >= step) out.push(p);
  }
  out.push(pts[pts.length - 1]);
  return out;
};
const upper = thin(clipX(bank(-1), LEFT, RIGHT), 1.4);
const lower = thin(clipX(bank(+1), LEFT, RIGHT), 1.4);
const uL = upper[0], uR = upper[upper.length - 1];
const lL = lower[0], lR = lower[lower.length - 1];
// offsets of the banks (topographic echoes)
function offsetPts(pts, d) {
  return pts.map((p, i) => {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const t = norm([b[0] - a[0], b[1] - a[1]]);
    return [p[0] - t[1] * d, p[1] + t[0] * d];
  });
}

/* --------------------------------------------------------- die-cut pieces */
// Piece A — "The Grove": top panel, with a die-cut olive leaf breaking out of
// the top-right corner. Piece B — "The Press": lower panel. Piece C — the
// floating olive-drop medallion in the pool.
const LEAF = { a: [53.5, 8.2], tip: [68.2, 1.6], base: [59.6, 15.2] };
const pieceA = [
  `M${P(...uL)}`,
  `L${P(LEFT, 26)}`,
  `C${P(LEFT, 14.5)} ${P(8, 8.6)} ${P(16.5, 7.6)}`,             // swept top-left
  `C${P(25, 6.7)} ${P(31, 10.6)} ${P(39, 10.8)}`,                // top wave
  `C${P(45.5, 11)} ${P(49.5, 9.8)} ${P(...LEAF.a)}`,
  `C${P(57.5, 5.6)} ${P(62.5, 2.6)} ${P(...LEAF.tip)}`,          // leaf: upper edge
  `C${P(67.8, 7.4)} ${P(64.4, 12.6)} ${P(...LEAF.base)}`,        // leaf: lower edge
  `C${P(64.4, 17)} ${P(RIGHT, 23)} ${P(RIGHT, 34)}`,             // sinus into the body
  `L${P(...uR)}`,
  catmull([...upper].reverse()),                                  // upper river bank
  'Z',
].join(' ');
const BOT = 186.5;
const pieceB = [
  `M${P(...lL)}`,
  catmull(lower),                                                 // lower river bank
  `L${P(RIGHT, BOT - 4)}`,
  `C${P(RIGHT, BOT - 0.6)} ${P(64, BOT + 2.4)} ${P(59.5, BOT + 2.5)}`,
  `C${P(53, BOT + 2.6)} ${P(47, BOT - 0.4)} ${P(37, BOT - 3.6)}`, // bottom wave, rising to the left
  `C${P(27, BOT - 6.2)} ${P(19, BOT - 5.6)} ${P(11, BOT - 6.4)}`,
  `C${P(6.5, BOT - 6.9)} ${P(LEFT, BOT - 8.2)} ${P(LEFT, BOT - 11.6)}`,
  'Z',
].join(' ');
// Olive drop (pointed top, round base)
function dropPath(cx, cy, h, w) {
  const r = w / 2, top = cy - h / 2, ccy = cy + h / 2 - r;
  return `M${P(cx, top)} C${P(cx + r * 0.3, top + h * 0.22)} ${P(cx + r, ccy - r * 0.95)} ${P(cx + r, ccy)}`
    + ` A${f2(r)} ${f2(r)} 0 0 1 ${P(cx - r, ccy)}`
    + ` C${P(cx - r, ccy - r * 0.95)} ${P(cx - r * 0.3, top + h * 0.22)} ${P(cx, top)} Z`;
}
const poolC = (() => { // drop centre = middle of pool between banks
  const x = POOL.x - 0.3;
  const yu = yAt(bank(-1), x), yl = yAt(bank(+1), x);
  return { x, yu, yl, cy: (yu + yl) / 2 + 0.4, h: yl - yu - 4.6 };
})();
const medal = { cx: poolC.x, cy: poolC.cy, h: poolC.h, w: poolC.h * 0.66 };
const pieceC = dropPath(medal.cx, medal.cy, medal.h, medal.w);

/* ----------------------------------------------------- botanical branch */
function leafShape(base, dir, len, wid) {
  const d = norm(dir), n = [-d[1], d[0]];
  const tip = [base[0] + d[0] * len, base[1] + d[1] * len];
  const at = (s, k) => [base[0] + d[0] * len * s + n[0] * wid * k, base[1] + d[1] * len * s + n[1] * wid * k];
  const outline = `M${P(...base)} C${P(...at(0.22, 1.05))} ${P(...at(0.62, 1.0))} ${P(...tip)}`
    + ` C${P(...at(0.66, -0.9))} ${P(...at(0.24, -1.0))} ${P(...base)} Z`;
  const rib = `M${P(...at(0.04, 0))} Q${P(...at(0.5, 0.12))} ${P(...at(0.9, 0))}`;
  return { outline, rib };
}
const stem = [[59.2, 14.6], [50.5, 21.5], [40.5, 13.2], [27.2, 18.6]];
const branch = { leaves: [], olives: [], stalks: [] };
branch.stem = `M${P(...stem[0])} C${P(...stem[1])} ${P(...stem[2])} ${P(...stem[3])}`;
const LEAVES = [
  [0.10, +1, 48, 7.6], [0.19, -1, 40, 7.2], [0.30, +1, 44, 7.4], [0.41, -1, 46, 6.8],
  [0.52, +1, 38, 6.9], [0.63, -1, 42, 6.2], [0.75, +1, 40, 5.8], [0.86, -1, 36, 5.2],
];
for (const [t, side, ang, len] of LEAVES) {
  const p = bez(...stem, t), tg = norm(bezT(...stem, t));
  const a = (ang * Math.PI / 180) * side;
  const dir = [tg[0] * Math.cos(a) - tg[1] * Math.sin(a), tg[0] * Math.sin(a) + tg[1] * Math.cos(a)];
  branch.leaves.push(leafShape(p, dir, len, len * 0.15));
}
{ // terminal leaf
  const tg = norm(bezT(...stem, 1));
  branch.leaves.push(leafShape(stem[3], tg, 5.4, 0.8));
}
for (const [t, side, len, rx, ry, rot] of [[0.25, -1, 1.6, 1.45, 2.05, 10], [0.46, -1, 3.0, 1.35, 1.9, -6], [0.58, -1, 1.5, 1.25, 1.75, 8]]) {
  const p = bez(...stem, t), tg = norm(bezT(...stem, t));
  const n = [-tg[1] * side, tg[0] * side];
  const end = [p[0] + n[0] * len + tg[0] * 0.4, p[1] + n[1] * len + tg[1] * 0.4];
  branch.stalks.push(`M${P(...p)} Q${P(p[0] + n[0] * len * 0.55 + tg[0] * 0.9, p[1] + n[1] * len * 0.55)} ${P(...end)}`);
  branch.olives.push({ cx: end[0] + n[0] * ry * 0.92, cy: end[1] + n[1] * ry * 0.92, rx, ry, rot });
}
// veins on the die-cut leaf
const cutLeaf = {
  rib: `M${P(58.4, 14.2)} C${P(61.2, 10.4)} ${P(64.2, 6.2)} ${P(67.1, 2.6)}`,
  veins: [[0.3, -1], [0.45, 1], [0.58, -1], [0.72, 1]].map(([t, s]) => {
    const p = bez([58.4, 14.2], [61.2, 10.4], [64.2, 6.2], [67.1, 2.6], t);
    return `M${P(...p)} q${f2(s > 0 ? 1.9 : -0.7)},${f2(s > 0 ? 0.2 : -1.6)} ${f2(s > 0 ? 3.0 : -0.9)},${f2(s > 0 ? -0.6 : -2.9)}`;
  }),
};

/* ------------------------------------------------------------- measuring */
let page;
async function widths(items) { // items: [text, cssFont, letterSpacingMm]
  return page.evaluate((items) => {
    const c = document.createElement('canvas').getContext('2d');
    return items.map(([t, font, ls]) => {
      c.font = font.replace(/([\d.]+)mm/, (_, s) => `${s * 100}px`);
      return c.measureText(t).width / 100 + (ls || 0) * t.length;
    });
  }, items);
}
const fontOf = (family, size, { style = 'normal', weight = 400 } = {}) => `${style} ${weight} ${size}mm "${family}"`;

/* ------------------------------------------------------------ the copy */
const STORY = 'Grown in the arid, sun-drenched soils of the Sinai Peninsula, our olive trees are nourished by ancient mineral springs. Hand-harvested and cold-pressed within hours of picking, OLife delivers a smooth, robust flavor with notes of wild herbs and a peppery finish.';

async function wrapAlongBank(text, { x, y0, lead, size, family, style, maxX, bankPts, gap }) {
  const words = text.split(' ');
  const font = fontOf(family, size, { style });
  const ws = await widths(words.map(w => [w, font, 0]));
  const [sp] = await widths([[' ', font, 0]]);
  const lines = [];
  let i = 0, y = y0;
  while (i < words.length) {
    // right limit: stay `gap` mm away (vertically) from the river bank
    let lim = maxX;
    for (let xx = x; xx <= maxX; xx += 0.25) {
      if (yAt(bankPts, xx) - gap < y) { lim = xx; break; }
    }
    let line = [words[i]], wsum = ws[i]; i++;
    while (i < words.length && wsum + sp + ws[i] <= lim - x) { wsum += sp + ws[i]; line.push(words[i]); i++; }
    lines.push({ text: line.join(' '), y, w: wsum, lim });
    y += lead;
  }
  return lines;
}

/* --------------------------------------------------------------- build */
async function build() {
  const browser = await chromium.launch();
  page = await browser.newPage();
  await page.setContent(`<style>${fontCSS}</style><body>`);
  await page.evaluate(async () => { await document.fonts.ready; });
  await page.evaluate(async (fams) => { for (const f of fams) await document.fonts.load(f); },
    ['400 20px "Instrument Serif"', 'italic 400 20px "Instrument Serif"', '400 20px Manrope', '500 20px Manrope', '600 20px Manrope']);

  const ink = [], foil = [], deboss = [], microPaths = [];
  const T = (x, y, s, txt, o = {}) => {
    const fam = o.fam || 'Manrope';
    const attrs = [
      `x="${f2(x)}" y="${f2(y)}"`,
      `font-family="${fam === 'Manrope' ? 'Manrope, sans-serif' : "'Instrument Serif', serif"}"`,
      `font-size="${f2(s)}"`,
      o.weight ? `font-weight="${o.weight}"` : '',
      o.style ? `font-style="${o.style}"` : '',
      o.ls ? `letter-spacing="${f2(o.ls)}"` : '',
      o.anchor ? `text-anchor="${o.anchor}"` : '',
      o.opacity ? `opacity="${o.opacity}"` : '',
    ].filter(Boolean).join(' ');
    return `<text ${attrs}>${txt}</text>`;
  };
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

  /* ---- Piece A : wordmark ---- */
  const WM = { x: 8.6, base: 42.2 };
  const O = { cx: WM.x + 4.7, h: 14.2, w: 9.5 };
  O.cy = WM.base + 0.25 - O.h / 2;
  ink.push(`<path id="wordmark-O" fill-rule="evenodd" d="${dropPath(O.cx, O.cy, O.h, O.w)} ${dropPath(O.cx + 0.15, O.cy + 1.35, O.h - 4.0, O.w - 3.7)}"/>`);
  foil.push(`<path id="wordmark-O-drop" d="${dropPath(O.cx + 0.12, O.cy + 2.7, 3.7, 2.45)}"/>`);
  ink.push(T(O.cx + O.w / 2 + 0.9, WM.base, 18.5, 'Life', { fam: 'IS', ls: -0.15 }));
  const [lifeW] = await widths([['Life', fontOf('Instrument Serif', 18.5), -0.15]]);
  const wmRight = O.cx + O.w / 2 + 0.9 + lifeW;
  // ®-style registration of the colourway, tucked into the wordmark
  foil.push(T(wmRight + 1.2, WM.base - 10.6, 1.55, '01 · EUCALYPTUS', { ls: 0.34, weight: 600 }));

  /* ---- Piece A : subheads ---- */
  const subY = 48.4;
  ink.push(T(8.8, subY, 2.45, 'EXTRA VIRGIN OLIVE OIL', { weight: 600, ls: 0.86 }));
  const sub2 = ['Cold Pressed', 'Single Origin', 'Sinai, Egypt'];
  const s2f = fontOf('Instrument Serif', 3.25, { style: 'italic' });
  const s2w = await widths(sub2.map(s => [s, s2f, 0]));
  let sx = 8.8; const s2y = subY + 5.0;
  sub2.forEach((s, i) => {
    ink.push(T(sx, s2y, 3.25, s, { fam: 'IS', style: 'italic' }));
    sx += s2w[i];
    if (i < sub2.length - 1) { foil.push(`<circle cx="${f2(sx + 1.55)}" cy="${f2(s2y - 0.95)}" r="0.36"/>`); sx += 3.1; }
  });
  // hairline with diamond
  const ry = 57.6;
  foil.push(`<path d="M8.8,${ry} H18.6 M22.4,${ry} H32.2" stroke="${C.foil}" stroke-width="0.14" fill="none"/>`);
  foil.push(`<path d="M20.5,${ry - 1} L21.5,${ry} L20.5,${ry + 1} L19.5,${ry} Z"/>`);

  /* ---- Piece A : the story, wrapped to follow the river ---- */
  const story = await wrapAlongBank(STORY, {
    x: 8.8, y0: 63.8, lead: 4.18, size: 3.12, family: 'Instrument Serif', style: 'normal',
    maxX: 61, bankPts: bank(-1), gap: 5.6,
  });
  story.forEach((l, i) => ink.push(T(8.8, l.y, 3.12, esc(l.text), { fam: 'IS' })));
  const storyEnd = story[story.length - 1];

  /* ---- topographic echoes of the cut (blind deboss + one foil line) ---- */
  const upE = (d) => thin(clipX(offsetPts(bank(-1), -d), LEFT, RIGHT), 1.2);
  const loE = (d) => thin(clipX(offsetPts(bank(+1), d), LEFT, RIGHT), 1.2);
  [1.55, 2.85].forEach(d => { const p = upE(d); deboss.push(`<path d="M${P(...p[0])}${catmull(p)}"/>`); });
  { const p = upE(4.1); foil.push(`<path d="M${P(...p[0])}${catmull(p)}" fill="none" stroke="${C.foil}" stroke-width="0.12"/>`); }
  [1.55, 2.85].forEach(d => { const p = loE(d); deboss.push(`<path d="M${P(...p[0])}${catmull(p)}"/>`); });
  // micro-text riding the lower bank
  { const p = loE(5.25); microPaths.push(`<path id="bankline" d="M${P(...p[0])}${catmull(p)}"/>`); }
  foil.push(`<text font-family="Manrope, sans-serif" font-weight="600" font-size="1.42" letter-spacing="0.42"><textPath href="#bankline" startOffset="3.2">SINAI PENINSULA · 29.5°N 33.8°E · HAND-HARVESTED · MMXXVI</textPath></text>`);
  // medallion lettering (reversed out of the foil = paper colour)
  const medalText = [
    T(medal.cx, medal.cy + medal.h * 0.2, 3.9, '01', { fam: 'IS', anchor: 'middle' }),
    T(medal.cx, medal.cy + medal.h * 0.2 + 2.1, 1.1, 'SINAI', { anchor: 'middle', weight: 600, ls: 0.22 }),
  ];

  /* ---- Piece B : nutrition facts (fine-line) ---- */
  const NX = 8.6, NW = 31.4, NR = NX + NW;
  const bankMax = (x0, x1) => Math.max(...lower.filter(p => p[0] >= x0 - 1 && p[0] <= x1 + 1).map(p => p[1]));
  let ny = bankMax(NX, NR) + 11.6;
  const n = [];
  const rule = (y, w = 0.1) => n.push(`<path d="M${NX},${f2(y)} H${f2(NR)}" stroke="${C.ink}" stroke-width="${w}"/>`);
  n.push(T(NX, ny, 4.35, 'Nutrition Facts', { fam: 'IS' }));
  ny += 2.9; n.push(T(NX, ny, 1.72, 'About 50 servings per container'));
  ny += 2.5; n.push(T(NX, ny, 1.85, 'Serving size', { weight: 600 })); n.push(T(NR, ny, 1.85, '1 Tbsp (15 mL)', { weight: 600, anchor: 'end' }));
  ny += 1.25; rule(ny, 0.55);
  ny += 2.45; n.push(T(NX, ny, 1.55, 'AMOUNT PER SERVING', { weight: 600, ls: 0.22 }));
  ny += 4.0; n.push(T(NX, ny, 3.45, 'Calories', { fam: 'IS' })); n.push(T(NR, ny, 4.6, '120', { fam: 'IS', anchor: 'end' }));
  ny += 1.25; rule(ny, 0.32);
  ny += 2.0; n.push(T(NR, ny, 1.45, '% DAILY VALUE*', { weight: 600, ls: 0.18, anchor: 'end' }));
  const rows = [
    ['Total Fat', '14 g', '18%', 0, true], ['Saturated Fat', '2 g', '10%', 1], ['Trans Fat', '0 g', '', 1],
    ['Polyunsaturated Fat', '1.5 g', '', 1], ['Monounsaturated Fat', '10 g', '', 1],
    ['Cholesterol', '0 mg', '0%', 0, true], ['Sodium', '0 mg', '0%', 0, true],
    ['Total Carbohydrate', '0 g', '0%', 0, true], ['Protein', '0 g', '', 0, true],
  ];
  ny += 0.75; rule(ny);
  for (const [k, v, dv, ind, bold] of rows) {
    ny += 2.12;
    const kx = NX + (ind ? 2.2 : 0);
    n.push(`<text x="${f2(kx)}" y="${f2(ny)}" font-family="Manrope, sans-serif" font-size="1.78"><tspan font-weight="${bold ? 600 : 400}">${k}</tspan> <tspan font-weight="400">${v}</tspan></text>`);
    if (dv) n.push(T(NR, ny, 1.78, dv, { weight: 600, anchor: 'end' }));
    ny += 0.7; rule(ny);
  }
  ny += 0.1; rule(ny, 0.55);
  ny += 2.45; n.push(T(NX, ny, 1.78, 'Vitamin E 1.9 mg', {})); n.push(T(NR, ny, 1.78, '13%', { weight: 600, anchor: 'end' }));
  ny += 0.82; rule(ny, 0.32);
  ny += 1.9; n.push(T(NX, ny, 1.28, '* The % Daily Value tells you how much a nutrient in a'));
  ny += 1.55; n.push(T(NX, ny, 1.28, 'serving contributes to a daily diet. 2,000 calories a'));
  ny += 1.55; n.push(T(NX, ny, 1.28, 'day is used for general nutrition advice.'));
  const nutritionBottom = ny;
  ink.push(`<g id="nutrition-facts">${n.join('')}</g>`);

  /* ---- Piece B : structured details column ---- */
  const DX = 43.6, DR = 62;
  const d = [];
  const label = (y, s) => foil.push(T(DX, y, 1.55, s, { weight: 600, ls: 0.32 }));
  let dy = bankMax(DX, DR) + 11.4;
  label(dy - 3.1, 'TASTING');
  d.push(T(DX, dy, 2.55, 'Wild herbs,', { fam: 'IS', style: 'italic' }));
  d.push(T(DX, dy + 3.0, 2.55, 'green almond,', { fam: 'IS', style: 'italic' }));
  d.push(T(DX, dy + 6.0, 2.55, 'peppery finish.', { fam: 'IS', style: 'italic' }));
  dy += 12.0; label(dy, 'INGREDIENTS');
  d.push(T(DX, dy + 2.5, 1.68, '100% extra virgin'));
  d.push(T(DX, dy + 4.6, 1.68, 'olive oil.'));
  dy += 9.6; label(dy, 'KEEP');
  d.push(T(DX, dy + 2.5, 1.68, 'Cool and dark,'));
  d.push(T(DX, dy + 4.6, 1.68, 'away from heat.'));
  dy += 9.6; label(dy, 'ORIGIN');
  d.push(T(DX, dy + 2.5, 1.68, 'Product of Egypt.'));
  dy += 6.4;
  d.push(`<path d="M${DX},${f2(dy)} h${f2(DR - DX)} M${DX},${f2(dy + 5.4)} h${f2(DR - DX)}" fill="none" stroke="${C.ink}" stroke-width="0.1" stroke-dasharray="0.5 0.7"/>`);
  d.push(T(DX, dy + 2.3, 1.2, 'LOT', { weight: 600, ls: 0.3 }));
  d.push(T(DX, dy + 4.4, 1.2, 'BEST BEFORE', { weight: 600, ls: 0.3 }));
  ink.push(`<g id="details">${d.join('')}</g>`);
  // net volume
  const nvY = dy + 11.4;
  ink.push(T(DX - 0.2, nvY, 5.6, '750', { fam: 'IS' }));
  const [nvW] = await widths([['750', fontOf('Instrument Serif', 5.6), 0]]);
  ink.push(T(DX - 0.2 + nvW + 0.8, nvY, 1.9, 'mL', { weight: 500 }));
  ink.push(T(DX - 0.2 + nvW + 4.6, nvY, 2.6, '℮', { fam: 'IS' }));
  // barcode zone + glass recycling mark
  const bz = { x: DX, y: nvY + 3.4, w: 18.4, h: 10.6 };
  const barcodeZone = (col) => `<g id="barcode-zone-nonprinting"><rect x="${f2(bz.x)}" y="${f2(bz.y)}" width="${bz.w}" height="${bz.h}" fill="none" stroke="${col}" stroke-width="0.12" stroke-dasharray="0.6 0.5"/>`
    + `<text x="${f2(bz.x + bz.w / 2)}" y="${f2(bz.y + bz.h / 2 + 0.5)}" font-family="Manrope, sans-serif" font-size="1.25" font-weight="600" letter-spacing="0.2" text-anchor="middle" fill="${col}">EAN-13</text></g>`;
  const rcy = bz.y + bz.h + 3.4;
  ink.push(`<g id="recycle" transform="translate(${f2(DX + 2.2)},${f2(rcy)})" fill="none" stroke="${C.ink}" stroke-width="0.14">`
    + `<circle r="2.0"/><path d="M-0.9,-0.3 l0.9,-1 l0.9,1 M-1.1,0.5 h2.2" /></g>`);
  ink.push(T(DX + 5.2, rcy - 0.35, 1.25, 'GLASS', { weight: 600, ls: 0.2 }));
  ink.push(T(DX + 5.2, rcy + 1.25, 1.25, 'GL 71 · RECYCLE', { weight: 400, ls: 0.12 }));

  /* ---- botanical branch (ink line-art, foil olives) ---- */
  const branchInk = `<g id="olive-branch" fill="none" stroke="${C.ink}" stroke-linecap="round" stroke-linejoin="round">`
    + `<path d="${branch.stem}" stroke-width="0.28"/>`
    + branch.stalks.map(s => `<path d="${s}" stroke-width="0.16"/>`).join('')
    + branch.leaves.map(l => `<path d="${l.outline}" stroke-width="0.17"/><path d="${l.rib}" stroke-width="0.09"/>`).join('')
    + `<path d="${cutLeaf.rib}" stroke-width="0.14"/>` + cutLeaf.veins.map(v => `<path d="${v}" stroke-width="0.08"/>`).join('')
    + `</g>`;
  const branchFoil = branch.olives.map(o =>
    `<ellipse cx="${f2(o.cx)}" cy="${f2(o.cy)}" rx="${o.rx}" ry="${o.ry}" transform="rotate(${o.rot} ${f2(o.cx)} ${f2(o.cy)})"/>`).join('');

  /* ------------------------------------------------------ assemble SVGs */
  const dieline = `<path d="${pieceA}"/><path d="${pieceB}"/><path d="${pieceC}"/>`;
  const defsShared = `<style>${fontCSS}</style>${microPaths.join('')}`;
  const layers = {
    ink: `<g id="ink-2C3A23" fill="${C.ink}">${ink.join('')}${branchInk}</g>`,
    foil: (fill) => `<g id="foil-hot-stamp" fill="${fill}">${foil.join('')}${branchFoil}<path d="${pieceC}"/></g>`,
    medalText: (fill) => `<g id="medallion-reverse" fill="${fill}">${medalText.join('')}</g>`,
    deboss: (stroke, w = 0.22) => `<g id="deboss-blind" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round">${deboss.join('')}</g>`,
  };

  const print = `<?xml version="1.0" encoding="UTF-8"?>
<!-- OLife · Back label "The Source" · 01 Eucalyptus · 72 × 192 mm artboard, 1 unit = 1 mm.
     Layers: paper (stock reference) · ink-2C3A23 (offset/letterpress) · foil-hot-stamp (matte antique gold B69B5C)
     · deboss-blind (no ink) · CutContour (die, 3 pieces). Outline all type before plating. -->
<svg xmlns="http://www.w3.org/2000/svg" width="${W}mm" height="${H}mm" viewBox="0 0 ${W} ${H}">
<defs>${defsShared}</defs>
<g id="paper-E4E9DF" fill="${C.paper}">${dieline}</g>
${layers.deboss('#9AA592', 0.22)}
${layers.ink}
${layers.foil(C.foil)}
${layers.medalText(C.paper)}
${barcodeZone('#00AEEF')}
<g id="CutContour" fill="none" stroke="${C.cut}" stroke-width="0.15">${dieline}</g>
</svg>`;

  // Rendered preview: cotton texture, foil sheen, blind deboss relief.
  const previewDefs = `
  <filter id="cotton" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency="1.9" numOctaves="3" seed="7" result="n"/>
    <feColorMatrix in="n" type="matrix" values="0 0 0 0 0.17  0 0 0 0 0.23  0 0 0 0 0.14  0 0 0 0.11 0" result="speck"/>
    <feTurbulence type="fractalNoise" baseFrequency="0.09 0.6" numOctaves="2" seed="3" result="f"/>
    <feColorMatrix in="f" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.16 0" result="fibre"/>
    <feComposite in="speck" in2="SourceGraphic" operator="in" result="s2"/>
    <feComposite in="fibre" in2="SourceGraphic" operator="in" result="f2"/>
    <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="f2"/><feMergeNode in="s2"/></feMerge>
  </filter>
  <filter id="lift" x="-10%" y="-10%" width="120%" height="120%">
    <feDropShadow dx="0" dy="0.25" stdDeviation="0.35" flood-color="#0b130a" flood-opacity="0.45"/>
  </filter>
  <filter id="press" x="-5%" y="-5%" width="110%" height="110%">
    <feOffset dx="0.06" dy="0.08" in="SourceAlpha" result="o"/>
    <feGaussianBlur in="o" stdDeviation="0.05" result="b"/>
    <feComposite in="SourceGraphic" in2="b" operator="over"/>
  </filter>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1" gradientUnits="objectBoundingBox">
    <stop offset="0" stop-color="#8E7743"/><stop offset="0.28" stop-color="#D2BC85"/>
    <stop offset="0.5" stop-color="#B69B5C"/><stop offset="0.74" stop-color="#E0CD98"/><stop offset="1" stop-color="#8A733F"/>
  </linearGradient>
  <linearGradient id="goldU" x1="0" y1="0" x2="${W}" y2="${H * 0.4}" gradientUnits="userSpaceOnUse" spreadMethod="reflect">
    <stop offset="0" stop-color="#8C7441"/><stop offset="0.35" stop-color="#C6AF76"/>
    <stop offset="0.55" stop-color="#A88D50"/><stop offset="0.8" stop-color="#CDB67E"/><stop offset="1" stop-color="#8A733F"/>
  </linearGradient>
  <filter id="brushed" x="-5%" y="-5%" width="110%" height="110%">
    <feTurbulence type="fractalNoise" baseFrequency="0.02 3" numOctaves="2" seed="11" result="t"/>
    <feColorMatrix in="t" type="matrix" values="0 0 0 0 1  0 0 0 0 0.95  0 0 0 0 0.8  0 0 0 0.35 0" result="tt"/>
    <feComposite in="tt" in2="SourceGraphic" operator="in" result="m"/>
    <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="m"/></feMerge>
  </filter>`;
  const previewBody = `
<g filter="url(#lift)"><g filter="url(#cotton)" fill="${C.paper}">${dieline}</g></g>
<g transform="translate(0.09,0.12)">${layers.deboss('rgba(255,255,255,0.75)', 0.2)}</g>
${layers.deboss('rgba(44,58,35,0.16)', 0.2)}
<g filter="url(#press)">${layers.ink}</g>
<g filter="url(#brushed)">${layers.foil('url(#goldU)')}</g>
${layers.medalText('#EDEFE6')}
${barcodeZone('rgba(44,58,35,0.55)')}`;
  const preview = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}mm" height="${H}mm" viewBox="0 0 ${W} ${H}">
<defs>${defsShared}${previewDefs}</defs>${previewBody}
</svg>`;

  fs.writeFileSync(path.join(DIR, 'olife-back-label.print.svg'), print);
  fs.writeFileSync(path.join(DIR, 'olife-back-label.preview.svg'), preview);
  fs.writeFileSync(path.join(DIR, 'olife-back-label.dieline.svg'),
    `<svg xmlns="http://www.w3.org/2000/svg" width="${W}mm" height="${H}mm" viewBox="0 0 ${W} ${H}"><g id="CutContour" fill="none" stroke="${C.cut}" stroke-width="0.15">${dieline}</g></svg>`);

  /* -------------------------------------------- presentation page */
  const html = presentation({ previewDefs, previewBody, defsShared, dieline, layers, barcodeZone });
  fs.writeFileSync(path.join(DIR, 'index.html'), html);

  /* --------------------------------------------- fit check + renders */
  await page.setViewportSize({ width: 1400, height: 1000 });
  await page.goto('file://' + path.join(DIR, 'olife-back-label.print.svg'));
  await page.waitForTimeout(300);
  const problems = await page.evaluate(() => {
    const pieces = [...document.querySelectorAll('#CutContour path')];
    const svg = document.querySelector('svg');
    const out = [];
    for (const t of document.querySelectorAll('#ink-2C3A23 text, #foil-hot-stamp text, #ink-2C3A23 path, #foil-hot-stamp ellipse')) {
      if (t.closest('#wordmark-O')) continue;
      const b = t.getBBox();
      const pts = [[b.x, b.y], [b.x + b.width, b.y], [b.x, b.y + b.height], [b.x + b.width, b.y + b.height]];
      const inside = pts.every(([x, y]) => pieces.some(p => p.isPointInFill(new DOMPoint(x, y))));
      if (!inside) out.push((t.textContent || t.getAttribute('d') || '').slice(0, 50));
    }
    return out;
  });
  console.log('outside die-cut:', problems.length ? problems : 'none');
  console.log('story lines:', story.map(l => `${l.text.length}ch lim ${l.lim.toFixed(1)}`).join(' | '));

  await page.goto('file://' + path.join(DIR, 'index.html'));
  await page.waitForTimeout(800);
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const id of ['layers']) {
    const el = await page.$('#' + id);
    if (el) await el.screenshot({ path: path.join(DIR, 'renders', `${id}.png`) });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  const ctx2 = await browser.newContext({ deviceScaleFactor: 2, viewport: { width: 1440, height: 900 } });
  const p2 = await ctx2.newPage();
  await p2.goto('file://' + path.join(DIR, 'index.html'));
  await p2.waitForTimeout(800);
  await (await p2.$('#flat')).screenshot({ path: path.join(DIR, 'renders', 'flat@2x.png') });
  await (await p2.$('#hero')).screenshot({ path: path.join(DIR, 'renders', 'bottle@2x.png') });
  await browser.close();
}

/* ------------------------------------------------- bottle + page shell */
function presentation({ previewDefs, previewBody, defsShared, dieline, layers, barcodeZone }) {
  // 750 mL Marasca, back face, in mm: 70 wide square body, 300 tall.
  const B = { w: 70, h: 300, sh: 96, neck: 29.5, top: 0 };
  const lx = (B.w - W) / 2 + 0.0, ly = 98.5;
  const bottle = `
<svg viewBox="-40 -6 150 316" class="bottle" role="img" aria-label="OLife 750 mL dark emerald Marasca bottle, back view, with the die-cut back label">
  <defs>${defsShared}${previewDefs}
    <linearGradient id="glass" x1="0" x2="1">
      <stop offset="0" stop-color="#03120b"/><stop offset="0.07" stop-color="#0d2c1c"/>
      <stop offset="0.16" stop-color="#1f4a32"/><stop offset="0.22" stop-color="#123522"/>
      <stop offset="0.6" stop-color="#0a2617"/><stop offset="0.86" stop-color="#174029"/>
      <stop offset="0.93" stop-color="#2b5a3f"/><stop offset="1" stop-color="#04130b"/>
    </linearGradient>
    <linearGradient id="oil" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#3a4a12" stop-opacity="0.0"/><stop offset="1" stop-color="#2b3510" stop-opacity="0.55"/>
    </linearGradient>
    <linearGradient id="cap" x1="0" x2="1">
      <stop offset="0" stop-color="#151a12"/><stop offset="0.3" stop-color="#3b4433"/><stop offset="0.55" stop-color="#20261b"/><stop offset="1" stop-color="#0c0f0a"/>
    </linearGradient>
    <clipPath id="bottleClip"><path d="${bottlePath(B)}"/></clipPath>
    <radialGradient id="floor" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#000" stop-opacity="0.45"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  </defs>
  <ellipse cx="${B.w / 2}" cy="${B.h + 1}" rx="58" ry="5" fill="url(#floor)"/>
  <path d="${bottlePath(B)}" fill="url(#glass)"/>
  <g clip-path="url(#bottleClip)">
    <rect x="0" y="118" width="${B.w}" height="${B.h}" fill="url(#oil)"/>
    <rect x="9.5" y="40" width="2.6" height="${B.h - 50}" fill="#fff" opacity="0.08"/>
    <rect x="58" y="60" width="1.2" height="${B.h - 80}" fill="#fff" opacity="0.06"/>
  </g>
  <g transform="translate(${lx},${ly})">${previewBody}</g>
  <g clip-path="url(#bottleClip)"><rect x="9.5" y="95" width="1.4" height="190" fill="#fff" opacity="0.10"/></g>
  <path d="M${(B.w - 31) / 2},6 h31 v40 h-31 z" fill="url(#cap)"/>
  <path d="M${(B.w - 31) / 2},40 h31" stroke="${C.foil}" stroke-width="0.5"/>
  <path d="M${(B.w - 31) / 2},43 h31" stroke="${C.foil}" stroke-width="0.25"/>
  <rect x="${(B.w - 33) / 2}" y="2" width="33" height="5" rx="1.4" fill="#232a1e"/>
</svg>`;

  const flat = `<svg viewBox="-2 -2 ${W + 4} ${H + 4}" class="flat" role="img" aria-label="Back label, flat, on press stock">
<defs>${defsShared}${previewDefs}</defs>${previewBody}</svg>`;

  const layer = (title, body, note, bg = '#2b3424') => `<figure class="layer"><svg viewBox="-2 -2 ${W + 4} ${H + 4}" style="background:${bg}">
<defs>${defsShared}</defs>${body}</svg><figcaption><b>${title}</b><span>${note}</span></figcaption></figure>`;

  return `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OLife — Back Label · The Source · 01 Eucalyptus</title>
<style>${fontCSS}
:root{--paper:${C.paper};--ink:${C.ink};--foil:${C.foil};--bg:#141a12}
*{box-sizing:border-box;margin:0}
body{background:var(--bg);color:#d9ddd2;font:400 15px/1.55 Manrope,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1280px;margin:0 auto;padding:56px 48px 96px}
header{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:1px solid #2c3627;padding-bottom:22px}
h1{font:400 56px/1 "Instrument Serif",serif;color:var(--paper);letter-spacing:-.5px}
h1 em{color:var(--foil)}
.kicker{font:600 11px/1 Manrope;letter-spacing:.28em;color:var(--foil);text-transform:uppercase;margin-bottom:14px}
.meta{font:500 12px/1.7 Manrope;letter-spacing:.08em;color:#8e9786;text-align:right;text-transform:uppercase}
#hero{display:grid;grid-template-columns:1.05fr 1fr;gap:40px;align-items:center;margin-top:40px;
  background:radial-gradient(120% 90% at 30% 40%,#2a3524 0%,#151b13 60%,#0e130d 100%);border-radius:4px;padding:40px 40px 32px}
.bottle{width:100%;height:760px}
.notes h2{font:400 34px/1.1 "Instrument Serif",serif;color:var(--paper);margin-bottom:18px}
.notes p{color:#b7bfae;max-width:46ch;margin-bottom:14px}
.notes dl{display:grid;grid-template-columns:130px 1fr;gap:10px 18px;margin-top:22px;border-top:1px solid #2f3a2a;padding-top:20px}
.notes dt{font:600 10.5px/1.6 Manrope;letter-spacing:.22em;color:var(--foil);text-transform:uppercase}
.notes dd{color:#cfd5c7;font-size:14px}
.sw{display:inline-block;width:11px;height:11px;border-radius:50%;vertical-align:-1px;margin-right:6px;border:1px solid #0004}
section{margin-top:72px}
section > h3{font:600 11px/1 Manrope;letter-spacing:.28em;color:var(--foil);text-transform:uppercase;margin-bottom:22px}
#flat{display:grid;grid-template-columns:420px 1fr;gap:56px;align-items:start;background:#c9cfc3;
  background:linear-gradient(135deg,#1d251a,#10150e);padding:48px;border-radius:4px}
.flat{width:100%;height:auto;filter:drop-shadow(0 18px 30px #0008)}
.anatomy ol{list-style:none;padding:0;counter-reset:a}
.anatomy li{counter-increment:a;padding:14px 0 14px 46px;border-top:1px solid #2c3627;position:relative;color:#b7bfae}
.anatomy li::before{content:counter(a,decimal-leading-zero);position:absolute;left:0;top:13px;font:400 22px/1 "Instrument Serif";color:var(--foil)}
.anatomy b{color:var(--paper);font-weight:600;display:block;margin-bottom:2px}
#layers{display:grid;grid-template-columns:repeat(5,1fr);gap:18px}
.layer{margin:0}.layer svg{width:100%;height:auto;border-radius:3px;display:block}
.layer figcaption{margin-top:10px;font-size:12.5px;color:#9aa391}
.layer b{display:block;color:var(--paper);font-weight:600;letter-spacing:.06em;margin-bottom:2px}
footer{margin-top:64px;border-top:1px solid #2c3627;padding-top:18px;font-size:12px;color:#7d8675;display:flex;justify-content:space-between}
</style></head><body><div class="wrap">
<header><div><div class="kicker">OLife · Back label · Colourway 01 Eucalyptus</div><h1>The Source <em>— a river cut through the glass</em></h1></div>
<div class="meta">Die-cut, 3 pieces<br>62 × 182 mm extent<br>750 mL Marasca · dark emerald</div></header>

<div id="hero">${bottle}
<div class="notes"><h2>The label is the landscape; the bottle is the water.</h2>
<p>An S-shaped channel is cut clean through the label, splitting it into two panels: <i>The Grove</i> above, <i>The Press</i> below. The dark emerald glass shows through the cut, so the bottle itself draws the river: a spring crossing the Sinai.</p>
<p>The channel opens into a pool where a third piece floats: a hot-foiled olive drop, the "O" of the wordmark set free. At the top right, one leaf of the line-drawn branch breaks the outline and is cut as part of the silhouette.</p>
<dl>
<dt>Stock</dt><dd><span class="sw" style="background:${C.paper}"></span>Uncoated cotton-textured eucalyptus, ${C.paper}, wet-strength, ice-bucket proof</dd>
<dt>Ink</dt><dd><span class="sw" style="background:${C.ink}"></span>Deep olive ${C.ink}, single pass, letterpress bite on headline type</dd>
<dt>Foil</dt><dd><span class="sw" style="background:${C.foil}"></span>Matte brushed antique gold ${C.foil}: drop, olives, river line, micro-text</dd>
<dt>Blind deboss</dt><dd>Two topographic contours tracing each bank of the cut, no ink</dd>
<dt>Die</dt><dd>One die, three pieces on a common liner, applied in register</dd>
</dl></div></div>

<section><h3>Flat artwork & anatomy</h3>
<div id="flat">${flat}
<div class="anatomy"><ol>
<li><b>The leaf break</b>The top-right leaf is part of the die-cut. Its veins are inked, and the branch grows from it across the crown in fine 0.17 mm line, with three foil olives.</li>
<li><b>Wordmark</b>The "O" is an olive drop with Didone-style stress: thin at the shoulder, heavy at the base. A small foil droplet hangs in its counter, and "Life" is set in a high-contrast serif.</li>
<li><b>Subhead</b>EXTRA VIRGIN OLIVE OIL in tracked small caps, then <i>Cold Pressed • Single Origin • Sinai, Egypt</i> in italic with foil bullets. A foil hairline with a diamond closes the header.</li>
<li><b>The story, set to the river</b>The copy is wrapped by measurement against the channel. Each line ends a fixed distance from the cut, so the ragged edge follows the water.</li>
<li><b>The cut & the pool</b>The channel is 3.4 to 4.2 mm wide and opens into a 17 mm pool. Each bank has two blind-debossed contours, and the Grove side also has one foil contour line.</li>
<li><b>Floating medallion</b>A separate foil olive drop sits in the pool, with "01 · SINAI" reversed out to the paper colour.</li>
<li><b>Bank micro-text</b>Foil type follows the lower bank: SINAI PENINSULA · 29.5°N 33.8°E · HAND-HARVESTED · MMXXVI.</li>
<li><b>The Press</b>Fine-line Nutrition Facts on hairline rules, a column of details headed in foil, a dashed coding window for inkjet lot and best-before, then the barcode zone, 750 mL ℮ and the GL 71 mark.</li>
</ol></div></div></section>

<section><h3>Separations</h3>
<div id="layers">
${layer('Stock', `<g fill="${C.paper}">${dieline}</g>`, 'Eucalyptus cotton, three pieces')}
${layer('Ink', `<rect x="-2" y="-2" width="${W + 4}" height="${H + 4}" fill="#fff"/>${layers.ink}`, 'Single colour 2C3A23', '#fff')}
${layer('Hot foil', `<rect x="-2" y="-2" width="${W + 4}" height="${H + 4}" fill="#fff"/>${layers.foil(C.foil)}`, 'Matte antique gold B69B5C', '#fff')}
${layer('Blind deboss', `<rect x="-2" y="-2" width="${W + 4}" height="${H + 4}" fill="#fff"/>${layers.deboss('#000', 0.3)}`, 'Male/female die, no ink', '#fff')}
${layer('Die & zones', `<rect x="-2" y="-2" width="${W + 4}" height="${H + 4}" fill="#fff"/><g fill="none" stroke="${C.cut}" stroke-width="0.25">${dieline}</g>${barcodeZone('#00AEEF')}`, 'CutContour + EAN-13 zone', '#fff')}
</div></section>
<footer><span>OLife · Single-origin extra virgin olive oil · Sinai, Egypt</span><span>Concept artwork. Confirm nutrition values, legal copy and EAN before plating.</span></footer>
</div></body></html>`;
}
function bottlePath(B) {
  const n = B.neck, cx = B.w / 2, r = 6;
  return `M${cx - n / 2},8 L${cx - n / 2},52 C${cx - n / 2},70 2,${B.sh - 18} 1.2,${B.sh}`
    + ` L0.6,${B.h - r} Q0.6,${B.h} ${r},${B.h} L${B.w - r},${B.h} Q${B.w - 0.6},${B.h} ${B.w - 0.6},${B.h - r}`
    + ` L${B.w - 1.2},${B.sh} C${B.w - 2},${B.sh - 18} ${cx + n / 2},70 ${cx + n / 2},52 L${cx + n / 2},8 Z`;
}

build().catch(e => { console.error(e); process.exit(1); });
