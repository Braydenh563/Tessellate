// A document's Read view is a place to act (L-documents-3256): a box ticks its own line and Undo takes it back, a section
// folds, a double-click edits exactly there, a code block runs, the reading place is offered back, the back-to-top arrow
// comes in a document under two screens, and an archived document says it is read-only.
const { test, expect } = require("@playwright/test");
const { newDesign, noteRow, watchErrors, openApp, api } = require("../helpers");

const WORDS = "Words that fill the line and keep going for a while. ".repeat(5);
const PARTS = Array.from({ length: 12 }, (_, k) => [`## Part ${k + 1}`, "", WORDS, "", WORDS, "", WORDS, ""]).flat();
const TEXT = [
  "# Acts", "", "%%a remark on its own line%%", "",
  "- [ ] milk", "- [ ] milk", "  - [ ] nested", "", "> - [ ] quoted", "",
  "| Task | Done |", "| --- | --- |", "| one | [ ] |", "",
  "## Words", "", "word one word two word **three**", "",
  "```js", "console.log(6 * 7)", "```", "",
  ...PARTS,
].join("\n");

const source = (page) => page.evaluate(() => docSurface().text);
const line = async (page, n) => (await source(page)).split("\n")[n];

async function openRead(page, text) {
  await openApp(page);
  const made = await api(page, "/documents", { method: "POST", body: JSON.stringify({ title: `Read ${Date.now()}`, content: text }) });
  await openApp(page, `/#/docs/${made.id}`);
  await expect(page.locator("#tab-documents .cm-content")).toBeVisible();
  await page.evaluate(() => setDocView("rendered"));
  await expect(page.locator("#doc-preview")).toBeVisible();
  return made.id;
}

test("Read: each box ticks its own line, by mouse and Space, and Undo takes it back", async ({ page }) => {
  const errors = watchErrors(page);
  const id = await openRead(page, TEXT);
  const boxes = page.locator("#doc-preview input[type=checkbox]");
  await expect(boxes).toHaveCount(5);
  for (const [n, at] of [[1, 5], [2, 6], [3, 8], [4, 12]]) {
    const before = (await source(page)).split("\n");
    await boxes.nth(n).click();
    const after = (await source(page)).split("\n");
    expect(after.flatMap((each, i) => (each === before[i] ? [] : [i]))).toEqual([at]);
    expect(after[at]).toBe(before[at].replace("[ ]", "[x]"));
  }
  await boxes.nth(0).focus();
  await page.keyboard.press("Space");
  expect(await line(page, 4)).toBe("- [x] milk");
  await expect(boxes.nth(0)).toBeFocused();
  await page.keyboard.press("Control+z");
  await expect.poll(() => line(page, 4)).toBe("- [ ] milk");
  expect(await line(page, 5)).toBe("- [x] milk");
  await expect.poll(async () => (await api(page, `/documents/${id}`)).content.split("\n")[5], { timeout: 15_000 }).toBe("- [x] milk");
  expect(errors).toEqual([]);
});

test("Read: a section folds, a double-click edits there, a code block runs", async ({ page }) => {
  await openRead(page, TEXT);
  const fold = page.getByRole("button", { name: "Section: Part 1", exact: true });
  await expect(fold).toHaveAttribute("aria-expanded", "true");
  const under = page.locator("#doc-preview > p", { hasText: "Words that fill" });
  await fold.focus();
  await page.keyboard.press("Enter");
  await expect(fold).toHaveAttribute("aria-expanded", "false");
  await expect(under.first()).toBeHidden();
  await expect(under.nth(3)).toBeVisible();

  const block = page.locator("#doc-preview .code-block", { hasText: "console.log" });
  await block.getByRole("button", { name: "Run" }).click();
  await expect(block.locator(".read-run-row")).toHaveText(["42"]);

  const at = await page.evaluate(() => {
    const said = [...document.querySelectorAll("#doc-preview p")].find((p) => p.textContent.startsWith("word one")).firstChild;
    const range = document.createRange();
    range.setStart(said, 18);
    range.setEnd(said, 22);
    const box = range.getBoundingClientRect();
    return [box.x + box.width / 2, box.y + box.height / 2];
  });
  await page.mouse.dblclick(...at);
  await expect.poll(() => page.evaluate(() => docView)).toBe("live");
  await expect.poll(() => page.evaluate(() => docSurface().text.slice(docSurface().selectionStart).split("\n")[0])).toBe("word **three**");
});

test("Read: where you left off is offered once, and never moves the page by itself", async ({ page }) => {
  const id = await openRead(page, TEXT);
  const top = () => page.evaluate(() => document.querySelector("#doc-preview").scrollTop);
  await page.evaluate(() => renderDocCrumbs.read.go(docSurface().text.split("\n").indexOf("## Part 6")));
  await expect.poll(() => page.evaluate((key) => JSON.parse(localStorage.getItem("doc-positions") || "{}")[key]?.read, id)).toBeGreaterThan(20);
  const other = await api(page, "/documents", { method: "POST", body: JSON.stringify({ title: `Other ${Date.now()}`, content: PARTS.join("\n") }) });
  const open = (which) => page.evaluate((key) => openDocument(key), which);
  await open(other.id);
  await expect.poll(top, "another document opens at its own top").toBe(0);
  await open(id);
  const offer = page.locator(".read-place");
  await expect(offer.getByRole("button", { name: "Continue at Part 6" })).toBeVisible();
  expect(await top()).toBe(0);
  await offer.getByRole("button", { name: "Continue at Part 6" }).click();
  await expect.poll(top).toBeGreaterThan(900);
  await expect(offer).toHaveCount(0);
  await expect(page.locator("#scroll-top")).toHaveClass(/visible/);
});

