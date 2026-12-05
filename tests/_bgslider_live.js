// The measure behind tests/test_bg_slider_restyles_only.py: how many times the background art is rebuilt (bgArtRun) while
// each Appearance slider is dragged (input events only, as a drag fires them), then once on release. Prints one JSON object.
// Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const res = await page.evaluate(async () => {
    await ensureModule('settingsControls'); await ensureModule('bgArt');
    prefs.set('bgArt', 'on'); prefs.set('glass', 'on'); applyAppearance(); startBgArt();
    await new Promise((r) => setTimeout(r, 600));
    let n = 0; const orig = window.bgArtRun; window.bgArtRun = (...a) => { n++; return orig(...a); };
    const drag = {}; const release = {};
    for (const id of ['radius-slider', 'shadow-intensity', 'glass-sheen-strength', 'glass-blur', 'glass-opacity', 'bg-intensity']) {
      const el = document.getElementById(id); if (!el) { drag[id] = -1; continue; }
      n = 0;
      for (let k = 0; k <= 10; k++) { el.value = String(Math.round(+el.min + (+el.max - +el.min) * k / 10)); el.dispatchEvent(new Event('input', { bubbles: true })); await new Promise((r) => setTimeout(r, 40)); }
      await new Promise((r) => setTimeout(r, 300)); drag[id] = n;
      n = 0; el.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); release[id] = n;
    }
    return { drag, release };
  });
  console.log(JSON.stringify(res)); await browser.close();
})();
