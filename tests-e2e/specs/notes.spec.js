// A note after it is written: edit it in its form and save, bin it and
// restore it from the Library, and an edit left unsaved kept across a
// reload. (Private notes and the lock are in first-run.spec.js.) Each test
// writes its own note through the real composer.
const { test, expect } = require("@playwright/test");
const { holdFirstNotes, watchErrors, openApp, openTab, api, captureNote, noteExists, noteRow, editNote, menuItem, reloadApp, clickSettled } = require("../helpers");

test("the edit form saves a new title, body and tag, and they survive a reload", async ({ page }) => {
  const errors = watchErrors(page);
  await openApp(page);
  const id = await captureNote(page, "Draft agenda for the offsite: roadmap in the afternoon");
  const row = await noteRow(page, id);
  await editNote(page, row);
  const title = row.locator(".note-edit-title");
  await expect(title).toBeVisible();
  await title.fill("Offsite agenda");
  const body = row.locator('.cm-content[aria-label="Note text"]');
  await body.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.insertText("\n\nDinner somewhere with a long table.");
  await row.locator(".note-edit-tag-input").fill("offsite");
  await page.keyboard.press("Enter");
  await row.locator("button", { hasText: "Save changes" }).click();
  await expect(row.locator(".note-edit-title")).toHaveCount(0);

  await reloadApp(page);
  const saved = await api(page, `/entries/${id}`);
  expect(saved.title).toBe("Offsite agenda");
  expect(saved.content).toContain("roadmap in the afternoon");
  expect(saved.content).toContain("Dinner somewhere with a long table.");
  expect(saved.tags).toContain("offsite");
  // And the card the list draws says so.
  await expect(await noteRow(page, id)).toContainText("Offsite agenda");
  expect(errors).toEqual([]);
});

test("Move to bin, then Restore from the Library's bin, brings the note back", async ({ page }) => {
  await openApp(page);
  const text = `Bin check ${Date.now()}: renew the passport before March`;
  const id = await captureNote(page, text);
  const row = await noteRow(page, id);
  await menuItem(page, row, "Move to bin");
  await expect.poll(() => noteExists(page, id)).toBe(false);
  await expect(page.locator(`#entry-list > li[data-id="${id}"]`)).toHaveCount(0);

  // The bin, the way the Guide says to reach it: Ctrl+K, "Open the bin".
  await page.keyboard.press("Control+k");
  await page.keyboard.type("Open the bin");
  await page.keyboard.press("Enter");
  await expect(page.locator("#tab-library")).toBeVisible();
  const binned = page.locator("#library-grid .library-card", { hasText: text });
  await expect(binned).toBeVisible();
  await binned.locator("button[aria-label^=\"Actions for\"]").click();
  await clickSettled(page.locator(".action-menu:not(.hidden) [role=menuitem]", { hasText: "Restore" }));
  await expect.poll(() => noteExists(page, id)).toBe(true);

  await reloadApp(page);
  await expect(await noteRow(page, id)).toContainText("renew the passport");
});

// The page answers before its notes are in; the view the reload was on waited for them, then opened over the tab
// pressed meanwhile (CI, 2026-12-25: Notes pressed, the Library back a second later).
test("a tab pressed while the app is still starting stays", async ({ page }) => {
  await openApp(page, "/#/library/bin");
  await expect(page.locator("#tab-library")).toBeVisible();
  await holdFirstNotes(page, 6000);
  await reloadApp(page);
  await openTab(page, "notes");
  await page.evaluate(() => window.routerRestore.done);
  await page.waitForTimeout(500);
  await expect(page.locator("#tab-notes")).toBeVisible();
  //: The Library may wait drawn out of sight (page-park.js), which has a box and so counts as visible: `hidden` is what
  //: says which page is up.
  await expect(page.locator("#tab-library")).toHaveClass(/(^| )hidden( |$)/);
  await expect(page.locator(".tab-page:not(.hidden)")).toHaveId("tab-notes");
  expect(await page.evaluate(() => location.hash)).toContain("#/notes");
});

