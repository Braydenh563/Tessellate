(() => {
  // whiteboard-hints.js: View, Copy arrows and Joining dots (once Connection arrows and points; WHITEBOARD_PLAN, draw.io
  // section 10, "Connection arrows and points as View toggles"). Each is a switch kept on this
  // device; off hides the four arrow grips round a selected shape, or the dots that show where a
  // line can join, for a board you are only reading or presenting. Joining by dragging a line onto
  // a shape still snaps to the same places: only the drawing of them is hidden, as in draw.io.
  const SWITCHES = [
    { id: "wb-view-grips", pref: "wb-view-grips", hide: "wb-hide-grips" },
    { id: "wb-view-ports", pref: "wb-view-ports", hide: "wb-hide-ports" },
  ];
  //: The View menu is part of the board's surface, so the switches are found once it is built.
  function wire() {
    const host = document.getElementById("library-view-whiteboard");
    for (const { id, pref, hide } of SWITCHES) {
      const box = document.getElementById(id);
      if (!box || !host) continue;
      const apply = (on) => {
        box.checked = on;
        host.classList.toggle(hide, !on);
      };
      apply(prefs.get(pref, null) !== "off");
      box.addEventListener("change", () => {
        prefs.set(pref, box.checked ? "on" : "off");
        apply(box.checked);
      });
    }
  }
  onSurface("board", wire);

  // **The board's look from anywhere** (WHITEBOARD_PLAN, "One place for each board control"): the grid on or off
  // with its last pattern, every bar and panel away and back, the board's settings, and a copy of the open board.
  // The View menu, the canvas's right-click menu, the keys and Find anything all call these.
  function look() {
    const host = () => document.getElementById("library-view-whiteboard");
    const bare = () => Boolean(host()?.classList.contains("wb-only-board"));
    function grid(on = wbGridType() === "none") {
      wbSetSelectValue("wb-grid-select", on ? prefs.get("wb-grid-last", null) || "dots" : "none");
      wbAnnounce(on ? "Grid shown." : "Grid hidden.");
    }
    //: Not kept between visits: a board that opened with no controls on it would read as broken.
    function only(on = !bare()) {
      if (on) wbFormatClose({ restoreFocus: false });
      host()?.classList.toggle("wb-only-board", on);
      document.getElementById("wb-only-board-exit")?.classList.toggle("hidden", !on);
      wbInstances.container()?.focus({ preventScroll: true });
      wbAnnounce(on ? "Only the board is shown." : "Bars and panels are back.");
    }
    function settings() {
      clearWbSelection();
      wbFormatOpen();
    }
    async function duplicate() {
      const id = window.currentBoardId ?? null;
      if (id === null) return toast("The default board cannot be copied. Make a board first.", "info");
      try {
        const copy = await apiJson(`/whiteboard/boards/${id}/duplicate`, { method: "POST" });
        await refreshBoardList();
        await openWhiteboardBoard(copy.id);
        pushUndo(`Copied to “${copy.title}”`, () => wbBinBoard(copy.id, true), () => wbBinBoard(copy.id, false));
        toast(voiceLine("done", `Copied. You are now on “${copy.title}”`));
      } catch (error) {
        toast(error.message || "That board could not be copied.", true);
      }
    }
    return { grid, only, settings, duplicate };
  }
  wbFmtState.look = look();
  onSurface("board", () => document.getElementById("wb-only-board-exit")?.addEventListener("click", () => wbFmtState.look.only(false)));

  // L-whiteboard-10: the first time a tool is held on this device, one line says what it does that its button
  // does not. Then remembered per tool (`wb-tool-hint-<tool>`), so it never repeats. Shape variants share one line.
  // A line over the dock (`#wb-tool-hint`), not a toast: a toast stood on the pen's own options, the zoom level or an
  // open menu, and asked to be closed. It goes with the tool, at the first press on the board, or after eight seconds.
  const SHAPE_LINE = "Drag to draw the shape; hold Shift to keep it square or round, and type to label it.";
  const TOOL_HINTS = {
    select: "Click to select, drag on empty space to box-select, and Shift-click to add more.",
    pan: "Drag to move around the board; scroll or pinch to zoom.",
    lasso: "Draw a loop round what you want; everything inside it is selected.",
    draw: "Drag to draw freehand; its size and dash are in the bar below.",
    highlighter: "Drag over anything to mark it; the strokes stay see-through.",
    eraser: "Drag across strokes to rub them out; one Undo puts them back.",
    delete: "Click an item to delete it; one Undo puts it back.",
    bucket: "Click a closed shape to fill it with the ink colour.",
    text: "Click to place a text box and type; Escape finishes.",
    sticky: "Click to place a sticky note and type; Enter drops one in the middle of the view.",
    frame: "Drag to draw a frame; what sits inside it moves with it.",
    line: "Drag to draw a line; Shift snaps it to 15 degrees.",
    arrow: "Drag to draw an arrow; its ends and head are in the bar below.",
    "link-curved": "Drag from one item to another to join them with a curved connector.",
    "link-straight": "Drag from one item to another to join them with a straight connector.",
    rect: SHAPE_LINE, circle: SHAPE_LINE, triangle: SHAPE_LINE, diamond: SHAPE_LINE,
  };
  //: A touch screen has no Shift-click and no click (L-whiteboard-99).
  const TOUCH_SELECT = "Tap to select; drag on empty space to box-select.";
  const hintFor = (tool) => (tool === "select" && matchMedia("(pointer: coarse)").matches ? TOUCH_SELECT : TOOL_HINTS[tool]) || (String(tool).startsWith("shape-") ? SHAPE_LINE : "");
  //: A tool picked by key is said once to a screen reader, after the rail has marked it (L-whiteboard-105).
  let lastAnnounced = null;
  function announceTool(tool) {
    if (lastAnnounced === tool) return;
    lastAnnounced = tool;
    afterFrames(() => {
      //: A named row in the dock (Lasso select) has its words for a name and no aria-label.
      const tool = document.querySelector("#wb-tool-group [data-tool].active");
      const label = tool?.getAttribute("aria-label") || tool?.title || "";
      if (label) wbAnnounce(`${label.replace(/\s*\([^)]*\)\s*$/, "")} tool`);
    }, 1);
  }
  //: Returns the line shown, or "" when the tool has none or has been hinted before.
  function toolHint(tool) {
    announceTool(tool);
    dropToolHints();
    const line = hintFor(tool);
    const key = `wb-tool-hint-${tool}`;
    if (!line || prefs.get(key, null) === "seen") return "";
    //: Nothing to select on an empty board, whose card is already talking: said later instead.
    if (tool === "select" && !(wbState.nodes?.length || wbState.sketches?.length || wbState.objects?.length)) return "";
    prefs.set(key, "seen");
    showToolHint(line);
    return line;
  }
  let hintTimer = 0;
  function showToolHint(line) {
    const el = document.getElementById("wb-tool-hint");
    if (!el) return;
    clearTimeout(hintTimer);
    //: Shown and placed by the frame that draws the tool's own options: placed in the press, every tool laid the board
    //: out twice (40 to 47ms at 4x). A hint dropped in between stays dropped.
    const own = (showToolHint.own = {});
    afterFrames(() => {
      if (showToolHint.own !== own) return;
      el.textContent = line;
      el.classList.remove("hidden");
      placeToolHint();
    }, 1);
    hintTimer = setTimeout(dropToolHints, 8000);
  }
  //: Centred on the dock and clear of what already stands over it: the tool's own options (parked by
  //: `wbParkContextOnRail`, which calls this) and, on a phone, the zoom buttons.
  function placeToolHint() {
    const el = document.getElementById("wb-tool-hint");
    if (!el || el.classList.contains("hidden")) return;
    const host = document.getElementById("library-view-whiteboard").getBoundingClientRect();
    const box = wbOverDock(el);
    let top = box.top;
    for (const over of document.querySelectorAll('#wb-context[data-wb-anchor="rail"], #wb-canvas-view [data-panel-id="zoom"]')) {
      const r = over.getBoundingClientRect();
      if (!r.height) continue;
      const left = r.left - host.left;
      if (left < box.left + el.offsetWidth && left + r.width > box.left) top = Math.min(top, r.top - host.top - el.offsetHeight - 8);
    }
    el.style.left = `${Math.round(box.left)}px`;
    el.style.top = `${Math.round(top)}px`;
  }
  //: Leaving the tool, presenting and an open dialog all drop it (L-ui-modernisation-1369, L-whiteboard-2132).
  function dropToolHints() {
    clearTimeout(hintTimer);
    showToolHint.own = null;
    document.getElementById("wb-tool-hint")?.classList.add("hidden");
  }
  onSurface("board", () => {
    document.getElementById("whiteboard-container")?.addEventListener("pointerdown", dropToolHints, true); // page wiring, at load (L-whiteboard-53)
  });
  wbFmtState.hints = { toolHint, hintFor, TOOL_HINTS, placeToolHint, dropToolHints };
})();
