// A first visit to each Settings section, the pointer resting DWELL ms on its row before the press (L-ui-modernisation-6800):
// ms from the press until the section can be seen with nothing of it still coming, and the longest main-thread task.
//   BASE=http://127.0.0.1:8791 CPU=1 DWELL=120 RUNS=3 ONLY=general,personas node scratchpad/ui-sweeps/settingsahead.js
const { boot } = require('./lib.js');
const RUNS = +(process.env.RUNS || 3), DWELL = +(process.env.DWELL || 120), CPU = +(process.env.CPU || 1);
const ONLY = (process.env.ONLY || 'preferences,general,searchindex,personas,account,help,models,tasks,data,about,shortcuts,skills').split(',');
const mid = (a) => a.sort((x, y) => x - y)[a.length >> 1];
(async () => {
  const all = Object.fromEntries(ONLY.map((n) => [n, { ms: [], task: [] }]));
  for (let run = 0; run < RUNS; run++) {
    const { browser, page } = await boot({ width: 1280, height: 800 });
    await page.waitForTimeout(2500);
    await page.evaluate(() => { window.__long = []; new PerformanceObserver((l) => l.getEntries().forEach((e) => __long.push([e.startTime, e.duration]))).observe({ type: 'longtask' }); return openSettingsModal('appearance'); });
    await page.waitForTimeout(1500);
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: CPU });
    let t = 0; const asks = [];
    if (process.env.ASKS) page.on('request', (r) => { if (/^(fetch|xhr|script)$/.test(r.resourceType())) { const at = Date.now() - t; r.response().then(() => asks.push(`${at}+${Date.now() - t - at} ${new URL(r.url()).pathname}`)).catch(() => {}); } });
    for (const name of ONLY) {
      const row = page.locator(`#settings-nav button[data-section="${name}"]`).first();
      await row.scrollIntoViewIfNeeded();
      const box = await row.boundingBox();
      await page.mouse.move(5, 5);
      await page.waitForTimeout(150);
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.waitForTimeout(DWELL);
      await page.evaluate((n) => {
        window.__came = null;
        addEventListener('pointerdown', () => {
          const t0 = performance.now();
          const look = () => {
            const pane = document.getElementById(`settings-${n}`);
            const seen = pane && !pane.closest('.hidden, .page-arriving') && !document.querySelector('.page-staying');
            if (seen) window.__came = [t0, performance.now() - t0]; else requestAnimationFrame(look);
          };
          requestAnimationFrame(look);
        }, { once: true, capture: true });
      }, name);
      t = Date.now(); asks.length = 0;
      await page.mouse.down(); await page.mouse.up();
      await page.waitForFunction(() => window.__came, null, { timeout: 8000 }).catch(() => {});
      await page.waitForTimeout(350);
      const [ms, task] = await page.evaluate(() => [window.__came?.[1] ?? 9999, Math.max(0, ...__long.filter(([t]) => t >= (window.__came?.[0] ?? 0) - 5).map(([, d]) => d))]);
      if (process.env.ASKS) console.log(name, Math.round(ms), asks.join(' | '));
      all[name].ms.push(Math.round(ms)); all[name].task.push(Math.round(task));
    }
    await browser.close();
  }
  for (const [n, v] of Object.entries(all)) console.log(n.padEnd(12), `came ${mid(v.ms)} (${v.ms.join(' ')})`, `task ${mid(v.task)}`);
})();
