// whiteboard-render.js: board init and the render passes.
// Split out of whiteboard.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: The dock's three folded lists (Shapes, Connect, More): each one's button, icon and tools, read from the markup.
//: `last` is what a plain press picks: nothing until a shape is picked (L-whiteboard-1586), the link Connect already
//: draws, never a tool for More, whose press opens the list.
const wbToolFolds = () => ["shape", "connect", "extra"].map((name) => {
  const menu = document.getElementById(`wb-${name}-menu`);
  const icon = document.getElementById(`wb-${name}-toggle-icon`);
  const tools = new Set([...(menu?.querySelectorAll("button[data-tool]") || [])].map((b) => b.dataset.tool));
  return { name, menu, icon, tools, toggle: document.getElementById(`wb-${name}-toggle`), rest: icon?.innerHTML, last: name === "connect" ? "link-straight" : null };
}).filter((fold) => fold.menu && fold.toggle);

//: A fold's button shows its tool in hand and reads as on. Shapes and Connect keep the last; More goes back to its dots.
wbToolFolds.show = (folds, tool, close) => {
  for (const fold of folds) {
    close(fold.menu, fold.toggle);
    const on = fold.tools.has(tool);
    fold.toggle.classList.toggle("active", on);
    if (on && fold.name !== "extra") fold.last = tool;
    const chosen = on && fold.menu.querySelector(`button[data-tool="${tool}"] svg`);
    if (chosen) fold.icon.innerHTML = chosen.innerHTML;
    else if (fold.name === "extra") fold.icon.innerHTML = fold.rest;
  }
};

//: A press picks what the button shows; with that tool already in hand it opens the list, so a finger (no caret on a
//: phone's bar) reaches the other kinds too.
wbToolFolds.wire = (folds, wire) => {
  for (const fold of folds) wire(fold.toggle, fold.menu, () => (fold.tools.has(window.currentTool) ? null : fold.last));
};

