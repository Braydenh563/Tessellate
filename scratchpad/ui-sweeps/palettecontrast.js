// The contrast model (tests/_colour_model.py) against the running app: every palette in both modes, the panes
// composited on a canvas from getComputedStyle. Prints the ratios as JSON.
//   BASE=http://127.0.0.1:8792 node scratchpad/ui-sweeps/palettecontrast.js > app.json
//   python scratchpad/ui-sweeps/palettecontrast_compare.py app.json
const { boot } = require('./lib.js');

(async () => {
  const { browser, page } = await boot({ reducedMotion: 'reduce' });
  await page.evaluate(() => ensureModule('settingsControls'));
  const ids = await page.evaluate(() => PALETTES.map((p) => p.id));
  const out = {};
  for (const mode of ['light', 'dark']) {
    for (const id of ids) {
      await page.evaluate(({ id, mode }) => {
        settingsLook.quiet = Date.now() + 60000;
        for (const k of ['accent-custom', 'page-bg', 'page-bg-dark', 'glass']) prefs.remove(k);
        applyCustomAccent(null); applyPageBackground(null);
        delete document.documentElement.dataset.accent;
        delete document.documentElement.dataset.pageWash;
        applyThemeChoice(mode);
        applyPalette(id);
      }, { id, mode });
      await page.waitForFunction((id) => {
        const light = getComputedStyle(document.documentElement).getPropertyValue('--page');
        return document.documentElement.dataset.palette === (id === 'default' ? undefined : id) && light;
      }, id);
      await page.waitForTimeout(250);
      out[`${id} ${mode}`] = await page.evaluate(() => {
        const probe = document.body.appendChild(document.createElement('div'));
        const read = (name) => { probe.style.color = `var(${name})`; return getComputedStyle(probe).color; };
        const c = document.createElement('canvas'); c.width = c.height = 1;
        const g = c.getContext('2d', { willReadFrequently: true });
        const paint = (...layers) => {
          g.clearRect(0, 0, 1, 1);
          for (const layer of layers) { g.fillStyle = layer; g.fillRect(0, 0, 1, 1); }
          return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3);
        };
        const lum = (rgb) => rgb.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
          .reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
        const ratio = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
        const pageValue = getComputedStyle(document.documentElement).getPropertyValue('--page').trim();
        const stops = pageValue.startsWith('linear') ? pageValue.match(/#[0-9a-fA-F]{6}/g) : [pageValue];
        const inks = { ink: read('--ink'), muted: read('--muted'), 'accent-text': read('--accent-text') };
        const card = read('--card');
        const result = {};
        const keep = (name, value) => { result[name] = Math.min(result[name] ?? 99, value); };
        for (const stop of stops) {
          const pane = paint(stop, card);
          for (const [name, colour] of Object.entries(inks)) {
            if (name !== 'accent-text') keep(`${name} on page`, ratio(paint(stop, colour), paint(stop)));
            keep(`${name === 'accent-text' ? 'accent-text on card' : `${name} on card`}`, ratio(paint(stop, card, colour), pane));
          }
          keep('accent mark on card', ratio(paint(stop, card, read('--accent')), pane));
        }
        probe.remove();
        return result;
      });
    }
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
