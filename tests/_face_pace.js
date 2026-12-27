// The measure behind tests/test_face_pace_12901.py: one drawn face at rest under the app's own sheet, with and without
// avatars-pace.js. Prints one JSON object. Env: ROOT.
const fs = require('fs');
const { chromium } = require('playwright');
const read = (name) => fs.readFileSync(`${process.env.ROOT}/frontend/${name}`, 'utf8');
const FACE = `<span class="nm-live"><svg class="nm-atlas" style="--nm-delay: -1.2s" width="56" height="56" viewBox="0 0 64 64"><g class="atl-rig"><g class="atl-sway">
  <rect x="16" y="16" width="32" height="32"/><g class="atl-blink nm-blinks"><g class="atl-lid"><rect x="20" y="20" width="8" height="8" fill="#fff"/></g></g></g></g></svg></span>`;

(async () => {
  const browser = await chromium.launch();
  const out = {};
  for (const paced of [false, true]) {
    const page = await browser.newPage({ viewport: { width: 900, height: 600 } });
    await page.setContent('<!doctype html><html><body><div id="room"></div><div id="below" style="height:3000px"></div></body></html>');
    await page.addStyleTag({ content: read('css/characters-lazy.css') });
    if (paced) await page.addScriptTag({ content: read('js/avatars-pace.js') });
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Performance.enable');
    const styles = async () => (await cdp.send('Performance.getMetrics')).metrics.find((m) => m.name === 'RecalcStyleCount').value;
    const over = async (ms) => {
      const was = await styles();
      await page.waitForTimeout(ms);
      return (await styles()) - was;
    };
    await page.evaluate((face) => { document.getElementById('room').innerHTML = face; }, FACE);
    await page.waitForTimeout(400);
    const seen = { resting: await over(3000) };
    //: Where each loop stands against where the clock says it should: the pace may lag by a step, never drift.
    seen.behind = await page.evaluate(() => {
      window.shown = document.timeline.currentTime;
      return document.getAnimations().map((a) => [a.animationName, a.playState, Math.round(a.currentTime)]);
    });
    await page.evaluate(() => { document.getElementById('room').hidden = true; });
    await page.waitForTimeout(300);
    seen.gone = await over(1000);
    await page.evaluate(() => { document.getElementById('room').hidden = false; });
    await page.waitForTimeout(400);
    seen.back = await over(1500);
    await page.evaluate(() => scrollTo(0, 2000));
    await page.waitForTimeout(400);
    seen.scrolledAway = await over(1500);
    await page.evaluate(() => scrollTo(0, 0));
    await page.waitForTimeout(400);
    seen.scrolledBack = await over(1500);
    seen.reduced = await page.evaluate(async () => {
      document.documentElement.dataset.motion = 'reduced';
      await new Promise((r) => setTimeout(r, 300));
      return document.getAnimations().length;
    });
    out[paced ? 'paced' : 'plain'] = seen;
    await page.close();
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
