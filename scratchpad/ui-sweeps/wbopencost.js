// L-whiteboard-2131: open and wheel-pan cost at 4x CPU (CDP throttle): a 250-topic map and a 300-item board.
// Reports the longest long task during open and the worst wheel-event handling time.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/wbopencost.js
const { openBoard } = require("./wb1005-lib.js");
(async () => {
  const { browser, page } = await openBoard({ title: "opencost" });
  const rate = Number(process.env.RATE || 4);
  const make = (kind) => page.evaluate(async (kind) => {
    if (kind === "map") {
      const md = ["- Root"];
      for (let b = 0; b < 10; b++) { md.push(`  - Branch ${b}`); for (let k = 0; k < 5; k++) { md.push(`    - Kid ${b}.${k}`); for (let l = 0; l < 4; l++) md.push(`      - Leaf ${b}.${k}.${l}`); } }
      const board = await apiJson("/whiteboard/boards/import", { method: "POST", body: JSON.stringify({ format: "markdown", content: md.join("\n"), name: `cost map ${Date.now()}` }) });
      return board.id;
    }
    const board = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `cost board ${Date.now()}`, type: "board" }) });
    for (let i = 0; i < 300; i++) {
      await apiJson("/whiteboard/objects", { method: "POST", body: JSON.stringify({ kind: "text", data: { content: `Item ${i}` }, board_id: board.id, x: (i % 20) * 220, y: Math.floor(i / 20) * 140, z: 1, width: 180, height: 100 }) });
    }
    return board.id;
  }, kind);
  if (process.env.CSS) await page.evaluate((css) => { const sh = new CSSStyleSheet(); sh.replaceSync(css); document.adoptedStyleSheets = [...document.adoptedStyleSheets, sh]; }, process.env.CSS);
  const cdp = await page.context().newCDPSession(page);
  for (const kind of (process.env.KINDS || "map,board").split(",")) {
    const id = await make(kind);
    await page.evaluate(() => { document.getElementById("wb-back-to-boards")?.click(); });
    await page.waitForTimeout(800);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate });
    await page.evaluate(() => { window.__lt = []; new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lt.push(Math.round(e.duration)); }).observe({ entryTypes: ["longtask"] }); });
    const t0 = Date.now();
    await page.evaluate(async (id) => { await openWhiteboardBoard(id); }, id);
    await page.waitForTimeout(2500);
    await page.waitForTimeout(Number(process.env.SETTLE || 0));
    const open = await page.evaluate(() => ({ lt: window.__lt.slice(), objs: document.querySelectorAll("#whiteboard-container .wb-object").length, lines: document.querySelectorAll("#whiteboard-container path.wb-map-edge, #whiteboard-container .wb-map-edges path").length }));
    await page.evaluate(() => { window.__lt = []; });
    const box = await page.evaluate(() => { const r = document.getElementById("whiteboard-container").getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
    await page.mouse.move(box.x, box.y);
    const worst = await page.evaluate(() => new Promise((res) => { // time each wheel handler through to the next frame
      const el = document.getElementById("whiteboard-container"); const r = el.getBoundingClientRect(); const out = [];
      let n = 0;
      const step = () => { const t = performance.now(); el.dispatchEvent(new WheelEvent("wheel", { deltaY: 100, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, ctrlKey: false, bubbles: true, cancelable: true })); requestAnimationFrame(() => { out.push(Math.round(performance.now() - t)); if (++n < 20) setTimeout(step, 30); else res(out); }); };
      step();
    }));
    const wlt = await page.evaluate(() => window.__lt.slice());
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
    console.log(JSON.stringify({ kind, rate, openMs: Date.now() - t0 - 2500, openLongTasks: open.lt, objsInDom: open.objs, linesInDom: open.lines, wheelFrameMs_max: Math.max(...worst), wheelFrameMs_med: worst.sort((a, b) => a - b)[10], wheelLongTasks: wlt, wheelLTsum: wlt.reduce((a, b) => a + b, 0) }));
  }
  await browser.close();
})();
