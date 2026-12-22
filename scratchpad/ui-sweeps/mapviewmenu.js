// **The map's View menu, measured** (MINDMAP_PLAN.md, the professional
// refinement row in agent-remaining/OPEN.md: "the map's View menu is 714px
// tall"). This opens View on a map and on a board and asserts the height fits
// the window with room to spare, no row that is only a second copy of a
// control already on screen, and the groups as 20e497b148 drew them (design
// pass 2026-12-22, DESIGN.md "A menu behind a button"): View alone of the
// board menus is columns side by side, so each group carries its own name,
// the columns start on one line, and a group under another is parted from it
// by a hairline. The names cost no height there, which is why the recipe's
// "not printed" rule (for a one-column list) does not reach it.
//
//   BASE=http://127.0.0.1:8795 SCRATCH=/tmp/mm-agentM \
//   PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/mapviewmenu.js
const { boot, OUT } = require("./lib.js");

const results = [];
function check(label, ok, detail) {
  results.push({ label, ok: Boolean(ok) });
  console.log(`${ok ? "PASS" : "FAIL"}  ${label}${detail ? "  " + detail : ""}`);
}
//: Half the 900px window: a menu taller than that covers most of the canvas
//: it is a view of, which is the complaint.
const CEILING = 450;

(async () => {
  //: W=390 checks the phone: one column, inside the window (it may scroll).
  const W = Number(process.env.W || 1440);
  const { browser, page } = await boot(W === 1440 ? {} : { viewport: { width: W, height: 844 } });
  await page.evaluate(() => switchTab("library"));
  await page.waitForTimeout(700);
  await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]')?.click());
  await page.waitForFunction(() => typeof window.initWhiteboard === "function" && typeof window.wbFormatSyncSoon === "function", null, { timeout: 30000 });
  await page.evaluate(async () => {
    const v = document.getElementById("library-view-whiteboard");
    for (const s of document.querySelectorAll('[id^="library-view-"]')) s.classList.toggle("hidden", s !== v);
    await initWhiteboard();
  });
  await page.waitForTimeout(400);

  const measure = async () => {
    await page.click('[aria-controls="wb-view-menu"]');
    await page.waitForTimeout(400);
    const m = await page.evaluate(() => {
      const menu = document.getElementById("wb-view-menu");
      const b = menu.getBoundingClientRect();
      const shown = (el) => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
      const headings = [...menu.querySelectorAll(".wb-panel-group-label")].filter(shown).length;
      const rows = [...menu.querySelectorAll(".wb-menu-item, .wb-menu-row")].filter(shown);
      const sections = [...menu.querySelectorAll(".wb-menu-section")].filter(shown);
      // A group at the head of a visual column starts it, so it carries no rule;
      // one with another group above it in the same column does (the groups are
      // placed on a grid, so the DOM order no longer says which column).
      const ruled = sections.filter((s) => sections.some((o) => o !== s && Math.abs(o.getBoundingClientRect().left - s.getBoundingClientRect().left) < 4 && o.getBoundingClientRect().top < s.getBoundingClientRect().top));
      // In one column (below 820) the line over a column's first group is the column's.
      const lined = (el) => el && parseFloat(getComputedStyle(el).borderTopWidth) > 0;
      const hairlines = ruled.filter((s) => lined(s) || (sections.find((o) => o.parentElement === s.parentElement) === s && lined(s.closest(".wb-menu-col")))).length;
      const expected = ruled.length;
      const named = sections.filter((s) => [...s.querySelectorAll(":scope > .wb-panel-group-label")].filter(shown).length === 1).length;
      // The top of each column's first name: one value when the columns line up.
      const cols = [...menu.querySelectorAll(".wb-menu-col")].filter(shown);
      const colTops = cols.map((c) => Math.round([...c.querySelectorAll(".wb-panel-group-label")].filter(shown)[0]?.getBoundingClientRect().top ?? -1));
      return {
        inView: b.left >= 0 && b.top >= 0 && b.right <= innerWidth && b.bottom <= innerHeight,
        height: Math.round(b.height), scroll: menu.scrollHeight > menu.clientHeight + 1,
        headings, named, colTops, rows: rows.length, sections: sections.length, hairlines, expected,
        texts: rows.map((r) => r.textContent.trim().replace(/\s+/g, " ")),
        // Each column's height and its rows' heights, to rebalance by.
        cols: [],
        rowH: rows.map((r) => Math.round(r.getBoundingClientRect().height)),
        pad: getComputedStyle(menu).padding,
      };
    });
    if (process.env.SHOT) {
      const clip = await page.evaluate(() => {
        const r = document.getElementById("wb-view-menu").getBoundingClientRect();
        return { x: r.left - 8, y: r.top - 8, width: r.width + 16, height: r.height + 16 };
      });
      await page.screenshot({ path: `${OUT}/viewmenu-${Date.now()}.png`, clip });
    }
    await page.keyboard.press("Escape");
    await page.waitForTimeout(300);
    return m;
  };

  await page.evaluate(async () => {
    const content = ["# View", "- Trunk", "  - A", "  - B"];
    const board = await apiJson("/whiteboard/boards/import", {
      method: "POST", body: JSON.stringify({ format: "markdown", content: content.join("\n"), name: "View" }),
    });
    await openWhiteboardBoard(board.id);
    await new Promise((r) => setTimeout(r, 1200));
  });
  // The gesture strip: never over a map (the ring and the ? say the same).
  const strip = () => page.evaluate(() => {
    const s = document.getElementById("wb-gestures");
    const b = s.getBoundingClientRect();
    return { shown: !s.classList.contains("hidden") && b.width > 0, box: [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)] };
  });
  await page.evaluate(() => { try { localStorage.removeItem("wbGesturesDismissed"); } catch {} wbGesturesDismissed = false; clearWbSelection(); });
  await page.waitForTimeout(300);
  const onMap = await strip();
  await page.evaluate(() => selectWbItem("object", wbMapIndex().roots[0].id));
  await page.waitForTimeout(500);
  const onMapSelected = await strip();
  const caption = await page.evaluate(() => document.querySelector(".wb-map-radial-caption")?.dataset.rest || "");
  check("no gesture strip over a map, selected topic or not", !onMap.shown && !onMapSelected.shown, JSON.stringify([onMap, onMapSelected]));
  check("the selected topic's ring names the keys instead", /Tab/.test(caption) && /Enter/.test(caption), caption);
  await page.evaluate(() => clearWbSelection());

  const map = await measure();
  console.log("    " + JSON.stringify(map));
  if (W >= 600) check(`the map's View menu is under ${CEILING}px`, map.height > 0 && map.height <= CEILING && !map.scroll, `${map.height}px, ${map.rows} rows`);
  else check("the map's View menu is inside the window", map.height > 0 && map.inView, `${map.height}px, ${map.rows} rows`);
  const grouped = (m) => m.named === m.sections && m.headings === m.sections && m.hairlines === m.expected
    && (W < 820 || (m.colTops.length === 3 && Math.max(...m.colTops) - Math.min(...m.colTops) <= 1));
  const groups = (m) => `${m.named} of ${m.sections} groups named, ${m.hairlines} of ${m.expected} hairlines, column tops ${m.colTops.join(" ")}`;
  check("its groups are named, ruled and in aligned columns", grouped(map), groups(map));
  check("no zoom row that the zoom bar already shows", !map.texts.some((t) => /^Zoom in|^Zoom out/.test(t)), map.texts.filter((t) => /Zoom/.test(t)).join(" | "));

  await page.evaluate(async () => {
    const board = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `view ${Date.now()}`, type: "board" }) });
    await openWhiteboardBoard(board.id);
    await new Promise((r) => setTimeout(r, 900));
  });
  // On a board: only while a single note card is selected, and not over it.
  const cardId = await page.evaluate(async () => {
    const e = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "Hint card", category: "General" }) });
    const n = await apiJson("/whiteboard/nodes", { method: "POST", body: JSON.stringify({ entry_id: e.id, board_id: window.currentBoardId, x: 200, y: 200, z: 1 }) });
    await fetchWhiteboardState();
    renderWhiteboardNow();
    clearWbSelection();
    return n.id;
  });
  await page.waitForTimeout(400);
  const idle = await strip();
  await page.evaluate((id) => selectWbItem("node", id), cardId);
  await page.waitForTimeout(500);
  const withCard = await strip();
  const cardBox = await page.evaluate((id) => {
    const b = document.querySelector(`.node-card[data-id="${id}"]`).getBoundingClientRect();
    return [b.left, b.top, b.right, b.bottom];
  }, cardId);
  const [sx, sy, sw, sh] = withCard.box;
  const overlaps = sx < cardBox[2] && sx + sw > cardBox[0] && sy < cardBox[3] && sy + sh > cardBox[1];
  check("on a board the strip waits for a selected card", !idle.shown && withCard.shown, JSON.stringify([idle, withCard]));
  check("and does not cover the card it is about", !overlaps, `strip ${withCard.box}, card ${cardBox.map(Math.round)}`);
  await page.evaluate(() => clearWbSelection());

  const board = await measure();
  console.log("    " + JSON.stringify(board));
  if (W >= 600) check(`a board's View menu is under ${CEILING}px too`, board.height > 0 && board.height <= CEILING && !board.scroll, `${board.height}px, ${board.rows} rows`);
  else check("a board's View menu is inside the window too", board.height > 0 && board.inView, `${board.height}px, ${board.rows} rows`);
  check("a board's groups are named, ruled and in aligned columns too", grouped(board), groups(board));

  const failed = results.filter((r) => !r.ok).length;
  console.log(`\n${results.length - failed}/${results.length} passed`);
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