test("an edit left unsaved in the form survives a reload and can be reopened", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, `Reload check ${Date.now() % 100000}: the bike lock code`);
  const row = await noteRow(page, id);
  await editNote(page, row);
  const body = row.locator('.cm-content[aria-label="Note text"]');
  await body.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.insertText(" is 2210, not 2201");
  // The browser asks before leaving; this run says Leave, the way a person
  // in a hurry does, and the edit must still be there to come back to.
  page.once("dialog", (dialog) => dialog.accept());
  await reloadApp(page);
  const offer = page.locator(".toast", { hasText: "unsaved changes" });
  await expect(offer).toBeVisible({ timeout: 15_000 });
  await offer.getByRole("button", { name: "Open them" }).click();
  const form = page.locator(`:is(#entry-list, #blend-note) li[data-id="${id}"] textarea.note-edit-box`);
  await expect(form).toHaveValue(/is 2210, not 2201/);
  await page.locator(`:is(#entry-list, #blend-note) li[data-id="${id}"]`).locator("button", { hasText: "Save changes" }).click();
  await expect.poll(async () => (await api(page, `/entries/${id}`)).content).toContain("is 2210, not 2201");
});

// Found by this suite flaking on CI settings: the tag list is fetched on the
// field's first focus, and when that answer came after the tag was typed and
// Enter pressed, the list opened then, every tag in it, over Save changes; a
// press meant for Save took a tag nobody chose. The answer is held back here
// so the order is certain, not a matter of load.
// Twice: once with the tags slow to come, once with the list's own file
// (tag-suggest.js, loaded on the first focus) slow to come.
// The page's service worker answers its own scripts from the shell cache, and
// `page.route` never sees a request a service worker answered: the list's file
// was not held at all, the tags were fetched before the spec's wait began, and
// the spec waited for a response that had already come. Blocked here, the
// holds are real again.
test.describe("held answers", () => {
  test.use({ serviceWorkers: "block" });
for (const [slow, url] of [["the tags arrive", /\/tags(\?|$)/], ["the list's code arrives", /tag-suggest\.js/]]) test(`a tag typed and entered before ${slow} does not open the list over Save`, async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, `Tag race ${Date.now()}: call the plumber about the boiler`);
  const row = await noteRow(page, id);
  await editNote(page, row);
  let release;
  const held = new Promise((resolve) => (release = resolve));
  await page.route(url, async (route) => {
    await held;
    await route.continue();
  });
  const input = row.locator(".note-edit-tag-input");
  await input.click();
  await page.keyboard.insertText("plumbing");
  await page.keyboard.press("Enter");
  await expect(row.locator(".note-edit-tags")).toContainText("plumbing");
  // Listening before the release, so a quick answer is not missed.
  const answered = page.waitForResponse(/\/tags(\?|$)/);
  release();
  await answered;
  // The list's own work after the answer is one render; give it that frame.
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await expect(page.locator(".tag-suggest:not(.hidden)")).toHaveCount(0);
  await row.locator("button", { hasText: "Save changes" }).click();
  await expect.poll(async () => (await api(page, `/entries/${id}`)).tags).toEqual(["plumbing"]);
});
});

// The third late arrival (BACKLOG 1682): not an answer but the keyboard. A
// change poll redraws the list, the form's row is carried through it and the
// tags field loses the keyboard with the move. Two things followed under load:
// keys typed before the next frame went to the page, not the field, and the
// focus the app then gave back took the "a tag was just entered" flag away and
// opened the list over Save. The redraw is the app's own (`renderEntries` with
// the `loadEntries` hold and restore), not a hand-made blur.
test("a redraw of the list leaves the tags field focused at once and its list shut", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, `Tag restore ${Date.now()}: ring the plumber about the boiler`);
  const row = await noteRow(page, id);
  await editNote(page, row);
  const input = row.locator(".note-edit-tag-input");
  await input.click();
  await expect(page.locator(".tag-suggest:not(.hidden)")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await page.keyboard.insertText("zzqqnomatch");
  await page.keyboard.press("Enter");
  await expect(row.locator(".note-edit-tags")).toContainText("zzqqnomatch");
  await expect(page.locator(".tag-suggest:not(.hidden)")).toHaveCount(0);
  const heldAfterRedraw = await page.evaluate(async () => {
    const held = heldNoteControl();
    await renderEntries();
    restoreNoteControl(held);
    // No frame waited: a key typed now must land in the field.
    return document.activeElement?.classList.contains("note-edit-tag-input") ?? false;
  });
  expect(heldAfterRedraw).toBe(true);
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await expect(page.locator(".tag-suggest:not(.hidden)")).toHaveCount(0);
  // A person's press in the same field still opens it.
  await page.locator(".note-edit-tag-input").click();
  await expect(page.locator(".tag-suggest:not(.hidden)")).toHaveCount(1);
});

