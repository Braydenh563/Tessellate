// The owner, 2026-12-07: "the calculator widget keeps moving from left to right every time I scroll up and
// down, widgets should stay where they are positioned if not being edited". The grid packed itself
// (`row dense`), so one card growing (a Convert result, the heatmap's first paint) sent others to new columns.
// Grows three cards and scrolls the page; no card may change column, and no two cards in a column may overlap.
// Second phase (was dashhang.js, INBOX 513): the two requests their counts come from are held open, so Stats and Streak end on
// Retry, never "Loading…" for good, and Retry draws them.
// Third phase (L-ui-modernisation-402): with the widget requests held, the grid's loading outline scrolls with
// the page by the grid's own delta. Fourth (L-ui-modernisation-403): with widget data 2 s late, each card's
// place is the same at first load, after Edit layout then Done, and after a reload.
const { boot, fillLock } = require('./lib.js');
(async () => {
  const { browser, ctx, page } = await boot();
  await page.setViewportSize({ width: +process.env.W || 1600, height: +process.env.H || 820 });
  //: A notebook with no notes shows Capture alone (`bare`, dashboard-widgets.js), and CI's starts with none.
  await page.evaluate(async () => {
    if (allEntries.length) return;
    for (const content of ['Repot the basil', 'Library books are due', 'Soup: leeks, potato, thyme']) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content, category: 'General' }) });
    await loadEntries();
  });
  await page.waitForFunction(() => allEntries.length > 0, null, { timeout: 15000 });
  await page.evaluate(() => {
    window.__realFetch = window.fetch;
    window.fetch = (u, o) => /[/]insights[/]stats|[/]statistics[/]widgets/.test(String(u))
      ? new Promise((_, rej) => o?.signal?.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError'))))
      : window.__realFetch(u, o);
    //: The boot's own render left a request in flight that `fetchDashStats` would share for 2 s.
    dashStatsInflight = null;
    clearApiCache();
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
  const retried = stuck.every((t) => /try again/i.test(t)) && !/try again|loading/i.test(drawn);
  await page.evaluate(() => {
    window.fetch = (u, o) => (/preferences/.test(String(u)) ? window.__realFetch(u, o) : new Promise(() => {}));
    dashStatsInflight = null;
    renderDashboard();
  });
  await page.waitForTimeout(250);
  const tops = () => page.evaluate(() => ({
    grid: Math.round($('dash-grid').getBoundingClientRect().top),
    outline: Math.round(document.querySelector('.dash-grid-skeleton:not([style*="display: none"]) > .skeleton')?.getBoundingClientRect().top ?? NaN),
  }));
  const held = await tops();
  await page.evaluate(() => { $('tab-dashboard').scrollTop += 300; });
  await page.waitForTimeout(60);
  const scrolled = await tops();
  const follows = Number.isFinite(held.outline) && held.grid - scrolled.grid === 300 && held.outline - scrolled.outline === 300;
  await page.evaluate(() => { window.fetch = window.__realFetch; $('tab-dashboard').scrollTop = 0; });
  let slow = true;
  await ctx.route((u) => slow && !/[.](js|css|svg|png|woff2?|json)$|auth|preferences|^[/]entries$|^[/]$/.test(u.pathname), async (r) => {
    await new Promise((z) => setTimeout(z, 2000));
    r.continue().catch(() => {});
  });
  const places = () => page.evaluate(() => [...document.querySelectorAll('#dash-grid > .dash-widget')].filter((c) => c.getClientRects().length).map((c) => {
    const r = c.getBoundingClientRect();
    return `${c.dataset.widget}@${Math.round(r.left)},${Math.round(r.top + $('tab-dashboard').scrollTop)}`;
  }).join(' ') + ' | ' + [...$('tab-dashboard').children].filter((c) => c.getClientRects().length).map((c) => `${c.id || c.className.split(' ')[0]}:${Math.round(c.getBoundingClientRect().height)}`).join(' '));
  const reload = async () => {
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(800);
    if (await page.isVisible('#lock-password')) await fillLock(page);
    await page.waitForTimeout(9500);
    return places();
  };
  const first = await reload();
  slow = false;
  await page.evaluate(() => $('dash-edit').click());
  await page.waitForTimeout(3000);
  await page.evaluate(() => $('dash-edit').click());
  await page.waitForTimeout(4000);
  const done = await places();
  slow = true;
  const reloaded = await reload();
  const same = first === done && done === reloaded;
  const ok = before.length > 8 && moved.length === 0 && overlaps.length === 0 && retried && follows && same;
  console.log(JSON.stringify({ cards: before.length, moved, overlaps, stuck, drawn, held, scrolled, follows, first, done, reloaded, same, ok }));
  await browser.close();
  process.exit(ok ? 0 : 1);
})();
