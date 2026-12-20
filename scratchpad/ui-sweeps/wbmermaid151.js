// L-whiteboard-151: a Mermaid mindmap placed on a board; Copy as Mermaid on a frame.
process.env.BASE ||= "http://127.0.0.1:8781";
const { boot } = require("./lib.js");
let fails = 0;
const check = (ok, what) => { console.log(`${ok ? "PASS" : "FAIL"}  ${what}`); if (!ok) fails++; };
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 800 } });
  await page.click('[data-tab="library"]'); await page.waitForTimeout(700);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.waitForFunction(() => typeof window.initWhiteboard === "function", null, { timeout: 30000 });
  const board = await page.evaluate(async () => { await initWhiteboard(); return apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Mermaid151" }) }); });
  await page.evaluate(async (b) => { await openWhiteboardBoard(b); }, board.id);
  await page.waitForTimeout(1200);
  const kind = await page.evaluate(() => wbMermaidKind("mindmap\n  root((A))\n    B"));
  check(kind === "mindmap", "mindmap is a known kind");
  const n = await page.evaluate(async () => {
    const before = wbState.sketches.length;
    await wbImportMermaid("mindmap\n  root((Trip))\n    Flights\n      Outbound\n    Hotel\n", wbViewCentre());
    await fetchWhiteboardState(); renderWhiteboardNow();
    return { sketches: wbState.sketches.length - before };
  });
  console.log(JSON.stringify(n));
  check(n.sketches === 4 + 3, "4 topics and 3 joining lines placed");
  // frame with two joined boxes
  const res = await page.evaluate(async (b) => {
    const mk = (kind, data, x, y, w, h) => apiJson("/whiteboard/objects", { method: "POST", body: JSON.stringify({ kind, data, board_id: b, x, y, width: w, height: h }) });
    const frame = await mk("frame", { content: "Plan" }, 900, 900, 500, 300);
    const a = await mk("text", { content: "One" }, 920, 960, 100, 60);
    const c = await mk("text", { content: "Two" }, 1100, 960, 100, 60);
    await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({ data: JSON.stringify({ type: "link-straight", sourceId: a.id, sourceKind: "object", targetId: c.id, targetKind: "object", endCap: "arrow" }), x: 0, y: 0, z: 1, board_id: b }) });
    await fetchWhiteboardState(); renderWhiteboardNow();
    let copied = "";
    window.copyToClipboard = async (t) => { copied = t; return true; };
    await wbExportMermaid.frame(wbState.objects.find((o) => o.id === frame.id));
    return copied;
  }, board.id);
  console.log(JSON.stringify(res));
  check(/subgraph f1 \["Plan"\]/.test(res) && /n1 --> n2/.test(res), "frame copied as a subgraph with its connector");
  await browser.close(); process.exit(fails ? 1 : 0);
})();
