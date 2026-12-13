// Every dashboard widget fits its card (the owner, 2026-12-13: the Scientific Calculator's pad ran 165px past its
// card over the next column, and the Stopwatch's icons ran over its text).
//
// Per window width and device scale: show every widget, put the Calculator in Scientific and Rad, run a stopwatch with
// an hours-long figure, then count the descendants whose box runs past their `.dash-widget` card (0 is the target;
// a descendant inside a scrolling or clipping ancestor is counted apart as `clipped`, and the Stopwatch row's own
// clip hid its Stop button, so the figure is the row's, not the card's) and the leaf controls and text of the
// five tool widgets that overlap another.
//
//   BASE=http://127.0.0.1:8781 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers NODE_PATH=/opt/node22/lib/node_modules \
//     SCRATCH=. THEME=dark node dashfit.js          (WIDTHS=1280,1536 SCALES=1 narrow it)
// Exits 1 when any widget spills or overlaps, with the first three offenders named.
const { boot } = require('./lib.js');
const widths = (process.env.WIDTHS || '1280,1536,1920,700,390').split(',').map(Number);
const scales = (process.env.SCALES || '1,1.25').split(',').map(Number);

(async () => {
  let bad = 0;
  for (const scale of scales) for (const width of widths) {
    const { browser, page } = await boot({ viewport: { width, height: 1000 }, scale });
    await page.evaluate(async () => {
      if (!(allEntries && allEntries.length)) {
        for (let i = 0; i < 14; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Note ${i}: finish the project plan\n- [ ] step one\n- [ ] step two`, tags: ['tag' + (i % 4)], defer_filing: true }) });
      }
      await loadEntries();
      await saveDashLayout({ order: Object.keys(DASH_WIDGETS), hidden: [], wide: [], narrow: [], columns: {} });
      await switchTab('dashboard');
      await renderDashboard();
    });
    await page.waitForTimeout(3500);
    await page.evaluate(() => {
      const calc = document.querySelector('[data-widget="calculator"]');
      const press = (name) => [...calc.querySelectorAll('button')].find((b) => b.textContent.trim() === name)?.click();
      press('Scientific');
      press('Rad');
      document.querySelector('[data-widget="stopwatch"] button[data-clock-focus]')?.click();
    });
    await page.waitForTimeout(1200);
    const r = await page.evaluate(() => {
      const grid = document.getElementById('dash-grid');
      const out = { cols: getComputedStyle(grid).gridTemplateColumns.split(' ').length, cards: 0, spill: 0, clipped: 0, overlap: 0, bad: [] };
      // An hours-long figure is the widest the row gets; the 1s repaint is not awaited, so set it and measure at once.
      const time = document.querySelector('[data-widget="stopwatch"] .clock-time');
      if (time) time.textContent = '01:01:41';
      for (const card of grid.querySelectorAll('.dash-widget')) {
        const cr = card.getBoundingClientRect();
        if (!cr.width) continue;
        out.cards++;
        let spill = 0, clipped = 0, overlap = 0;
        const named = [];
        for (const el of card.querySelectorAll('*')) {
          const r = el.getBoundingClientRect();
          if (!r.width || !r.height) continue;
          const cs = getComputedStyle(el);
          if (cs.visibility === 'hidden' || cs.display === 'none' || el.closest('.hidden')) continue;
          if (r.right <= cr.right + 0.5 && r.left >= cr.left - 0.5) continue;
          //: The nearest ancestor that clips or scrolls decides. A scroller (auto, scroll) excuses what it holds; a clip or
          //: hidden row hides a control for good, so a button or field it cuts off is a spill like any other.
          let clipper = null;
          for (let p = el.parentElement; p && p !== card; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') { clipper = p; break; }
          if (clipper) {
            const o = getComputedStyle(clipper).overflowX, cb = clipper.getBoundingClientRect();
            const lost = /^(clip|hidden)$/.test(o) && /^(BUTTON|INPUT|SELECT)$/.test(el.tagName) && (r.right > cb.right + 0.5 || r.left < cb.left - 0.5);
            if (!lost) { clipped++; continue; }
          }
          spill++;
          if (named.length < 3) named.push(`${el.tagName}.${String(el.className).slice(0, 30)} +${Math.round(r.right - cr.right)}`);
        }
        if (/^(calculator|stopwatch|clock|convert|alarm)$/.test(card.dataset.widget)) {
          const leaves = [...card.querySelectorAll('button, input:not(.select-native-hidden), select, p, h2, h3, .clock-time, .clock-name, .calc-figure, .calc-read')]
            .filter((e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && getComputedStyle(e).visibility !== 'hidden' && !e.closest('.hidden'); });
          for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) {
            if (leaves[i].contains(leaves[j]) || leaves[j].contains(leaves[i])) continue;
            const a = leaves[i].getBoundingClientRect(), b = leaves[j].getBoundingClientRect();
            if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1.5) overlap++;
          }
        }
        out.spill += spill; out.clipped += clipped; out.overlap += overlap;
        if (spill || overlap) out.bad.push({ w: card.dataset.widget, spill, overlap, named });
      }
      return out;
    }).catch((e) => ({ error: String(e) }));
    const ok = !r.error && r.cards > 30 && !r.spill && !r.overlap;
    if (!ok) bad++;
    console.log(JSON.stringify({ width, scale, ...r, ok }));
    await browser.close();
  }
  process.exit(bad ? 1 : 0);
})();
