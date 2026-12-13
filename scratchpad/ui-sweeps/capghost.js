//: One-off probe: the Capture box's placeholder before and after focus (owner 2026-12-13).
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1400, height: 900 }, buddy: 'off' });
  await page.evaluate(() => { switchTab('notes'); window.showNotesSection && showNotesSection('capture'); });
  await page.waitForTimeout(1500);
  const m = () => page.evaluate(() => {
    const b = document.getElementById('entry-content');
    const surf = [...document.querySelectorAll('.note-surface')].filter(e => e.getBoundingClientRect().width).map(e => { const c = getComputedStyle(e); const r = e.getBoundingClientRect(); const p = getComputedStyle(e, '::before'); return { cls: e.className.slice(0, 60), fs: c.fontSize, pad: c.padding, x: r.x, y: r.y, before: p.content.slice(0, 40), bfs: p.fontSize, btop: p.top, bleft: p.left }; }); const cs = getComputedStyle(b); const r = b.getBoundingClientRect();
    const ph = getComputedStyle(b, '::placeholder');
    return { fs: cs.fontSize, lh: cs.lineHeight, pad: cs.padding, x: r.x, y: r.y, w: r.width, h: r.height, phFs: ph.fontSize, phLs: ph.letterSpacing, ff: cs.fontFamily.slice(0, 40), sheets: document.styleSheets.length, ae: document.activeElement?.id || document.activeElement?.className, surf };
  });
  console.log('before', JSON.stringify(await m()));
  await page.mouse.click(400, 300); await page.waitForTimeout(2500);
  console.log('after ', JSON.stringify(await m()));
  console.log('cm', JSON.stringify(await page.evaluate(() => { const q = s => document.querySelector('.note-composer ' + s); const r = e => e && { fs: getComputedStyle(e).fontSize, pad: getComputedStyle(e).padding, lh: getComputedStyle(e).lineHeight, x: e.getBoundingClientRect().x, y: e.getBoundingClientRect().y }; return { content: r(q('.cm-content')), ph: r(q('.cm-placeholder')), line: r(q('.cm-line')), ta: r(document.getElementById('entry-content')) }; })));
  await browser.close();
})();
