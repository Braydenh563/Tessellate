// Shared steps for the flow specs. Each helper drives the real UI the way a
// person would, or reads back through the app's own `apiJson` (the same
// authenticated helper the page uses) when the outcome is data rather than
// pixels. Asserting on what a person sees after a reload is the point of
// these specs (see playwright.config.js), so the helpers wait for the app to
// be really up, not for a request to return.
const { expect } = require("@playwright/test");
const { E2E_PASSWORD: PASSWORD } = require("./playwright.config.js");

// Every uncaught exception and console.error on the page, for the specs that
// end with "and nothing threw". Attach before the first goto.
function watchErrors(page) {
  const errors = [];
  page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    const text = msg.text();
    // A 4xx the app asked for on purpose (a probe for an optional extra) is
    // logged by the browser itself, not by the app's code.
    if (/Failed to load resource/.test(text)) return;
    errors.push(`console: ${text}`);
  });
  return errors;
}

// The app is up: the boot splash and the opening curtain are gone and the
// tab bar answers. `networkidle` never settles here (the app polls).
async function openApp(page, route = "/") {
  await page.goto(route, { waitUntil: "domcontentloaded" });
  await waitForApp(page);
}

// A reload the way a person presses F5, then the app up again. One
// navigation: a reload followed by a second `goto` hung now and then in
// Chromium (the second navigation never committed), so the specs that check
// "still there after a reload" use this.
async function reloadApp(page) {
  await page.reload({ waitUntil: "domcontentloaded" });
  await waitForApp(page);
}

async function waitForApp(page) {
  // A spec that locks the app (notes.spec.js) ends every saved session, so
  // a later spec may meet the lock screen: sign in the way a person would.
  const locked = await page
    .waitForFunction(
      () => {
        const field = document.getElementById("lock-password");
        const overlay = document.getElementById("lock-overlay");
        if (field && overlay && !overlay.classList.contains("hidden") && field.offsetParent !== null) return "lock";
        // Not before the boot splash is gone: while it covers the page the
        // lock overlay is hidden and a token is stored whether that token is
        // good or not. A stale one (every session ends on a restore) was taken
        // for "app" in that window, then the page showed the lock screen and
        // nothing signed in (first-run: 1 run in 6 alone, 3 in 10 under load).
        return overlay && overlay.classList.contains("hidden") && localStorage.getItem("token") && !document.getElementById("boot-splash") ? "app" : false;
      },
      null,
      { timeout: 20_000 }
    )
    .then((handle) => handle.jsonValue());
  if (locked === "lock") {
    await page.fill("#lock-password", PASSWORD);
    // First run asks for the password twice (L-general-137).
    if (await page.isVisible("#lock-password-confirm").catch(() => false)) await page.fill("#lock-password-confirm", PASSWORD);
    await page.click("#lock-submit");
  }
  await page.waitForFunction(
    () => {
      const splash = document.getElementById("boot-splash");
      const lock = document.getElementById("lock-overlay");
      return (
        (!splash || splash.classList.contains("hidden")) &&
        lock && lock.classList.contains("hidden") &&
        !document.documentElement.classList.contains("shell-curtain") &&
        typeof window.apiJson === "function" &&
        // The app's design draws its own frame round the pages once the app's files are in (blend.js, blend.start).
        (document.documentElement.dataset.design !== "blend" || document.querySelector(".blend-part"))
      );
    },
    null,
    { timeout: 20_000 }
  );
}

async function openTab(page, tab) {
  // A tab that no longer exists fails in 15 s, not after the whole test's timeout.
  await page.click(`#tab-btn-${tab}`, { timeout: 15_000 });
  await expect(page.locator(`#tab-${tab}`)).toBeVisible();
}

// A part of Notes: "browse", "capture", "ask", "goals", "tasks". The parts stand behind the page's name (blend-wall.js),
// where the name is the way back from asking and writing; with the old design chosen they are a row of tabs.
async function openPart(page, section) {
  const tab = page.locator(`#notes-subtabs [data-section="${section}"]`);
  if (await tab.isVisible()) return tab.click();
  const chosen = () => tab.evaluate((el) => el.classList.contains("active"));
  const name = page.locator(".blend-part");
  if (!(await chosen()) && (await name.evaluate((el) => el.classList.contains("is-back")))) await name.click();
  if (!(await chosen())) {
    await name.click();
    await clickSettled(page.locator("#blend-more-menu").getByText((await tab.textContent()).trim(), { exact: true }), { timeout: 5000 });
  }
  await expect(page.locator(`#${section}`)).toBeVisible();
}

