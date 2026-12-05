// How many times the background art is rebuilt (bgArtRun) while each Appearance slider is dragged. A slider restyles;
// only a change of the art's style or seed rebuilds. Art on, glass on.
//   BASE=http://127.0.0.1:8811 SCRATCH=/tmp/x node scratchpad/ui-sweeps/bgslider.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const res = await page.evaluate(async () => {
    await ensureModule('settingsControls'); await ensureModule('bgArt');
    prefs.set('bgArt', 'on'); prefs.set('glass', 'on'); applyAppearance(); startBgArt();
    await new Promise((r) => setTimeout(r, 600));
    let n = 0; const orig = window.bgArtRun; window.bgArtRun = (...a) => { n++; return orig(...a); };
    const out = {};
    for (const id of ['radius-slider', 'zoom-slider', 'shadow-intensity', 'glass-sheen-strength', 'glass-blur', 'glass-opacity', 'bg-intensity']) {
      const el = document.getElementById(id); if (!el) { out[id] = 'missing'; continue; }
      n = 0;
      for (let k = 0; k <= 10; k++) { el.value = String(Math.round(+el.min + (+el.max - +el.min) * k / 10)); el.dispatchEvent(new Event('input', { bubbles: true })); await new Promise((r) => setTimeout(r, 40)); }
      await new Promise((r) => setTimeout(r, 300)); out[id] = n;
    }
    return out;
  });
  console.log(JSON.stringify(res)); await browser.close();
})();
