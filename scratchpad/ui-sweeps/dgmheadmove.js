// L-whiteboard-130: the diagram builder window moves by its head; buttons in the head still click; clamped; no stuck drag.
process.env.BASE ||= "http://127.0.0.1:8781";
const { boot } = require("./lib.js");
let fails = 0;
const check = (ok, what) => { console.log(`${ok ? "PASS" : "FAIL"}  ${what}`); if (!ok) fails++; };
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1280, height: 800 } });
  await page.evaluate(async () => {
    const r = await api("/documents", { method: "POST", body: JSON.stringify({ title: "Head move " + Date.now(), content: "Intro\n\n```mermaid\nflowchart TD\n A-->B\n```\n" }) });
    const doc = await r.json(); switchTab("documents"); await openDocument(doc.id); setDocView("live", { persist: false });
  });
  await page.waitForSelector(".md-mermaid-edit", { timeout: 20000 }); await page.waitForTimeout(1500);
  await page.click(".md-mermaid-edit"); await page.waitForSelector(".dgm-dialog .dgm-picture img"); await page.waitForTimeout(1000);
  const pos = () => page.evaluate(() => { const r = document.querySelector(".dgm-dialog").getBoundingClientRect(); return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width) }; });
  const head = await page.evaluate(() => { const h = document.querySelector(".dgm-dialog > .dialog-head"); const r = h.getBoundingClientRect(); return { x: r.left + 8, y: r.top + r.height / 2, cursor: getComputedStyle(h).cursor }; });
  const a = await pos();
  const ft = [];
  await page.evaluate(() => { window.__ft = []; let l = performance.now(); const f = (t) => { window.__ft.push(t - l); l = t; if (window.__ft.length < 300) requestAnimationFrame(f); }; requestAnimationFrame(f); });
  await page.mouse.move(head.x, head.y); await page.mouse.down(); await page.mouse.move(head.x + 120, head.y + 60, { steps: 20 });
  const mid = await page.evaluate(() => document.querySelector(".dgm-dialog").dataset.moving);
  await page.mouse.up();
  const b = await pos();
  const p95 = await page.evaluate(() => { const a = window.__ft.slice(2).sort((x, y) => x - y); return a[Math.floor(a.length * 0.95)]; });
  console.log(JSON.stringify({ a, b, cursor: head.cursor, p95 }));
  check(b.x - a.x === 120 && b.y - a.y === 60, "the head drags the window by the pointer's travel");
  check(mid === "1" && !(await page.evaluate(() => document.querySelector(".dgm-dialog").dataset.moving)), "one drag at a time, cleared on release");
  check(head.cursor === "grab", "head shows a grab cursor");
  check(p95 < 24, `frame p95 ${Math.round(p95)}ms while moving`);
  // clamp: drag far off-screen leaves the head reachable
  const h2 = await page.evaluate(() => { const r = document.querySelector(".dgm-dialog > .dialog-head").getBoundingClientRect(); return { x: r.left + 8, y: r.top + r.height / 2 }; });
  await page.mouse.move(h2.x, h2.y); await page.mouse.down(); await page.mouse.move(h2.x + 3000, h2.y + 3000, { steps: 5 }); await page.mouse.up();
  const c = await pos();
  check(c.x < 1280 - 30 && c.y < 800 - 30, `clamped inside the window (${c.x},${c.y})`);
  // a head button still clicks (help toggle) and does not move the window
  const before = await pos();
  await page.click(".dgm-dialog .graph-help-toggle");
  check((await page.getAttribute(".dgm-dialog .graph-help-toggle", "aria-expanded")) === "true", "the help button in the head still opens");
  const after = await pos();
  check(before.x === after.x && before.y === after.y, "a button click does not move the window");
  await browser.close(); process.exit(fails ? 1 : 0);
})();
