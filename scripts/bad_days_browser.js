// Bad days with the page open, on a real server: the half of scripts/bad_days.py that needs a browser.
//
//   node scripts/bad_days_browser.js [server_gone|answer_cut|asked_while_gone|board|two_windows|asleep|disk_full|held_database] ...
//
//   server_gone  the server is killed while words are typed into Capture, a note's edit form and a document,
//                stays away for GONE seconds (default 60), and is started again on the same folder;
//   answer_cut   the model, the connection and then the app itself go away in the middle of an answer;
//   asked_while_gone  a question is sent when the app is already gone, and the app comes back;
//   board        two windows write on one board, and the app goes away and comes back while one of them goes on;
//   two_windows  two windows and a phone change one note and one document at the same moment;
//   asleep       the computer sleeps for nine hours with a half-typed note open, and wakes on the next day;
//   disk_full, held_database  a note, a new note and a document are saved while the disk is full (root) or another
//                program holds the database; both end, and everything is in without a second press.
//
// Every word typed must be in the notebook, in the form, or offered back, and nothing may be overwritten without
// being asked. One line for each, exit 1 when a word is lost.
const { execFileSync, spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const ROOT = path.join(__dirname, "..");
const PORT = Number(process.env.PORT || 8871);
process.env.BASE = `http://127.0.0.1:${PORT}`;
const { boot, fillLock } = require(path.join(ROOT, "scratchpad/ui-sweeps/lib.js"));
const PYTHON = process.env.PYTHON || path.join(ROOT, ".venv/bin/python");
const GONE = Number(process.env.GONE || 60) * 1000;
const PHONE = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true };
// lib.js says each request the dead server refused; the days say their own lines.
const said = console.log;
console.log = (...parts) => (/^CONSOLE-ERR:/.test(String(parts[0])) ? undefined : said(...parts));
const step = (what) => process.env.TRACE && console.log("   ", new Date().toISOString().slice(14, 21), what);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

class Server {
  constructor(dir) { this.dir = dir; }
  async start() {
    this.child = spawn(PYTHON,
      ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", String(PORT)],
      { cwd: ROOT, stdio: "ignore", env: { ...process.env, PYTHONPATH: "src", TESSELLATE_DATA_DIR: this.dir, TESSELLATE_NO_AUTO_INSTALL: "1", HF_HUB_OFFLINE: "1" } });
    for (let i = 0; i < 240; i++) {
      if (await fetch(`${process.env.BASE}/health`).then((r) => r.ok, () => false)) return;
      await wait(250);
    }
    throw new Error("the server did not start");
  }
  kill() {
    // Already gone (a day that stopped while it was away): its exit is not told twice, and a wait for it ended the run
    // with no line and exit 0.
    if (this.child.exitCode !== null || this.child.signalCode !== null) return null;
    return new Promise((resolve) => { this.child.once("exit", resolve); this.child.kill("SIGKILL"); });
  }
}

// The stand-in model, slow enough for an answer to be cut in the middle.
class Model extends Server {
  constructor() { super(null); this.port = PORT + 1; this.url = `http://127.0.0.1:${this.port}/v1`; }
  async start() {
    this.child = spawn(PYTHON, [path.join(ROOT, "scratchpad/fake_openai_server.py"), "--port", String(this.port)],
      { stdio: "ignore", env: { ...process.env, FAKE_STREAM_DELAY_MS: "900" } });
    if (!await until(() => fetch(`${this.url}/models`).then((r) => r.ok), 10000)) throw new Error("the stand-in model did not start");
  }
}

