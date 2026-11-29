// L-ui-modernisation-207: per-selector style cost on tab clicks, 4x CPU. BASE=http://127.0.0.1:8792
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.waitForTimeout(3000);
  const cdp = await page.context().newCDPSession(page);
  const order = (process.env.TABS || 'dashboard,chat,notes,chat,timeline,library,notes').split(',');
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  for (const t of order) {
    const events = [];
    cdp.removeAllListeners('Tracing.dataCollected');
    cdp.on('Tracing.dataCollected', (d) => events.push(...d.value));
    const done = new Promise((r) => cdp.once('Tracing.tracingComplete', r));
    await cdp.send('Tracing.start', { categories: 'devtools.timeline,disabled-by-default-devtools.timeline,disabled-by-default-devtools.timeline.selectorstats,blink'+(process.env.STATS?',disabled-by-default-blink.debug':''), transferMode: 'ReportEvents' });
    const ms = await page.evaluate((t) => new Promise((ok) => { const t0 = performance.now(); document.getElementById(`tab-btn-${t}`).click(); requestAnimationFrame(() => setTimeout(() => ok(performance.now() - t0), 0)); }), t);
    await cdp.send('Tracing.end'); await done;
    let style = 0, layout = 0, n = 0; const sel = {};
    for (const e of events) {
      if (e.ph === 'X' && e.name === 'UpdateLayoutTree') { style += e.dur / 1000; n++; }
      if (e.ph === 'X' && e.name === 'Layout') layout += e.dur / 1000;
      const ss = e.args?.selector_stats?.selector_timings;
      if (ss) for (const r of ss) { const k = r['selector']; sel[k] = sel[k] || [0, 0, 0]; sel[k][0] += r['elapsed (us)'] ?? r.elapsed ?? 0; sel[k][1] += r['match_attempts'] ?? 0; sel[k][2] += r['fast_reject_count'] ?? 0; }
    }
    console.log(`== ${t}: click-to-raf+0 ${ms.toFixed(0)}ms, UpdateLayoutTree ${style.toFixed(0)}ms x${n}, Layout ${layout.toFixed(0)}ms`);
    const tot = Object.values(sel).reduce((a, r) => a + r[0], 0) / 1000, has = Object.entries(sel).filter(([k]) => k.includes(':has(')).reduce((a, [, r]) => a + r[0], 0) / 1000;
    if (process.env.STATS) console.log(`   selector total ${tot.toFixed(0)}ms, of which :has( ${has.toFixed(0)}ms (stats overhead inflates both)`);
    if (process.env.SEL) for (const [k, [us, a]] of Object.entries(sel).sort((a, b) => b[1][0] - a[1][0]).slice(0, 12)) console.log(`   ${(us/1000).toFixed(1).padStart(6)}ms att=${a} ${k.slice(0, 110)}`);
    await page.waitForTimeout(1200);
  }
  await browser.close();
})();
