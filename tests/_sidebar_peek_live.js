// The measure behind tests/test_sidebar_peek_width.py: for each resizable sidebar, its pinned width, its rail, and the width
// it peeks to under a real pointer, with the width the owner dragged it to (425) stored first. Prints one JSON array.
// Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps), W (viewport width), THEME.
const { boot } = require(process.env.SWEEPS + '/lib.js');
const W = Number(process.env.W || 1440);
const SIDEBARS = [['sidebar', 'notes'], ['chat-sidebar', 'chat'], ['doc-sidebar', 'documents'], ['skills-sidebar', 'library']];
(async () => {
  const { browser, page } = await boot({ viewport: { width: W, height: 900 }, serviceWorkers: 'block' });
  await page.waitForTimeout(1200);
  await page.evaluate((ids) => { for (const id of ids) { prefs.set('sidebarWidth:' + id, '425'); prefs.set('sidebarCollapsed:' + id, '0'); } }, SIDEBARS.map((s) => s[0]));
  await page.reload({ waitUntil: 'domcontentloaded' }); await page.waitForTimeout(3500);
  //: A fresh data dir asks about update checks on its first start, a modal over the rail; declining it is not what is measured.
  const dismiss = async () => { const b = page.getByRole('button', { name: "Don't check" }); if (await b.count()) await b.first().click().catch(() => {}); await page.waitForTimeout(300); };
  await dismiss();
  //: A width that is the same on two looks with no transition running: a fixed wait was short on a loaded machine (L-general-7502).
  const settled = (id) => page.waitForFunction((id) => {
    const a = document.getElementById(id); const width = String(a.getBoundingClientRect().width);
    const same = a.dataset.peekSeen === width && !a.getAnimations().some((one) => one.playState === 'running');
    a.dataset.peekSeen = width; return same;
  }, id, { polling: 150 });
  const out = [];
  for (const [id, tab] of SIDEBARS) {
    await dismiss();
    await page.evaluate((t) => switchTab(t), tab); await page.waitForTimeout(1200);
    if (id === 'skills-sidebar') { await page.evaluate(() => document.querySelector('#library-subtabs [data-target=library-view-skills]')?.click()); await page.waitForTimeout(1200); }
    const read = () => page.evaluate((id) => { const a = document.getElementById(id); const b = a.getBoundingClientRect(); return { width: b.width, scroll: a.scrollWidth - a.clientWidth, left: b.left, centre: [b.left + b.width / 2, b.top + 60] }; }, id);
    await page.mouse.move(W - 5, 5);
    const open = await read();
    const toggle = () => page.evaluate((id) => document.getElementById(id).querySelector('.sidebar-collapse-toggle').click(), id);
    await toggle(); await page.mouse.move(W - 5, 5); await settled(id);
    const rail = await read();
    await page.mouse.move(rail.centre[0], rail.centre[1]);
    //: It opens after a hover delay: wait for it to start, and let the assertion report one that never does.
    await page.waitForFunction(([id, width]) => document.getElementById(id).getBoundingClientRect().width > width + 4, [id, rail.width]).catch(() => {});
    await settled(id);
    const peek = await read();
    //: What is under the pointer, so a failure says whether the peek never opened or something sat in front of the rail.
    peek.under = await page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return (e?.id || e?.className || e?.tagName || '').toString().slice(0, 50) + (e?.closest?.('.confirm-overlay') ? ' | ' + e.closest('.confirm-overlay').textContent.trim().replace(/\s+/g, ' ').slice(0, 160) : ''); }, rail.centre);
    await page.mouse.move(W - 5, 5); await page.waitForTimeout(300);
    await toggle(); await page.waitForTimeout(300);
    out.push({ id, open: open.width, rail: rail.width, peek: peek.width, scroll: peek.scroll, under: peek.under });
  }
  console.log(JSON.stringify(out)); await browser.close();
})();
