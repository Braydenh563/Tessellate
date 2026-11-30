// L-ui-modernisation-251: the flat figure (atlas-life.js `atlasTailCalm.flat`) at the swap. Holds the figure the way a
// wheel does, captures the live held pose, waits for the picture to stand in, captures again, ends the hold and captures
// the live figure back. Prints the pixel delta of each swap (scratchpad/pngdiff.py) and the picture's draw time.
//   node scratchpad/ui-sweeps/atlasflat.js      (REST=1: let the rest draw it ahead; DPR=2)
const { boot, pinFullFigure, OUT } = require('./lib.js');
const { execFileSync } = require('child_process');
const path = require('path');
const DPR = Number(process.env.DPR || 1);
const REST = process.env.REST === '1';
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', deviceScaleFactor: DPR });
  await pinFullFigure(page);
  await page.evaluate(async () => { localStorage.removeItem('nm-buddy-spots'); prefs.set('avatar-buddy', 'atlas'); await ensureModule('characters'); syncNameMarkBuddy(); revealTab('dashboard'); });
  await page.waitForTimeout(REST ? 9000 : 6000);
  const clip = await page.evaluate(() => { const r = document.querySelector('#nm-buddy .atl-figure-box').getBoundingClientRect(); return { x: Math.max(0, Math.floor(r.x - 70)), y: Math.max(0, Math.floor(r.y - 70)), width: Math.ceil(r.width + 140), height: Math.ceil(r.height + 140) }; });
  const pre = await page.evaluate(() => ({ rest: atlasTailCalm.rest.on, ready: !!atlasTailCalm.flat.ready }));
  // Hold without a wheel (a wheel would scroll the page under the capture): first with the swap kept back, for the live
  // held pose; then the swap, timed; then the swap back, with every loop paused again at once so the pose stays put.
  const live = path.join(OUT, 'atlasflat-live.png'), flat = path.join(OUT, 'atlasflat-flat.png'), back = path.join(OUT, 'atlasflat-back.png');
  await page.evaluate(() => { const f = atlasTailCalm.flat; f.hold0 = f.hold; f.hold = () => {}; atlasTailCalm.scroll.start(); clearTimeout(atlasTailCalm.scroll.timer); });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: live, clip });
  const t = await page.evaluate(async () => {
    const f = atlasTailCalm.flat; f.hold = f.hold0;
    const t0 = performance.now();
    f.hold(document.getElementById('nm-buddy'), () => atlasTailCalm.scroll.on);
    for (let i = 0; i < 400 && !f.shown; i += 1) await new Promise((go) => setTimeout(go, 5));
    return { ms: performance.now() - t0, shown: !!f.shown };
  });
  await page.waitForTimeout(300);
  await page.screenshot({ path: flat, clip });
  await page.evaluate(() => { const held = atlasTailCalm.scroll.held; atlasTailCalm.flat.release(); atlasTailCalm.scroll.held = null; atlasTailCalm.scroll.on = false; clearTimeout(atlasTailCalm.scroll.timer); window.__held = held; });
  await page.waitForTimeout(300);
  await page.screenshot({ path: back, clip });
  await browser.close();
  const d = (a, b) => execFileSync('python3', [path.join(__dirname, '..', 'pngdiff.py'), a, b]).toString().trim();
  console.log(JSON.stringify({ pre, ...t }));
  console.log('live vs flat:', d(live, flat));
  console.log('flat vs back:', d(flat, back));
  console.log('live vs back:', d(live, back));
})();
