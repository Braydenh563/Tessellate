// L-ui-modernisation-486: every search or filter field, measured. Prints, per field,
// the wrapper's height and radius, the input's left padding, whether a magnifier
// is inside the same well, and the input's font size. One set of values is the pass.
// A field in a panel that needs data or a gesture is made visible (ancestors un-hidden)
// and marked "forced"; "unreached" means the owner would not build.
//   SCRATCH=<dir> BASE=http://127.0.0.1:8791 THEME=dark node scratchpad/ui-sweeps/search-fields.js [width]
const { boot } = require('./lib.js');
const width = Number(process.argv[2] || 1440);

const OPENERS = [
  ['finder-input', `openFinder()`],
  ['settings-search', `openSettingsModal('general')`],
  ['learned-search', `openSettingsModal('learned')`],
  ['tool-filter', `openSettingsModal('tools')`],
  ['dash-widgets-search', `switchTab('dashboard'); document.getElementById('dash-widgets-open')?.click()`],
  ['ask-history-search', `switchTab('ask')`],
  ['web-query', `switchTab('web')`],
  ['graph-group-query', `switchTab('graph')`],
  ['doc-outline-filter', `switchTab('documents')`],
  ['global-find-input', ``],
  ['wb-template-search', `surfaceBuild('wbTemplate')`],
  ['wb-search-input', `surfaceBuild('board')`],
  ['ocr-find', `surfaceBuild('ocr')`],
  ['manage-cat-search', `openManageCategories()`],
  ['entity-filter', `openEntitiesSheet()`],
  ['quick-pick-search', `typeof quickAccessManage === 'function' && quickAccessManage([])`],
  ['note-search', `switchTab('notes')`],
  ['library-search', `switchTab('library')`],
];

(async () => {
  const { page, browser } = await boot({ viewport: { width, height: width < 600 ? 844 : 900 } });
  const rows = [];
  for (const [id, open] of OPENERS) {
    try { if (open) await page.evaluate(open); } catch (e) { /* reported as unreached below */ }
    await page.waitForTimeout(600);
    const r = await page.evaluate((id) => {
      const el = document.getElementById(id) || document.querySelector('.' + id + ' input, .' + id);
      if (!el) return { id, reached: 'unreached' };
      let forced = false;
      for (let n = el; n && n !== document.body; n = n.parentElement) {
        if (n.classList.contains('hidden') || n.hidden) { n.classList.remove('hidden'); n.hidden = false; forced = true; }
        if (n.tagName === 'DETAILS' && !n.open) { n.open = true; forced = true; }
        if (getComputedStyle(n).display === 'none') { n.style.display = 'block'; forced = true; }
      }
      const input = el.matches('input') ? el : el.querySelector('input');
      const well = input.closest('.search-field') || input;
      const wc = getComputedStyle(well), ic = getComputedStyle(input);
      const parent = well.parentElement;
      return {
        id, reached: forced ? 'forced' : 'open',
        well: well === input ? 'NO WELL' : well.className,
        h: Math.round(well.getBoundingClientRect().height * 10) / 10,
        radius: wc.borderTopLeftRadius,
        padL: wc.paddingLeft + '/' + ic.paddingLeft,
        magnifier: Boolean(well.querySelector('.search-field-icon, [class*="magnifying-glass"]')),
        font: ic.fontSize,
        overflow: parent ? parent.scrollWidth > parent.clientWidth + 1 : false,
      };
    }, id);
    rows.push(r);
    await page.keyboard.press('Escape').catch(() => {});
    await page.evaluate(() => document.querySelectorAll('dialog[open]').forEach((d) => d.close())).catch(() => {});
  }
  for (const r of rows) console.log(JSON.stringify(r));
  const sets = new Set(rows.filter((r) => r.h).map((r) => `${r.h}|${r.radius}|${r.font}|${r.magnifier}`));
  console.log('DISTINCT (h|radius|font|magnifier):', [...sets].join('  ;  '));
  await browser.close();
})();
