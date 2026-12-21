// L-graph-2137: the phone graph at 2,000 notes: how much of the map its overlays cover, and the legend's reach. WIDTH, HEIGHT, SHOT
const { chromium } = require('playwright');
const { quietFirstRun, fillLock } = require('./lib.js');
const BASE = process.env.BASE || 'http://127.0.0.1:8781';
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: Number(process.env.WIDTH || 390), height: Number(process.env.HEIGHT || 844) }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await ctx.addInitScript(() => { try { localStorage.setItem('theme', 'light'); localStorage.setItem('onboardingDone', '1'); localStorage.setItem('tourDone', '1'); } catch (e) {} });
  await quietFirstRun(ctx);
  const page = await ctx.newPage();
  await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#lock-password', { state: 'visible', timeout: 20000 });
  await fillLock(page, 'testpassword123');
  await page.waitForTimeout(3000);
  await page.evaluate(() => { const o = document.getElementById('onboarding-overlay'); if (o) o.classList.add('hidden'); });
  await page.evaluate((l) => { prefs.set('graph-layout', l); }, process.env.LAYOUT || 'force');
  await page.evaluate(async () => { await whenScriptsLoaded(); await ensureModule('graph'); switchTab('graph'); });
  await page.waitForTimeout(Number(process.env.WAIT || 20000));
  const r = await page.evaluate((TOAST) => {
    const map = document.getElementById('graph-canvas')?.getBoundingClientRect() || gcTab.canvas.getBoundingClientRect();
    const rects = [];
    for (const sel of ['#graph-card > .graph-overlay > .dock', '.graph-legend-row', '#graph-minimap', '.graph-zoom', '#graph-selection-dock', '#graph-options', '#graph-help-panel', '.graph-toast', ...(TOAST ? ['.toast'] : [])]) {
      for (const el of document.querySelectorAll(sel)) {
        const b = el.getBoundingClientRect(); const cs = getComputedStyle(el);
        if (b.width < 2 || b.height < 2 || cs.visibility === 'hidden' || cs.display === 'none') continue;
        rects.push({ sel, l: Math.max(b.left, map.left), t: Math.max(b.top, map.top), r: Math.min(b.right, map.right), b: Math.min(b.bottom, map.bottom), full: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)] });
      }
    }
    // union area by a 4 px grid
    const g = 4; let cov = 0, tot = 0;
    for (let y = map.top; y < map.bottom; y += g) for (let x = map.left; x < map.right; x += g) { tot++; if (rects.some((q) => x >= q.l && x < q.r && y >= q.t && y < q.b)) cov++; }
    const lg = document.getElementById('graph-legend');
    const items = [...document.querySelectorAll('#graph-legend .legend-item')].map((e) => { const b = e.getBoundingClientRect(); return { n: e.textContent.trim().slice(0, 12), seen: b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight }; });
    return { map: [Math.round(map.width), Math.round(map.height)], covered: +(100 * cov / tot).toFixed(1), rects: rects.map((q) => [q.sel, q.full].join(' ')), legend: lg && { sw: lg.scrollWidth, cw: lg.clientWidth, sh: lg.scrollHeight, ch: lg.clientHeight, overflow: getComputedStyle(lg).overflow }, hidden: items.filter((i) => !i.seen).map((i) => i.n), shown: items.filter((i) => i.seen).length };
  }, !!process.env.TOAST);
  console.log(JSON.stringify(r));
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
  await browser.close();
})();
