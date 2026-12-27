// What the boot splash's progress bar costs the browser, as a number.
//
// INBOX 308, the owner: "all animations for things [should be] done the
// cheapest they can be ... like using transform etc etc." The bar used to
// animate `width` in both a transition and a 2.4s keyframe, which is a
// layout on every frame of the animation; it now animates `transform:
// scaleX()`, which is not. This probe exists so that change is a measurement
// rather than a principle, and so the next person who touches the bar can
// re-run it.
//
// How it gets a window to measure. The splash is only up until
// `/auth/status` resolves, which on localhost is tens of milliseconds, far
// less than the 2.4s crawl. So the probe holds that one request open for
// `HOLD_MS` and measures the splash over the crawl's real duration. That is
// not a contrivance: a slow cold start is the case the crawl was added for
// (00-tokens-shell.css, "the splash doesn't actually progress"), so this
// measures the animation in the situation it exists to cover.
//
// What it reads. Chrome's own counters through CDP (`Performance.getMetrics`:
// LayoutCount, RecalcStyleCount and their durations) rather than frame
// timing alone, because a headless sandbox's frame deltas are noisy and a
// 176x5px bar is far too small to move paint time out of that noise. Frame
// deltas are collected too and printed, but the layout counters are the
// signal. Each measurement also runs a CONTROL pass with the bar's animation
// switched off, which gives the floor of layouts the rest of the boot causes;
// the attributable cost is the difference.
//
//   BASE=http://127.0.0.1:8808 node scratchpad/ui-sweeps/animcost.js
//
// MODE=app: the whole interface instead of the splash (the 2026-12-21 motion
// pass, docs/DESIGN.md "Two curves, three durations"). It clicks every tab
// twice, opens and closes settings, the palette and a kebab menu three times,
// expands a notes row four times and raises three toasts, and reports the
// layouts and long tasks of each step (CDP counters and a longtask observer),
// every duration and curve that ran (document.getAnimations() each frame),
// any animation of a layout property, and the loops left running per tab.
// REDUCED=1 emulates prefers-reduced-motion; OUT=<file> keeps the json.
//
//   MODE=app BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/animcost.js
//
const { chromium } = require('playwright');
const { boot, pinDesign } = require('./lib.js');
const BASE = process.env.BASE || 'http://127.0.0.1:8808';
const HOLD_MS = 3200;      // longer than the 2.4s crawl
const WINDOW_MS = 2400;    // the crawl's own duration
const RUNS = Number(process.env.RUNS || 3);
const LAYOUT = new Set(['width','height','min-width','max-width','min-height','max-height','top','right','bottom','left','inset','margin','padding','margin-top','margin-bottom','margin-left','margin-right','padding-top','padding-bottom','padding-left','padding-right','margin-inline','margin-block','padding-inline','padding-block','block-size','inline-size','grid-template-rows','grid-template-columns','flex-basis','font-size','line-height','border-width','gap']);

const median = (xs) => {
  const s = [...xs].sort((a, b) => a - b);
  return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
};

