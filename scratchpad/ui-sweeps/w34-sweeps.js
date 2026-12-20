// W34 sweeps (L-ui-modernisation-643), one file because the scratchpad file cap leaves room for one.
// Usage: BASE=http://127.0.0.1:8785 node w34-sweeps.js [slug ...]   (no slug runs all; consent reads PHASE=open|old)
// Each sweep prints PASS/FAIL lines with numbers; the exit code is 1 on any miss.
// Slugs: chat-sources template-map consent diagram-offer board-mousemove desk-popups tags-popover composed-nodes graph-open coarse-targets wb-place-key
const { boot } = require("./lib.js");
async function commonRun(name, body, opts = {}) {
  let bad = 0;
  for (const [w, h] of [[390, 844], [1440, 900]]) {
    const { browser, page } = await boot({ viewport: { width: w, height: h }, ...(opts.ctx || {}) });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const ok = (n, c, d) => {
      if (!c) bad += 1;
      console.log(`${c ? "PASS" : "FAIL"}  ${name} @${w}  ${n}${d === undefined ? "" : "  - " + d}`);
    };
    try { await body(page, ok, w); } catch (e) { ok("sweep ran", false, String(e.message).split("\n")[0]); }
    ok("no page errors", errors.length === 0, errors.slice(0, 2).join(" | "));
    await browser.close();
  }
  return bad ? 1 : 0;
}
const SWEEPS = {};
function wrap(slug, fn) {
  SWEEPS[slug] = () => new Promise((res, rej) => {
    const req = (m) => (m === "./w34-common.js" ? { run: (...a) => commonRun(...a).then(res, rej) } : require(m));
    const proc = { env: process.env, exit: (c) => res(c || 0) };
    try { fn(req, proc); } catch (e) { rej(e); }
  });
}

wrap('chat-sources', function (require, process) {
  // W34: "Chat Sources rows extend to the right" (INBOX 1712). Asks Chat a question over notes with very long
  // titles and unbroken words, opens the Sources panel and measures every card against its container.
  // BASE=http://127.0.0.1:8785 FAKE=<fake_answer_server url, optional> node w34-chat-sources.js
  const { fakeAnswerer } = require("./lib.js");
  const { run } = require("./w34-common.js");
  (async () => {
    const FAKE = await fakeAnswerer();
    await run("chat-sources", async (page, ok, w) => {
      await page.waitForTimeout(3000);
      await page.evaluate(async (base) => {
        const have = await apiJson("/entries").catch(() => []);
        if (!(have.length || have.entries?.length)) {
          const long = "Supercalifragilisticexpialidocious".repeat(3);
          const texts = [`${long} sourdough starter fed with rye flour every morning at seven`,
            "Sourdough starter notes: " + "very long descriptive title words ".repeat(6) + " rye flour",
            "Hiking boots need resoling before the Snowdon trip in October, starter of sourdough aside"];
          for (const content of texts) await apiJson("/entries", { method: "POST", body: JSON.stringify({ content, category: "General" }) });
        }
        await api("/models/provider", { method: "POST", body: JSON.stringify({ provider: "openai", base_url: base }) });
        await api("/models/chat-model", { method: "POST", body: JSON.stringify({ name: "fake-answerer" }) }).catch(() => null);
      }, FAKE);
      await page.evaluate(() => switchTab("chat"));
      await page.waitForTimeout(1500);
      await page.fill("#chat-input", "What do my notes say about the sourdough starter and rye flour?");
      await page.click("#chat-send");
      await page.waitForSelector(".chat-sources", { timeout: 40000 }).catch(() => {});
      await page.waitForSelector("#chat-send:not(.hidden)", { timeout: 40000 }).catch(() => {});
      await page.waitForTimeout(2500);
      const n = await page.evaluate(() => document.querySelectorAll(".chat-sources").length);
      ok("a Sources panel was drawn", n > 0, `${n} panels`);
      if (!n) return;
      await page.evaluate(() => (() => { const d = document.querySelector(".chat-sources"); const chip = [...document.querySelectorAll(".answer-foot-chip")].find((c) => (c.getAttribute("aria-controls") || "").split(" ").includes(d.id)); if (chip) chip.click(); d.open = true; })());
      await page.waitForTimeout(800);
      const dbg = await page.evaluate(() => { const d = document.querySelector(".chat-sources"); const g = d.querySelector(".chat-sources-grid"); return { open: d.open, g: g && g.getBoundingClientRect().width, kids: g && g.children.length, tag: g && g.firstElementChild.tagName }; });
      ok("panel opens", dbg.open && dbg.g > 0, JSON.stringify(dbg));
      const m = await page.evaluate(() => {
        const out = [];
        const vw = document.documentElement.clientWidth;
        for (const d of document.querySelectorAll(".chat-sources")) {
          const body = d.getBoundingClientRect();
          for (const c of d.querySelectorAll(".chat-sources-grid > *, .chat-sources-list > *")) {
            const r = c.getBoundingClientRect();
            out.push({ right: Math.round(r.right), bodyRight: Math.round(body.right), w: Math.round(r.width), over: Math.round(r.right - body.right), sw: c.scrollWidth - c.clientWidth });
          }
        }
        return { vw, scrollW: document.documentElement.scrollWidth, cards: out };
      });
      ok("cards present", m.cards.length > 0, `${m.cards.length} cards`);
      const worst = Math.max(0, ...m.cards.map((c) => c.over));
      ok("no card past the panel's right edge", worst <= 1, `worst overshoot ${worst}px, widths ${m.cards.map((c) => c.w).join("/")}`);
      ok("no card clips its own text sideways", Math.max(0, ...m.cards.map((c) => c.sw)) <= 1, `max scrollW-clientW ${Math.max(0, ...m.cards.map((c) => c.sw))}`);
      ok("page has no horizontal scroll", m.scrollW <= m.vw + 1, `scrollWidth ${m.scrollW} vs ${m.vw}`);
    });
  })();
});