//: **The whole bundle before the wiring** (owner report on #222): a board restored with the
//: page opens while the later files are still arriving, and the wiring reaches into them
//: (`wbFmtState` in whiteboard-format.js); a throw there left no handler wired, stuck on one
//: tool. The flag is set first, so a second call adds nothing (tests/test_wb_init_order.py).
async function initWhiteboard() {
  surfaceBuild("board");
  if (wbInitialized) return;
  wbInitialized = true;
  await ensureModule("boards");
  //: Two hooks `selectWbTool` calls, set further down this closure: refreshing
  //: the "Line ends" control when the tool switches between Line and Arrow, and
  //: the phone tools opener's label. Locals since L-whiteboard-53 (nothing
  //: outside this closure read them; freed two shared names).
  let wbRefreshArrowStyleControlRef = null;
  //: A holder, not a `let`, so the tools sheet (whiteboard-toolsheet.js) can set it.
  const wbToolsOpenerSync = { fn: null };
  //: Pan, zoom and gesture listeners (whiteboard-pan.js): it shares only the names passed and returned here.
  wbInitPan({ selectWbTool });
  //: The pen's state in one holder, not four `let`s, so the stroke handlers
  //: (whiteboard-strokes.js) can read and set it from their own file. `abandon` and
  //: `dropLost` are set there too; a tool switch before that has nothing to drop.
  const wbPen = { drawing: false, path: null, data: [] /* array of [x, y] */, width: 3 };
  // Reported directly: a white stroke, hardcoded regardless of theme, on a
  // light-theme board whose background (`--wb-board-bg: var(--modal-bg)`,
  // theme-aware) is itself light, drawing anything was invisible from the
  // first stroke. Defaults to black on light, white on dark, matching
  // whichever the board's own background actually resolves to; a saved
  // choice (persisted the same way the board's own background colour is)
  // always wins over the theme default.
  const savedStroke = prefs.get("wb-stroke-color", null);
  window.currentStrokeColor =
    savedStroke || (document.documentElement.dataset.mode === "dark" ? "#ffffff" : "#000000");
  // Shared with the mousedown handler below, so the cursor preview drawn
  // here is never a different size than what actually gets drawn. Was a
  // fixed `const` (asked about directly: "does the whiteboard have a tool
  // for adjusting pen size... line/shape width?", it didn't), now `let`,
  // driven by `#wb-stroke-width` below, so every closure over this variable
  // (the highlighter's own 4x multiplier, arrowhead length, the saved
  // sketch's own width) picks up a change without needing to be rewired.
  wbPen.width = Number(prefs.get("wb-stroke-width", null)) || 3;
  const strokeWidthInput = document.getElementById("wb-stroke-width");
  const strokeWidthBadge = document.getElementById("wb-stroke-width-badge");
  let strokeWidthBadgeTimer = null;
  function showStrokeWidthBadge() {
    if (!strokeWidthBadge || !strokeWidthInput) return;
    const r = strokeWidthInput.getBoundingClientRect();
    strokeWidthBadge.textContent = `${wbPen.width}px`;
    strokeWidthBadge.style.left = `${r.left + r.width / 2}px`;
    strokeWidthBadge.style.top = `${r.top - 8}px`;
    strokeWidthBadge.classList.remove("hidden");
    clearTimeout(strokeWidthBadgeTimer);
    strokeWidthBadgeTimer = setTimeout(() => strokeWidthBadge.classList.add("hidden"), 900);
  }
  if (strokeWidthInput) {
    strokeWidthInput.value = String(wbPen.width);
    strokeWidthInput.addEventListener("input", (e) => {
      wbPen.width = Number(e.target.value) || 3;
      prefs.set("wb-stroke-width", String(wbPen.width));
      updateWbCursor();
      showStrokeWidthBadge();
    });
  }

  const toolGroup = document.getElementById("wb-tool-group");
  const arrowStyleSelect = document.getElementById("wb-arrow-style");
  // Live-reported: "I selected the line tool and it still drew with an
  // arrow head." Line and Arrow share this one control (asked for
  // directly, so a plain line *can* carry a head), but they used to share
  // a single `currentArrowStyle` value too: so drawing with Arrow first
  // (default "end") left Line permanently defaulting to an arrowhead as
  // well, since nothing ever reset it. Each tool now keeps its own
  // default (Line: none, Arrow: end) and its own localStorage key; the
  // control itself still reads/writes whichever tool is currently active,
  // via `wbCurrentEndStyleKind`/`wbSetCurrentEndStyle` below.
  window.currentLineEndStyle = prefs.get("wb-line-end-style", null) || "none";
  window.currentArrowEndStyle = prefs.get("wb-arrow-style", null) || "end";
  function wbCurrentEndStyleKind() {
    return window.currentTool === "line" ? "line" : "arrow";
  }
  function wbCurrentEndStyle() {
    return wbCurrentEndStyleKind() === "line" ? window.currentLineEndStyle : window.currentArrowEndStyle;
  }
  function wbSetCurrentEndStyle(value) {
    if (wbCurrentEndStyleKind() === "line") {
      window.currentLineEndStyle = value;
      prefs.set("wb-line-end-style", value);
    } else {
      window.currentArrowEndStyle = value;
      prefs.set("wb-arrow-style", value);
    }
  }
  wbRefreshArrowStyleControlRef = () => {
    if (arrowStyleSelect) arrowStyleSelect.value = wbCurrentEndStyle();
  };
  if (arrowStyleSelect) {
    arrowStyleSelect.value = wbCurrentEndStyle();
    arrowStyleSelect.addEventListener("change", (e) => wbSetCurrentEndStyle(e.target.value));
  }
  //: **The mark those ends wear** (the owner, 2026-10-11: "more arrow
  //: options"): any of the selection's end kinds, one remembered choice for
  //: both tools; the ends list above says where it goes.
  const arrowHeadSelect = document.getElementById("wb-arrow-head");
  const endList = document.getElementById("wb-prop-endcap");
  if (arrowHeadSelect && endList && !arrowHeadSelect.options.length) {
    for (const node of endList.children) arrowHeadSelect.append(node.cloneNode(true));
    arrowHeadSelect.querySelector('option[value="none"]')?.remove();
  }
  window.currentArrowHead = WB_CAP_KINDS.includes(prefs.get("wb-arrow-head", null)) ? prefs.get("wb-arrow-head", null) : "arrow";
  if (arrowHeadSelect) {
    arrowHeadSelect.value = window.currentArrowHead;
    arrowHeadSelect.addEventListener("change", (e) => {
      window.currentArrowHead = WB_CAP_KINDS.includes(e.target.value) ? e.target.value : "arrow";
      prefs.set("wb-arrow-head", window.currentArrowHead);
    });
  }

  // Fill/stroke-style controls for the shape tools, asked for directly
  // ("stroke width, style, and colour... fill colour/transparency...
  // options for no border/stroke or background"). Persisted the same way
  // every other drawing preference here already is, so a choice survives a
  // reload instead of resetting to "no fill, solid" every session.
  const fillColorInput = document.getElementById("wb-fill-color");
  const fillOpacityInput = document.getElementById("wb-fill-opacity");
  const fillOnInput = document.getElementById("wb-fill-on");
  const strokeStyleSelect = document.getElementById("wb-stroke-style");
  const strokeNoneInput = document.getElementById("wb-stroke-none");

  window.currentFillColor = prefs.get("wb-fill-color", null) || "#3355ff";
  window.currentFillOpacity = Number(prefs.get("wb-fill-opacity", null) ?? 100);
  window.currentFillNone = prefs.get("wb-fill-none", null) !== "off"; // default on (no fill)
  window.currentDashStyle = prefs.get("wb-stroke-style", null) || "solid";
  window.currentStrokeNone = prefs.get("wb-stroke-none", null) === "on";

  if (fillColorInput) {
    fillColorInput.value = window.currentFillColor;
    fillColorInput.addEventListener("input", (e) => {
      window.currentFillColor = e.target.value;
      prefs.set("wb-fill-color", e.target.value);
    });
  }
  if (fillOpacityInput) {
    fillOpacityInput.value = String(window.currentFillOpacity);
    fillOpacityInput.addEventListener("input", (e) => {
      window.currentFillOpacity = Number(e.target.value);
      prefs.set("wb-fill-opacity", e.target.value);
    });
  }
  //: **The switch says Fill, so on means filled** (INBOX 445). It was the
  //: "no fill" checkbox drawn as a switch labelled Fill: on by default, which
  //: read as "shapes are filled" and drew them hollow, and turning it off
  //: filled them. The stored preference keeps its old meaning (`wb-fill-none`,
  //: "on" for hollow), so nobody's saved choice flips.
  if (fillOnInput) {
    fillOnInput.checked = !window.currentFillNone;
    fillOnInput.addEventListener("change", (e) => {
      window.currentFillNone = !e.target.checked;
      prefs.set("wb-fill-none", e.target.checked ? "off" : "on");
    });
  }
  if (strokeStyleSelect) {
    strokeStyleSelect.value = window.currentDashStyle;
    strokeStyleSelect.addEventListener("change", (e) => {
      window.currentDashStyle = e.target.value;
      prefs.set("wb-stroke-style", e.target.value);
    });
  }
  if (strokeNoneInput) {
    strokeNoneInput.checked = window.currentStrokeNone;
    strokeNoneInput.addEventListener("change", (e) => {
      window.currentStrokeNone = e.target.checked;
      prefs.set("wb-stroke-none", e.target.checked ? "on" : "off");
    });
  }

  // Alignment-guide colours: asked for directly ("colours should be
  // alterable"). `wbAlignGuideColor` already reads localStorage on every
  // guide redraw, so these listeners only need to persist the choice; no
  // live guide is showing while this dropdown is open to also repaint.
  for (const kind of ["edge", "center", "spacing"]) {
    const input = document.getElementById(`wb-guide-color-${kind}`);
    if (!input) continue;
    input.value = wbAlignGuideColor(kind);
    input.addEventListener("input", (e) => {
      prefs.set(`wb-guide-color-${kind}`, e.target.value);
    });
  }

  // The properties panel's own controls: each reads `wbSelectedItem` fresh
  // at change time rather than closing over it, since the panel can stay
  // open across several edits to the same selection. The two lookups these
  // use are module-level (see above `wbCopySelectedStyle`): they read only
  // `wbSelectedItem`/`wbState`, and the copy-style actions need them too.
  document.getElementById("wb-copy-style")?.addEventListener("click", wbCopySelectedStyle);
  document.getElementById("wb-paste-style")?.addEventListener("click", wbPasteCopiedStyle);
  document.getElementById("wb-reset-style")?.addEventListener("click", wbResetSelectedStyle);
  document.getElementById("wb-prop-bold")?.addEventListener("click", () => wbWrapTextSelection("**"));
  document.getElementById("wb-prop-italic")?.addEventListener("click", () => wbWrapTextSelection("*"));
  document.getElementById("wb-prop-bullets")?.addEventListener("click", wbBulletTextLines);
  document.getElementById("wb-prop-align")?.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-align]");
    const item = wbSelectedTextObjectOrNull();
    if (!button || !item) return;
    const before = WB_KIND_INFO.object.payload(item);
    wbPushUndo({ action: "move", kind: "object", id: item.id, before });
    item.data = { ...item.data, align: button.dataset.align };
    wbSaveObject(item);
    wbScheduleRender();
    wbUpdateContextBar();
  });
  document.getElementById("wb-prop-md")?.addEventListener("change", (event) => {
    const item = wbSelectedTextObjectOrNull();
    if (!item) return;
    const before = WB_KIND_INFO.object.payload(item);
    wbPushUndo({ action: "move", kind: "object", id: item.id, before });
    item.data = { ...item.data, md: event.target.checked };
    wbSaveObject(item);
    wbScheduleRender();
  });
  // The context bar's action buttons reuse the keyboard paths exactly
  // (Ctrl+D, [ ], Delete) so the two can never disagree.
  const selBar = document.getElementById("wb-context");
  if (selBar) {
    // Keep the board's focus, but not on the controls people type into or
    // drag: swallowing mousedown on the whole bar took the caret out of the
    // width field and stopped a slider taking a drag at all.
    selBar.addEventListener("mousedown", (e) => {
      if (e.target.closest("input, select, textarea, [contenteditable=true]")) return;
      e.preventDefault();
    });
    const actions = {
      "wb-selbar-duplicate": () => {
        wbDuplicateSelection();
      },
      "wb-selbar-delete": () => deleteWbSelection(),
      "wb-selbar-export": () => wbExportBoard(document.getElementById("wb-selbar-export")),
    };
    for (const [id, fn] of Object.entries(actions)) {
      document.getElementById(id)?.addEventListener("click", (e) => { e.stopPropagation(); fn(); });
    }
  }
  document.getElementById("wb-prop-color")?.addEventListener("change", async (e) => {
    const sketch = wbSelectedSketchOrNull();
    if (sketch) {
      const before = WB_KIND_INFO.sketch.payload(sketch);
      wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before });
      await wbSaveSketchProps(sketch, { color: e.target.value });
      wbScheduleRender();
      return;
    }
    const obj = wbSelectedTextObjectOrNull();
    if (obj) {
      const before = WB_KIND_INFO.object.payload(obj);
      wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
      obj.data = { ...obj.data, color: e.target.value };
      await wbSaveObject(obj);
      wbScheduleRender();
    }
  });
  document.getElementById("wb-prop-width")?.addEventListener("change", async (e) => {
    const sketch = wbSelectedSketchOrNull();
    if (!sketch) return;
    const width = Math.max(1, Math.min(40, Number(e.target.value) || 3));
    const before = WB_KIND_INFO.sketch.payload(sketch);
    wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before });
    await wbSaveSketchProps(sketch, { width });
    wbScheduleRender();
  });
  // Start/end cap dropdowns: independently per end (asked for directly),
  // replacing the single shared "which end gets an arrowhead" control.
  // Shared by both: reads the *other* end's current cap first (from
  // whichever field it's actually stored in, the explicit new one, or
  // the legacy `endStyle` for a link that predates it) so changing one end
  // never silently resets the other.
  async function wbSetCap(which, value) {
    const sketch = wbSelectedSketchOrNull();
    if (!sketch) return;
    const before = WB_KIND_INFO.sketch.payload(sketch);
    wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before });
    let linkParsed = null;
    try {
      const candidate = JSON.parse(sketch.data);
      if (candidate && (candidate.type || "").startsWith("link-")) linkParsed = candidate;
    } catch { /* not a link */ }
    if (linkParsed) {
      // A link's caps are computed at render time from `startCap`/`endCap`
      // (`wbLinkPathD`), not baked into a stored path the way a drawn
      // arrow's is: nothing to regenerate, just persist the choice.
      const current = wbLinkCaps(linkParsed);
      current[which] = value;
      await wbSaveSketchProps(sketch, {
        startCap: current.startCap, endCap: current.endCap, endStyle: undefined, ...wbCapSizeFields(current),
      });
      wbScheduleRender();
      return;
    }
    const parsed = wbSketchParsedData(sketch);
    if (!wbSketchTakesCaps(parsed)) return;
    const current = wbSketchCaps(parsed);
    current[which] = value;
    const headLen = (parsed.width || wbPen.width) * 4 + 6;
    const newD = wbRegenerateShapeCaps(parsed.d, current.startCap, current.endCap, headLen, current);
    await wbSaveSketchProps(sketch, { d: newD, startCap: current.startCap, endCap: current.endCap, ...wbCapSizeFields(current) });
    wbScheduleRender();
  }
  document.getElementById("wb-prop-startsize")?.addEventListener("change", (e) => wbSetCap("startSize", e.target.value));
  document.getElementById("wb-prop-endsize")?.addEventListener("change", (e) => wbSetCap("endSize", e.target.value));
  document.getElementById("wb-prop-startcap")?.addEventListener("change", (e) => wbSetCap("startCap", e.target.value));
  document.getElementById("wb-prop-route")?.addEventListener("change", (e) => wbSetLinkRoute(e.target.value));
  document.getElementById("wb-prop-label")?.addEventListener("click", () => {
    const sketch = wbSelectedItem?.kind === "sketch" ? wbFindItem("sketch", wbSelectedItem.id) : null;
    if (sketch) wbEditLinkLabel(sketch);
  });
  document.getElementById("wb-prop-endcap")?.addEventListener("change", (e) => wbSetCap("endCap", e.target.value));
  document.getElementById("wb-prop-bg")?.addEventListener("change", async (e) => {
    const obj = wbSelectedTextObjectOrNull();
    if (!obj) return;
    const before = WB_KIND_INFO.object.payload(obj);
    wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
    obj.data = { ...obj.data, bg: e.target.value };
    document.getElementById("wb-prop-bg-none").checked = false;
    await wbSaveObject(obj);
    wbScheduleRender();
  });
  document.getElementById("wb-prop-bg-none")?.addEventListener("change", async (e) => {
    const obj = wbSelectedTextObjectOrNull();
    if (!obj) return;
    const before = WB_KIND_INFO.object.payload(obj);
    wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
    // "transparent" is a real, distinguishable value, `bg || ""` (the
    // render path) would otherwise fall back to the CSS default translucent
    // panel look for an empty string, not the "no fill at all" this asks
    // for. Asked for directly: "options for no border/stroke or background".
    obj.data = { ...obj.data, bg: e.target.checked ? "transparent" : document.getElementById("wb-prop-bg").value };
    await wbSaveObject(obj);
    wbScheduleRender();
  });
  document.getElementById("wb-prop-border")?.addEventListener("change", async (e) => {
    const obj = wbSelectedTextObjectOrNull();
    if (!obj) return;
    const before = WB_KIND_INFO.object.payload(obj);
    wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
    obj.data = { ...obj.data, border_color: e.target.value };
    document.getElementById("wb-prop-border-none").checked = false;
    await wbSaveObject(obj);
    wbScheduleRender();
  });
  document.getElementById("wb-prop-border-none")?.addEventListener("change", async (e) => {
    const obj = wbSelectedTextObjectOrNull();
    if (!obj) return;
    const before = WB_KIND_INFO.object.payload(obj);
    wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
    obj.data = { ...obj.data, border_color: e.target.checked ? "transparent" : document.getElementById("wb-prop-border").value };
    await wbSaveObject(obj);
    wbScheduleRender();
  });
  document.getElementById("wb-prop-dash")?.addEventListener("change", async (e) => {
    const sketch = wbSelectedSketchOrNull();
    if (!sketch) return;
    const before = WB_KIND_INFO.sketch.payload(sketch);
    wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before });
    await wbSaveSketchProps(sketch, { dash: e.target.value === "solid" ? undefined : e.target.value });
    wbScheduleRender();
  });
  document.getElementById("wb-prop-nostroke")?.addEventListener("change", async (e) => {
    const sketch = wbSelectedSketchOrNull();
    if (!sketch) return;
    const before = WB_KIND_INFO.sketch.payload(sketch);
    wbPushUndo({ action: "move", kind: "sketch", id: sketch.id, before });
    await wbSaveSketchProps(sketch, { noStroke: e.target.checked || undefined });
    wbScheduleRender();
  });
  document.getElementById("wb-prop-shapefill")?.addEventListener("change", async (e) => {
    document.getElementById("wb-prop-shapefill-on").checked = true;
    document.getElementById("wb-prop-shapefill").classList.remove("wb-colour-off");
    await wbFmtApply("fill", (entry) => (entry.kind === "sketch" ? wbColour.fillColour("sketch", wbFmtSketch(entry), e.target.value) : null), "Fill colour changed.");
  });
  //: The same toggle as the Format panel's (`wbFillTogglePatch`): off keeps the
  //: shape's colour, on brings it back (INBOX 1685).
  document.getElementById("wb-prop-shapefill-on")?.addEventListener("change", async (e) => {
    document.getElementById("wb-prop-shapefill").classList.toggle("wb-colour-off", !e.target.checked);
    const colour = document.getElementById("wb-prop-shapefill").value;
    await wbFmtApply("fill", (entry) => (entry.kind === "sketch" ? wbColour.fillToggle("sketch", wbFmtSketch(entry), e.target.checked, colour) : null),
      e.target.checked ? "Filled." : "Fill taken off.");
    wbUpdateContextBar();
  });
  document.getElementById("wb-prop-fontsize")?.addEventListener("change", async (e) => {
    const obj = wbSelectedTextObjectOrNull();
    if (!obj) return;
    const before = WB_KIND_INFO.object.payload(obj);
    wbPushUndo({ action: "move", kind: "object", id: obj.id, before });
    const fontSize = Math.max(8, Math.min(200, Number(e.target.value) || 16));
    obj.data = { ...obj.data, font_size: fontSize };
    await wbSaveObject(obj);
    wbScheduleRender();
  });
  document.getElementById("wb-multi-group")?.addEventListener("click", wbGroupSelection);
  document.getElementById("wb-multi-ungroup")?.addEventListener("click", wbUngroupSelection);
  document.getElementById("wb-align-left")?.addEventListener("click", () => wbAlignSelection("left"));
  document.getElementById("wb-align-hcenter")?.addEventListener("click", () => wbAlignSelection("hcenter"));
  document.getElementById("wb-align-right")?.addEventListener("click", () => wbAlignSelection("right"));
  document.getElementById("wb-align-top")?.addEventListener("click", () => wbAlignSelection("top"));
  document.getElementById("wb-align-vcenter")?.addEventListener("click", () => wbAlignSelection("vcenter"));
  document.getElementById("wb-align-bottom")?.addEventListener("click", () => wbAlignSelection("bottom"));
  document.getElementById("wb-distribute-h")?.addEventListener("click", () => wbDistributeSelection("horizontal"));
  document.getElementById("wb-distribute-v")?.addEventListener("click", () => wbDistributeSelection("vertical"));
  document.getElementById("wb-same-width")?.addEventListener("click", () => wbSameSizeSelection("width"));
  document.getElementById("wb-same-height")?.addEventListener("click", () => wbSameSizeSelection("height"));
  document.getElementById("wb-extract-notes")?.addEventListener("click", wbExtractNotes);
  document.getElementById("wb-mindmap-tree")?.addEventListener("click", () => {
    if (wbSelectedItem?.kind === "node") wbArrangeMindMap(wbSelectedItem.id, "tree");
  });
  document.getElementById("wb-mindmap-radial")?.addEventListener("click", () => {
    if (wbSelectedItem?.kind === "node") wbArrangeMindMap(wbSelectedItem.id, "radial");
  });

  //: The active board's container, read when a handler runs: the same element
  //: for the page board, an embed's own box for an embed (L-whiteboard-54).
  const boardEl = () => wbInstances.container();
  const undoBtn = document.getElementById("wb-undo");

  function updateWbCursor() {
    const tool = String(window.currentTool);
    //: Two classes beside the attribute: a rule that asks the attribute about every object styles them all at every
    //: pick, so those rules ask a class that changes only as a drawing or link tool starts or ends (L-whiteboard-180).
    boardEl()?.classList.toggle("wb-tool-makes", tool !== "select" && tool !== "pan");
    boardEl()?.classList.toggle("wb-tool-links", tool.startsWith("link-"));
    boardEl()?.setAttribute("data-current-tool", tool);
    boardEl()?.style.setProperty("cursor", wbCursorForTool(window.currentTool, window.currentStrokeColor, wbPen.width));
  }

  const toolFolds = wbToolFolds();
  // The one place a tool switch happens, so the toolbar click and the
  // keyboard shortcuts below can never drift out of sync with each other.
  function selectWbTool(tool) {
    if (tool !== "pan" && wbFmtState.look?.looking()) return; // a board open to look at has the Hand only
    wbPen.abandon?.();
    wbPen.dropLost?.();
    window.currentTool = tool; wbInkWarm(tool); //: the ink bundle, for the tools that draw with it
    //: A link tool's anchor dots belong to that tool (INBOX 573).
    if (!String(tool).startsWith("link-") && !wbLinkDragActive) wbClearAnchorHints();
    wbLinkForget(); //: a first end tapped for one tool is not waiting under the next
    // The zoom behaviour stays attached for every tool. It used to be
    // detached for all but Pan so a drag could not fight drawing, but
    // `wbZoomFilter` (top of file) now makes that decision per event, and
    // detaching also removed **wheel zoom**, so you could not zoom or scroll
    // the canvas while any drawing tool was selected without switching tool
    // and switching back. That was a large part of the reported "constantly
    // having to switch between tools".
    d3.select(wbInstances.container()).call(wbZoom).on("dblclick.zoom", null);
    showWbTool(tool);
    wbFmtState.hints?.toolHint(tool);
  }

  //: What a tool switch shows: the rail's mark, the shape toggle, the cursor, the status and the
  //: context bar. Also run alone, as `wbSelectToolRef.swap`, when a board instance goes live with
  //: its own tool (L-whiteboard-61): a stroke or a drag still going on is left alone (an embed's
  //: reload swaps boards for its draw, mid-stroke included), and no first-use hint is shown.
  function showWbTool(tool) {
    //: Closed first: an open list in the side dock hangs off <body>, outside the group the next line marks.
    wbToolFolds.show(toolFolds, tool, wbCloseDockedMenu);
    if (toolGroup) {
      //: The active tool is a state, not only a colour (L-whiteboard-92).
      toolGroup.querySelectorAll("button[data-tool]").forEach((b) => b.setAttribute("aria-pressed", String(b.classList.toggle("active", b.dataset.tool === tool))));
    }
    wbRefreshArrowStyleControlRef?.();
    wbToolsOpenerSync.fn?.();
    updateWbCursor();
    wbFmtState.effects?.refreshStatus();
    // The properties panel now also carries the style a drawing tool will
    // use, so a tool switch has to reopen/close it, see its own comment.
    wbUpdateContextBar();
  }

  wbSelectToolRef = Object.assign(selectWbTool, {
    swap(tool) {
      window.currentTool = tool;
      showWbTool(tool);
    },
  });

  if (toolGroup) {
    toolGroup.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-tool]");
      //: Leaving Select drops the selection, as the tool keys do (L-whiteboard-1580).
      if (btn) { if (btn.dataset.tool !== "select" && btn.dataset.tool !== window.currentTool) clearWbSelection(); selectWbTool(btn.dataset.tool); }
    });
  }

  //: Tools sheet and docked menus (whiteboard-toolsheet.js): it shares only the names passed and returned here.
  const { wbCloseDockedMenu, wbWireToggleGestures } = wbInitToolsSheet({ toolGroup, wbToolsOpenerSync, selectWbTool });

  wbToolFolds.wire(toolFolds, wbWireToggleGestures);

  //: Board menus and keyboard shortcuts (whiteboard-menus.js): it shares only the names passed and returned here.
  wbInitMenus({ updateWbCursor, undoBtn, selectWbTool });

  //: Drawing, erasing and marquee select (whiteboard-pointer.js): it shares only the names passed and returned here.
  const { getLogicalMouse, zoomK } = wbInitPointer({ selectWbTool, boardEl });

  //: Pen strokes (whiteboard-strokes.js): it shares only the names passed and returned here.
  wbInitStrokes({ wbPen, getLogicalMouse, zoomK });

  // Drop handler for Library
  wbInstances.on("dragover", (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });
  
  wbInstances.on("drop", async (e) => {
    e.preventDefault();
    const dropped = e.dataTransfer.getData("text/plain");
    if (!dropped) return;
    //: **Only a note id may be dropped here.** `text/plain` is whatever the
    //: drag carried, and a selection, a url or a filename all satisfy a bare
    //: truthiness test: `parseInt` then gave `NaN`, `JSON.stringify` wrote it
    //: as `null`, and the server answered 422 with "entry_id: Input should be
    //: a valid integer, input: null". Seen in the owner's console on
    //: 2026-09-09, beside an "Error creating node: {}" that said nothing.
    const entryId = Number.parseInt(dropped, 10);
    if (!Number.isInteger(entryId) || entryId <= 0) {
      toast("Drop a note from the Library onto the board. That was not a note.", "info");
      return;
    }
    
    // Reported directly: "I dragged a note from the library dropdown onto
    // the board but the note appeared in the top left, not in the centre
    // where I placed it." The point is read against the container, the
    // element `d3.zoom` is attached to, which never itself carries the pan
    // and zoom (the layers inside it do), in the one conversion every drop
    // shares (`wbClientToBoard`).
    const at = wbClientToBoard(e.clientX, e.clientY);

    wbPlaceNote(entryId, at);
  });

  //: The first look at the canvas, unless a board made or opened meanwhile is being read already.
  const firstLook = async () => {
    if (fetchWhiteboardState.begun) return;
    await fetchWhiteboardState();
    wbScheduleRender();
  };
  await firstLook();
}

