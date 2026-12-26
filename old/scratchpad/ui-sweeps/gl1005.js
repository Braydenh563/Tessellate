// gl1005.js: 2 sweeps of one surface in one file (the scratchpad cap, tests/test_scratchpad_size.py).
// PART picks one: chathead (was gl1005.js PART=chathead), graphclick (was gl1005.js PART=graphclick). With no PART the first runs. Each part is the old file, unchanged.
const PART = process.env.PART || 'chathead';
if (!['chathead', 'graphclick'].includes(PART)) throw new Error('PART must be one of chathead, graphclick');

if (PART === 'chathead') {
// gl1005: INBOX 578, "this section in the chat sidebar looks awkward". The
// Chats sidebar head beside the Notes one: one row, one centre line, every
// control the same height as its neighbours, nothing filled, nothing past the
// card's edge, at the sidebar's narrowest and widest.
//   BASE=http://127.0.0.1:8861 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//   [VIEWPORT=390x844] [THEME=dark] node gl1005.js PART=chathead
const { boot, OUT } = require("./lib.js");
const [W, H] = (process.env.VIEWPORT || "1440x900").split("x").map(Number);
const phone = W < 600;
(async () => {
  const { page, browser } = await boot({ viewport: { width: W, height: H }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.message || e)));
  const measure = (sidebarId) =>
    page.evaluate((id) => {
      const aside = document.getElementById(id);
      const head = aside.querySelector(".sidebar-head");
      const box = (el) => {
        if (!el || !el.checkVisibility?.()) return null;
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) return null;
        return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), h: Math.round(r.height), cy: Math.round((r.top + r.height / 2) * 2) / 2 };
      };
      const a = aside.getBoundingClientRect();
      const parts = {
        title: box(head.querySelector("h2")),
        toggle: box(aside.querySelector(":scope > .sidebar-collapse-toggle")),
      };
      for (const el of head.querySelectorAll("button, .select-shell, select")) {
        if (el.closest(".select-shell") && el.tagName !== "DIV" && !el.classList.contains("select-shell")) continue;
        const b = box(el);
        if (b) parts[el.id || el.className.split(" ")[0]] = b;
      }
      const filled = [...aside.querySelectorAll("button:not(.ghost):not(.sidebar-collapse-toggle):not(.select-opener):not(.conv-item)")].filter((b) => b.checkVisibility?.() && getComputedStyle(b).backgroundColor !== "rgba(0, 0, 0, 0)" && !b.closest("#conversation-list"));
      const under = head.nextElementSibling;
      const centres = Object.values(parts).filter(Boolean).map((p) => p.cy);
      const controls = Object.entries(parts).filter(([k, p]) => p && k !== "title");
      const overflow = Object.values(parts).filter(Boolean).filter((p) => p.l < a.left - 0.5 || p.r > a.right + 0.5);
      const sorted = Object.values(parts).filter(Boolean).sort((p, q) => p.l - q.l);
      let overlaps = 0;
      for (let i = 1; i < sorted.length; i++) if (sorted[i].l < sorted[i - 1].r - 0.5 && Math.abs(sorted[i].cy - sorted[i - 1].cy) < 10) overlaps++;
      return {
        width: Math.round(a.width),
        parts,
        rows: new Set(centres.map((c) => Math.round(c / 6))).size,
        centreSpread: centres.length ? Math.max(...centres) - Math.min(...centres) : 0,
        heights: [...new Set(controls.map(([, p]) => p.h))],
        filled: filled.map((b) => b.id || b.className),
        overflow: overflow.length,
        overlaps,
        headScroll: head.scrollWidth - head.clientWidth,
        titleClipped: (() => {
          const h = head.querySelector("h2");
          const r = document.createRange();
          r.selectNodeContents(h);
          return Math.round(r.getBoundingClientRect().width - h.getBoundingClientRect().width) > 0 || h.scrollWidth > h.clientWidth;
        })(),
        nextIs: under ? under.id || under.className : null,
      };
    }, sidebarId);
  const out = {};
  if (!phone) {
    await page.evaluate(() => document.getElementById("tab-btn-notes")?.click());
    await page.waitForTimeout(800);
    out.notes = await measure("sidebar");
  }
  await page.evaluate(() => document.getElementById("tab-btn-chat")?.click());
  await page.waitForTimeout(1200);
  if (phone) {
    // Below 600 the sidebar is a sheet opened from the dock's leading button.
    await page.evaluate(() => document.querySelector("#tab-chat .dock-nav, #chat-sidebar .sidebar-collapse-toggle")?.click());
    await page.waitForTimeout(600);
  }
  out.chat = await measure("chat-sidebar");
  await page.screenshot({ path: `${OUT}/gl1005-chathead-${W}-${process.env.THEME || "light"}.png`, clip: { x: 0, y: 0, width: Math.min(W, 700), height: 260 } });
  if (!phone) {
    for (const width of [170, 200, 216, 230, 520]) {
      await page.evaluate((w) => {
        const aside = document.getElementById("chat-sidebar");
        applySidebarWidth(aside, w, { remember: false });
      }, width);
      await page.waitForTimeout(400);
      out[`chat@${width}`] = await measure("chat-sidebar");
      await page.screenshot({ path: `${OUT}/gl1005-chathead-${W}-${process.env.THEME || "light"}-${width}.png`, clip: { x: 0, y: 0, width: 700, height: 260 } });
    }
  }
  // The sort still works from the head: pick Name in the menu and read the stored view.
  out.sortWorks = await page.evaluate(async () => {
    document.querySelector("#chat-sidebar-view .kebab-opener").click();
    const row = [...document.querySelectorAll("#chat-sidebar-view .menu-item")].find((b) => /Name/.test(b.textContent));
    row.click();
    await new Promise((r) => setTimeout(r, 400));
    const ok = (await (await fetch("/conversations/view")).json()).sort === "name";
    await fetch("/conversations/view", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sort: "recent" }) });
    return ok;
  });
  const bad = [];
  for (const [k, m] of Object.entries(out)) {
    if (typeof m !== "object") continue;
    if (m.rows > 1) bad.push(`${k}: ${m.rows} rows`);
    if (m.centreSpread > 1) bad.push(`${k}: centres ${m.centreSpread}px apart`);
    if (m.heights.length > 1) bad.push(`${k}: heights ${m.heights}`);
    if (m.titleClipped) bad.push(`${k}: title clipped`);
    if (m.filled.length) bad.push(`${k}: filled ${m.filled}`);
    if (m.overflow || m.overlaps || m.headScroll > 0) bad.push(`${k}: overflow ${m.overflow} overlaps ${m.overlaps} scroll ${m.headScroll}`);
  }
  if (!out.sortWorks) bad.push("sort");
  // The sort lives in the head now: the row under the head is the list.
  for (const k of Object.keys(out).filter((k) => k.startsWith("chat"))) {
    //: Or the list's own search field above it (index.html #chat-sidebar-search).
    if (!["conversation-list", "search-field chat-sidebar-search"].includes(out[k].nextIs)) bad.push(`${k}: under the head is ${out[k].nextIs}`);
  }
  console.log(JSON.stringify({ viewport: `${W}x${H}`, theme: process.env.THEME || "light", ...out, errors }));
  console.log(bad.length || errors.length ? `FAIL ${bad.join("; ")}` : "PASS");
  await browser.close();
})();
}