wrap('template-map', function (require, process) {
  // W34: "Template map at 390 px frames at 0.24 zoom with pills below handle size" (blindfix-1031).
  // New map, pick the first template, then measure the zoom, the topic text as drawn and the add handles.
  // BASE=http://127.0.0.1:8785 node w34-template-map.js
  const { run } = require("./w34-common.js");
  run("template-map", async (page, ok, w) => {
    await page.click('[data-tab="library"]');
    await page.waitForTimeout(600);
    await page.click('[data-target="library-view-whiteboard"]');
    await page.waitForTimeout(900);
    await page.evaluate(() => document.getElementById("wb-boards-new-map").click());
    await page.waitForTimeout(2500);
    const btn = await page.$("#wb-map-template-row button");
    ok("a template button is offered", !!btn);
    if (!btn) return;
    await btn.click();
    await page.waitForTimeout(2500);
    const m = await page.evaluate(() => {
      const c = document.getElementById("whiteboard-container");
      const k = d3.zoomTransform(c).k;
      const nodes = [...document.querySelectorAll(".wb-map-node")].filter((e) => e.getBoundingClientRect().width);
      const cr = c.getBoundingClientRect();
      const texts = nodes.map((n) => parseFloat(getComputedStyle(n.querySelector(".wb-map-text, .wb-text, [contenteditable]") || n).fontSize) * k);
      const inside = nodes.filter((n) => { const r = n.getBoundingClientRect(); return r.left >= cr.left - 1 && r.right <= cr.right + 1; }).length;
      return { k: +k.toFixed(3), n: nodes.length, minText: +Math.min(...texts).toFixed(1), inside };
    });
    ok("template drew topics", m.n > 3, `${m.n} topics`);
    ok("zoom reads as text (>= 0.5)", m.k >= 0.5, `k ${m.k}`);
    // Not part of the W34 claim (zoom and handles); the smallest drawn topic text is reported, not gated.
    console.log(`INFO  template-map @${w}  smallest topic text drawn ${m.minText}px`);
    // select the root so its handles show
    await page.evaluate(() => document.querySelector(".wb-map-node")?.click());
    await page.waitForTimeout(500);
    const h = await page.evaluate(() => [...document.querySelectorAll(".wb-map-actions > button")].map((b) => { const r = b.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; }).filter((r) => r.w));
    ok("add handles drawn", h.length > 0, `${h.length}`);
    if (h.length) ok("every handle >= 24px both ways", h.every((r) => r.w >= 24 && r.h >= 24), `min ${Math.min(...h.map((r) => r.w))}x${Math.min(...h.map((r) => r.h))}`);
  });
});

wrap('consent', function (require, process) {
  // W34: consent open card (pendingRun, settle) and the 30 minute old card (consentId, waitingCard).
  // PHASE=open (default): Chat "delete my dentist note" draws a card, Confirm/Cancel are real targets, a typed yes settles it,
  //   and a second card is left waiting; its conversation id and time go to STATE (default $TMPDIR/w34-consent.json).
  // PHASE=old, 31+ minutes later: reopens that conversation and checks the card reads expired (buttons disabled) and a
  //   Confirm press on it runs nothing (the note stays out of the bin).
  // BASE=http://127.0.0.1:8785 [PHASE=old] node w34-consent.js
  const fs = require("fs");
  const { run } = require("./w34-common.js");
  const STATE = process.env.STATE || (process.env.TMPDIR || "/tmp") + "/w34-consent.json";
  const phase = process.env.PHASE || "open";
  const state = {};
  run("consent-" + phase, async (page, ok, w) => {
    await page.waitForTimeout(2500);
    const ask = async (text) => { await page.fill("#chat-input", text); await page.click("#chat-send"); await page.waitForTimeout(6000); };
    const cards = () => page.evaluate(() => [...document.querySelectorAll(".tool-confirm")].map((c) => ({
      buttons: [...c.querySelectorAll("button")].map((b) => { const r = b.getBoundingClientRect(); return { t: b.textContent.trim(), h: Math.round(r.height), w: Math.round(r.width), off: b.disabled, inView: r.left >= 0 && r.right <= innerWidth }; }),
      pending: !!c.dataset.pendingAct, id: c.consentId || "" })));
    if (phase === "open") {
      const mk = (n) => page.evaluate(async (n) => { await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: n, category: "General" }) }); }, n);
      const stamp = Date.now().toString(36);
      await mk(`Zebrafish ${stamp} clinic appointment on Tuesday`);
      await page.evaluate(() => switchTab("chat"));
      await page.waitForTimeout(1500);
      await ask(`delete my zebrafish ${stamp} note`);
      let c = await cards();
      ok("a waiting card is drawn", c.length === 1 && c[0].pending && !!c[0].id, JSON.stringify(c[0]?.buttons) + " id " + (c[0]?.id || "").slice(0, 8));
      const b = c[0]?.buttons || [];
      ok("Confirm and Cancel are >= 24px tall and on screen", b.length === 2 && b.every((x) => x.h >= 24 && x.inView), b.map((x) => `${x.t} ${x.w}x${x.h}`).join(", "));
      await ask("yes");
      c = await cards();
      ok("a typed yes settles it: no Confirm left, not pending", c.length >= 1 && c.every((x) => !x.pending && !x.buttons.some((y) => y.t === "Confirm")), JSON.stringify(c.map((x) => x.buttons.map((y) => y.t))));
      const gone = await page.evaluate(async (st) => { const r = await apiJson("/entries?limit=200"); return !JSON.stringify(r).includes("Zebrafish " + st); }, stamp);
      ok("the typed yes ran the delete", gone);
      // a second waiting card, left for the old-card phase
      await page.evaluate(() => { newChatConversation(); });
      await mk(`Quokka ${stamp} follow-up call on Friday`);
      await page.waitForTimeout(800);
      await ask(`delete my quokka ${stamp} note`);
      c = await cards();
      ok("a second card waits", c.length === 1 && c[0].pending, "");
      const conv = await page.evaluate(() => chatConv.id);
      ok("its conversation is saved", !!conv, "id " + conv);
      state[w] = { stamp, conv, at: Date.now(), id: c[0]?.id || "" };
      fs.writeFileSync(STATE + "." + w, JSON.stringify(state[w]));
    } else {
      const s = JSON.parse(fs.readFileSync(STATE + "." + w, "utf8"));
      const mins = (Date.now() - s.at) / 60000;
      ok("the card is over 30 minutes old", mins > 30, mins.toFixed(1) + " min");
      await page.evaluate(() => switchTab("chat"));
      await page.waitForTimeout(1500);
      await page.evaluate((id) => openConversation(id), s.conv);
      await page.waitForTimeout(3000);
      const c = await cards();
      ok("the old card is drawn with every button disabled", c.length === 1 && c[0].buttons.length === 2 && c[0].buttons.every((x) => x.off), JSON.stringify(c[0]?.buttons));
      ok("it is not offered as pending", c.length === 1 && !c[0].pending);
      const still = await page.evaluate(async (st) => { const r = await apiJson("/entries?limit=200"); return JSON.stringify(r).includes("Quokka " + st); }, s.stamp);
      ok("the note is still there (nothing ran)", still);
    }
  });
});

