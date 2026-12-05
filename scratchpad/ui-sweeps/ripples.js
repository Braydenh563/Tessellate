// How visible are the ripples? Art set to Ripples, everything but the art hidden, SNAPS screenshots a second apart;
// scratchpad/ripples_stats.py reads the pngs: the ring's brightest pixel against the ground, as a WCAG ratio and a delta.
//   BASE=http://127.0.0.1:8811 SCRATCH=/tmp/x THEME=dark|light OUT=/tmp/x/ripples node scratchpad/ui-sweeps/ripples.js
const fs = require('fs');
const { boot } = require('./lib.js');
(async () => {
  const out = process.env.OUT || '/tmp/ripples'; fs.mkdirSync(out, { recursive: true });
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async () => {
    await ensureModule('settingsControls'); await ensureModule('bgArt');
    prefs.set('bg-style', 'ripples'); prefs.set('bgArt', 'on'); prefs.set('bg-motion', 'moving');
    document.querySelectorAll('select#bg-style').forEach((s) => (s.value = 'ripples'));
    applyAppearance(); startBgArt();
  });
  await page.evaluate(() => { for (const el of document.body.children) if (!el.matches('#bg-art-canvas, .bg-art-canvas, .bg-art-layer')) el.style.visibility = 'hidden'; });
  await page.evaluate(() => document.querySelectorAll('[class*=companion],[id*=companion],[class*=buddy]').forEach((el) => (el.style.display = 'none')));
  const th = process.env.THEME || 'light';
  for (let i = 0; i < Number(process.env.SNAPS || 6); i++) { await page.waitForTimeout(1500); await page.screenshot({ path: `${out}/${th}-${i}.png` }); }
  console.log(await page.evaluate(() => JSON.stringify({ style: prefs.get('bg-style'), op: getComputedStyle(document.documentElement).getPropertyValue('--bg-art-opacity'), canvas: !!document.querySelector('.bg-art-canvas'), opacity: document.querySelector('.bg-art-canvas') && getComputedStyle(document.querySelector('.bg-art-canvas')).opacity })));
  await browser.close();
})();