//: Create a board: or a map, which is the same thing with a `type` on it
//: (MINDMAP_PLAN.md §4 chose option B: one data model, two behaviours).
//:
//: `preset` lets the Library's "New mind map" action skip straight to the map
//: half without the dialog having to be answered twice; left alone, the dialog
//: asks, defaulting to whatever it was told.
//: **The kind the dialog opens on** (INBOX 183: "still no default board type
//: selected"). Measured before changing anything
//: (`scratchpad/ui-sweeps/newboard.js`): a kind *was* pre-selected, and
//: visibly, Board filled with the accent against a transparent Mind map. What
//: was missing is that it was always Board, so someone building maps chose Mind
//: map on every single one. The last kind actually created is remembered here
//: and becomes the default; an explicit `preset` (the Library's "New mind map")
//: still wins, and a first run with nothing remembered is Board as before.
const WB_LAST_BOARD_KIND = "wbLastBoardKind";

//: A handle drag's dx/dy (board-space) turned into the same
//: {sx, sy, anchorX, anchorY} shape `wbTransformPathD` takes: the opposite
//: corner/edge from whichever handle moved stays fixed, mirroring
//: `resizeDrag`'s own width/height-and-floor logic for image/text objects.
const WB_SKETCH_MIN_SIZE = 10;

