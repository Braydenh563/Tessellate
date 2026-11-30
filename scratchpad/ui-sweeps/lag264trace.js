// L-ui-modernisation-264: a devtools timeline across hover in/out of #dash-find and the dock at 4x;
// prints each style recalc / layout / paint over 2ms with its element count.
const { boot, setBuddy, pinFullFigure } = require('./lib');
(async () => {
  const { browser, page } = await boot();
  await page.waitForSelector('#dash-find', { state: 'visible' });
  if (process.env.BUDDY) await setBuddy(page, process.env.BUDDY);
  await pinFullFigure(page);
  await page.waitForTimeout(4000);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  const box = await page.locator('#dash-find').boundingBox();
  const dock = await page.locator('.dash-dock').boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height + 200);
  await page.waitForTimeout(1500);
  await browser.startTracing(page, { categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'blink.user_timing'] });
  const marks = [];
  const mark = async (n) => marks.push([n, await page.evaluate(() => performance.now())]);
  for (let i = 0; i < 2; i++) {
    await mark('into find'); await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 3 }); await page.waitForTimeout(700);
    await mark('find->dock'); await page.mouse.move(dock.x + dock.width - 3, dock.y + dock.height / 2, { steps: 3 }); await page.waitForTimeout(700);
    await mark('out of dock'); await page.mouse.move(dock.x + dock.width / 2, dock.y + dock.height + 150, { steps: 3 }); await page.waitForTimeout(900);
  }
  const buf = await browser.stopTracing();
  const ev = JSON.parse(buf.toString()).traceEvents;
  const tot = {};
  for (const e of ev) {
    if (e.ph !== 'X' || !e.dur) continue;
    tot[e.name] = (tot[e.name] || 0) + e.dur / 1000;
    if (['UpdateLayoutTree', 'Layout', 'Paint', 'EventDispatch', 'PrePaint', 'Layerize'].includes(e.name) && e.dur > 2000) {
      const d = e.args?.data || e.args?.beginData || {};
      console.log(e.name, (e.dur / 1000).toFixed(1), 'ms', d.elementCount ?? d.dirtyObjects ?? d.type ?? '', d.stackTrace?.[0]?.functionName || '');
    }
  }
  console.log('TOTALS', JSON.stringify(Object.entries(tot).filter(([, v]) => v > 20).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, v]) => [k, Math.round(v)])));
  await browser.close();
})();
