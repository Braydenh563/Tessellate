// wb1005.js: 4 sweeps of one surface in one file (the scratchpad cap, tests/test_scratchpad_size.py).
// PART picks one: elbow (was wb1005.js PART=elbow), interchange (was wb1005.js PART=interchange), library (was wb1005.js PART=library), zorder (was wb1005.js PART=zorder). With no PART the first runs. Each part is the old file, unchanged.
const PART = process.env.PART || 'elbow';
if (!['elbow', 'interchange', 'library', 'zorder'].includes(PART)) throw new Error('PART must be one of elbow, interchange, library, zorder');

if (PART === 'elbow') {
// Elbow connectors, bends, sliding labels, ER ends and clone-and-connect
// (WHITEBOARD_PLAN Phase B, the features audit W4): an elbow link is drawn
// with right angles only and never through its two shapes; a dragged-in bend
// is saved and the route goes through it; the label slides and keeps its
// place; an ER end draws; Alt+Shift+Right copies a shape and joins it, one
// undo step. Every grip is a named SVG with a title.
//   BASE=http://127.0.0.1:8845 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/wb1005.js PART=elbow
const { openBoard, checker } = require("./wb1005-lib.js");
const { check, summary } = checker();

(async () => {
  const { browser, page, errors, board } = await openBoard({ viewport: { width: Number(process.env.W || 1440), height: Number(process.env.H || 900) } });
  const ids = await page.evaluate(async (bid) => {
    const rect = (x, y) => `M ${x} ${y} L ${x + 120} ${y} L ${x + 120} ${y + 70} L ${x} ${y + 70} Z`;
    const shape = async (x, y) => (await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({
      data: JSON.stringify({ d: rect(x, y), shape: "rect", color: "#335599", width: 2 }), x: 0, y: 0, z: 1, board_id: bid,
    }) })).id;
    const a = await shape(0, 0);
    const b = await shape(320, 220);
    const link = (await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({
      data: JSON.stringify({ type: "link-curved", sourceId: a, sourceKind: "sketch", targetId: b, targetKind: "sketch", color: "#222222", width: 2, endCap: "arrow", label: "yes" }),
      x: 0, y: 0, z: 1, board_id: bid,
    }) })).id;
    await fetchWhiteboardState();
    renderWhiteboardNow();
    wbZoomToFit();
    selectWbItem("sketch", link);
    return { a, b, link };
  }, board.id);
  await page.waitForTimeout(700);

  // Line shape: elbow, from the context bar.
  //: The bar's selects are enhanced (a styled button over a hidden native
  //: select), so "shown" is the group's box and a choice is a change event.
  const pick = (id, value) => page.evaluate(([id, value]) => {
    const el = document.getElementById(id);
    el.value = value;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }, [id, value]);
  const routeBar = await page.evaluate(() => {
    const el = document.getElementById("wb-prop-route");
    const group = el?.closest(".wb-context-group");
    return group && !group.classList.contains("hidden") && !document.getElementById("wb-context").classList.contains("hidden") ? el.value : null;
  });
  check("the bar shows the line shape for a selected connector", routeBar === "curved", routeBar);
  await pick("wb-prop-route", "elbow");
  await page.waitForTimeout(900);
  const geometry = await page.evaluate((ids) => {
    const d = document.querySelector(`.sketch-group[data-id="${ids.link}"] .sketch-path`).getAttribute("d");
    const shaft = d.split(/\s(?=M)/)[0];
    const pts = [...shaft.matchAll(/[ML] (-?[\d.]+) (-?[\d.]+)/g)].map((m) => ({ x: Number(m[1]), y: Number(m[2]) }));
    const boxes = [ids.a, ids.b].map((id) => wbItemBBox("sketch", wbFindItem("sketch", id)));
    const crosses = (p, q, b) => Math.min(p.x, q.x) < b.maxX - 1 && Math.max(p.x, q.x) > b.minX + 1 && Math.min(p.y, q.y) < b.maxY - 1 && Math.max(p.y, q.y) > b.minY + 1;
    const segs = pts.slice(1).map((q, i) => [pts[i], q]);
    const parsed = JSON.parse(wbFindItem("sketch", ids.link).data);
    return {
      n: pts.length,
      square: segs.every(([p, q]) => Math.abs(p.x - q.x) < 0.5 || Math.abs(p.y - q.y) < 0.5),
      clear: segs.every(([p, q]) => !boxes.some((b) => crosses(p, q, b))),
      stored: [parsed.type, parsed.route],
      announced: document.getElementById("wb-announcer")?.textContent,
    };
  }, ids);
  check("an elbow turns only at right angles", geometry.square && geometry.n >= 3, geometry);
  check("and goes round both shapes", geometry.clear, geometry);
  check("stored as a straight link with an elbow route", geometry.stored[0] === "link-straight" && geometry.stored[1] === "elbow", geometry.stored);
  check("the change is announced", /elbow/i.test(geometry.announced || ""), geometry.announced);

  // A bend: drag the add grip on the longest run.
  const add = await page.evaluate(() => {
    const grips = [...document.querySelectorAll(".wb-link-waypoint-add")];
    const r = grips[Math.floor(grips.length / 2)]?.getBoundingClientRect();
    const at = r ? { x: r.x + r.width / 2, y: r.y + r.height / 2 } : null;
    const hit = at ? document.elementFromPoint(at.x, at.y) : null;
    return { n: grips.length, titled: grips.every((g) => g.querySelector("title")?.textContent), at, hit: hit ? `${hit.tagName}.${hit.getAttribute("class")}` : null };
  });
  check("an elbow shows grips to add a bend, each titled", add.n >= 1 && add.titled, add);
  if (add.at) {
    await page.mouse.move(add.at.x, add.at.y);
    await page.mouse.down();
    await page.mouse.move(add.at.x + 40, add.at.y + 60, { steps: 6 });
    await page.mouse.up();
    await page.waitForTimeout(900);
  }
  const bent = await page.evaluate((id) => {
    const parsed = JSON.parse(wbFindItem("sketch", id).data);
    const handles = document.querySelectorAll(".wb-link-waypoint-handle").length;
    return { points: parsed.points || [], handles };
  }, ids.link);
  check("a dragged bend is saved", bent.points.length === 1, bent);
  check("and is a grip of its own", bent.handles === 1, bent);
  await page.evaluate(() => wbUndo());
  await page.waitForTimeout(800);
  const undone = await page.evaluate((id) => JSON.parse(wbFindItem("sketch", id).data).points || [], ids.link);
  check("Undo takes the bend back", undone.length === 0, undone);

  // The label slides.
  await page.evaluate((id) => { clearWbSelection(); selectWbItem("sketch", id); }, ids.link);
  await page.waitForTimeout(500);
  const before = await page.evaluate((id) => {
    const l = document.querySelector(`.sketch-group[data-id="${id}"] .wb-link-label`);
    //: The words are their own handle (whiteboard-sketch-text.js wbWireLinkLabelDrag); the separate grip went.
    const g = l?.getBoundingClientRect();
    return { x: Number(l.getAttribute("x")), y: Number(l.getAttribute("y")), grip: g ? { x: g.x + g.width / 2, y: g.y + g.height / 2 } : null };
  }, ids.link);
  check("the label has a grip", Boolean(before.grip && before.grip.x), before);
  if (before.grip) {
    await page.mouse.move(before.grip.x, before.grip.y);
    await page.mouse.down();
    const start = await page.evaluate((id) => {
      const g = document.querySelector(`.sketch-group[data-id="${id}"] .sketch-path`);
      const path = g.getAttribute("d").split(/\s(?=M)/)[0];
      const m = path.match(/^M (-?[\d.]+) (-?[\d.]+)/);
      const svg = document.getElementById("wb-svg-layer");
      const pt = svg.createSVGPoint();
      pt.x = Number(m[1]); pt.y = Number(m[2]);
      const s = pt.matrixTransform(document.getElementById("wb-zoom-group").getScreenCTM());
      return { x: s.x, y: s.y };
    }, ids.link);
    await page.mouse.move(start.x + 10, start.y + 2, { steps: 8 });
    await page.mouse.up();
    await page.waitForTimeout(900);
  }
  const slid = await page.evaluate((id) => {
    const parsed = JSON.parse(wbFindItem("sketch", id).data);
    const l = document.querySelector(`.sketch-group[data-id="${id}"] .wb-link-label`);
    return { t: parsed.label_t, x: Number(l.getAttribute("x")), y: Number(l.getAttribute("y")) };
  }, ids.link);
  check("a dragged label saves where it sits along the line", typeof slid.t === "number" && slid.t < 0.4, slid);
  check("and is drawn there", Math.hypot(slid.x - before.x, slid.y - before.y) > 20, { before, slid });

  // An ER end.
  await pick("wb-prop-endcap", "er-zero-many");
  await page.waitForTimeout(700);
  const er = await page.evaluate((id) => {
    const d = document.querySelector(`.sketch-group[data-id="${id}"] .sketch-path`).getAttribute("d");
    return { subpaths: d.split(/\s(?=M)/).length, cap: JSON.parse(wbFindItem("sketch", id).data).endCap };
  }, ids.link);
  check("an ER end (zero or many) is stored and drawn", er.cap === "er-zero-many" && er.subpaths >= 4, er);

  // Clone and connect.
  await page.evaluate((a) => { clearWbSelection(); selectWbItem("sketch", a); }, ids.a);
  await page.waitForTimeout(400);
  const grips = await page.evaluate(() => [...document.querySelectorAll(".wb-clone-grip")].map((g) => g.querySelector("title")?.textContent));
  //: Four since the arrow above moved clear of the rotate grip (whiteboard-place.js WB_CLONE_GRIP_DIRS).
  check("four clone arrows round a selected shape, each titled", grips.length === 4 && grips.every(Boolean), grips);
  const counts = () => page.evaluate(() => ({ sketches: wbState.sketches.length }));
  const c0 = await counts();
  await page.focus("#whiteboard-container").catch(() => {});
  await page.keyboard.press("Alt+Shift+ArrowRight");
  await page.waitForTimeout(1200);
  const c1 = await counts();
  const cloned = await page.evaluate((a) => {
    const sel = wbSelectedItem;
    const src = wbItemBBox("sketch", wbFindItem("sketch", a));
    const copy = sel ? wbItemBBox(sel.kind, wbFindItem(sel.kind, sel.id)) : null;
    return { sel, right: copy && copy.minX > src.maxX, level: copy && Math.abs(copy.minY - src.minY) < 1, said: document.getElementById("wb-announcer")?.textContent };
  }, ids.a);
  check("Alt+Shift+Right makes a copy and a connector", c1.sketches === c0.sketches + 2, { c0, c1 });
  check("the copy is to the right, level, and selected", cloned.right && cloned.level && cloned.sel?.id !== ids.a, cloned);
  await page.evaluate(() => wbUndo());
  await page.waitForTimeout(900);
  const c2 = await counts();
  check("one Undo takes both back", c2.sketches === c0.sketches, { c0, c2 });

  check("no console errors", errors.length === 0, errors);
  summary();
  await browser.close();
})();
}