//: **A floating bar or popover tied to an item closes when the item leaves
//: the board** (INBOX 1510(b): the text-format bar stayed after the box a
//: quick-add arrow made was deleted). Delete, undo, cut and a board switch
//: all end in a render, so the render asks once: an editor whose element is
//: gone (editor.js `editorCloseOrphans`), and each popover below whose item
//: is no longer in the board's state. Read by item, not by element, because
//: a render rebuilds the elements of items that are still here.
const WB_ITEM_POPOVERS = [
  { ref: () => wbCommentState && { kind: wbCommentState.kind, id: wbCommentState.id }, close: () => wbCloseComments() },
  { ref: () => typeof wbMapNoteState !== "undefined" && wbMapNoteState && { kind: "object", id: wbMapNoteState.id }, close: () => wbMapCloseNote() },
  { ref: () => typeof wbMarkerUi !== "undefined" && wbMarkerUi.pop && { kind: "object", id: wbMarkerUi.pop.id }, close: () => wbMapCloseMarkers() },
  { ref: () => typeof wbMapRadialFor !== "undefined" && wbMapRadialFor != null && { kind: "object", id: wbMapRadialFor }, close: () => wbCloseMapRadial() },
  { ref: () => typeof wbMapLinkRadialFor !== "undefined" && wbMapLinkRadialFor != null && { kind: "object", id: wbMapLinkRadialFor }, close: () => wbCloseMapLinkRadial() },
];

