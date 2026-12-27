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
//: Open More colours, choose, press Escape: the row stays, its checked swatch is as before and nothing is written.
//: Then open it again for the real pick. Keys only.
const escaped = async (page, sel) => {
  const row = () => page.evaluate((s) => [...(document.querySelector(s)?.closest("[role=radiogroup]") || document.createElement("div")).querySelectorAll("[aria-checked=true]")].map((r) => r.getAttribute("aria-label")).join(), sel);
  await page.waitForSelector(sel, { state: "attached", timeout: 6000 });
  const before = await row(), writes = [];
  const see = (r) => r.method() !== "GET" && /^\/(preferences|bookmarks|categories|entries|whiteboard)(\/[\w-]+)*$/.test(new URL(r.url()).pathname) && !/suggest/.test(r.url()) && writes.push(`${r.method()} ${new URL(r.url()).pathname}`);
  await press(page, sel);
  await page.waitForSelector(".colour-picker:not(.hidden) .colour-hex input", { timeout: 6000 });
  page.on("request", see);
  await page.fill(".colour-picker:not(.hidden) .colour-hex input", "#c0ffee");
  await page.press(".colour-picker:not(.hidden) .colour-hex input", "Tab"); await W(page, 300);
  await page.keyboard.press("Escape"); await W(page, 900);
  page.off("request", see);
  const open = await page.isVisible(".colour-picker:not(.hidden)"), after = (await page.$(sel)) ? await row() : "the row is gone";
  if (open || after !== before || writes.length) throw new Error(`Escape: open ${open}, row ${before} to ${after}, wrote ${writes.join(" ")}`);
  await press(page, sel);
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
  tile: { run: async (page, hex) => {
      await page.evaluate(async () => { await switchTab("dashboard"); await ensureModule("quickAccess"); await quickAccessEdit(); });
      await W(page, 900);
      await page.getByRole("button", { name: /: arrange$/ }).first().click(); await W(page, 500);
      await page.getByRole("menuitem", { name: "Highlight", exact: true }).click(); await W(page, 900);
      await escaped(page, ".quick-tint-card .swatch-more"); await pick(page, hex); await W(page, 900);
    }, read: async (page) => {
      await page.evaluate(() => switchTab("dashboard")); await W(page, 900);
      const [kept, tile] = await page.evaluate(async () => [Object.values((await apiJson("/preferences")).dashboard_quick_tints)[0],
        document.querySelector("#dash-quicklinks .quick-link-tinted")?.dataset.tint]);
      return kept === tile ? kept : `${kept} drawn ${tile}`;
    } },
  "note-colour": { run: async (page, hex) => {
      await page.evaluate(async () => { await switchTab("notes"); await ensureModule("captureCard"); openCaptureCard(document.getElementById("capture-bar-input")); });
      await W(page, 900);
      await page.fill("#capture-card-body", `Swept colour ${Date.now()}`);
      await escaped(page, ".capture-card .swatch-more"); await pick(page, hex);
      await page.focus("#capture-card-body"); await page.keyboard.press("Control+Enter"); await W(page, 1500);
    }, read: async (page) => {
      await page.evaluate(() => switchTab("notes")); await W(page, 1500);
      return page.evaluate(async () => {
        const note = (await apiJson("/entries")).filter((e) => e.content.startsWith("Swept colour")).sort((a, b) => b.id - a.id)[0];
        const card = document.querySelector(`#entry-list li[data-id="${note.id}"]`);
        return card?.dataset.colour === note.colour && getComputedStyle(card).boxShadow.includes("rgb") ? note.colour : `${note.colour} drawn ${card?.dataset.colour}`;
      });
    } },
  bookmark: { run: async (page, hex) => {
      await page.evaluate(async () => {
        await apiJson("/bookmarks", { method: "POST", body: JSON.stringify({ url: "https://example.com/swept", title: "Swept link" }) }).catch(() => {});
        await switchTab("library");
      });
      await W(page, 600);
      await page.evaluate(() => document.querySelector('#library-subtabs [data-target="library-view-links"]').click()); await W(page, 1500);
      await page.locator("#bookmark-list").getByRole("button", { name: /Actions|More/ }).first().click(); await W(page, 500);
      await page.getByRole("menuitem", { name: /Icon and colour/ }).click(); await W(page, 900);
      await escaped(page, ".look-card .swatch-more"); await pick(page, hex);
      await page.getByRole("button", { name: "Done", exact: true }).last().click(); await W(page, 600);
    }, read: (page) => page.evaluate(async () => (await apiJson("/bookmarks")).find((b) => b.title === "Swept link")?.color) },
  //: Neither keeps anything outside its own editor, so each is read where it lands, without a reload.
  highlight: { now: true, run: async (page, hex) => {
      await page.evaluate(() => switchTab("notes")); await W(page, 600);
      await page.evaluate(() => { const t = document.createElement("textarea"); t.id = "swept-ta"; t.value = "Some words"; t.style.cssText = "position:fixed;left:20px;top:300px;width:320px;height:80px;z-index:5"; document.body.appendChild(t); t.focus(); t.select(); });
      await W(page, 900);
      await page.click(".selection-popup [aria-haspopup]", { timeout: 4000 }); await W(page, 400);
      await page.click("text=Highlight in a colour", { timeout: 4000 }); await W(page, 700);
      await page.locator(".colour-picker:not(.hidden) .swatch-option").nth(2).click(); await W(page, 500);
    }, want: "==pink|Some words==", read: (page) => page.evaluate(() => document.getElementById("swept-ta").value) },
  //: A run's text colour on a board: the pick takes the focus out of the box, which must stay in its edit, take the
  //: colour on the selected words only and save it; Escape puts the typing and the selection back.
  "board-run": { now: true, run: async (page, hex) => {
      await board(page);
      const id = await page.evaluate(async () => {
        const made = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `Swept runs ${Date.now()}` }) });
        await openWhiteboardBoard(made.id);
        window.sweptBoard = made.id;
        const o = await apiJson("/whiteboard/objects", { method: "POST", body: JSON.stringify({ board_id: made.id, kind: "text", x: 40, y: 80, width: 300, height: 100, data: { content: "alpha beta gamma" } }) });
        await fetchWhiteboardState(); renderWhiteboardNow(); selectWbItem("object", o.id);
        window.sweptRun = o.id;
        return o.id;
      });
      const sel = `#wb-html-layer .wb-object[data-id="${id}"] .wb-text-content`;
      await W(page, 600);
      await page.evaluate((s) => { wbBeginTextEdit(document.querySelector(s)); }, sel).catch(() => {});
      if (!(await page.evaluate((s) => !!document.querySelector(s).wbEditorSurface && document.activeElement === document.querySelector(s), sel))) await page.dblclick(sel);
      await W(page, 400);
      await page.evaluate((s) => { const el = document.querySelector(s); el.focus(); el.wbEditorSurface.setSelectionRange(6, 10); document.dispatchEvent(new Event("selectionchange")); }, sel);
      await W(page, 500);
      const open = async () => {
        await page.evaluate(() => document.querySelector("#selection-bar [data-board-run]").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true })));
        await page.waitForSelector("#wb-run-menu:not(.hidden) .swatch-more");
      };
      const more = '#wb-run-menu [aria-label="Text colour"] .swatch-more';
      await open();
      await press(page, more);
      await page.waitForSelector(".colour-picker:not(.hidden) .colour-hex input", { timeout: 6000 });
      await page.keyboard.press("Escape"); await W(page, 700);
      const back = await page.evaluate((s) => { const el = document.querySelector(s), r = el.wbEditorSurface?.selection(); return { focused: document.activeElement === el, from: r?.from, to: r?.to, text: el.wbEditorSurface?.text }; }, sel);
      if (!back.focused || back.from !== 6 || back.to !== 10 || back.text !== "alpha beta gamma") throw new Error(`Escape: ${JSON.stringify(back)}`);
      await open();
      await press(page, more); await pick(page, hex);
      await page.evaluate((s) => document.querySelector(s).blur(), sel); await W(page, 1200);
    },
    read: (page) => page.evaluate(async () => {
      const content = document.querySelector(`#wb-html-layer .wb-object[data-id="${window.sweptRun}"] .wb-text-content`);
      await openWhiteboardBoard(window.sweptBoard); await fetchWhiteboardState();
      const object = wbState.objects.find((o) => o.id === window.sweptRun);
      const hit = /^alpha \{\{ink=([0-9a-f]{6})\|beta\}\} gamma$/.exec(object.data.content);
      return hit && content.querySelector(".text-ink")?.style.color ? `#${hit[1]}` : object.data.content;
    }) },
  //: The laser pointer's colour, chosen while presenting: kept on this device and worn by the pointer's layer.
  laser: { now: true, run: async (page, hex) => {
      await board(page);
      await page.evaluate(async () => {
        const made = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `Swept slides ${Date.now()}` }) });
        await openWhiteboardBoard(made.id);
        await ensureModule("boards");
        await wbCreateObject("frame", { content: "Slide" }, 0, 0, 480, 320);
        wbStartPresenting();
      });
      await W(page, 1200);
      await page.keyboard.press("l"); await W(page, 400);
      const own = async () => {
        if (!(await page.isVisible("#wb-present-laser-opener"))) await page.click("#wb-present-fold button");
        await page.click("#wb-present-laser-opener"); await W(page, 400);
        await page.getByRole("menuitem", { name: "Colour", exact: true }).click(); await W(page, 300);
        await page.getByRole("menuitem", { name: "More colours", exact: true }).click(); await W(page, 500);
        await page.waitForSelector(".colour-picker:not(.hidden) .colour-hex input", { timeout: 6000 });
      };
      const worn = () => page.evaluate(() => `${localStorage.getItem("wb-laser")} ${document.getElementById("wb-laser-layer")?.style.getPropertyValue("--wb-laser")}`);
      await own(); const before = await worn();
      await page.fill(".colour-picker:not(.hidden) .colour-hex input", "#c0ffee");
      await page.press(".colour-picker:not(.hidden) .colour-hex input", "Tab"); await W(page, 300);
      await page.keyboard.press("Escape"); await W(page, 900);
      if ((await worn()) !== before) throw new Error(`Escape: ${before} to ${await worn()}`);
      await own(); await pick(page, hex);
    },
    read: async (page) => {
      const got = await page.evaluate(() => ({ kept: JSON.parse(localStorage.getItem("wb-laser") || "{}").colour, worn: document.getElementById("wb-laser-layer")?.style.getPropertyValue("--wb-laser") }));
      await page.evaluate(() => { localStorage.removeItem("wb-laser"); try { wbStopPresenting(); } catch {} });
      return got.worn?.startsWith("light-dark(") ? got.kept : JSON.stringify(got);
    } },
  //: A map's branch colours made from one colour: kept as the hex, the branches recoloured, one Undo puts it back.
  "map-scheme": { now: true, run: async (page, hex) => {
      await board(page);
      await page.evaluate(async () => {
        const made = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `Swept map ${Date.now()}`, type: "map", layout: "tree-right" }) });
        await openWhiteboardBoard(made.id);
        window.sweptMap = made.id;
      });
      await W(page, 1500);
      await page.evaluate(() => wbMapThemeDialog()); await W(page, 900);
      await press(page, "#wb-map-look .wb-map-own-scheme");
      await page.waitForSelector(".colour-picker:not(.hidden) .colour-hex input", { timeout: 6000 });
      await page.fill(".colour-picker:not(.hidden) .colour-hex input", "#c0ffee");
      await page.press(".colour-picker:not(.hidden) .colour-hex input", "Tab"); await W(page, 300);
      await page.keyboard.press("Escape"); await W(page, 900);
      const none = await page.evaluate(() => wbMapTheme().palette || "");
      if (none) throw new Error(`Escape wrote ${none}`);
      await press(page, "#wb-map-look .wb-map-own-scheme"); await pick(page, hex);
    },
    read: (page) => page.evaluate(async () => {
      const worn = () => `${wbMapTheme().palette || ""} ${wbMapPalette().join()}`;
      const after = wbMapTheme().palette, colours = new Set(wbMapPalette()).size;
      const words = document.querySelector("#wb-map-look select option:checked")?.parentElement.closest("select");
      await wbUndo(); await new Promise((r) => setTimeout(r, 1500));
      const undone = wbMapTheme().palette || "";
      return colours === 8 && !undone ? after : `${after} ${colours} colours, undone to ${worn()} ${words?.value}`;
    }) },
  //: Your look's skin and hair: any colour, drawn on the face and kept by Save.
  face: { run: async (page, hex) => {
      await page.evaluate(async () => { await openSettingsModal("preferences"); }); await W(page, 2500);
      await press(page, "#profile-look-skin .swatch-more"); await pick(page, hex);
      await press(page, "#profile-look-hairtone .swatch-more"); await pick(page, hex);
      const drawn = await page.waitForFunction((h) => decodeURIComponent(document.querySelector("#profile-avatar img")?.src || "").toLowerCase().includes(h), hex, { timeout: 5000 }).then(() => true, () => false);
      if (!drawn) throw new Error("the face does not wear the colour");
      await press(page, "#prefs-save"); await W(page, 1500);
    }, read: async (page) => {
      const style = await page.evaluate(async () => (await apiJson("/preferences")).avatar_style);
      return style.skin === style.hairtone ? style.skin : JSON.stringify(style);
    } },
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
