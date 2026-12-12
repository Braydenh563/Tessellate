// L-ui-modernisation-95: the companion's idle cost in CPU time, not wall time (a busy
// runner doubles TaskDuration and frame counts, never the CPU a renderer burns). Per kind
// (off, me, atlas): the main thread's on-CPU ms per second idle, and per wheel step
// while scrolling, from /proc schedstat (lib.js mainCpuMs); medians over RUNS, kinds
// interleaved so a drifting machine hits all three alike. No frame counter, trace or
// profiler: each would be a dirty frame of its own.
//   node scratchpad/ui-sweeps/companioncpu.js     (RUNS=5 MS=4000 TAB=dashboard THROTTLE=1)
// Pinned to the full figure (L-ui-modernisation-201): the frame budget's lite set
// (`data-atlas-lite`) engages on a slow or loaded box and halves the figure, so a
// guard that let it would read a different figure on each machine. THROTTLE is the
// CDP CPU throttle rate, 1 (none) by default: at 4 the throttler holds the main thread on a
// core 60 per cent of the time whatever runs (off 605, Atlas 630 ms/s), so the difference
// measures the throttler, not the figure.
// Budgets (never widened): scroll +1 ms per step, atlas idle +120 ms/s over off.
// SWEEP=fps: the page's frame rate at 4x (L-world-class-771); SWEEP=flat: the flat figure's swap in pixels
// (L-ui-modernisation-251). Their notes are at each function.
const { boot, mainCpuMs, pinFullFigure, OUT } = require('./lib.js');
const { execFileSync } = require('child_process');
const path = require('path');
const RUNS = Number(process.env.RUNS || 3);
const MS = Number(process.env.MS || 4000);
const TAB = process.env.TAB || 'dashboard';
const SWEEP = process.env.SWEEP || 'cpu';
const KINDS = (process.env.KINDS || (SWEEP === 'fps' ? 'off,atlas' : 'off,me,atlas')).split(',');
const THROTTLE = Number(process.env.THROTTLE || (SWEEP === 'fps' ? 4 : 1));
const med = (a) => a.slice().sort((x, y) => x - y)[a.length >> 1];

async function one(kind) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  await pinFullFigure(page);
  if (THROTTLE > 1) await (await page.context().newCDPSession(page)).send('Emulation.setCPUThrottlingRate', { rate: THROTTLE });
  await page.evaluate(async (k) => { localStorage.removeItem('nm-buddy-spots'); prefs.set('avatar-buddy', k); await ensureModule('characters'); syncNameMarkBuddy(); }, kind);
  await page.evaluate((t) => revealTab(t), TAB);
  await page.waitForTimeout(6000);
  const c0 = await mainCpuMs(browser);
  await page.waitForTimeout(MS);
  const idle = (await mainCpuMs(browser) - c0) / (MS / 1000);
  await page.mouse.move(720, 500);
  const s0 = await mainCpuMs(browser); let steps = 0; const end = Date.now() + MS;
  while (Date.now() < end) { await page.mouse.wheel(0, 12 * (steps % 120 < 60 ? 1 : -1)); await page.waitForTimeout(16); steps += 1; }
  const scroll = (await mainCpuMs(browser) - s0) / steps;
  await browser.close();
  return { idle, scroll };
}

async function cpuSweep() {
  const got = Object.fromEntries(KINDS.map((k) => [k, []]));
  for (let i = 0; i < RUNS; i++) for (const k of KINDS) { const r = await one(k); got[k].push(r); console.log(i, k, r.idle.toFixed(0), 'ms/s idle', r.scroll.toFixed(2), 'ms/step scrolling'); }
  const m = Object.fromEntries(KINDS.map((k) => [k, { idle: med(got[k].map((r) => r.idle)), scroll: med(got[k].map((r) => r.scroll)) }]));
  console.log(JSON.stringify(m));
  let bad = false;
  for (const k of KINDS.filter((x) => x !== 'off')) {
    const dI = m[k].idle - m.off.idle; const dS = m[k].scroll - m.off.scroll;
    console.log(`${k}: +${dI.toFixed(0)} ms/s idle CPU (limit 120 for atlas), +${dS.toFixed(2)} ms/step scrolling (limit 1)`);
    if (dS > 1 || (k === 'atlas' && dI > 120)) bad = true;
  }
  console.log(bad ? 'FAIL' : 'PASS');
  process.exitCode = bad ? 1 : 0;
}

// L-world-class-771: the page's frame rate with Atlas out and walking at 4x CPU (CDP throttle), against no companion.
// The walk is held in place (`nmb-walking` on the companion, as atlas601-tail.js does) so each run draws the same
// figure; the frame budget is left to engage the lite set (`data-atlas-lite`), as it does on a slow machine.
// Frames are rAF callbacks over SECS; muts counts attribute changes under the companion while walking.
// LITE=1 sets the lite set before the walk (a machine the budget already found slow), so runs do not depend on whether
// this box crosses the budget's line.
//   SWEEP=fps node scratchpad/ui-sweeps/companioncpu.js    (RUNS=3 SECS=8 THROTTLE=4 KINDS=off,atlas LITE=1; NOFLAT=1 keeps the live figure)
// MODE=scroll wheels the page instead (12 px a step, as companioncpu.js) while frames are counted; PIN=1 keeps the full
// figure (lib.js pinFullFigure); NOFLAT=1 there turns the flat figure's swap off, for the before.
const MODE = process.env.MODE || 'walk';
async function fpsOne(kind) {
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
  }), [Number(process.env.SECS || 8), process.env.LITE === '1', MODE]);
  wheeling = false;
  await wheel;
  await browser.close();
  return r;
}
async function fpsSweep() {
  const out = {};
  for (let i = 0; i < RUNS; i += 1) for (const k of KINDS) { const r = await fpsOne(k); (out[k] ||= []).push(r); console.log(i, k, JSON.stringify(r)); }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(out).map(([k, v]) => [k, +med(v.map((x) => x.fps)).toFixed(1)]))));
}

// L-ui-modernisation-251: the flat figure (atlas-life.js `atlasTailCalm.flat`) at the swap. Holds the figure the way a
// wheel does, captures the live held pose, waits for the picture to stand in, captures again, ends the hold and captures
// the live figure back. Prints the pixel delta of each swap (scratchpad/pngdiff.py) and the picture's draw time.
//   SWEEP=flat node scratchpad/ui-sweeps/companioncpu.js      (REST=1: let the rest draw it ahead; DPR=2)
const DPR = Number(process.env.DPR || 1);
const REST = process.env.REST === '1';
async function flatSweep() {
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
  const d = (a, b) => execFileSync('python3', [path.join(__dirname, '..', 'pngpixel.py'), '--diff', a, b]).toString().trim();
  console.log(JSON.stringify({ pre, ...t }));
  console.log('live vs flat:', d(live, flat));
  console.log('flat vs back:', d(flat, back));
  console.log('live vs back:', d(live, back));
}

(SWEEP === 'fps' ? fpsSweep : SWEEP === 'flat' ? flatSweep : cpuSweep)();