if (PART === 'interchange') {
// A board in and out as text (W5): Insert, Mermaid, draw.io or board SVG brings a
// pasted flowchart in as shapes and connectors, one undo step; an SVG the
// board exported carries the board and comes back as items, connectors
// rejoined; Export lists Outline and Mermaid on a board and not on a map.
//   BASE=http://127.0.0.1:8845 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/wb1005.js PART=interchange
const { openBoard, checker } = require("./wb1005-lib.js");
const { check, summary } = checker();
const W = Number(process.env.W || 1440);

(async () => {
  const { browser, page, errors } = await openBoard({ viewport: { width: W, height: W < 600 ? 844 : 900 } });
  await page.evaluate(() => wbRunCommand("import-diagram"));
  await page.waitForTimeout(400);
  const open = await page.evaluate(() => ({ open: document.getElementById("wb-import-dialog").open, focus: document.activeElement?.id }));
  check("Insert, Mermaid, draw.io or board SVG opens the dialog on the text", open.open && open.focus === "wb-import-text", open);
  await page.fill("#wb-import-text", "flowchart TD\n  A[Start] --> B{Ready?}\n  B -->|yes| C[Ship it]\n  B -- no --> A");
  await page.click("#wb-import-go");
  await page.waitForTimeout(1500);
  const made = await page.evaluate(() => {
    const parsed = wbState.sketches.map((s) => JSON.parse(s.data));
    return {
      shapes: parsed.filter((p) => p.d).map((p) => p.label),
      links: parsed.filter((p) => String(p.type || "").startsWith("link-")).map((p) => [p.route, p.label || ""]),
    };
  });
  check("three shapes with their words", JSON.stringify(made.shapes.sort()) === JSON.stringify(["Ready?", "Ship it", "Start"]), made);
  check("three elbow connectors, the labels kept", made.links.length === 3 && made.links.every((l) => l[0] === "elbow") && made.links.some((l) => l[1] === "yes"), made.links);
  await page.evaluate(() => wbUndo());
  await page.waitForTimeout(900);
  const undone = await page.evaluate(() => wbState.sketches.length);
  check("one Undo takes the whole flowchart back", undone === 0, undone);
  await page.evaluate(() => wbRedo());
  await page.waitForTimeout(900);

  // The SVG round trip.
  const round = await page.evaluate(async () => {
    const before = wbState.sketches.length;
    const { svg } = wbBuildExportSvg("whole");
    const withBoard = svg.replace(/(<svg[^>]*>)/, `$1${wbBoardSvgMetadata(wbExportRows("whole"))}`);
    await wbImportText(withBoard);
    await new Promise((r) => setTimeout(r, 600));
    const parsed = wbState.sketches.map((s) => JSON.parse(s.data));
    const ids = new Set(wbState.sketches.map((s) => s.id));
    const links = parsed.filter((p) => String(p.type || "").startsWith("link-"));
    return { before, after: wbState.sketches.length, joined: links.every((l) => ids.has(l.sourceId) && ids.has(l.targetId)) };
  });
  check("an exported SVG comes back as the shapes and connectors", round.after === round.before * 2 && round.joined, round);

  // The export dialog's formats.
  const formats = await page.evaluate(() => wbExportBoard.sweep.WB_EXPORT_FORMATS.filter((f) => (!f.map || wbIsMap()) && (!f.board || !wbIsMap())).map((f) => f.value));
  check("a board exports Outline and Mermaid", formats.includes("outline") && formats.includes("mermaid") && !formats.includes("opml"), formats);
  const mermaid = await page.evaluate(() => wbBoardToMermaid(wbState));
  check("and its Mermaid names the joins", /-->\|yes\|/.test(mermaid), mermaid);
  check("no console errors", errors.length === 0, errors);
  summary();
  await browser.close();
})();
}