if (PART === 'graphclick') {
// gl1005: INBOX 587, "when I click nodes on the graph, it moves the graph
// slightly??". Waits for the force layout to end, then clicks ten notes the
// way a person does (press and release on the spot) and measures, after each,
// how far the view and every note on the map moved. A click must move nothing:
// the view transform and every node within 0.5px. Then one real drag (8px),
// which must still move the node.
//   BASE=http://127.0.0.1:8861 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//   [VIEWPORT=390x844] [THEME=dark] node gl1005.js PART=graphclick
const { boot } = require("./lib.js");
const [W, H] = (process.env.VIEWPORT || "1440x900").split("x").map(Number);
const phone = W < 600;
(async () => {
  const { page, browser } = await boot({ viewport: { width: W, height: H }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.message || e)));
  await page.evaluate(() => localStorage.setItem("graph-layout", "force"));
  await page.evaluate(() => document.getElementById("tab-btn-graph")?.click());
  await page.waitForFunction(() => window.__graphDebug && window.__graphDebug.nodes > 0, null, { timeout: 60000 });
  // The layout has ended when the worker stops sending ticks.
  for (let i = 0; i < 40; i++) {
    const t0 = await page.evaluate(() => window.__graphDebug.ticks);
    await page.waitForTimeout(1000);
    if ((await page.evaluate(() => window.__graphDebug.ticks)) === t0) break;
  }
  const snap = () =>
    page.evaluate(() => {
      const t = window.__graphDebug.transform;
      const rect = document.getElementById("graph-canvas").getBoundingClientRect();
      return {
        t: [t.x, t.y, t.k],
        rect: [rect.left, rect.top],
        nodes: graphNodesRef.filter((n) => Number.isFinite(n.x)).map((n) => [n.id, n.x, n.y]),
      };
    });
  const screenOf = (s, id) => {
    const n = s.nodes.find((m) => m[0] === id);
    return [s.rect[0] + s.t[0] + n[1] * s.t[2], s.rect[1] + s.t[1] + n[2] * s.t[2]];
  };
  const moved = (a, b, except) => {
    const mb = new Map(b.nodes.map(([id, x, y]) => [id, [x, y]]));
    let worst = 0;
    for (const [id, x, y] of a.nodes) {
      if (id === except || !mb.has(id)) continue;
      const [x2, y2] = mb.get(id);
      worst = Math.max(worst, Math.hypot(x2 - x, y2 - y) * a.t[2]);
    }
    return Math.round(worst * 100) / 100;
  };
  //: The settled fit lands after the last tick (measured: 56px and k 1.26 to 1.34
  //: with no click), so the view must also hold still for 1.5s before any click.
  for (let i = 0, last = null; i < 20; i++) {
    const t = JSON.stringify((await snap()).t);
    if (t === last) break;
    last = t;
    await page.waitForTimeout(1500);
  }
  const first = await snap();
  // Ten notes inside the visible canvas, away from its edges.
  const box = await page.evaluate(() => {
    const r = document.getElementById("graph-canvas").getBoundingClientRect();
    return [r.left, r.top, r.right, r.bottom];
  });
  const picks = first.nodes
    .map((n) => [n[0], screenOf(first, n[0])])
    .filter(([, [x, y]]) => x > box[0] + 40 && x < box[2] - 40 && y > box[1] + 60 && y < box[3] - 60)
    .filter(([id]) => /^\d+$/.test(String(id)))
    .slice(0, 10);
  const clicks = [];
  for (const [id] of picks) {
    const before = await snap();
    const [x, y] = screenOf(before, id);
    if (phone) await page.touchscreen.tap(x, y);
    else await page.mouse.click(x, y);
    await page.waitForTimeout(1500);
    const after = await snap();
    const popup = await page.evaluate(() => !document.getElementById("graph-popup").classList.contains("hidden"));
    const view = Math.max(...after.t.map((v, i) => Math.abs(v - before.t[i]) * (i === 2 ? 100 : 1)));
    clicks.push({ id, view: Math.round(view * 100) / 100, others: moved(before, after, id), self: moved({ ...before, nodes: before.nodes.filter((n) => n[0] === id) }, after, null), popup });
    await page.keyboard.press("Escape");
    await page.waitForTimeout(400);
  }
  // A real drag still moves the note in hand.
  const before = await snap();
  const [dx, dy] = screenOf(before, picks[0][0]);
  await page.mouse.move(dx, dy);
  await page.mouse.down();
  for (let i = 1; i <= 8; i++) await page.mouse.move(dx + i * 5, dy + i * 3);
  await page.waitForTimeout(200);
  const after = await snap();
  await page.mouse.up();
  const n0 = before.nodes.find((n) => n[0] === picks[0][0]);
  const n1 = after.nodes.find((n) => n[0] === picks[0][0]);
  const dragMoved = Math.round(Math.hypot(n1[1] - n0[1], n1[2] - n0[2]) * before.t[2]);
  const worst = Math.max(...clicks.map((c) => Math.max(c.view, c.others, c.self)));
  console.log(JSON.stringify({ viewport: `${W}x${H}`, theme: process.env.THEME || "light", clicks: clicks.length, worst, clicksDetail: clicks, dragMoved, errors }));
  console.log(clicks.length >= 5 && worst <= 0.5 && clicks.every((c) => c.popup) && dragMoved >= 20 && !errors.length ? "PASS" : "FAIL");
  await browser.close();
})();
}