const api = (page, route, method, body) => page.evaluate(([r, m, b]) => apiJson(r, m ? { method: m, body: JSON.stringify(b) } : {}), [route, method, body]);
const until = async (check, ms = 30000) => {
  for (const end = Date.now() + ms; Date.now() < end; await wait(250)) {
    const got = await check().catch(() => null);
    if (got) return got;
  }
  return null;
};
const type = async (page, where, text) => {
  await page.locator(where).last().click();
  await page.keyboard.press("Control+End");
  await page.keyboard.type(text, { delay: 5 });
};
const EDIT = '#entry-list .cm-content';
const DOC = '#tab-documents .cm-content[aria-label="Document text"]';
const openNote = async (page, id) => {
  await page.evaluate(() => switchTab("notes"));
  await page.evaluate(() => loadEntries());
  await page.evaluate((n) => openNoteEditor(n), id);
  await page.locator(EDIT).first().waitFor({ timeout: 15000 });
  await wait(1200);
};
const openDoc = async (page, id) => {
  await page.evaluate(async (n) => { switchTab("documents"); await openDocument(n); }, id);
  await page.locator(DOC).waitFor({ timeout: 20000 });
  await wait(800);
};
const save = (page) => page.keyboard.press("Control+s");
const heard = (page) => page.evaluate(() => [...document.querySelectorAll(".toast, .confirm-title, #save-status, #doc-saved, #doc-conflict, .status-banner")].filter((e) => e.offsetParent).map((e) => e.textContent.trim().replace(/\s+/g, " ").slice(0, 110)).filter(Boolean));

// The same three writes under a fault that ends by itself or is put right: a note's form, a document and a new note.
async function writeThrough({ page, say, lost }, what, mend) {
  const [form, fresh, more] = [`An edit during ${what}.`, `A new note during ${what}.`, `A line during ${what}.`];
  const note = await api(page, "/entries", "POST", { content: "The plan as it was." });
  const doc = await api(page, "/documents", "POST", { title: "Plan", content: "The document as it was." });
  await openNote(page, note.id);
  const end = await mend.begin();
  step(what);
  await type(page, EDIT, ` ${form}`);
  await save(page);
  await wait(mend.told);
  say([`note: ${await heard(page)}`]);
  await page.evaluate(() => document.querySelector('#notes-subtabs [data-section="capture"]').click());
  await page.locator(".cm-content[aria-label='New note']").click();
  await page.keyboard.type(fresh);
  await page.click("#save-btn");
  await wait(mend.told);
  say([`new note: ${await heard(page)}`]);
  await openDoc(page, doc.id).catch((e) => lost(`${what}: a document cannot be opened to read: ${e.message.split("\n")[0]}`));
  await type(page, DOC, ` ${more}`);
  await wait(mend.told + 2000);
  say([`document: ${await heard(page)}`]);
  await end();
  step("over");
  let seen = null;
  const all = async () => {
    const [entries, one, written] = [await api(page, "/entries?limit=20"), await api(page, `/entries/${note.id}`), await api(page, `/documents/${doc.id}`)];
    seen = { note: one.content.includes(form), fresh: entries.filter((e) => e.content.includes(fresh)).length, document: written.content.includes(more) };
    return seen.note && seen.fresh === 1 && seen.document;
  };
  if (!await until(all, 45000)) lost(`45 s after ${what}: ${JSON.stringify(seen)}; on screen: ${await heard(page)}`);
}

