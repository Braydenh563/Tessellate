// Driver for tests/test_origin_bridge_styled_l587.py: the carry-over page's computed style.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ serviceWorkers: 'block' });
  await p.route('**/js/origin-bridge.js', (r) => r.fulfill({ status: 200, contentType: 'application/javascript', body: '' }));
  await p.goto(process.env.BASE + '/origin-bridge.html?to=localhost', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(1200);
  console.log(JSON.stringify(await p.evaluate(() => {
    const splash = document.querySelector('.boot-splash');
    const cs = getComputedStyle(splash), line = splash.querySelector('span:last-child');
    return { position: cs.position, ground: cs.backgroundColor, page: getComputedStyle(document.documentElement).getPropertyValue('--opening-hue'), font: getComputedStyle(line).fontFamily, height: splash.getBoundingClientRect().height, vh: innerHeight };
  })));
  await b.close();
})();