// The unbatched escape hatch. Prefer wbScheduleRender(); use this only when
// the very next statement has to read the rendered DOM.
function renderWhiteboardNow() {
  //: Whether a queued frame was called off, so the one thing it did that this
  //: function does not (the selection bar, below) still happens, and in the
  //: order that frame would have done it in.
  let cancelled = false;
  if (wbRenderFrame) {
    cancelAnimationFrame(wbRenderFrame);
    wbRenderFrame = 0;
    cancelled = true;
  }
  wbRenderQueued = false;
  renderWhiteboard();
  renderWhiteboard.parts.phases.step(() => {
    if (cancelled) wbUpdateSelectionBar();
    // A render replaces cards, so search highlights and the navigator's rectangles re-apply from state.
    wbApplySearchHighlight();
    //: The navigator and the picker's count are the page board's chrome, not an embed's (L-whiteboard-58).
    if (!wbInstances.active.container) {
      wbRenderNavigator();
      wbSyncBoardCount();
    }
    wbMapAfterRender();
  });
}

// Folded in whole from whiteboard-cull.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
// the board draws only what is near the window (content-visibility culling, the zoom settle).
// Split out of whiteboard-view.js (LEDGER L624, the 800-line bar); loads right after it, plain top-level
// functions called at run time; its one load-time line hooks the window's resize.

