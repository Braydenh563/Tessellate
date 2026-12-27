// Tessellate: the graph canvas, the frame (graph-canvas.js and its siblings).
//
// `gcDraw` and the passes it hands one frame to first: the edges and the node
// collection.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcDotR, gcDotScale, GC_HOVER_GROW, GC_LABEL_ALL_SMALL, GC_LABEL_ZOOM, GC_SIM_FLOOR, gcArrows, gcBalanceFit, gcBowPoint, gcBowScratch, gcCurvedLinks, gcDrawComposed, gcDrawLeavingLines, gcDrawLight, gcDrawMeaningNames, gcDrawNebulae, gcDrawTopicHulls, gcDrawTreemap, gcEdgeLook, GC_EDGE_TINTED, gcEdgePath, gcEl, gcFadeStep, gcFadeToward, gcGlideStep, gcHighlight, gcHoverGrow, gcHoverStep, gcIsNote, gcKeyboardId, gcLabelZoom, gcLightFrame, gcLinkWidth, gcLitAlpha, gcSmooth, gcStill, gcTab, gcTabHidden, gcTickSnaps, gcVisibleAtTime } = GC;

  //: **A moving map strokes its thin links as hairlines** (GR1 and GR2 1101).
  //: A link is 1.3 CSS px wide at every zoom, and a stroke wider than one
  //: device pixel is outlined before it is filled: one bucket of 1,879 curved
  //: links was 21 ms of raster at 1x, a 2,000-note drag at 4x spent 3.6 s of
  //: its 4.7 s of draws there. One device pixel is the raster's hairline, 0.9
  //: ms for the same links, and with the alpha scaled by the width it lays
  //: within 3% of the ink. Only while the map moves (a layout running, a
  //: drag), the same rule as the plain frames (`gcLightFrame`); the frame at
  //: rest strokes at the true width (`hairDrawn`, redrawn at `end`). A dashed
  //: line keeps its stroke: a hairline drops the dash's ends.
  const GC_HAIR_PX = 1.5;

  function gcSetStroke(ctx, s, width, k, alpha, dashed) {
    const device = width * (s.dpr || 1);
    const hair = s.strokeMoving && !dashed && device > 1 && device <= GC_HAIR_PX;
    ctx.lineWidth = (hair ? 1 / (s.dpr || 1) : width) / k;
    ctx.globalAlpha = hair ? Math.min(1, alpha * device) : alpha;
    if (hair) s.hairDrawn = true;
  }

  //: **An ink line measures 3:1 after antialiasing** (L-graph-38: a bridge
  //: between two categories, ink at 0.5 over 0.85 px, peaked at 2.28:1 in light
  //: on the 40 fixture). A thin line covers `GC_LINE_COVER` of its brightest
  //: pixel (measured at 1x); `gcInkAlpha` is the least alpha that keeps ink over
  //: the ground at `GC_LINE_CONTRAST` there, so the light theme lifts its quiet
  //: lines and the dark one, already over, keeps them.
  const GC_LINE_CONTRAST = 3.1;
  const GC_LINE_COVER = 0.75;

  function gcInkAlpha(ink, ground, reach = false) {
    const lum = (c) => c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
    const ratio = (a) => { const L = [lum(ground.map((g, i) => g + (ink[i] - g) * a * GC_LINE_COVER)), lum(ground)].sort((p, q) => q - p); return (L[0] + 0.05) / (L[1] + 0.05); };
    if (ratio(1) < GC_LINE_CONTRAST) return reach ? null : 1;
    let lo = 0, hi = 1;
    for (let i = 0; i < 16; i++) { const mid = (lo + hi) / 2; if (ratio(mid) < GC_LINE_CONTRAST) lo = mid; else hi = mid; }
    return hi;
  }

  //: This theme's floor, read once per token read (`gcThemeChanged` makes new tokens).
  function gcInkFloor(s) {
    const tokens = GC.s.gcTokens;
    if (tokens.inkFloor != null) return tokens.inkFloor;
    let el = s.canvas, ground = null;
    for (; el && !ground; el = el.parentElement) {
      const c = (getComputedStyle(el).backgroundColor.match(/[\d.]+/g) || []).map(Number);
      if (c.length >= 3 && (c.length < 4 || c[3] > 0.9)) ground = c.slice(0, 3);
    }
    const ink = hexRgb(tokens.ink);
    tokens.ground = ground;
    tokens.inkFloor = ink && ground ? gcInkAlpha(ink, ground) : 0;
    return tokens.inkFloor;
  }

  //: **A dot too small for its rim holds 3:1 itself** (L-graph-102): under `GC_LOD_PX` a note is a flat
  //: disc with no rim, and the automatic colours are 1.0 to 2.7 on the light ground (1,833 of 2,000 notes
  //: at fit, 1440x900). Its colour is eased toward the ink until it reads (`gcTess.readable`); a larger
  //: dot keeps its colour and the rim that already clears. Once per colour per token read.
  function gcLodInk(s, colour) {
    const tokens = GC.s.gcTokens;
    const memo = (tokens.lodInk ||= new Map());
    if (memo.has(colour)) return memo.get(colour);
    gcInkFloor(s);
    const shown = tokens.ground ? gcTess.readable(colour, `rgb(${tokens.ground.join(",")})`, tokens.ink) : colour;
    memo.set(colour, shown);
    return shown;
  }

  //: **Every colour rule's lines hold 3:1, not ink's alone** (L-graph-60: under Colour by Age a pale blue line
  //: peaked at 1.36:1 in light). A line's colour, a tint or a token, gets its own floor, and one that cannot reach
  //: 3:1 at full strength is mixed toward the ink a tenth at a time until it can. Once per colour per token read.
  function gcLineInk(s, colour) {
    const tokens = GC.s.gcTokens;
    const memo = (tokens.lineInk ||= new Map());
    if (memo.has(colour)) return memo.get(colour);
    gcInkFloor(s);
    const [ground, ink, rgb] = [tokens.ground, hexRgb(tokens.ink), hexRgb(colour)];
    let line = { colour, floor: 0 };
    for (let t = 0; ground && ink && rgb && t <= 1.001; t += 0.1) {
      const mix = rgb.map((v, i) => Math.round(v + (ink[i] - v) * t));
      const floor = gcInkAlpha(mix, ground, true);
      if (floor != null) { line = { colour: t ? `rgb(${mix.join(",")})` : colour, floor }; break; }
    }
    memo.set(colour, line);
    return line;
  }

  //: A camera that has not moved for this long is at rest (`gcDraw`'s kept canvas).
  const GC_KEEP_STILL_MS = 150;

  //: What lies under the notes, in paint order: the scene layers, the lines, the traced path. A hover
  //: or drag frame keeps the scene's; a hidden frame paints none of it (L-graph-81).
  function gcDrawUnder(f) {
    const { s, ctx, k, inView } = f;
    if (f.unseen) {
      s.simScoreLabels = [];
      GC.gcSeatGroups(f);
      return;
    }
    const scene = !f.over && !f.drag;
    if (f.drag) s.groupSet = null; // a note moved: the clouds are measured again
    if (scene) {
      if (!s.tree?.matrix) gcDrawNebulae(ctx, s, inView); // a glow down a Matrix's diagonal greyed its squares
      gcDrawTreemap(ctx, s, k);
      if (s.tree?.paint) s.tree.paint(ctx, s, k);
      gcDrawTopicHulls(ctx, s, k);
      GC.gcSeatGroups(f);
      gcDrawMeaningNames(ctx, s, k);
    }
    //: A Matrix paints its own squares, lit ones too.
    if (s.tree?.matrix) s.simScoreLabels = [];
    else gcDrawEdges(f);
    if (scene) GC.gcDrawTrace(ctx, k, s);
  }

  //: What a layout keeps readable over its notes (the Timeline's dates); the hover layer never repaints it.
  function gcDrawFront({ s, ctx, k, over, drag }) {
    if (!over && s.tree?.front) s.tree.front(ctx, s, k);
    if (!over && !drag) GC.gcDrawGroupNames(ctx, s, k);
  }

  //: The fit balance waits for the timed label seating (L-graph-67).
  function gcFitWhenSeated(s, placedLabels) {
    if (!(s.fitCheck > 0) || GC.gcSeatPending(s)) return;
    const left = s.fitCheck - 1;
    s.fitCheck = 0;
    gcBalanceFit(s, placedLabels, left);
  }

  //: The fit, then the reveal once it is settled and every name is seated; a seating still under way asks for a frame of its own.
  function gcFitThenReveal(s, placedLabels) {
    gcFitWhenSeated(s, placedLabels);
    if (s.revealAfterFit && !(s.fitCheck > 0) && !s.seatJob) {
      s.revealAfterFit = false;
      GC.gcReveal(s);
    }
  }

  //: Whether this frame's label canvas may be kept for the next one: the map is at rest on its own canvas, no
  //: layout, drag or hover is running, the full draw is not dear, and the camera has been still a moment.
  function gcFrameKeepable(s) {
    return !s.paintMode && s.ctx.canvas === s.canvas && !s.layoutRunning && !s.dragNode && s.hoveredId == null
      && !gcTickSnaps(s) && performance.now() - (s.cameraAt || 0) > GC_KEEP_STILL_MS;
  }

  //: Nothing here for the flat map's painter: no canvas, or a view that draws itself.
  const gcNotFlat = (s) => !s.ctx || !s.canvas || gcSolid(s);

  //: **The Galaxy and the Brain draw their own frame** (graph-3d.js); what they held is let go at the first frame that is not theirs.
  function gcSolid(s) {
    if (gcTabHidden(s)) return false;
    const solid = s.nodes.length ? s.tree?.solid : null;
    //: The page left stays up until the next one is drawn (`page-staying`): its last picture stands.
    if (solid && document.body.dataset.tab === "graph") solid.draw();
    else if (!solid) s.solid?.leave();
    return Boolean(solid);
  }

  //: A fit of one of them, on `some` of its notes or all: true when it was.
  function gcFitSolid(s, instant, some) {
    const solid = s?.tree?.solid;
    solid?.frame(instant, some);
    return Boolean(solid);
  }

  const GC_LAYER_MODES = new Set(["rest", "dim", "still"]);

  //: Nothing this frame paints would be seen: a map not revealed yet, or one still behind its plain picture (`gcLightHold`).
  const gcUnseen = (s) => Boolean(s.seatOnly) || (!s.paintMode && s.canvas.style.opacity === "0" && !gcStill());

  function gcDraw(s = gcTab) {
    if (gcNotFlat(s)) return;
    if (gcTabHidden(s)) return;
    //: Where the camera is for this frame, whichever way it is painted (`gcCameraStill`).
    const cam = s.transform || d3.zoomIdentity;
    s.drawnCamera = { x: cam.x, y: cam.y, k: cam.k };
    if (GC.gcBubbleFrame(s)) return;
    //: What the map's canvas showed under the hover layer, kept only by a composed frame (`gcHoverLayerPaint`).
    if (!s.paintMode) [s.baseKeep, s.baseKey] = [s.baseKey, null];
    if (gcLightFrame(s)) return GC.gcHoverLayerHide(s), gcDrawLight(s);
    if (GC.gcLightHold(s)) return;
    if (!s.paintMode && GC.gcDrawLabels.frame(s)) return GC.gcHoverLayerHide(s);
    if (!s.paintMode && gcDrawComposed(s)) return;
    if (!s.paintMode) GC.gcHoverLayerHide(s);
    s.strokeMoving = Boolean(s.layoutRunning || s.dragNode);
    //: `paintMode` (`gcDrawComposed`): null paints the frame whole; "rest" and
    //: "dim" paint a scene layer offscreen; "over" paints the hover on top.
    const over = s.paintMode === "over";
    const layer = GC_LAYER_MODES.has(s.paintMode);
    //: **A drag repaints only what moves** (L-graph-66): the rest is one copy of a layer painted without it.
    const drag = !s.paintMode && s.dragNode ? GC.gcDragStill(s) : null;
    //: **A frame on a hidden canvas paints nothing** (L-graph-81): the first one is drawn only so the fit
    //: balances on the names it seats, then the camera moves and the reveal draws again. Its edges, sprites
    //: and raster were 200 to 240 ms at 4x CPU on 2,000 notes. Not under reduced motion, which cuts it in.
    const unseen = gcUnseen(s);
    if (!over) s.hairDrawn = false;
    if (!s.paintMode) s.scene = s.sceneWarm = null;
    const started = performance.now();
    //: Advanced once, before anything is measured, so every radius in this frame
    //: agrees, and another frame is asked for only while it is still moving.
    const easing = gcHoverStep(s);
    //: The glide's last frame lands the notes (a tree's lines follow them, `gcTreePath`).
    const gliding = gcGlideStep(s);
    //: A whole frame after composed ones lands every fade at once: the dims it
    //: would fade from are the scene's, not what was on screen.
    const snap = !s.paintMode && s.composed;
    s.composed = false;
    const fadeStep = s.paintMode ? s.paintFade : snap ? (gcFadeStep(s, true), 1) : gcFadeStep(s, gcStill());
    const litAlpha = over ? gcSmooth : gcLitAlpha;
    const ctx = s.ctx;
    const t = s.transform || d3.zoomIdentity;
    const k = t.k;
    const pad = s.paintPad || { x: 0, y: 0 };
    //: The hover layer's canvas starts at its box, not at the map's corner.
    const at = s.overOrigin || { x: 0, y: 0 };
    ctx.setTransform(s.dpr, 0, 0, s.dpr, s.dpr * (pad.x - at.x), s.dpr * (pad.y - at.y));
    const band = s.paintBand;
    if (band) {
      ctx.beginPath();
      ctx.rect(-pad.x, band.y0, s.dims.w + 2 * pad.x, band.y1 - band.y0);
      ctx.clip();
    }
    if (drag) GC.gcDragBlit(s, drag);
    else if (!over && !s.seatOnly) ctx.clearRect(-pad.x, -pad.y, s.dims.w + 2 * pad.x, s.dims.h + 2 * pad.y);
    ctx.save();
    ctx.translate(t.x, t.y);
    ctx.scale(k, k);

    // Cull to the visible world rectangle. On a 2,000-note map zoomed in, this
    // is the difference between drawing 2,000 nodes and drawing forty.
    const margin = 80 / k;
    const view = {
      left: (-t.x - pad.x) / k - margin,
      top: (-t.y - pad.y) / k - margin,
      right: (s.dims.w + pad.x - t.x) / k + margin,
      bottom: (s.dims.h + pad.y - t.y) / k + margin,
    };
    //: **In the Tessellation view the cell is the note** (L-graph-131): no dot, no floating name while the
    //: title sits in its tile; a cell is in view while any of its box is.
    const tess = Boolean(s.tree && s.tree.tess);
    const inView = tess
      ? (n) => gcTess.inView(n, view)
      : (n) => !(over && s.tree?.under?.(n)) && n.x >= view.left && n.x <= view.right && n.y >= view.top && n.y <= view.bottom;

    const hl = gcHighlight(s);
    //: The labels switch is the Graph tab's. A pane is small enough that its
    //: handful of labels are the point of it, so they are always on there.
    //: Matrix names its own rows and columns (`tree.ownNames`).
    const labelsOn = !s.tree?.ownNames && (s.size !== "full" || (gcEl("graph-labels")?.checked ?? true));

    //: Read from the switch itself, like the labels above, so what the menu
    //: shows and what is drawn cannot disagree (the owner: "it is showing
    //: curved links even when it is visibly off??"); the stored value only
    //: stands in for a pane, which has no switch.
    const curvedLinks = gcCurvedLinks(s);

    //: The note whose similarity scores are written on its lines: the one
    //: pointed at, else the one the keyboard is on, else the one whose panel is
    //: open. Its lines are the ones not dimmed, so the numbers sit on the only
    //: lines still in full view.
    const openId = s.size === "full" && typeof graphPopupId !== "undefined" ? graphPopupId : null;
    const scoreFor = s.hoveredId ?? gcKeyboardId(s) ?? openId;
    //: **The note Focus is on** (L-graph-32): ringed and named like the note whose card is open, while the map is narrowed to it.
    const focusId = s.size === "full" && graphFocusModeId ? graphFocusModeId : null;
    const f = {
      s, ctx, t, k, over, layer, fadeStep, litAlpha, view, inView, hl, labelsOn, curvedLinks, openId, focusId, scoreFor,
      easing, gliding, started, fading: false, labelZoom: 0, labelBase: null, othersFading: false, placedLabels: [],
      quiet: layer || Boolean(s.seatOnly),
      drag, unseen, moving: drag ? drag.moving : s.paintMode === "still" ? s.dragMoving : null,
    };
    gcDrawUnder(f);

    const { haloByColour, hotHalos, ringed, labelled: wanted, drawn } = gcCollectNodes(f);
    if (!tess) GC.gcAddLandmarkLabels(f, wanted, drawn);
    if (!unseen) {
      if (tess) gcInkFloor(s), gcTess.paint(f, haloByColour);
      else GC.gcPaintNodes(f, haloByColour, hotHalos);
      GC.gcDrawRings(f, ringed);
      if (!tess) GC.gcDrawRefMarks(f, drawn);
      gcDrawFront(f);
    }
    const labelled = tess ? gcTess.loose(f, wanted) : wanted;
    //: The drag still seats no names and keeps the scene's (L-graph-66): the drag frame draws them.
    const { book, placedLabels } = s.paintMode === "still" ? { book: s, placedLabels: [] } : GC.gcSeatLabels(f, labelled, drawn);
    //: A whole frame, on the visible canvas, whose only fade is the names: the
    //: canvas as it stands before them is kept for the label frames
    //: (`gcDrawLabels.frame`).
    const othersFading = f.fading;
    //: **No copy while the camera is moving** (PF10). Each zoom step asks for a draw that drops the kept
    //: canvas (`gcRequestDraw`), so the copy taken under a fit glide was never shown: at 4x on a
    //: 1,100-note map six glide frames each copied the canvas for 105 ms, 631 of 1,336 ms of draw time.
    //: The glide's last step (its "end") draws once more, and that frame keeps. A layout, a drag or a
    //: hover is refused by `gcDrawLabels.frame` too.
    //: **Nor on a map whose full draw is dear** (`gcTickSnaps`, PF10): the copy is a `drawImage` of the
    //: visible canvas, which forces the frame's whole raster at once, 603 of 732 ms of draw time on the
    //: opening of 1,100 notes (long frames 2,246 and 1,948 ms summed, 1,014 and 1,531 without it). A
    //: fade on such a map is a few full frames at the draw cost's own pace, and the copy bought nothing.
    const keepable = gcFrameKeepable(s);
    let labelBase = null;
    if (s.paintMode !== "dim" && s.paintMode !== "still" && !unseen && GC.gcDrawLabels(ctx, s, placedLabels, fadeStep, k, keepable && !othersFading ? () => (labelBase = GC.gcDrawLabels.keep(s)) : null)) f.fading = true;
    if (!over) gcFitThenReveal(s, placedLabels);

    f.othersFading = othersFading;
    f.labelBase = labelBase;
    f.placedLabels = placedLabels;
    if (!unseen) GC.gcDrawScorePills(f, drawn, book);
    GC.gcFrameEnd(f, drawn);
  }

  //: The pieces of one `gcDraw` frame, in the order it paints them. `f` is the frame's
  //: state (`s`, the context, the camera, the cull box, what is lit, what is still fading).
  //: The lines a frame draws: a hover's own, a resting tree's in steps (`treeWrap.trunks`), else every one whole.
  //: No note can leave its row (nothing is dragged in a computed layout, `gcMakeDrag`), so no step leaves a gap.
  function gcEdgeList({ s, over, hl, moving, drag }) {
    if (over && !s.searchOver) return gcOverEdges(s);
    const edges = over || drag ? s.edges : GC.gcOutsideRibbons(s);
    const whole = over || moving || s.gliding || hl.active || hl.hovering || s.timeCutoff != null;
    if (hl.hovering && !over && s.restEdges?.length) return edges.concat(s.restEdges.filter((e) => e.source.id === s.hoveredId || e.target.id === s.hoveredId));
    if (whole || s.layoutKind !== "tree") return edges;
    if (s.trunks?.of !== s.edges || s.trunks.n !== s.edges.length) s.trunks = { of: s.edges, n: s.edges.length, list: gcLayouts.treeWrap.trunks(s.edges) };
    return s.trunks.list;
  }

  //: The hover strokes only the lines of the notes it lights, in the map's order: walking every
  //: edge for them was the largest script cost of a hover frame on 2,000 notes (L-graph-37).
  function gcOverEdges(s) {
    let ix = s.edgeIndex;
    const lines = GC.gcAllLines(s); //: A pointed-at note shows every line it has, the ones left out at rest too.
    if (!ix || ix.edges !== lines || ix.n !== lines.length) {
      const by = new Map();
      lines.forEach((e, i) => {
        for (const end of [e.source, e.target]) {
          const id = end && typeof end === "object" ? end.id : end;
          if (!by.has(id)) by.set(id, []);
          by.get(id).push(i);
        }
      });
      ix = s.edgeIndex = { edges: lines, n: lines.length, by };
    }
    const at = new Set();
    for (const id of s.overCentres.keys()) for (const i of ix.by.get(id) || []) at.add(i);
    return [...at].sort((x, y) => x - y).map((i) => lines[i]);
  }

  //: **A bucket of too many dashes is stroked solid at the dash's own coverage** (L-graph-2134). The raster expands
  //: every dash of every line, and a band's clip does not shorten that: 2,000 notes in Radial put one dashed
  //: filing stroke of 270 ms into each of 17 bands (4.6 s of 5.4 s, profiled). `onScreen` is the bucket's lines
  //: end to end in map pixels; past `GC_DASH_MAX` dashes the pattern is texture under a pixel of the line's own
  //: weight, so the same ink goes down as a solid line at on / (on + off).
  const GC_DASH_MAX = 4000;

  function gcDashPlan(dash, onScreen) {
    if (!dash || onScreen / (dash[0] + dash[1]) <= GC_DASH_MAX) return { dash, cover: 1 };
    return { dash: null, cover: dash[0] / (dash[0] + dash[1]) };
  }

  //: **A line between two categories runs from one's colour to the other's** (the owner, 2026-12-24: "do your magic
  //: on the graph visually"): grey said only that it was a bridge, and on a glass map it read as a scratch. It
  //: keeps its quiet weight, and each end keeps its 3:1 floor (`gcLineInk`). A gradient belongs to one line, so
  //: these are stroked one by one, and past `GC_BLEND_MAX` in view the rest stay in the grey bucket.
  const GC_BLEND_MAX = 240;
  function gcBlends(edge, a, b, tree) {
    return (edge._cross || tree) && !edge._tint && !edge._similar && GC_EDGE_TINTED[edge.kind] && a.colour !== b.colour && hexRgb(a.colour) && hexRgb(b.colour);
  }

  function gcStrokeBlends(f, blends, widthScale) {
    const { s, ctx, k, over, curvedLinks } = f;
    ctx.setLineDash([]);
    for (const { edge, a, b, style, level } of blends) {
      const [from, to] = [gcLineInk(s, a.colour), gcLineInk(s, b.colour)];
      const ink = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
      //: Each end holds its colour for a quarter of the way, so a short line still shows both.
      ink.addColorStop(0.25, from.colour);
      ink.addColorStop(0.75, to.colour);
      ctx.strokeStyle = ink;
      const dim = over ? 0 : 0.06;
      const alpha = Math.max(dim + (style.alpha - dim) * (level / 10), Math.max(from.floor, to.floor) * (level / 10));
      gcSetStroke(ctx, s, style.width * widthScale, k, alpha, false);
      if (s.tree) {
        ctx.stroke(gcTreePath(s, edge));
        continue;
      }
      ctx.beginPath();
      gcEdgePath(ctx, a, b, curvedLinks, edge._side, null, gcBowScratch);
      ctx.stroke();
    }
  }

  // Both ends off-screen on the same side: nothing of the line can be in
  // frame. A cheap, conservative test, an edge crossing the viewport with
  // both ends outside still gets drawn.
  function gcLineOutside(a, b, view) {
    return (
      (a.x < view.left && b.x < view.left) ||
      (a.x > view.right && b.x > view.right) ||
      (a.y < view.top && b.y < view.top) ||
      (a.y > view.bottom && b.y > view.bottom)
    );
  }

  //: **A dot on a line says it has a reason, on the links of the note pointed at** (the owner, 2026-12-25: "I cant tell
  //: if links do or dont have a reason"; then 2026-12-26, of a diamond on every such line: "they look wierd and out of
  //: place"). Most links have one, so a mark on each covered the map; at rest the heavier line says it. A line too
  //: short on screen to carry the dot goes without.
  const GC_REASON_PX = 3;
  const GC_REASON_LINE_PX = 34;

  //: The middle of the line as it is drawn: the bow's own middle, or a computed layout's path measured once.
  function gcLineMiddle(s, edge, a, b, curved) {
    if (!s.tree || s.tree.map) {
      if (!curved) return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      const bow = gcBowPoint(a, b, gcBowScratch, edge._side);
      return { x: (a.x + b.x) / 4 + bow.x / 2, y: (a.y + b.y) / 4 + bow.y / 2 };
    }
    const drawn = gcTreePath(s, edge); // the path for where the ends are now, never a kept one read directly
    if (edge._midOf !== drawn || !edge._mid) {
      const line = document.createElementNS("http://www.w3.org/2000/svg", "path");
      line.setAttribute("d", s.tree.path ? s.tree.path(edge) : s.tree.arc ? arcPath(edge) : hierarchyPath(edge, s.tree.radial));
      edge._mid = line.getPointAtLength(line.getTotalLength() / 2);
      edge._midOf = drawn;
    }
    return edge._mid;
  }

  function gcMarkReasons(f, lines) {
    const { s, ctx, k, curvedLinks, over, hl } = f;
    if (over ? s.searchOver : !hl.hovering) return; // nothing is pointed at
    if (s.tree?.box) return; // drawn as squares or stacked arcs, not lines with a middle to read
    const levels = new Map();
    for (let i = 0; i < lines.length; i += 2) {
      const edge = lines[i], level = lines[i + 1];
      const { source: a, target: b } = edge;
      if (!over && a.id !== s.hoveredId && b.id !== s.hoveredId) continue;
      if (!edge._reasoned || !level || Math.hypot(a.x - b.x, a.y - b.y) * k < GC_REASON_LINE_PX) continue;
      if (!levels.has(level)) levels.set(level, new Path2D());
      const { x, y } = gcLineMiddle(s, edge, a, b, curvedLinks);
      const r = GC_REASON_PX / k;
      const path = levels.get(level);
      path.moveTo(x + r, y);
      path.arc(x, y, r, 0, 2 * Math.PI);
    }
    ctx.setLineDash([]);
    ctx.lineWidth = 2 / k;
    ctx.strokeStyle = GC.s.gcTokens.card;
    ctx.fillStyle = GC.s.gcTokens.ink;
    for (const [level, path] of levels) {
      ctx.globalAlpha = level / 10;
      ctx.stroke(path);
      ctx.fill(path);
    }
  }

  function gcDrawEdges(f) {
    const { s, ctx, k, over, layer, hl, view, fadeStep, curvedLinks, scoreFor } = f;
    // --- edges -------------------------------------------------------------
    // Bucketed by recipe and by whether they are dimmed, so the context's
    // stroke state is set once per bucket rather than once per edge. A dashed
    // stroke is the expensive one, and there are only ever a handful of dashes.
    const buckets = new Map();
    //: Similarity lines in buckets of their own, stroked first so they sit
    //: beneath every link (INBOX 412: the server appends them after the links,
    //: so bucket order alone painted them on top).
    const simBuckets = new Map();
    const blends = [];
    const reasoned = [];
    s.simScoreLabels = [];
    const arrows = !s.tree && gcArrows(s);
    //: A spark drifts along the pointed-at note's arrowed links, unless motion
    //: is reduced (the system's setting or the app's own).
    const drifting =
      arrows &&
      s.hoveredId != null &&
      !gcStill();
    const drift = [];
    //: The glow and core only while few sparks are in view (the last frame's
    //: count): a dense view gets the spark and the taper, inside the +0.5 ms
    //: budget on the 417-note map (graphspark.js).
    const sparkRich = (s.sparksDrawn || 0) <= 300;
    let sparks = 0;
    const widthScale = gcLinkWidth();
    const simLo = s.simRange ? s.simRange[0] : GC_SIM_FLOOR;
    const simHi = s.simRange ? s.simRange[1] : 1;
    for (const edge of gcEdgeList(f)) {
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      if (!gcVisibleAtTime(a, s) || !gcVisibleAtTime(b, s)) continue;
      //: The still layer holds the lines that stay; a drag frame strokes the ones that move.
      if (f.moving && (f.moving.has(a.id) || f.moving.has(b.id)) !== Boolean(f.drag)) continue;
      if (gcLineOutside(a, b, view)) continue;
      //: The hover draws only the lines of the notes it lights, at how lit each is.
      const centre = over ? (s.searchOver ? 1 : Math.max(s.overCentres.get(a.id) || 0, s.overCentres.get(b.id) || 0)) : 1;
      if (!centre) continue;
      const bySearch = !hl.active || (hl.searchOk(a) && hl.searchOk(b));
      const byHover =
        over || !hl.hovering || a.id === s.hoveredId || b.id === s.hoveredId;
      const dim = !(bySearch && byHover);
      if (over && dim) continue;
      //: A scene layer is drawn as it will rest, and keeps nothing of it.
      const lit = over ? centre : layer ? (dim ? 0 : 1) : (edge._lit = gcFadeToward(edge._lit, dim ? 0 : 1, fadeStep));
      if (!layer && !over && lit !== (dim ? 0 : 1)) f.fading = true;
      //: Eleven steps of lit-ness, so a fade still strokes in buckets.
      const level = Math.round(gcSmooth(lit) * 10);
      if (edge._styleEpoch !== s.epoch) gcEdgeLook(edge, a, b, simLo, simHi, s.epoch);
      const similar = edge._similar;
      reasoned.push(edge, level);
      //: **A line between clusters is quiet until asked about** (INBOX 693,
      //: the owner: cross-cluster links "thin and muted (only highlighted on
      //: hover)"). The clusters are what the map says; the lines between them
      //: are the footnote. Thinner and fainter, unless the pointer is on one
      //: of its ends; a contradiction keeps its warning.
      const quiet = edge._cross && !(hl.hovering && byHover);
      const style = quiet ? edge._quietStyle : edge._style;
      if (!arrows && !s.tree?.map && blends.length < GC_BLEND_MAX && gcBlends(edge, a, b, s.tree)) {
        blends.push({ edge, a, b, style, level });
        continue;
      }
      const slot = level * 2 + (quiet ? 1 : 0);
      const key = edge._keys[slot] || (edge._keys[slot] = `${edge.kind}|${edge._tint || style.colour}|${style.width}|${style.alpha}|${style.dash}|${level}`);
      const into = similar ? simBuckets : buckets;
      let bucket = into.get(key);
      if (!bucket) {
        bucket = { style, level, tint: edge._tint, path: new Path2D(), quiet, len: 0 };
        into.set(key, bucket);
      }
      bucket.len += Math.abs(a.x - b.x) + Math.abs(a.y - b.y); //: world units, the dash count's measure (`gcDashPlan`)
      if (similar && scoreFor != null && (a.id === scoreFor || b.id === scoreFor)) {
        // From the note in focus towards its match, whichever end is which.
        const [from, to] = a.id === scoreFor ? [a, b] : [b, a];
        s.simScoreLabels.push({ from, to, score: edge.score });
      }
      if (s.tree && !s.tree.map) {
        // A tree's edges are curves between fixed points. `hierarchyPath` and
        // `arcPath` already return SVG path data, and Path2D speaks it, so the
        // curve maths is shared with the SVG renderer rather than rewritten.
        bucket.path.addPath(gcTreePath(s, edge));
        // No arrow on a link that runs both ways (INBOX 693, `two_way` from /graph).
      } else if (arrows && edge.kind === "link" && !edge.two_way) {
        const bow = curvedLinks ? gcBowPoint(a, b, gcBowScratch, edge._side) : null;
        GC.gcLinkSpark(bucket, a, bow, b, k, sparkRich);
        sparks += 1;
        if (drifting && (a.id === s.hoveredId || b.id === s.hoveredId)) drift.push({ a, bow: bow && { x: bow.x, y: bow.y }, b, bucket });
      } else {
        gcEdgePath(bucket.path, a, b, curvedLinks, edge._side, null, gcBowScratch);
      }
    }
    const strokeBucket = (bucket) => {
      const style = bucket.style;
      const line = gcLineInk(s, bucket.tint || GC.s.gcTokens[style.colour] || GC.s.gcTokens.muted);
      ctx.strokeStyle = line.colour;
      // `.graph-edge.graph-dim` is opacity 0.06 in the stylesheet; kept, because
      // a dimmed edge that is still readable defeats the spotlight.
      //: The Map of meaning is about distance: its lines are a footnote, 0.6 of a link's strength.
      let alpha = (over ? 0 : 0.06) + (style.alpha - (over ? 0 : 0.06)) * (bucket.level / 10);
      //: A line is no fainter than 3:1 (`gcLineInk`); a dimmed one keeps its dimming.
      alpha = Math.max(alpha, line.floor * (bucket.level / 10));
      //: A line between two of its groups half that again (L-graph-86, the owner: the map "is hard to
      //: read"): the floor above drew it as strong as the strongest tie, 0.56 against 0.56.
      alpha *= s.tree?.map ? (bucket.quiet ? 0.3 : 0.6) : 1;
      //: An arrowed link thins from its source half to its target half.
      const plan = gcDashPlan(style.dash, bucket.len * k);
      alpha *= plan.cover;
      gcSetStroke(ctx, s, style.width * widthScale * (bucket.wide ? 0.8 : 1), k, alpha, !!plan.dash);
      ctx.setLineDash(plan.dash ? plan.dash.map((v) => v / k) : []);
      ctx.stroke(bucket.path);
      if (bucket.wide) {
        gcSetStroke(ctx, s, style.width * widthScale * 1.25, k, alpha, !!plan.dash);
        ctx.stroke(bucket.wide);
        GC.gcFillSparks(ctx, bucket, alpha);
      }
    };
    for (const bucket of simBuckets.values()) strokeBucket(bucket);
    gcStrokeBlends(f, blends, widthScale);
    for (const bucket of buckets.values()) strokeBucket(bucket);
    gcMarkReasons(f, reasoned);
    ctx.setLineDash([]);
    if (!over && !f.drag) gcDrawLeavingLines(ctx, s, performance.now());
    if (!over) s.sparksDrawn = sparks;
    if (drift.length && GC.gcDrawDrift(ctx, s, drift, k)) f.fading = true;
    //: Off the note, its lap is spent: pointing at it again plays it again.
    if (!layer && !drifting) s.driftFor = null;
    ctx.globalAlpha = 1;

    if (!layer) {
      if (GC.gcDrawEdgeHover(ctx, s, k, fadeStep, curvedLinks)) f.fading = true;
    }
  }

  function gcCollectNodes(f) {
    const { s, k, over, layer, hl, inView, fadeStep, labelsOn, openId, focusId, drag, moving } = f;
    // --- nodes --------------------------------------------------------------
    // Two batched fills per colour (halo, then core) and one batched stroke for
    // the ordinary ring. Only the handful of nodes that are hovered, matched,
    // pinned, held, hub or on a path get their own stroke.
    const haloByColour = new Map();
    const labelZoom = s.size === "full" ? gcLabelZoom() : GC_LABEL_ZOOM;
    //: Text fade moves how far out names show, never how big a dot is: at its right end 42 notes were specks of 1 to 5 px.
    const dotZoom = Math.max(labelZoom, GC_LABEL_ZOOM);
    s.dotScale = gcDotScale(k, dotZoom, s.dotCover || 0);
    //: Past the name zoom, not merely crowded, a name may cross a line (`gcLabelItems`).
    s.dotZoomed = k > labelZoom;
    let dotArea = 0;
    const screen = { left: -f.t.x / k, top: -f.t.y / k, right: (s.dims.w - f.t.x) / k, bottom: (s.dims.h - f.t.y) / k };
    const ringed = (s.ringed = []);
    const hubs = { path: new Path2D(), any: false };
    const labelled = [];
    const drawn = [];
    const hotHalos = [];
    for (const node of s.nodes) {
      //: The hover's lit set is asked first: on an `over` frame only its notes are drawn, and the
      //: visibility, view and finite tests for the other 2,000 were 100 to 127 ms of a hover or zoom
      //: profile at 4x CPU (L-graph-37).
      const lift = over ? (s.searchOver ? 1 : s.overLit.get(node.id)) : 1;
      if (!lift) continue;
      if (!Number.isFinite(node.x)) continue;
      if (!gcVisibleAtTime(node, s)) continue;
      if (!inView(node)) continue;
      if (moving && !drag && moving.has(node.id)) continue;
      //: A drag frame paints the notes that move (and the drop target); the rest are named, not painted.
      const paint = !drag || moving.has(node.id) || node === s.dropTarget;
      const dim = !(hl.searchOk(node) && (over || hl.hoverOk(node.id)));
      if (over && dim) continue;
      //: A scene layer or the hover writes its own lit-ness here; the whole
      //: frame after composed ones lands every fade at once (`snap`), so none
      //: of it leaks into a fade.
      node._lit = over ? lift : layer ? (dim ? 0 : 1) : gcFadeToward(node._lit, dim ? 0 : 1, fadeStep);
      if (!layer && !over && node._lit !== (dim ? 0 : 1)) f.fading = true;
      const key = node.colour;
      let halo = haloByColour.get(key);
      if (!halo) {
        //: Four batched fills per colour, not two: a soft glow outside the halo
        //: and a shine inside the core (the SVG renderer has both; the canvas
        //: renderer had flat discs, and the owner asked for nodes that look
        //: "more visually pleasing while keeping it professional"). Batched
        //: per colour like the halo, so the cost is two fills per colour per
        //: frame rather than two per node.
        halo = { colour: node.colour, nodes: [] };
        haloByColour.set(key, halo);
      }
      //: The hover growth, applied once and remembered on the node, so the core,
      //: the halo, the plain ring, the hub ring and the special ring below all
      //: draw against the same radius this frame. Reading it four times would
      //: let the ring and the dot it rings disagree by a fraction of a pixel
      //: mid-ease, which reads as a shimmer on the outline.
      node._grow = gcHoverGrow(node, GC_HOVER_GROW, s);
      //: The at most two nodes mid-ease, kept aside so their halo can be lit
      //: without breaking the colour batching every other node relies on.
      const heat = gcHoverGrow(node, 1, s);
      if (heat > 0 && paint) hotHalos.push({ node, heat });
      const r = gcDotR(node, s);
      if (!over && node.x >= screen.left && node.x <= screen.right && node.y >= screen.top && node.y <= screen.bottom) dotArea += node.r * node.r;
      if (paint) halo.nodes.push(node);
      drawn.push(node);
      node._dim = dim;
      //: The note whose popup is open keeps the focus ring (Brief 100 (c), a
      //: ring on the selected node), so the map says which dot the card is for.
      //: **A pointer hover wears no accent ring** (INBOX 1723, `gcHoverMark.draw`):
      //: `marked` is the keyboard's note, the open card's and the search's current
      //: hit, which take the offset focus ring; a note only pointed at is told by
      //: its own colour.
      const marked = node.id === gcKeyboardId(s) || node.id === openId || node.id === focusId || node.id === hl.current;
      const focused = marked || node.id === s.hoveredId;
      node._marked = marked;
      //: The note the keyboard just left keeps its ring while it shrinks back,
      //: fading with it, and the one it arrived on fades its ring in (a pointer
      //: hover has no ring to keep: its hairline eases in `gcHoverMark.draw`).
      const leaving = !marked && gcKeyboardId(s) != null && node.id === s.hoverFrom && heat > 0;
      const ringFade = leaving || (marked && node.id === s.hoverTo) ? heat : 1;
      const matched = hl.active && hl.searchOk(node);
      const onPath = hl.onPath ? hl.onPath.has(node.id) : false;
      const special =
        marked ||
        leaving ||
        matched ||
        onPath ||
        node.pinned ||
        //: Held only means something in Force: a computed layout holds every
        //: note, and the test without the layout gave every treemap dot the
        //: fallback accent ring below (INBOX 1300 C37, "all the same").
        (node.fx != null && s.layoutKind === "force") ||
        !gcIsNote(node) ||
        node === s.dropTarget;
      if (paint && special) {
        ringed.push({ node, focused: marked || leaving, ringFade, matched, onPath, dim });
      } else if (paint && !dim && (s.adj.get(node.id) || { size: 0 }).size >= 3) {
        // **A hub's ring is batched, not drawn per node.** Average degree in a
        // real notebook is about four, so "degree >= 3" is most of the map: one
        // `beginPath`/`stroke` each was 2,000 stroke calls a frame at the fitted
        // zoom and on its own blew the 16 ms budget. Every hub ring is the same
        // colour and the same width, so it is one path and one stroke.
        hubs.path.moveTo(node.x + gcDotR(node, s), node.y);
        hubs.path.arc(node.x, node.y, gcDotR(node, s), 0, Math.PI * 2);
        hubs.any = true;
      }
      // Labels come on by zoom, and a hovered or spotlit note always shows its
      // own: including with the Labels tickbox off, which is what
      // `.graph-labels-hidden g.graph-focus .graph-label { opacity: 1 }` does on
      // the SVG renderer. "Labels off" means "not all of them", not "never".
      // "Labels on" means on. Reported with a screenshot: the tickbox was on
      // and one hovered label showed, because every other label waited for a
      // zoom past GC_LABEL_ZOOM that a fitted 35-note map never reaches. Below
      // GC_LABEL_ALL_MAX nodes the tickbox shows them all at any zoom; above
      // it the zoom gate stays, since 2,000 labels at the fitted zoom are
      // paint the eye cannot read and the frame budget cannot afford.
      const labelsForAll = labelsOn && s.nodes.length <= GC_LABEL_ALL_SMALL && k > labelZoom - GC_LABEL_ZOOM;
      //: A match is named whatever the tickbox says: the label is why somebody typed.
      if (!dim && ((labelsOn && (labelsForAll || k > labelZoom)) || matched || focused)) {
        labelled.push(node);
      }
    }
    f.labelZoom = labelZoom;
    //: The crowding is read from this frame's notes for the next (world units, so the zoom cancels);
    //: a frame whose view changed it much asks for one more at the new size.
    if (!over && s.paintMode !== "still") {
      s.dotCover = (Math.PI * dotArea) / Math.max(1e-9, (screen.right - screen.left) * (screen.bottom - screen.top));
      if (Math.abs(gcDotScale(k, dotZoom, s.dotCover) - s.dotScale) > 0.02) f.fading = true;
    }
    //: No card-coloured ring and no accent ring on hubs any more: the sprite
    //: carries its own rim, and a hub is told by its size and its wider glow
    //: rather than by a painted outline (`hubs` is still gathered so the
    //: keyboard and hover paths that read it keep working).
    void hubs;
    void hubs;
    return { haloByColour, hotHalos, ringed, labelled, drawn };
  }

  //: **A tree's line is cached against where its two ends are** (the owner, 2026-12-13: Tree
  //: lines "dont match up" and end in empty space). The cache was rebuilt only while a glide ran
  //: (a `pathsStale` flag), and a line outside the view is skipped before that, so a line off screen
  //: through the glide's frames kept a mid-glide path: a Spread change then Fit left 13 drawn
  //: lines up to 628 units from their dots in Arc. Keyed by its ends, a line
  //: is rebuilt whenever a dot it joins has moved.
  function gcTreePath(s, edge) {
    const a = edge.source;
    const b = edge.target;
    const at = edge._pathAt;
    //: And against an arc's flattening (`arcFrame` sets `riseBy` at each fit, a resize included).
    if (!edge._path2d || !at || at[0] !== a.x || at[1] !== a.y || at[2] !== b.x || at[3] !== b.y || at[4] !== edge.riseBy) {
      edge._path2d = new Path2D(s.tree.path ? s.tree.path(edge) : s.tree.arc ? arcPath(edge) : hierarchyPath(edge, s.tree.radial));
      edge._pathAt = [a.x, a.y, b.x, b.y, edge.riseBy];
    }
    return edge._path2d;
  }

  //: **The cells take the whole free width** (the owner, 2026-12-24, of the graph's look; a wide map stood a third empty
  //: round them). The box fills the height the overlays leave, so its width is laid out in that scale. The minimap's
  //: corner takes no part: a box fitted whole hides it (graph-minimap.js), and L-graph-1501 cut the width for it on both
  //: sides. Returns the layout's width (the given one with no room to measure).
  function gcTreemapWidth(width, height, ins) {
    const { left = 0, right = 0, top = 0, bottom = 0 } = ins || {};
    const k = (height - top - bottom - 20) / height;
    return k > 0 ? Math.max(width * 0.5, (width - left - right - 20) / k) : width;
  }

  //: **A treemap name stays in its own group** (L-graph-99: 8 of 10 names crossed their group's right border,
  //: worst 154 px, so a note looked filed in the neighbour). A name is set beside its dot and ends with its
  //: column: too long for one line it takes a second (and a third) where the row is tall enough, then it is cut, and
  //: one cut to a few letters is left to hover (`false`): "Lec…" names nothing.
  //: Sets the node's text and width; returns where to seat it and its lines, or null off a treemap.
  function gcTreemapSeat(s, node, size, padX) {
    const group = s.tree.treemap.find((g) => g.category === (node.category || "Unfiled"));
    if (!group) return null;
    const r = GC.gcDotR(node, s);
    const x = node.x + r + 7;
    const room = Math.min(group.x1, node.cell?.right ?? group.x1) - x - padX * 2;
    if (room < size * 3) return false; // four letters: nothing to read, and no text to measure
    let lines = [node._labelText];
    if (node._labelWidth > room) {
      const most = Math.min(3, Math.floor((node.cell?.h || 0) / (size * 1.2)));
      lines = gcWrapName(node._labelText, room, most, size);
      const told = lines && gcTellApart(s, node, lines, room, size);
      if (told) lines = gcWrapName(told, room, most, size) || lines;
      if (!lines) return false;
      node._labelText = lines.join("\n");
      node._labelWidth = Math.max(...lines.map((line) => GC.gcLabelWidth(line, size)));
    }
    return { x, left: x - padX, align: "left", lines: lines.length };
  }

  //: **Names cut alike drop what they share** ("Design notes 1..." eighty times): the part that differs is what is
  //: left, or null where the cut already tells this note from its box's others.
  function gcTellApart(s, node, lines, room, size) {
    const last = lines.at(-1);
    if (!last.endsWith("…")) return null;
    if (s.namesFor !== s.nodes) {
      s.namesFor = s.nodes;
      s.namesBy = new Map();
      for (const n of s.nodes) {
        if (!n.preview) continue;
        if (!s.namesBy.has(n.category)) s.namesBy.set(n.category, []);
        s.namesBy.get(n.category).push(n.preview);
      }
    }
    const kept = lines.join(" ").slice(0, -1);
    const alike = (s.namesBy.get(node.category) || []).filter((name) => name !== node.preview && name.startsWith(kept));
    if (!alike.length) return null;
    let same = 0;
    while (same < node.preview.length && alike.every((name) => name[same] === node.preview[same])) same += 1;
    const from = node.preview.lastIndexOf(" ", same) + 1;
    if (from <= 0 || from >= node.preview.length) return null;
    const told = `…${node.preview.slice(from)}`;
    //: The first word stays where the line has room for both: "Design …41" says more than "…41".
    const whole = `${node.preview.split(" ")[0]} ${told}`;
    return node.preview.indexOf(" ") + 1 < from && GC.gcLabelWidth(whole, size) <= room ? whole : told;
  }

  //: `text` on up to `most` lines of `room`, broken at its spaces, the last one cut; null when that leaves a scrap.
  function gcWrapName(text, room, most, size) {
    const fits = (line) => GC.gcLabelWidth(line, size) <= room;
    const words = text.split(/\s+/);
    const lines = [];
    while (words.length && lines.length < Math.max(1, most)) {
      let line = words.shift();
      while (words.length && fits(`${line} ${words[0]}`)) line += ` ${words.shift()}`;
      lines.push(line);
      if (!fits(line)) break;
    }
    let last = lines.at(-1);
    if (words.length || !fits(last)) {
      last = words.length ? `${last} ${words[0]}` : last;
      while (last.length > 3 && !fits(`${last.replace(/[\s….]+$/, "")}…`)) last = last.slice(0, -1);
      lines[lines.length - 1] = `${last.replace(/[\s….]+$/, "")}…`;
      if (last.length <= 3 || lines.join(" ").length < 8) return null;
    }
    return lines;
  }

  //: How early a note is named: its links, a favourite counted as three more (so one with no link is named too).
  function gcNameWeight(node, s) {
    return (s.adj.get(node.id) || { size: 0 }).size + (node.pinned ? 3 : 0);
  }

  //: Of two notes with as many links, the newer is named first. The server's ISO stamps sort as text, so
  //: by code unit: `localeCompare` built a collator's key at each of 33,000 comparisons on 3,000 notes.
  function gcDrawnOrder(nodes, degree) {
    const keyed = nodes.map((node) => ({ node, links: degree(node), at: String(node.created_at || "") }));
    keyed.sort((a, b) => b.links - a.links || (a.at < b.at ? 1 : a.at > b.at ? -1 : 0));
    return { order: keyed.map((key) => key.node), degrees: keyed.map((key) => key.links) };
  }

  //: The notes best-connected first, kept until the notes or the links are replaced.
  function gcDegreeOrder(s, degree) {
    const c = s._degreeOrder;
    if (c && c.nodes === s.nodes && c.adj === s.adj && c.n === s.nodes.length && c.e === s.edges.length) return c;
    s._degreeOrder = { nodes: s.nodes, adj: s.adj, n: s.nodes.length, e: s.edges.length, ...gcDrawnOrder(s.nodes, degree) };
    return s._degreeOrder;
  }

  Object.assign(GC, { gcNameWeight, gcDegreeOrder, gcDrawnOrder, gcFitWhenSeated, gcTreemapWidth, gcTreemapSeat, gcDraw, gcFitSolid, gcLodInk, gcTreePath });
})();
