// Driver for tests/test_held_private_space_live.py (L-general-6552, the security read of 2026-12-27): a private space's
// words changed while the server is dead, from the All view and on a named private board, then the server started again
// with the private spaces shut. It owns the server: it starts it, kills it and starts it again on the same data dir.
const { spawn, execFileSync } = require("child_process");
const BASE = process.env.BASE;
const { boot, fillLock, PW } = require(process.env.SWEEPS + "/lib.js");

let server = null;
const start = async () => {
  server = spawn(process.env.PYTHON, ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", process.env.PORT], {
    cwd: process.env.ROOT, stdio: "ignore",
  });
  for (let i = 0; i < 120; i++) {
    try {
      await fetch(BASE + "/health");
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 500));
    }
  }
  throw new Error("the server did not come up");
};
const stop = async () => {
  const gone = new Promise((r) => server.once("exit", r));
  server.kill("SIGKILL");
  await gone;
};
//: Every text cell of every table: the words at rest, whichever row or space they landed in.
const atRest = () => JSON.parse(execFileSync(process.env.PYTHON, ["-c", `
import json, pathlib, sqlite3
found = []
for path in pathlib.Path(${JSON.stringify(process.env.DATA)}).rglob("*.db"):
    db = sqlite3.connect(path)
    for (table,) in db.execute("select name from sqlite_master where type='table'").fetchall():
        try:
            rows = db.execute(f'select * from "{table}"').fetchall()
        except sqlite3.Error:
            continue
        for row in rows:
            for cell in row:
                if "SECRET" in str(cell):
                    found.append(table + " " + " | ".join(str(c)[:160] for c in row))
print(json.dumps(sorted(set(found))))
`]).toString());

