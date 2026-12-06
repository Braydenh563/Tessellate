// L-world-class-920: the Notes flick at 4x CPU, 199 notes. Flicks down, then back up, with wheel steps; per
// rAF frame it reads the frame time and whether a blank row (an unbuilt shell) crosses the viewport, and
// prints p95 frame ms and the share of frames with a blank row, plus the built cards at rest.
// Env: N (199), RATE (4), REPS (3), OUT (json). Run on a quiet machine: the numbers move with load.
const fs = require('fs');
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const N = Number(process.env.N || 199);
  const have = await page.evaluate(async () => (await apiJson('/entries?limit=300')).length).catch(() => 0);
  if (have < N) {
    await page.evaluate(async (n) => {
      for (let i = 0; i < n; i += 1) await apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: `Flick probe note ${i}. A line of words so the card has a body, and a second sentence for height ${i % 7}.` }) });
    }, N - have);
  }
  await page.evaluate(() => revealTab('notes'));
  await page.waitForTimeout(3500);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.RATE || 4) });
  const res = [];
  for (let rep = 0; rep < Number(process.env.REPS || 3); rep += 1) {
    await page.evaluate(() => { document.querySelector('#entry-list')?.closest('.tab-main, [id^=tab-]')?.scrollTo?.(0, 0); });
    await page.waitForTimeout(1200);
    await page.evaluate(() => {
      const list = document.getElementById('entry-list');
      window.__fl = { frames: [], blank: 0, n: 0, on: true };
      let last = performance.now();
      const tick = (now) => {
        if (!window.__fl.on) return;
        window.__fl.frames.push(now - last); last = now;
        const vh = innerHeight;
        const blank = [...list.querySelectorAll(':scope > .row-shell')].some((el) => { const r = el.getBoundingClientRect(); return r.bottom > 120 && r.top < vh - 40 && r.height > 20; });
        window.__fl.n += 1; if (blank) window.__fl.blank += 1;
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    await page.mouse.move(700, 500);
    for (let i = 0; i < 40; i += 1) { await page.mouse.wheel(0, 120); await page.waitForTimeout(16); }
    await page.waitForTimeout(250);
    const down = await page.evaluate(() => { const f = window.__fl; const o = { frames: f.frames.slice(), blank: f.blank, n: f.n }; f.frames = []; f.blank = 0; f.n = 0; return o; });
    for (let i = 0; i < 40; i += 1) { await page.mouse.wheel(0, -120); await page.waitForTimeout(16); }
    await page.waitForTimeout(250);
    const up = await page.evaluate(() => { const f = window.__fl; f.on = false; return { frames: f.frames.slice(), blank: f.blank, n: f.n }; });
    const p95 = (a) => { const s = [...a].sort((x, y) => x - y); return Math.round(s[Math.floor(s.length * 0.95)] * 10) / 10; };
    const built = await page.evaluate(() => document.querySelectorAll('#entry-list > li:not(.row-shell)').length);
    res.push({ rep, downP95: p95(down.frames), upP95: p95(up.frames), downBlank: +(down.blank / Math.max(1, down.n)).toFixed(2), upBlank: +(up.blank / Math.max(1, up.n)).toFixed(2), built });
    console.log(JSON.stringify(res[res.length - 1]));
  }
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
  if (process.env.OUT) fs.writeFileSync(process.env.OUT, JSON.stringify(res));
  await browser.close();
})();
