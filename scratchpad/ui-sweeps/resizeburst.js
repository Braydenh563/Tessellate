// L-general-535: a resize burst (1440 to 720 in 20 steps) per surface at 4x CPU, 500 notes.
//   DATA=<data dir> BASE=http://127.0.0.1:8796 node scratchpad/ui-sweeps/resizeburst.js
// Prints per surface: LoAF total ms, forcedStyleAndLayoutDuration ms, and the top scripts by forced time.
const { boot } = require('./lib.js');
(async () => {
  const { page, ctx, browser } = await boot({ viewport: { width: 1920, height: 1080 } });
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  await page.evaluate(() => {
    window.__loaf = [];
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__loaf.push(e.toJSON()); }).observe({ type: 'long-animation-frame', buffered: true });
  });
  //: STACKS=1: time every layout-reading call and sum it by the app frame that made it (the LoAF script row only names the observer callback).
  if (process.env.STACKS) await page.evaluate(() => {
    window.__st = {};
    const note = (ms, what) => {
      if (ms < 0.3) return;
      const f = (new Error().stack || '').split('\n').slice(3, 6).map((l) => (l.match(/([\w.-]+\.js)[^:]*:(\d+)/) || [])[0]?.replace(/\?[^:]*:/, ':') || l.trim().slice(0, 40)).join(' < ');
      window.__st[f] = (window.__st[f] || 0) + ms;
    };
    const wrap = (proto, name, kind) => {
      const d = Object.getOwnPropertyDescriptor(proto, name);
      if (!d) return;
      if (kind === 'fn') proto[name] = function (...a) { const t = performance.now(); const r = d.value.apply(this, a); note(performance.now() - t, name); return r; };
      else Object.defineProperty(proto, name, { get() { const t = performance.now(); const r = d.get.call(this); note(performance.now() - t, name); return r; }, configurable: true });
    };
    wrap(Element.prototype, 'getBoundingClientRect', 'fn');
    wrap(Element.prototype, 'getClientRects', 'fn');
    for (const n of ['clientWidth', 'clientHeight', 'scrollWidth', 'scrollHeight']) wrap(Element.prototype, n, 'get');
    for (const n of ['offsetWidth', 'offsetHeight', 'offsetParent', 'offsetLeft', 'offsetTop']) wrap(HTMLElement.prototype, n, 'get');
    const gcs = window.getComputedStyle;
    window.getComputedStyle = function (...a) { const cs = gcs.apply(this, a); return new Proxy(cs, { get(t, k) { const t0 = performance.now(); let v = t[k]; if (typeof v === 'function') v = v.bind(t); note(performance.now() - t0, 'cs.' + String(k)); return v; } }); };
  });
  for (const tab of ['dashboard', 'notes', 'graph']) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.click(`#tab-btn-${tab}`);
    await page.waitForTimeout(2500);
    await page.evaluate(() => { window.__loaf = []; });
    for (let i = 0; i <= 20; i++) {
      await page.setViewportSize({ width: Math.round(1440 - (720 * i) / 20), height: 900 });
      await page.waitForTimeout(60);
    }
    await page.waitForTimeout(800);
    const r = await page.evaluate(() => {
      const by = {};
      let dur = 0, forced = 0;
      for (const e of window.__loaf) {
        dur += e.duration; forced += e.scripts.reduce((a, s) => a + (s.forcedStyleAndLayoutDuration || 0), 0);
        for (const s of e.scripts) {
          const k = `${(s.sourceURL || '').split('/').pop()}:${s.sourceCharPosition} ${s.sourceFunctionName}`;
          by[k] = (by[k] || 0) + (s.forcedStyleAndLayoutDuration || 0);
        }
      }
      const st = Object.entries(window.__st || {}).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([k, v]) => `${Math.round(v)} ${k}`); window.__st = {};
      return { st, loaf: Math.round(dur), forced: Math.round(forced), top: Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => `${k} ${Math.round(v)}`) };
    });
    console.log(tab, JSON.stringify(r));
  }
  await browser.close();
})();
