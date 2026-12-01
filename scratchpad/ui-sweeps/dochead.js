// The documents editor's header row (owner bug 2026-12-01: the Edit chevron wrapped to a
// second line under Edit at a ~930px pane). Prints, per width, the dock's height and the
// rows its visible controls sit on (distinct tops), and which control broke the line.
//   BASE=http://127.0.0.1:8791 THEME=dark WIDTHS=768,960,1280,1440 node dochead.js
const { boot } = require('./lib.js');
(async () => {
  const widths = (process.env.WIDTHS || '768,960,1280,1440').split(',').map(Number);
  let bad = 0;
  for (const w of widths) {
    const { browser, page } = await boot({ viewport: { width: w, height: 900 } });
    await page.evaluate(async () => {
      const d = await apiJson('/documents', { method: 'POST', body: JSON.stringify({ title: 'test-checklist', content: '- [ ] one\n- [ ] two\n', file_type: 'md' }) });
      switchTab('documents'); await new Promise((r) => setTimeout(r, 800));
      await loadDocuments(d.id);
    });
    await page.waitForTimeout(2000);
    const r = await page.evaluate(() => {
      const dock = document.querySelector('#tab-documents .doc-dock');
      const vis = (el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
      const leaves = [...dock.querySelectorAll('button, summary, input, .doc-save-status, [id$="status"]')].filter(vis).filter((el) => !el.closest('.doc-dock-menu-list, .menu-list, [role=menu]'));
      const rows = new Map();
      for (const el of leaves) { const b = el.getBoundingClientRect(); const mid = Math.round(b.top + b.height / 2); const k = [...rows.keys()].find((t) => Math.abs(t - mid) < 8) ?? mid; if (!rows.has(k)) rows.set(k, []); rows.get(k).push(el.id || el.className.split(' ')[0] || el.tagName); }
      const db = dock.getBoundingClientRect();
      const pane = document.querySelector('#tab-documents .doc-main')?.getBoundingClientRect();
      return { dockW: Math.round(db.width), dockH: Math.round(db.height), paneW: pane && Math.round(pane.width), rows: [...rows.entries()].sort((a, b) => a[0] - b[0]).map(([t, ids]) => ids.join(' ')) };
    });
    if (r.rows.length > 1) bad++;
    console.log(`${w}: dock ${r.dockW}x${r.dockH} pane ${r.paneW} rows ${r.rows.length}`);
    r.rows.forEach((row, i) => console.log(`  row ${i + 1}: ${row}`));
    await browser.close();
  }
  console.log(bad ? `FAIL ${bad} width(s) wrap` : 'PASS one row at every width');
  process.exit(bad ? 1 : 0);
})();
