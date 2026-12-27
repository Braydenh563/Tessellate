// whiteboard-render-more.js: the sketch pieces of renderWhiteboard, as properties of `renderWhiteboard.parts` (L-whiteboard-78 line caps).
// Loaded after whiteboard.js, which makes `renderWhiteboard.parts`; nothing here runs before a render calls it.

//: The empty-board hint and cue, from what the board holds now.
renderWhiteboard.parts.wbSyncEmptyHint = function wbSyncEmptyHint() {
  // Objects count too: a board holding only a text box or an image is
  // not empty, and left out of this sum the hint sat on top of them.
  const wbBoardHolds = (wbState.nodes?.length || 0) + (wbState.sketches?.length || 0) + (wbState.objects?.length || 0);
  // Asked for directly: an option to turn the hint off entirely, once
  // it's served its purpose, `localStorage`, the same durability the
  // onboarding tour's own "don't show again" already uses.
  // `wbHintForcedOpen` overrides both checks: the "?" help button's way
  // back after a dismiss, or on a board that already has content.
  // A map gets `#wb-map-empty` instead: this panel is the whiteboard's
  // own help, and on an emptied map it was pens, shapes and the eraser
  // sitting over a surface none of them apply to.
  const wbHintHidden = !wbHintForcedOpen && (wbIsMap() || wbBoardHolds > 0 || prefs.get("wbEmptyHintDismissed", null) === "1");
  //: Both are the page board's: an embedded board's render leaves them be (L-whiteboard-58).
  if (!wbInstances.active.container) {
    document.getElementById("wb-empty-hint")?.classList.toggle("hidden", wbHintHidden);
    //: A card turned off still leaves one line on an empty board (audit 1028 B34).
    document.getElementById("wb-empty-cue")?.classList.toggle("hidden", !(wbHintHidden && !wbIsMap() && wbBoardHolds === 0));
    //: Nothing to present yet, so the empty card's own button is the one filled action.
    for (const id of ["wb-present-btn", "wb-present-more"]) document.getElementById(id)?.classList.toggle("ghost", wbBoardHolds === 0);
    renderWhiteboard.parts.wbSyncFloats(wbBoardHolds, !wbHintHidden);
  }
};

//: Something floats over what is on the board (the start card asked for on a full board, a map's templates or its
//: loose cards): board-floats.js finds it free space. Not fetched until one of them is there.
renderWhiteboard.parts.wbSyncFloats = function wbSyncFloats(holds, hint) {
  const topics = wbIsMap() ? (wbState.objects || []).filter((o) => WB_MAP_KINDS.has(o.kind)) : [];
  const wants = holds > 0 && (hint || (wbIsMap() && (wbState.nodes?.length > 0 || topics.length < 2
    || topics.filter((o) => o.parent_id == null).length > 1)));
  if (window.wbFloats) window.wbFloats.soon();
  else if (wants) ensureModule("boardFloats").then(() => window.wbFloats?.soon()).catch(() => {});
};

// Move: reported directly: "can't move objects made or drawn on
// whiteboard". Cards/objects get this from their own `d3.drag`; a sketch
// never had one at all. Filtered to the Select tool only, the same as a
// click here means "select" rather than "erase", under any other tool
// (pan, a brush, eraser/delete) this must stay out of the way entirely,
// pan in particular, since the canvas's own zoom/pan drag needs an
// unclaimed pointerdown to reach it.
renderWhiteboard.parts.wbSketchDrag = function wbSketchDrag() {
  return d3.drag()
    .clickDistance(WB_CLICK_SLOP)
    .filter((event) => !wbIsSecondTouch(event) && !event.button && (window.currentTool === "select" || Boolean(window.currentTool?.startsWith("link-"))))
    .on("start", renderWhiteboard.parts.wbSketchDragStart)
    .on("drag", renderWhiteboard.parts.wbSketchDragMove)
    .on("end", renderWhiteboard.parts.wbSketchDragEnd);
};

