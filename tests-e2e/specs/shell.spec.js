// The app around the notes: the command palette (commands and places, handing a
// search to Find anything) and the guided tour it opens,
// the companion shown and hidden, a template made in Settings and used in
// Capture, a space made and a note filed in it, and a setting that is still
// set after a reload.
const { test, expect } = require("@playwright/test");
const { openPart, openFoldOf, openApp, openTab, api, captureNote, reloadApp, watchErrors } = require("../helpers");

async function palette(page, words) {
  await page.keyboard.press("Control+k");
  await expect(page.locator("#finder-input")).toBeFocused();
  await page.keyboard.type(words);
  await expect(page.locator("#finder-results .finder-row").first()).toBeVisible();
}

test("Ctrl+K, Take the guided tour walks to its second step and closes", async ({ page }) => {
  await openApp(page);
  await palette(page, "Take the guided tour");
  await page.keyboard.press("Enter");
  await expect(page.locator("#tour-next")).toBeVisible();
  const first = await page.locator("#tour-card, .tour-card").first().innerText().catch(() => "");
  await page.click("#tour-next");
  await expect(page.locator("#tour-back")).toBeEnabled();
  const second = await page.locator("#tour-card, .tour-card").first().innerText().catch(() => "");
  expect(second).not.toBe(first);
  await page.click("#tour-close");
  await expect(page.locator("#tour-next")).toBeHidden();
});

test("Ctrl+K finds the matching note by a word in it", async ({ page }) => {
  // On a fresh load: the palette's search once needed Settings opened first (audit 2026-12-22).
  const errors = watchErrors(page);
  await openApp(page);
  await captureNote(page, "A note about zephyrquartz and sourdough.");
  await palette(page, "zephyrquartz");
  await expect(page.locator("#finder-results .finder-row").first()).toContainText("zephyrquartz");
  expect(errors).toEqual([]);
});

test("the companion shows with Ctrl+Shift+Y, stays after a reload, and hides again", async ({ page }) => {
  await openApp(page);
  const buddy = page.locator("#nm-buddy");
  await expect(buddy).toHaveCount(0);
  await page.keyboard.press("Control+Shift+Y");
  await expect(buddy).toBeVisible();
  await reloadApp(page);
  await expect(buddy).toBeVisible();
  await page.keyboard.press("Control+Shift+Y");
  await expect(buddy).toHaveCount(0);
});

test("a template made in Settings fills the Capture box", async ({ page }) => {
  await openApp(page, "/#/settings/templates");
  const name = `Book notes ${Date.now() % 10000}`;
  await page.fill("#template-name", name);
  await page.fill("#template-body", "Book:\nAuthor:\nThoughts:");
  await page.click("#template-add");
  await expect(page.locator("#settings-templates")).toContainText(name);
  await page.keyboard.press("Escape");

  await openApp(page);
  await openTab(page, "notes");
  await openPart(page, "capture");
  await page.click("#entry-template");
  // Choosing is not making (INBOX 410): pick the row, then confirm.
  const picker = page.locator("#note-template-dialog");
  await picker.getByText(name, { exact: true }).click();
  await picker.getByRole("button", { name: "Use this template" }).click();
  await expect(page.locator("#entry-content")).toHaveValue(/Book:\nAuthor:\nThoughts:/);
});

test("a new space holds the note written in it, and All spaces still shows it", async ({ page }) => {
  await openApp(page);
  const name = `Garden ${Date.now() % 10000}`;
  await page.click("#space-switcher-btn");
  await page.click("#space-create-open");
  await page.fill("#space-create-name", name);
  await page.click("#space-create-submit");
  //: Making a space no longer reloads into it (so Undo survives): the toast offers "Open it".
  await page.locator(".toast", { hasText: `Made the space \u201c${name}\u201d` }).getByRole("button", { name: "Open it" }).click();
  await expect(page.locator("#space-current-name")).toHaveText(name);
  const id = await captureNote(page, "Sow the broad beans in November under fleece");
  const spaces = await api(page, "/spaces");
  const space = (spaces.spaces || spaces).find((s) => s.name === name);
  expect((await api(page, `/entries/${id}`)).workspace_id).toBe(space.id);

  await reloadApp(page);
  await expect(page.locator("#space-current-name")).toHaveText(name);
  await page.click("#space-switcher-btn");
  await page.locator("#space-menu").getByRole("menuitemradio", { name: "All spaces" }).click();
  await expect(page.locator("#space-current-name")).toHaveText("All spaces");
});

