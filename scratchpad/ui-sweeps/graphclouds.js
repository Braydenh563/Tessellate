// The Web with its clouds named: a picture, and what is measured on it.
// BASE=http://127.0.0.1:8781 OUT=/tmp/shots VP=1366x768 THEME=dark TOUCH=1 node scratchpad/ui-sweeps/graphclouds.js
// Prints the zoom and the names that clash or leave the map's clear room. Exits 1 on any.
const path = require('path');
const { boot } = require('./lib.js');

(async () => {
  const [width, height] = (process.env.VP || '1366x768').split('x').map(Number);
  const context = process.env.TOUCH ? { hasTouch: true, isMobile: true } : {};
  const { browser, page } = await boot({ viewport: { width, height }, ...context });
  await page.evaluate(() => switchTab('graph'));
  await page.waitForFunction(() => window.gcTab?.nodes?.length || (typeof gcTab !== 'undefined' && gcTab.nodes?.length), null, { timeout: 30000 });
  await page.evaluate(() => {
    const list = document.getElementById('graph-layout');
    list.value = 'force';
    list.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await page.waitForTimeout(3000);
  await page.waitForFunction(() => !gcTab.layoutRunning && !gcTab.fitCheck, null, { timeout: 40000 });
  await page.waitForTimeout(3000);
  const got = await page.evaluate(() => {
    const s = gcTab;
    const t = s.transform;
    const names = (s.groupPlates || []).map((p) => ({ name: p.cloud.name, l: t.applyX(p.left), r: t.applyX(p.right), t: t.applyY(p.top), b: t.applyY(p.bottom) }));
    const dock = document.querySelector('#graph-card > .graph-overlay > .dock')?.getBoundingClientRect().bottom ?? 0;
    const top = dock - s.canvas.getBoundingClientRect().top;
    const out = names.filter((n) => n.l < 0 || n.r > s.dims.w || n.t < top || n.b > s.dims.h).map((n) => n.name);
    const clash = names.filter((n, i) => names.some((m, j) => j < i && n.l < m.r && m.l < n.r && n.t < m.b && m.t < n.b)).map((n) => n.name);
    return { notes: s.nodes.length, k: +t.k.toFixed(2), names: names.length, out, clash };
  });
  console.log(JSON.stringify(got));
  if (process.env.OUT) await page.screenshot({ path: path.join(process.env.OUT, `graphclouds-${got.notes}-${width}${process.env.THEME || ''}.png`) });
  await browser.close();
  process.exit(got.out.length + got.clash.length ? 1 : 0);
})();