(async () => {
  const out = {};
  await start();
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(`${e.message}\n${e.stack || ""}`));
  const wait = (ms) => page.waitForTimeout(ms);
  const call = (path, method = "GET", body = null, space = null) => page.evaluate(([p, m, b, s]) => apiJson(p, {
    method: m, ...(b && { body: JSON.stringify(b) }), ...(s && { headers: { "X-Workspace-ID": s } }),
  }), [path, method, body, space]);

  const shed = (await call("/spaces", "POST", { name: "Shed", is_private: true })).id;
  await page.evaluate(() => Promise.all([ensureModule("heldFiles"), ensureModule("quickNote"), ensureModule("boards")]));
  await page.evaluate(() => loadSpaces());
  //: The keys as a page fetches them before the private spaces are opened: no private key among them.
  await page.evaluate(() => heldFilesKeep.scope());
  const openPrivate = async () => {
    await call("/private-spaces/unlock", "POST", { secret: PW });
    await page.evaluate(() => document.dispatchEvent(new CustomEvent("private-spaces-open")));
    await wait(800);
  };
  await openPrivate();
  const box = (content, x, board = null) => ({ kind: "text", data: { content }, board_id: board, x, y: 40, width: 160, height: 60 });
  const secretDefault = await call("/whiteboard/objects", "POST", box("shed default", 40), shed);
  const secretBoard = await call("/whiteboard/boards", "POST", { name: "Shed board" }, shed);
  const secretOnBoard = await call("/whiteboard/objects", "POST", box("shed boarded", 40, secretBoard.id), shed);
  const plain = await call("/whiteboard/objects", "POST", box("plain box", 400));
  const secretNote = await call("/entries", "POST", { content: "shed note", defer_filing: true }, shed);
  await page.evaluate(() => setActiveSpace("all"));
  await wait(800);
  await page.click('[data-tab="library"]');
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.evaluate(async () => {
    window.confirmDialog = async () => true;
    const v = document.getElementById("library-view-whiteboard");
    for (const s of document.querySelectorAll('[id^="library-view-"]')) s.classList.toggle("hidden", s !== v);
    await initWhiteboard();
  });
  const show = (id) => page.evaluate(async (b) => {
    window.currentBoardId = b;
    await fetchWhiteboardState();
    renderWhiteboardNow();
  }, id);
  await show(null);
  out.shownInAll = await page.evaluate(() => wbState.objects.map((o) => o.data.content).sort());
  const edit = (id, content) => page.evaluate(async ([i, c]) => {
    const item = wbState.objects.find((o) => o.id === i);
    item.data.content = c;
    await wbSaveObject(item);
  }, [id, content]);

  await stop();
  await edit(secretDefault.id, "SECRET-default-edit");
  await edit(plain.id, "plain box edited");
  await show(secretBoard.id).catch(() => {});
  //: The board could not be read with the server gone: its item is put where a shown board has it.
  await page.evaluate(([board, row]) => {
    window.currentBoardId = board;
    wbState = { ...wbState, objects: [row], nodes: [], sketches: [], space: undefined };
  }, [secretBoard.id, secretOnBoard]);
  await edit(secretOnBoard.id, "SECRET-board-edit");
  await page.evaluate(async (board) => {
    await wbInstances.outbox.create("object", { kind: "text", data: { content: "SECRET-board-new" }, board_id: board, x: 200, y: 200, width: 160, height: 60 });
  }, secretBoard.id);
  await page.evaluate(([id, s]) => noteEditOutboxAdd(id, { content: "SECRET-note-edit" }, true, new TypeError("away"), s), [secretNote.id, shed]);
  await page.evaluate((s) => noteOutboxAdd({ content: "SECRET-note-new" }, null, new TypeError("away"), s), shed);
  await wait(1500);
  const rest = () => page.evaluate(async () => {
    const board = await heldFilesKeep.rows.read("board");
    const notes = JSON.parse(localStorage.getItem("noteOutbox") || "[]");
    const readable = [];
    for (const store of [localStorage, sessionStorage]) {
      for (let i = 0; i < store.length; i++) if (store.getItem(store.key(i)).includes("SECRET")) readable.push(store.key(i));
    }
    if (JSON.stringify(board).includes("SECRET")) readable.push("heldFiles");
    return {
      board: board.map((row) => row.sealed.scope).sort(),
      notes: notes.map((row) => (row.sealed ? row.sealed.scope : "plain")).sort(),
      readable,
    };
  });
  out.held = await rest();

  await start();
  //: Signed in again, the private spaces shut.
  await page.evaluate(() => wbInstances.outbox.flush()).catch(() => {});
  await page.waitForSelector("#lock-password", { state: "visible", timeout: 20000 }).catch(() => {});
  if (await page.isVisible("#lock-password").catch(() => false)) await fillLock(page);
  await wait(4000);
  const flush = () => page.evaluate(async () => {
    await ensureModule("quickNote");
    await ensureModule("boards");
    await wbInstances.outbox.flush();
    await flushNoteOutbox();
  });
  await flush();
  await wait(3000);
  await flush();
  await wait(1000);
  out.shut = await rest();
  out.shutDatabase = atRest();
  out.shutPlain = (await call("/whiteboard/", "GET", null, "default")).objects.find((o) => o.id === plain.id)?.data.content;

  await openPrivate();
  await wait(2000);
  await flush();
  //: A private space's held note goes in from there alone (L-general-3172).
  await page.evaluate((s) => setActiveSpace(s), shed);
  await wait(1500);
  await wait(2000);
  await flush();
  await wait(2000);
  out.open = await rest();
  out.openDatabase = atRest();
  const words = async (path) => (await call(path, "GET", null, shed)).objects.map((o) => o.data.content).sort();
  out.openDefault = await words("/whiteboard/");
  out.openBoard = await words(`/whiteboard/?board_id=${secretBoard.id}`);
  out.openNotes = (await call("/entries?limit=50", "GET", null, shed)).filter((e) => !e.is_board).map((e) => e.content).sort();
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
  await stop();
})().catch(async (error) => {
  console.error(error.stack || String(error));
  if (server) server.kill("SIGKILL");
  process.exit(1);
});