test("Read: a page scrolled before its acts file has loaded keeps its place too", async ({ page }) => {
  let release;
  const held = new Promise((done) => (release = done));
  await page.route("**/js/read-acts.js*", async (route) => { await held; await route.continue(); });
  const id = await openRead(page, TEXT);
  // The pane is visible before its text is drawn in it: asked again until the page has moved.
  await expect.poll(() => page.evaluate(() => {
    const preview = document.getElementById("doc-preview");
    if (preview.scrollTop <= preview.clientHeight) renderDocCrumbs.read.go(docSurface().text.split("\n").indexOf("## Part 6"));
    return preview.scrollTop > preview.clientHeight;
  })).toBe(true);
  await page.waitForTimeout(700); // the scroll event is over before the file arrives
  release();
  await expect.poll(() => page.evaluate((key) => JSON.parse(localStorage.getItem("doc-positions") || "{}")[key]?.read || 0, id)).toBeGreaterThan(20);
});

test("Read: back to top comes in a document under two screens, in full screen too", async ({ page }) => {
  await openRead(page, Array.from({ length: 55 }, (_, k) => `- [ ] item ${k}`).join("\n"));
  const pages = await page.evaluate(() => {
    const pane = document.querySelector("#doc-preview");
    pane.scrollTop = 1e6;
    return pane.scrollTop / pane.clientHeight;
  });
  expect(pages).toBeGreaterThan(0.5);
  expect(pages).toBeLessThan(2);
  const arrow = page.locator("#scroll-top");
  await expect(arrow).toHaveClass(/visible/);
  await page.evaluate(() => document.querySelector("#doc-focus-toggle").click());
  await expect(page.locator("html")).toHaveAttribute("data-fullscreen", /documents/);
  await page.evaluate(() => (document.querySelector("#doc-preview").scrollTop = 1e6));
  await arrow.click();
  await expect.poll(() => page.evaluate(() => document.querySelector("#doc-preview").scrollTop)).toBe(0);
});

test("Read: an archived document is read-only, says so, and has the way back", async ({ page }) => {
  const id = await openRead(page, "- [ ] one\n- [ ] two");
  await api(page, `/documents/${id}/archive`, { method: "PUT" });
  await openApp(page, `/#/docs/${id}`);
  await page.evaluate((key) => openDocument(key), id);
  const said = page.locator("#doc-shelved-note");
  await expect(said).toContainText("This document is archived, so it is read-only.");
  await expect(page.locator("#doc-title")).toBeDisabled();
  await page.evaluate(() => setDocView("rendered"));
  await expect(page.locator("#doc-preview input").first()).toBeDisabled();
  // A press on a Live box and a menu's change write by dispatch, which a read-only editor lets through.
  await page.evaluate(() => setDocView("live"));
  await page.locator("#doc-panes .cm-md-task").first().click();
  await page.evaluate(() => docSurface().replaceRange(6, 9, "changed"));
  expect(await page.evaluate(() => docSurface().text)).toBe("- [ ] one\n- [ ] two");
  await page.evaluate(() => setDocView("rendered"));
  await said.getByRole("button", { name: "Unarchive" }).click();
  await expect(said).toHaveCount(0);
  await expect(page.locator("#doc-preview input").first()).toBeEnabled();
});

test("Notes: a card drawn whole ticks its own line, and Undo takes it back", async ({ page }) => {
  await openApp(page, "/#/notes");
  const content = "Card ticks\n\n- [ ] same\n- [ ] same\n\n> [!note] Call\n> - [ ] inside\n\n| a | b |\n| - | - |\n| x | [ ] |";
  const { id } = await api(page, "/entries", { method: "POST", body: JSON.stringify({ content }) });
  const lines = async () => (await api(page, `/entries/${id}`)).content.split("\n");
  await page.evaluate(async () => (switchTab("notes"), showNotesSection("browse"), await loadEntries()));
  const card = await noteRow(page, id);
  // The new design's page beside the list is always whole; a card in the list is opened to be.
  if (!(await newDesign(page))) await card.locator(".entry-more").click();
  const boxes = card.locator(".entry-content input");
  await expect(boxes).toHaveCount(4);
  for (const [n, line, done, words] of [[1, 3, "- [x] same", "same"], [2, 6, "> - [x] inside", "inside"], [3, 10, "| x | [x] |", "x"]]) {
    await expect(boxes.nth(n)).toBeEnabled();
    await boxes.nth(n).press("Space");
    await expect.poll(async () => (await lines())[line]).toBe(done);
    await expect(boxes.nth(n)).toBeFocused();
    await expect.poll(() => page.evaluate(() => undoStack.at(-1)?.label)).toBe(`Ticked “${words}”`);
    await page.evaluate(() => performUndoNow());
    await expect.poll(async () => (await lines()).join("\n")).toBe(content);
  }
});

//: L-general-6362: the press after an Undo landed on a box the redraw had not wired yet.
test("Notes: a redrawn card's ticks are ready and keep the keyboard at once", async ({ page }) => {
  await openApp(page, "/#/notes");
  const { id } = await api(page, "/entries", { method: "POST", body: JSON.stringify({ content: "Redraw ticks\n\n- [ ] one\n- [ ] two" }) });
  await page.evaluate(async () => (switchTab("notes"), showNotesSection("browse"), await loadEntries()));
  const boxes = (await noteRow(page, id)).locator(".entry-content input");
  await expect(boxes.nth(1)).toBeEnabled();
  await boxes.nth(1).focus();
  // Read in the redraw's own turn: no wait can stand between it and the next press.
  const now = await page.evaluate(() => (renderEntries(), { disabled: document.activeElement.disabled, line: document.activeElement.className }));
  expect(now.disabled).toBe(false);
  expect(now.line).toContain("task-3-0");
});