if (PART === 'library') {
// The board's sidebar and object library (WHITEBOARD_PLAN decisions 25, 26).
// The features audit's acceptance: save 3 linked shapes, place twice: 6 items,
// 4 links... (here 2 links per placement of a pair: the counts below), 2 undo
// steps; export, delete, import: the same; keyboard-only placement announced;
// 0 console errors at 1440, 820 and 390.
//   BASE=http://127.0.0.1:8845 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/wb1005.js PART=library
// W=1440 (default) | 820 | 390; THEME=dark; SHOTS=<dir> for screenshots.
const { openBoard, checker } = require("./wb1005-lib.js");
const { check, summary } = checker();
const W = +(process.env.W || 1440);
const SHOTS = process.env.SHOTS || "";

(async () => {
  const phone = W < 600;
  const { browser, page, errors, board } = await openBoard({
    viewport: { width: W, height: phone ? 844 : 900 },
    boot: phone ? { hasTouch: true, isMobile: true } : {},
  });
  const counts = () => page.evaluate(() => ({
    shapes: (wbState.sketches || []).filter((s) => !/"type"\s*:\s*"link-/.test(s.data)).length,
    links: (wbState.sketches || []).filter((s) => /"type"\s*:\s*"link-/.test(s.data)).length,
    objects: (wbState.objects || []).length,
  }));

  // 1. The sidebar opens from the top bar on the Library tab.
  await page.click("#wb-add-note");
  await page.waitForTimeout(1200);
  const opened = await page.evaluate(() => {
    const panel = document.getElementById("wb-sidebar-panel");
    const side = document.getElementById("wb-sidebar").getBoundingClientRect();
    const canvas = document.getElementById("whiteboard-container").getBoundingClientRect();
    return {
      open: !panel.classList.contains("hidden"),
      tiles: document.querySelectorAll("#wb-lib-list .wb-lib-tile").length,
      groups: [...document.querySelectorAll("#wb-lib-list .wb-lib-group-head span:nth-child(2)")].map((s) => s.textContent),
      inside: side.left >= canvas.left - 1 && side.right <= canvas.right + 1 && side.bottom <= canvas.bottom + 1,
      hscroll: document.getElementById("wb-sidebar-panel").scrollWidth > document.getElementById("wb-sidebar-panel").clientWidth + 1,
    };
  });
  check(`${W}: the Library button opens the sidebar's library`, opened.open && opened.tiles > 20, opened);
  check(`${W}: the built-in sets are there`, ["General", "Flowchart", "Arrows", "Frames", "Icons", "Yours"].every((g) => opened.groups.includes(g)), opened.groups);
  check(`${W}: the sidebar sits inside the board, no sideways scroll`, opened.inside && !opened.hscroll, opened);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/wblib-${W}-${process.env.THEME || "light"}.png` });

  // 2. Search, then the keyboard: Enter places the decision diamond, announced.
  await page.fill("#wb-lib-search", "decision");
  await page.waitForTimeout(300);
  const found = await page.evaluate(() => [...document.querySelectorAll("#wb-lib-list .wb-lib-tile .wb-lib-name")].map((n) => n.textContent));
  check(`${W}: search finds the decision shape`, found.includes("Decision"), found);
  const c0 = await counts();
  await page.focus("#wb-lib-search");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(1200);
  const c1 = await counts();
  const said = await page.textContent("#wb-announcer");
  check(`${W}: Enter places it from the keyboard`, c1.shapes === c0.shapes + 1, { c0, c1 });
  check(`${W}: and it is announced`, /Placed Decision/.test(said), said);
  const placed = await page.evaluate(() => {
    const s = (wbState.sketches || []).at(-1);
    const d = JSON.parse(s.data);
    return { shape: d.shape, fill: d.fill, ref: d.library_ref, selected: wbSelectedItem?.id === s.id, kind: wbUpdateContextBar.sweep?.wbContextKindOf?.() };
  });
  check(`${W}: it is a fillable, selected shape that remembers its source`, placed.shape === "custom" && placed.selected && placed.ref?.builtin === "flowchart/decision", placed);
  // Shift+Enter: a process box joined to the selected diamond.
  await page.fill("#wb-lib-search", "process");
  await page.waitForTimeout(300);
  await page.focus("#wb-lib-search");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Shift+Enter");
  await page.waitForTimeout(1500);
  const c2 = await counts();
  check(`${W}: Shift+Enter places it joined to the selection`, c2.shapes === c1.shapes + 1 && c2.links === c1.links + 1, { c1, c2 });
  // One undo takes the joined place back whole.
  await page.evaluate(() => wbUndo());
  await page.waitForTimeout(1000);
  const c3 = await counts();
  check(`${W}: one Undo takes the placement and its link back`, c3.shapes === c1.shapes && c3.links === c1.links, { c1, c3 });

  // 3. Save three linked shapes, place twice: 6 shapes, 4 links, 2 undo steps.
  const ids = await page.evaluate(async (bid) => {
    const make = async (x) => (await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({
      data: JSON.stringify({ d: `M ${x} 600 L ${x + 100} 600 L ${x + 100} 660 L ${x} 660 Z`, shape: "rect", color: "#335599", width: 2 }),
      x: 0, y: 0, z: 5, board_id: bid,
    }) })).id;
    const a = await make(0), b = await make(200), c = await make(400);
    for (const [s, t] of [[a, b], [b, c]]) {
      await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({
        data: JSON.stringify({ type: "link-straight", sourceId: s, sourceKind: "sketch", targetId: t, targetKind: "sketch", color: "#000000" }),
        x: 0, y: 0, z: 1, board_id: bid,
      }) });
    }
    await fetchWhiteboardState();
    renderWhiteboardNow();
    clearWbSelection();
    for (const id of [a, b, c]) wbMultiSelection.add(wbMultiKey("sketch", id));
    return [a, b, c];
  }, board.id);
  await page.evaluate(() => { window.promptDialog = async () => "Three in a row"; });
  await page.evaluate(() => wbRunCommand("save-selection"));
  await page.waitForTimeout(1200);
  const saved = await page.evaluate(async () => (await apiJson("/board-library")).items.find((i) => i.name === "Three in a row"));
  check(`${W}: the selection saves to Yours with its two links`, saved && saved.payload.items.length === 3 && saved.payload.links.length === 2, saved?.payload && { items: saved.payload.items.length, links: saved.payload.links.length });
  const before = await counts();
  const undoDepth = await page.evaluate(() => wbPushUndo.sweep.undoDepth);
  await page.evaluate(async () => {
    await wbLoadLibrary({ force: true });
    const entry = wbLibEntries().find((e) => e.name === "Three in a row");
    await wbLibPlace(entry, [2000, 0]);
    await wbLibPlace(entry, [2000, 600]);
  });
  await page.waitForTimeout(800);
  const after = await counts();
  const undoAfter = await page.evaluate(() => wbPushUndo.sweep.undoDepth);
  check(`${W}: placed twice: 6 shapes and 4 links more`, after.shapes - before.shapes === 6 && after.links - before.links === 4, { before, after });
  check(`${W}: as two undo steps`, undoAfter - undoDepth === 2, { undoDepth, undoAfter });

  // 4. Export, delete, import: the same item comes back with a new id.
  const round = await page.evaluate(async (id) => {
    const lib = await apiJson("/board-library");
    const res = await api(`/board-library/export?library_id=${lib.yours_id}`);
    const file = await res.json();
    await apiJson(`/board-library/${id}`, { method: "DELETE" });
    const out = await apiJson("/board-library/import", { method: "POST", body: JSON.stringify(file) });
    const back = (await apiJson(`/board-library?library_id=${out.library.id}`)).items.find((i) => i.name === "Three in a row");
    return { items: out.items, back: back && { id: back.id, n: back.payload.items.length, links: back.payload.links.length } };
  }, saved.id);
  check(`${W}: export, delete, import gives it back with a new id`, round.back && round.back.id !== saved.id && round.back.n === 3 && round.back.links === 2, round);

  // 5. Favourite from the keyboard, the Notes and Layers tabs.
  await page.evaluate(() => wbOpenSidebar("library"));
  await page.fill("#wb-lib-search", "");
  await page.waitForTimeout(400);
  await page.focus("#wb-lib-search");
  await page.keyboard.press("ArrowDown");
  const ref = await page.evaluate(() => document.activeElement?.dataset.ref);
  const isFav = () => page.evaluate((r) => [...document.querySelectorAll('#wb-lib-list .wb-lib-group[data-group="favourites"] .wb-lib-tile')].some((t) => t.dataset.ref === r), ref);
  const was = await isFav();
  await page.keyboard.press("f");
  await page.waitForTimeout(1200);
  const now = await isFav();
  check(`${W}: F on a tile stars or unstars it`, Boolean(ref) && now !== was, { ref, was, now });
  check(`${W}: the focus stays on that tile`, await page.evaluate((r) => document.activeElement?.dataset.ref === r, ref));
  await page.click(phone ? "#wb-sidebar-close" : '#wb-sidebar [data-side-tab="layers"]');
  if (phone) {
    await page.evaluate(() => wbOpenSidebar("layers"));
  }
  await page.waitForTimeout(500);
  const layers = await page.evaluate(() => ({
    rows: document.querySelectorAll("#wb-layers-tree [role='treeitem']").length,
    heads: [...document.querySelectorAll("#wb-layers-tree .wb-layer-head")].map((h) => h.textContent),
    named: [...document.querySelectorAll("#wb-layers-tree [role='treeitem']")].every((r) => r.getAttribute("aria-label")),
  }));
  check(`${W}: Layers lists every item, each named`, layers.rows >= 10 && layers.named, layers);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/wblayers-${W}-${process.env.THEME || "light"}.png` });
  check(`${W}: no console errors`, errors.length === 0, errors);
  summary();
  await browser.close();
})();
}

