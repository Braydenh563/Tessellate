// L-ui-modernisation-479: one page column on every tab. Prints, per tab and
// viewport, the left/right x of the tab page's visible direct children (the
// header/hero/search rows and the body), so two width families show as two pairs.
//   BASE=http://127.0.0.1:8791 node scratchpad/ui-sweeps/page-width.js [widths]
const { boot } = require('./lib.js');
const TABS = ['dashboard', 'notes', 'chat', 'library', 'reminders', 'timeline', 'graph', 'documents'];
(async () => {
  const widths = (process.argv[2] || '2560,1440,390').split(',').map(Number);
  for (const w of widths) {
    const { browser, page } = await boot({ viewport: { width: w, height: w > 1000 ? 1200 : 800 } });
    console.log(`--- viewport ${w}`);
    for (const t of TABS) {
      await page.evaluate((n) => switchTab(n), t);
      await page.waitForTimeout(900);
      if (t === 'timeline') {
        await page.click('#timeline-view-table'); await page.waitForTimeout(700);
        const cols = await page.evaluate(() => [...document.querySelectorAll('#timeline-table thead th')].filter((th) => th.getBoundingClientRect().width > 0).map((th) => th.textContent.trim().slice(0, 8) + '@' + Math.round(th.getBoundingClientRect().left)));
        console.log('  timeline table columns', cols.join(' '));
      }
      const r = await page.evaluate((n) => {
        const pg = document.getElementById('tab-' + n);
        const flat = (el) => [...el.children].flatMap((c) => (getComputedStyle(c).display === 'contents' ? flat(c) : [c]));
        const rows = flat(pg).map((c) => {
          const b = c.getBoundingClientRect(), cs = getComputedStyle(c);
          return { id: c.id || c.className.toString().split(' ')[0], l: Math.round(b.left), r: Math.round(b.right), h: Math.round(b.height), vis: cs.display !== 'none' && b.height > 8 && b.width > 120 };
        }).filter((x) => x.vis);
        const col = (sel) => { const e = pg.querySelector(sel); if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.right)]; };
        return { rows, words: col('.tl-col-words, [data-col="words"], th.words'), title: col('.tl-col-title, [data-col="title"], th.title') };
      }, t);
      const set = [...new Set(r.rows.map((x) => x.l + '-' + x.r))];
      console.log(t.padEnd(10), set.join(' | '), r.rows.map((x) => `${x.id}:${x.l}-${x.r}`).join(' '));
    }
    await browser.close();
  }
})();