renderWhiteboard.parts.wbSketchDragStart = function wbSketchDragStart(event, d) {
  event.sourceEvent.stopPropagation();
  // A link tool drags a *link* out of the shape, not the shape, the same
  // delegation `objDrag` does for text boxes and stickies.
  if (window.currentTool?.startsWith("link-")) {
    if (!wbSketchParsedData(d)) return;
    d._linkKind = "sketch";
    return dragStart.call(this, event, d);
  }
  const parsed = wbSketchParsedData(d);
  d._linkedSketches = wbLinkedSketchesFor(d.id, "sketch");
  d._dragOriginalD = parsed ? parsed.d : null;
  d._moveUndoBefore = WB_KIND_INFO.sketch.payload(d);
  d._altCopy = Boolean(event.sourceEvent?.altKey);
  //: A connector drawn between two cards has no path of its own to carry (its ends follow the cards), so it starts
  //: no move: the delete target came up on its drag and stayed (INBOX 1405).
  d._gesture = d._dragOriginalD == null ? null : wbBeginGesture(() => wbRestoreMove("sketch", d), true);
  // Raw (never-snapped) running totals, applied fresh from the
  // *original* d each frame, the same fix as `dragging`'s own comment
  // above: re-snapping an already-snapped value every frame discards
  // the sub-grid remainder and can get stuck.
  d._dragRawDX = 0;
  d._dragRawDY = 0;
  // Selection itself is deliberately *not* touched here, it lives
  // entirely in the 'click' listener below, which only ever fires for a
  // genuinely unmoved gesture (d3 suppresses the native click once real
  // movement crosses the threshold). Doing it here too, keyed off "did
  // this drag start", was tried and had a real bug: `wbDragIsBulkMove`
  // is also true for a second shift-click meant to *toggle a member
  // back off* an existing multi-selection, so treating every "start" as
  // "begin a bulk move" swallowed that click's toggle entirely: a
  // second shift-click on an already-selected item did nothing.
  // `d._bulkOrigin` itself is decided lazily, on the first real "drag"
  // frame below, for the same reason.
};

renderWhiteboard.parts.wbSketchDragMove = function wbSketchDragMove(event, d) {
  if (d._linkKind === "sketch") return dragging.call(this, event, d);
  if (d._dragOriginalD == null || d._gesture?.cancelled) return;
  const step = wbTouchSlopStep(d._gesture, event, d3.zoomTransform(wbInstances.container()).k);
  if (!step) return;
  // First real movement of this gesture, decide once whether this is
  // a solo move or a bulk move of the whole multi-selection. Decided
  // here rather than "start" (see its own comment) specifically so
  // a zero-movement click never reaches this at all.
  if (d._bulkOrigin === undefined) {
    d._bulkOrigin = wbDragIsBulkMove.starts("sketch", d.id, event.sourceEvent)
      ? wbCaptureBulkMoveOrigin(wbMultiKey("sketch", d.id))
      : null;
  }
  // Board units already, no `/ transform.k`: this drag's container is the
  // sketch group's parent inside the zoomed `#wb-zoom-group` (see the link
  // endpoint handle's own note). A shape dragged at 2x followed the
  // pointer at half speed until this was measured: 30px of travel for a
  // 60px drag, against the card beside it, which moved the full 60.
  d._dragRawDX += step.dx;
  d._dragRawDY += step.dy;
  const bypassSnap = event.sourceEvent?.altKey;
  const lock = wbAxisLock(d._dragRawDX, d._dragRawDY, event.sourceEvent?.shiftKey);
  let dx = lock === "y" ? 0 : wbSnap(d._dragRawDX, bypassSnap);
  let dy = lock === "x" ? 0 : wbSnap(d._dragRawDY, bypassSnap);
  //: **A sketch gets the alignment guides too.** Reported: "Alignment bars
  //: don't appear for group selections". Measured, a group of *cards* has
  //: had them since `wbBulkGroupBox` landed, and they draw correctly; this
  //: handler is the one that never asked for them at all, solo or in a
  //: group. So a marquee that happened to catch a sketch, dragged by that
  //: sketch, was the one selection on the board with no guides, which is
  //: exactly the report.
  //:
  //: A sketch has no x/y/width/height, only a path, so its box comes from
  //: `wbPathBBox` and goes into the shared union through `self`.
  if (!bypassSnap) {
    const origin = wbPathBBox(d._dragOriginalD);
    if (origin) {
      const group = wbBulkGroupBox(d, "sketch", { ...origin, dx, dy });
      const box = group || {
        x: origin.minX + dx,
        y: origin.minY + dy,
        w: origin.maxX - origin.minX,
        h: origin.maxY - origin.minY,
      };
      const snap = wbAlignmentGuides(
        wbDragExcludeKeys(d, "sketch"), box.x, box.y, box.w, box.h, wbAlignTol()
      );
      if (lock !== "y") dx += snap.dx;
      if (lock !== "x") dy += snap.dy;
      wbShowAlignmentGuides(snap.guideLines);
    }
  } else {
    wbClearAlignmentGuides();
  }
  const newD = wbTransformPathD(d._dragOriginalD, { dx, dy });
  d._dragLiveD = newD;
  const el = wbInstances.query(`.sketch-group[data-id="${d.id}"]`);
  el?.querySelector(".sketch-path")?.setAttribute("d", newD);
  el?.querySelector(".sketch-hitbox")?.setAttribute("d", newD);
  wbNudgeShapeLabel(el, dx, dy);
  if (d._bulkOrigin) wbApplyBulkMove(d._bulkOrigin, dx, dy);
  if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
  wbQueueSelectionBar();
  // Handles would otherwise trail the sketch by a whole render, cheap
  // to keep in step since there are at most 8 of them.
  wbClearSketchHandles();
};