// The notes' own search: one button until it is wanted, then the field with its filters beside it.
async function openNoteSearch(page) {
  await openPart(page, "browse");
  // Folded, the row keeps its boxes and only fades, so Playwright calls its field visible either way.
  const folded = () => page.locator("#note-search").evaluate((el) => getComputedStyle(el.closest(".dock-find")).pointerEvents === "none");
  if (await folded()) await page.click(".blend-look");
  await expect(page.locator("#note-search")).toBeVisible();
}

// From the next load on, the notes' first page answers `ms` late: a slow start, where the app is up before its first
// tab's data is. In the page, not by `page.route`: the service worker answers this fetch, out of a route's reach.
async function holdFirstNotes(page, ms) {
  await page.addInitScript((late) => {
    const real = window.fetch;
    window.fetch = async (...args) => {
      const answer = await real(...args);
      if (/\/entries\?limit=50/.test(String(args[0]?.url || args[0]))) await new Promise((done) => setTimeout(done, late));
      return answer;
    };
  }, ms);
}

// The app's own authenticated fetch, from inside the page.
function api(page, route, options) {
  return page.evaluate(([r, o]) => apiJson(r, o), [route, options || {}]);
}

// Notes, Capture: type into the composer and press Save. Returns the new
// note's id, read from the status line the composer writes it to.
async function captureNote(page, text, { title, tags, category } = {}) {
  await openTab(page, "notes");
  await openPart(page, "capture");
  const box = page.locator("#entry-content");
  await expect(box).toBeVisible();
  if (title !== undefined) await page.fill("#entry-title", title);
  if (tags !== undefined) await page.fill("#entry-tags", tags);
  if (category !== undefined) await page.selectOption("#entry-category", { label: category });
  // Clicked and typed, not filled: a click upgrades the textarea to the live
  // editor (CodeMirror) the way it does for a person, and the save must read
  // what was typed there.
  await clickNoteBox(page);
  await page.keyboard.insertText(text);
  await expect(box).toHaveValue(text);
  const status = page.locator("#save-status");
  const before = await status.getAttribute("data-entry-id");
  await page.click("#save-btn");
  // The status line names the new note's id; a build without that (v0.3.32,
  // driven for the comparison in e2e-1005.md) is read from the list instead.
  let id = 0;
  await expect
    .poll(async () => {
      const shown = await status.getAttribute("data-entry-id");
      if (shown && shown !== before) id = Number(shown);
      else {
        const latest = await api(page, "/entries?limit=5");
        id = (latest.find((e) => e.content.endsWith(text)) || {}).id || 0;
      }
      return id;
    }, { message: "Save made no note" })
    .toBeGreaterThan(0);
  expect(id, "the composer wrote no note id after Save").toBeGreaterThan(0);
  return id;
}

// Background filing settles: the note leaves "pending".
async function waitFiled(page, id) {
  let note;
  await expect
    .poll(
      async () => {
        note = await api(page, `/entries/${id}`);
        return note.filing_state;
      },
      { timeout: 20_000, message: `note ${id} never left the filing queue` }
    )
    .not.toBe("pending");
  return note;
}

// A note in the bin answers 404 to a plain read, so "is it there" is whether
// the read succeeds.
function noteExists(page, id) {
  return page.evaluate((nid) => apiJson(`/entries/${nid}`).then(() => true, () => false), id);
}

