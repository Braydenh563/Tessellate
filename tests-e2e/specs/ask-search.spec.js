// Finding things with no model: search by words and by meaning, Ask with
// its numbered citations, and Chat saying plainly that it needs a model
// rather than offering a Send that does nothing. The seeded notebook is the
// source (global-setup.js); a model, when there is one, is covered by the
// evals (`pytest -m evals`), never here.
const { test, expect } = require("@playwright/test");
const { newDesign, openNoteSearch, openPart, watchErrors, openApp, openTab, reloadApp, api } = require("../helpers");

async function browse(page) {
  await openTab(page, "notes");
  await openNoteSearch(page);
}

test("keyword search finds the seeded note by a word in its body", async ({ page }) => {
  await openApp(page);
  await browse(page);
  await page.fill("#note-search", "Pendular");
  await page.keyboard.press("Enter");
  const list = page.locator("#entry-list");
  await expect(list).toContainText("Lisbon to Porto on the Alfa Pendular");
  await expect.poll(() => list.locator(":scope > li").count()).toBeLessThan(5);
});

test("meaning search answers a question that shares few words with the note", async ({ page }) => {
  await openApp(page);
  await browse(page);
  // The toggle lives in the search box's own menu.
  const toggle = page.locator("#semantic-search-toggle");
  if (!(await toggle.isVisible())) await page.click("#notes-filter-menu > summary");
  await toggle.check();
  await page.fill("#note-search", "bread baking log");
  await page.keyboard.press("Enter");
  // With no embedding model this is keyword search with stemming (the
  // documented fallback); either way the sourdough log is the answer.
  await expect(page.locator("#entry-list")).toContainText("Sourdough log");
});

test("the Filter menu stays whole when Connections opens beside it", async ({ page }) => {
  await openApp(page);
  await browse(page);
  // As it is at first, before the column's first note arrives: folded, and opened by the note.
  await page.evaluate(() => document.getElementById("notes-rail").toggleAttribute("hidden", true));
  await page.click("#notes-filter-menu > summary");
  const toggle = page.locator("#semantic-search-toggle");
  await expect(toggle).toBeVisible();
  await page.evaluate(() => document.getElementById("notes-rail").toggleAttribute("hidden", false));
  // The column narrows under the open menu; its switches must still be on top.
  await expect(async () => {
    expect(await toggle.evaluate((el) => {
      const row = el.closest("label") || el;
      const r = row.getBoundingClientRect();
      return [r.left + 4, r.right - 4].every((x) => row.contains(document.elementFromPoint(x, r.top + r.height / 2)));
    })).toBe(true);
  }).toPass({ timeout: 5000 });
});

test.describe("with no service worker", () => {
  // A worker's own fetches pass the route below by.
  test.use({ serviceWorkers: "block" });

  test("Ask pressed while its code is still arriving asks once it is in", async ({ page }) => {
    const errors = watchErrors(page);
    // The bundle's later files, held back: the button used to work before they were there, and stay on Stop.
    let release;
    const held = new Promise((resolve) => (release = resolve));
    let asked = 0;
    await page.route(/ask-(digest|browser)\.js/, async (route) => {
      asked += 1;
      await held;
      await route.continue();
    });
    await openApp(page);
    await openTab(page, "notes");
    await openPart(page, "ask");
    await page.fill("#question", "How long is the train from Lisbon to Porto?");
    await expect.poll(() => asked).toBeGreaterThan(0);
    await page.waitForTimeout(1500);
    await page.click("#ask-btn");
    await page.waitForTimeout(300);
    release();
    await expect(page.locator("#ai-answer")).toContainText("2h50", { timeout: 20_000 });
    expect(errors).toEqual([]);
  });
});

