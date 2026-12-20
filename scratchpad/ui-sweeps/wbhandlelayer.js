// L-whiteboard-121: the selected item's resize and turn handles must be the
// topmost thing at each handle's centre even over a later, overlapping item.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/wbhandlelayer.js
const { boot } = require("./lib.js");
let fails = 0;
const check = (ok, what) => { console.log(`${ok ? "PASS" : "FAIL"}  ${what}`); if (!ok) fails++; };
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.click('[data-tab="library"]'); await page.waitForTimeout(700);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.waitForFunction(() => typeof window.initWhiteboard === "function", null, { timeout: 30000 });
  const board = await page.evaluate(async () => { await initWhiteboard(); return apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Handle layer " + Date.now() }) }); });
  await page.evaluate(async (b) => { await openWhiteboardBoard(b); }, board.id);
  await page.waitForTimeout(1200);
  const ids = await page.evaluate(async (b) => {
    const mk = (content, x, y, w, h) => apiJson("/whiteboard/objects", { method: "POST", body: JSON.stringify({ kind: "text", data: { content, bg: "#fff4a3" }, board_id: b, x, y, z: 1, width: w, height: h }) });
    const a = await mk("A", 400, 300, 200, 150);
    const over = await mk("Over", 480, 340, 260, 200); // later in DOM, overlaps A's se corner and edges
    const under = await mk("Under", 300, 260, 160, 120); // earlier-created overlaps nw
    await fetchWhiteboardState(); renderWhiteboardNow();
    return { a: a.id, over: over.id, under: under.id };
  }, board.id);
  await page.waitForTimeout(800);
  await page.evaluate((id) => selectWbItem("object", id), ids.a);
  await page.waitForTimeout(500);
  const res = await page.evaluate((id) => {
    const el = document.querySelector(`.wb-object[data-id="${id}"]`);
    return [...document.querySelectorAll(`.wb-handle-frame .wb-resize-handle, .wb-handle-frame .wb-rotate-handle, .wb-object[data-id="${id}"] .wb-resize-handle, .wb-object[data-id="${id}"] .wb-rotate-handle`)].map((h) => {
      const r = h.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;
      const top = document.elementFromPoint(x, y);
      return { h: h.getAttribute("data-handle") || "rotate", w: r.width, ok: top === h };
    });
  }, ids.a);
  console.log(JSON.stringify(res));
  check(res.length >= 9, "nine handles found");
  for (const r of res) check(r.ok && r.w > 0, `handle ${r.h} is topmost at its centre`);
  //: A drag on the lifted se grip resizes the item, and the grips follow it.
  const before = await page.evaluate((id) => { const r = document.querySelector(`.wb-object[data-id="${id}"]`).getBoundingClientRect(); const h = document.querySelector('.wb-handle-frame .wb-resize-handle[data-handle="se"]').getBoundingClientRect(); return { w: r.width, hx: h.left + h.width / 2, hy: h.top + h.height / 2 }; }, ids.a);
  await page.mouse.move(before.hx, before.hy); await page.mouse.down(); await page.mouse.move(before.hx + 40, before.hy + 30, { steps: 6 }); await page.mouse.up();
  await page.waitForTimeout(400);
  const after = await page.evaluate((id) => { const r = document.querySelector(`.wb-object[data-id="${id}"]`).getBoundingClientRect(); const h = document.querySelector('.wb-handle-frame .wb-resize-handle[data-handle="se"]').getBoundingClientRect(); return { w: r.width, hx: h.left + h.width / 2, right: r.right }; }, ids.a);
  console.log(JSON.stringify({ before, after }));
  check(after.w > before.w + 20, "dragging the lifted se grip widens the item");
  check(Math.abs(after.hx - after.right) < 2, "the grip stays on the item's corner");
  await page.evaluate(() => selectWbItem("object", -1)).catch(() => {});
  const back = await page.evaluate((id) => document.querySelectorAll(".wb-handle-frame").length, ids.a);
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
