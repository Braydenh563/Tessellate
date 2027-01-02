// Two windows on one text (WORLD_CLASS_PLAN 22.1 item 5), driven at a phone's width: "Keep mine" overwrites the other
// window's words, so Undo has to give back those words, not the ones this editor opened on (an attached file keeps no
// history of its own), and putting the question away leaves the keyboard in the editor.
const { test, expect } = require("@playwright/test");
const { openApp, api, captureNote, noteRow, editNote, waitFiled } = require("../helpers");

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

const fileText = async (page, id) => (await api(page, `/files/${id}/text`)).text;

async function writeElsewhere(page, id, text) {
  const { content_hash } = await api(page, `/files/${id}/text`);
  await api(page, `/files/${id}/text`, { method: "PUT", body: JSON.stringify({ text, base_hash: content_hash }) });
}

async function openFileEditor(page) {
  const id = await page.evaluate(async () => {
    const note = await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "A note with a file" }) });
    const form = new FormData();
    form.append("file", new File(["opened on this\n"], "shared.txt", { type: "text/plain" }));
    const saved = await (await api(`/entries/${note.id}/files`, { method: "POST", body: form })).json();
    const file = saved.attachments[0];
    await ensureModule("lightbox");
    openLightbox([{ filename: "shared.txt", getUrl: () => mediaSrc(`/files/${file.id}`), attachmentId: file.id }], 0);
    return file.id;
  });
  await page.locator(".lightbox button:visible", { hasText: /^\s*Edit$/ }).click();
  await page.locator(".lightbox textarea:visible").first().fill("typed here\n");
  return id;
}

test("the file viewer's Keep mine can be undone to the other window's text", async ({ page }) => {
  await openApp(page);
  const id = await openFileEditor(page);
  await writeElsewhere(page, id, "written elsewhere\n");
  const save = page.locator(".lightbox button:visible", { hasText: "Save changes" });
  const dialog = page.locator(".edit-conflict-card");
  const editor = page.locator(".lightbox textarea:visible").first();

  await save.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(editor).toBeFocused();
  await expect(editor).toHaveValue("typed here\n");

  await save.click();
  await dialog.getByRole("button", { name: "Keep mine" }).click();
  await expect.poll(() => fileText(page, id)).toBe("typed here\n");
  await page.locator(".toast button", { hasText: "Undo" }).click();
  await expect.poll(() => fileText(page, id)).toBe("written elsewhere\n");

  //: Take theirs: their words in the box, and the keyboard with them.
  await page.locator(".lightbox button:visible", { hasText: /^\s*Edit$/ }).click();
  await editor.fill("typed again\n");
  await writeElsewhere(page, id, "written a third time\n");
  await save.click();
  await dialog.getByRole("button", { name: "Take theirs" }).click();
  await expect(editor).toHaveValue("written a third time\n");
  await expect(editor).toBeFocused();
});

const noteText = async (page, id) => (await api(page, `/entries/${id}`)).content;

async function writeNoteElsewhere(page, id, content) {
  await api(page, `/entries/${id}`, { method: "PUT", body: JSON.stringify({ content }) });
}

//: The app's own Undo, from the page's blank (a box with the caret keeps Ctrl+Z to itself).
async function undoLast(page) {
  await page.evaluate(() => document.activeElement?.blur());
  await page.keyboard.press("Control+z");
}

//: Save, put the question away, take theirs, keep mine, undo: `editor` is where the typing is.
async function keepMineThenUndo(page, id, { save, editor }) {
  const dialog = page.locator(".edit-conflict-card");
  await writeNoteElsewhere(page, id, "written elsewhere first");
  await save.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  //: The keyboard is left somewhere (the editor, or the button that asked), not on the page.
  const held = () => page.evaluate(() => document.activeElement !== document.body);
  expect(await held()).toBe(true);

  await save.click();
  await dialog.getByRole("button", { name: "Take theirs" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(editor).toContainText("written elsewhere first");
  await expect(editor).not.toContainText("typed here");
  expect(await held()).toBe(true);
  await editor.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.insertText(" typed here");
  await writeNoteElsewhere(page, id, "written elsewhere");

  await save.click();
  await dialog.getByRole("button", { name: "Keep mine" }).click();
  await expect.poll(() => noteText(page, id)).toContain("typed here");
  await expect(save).toBeHidden(); // the form or popup has gone, so the save is in the undo stack
  await undoLast(page);
  await expect.poll(() => noteText(page, id)).toBe("written elsewhere");
}

test("the note form's Keep mine can be undone to the other window's text", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, "Opened on this, in the note form");
  await waitFiled(page, id); // a filing that lands later redraws the row under the form
  const row = await editNote(page, await noteRow(page, id));
  const editor = row.locator('.cm-content[aria-label="Note text"]');
  await editor.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.insertText(" typed here");
  await keepMineThenUndo(page, id, { save: row.locator("button", { hasText: "Save changes" }), editor });
});

test("the map popup's Keep mine can be undone to the other window's text", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, "Opened on this, on the map");
  await page.evaluate(() => switchTab("graph"));
  await expect(page.locator(".blend-graph-foot")).toContainText("notes"); // the map is drawn, this note on it
  await page.evaluate(async (noteId) => {
    await ensureModule("graph");
    await openGraphPopup({ stopPropagation() {}, clientX: 100, clientY: 200 }, { id: noteId });
  }, id);
  //: A phone names the note at the map's foot first, and the name opens the panel (blend-graph.js, `peek`).
  await page.getByRole("button", { name: "Opened on this, on the map, details" }).click();
  const editor = page.locator('#graph-popup .cm-content');
  await editor.click();
  await page.keyboard.press("Control+End");
  await page.keyboard.insertText(" typed here");
  await keepMineThenUndo(page, id, { save: page.locator("#graph-popup-save"), editor });
});

//: In the first seconds after a start the form's file is still on the way, and every draw of the list asks for a form:
//: the first one asked for is never shown, and it used to take the caret's place with it.
test("the edit form that is shown takes the caret, though the list drew again before its file arrived", async ({ page }) => {
  await openApp(page);
  const id = await captureNote(page, "Drawn twice as it opens");
  await waitFiled(page, id);
  await noteRow(page, id);
  await page.evaluate(async (noteId) => {
    await ensureModule("notePanels");
    const real = window.renderEditForm;
    const late = (...args) => new Promise((done) => setTimeout(done, 300)).then(() => real(...args));
    window.renderEditForm = Object.assign(late, real);
    await openNoteEditor(noteId);
    await renderEntries();
  }, id);
  await expect(page.locator('#tab-notes li:has(.note-edit-box) .cm-content[aria-label="Note text"]')).toBeFocused();
});
