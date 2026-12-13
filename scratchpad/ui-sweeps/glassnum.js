// Does each glass control change a glass surface's computed style? Reads backdrop-filter and the background's alpha on
// the first few surfaces with a backdrop blur, with each slider at min, mid and max (glass on, sheen on).
//   BASE=http://127.0.0.1:8811 SCRATCH=/tmp/x THEME=light node scratchpad/ui-sweeps/glassnum.js
const { boot } = require('./lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const out = await page.evaluate(async () => {
    await ensureModule('settingsControls');
    prefs.set('glass', 'on'); prefs.set('glass-sheen', 'on'); applyAppearance();
    const read = () => {
      const rows = [];
      for (const el of document.querySelectorAll('body *')) {
        const cs = getComputedStyle(el);
        if (cs.backdropFilter && cs.backdropFilter !== 'none' && el.getBoundingClientRect().width > 40) {
          const m = cs.backgroundColor.match(/[\d.]+/g) || [];
          rows.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : ''} bf=${cs.backdropFilter.replace(/\s+/g, ' ').slice(0, 40)} a=${m[3] ?? 1}`);
          if (rows.length >= 6) break;
        }
      }
      return rows;
    };
    const res = {};
    for (const id of ['glass-blur', 'glass-opacity', 'glass-sheen-strength']) {
      const input = document.getElementById(id); res[id] = {};
      for (const [k, v] of [['min', input.min], ['mid', String(Math.round((+input.min + +input.max) / 2))], ['max', input.max]]) {
        input.value = v; input.dispatchEvent(new Event('input', { bubbles: true }));
        await new Promise((r) => setTimeout(r, 150));
        res[id][k] = { v, rows: read(), sheen: getComputedStyle(document.documentElement).getPropertyValue('--glass-sheen-strength'), op: getComputedStyle(document.documentElement).getPropertyValue('--glass-opacity') };
      }
    }
    return res;
  });
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
