// The faces that come with the app but not with the page (L-general-4817): none fetched while none is chosen, each list
// row in its own face, a chosen one measured where the app measures words (a board's shape, the note editor, the graph)
// and written into a board's picture, and only the letters in use fetched at the next start.
// SCRATCH=<dir> BASE=<url> [W=390] node scratchpad/ui-sweeps/fonts4817.js
const { boot } = require("./lib.js");
const W = Number(process.env.W || 1280);
const FACES = { lexend: "Lexend", literata: "Literata", opendyslexic: "OpenDyslexic" };
(async () => {
  const { page, browser } = await boot({ viewport: { width: W, height: 860 } });
  const bad = [];
  const errors = [];
  const files = [];
  const ok = (what, pass, got) => { console.log(pass ? "ok " : "BAD", what, got ?? ""); if (!pass) bad.push(what); };
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 160)));
  page.on("request", (r) => /fonts-lazy|vendor\/(lexend|literata|opendyslexic)/.test(r.url()) && files.push(r.url().split("/").pop().split("?")[0]));
  const settle = (ms = 700) => page.waitForTimeout(ms);
  await page.reload({ waitUntil: "domcontentloaded" });
  await settle(4000);
  ok("nothing fetched while no face is chosen", files.length === 0, files.join());

  // --- the lists, each row in its own face
  await page.evaluate(() => openSettingsModal("appearance"));
  await settle(1500);
  await page.evaluate(() => [...document.querySelectorAll("#settings-modal [role=tab], #settings-modal button")].find((n) => n.offsetHeight && n.innerText.trim() === "Text & layout")?.click());
  await settle(700);
  for (const id of ["font-seg", "note-font"]) {
    await page.evaluate((x) => document.getElementById(x).scrollIntoView({ block: "center" }), id);
    await page.evaluate((x) => {
      const select = document.getElementById(x);
      (select.closest(".select-wrap, .custom-select") || select.parentElement).querySelector("button").click();
    }, id);
    await settle(900);
    const rows = await page.evaluate(() => [...document.querySelectorAll(".select-option")].filter((n) => n.offsetHeight).map((n) => {
      const face = getComputedStyle(n).fontFamily.split(",")[0].replace(/"/g, "");
      return { says: n.innerText.trim(), face, there: document.fonts.check(`16px "${face}"`, "Abc"), over: n.scrollWidth > n.clientWidth + 1 };
    }));
    for (const face of Object.values(FACES)) ok(`${id}: ${face} in its own face`, rows.some((r) => r.says.startsWith(face) && r.face === face && r.there && !r.over));
    if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}-${id}.png` });
    await page.keyboard.press("Escape");
    await settle(300);
  }
  await page.evaluate(() => document.querySelector("#settings-modal .modal-close, #settings-modal [data-close]")?.click());

  // --- a board's shape is wrapped by the widths of the face it is drawn in
  await page.evaluate(async () => {
    switchTab("library");
    await new Promise((r) => setTimeout(r, 1000));
    document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]').click();
    for (let i = 0; i < 40 && typeof initWhiteboard !== "function"; i++) await new Promise((r) => setTimeout(r, 150));
    await new Promise((r) => setTimeout(r, 800));
    await initWhiteboard();
    const board = await apiJson("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "Faces check" }) });
    await openWhiteboardBoard(board.id);
    wbShowCanvasView();
    await fetchWhiteboardState();
    const data = { d: "M 100 100 L 330 100 L 330 260 L 100 260 Z", color: "#888888", width: 3, shape: "rect", label: "Milliliter mmmm will wrap where the words are wide, not where they were" };
    wbState.sketches.push(await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({ board_id: board.id, data: JSON.stringify(data), x: 0, y: 0, z: 1 }) }));
    renderWhiteboardNow();
    await new Promise((r) => setTimeout(r, 500));
  });
  const label = () => page.evaluate(() => {
    const el = document.querySelector(".sketch-label");
    const lines = [...el.querySelectorAll("tspan")];
    return { face: getComputedStyle(el).fontFamily.split(",")[0].replace(/"/g, ""), lines: lines.map((l) => l.textContent), widest: Math.round(Math.max(...lines.map((l) => l.getComputedTextLength()))) };
  });
  const before = await label();
  for (const [key, face] of Object.entries(FACES)) {
    await page.evaluate((f) => { const s = document.getElementById("font-seg"); s.value = f; s.dispatchEvent(new Event("change", { bubbles: true })); }, key);
    await settle(1500);
    const now = await label();
    ok(`${key}: a shape's words are in it and inside it`, now.face === face && now.widest <= 230, `${now.widest}px of 230, ${before.lines.length} to ${now.lines.length} lines`);
    const again = await page.evaluate(() => {
      const el = document.querySelector(".sketch-label");
      const was = [...el.querySelectorAll("tspan")].map((l) => l.textContent).join("|");
      el.__wbKey = null;
      wbLayoutShapeLabel(el.closest(".sketch-group"));
      return new Promise((r) => setTimeout(() => r([was, [...document.querySelectorAll(".sketch-label tspan")].map((l) => l.textContent).join("|")]), 500));
    });
    ok(`${key}: measured again gives the same lines`, again[0] === again[1]);
    const picture = await page.evaluate(async () => {
      const { svg } = wbBuildExportSvg("all");
      const out = await wbInlineSvgImages(svg);
      return { faces: [...out.matchAll(/@font-face\s*\{\s*font-family:\s*"?([\w ]+)/g)].map((m) => m[1]), data: !/url\("?(?!data:)[^)]*woff2/.test(out), kb: Math.round(out.length / 1024), valid: !new DOMParser().parseFromString(out, "image/svg+xml").querySelector("parsererror") };
    });
    ok(`${key}: goes with the board's picture`, picture.valid && picture.data && picture.faces.length > 0 && picture.faces.every((f) => f === face), JSON.stringify(picture));
  }

  // --- the next start, with Lexend chosen and Literata for notes
  await page.evaluate(() => {
    for (const [id, value] of [["font-seg", "lexend"], ["note-font", "literata"]]) {
      const s = document.getElementById(id);
      s.value = value;
      s.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
  await settle(1200);
  files.length = 0;
  await page.reload({ waitUntil: "domcontentloaded" });
  await settle(5000);
  ok("the chosen face is on at the next start", await page.evaluate(() => getComputedStyle(document.body).fontFamily.startsWith("Lexend") && document.fonts.check("16px Lexend")));
  const extra = files.filter((f) => /ext|opendys/.test(f));
  console.log("   fetched:", files.join(" "));
  if (extra.length) console.log("   (letters beyond Latin on this page)");
  ok("no file of a face not chosen", !files.some((f) => /opendys|italic/.test(f)));

  // --- the note editor: the caret is where the letter is
  await page.evaluate(() => switchTab("dashboard"));
  await page.keyboard.press("Control+Shift+N");
  await page.waitForFunction(() => [...document.querySelectorAll(".cm-content")].some((el) => el.offsetHeight), null, { timeout: 8000 }).catch(() => {});
  const caret = await page.evaluate(async () => {
    const box = [...document.querySelectorAll(".cm-content")].find((el) => el.offsetHeight);
    const view = box && (box.cmTile?.view || box.cmView?.view || CM.view.EditorView.findFromDOM(box));
    if (!view) return null;
    view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: "Milliliter mmmm words that are wide" } });
    await new Promise((r) => setTimeout(r, 900));
    const line = view.contentDOM.querySelector(".cm-line");
    const walk = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    range.setStart(walk.nextNode(), 0);
    range.setEnd(range.startContainer, 10);
    const at = view.coordsAtPos(10);
    const got = { face: getComputedStyle(line).fontFamily.split(",")[0].replace(/"/g, ""), off: Math.abs(at.left - range.getBoundingClientRect().right), hit: view.posAtCoords({ x: at.left + 0.5, y: at.top + 4 }) };
    view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: "" } });
    return got;
  });
  ok("the note editor's caret stands at its letter", caret && (caret.face === "Literata" && caret.off < 1 && caret.hit === 10), JSON.stringify(caret));
  ok("no page errors", errors.length === 0, errors.join(" | "));
  if (process.env.SHOT) { await page.evaluate(() => switchTab("dashboard")); await settle(1500); await page.screenshot({ path: `${process.env.SHOT}-page.png` }); }
  await page.evaluate(() => openSettingsModal("appearance"));
  await settle(1500);
  await page.evaluate(() => {
    for (const [id, value] of [["font-seg", "system"], ["note-font", "app"]]) {
      const s = document.getElementById(id);
      s.value = value;
      s.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
  await page.evaluate(() => flushUiState()); // saved with the notebook now, not in 15 s: the next run starts from it
  await settle(800);
  await browser.close();
  console.log(bad.length ? `fonts4817: ${bad.length} BAD` : "fonts4817: OK");
  process.exitCode = bad.length ? 1 : 0;
})();
