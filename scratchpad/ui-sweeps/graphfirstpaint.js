// How many times the Graph's first visit paints the whole map (L-general-3214): on a browser that has
// never seen it (a settle, drawn light), then after a reload, from the places kept for it (at rest).
// The long tasks too (L-graph-2138): how many, their sum, the longest, over the first visit's 10 s. LAYOUT=force by
// default. LOUD=1 prints a line per draw (when, whether the map was showing, what it drew) and each long task.
// Wants a notebook of 2,000 notes or so.
//   BASE=http://127.0.0.1:8791 CPU=4 node scratchpad/ui-sweeps/graphfirstpaint.js
const { boot } = require("./lib.js");

function watch() {
  const log = (window.__draws = []);
  window.__tasks = [];
  new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__tasks.push([Math.round(e.startTime), Math.round(e.duration)]))).observe({ type: "longtask" });
  const P = CanvasRenderingContext2D.prototype;
  const mapped = (ctx) => ctx.canvas.isConnected && ctx.canvas.closest("#tab-graph") && ctx.canvas.width > 400;
  let now = null;
  const wrap = (name, see) => {
    const was = P[name];
    P[name] = function (...a) {
      if (mapped(this)) see(this);
      return was.apply(this, a);
    };
  };
  //: One draw of the page's frame: the first call on the map's canvas in this task.
  const seen = (ctx) => {
    if (now) return;
    now = { t: performance.now(), hidden: ctx.canvas.style.opacity === "0", n: {} };
    log.push(now);
    queueMicrotask(() => (now = null));
  };
  wrap("clearRect", seen);
  for (const name of ["stroke", "fill", "fillText", "drawImage"]) wrap(name, (ctx) => {
    seen(ctx);
    now.n[name] = (now.n[name] || 0) + 1;
    now.ms = Math.round(performance.now() - now.t);
  });
}

async function visit(page, name, wait) {
  await page.evaluate(watch);
  await page.evaluate(() => { window.__at = performance.now(); switchTab("graph"); });
  await page.waitForTimeout(wait);
  const out = await page.evaluate(() => {
    const s = GraphCanvasKit.gcTab;
    return { at: window.__at, draws: window.__draws, tasks: window.__tasks.filter((x) => x[0] > window.__at - 5), notes: s.nodes.length, edges: s.edges.length, names: s.labelsDrawn };
  });
  const whole = out.draws.filter((d) => !d.hidden && (d.n.fill || 0) > 20);
  console.log(`${name}: ${out.notes} notes, ${out.edges} lines, ${out.names} names; whole paints ${whole.length}, at ${whole.map((d) => Math.round(d.t - out.at)).join(", ")} ms; long tasks ${out.tasks.length}, ${out.tasks.reduce((a, x) => a + x[1], 0)} ms, longest ${Math.max(0, ...out.tasks.map((x) => x[1]))}`);
  if (process.env.LOUD) for (const d of out.draws) console.log(`  ${Math.round(d.t - out.at)} ms ${d.hidden ? "hidden" : "shown "} ${d.ms || 0} ms ${JSON.stringify(d.n)}`);
  if (process.env.LOUD) console.log("  tasks", out.tasks.map(([a, b]) => `${Math.round(a - out.at)}+${b}`).join(" "));
}

(async () => {
  const rate = Number(process.env.CPU) || 1;
  const { browser, page } = await boot({ scale: Number(process.env.SCALE) || 1 });
  await page.evaluate((l) => prefs.set("graph-layout", l), process.env.LAYOUT || "force");
  const cdp = await page.context().newCDPSession(page);
  await page.waitForTimeout(3000);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate });
  await visit(page, "first ever", 10000);
  for (let i = 0; i < (Number(process.env.RUNS) || 3); i += 1) {
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
    await page.evaluate(() => switchTab("dashboard"));
    await page.waitForTimeout(800);
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => document.getElementById("lock-overlay")?.classList.contains("hidden") && typeof prefsCache !== "undefined" && prefsCache, null, { timeout: 20000 });
    await page.waitForTimeout(4000);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate });
    await visit(page, `after a reload ${i + 1}`, 5000);
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
