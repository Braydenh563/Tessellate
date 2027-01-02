// The editors' keyboard, as a student meets it in the first lecture (dogfood
// round 1, dog1-1025.md items 1 to 4 and 8): redo, bold with nothing selected,
// list typing and fences in the note box. Each test types the way a person
// does and reads the text back, because the faults lived between the keymap
// and the surface adapter, where a unit test cannot see them.
const { test, expect } = require("@playwright/test");
const { docTitle, newDesign, openNoteSearch, openPart, watchErrors, openApp, openTab, api, clickNoteBox } = require("../helpers");

async function openNewDoc(page, content = "Start.") {
  await openApp(page);
  const doc = await api(page, "/documents", { method: "POST", body: JSON.stringify({ title: `Keys ${Date.now() % 100000}`, content }) });
  await openApp(page, `/#/docs/${doc.id}`);
  const cm = page.locator('#tab-documents .cm-content[aria-label="Document text"]');
  await expect(cm).toBeVisible();
  await cm.click();
  await page.keyboard.press("Control+End");
  return cm;
}

const docText = (page) => page.evaluate(() => docText());

test("Ctrl+Shift+Z redoes in a document, as Ctrl+Y does", async ({ page }) => {
  const errors = watchErrors(page);
  await openNewDoc(page);
  await page.keyboard.insertText(" one");
  await page.waitForTimeout(600);
  // One insert, so one history step; the pause keeps it apart from " one".
  await page.keyboard.insertText("\ntwo");
  await page.waitForTimeout(600);
  expect(await docText(page)).toBe("Start. one\ntwo");
  await page.keyboard.press("Control+z");
  expect(await docText(page)).toBe("Start. one");
  await page.keyboard.press("Control+Shift+z");
  expect(await docText(page), "Ctrl+Shift+Z undid again instead of redoing").toBe("Start. one\ntwo");
  await page.keyboard.press("Control+z");
  await page.keyboard.press("Control+y");
  expect(await docText(page)).toBe("Start. one\ntwo");
  // The toolbar's Redo is clickable and does the same.
  await page.keyboard.press("Control+z");
  expect(await docText(page)).toBe("Start. one");
  // The formatting toolbar starts collapsed; Ctrl+Shift+X opens it.
  await page.keyboard.press("Control+Shift+X");
  // The toolbar is one row that folds its last tools behind More (Capture item 1), so Redo may sit there.
  const redo = page.locator('#tab-documents [data-md="redo"]').first();
  if (!(await redo.isVisible())) await page.locator("#tab-documents .doc-toolbar-more:visible").first().click();
  await redo.click();
  expect(await docText(page), "the toolbar Redo did nothing").toBe("Start. one\ntwo");
  expect(errors).toEqual([]);
});

test("Ctrl+B with nothing selected leaves the placeholder selected, so typing replaces it whole", async ({ page }) => {
  const errors = watchErrors(page);
  await openNewDoc(page, "");
  await page.keyboard.press("Control+b");
  expect(await docText(page)).toBe("**bold text**");
  const sel = await page.evaluate(() => [docSurface().selectionStart, docSurface().selectionEnd]);
  expect(sel, "the selection should be the placeholder, not the opening markers").toEqual([2, 11]);
  await page.keyboard.insertText("very important");
  expect(await docText(page)).toBe("**very important**");
  expect(errors).toEqual([]);
});

async function openCaptureBox(page) {
  await openApp(page);
  await openTab(page, "notes");
  await openPart(page, "capture");
  const live = page.locator('.cm-content[aria-label="New note"]');
  // A click upgrades the textarea to the live editor, as it does for a person; focus may have upgraded it already.
  await clickNoteBox(page);
  await expect(live).toBeVisible();
  await live.click();
  return page.locator("#entry-content");
}

