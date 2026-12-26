// L-general-3500: what Atlas costs the main thread at idle on each "Motion at rest", in on-CPU ms a second
// (lib.js mainCpuMs, as companioncpu.js): no companion, "still", "always" while the app is in use, and "always"
// after the thirty quiet seconds (`rest.lightAfter`, brought forward so a run is short). Then one press: the
// full motion is back. The figure is pinned to its full set, as in companioncpu.js.
//   node scratchpad/ui-sweeps/companionalive.js   (RUNS=3 MS=4000 TAB=dashboard SHOT=<png of the light pose>)
const { boot, mainCpuMs, pinFullFigure, setBuddy } = require('./lib.js');
const RUNS = Number(process.env.RUNS || 3), MS = Number(process.env.MS || 4000), TAB = process.env.TAB || 'dashboard';
const mid = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await pinFullFigure(page);
  await page.evaluate((t) => switchTab(t), TAB);
  const cost = async () => {
    const out = [];
    for (let i = 0; i < RUNS; i += 1) {
      const a = await mainCpuMs(browser), t = Date.now();
      await page.waitForTimeout(MS);
      out.push(((await mainCpuMs(browser)) - a) / ((Date.now() - t) / 1000));
    }
    return Math.round(mid(out));
  };
  const said = () => page.evaluate(() => {
    const b = document.querySelector('#nm-buddy'), r = atlasTailCalm.rest;
    const run = b ? b.getAnimations({ subtree: true }).filter((a) => a.playState === 'running') : [];
    return { on: !!r.on, light: !!r.light, running: run.length, names: [...new Set(run.map((a) => a.animationName))].slice(0, 4) };
  });
  const rows = {};
  await setBuddy(page, 'off');
  await page.waitForTimeout(3000);
  rows.off = { ms: await cost() };
  await setBuddy(page, 'atlas');
  for (const [name, mode, after] of [['still', 'still', 30000], ['always, in use', 'always', 1e9], ['always, left alone', 'always', 3000]]) {
    await page.evaluate(([m, a]) => { prefs.set('avatar-buddy-rest', m); atlasTailCalm.rest.lightAfter = a; }, [mode, after]);
    await page.mouse.click(700, 4);
    await page.waitForTimeout(9000);
    rows[name] = { ms: await cost(), ...(await said()) };
  }
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
  await page.keyboard.press('Shift');
  await page.waitForTimeout(700);
  rows['after a key'] = await said();
  for (const [k, v] of Object.entries(rows)) console.log(k.padEnd(20), JSON.stringify(v));
  const bad = [];
  if (!rows['always, left alone'].light) bad.push('left alone it never went to the light motion');
  if (rows['always, left alone'].ms > rows.still.ms + 40) bad.push('the light motion costs over 40 ms a second more than still');
  if (rows['after a key'].light || rows['after a key'].running < 20) bad.push('a key did not bring the full motion back');
  console.log(bad.length ? `FAIL: ${bad.join('; ')}` : 'ok');
  await browser.close();
  process.exit(bad.length ? 1 : 0);
})();
