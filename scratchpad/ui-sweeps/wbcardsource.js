// L-whiteboard-127: a note card on a board has its own open button, the
// context menu and the command open the note, and the toast's "Show on board"
// brings back the board with the card selected.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/wbcardsource.js
const { boot } = require("./lib.js");
let fails = 0;
const check = (ok, what) => { console.log(`${ok ? "PASS" : "FAIL"}  ${what}`); if (!ok) fails++; };
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.click('[data-tab="library"]'); await page.waitForTimeout(700);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.waitForFunction(() => typeof window.initWhiteboard === "function", null, { timeout: 30000 });
  const made = await page.evaluate(async () => {
    await initWhiteboard();
    const board = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Source " + Date.now() }) });
    const note = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "Garden fence quote from Sam" }) });
    return { board: board.id, note: note.id };
  });
  await page.evaluate(async (m) => { await openWhiteboardBoard(m.board); await refreshEntries?.(); }, made);
  await page.waitForTimeout(800);
  const node = await page.evaluate(async (m) => apiJson("/whiteboard/nodes", { method: "POST", body: JSON.stringify({ entry_id: m.note, board_id: m.board, x: 200, y: 200, z: 1 }) }), made);
  await page.evaluate(async () => { await loadEntries?.(); await fetchWhiteboardState(); renderWhiteboardNow(); });
  await page.waitForTimeout(800);
  await page.evaluate((id) => selectWbItem("node", id), node.id);
  await page.waitForTimeout(400);
  const btn = await page.evaluate((id) => { const b = document.querySelector(`.node-card[data-id="${id}"] .wb-card-open`); if (!b) return null; const r = b.getBoundingClientRect(); const cs = getComputedStyle(b); return { w: r.width, h: r.height, op: cs.opacity, label: b.getAttribute("aria-label") }; }, node.id);
  console.log(JSON.stringify(btn));
  check(btn && btn.op === "1" && btn.w >= 20, "selected card shows its open button at full opacity");
  await page.click(`.node-card[data-id="${node.id}"] .wb-card-open`);
  await page.waitForTimeout(900);
  const tab = await page.evaluate(() => document.querySelector('[data-tab].active, [data-tab][aria-selected="true"]')?.getAttribute("data-tab"));
  check(tab === "notes", `the note opens in Notes (tab ${tab})`);
  const toastBtn = page.locator(".toast button", { hasText: "Show on board" });
  check(await toastBtn.count() > 0, "the toast offers Show on board");
  await toastBtn.first().click();
  await page.waitForTimeout(1200);
  const back = await page.evaluate((id) => ({ view: !document.getElementById("library-view-whiteboard")?.classList.contains("hidden"), sel: window.wbSelectedItem && window.wbSelectedItem.id }), node.id).catch(() => ({}));
  console.log(JSON.stringify(back));
  const sel = await page.evaluate((id) => document.querySelector(`.node-card[data-id="${id}"]`)?.classList.contains("wb-selected"), node.id);
  check(sel === true, "the board is back with the card selected");
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