test("note box: Enter continues a bullet, retyping '- ' does not nest, a blank bullet ends the list", async ({ page }) => {
  const errors = watchErrors(page);
  const box = await openCaptureBox(page);
  await page.keyboard.type("- one");
  await page.keyboard.press("Enter");
  await expect(box).toHaveValue("- one\n- ");
  await page.keyboard.type("- ");
  await expect(box, "typing '- ' on the auto-bullet nested it").toHaveValue("- one\n- ");
  await page.keyboard.type("two");
  await page.keyboard.press("Enter");
  await page.keyboard.press("Enter");
  // Ending the list leaves a blank line, so the next line is not read as part
  // of the last bullet (dogfood 2026-10-25 round 2, item 6).
  await expect(box, "Enter on an empty bullet should end the list").toHaveValue("- one\n- two\n\n");
  await page.keyboard.type("done");
  await expect(box).toHaveValue("- one\n- two\n\ndone");
  expect(errors).toEqual([]);
});

test("note box: a closing fence goes back to the opening fence's indent", async ({ page }) => {
  const errors = watchErrors(page);
  const box = await openCaptureBox(page);
  //: A typed "```" now opens the language step and closes its own block (L-documents-236), so the
  //: opening fence arrives as a paste: a hand-typed closing fence is still the case this pins.
  await box.evaluate((el) => {
    el.value = "```\n";
    el.setSelectionRange(4, 4);
    el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertFromPaste" }));
  });
  await page.keyboard.press("Tab");
  await page.keyboard.type("code");
  await page.keyboard.press("Enter");
  await page.keyboard.type("```");
  await page.keyboard.press("Enter");
  await page.keyboard.type("after");
  await expect(box, "the fence and the line after it carried the code's indent").toHaveValue("```\n  code\n```\nafter");
  expect(errors).toEqual([]);
});

test("table cell: Tab moves to the next cell even while a word is offered", async ({ page }) => {
  const errors = watchErrors(page);
  const body = "algorithms are taught here\n\n| a | b |\n| --- | --- |\n|  | y |\n";
  await openNewDoc(page, body);
  await page.evaluate((at) => docSurface().setSelection(at), body.indexOf("|  | y") + 2);
  await page.keyboard.type("alg");
  await expect(page.locator("#doc-complete-list")).toBeVisible();
  await page.keyboard.press("Tab");
  const text = await docText(page);
  expect(text, "Tab took the offered word instead of leaving the cell").toBe(body.replace("|  | y", "| alg | y"));
  expect(await page.evaluate(() => { const s = docSurface(); return s.text.slice(s.selectionStart, s.selectionEnd); })).toBe("y");
  expect(errors).toEqual([]);
});

test("typing after focus slips off the editor does not run the quick-nav chord", async ({ page }) => {
  const errors = watchErrors(page);
  await openCaptureBox(page);
  await page.keyboard.type("Al");
  // Focus lost, as after a click on the page background or a closed popup.
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.type("ts");
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => settingsModalOpen()), "the letters opened Settings").toBe(false);
  expect(await page.evaluate(() => !document.getElementById("tab-notes").classList.contains("hidden"))).toBe(true);
  // A deliberate chord, once the typing has stopped, still works.
  await page.waitForTimeout(1700);
  await page.keyboard.press("t");
  await page.keyboard.press("s");
  await expect.poll(() => page.evaluate(() => settingsModalOpen())).toBe(true);
  expect(errors).toEqual([]);
});

test("at 700px wide the formatting toolbar is one row, not seven", async ({ page }) => {
  const errors = watchErrors(page);
  await page.setViewportSize({ width: 700, height: 800 });
  await openNewDoc(page, "Hello");
  await page.keyboard.press("Control+Shift+X");
  const bar = page.locator("#doc-toolbar");
  await expect(bar).toBeVisible();
  const height = (await bar.boundingBox()).height;
  expect(height, `the toolbar wrapped to ${height}px`).toBeLessThan(80);
  const editor = (await page.locator("#tab-documents .cm-scroller").first().boundingBox()).height;
  expect(editor, "the editor was squeezed by the toolbar").toBeGreaterThan(260);
  // A wide window is the same one row: the row is the default at every width now (Capture item 1),
  // where it was an expanded wrap above 900px.
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect.poll(async () => await bar.getAttribute("data-toolbar-mode")).toBe("row");
  expect((await bar.boundingBox()).height, "the wide toolbar wrapped").toBeLessThan(80);
  expect(errors).toEqual([]);
});