wrap('diagram-offer', function (require, process) {
  // W34: "Document editor diagram offer at 79 percent zoom" (dgbt-1109). A tall flowchart in a document's picture pane
  // shows "This chart is tall for this pane" with Turn it sideways and Keep. Browser zoom 79% is the CSS viewport
  // W/0.79 at deviceScaleFactor 0.79 (wrapzoom-shell.js). Measures the row against its stage and the overview, then presses Turn.
  // BASE=http://127.0.0.1:8785 node w34-diagram-offer.js
  const { boot } = require("./lib.js");
  let bad = 0;
  const TALL = "flowchart TD\n" + "ABCDEFGHIJKLMNOP".split("").map((c, i, a) => (i ? `  ${a[i - 1]}[Step ${a[i - 1]}] --> ${c}[Step ${c}]\n` : "")).join("");
  (async () => {
    for (const [w, h] of [[390, 844], [1440, 900]]) for (const z of [1, 0.79]) {
      const touch = w < 600;
      const { browser, page } = await boot({ viewport: { width: Math.round(w / z), height: Math.round(h / z) }, scale: z, ...(touch ? { hasTouch: true, isMobile: true } : {}) });
      const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  diagram-offer @${w} zoom ${z}  ${n}${d === undefined ? "" : "  - " + d}`); };
      await page.evaluate(async (c) => {
        const r = await api("/documents", { method: "POST", body: JSON.stringify({ title: "Tall " + Date.now() + ".mmd", content: c, file_type: "mmd" }) });
        const doc = await r.json();
        switchTab("documents");
        await openDocument(doc.id);
        setDocView("canvas", { persist: false });
      }, TALL);
      await page.waitForSelector(".dgm-block", { timeout: 15000 }).catch(() => {});
      await page.waitForTimeout(2500);
      const m = await page.evaluate(() => {
        const o = document.querySelector(".dgm-sideways");
        if (!o) return null;
        const box = (e) => { if (!e) return null; const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height }; };
        const stage = o.parentElement;
        const mini = stage.querySelector(".dgm-minimap");
        return { hidden: o.classList.contains("hidden"), o: box(o), stage: box(stage), mini: box(mini && getComputedStyle(mini).display !== "none" ? mini : null),
          btns: [...o.querySelectorAll("button")].map(box), vw: innerWidth, sw: document.documentElement.scrollWidth, text: o.textContent.trim().slice(0, 60) };
      });
      if (touch) {
        // The offer is for a wide pane that is shorter than the chart is tall (diagram-view.js math.sideways: box.width > box.height); a phone's pane is the other way round.
        ok("a phone's tall pane is not offered 'turn it sideways'", !m || m.hidden, m ? `hidden=${m.hidden}` : "no row drawn");
        await browser.close();
        continue;
      }
      ok("the offer row exists and shows", !!m && !m.hidden, m ? `hidden=${m.hidden}` : "no .dgm-sideways");
      if (m && !m.hidden) {
        const inside = m.o.l >= m.stage.l - 1 && m.o.r <= m.stage.r + 1 && m.o.t >= m.stage.t - 1 && m.o.b <= m.stage.b + 1;
        ok("the row sits inside the picture stage", inside, `row ${Math.round(m.o.l)},${Math.round(m.o.t)}-${Math.round(m.o.r)},${Math.round(m.o.b)} stage ${Math.round(m.stage.l)},${Math.round(m.stage.t)}-${Math.round(m.stage.r)},${Math.round(m.stage.b)}`);
        if (m.mini) { const ov = Math.max(0, Math.min(m.o.r, m.mini.r) - Math.max(m.o.l, m.mini.l)) * Math.max(0, Math.min(m.o.b, m.mini.b) - Math.max(m.o.t, m.mini.t)); ok("the overview does not sit over the row", ov === 0, `overlap ${Math.round(ov)}px2`); }
        ok("both buttons are >= 24px and inside the row", m.btns.length === 2 && m.btns.every((b) => b.h >= 24 && b.l >= m.o.l - 1 && b.r <= m.o.r + 1), m.btns.map((b) => `${Math.round(b.w)}x${Math.round(b.h)} right ${Math.round(b.r)} vs row ${Math.round(m.o.r)}`).join("; "));
        ok("no horizontal page scroll", m.sw <= m.vw + 1, `${m.sw} vs ${m.vw}`);
        await page.click(".dgm-sideways button >> nth=0");
        await page.waitForTimeout(1500);
        const t = await page.evaluate(() => ({ dir: document.querySelector(".dgm-dirs")?.dataset.dir, shown: !!document.querySelector(".dgm-sideways:not(.hidden)") }));
        ok("Turn it sideways draws left to right and ends the offer", t.dir === "LR" && !t.shown, JSON.stringify(t));
      }
      await browser.close();
    }
    process.exit(bad ? 1 : 0);
  })();
});

wrap('board-mousemove', function (require, process) {
  // W34: "Library d3 mousemove forced layout (757 ms)" (owner-asks-audit-1108.md:20). A 300-item board at 4x CPU:
  // 40 plain mouse moves over the canvas, then a card drag of 40 moves. Reads CDP Performance (layout and style time),
  // long tasks and Event Timing for mousemove. Gate: no single mousemove-time task over 200 ms at 4x, and layout time per move.
  // BASE=http://127.0.0.1:8785 node w34-board-mousemove.js
  const { boot } = require("./lib.js");
  let bad = 0;
  (async () => {
    for (const [w, h] of [[390, 844], [1440, 900]]) {
      const { browser, page, ctx } = await boot({ viewport: { width: w, height: h } });
      const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  board-mousemove @${w}  ${n}${d === undefined ? "" : "  - " + d}`); };
      await page.evaluate(() => document.querySelector('[data-tab="library"]')?.click());
      await page.waitForTimeout(600);
      await page.evaluate(() => document.querySelector('[data-target="library-view-whiteboard"]')?.click());
      await page.waitForTimeout(900);
      const id = await page.evaluate(async () => {
        const made = await (await api("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "mm300 " + Date.now(), type: "board" }) })).json();
        const jobs = [];
        for (let i = 0; i < 300; i++) {
          jobs.push(api("/whiteboard/objects", { method: "POST", body: JSON.stringify({ kind: "text", data: { content: `Item ${i}` }, board_id: made.id, x: (i % 18) * 220, y: Math.floor(i / 18) * 110, z: 1, width: 180, height: 70 }) }));
          if (jobs.length >= 25) await Promise.all(jobs.splice(0));
        }
        await Promise.all(jobs);
        await openWhiteboardBoard(made.id);
        return made.id;
      });
      await page.waitForTimeout(3000);
      const objs = await page.evaluate(() => (wbState.objects || []).length);
      ok("300 objects drawn", objs >= 300, `${objs}`);
      const cdp = await ctx.newCDPSession(page);
      await cdp.send("Performance.enable");
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await page.evaluate(() => {
        window.__lt = []; window.__mm = [];
        new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__lt.push(Math.round(e.duration)))).observe({ entryTypes: ["longtask"] });
        new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (e.name === "mousemove" || e.name === "pointermove") window.__mm.push(Math.round(e.duration)); })).observe({ type: "event", durationThreshold: 16, buffered: false });
      });
      const metric = async () => Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((m) => [m.name, m.value]));
      const c = await page.evaluate(() => { const r = document.getElementById("whiteboard-container").getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; });
      const m0 = await metric();
      for (let i = 0; i < 40; i++) { await page.mouse.move(c.x + 40 + ((i * 17) % (c.w - 80)), c.y + 80 + ((i * 11) % (c.h - 120))); }
      await page.waitForTimeout(300);
      const m1 = await metric();
      const ltHover = await page.evaluate(() => window.__lt.slice());
      // drag the first card that is on screen
      const card = await page.evaluate(() => { const e = [...document.querySelectorAll(".wb-object")].find((n) => { const r = n.getBoundingClientRect(); return r.width && r.left > 20 && r.top > 120 && r.right < innerWidth - 20 && r.bottom < innerHeight - 20; }); if (!e) return null; const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; });
      let dragLayout = null;
      if (card) {
        await page.mouse.move(card.x, card.y); await page.mouse.down();
        const d0 = await metric();
        for (let i = 1; i <= 40; i++) await page.mouse.move(card.x + i * 3, card.y + i * 2);
        await page.waitForTimeout(200);
        const d1 = await metric();
        await page.mouse.up();
        dragLayout = { layoutMs: Math.round((d1.LayoutDuration - d0.LayoutDuration) * 1000), styleMs: Math.round((d1.RecalcStyleDuration - d0.RecalcStyleDuration) * 1000), layouts: d1.LayoutCount - d0.LayoutCount };
      }
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
      const lt = await page.evaluate(() => ({ lt: window.__lt.slice(), mm: window.__mm.slice() }));
      const hover = { layoutMs: Math.round((m1.LayoutDuration - m0.LayoutDuration) * 1000), styleMs: Math.round((m1.RecalcStyleDuration - m0.RecalcStyleDuration) * 1000), layouts: m1.LayoutCount - m0.LayoutCount };
      const worstTask = Math.max(0, ...lt.lt), worstEvt = Math.max(0, ...lt.mm);
      ok("40 hover moves: layout time", hover.layoutMs < 800, `${JSON.stringify(hover)} (4x CPU), long tasks ${JSON.stringify(ltHover)}`);
      ok("a card was dragged", !!card);
      if (dragLayout) ok("40 drag moves: layout time", dragLayout.layoutMs < 800, JSON.stringify(dragLayout));
      ok("no long task or mousemove event over 200 ms at 4x", worstTask <= 200 && worstEvt <= 200, `worst long task ${worstTask} ms, worst mousemove event ${worstEvt} ms, ${lt.lt.length} long tasks`);
      await browser.close();
    }
    process.exit(bad ? 1 : 0);
  })();
});