// The draw carries the row's control itself (L-general-746): a page of a full
// read painted while a tag was half typed, and the read had looked for the
// focus before Edit was pressed, so the rebuilt field was empty and unfocused
// and Enter went to the page (1 of 16 runs of the held-answers specs).
test("a redraw while a tag is half typed keeps the field, its words and the keyboard", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, `Tag half ${Date.now()}: book the boiler service`);
  const row = await noteRow(page, id);
  await editNote(page, row);
  await row.locator(".note-edit-tag-input").click();
  await page.keyboard.insertText("plum");
  const kept = await page.evaluate(async () => {
    await renderEntries();
    const el = document.activeElement;
    return [el?.classList.contains("note-edit-tag-input") ?? false, el?.value];
  });
  expect(kept).toEqual([true, "plum"]);
  await page.keyboard.insertText("bing");
  await page.keyboard.press("Enter");
  await expect(row.locator(".note-edit-tags")).toContainText("plumbing");
});

// And the guard above keeps the list itself: a press in an empty tags field,
// with the tags slow to come, still opens it once they do.
test("a press in an empty tags field shows the tags already used", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, `Tag list ${Date.now()}: the sourdough starter needs feeding`);
  const row = await noteRow(page, id);
  await editNote(page, row);
  let release;
  const held = new Promise((resolve) => (release = resolve));
  await page.route(/\/tags(\?|$)/, async (route) => {
    await held;
    await route.continue();
  });
  await row.locator(".note-edit-tag-input").click();
  release();
  await expect(page.locator(".tag-suggest:not(.hidden) [role=option]").first()).toBeVisible();
});

// A subject with no colour of its own (Uncategorised, where every first note stands) is a quiet ground,
// not a slab: measured in the paint, because its faint hue is lost in oklch and came back as pink.
for (const mode of ["light", "dark"]) {
  test(`a colourless subject is quiet and has no pink in it, ${mode}`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("design", "blend"));
    await openApp(page);
    const seen = await page.evaluate((mode) => {
      document.documentElement.dataset.mode = mode;
      const pen = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d", { willReadFrequently: true });
      const box = document.body.appendChild(document.createElement("div"));
      const paint = (subject, colour) => {
        box.className = "has-subject";
        box.style.cssText = `--subject: ${subject}; background: ${colour}`;
        pen.fillStyle = getComputedStyle(box).backgroundColor;
        pen.fillRect(0, 0, 1, 1);
        return [...pen.getImageData(0, 0, 1, 1).data].slice(0, 3);
      };
      const grey = categoryDotColour("Uncategorised");
      return { rail: paint(grey, "var(--rail-ground)"), field: paint(grey, "var(--field)"), mark: paint(grey, "var(--mark)"), blue: paint("#2b6cb0", "var(--field)") };
    }, mode);
    const mean = (rgb) => rgb.reduce((a, b) => a + b) / 3;
    const step = Math.abs(mean(seen.field) - mean(seen.rail));
    expect(step, JSON.stringify(seen)).toBeGreaterThan(8);
    expect(step, JSON.stringify(seen)).toBeLessThan(36);
    for (const rgb of [seen.field, seen.mark]) expect(rgb[0] - rgb[2], JSON.stringify(seen)).toBeLessThanOrEqual(1);
    // A subject with a colour keeps it.
    expect(seen.blue[2] - seen.blue[0], JSON.stringify(seen)).toBeGreaterThan(20);
  });
}
