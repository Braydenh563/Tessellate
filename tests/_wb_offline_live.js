// Driver for tests/test_wb_offline_outbox.py (L-whiteboard-109): the board's writes are refused (every non-GET
// /whiteboard/ request aborted, as a dropped server answers them), a pen stroke, a placed shape and a text box's drag
// are made, then the writes are let through again and the server is read back.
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
  await page.evaluate(async () => { await fetchWhiteboardState(); renderWhiteboardNow(); });
  await page.waitForTimeout(500);
  let refuse = true;
  await ctx.route("**/whiteboard/**", (route) => (refuse && route.request().method() !== "GET" ? route.abort() : route.continue()));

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
  out.offline = await page.evaluate(() => ({
    sketches: wbState.sketches.length,
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
  }));

  refuse = false;
  await ctx.unroute("**/whiteboard/**");
  //: The app learns the server answers again the way it does after a real outage: the banner's poll or the next request.
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  const read = () => page.evaluate(async (b) => (await api(`/whiteboard/?board_id=${b}`)).json(), board.id);
  let state = await read();
  for (let t = 0; t < 40 && state.sketches.length < 2; t++) {
    await page.waitForTimeout(500);
    state = await read();
  }
  await page.waitForTimeout(1500); // a duplicate resend would land here
  state = await read();
  out.server = { sketches: state.sketches.length, textX: state.objects.find((o) => o.id === text.id)?.x };
  out.after = await page.evaluate(() => ({
    sketches: wbState.sketches.length,
    unsaved: wbState.sketches.filter((s) => typeof s.id !== "number").length,
    toasts: [...document.querySelectorAll("#toast-box .toast-msg")].map((t) => t.textContent),
  }));
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