const DAYS = {
  async disk_full(day) {
    const filler = path.join(day.server.dir, "filler");
    await writeThrough(day, "a full disk", {
      told: 2500,
      begin: async () => {
        const file = fs.openSync(filler, "w");
        for (let size = 1 << 20; size >= 1; size = size >> 1) {
          try { for (;;) if (fs.writeSync(file, Buffer.alloc(size, 1)) < size) break; } catch { /* a smaller piece may fit */ }
        }
        fs.closeSync(file);
        return async () => fs.rmSync(filler);
      },
    });
  },

  async held_database(day) {
    await writeThrough(day, "a held database", {
      told: 9000,
      begin: async () => {
        const db = fs.readdirSync(day.server.dir).find((f) => f.endsWith(".db"));
        const hold = "import sqlite3,sys\nd=sqlite3.connect(sys.argv[1],timeout=20,isolation_level=None)\nd.execute('BEGIN IMMEDIATE')\nprint('held',flush=True)\nsys.stdin.read()";
        const child = spawn(PYTHON, ["-c", hold, path.join(day.server.dir, db)], { stdio: ["pipe", "pipe", "ignore"] });
        await new Promise((resolve) => child.stdout.once("data", resolve));
        return async () => child.stdin.end();
      },
    });
  },

  async server_gone({ server, page, say, lost }) {
    const note = await api(page, "/entries", "POST", { content: "The plan as it was." });
    const doc = await api(page, "/documents", "POST", { title: "Plan", content: "The document as it was." });
    // The note's form opened once, as in any day's work, then a document: a word typed as the server goes,
    // and more while it is away.
    await openNote(page, note.id);
    await page.keyboard.press("Escape");
    await openDoc(page, doc.id);
    await type(page, DOC, " Before the server went.");
    await server.kill();
    step("killed");
    const back = wait(GONE);
    await type(page, DOC, " While the server was away.");
    await wait(3000);
    say(await heard(page));
    step("typed");
    await page.click("#tab-btn-notes");
    // Leaving a document it cannot save is asked about; a person who wants the note presses the filled button.
    const ask = page.locator(".confirm-overlay button:not(:has-text('Cancel'))").last();
    if (await ask.waitFor({ timeout: 6000 }).then(() => true, () => false)) {
      say([`asks: ${await page.locator(".confirm-overlay").innerText()}`.replace(/\s+/g, " ").slice(0, 200)]);
      await ask.click();
    }
    step("notes");
    await page.evaluate((n) => void openNoteEditor(n), note.id);
    await page.locator(EDIT).first().waitFor({ timeout: 15000 });
    step("form");
    await type(page, EDIT, " An edit while away.");
    await save(page);
    await wait(1500);
    say(await heard(page));
    await page.evaluate(() => document.querySelector('#notes-subtabs [data-section="capture"]').click());
    await page.locator(".cm-content[aria-label='New note']").click();
    await page.keyboard.type("A new note while away.");
    await page.click("#save-btn");
    await wait(1500);
    say(await heard(page));
    step("away");
    await back;
    await server.start();
    step("back");
    // A restarted server has no sessions: the person signs in again.
    if (await page.locator("#lock-password").waitFor({ timeout: 20000 }).then(() => true, () => false)) {
      say(["the lock screen, signed in again"]);
      await fillLock(page);
    }
    const found = await until(async () => {
      const [entries, one, written] = [await api(page, "/entries?limit=20"), await api(page, `/entries/${note.id}`), await api(page, `/documents/${doc.id}`)];
      const state = { note: one.content.includes("An edit while away."), fresh: entries.filter((e) => e.content.includes("A new note while away.")).length, before: written.content.includes("Before the server went."), away: written.content.includes("While the server was away.") };
      page.seen = state;
      return state.note && state.fresh === 1 && state.before && state.away;
    }, 45000);
    say(await heard(page));
    if (!found) lost(`after the server came back: ${JSON.stringify(page.seen)}`);
  },

  async answer_cut({ server, page, say, lost }) {
    const model = new Model();
    try {
      await model.start();
      await api(page, "/models/provider", "POST", { provider: "openai", base_url: model.url });
      await api(page, "/entries", "POST", { content: "The boiler was serviced in May." });
      const cuts = {
        "the model": { cut: () => model.kill(), mend: () => model.start() },
        "the connection": { cut: () => page.context().setOffline(true), mend: () => page.context().setOffline(false) },
        "the app": { cut: () => server.kill(), mend: () => server.start() },
      };
      for (const [what, { cut, mend }] of Object.entries(cuts)) {
        step(what);
        const asked = `When was the boiler serviced, asked as ${what} goes?`;
        await page.evaluate(() => { switchTab("chat"); newChatConversation(); });
        await page.locator("#chat-input").fill(asked);
        await page.keyboard.press("Enter");
        const talk = () => page.evaluate(() => document.querySelector("#chat-messages").innerText.replace(/\s+/g, " "));
        if (!await until(async () => (await talk()).includes("I checked your"), 20000)) { lost(`${what}: no answer began: ${(await talk()).slice(-200)}`); continue; }
        await cut();
        const over = await until(async () => !await page.locator("#chat-stop").isVisible(), 25000);
        await wait(800);
        const left = await talk();
        say([`${what}: ${left.slice(left.indexOf(asked) + asked.length)}`, ...await heard(page)]);
        if (!over) lost(`${what}: still answering 25 s after it went`);
        if (!left.includes(asked)) lost(`${what}: the question left the screen`);
        //: A model that stops leaves the answer Atlas writes from the notes in its place, and says so.
        const words = what === "the model" ? "The model stopped before it could answer" : "I checked your";
        if (!left.includes(words)) lost(`${what}: the words already written left the screen`);
        await mend();
        if (await page.locator("#lock-password").waitFor({ timeout: 6000 }).then(() => true, () => false)) await fillLock(page);
        // What a person finds the next time the chat is opened.
        let [seen, times] = ["", 0];
        const kept = async () => {
          for (const one of await api(page, "/conversations?limit=5")) {
            const { messages } = await api(page, `/conversations/${one.id}`);
            const told = JSON.stringify(messages);
            times = messages.filter((m) => m.role === "user" && m.content === asked).length;
            if (told.includes(asked)) return (seen = told).includes(words) && told;
          }
          return "";
        };
        if (!await until(kept, 25000)) lost(`${what}: the chat's history holds ${seen ? "the question alone" : "nothing of it"}`);
        else if (times !== 1) lost(`${what}: the history holds it ${times} times`);
      }
    } finally {
      model.kill();
    }
  },

  async asked_while_gone({ server, page, say, lost }) {
    await api(page, "/entries", "POST", { content: "The boiler was serviced in May." });
    const asked = "When was the boiler last serviced?";
    await page.evaluate(() => { switchTab("chat"); newChatConversation(); });
    await wait(800);
    await server.kill();
    await page.locator("#chat-input").fill(asked);
    await page.keyboard.press("Enter");
    await wait(6000);
    say([await page.evaluate(() => document.querySelector("#chat-messages").innerText.replace(/\s+/g, " ").slice(-300)), ...await heard(page)]);
    await server.start();
    if (await page.locator("#lock-password").waitFor({ timeout: 20000 }).then(() => true, () => false)) await fillLock(page);
    await wait(2500);
    // Asked again by itself, in the box, or on the screen with Try again: anywhere the person finds it without typing it.
    const found = await until(() => page.evaluate((words) => {
      switchTab("chat");
      return document.querySelector("#chat-input").value.includes(words) ? "in the box" : document.querySelector("#chat-messages").innerText.includes(words) && "in the chat";
    }, asked), 15000);
    if (found) say([`the question is ${found}`]);
    else lost("the question asked while the app was away is nowhere");
  },

  async board({ server, page, say, lost }) {
    const board = await api(page, "/whiteboard/boards", "POST", { name: "Shed" });
    const other = await boot({});
    const open = async (p) => {
      await p.click('[data-tab="library"]');
      await p.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]').click());
      await p.waitForFunction(() => typeof window.openWhiteboardBoard === "function", null, { timeout: 15000 });
      await p.evaluate((id) => openWhiteboardBoard(id), board.id);
      await wait(1500);
    };
    // As a person does: the text tool, a press on the paper, the words, a press beside it.
    const write = async (p, words, y) => {
      const paper = await p.locator("#whiteboard-container").boundingBox();
      await p.evaluate(() => wbSelectToolRef("text"));
      await p.mouse.click(paper.x + 420, paper.y + y);
      await wait(300);
      await p.keyboard.type(words);
      await p.keyboard.press("Escape");
      await wait(900);
    };
    const stored = async () => JSON.stringify((await api(page, `/whiteboard/?board_id=${board.id}`)));
    const wants = async (when, ...all) => {
      let text = "";
      const got = await until(async () => { text = await stored(); return all.every((one) => text.split(one).length === 2); }, 25000);
      if (!got) lost(`${when}: ${all.map((one) => `"${one}" ${text.split(one).length - 1} times`).join(", ")}`);
    };
    try {
      await open(page); await open(other.page);
      await write(page, "One from the first", 160);
      await write(other.page, "Two from the second", 260);
      await wants("two windows", "One from the first", "Two from the second");
      await server.kill();
      await write(page, "Three while away", 360);
      say(await heard(page));
      await server.start();
      if (await page.locator("#lock-password").waitFor({ timeout: 20000 }).then(() => true, () => false)) await fillLock(page);
      await wants("the app came back", "One from the first", "Two from the second", "Three while away");
      say(await heard(page));
    } finally {
      await other.browser.close();
    }
  },

  async two_windows({ page, say, lost }) {
    const note = await api(page, "/entries", "POST", { content: "One note, three windows." });
    const doc = await api(page, "/documents", "POST", { title: "Shared", content: "One document, two windows." });
    const others = [await boot({}), await boot(PHONE)];
    const pages = [page, ...others.map((o) => o.page)];
    try {
      const words = ["First window.", "Second window.", "Phone."];
      for (const p of pages) await openNote(p, note.id);
      for (const [i, p] of pages.entries()) await type(p, EDIT, ` ${words[i]}`);
      for (const p of pages) { await save(p); await wait(1500); }
      const stored = (await api(page, `/entries/${note.id}`)).content;
      for (const [i, p] of pages.entries()) {
        const shown = await p.evaluate((sel) => [...document.querySelectorAll(sel)].map((e) => e.value || e.textContent).join(" "), EDIT);
        const asked = await p.locator(".edit-conflict-card").count();
        say([`${words[i]} ${stored.includes(words[i]) ? "stored" : asked ? "asked" : shown.includes(words[i]) ? "in the form" : "gone"}`]);
        if (!stored.includes(words[i]) && !shown.includes(words[i])) lost(`${words[i]} is neither stored nor in its form`);
        if (asked) await p.keyboard.press("Escape");
      }
      const [a, b] = pages;
      await openDoc(a, doc.id); await openDoc(b, doc.id);
      await type(a, DOC, " From the first."); await wait(4000);
      await type(b, DOC, " From the second."); await wait(5000);
      const text = (await api(page, `/documents/${doc.id}`)).content;
      const second = await b.evaluate((sel) => document.querySelector(sel).textContent, DOC);
      say(await heard(b));
      if (!text.includes("From the first.")) lost("the second window's document save went over the first's");
      if (!text.includes("From the second.") && !second.includes("From the second.")) lost("the second window's document words are gone");
    } finally {
      for (const o of others) await o.browser.close();
    }
  },

  async asleep({ page, say, lost }) {
    const note = await api(page, "/entries", "POST", { content: "Left open overnight." });
    await openNote(page, note.id);
    await type(page, EDIT, " Half a thou");
    // Timers stop, nine hours pass, and all of them come due at once: what a lid closed and opened does to a page.
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Page.setWebLifecycleState", { state: "frozen" });
    await wait(1500);
    await cdp.send("Page.setWebLifecycleState", { state: "active" });
    await page.clock.fastForward("09:00:00");
    await wait(3000);
    say(await heard(page));
    await type(page, EDIT, "ght, finished in the morning.");
    await save(page);
    const kept = await until(async () => (await api(page, `/entries/${note.id}`)).content.includes("Half a thought, finished in the morning."), 8000);
    if (!kept) lost("the half-typed note did not come through the night");
  },
};

