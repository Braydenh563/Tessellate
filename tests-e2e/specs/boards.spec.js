// Boards and mind maps from the Library's Create: made through the template
// gallery, edited the way a person edits them (paste onto a board; Tab for a
// branch on a map), and still there, drawn, after a reload.
const { test, expect } = require("@playwright/test");
const { watchErrors, openApp, openTab, api, reloadApp } = require("../helpers");

async function createFromLibrary(page, row) {
  const known = new Set((await api(page, "/whiteboard/boards")).map((b) => b.id));
  await openTab(page, "library");
  await page.click("#library-new-doc");
  await page.locator(".rich-picker-row", { hasText: row }).first().click();
  // The row waits for the board code (`ensureModule("boards")`, about 150 files) before it makes the
  // board; on a cold CI runner that fetch alone outlasted the poll below (PR 333 trace: 40 files still
  // in flight 10s after the click, no POST). So the poll starts once the app's own load has settled.
  expect(await page.evaluate(() => ensureModule("boards"))).toBe(true);
  // New makes the board at once, named "Untitled board N" or "Untitled map N",
  // and asks for the name in place (Brief 77 row 2, MINDMAP_PLAN 15 row 1);
  // the template gallery is one row away in the New menu, not in the way.
  let board;
  await expect
    .poll(async () => {
      board = (await api(page, "/whiteboard/boards")).find((b) => !known.has(b.id));
      return !!board;
    })
    .toBe(true);
  expect(board.title || board.name).toMatch(/^Untitled (board|map) \d+$/);
  // And it is the board on screen: the header's board picker holds it.
  const name = board.title || board.name;
  await expect(page.locator(`select:has(option[data-title="${name}"])`)).toHaveValue(String(board.id));
  return board;
}

async function boardTexts(page, id) {
  const state = await api(page, `/whiteboard/?board_id=${id}`);
  return (state.objects || []).map((o) => (o.data && o.data.content) || o.text || "");
}

test("New board: pasted text becomes a text box that is there after a reload", async ({ page }) => {
  const errors = watchErrors(page);
  await openApp(page);
  const board = await createFromLibrary(page, "New board");
  const line = "Call the plumber about the boiler";
  await page.evaluate((t) => navigator.clipboard.writeText(t), line);
  // A click on the canvas, clear of the empty board's hint card.
  const view = await page.locator("#library-view-whiteboard").boundingBox();
  await page.mouse.click(view.x + 200, view.y + 200);
  await page.keyboard.press("Control+v");
  await expect.poll(() => boardTexts(page, board.id)).toContain(line);

  await openApp(page, `/#/library/board/${board.id}`);
  await expect(page.locator("#wb-canvas-view")).toContainText(line);
  expect(errors).toEqual([]);
});

test("New mind map: Tab adds a branch, typed and kept across a reload", async ({ page }) => {
  await openApp(page);
  const map = await createFromLibrary(page, "New mind map");
  // A new map opens with its central topic selected (and in edit); Tab makes
  // a child and edits it. The topic is selected a moment after the board
  // picker shows the map, so the spec waits for what a person sees before
  // pressing Tab: a Tab sent first moved focus off the map and added nothing.
  await expect(page.locator("#wb-canvas-view .wb-selected")).toHaveCount(1);
  await page.keyboard.press("Tab");
  // Every topic's text carries contenteditable; only the one in edit is not "false".
  await expect(page.locator('.wb-map-text[contenteditable]:not([contenteditable="false"])')).toBeFocused();
  await page.keyboard.type("First branch");
  // Plain Enter is a new line in a topic's name (the owner, 2026-10-10);
  // Escape keeps the name and leaves the editor, which is what saves it.
  await page.keyboard.press("Escape");
  await expect
    .poll(async () => {
      const tree = await api(page, `/whiteboard/boards/${map.id}/tree`);
      return tree.roots[0].children.map((c) => c.text);
    })
    .toEqual(["First branch"]);

  await openApp(page, `/#/library/board/${map.id}`);
  await expect(page.locator("#wb-canvas-view")).toContainText("First branch");
});

// The owner, 2026-12-25: "the first load of the boards library tab is a bit funky". The chips, New's arrow and the
// count in the title each arrived with the answer and moved what was there, and every card drew one frame at the
// wrong height. The answer is held here, so what stands before it and after it can be compared.
test.describe("with no service worker", () => {
  test.use({ serviceWorkers: "block" });
  test("the Boards tab holds still while its first answer comes", async ({ page }) => {
    await openApp(page);
    await api(page, "/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Held still" }) });
    await reloadApp(page);
    let release;
    const held = new Promise((done) => (release = done));
    // A shelf of a hundred and more: the count in the title is as long as it usually gets.
    let asked = 0;
    await page.route(/\/whiteboard\/boards(\?|$)/, async (route) => {
      //: The cards' pictures ask again on their own: that answer comes a while after the cards do.
      const late = asked++ > 0;
      await held;
      if (late) await new Promise((done) => setTimeout(done, 250));
      const answer = await route.fetch();
      const body = await answer.json();
      const rows = Array.isArray(body) ? body : body.boards || body.items;
      const first = rows[0];
      while (rows.length < 120) rows.push({ ...first, id: 900000 + rows.length });
      if (typeof body.total === "number") body.total = rows.length;
      await route.fulfill({ response: answer, json: body });
    });
    await openTab(page, "library");
    await page.click("#library-subtab-boards");
    await page.waitForSelector("#library-boards-grid > .skeleton");
    await page.waitForSelector("#wb-boards-new-slot > *");
    const places = () => page.evaluate(() => Object.fromEntries(
      ["#library-boards-search", "#library-boards-sort", "#wb-boards-new", "#library-boards-grid"].map((id) => {
        const box = document.querySelector(id).getBoundingClientRect();
        return [id, [Math.round(box.x), Math.round(box.y)]];
      })));
    const before = await places();
    // Every height the first card is painted at, from the frame it appears in.
    await page.evaluate(() => {
      window.cardHeights = [];
      const look = () => {
        const card = document.querySelector("#library-boards-grid > .library-card");
        if (card) window.cardHeights.push(Math.round(card.getBoundingClientRect().height));
        if (window.cardHeights.length < 30) requestAnimationFrame(look);
      };
      look();
    });
    release();
    await page.waitForFunction(() => window.cardHeights.length >= 30);
    expect(await places()).toEqual(before);
    const heights = await page.evaluate(() => window.cardHeights);
    expect(Math.max(...heights) - Math.min(...heights)).toBeLessThanOrEqual(1);
  });
});