async function once(browser, { control }) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await pinDesign(ctx);
  const page = await ctx.newPage();
  // Hold the one request that ends the splash. `route.continue()` after a
  // timer, not `route.abort()`: an aborted status call sends the app down its
  // failure path and paints a different screen than the one being measured.
  await page.route('**/auth/status*', async (route) => {
    await new Promise((r) => setTimeout(r, HOLD_MS));
    try { await route.continue(); } catch (e) { /* context closed first */ }
  });
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Performance.enable');
  await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.boot-splash-progress-fill', { state: 'attached', timeout: 10000 });
  if (control) {
    // The floor: everything else the boot does, with the bar standing still.
    await page.evaluate(() => {
      const el = document.querySelector('.boot-splash-progress-fill');
      el.style.animation = 'none';
      el.style.transition = 'none';
    });
  }
  const read = async () => {
    const { metrics } = await cdp.send('Performance.getMetrics');
    const m = {};
    for (const x of metrics) m[x.name] = x.value;
    return m;
  };
  const a = await read();
  await page.evaluate(() => {
    window.__frames = [];
    let last = performance.now();
    const tick = (t) => { window.__frames.push(t - last); last = t; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
  await page.waitForTimeout(WINDOW_MS);
  const frames = await page.evaluate(() => window.__frames.slice(1));
  // What the bar actually looks like part way through, so a conversion that
  // is cheaper but wrong cannot pass as a win: the fill's painted box must
  // still be a fraction of its track, and still start at the track's left.
  const geom = await page.evaluate(() => {
    const fill = document.querySelector('.boot-splash-progress-fill');
    const track = document.querySelector('.boot-splash-progress');
    if (!fill || !track) return null;
    const f = fill.getBoundingClientRect(); const t = track.getBoundingClientRect();
    const cs = getComputedStyle(fill);
    return {
      trackW: +t.width.toFixed(1), fillW: +f.width.toFixed(1),
      leftGap: +(f.left - t.left).toFixed(2), height: +f.height.toFixed(2),
      transform: cs.transform, width: cs.width,
    };
  });
  const b = await read();
  await ctx.close();
  const sorted = [...frames].sort((x, y) => x - y);
  return {
    layouts: b.LayoutCount - a.LayoutCount,
    recalcs: b.RecalcStyleCount - a.RecalcStyleCount,
    layoutMs: +((b.LayoutDuration - a.LayoutDuration) * 1000).toFixed(2),
    recalcMs: +((b.RecalcStyleDuration - a.RecalcStyleDuration) * 1000).toFixed(2),
    frames: frames.length,
    frameP95: sorted.length ? +sorted[Math.floor(sorted.length * 0.95)].toFixed(2) : 0,
    frameMax: sorted.length ? +sorted[sorted.length - 1].toFixed(2) : 0,
    long: frames.filter((d) => d > 20).length,
    geom,
  };
}

if (process.env.MODE === 'app') return void appMotion();

(async () => {
  const browser = await chromium.launch();
  const out = { animated: [], control: [] };
  for (let i = 0; i < RUNS; i++) {
    out.animated.push(await once(browser, { control: false }));
    out.control.push(await once(browser, { control: true }));
  }
  await browser.close();
  const col = (rows, k) => median(rows.map((r) => r[k]));
  console.log(`animcost: ${RUNS} runs each, ${WINDOW_MS}ms window over the boot splash crawl`);
  for (const kind of ['animated', 'control']) {
    const r = out[kind];
    console.log(`  ${kind.padEnd(8)} layouts=${col(r, 'layouts')} recalcs=${col(r, 'recalcs')} ` +
      `layoutMs=${col(r, 'layoutMs')} recalcMs=${col(r, 'recalcMs')} ` +
      `frames=${col(r, 'frames')} p95=${col(r, 'frameP95')}ms max=${col(r, 'frameMax')}ms long>20ms=${col(r, 'long')}`);
  }
  console.log(`  attributable to the bar: layouts=${col(out.animated, 'layouts') - col(out.control, 'layouts')} ` +
    `recalcs=${col(out.animated, 'recalcs') - col(out.control, 'recalcs')} ` +
    `layoutMs=${(col(out.animated, 'layoutMs') - col(out.control, 'layoutMs')).toFixed(2)}`);
  console.log('  geometry mid-crawl:', JSON.stringify(out.animated[0].geom));

  // A verdict, not only a reading: this runs in scripts/gate.sh --sweeps, and a
  // step that can only pass measures nothing. Two findings, both of them the
  // ways this particular change comes undone.
  const findings = [];
  const attributable = col(out.animated, 'layouts') - col(out.control, 'layouts');
  // The threshold is not zero because a boot is not perfectly repeatable: the
  // control floor moved between 2 and 3 across runs on the machine this was
  // written on. It is far below the 121 a width animation costs, so a bar that
  // goes back to animating width fails this by twenty times over.
  if (attributable > 8) {
    findings.push(`the progress bar forces ${attributable} layouts over its crawl; ` +
      'it should force none. Something in .boot-splash-progress-fill is animating ' +
      'a layout property again (00-tokens-shell.css).');
  }
  const g = out.animated[0].geom;
  if (!g) findings.push('no boot splash progress bar on the page at all');
  else {
    // Cheap and wrong is not a win: the fill still has to be a fraction of its
    // track, flush with its left edge.
    if (g.leftGap > 0.5) findings.push(`the fill starts ${g.leftGap}px in from the track's left edge`);
    if (!(g.fillW > 8 && g.fillW < g.trackW)) {
      findings.push(`the fill measures ${g.fillW}px inside a ${g.trackW}px track, which is not a bar part way along`);
    }
  }
  if (findings.length) {
    console.log('FINDINGS:');
    for (const f of findings) console.log('  - ' + f);
    process.exit(1);
  }
  console.log('  0 findings');
})();

async function appMotion() {
  const fs = require('fs');
  // PHONE=1: 390x844 (L-ui-modernisation-1423): tabs that are not in the dock are skipped, and the More sheet and the dock recede are stepped.
  const phone = !!process.env.PHONE;
  const { browser, page } = await boot({ ...(process.env.REDUCED ? { reducedMotion: 'reduce' } : {}), ...(phone ? { viewport: { width: 390, height: 844 } } : {}) });
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  await page.evaluate(async () => {
    if (document.querySelectorAll('#entry-list li').length < 10) for (let i = 0; i < 24; i++) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Motion probe ${i}\n\nA line about topic ${i % 5}, with enough words to wrap once or twice in a row of the notes list.`, defer_filing: true }) });
  });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(800);
  if (await page.isVisible('#lock-password').catch(() => false)) { await page.fill('#lock-password', 'testpassword123'); await page.click('#lock-submit'); }
  await page.waitForTimeout(2500);
  await page.evaluate(() => {
    window.__lt = []; window.__anims = new Map();
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lt.push(e.duration); }).observe({ type: 'longtask', buffered: false });
    const grab = () => {
      for (const a of document.getAnimations()) {
        if (window.__anims.has(a)) continue;
        let props = [];
        if (a.transitionProperty) props = [a.transitionProperty];
        else try { props = [...new Set(a.effect.getKeyframes().flatMap((k) => Object.keys(k).filter((x) => !['offset','easing','composite','computedOffset'].includes(x))))]; } catch (e) {}
        const t = a.effect?.getTiming?.() || {};
        const el = a.effect?.target;
        window.__anims.set(a, { kind: a.constructor.name, name: a.animationName || a.transitionProperty || a.id || '', props, dur: t.duration, easing: t.easing, iter: t.iterations, el: el ? (el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + [...el.classList].slice(0, 2).join('.')) : '' });
      }
      requestAnimationFrame(grab);
    };
    grab();
  });
  const metrics = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((m) => [m.name, m.value]));
  const steps = [];
  const step = async (name, fn) => {
    await page.evaluate(() => { window.__lt.length = 0; });
    const a = await metrics();
    try { await fn(); } catch (e) { steps.push({ name, error: String(e).slice(0, 120) }); return; }
    await page.waitForTimeout(450);
    const b = await metrics();
    const lt = await page.evaluate(() => window.__lt.slice());
    steps.push({ name, layouts: b.LayoutCount - a.LayoutCount, recalcs: b.RecalcStyleCount - a.RecalcStyleCount, layoutMs: +((b.LayoutDuration - a.LayoutDuration) * 1000).toFixed(1), longTasks: lt.length, longMs: Math.round(lt.reduce((s, x) => s + x, 0)) });
  };
  for (const round of [1, 2]) for (const t of ['dashboard', 'notes', 'chat', 'graph', 'library', 'timeline', 'reminders', 'notes']) { if (phone && !(await page.isVisible(`#tab-btn-${t}`))) continue; await step(`tab ${t} r${round}`, () => page.click(`#tab-btn-${t}`)); }
  const loopsByTab = {};
  for (const t of ['dashboard', 'notes', 'chat', 'graph', 'library', 'timeline', 'reminders']) {
    if (phone && !(await page.isVisible(`#tab-btn-${t}`))) continue;
    await page.click(`#tab-btn-${t}`); await page.waitForTimeout(1200);
    loopsByTab[t] = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running' && (a.effect?.getTiming?.().iterations === Infinity)).map((a) => (a.animationName || a.transitionProperty || a.id || '?') + '@' + (a.effect?.target?.id || String(a.effect?.target?.className?.baseVal ?? a.effect?.target?.className).split(' ')[0])));
  }
  for (let i = 0; i < 3; i++) {
    await step('settings open', () => page.click('#settings-btn'));
    await step('settings close', () => page.keyboard.press('Escape'));
  }
  for (let i = 0; i < 3; i++) {
    await step('palette open', () => page.keyboard.press('Control+k'));
    await step('palette close', () => page.keyboard.press('Escape'));
  }
  if (phone) for (let i = 0; i < 3; i++) {
    await step('phone more open', () => page.click('#phone-more-btn'));
    await step('phone more close', () => page.keyboard.press('Escape'));
    await step('dock recede', () => page.evaluate(() => document.getElementById('phone-tab-dock').setAttribute('data-receded', '')));
    await step('dock return', () => page.evaluate(() => document.getElementById('phone-tab-dock').removeAttribute('data-receded')));
  }
  await page.click('#tab-btn-notes'); await page.waitForTimeout(500);
  for (let i = 0; i < 3; i++) {
    await step('kebab open', async () => { const b = page.locator('#tab-notes [aria-haspopup="menu"]:visible').first(); await b.click({ timeout: 2000 }); });
    await step('kebab close', () => page.keyboard.press('Escape'));
  }
  await page.evaluate(() => { notesViewMode = 'rows'; applyNotesViewMode(); }); await page.waitForTimeout(600);
  for (let i = 0; i < 4; i++) await step('row expand', async () => { await page.locator('#entry-list li .row-expand').first().click({ timeout: 2000 }); });
  for (let i = 0; i < 3; i++) await step('toast', () => page.evaluate((n) => toast(`Probe ${n}`), i));
  await page.waitForTimeout(500);
  const anims = await page.evaluate(() => [...window.__anims.values()]);
  const running = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').map((a) => ({ name: a.animationName || a.transitionProperty || a.id, iter: a.effect?.getTiming?.().iterations, el: a.effect?.target?.className?.baseVal ?? a.effect?.target?.className })));
  await browser.close();
  const sum = (k, f = () => true) => steps.filter(f).reduce((s, x) => s + (x[k] || 0), 0);
  const layoutAnims = anims.filter((a) => a.props.some((p) => LAYOUT.has(p)));
  const iface = anims.filter((a) => a.iter !== Infinity);
  const out = {
    steps, totals: { layouts: sum('layouts'), layoutMs: +sum('layoutMs').toFixed(1), longTasks: sum('longTasks'), longMs: sum('longMs') },
    distinctDurations: [...new Set(iface.map((a) => a.dur))].sort((x, y) => x - y),
    distinctEasings: [...new Set(iface.map((a) => a.easing))],
    animationsSeen: anims.length, layoutAnims, runningAtEnd: running.length, loopsByTab, runningLoops: running.filter((r) => r.iter === null || r.iter === Infinity).slice(0, 30),
    oneShot: iface.map((a) => `${a.kind} ${a.name} ${a.dur} ${a.easing} ${a.el}`).filter((v, i, s) => s.indexOf(v) === i),
  };
  if (process.env.OUT) fs.writeFileSync(process.env.OUT, JSON.stringify(out, null, 1));
  console.log(JSON.stringify({ ...out.totals, durations: out.distinctDurations, easings: out.distinctEasings, layoutAnims: layoutAnims.length, seen: anims.length, runningAtEnd: out.runningAtEnd, loops: Object.fromEntries(Object.entries(loopsByTab).map(([k, v]) => [k, v.length])), errors: steps.filter((s) => s.error).map((s) => s.name + ': ' + s.error) }));
}
