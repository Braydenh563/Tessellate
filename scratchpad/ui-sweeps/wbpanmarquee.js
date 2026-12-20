// L-whiteboard-134: mouse drag on empty canvas = marquee (no pan); wheel, middle-drag and Space+drag pan;
// touch: one finger pans, long-press then drag draws the marquee. Frame times measured.
//   BASE=http://127.0.0.1:8781 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/wbpanmarquee.js
const { boot } = require("./lib.js");
let fails = 0;
const check = (ok, what) => { console.log(`${ok ? "PASS" : "FAIL"}  ${what}`); if (!ok) fails++; };
(async () => {
  const { browser, page, context } = await boot({ viewport: { width: 900, height: 800 }, hasTouch: true });
  await page.click('[data-tab="library"]'); await page.waitForTimeout(700);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]');
  await page.waitForFunction(() => typeof window.initWhiteboard === "function", null, { timeout: 30000 });
  const board = await page.evaluate(async () => { await initWhiteboard(); return apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Pan marquee" }) }); });
  await page.evaluate(async (b) => { await openWhiteboardBoard(b); }, board.id);
  await page.waitForTimeout(1200);
  await page.evaluate(async (b) => {
    for (const [x, y] of [[60, 60], [200, 80]]) await apiJson("/whiteboard/objects", { method: "POST", body: JSON.stringify({ kind: "text", data: { content: "T", bg: "#fff4a3" }, board_id: b, x, y, w: 100, h: 60 }) });
    await fetchWhiteboardState(); renderWhiteboardNow();
  }, board.id);
  await page.waitForTimeout(800);
  const view = () => page.evaluate(() => { const t = d3.zoomTransform(wbInstances.container()); return `${t.x.toFixed(1)},${t.y.toFixed(1)},${t.k.toFixed(3)}`; });
  const box = await page.evaluate(() => { const r = wbInstances.layer("wb-html-layer").parentElement.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; });
  const sx = box.x + box.w * 0.6, sy = box.y + box.h * 0.6;
  // mouse drag: marquee, no pan
  const v0 = await view();
  await page.mouse.move(sx, sy); await page.mouse.down(); await page.mouse.move(sx - 120, sy - 90, { steps: 8 });
  const marq = await page.evaluate(() => !!document.querySelector(".wb-marquee"));
  await page.mouse.up();
  check(marq, "mouse drag on empty canvas draws a marquee");
  check((await view()) === v0, "mouse drag on empty canvas does not pan");
  // wheel pan (trackpad two-finger: small deltaX/deltaY with no ctrl)
  const frames = async (fn) => { await page.evaluate(() => { window.__ft = []; let l = performance.now(); const f = (t) => { window.__ft.push(t - l); l = t; if (window.__ft.length < 400) requestAnimationFrame(f); }; requestAnimationFrame(f); }); await fn(); await page.waitForTimeout(200); return page.evaluate(() => { const a = window.__ft.slice(2).sort((x, y) => x - y); return { n: a.length, p95: a[Math.floor(a.length * 0.95)], max: a[a.length - 1] }; }); };
  const v1 = await view(); console.log("v0", v0, "v1", v1);
  const wf = await frames(async () => { await page.mouse.move(sx, sy); for (let i = 0; i < 30; i++) { await page.mouse.wheel(20, 20); await page.waitForTimeout(8); } });
  console.log("wheel", JSON.stringify(wf)); check((await view()) !== v1, "wheel pans");
  check(wf.p95 < 24, `wheel pan frame p95 ${Math.round(wf.p95)}ms`);
  // Space+drag pan
  const v2 = await view();
  await page.keyboard.down("Space");
  const df = await frames(async () => { await page.mouse.move(sx, sy); await page.mouse.down(); await page.mouse.move(sx + 100, sy + 80, { steps: 30 }); await page.mouse.up(); });
  await page.keyboard.up("Space");
  console.log("space-drag", JSON.stringify(df));
  check((await view()) !== v2, "Space+drag pans");
  check(df.p95 < 24, `drag pan frame p95 ${Math.round(df.p95)}ms`);
  // middle drag
  const v3 = await view();
  await page.mouse.move(sx, sy); await page.mouse.down({ button: "middle" }); await page.mouse.move(sx - 60, sy - 40, { steps: 6 }); await page.mouse.up({ button: "middle" });
  check((await view()) !== v3, "middle-drag pans");
  // touch
  const cdp = await page.context().newCDPSession(page);
  const touch = (type, pts) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: pts.map(([x, y], id) => ({ x, y, id })) });
  const v4 = await view();
  await touch("touchStart", [[sx, sy]]);
  for (let i = 1; i <= 8; i++) await touch("touchMove", [[sx - i * 10, sy]]);
  const pm = await page.evaluate(() => !!document.querySelector(".wb-marquee"));
  await touch("touchEnd", []); await page.waitForTimeout(300);
  check((await view()) !== v4 && !pm, "touch one-finger drag pans, no marquee");
  const v5 = await view();
  await touch("touchStart", [[sx, sy]]); await page.waitForTimeout(600);
  for (let i = 1; i <= 8; i++) await touch("touchMove", [[sx - i * 15, sy - i * 10]]);
  await page.waitForTimeout(100);
  const lm = await page.evaluate(() => !!document.querySelector(".wb-marquee"));
  await touch("touchEnd", []); await page.waitForTimeout(300);
  check(lm, "touch long-press then drag draws the marquee");
  check((await view()) === v5, "touch long-press drag does not pan");
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
