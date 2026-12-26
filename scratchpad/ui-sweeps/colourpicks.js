// Every asker of the colour picker: open it, pick a colour, reload, read the value back (L-ui-modernisation-8501).
// An asker that paints but never saves, or saves "undefined", fails here. usage: BASE=... node colourpicks.js
// ONLY=a,b picks askers; VIEW=phone drives at 390x844 touch, where Done is the sheet's own button.
const lib = require("./lib.js");
const W = (p, ms) => p.waitForTimeout(ms);
const PHONE = process.env.VIEW === "phone";
const VIEW = PHONE ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true } : { viewport: { width: 1440, height: 900 } };

async function pick(page, hex) {
  await page.waitForSelector(".colour-picker:not(.hidden) .colour-hex input", { timeout: 6000 });
  await page.fill(".colour-picker:not(.hidden) .colour-hex input", hex);
  await page.press(".colour-picker:not(.hidden) .colour-hex input", "Tab");
  await W(page, 300);
  if (PHONE) await page.click(".colour-picker:not(.hidden) .colour-done", { timeout: 4000 });
  else await page.evaluate(() => closeActionMenus());
  await W(page, 900);
}
const press = async (page, sel) => {
  await page.waitForSelector(sel, { state: "attached", timeout: 6000 });
  await page.evaluate((s) => { const el = document.querySelector(s); for (let p = el; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true; el.scrollIntoView({ block: "center" }); el.focus(); }, sel);
  await page.keyboard.press("Enter");
};
const appearance = async (page) => { await page.evaluate(async () => { await openSettingsModal("appearance"); }); await W(page, 1400); };
const stored = (key) => (page) => page.evaluate((k) => localStorage.getItem(k), key);

const board = async (page) => {
  await page.evaluate(() => switchTab("library")); await W(page, 600);
  await page.click('#library-subtabs [data-target="library-view-whiteboard"]').catch(() => {}); await W(page, 1000);
  await page.evaluate(async () => {
    await initWhiteboard();
    const boards = await apiJson("/whiteboard/boards");
    const kept = (boards.boards || boards).find((b) => b.title === "Swept board");
    await openWhiteboardBoard((kept || (await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Swept board" }) }))).id);
  });
  await W(page, 2000);
};

const ASKERS = {
  accent: { run: async (page, hex) => { await appearance(page); await press(page, "#accent-custom"); await pick(page, hex); }, read: stored("accent-custom") },
  "accent-tab": { run: async (page, hex) => { await appearance(page); await press(page, "#accent-tabs input[type=color]"); await pick(page, hex); },
    read: (page) => page.evaluate(() => Object.values(JSON.parse(localStorage.getItem("accent-tabs") || "{}"))[0]) },
  "page-bg": { run: async (page, hex) => { await appearance(page); await press(page, "#page-bg-custom"); await pick(page, hex); },
    read: async (page) => {
      const [kept, painted] = await page.evaluate(() => [localStorage.getItem("page-bg"), getComputedStyle(document.documentElement).getPropertyValue("--page").trim()]);
      return kept === painted ? kept : `${kept} painted ${painted}`;
    } },
  category: { run: async (page, hex) => {
      await page.evaluate(async () => {
        await apiJson("/categories", { method: "POST", body: JSON.stringify({ name: "Swept" }) }).catch(() => {});
        await loadCategories(); await ensureModule("categories");
        openCategoryLook([(await apiJson("/categories")).find((c) => c.name === "Swept")]);
      });
      await press(page, ".swatch-card .swatch-more"); await pick(page, hex);
      await page.click(".swatch-card .confirm-actions button:last-child"); await W(page, 900);
    }, read: (page) => page.evaluate(async () => (await apiJson("/categories")).find((c) => c.name === "Swept")?.colour) },
  "note-type": { run: async (page, hex) => {
      await page.evaluate(async () => {
        await apiJson("/note-types", { method: "POST", body: JSON.stringify({ name: "Swept type" }) }).catch(() => {});
        await ensureModule("categories"); await openNoteTypesSheet();
      });
      await W(page, 900);
      await page.getByRole("button", { name: "Actions for Swept type" }).click(); await W(page, 400);
      await page.getByRole("menuitem", { name: "Colour…" }).click(); await W(page, 600);
      await press(page, ".swatch-card .swatch-more"); await pick(page, hex);
    }, read: (page) => page.evaluate(async () => (await apiJson("/note-types")).find((t) => t.name === "Swept type")?.colour) },
  cover: { run: async (page, hex) => {
      await page.evaluate(async () => {
        const doc = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "Swept cover", content: "---\ntags: []\n---\n\nWords." }) });
        window.__doc = doc.id; await switchTab("documents"); await openDocument(doc.id);
      });
      await W(page, 2000);
      //: A phone opens a document to read it.
      if (PHONE) { await page.getByRole("button", { name: "Edit the document" }).click(); await W(page, 1200); }
      await page.getByRole("button", { name: "Add cover" }).click(); await W(page, 700);
      await press(page, ".doc-look-colours .swatch-more"); await pick(page, hex); await W(page, 3000);
    }, read: (page) => page.evaluate(async () => {
      const doc = (await apiJson("/documents")).find((d) => d.title === "Swept cover");
      return /cover:\s*"?(#[0-9a-f]{6})/i.exec((await apiJson(`/documents/${doc.id}`)).content)?.[1];
    }) },
  "code-swatch": { run: async (page, hex) => {
      await page.evaluate(async () => {
        const doc = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "swept.css", content: "a { color: #112233; }\n", file_type: "css" }) });
        await switchTab("documents"); await openDocument(doc.id);
      });
      await page.locator(".cm-color-swatch").first().click({ timeout: 8000 }); await pick(page, hex); await W(page, 2500);
    }, read: (page) => page.evaluate(async () => {
      const doc = (await apiJson("/documents")).find((d) => d.title === "swept.css");
      return /color: (#[0-9a-f]{6})/i.exec((await apiJson(`/documents/${doc.id}`)).content)?.[1];
    }) },
  "board-bg": { run: async (page, hex) => {
      await board(page);
      await page.evaluate(() => document.getElementById("wb-bg-color-picker").click()); await pick(page, hex);
    }, read: async (page) => { await board(page); return page.evaluate(() => wbInstances.container().style.getPropertyValue("--wb-board-bg")); } },
  "map-guides": { run: async (page, hex) => {
      await board(page);
      for (const n of ["edge", "center", "spacing"]) { await page.evaluate((i) => document.getElementById(i).click(), `wb-guide-color-${n}`); await pick(page, hex); }
    }, read: async (page) => { await board(page); return page.evaluate(() => [...new Set(["edge", "center", "spacing"].map((n) => document.getElementById(`wb-guide-color-${n}`).value))].join(" ")); } },
  //: Neither keeps anything outside its own editor, so each is read where it lands, without a reload.
  highlight: { now: true, run: async (page, hex) => {
      await page.evaluate(() => switchTab("notes")); await W(page, 600);
      await page.evaluate(() => { const t = document.createElement("textarea"); t.id = "swept-ta"; t.value = "Some words"; t.style.cssText = "position:fixed;left:20px;top:300px;width:320px;height:80px;z-index:5"; document.body.appendChild(t); t.focus(); t.select(); });
      await W(page, 900);
      await page.click(".selection-popup [aria-haspopup]", { timeout: 4000 }); await W(page, 400);
      await page.click("text=Highlight in a colour", { timeout: 4000 }); await W(page, 700);
      await page.locator(".colour-picker:not(.hidden) .swatch-option").nth(2).click(); await W(page, 500);
    }, want: "==pink|Some words==", read: (page) => page.evaluate(() => document.getElementById("swept-ta").value) },
  diagram: { now: true, run: async (page, hex) => {
      await page.evaluate(async () => { await switchTab("documents"); await openDiagramBuilder({ source: "flowchart TD\n  A[One] --> B[Two]", onDone: (s) => (window.__out = s) }); });
      await W(page, 2500);
      await page.getByText("One", { exact: true }).last().click(); await W(page, 500);
      await page.keyboard.press("k"); await W(page, 900);
      await press(page, ".swatch-card .swatch-more"); await pick(page, hex);
      await page.getByRole("button", { name: "Done", exact: true }).click(); await W(page, 800);
    }, read: (page) => page.evaluate(() => /style A .*stroke:(#[0-9a-f]{6})/.exec(window.__out)?.[1]) },
};

const reload = async (page) => {
  await page.reload({ waitUntil: "domcontentloaded" }); await W(page, 2000);
  if (await page.isVisible("#lock-password")) { await lib.fillLock(page); await W(page, 2500); }
};

(async () => {
  const only = process.env.ONLY?.split(",");
  const { browser, page } = await lib.boot(VIEW);
  const errors = []; page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
  let failed = 0, n = 0;
  for (const [name, asker] of Object.entries(ASKERS)) {
    if (only && !only.includes(name)) continue;
    const hex = ["#2f6b4f", "#7a3fb0", "#f2e8d5", "#b0432f", "#1f6f8b", "#8b5a1f"][n++ % 6];
    let got;
    try {
      await asker.run(page, hex);
      await W(page, 1800);
      if (!asker.now) await reload(page);
      got = await asker.read(page);
    } catch (error) { got = "FAIL " + String(error).split("\n")[0].slice(0, 160); }
    if (asker.now) await reload(page);
    const want = asker.want || hex;
    const ok = String(got).toLowerCase() === want.toLowerCase();
    if (!ok) failed++;
    console.log(ok ? "ok  " : "BAD ", name, "picked", want, "read back", got);
    await page.evaluate(() => { try { closeActionMenus(); } catch {} });
  }
  if (errors.length) console.log("page errors", errors.slice(0, 5));
  await browser.close();
  process.exit(failed || errors.length ? 1 : 0);
})();
