// The companion at rest under the system's reduce-motion hint (ledger L741): do the calm loops run, and what do they cost in
// restyles a minute. Prints one JSON object. Env: BASE, SWEEPS (scratchpad/ui-sweeps), SEC (window, 20).
const { boot, setBuddy } = require(process.env.SWEEPS + '/lib.js');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const SEC = Number(process.env.SEC || 20);
  const { browser, page, ctx } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
  await setBuddy(page, 'atlas');
  await page.evaluate(() => revealTab('notes'));
  await page.waitForSelector('#nm-buddy .nm-buddy-face', { state: 'attached', timeout: 15000 });
  await sleep(2500);
  await page.evaluate(() => { if (document.getElementById('confirm-name-1')) [...document.querySelectorAll('button')].find((b) => /Don.t check/.test(b.innerText))?.click(); });
  await page.evaluate(() => nameMarkBuddyMoveTo(document.getElementById('nm-buddy'), { kind: 'yours', pose: 'stand', legs: '', x: 300, y: 600 }, true));
  await sleep(4000);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Performance.enable');
  const m = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value]));
  const info = await page.evaluate(() => {
    const body = document.querySelector('#nm-buddy .atl-lw-body');
    // The loops may be held at rest by the app's own rest rule (atlas-life.js), so what counts is that they are declared.
    const hop = document.querySelector('#nm-buddy .nm-live.atl-figure-box');
    return {
      motion: document.documentElement.dataset.motion,
      calm: document.documentElement.dataset.atlasCalm || '',
      body: body ? getComputedStyle(body).animationName : '',
      anims: document.getAnimations().length,
      breath: (() => { const e = document.querySelector('#nm-buddy .atl-lw-breathe'); return e ? getComputedStyle(e).animationName : ''; })(),
      mood: hop?.dataset.atlasMood || '',
    };
  });
  const a = await m();
  await sleep(SEC * 1000);
  const b = await m();
  const per = 60 / SEC;
  // Out of sight as a far move does it: under a second leaves the figure's class alone, longer pauses its loops.
  const gone = await page.evaluate(async () => {
    const wait = (ms) => new Promise((r) => setTimeout(r, ms));
    const box = document.querySelector('#nm-buddy .atl-figure-box');
    const off = () => box.classList.contains('atl-off');
    let turns = 0;
    new MutationObserver((rs) => { for (const r of rs) if (/atl-off/.test(r.oldValue || '') !== off()) turns += 1; }).observe(box, { attributes: true, attributeFilter: ['class'], attributeOldValue: true });
    const seen = () => !off();
    const out = { first: seen() };
    box.parentElement.style.translate = '0 -4000px';
    await wait(800);
    box.parentElement.style.translate = '';
    await wait(300);
    out.turnsAfterAMove = turns;
    box.parentElement.style.translate = '0 -4000px';
    await wait(2600);
    out.pausedWhenGone = off();
    box.parentElement.style.translate = '';
    await wait(300);
    out.back = seen();
    out.nan = document.querySelector('#nm-buddy').outerHTML.includes('NaN');
    return out;
  });
  // What one burst of stars restyles as it comes and as it goes (L-general-3601), the figure still: the browser's own count of parts.
  const at = `${process.env.SCRATCH || '.'}/burst.json`;
  await browser.startTracing(page, { path: at, categories: ['devtools.timeline', 'blink.user_timing'] });
  await page.evaluate(() => {
    const settle = () => document.body.offsetHeight;
    const step = (name, fn) => { settle(); performance.mark(`from:${name}`); fn(); settle(); performance.mark(`to:${name}`); };
    step('come', () => nameMarkBuddyBurst(document.getElementById('nm-buddy'), 0, 0, 0));
    step('go', () => document.querySelector('.nmb-burst').remove());
  });
  await browser.stopTracing();
  const events = JSON.parse(require('fs').readFileSync(at, 'utf8')).traceEvents;
  const time = (name) => events.find((e) => e.name === name).ts;
  const burst = Object.fromEntries(['come', 'go'].map((k) => [k, events.filter((e) => e.name === 'UpdateLayoutTree' && e.ts >= time(`from:${k}`) && e.ts <= time(`to:${k}`)).reduce((n, e) => n + (e.args.elementCount || 0), 0)]));
  console.log(JSON.stringify({ ...info, burst, gone, recalcPerMin: Math.round((b.RecalcStyleCount - a.RecalcStyleCount) * per), layoutPerMin: Math.round((b.LayoutCount - a.LayoutCount) * per) }));
  await browser.close();
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
