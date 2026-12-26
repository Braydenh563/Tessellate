// Every background and screensaver scene, photographed and timed (L-ui-modernisation-8500): one PNG a scene, and the
// cost of a frame, for bgsheets.sh to lay side by side. Pictures go to OUT only, never the repo.
//   BASE=http://127.0.0.1:9001 OUT=/tmp/now THEME=dark SIZE=1366x768 [KIND=bg|saver] [ONLY=aurora,lake] node bgsheet.js
// A background is taken bare, at INTENSITY (90), with the page's own ground under it; UI=1 keeps the app over it.
const fs = require('fs');
const { boot } = require('./lib.js');
const OUT = process.env.OUT || './sheets';
const THEME = process.env.THEME || 'light';
const [width, height] = (process.env.SIZE || '1366x768').split('x').map(Number);
const KINDS = (process.env.KIND || 'bg,saver').split(',');
const ONLY = (process.env.ONLY || '').split(',').filter(Boolean);
//: PART=1/2 does every second one from the first, so two browsers share a size.
const [PART, PARTS] = (process.env.PART || '1/1').split('/').map(Number);
const HOLD = Number(process.env.HOLD || 1200);
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const { browser, page } = await boot({ viewport: { width, height }, serviceWorkers: 'block', deviceScaleFactor: Number(process.env.SCALE || 1) });
  const cost = {};
  const shoot = (kind, id) => page.screenshot({ path: `${OUT}/${kind}-${id}-${THEME}-${width}.jpg`, type: 'jpeg', quality: 82 });
  const session = await page.context().newCDPSession(page);
  await session.send('Performance.enable');
  const busy = async () => (await session.send('Performance.getMetrics')).metrics.find((m) => m.name === 'TaskDuration').value;
  if (!process.env.UI) await page.evaluate((css) => { const sheet = new CSSStyleSheet(); sheet.replaceSync(css); document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet]; }, 'body.bare > *:not(.bg-art-canvas):not(#bg-art-layer):not(#bg-art-still):not(.screensaver) { visibility: hidden !important; }');
  await page.evaluate((v) => {
    prefs.set('bg-intensity', v); prefs.set('bg-motion', 'moving'); applyAppearance();
  }, process.env.INTENSITY || '90');
  if (KINDS.includes('bg')) {
    if (!process.env.UI) await page.evaluate(() => document.body.classList.add('bare'));
    await page.evaluate(() => ensureModule('bgArt'));
    const ids = (await page.evaluate(() => BG_ART_STYLES)).filter((id) => !ONLY.length || ONLY.includes(id)).filter((id, i) => i % PARTS === PART - 1);
    for (const id of ids) {
      const began = Date.now();
      await page.evaluate((style) => { prefs.set('bgArt', 'on'); prefs.set('bg-style', style); applyAppearance(); startBgArt(); }, id);
      //: The old picture stays up until the new one is drawn: the new one's own layer, and no other.
      await page.waitForFunction((style) => {
        const layers = [...document.querySelectorAll('.bg-art-layer')];
        return layers.length ? layers.length === 1 && layers[0].dataset.kind === style && layers[0].dataset.read : document.querySelector('#bg-art-canvas');
      }, id, { timeout: 30000 }).catch(() => console.log('late', id));
      const up = Date.now() - began;
      const was = await busy();
      await page.waitForTimeout(HOLD);
      cost[`bg-${id}`] = { up, mainMsPerS: Math.round((await busy() - was) * 1e6 / HOLD) };
      await shoot('bg', id);
    }
    await page.evaluate(() => { prefs.set('bgArt', 'off'); stopBgArt(); applyAppearance(); });
  }
  if (KINDS.includes('saver')) {
    const ids = (await page.evaluate(async () => { await screensaverDo('reset'); return screensaverScenes.map((s) => s.id); })).filter((id) => !ONLY.length || ONLY.includes(id)).filter((id, i) => i % PARTS === PART - 1);
    for (const id of ids) {
      await page.evaluate(async (scene) => { await screensaverDo('set', { scene }); await screensaverDo('start'); }, id);
      await page.waitForFunction(() => document.querySelector('body > .screensaver [data-ready], body > .screensaver[data-ready]'), null, { timeout: 30000 }).catch(() => console.log('late', id));
      const pace = () => page.evaluate(() => { const p = window.screensaverScene?.now?.pace; return p ? { frames: p.frames, ms: p.ms, share: p.share } : null; });
      const from = await pace();
      await page.waitForTimeout(HOLD * 1.6);
      const to = await pace();
      if (from && to) cost[`saver-${id}`] = { frames: to.frames - from.frames, msPerFrame: to.frames > from.frames ? +((to.ms - from.ms) / (to.frames - from.frames)).toFixed(2) : 0, share: to.share };
      await shoot('saver', id);
      await page.evaluate(() => screensaverDo('end'));
      await page.waitForFunction(() => !document.querySelector('body > .screensaver'), null, { timeout: 8000 }).catch(() => console.log('stays', id));
    }
  }
  fs.writeFileSync(`${OUT}/cost-${KINDS.join('')}-${THEME}-${width}-${PART}.json`, JSON.stringify(cost, null, 1));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
