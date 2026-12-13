// Settings rows with a text value on the right: label name centre vs value first-line centre.
// MODE=controls (L-ui-modernisation-459, "these arent aligned"): every row with a control
// cluster (reset, slider, value, select, switch): the centre-y spread of the cluster's
// pieces, and the cluster's centre against the name's first text line and its '?'.
process.env.SCRATCH = process.env.SCRATCH || __dirname;
const { boot } = require('./lib.js');
// MODE=help (L-ui-modernisation-458): every visible help '?' in Settings, the gap
// from the end of the words it explains to the '?' (DESIGN.md "A help '?'").
if (process.env.MODE === 'help') {
const MEASURE = () => {
  const SEL = '[data-help-for],.setting-hint-toggle,.graph-help-toggle,#wb-help-btn';
  const out = [];
  for (const b of document.querySelectorAll(SEL)) {
    if (b.tagName !== 'BUTTON' || !b.checkVisibility()) continue;
    const br = b.getBoundingClientRect(); if (!br.width) continue;
    // nearest text to the left on the same line, walking up ancestors
    let best = null;
    let anc = b.parentElement;
    for (let i = 0; i < 4 && anc && !best; i++, anc = anc.parentElement) {
      const w = document.createTreeWalker(anc, NodeFilter.SHOW_TEXT);
      let t;
      while ((t = w.nextNode())) {
        if (!t.textContent.trim()) continue;
        const pe = t.parentElement;
        if (pe.closest('button,select,option,.help-body,[hidden],.visually-hidden,.sr-only,input,textarea') ) continue;
        const rg = document.createRange(); rg.selectNodeContents(t);
        for (const q of rg.getClientRects()) {
          if (!q.width) continue;
          const cy = q.top + q.height / 2, by = br.top + br.height / 2;
          if (Math.abs(cy - by) > Math.max(12, br.height / 2)) continue;
          if (q.right > br.left + 1) continue;
          if (!best || q.right > best.right) best = { right: q.right, text: t.textContent.trim().slice(0, 30), cy };
        }
      }
    }
    const id = b.dataset.helpFor || b.id || b.className;
    const host = b.closest('[id]');
    out.push({ id, host: host && host.id, gap: best ? Math.round(br.left - best.right) : null, label: best && best.text, dy: best ? +((br.top + br.height / 2) - best.cy).toFixed(1) : null });
  }
  return out;
};
module.exports = { MEASURE };
if (require.main === module) (async () => {
  const W = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width: W, height: 900 } });
  const res = [];
  await page.evaluate(() => openSettingsModal('models'));
  await page.waitForTimeout(1000);
  const sections = await page.evaluate(() => [...document.querySelectorAll('#settings-nav button[data-section]')].map((b) => b.dataset.section));
  for (const s of sections) {
    await page.evaluate((x) => { showSettingsSection(x); for (const d of document.querySelectorAll(`#settings-${x} details`)) d.open = true; }, s);
    await page.waitForTimeout(400);
    const r = await page.evaluate(MEASURE);
    for (const o of r) res.push({ where: 'settings:' + s, ...o });
  }
  const seen = new Set();
  const rows = res.filter((o) => { const k = o.where.split(':')[0] + o.id + o.label; if (seen.has(k)) return false; seen.add(k); return true; });
  rows.sort((a, b) => (b.gap ?? 999) - (a.gap ?? 999));
  console.log(`W=${W} help buttons ${rows.length}; gap>16: ${rows.filter((o) => o.gap == null || o.gap > 16).length}`);
  for (const o of rows) console.log(`${o.gap}\t${o.dy}\t${o.where}\t${o.id}\t${o.label}`);
  await browser.close();
})();

} else (async () => {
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
