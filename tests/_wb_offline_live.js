// Driver for tests/test_wb_offline_outbox.py (L-whiteboard-109): the board's writes are refused (every non-GET
// /whiteboard/ request aborted, as a dropped server answers them), a pen stroke, a placed shape and a text box's drag
// are made, then a card, a text box (typed into) and a pasted picture are added, the writes are let through again and the server is
// read back.
const { openBoard } = require(process.env.SWEEPS + "/wb1005-lib.js");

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

  refuse = false;
  await ctx.unroute("**/whiteboard/**");
  await ctx.unroute("**/media/upload");
  //: The app learns the server answers again the way it does after a real outage: the banner's poll or the next request.
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  const read = () => page.evaluate(async (b) => (await api(`/whiteboard/?board_id=${b}`)).json(), board.id);
  let state = await read();
  for (let t = 0; t < 40 && (state.sketches.length < 2 || state.nodes.length < 1 || state.objects.length < 3); t++) {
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
  out.after = await page.evaluate(() => ({
    sketches: wbState.sketches.length,
    nodes: wbState.nodes.length,
    objects: wbState.objects.length,
    unsaved: ["sketches", "nodes", "objects"].reduce((n, list) => n + wbState[list].filter((s) => typeof s.id !== "number").length, 0),
    undo: wbStacks.undo.filter((e) => e.action === "create").map((e) => `${e.kind}:${typeof e.id}`),
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
  }));
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