test("Ask with no model answers from the notes, with numbered citations that open them", async ({ page }) => {
  const errors = watchErrors(page);
  await openApp(page);
  await openTab(page, "notes");
  await openPart(page, "ask");
  await page.fill("#question", "How long is the train from Lisbon to Porto?");
  await page.click("#ask-btn");
  const answer = page.locator("#ai-answer");
  // With no model the answer is composed from the notes (INBOX 688): marked
  // as such, every sentence the notes' own.
  await expect(answer).toHaveClass(/answer-composed/);
  // The chip over the answer says where it came from (CHAT_PLAN decision 36; renamed for Atlas by L737).
  await expect(page.locator("#answered-by")).toHaveText("Composer, from your notes");
  await expect(answer).toContainText("2h50");
  // Numbered citations in the answer, and the numbered sources under it.
  const cites = answer.locator(".answer-citation-link");
  await expect.poll(() => cites.count()).toBeGreaterThan(1);
  // The new design has them beside the answer, the list of everything found folded under it.
  await expect(page.locator((await newDesign(page)) ? ".answer-sources .answer-source" : "#raw-results .chat-source-index").first()).toBeVisible();
  if (await newDesign(page)) {
    // An answer from one note wears no number (`has-one-source`): the note beside it is what opens.
    const source = page.locator(".answer-sources .answer-source-open").first();
    const named = (await source.locator(".answer-source-title").innerText()).replace(/…$/, "").slice(0, 20);
    await source.click();
    const sheet = page.locator("[role=dialog]:visible", { hasText: named }).first();
    await expect(sheet).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(sheet).toBeHidden();
    // From several, each part wears its note's number.
    await page.fill("#question", "What do I know about Lisbon?");
    await page.click("#ask-btn");
    await expect.poll(() => page.locator(".answer-sources .answer-source").count()).toBeGreaterThan(1);
    await expect(cites.first()).toBeVisible();
  }
  // A citation opens a look at the note it stands for.
  const first = cites.first();
  await first.click();
  await expect(first).toHaveAttribute("aria-expanded", "true");
  const label = (await first.getAttribute("aria-label")).replace(/^Source \d+: /, "").slice(0, 20);
  await expect(page.locator("[role=dialog]:visible", { hasText: label }).first()).toBeVisible();
  expect(errors).toEqual([]);
});

test("Ask's own suggestion, Summarise my notes in Health, answers from Health only", async ({ page }) => {
  await openApp(page);
  await openTab(page, "notes");
  await openPart(page, "ask");
  await page.fill("#question", "Summarise my notes in Health.");
  await page.click("#ask-btn");
  const sources = page.locator("#raw-results > li");
  await expect.poll(() => sources.count()).toBeGreaterThan(2);
  const ids = await sources.evaluateAll((rows) => rows.map((r) => Number(r.dataset.id)));
  for (const id of ids) {
    const note = await api(page, `/entries/${id}`);
    expect(note.category, `source ${id} is not a Health note`).toBe("Health");
  }
});

test("Chat with no model answers from the notes and says what a model adds", async ({ page }) => {
  await openApp(page);
  await openTab(page, "chat");
  // INBOX 725: with no model Chat is answered by the composer, so Send works,
  // the banner says so, and Agent mode is greyed with its reason.
  const send = page.locator("#chat-send");
  await expect(send).toBeEnabled();
  await expect(page.locator("#tab-chat")).toContainText("Chat answers from your notes");
  await expect(page.locator('#chat-mode-seg [data-chat-mode="agent"]')).toBeDisabled();
  // And the empty state points at what does work without one: starters asked
  // here, since Chat answers with no model (L-chat-773; it used to say "Try in Ask").
  await expect(page.getByRole("group", { name: "Try asking" }).getByRole("button").first()).toBeVisible();
});

test("the open chat is still there after going back and reloading", async ({ page }) => {
  await openApp(page);
  await openTab(page, "chat");
  await page.fill("#chat-input", "where is the Alfa Pendular");
  await page.press("#chat-input", "Enter");
  await expect(page.locator("#chat-messages .msg.assistant")).toContainText("Pendular");
  await openTab(page, "dashboard");
  await reloadApp(page);
  await openTab(page, "chat");
  await expect(page.locator("#chat-messages .msg.assistant")).toContainText("Pendular");
});
