// The measure behind tests/test_face_pace_12901.py: one drawn face at rest under the app's own sheet, with and without
// avatars-pace.js. Prints one JSON object. Env: ROOT.
const fs = require('fs');
const { chromium } = require('playwright');
const read = (name) => fs.readFileSync(`${process.env.ROOT}/frontend/${name}`, 'utf8');
const FACE = `<div id="nm-buddy"><div class="atl-figure-box atl-lit"><span class="nm-live name-mark"><svg class="nm-atlas" style="--nm-delay: -1.2s" width="56" height="56" viewBox="0 0 64 64"><g class="atl-rig"><g class="atl-sway">
  <rect x="16" y="16" width="32" height="32"/><g class="atl-blink nm-blinks"><g class="atl-lid"><rect x="20" y="20" width="8" height="8" fill="#fff"/></g></g></g></g></svg></span></div></div>`;

(async () => {
  const browser = await chromium.launch();
  const out = {};
  for (const paced of [false, true]) {
    const page = await browser.newPage({ viewport: { width: 900, height: 600 } });
    await page.setContent('<!doctype html><html><body><div id="room"></div><div id="below" style="height:3000px"></div></body></html>');
    await page.addStyleTag({ content: read('css/characters-lazy.css') });
    for (const sheet of ['css/05-sidebars-themes.css', 'css/07-whiteboard-misc.css']) {
      const holds = read(sheet).split('\n').join(' ').match(/[^{}]*(?:atl-off|nm-board-held)[^{}]*\{\s*animation-play-state: paused[^}]*\}/g) || [];
      await page.addStyleTag({ content: holds.join('\n').replace(/\/\*.*?\*\//g, '') });
    }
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
    //: Everything the sheet holds a face still with: how far each loop moved under it, and whether it goes on after from there.
    seen.held = {};
    for (const how of ['atl-off', 'nm-buddy-dragging', 'nm-board-held', 'locked']) {
      seen.held[how] = await page.evaluate(async (how) => {
        const later = (ms) => new Promise((r) => setTimeout(r, ms));
        const at = () => document.getAnimations().find((a) => a.animationName === 'atl-breathe').currentTime;
        const mark = document.querySelector('.name-mark');
        const on = (yes) => (how === 'locked' ? document.documentElement.toggleAttribute('data-atlas-hidden', yes)
          : (how === 'nm-board-held' ? mark : how === 'atl-off' ? mark.parentElement : document.getElementById('nm-buddy')).classList.toggle(how, yes));
        on(true);
        await later(300);
        const from = at();
        await later(900);
        const moved = at() - from;
        on(false);
        await later(60);
        const jumped = at() - from;
        await later(900);
        return { moved, jumped, after: at() - from };
      }, how);
    }
    //: Five times over, at five moments of the clock: a step set on a loop the sheet had just ended brought it back for good.
    seen.reduced = await page.evaluate(async () => {
      const later = (ms) => new Promise((r) => setTimeout(r, ms));
      let left = 0;
      for (let turn = 0; turn < 5; turn += 1) {
        document.documentElement.dataset.motion = 'reduced';
        await later(250);
        left += document.getAnimations().length;
        delete document.documentElement.dataset.motion;
        await later(210 + turn * 37);
      }
      return left;
    });
    out[paced ? 'paced' : 'plain'] = seen;
    await page.close();
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
