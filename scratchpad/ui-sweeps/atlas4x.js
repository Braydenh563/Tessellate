// L-world-class-771: the page's frame rate with Atlas out and walking at 4x CPU (CDP throttle), against no companion.
// The walk is held in place (`nmb-walking` on the companion, as atlas601-tail.js does) so each run draws the same
// figure; the frame budget is left to engage the lite set (`data-atlas-lite`), as it does on a slow machine.
// Frames are rAF callbacks over SECS; muts counts attribute changes under the companion while walking.
// LITE=1 sets the lite set before the walk (a machine the budget already found slow), so runs do not depend on whether
// this box crosses the budget's line.
//   node scratchpad/ui-sweeps/atlas4x.js    (RUNS=3 SECS=8 THROTTLE=4 KINDS=off,atlas LITE=1; NOFLAT=1 keeps the live figure)
// MODE=scroll wheels the page instead (12 px a step, as companioncpu.js) while frames are counted; PIN=1 keeps the full
// figure (lib.js pinFullFigure); NOFLAT=1 there turns the flat figure's swap off, for the before.
const { boot, pinFullFigure } = require('./lib.js');
const MODE = process.env.MODE || 'walk';
const RUNS = Number(process.env.RUNS || 3);
const SECS = Number(process.env.SECS || 8);
const THROTTLE = Number(process.env.THROTTLE || 4);
const KINDS = (process.env.KINDS || 'off,atlas').split(',');
const med = (a) => a.slice().sort((x, y) => x - y)[a.length >> 1];

async function one(kind) {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block' });
  await page.evaluate(async (k) => { localStorage.removeItem('nm-buddy-spots'); prefs.set('avatar-buddy', k); await ensureModule('characters'); syncNameMarkBuddy(); revealTab('dashboard'); }, kind);
  if (process.env.PIN === '1') await pinFullFigure(page);
  if (process.env.NOFLAT === '1') await page.evaluate(() => { if (globalThis.atlasTailCalm?.flat) atlasTailCalm.flat.hold = () => {}; });
  await (await page.context().newCDPSession(page)).send('Emulation.setCPUThrottlingRate', { rate: THROTTLE });
  await page.waitForTimeout(12000);
  if (MODE === 'scroll') await page.mouse.move(640, 500);
  let wheeling = MODE === 'scroll';
  const wheel = (async () => { let n = 0; await page.waitForTimeout(1000); while (wheeling) { await page.mouse.wheel(0, 12 * (n % 120 < 60 ? 1 : -1)); await page.waitForTimeout(16); n += 1; } })();
  const r = await page.evaluate(([secs, lite, mode]) => new Promise((done) => {
    const buddy = document.getElementById('nm-buddy');
    if (lite) document.documentElement.setAttribute('data-atlas-lite', '');
    if (mode === 'walk') buddy?.classList.add('nmb-walking');
    let muts = 0;
    const mo = buddy && new MutationObserver((m) => { muts += m.length; });
    mo?.observe(buddy, { attributes: true, subtree: true });
    setTimeout(() => {
      let frames = 0; const t0 = performance.now();
      const step = () => { frames += 1; if (performance.now() - t0 < secs * 1000) requestAnimationFrame(step); else { mo?.disconnect(); done({ fps: frames / ((performance.now() - t0) / 1000), muts, lite: document.documentElement.hasAttribute('data-atlas-lite'), flat: !!globalThis.atlasTailCalm?.flat?.shown }); } };
      requestAnimationFrame(step);
    }, 1500);
  }), [SECS, process.env.LITE === '1', MODE]);
  wheeling = false;
  await wheel;
  await browser.close();
  return r;
}
(async () => {
  const out = {};
  for (let i = 0; i < RUNS; i += 1) for (const k of KINDS) { const r = await one(k); (out[k] ||= []).push(r); console.log(i, k, JSON.stringify(r)); }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(out).map(([k, v]) => [k, +med(v.map((x) => x.fps)).toFixed(1)]))));
})();
