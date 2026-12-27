// Driver for tests/test_board_kept_live.py (L-whiteboard-10100): board changes made while the server is dead, then the
// browser killed as a crash or a power cut leaves it, the server started again and the same browser profile opened. It
// owns both: the server is SIGKILLed and so is the browser, and each comes back on what it had written.
const { spawn, execFileSync } = require("child_process");
const { fillLock, quietFirstRun, playwright } = require(process.env.SWEEPS + "/lib.js");
const { BASE, PYTHON, PROFILE, DATA, PORT, ROOT } = process.env;
const PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
const out = { errors: [] };
const rest = (ms) => new Promise((r) => setTimeout(r, ms));

let server = null;
async function start() {
  server = spawn(PYTHON, ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", PORT], { cwd: ROOT, stdio: "ignore" });
  for (let i = 0; i < 240; i++) {
    if (await fetch(BASE + "/health").then(() => true, () => false)) return;
    await rest(250);
  }
  throw new Error("the server did not come up");
}
async function stop() {
  const gone = new Promise((r) => server.once("exit", r));
  server.kill("SIGKILL");
  await gone;
}

let ctx = null;
async function open() {
  ctx = await playwright.chromium.launchPersistentContext(PROFILE, { viewport: { width: 1440, height: 900 } });
  await quietFirstRun(ctx);
}
async function window_() {
  const page = await ctx.newPage();
  page.on("pageerror", (e) => out.errors.push(`${e.message}\n${e.stack || ""}`));
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#lock-password", { state: "visible", timeout: 30000 }).catch(() => {});
  if (await page.isVisible("#lock-password")) await fillLock(page);
  await page.waitForSelector("#lock-overlay", { state: "hidden", timeout: 30000 });
  await page.evaluate(() => { const card = document.getElementById("onboarding-overlay"); if (card) card.remove(); });
  return page;
}
//: The browser's own processes and no others: the ones whose command line names this run's profile.
async function crash() {
  const gone = new Promise((r) => ctx.once("close", r));
  const pids = execFileSync("ps", ["-eo", "pid=,args="]).toString().split("\n").filter((line) => line.includes(PROFILE) && /chrom/i.test(line));
  for (const line of pids) try { process.kill(Number(line.trim().split(/\s+/)[0]), "SIGKILL"); } catch { /* gone with its parent */ }
  await gone;
}
//: Which files under a folder hold any of these words, as the bytes lie there (UTF-8 and UTF-16, as LevelDB keeps strings).
const readable = (folder) => JSON.parse(execFileSync(PYTHON, ["-c", `
import json, pathlib, sys
words = [w.encode(code) for w in ("SECRETZQ", "ospreyzq") for code in ("utf-8", "utf-16-le")]
print(json.dumps(sorted(str(p.relative_to(sys.argv[1])) for p in pathlib.Path(sys.argv[1]).rglob("*") if p.is_file() and any(w in p.read_bytes() for w in words))))
`, folder]).toString());

(async () => {
  await start();
  await open();
  let page = await window_();
  const call = (path, method = "GET", body = null, space = null) => page.evaluate(([p, m, b, s]) => apiJson(p, {
    method: m, ...(b && { body: JSON.stringify(b) }), ...(s && { headers: { "X-Workspace-ID": s } }),
  }), [path, method, body, space]);
  const openPrivate = async () => {
    await call("/private-spaces/unlock", "POST", { secret: "testpassword123" });
    await page.evaluate(() => document.dispatchEvent(new CustomEvent("private-spaces-open")));
    await rest(800);
  };
  const show = (id) => page.evaluate(async (b) => {
    window.currentBoardId = b;
    await fetchWhiteboardState();
    renderWhiteboardNow();
  }, id);
  const kept = () => page.evaluate(async () => (await ensureModule("heldFiles")) && ({
    rows: (await heldFilesKeep.rows.read("board")).map((r) => r.sealed.scope || "plain").sort(),
    pictures: (await heldFilesKeep.rows.read("board-file")).length,
    unsafe: window.wbInstances?.outbox.unsafe ?? null, size: window.wbInstances?.outbox.size ?? null,
  }));
  const objects = async (board, space) => (await call(`/whiteboard/?board_id=${board}`, "GET", null, space));

  const shed = (await call("/spaces", "POST", { name: "Shed", is_private: true })).id;
  await page.evaluate(() => loadSpaces());
  await openPrivate();
  const board = (await call("/whiteboard/boards", "POST", { name: "Plans" })).id;
  const map = (await call("/whiteboard/boards", "POST", { name: "Tree", kind: "map" })).id;
  const secret = (await call("/whiteboard/boards", "POST", { name: "Shed board" }, shed)).id;
  const box = (content, x, b) => ({ kind: "text", data: { content }, board_id: b, x, y: 40, width: 160, height: 60 });
  const moved = await call("/whiteboard/objects", "POST", box("move me", 40, board));
  const both = await call("/whiteboard/objects", "POST", box("before", 300, board));
  const trunk = (await objects(map)).objects[0]?.id ?? (await call(`/whiteboard/boards/${map}/nodes`, "POST", { kind: "topic", text: "Trunk" })).id;
  const note = (await call("/entries", "POST", { content: "a private note", is_private: true, defer_filing: true })).id;
  const inShed = (await call("/entries", "POST", { content: "a note in the shed", is_private: true, defer_filing: true }, shed)).id;
  await page.evaluate(() => ensureModule("notePanels"));
  await page.click('[data-tab="library"]');
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.evaluate(() => Promise.all([ensureModule("heldFiles"), ensureModule("boards")]).then(() => initWhiteboard()));
  await page.evaluate(() => heldFilesKeep.scope());
  //: From All, where a held change must find its own space (the read of 2026-12-27).
  await page.evaluate(() => setActiveSpace("all"));
  //: An open form's note is on the page's list: one that is not has no space to go by, and takes the stricter lock.
  await page.waitForFunction((ids) => ids.every((id) => allEntries.some((one) => one.id === id)), [note, inShed]);
  await show(secret);
  const shown = await page.evaluate(() => wbState);
  await show(board);

  // --- the server dies; an ordinary board, a map and a private board are changed ---
  await stop();
  await page.evaluate(async ([b, movedId, bothId, png]) => {
    const item = (id) => wbState.objects.find((o) => o.id === id);
    item(movedId).x = 555;
    await wbSaveObject(item(movedId));
    item(bothId).data.content = "ospreyzq edited here";
    await wbSaveObject(item(bothId));
    const { outbox } = wbInstances;
    const text = (content, x) => ({ kind: "text", data: { content }, board_id: b, x, y: 200, width: 160, height: 60 });
    const one = await outbox.create("object", text("ospreyzq first", 40)), two = await outbox.create("object", text("ospreyzq second", 300));
    wbState.objects.push(one, two);
    one.data.content = "ospreyzq first, typed on";
    await wbSaveObject(one);
    wbState.sketches.push(await outbox.createSketch({ data: JSON.stringify({ type: "link-arrow", from: { kind: "object", id: one.id }, to: { kind: "object", id: two.id } }), board_id: b, x: 0, y: 0, z: 1 }));
    const file = new File([Uint8Array.from(atob(png), (c) => c.charCodeAt(0))], "ospreyzq-picture.png", { type: "image/png" });
    const url = await outbox.upload(file);
    wbState.objects.push(await outbox.create("object", { kind: "image", data: { url }, board_id: b, x: 600, y: 200, width: 80, height: 80 }));
  }, [board, moved.id, both.id, PNG]);
  await page.evaluate(async ([m, id]) => {
    window.currentBoardId = m;
    wbState = { nodes: [], sketches: [], objects: [{ id, kind: "topic", board_id: m, parent_id: null, x: 0, y: 0, z: 1, width: 200, height: 44, data: { content: "Trunk" } }] };
    const child = await wbMapAddChild(id);
    child.data = { ...child.data, content: "ospreyzq topic" };
    await wbSaveObject(child);
  }, [map, trunk]).catch((e) => { out.mapError = e.message; });
  await page.evaluate(async ([b, state]) => {
    window.currentBoardId = b;
    wbState = state;
    await wbInstances.outbox.create("object", { kind: "text", data: { content: "SECRETZQ plan" }, board_id: b, x: 10, y: 10, width: 160, height: 60 });
  }, [secret, shown]);
  //: A private note's edit, its form open when the server went: one in the private space, one in the ordinary space.
  for (const [id, content] of [[inShed, "SECRETZQ shed"], [note, "SECRETZQ edit"]]) {
    await page.evaluate((words) => keepNoteEditLocally({ title: "", tags: "", category: "", private: true, ...words }, true), { id, content });
  }
  await rest(1500);
  out.kept = await kept();
  out.draftHere = await page.evaluate(async () => (await heldFilesKeep.rows.read("draft")).map((row) => [row.key, row.sealed.scope]));
  out.draftIds = [inShed, note];
  out.said = await page.evaluate(() => [...document.querySelectorAll("#toast-box .toast")].map((t) => t.textContent));
  await crash();
  out.onDisk = readable(PROFILE);
  out.inDatabase = readable(DATA).filter((name) => !name.includes("log"));

  // --- the computer comes back; the first window opened is on Notes, a second beside it ---
  await start();
  await open();
  page = await window_();
  const beside = await window_();
  for (let i = 0; i < 60 && (await kept()).rows.length > 1; i++) await rest(500);
  await rest(1000);
  out.shut = await kept();
  const plain = await objects(board);
  out.board = plain.objects.map((o) => [o.kind, o.data.content || Boolean(o.data.url?.startsWith("/media")), Math.round(o.x)]).sort((a, b) => String(a).localeCompare(String(b)));
  const ids = new Map(plain.objects.map((o) => [o.id, o.data.content]));
  out.links = plain.sketches.map((s) => JSON.parse(s.data)).map((d) => [ids.get(d.from.id), ids.get(d.to.id)]);
  out.picture = await page.evaluate(async (url) => (await fetch(url, { headers: authHeaders() })).status, plain.objects.find((o) => o.kind === "image")?.data.url || "/none");
  out.map = (await objects(map)).objects.map((o) => [o.data.content, o.parent_id === trunk]);
  out.boardsWithSecret = (await call("/whiteboard/", "GET", null, "default")).objects.length;
  await openPrivate();
  for (let i = 0; i < 40 && (await kept()).rows.length; i++) await rest(500);
  await rest(500);
  out.opened = await kept();
  out.draft = await page.evaluate(async (ids) => [...(await Promise.all(ids.map((id) => heldDraft(`note:${id}`)))).map((kept) => kept?.content),
    (await heldFilesKeep.rows.read("draft")).length], [inShed, note]);
  out.secret = (await objects(secret, shed)).objects.map((o) => o.data.content);
  await beside.close();

  // --- nothing is left to send again, and closing asks nothing ---
  await ctx.close();
  await stop();
  await start();
  await open();
  page = await window_();
  await rest(6000);
  out.again = { ...(await kept()), board: (await objects(board)).objects.length };
  await ctx.close();
  await stop();
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch(async (error) => {
  console.error(error.stack || String(error), JSON.stringify(out));
  if (server) server.kill("SIGKILL");
  await ctx?.close().catch(() => {});
  process.exit(1);
});
