// The document find panel (owner, 2026-12-20): one compact floating widget. Measured, not looked at:
// panel height collapsed and expanded, rows per state, Find and Replace field widths, editor visible height before and after,
// highlight layers per match, the current match clear of the panel, keyboard order.
//   BASE=http://127.0.0.1:8796 THEME=dark node scratchpad/ui-sweeps/docfindbar.js   (WIDTHS=1440,1024,390)
const { boot } = require('./lib.js');
const { openDoc } = require('./docopen.js');

const WIDTHS = (process.env.WIDTHS || '1440,1024,390').split(',').map(Number);
const words = Array.from({ length: 120 }, (_, i) => `Line ${i} the budget plan and a Budget note.`).join('\n\n');
let failures = 0;
const check = (ok, what) => { if (!ok) failures += 1; console.log(ok ? 'ok  ' : 'FAIL', what); };

(async () => {
  for (const width of WIDTHS) {
    const { browser, page } = await boot({ viewport: { width, height: 800 } });
    await openDoc(page, { title: `Find ${width}`, content: words });
    const ed = () => page.evaluate(() => { const r = document.querySelector('#doc-editor .cm-scroller').getBoundingClientRect(); return Math.round(r.height); });
    const before = await ed();
    await page.keyboard.press('Control+f');
    await page.waitForSelector('.cm-search');
    await page.fill('.cm-search input[name=search]', 'budget');
    await page.waitForTimeout(300);
    const panel = () => page.evaluate(() => {
      const p = document.querySelector('#doc-editor .cm-panels-top'); const s = p.querySelector('.cm-search');
      const R = (e) => e.getBoundingClientRect();
      const kids = [...s.querySelectorAll('input, button')].filter((e) => e.checkVisibility()).map((e) => R(e));
      const rows = new Set(kids.map((r) => Math.round(r.top / 8))).size;
      const find = R(s.querySelector('input[name=search]')); const rep = s.querySelector('input[name=replace]');
      return { h: Math.round(R(p).height), w: Math.round(R(p).width), rows, find: Math.round(find.width), replace: rep.checkVisibility() ? Math.round(R(rep).width) : null,
        count: s.querySelector('.cm-search-count').textContent, right: Math.round(R(p).right), vw: innerWidth };
    });
    const a = await panel();
    const during = await ed();
    console.log(width, process.env.THEME || 'light', 'collapsed', JSON.stringify(a), 'editor', before, '->', during);
    check(width < 600 || a.h <= 44, `${width} collapsed height ${a.h} <= 44`);
    check(width < 600 || a.rows === 1, `${width} collapsed rows ${a.rows}`);
    check(a.w <= 640, `${width} width ${a.w} <= 640`);
    check(!before || before === during, `${width} editor height unchanged ${before} -> ${during}`);
    await page.click('.cm-search .cm-search-chevron');
    await page.waitForTimeout(200);
    const b = await panel();
    console.log(width, 'expanded', JSON.stringify(b));
    check(width < 600 || b.h <= 80, `${width} expanded height ${b.h} <= 80`);
    check(width < 600 || b.rows === 2, `${width} expanded rows ${b.rows}`);
    check(Math.abs(b.find - b.replace) <= 1, `${width} field widths equal ${b.find} / ${b.replace}`);
    // Stepping: the current match clear of the panel, and highlight layers on it.
    for (let i = 0; i < 6; i++) await page.keyboard.press('Control+g').catch(() => {});
    await page.focus('.cm-search input[name=search]');
    for (let i = 0; i < 25; i++) await page.keyboard.press('Enter');
    await page.waitForTimeout(300);
    const m = await page.evaluate(() => {
      const cur = document.querySelector('.cm-searchMatch-selected'); const p = document.querySelector('#doc-editor .cm-panels-top');
      if (!cur) return { none: true };
      const r = cur.getBoundingClientRect(); const pr = p.getBoundingClientRect();
      const all = [...document.querySelectorAll('#doc-editor .cm-content :is(.cm-searchMatch, .cm-selectionMatch)')];
      const over = all.filter((e) => { const x = e.getBoundingClientRect(); return x.left < r.right && x.right > r.left && x.top < r.bottom && x.bottom > r.top; });
      const filled = over.filter((e) => { const c = getComputedStyle(e).backgroundColor; return c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent'; });
      const outlined = over.filter((e) => getComputedStyle(e).outlineStyle !== 'none' && parseFloat(getComputedStyle(e).outlineWidth) > 0);
      return { clearOfPanel: r.top >= pr.bottom - 1 || r.left >= pr.right || r.right <= pr.left, top: Math.round(r.top), panelBottom: Math.round(pr.bottom), elements: over.length, filled: filled.length, outlined: outlined.length,
        counts: document.querySelectorAll('.cm-searchMatch').length, text: document.querySelector('.cm-search-count').textContent };
    });
    console.log(width, 'match', JSON.stringify(m));
    check(!m.none && m.clearOfPanel, `${width} current match clear of the panel`);
    check(!m.none && m.elements === 1 && m.filled === 1 && m.outlined === 0, `${width} one highlight element per match, no outline`);
    // Stepping backwards up the page: every current match stays below the panel's bottom edge.
    let hidden = 0;
    for (let i = 0; i < 60; i++) {
      await page.keyboard.press('Shift+Enter');
      await page.waitForTimeout(80);
      const under = await page.evaluate(() => { const c = document.querySelector('.cm-searchMatch-selected'); if (!c) return false; const r = c.getBoundingClientRect(); const p = document.querySelector('#doc-editor .cm-panels-top').getBoundingClientRect(); return r.bottom > p.top && r.top < p.bottom && r.right > p.left && r.left < p.right; });
      if (under) hidden += 1;
    }
    check(hidden === 0, `${width} current match under the panel on ${hidden} of 60 steps`);
    // Keyboard order and Escape.
    await page.focus('.cm-search .cm-search-chevron');
    const order = [];
    for (let i = 0; i < 14; i++) { await page.keyboard.press('Tab'); order.push(await page.evaluate(() => document.activeElement.name || document.activeElement.className.slice(0, 20))); }
    console.log(width, 'tab order', order.join(' > '));
    await page.focus('.cm-search input[name=search]');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    check(await page.evaluate(() => !document.querySelector('.cm-search')), `${width} Escape closes`);
    await browser.close();
  }
  console.log(failures ? `${failures} FAILED` : 'all passed');
  process.exit(failures ? 1 : 0);
})();
