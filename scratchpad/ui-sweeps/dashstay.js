// The owner, 2026-12-07: "the calculator widget keeps moving from left to right every time I scroll up and
// down, widgets should stay where they are positioned if not being edited". The grid packed itself
// (`row dense`), so one card growing (a Convert result, the heatmap's first paint) sent others to new columns.
// Grows three cards and scrolls the page; no card may change column, and no two cards in a column may overlap.
// Second phase (was dashhang.js, INBOX 513): the stats request is held open, so Stats and Streak end on
// Retry, never "Loading…" for good, and Retry draws them.
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot();
  await page.setViewportSize({ width: 1600, height: 820 });
  await page.evaluate(() => {
    window.__realFetch = window.fetch;
    window.fetch = (u, o) => String(u).includes('/insights/stats')
      ? new Promise((_, rej) => o?.signal?.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError'))))
      : window.__realFetch(u, o);
    //: The boot's own render left a request in flight that `fetchDashStats` would share for 2 s.
    dashStatsInflight = null;
    prefsCache.dashboard_layout = { order: [...DASH_DEFAULT_SHOWN, 'calculator', 'stopwatch', 'alarm', 'convert', 'stats', 'streak'], hidden: [] };
    switchTab('dashboard'); renderDashboard();
  });
  await page.waitForTimeout(6000);
  const read = () => page.evaluate(() => [...document.querySelectorAll('#dash-grid > .dash-widget')].filter((c) => c.getClientRects().length).map((c) => {
    const r = c.getBoundingClientRect();
    return { w: c.dataset.widget, left: Math.round(r.left), top: r.top + scrollY, bottom: r.bottom + scrollY, right: Math.round(r.right) };
  }));
  const before = await read();
  await page.evaluate(() => ['convert', 'calculator', 'digest'].forEach((w, i) => {
    const body = document.querySelector(`[data-widget="${w}"] .dash-body`) || document.querySelector(`[data-widget="${w}"]`);
    if (!body) return;
    const grow = document.createElement('div'); grow.style.blockSize = `${40 + i * 30}px`; body.append(grow);
  }));
  for (const dy of [600, 600, -600, -600]) { await page.mouse.wheel(0, dy); await page.waitForTimeout(500); }
  await page.waitForTimeout(800);
  const after = await read();
  const moved = after.filter((a) => { const b = before.find((x) => x.w === a.w); return b && b.left !== a.left; }).map((a) => a.w);
  const overlaps = [];
  for (const a of after) for (const b of after) {
    if (a.w < b.w && a.left < b.right && b.left < a.right && a.top < b.bottom - 1 && b.top < a.bottom - 1) overlaps.push(`${a.w}/${b.w}`);
  }
  await page.waitForTimeout(8000);
  const body = (w) => page.evaluate((w) => document.querySelector(`[data-widget="${w}"] .dash-body`)?.textContent.trim().slice(0, 40) || '', w);
  const stuck = [await body('stats'), await body('streak')];
  await page.evaluate(() => { window.fetch = window.__realFetch; document.querySelector('[data-widget="stats"] .dash-body button')?.click(); });
  await page.waitForTimeout(1500);
  const drawn = await body('stats');
  const retried = stuck.every((t) => /retry/i.test(t)) && !/retry|loading/i.test(drawn);
  const ok = before.length > 8 && moved.length === 0 && overlaps.length === 0 && retried;
  console.log(JSON.stringify({ cards: before.length, moved, overlaps, stuck, drawn, ok }));
  await browser.close();
  process.exit(ok ? 0 : 1);
})();
