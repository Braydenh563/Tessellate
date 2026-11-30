// L-ui-modernisation-251: what the figure box holds, and the scroll cost per hiding variant.
//   VARIANTS=none,cvh,dn node scratchpad/ui-sweeps/atlasflatprobe.js
const { boot, mainCpuMs, pinFullFigure } = require('./lib.js');
const RUNS = Number(process.env.RUNS || 3), MS = Number(process.env.MS || 3000);
const CSS = {
  none: '',
  cvh: '#nm-buddy .atl-figure-box > * { content-visibility: hidden; }',
  dn: '#nm-buddy .atl-figure-box > * { display: none; }',
  boxcvh: '#nm-buddy .atl-figure-box { content-visibility: hidden; }',
};
const VARIANTS = (process.env.VARIANTS || 'none,cvh,dn').split(',');
const med = (a) => a.slice().sort((x, y) => x - y)[a.length >> 1];
async function one(v) {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  await pinFullFigure(page);
  await page.evaluate(async () => { localStorage.removeItem('nm-buddy-spots'); prefs.set('avatar-buddy', 'atlas'); await ensureModule('characters'); syncNameMarkBuddy(); revealTab('dashboard'); });
  await page.waitForTimeout(6000);
  const info = await page.evaluate((css) => {
    const box = document.querySelector('#nm-buddy .atl-figure-box');
    const kids = [...box.children].map((c) => c.tagName.toLowerCase() + '.' + [...c.classList].join('.'));
    const s = new CSSStyleSheet(); s.replaceSync(css); document.adoptedStyleSheets = [...document.adoptedStyleSheets, s];
    return { n: box.querySelectorAll('*').length, kids: kids.length, sample: kids.slice(0, 40), anims: document.getElementById('nm-buddy').getAnimations({ subtree: true }).length };
  }, CSS[v]);
  await page.waitForTimeout(1000);
  await page.mouse.move(720, 500);
  const s0 = await mainCpuMs(browser); let steps = 0; const end = Date.now() + MS;
  while (Date.now() < end) { await page.mouse.wheel(0, 12 * (steps % 120 < 60 ? 1 : -1)); await page.waitForTimeout(16); steps += 1; }
  const scroll = (await mainCpuMs(browser) - s0) / steps;
  const anims = await page.evaluate(() => document.getElementById('nm-buddy').getAnimations({ subtree: true }).length);
  await browser.close();
  return { scroll, info, animsAfter: anims };
}
(async () => {
  const got = {};
  for (let i = 0; i < RUNS; i++) for (const v of VARIANTS) { const r = await one(v); (got[v] ||= []).push(r.scroll); if (i === 0 && process.env.INFO) console.log(v, JSON.stringify(r.info)); console.log(i, v, r.scroll.toFixed(2), 'anims', r.info.anims, '->', r.animsAfter); }
  for (const v of VARIANTS) console.log(v, 'median', med(got[v]).toFixed(2));
})();
