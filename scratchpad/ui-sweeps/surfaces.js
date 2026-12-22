// surfaces.js (L-general-880): the five surfaces audit 5 could not measure, each with its own opener and a
// top-layer scope (the last visible dialog, else the surface's own root), so the numbers are the surface's, not
// the page behind it. Per surface and width: horizontal overflow of the scope, unnamed controls, page errors.
//   BASE=http://127.0.0.1:8795 THEME=dark node scratchpad/ui-sweeps/surfaces.js
const { boot, newBoard } = require("./lib.js");

// The scope root of a surface: the last visible [role=dialog] or the named root.
const SCOPE = `(root) => {
  const vis = (el) => el && el.getClientRects().length > 0;
  const dialogs = [...document.querySelectorAll("[role=dialog], dialog[open]")].filter(vis);
  return dialogs.length ? dialogs[dialogs.length - 1] : document.querySelector(root);
}`;

const SURFACES = {
  document: { root: "#tab-documents", open: async (page) => {
    await page.evaluate(async () => {
      const headers = { "X-Auth-Token": localStorage.getItem("token") || "", "Content-Type": "application/json" };
      const doc = await (await fetch("/documents", { method: "POST", headers, body: JSON.stringify({ title: "Surface probe", content: "Surface probe\n\nA paragraph." }) })).json();
      if (typeof loadDocuments === "function") await loadDocuments();
      switchTab("documents");
      await new Promise((r) => setTimeout(r, 500));
      await openDocument(doc.id);
    });
  } },
  whiteboard: { root: "#wb-topbar", open: (page) => newBoard(page, "Surface board", "board") },
  mindmap: { root: "#wb-topbar", open: (page) => newBoard(page, "Surface map", "map") },
  find: { root: "#finder-panel, #finder", open: async (page) => { await page.evaluate(() => { switchTab("notes"); openFinder("launch"); }); } },
  capture: { root: "#capture-card", open: async (page) => {
    await page.evaluate(async () => { switchTab("notes"); await ensureModule("captureCard"); openCaptureCard(document.getElementById("capture-bar-input"), "note"); });
  } },
};

async function measure(page, root) {
  return page.evaluate(([scopeFn, rootSel]) => {
    const scope = eval(scopeFn)(rootSel);
    if (!scope) return { scope: null };
    const name = (el) => (el.getAttribute("aria-label") || el.getAttribute("title") || el.textContent || el.getAttribute("placeholder") || el.id || "").trim();
    const vis = (el) => el.getClientRects().length > 0;
    const controls = [...scope.querySelectorAll("button, input:not([type=hidden]), select, textarea, [role=button]")].filter(vis);
    const box = scope.getBoundingClientRect();
    return { scope: scope.id || scope.className.toString().slice(0, 40), w: Math.round(box.width), h: Math.round(box.height),
      overflowX: scope.scrollWidth - scope.clientWidth, pageX: document.documentElement.scrollWidth - document.documentElement.clientWidth, controls: controls.length,
      unnamed: controls.filter((el) => !name(el)).map((el) => el.tagName + "#" + el.id + "." + el.className.toString().slice(0, 30)).slice(0, 6) };
  }, [SCOPE, root]);
}

(async () => {
  const only = process.env.ONLY ? process.env.ONLY.split(",") : Object.keys(SURFACES);
  let bad = 0;
  for (const width of [360, 768, 1440]) {
    const { browser, page } = await boot({ viewport: { width, height: width < 500 ? 800 : 900 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message.slice(0, 120)));
    for (const key of only) {
      try {
        await SURFACES[key].open(page);
        await page.waitForTimeout(1200);
        const m = await measure(page, SURFACES[key].root);
        const fail = !m.scope || m.w === 0 || m.pageX > 1 || (m.overflowX > 1 && key !== "mindmap") || (m.unnamed || []).length;
        if (fail) bad++;
        console.log(`${fail ? "FAIL" : "ok  "} ${key} @${width}: ${JSON.stringify(m)}`);
        await page.keyboard.press("Escape");
      } catch (e) { bad++; console.log(`FAIL ${key} @${width}: ${String(e.message).slice(0, 140)}`); }
    }
    if (errors.length) { bad++; console.log(`FAIL page errors @${width}: ${errors.join(" | ")}`); }
    await browser.close();
  }
  console.log(bad ? `FAILED ${bad}` : "PASS");
  process.exit(bad ? 1 : 0);
})();