renderWhiteboard.parts.wbSketchDragEnd = async function wbSketchDragEnd(event, d) {
  //: Every exit, before the early returns below: a guide left on the
  //: canvas after the drag that drew it is a line pointing at nothing.
  wbClearAlignmentGuides();
  if (d._linkKind === "sketch") {
    const r = dragEndNode.call(this, event, d);
    d._linkKind = null;
    return r;
  }
  if (d._dragOriginalD == null) {
    delete d._linkedSketches;
    return;
  }
  //: Dropped on the delete target: put back, then deleted (INBOX 660).
  wbTrashTake(d._gesture, "sketch", d);
  delete d._linkedSketches;
  const finalD = d._dragLiveD;
  const bulkOrigin = d._bulkOrigin;
  const moveBefore = d._moveUndoBefore;
  const altCopy = d._altCopy;
  delete d._dragOriginalD;
  delete d._dragRawDX;
  delete d._dragRawDY;
  delete d._dragLiveD;
  delete d._bulkOrigin;
  delete d._moveUndoBefore;
  delete d._altCopy;
  const cancelled = wbEndGesture(d._gesture);
  delete d._gesture;
  if (cancelled) {
    wbScheduleRender();
    return;
  }
  // `finalD`/`bulkOrigin` are only ever set once real movement occurred
  // (in "drag" above): a zero-movement click leaves both undefined, so
  // this correctly does nothing rather than a wasted save.
  if (finalD) await wbSaveSketchD(d, finalD);
  await wbFinishDrag(
    finalD && moveBefore ? { action: "move", kind: "sketch", id: d.id, before: moveBefore } : null,
    bulkOrigin, altCopy
  );
  wbScheduleRender();
};