//: **Only what is near the window is drawn** (MINDMAP_PLAN.md 13a-view,
//: INBOX 312). Every card, text box and topic on the board is a DOM element
//: under the layer the pan moves, and a topic is nineteen of them: a
//: 500-topic map is eleven thousand elements, and every restyle, hit test and
//: repaint of the layer walked all of them whether or not one was on screen.
//: Measured on that map, a tool switch restyled the board in 120ms; with the
//: topics off screen culled, 40ms.
//:
//: **`content-visibility: hidden`, not `display: none` and not detaching.**
//: A culled item keeps its box, so everything that measures an item (the
//: export, `wbItemBBox`, `wbMapSpillsOffCanvas`, a drag's drop target) reads
//: the same numbers it always did; `contain-intrinsic-size: auto` on the
//: items (07-whiteboard-misc.css) is what makes the height the one it last
//: drew at. Only what is inside it stops being styled, laid out, painted and
//: hit. `content-visibility: auto` was measured first and culled nothing
//: here: the browser's own on-screen test does not see through the pan's
//: transform, so all 500 topics stayed live.
//:
//: **What is never culled:** the selection, anything being dragged, and
//: anything holding focus, which is the text being typed into. Those are the
//: things a gesture is reaching for, and they can sit off screen: a new
//: topic opens its editor before the view has moved to it.
//:
//: The margin is half the window on every side, so a pan draws what it is
//: about to show a whole half-screen before it arrives, and the cull runs
//: once per pan frame, in the frame's own rAF.
const WB_CULL_MARGIN = 0.5;