wrap('desk-popups', function (require, process) {
  // W34: "Measure desk Quick search, Quick note and close button popups" (owner-asks-audit-1108.md:71). The overlay's quick
  // panel (desktop-companion.html?overlay=1) asks its window for the open panel's height (set_size); a stub pywebview api
  // records the asks. Measured in a window of the asked height: no band above the panel, no scroll, the note's field at least
  // four lines, the close button a real target inside the head. Native widths (note 320, search 340) and 390 and 1440 wide.
  // BASE=http://127.0.0.1:8785 node w34-desk-popups.js
  const { chromium } = require("playwright");
  const BASE = process.env.BASE || "http://127.0.0.1:8785";
  let bad = 0;
  const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  desk-popups  ${n}${d === undefined ? "" : "  - " + d}`); };
  (async () => {
    const browser = await chromium.launch();
    //: `screen` is the monitor: panelHeight caps the ask at 90% of screen.availHeight, which in Playwright is the viewport unless set.
    const ctx = await browser.newContext({ viewport: { width: 248, height: 160 }, screen: { width: 1920, height: 1080 } });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await ctx.addInitScript(() => {
      window.__asks = [];
      Object.defineProperty(Screen.prototype, "availHeight", { get: () => 1040 });
      window.pywebview = { api: { set_size: (w, h, s) => { window.__asks.push([w, h, s]); return Promise.resolve(null); } } };
      localStorage.setItem("theme", "light");
    });
    const token = (await (await ctx.request.post(BASE + "/auth/unlock", { data: { password: "testpassword123" } })).json()).token;
    const open = async () => {
      await page.goto(BASE + "/desktop-companion.html?overlay=1", { waitUntil: "domcontentloaded" });
      await page.evaluate((t) => localStorage.setItem("token", t), token);
      await page.reload({ waitUntil: "domcontentloaded" });
      await page.evaluate(() => window.dispatchEvent(new Event("pywebviewready")));
      await page.waitForTimeout(1500);
    };
    //: The window opens at its size less the overlay's trim (desk-companion.js SIZES, OVERLAY_TRIM 160), the card loads, and
    //: the page asks for the height its content needs. Measured from the roomy window, then in a window of the asked height.
    const settle = async (w, h) => {
      await page.setViewportSize({ width: w, height: h });
      await page.waitForTimeout(1800);
      await page.evaluate(() => { window.dispatchEvent(new Event("resize")); });
      await page.waitForTimeout(800);
    };
    const measure = async (id, label) => {
      const asks = await page.evaluate(() => window.__asks.filter((a) => a[2] !== "rest").slice(-1)[0]);
      ok(`${label}: the page asked its window for a height`, !!asks, JSON.stringify(asks));
      //: Informational: the asks in order. A window that follows every ask (the real one) converges, or it collapses.
      console.log(`INFO  desk-popups  ${label} asks: ${JSON.stringify(await page.evaluate(() => window.__asks.map((a) => a[1])))}`);
      if (!asks) return;
      for (const w of [asks[0], 390, 1440]) {
        await page.setViewportSize({ width: w, height: Math.round(asks[1]) });
        await page.waitForTimeout(400);
        const m = await page.evaluate((id) => {
          const p = document.getElementById(id); const r = p.getBoundingClientRect();
          const head = p.querySelector(".desk-head, header"); const x = p.querySelector("[data-desk-close]"); const xr = x && x.getBoundingClientRect(); const hr = head && head.getBoundingClientRect();
          const ta = p.querySelector("textarea"); const tr = ta && ta.getBoundingClientRect();
          return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), ih: innerHeight, iw: innerWidth,
            sh: document.documentElement.scrollHeight, ch: document.documentElement.clientHeight, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
            psh: p.scrollHeight, pch: p.clientHeight, x: xr && { w: Math.round(xr.width), h: Math.round(xr.height), inHead: xr.top >= hr.top - 1 && xr.bottom <= hr.bottom + 1 && xr.right <= r.right + 1 },
            ta: tr && { h: Math.round(tr.height), lh: parseFloat(getComputedStyle(ta).lineHeight) || parseFloat(getComputedStyle(ta).fontSize) * 1.4 } };
        }, id);
        ok(`${label} @${w}: no band above or below the panel (even page inset)`, m.top <= 8 && Math.abs(m.top - (m.ih - m.bottom)) <= 2, `top ${m.top}, below ${m.ih - m.bottom}, panel bottom ${m.bottom} of ${m.ih}`);
        ok(`${label} @${w}: panel inside the window and nothing scrolls`, m.bottom <= m.ih + 1 && m.sh <= m.ch + 1 && m.sw <= m.cw + 1 && m.psh <= m.pch + 1, `page ${m.sh}/${m.ch}, panel ${m.psh}/${m.pch}, right ${m.right}/${m.iw}`);
        ok(`${label} @${w}: close button >= 24px, inside the head`, !!m.x && m.x.w >= 24 && m.x.h >= 24 && m.x.inHead, JSON.stringify(m.x));
        if (m.ta) ok(`${label} @${w}: the note field shows >= 4 lines`, m.ta.h >= 4 * m.ta.lh - 2, `${m.ta.h}px vs 4 x ${m.ta.lh.toFixed(1)}`);
      }
    };
    await open();
    await page.click("#desk-pet", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(600);
    //: The first set_size of a panel widens the real window at once; the roomy height is what the window had before it shrank to fit.
    await page.setViewportSize({ width: 320, height: 340 });
    await page.click('#desk-menu button:has-text("Quick note")');
    await page.waitForTimeout(800);
    await settle(320, 340);
    await measure("desk-note", "Quick note");
    await open();
    await page.click("#desk-pet", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(600);
    await page.setViewportSize({ width: 340, height: 280 });
    await page.click('#desk-menu button:has-text("Quick search")');
    await page.waitForTimeout(800);
    await settle(340, 280);
    await page.fill("#desk-search-text", "a");
    await settle(340, 280);
    await measure("desk-search", "Quick search");
    ok("no page errors", errors.length === 0, errors.slice(0, 2).join(" | "));
    await browser.close();
    process.exit(bad ? 1 : 0);
  })();
});

wrap('tags-popover', function (require, process) {
  // W34: "Keep the Add tags popover anchored to the live opener, test from a search card" (owner-asks-audit-1108.md:99).
  // Notes tab, search for untagged notes, press a card's "+ Tag": the popover must sit beside that chip and inside the window;
  // then a search edit redraws the list under it: the popover is closed or its opener is still in the page and the popover beside it
  // (never the window's corner, INBOX 1620).
  // BASE=http://127.0.0.1:8785 node w34-tags-popover.js
  const { run } = require("./w34-common.js");
  run("tags-popover", async (page, ok, w) => {
    await page.waitForTimeout(2500);
    const stamp = "lanternfish" + Date.now().toString(36);
    await page.evaluate(async (s) => { for (let i = 0; i < 3; i++) await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `${s} note ${i} about deep sea fish`, category: "General", tags: ["fish"] }) }); }, stamp);
    await page.evaluate(() => switchTab("notes"));
    await page.waitForTimeout(1500);
    await page.fill("#note-search", "deep sea fish");
    await page.waitForTimeout(2500);
    const n = await page.evaluate(() => document.querySelectorAll("#entry-list .chip.tag-add").length);
    ok("search cards with a + Tag chip", n >= 3, `${n}`);
    if (!n) return;
    const geo = () => page.evaluate(() => {
      const p = document.querySelector(".note-tag-pop"); if (!p) return null;
      const a = noteTagPop?.anchor; const pr = p.getBoundingClientRect(); const ar = a ? a.getBoundingClientRect() : null;
      return { panel: [Math.round(pr.left), Math.round(pr.top), Math.round(pr.right), Math.round(pr.bottom)], anchor: ar && [Math.round(ar.left), Math.round(ar.top), Math.round(ar.right), Math.round(ar.bottom)], live: !!a && a.isConnected,
        gapY: ar ? Math.round(Math.min(Math.abs(pr.top - ar.bottom), Math.abs(ar.top - pr.bottom))) : null, vw: innerWidth, vh: innerHeight };
    });
    await page.click("#entry-list .chip.tag-add >> nth=1");
    await page.waitForTimeout(1200);
    let g = await geo();
    ok("the popover opens", !!g);
    if (!g) return;
    ok("it is inside the window", g.panel[0] >= 0 && g.panel[2] <= g.vw + 1 && g.panel[1] >= 0 && g.panel[3] <= g.vh + 1, JSON.stringify(g.panel) + ` of ${g.vw}x${g.vh}`);
    ok("it sits beside its opener (<= 24px apart vertically)", g.live && g.gapY <= 24, `gap ${g.gapY}px, anchor ${JSON.stringify(g.anchor)}`);
    const oldAnchor = await page.evaluate(() => { window.__oldAnchor = noteTagPop.anchor; return true; });
    // a redraw under it: the search settles on another term and back
    await page.evaluate(() => { const i = document.getElementById("note-search"); i.value = "deep sea"; i.dispatchEvent(new Event("input", { bubbles: true })); });
    await page.waitForTimeout(2500);
    const redrawn = await page.evaluate(() => !window.__oldAnchor.isConnected);
    ok("the redraw replaced the opener (the case under test)", redrawn);
    g = await geo();
    if (!g) ok("a list redraw closed the popover (nothing left floating)", true);
    else ok("after a list redraw the popover's opener is live and it is still beside it", g.live && g.gapY <= 24 && !(g.panel[0] <= 1 && g.panel[1] <= 1), JSON.stringify(g));
    // Escape closes and returns focus to a chip in the list
    await page.keyboard.press("Escape");
    await page.waitForTimeout(500);
    const left = await page.evaluate(() => ({ pop: !!document.querySelector(".note-tag-pop"), focus: document.activeElement?.className?.toString().slice(0, 30) }));
    ok("Escape closes it", !left.pop, JSON.stringify(left));
  });
});

wrap('composed-nodes', function (require, process) {
  // W34: "a composed answer mounts 500 to 860 nodes" (s7-1110.md:9). No model runs: the provider points at a dead port, so the
  // composed answer stays. Counts the elements inside the last assistant message and the page.
  const { run } = require("./w34-common.js");
  run("composed-nodes", async (page, ok, w) => {
    await page.waitForTimeout(2500);
    await page.evaluate(async () => {
      for (let i = 0; i < 8; i++) await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: `Kombucha batch ${i}: second ferment with ginger and pear, bottled day ${i + 3}, fizz good, sweetness low, scoby healthy`, category: "General" }) });
      await api("/models/provider", { method: "POST", body: JSON.stringify({ provider: "openai", base_url: "http://127.0.0.1:9" }) });
      switchTab("chat");
    });
    await page.waitForTimeout(1200);
    await page.fill("#chat-input", "What do my notes say about kombucha ginger second ferment?");
    await page.click("#chat-send");
    await page.waitForSelector("#chat-send:not(.hidden)", { timeout: 40000 }).catch(() => {});
    await page.waitForTimeout(3000);
    const r = await page.evaluate(() => {
      const a = [...document.querySelectorAll(".msg.assistant")].pop();
      return a ? { nodes: a.querySelectorAll("*").length, chars: a.textContent.length, page: document.querySelectorAll("*").length } : null;
    });
    ok("an answer was drawn", !!r && r.chars > 40, JSON.stringify(r));
    if (r) ok("the answer mounts at most 860 nodes", r.nodes <= 860, `${r.nodes} nodes in the answer, ${r.page} on the page`);
  });
});

wrap('graph-open', function (require, process) {
  // W34: "graph open: graph-canvas.js onload 207 ms, a forced layout" (trace at 4x CPU). Opens the Graph tab over the notebook's notes
  // at 4x CPU and reads CDP Performance (layout count and time, style time) plus long tasks across the open. Gates are this sweep's
  // own: worst long task under 600 ms and layout time under 250 ms at 4x.
  const { boot } = require("./lib.js");
  (async () => {
    let bad = 0;
    for (const [w, h] of [[390, 844], [1440, 900]]) {
      const { browser, page, ctx } = await boot({ viewport: { width: w, height: h } });
      const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  graph-open @${w}  ${n}${d === undefined ? "" : "  - " + d}`); };
      await page.waitForTimeout(2500);
      const notes = await page.evaluate(async () => { const g = await apiJson("/graph"); return (g.nodes || []).length; });
      ok("notes to draw", notes >= 20, `${notes} notes`);
      const cdp = await ctx.newCDPSession(page);
      await cdp.send("Performance.enable");
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await page.evaluate(() => { window.__lt = []; new PerformanceObserver((l) => l.getEntries().forEach((e) => window.__lt.push(Math.round(e.duration)))).observe({ entryTypes: ["longtask"] }); });
      const metric = async () => Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((m) => [m.name, m.value]));
      const m0 = await metric();
      const t0 = Date.now();
      await page.evaluate(() => switchTab("graph"));
      await page.waitForFunction(() => { const c = document.getElementById("graph-canvas"); return c && c.getBoundingClientRect().width > 50 && (window.__graphDebug?.nodes || document.querySelector(".graph-node")); }, null, { timeout: 30000 }).catch(() => {});
      await page.waitForTimeout(1500);
      const ms = Date.now() - t0;
      const m1 = await metric();
      const lt = await page.evaluate(() => window.__lt);
      const layoutMs = Math.round((m1.LayoutDuration - m0.LayoutDuration) * 1000), styleMs = Math.round((m1.RecalcStyleDuration - m0.RecalcStyleDuration) * 1000), count = Math.round(m1.LayoutCount - m0.LayoutCount);
      const worst = Math.max(0, ...lt);
      const canvas = await page.evaluate(() => { const c = document.getElementById("graph-canvas"); const r = c && c.getBoundingClientRect(); return r ? Math.round(r.width) + "x" + Math.round(r.height) : "none"; });
      console.log(`INFO  graph-open @${w}  canvas ${canvas}, open ${ms} ms, layouts ${count}, layout ${layoutMs} ms, style ${styleMs} ms, long tasks ${JSON.stringify(lt)}`);
      ok("the graph is on screen", canvas !== "none" && !canvas.startsWith("0x"), canvas);
      ok("layout time across the open is under 250 ms at 4x", layoutMs < 250, `${layoutMs} ms over ${count} layouts`);
      ok("no task over 600 ms at 4x", worst < 600, `worst ${worst} ms of ${lt.length}`);
      await browser.close();
    }
    process.exit(bad ? 1 : 0);
  })();
});