(async () => {
  const names = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(DAYS);
  let failed = 0;
  for (const name of names) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), `bad-days-${name}-`));
    // A disk of its own, small enough to fill: root, or a Windows administrator.
    const disk = (what, ...size) => execFileSync(PYTHON, [path.join(ROOT, "scripts", "small_disk.py"), what, dir, ...size]);
    if (name === "disk_full") disk("mount", "96");
    const server = new Server(dir);
    const [said, gone, errors, started] = [[], [], [], Date.now()];
    let browser;
    try {
      await server.start();
      const opened = await boot(name === "asleep" ? { clock: "2026-06-03T21:00:00" } : {});
      browser = opened.browser;
      opened.page.on("pageerror", (e) => errors.push(e.message));
      await DAYS[name]({ server, page: opened.page, say: (lines) => said.push(...lines.filter(Boolean)), lost: (what) => gone.push(what) });
    } catch (error) {
      gone.push(`stopped: ${error.message.split("\n")[0]}`);
    } finally {
      await browser?.close();
      await server.kill();
      if (name === "disk_full") disk("umount");
      fs.rmSync(dir, { recursive: true, force: true });
    }
    failed += gone.length + errors.length ? 1 : 0;
    console.log(`${name.padEnd(12)} ${gone.length + errors.length ? "LOST" : "whole"}  ${Math.round((Date.now() - started) / 1000)} s`);
    for (const line of new Set(said)) console.log(`    said:  ${line}`);
    for (const line of [...gone, ...errors.map((e) => `page error: ${e}`)]) console.log(`    lost:  ${line}`);
  }
  process.exit(failed ? 1 : 0);
})();
