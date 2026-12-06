// The measure behind tests/test_find_every_tab.py: what Ctrl+F opens on each tab, after a board and a mind map have been
// opened once (the state that broke it: the board's own search took the chord on every other tab). Prints one JSON object
// { tab: "global" | "board" | "document" | "settings" | "none" }. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  await page.waitForTimeout(1500);
  const ids = await page.evaluate(async () => {
    const make = async (name, kind) => (await (await api('/whiteboard/boards', { method: 'POST', body: JSON.stringify({ name, kind }) })).json()).id;
    return { board: await make('Find board', 'whiteboard'), map: await make('Find map', 'mindmap') };
  });
  const shown = (sel) => `(() => { const el = document.querySelector(${JSON.stringify(sel)}); return !!el && !el.closest('.hidden') && el.getClientRects().length > 0; })()`;
  const surface = () => page.evaluate(() => {
    const vis = (sel) => { const el = document.querySelector(sel); return !!el && !el.closest('.hidden') && el.getClientRects().length > 0; };
    if (vis('#settings-modal') && document.activeElement?.id === 'settings-search') return 'settings';
    if (vis('#wb-search-bar')) return 'board';
    if ([...document.querySelectorAll('.cm-search')].some((e) => e.getClientRects().length)) return 'document';
    if (vis('#global-find-bar') && document.activeElement?.id === 'global-find-input') return 'global';
    return 'none';
  });
  const press = async () => { await page.keyboard.press('Control+f'); await page.waitForTimeout(500); const s = await surface(); await page.keyboard.press('Escape'); await page.waitForTimeout(200); return s; };
  const out = {};
  const openBoard = async (id) => { await page.evaluate((id) => { switchTab('whiteboard'); return openWhiteboardBoard(id); }, id); await page.waitForTimeout(1500); };
  await openBoard(ids.board); out['board'] = await press();
  await openBoard(ids.map); out['mind map'] = await press();
  for (const tab of ['dashboard', 'notes', 'chat', 'library', 'graph', 'timeline', 'reminders']) {
    await page.evaluate((t) => switchTab(t), tab); await page.waitForTimeout(1500); out[tab] = await press();
  }
  await page.evaluate(() => switchTab('documents')); await page.waitForTimeout(1500); out['documents'] = await press();
  await page.evaluate(() => openSettingsModal()); await page.waitForTimeout(1000); out['settings'] = await press();
  await page.evaluate(() => closeSettingsModal()); await page.waitForTimeout(300);
  await page.evaluate(() => switchTab('notes')); await page.waitForTimeout(800); out['notes again'] = await press();
  console.log(JSON.stringify(out)); await browser.close();
})();
