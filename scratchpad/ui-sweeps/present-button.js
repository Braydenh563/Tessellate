// K: a visible Present button in the board/map top bar (click starts presenting), a palette row for the map.
// L: #wb-present-bar measurements: page picker width, button kinds, gaps. BASE=... W=1440|390
const { boot } = require('./lib.js');
(async () => {
  const W = +(process.env.W || 1440);
  const { page, browser } = await boot({ viewport: { width: W, height: W < 600 ? 844 : 900 } });
  await page.click('[data-tab="library"]');
  await page.waitForTimeout(400);
  await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]')?.click());
  await page.waitForFunction(() => ['initWhiteboard', 'openWhiteboardBoard'].every((f) => typeof window[f] === 'function'), null, { timeout: 15000 });
  const made = await page.evaluate(async () => {
    await initWhiteboard();
    const board = await apiJson('/whiteboard/boards', { method: 'POST', body: JSON.stringify({ name: `pr ${Date.now()}` }) });
    await apiJson(`/whiteboard/boards/${board.id}/items`, { method: 'POST', body: JSON.stringify({ kind: 'frame', x: 0, y: 0, w: 300, h: 200, text: 'One' }) }).catch(() => null);
    await apiJson(`/whiteboard/boards/${board.id}/items`, { method: 'POST', body: JSON.stringify({ kind: 'frame', x: 400, y: 0, w: 300, h: 200, text: 'Two' }) }).catch(() => null);
    const map = await apiJson('/whiteboard/boards', { method: 'POST', body: JSON.stringify({ name: `prmap ${Date.now()}`, type: 'map', layout: 'tree-right' }) });
    const root = await apiJson(`/whiteboard/boards/${map.id}/nodes`, { method: 'POST', body: JSON.stringify({ kind: 'topic', text: 'Centre' }) });
    await apiJson(`/whiteboard/boards/${map.id}/nodes`, { method: 'POST', body: JSON.stringify({ kind: 'topic', text: 'A branch', parent_id: root.id }) });
    await apiJson(`/whiteboard/boards/${map.id}/nodes`, { method: 'POST', body: JSON.stringify({ kind: 'topic', text: 'B branch', parent_id: root.id }) });
    return { board: board.id, map: map.id };
  });
  for (const [kind, id] of [['map', made.map], ['board', made.board]]) {
    await page.evaluate((id) => openWhiteboardBoard(id), id);
    await page.waitForTimeout(1500);
    const btn = await page.evaluate(() => {
      const b = document.getElementById('wb-present-btn');
      const r = b?.getBoundingClientRect();
      const bar = document.getElementById('wb-topbar').getBoundingClientRect();
      return b ? { w: Math.round(r.width), h: Math.round(r.height), visible: r.width > 0, insideBar: r.right <= bar.right + 0.5 && r.left >= bar.left, label: b.textContent.trim() } : null;
    });
    console.log(kind, 'button', JSON.stringify(btn));
    if (btn?.visible) {
      await page.click('#wb-present-btn');
      await page.waitForTimeout(800);
      const bar = await page.evaluate(() => {
        const bar = document.getElementById('wb-present-bar');
        if (!bar || bar.classList.contains('hidden')) return { open: false };
        const kids = [...bar.children].filter((c) => c.getBoundingClientRect().width > 0);
        const rects = kids.map((c) => c.getBoundingClientRect());
        const gaps = rects.slice(1).map((r, i) => Math.round((r.left - rects[i].right) * 10) / 10);
        return { open: true, w: Math.round(bar.getBoundingClientRect().width), kids: kids.map((c) => c.id || c.className), gaps, widths: rects.map((r) => Math.round(r.width)), classes: kids.map((c) => c.tagName === 'BUTTON' ? c.className : '') };
      });
      console.log(kind, 'present bar', JSON.stringify(bar));
      if (kind === 'map') { const b = await page.locator('#wb-present-bar').boundingBox(); await page.screenshot({ path: `/tmp/claude-0/present-bar-${process.env.THEME || 'dark'}-${W}.png`, clip: { x: b.x - 10, y: b.y - 10, width: b.width + 20, height: b.height + 20 } }); }
      await page.keyboard.press('Escape');
      await page.waitForTimeout(500);
    }
  }
  const palette = await page.evaluate(() => (typeof WB_COMMANDS !== 'undefined' ? WB_COMMANDS : []).filter((c) => /present/i.test(c.id)).map((c) => c.id + ':' + c.surface));
  console.log('palette rows', JSON.stringify(palette));
  await browser.close();
})();