function wbScheduleCull(zooming = false) {
  if (wbCullFrame) return;
  wbCullFrame = requestAnimationFrame(() => {
    wbCullFrame = 0;
    //: **The canvas size from the gesture's cached box, never a fresh read**
    //: (INBOX 445). A drag schedules this once a frame after it has written
    //: every moved item's transform and every moved line's `d`, so reading
    //: `clientWidth` here forced the browser to lay the board out again
    //: inside the callback: measured on a 61-topic branch drag, 1.9ms a
    //: frame, the largest single cost of the drag. `wbCanvasOriginRect` is
    //: measured once per gesture, and the canvas cannot change size while a
    //: pointer is down on it.
    const rect = wbCanvasOriginRect();
    if (rect) wbCullNow(undefined, { width: rect.width, height: rect.height }, zooming === true);
  });
}

//: Run once a zoom has had no scale change for `wbZoomSettle.ms`: the
//: one full redraw a zoom gets (the cull here; the grips' true size in
//: `wbSyncGridToTransform`, which shares the wait).
function wbZoomSettle() {
  clearTimeout(wbZoomSettle.timer);
  wbZoomSettle.timer = setTimeout(() => wbCullNow(), wbZoomSettle.ms);
}
wbZoomSettle.ms = 250;

//: `unlessDrawn`: nothing to do when the window, at this transform, is inside
//: the ground the last cull drew (`wbCullNow.drawn`, board units) and all of that ground is on (`owed`).
function wbCullNow(transform, size, unlessDrawn = false) {
  if (wbCullHeld) return;
  const container = wbInstances.container();
  const layer = wbInstances.layer("wb-html-layer");
  if (!container || !layer) return;
  //: `size` when the caller has read it before writing anything this frame
  //: (`wbZoomFrameWork`); a read here otherwise.
  const w = size ? size.width : container.clientWidth;
  const h = size ? size.height : container.clientHeight;
  //: A hidden board (another tab, the boards gallery) has no window to cull
  //: against; leave it as it is rather than culling everything.
  if (!w || !h) return;
  const t = transform || d3.zoomTransform(container);
  const k = t.k || 1;
  const drawn = wbCullNow.drawn;
  const view = { x0: -t.x / k, x1: (w - t.x) / k, y0: -t.y / k, y1: (h - t.y) / k };
  const mx = (w * WB_CULL_MARGIN) / k;
  const my = (h * WB_CULL_MARGIN) / k;
  //: Half the margin left is when a zoom starts on the next ground: begun only once the window had reached the edge, one
  //: step had a whole ring of topics to draw at once.
  const near = { x0: view.x0 - mx / 2, x1: view.x1 + mx / 2, y0: view.y0 - my / 2, y1: view.y1 + my / 2 };
  if (unlessDrawn && !wbCullNow.more && drawn && !wbCullNow.owed && wbCullNow.covers(drawn, near)) return;
  wbCullNow.drawn = { x0: view.x0 - mx, x1: view.x1 + mx, y0: view.y0 - my, y1: view.y1 + my };
  const coming = [];
  //: A box from what the datum says rather than from the element: reading
  //: a box would flush layout on every pan frame. Padded by half its larger
  //: side, so a rotated item's corners and a card taller than its stored
  //: height are both inside it.
  const outside = (x, y, bw, bh) => wbCullNow.outside(wbCullNow.drawn, x, y, bw, bh);
  const focused = document.activeElement;
  //: **Too small on screen for its grips, it drags** (L-whiteboard-15). The
  //: resize grips keep ten screen pixels at every zoom, so on a 500-box board
  //: at the fit zoom (0.23) a 42 by 16 px text box was mostly grip and a
  //: press on it resized nothing and moved nothing (wb500perf.js). Below
  //: this size the grips are absent (07-whiteboard-misc.css); zoom in, or
  //: the Format panel's size fields, to resize it.
  const WB_TINY_SCREEN_W = 40;
  const WB_TINY_SCREEN_H = 28;
  const WB_THIN_SCREEN_W = 96;
  const WB_THIN_SCREEN_H = 64;
  //: A dragged branch's topics sit in its layer for the gesture (`wbMapDragLayer.open`).
  const dragLayer = wbMapDragLayer.live?.layer?.el;
  for (const el of dragLayer ? [...layer.children, ...dragLayer.children] : layer.children) {
    const d = el.__data__;
    if (!d || typeof d.x !== "number") continue;
    //: Never on a map topic: it has no resize grips (`wbBuildObjectHandles` skips
    //: WB_MAP_KINDS), and a zoom past the size flipped the class on all 500
    //: topics of a map in one frame, 110 to 122ms of restyle at 4x (mapcpu).
    const tiny = !WB_MAP_KINDS.has(d.kind) && ((d.width || WB_CARD_DEFAULT_SIZE.w) * k < WB_TINY_SCREEN_W || (d.height || WB_CARD_DEFAULT_SIZE.h) * k < WB_TINY_SCREEN_H);
    //: Mid-zoom the marks wait for the settle's full cull: crossing the size flips hundreds of
    //: topics' grips on one step (mapperf 500, worst zoom 29 to 96ms).
    if (!unlessDrawn && el.classList.contains("wb-tiny") !== tiny) { el.classList.toggle("wb-tiny", tiny); wbArmHandles.mirror(el); }
    //: Small both ways but not tiny: the four edge grips go, the corners stay, so the box keeps a body
    //: to grab (L-whiteboard-115). Long in one direction it has that body already: a one-line text box
    //: fitted to its words (300 by 50) kept 4 grips of 8 when either side was enough.
    const thin = !tiny && !WB_MAP_KINDS.has(d.kind) && (d.width || WB_CARD_DEFAULT_SIZE.w) * k < WB_THIN_SCREEN_W && (d.height || WB_CARD_DEFAULT_SIZE.h) * k < WB_THIN_SCREEN_H;
    if (!unlessDrawn && el.classList.contains("wb-thin-grips") !== thin) { el.classList.toggle("wb-thin-grips", thin); wbArmHandles.mirror(el); }
    const keep =
      el.classList.contains("wb-selected") ||
      el.classList.contains("dragging") ||
      (focused && focused !== document.body && el.contains(focused));
    const bw = d.width || WB_CARD_DEFAULT_SIZE.w;
    const bh = d.height || WB_CARD_DEFAULT_SIZE.h;
    const cull = !keep && outside(d.x, d.y, bw, bh);
    if (el.classList.contains("wb-culled") === cull) continue;
    if (cull) el.classList.add("wb-culled");
    else coming.push({ el, d, rank: keep ? 0 : 1 + [view, near].filter((ground) => wbCullNow.outside(ground, d.x, d.y, bw, bh)).length });
  }
  wbCullNow.bring(coming, unlessDrawn);
  //: On a zoom step the lines come on after their topics, once the window has all of its own, and only the window's lines.
  wbCullNow.lines(outside, unlessDrawn && ((...box) => wbCullNow.more || wbCullNow.outside(view, ...box)));
  if (wbCullNow.more) wbScheduleCull(unlessDrawn);
}

