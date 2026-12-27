// The slowest everyday actions, in one table: real input at CPU=4 on a notebook of 3,000 notes (seed: bench or
// measure-seed.py). Per action, over RUNS turns: `event` is the longest input event, press to the frame that shows it
// (Event Timing); `frame` the longest animation frame; `held` every frame's time over 50 ms, added up.
// TRACE=<part of an action's name> prints where the main thread's time went in its last turn (self time, top 16); JS=1 by function.
// The first turn is a first visit and is printed by itself; the rest are medians.
//   BASE=http://127.0.0.1:8791 CPU=4 RUNS=4 ONLY=notes,doc,board,tabs,menus WHY=1 node scratchpad/ui-sweeps/slowest.js
const { boot } = require("./lib.js");
const CPU = Number(process.env.CPU || 4);
const RUNS = Number(process.env.RUNS || 4);
const ONLY = (process.env.ONLY || "notes,doc,board,tabs,menus").split(",");
const WHY = Boolean(process.env.WHY);
const LONG = "Slowest sweep long note";
const DOC = "Slowest sweep long document";
const BOARD = "Slowest sweep board";
const OBSERVE = () => {
  window.__ev = []; window.__fr = [];
  new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__ev.push({ n: e.name, d: e.duration }); }).observe({ type: "event", durationThreshold: 16 });
  new PerformanceObserver((l) => { for (const f of l.getEntries()) window.__fr.push({ d: f.duration, style: f.startTime + f.duration - f.styleAndLayoutStart,
    s: f.scripts.map((x) => ({ url: x.sourceURL, at: x.sourceCharPosition, ms: Math.round(x.duration), forced: Math.round(x.forcedStyleAndLayoutDuration), by: x.sourceFunctionName || x.invoker })) }); }).observe({ type: "long-animation-frame" });
};
const TRACE = process.env.TRACE || "";
//: Self time per kind of work on the page's main thread, forced style and layout by the function that asked.
function summary(events) {
  const main = events.find((e) => e.name === "thread_name" && e.args?.name === "CrRendererMain" && events.some((x) => x.tid === e.tid && x.pid === e.pid && x.name === "EventDispatch"));
  const on = events.filter((e) => e.ph === "X" && main && e.pid === main.pid && e.tid === main.tid).sort((a, b) => a.ts - b.ts || b.dur - a.dur);
  const sum = {}; const open = [];
  const label = (e) => { const d = e.args?.data || {}; const f = e.args?.beginData?.stackTrace?.[0] || d.stackTrace?.[0];
    if (e.name === "FunctionCall") return `js ${d.functionName || "?"} ${String(d.url || "").split("/").pop().split("?")[0]}`;
    return f ? `${e.name} < ${(e.args?.beginData?.stackTrace || d.stackTrace).slice(0, 3).map((x) => `${x.functionName || "?"}:${x.lineNumber}`).join(" < ")}` : `${e.name}${d.type ? ` ${d.type}` : ""}`; };
  for (const e of on) {
    while (open.length && open.at(-1).end <= e.ts) open.pop();
    const at = { end: e.ts + e.dur, key: label(e) };
    if (open.length) sum[open.at(-1).key] -= e.dur;
    sum[at.key] = (sum[at.key] || 0) + e.dur;
    open.push(at);
  }
  return Object.entries(sum).sort((a, b) => b[1] - a[1]).slice(0, 16).map(([k, v]) => `      ${(v / 1000).toFixed(0).padStart(5)} ms  ${k}`).join("\n");
}
//: The busiest functions of a CPU profile, by the time in them and what they called.
function functions(profile) {
  const byId = new Map(profile.nodes.map((n) => [n.id, { ...n, own: 0 }]));
  profile.samples.forEach((id, i) => { byId.get(id).own += profile.timeDeltas[i] / 1000; });
  const sum = new Map();
  const walk = (node, seen) => {
    const f = node.callFrame;
    const key = `${f.functionName || "(anonymous)"} ${f.url.split("/").pop().split("?")[0]}:${f.lineNumber + 1}:${f.columnNumber + 1}${/bundle/.test(f.url) ? ` ${(f.url.match(/f=([^,&]+)/) || [])[1]}` : ""}`;
    const next = new Set(seen).add(key);
    let all = node.own;
    for (const c of node.children || []) all += walk(byId.get(c), next);
    const at = sum.get(key) || sum.set(key, { own: 0, all: 0 }).get(key);
    at.own += node.own;
    if (!seen.has(key)) at.all += all;
    return all;
  };
  walk(byId.get(profile.nodes[0].id), new Set());
  return [...sum].filter(([k]) => !/^\((root|program|idle)\)/.test(k)).sort((a, b) => b[1].all - a[1].all).slice(0, 28).map(([k, v]) => `      ${v.own.toFixed(0).padStart(5)} ${v.all.toFixed(0).padStart(5)}  ${k}`).join("\n");
}
const median = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
process.on("unhandledRejection", (e) => { console.log("ERROR", e && e.message); process.exit(2); });
(async () => {
  const { browser, page, ctx } = await boot();
  const rest = (ms) => page.waitForTimeout(ms);
  await page.evaluate(OBSERVE);
  const made = await page.evaluate(async ([LONG, DOC, BOARD]) => {
    const post = (p, b) => apiJson(p, { method: "POST", body: JSON.stringify(b) });
    const para = (i) => `## Part ${i}\n\nThe ${i}th walk went past the mill and the *old* orchard, where **three** people were picking pears. `.concat("We counted the trees, wrote the numbers down and went home before the rain came in from the west. ".repeat(6), "\n\n- [ ] buy string\n- a [[link]] to the shed\n\n");
    const text = (n) => Array.from({ length: n }, (_, i) => para(i)).join("");
    const find = (list, key, name) => (Array.isArray(list) ? list : list.items || list.boards || list.documents || []).find((x) => (x[key] ?? x.title) === name);
    let doc = find(await apiJson("/documents").catch(() => []), "title", DOC);
    if (!doc) doc = await post("/documents", { title: DOC, content: text(100) });
    let board = find(await apiJson("/whiteboard/boards").catch(() => []), "name", BOARD);
    if (!board) {
      board = await post("/whiteboard/boards", { name: BOARD });
      for (let i = 0; i < 300; i += 25) await Promise.all(Array.from({ length: 25 }, (_, k) => post("/whiteboard/objects", { kind: "text", data: { content: `Item ${i + k}` }, board_id: board.id, x: ((i + k) % 20) * 200, y: Math.floor((i + k) / 20) * 100, z: 1, width: 180, height: 70 })));
    }
    const newest = await apiJson("/entries?limit=20");
    let note = (newest.items || newest).find((n) => String(n.content).startsWith(LONG));
    if (!note) note = await post("/entries", { content: `${LONG}\n\n${text(30)}` });
    return { doc: doc.id, board: board.id, note: note.id || note.entry?.id };
  }, [LONG, DOC, BOARD]);
  //: lag-watch.js wraps requestAnimationFrame, and every frame's work then carries its name: WHY asks for the caller's.
  if (WHY) await ctx.addInitScript(() => { const own = window.requestAnimationFrame; Object.defineProperty(window, "requestAnimationFrame", { get: () => own, set() {} }); });
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.getElementById("lock-overlay")?.classList.contains("hidden") && !document.documentElement.classList.contains("shell-curtain"), null, { timeout: 60000 });
  await page.evaluate(OBSERVE);
  await rest(5000);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: CPU });
  const table = new Map();
  let run = 0;
  const step = async (name, act, after = 900) => {
    await rest(300);
    await page.evaluate(() => { window.__ev.length = 0; window.__fr.length = 0; });
    const tracing = TRACE && name.includes(TRACE) && run === RUNS - 1;
    if (tracing && process.env.JS) await cdp.send("Profiler.enable").then(() => cdp.send("Profiler.setSamplingInterval", { interval: 200 })).then(() => cdp.send("Profiler.start"));
    else if (tracing) await browser.startTracing(page, { categories: ["devtools.timeline", "disabled-by-default-devtools.timeline.stack", "disabled-by-default-devtools.timeline"] });
    await act();
    await rest(after);
    if (tracing && process.env.JS) console.log(`${name}, functions (own ms, with callees):\n${functions((await cdp.send("Profiler.stop")).profile)}`);
    else if (tracing) console.log(`${name}, traced:\n${summary(JSON.parse(await browser.stopTracing()).traceEvents)}`);
    const got = await page.evaluate(() => ({ ev: window.__ev.splice(0), fr: window.__fr.splice(0) }));
    const top = got.fr.sort((a, b) => b.d - a.d)[0];
    const row = { event: Math.max(0, ...got.ev.filter((e) => !/over|enter|out|leave/.test(e.n)).map((e) => e.d)), frame: Math.round(top?.d || 0), held: Math.round(got.fr.reduce((n, f) => n + f.d - 50, 0)),
      why: top ? { style: Math.round(top.style), s: top.s.sort((a, b) => b.ms - a.ms).slice(0, 3) } : { style: 0, s: [] } };
    if (!table.has(name)) table.set(name, []);
    table.get(name).push(row);
  };
  const tab = (t) => page.click(`#tab-btn-${t}`);
  const type = async (text) => { for (const c of text) { await page.keyboard.press(c === " " ? "Space" : c); await rest(90); } };
  const wheel = async (sel, n = 12, dy = 400) => {
    const b = await page.locator(sel).first().boundingBox();
    await page.mouse.move(b.x + b.width / 2, Math.min(b.y + 300, 700));
    for (let i = 0; i < n; i += 1) { await page.mouse.wheel(0, dy); await rest(60); }
  };
  for (run = 0; run < RUNS; run += 1) {
    if (ONLY.includes("tabs")) for (const t of ["notes", "library", "reminders", "timeline", "graph", "chat", "dashboard"]) await step(`tab: ${t}`, () => tab(t), 1500);
    if (ONLY.includes("notes")) {
      await tab("notes"); await rest(1500);
      await step("notes: scroll the list", () => wheel("#entry-list"));
      await page.evaluate(() => (notesScroller($("entry-list")).scrollTop = 0)); //: the page column scrolls, not the window
      await rest(700);
      await step("notes: search as you type", async () => { await page.click("#note-search"); await type("garden"); });
      await step("notes: clear the search", () => page.keyboard.press("Escape").then(() => page.fill("#note-search", "")));
      await step("notes: open a card's menu", () => page.locator("#entry-list li .menu-wrap > button").first().click());
      await page.keyboard.press("Escape");
      await step("notes: open the long note's form", () => page.evaluate((id) => openNoteEditor(id), made.note), 2000);
      await step("notes: type in the long note", async () => { await page.locator("#entry-list li .cm-content").first().click(); await type("one more line"); });
      await step("notes: close the form", async () => { await page.keyboard.press("Escape"); await rest(400); await page.evaluate(() => [...document.querySelectorAll(".confirm-overlay button")].find((b) => b.textContent.trim() === "Discard")?.click()); });
    }
    if (ONLY.includes("doc")) {
      await tab("library"); await rest(1200);
      await step("document: open the long one", () => page.evaluate((id) => { switchTab("documents"); return openDocument(id); }, made.doc), 2500);
      await step("document: type in it", async () => { await page.locator("#doc-editor .cm-content").first().click(); await type("one more line"); });
      await step("document: scroll it", () => wheel("#doc-editor .cm-content"));
      await step("document: Find, as you type", async () => { await page.keyboard.press("Control+f"); await rest(300); await type("orchard"); });
      await page.keyboard.press("Escape");
      await tab("dashboard"); await rest(600);
    }
    if (ONLY.includes("board")) {
      await tab("library"); await rest(1200);
      await step("board: open", () => page.evaluate(async (id) => { await openWhiteboardBoard(id); }, made.board), 2500);
      const at = await page.evaluate(() => { wbSelectToolRef?.("select"); const c = document.getElementById("whiteboard-container").getBoundingClientRect(); const o = [...document.querySelectorAll("#whiteboard-container .wb-object")].map((e) => e.getBoundingClientRect()).find((r) => r.left > c.left + 220 && r.top > c.top + 150 && r.right < c.right - 300); return o && { x: o.x + o.width / 2, y: o.y + o.height / 2 }; });
      if (!at) console.log("no board object in view");
      else await step("board: drag a box", async () => { await page.mouse.move(at.x, at.y); await page.mouse.down(); for (let i = 1; i < 30; i += 1) { await page.mouse.move(at.x + i * 5, at.y + i * 3); await rest(16); } await page.mouse.up(); });
      await step("board: zoom with the wheel", async () => { await page.keyboard.down("Control"); for (let i = 0; i < 10; i += 1) { await page.mouse.wheel(0, i < 5 ? -120 : 120); await rest(60); } await page.keyboard.up("Control"); });
      await tab("dashboard"); await rest(600);
    }
    if (ONLY.includes("menus")) {
      await tab("dashboard"); await rest(900);
      await step("palette: open", () => page.keyboard.press("Control+k"));
      await step("palette: type", () => type("garden"), 1500);
      await page.keyboard.press("Escape"); await page.keyboard.press("Escape");
      await step("settings: open", () => page.click("#settings-btn"), 1500);
      await step("settings: search", async () => { await page.click("#settings-search"); await type("dark"); });
      await page.fill("#settings-search", ""); await page.keyboard.press("Escape"); await rest(300);
      await page.evaluate(() => { if (!document.getElementById("settings-modal").classList.contains("hidden")) document.getElementById("settings-close")?.click(); });
    }
  }
  const files = new Map();
  //: What a script is, from the file as it was served (the server strips comments, so a position is not one in the source).
  const says = async (w) => {
    const out = [];
    for (const x of w.s) {
      if (x.url && !files.has(x.url)) files.set(x.url, await page.evaluate((u) => fetch(u).then((r) => r.text()), x.url).catch(() => ""));
      const line = (files.get(x.url) || "").slice(Math.max(0, x.at - 60), x.at + 90).replace(/\s+/g, " ");
      out.push(`\n          ${x.ms} ms${x.forced > 4 ? ` (forced ${x.forced})` : ""} ${x.by.slice(0, 40)}: ${line}`);
    }
    return `style+paint ${w.style}${out.join("")}`;
  };
  const rows = [...table].map(([name, r]) => { const rest = r.length > 1 ? r.slice(1) : r; const m = (k) => median(rest.map((x) => x[k])); return { name, first: r[0], event: m("event"), frame: m("frame"), held: m("held"), why: rest.sort((a, b) => b.frame - a.frame)[0].why }; }).sort((a, b) => Math.max(b.event, b.frame) - Math.max(a.event, a.frame));
  console.log(`${"action".padEnd(36)} event frame held | first: event frame held   (ms, ${CPU}x)`);
  for (const r of rows) { console.log(`${r.name.padEnd(36)} ${String(r.event).padStart(5)} ${String(r.frame).padStart(5)} ${String(r.held).padStart(4)} | ${r.first.event} ${r.first.frame} ${r.first.held}`); if (WHY) console.log(`      later: ${await says(r.why)}\n      first: ${await says(r.first.why)}`); }
  await browser.close();
})();