test("a setting changed in Settings is still set after a reload", async ({ page }) => {
  await openApp(page, "/#/settings/preferences");
  const name = `Robin ${Date.now() % 1000}`;
  await openFoldOf(page, "#pref-display-name");
  await page.fill("#pref-display-name", name);
  await page.keyboard.press("Tab");
  await expect.poll(async () => (await api(page, "/preferences")).display_name).toBe(name);
  await openApp(page, "/#/settings/preferences");
  await expect(page.locator("#pref-display-name")).toHaveValue(name);
});

test.describe("words typed while the Find box's files are on their way", () => {
  // Blocked, or the offline keeper answers for a file and the delay below never happens.
  test.use({ serviceWorkers: "block" });
  const slow = (page, file, ms) =>
    page.route(file, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, ms));
      await route.continue();
    });

  test("Ctrl+K types ahead while the palette's own script is still loading", async ({ page }) => {
    // The palette is fetched on its first open; a slow fetch (a cold CI runner)
    // used to lose the words typed at once and the Enter after them.
    await slow(page, /app-palette\.js/, 1500);
    await openApp(page);
    await page.keyboard.press("Control+k");
    await page.keyboard.type("Open the bin");
    await page.keyboard.press("Enter");
    //: The Library may wait drawn out of sight (page-park.js), which counts as visible: up, it has no `hidden`.
    await expect(page.locator("#tab-library")).not.toHaveClass(/\bhidden\b/);
    await expect(page.locator("#finder-overlay")).toBeHidden();
  });

  // The app fetches these files itself a moment after it starts. With search.js in and the last one still coming,
  // Ctrl+K waited for it and the first letters went nowhere: "n the bin" opened a note (CI, 2027-01-02).
  const halfIn = async (page) => {
    await slow(page, /search-kinds\.js/, 2500);
    await openApp(page);
    await page.evaluate(() => void ensureModule("search"));
    await page.waitForFunction(() => typeof closeFinder === "function" && !ensureModule.ready.has("search"));
  };

  test("Ctrl+K takes every letter while the box's last file is still coming", async ({ page }) => {
    const errors = watchErrors(page);
    await halfIn(page);
    await page.keyboard.press("Control+k");
    await page.keyboard.type("Open the bin");
    await page.keyboard.press("Enter");
    await expect(page.locator("#finder-input")).toHaveValue("Open the bin");
    await expect(page.locator("#tab-library")).not.toHaveClass(/\bhidden\b/);
    await expect(page.locator("#finder-overlay")).toBeHidden();
    expect(errors).toEqual([]);
  });

  test("a day typed while the box's files are still coming makes the reminder", async ({ page }) => {
    // search.js itself is the late one: nothing of the box's own is there to ask.
    const errors = watchErrors(page);
    await slow(page, /\/(search\.js|bundle\.js\?f=[^&]*\bsearch\.js)/, 2500);
    await openApp(page);
    await page.evaluate(() => ensureModule("quickAdd"));
    await page.keyboard.press("Control+k");
    await page.keyboard.type("Ring the florist about peonies tomorrow at 9am");
    await page.keyboard.press("Enter");
    await expect.poll(async () => JSON.stringify(await api(page, "/reminders"))).toContain("peonies");
    expect(errors).toEqual([]);
  });

  test("closed with Escape and opened again before the last file is in, the box stays open", async ({ page }) => {
    await halfIn(page);
    await page.keyboard.press("Control+k");
    await page.keyboard.type("one");
    await page.keyboard.press("Escape");
    await expect(page.locator("#finder-overlay")).toBeHidden();
    await page.keyboard.press("Control+k");
    await page.keyboard.type("two");
    await page.waitForFunction(() => ensureModule.ready.has("search"));
    await expect(page.locator("#finder-results .finder-row").first()).toBeVisible();
    await expect(page.locator("#finder-input")).toHaveValue("two");
  });

  test("closed with Escape before the last file is in, the box stays closed", async ({ page }) => {
    await halfIn(page);
    await page.keyboard.press("Control+k");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => ensureModule.ready.has("appPalette") || ensureModule.ready.has("search"));
    await page.waitForTimeout(300);
    await expect(page.locator("#finder-overlay")).toBeHidden();
  });
});

test("the Guide answers from the app's own help with no model", async ({ page }) => {
  // A received line shadowed the progress line in the stream reader, so the
  // first piece of every answer threw and the Guide said "Something went wrong".
  await openApp(page);
  await page.evaluate(() => openHelpChat());
  await page.fill("#help-chat-input", "how do I export documents?");
  await page.click("#help-chat-send");
  const reply = page.locator(".help-chat-msg.is-assistant:not(.is-pending)").last();
  await expect(reply).toContainText("Documents");
  await expect(reply).not.toContainText("Something went wrong");
});