//: A new sketch's group: its drag, double-click, path, hit band and context menu.
renderWhiteboard.parts.wbEnterSketches = function wbEnterSketches(sketchSelection, sketchDrag) {
  const sketchEnter = sketchSelection.enter()
    .append("g")
    .attr("class", "sketch-group")
    .attr("data-id", d => d.id)
    .call(sketchDrag)
    .on("dblclick", async (event, d) => {
      // Asked for directly: "double click on lines, add points for curving
      // lines and connections." Only a link has a bend; a drawn shape's own
      // double-click is left to whatever else wants it.
      let parsed = null;
      try { parsed = JSON.parse(d.data); } catch { parsed = null; }
      //: A closed shape's double-click types into it (decision 12).
      if (wbJustDrilled()) { event.stopPropagation(); return; }
      if (wbShapeLabelKind(parsed) && (window.currentTool === "select" || window.currentTool === "pan")) {
        event.stopPropagation();
        event.preventDefault();
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        selectWbItem("sketch", d.id);
        wbEditShapeLabel(d);
        return;
      }
      if (!parsed || !(parsed.type || "").startsWith("link-")) return;
      event.stopPropagation();
      if (["er", "iso", "loop"].includes(wbLinkShape(parsed)?.route)) {
        toast("This line is drawn from its two ends. Change the line shape to add bends.", "info");
        return;
      }
      const endpoints = wbResolveLinkEndpoints(parsed);
      if (!endpoints) return;
      const [px, py] = wbClientToBoard(event.clientX, event.clientY);
      //: A bend through the click, among the link's others in the order
      //: the line passes them (every connector style, wb-phase2 step 1).
      const live = { ...parsed, bend: undefined, points: wbLinkWaypoints(parsed, endpoints) };
      const points = wbWaypointInsert(live.points, wbLinkDrawnLine(live, endpoints), { x: px, y: py })
        .map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) }));
      const before = WB_KIND_INFO.sketch.payload(d);
      await wbSaveSketchProps(d, { points, bend: undefined });
      wbPushUndo({ action: "move", kind: "sketch", id: d.id, before });
      wbAnnounce("Bend added. Drag it to move it, double-click it to take it out.");
      wbSelectToolRef?.("select");
      selectWbItem("sketch", d.id);
      wbScheduleRender();
    })
    .on("click", (event, d) => {
      // ROADMAP row 0(b), asked for directly: with the Hand active, a plain
      // click on something switches to Select and selects it. A pan is a
      // drag; a click that moved nothing is a choice of *this*, and every
      // whiteboard app (Miro, FigJam, tldraw) reads it that way.
      if (window.currentTool === "select" || window.currentTool === "pan") {
        event.stopPropagation(); // don't also hit the "empty canvas clears selection" handler
        if (window.currentTool === "pan") wbSelectToolRef?.("select");
        wbHandleItemClick("sketch", d.id, event);
        return;
      }
      // Reported directly, same family as the pen's single-click dot: a
      // plain click with the eraser (no drag across anything) did nothing, 
      // only `mouseenter` while `wbErasing` was true caught a stroke, which
      // needs movement to fire at all. The eraser is "delete, but you can
      // also drag across several", a single click should erase the one
      // thing clicked, the same as the delete tool does.
      if (window.currentTool === "delete" || window.currentTool === "eraser") wbDeleteSketch(d);
      if (window.currentTool === "bucket") { event.stopPropagation(); wbBucketFillSketch(d); }
    })
    .on("pointerenter", (event, d) => {
      if (window.currentTool === "eraser" && wbErasing) wbDeleteSketch(d);
    });

  sketchEnter.append("path")
    .attr("class", "sketch-hitbox")
    .attr("fill", "none")
    .attr("stroke", "transparent")
    .attr("stroke-width", "20")
    // A closed shape (rect/circle/triangle/diamond) reads as solid, so
    // clicking its interior should select it, not just the ~20px band
    // around its outline that's the only sensible hit-area an open pen/line
    // squiggle has. Reported directly ("shapes are hard to select"): every
    // sketch used `pointer-events: stroke`, so a rectangle's hollow middle
    // silently didn't count as a click on it.
    .attr("pointer-events", (d) => wbSketchIsClosedShape(d) ? "all" : "stroke");

  sketchEnter.append("path")
    .attr("class", "sketch-path")
    .attr("fill", "none")
    .attr("stroke-width", "3")
    .attr("stroke-linecap", "round")
    .attr("stroke-linejoin", "round")
    .attr("pointer-events", "none");

  wbWireContextMenu(sketchEnter, "sketch");
  return sketchEnter;
};

