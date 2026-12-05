// Contrast of "Generate from path" (owner bug H) on a real trace, both themes,
// rest and open. BASE=... THEME unused: set per run.
const { boot } = require('./lib.js');
const nums = (c) => c.match(/[\d.]+/g).map(Number);
const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
const lum = ([r, g, b]) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return +((x + 0.05) / (y + 0.05)).toFixed(2); };
(async () => {
  for (const theme of ['light', 'dark']) {
    process.env.THEME = theme;
    const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
    await page.evaluate(() => switchTab('graph'));
    await page.waitForTimeout(3000);
    const pair = await page.evaluate(() => { const e = (gcEdges || []).find((x) => (x.kind === 'link' || x.kind === 'thread') && x.source && x.target && !x.source.isGroup && !x.target.isGroup && Number.isInteger(Number(x.source.id)) && Number.isInteger(Number(x.target.id)) && x.source.id !== x.target.id); return e ? { from: e.source.id, to: e.target.id } : null; });
    if (!pair) { console.log(theme, 'no edge'); await browser.close(); continue; }
    await page.evaluate(async (p) => { setTraceEnd('from', p.from); setTraceEnd('to', p.to); await runTrace(); }, pair);
    await page.waitForTimeout(1500);
    const rows = await page.evaluate(() => {
      const s = document.querySelector('.graph-trace-story > summary');
      if (!s) return null;
      const grab = () => {
        const cs = getComputedStyle(s);
        // walk up for the first opaque ground
        let g = s.parentElement, ground = 'rgb(255,255,255)';
        const stack = [];
        for (let el = s; el; el = el.parentElement) { const b = getComputedStyle(el).backgroundColor; if (b && b !== 'rgba(0, 0, 0, 0)' && b !== 'transparent') stack.push(b); }
        return { border: cs.borderTopWidth + ' ' + cs.borderTopColor, color: cs.color, bg: cs.backgroundColor, ground: stack, op: cs.opacity, text: s.textContent.trim() };
      };
      const out = { rest: grab() };
      s.parentElement.open = true; out.open = grab(); s.parentElement.open = false;
      return out;
    });
    console.log(theme, JSON.stringify(rows));
    await browser.close();
  }
})();