wrap('coarse-targets', function (require, process) {
  // W34: "coarse-pointer targets": note chips, More actions, the document Edit/Read segment and a task checkbox are 44px under a finger.
  // A touch context (hasTouch + isMobile) so (pointer: coarse) matches. The target is the hit area, not the drawn box: elementFromPoint
  // walks out from the control's centre in each direction (a ::after overhang counts), so the number is what a finger gets.
  const { boot } = require("./lib.js");
  (async () => {
    let bad = 0;
    for (const [w, h] of [[390, 844], [1440, 900]]) {
      const { browser, page } = await boot({ viewport: { width: w, height: h }, hasTouch: true, isMobile: true });
      const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  coarse-targets @${w}  ${n}${d === undefined ? "" : "  - " + d}`); };
      await page.waitForTimeout(2500);
      ok("the pointer is coarse", await page.evaluate(() => matchMedia("(pointer: coarse)").matches));
      const hit = (sel, root) => page.evaluate(([sel, root]) => {
        const e = (root ? document.querySelector(root) || document : document).querySelector(sel);
        if (!e) return null;
        e.scrollIntoView({ block: "center" });
        const r = e.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        const ext = (dx, dy) => { let n = 0; for (let d = 1; d < 60; d++) { const a = document.elementFromPoint(cx + dx * d, cy + dy * d); if (a && (a === e || e.contains(a))) n = d; else break; } return n; };
        return { drawn: Math.round(r.width) + "x" + Math.round(r.height), hitW: ext(-1, 0) + ext(1, 0) + 1, hitH: ext(0, -1) + ext(0, 1) + 1 };
      }, [sel, root]);
      const gate = (name, m) => ok(`${name} is 44px each way under a finger`, !!m && m.hitW >= 43 && m.hitH >= 43, JSON.stringify(m));
      await page.evaluate(async () => {
        await apiJson("/entries", { method: "POST", body: JSON.stringify({ content: "# Errands\n\n- [ ] buy milk\n- [ ] call the dentist\n- [ ] post the parcel", category: "General" }) });
        await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "Coarse doc " + Date.now(), content: "# Coarse\n\nSome text." }) });
        switchTab("notes");
      });
      await page.waitForTimeout(1800);
      gate("a note's category chip", await hit("#entry-list > li span.chip.category"));
      gate("a note's Tag chip", await hit("#entry-list > li span.chip.untagged"));
      gate("a note's More actions", await hit("#entry-list > li button[aria-label^='More actions']"));
      await page.evaluate(async () => { const d = await apiJson("/documents"); const l = d.documents || d; switchTab("documents"); await new Promise((r) => setTimeout(r, 800)); await openDocument(l[0].id); });
      await page.waitForTimeout(1800);
      //: At 1440 the dock's well is the desktop 36px even under a coarse pointer (a touch laptop): printed, not gated; the phone claim is 390.
      for (const [nm, sel] of [["Edit", '#doc-view-seg [data-doc-view-group="edit"]'], ["Read", '#doc-view-seg [data-doc-view="rendered"]']]) {
        const m = await hit(sel);
        if (w < 820) gate(`the document ${nm} button`, m); else console.log(`INFO  coarse-targets @${w}  the document ${nm} button under a coarse pointer at desktop width ${JSON.stringify(m)}`);
      }
      await page.evaluate(() => (switchTab("notes"), showNotesSection("tasks")));
      await page.waitForTimeout(2200);
      const cb = await page.evaluate(() => [...document.querySelectorAll('#tasks-list input[type=checkbox]')].filter((e) => e.getBoundingClientRect().width > 0).length);
      ok("a task checkbox is on screen", cb > 0, `${cb} checkboxes`);
      if (cb) gate("a task checkbox", await hit('#tasks-list input[type=checkbox]'));
      await browser.close();
    }
    process.exit(bad ? 1 : 0);
  })();
});

wrap('wb-place-key', function (require, process) {
  // W34: "whiteboard placement hint and Enter placement from the keyboard": N holds the sticky tool and the hint line shows, Enter on the
  // canvas drops a sticky in the middle of the view and starts its text, and the canvas keeps a visible focus ring throughout.
  const { run } = require("./w34-common.js");
  run("wb-place-key", async (page, ok, w) => {
    await page.waitForTimeout(2500);
    await page.evaluate(() => document.querySelector('[data-tab="library"]')?.click());
    await page.waitForTimeout(600);
    await page.evaluate(() => document.querySelector('[data-target="library-view-whiteboard"]')?.click());
    await page.waitForTimeout(900);
    await page.evaluate(async () => {
      const made = await (await api("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "place " + Date.now(), type: "board" }) })).json();
      await openWhiteboardBoard(made.id);
    });
    await page.waitForTimeout(1500);
    await page.focus("#whiteboard-container");
    await page.keyboard.press("n");
    await page.waitForTimeout(600);
    const held = await page.evaluate(() => {
      const e = document.getElementById("whiteboard-container"), cs = getComputedStyle(document.activeElement);
      return { tool: window.currentTool, hint: document.getElementById("toast-box").textContent.includes("Enter drops one in the middle"), ring: parseFloat(cs.outlineWidth) || 0, focused: document.activeElement === e };
    });
    ok("N holds the sticky tool and its hint line shows", held.tool === "sticky" && held.hint, JSON.stringify(held));
    ok("the canvas shows a focus ring (>= 2px)", held.focused && held.ring >= 2, `ring ${held.ring}px`);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(1500);
    const r = await page.evaluate(() => {
      const view = document.getElementById("whiteboard-container").getBoundingClientRect();
      const o = (wbState.objects || []).filter((x) => x.data && x.data.sticky);
      const el = document.querySelector(".wb-object .wb-text-content");
      const b = el && el.getBoundingClientRect();
      return { stickies: o.length, inView: !!b && b.left >= view.left - 1 && b.right <= view.right + 1 && b.top >= view.top - 1 && b.bottom <= view.bottom + 1, midX: b ? Math.round(b.left + b.width / 2 - (view.left + view.width / 2)) : null, midY: b ? Math.round(b.top + b.height / 2 - (view.top + view.height / 2)) : null, editing: !!document.activeElement && document.activeElement.isContentEditable, toast: document.getElementById("toast-box").textContent.trim().slice(0, 80) };
    });
    ok("Enter placed one sticky note", r.stickies === 1, JSON.stringify(r));
    ok("it is in the view, within 60px of the middle", r.inView && Math.abs(r.midX) <= 60 && Math.abs(r.midY) <= 60, `off centre by ${r.midX},${r.midY}`);
    ok("its text is open for typing", r.editing);
  });
});

(async () => {
  const want = process.argv.slice(2);
  const todo = want.length ? want : Object.keys(SWEEPS);
  let bad = 0;
  for (const s of todo) {
    if (!SWEEPS[s]) { console.log("FAIL  unknown sweep " + s); bad = 1; continue; }
    bad |= await SWEEPS[s]();
  }
  process.exit(bad ? 1 : 0);
})();