//: The link and cross-link classes on every sketch group.
renderWhiteboard.parts.wbClassSketches = function wbClassSketches(sketchUpdate) {
  // A cross-link on a map is drawn dashed (MINDMAP_PLAN.md §5 item 9, the
  // systems-map convention for "related, but not part of the tree"). The
  // sketch itself is untouched, this is a class, so the same link on an
  // ordinary board still draws exactly as it always did, and nothing about the
  // stored data changes when a board's type does.
  const crossLinkIds = new Set(
    wbIsMap() ? (window.wbMapState?.crossLinks || []).map((l) => `${l.from_id}:${l.to_id}`) : []
  );
  //: **A link's body is canvas, as far as starting a selection goes** (INBOX
  //: 180: "I cant drag highlight to select shapes"). Every link carries a
  //: transparent 20px hit band so it can be clicked, and that band is inside
  //: a `.sketch-group`, which `wbIsEmptyCanvasTarget` reads as "something is
  //: here, this gesture belongs to it". On a board whose connectors sweep
  //: across the middle, which is where anyone starts a rubber-band drag, the
  //: marquee therefore refused to begin and the drag did nothing at all.
  //: Nothing is lost by allowing it: a link cannot be dragged by its body
  //: (its own drag handler returns immediately, a link has no path data of
  //: its own to move), and a plain click still selects it, because a gesture
  //: under the marquee's 4px threshold ends without touching the selection.
  //: This class is what the test reads; it is set here rather than at enter
  //: so a sketch reclassified by an edit cannot keep a stale one.
  //: **A class is written only when it changes** (audit 1028 B4). d3's `classed` re-sets the
  //: `class` attribute even when the token is already right, so an unchanged board of 530
  //: sketches made 1,060 DOM writes a render (two per group, counted with a MutationObserver).
  const classIfChanged = (selection, name, want) => selection.each(function(d) {
    const on = !!want(d);
    if (this.classList.contains(name) !== on) this.classList.toggle(name, on);
  });
  classIfChanged(sketchUpdate, "wb-unsaved", (d) => wbInstances.outbox.pending(d)); // kept on this device, not yet sent (L-whiteboard-109)
  classIfChanged(sketchUpdate, "wb-link-sketch", (d) => {
    try {
      return String(JSON.parse(d.data)?.type || "").startsWith("link-");
    } catch {
      return false;
    }
  });

  classIfChanged(sketchUpdate, "wb-map-crosslink", (d) => {
    if (!crossLinkIds.size) return false;
    let parsed;
    try {
      parsed = JSON.parse(d.data);
    } catch {
      return false;
    }
    return crossLinkIds.has(`${parsed?.sourceId}:${parsed?.targetId}`);
  });
};

//: The paint key of a stroke and the link ends read for this render, with the index of measured boxes.
renderWhiteboard.parts.wbSketchPaintKeys = function wbSketchPaintKeys() {
  //: **A pen or highlighter stroke is repainted only when its look can have
  //: changed** (audit 1028 B3, B4): the key is its data plus what decides the
  //: ink (the board's colour and the light or dark mode), the way
  //: `wbObjectPaintKey` does for a topic. Null for everything else: a
  //: connector's path comes from the items at its ends, and a shape has a
  //: label and a rough look. 300 strokes cost 90ms a render at 4x throttle
  //: whatever had moved; a gesture that moved a stroke's drawn path and did
  //: not put it back is caught by the skip's own check of that path.
  //: `faces`: another face, or one that has arrived, changes where a shape's and a connector's words wrap (L-general-4817).
  wbBoardBgCache.pass = false; // a second render in one task re-reads the colour
  const strokeInk = `${wbBoardBg()}|${document.documentElement.dataset.mode}|${wbBoardBgCache.faces || 0}`;
  wbBoardBgCache.pass = true;
  queueMicrotask(() => { wbBoardBgCache.pass = false; });
  //: A shape (W30 B4) adds its id (the rough seed) and the board's rough default; a connector
  //: adds the ends it resolves to now, so a moved or resized end repaints it. Words with a
  //: placeholder (`%date%`, `%page%`, `%length%` change with the day, the frames and the line),
  //: a map's cross-links and a raw path string never skip.
  const linkEnds = new Map();
  const late = [];
  const strokePaintKey = (d) => {
    if (typeof d.data !== "string" || !d.data.startsWith("{")) return null;
    if (!d.data.includes("link-")) {
      if (/"shape":\s*"(?:draw|highlighter)"/.test(d.data)) return `${d.data}|${strokeInk}`;
      return d.data.includes('"d"') && !d.data.includes("%") ? `${d.data}|${d.id}|${strokeInk}|${wbBoardBackground().rough}` : null;
    }
    let parsed = null;
    try { parsed = JSON.parse(d.data); } catch (e) { return null; }
    if (renderWhiteboard.parts.wbLinkEndMissing(parsed)) late.push(d);
    if (d.data.includes("%") || wbIsMap()) return null;
    if (!String(parsed?.type || "").startsWith("link-") || wbMapCrossLinkLook(parsed)) return null;
    const ends = wbResolveLinkEndpoints(parsed);
    linkEnds.set(d.id, ends);
    return `${d.data}|${strokeInk}|${JSON.stringify(ends)}`;
  };
  //: **Every topic's box in one walk before the connectors read them** (W30 D26). The render cleared
  //: the size cache, so each link end asked `wbMapNodeSize` for its own `querySelector` walk of the
  //: page: with 500 topics and 300 links that was 7.4 s of 12 renders at 4x CPU (about 600 ms each).
  //: The index takes one `querySelectorAll` and one batch of reads, as a drag's first frame does.
  //: A board's connectors need the same batch (W30): each one read both ends'
  //: `offsetWidth` on a DOM the strokes before it had just written, 6.6 ms for 30
  //: connectors on 500 objects. The sizes are the ones on screen now, as before.
  //: Off a map only the objects a connector ends on are measured, found through the item index
  //: (`wbItemElement`): the walk over all 500 and their reads were 2.3 ms of a 10 ms render.
  const hasLinks = wbIsMap() || (wbState.sketches || []).some((s) => typeof s.data === "string" && s.data.includes("link-"));
  if (hasLinks && wbState.sketches?.length) wbIndexMapNodeElements(!wbIsMap());
  return { strokePaintKey, linkEnds, late };
};

