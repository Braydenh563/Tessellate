// A touch screen the browser did not report at load (plugged in later, or a remote session): two fingers on the graph.
// d3 listens for touch only where `maxTouchPoints` or an element's `ontouchstart` says so when it binds (L-world-class-1018).
//   BASE=http://127.0.0.1:8931 node scratchpad/ui-sweeps/latetouch.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1000, height: 700 } });
  await page.evaluate(async () => {
    for (let i = 0; i < 12; i += 1) await apiJson('/entries', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ content: `note ${i} about gardens` }) });
    switchTab('graph');
  });
  await page.waitForFunction(() => typeof graphSvg !== 'undefined' && graphSvg && graphSvg.node(), { timeout: 30000 });
  await page.waitForTimeout(4000);
  const zoom = () => page.evaluate(() => d3.zoomTransform(graphSvg.node()).k);
  const before = await zoom();
  const cdp = await page.context().newCDPSession(page);
  const at = (i) => [{ x: 460 - 6 * i, y: 385, id: 0 }, { x: 540 + 6 * i, y: 385, id: 1 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) });
  for (let i = 1; i < 20; i += 1) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(i) }); await page.waitForTimeout(16); }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForTimeout(500);
  const after = await zoom();
  console.log(JSON.stringify({ points: await page.evaluate(() => navigator.maxTouchPoints), before, after, ok: after > before * 1.3 }));
  await browser.close();
  process.exit(after > before * 1.3 ? 0 : 1);
})();