//: **What comes on is drawn a few items a frame** (L-whiteboard-180). A zoom out brought every item of its new ground on
//: in one frame: up to 94ms of styling and painting at 4x CPU on a 250-topic map. What is held (rank 0) and, on a pan,
//: what the window shows (1) are drawn at once; the margin (2, and 3 further out) is only there for the next step. A zoom step draws the
//: window's own in halves, so a big one is whole in three or four frames. `more` says some wait for the next frame.
//:
//: **A zoom's margin asks for no frame of its own** (mapperf 500, CI 172 to 190ms a step). Any change to the board costs a
//: frame about 12ms of painting and layering whatever it brings, so a margin of 100 topics at 12 a frame was eight frames
//: of 18ms on end in the middle of the gesture. It rides on the zoom's own steps, a step's worth each, and the rest comes
//: when the zoom settles.
wbCullNow.step = 12;
wbCullNow.more = false;
wbCullNow.owed = false;
wbCullNow.bring = (coming, zooming) => {
  coming.sort((a, b) => a.rank - b.rank);
  const held = coming.filter((c) => c.rank === 0).length;
  const seen = coming.filter((c) => c.rank === 1).length;
  const now = held + Math.max(wbCullNow.step, zooming ? Math.ceil(seen / 2) : seen);
  for (const { el, d } of coming.slice(0, now)) {
    //: A topic a drop left where it was, off screen (`wbMapDragLayer.close`), is placed as it comes on.
    if (el._wbPlaceLater) {
      el._wbPlaceLater = false;
      el.style.transform = wbItemTransform(d);
    }
    el.classList.remove("wb-culled");
  }
  wbCullNow.owed = coming.length > now;
  wbCullNow.more = wbCullNow.owed && (!zooming || now < held + seen);
};

//: A map's tree lines, by the box of their two ends: a line with one end on
//: screen is on screen. `display: none` is right for these: nothing ever
//: measures a line's element, only its ends.
wbCullNow.lines = (outside, waits) => {
  const edges = wbInstances.query("#wb-zoom-group .wb-map-edges");
  const cache = edges?._wbMapEdges;
  if (cache instanceof Map && cache.size) {
    const byId = new Map((wbState.objects || []).map((o) => [o.id, o]));
    for (const [key, held] of cache) {
      const cut = key.indexOf(":");
      const a = byId.get(Number(key.slice(0, cut)));
      const b = byId.get(Number(key.slice(cut + 1)));
      if (!a || !b) continue;
      const left = Math.min(a.x, b.x);
      const top = Math.min(a.y, b.y);
      const right = Math.max(a.x + (a.width || 0), b.x + (b.width || 0));
      const bottom = Math.max(a.y + (a.height || 0), b.y + (b.height || 0));
      const cull = outside(left, top, right - left, bottom - top);
      if (held.wrap.classList.contains("wb-culled") === cull) continue;
      //: The zoom's settle draws what waits here.
      if (!cull && waits && waits(left, top, right - left, bottom - top)) { wbCullNow.owed = true; continue; }
      //: A line a drop left undrawn off screen is drawn as it comes on (`wbUpdateMapEdges`, `onScreen`).
      if (!cull && held.path._wbMoved) wbUpdateMapEdges.drawHeld([held.path]);
      held.wrap.classList.toggle("wb-culled", cull);
    }
  }
};

wbCullNow.covers = (drawn, view) => view.x0 >= drawn.x0 && view.x1 <= drawn.x1 && view.y0 >= drawn.y0 && view.y1 <= drawn.y1;

//: Whether a box lies outside the ground a cull drew (`wbCullNow.drawn`, board
//: units), padded by half its larger side, so a rotated item's corners and a
//: card taller than its stored height are both inside it. No ground: inside.
//: A property rather than a name of its own (the global-scope ratchet).
wbCullNow.outside = (drawn, x, y, bw, bh) => {
  if (!drawn) return false;
  const pad = Math.max(bw, bh) / 2;
  return x + bw + pad < drawn.x0 || x - pad > drawn.x1 || y + bh + pad < drawn.y0 || y - pad > drawn.y1;
};

//: The resize phase (prefs.js) asks for the cull; the cull reads the canvas size in its own frame.
onViewportResize({ write: wbScheduleCull });