// A zip of `{name: text}` files, stored (no compression), for the import
// specs: Node has no zip writer and the suite takes no dependency for one.
// The format is the local headers, then the central directory, then its end
// record; CRC-32 is the standard reflected polynomial.
function makeZip(files) {
  const crcTable = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const crc32 = (buf) => {
    let c = 0xffffffff;
    for (const byte of buf) c = crcTable[(c ^ byte) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  };
  const locals = [];
  const centrals = [];
  let offset = 0;
  for (const [name, text] of Object.entries(files)) {
    const nameBuf = Buffer.from(name, "utf8");
    const data = Buffer.from(text, "utf8");
    const crc = crc32(data);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(0x0800, 6); // UTF-8 names
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(data.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE(20, 4);
    central.writeUInt16LE(20, 6);
    central.writeUInt16LE(0x0800, 8);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(data.length, 20);
    central.writeUInt32LE(data.length, 24);
    central.writeUInt16LE(nameBuf.length, 28);
    central.writeUInt32LE(offset, 42);
    locals.push(local, nameBuf, data);
    centrals.push(central, nameBuf);
    offset += 30 + nameBuf.length + data.length;
  }
  const dir = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(Object.keys(files).length, 8);
  end.writeUInt16LE(Object.keys(files).length, 10);
  end.writeUInt32LE(dir.length, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, dir, end]);
}

// A click in Capture's note box. Re-decided on every attempt: the live editor
// can mount between the check and the click, and the textarea it replaces stays
// in the page, so a click on it is intercepted by the editor until the attempt
// is re-aimed at the editor.
async function clickNoteBox(page) {
  const live = page.locator('.cm-content[aria-label="New note"]');
  await expect(async () => {
    await ((await live.count()) ? live : page.locator("#entry-content")).click({ timeout: 2000 });
  }).toPass({ timeout: 15000 });
}

// An item pressed once the menu has stopped moving, as a person does. Pressed
// during its opening, Playwright retries, and its fourth try scrolls the list
// behind the menu to bring the item to the top, under the dock.
async function clickSettled(item, options) {
  await item.waitFor(options);
  await item.evaluate((el) => {
    const menu = el.closest(".action-menu, details, [role=menu]") || el;
    return Promise.all(menu.getAnimations({ subtree: true }).map((a) => a.finished.catch(() => {})));
  });
  await item.click(options);
}

// A note's row in Notes, Your notes; one of its ⋯ menu's items; and the
// confirm card's filled button, whatever verb it reads (`confirmVerb`).
const newDesign = (page) => page.evaluate(() => document.documentElement.dataset.design === "blend");

// Notes in the new design opens on one subject; this is the list of them all.
async function everyNote(page) {
  await openTab(page, "notes");
  await openPart(page, "browse");
  const every = page.locator("#category-list > li.is-every");
  if ((await newDesign(page)) && !(await every.evaluate((li) => li.classList.contains("is-open")))) await every.click();
}

// A note with its actions: its card in the list, or in the new design the page beside the list that its row opens.
async function noteRow(page, id) {
  await everyNote(page);
  const row = page.locator(`#entry-list > li[data-id="${id}"]`);
  await expect(row).toBeVisible();
  if (!(await newDesign(page))) return row;
  await row.click();
  // On a phone it is a page over the list, not beside it.
  const open = page.locator(`:is(#blend-note, .note-page-list) li[data-id="${id}"]`);
  await expect(open).toBeVisible();
  return open;
}

// Opens a note's form and gives the row it is drawn in (on a phone the list's own, once the note's page has closed).
async function editNote(page, row) {
  if (await row.evaluate((el) => !!el.closest("#blend-note"))) await page.click("#blend-note .blend-edit");
  else await ((await newDesign(page)) ? page.locator("#sheet-note") : row).locator('button[aria-label^="Edit this note"]').click();
  return page.locator("#tab-notes li:has(.note-edit-box)");
}

// The one a person sees and types in: a document's name is on its page in the new design.
async function docTitle(page) {
  return page.locator((await newDesign(page)) ? "#tab-documents .blend-doc-name" : "#doc-title");
}

async function menuItem(page, row, label, group) {
  // The open note's own buttons are on the line over it in the new design, not in its row.
  const holder = (await row.evaluate((el) => !!el.closest("#blend-note"))) ? page.locator("#blend-note") : row;
  // A list refresh (filing finishing just after capture) can close the menu
  // between opening it and the click; reopen it rather than wait out the test.
  for (let attempt = 0; attempt < 3; attempt += 1) {
    // A prefix: the card names its note after the verb ("More actions: Lisbon trip", audit 1029 N17).
    await holder.locator('button[aria-label^="More actions"]').click();
    try {
      // A row inside one of the note menu's groups (decision 64, "Share and
      // export") sits in a flyout that opens from its group's row.
      if (group) await clickSettled(page.locator(".action-menu:not(.hidden) .has-submenu").getByText(group, { exact: true }), { timeout: 5000 });
      await clickSettled(page.locator(".action-menu:not(.hidden)").getByText(label, { exact: true }).locator("visible=true"), { timeout: 5000 });
      return;
    } catch (err) {
      if (attempt === 2) throw err;
    }
  }
}

async function confirm(page) {
  const button = page.locator(".confirm-overlay button:not(:has-text('Cancel'))").last();
  await expect(button).toBeVisible();
  await button.click();
}

//: A Settings pane of three or more groups folds every group but the first
//: (DESIGN.md, "A group of settings folded away"), so a field in a later group
//: is opened the way a person opens it: a press on its fold's head.
async function openFoldOf(page, selector) {
  const head = page.locator(`details.settings-fold:not([open]):has(${selector}) > summary`);
  // A page still arriving has no fold yet: looked for once, it was passed by and the field waited for in vain.
  await expect(async () => {
    if (await head.count()) await head.first().click({ timeout: 1000 });
    await expect(page.locator(selector).first()).toBeVisible({ timeout: 500 });
  }).toPass({ timeout: 20000 });
}

module.exports = { everyNote, editNote, docTitle, newDesign, openPart, openNoteSearch, holdFirstNotes, clickNoteBox, clickSettled, openFoldOf, reloadApp, noteRow, menuItem, confirm, makeZip, watchErrors, openApp, openTab, api, captureNote, waitFiled, noteExists };
