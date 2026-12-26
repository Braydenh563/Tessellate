// The measure behind tests/test_bg_slider_restyles_only.py: how many times the background art is rebuilt (bgArtRun) while
// each Appearance slider is dragged (input events only, as a drag fires them), then once on release. Prints one JSON object.
// Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const res = await page.evaluate(async () => {
    await ensureModule('settingsControls'); await ensureModule('bgArt');
    $('bg-intensity'); prefs.set('bgArt', 'on'); prefs.set('glass', 'on'); applyAppearance(); startBgArt();
    await new Promise((r) => setTimeout(r, 600));
    let n = 0; const orig = window.bgArtRun; window.bgArtRun = (...a) => { n++; return orig(...a); };
    const drag = {}; const release = {}; const stored = {}; const keep = prefs.set; let puts = 0; let own = ''; prefs.set = (key, ...a) => { if (key === own) puts++; return keep(key, ...a); };
    for (const id of ['radius-slider', 'shadow-intensity', 'glass-sheen-strength', 'glass-blur', 'glass-opacity', 'bg-intensity']) {
      const el = $(id); if (!el) { drag[id] = -1; continue; }
      n = 0; puts = 0; own = id === 'radius-slider' ? 'radius' : id;
      for (let k = 0; k <= 10; k++) { el.value = String(Math.round(+el.min + (+el.max - +el.min) * k / 10)); el.dispatchEvent(new Event('input', { bubbles: true })); await new Promise((r) => setTimeout(r, 40)); }
      await new Promise((r) => setTimeout(r, 300)); drag[id] = n; const during = puts;
      n = 0; el.dispatchEvent(new Event('change', { bubbles: true })); await new Promise((r) => setTimeout(r, 300)); release[id] = n; stored[id] = [during, puts, prefs.get(own, null) === el.max];
    }
    // A dear page (its script made slow here): the Glass sample follows each step, the page's root waits for the thumb to rest.
    const paint = window.applyAppearance; window.applyAppearance = () => { paint(); const t = performance.now(); while (performance.now() - t < 20); };
    const move = (el, v, type) => { el.value = v; el.dispatchEvent(new Event(type, { bubbles: true })); };
    const tick = (ms) => new Promise((r) => setTimeout(r, ms));
    const drawn = () => [document.documentElement.style.getPropertyValue('--glass-blur'), $('glass-sample').style.getPropertyValue('--glass-filter')];
    const blur = $('glass-blur'); const live = [];
    move(blur, '4', 'input'); await tick(600); // the first step finds out what the page costs
    for (const v of ['9', '15', '21']) { move(blur, v, 'input'); live.push(drawn()); }
    await tick(900); live.push(drawn()); move(blur, '21', 'change'); await tick(300); live.push(drawn()); window.applyAppearance = paint;
    return { drag, release, live, stored, held: Object.keys(settingsLook.held).length };
  });
  console.log(JSON.stringify(res)); await browser.close();
})();
