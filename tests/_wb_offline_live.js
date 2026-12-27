// Driver for tests/test_wb_offline_outbox.py (L-whiteboard-109): the board's writes are refused (every non-GET
// /whiteboard/ request aborted, as a dropped server answers them), a pen stroke, a placed shape and a text box's drag
// are made, then a card, a text box (typed into) and a pasted picture are added; then, with POST /entries refused too, the card
// is cloned (a new note and its card, typed into) and given a mind-map branch (L-whiteboard-118); the writes are let through
// again and the server is read back.
const { openBoard } = require(process.env.SWEEPS + "/wb1005-lib.js");
const { fillLock } = require(process.env.SWEEPS + "/lib.js");

(async () => {
  const { page, browser, ctx, board } = await openBoard({ title: "wb109" });
  const out = { board: board.id };
  const text = await page.evaluate(async (b) => {
    const [x, y] = wbViewCentre(); // in view, clear of the board's top bar
    return apiJson("/whiteboard/objects", {
      method: "POST", body: JSON.stringify({ kind: "text", data: { content: "move me" }, board_id: b, x: Math.round(x) - 300, y: Math.round(y), width: 160, height: 60 }),
    });
  }, board.id);
  out.startX = text.x;
  const note = await page.evaluate(() => apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "a card made offline", tags: [], defer_filing: true }) }));
  await page.evaluate((id) => refreshEntries([id]), note.id);
  await page.evaluate(async () => { await fetchWhiteboardState(); renderWhiteboardNow(); });
  await page.waitForTimeout(500);
  let refuse = true;
  const block = (route) => (refuse && route.request().method() !== "GET" ? route.abort() : route.continue());
  await ctx.route("**/whiteboard/**", block);
  await ctx.route("**/media/upload", block);
  await ctx.route("**/entries", block);

  // A text box dragged 200px right while the writes are refused.
  const el = await page.$(`.wb-object[data-id="${text.id}"]`);
  const box = el && (await el.boundingBox());
  out.dragFound = Boolean(box);
  if (box) {
    await page.evaluate(() => wbSelectToolRef?.("select"));
    await page.mouse.move(box.x + 20, box.y + 10);
    await page.mouse.down();
    for (let i = 1; i <= 10; i++) await page.mouse.move(box.x + 20 + i * 20, box.y + 10);
    await page.mouse.up();
    await page.waitForTimeout(800);
  }
  out.localX = await page.evaluate((id) => wbState.objects.find((o) => o.id === id)?.x, text.id);

  // A shape placed at the centre and a pen stroke drawn by the mouse.
  await page.evaluate(() => wbPlaceShapeAtCentre("rect"));
  await page.waitForTimeout(500);
  await page.evaluate(() => wbSelectToolRef?.("draw"));
  const svg = await (await page.$("#whiteboard-container")).boundingBox();
  await page.mouse.move(svg.x + 200, svg.y + 200);
  await page.mouse.down();
  for (let i = 1; i <= 10; i++) await page.mouse.move(svg.x + 200 + i * 15, svg.y + 200 + i * 6);
  await page.mouse.up();
  await page.waitForTimeout(800);

  // A card for a note and a text box typed into, both while the writes are refused.
  await page.evaluate(async (id) => {
    const [x, y] = wbViewCentre();
    await wbPlaceNote(id, [x + 250, y - 150]);
    wbSelectToolRef?.("select");
  }, note.id);
  await page.waitForTimeout(500);
  await page.evaluate(async () => {
    const [x, y] = wbViewCentre();
    await wbCreateTextBox(x + 250, y + 150);
  });
  await page.waitForTimeout(400);
  await page.keyboard.type("typed offline");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(500);
  // A picture pasted as a file: its upload finds no server either.
  await page.evaluate(() => {
    const png = Uint8Array.from(atob("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFklEQVR42mP8z8DwnwEJMDIwMDAwAAA4ZQX8Z5bWqQAAAABJRU5ErkJggg=="), (c) => c.charCodeAt(0));
    const dt = new DataTransfer();
    dt.items.add(new File([png], "dot.png", { type: "image/png" }));
    document.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true }));
  });
  await page.waitForTimeout(800);
  out.offline = await page.evaluate(() => ({
    nodes: wbState.nodes.length,
    objects: wbState.objects.length,
    unsavedDrawn: document.querySelectorAll("#whiteboard-container .wb-unsaved").length,
    sketches: wbState.sketches.length,
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
  }));

  // The card's clone (typed into while it waits) and a branch off it: each a note first, then its card and a link.
  const first = await page.evaluate(() => wbState.nodes[0]?.id);
  await page.evaluate((id) => { wbSelectToolRef?.("select"); selectWbItem("node", id); }, first);
  await page.evaluate(() => wbCloneConnect("right").catch((e) => { window.wbErr118 = String(e); }));
  await page.waitForTimeout(600);
  out.cloneEditing = await page.evaluate(() => Boolean(document.activeElement?.closest?.(".node-card")));
  if (out.cloneEditing) {
    await page.keyboard.type("clone typed offline");
    await page.evaluate(() => document.activeElement.blur()); // a click away commits, as Enter does
  }
  await page.waitForTimeout(300);
  await page.evaluate((id) => wbMindMapAddChild(id).catch((e) => { window.wbErr118 = String(e); }), first);
  await page.waitForTimeout(600);
  if (await page.evaluate(() => Boolean(document.activeElement?.closest?.(".node-card")))) await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  out.offline2 = await page.evaluate(() => ({
    nodes: wbState.nodes.length,
    sketches: wbState.sketches.length,
    unsavedDrawn: document.querySelectorAll("#whiteboard-container .wb-unsaved").length,
    cardWords: [...document.querySelectorAll("#whiteboard-container .node-card.wb-unsaved .wb-card-content")].map((t) => t.textContent.trim()),
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
    error: window.wbErr118 || null,
  }));

  refuse = false;
  await ctx.unroute("**/whiteboard/**");
  await ctx.unroute("**/media/upload");
  await ctx.unroute("**/entries");
  //: The app learns the server answers again the way it does after a real outage: the banner's poll or the next request.
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  const read = () => page.evaluate(async (b) => (await api(`/whiteboard/?board_id=${b}`)).json(), board.id);
  let state = await read();
  for (let t = 0; t < 40 && (state.sketches.length < 4 || state.nodes.length < 3 || state.objects.length < 3); t++) {
    await page.waitForTimeout(500);
    state = await read();
  }
  await page.waitForTimeout(1500); // a duplicate resend would land here
  state = await read();
  out.server = {
    sketches: state.sketches.length, nodes: state.nodes.length, objects: state.objects.length,
    textX: state.objects.find((o) => o.id === text.id)?.x,
    typed: state.objects.filter((o) => o.kind === "text" && o.id !== text.id).map((o) => o.data?.content),
    pictures: state.objects.filter((o) => o.kind === "image").map((o) => o.data?.url?.slice(0, 7)),
  };
  //: The notes the clone and the branch made, and whether each new card and link names them.
  const notes = await page.evaluate(() => apiJson("/entries?limit=200"));
  const made = notes.filter((n) => n.id !== note.id && /New note|New branch|clone typed offline/.test(n.content || ""));
  out.server.notes = made.map((n) => (n.content || "").trim()).sort();
  const cards = state.nodes.filter((n) => n.entry_id !== note.id);
  out.server.cardsLinked = cards.filter((c) => made.some((n) => n.id === c.entry_id)).length;
  const ids = new Set(state.nodes.map((n) => n.id));
  const links = state.sketches.map((s) => JSON.parse(s.data || "{}")).filter((d) => /^link-/.test(d.type || ""));
  out.server.links = links.length;
  out.server.linksJoined = links.filter((d) => ids.has(d.sourceId) && ids.has(d.targetId) && d.sourceId !== d.targetId).length;
  out.after = await page.evaluate(() => ({
    sketches: wbState.sketches.length,
    nodes: wbState.nodes.length,
    objects: wbState.objects.length,
    unsaved: ["sketches", "nodes", "objects"].reduce((n, list) => n + wbState[list].filter((s) => typeof s.id !== "number").length, 0),
    undo: wbStacks.undo.filter((e) => e.action === "create").map((e) => `${e.kind}:${typeof e.id}`),
    noteSteps: wbStacks.undo.filter((e) => e.action === "batch" && e.entries.some((s) => s.action === "noteMade" && typeof s.entryId === "number")).length,
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
  }));

  // A full disk (503) keeps a change where a refusal (422) takes it off; then the notebook locks under what waits, which
  // loads the page afresh: a text box, and a link to it that names it by its waiting id, are both sent after the password.
  const answer = (status) => ctx.route("**/whiteboard/objects", (route) => (route.request().method() === "GET" ? route.continue()
    : route.fulfill({ status, contentType: "application/json", body: JSON.stringify({ detail: "told so" }) })));
  await answer(503);
  const make = (words) => page.evaluate(([content, b]) => wbInstances.outbox.create("object", { kind: "text", data: { content }, board_id: b, x: 10, y: 10, width: 160, height: 60 }).then((made) => made.id), [words, board.id]);
  await make("refused later");
  out.fullDisk = await page.evaluate(() => wbInstances.outbox.size);
  await ctx.unroute("**/whiteboard/objects");
  await answer(422);
  await page.evaluate(() => wbInstances.outbox.flush());
  out.refused = await page.evaluate(() => [wbInstances.outbox.size, [...document.querySelectorAll("#toast-box .toast-msg")].some((t) => t.textContent.includes("told so"))]);
  await ctx.unroute("**/whiteboard/objects");
  await answer(503);
  await make("through the lock").then((id) => page.evaluate(([from, to, b]) => wbInstances.outbox.createSketch({ data: JSON.stringify({ type: "link-straight", color: "#123456", sourceId: from, sourceKind: "object", targetId: to, targetKind: "object" }), board_id: b, x: 0, y: 0, z: 1 }), [id, text.id, board.id]));
  await page.evaluate(() => { window.beforeLock = true; return api("/auth/lock", { method: "POST", silent: true }).then(() => api("/entries", { silent: true })).catch(() => {}); });
  await page.waitForFunction(() => !window.beforeLock && document.getElementById("lock-password")?.offsetParent, null, { timeout: 30000 });
  await page.waitForTimeout(1500);
  out.atRest = await page.evaluate(() => [...Object.entries(sessionStorage), ...Object.entries(localStorage)].filter((e) => String(e[1]).includes("through the lock")).map((e) => [e[0], String(e[1]).slice(0, 300)]));
  await ctx.unroute("**/whiteboard/objects");
  await fillLock(page);
  for (let t = 0; t < 40; t++) {
    await page.waitForTimeout(500);
    state = await read().catch(() => state);
    if (state.objects.some((o) => o.data?.content === "through the lock") && state.sketches.some((s) => /#123456/.test(s.data))) break;
  }
  const words = state.objects.filter((o) => /through the lock|refused later/.test(o.data?.content || ""));
  out.throughLock = { words: words.map((o) => o.data.content), links: state.sketches.map((s) => JSON.parse(s.data || "{}")).filter((d) => d.color === "#123456").map((d) => d.sourceId === words[0]?.id && d.targetId === text.id) };
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
