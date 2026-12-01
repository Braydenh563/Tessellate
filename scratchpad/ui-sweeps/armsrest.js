// The corner companion's arms hold still at rest: shoulder-side hand positions per frame over 10 s, no pointer, nothing open.
//   BASE=http://127.0.0.1:8811 LOOK=masculine SCRATCH=/tmp/x node scratchpad/ui-sweeps/armsrest.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async (look) => {
    localStorage.setItem('atlas-look', look);
    await ensureModule('settingsControls'); const b = $('avatar-buddy'); b.value = 'persona'; b.dispatchEvent(new Event('change', { bubbles: true }));
  }, process.env.LOOK || 'masculine');
  await page.waitForTimeout(4000);
  await page.mouse.move(700, 450); if (process.env.FORCE_WALK) await page.evaluate(() => document.getElementById('nm-buddy').classList.add('nmb-walking'));
  const r = await page.evaluate(() => new Promise((res) => {
    const bd = document.getElementById('nm-buddy');
    const hands = bd ? [...bd.querySelectorAll('.atl-rigged > .atl-hand')] : [];
    const rows = []; const t0 = performance.now();
    (function f() { const t = performance.now() - t0; rows.push([t, ...hands.flatMap((h) => { const r = h.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })]);
      if (t < 10000) requestAnimationFrame(f); else res({ cls: bd?.className, n: hands.length, rows }); })();
  }));
  const rows = r.rows; const k = rows[0].length - 1;
  const span = []; for (let i = 0; i < k; i++) { const v = rows.map((x) => x[i + 1]); span.push((Math.max(...v) - Math.min(...v)).toFixed(2)); }
  console.log(JSON.stringify({ cls: r.cls, hands: r.n, frames: rows.length, spanPx: span }));
  await browser.close();
  if (span.some((s) => Number(s) > 0.5)) process.exit(1);
})();
