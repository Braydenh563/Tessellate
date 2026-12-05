// Computed-style dump for the cascade-layer measurement (L-ui-modernisation-1).
// usage: OUT=file.json THEME=dark node cs-dump.js
const { boot } = require('./lib.js');
const PROPS = ['display','position','top','left','right','bottom','width','height','min-width','min-height','max-width','max-height','margin-top','margin-right','margin-bottom','margin-left','padding-top','padding-right','padding-bottom','padding-left','color','background-color','background-image','border-top-width','border-top-color','border-top-style','border-radius','box-shadow','font-size','font-weight','font-family','line-height','letter-spacing','text-align','opacity','z-index','overflow-x','overflow-y','flex-direction','align-items','justify-content','gap','grid-template-columns','transform','transition-duration','cursor','pointer-events','visibility','backdrop-filter','outline-style','text-decoration-line','white-space'];
(async () => {
  const { browser, page } = await boot({});
  await page.waitForTimeout(1500);
  const out = {};
  const dump = async (tab) => {
    const rows = await page.evaluate((props) => {
      const res = {};
      const walk = (el, path) => {
        const cs = getComputedStyle(el);
        res[path + ':' + el.tagName + (el.id ? '#' + el.id : '')] = props.map((p) => cs.getPropertyValue(p)).join('|');
        let i = 0;
        for (const c of el.children) walk(c, path + '/' + i++);
      };
      walk(document.body, 'b');
      return res;
    }, PROPS);
    for (const [k, v] of Object.entries(rows)) out[tab + '|' + k] = v;
  };
  await dump('boot');
  for (const tab of ['library', 'notes', 'chat', 'graph', 'timeline', 'reminders', 'dashboard']) {
    await page.evaluate((t) => document.getElementById('tab-btn-' + t)?.click(), tab);
    await page.waitForTimeout(1500);
    await dump(tab);
  }
  // Settings and the palette, the two big overlays.
  await page.keyboard.press('Control+k'); await page.waitForTimeout(800); await dump('palette'); await page.keyboard.press('Escape');
  require('fs').writeFileSync(process.env.OUT, JSON.stringify({ props: PROPS, out }));
  console.log('elements', Object.keys(out).length);
  await browser.close();
})();