if (PART === 'zorder') {
// FEAT-07: Bring forward is one step; Ctrl+] is the front. The command table
// drives the Arrange menu, the palette and the shortcut sheet (FEAT-11, 19).
//   BASE=http://127.0.0.1:8845 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/wb1005.js PART=zorder
const { openBoard, checker } = require("./wb1005-lib.js");
const { check, summary } = checker();

(async () => {
  const { browser, page, errors, board } = await openBoard({ viewport: { width: +(process.env.W || 1440), height: 900 } });
  const ids = await page.evaluate(async (bid) => {
    const out = [];
    for (const [i, color] of [["A", "#d33"], ["B", "#3d3"], ["C", "#33d"]].entries()) {
      const x = 100 + i * 30;
      const d = `M${x} 100 L${x + 120} 100 L${x + 120} 220 L${x} 220 Z`;
      const made = await apiJson("/whiteboard/sketches", { method: "POST", body: JSON.stringify({
        data: JSON.stringify({ d, color: color[1], width: 3, shape: "rect", fill: color[1], fillOpacity: 1 }),
        x: 0, y: 0, z: 5, board_id: bid,
      }) });
      out.push(made.id);
    }
    await fetchWhiteboardState();
    renderWhiteboardNow();
    return out;
  }, board.id);
  const domOrder = () => page.evaluate((ids) => [...document.querySelectorAll("#wb-zoom-group g.sketch-group")]
    .map((g) => ["A", "B", "C"][ids.indexOf(Number(g.__data__?.id))]).filter(Boolean).join(""), ids);
  check("three tied shapes paint A, B, C", (await domOrder()) === "ABC", await domOrder());
  await page.evaluate((id) => { selectWbItem("sketch", id); }, ids[0]);
  await page.focus("#whiteboard-container");
  await page.keyboard.press("]");
  await page.waitForTimeout(600);
  check("] on A passes one shape: B, A, C", (await domOrder()) === "BAC", await domOrder());
  await page.keyboard.press("Control+]");
  await page.waitForTimeout(600);
  check("Ctrl+] takes A to the front", (await domOrder()) === "BCA", await domOrder());
  await page.keyboard.press("Control+z");
  await page.waitForTimeout(600);
  check("Undo puts the front back to one step", (await domOrder()) === "BAC", await domOrder());
  await page.keyboard.press("[");
  await page.waitForTimeout(600);
  check("[ on A sends it back one: A, B, C", (await domOrder()) === "ABC", await domOrder());
  check("the step is announced", (await page.textContent("#wb-announcer")).length > 0);

  // The Arrange menu: the four order rows, Group and Lock.
  await page.click('[aria-controls="wb-arrange-menu"]');
  await page.waitForTimeout(300);
  //: The order rows are the "Order" group's flyout since INBOX 1564 (wbFoldMenuSubmenus), a
  //: .wb-board-menu of its own that may sit outside #wb-arrange-menu once open.
  await page.evaluate(() => [...document.querySelectorAll("#wb-arrange-menu .has-submenu")].find((b) => /Order/.test(b.textContent))?.click());
  await page.waitForTimeout(300);
  const rows = await page.evaluate(() => [...document.querySelectorAll(".wb-board-menu [data-wb-cmd]")]
    .filter((b) => b.offsetParent).map((b) => b.dataset.wbCmd));
  check("Arrange shows the four order rows and Group and Lock",
    ["order-forward", "order-backward", "order-front", "order-back", "group", "lock"].every((c) => rows.includes(c)), rows);
  const muted = await page.evaluate(() => document.querySelector('#wb-arrange-menu [data-wb-cmd="align-left"]').getAttribute("aria-disabled"));
  check("align is muted with one item selected", muted === "true", muted);
  await page.click('.wb-board-menu [data-wb-cmd="order-front"] >> visible=true');
  await page.waitForTimeout(600);
  check("the menu's Bring to front runs", (await domOrder()) === "BCA", await domOrder());

  // The palette's board group.
  await page.keyboard.press("Escape");
  await page.evaluate((id) => selectWbItem("sketch", id), ids[1]);
  const palette = await page.evaluate(() => wbPaletteCommands().map((r) => r.label));
  check("the palette lists 40 or more board commands with a shape selected", palette.length >= 40, palette.length);
  await page.focus("#whiteboard-container");
  await page.keyboard.press("Control+k");
  await page.waitForTimeout(500);
  await page.keyboard.type("bring to front");
  await page.waitForTimeout(500);
  const found = await page.evaluate(() => document.querySelector("#finder-overlay")?.innerText || "");
  check("typing a board action's name finds it", /Bring to front/.test(found), found.slice(0, 300));
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);

  // The shortcut sheet's whiteboard section.
  await page.evaluate(() => openShortcuts());
  await page.waitForTimeout(400);
  const sheet = await page.evaluate(() => document.querySelectorAll("#shortcut-list-whiteboard li").length);
  check("the shortcut sheet lists the board's keys", sheet >= 30, sheet);
  await page.evaluate(() => closeShortcuts());

  // The right-click menu: the same four words.
  await page.evaluate((id) => selectWbItem("sketch", id), ids[1]);
  const menu = await page.evaluate(() => {
    const m = wbOpenContextMenuFor.sweep.wbBuildContextMenu("sketch");
    return m.innerText;
  });
  check("the right-click menu names the four steps", ["Bring forward", "Send backward", "Bring to front", "Send to back"].every((w) => menu.includes(w)), menu);
  check("no console errors", errors.length === 0, errors);
  summary();
  await browser.close();
})();
}
