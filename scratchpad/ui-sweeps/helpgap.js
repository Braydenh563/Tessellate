// Every visible help '?' : gap between its label's text end and the '?' left edge.
process.env.SCRATCH = process.env.SCRATCH || __dirname;
const { boot } = require('./lib.js');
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
