// Print an SVG to a one-page vector PDF with Chromium: node tools/svg2pdf.js in.svg out.pdf width_mm height_mm
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [inp, out, wmm, hmm] = process.argv.slice(2);
  const svg = fs.readFileSync(inp, 'utf8')
    .replace(/width="[^"]*" height="[^"]*"/, `width="${wmm}mm" height="${hmm}mm"`);
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.setContent(`<html><head><style>@page{size:${wmm}mm ${hmm}mm;margin:0}html,body{margin:0;padding:0}svg{display:block}</style></head><body>${svg}</body></html>`);
  await p.pdf({ path: out, width: `${wmm}mm`, height: `${hmm}mm`, printBackground: true, preferCSSPageSize: true,
                margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  await b.close();
})();
