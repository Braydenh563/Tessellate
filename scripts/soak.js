// A professional's working week in one browser tab, on a real server: the reliability run for a release.
//
//   node scripts/soak.js [NOTES] [DAYS]        a notebook of NOTES notes (default 50), DAYS days (default 5)
//
// Each day about sixty things are done the way a person does them (typed, clicked, dropped in) over notes,
// documents, code files, boards, tasks, reminders, contacts, files, chat without a model, search, the bin, undo,
// import and export. The clock is stepped, not waited for, on both sides; the tab stays open all week and the
// server is started again on two of the mornings. After each day everything written is looked for again: in the
// file on the disk (scripts/soak_server.py check), by search, in the bin and in the graph; and the day must have
// had no console error and no failed request. Listeners, DOM nodes, memory, the notebook's size and press-to-paint
// are measured at each day's end, and the last day is held against the second (the first draws tabs never drawn).
//
// One line a day and one table at the end; exit 1 when a word is lost, anything disagrees, or the last day is
// heavier. env: PORT (default 8875), KEEP=1 leaves the folder, TRACE=1 says each step and
// which lines of the app hold more listeners than on the second day.
const { spawn, spawnSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const ROOT = path.join(__dirname, "..");
const PORT = Number(process.env.PORT || 8875);
process.env.BASE = `http://127.0.0.1:${PORT}`;
const { boot, fillLock } = require(path.join(ROOT, "scratchpad/ui-sweeps/lib.js"));
const { chromium } = require("playwright");
const NOTES = Number(process.argv[2] || 50);
const DAYS = Number(process.argv[3] || 5);
const PYTHON = process.env.PYTHON || path.join(ROOT, ".venv/bin/python");
const START = Date.UTC(2026, 5, 1, 8, 30);  // soak_server.py START
const HOUR = 3600, DAY = 24 * HOUR;
//: What the last day may hold over the second. Notes are added every day, so what is on the page grows with them:
//: a leak is nodes no longer on the page, and listeners beyond what the page's own nodes account for.
const MORE = { listeners: 500, adrift: 1500, heapMB: 12, paint: 1.5, handles: 12, threads: 12, timers: 3, logMB: 2 };

// lib.js says each console error as it comes; the week keeps its own list and says it at the day's end.
const say = console.log;
console.log = (...parts) => (/^(CONSOLE-ERR|PAGEERROR):/.test(String(parts[0])) ? undefined : say(...parts));

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
//: In the page, with TRACE: `__listeners()` is how many listeners each line of the app still has on something alive.
const whoListens = () => {
  const held = [], add = EventTarget.prototype.addEventListener, off = EventTarget.prototype.removeEventListener;
  const same = (one, on, type, fn) => one.type === type && one.on.deref() === on && one.fn.deref() === fn;
  const mine = new WeakMap(); // target -> its rows, so a removal does not walk them all
  EventTarget.prototype.addEventListener = function (type, fn, how) {
    const on = this || window, rows = mine.get(on) || mine.set(on, []).get(on);
    if (fn && !rows.some((one) => !one.gone && same(one, on, type, fn))) {
      const from = (new Error().stack.split("\n").slice(2).find((line) => /\/js\//.test(line)) || "?").replace(/^.*\/js\/([^?]*)[^:]*:(\d+).*$/, "$1:$2");
      const row = { type, on: new WeakRef(on), fn: new WeakRef(fn), from };
      rows.push(row); held.push(row);
      how?.signal?.addEventListener("abort", () => { row.gone = true; });
      if (how?.once) add.call(on, type, () => { row.gone = true; }, { once: true });
    }
    return add.call(on, type, fn, how);
  };
  EventTarget.prototype.removeEventListener = function (type, fn, how) {
    for (const one of mine.get(this || window) || []) if (fn && same(one, this || window, type, fn)) one.gone = true;
    return off.call(this || window, type, fn, how);
  };
  window.__listeners = () => {
    const by = {};
    for (const { type, on, from, gone } of held) {
      const target = !gone && on.deref();
      if (!target) continue;
      const where = target instanceof Node ? (target.isConnected ? "shown" : "adrift") : target === window ? "window" : target.constructor.name;
      by[`${from} ${type} ${where}`] = (by[`${from} ${type} ${where}`] || 0) + 1;
    }
    return by;
  };
};
const trace = (what) => process.env.TRACE && console.log("   ", new Date().toISOString().slice(11, 19), what);
const until = async (check, what, ms = 20000) => {
  for (const end = Date.now() + ms; Date.now() < end; await wait(120)) {
    const got = await check().catch(() => null);
    if (got) return got;
  }
  throw new Error(`waited ${ms / 1000} s: ${what}`);
};

const folder = fs.mkdtempSync(path.join(os.tmpdir(), "tessellate-soak-"));
const data = path.join(folder, "data");
const helper = (...args) => {
  const run = spawnSync(PYTHON, [path.join(__dirname, "soak_server.py"), ...args.map(String)], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28, env: { ...process.env, PYTHONPATH: "src", HF_HUB_OFFLINE: "1", TESSELLATE_NO_AUTO_INSTALL: "1" } });
  if (run.status !== 0) throw new Error(`soak_server.py ${args[0]}: ${run.stderr.slice(-600)}`);
  return run.stdout;
};

class Week {
  constructor() { this.ledger = []; this.count = 0; this.acts = 0; this.trouble = []; this.skew = 0; this.days = []; }

  // --- the machine ------------------------------------------------------------------

  async serve() {
    this.child = spawn(PYTHON, [path.join(__dirname, "soak_server.py"), "serve", data, String(PORT)], { cwd: ROOT, stdio: ["ignore", "ignore", fs.openSync(path.join(folder, "server.log"), "a")], env: { ...process.env, PYTHONPATH: "src", HF_HUB_OFFLINE: "1", TESSELLATE_NO_AUTO_INSTALL: "1" } });
    await until(() => fetch(`${process.env.BASE}/health`).then((r) => r.ok), "the server to start", 90000);
  }

  stop() {
    // Already gone (the backup's check stops it first): waiting on it again never ended, and the run left with 0.
    if (this.child.exitCode !== null || this.child.signalCode) return Promise.resolve();
    return new Promise((resolve) => { this.child.once("exit", resolve); this.child.kill("SIGTERM"); setTimeout(() => this.child.kill("SIGKILL"), 15000).unref(); });
  }

  /** Both clocks to `seconds` after the week's start. */
  async clock(seconds) {
    fs.writeFileSync(path.join(folder, "clock"), String(seconds));
    this.skew = START + seconds * 1000 - Date.now();
    if (this.page) await this.page.evaluate((skew) => { window.__skew = skew; localStorage.setItem("__skew", skew); }, this.skew);
  }

  async open() {
    const real = chromium.launch.bind(chromium);
    // `boot` makes its own context; the page's clock has to be there before the app is.
    chromium.launch = async (options) => {
      const browser = await real(options);
      const make = browser.newContext.bind(browser);
      browser.newContext = async (o) => {
        const context = await make({ ...o, timezoneId: "Europe/London", permissions: ["clipboard-read", "clipboard-write"], acceptDownloads: true });
        await context.addInitScript((skew) => {
          window.__skew = Number(localStorage.getItem("__skew") || skew);
          const Real = Date;
          const now = () => Real.now() + window.__skew;
          window.Date = class extends Real {
            constructor(...a) { if (a.length) super(...a); else super(now()); }
            static now() { return now(); }
          };
        }, this.skew);
        await context.addInitScript(() => {
          const on = new Set(), start = window.setInterval, stop = window.clearInterval;
          window.setInterval = (...a) => { const id = start(...a); on.add(id); return id; };
          window.clearInterval = (id) => { on.delete(id); stop(id); };
          window.__timers = () => on.size;
        });
        if (process.env.TRACE) await context.addInitScript(whoListens);
        return context;
      };
      return browser;
    };
    const { browser, page } = await boot({});
    chromium.launch = real;
    Object.assign(this, { browser, page });
    page.on("console", (m) => m.type() === "error" && this.note(`console: ${m.text().slice(0, 200)} ${(m.location().url || "").replace(process.env.BASE, "")}`));
    page.on("pageerror", (e) => this.note(`page error: ${String(e).slice(0, 300)}`));
    page.on("response", (r) => r.status() >= 400 && this.note(`${r.request().method()} ${new URL(r.url()).pathname} answered ${r.status()}`));
    page.on("requestfailed", (r) => r.failure()?.errorText !== "net::ERR_ABORTED" && this.note(`${r.method()} ${new URL(r.url()).pathname} failed: ${r.failure()?.errorText}`));
    this.cdp = await page.context().newCDPSession(page);
    await this.cdp.send("Performance.enable");
  }

  note(line) { if (!this.away) this.trouble.push(line); }

  api(route, method, body) {
    return this.page.evaluate(([r, m, b]) => apiJson(r, m ? { method: m, ...(b ? { body: JSON.stringify(b) } : {}) } : {}), [route, method, body]);
  }

  /** A word nobody else has written, so finding it is finding this item. */
  word() { this.count += 1; return `soak${this.day}q${this.count}`; }
  wrote(kind, id, from, words, where = "live") {
    const item = { kind, id, from, words: [].concat(words), where };
    this.ledger.push(item);
    return item;
  }
  pick(kind, where = "live", from = "") {
    const rows = this.ledger.filter((i) => i.kind === kind && i.where === where && (!from || i.from === from));
    return rows[(this.count * 7 + this.acts) % rows.length];
  }

  /** One thing done. A step that cannot be done is trouble, and the day goes on. */
  async act(name, work) {
    this.acts += 1;
    trace(name);
    try { await work(); } catch (error) {
      // The last line of Playwright's own log says what was in the way ("<div …> intercepts pointer events").
      const said = String(error.message || error).split("\n").map((l) => l.trim()).filter(Boolean);
      const why = said.findLast((l) => /intercepts|not (stable|visible|enabled|attached)|detached/.test(l)) || "";
      this.note(`could not ${name}: ${said[0].slice(0, 260)} ${why.slice(0, 300)}`.trim());
      if (process.env.KEEP) await this.page.screenshot({ path: path.join(folder, `${this.acts}.png`) }).catch(() => {});
      await this.page.keyboard.press("Escape").catch(() => {});
    }
  }

  // --- a person's hands --------------------------------------------------------------

  async tab(name) {
    await this.page.click(`#tab-btn-${name}`, { timeout: 10000 });
    await this.page.locator(`#tab-${name}`).waitFor({ timeout: 10000 });
  }

  async write(where, text) {
    const field = this.page.locator(where).locator("visible=true").last();
    await field.click({ timeout: 10000 });
    await this.page.keyboard.press("Control+End");
    await this.page.keyboard.type(text, { delay: 2 });
  }

  async capture(text, from = "capture") {
    const w = this.word();
    await this.tab("notes");
    await this.page.click('#notes-subtabs [data-section="capture"]');
    const status = this.page.locator("#save-status");
    const before = await status.getAttribute("data-entry-id");
    await this.write("#entry-content, .cm-content[aria-label='New note']", `${text} ${w}`);
    await this.page.click("#save-btn");
    const id = await until(async () => { const now = await status.getAttribute("data-entry-id"); return now && now !== before && Number(now); }, "Save to make the note");
    return this.wrote("note", id, from, w);
  }

  async edit(item) {
    const w = this.word();
    const form = "#entry-list .cm-content, #entry-list textarea";
    await this.tab("notes");
    await this.page.click('#notes-subtabs [data-section="browse"]');
    await this.page.evaluate((id) => void openNoteEditor(id), item.id);
    await this.page.locator(form).locator("visible=true").first().waitFor({ timeout: 15000 });
    await wait(500);
    await this.write(form, ` And ${w}`);
    await this.page.keyboard.press("Control+s");
    await until(async () => (await this.api(`/entries/${item.id}`)).content.includes(w), `the edit of note ${item.id} to be saved`);
    item.words.push(w);
  }

  async document(item, text) {
    const w = this.word();
    await this.page.evaluate(async (id) => { switchTab("documents"); await openDocument(id); }, item.id);
    await until(() => this.page.evaluate((id) => docTab.id === id || String(location.hash).includes(`/${id}`), item.id).catch(() => true), "the document to open");
    await wait(400);
    await this.write('#tab-documents .cm-content', `\n${text} ${w}`);
    await until(async () => (await this.api(`/documents/${item.id}`)).content.includes(w), `document ${item.id} to save itself`);
    item.words.push(w);
  }

  async undo() {
    await this.page.evaluate(() => document.activeElement?.blur());
    await this.page.keyboard.press("Control+z");
  }

  async inBin(id) { return (await this.api("/entries?deleted=true&limit=1000")).some((row) => row.id === id); }

  async toBin(item) {
    await this.tab("notes");
    await this.page.evaluate(async (id) => void binNoteWithUndo(await apiJson(`/entries/${id}`)), item.id);
    const yes = this.page.locator(".confirm-overlay button:not(:has-text('Cancel'))").last();
    if (await yes.waitFor({ timeout: 700 }).then(() => true, () => false)) await yes.click();
    await until(() => this.inBin(item.id), `note ${item.id} to go to the bin`);
    item.where = "bin";
  }

  // --- the day -----------------------------------------------------------------------

  async morning() {
    const { page } = this;
    for (let n = 0; n < 3; n++) await this.act("write a note", () => this.capture(["Rang the client about the draft.", "Ideas for the talk:", "Bought paint for the hall."][n]));
    for (let n = 0; n < 12; n++) await this.act("take a quick note", async () => {
      const w = this.word();
      const linked = this.pick("note", "live", "capture");
      const made = await this.api("/entries", "POST", { content: `Quick thought ${n} on the budget ${w}\n\nSee [[#${linked?.id || 1}]].`, tags: ["quick", `day${this.day}`] });
      this.wrote("note", made.id, "quick", w);
    });
    await this.act("write a task list", async () => {
      const w = this.word();
      const made = await this.api("/entries", "POST", { content: `Jobs for today ${w}\n- [ ] send the invoice ${w}a\n- [ ] book the train ${w}b\n- [ ] call back ${w}c` });
      this.wrote("note", made.id, "tasks", [w, `${w}a`, `${w}b`, `${w}c`]);
    });
    await this.act("tick a task", async () => {
      // The oldest list with a box still open: each has three.
      const item = this.ledger.find((i) => i.kind === "note" && i.where === "live" && i.from === "tasks" && i.words.filter((w) => w === "- [x]").length < 3);
      const ticked = async () => (await this.api(`/entries/${item.id}`)).content.split("- [x]").length;
      const before = await ticked();
      await this.tab("notes");
      await page.getByRole("tab", { name: "Tasks", exact: true }).click();
      await page.locator(`#tasks-list [data-project="${item.id}"] .task-row:not(.is-done) .task-check input`).first().click({ timeout: 15000 });
      await until(async () => (await ticked()) > before, "the tick to be saved");
      await this.edit(item);  // the note it wrote, opened next in the list, is not "changed in another window"
      item.words.push("- [x]");
    });
    for (const [n, said] of ["tomorrow at 9", "on Friday at 14:00", "every weekday at 8am"].entries()) await this.act("set a reminder", async () => {
      const w = this.word();
      await this.tab("reminders");
      await page.click("#reminder-magic");
      await page.keyboard.insertText(`chase ${w} ${said}`);
      await page.click("#reminder-magic-add");
      const row = await until(async () => (await this.api("/reminders")).find((r) => r.text.includes(w)), "the reminder to be made");
      this.wrote("reminder", row.id, n === 2 ? "repeating" : "once", w);
    });
    await this.act("tick a reminder", async () => {
      const item = this.pick("reminder", "live", "repeating");
      await this.api(`/reminders/${item.id}/complete?tz_offset_minutes=60`, "POST");
      const row = (await this.api("/reminders")).find((r) => r.id === item.id);
      if (new Date(row.due_at).getUTCHours() !== 7) throw new Error(`8 in the morning became ${row.due_at}`);
    });
  }

  async midday() {
    const { page } = this;
    for (let n = 0; n < 2; n++) await this.act("start a document", async () => {
      const w = this.word();
      const code = n === 1;
      const made = await this.api("/documents", "POST", { title: `${code ? "tool" : "Report"} ${w}`, content: code ? `# ${w}\ndef total(rows):\n    return sum(rows)\n` : `# Report\n\nOpening words ${w}.\n`, file_type: code ? "py" : "md" });
      this.wrote("document", made.id, code ? "code" : "prose", w);
    });
    for (const [from, text] of [["prose", "The client agreed the scope."], ["code", "# checked"], ["prose", "Costs are in the annex."]]) {
      await this.act(`type in a ${from} document`, () => this.document(this.pick("document", "live", from), text));
    }
    for (let n = 0; n < 3; n++) await this.act("edit a note", () => this.edit(this.pick("note")));
    await this.act("add to a board", async () => {
      if (!this.board) this.board = (await this.api("/whiteboard/boards", "POST", { name: "Plan of the week", type: "board" })).id;
      const w = this.word();
      await page.evaluate((id) => { location.hash = `#/library/board/${id}`; }, this.board);
      await page.locator("#library-view-whiteboard").waitFor({ timeout: 20000 });
      await page.evaluate(() => ensureModule("boards"));
      await until(() => page.evaluate((id) => Number(window.currentBoardId) === id, this.board), "the board to open");
      await wait(600);
      await page.evaluate((t) => navigator.clipboard.writeText(t), `Card about ${w}`);
      const view = await page.locator("#library-view-whiteboard").boundingBox();
      await page.mouse.click(view.x + 200 + (this.count % 6) * 60, view.y + 220 + (this.count % 5) * 50);
      await page.keyboard.press("Control+v");
      const made = await until(async () => (await this.api(`/whiteboard/?board_id=${this.board}`)).objects.find((o) => (o.data.content || "").includes(w)), "the card to be kept");
      this.wrote("object", made.id, "board", w);
    });
    for (let n = 0; n < 4; n++) await this.act("put a card on a board", async () => {
      const w = this.word();
      const made = await this.api("/whiteboard/objects", "POST", { board_id: this.board, kind: "text", x: 40 * n, y: 300 + 90 * n, data: { content: `Step ${w}` } });
      this.wrote("object", made.id, "board", w);
    });
    for (let n = 0; n < 2; n++) await this.act("add a contact", async () => {
      const w = this.word();
      if (n) return this.wrote("contact", (await this.api("/contacts", "POST", { name: `Robin ${w}`, description: `Met at the fair ${w}` })).id, "contact", w);
      await page.evaluate(async () => { switchTab("library"); await ensureModule("contacts"); openContactEditor(); });
      await page.locator("#contact-edit-name").fill(`Alex ${w}`);
      await page.locator("#contact-edit-name").press("Control+Enter");
      const row = await until(async () => { const got = await this.api(`/contacts?q=${w}`); return (got.contacts || got.items || got).find((c) => c.name.includes(w)); }, "the contact to be kept");
      this.wrote("contact", row.id, "contact", w);
      await wait(600);
      await page.keyboard.press("Escape");  // the contact's own page opens; the person closes it
    });
    for (let n = 0; n < 3; n++) await this.act("attach a file", async () => {
      const item = this.pick("note", "live", "capture");
      const w = this.word();
      await page.evaluate(async ([id, name, size]) => {
        const form = new FormData();
        form.append("file", new File([`${name}\n`.repeat(size)], `${name}.txt`, { type: "text/plain" }));
        await apiJson(`/entries/${id}/files`, { method: "POST", body: form });
      }, [item.id, w, 400 * (n + 1)]);
    });
  }

  async afternoon() {
    const { page } = this;
    await this.act("ask in chat", async () => {
      const w = this.word();
      await this.tab("chat");
      await this.write("#chat-input", `what did I write about the budget ${w}`);
      await page.click("#chat-send");
      const row = await until(async () => { const got = await this.api("/conversations?limit=5"); for (const c of got.conversations || got.items || got) { const whole = await this.api(`/conversations/${c.id}`); if (JSON.stringify(whole).includes(w)) return c; } return null; }, "the chat to be kept", 40000);
      this.wrote("turn", row.id, "chat", w);
    });
    for (let n = 0; n < 4; n++) await this.act("search and open what is found", async () => {
      const item = this.pick("note");
      await this.tab("notes");
      await page.click('#notes-subtabs [data-section="browse"]');
      await page.fill("#note-search", item.words[0]);
      await page.keyboard.press("Enter");
      await page.locator(`#entry-list > li[data-id="${item.id}"]`).waitFor({ timeout: 15000 });
    });
    await page.fill("#note-search", "").catch(() => {});
    await this.act("import two files", async () => {
      const [a, b] = [this.word(), this.word()];
      await page.evaluate(() => { location.hash = "#/settings/data"; });
      await page.getByRole("tab", { name: "Import notes" }).or(page.locator("button:visible", { hasText: /^Import notes$/ })).first().click({ timeout: 15000 });
      await wait(400);
      const text = { mimeType: "text/markdown" };
      await page.setInputFiles("#import-md-files", [
        { ...text, name: `Trip ${a}.md`, buffer: Buffer.from(`# Trip ${a}\n\nPacked for ${a}. See [[List ${b}]].\n`) },
        { ...text, name: `List ${b}.md`, buffer: Buffer.from(`# List ${b}\n\nBoots and maps ${b}.\n`) }]);
      const sheet = page.locator('[data-sheet="import-preview"]');
      await sheet.getByRole("button", { name: "Import 2" }).click({ timeout: 20000 });
      for (const w of [a, b]) {
        const hit = await until(async () => (await this.api(`/search?q=${w}&hybrid=false`)).hits.find((h) => h.kind === "note" && JSON.stringify(h).includes(w)), "an imported note");
        this.wrote("note", w === a ? await this.idOf(a) : await this.idOf(b), "import", w);
        if (!hit) throw new Error("not found");
      }
    });
    await this.act("close Settings", async () => {
      const close = page.locator('.settings-modal button[aria-label^="Close"], #settings-close').locator("visible=true").first();
      if (await close.isVisible().catch(() => false)) await close.click(); else await page.keyboard.press("Escape");
      await wait(400);
    });
    for (let n = 0; n < 3; n++) await this.act("bin a note", () => this.toBin(this.pick("note", "live", n ? "quick" : "")));
    await this.act("undo the last bin", async () => {
      const last = this.pick("note", "live", "quick");
      await this.toBin(last);
      await this.undo();
      await until(async () => !(await this.inBin(last.id)), "Undo to bring the note back");
      last.where = "live";
    });
    await this.act("restore from the bin", async () => {
      const item = this.pick("note", "bin");
      await this.api(`/entries/${item.id}/restore`, "POST");
      item.where = "live";
    });
    await this.act("bin a document and a reminder", async () => {
      const [doc, rem] = [this.pick("document", "live", "code"), this.pick("reminder", "live", "once")];
      await this.api(`/documents/${doc.id}`, "DELETE"); doc.where = "bin";
      await this.api(`/reminders/${rem.id}`, "DELETE"); rem.where = "bin";
    });
    for (const tab of ["dashboard", "library", "graph", "timeline", "reminders", "notes"]) await this.act(`look at ${tab}`, async () => { await this.tab(tab); await wait(700); });
  }

  async idOf(word) {
    const hits = (await this.api(`/search?q=${word}&hybrid=false`)).hits.filter((h) => h.kind === "note");
    for (const hit of hits) if ((await this.api(`/entries/${hit.id}`)).content.startsWith(`# `) && (await this.api(`/entries/${hit.id}`)).content.split("\n")[0].includes(word)) return hit.id;
    return hits[0].id;
  }

  // --- the evening: is it all there --------------------------------------------------

  async check() {
    const wrong = [];
    const ledger = path.join(folder, "ledger.json");
    fs.writeFileSync(ledger, JSON.stringify(this.ledger));
    const disk = JSON.parse(helper("check", data, ledger));
    wrong.push(...disk.wrong);
    const binned = new Set((await this.api("/entries?deleted=true&limit=1000")).map((row) => row.id));
    const graph = await this.api("/graph");
    const drawn = new Set(graph.nodes.map((n) => Number(String(n.id).replace(/^\D+/, ""))));
    for (const item of this.ledger.filter((i) => i.kind === "note")) {
      if (binned.has(item.id) !== (item.where === "bin")) wrong.push(`note ${item.id}: the bin says ${binned.has(item.id)}, it is ${item.where}`);
      if (drawn.has(item.id) !== (item.where === "live")) wrong.push(`note ${item.id}: ${item.where}, and ${drawn.has(item.id) ? "in" : "not in"} the graph`);
    }
    // Every word is found by search, and a binned one is not. Many at a time: one request each, as Find sends.
    const asked = this.ledger.filter((i) => ["note", "document", "reminder", "contact"].includes(i.kind));
    const found = await this.page.evaluate(async (rows) => {
      const out = [];
      for (let at = 0; at < rows.length; at += 6) {
        out.push(...await Promise.all(rows.slice(at, at + 6).map(async ([kind, id, word]) => {
          const { hits } = await apiJson(`/search?q=${word}&hybrid=false`);
          return hits.some((h) => h.kind === kind && h.id === id);
        })));
      }
      return out;
    }, asked.map((i) => [i.kind, i.id, i.words.filter((w) => w.startsWith("soak")).at(-1)]));
    asked.forEach((item, n) => { if (found[n] !== (item.where === "live")) wrong.push(`${item.kind} ${item.id} (${item.from}) is ${item.where} and search ${found[n] ? "finds" : "does not find"} it`); });
    const zip = await this.exported();
    for (const item of this.ledger.filter((i) => ["note", "document"].includes(i.kind) && i.where === "live")) {
      for (const w of item.words) if (!zip.includes(w)) wrong.push(`${item.kind} ${item.id}: ${w} is not in the export`);
    }
    return { wrong, disk };
  }

  /** The words of the folder export, read out of the zip by Python's own reader. */
  async exported() {
    const saved = path.join(folder, "export.zip");
    await this.save("/export/folder", saved);
    const run = spawnSync(PYTHON, ["-I", "-c", "import sys,zipfile\nz=zipfile.ZipFile(sys.argv[1])\nassert z.testzip() is None\nsys.stdout.write('\\n'.join(z.read(n).decode('utf-8','replace') for n in z.namelist() if n.endswith(('.md','.py','.json','.txt'))))", saved], { encoding: "utf8", maxBuffer: 1 << 30 });
    if (run.status !== 0) throw new Error(`the export does not open: ${run.stderr.slice(-200)}`);
    return run.stdout;
  }

  /** A download, through the page's own sign-in, into a file. */
  async save(from, to) {
    const body = await this.page.evaluate(async (url) => {
      const bytes = new Uint8Array(await (await api(url)).arrayBuffer());
      let text = "";
      for (let at = 0; at < bytes.length; at += 32768) text += String.fromCharCode(...bytes.subarray(at, at + 32768));
      return btoa(text);
    }, from);
    fs.writeFileSync(to, Buffer.from(body, "base64"));
  }

  async measure(disk) {
    const { page, cdp } = this;
    const paints = [];
    for (let round = 0; round < 3; round++) for (const tab of ["dashboard", "notes", "library", "graph", "timeline", "reminders", "chat"]) {
      paints.push(await page.evaluate((name) => new Promise((resolve) => {
        const from = performance.now();
        document.getElementById(`tab-btn-${name}`).click();
        requestAnimationFrame(() => setTimeout(() => resolve(performance.now() - from), 0));
      }), tab));
      await wait(250);
    }
    paints.sort((a, b) => a - b);
    await wait(1500);
    for (let n = 0; n < 3; n++) { await cdp.send("HeapProfiler.collectGarbage"); await wait(300); }
    if (process.env.TRACE) {
      const who = await page.evaluate(() => window.__listeners());
      const more = Object.entries(who).map(([line, n]) => [n - (this.who?.[line] || 0), n, line]).filter(([d]) => d > 4).sort((a, b) => b[0] - a[0]);
      if (this.who) for (const [d, n, line] of more.slice(0, 25)) console.log(`    +${d} (${n}) ${line}`);
      if (!this.who || this.day === 2) this.who = who; // held against the second day, as the verdict is
    }
    const by = Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((m) => [m.name, m.value]));
    const shown = await page.evaluate(() => { const walk = document.createTreeWalker(document, NodeFilter.SHOW_ALL); let n = 1; while (walk.nextNode()) n++; return n; });
    const rss = Number((/VmRSS:\s+(\d+)/.exec(fs.existsSync(`/proc/${this.child.pid}/status`) ? fs.readFileSync(`/proc/${this.child.pid}/status`, "utf8") : "") || [0, 0])[1]) / 1024;
    const proc = (what) => (fs.existsSync(`/proc/${this.child.pid}/${what}`) ? fs.readdirSync(`/proc/${this.child.pid}/${what}`).length : 0);
    const logs = path.join(data, "logs");
    const logMB = fs.existsSync(logs) ? fs.readdirSync(logs).reduce((sum, name) => sum + fs.statSync(path.join(logs, name)).size, 0) / 1e6 : 0;
    return { handles: proc("fd"), threads: proc("task"), logMB, timers: await page.evaluate(() => window.__timers()), listeners: by.JSEventListeners, nodes: by.Nodes, shown, heapMB: by.JSHeapUsedSize / 1e6, paint: paints[Math.floor(paints.length / 2)], paintWorst: paints.at(-1), dbMB: disk.bytes / 1e6, serverMB: rss };
  }

  async overnight(day) {
    this.away = true;
    const again = day === 2 || day === 4;
    if (again) await this.stop();
    await this.clock((day - 1) * DAY);
    if (again) await this.serve();
    await wait(1500);
    const lock = this.page.locator("#lock-password");
    await this.page.evaluate(() => apiJson("/entries?limit=1").catch(() => {}));
    if (await lock.waitFor({ timeout: again ? 15000 : 3000 }).then(() => true, () => false)) await fillLock(this.page);
    await until(() => this.api("/entries?limit=1"), "to be signed in", 30000);
    this.away = false;
  }

  async run() {
    await this.clock(0);
    helper("seed", data, NOTES);
    await this.serve();
    await this.open();
    for (this.day = 1; this.day <= DAYS; this.day++) {
      const from = Date.now(), acts = this.acts;
      if (this.day > 1) await this.overnight(this.day);
      await this.morning();
      await this.clock((this.day - 1) * DAY + 4 * HOUR);
      await this.midday();
      await this.clock((this.day - 1) * DAY + 8 * HOUR);
      await this.afternoon();
      await wait(2500);  // background filing and the search index settle
      const { wrong, disk } = await this.check();
      const size = await this.measure(disk);
      const trouble = this.trouble.splice(0);
      this.days.push({ day: this.day, acts: this.acts - acts, wrong, trouble, ...size });
      console.log(`day ${this.day}: ${this.acts - acts} things done, ${this.ledger.length} items kept, ${wrong.length} wrong, ${trouble.length} errors, ${Math.round((Date.now() - from) / 1000)} s`);
      for (const line of [...wrong, ...trouble].slice(0, 25)) console.log(`   ${line}`);
    }
  }

  /** The week's full backup, put into an empty folder: every row and file of the notebook is in it. */
  async backup() {
    const zip = path.join(folder, "backup.zip");
    await this.save("/export/backup", zip);
    this.away = true;
    await this.stop();
    const { wrong, rows, files } = JSON.parse(helper("restore", data, zip));
    this.restored = wrong;
    console.log(`backup restored into an empty folder: ${rows} rows and ${files} files compared, ${wrong.length} wrong`);
    for (const line of wrong) console.log(`   ${line}`);
  }

  verdict() {
    const [base, last] = [this.days[Math.min(1, this.days.length - 1)], this.days.at(-1)];
    const heavy = [];
    if (last !== base) {
      const spare = { listeners: last.listeners - base.listeners * last.shown / base.shown, adrift: (last.nodes - last.shown) - (base.nodes - base.shown), heapMB: last.heapMB - base.heapMB };
      for (const key of ["handles", "threads", "timers", "logMB"]) spare[key] = last[key] - base[key];
      const said = { listeners: "listeners the page's nodes do not account for", adrift: "nodes no longer on the page", heapMB: "MB of memory", handles: "files held open by the server", threads: "server threads", timers: "repeating timers in the page", logMB: "MB of logs" };
      for (const key in spare) if (spare[key] > MORE[key]) heavy.push(`${spare[key].toFixed(0)} more ${said[key]}`);
      if (last.paint > Math.max(base.paint * MORE.paint, base.paint + 16)) heavy.push(`press to paint went from ${base.paint.toFixed(0)} to ${last.paint.toFixed(0)} ms`);
    }
    console.log("\nday  things  wrong  errors  listeners   nodes (shown)  heap MB  paint ms (worst)  notebook MB  server MB  handles  threads  timers  log MB");
    for (const d of this.days) console.log(`${d.day}    ${String(d.acts).padStart(6)}  ${String(d.wrong.length).padStart(5)}  ${String(d.trouble.length).padStart(6)}  ${String(d.listeners).padStart(9)}  ${String(d.nodes).padStart(6)} (${d.shown})  ${d.heapMB.toFixed(1).padStart(7)}  ${d.paint.toFixed(0).padStart(8)} (${d.paintWorst.toFixed(0)})  ${d.dbMB.toFixed(2).padStart(11)}  ${d.serverMB.toFixed(0).padStart(9)}  ${String(d.handles).padStart(7)}  ${String(d.threads).padStart(7)}  ${String(d.timers).padStart(6)}  ${d.logMB.toFixed(2).padStart(6)}`);
    for (const line of heavy) console.log(`heavier: ${line}`);
    const bad = heavy.length + (this.restored || []).length + this.days.reduce((n, d) => n + d.wrong.length + d.trouble.length, 0);
    console.log(bad ? `${bad} to look at` : `${this.acts} things done over ${this.days.length} days on ${NOTES} notes: every word kept`);
    return bad ? 1 : 0;
  }
}

if (require.main === module) (async () => {
  const week = new Week();
  let code = 1;
  try { await week.run(); await week.backup(); code = week.verdict(); } catch (error) {
    console.log(`the week stopped: ${String(error.stack || error).slice(0, 900)}`);
    for (const line of week.trouble) console.log(`   ${line}`);
  } finally {
    await week.browser?.close().catch(() => {});
    if (week.child) await week.stop();
    if (process.env.KEEP) console.log(folder); else fs.rmSync(folder, { recursive: true, force: true });
  }
  process.exit(code);
})();
module.exports = { Week, helper, data, wait };
