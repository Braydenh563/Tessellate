// L-ui-modernisation-264: pointerout lag on the dashboard dock at 4x CPU. Prints event timing
// entries (wait/run/paint) and the long animation frames' scripts around each hover-out.
const { boot, setBuddy, pinFullFigure } = require('./lib');
(async () => {
  const { browser, page } = await boot();
  await page.waitForSelector('#dash-find', { state: 'visible' });
  if (process.env.BUDDY) await setBuddy(page, process.env.BUDDY);
  await pinFullFigure(page);
  await page.waitForTimeout(4000);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.RATE || 4) });
  await page.evaluate(() => {
    window.__ev = []; window.__lf = [];
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__ev.push({ n: e.name, t: Math.round(e.startTime), d: e.duration, w: Math.round(e.processingStart - e.startTime), r: Math.round(e.processingEnd - e.processingStart), tg: e.target ? (e.target.id || e.target.className || e.target.tagName) : '' }); }).observe({ type: 'event', durationThreshold: 16, buffered: false });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lf.push({ t: Math.round(e.startTime), d: Math.round(e.duration), blk: Math.round(e.blockingDuration), sl: Math.round(e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0), s: e.scripts.map((s) => `${(s.sourceURL || '').split('/').pop()}:${s.sourceFunctionName || s.invoker} ${Math.round(s.duration)} fl${Math.round(s.forcedStyleAndLayoutDuration)}`) }); }).observe({ type: 'long-animation-frame', buffered: false });
  });
  const box = await page.locator('#dash-find').boundingBox();
  const dock = await page.locator('.dash-dock').boundingBox();
  for (let i = 0; i < Number(process.env.N || 4); i++) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 4 });
    await page.waitForTimeout(800);
    await page.mouse.move(dock.x + dock.width - 4, dock.y + dock.height / 2, { steps: 4 });
    await page.waitForTimeout(800);
    await page.mouse.move(dock.x + dock.width / 2, dock.y + dock.height + 120, { steps: 4 });
    await page.waitForTimeout(1200);
  }
  const out = await page.evaluate(() => ({ ev: window.__ev, lf: window.__lf }));
  for (const e of out.ev.sort((a, b) => b.d - a.d).slice(0, 15)) console.log('EV', JSON.stringify(e));
  for (const f of out.lf.sort((a, b) => b.d - a.d).slice(0, 12)) console.log('LF', JSON.stringify(f));
  await browser.close();
})();