test("toolbar menus close after an item is chosen", async ({ page }) => {
  const errors = watchErrors(page);
  await openNewDoc(page, "Hello");
  await page.keyboard.press("Control+Shift+X");
  // Insert is a button that opens the / menu since DX6 (audit 1102); Style is the
  // strip's menu now, so its Underline is the item chosen.
  const summary = page.locator('#doc-toolbar summary[aria-label^="Style"]:visible').first();
  const menu = summary.locator("xpath=..");
  const before = await docText(page);
  // Beside the new design's column the strip is narrower and Style waits behind its fold; this puts every tool out.
  if (!(await summary.isVisible())) await page.locator('#doc-toolbar [aria-label^="Expand the toolbar"]').click();
  await summary.click();
  await expect(menu).toHaveAttribute("open", "");
  await menu.locator('button[data-md="underline"]').click();
  await expect.poll(() => docText(page)).not.toBe(before);
  await expect(menu, "the Style menu stayed open after Underline").not.toHaveAttribute("open", "");
  expect(errors).toEqual([]);
});

test("Read mode shows the title once and no live formatting toolbar", async ({ page }) => {
  const errors = watchErrors(page);
  await openNewDoc(page, "Some words here.");
  await page.keyboard.press("Control+Shift+X");
  await expect(page.locator("#doc-toolbar")).toBeVisible();
  await page.evaluate(() => setDocView("rendered"));
  await expect(page.locator("#doc-preview")).toBeVisible();
  await expect(page.locator("#doc-toolbar"), "the edit toolbar stayed live in Read").toBeHidden();
  const shown = await page.evaluate(() => [...document.querySelectorAll("#doc-preview h1")].filter((h) => h.offsetParent).length);
  expect(shown, "the title is drawn again above the text").toBe(0);
  await expect(await docTitle(page)).toBeVisible();
  await page.evaluate(() => setDocView("live"));
  await expect(page.locator("#doc-toolbar")).toBeVisible();
  expect(errors).toEqual([]);
});

test("a note card shows heading words, not heading hashes", async ({ page }) => {
  const errors = watchErrors(page);
  await openApp(page);
  const mark = `Hashfree${Date.now() % 100000}`;
  await api(page, "/entries", { method: "POST", body: JSON.stringify({ content: `# Card title ${mark}\n\n## Sub heading ${mark}\n\nSome \`code\` words.` }) });
  // The POST goes behind the client's back, and the filter reads the cached
  // list: reload it, or the note shows only when boot's load lost the race.
  await page.evaluate(() => loadEntries());
  await openTab(page, "notes");
  await openNoteSearch(page);
  await page.fill("#note-search", mark);
  // A row of the new design's list is its title alone: the note opened beside it has the text.
  const whole = (await newDesign(page)) ? "#blend-note .entry-content" : "#tab-notes .entry-content";
  if (await newDesign(page)) await page.locator("#entry-list > li", { hasText: mark }).click();
  const body = page.locator(whole, { hasText: `Sub heading ${mark}` }).first();
  await expect(body).toBeVisible();
  // Two races, both in the read and not in the card: the filter redraws the
  // list after the first match (the node `body` found is then detached), and
  // a row below the fold is `content-visibility: auto` (07-whiteboard-misc.css,
  // INBOX 400), whose box is there for toBeVisible but whose text reads ""
  // until it nears the window (measured in Chromium). So the card is found
  // again and scrolled to on every try, in one step, until its text is drawn.
  const drawn = () => page.evaluate(([m, where]) => {
    const card = [...document.querySelectorAll(where)].find((el) => el.textContent.includes(`Sub heading ${m}`));
    if (!card) return "";
    card.scrollIntoView({ block: "nearest" });
    return card.innerText;
  }, [mark, whole]);
  await expect.poll(drawn, { message: "the card's text is drawn" }).toContain(`Sub heading ${mark}`);
  const text = await drawn();
  expect(text, "the card kept the ## of its heading").not.toMatch(/^\s*#/m);
  expect(errors).toEqual([]);
});
