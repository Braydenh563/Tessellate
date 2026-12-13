// Settings rows with a text value on the right: label name centre vs value first-line centre.
// MODE=controls (L-ui-modernisation-459, "these arent aligned"): every row with a control
// cluster (reset, slider, value, select, switch): the centre-y spread of the cluster's
// pieces, and the cluster's centre against the name's first text line and its '?'.
process.env.SCRATCH = process.env.SCRATCH || __dirname;
const { boot } = require('./lib.js');
(async () => {
  const W = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width: W, height: 900 } });
  await page.evaluate(() => openSettingsModal('models'));
  await page.waitForTimeout(1000);
  const sections = await page.evaluate(() => [...document.querySelectorAll('#settings-nav button[data-section]')].map((b) => b.dataset.section));
  let max = 0, n = 0; const bad = [];
  for (const s of sections) {
    await page.evaluate((x) => { showSettingsSection(x); for (const d of document.querySelectorAll(`#settings-${x} details`)) d.open = true; }, s);
    await page.waitForTimeout(400);
    if (process.env.MODE === 'controls') {
      const c = await page.evaluate((x) => {
        const sec = document.getElementById(`settings-${x}`);
        const mid = (q) => q.top + q.height / 2;
        const out = [];
        for (const row of sec.querySelectorAll('.setting-row')) {
          if (!row.checkVisibility()) continue;
          const lab = row.querySelector(':scope > .setting-label'); if (!lab) continue;
          const ctl = [...row.children].filter((k) => k !== lab && k.checkVisibility() && getComputedStyle(k).position !== 'absolute');
          if (ctl.length !== 1) continue;
          const pieces = [...ctl[0].querySelectorAll('input:not([type=hidden]),select,button,.slider-value,.switch,.select-shell')]
            .filter((e) => e.checkVisibility() && !e.parentElement.closest('.select-shell,.switch,button') && e.getBoundingClientRect().height);
          if (!pieces.length) continue;
          const cr = ctl[0].getBoundingClientRect();
          // The cluster's first line only: a wrapped cluster (swatches, a list) is many lines.
          const rects = pieces.map((e) => e.getBoundingClientRect());
          const line1 = Math.min(...rects.map((q) => q.bottom));
          const ys = rects.filter((q) => q.top < line1).map(mid);
          const w = document.createTreeWalker(lab, NodeFilter.SHOW_TEXT, { acceptNode: (t) => t.textContent.trim() && !t.parentElement.closest('button,small,.muted') ? 1 : 3 });
          const t = w.nextNode(); if (!t) continue;
          const rg = document.createRange(); rg.selectNodeContents(t);
          const r0 = [...rg.getClientRects()].find((q) => q.height); if (!r0) continue;
          if (cr.top >= r0.bottom - 1) continue; // wrapped under the name: not side by side
          const help = lab.querySelector('[data-help-for]');
          const cy = (Math.max(...ys) + Math.min(...ys)) / 2;
          out.push({ id: row.id || lab.textContent.trim().slice(0, 30), spread: Math.max(...ys) - Math.min(...ys), toName: cy - mid(r0),
            helpToName: help && help.checkVisibility() ? mid(help.getBoundingClientRect()) - mid(r0) : 0 });
        }
        return out;
      }, s);
      for (const o of c) {
        n++; const d = Math.max(o.spread, Math.abs(o.toName), Math.abs(o.helpToName)); if (d > max) max = d;
        if (d > 1) bad.push(`${s}: ${o.id} spread ${o.spread.toFixed(1)} toName ${o.toName.toFixed(1)} help ${o.helpToName.toFixed(1)}`);
      }
      continue;
    }
    const r = await page.evaluate((x) => {
      const sec = document.getElementById(`settings-${x}`);
      const line = (el) => {
        const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: (t) => t.textContent.trim() && !t.parentElement.closest('button,[data-help-for]') ? 1 : 3 });
        const t = w.nextNode(); if (!t) return null;
        const rg = document.createRange(); rg.selectNodeContents(t);
        const rc = [...rg.getClientRects()].filter((q) => q.height);
        return rc.length ? rc[0] : null;
      };
      const out = [];
      for (const row of sec.querySelectorAll('.setting-row')) {
        if (!row.checkVisibility()) continue;
        const lab = row.querySelector(':scope > .setting-label'); if (!lab) continue;
        const vals = [...row.children].filter((k) => k !== lab && k.checkVisibility() && getComputedStyle(k).position !== 'absolute');
        if (vals.length !== 1) continue;
        const v = vals[0];
        if (v.querySelector('input,select,textarea,button,a[href],summary,canvas,svg,img,[role=switch],.select-shell,.switch')) continue;
        if (!v.textContent.trim()) continue;
        const nm = lab.querySelector(':scope > span') || lab;
        const a = line(nm), b = line(v); if (!a || !b) continue;
        const vr = v.getBoundingClientRect(), lr = lab.getBoundingClientRect();
        if (vr.top >= lr.bottom - 1) continue; // wrapped under the label: not side by side
        out.push({ id: v.id || (lab.textContent.trim().slice(0, 30)), d: (b.top + b.height / 2) - (a.top + a.height / 2), cls: v.className });
      }
      return out;
    }, s);
    for (const o of r) { n++; const d = Math.abs(o.d); if (d > max) max = d; if (d > 1) bad.push(`${s}: ${o.id} ${o.d.toFixed(1)}px (${o.cls})`); }
  }
  console.log(`W=${W} THEME=${process.env.THEME || 'light'} ${process.env.MODE === 'controls' ? 'control rows' : 'text-value rows'} ${n}, max offset ${max.toFixed(2)}px, over 1px: ${bad.length}`);
  bad.forEach((b) => console.log('  ' + b));
  await browser.close();
})();