//: An end this render has not put in the document yet, so its size is the stored one and not the drawn one.
renderWhiteboard.parts.wbLinkEndMissing = (link) => ["source", "target"].some((end) => {
  const kind = link?.[`${end}Kind`];
  return (kind === "object" || kind === "node") && link[`${end}Id`] != null && !wbItemElement(kind, link[`${end}Id`]);
});

//: **The lines are painted before the cards**, so on a board just opened a connector took its end from the card's stored
//: box: one under a 44px reference card stored at 120 started 76px below it, and a picture exported then kept it there.
//: Those whose end was not drawn yet are painted once more when it is; every other render has none.
renderWhiteboard.parts.wbSettleLinks = (late, groups, painted) => {
  if (!late.length) return;
  wbItemElCache.clear();
  wbItemElIndex.count = -1;
  const { strokePaintKey, linkEnds } = renderWhiteboard.parts.wbSketchPaintKeys();
  for (const d of new Set(late)) {
    const el = groups.get(d.id);
    if (el) renderWhiteboard.parts.wbPaintSketch.call(el, d, strokePaintKey, linkEnds);
  }
  if (!wbIsMap()) {
    wbClearMapNodeSizeCache();
    wbApplyLineJumps(painted);
  }
};

//: What a sketch looks like, read from its data: path, ink, fill, dash and the link it is.
renderWhiteboard.parts.wbSketchLook = function wbSketchLook(d, linkEnds) {
  let pathData = d.data;
  let hitboxData = null;
  let shapedLine = false;
  let stroke = "var(--ink)";
  let strokeWidth = "3";
  let strokeOpacity = 1;
  let fill = "none";
  let fillOpacity = 1;
  let dashArray = null;
  let isHighlighterStroke = false;
  let shapeData = null;
  let linkData = null;
  try {
    const parsed = JSON.parse(d.data);
    if (parsed.d) {
      shapeData = parsed;
      pathData = parsed.d;
      //: A hollow end (outline diamond, circle, square) stops the drawn shaft at its edge, as a link's does; the hit band keeps the whole line.
      wbInkNeeded(parsed);
      if (wbSketchTakesCaps(parsed)) {
        const caps = wbSketchCaps(parsed);
        const trimmed = wbFmtState.inkMore?.trimShaft(parsed.d, caps.startCap, caps.endCap, (parsed.width || 3) * 4 + 6, caps, wbShaftEnd);
        if (trimmed && trimmed !== parsed.d) { hitboxData = parsed.d; pathData = trimmed; }
      }
      // `shape` names the tool that drew it, which is what says "highlighter"
      // rather than "a stroke that happens to carry an opacity": a pen
      // stroke restyled through the context bar could have one too.
      isHighlighterStroke = parsed.shape === "highlighter";
      stroke = parsed.noStroke ? "none" : (wbDefaultInk(parsed.color) || stroke);
      // Highlighter strokes carry their own width/opacity (see the mouseup
      // handler that writes them), everything else keeps the defaults
      // above, set explicitly every render so a reused element can't keep
      // a stale highlighter width after its data changes.
      if (parsed.width) strokeWidth = String(parsed.width);
      if (parsed.opacity != null) strokeOpacity = parsed.opacity;
      // Fill/dash: asked for directly ("fill colour/transparency...
      // stroke width, style, and colour"). Absent on any sketch drawn
      // before this existed, which is exactly why these default to "no
      // fill, solid" rather than reading undefined.
      if (parsed.fill) {
        fill = parsed.fill;
        fillOpacity = parsed.fillOpacity != null ? parsed.fillOpacity : 1;
      }
      dashArray = wbDashArray(parsed.dash || "solid", parsed.width || 3, wbDashPatternOf(parsed.dashPattern));
      //: Smoothed ink is the stroke's outline, filled with its colour (whiteboard-ink-more.js).
      if (parsed.ink) {
        fill = stroke;
        fillOpacity = strokeOpacity;
        stroke = "none";
        dashArray = null;
      }
    } else if (parsed.type && parsed.type.startsWith("link-")) {
      linkData = parsed;
      stroke = wbDefaultInk(parsed.color) || stroke;
      strokeWidth = String(parsed.width || 3);
      dashArray = wbDashArray(parsed.dash || "solid", parsed.width || 3, wbDashPatternOf(parsed.dashPattern));
      const look = wbMapCrossLinkLook(parsed);
      if (look) {
        //: The branch's own drawing (see `wbMapCrossLinkLook`): a ribbon is
        //: a filled outline, so it paints with fill and no stroke, and the
        //: hitbox keeps the centreline so the whole length stays a target.
        const colour = look.colour || stroke;
        pathData = look.d;
        hitboxData = look.line;
        stroke = look.ribbon ? "none" : colour;
        strokeWidth = String(look.width);
        dashArray = null;
        if (look.ribbon) {
          fill = colour;
          fillOpacity = 1;
        }
      } else {
        const endpoints = linkEnds.has(d.id) ? linkEnds.get(d.id) : wbResolveLinkEndpoints(parsed);
        pathData = endpoints ? wbLinkPathD(parsed.type, endpoints.source, endpoints.target, wbLinkCaps(parsed), parsed.width, parsed.bend, wbLinkShape(parsed)) : "";
        //: A connector shape (double, arrows, pipe, wire; `wbFmtState.shapeMore`): the outline round the centre
        //: line is what is drawn, the centre line stays the hit band and the label's path.
        const shaped = endpoints && parsed.shape ? wbFmtState.shapeMore?.shapedLink(parsed, endpoints) : null;
        if (shaped) {
          shapedLine = true;
          pathData = shaped.d;
          hitboxData = shaped.centre;
          strokeWidth = String(shaped.stroke);
          dashArray = null;
          if (shaped.paint !== "outline") {
            fill = stroke;
            fillOpacity = shaped.paint === "tube" ? 0.2 : 1;
          }
        }
      }
    }
  } catch(e) {}
  return { pathData, hitboxData, shapedLine, stroke, strokeWidth, strokeOpacity, fill, fillOpacity, dashArray, isHighlighterStroke, shapeData, linkData };
};

