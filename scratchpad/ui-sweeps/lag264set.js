// L-ui-modernisation-264: open Settings from the graph at 4x; long frames with their scripts.
const { boot, setBuddy, pinFullFigure } = require('./lib');
(async () => {
  const { browser, page } = await boot();
  if (process.env.BUDDY) { await setBuddy(page, process.env.BUDDY); await page.reload({ waitUntil: 'domcontentloaded' }); await page.fill('#lock-password', 'testpassword123').catch(() => {}); await page.click('#lock-submit').catch(() => {}); }
  await page.waitForSelector('#settings-btn', { state: 'visible' });
  await page.evaluate(() => (location.hash = '#/graph'));
  await page.waitForTimeout(6000);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await page.evaluate(() => {
    window.__lf = []; window.__ev = [];
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lf.push({ t: Math.round(e.startTime), d: Math.round(e.duration), blk: Math.round(e.blockingDuration), rs: Math.round(e.renderStart ? e.startTime + e.duration - e.renderStart : 0), sl: Math.round(e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0), s: e.scripts.map((s) => `${(s.sourceURL || '').split('/').pop().replace(/\?.*/, '')}:${s.sourceFunctionName || ''}<${s.invoker}> ${Math.round(s.duration)} fl${Math.round(s.forcedStyleAndLayoutDuration)}`) }); }).observe({ type: 'long-animation-frame', buffered: false });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__ev.push(`${e.name} ${Math.round(e.duration)} w${Math.round(e.processingStart - e.startTime)} r${Math.round(e.processingEnd - e.processingStart)}`); }).observe({ type: 'event', durationThreshold: 16 });
  });
  if (process.env.TRACE) await browser.startTracing(page, { categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'disabled-by-default-devtools.timeline.stack'] });
  const t0 = await page.evaluate(() => performance.now());
  await page.click('#settings-btn');
  await page.waitForSelector('#avatar-buddy', { state: 'attached', timeout: 20000 });
  await page.waitForTimeout(3000);
  if (process.env.TRACE) {
    const ev = JSON.parse((await browser.stopTracing()).toString()).traceEvents;
    for (const e of ev) {
      if (!['Layout', 'UpdateLayoutTree'].includes(e.name) || (e.dur || 0) < 3000) continue;
      const st = e.args?.beginData?.stackTrace || e.args?.data?.stackTrace;
      if (!st) continue;
      console.log(e.name, (e.dur / 1000).toFixed(1), 'ms', e.args?.elementCount || e.args?.beginData?.dirtyObjects || '', st.slice(0, 5).map((f) => `${f.functionName}@${(f.url || '').split('/').pop().replace(/\?.*/, '')}:${f.lineNumber + 1}`).join(' < '));
    }
  }
  const out = await page.evaluate(() => ({ lf: window.__lf, ev: window.__ev }));
  console.log('t0', Math.round(t0));
  for (const f of out.lf.filter((f) => f.d > 50)) console.log('LF', JSON.stringify(f));
  console.log('EV', out.ev.slice(0, 8).join(' | '));
  await browser.close();
})();