//: The look put on the sketch group's elements; returns the path drawn.
renderWhiteboard.parts.wbPaintSketchLook = function wbPaintSketchLook(node, d, look0) {
  let { pathData, hitboxData, shapedLine, stroke, strokeWidth, strokeOpacity, fill, fillOpacity, dashArray, isHighlighterStroke, shapeData, linkData } = look0;
  d3.select(node).select(".sketch-hitbox").attr("d", hitboxData ?? pathData);
  //: The hand-drawn look (canvasdepth2): only the drawn line is roughened,
  //: so the hit band, the ports and the label keep the true shape.
  //: Rounded corners (draw.io's, `data.round`) and flow (`data.flow`): the
  //: drawn line only, like the rough look, so the hit band keeps the true
  //: shape. A flowing line with no dashes of its own gets the dashed look,
  //: since the marching is the dashes moving.
  const styled = shapeData || linkData;
  const plainLine = !(linkData && wbMapCrossLinkLook(linkData)) && !shapedLine;
  if (styled?.round && plainLine) pathData = wbRoundedPathD(pathData, styled.round, Boolean(linkData));
  else if (styled?.curve && plainLine) pathData = wbRoundedPathD.curved(pathData, Boolean(linkData));
  const flowing = Boolean(styled?.flow) && plainLine;
  if (flowing && !dashArray) dashArray = wbDashArray("dashed", Number(strokeWidth) || 3);
  const flowPeriod = flowing && dashArray ? dashArray.split(" ").map(Number).reduce((a, b) => a + b, 0) * (dashArray.split(" ").length % 2 ? 2 : 1) : 0;
  if (wbDrawsRough(shapeData || linkData, !plainLine)) pathData = wbRoughD(pathData, d.id);
  // A gradient or a fill style swaps the plain colour for a paint server in
  // this group's own defs (null when there is none, which also drops a stale one).
  const fillPaint = wbSyncFillDefs(node, d.id, shapeData);
  if (fillPaint) fill = fillPaint;
  d3.select(node).select(".sketch-path")
    .classed("wb-flow", flowing)
    // The highlighter's multiply, re-applied every render and cleared on
    // every other kind so a reused element cannot keep it: the same reason
    // the width and opacity above are set explicitly rather than only when
    // present. Inline rather than a class because the export clones these
    // nodes into a standalone SVG.
    .style("mix-blend-mode", isHighlighterStroke ? wbHighlighterBlend() : null)
    // The flat end a marker leaves, set here rather than only on the live
    // path: the enter selection above appends every sketch with a round cap
    // and nothing updated it, so a highlighter stroke was square while it
    // was being drawn and round from the first render after mouseup
    // (measured: `getComputedStyle(...).strokeLinecap` read round on both
    // saved strokes while the pad read square).
    .attr("stroke-linecap", isHighlighterStroke ? HIGHLIGHTER_STYLE.lineCap : "round")
    .attr("stroke-linejoin", isHighlighterStroke ? HIGHLIGHTER_STYLE.lineJoin : "round")
    .attr("d", pathData)
    .attr("stroke", stroke)
    .attr("stroke-width", strokeWidth)
    .attr("stroke-opacity", strokeOpacity)
    .attr("fill", fill)
    .attr("fill-opacity", fillOpacity)
    // `null` removes the attribute entirely (d3's own convention) rather
    // than setting `stroke-dasharray=""`, which some renderers treat as
    // "zero-length dashes" instead of "solid", a reused element from a
    // dashed sketch must not leave a stale dasharray on a solid one.
    .attr("stroke-dasharray", dashArray);
  wbSetFlowAnimation(d3.select(node).select(".sketch-path").node(), flowing ? flowPeriod : 0);
  //: The Format panel's opacity and shadow (decision 19), on the group so
  //: the label goes with the shape; an attribute and an inline style, both
  //: of which the export's clone keeps.
  const look = shapeData || linkData;
  d3.select(node)
    .attr("opacity", look?.alpha != null && look.alpha < 1 ? look.alpha : null)
    .style("filter", wbShadowCss(look));
  wbSyncSketchTip(node, look);
  // After the path, which the label is laid out from (decision 12).
  wbPaintShapeLabel(node, shapeData, d);
  wbFmtState.effects?.paintShape(node, shapeData, pathData, d.id); // glass, picture fill, label shadow (whiteboard-effects.js)
  wbPaintLinkLabel(node, d, linkData);
  return pathData;
};

renderWhiteboard.parts.wbPaintSketch = function wbPaintSketch(d, strokePaintKey, linkEnds) {
  const strokeKey = strokePaintKey(d);
  const drawn = this.querySelector(".sketch-path");
  if (strokeKey && this._wbStrokeKey === strokeKey && drawn?.getAttribute("d") === this._wbStrokeD) return;
  const pathData = renderWhiteboard.parts.wbPaintSketchLook(this, d, renderWhiteboard.parts.wbSketchLook(d, linkEnds));
  this._wbStrokeKey = strokeKey;
  this._wbStrokeD = strokeKey ? pathData : null;
  //: The plain path, for the jump pass to go back to when its jumps no longer apply.
  this._wbPlainD = strokeKey ? pathData : null;
};
