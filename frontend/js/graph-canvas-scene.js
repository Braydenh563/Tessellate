// Tessellate: the graph canvas, the composed and light frames (graph-canvas.js and its siblings).
//
// Highlight and search dimming, the 2x export, the composed scene layers and the light
// frame a busy moment draws.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcFadeStep, gcFadeToward, gcGlideStep, gcRequestDraw, gcSmooth, gcStill, gcTab, gcTickSnaps } = GC;

  //: **Two controls that were read out of the document on every frame.** The
  //: search box and the labels switch are static elements, and `gcDraw` walked
  //: the document for both of them on every frame of every pan, drag and hover:
  //: 41 lookups each over a forty-move pan. Cached by id, re-found if the node
  //: is ever replaced, which is the same shape the whiteboard's selection-bar
  //: lookup needed for the same reason.
  const gcElCache = new Map();

  function gcEl(id) {
    const hit = gcElCache.get(id);
    if (hit && hit.isConnected) return hit;
    const found = document.getElementById(id);
    if (found) gcElCache.set(id, found);
    else gcElCache.delete(id);
    return found;
  }

  //: **A search that is only a search** (no traced path, no "similar notes"
  //: spotlight) is drawn over the dimmed scene, as a hover is: the dimmed layer
  //: does not depend on what was typed, so it is painted once and kept, and each
  //: key draws only the notes it lights (audit 1029 G10: 80 ms a key at 2,000
  //: notes at 1x, nearly all of it the canvas commit of a whole repaint).
  function gcSearchOver(s) {
    if (s.size !== "full" || graphTrace || graphHighlightIds) return false;
    const box = gcEl("graph-search");
    return Boolean(box && box.value.trim());
  }

  //: What is dimmed and what is lit, in one pass, for the same reason the SVG
  //: renderer's `applyGraphHighlight` does it in one pass: search, the "similar
  //: notes" spotlight, a traced path and the hover neighbourhood are four
  //: sources of the same signal, and two of them computed separately contradict
  //: each other on screen.
  function gcHighlight(s = gcTab) {
    //: Search, the spotlight and a traced path are the Graph tab's own
    //: controls. A pane beside a note has none of them, and inheriting them
    //: would dim a five-node local map to 20% because somebody left a search in
    //: the box on another tab.
    const chrome = s.size === "full";
    const search = chrome ? gcEl("graph-search") : null;
    const query = (search ? search.value : "").trim().toLowerCase();
    const onPath = chrome && graphTrace ? new Set(graphTrace.ids) : null;
    const ids = chrome ? graphHighlightIds : null;
    const searching = gcSearchOver(s);
    //: The scene layers carry no search (see `gcSearchOver`), so they are good
    //: for every query; the over layer, and a whole frame, do.
    const layered = searching && (s.paintMode === "rest" || s.paintMode === "dim");
    const found = query && !layered ? graphSearchFor(s.nodes, query) : null;
    const searchOk = (n) => (onPath ? onPath.has(n.id) : ids ? ids.has(n.id) : !found || found.ids.has(n.id));
    //: The dimmed layer of the composed frame (`gcDrawComposed`) is the map as
    //: every hover leaves it: no note is a neighbour.
    const neighbours =
      s.paintMode === "dim" ? GC_NO_NEIGHBOURS : s.hoveredId != null && s.adj ? s.adj.get(s.hoveredId) : null;
    const hoverOk = (id) => neighbours == null || id === s.hoveredId || neighbours.has(id);
    return {
      active: Boolean(found || ids || onPath),
      onPath,
      hovering: neighbours != null,
      searching,
      //: The match Enter last went to: ringed and named whatever else is dimmed.
      current: found ? graphSearch.current : null,
      searchOk,
      hoverOk,
    };
  }

  function gcVisibleAtTime(node, s = gcTab) {
    if (s.timeCutoff == null) return true;
    if (node.isGroup) return true;
    const at = new Date(node.created_at || Date.now()).getTime();
    return at <= s.timeCutoff;
  }

  // --- Phase 4: export at 2x with the legend ------------------------------------------
  //: Re-renders the map into an offscreen canvas at `scale` times the screen's
  //: pixel density by swapping the draw target for one frame (gcDraw reads
  //: gcCtx and gcDpr; gcDims, the CSS size, stays the same, so the transform
  //: is identical and nothing moves). Upscaling the live bitmap would only blur it.
  function gcExportPng(scale = 2, s = gcTab) {
    if (!s.ctx || !s.canvas || !s.dims.w) return null;
    const out = document.createElement("canvas");
    out.width = Math.round(s.dims.w * s.dpr * scale);
    out.height = Math.round(s.dims.h * s.dpr * scale);
    const ctx = out.getContext("2d");
    const liveCtx = s.ctx;
    const liveDpr = s.dpr;
    try {
      s.ctx = ctx;
      s.dpr = liveDpr * scale;
      GC.gcDraw(s);
    } finally {
      s.ctx = liveCtx;
      s.dpr = liveDpr;
    }
    //: The page colour goes in behind what was drawn: `gcDraw` clears the whole
    //: canvas first, so a fill laid before it left a transparent file (audit b3).
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = "destination-over";
    const ground = { fill: GC.s.gcTokens.page || (resolvedTheme() === "dark" ? "#12141c" : "#eef1f5") };
    ctx.fillStyle = ground.fill;
    ctx.fillRect(0, 0, out.width, out.height);
    ctx.globalCompositeOperation = "source-over";
    //: What goes round it (picture-frame.js): the key to the colours and what is counted, beside the map and never over its notes.
    const legend = [...document.querySelectorAll("#graph-legend .legend-toggle:not(.legend-off)")]
      .map((item) => ({ text: item.textContent.trim(), colour: item.dataset.ink || GC.s.gcTokens.muted }))
      .filter((row) => row.text);
    const noteCount = s.nodes.filter((n) => !n.isGroup).length;
    const caption = `${nounCount(noteCount, "note")} · ${new Date().toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}`;
    const around = document.querySelector("#graph-focus-chip .graph-focus-name")?.textContent.trim();
    return { canvas: out, scale: s.dpr * scale, frame: { title: around ? `Graph around ${around}` : "Graph", note: caption, legend, ground: ground.fill } };
  }

  // --- the composed frame ------------------------------------------------------------
  //
  //: **A frame only the camera or the hover changed is composed, not painted**
  //: (audit 1029 G5, G8). Measured at CPU 4x on 500 notes: the paint's own
  //: script was 11 ms and the frame 67 to 133 ms; the rest was the raster of
  //: every line, dot and wash at commit (`LayerTreeHost::DoUpdateLayers`).
  //: Hiding the rest of the page, or a layer of its own for the canvas, changed
  //: nothing; one full-size `drawImage` a frame held 16.7 ms. So the map is
  //: painted into two layers at one camera, as it rests and with every note
  //: dimmed; a pan or zoom draws them moved, a hover crossfades them and paints
  //: only its own notes and lines on top. A moved layer is painted again once
  //: the camera is still for `GC_SCENE_SETTLE_MS`, or at once when it no longer
  //: covers the frame or is scaled past 2x. Anything else (`gcRequestDraw`
  //: without `cheap`) paints the frame whole, as before.
  const GC_SCENE_PAD = 0.15;

  const GC_SCENE_SETTLE_MS = 160;

  const GC_NO_NEIGHBOURS = new Set();

  function gcPaintLayer(s, mode, old, band) {
    const pad = { x: Math.round(s.dims.w * GC_SCENE_PAD), y: Math.round(s.dims.h * GC_SCENE_PAD) };
    const canvas = old ? old.canvas : document.createElement("canvas");
    const w = Math.round((s.dims.w + 2 * pad.x) * s.dpr);
    const h = Math.round((s.dims.h + 2 * pad.y) * s.dpr);
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    s.layerPaints = (s.layerPaints || 0) + 1;
    //: Painted with no hover at all: the hover is the layer on top.
    const keep = { ctx: s.ctx, hoveredId: s.hoveredId, hoverTo: s.hoverTo, hoverFrom: s.hoverFrom, hoverEase: s.hoverEase, hoverEdge: s.hoverEdge };
    const ctx = canvas.getContext("2d");
    Object.assign(s, { ctx, paintMode: mode, paintPad: pad, paintBand: band || null, paintFade: 1, hoveredId: null, hoverTo: null, hoverFrom: null, hoverEase: 1, hoverEdge: null });
    //: A band is held by a clip, taken and dropped here so no state leaks (`gcDraw`).
    ctx.save();
    try {
      GC.gcDraw(s);
    } finally {
      ctx.restore();
      Object.assign(s, keep, { paintMode: null, paintPad: null, paintBand: null });
    }
    return { canvas, pad };
  }

  //: **A settle repaint of a big map is painted in bands, a frame apart**
  //: (L-graph-16). At 2,000 notes and CPU 4x each wheel stop repainted the whole
  //: rest layer 160 ms later as one task (a 110 ms long task, measured: the
  //: script was 10 ms of it, the rest the raster at the next `drawImage`). The
  //: scaled layer on screen stays until the new one is whole; a camera move,
  //: or anything that repaints the frame (`sceneStale`), drops the build.
  const GC_SLICE_NODES = 300;

  const GC_SLICE_BANDS = 8;

  let gcFlushPixel = null;

  //: One band per composed draw (the composed draw asks for the next while a build
  //: is open, so there is no frame loop of its own). A build is the camera, the scene and the
  //: sizes it began with; if any has moved on, it starts again from band 0.
  function gcRestBuild(s, scene) {
    const t = s.transform || d3.zoomIdentity;
    let b = s.restBuild;
    if (!(b && b.scene === scene && b.t.k === t.k && b.t.x === t.x && b.t.y === t.y && b.w === s.dims.w && b.h === s.dims.h && b.dpr === s.dpr && b.tokens === GC.s.gcTokens)) {
      b = s.restBuild = { scene, t, i: 0, n: gcBands(s), canvas: s.restSpare || null, w: s.dims.w, h: s.dims.h, dpr: s.dpr, tokens: GC.s.gcTokens, pad: null };
    }
    const pad = { x: Math.round(s.dims.w * GC_SCENE_PAD), y: Math.round(s.dims.h * GC_SCENE_PAD) };
    //: Edges on whole device pixels, or a dot over a seam is blended in twice.
    const rows = Math.round((s.dims.h + 2 * pad.y) * s.dpr);
    const edge = (i) => Math.round((rows * i) / b.n) / s.dpr - pad.y;
    const layer = gcPaintLayer(s, "rest", b.canvas ? { canvas: b.canvas } : null, { y0: edge(b.i), y1: edge(b.i + 1) });
    b.canvas = layer.canvas;
    b.pad = layer.pad;
    //: Raster now, a band at a time, rather than all at the next `drawImage`.
    gcFlushPixel ||= document.createElement("canvas").getContext("2d");
    gcFlushPixel.drawImage(b.canvas, 0, 0, 1, 1, 0, 0, 1, 1);
    //: Bands remain: the draw asks for its next frame while `s.restBuild` is set.
    if (++b.i < b.n) return scene;
    s.restBuild = null;
    s.restSpare = scene.rest.canvas;
    return (s.scene = { t, w: b.w, h: b.h, dpr: b.dpr, tokens: b.tokens, dim: null, spare: scene.dim || scene.spare, rest: { canvas: b.canvas, pad: b.pad } });
  }

  //: **A big map's scene layers are painted in bands while it rests** (L-graph-37). Painted
  //: whole at the first hover, rest and dimmed layers were one 230 to 310 ms frame at 4x CPU on
  //: 2,000 notes; a band is about 30. A hover that lands mid-way finishes the bands left
  //: (`gcWarmFinish`); anything that repaints the frame, or moves the camera, drops the warm.
  function gcLayerBand(s, b, mode) {
    const pad = { x: Math.round(s.dims.w * GC_SCENE_PAD), y: Math.round(s.dims.h * GC_SCENE_PAD) };
    const rows = Math.round((s.dims.h + 2 * pad.y) * s.dpr);
    b.n ||= gcBands(s);
    const edge = (i) => Math.round((rows * i) / b.n) / s.dpr - pad.y;
    const layer = gcPaintLayer(s, mode, b.canvas ? { canvas: b.canvas } : null, { y0: edge(b.i), y1: edge(b.i + 1) });
    b.canvas = layer.canvas;
    b.pad = layer.pad;
    gcFlushPixel ||= document.createElement("canvas").getContext("2d");
    gcFlushPixel.drawImage(b.canvas, 0, 0, 1, 1, 0, 0, 1, 1);
    return ++b.i >= b.n;
  }

  //: **A band is a fixed share of pixels, not of the window** (L-general-1778). Eight bands were sized for about
  //: 1440x900 at 1x; at 2560x1504 and dpr 2 each was 12 times the pixels, and the warm's timer tasks ran 34 to
  //: 300 ms at 4x CPU, holding the next tab switch's frame (Graph's second visit 872 ms to paint). A build keeps
  //: its count (`b.n`), so its edges stay put while it runs.
  function gcBands(s) {
    return Math.max(GC_SLICE_BANDS, Math.ceil((GC_SLICE_BANDS * s.dims.w * s.dims.h * s.dpr * s.dpr) / (1440 * 900)));
  }

  function gcWarmCurrent(s, w) {
    const t = s.transform || d3.zoomIdentity;
    const same = t.k === w.t.k && t.x === w.t.x && t.y === w.t.y && s.dims.w === w.w && s.dims.h === w.h && s.dpr === w.dpr && GC.s.gcTokens === w.tokens;
    //: Not on a hidden tab (L-graph-90): the bands went on painting after Graph was left.
    return Boolean(w) && s.sceneWarm === w && same && !s.restBuild && !s.layoutRunning && !s.dragNode && !GC.gcTabHidden(s) && (w.scene ? s.scene === w.scene && !w.scene.dim : !s.scene);
  }

  //: The screen already shows camera `t` with nothing dimmed, lit or searched.
  function gcShownAsIs(s, t) {
    const sh = s.shownCamera;
    if (!sh || sh.k !== t.k || sh.x !== t.x || sh.y !== t.y) return false;
    return s.hoveredId == null && !s.dimA && !s.overCentres.size && !s.warmDim && !gcSearchOver(s);
  }

  //: **A warm part-way through the rest layer is left to its bands** (L-graph-1505): finishing them all on the
  //: first frame after a settle was a 146 ms task on 2,000 notes. Only while no hover, search or dimming asks.
  function gcWarmLeftToBands(s) {
    if (s.lasso || s.hoveredId != null || s.dimA > 0 || s.warmDim || gcSearchOver(s)) return false;
    return s.sceneWarm?.mode === "rest" && gcWarmCurrent(s, s.sceneWarm);
  }

  //: One band of the warm; true once both layers are whole and the scene is in place.
  //: The rest layer's names are seated in a step of their own: with the first band they were a 100 ms task.
  function gcWarmStep(s, w) {
    if (w.mode === "rest" && !w.b.i && !w.named) {
      w.named = true;
      w.b.canvas = gcSeatOnly(s, () => gcPaintLayer(s, "rest", w.b.canvas ? { canvas: w.b.canvas } : null)).canvas;
      return false;
    }
    if (!gcLayerBand(s, w.b, w.mode)) return false;
    if (w.mode === "rest") {
      w.rest = { canvas: w.b.canvas, pad: w.b.pad };
      if (s.lightHold) gcLightLift(s, w);
      w.mode = "dim";
      w.b = { i: 0, n: w.b.n, canvas: null, pad: null };
      return false;
    }
    const dim = { canvas: w.b.canvas, pad: w.b.pad };
    s.sceneWarm = null;
    if (w.scene) w.scene.dim = dim;
    else s.scene = { t: w.t, w: w.w, h: w.h, dpr: w.dpr, tokens: w.tokens, rest: w.rest, dim, spare: null };
    return true;
  }

  //: **A band that ran long is halved for the ones after it**: equal pixels are not equal work, and the middle of
  //: 2,000 notes took 95 to 215 ms a band at 4x CPU, its edges 60. Doubling both keeps the edge already painted to.
  function gcWarmFiner(s, b, ms) {
    if (ms <= GC_WARM_LONG_MS || !b.n || b.n >= gcBands(s) * 4) return;
    b.i *= 2;
    b.n *= 2;
  }
  const GC_WARM_LONG_MS = 50;

  function gcSceneWarm(s) {
    if (s.size !== "full" || s.nodes.length < GC_SLICE_NODES || s.layoutRunning || s.dragNode || s.sceneStale) return;
    //: The line-hit grid is built once the map rests, not by the first pointer move over it: that move
    //: was a 39 ms handler (26 ms of it the grid) in a 4x CPU hover on 2,000 notes (L-graph-37).
    if (s.edgeGridAsked !== s.edges) {
      s.edgeGridAsked = s.edges;
      setTimeout(() => !s.layoutRunning && !s.dragNode && GC.gcEdgeGrid(s), 250);
    }
    if ((s.scene && s.scene.dim) || (s.sceneWarm && gcWarmCurrent(s, s.sceneWarm))) return;
    const scene = s.scene || null;
    const w = (s.sceneWarm = {
      t: s.transform || d3.zoomIdentity, w: s.dims.w, h: s.dims.h, dpr: s.dpr, tokens: GC.s.gcTokens, scene, rest: null,
      mode: scene ? "dim" : "rest", b: { i: 0, canvas: scene && scene.spare ? scene.spare.canvas : null, pad: null },
    });
    const next = () => {
      const began = performance.now();
      if (!gcWarmCurrent(s, w) || gcWarmStep(s, w)) return;
      if (w.b.i) gcWarmFiner(s, w.b, performance.now() - began);
      setTimeout(next, s.lightHold ? 4 : 32);
    };
    setTimeout(next, s.lightHold ? 0 : 200);
  }

  //: The warm's rest layer is the scene from here on; its dimmed copy joins it when the bands reach it.
  function gcWarmScene(s, w) {
    w.scene = s.scene = { t: w.t, w: w.w, h: w.h, dpr: w.dpr, tokens: w.tokens, rest: w.rest, dim: null, spare: null };
  }

  //: `upTo` "rest": a frame that needs the map, not its dimmed copy, finishes the rest layer alone and
  //: leaves the dim layer to the warm's own bands (L-graph-89: after a resize, a hover's frame painted
  //: what was left of both layers, up to 16 bands, 150 to 250 ms at 4x CPU on 2,000 notes).
  function gcWarmFinish(s, upTo = "dim") {
    const w = s.sceneWarm;
    if (!w || !gcWarmCurrent(s, w)) return (s.sceneWarm = null), false;
    if (upTo === "rest" && w.mode === "rest") {
      while (!gcLayerBand(s, w.b, "rest"));
      w.rest = { canvas: w.b.canvas, pad: w.b.pad };
      gcWarmScene(s, w);
      w.mode = "dim";
      w.b = { i: 0, canvas: null, pad: null };
      return true;
    }
    while (!gcWarmStep(s, w));
    return true;
  }

  //: From this many notes a scaled layer is sampled by nearest neighbour while the camera moves.
  const GC_NEAREST_NODES = 1000;

  //: **A big map's hover is painted on its own small canvas** (L-graph-37): a box round the notes it
  //: lights, their names, rings and hot lines, laid over the map. While the camera rests the map under it
  //: is not touched, so a hover frame commits that box, not the whole canvas (the full-canvas commit and
  //: raster were 15 to 28 ms of each hover frame at 4x CPU on 2,000 notes).
  const GC_HOVER_LAYER_PX = 32;

  const GC_HOVER_LAYER_STEP = 256;

  function gcHoverLayerHide(s) {
    s.baseKey = s.dimKey = null;
    for (const el of [s.hoverLayer, s.dimLayer]) if (el && !el.hidden) el.hidden = true;
  }

  //: A canvas laid over the map's (the dimmed map, then the hover), with the pointer passing through.
  function gcOverCanvas(s, name, cls) {
    let el = s[name];
    if (!el) {
      el = s[name] = document.createElement("canvas");
      el.className = cls;
      el.setAttribute("aria-hidden", "true");
      //: Set here, not in the stylesheet: the graph's code loads with the tab, the boot CSS is capped.
      Object.assign(el.style, { position: "absolute", left: "0", top: "0", pointerEvents: "none" });
      //: The dimmed map sits right over the map's canvas, the hover over both.
      (name === "hoverLayer" && s.dimLayer ? s.dimLayer : s.canvas).after(el);
    }
    //: Where the map's canvas sits in its box, read once per size: a read each frame after the
    //: layers' own style writes would be a layout a frame.
    if (s.hoverLayerFor !== s.dims) s.hoverLayerAt = { x: s.canvas.offsetLeft, y: s.canvas.offsetTop };
    s.hoverLayerFor = s.dims;
    return el;
  }

  //: **The hover's dimming is a canvas of the dimmed map faded by its opacity** (L-graph-37): a fade
  //: frame was two full-canvas blends of the layers (10.8 ms of raster at 4x CPU on 2,000 notes, and
  //: the fade frames were the slow tail of a hover); now it changes one number and draws nothing.
  function gcDimLayer(s, scene, t, shown, key) {
    const was = s.dimLayer;
    if (!(shown > 0) || !scene.dim) {
      if (was) was.hidden = true;
      s.dimKey = null;
      return;
    }
    const el = gcOverCanvas(s, "dimLayer", "graph-dim-layer");
    if (!(s.dimKey && key.every((v, i) => v === s.dimKey[i]))) {
      if (el.width !== s.canvas.width) el.width = s.canvas.width;
      if (el.height !== s.canvas.height) el.height = s.canvas.height;
      el.style.width = `${s.dims.w}px`;
      el.style.height = `${s.dims.h}px`;
      el.style.transform = `translate(${s.hoverLayerAt.x}px, ${s.hoverLayerAt.y}px)`;
      gcComposeBase(s, scene, t, 1, el.getContext("2d"));
      s.dimKey = key;
    }
    el.style.opacity = String(shown);
    el.hidden = false;
  }

  //: The lit notes' screen box, each grown by its dot, its name (under, over or beside it) and a margin.
  function gcHoverBox(s, t) {
    const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
    const add = (node, named) => {
      if (!node || !Number.isFinite(node.x)) return;
      const r = GC.gcDotR(node, s) * t.k * GC_HOVER_GROW_MAX;
      const w = !named ? 0 : node._labelWidth && node._labelSize ? (node._labelWidth * 12) / node._labelSize : GC.gcLabelWidth(GC.gcLabelText(node, s), 12);
      const x = t.x + t.k * node.x;
      const y = t.y + t.k * node.y;
      const dx = r + w + GC_HOVER_LAYER_PX;
      const dy = r + (named ? 40 : 0) + GC_HOVER_LAYER_PX;
      box.x0 = Math.min(box.x0, x - dx);
      box.x1 = Math.max(box.x1, x + dx);
      box.y0 = Math.min(box.y0, y - dy);
      box.y1 = Math.max(box.y1, y + dy);
    };
    for (const id of s.overLit.keys()) add(s.byId.get(id), true);
    for (const item of s.edgeHot || []) add(item.edge.source, false), add(item.edge.target, false);
    if (s.hoverEdge) add(s.hoverEdge.source, false), add(s.hoverEdge.target, false);
    const x = Math.max(0, Math.floor(box.x0));
    const y = Math.max(0, Math.floor(box.y0));
    const w = Math.min(s.dims.w, Math.ceil(box.x1)) - x;
    const h = Math.min(s.dims.h, Math.ceil(box.y1)) - y;
    return w > 0 && h > 0 ? { x, y, w, h } : null;
  }

  //: Paints the hover (`paintMode` "over") into the small canvas over the map; false leaves it to the map.
  function gcHoverLayerPaint(s, t, scene, shown) {
    if (s.searchOver) return false;
    const box = gcHoverBox(s, t);
    if (!box) {
      if (s.hoverLayer) s.hoverLayer.hidden = true;
      return true;
    }
    const el = gcOverCanvas(s, "hoverLayer", "graph-hover-layer");
    //: A note's highlight fades in with the dimming; a line's has no dimming under it.
    el.style.opacity = String(s.hoveredId != null ? shown : 1);
    //: The same highlight on the same camera is not drawn again: only its opacity moves. A frame that
    //: asked for the next (a spark, a line's fade) is drawn.
    const key = [s.hoveredId, s.hoverEdge, s.hoverCat, scene, s.layerPaints, s.dims, s.dpr, t.k, t.x, t.y];
    if (!el.hidden && !s.overBusy && el._key && key.every((v, i) => v === el._key[i])) return true;
    el._key = key;
    //: Sized in steps and only grown while shown: a canvas resized each frame was reallocated and
    //: re-composited each frame (hover p95 50 to 67 ms against 33 at 4x CPU on 2,000 notes).
    const step = GC_HOVER_LAYER_STEP;
    const held = !el.hidden && el._dims === s.dims ? el._size : { w: 0, h: 0 };
    const size = {
      w: Math.min(s.dims.w, Math.max(held.w, Math.ceil(box.w / step) * step)),
      h: Math.min(s.dims.h, Math.max(held.h, Math.ceil(box.h / step) * step)),
    };
    const at = { x: Math.min(box.x, s.dims.w - size.w), y: Math.min(box.y, s.dims.h - size.h) };
    const pw = Math.round(size.w * s.dpr);
    const ph = Math.round(size.h * s.dpr);
    if (el.width !== pw) el.width = pw;
    if (el.height !== ph) el.height = ph;
    if (held.w !== size.w || held.h !== size.h) {
      el.style.width = `${size.w}px`;
      el.style.height = `${size.h}px`;
    }
    el._size = size;
    el._dims = s.dims;
    el.style.transform = `translate(${s.hoverLayerAt.x + at.x}px, ${s.hoverLayerAt.y + at.y}px)`;
    el.hidden = false;
    const ctx = el.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, pw, ph);
    const main = s.ctx;
    s.ctx = ctx;
    s.overOrigin = at;
    try {
      GC.gcDraw(s);
    } finally {
      s.ctx = main;
      s.overOrigin = null;
    }
    return true;
  }

  //: The map's two layers, rest and dimmed, blended by how far the hover has dimmed it.
  function gcComposeBase(s, scene, t, shown, ctx = s.ctx) {
    const r = t.k / scene.t.k;
    const W = s.canvas.width;
    const H = s.canvas.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    //: Only the part of a layer the frame shows is read, and the first layer
    //: replaces the frame ("copy") rather than a clear and a blend over it.
    let first = true;
    for (const [layer, alpha] of [[scene.rest, 1 - shown], [scene.dim, shown]]) {
      if (!layer || alpha <= 0) continue;
      const sx = (r * (scene.t.x + layer.pad.x) - t.x) * (s.dpr / r);
      const sy = (r * (scene.t.y + layer.pad.y) - t.y) * (s.dpr / r);
      ctx.globalAlpha = alpha;
      ctx.globalCompositeOperation = first && alpha >= 1 ? "copy" : "source-over";
      if (first && alpha < 1) ctx.clearRect(0, 0, W, H);
      //: At the layer's own scale the frame is a shifted copy, not a resample: `drawImage` with a source
      //: rectangle took 11.5 ms (copy) and 21.4 ms (alpha) of raster at 4x CPU on 2,000 notes, the same
      //: pixels placed by an offset 4.5 and 10.8 (L-graph-37), and a hover or a pan is always at scale 1.
      if (r === 1) ctx.drawImage(layer.canvas, -sx, -sy);
      else {
        //: A big map's scaled layer is sampled by nearest neighbour: 11.3 ms of raster against 23.5 for
        //: the bilinear copy at 4x CPU on 2,000 notes. It is on screen only until the camera is still
        //: and the layer is rebuilt sharp in bands (L-graph-37).
        ctx.imageSmoothingEnabled = !(s.size === "full" && s.nodes.length >= GC_NEAREST_NODES);
        ctx.drawImage(layer.canvas, sx, sy, W / r, H / r, 0, 0, W, H);
      }
      first = false;
    }
    ctx.imageSmoothingEnabled = true;
    if (first) ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  }

  //: **A drag paints the map once without what moves** (L-graph-66: each drag frame painted the whole
  //: map, 117 ms a frame at 4x CPU on 2,000 notes and 183 on 40, most of it raster). Every note but the
  //: one in hand, its carried group and their neighbours is frozen for the drag (`gcDragBegin`), so
  //: the rest is painted once into a layer ("still": no names, which move with the dots) and each
  //: frame copies it and paints the notes that move, their lines and the names. A camera move, a resize,
  //: a theme or a new map paints it again.
  function gcDragStill(s) {
    const t = s.transform || d3.zoomIdentity;
    const key = [s.dragNode, s.nodes, s.edges, t.k, t.x, t.y, s.dims.w, s.dims.h, s.dpr, GC.s.gcTokens];
    const old = s.dragStill;
    if (old && key.every((v, i) => v === old.key[i])) return old;
    const moving = new Set();
    for (const node of [s.dragNode, ...(s.dragGroup || []).map((mate) => mate.node)]) {
      moving.add(node.id);
      for (const id of s.adj.get(node.id) || []) moving.add(id);
    }
    s.dragMoving = moving;
    const layer = gcPaintLayer(s, "still", old && old.layer);
    return (s.dragStill = { key, t, moving, layer });
  }

  //: The still layer onto the map's canvas, and the frame's own transform back for what is painted over it.
  function gcDragBlit(s, drag) {
    gcComposeBase(s, { t: drag.t, rest: drag.layer }, s.transform || d3.zoomIdentity, 0);
    s.ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
  }

  //: The hover grows a dot by at most this much (`gcHoverGrow`), and its ring a little past it.
  const GC_HOVER_GROW_MAX = 2;

  function gcDrawComposed(s) {
    if (s.sceneStale || s.ctx.canvas !== s.canvas || !s.dims.w || !s.nodes.length) return false;
    const t = s.transform || d3.zoomIdentity;
    let scene = s.scene;
    const settle = (ms) => {
      clearTimeout(s.sceneSettle);
      s.sceneSettle = setTimeout(() => gcRequestDraw(s, true), ms);
    };
    if (scene && (scene.w !== s.dims.w || scene.h !== s.dims.h || scene.dpr !== s.dpr || scene.tokens !== GC.s.gcTokens)) scene = null;
    if (scene && (t.k !== scene.t.k || t.x !== scene.t.x || t.y !== scene.t.y)) {
      const r = t.k / scene.t.k;
      const pad = scene.rest.pad;
      const left = t.x - r * (scene.t.x + pad.x);
      const top = t.y - r * (scene.t.y + pad.y);
      const covers = left <= 0 && top <= 0 && left + r * (s.dims.w + 2 * pad.x) >= s.dims.w && top + r * (s.dims.h + 2 * pad.y) >= s.dims.h;
      const still = performance.now() - (s.cameraAt || 0) >= GC_SCENE_SETTLE_MS;
      //: A big map is never repainted whole inside a camera move (L-graph-37): out of range it shows
      //: the last scene scaled (soft, or with bare margins) and rebuilds it in bands once still.
      //: Repainting at each 2x of a wheel zoom was a 400 to 500 ms frame at 4x CPU on 2,000 notes.
      const big = s.size === "full" && s.nodes.length >= GC_SLICE_NODES && !s.layoutRunning && !s.dragNode;
      const near = covers && r <= 2 && r >= 0.5;
      if (still && big) {
        const building = scene;
        scene = gcRestBuild(s, scene);
        //: The screen already shows this camera and nothing is dimmed or lit: a
        //: band is all this frame owes, and composing again would cost a layer's `drawImage` a band.
        if (scene === building && gcShownAsIs(s, t)) {
          settle(0);
          return true;
        }
      } else if (still || (!near && !big)) {
        s.restBuild = null;
        scene = null;
      } else {
        s.restBuild = null;
        settle(GC_SCENE_SETTLE_MS);
      }
    }
    if (!scene && gcWarmLeftToBands(s)) return false;
    if (!scene && gcWarmFinish(s, "rest")) scene = s.scene;
    if (!scene) {
      const old = s.scene;
      scene = s.scene = { t, w: s.dims.w, h: s.dims.h, dpr: s.dpr, tokens: GC.s.gcTokens, dim: null, spare: old && (old.dim || old.spare) };
      scene.rest = gcPaintLayer(s, "rest", old && old.rest);
    }
    //: The hover: how dimmed the map is, and how lit each note it lights.
    const step = gcFadeStep(s, gcStill());
    const hovering = s.hoveredId != null && s.adj.has(s.hoveredId);
    //: A search dims the map as a hover does and lights its matches on top;
    //: with the pointer on a note too, the hover's neighbourhood is what is lit
    //: (and only the matches among it, `gcDraw` asks the search of each).
    const searching = gcSearchOver(s);
    s.searchOver = searching && !hovering;
    s.dimA = gcFadeToward(s.dimA, hovering || searching ? 1 : 0, step);
    let moving = (s.dimA > 0 && s.dimA < 1) || Boolean(s.restBuild);
    //: The map under a big map's hover layer is drawn only when what it shows has changed.
    const layered = s.size === "full" && s.nodes.length >= GC_SLICE_NODES && !s.searchOver;
    //: **A big map's highlight is drawn once** (L-graph-37): its notes land lit and grown, and the
    //: layer fades in by its opacity with the dimming. Each ease frame repainted the layer, and its
    //: commit was 12 to 33 ms a frame at 4x CPU on 2,000 notes (8 with the layer hidden).
    if (layered) s.hoverEase = 1;
    if (hovering && !s.overCentres.has(s.hoveredId)) s.overCentres.set(s.hoveredId, 0);
    s.overLit = new Map();
    for (const [id, a] of s.overCentres) {
      const next = gcFadeToward(a, id === s.hoveredId ? 1 : 0, layered ? 1 : step);
      if (next <= 0 || !s.adj.has(id)) {
        s.overCentres.delete(id);
        continue;
      }
      s.overCentres.set(id, next);
      if (next < 1) moving = true;
      for (const lit of [id, ...s.adj.get(id)]) s.overLit.set(lit, Math.max(s.overLit.get(lit) || 0, next));
    }
    //: `warmDim`: the search box was just focused, so the dimmed layer is painted
    //: now, while nobody is typing, and the first key draws only its matches.
    if ((s.dimA > 0 || s.warmDim) && !scene.dim) scene.dim = (gcWarmFinish(s) && scene.dim) || gcPaintLayer(s, "dim", scene.spare);
    s.warmDim = false;
    const shown = gcSmooth(s.dimA);
    const W = s.canvas.width;
    const H = s.canvas.height;
    const key = [scene, scene.rest, s.layerPaints, t.k, t.x, t.y, W, H];
    const kept = layered && s.baseKeep && key.every((v, i) => v === s.baseKeep[i]);
    s.baseKey = layered ? key : null;
    if (!layered) gcHoverLayerHide(s);
    //: A big map's canvas holds the map at rest; its dimming is the layer over it (`gcDimLayer`).
    if (!kept) gcComposeBase(s, scene, t, layered ? 0 : shown);
    if (layered) gcDimLayer(s, scene, t, shown, [scene, scene.dim, s.layerPaints, t.k, t.x, t.y, W, H]);
    //: The hover's labels fade on their own, apart from the scene's.
    const labels = [s.labelLit, s.labelGhosts];
    s.labelLit = s.overLabelLit;
    s.labelGhosts = s.overLabelGhosts;
    s.paintMode = "over";
    s.paintFade = layered ? 1 : step;
    try {
      if (!layered || !gcHoverLayerPaint(s, t, scene, shown)) GC.gcDraw(s);
    } finally {
      s.overLabelLit = s.labelLit;
      s.overLabelGhosts = s.labelGhosts;
      [s.labelLit, s.labelGhosts] = labels;
      s.paintMode = null;
    }
    GC.gcDrawLassoOver(s, t);
    s.composed = true;
    s.shownCamera = { k: t.k, x: t.x, y: t.y };
    //: A composed frame that is still moving asks for itself like any other:
    //: it counts toward the same bound (INBOX 1643).
    if (moving && (s.selfFrames = (s.selfFrames || 0) + 1) <= gcRequestDraw.selfCap) {
      s.drawAsking = true;
      try {
        gcRequestDraw(s, true);
      } finally {
        s.drawAsking = false;
      }
    } else if (!moving) {
      //: Not while the hover's own frame asked for its next (L-graph-54): the drift's spark counted
      //: itself in `gcFrameEnd`, and this zero wiped that count every frame, so the cap never came and a
      //: note under a resting pointer drew 39 to 59 frames a second for as long as it rested there.
      if (!s.drawQueued) s.selfFrames = 0;
      gcSceneWarm(s);
    }
    return true;
  }

  //: **A map this big is drawn plain while its layout is moving** (audit 1029
  //: G3 / 1028 S2: 2,000 notes held the main thread for 100 to 230 ms a tick,
  //: 62 long tasks over 100 ms in a cold open). Nobody reads names or curves on
  //: notes still in flight, so a tick on such a map paints straight lines in one
  //: stroke and one dot path per colour, and the full frame (curves, sprites,
  //: names) is painted when it comes to rest, or when something needs it: the
  //: first fit's reveal, a search, a trace, a hover, a drag, a tree layout.
  const GC_LIGHT_ITEMS = 2500;

  const GC_LIGHT_LINE_PX = 120000;

  let gcLightLens = new Float32Array(0);

  //: Painting into a file (`gcExportPng`): whole, with its names, whatever the screen is waiting for.
  const gcElsewhere = (s) => Boolean(s.ctx && s.canvas) && s.ctx.canvas !== s.canvas;

  function gcLightFrame(s, held = false) {
    if (!(held || s.layoutRunning) || s.size !== "full" || s.tree || s.dragNode || s.hoveredId != null || s.paintMode || gcElsewhere(s)) return false;
    //: The fit's balance needs the names a whole frame places, and the map is
    //: hidden until it has it (`gcRevealAfterBalance`). Once shown, a later
    //: balance (a second pass, a refit as the cloud grows) waits for the frame
    //: at rest, which keeps `fitCheck` and does it: W26, four whole frames of
    //: 22 to 67 ms each in the middle of a 2,000-note settle.
    if ((s.fitCheck > 0 && !s.shown) || s.revealAfterFit || s.nodes.length + s.edges.length < GC_LIGHT_ITEMS || !gcTickSnaps(s)) return false;
    const box = gcEl("graph-search");
    return !(graphTrace || graphHighlightIds || (box && box.value.trim()));
  }

  //: **The plain picture stays up until the finished one is ready** (L-graph-2601). When 2,000 notes came to
  //: rest, four whole frames followed each other: one without names, one moved by the fit the names asked for,
  //: one at the dots' new size, one with the names in place, 200 to 350 ms each at 4x CPU, most of it raster,
  //: and then the same map again in bands for the scene. Now the names are seated and the fit made behind the
  //: plain picture (`seatOnly`, a frame that paints nothing), the scene is painted once in its bands, and
  //: one `drawImage` shows it. `lightHold` counts the seatings waited for, so a map that keeps
  //: changing gets its whole frame. Whatever `gcLightFrame` refuses (a hover, a search, a drag) ends the wait.
  const GC_LIGHT_SEATINGS = 4;

  function gcLightHold(s) {
    if (!s.lightHold || s.paintMode || s.seatOnly || gcElsewhere(s)) return false;
    if (!gcLightFrame(s, true)) return gcLightRelease(s);
    if (!s.sceneStale) return (s.sceneWarm?.mode === "rest" && gcWarmCurrent(s, s.sceneWarm)) || gcLightRelease(s);
    if (!s.seatJob && --s.lightHold <= 0) return gcLightRelease(s);
    const t = s.transform || d3.zoomIdentity;
    const at = [t.k, t.x, t.y, s.dims.w, s.dims.h, s.dpr, s.nodes, s.edges, s.timeCutoff, GC.s.gcTokens];
    const left = s.lightHold;
    if (!s.lightAt || at.some((v, i) => v !== s.lightAt[i])) gcDrawLight(s);
    [s.lightHold, s.lightAt] = [left, at];
    s.lightDrawn = true;
    gcSeatOnly(s, () => GC.gcDraw(s));
    if (s.seatJob) return true;
    //: The names are in place for this camera: the scene, in bands, and `gcLightLift` when it is whole.
    s.sceneStale = false;
    s.scene = s.sceneWarm = null;
    s.sparksDrawn = s.edges.length; //: No frame has counted them: the first band dresses its links as the rest will.
    gcSceneWarm(s);
    return Boolean(s.sceneWarm) || gcLightRelease(s);
  }

  function gcLightRelease(s) {
    if (!s.sceneWarm) s.sceneStale = true;
    s.lightHold = 0;
    return false;
  }

  function gcLightLift(s, w) {
    s.lightHold = 0;
    gcWarmScene(s, w);
    gcRequestDraw(s, true);
  }

  //: A frame's reading without its painting: where the names sit, and the fit that waits for them.
  function gcSeatOnly(s, draw) {
    s.seatOnly = true;
    try {
      return draw();
    } finally {
      s.seatOnly = false;
    }
  }

  function gcDrawLight(s) {
    [s.lightHold, s.lightAt] = [GC_LIGHT_SEATINGS, null];
    gcGlideStep(s);
    s.lightDrawn = true;
    s.scene = null;
    s.sceneStale = true;
    s.composed = false;
    s.bornPending = false;
    const ctx = s.ctx;
    const t = s.transform || d3.zoomIdentity;
    const k = t.k;
    ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
    ctx.clearRect(0, 0, s.dims.w, s.dims.h);
    ctx.save();
    ctx.translate(t.x, t.y);
    ctx.scale(k, k);
    const m = 40 / k;
    const left = -t.x / k - m;
    const top = -t.y / k - m;
    const right = (s.dims.w - t.x) / k + m;
    const bottom = (s.dims.h - t.y) / k + m;
    //: Raster time is the length of line stroked, not the number of lines (3,796
    //: links, 1x: 23 ms, and 284 ms at 2x with the whole map in view; only the
    //: links under 300 units: 28 ms). So the frame strokes the shortest links
    //: up to `GC_LIGHT_LINE_PX` device pixels of line and leaves the long ones
    //: for the frame at rest.
    const reach = [];
    const lens = (gcLightLens.length < s.edges.length ? (gcLightLens = new Float32Array(s.edges.length)) : gcLightLens);
    const scale = k * s.dpr;
    let total = 0;
    for (const e of s.edges) {
      const a = e.source;
      const b = e.target;
      if (!a || !b || !(a.x === a.x) || !(b.x === b.x)) continue;
      if ((a.x < left && b.x < left) || (a.x > right && b.x > right) || (a.y < top && b.y < top) || (a.y > bottom && b.y > bottom)) continue;
      lens[reach.length] = Math.hypot(a.x - b.x, a.y - b.y) * scale;
      total += lens[reach.length];
      reach.push(e);
    }
    let cutoff = Infinity;
    if (total > GC_LIGHT_LINE_PX) {
      const sorted = lens.slice(0, reach.length).sort();
      let sum = 0;
      for (let i = 0; i < sorted.length && cutoff === Infinity; i++) {
        sum += sorted[i];
        if (sum > GC_LIGHT_LINE_PX) cutoff = sorted[i];
      }
    }
    const lines = new Path2D();
    for (let i = 0; i < reach.length; i++) {
      if (lens[i] >= cutoff) continue;
      lines.moveTo(reach[i].source.x, reach[i].source.y);
      lines.lineTo(reach[i].target.x, reach[i].target.y);
    }
    ctx.strokeStyle = GC.s.gcTokens.muted;
    ctx.globalAlpha = 0.3;
    ctx.lineWidth = 1 / k;
    ctx.stroke(lines);
    const dots = new Map();
    for (const n of s.nodes) {
      if (!(n.x === n.x) || n.x < left || n.x > right || n.y < top || n.y > bottom) continue;
      let path = dots.get(n.colour);
      if (!path) dots.set(n.colour, (path = new Path2D()));
      //: A dot under 3 device pixels across is a square: the same to the eye,
      //: a third of the raster time of an arc.
      if (n.r * scale < 1.5) path.rect(n.x - n.r, n.y - n.r, 2 * n.r, 2 * n.r);
      else {
        path.moveTo(n.x + n.r, n.y);
        path.arc(n.x, n.y, n.r, 0, 6.2832);
      }
    }
    ctx.globalAlpha = 0.9;
    for (const [colour, path] of dots) {
      ctx.fillStyle = colour;
      ctx.fill(path);
    }
    ctx.restore();
    ctx.globalAlpha = 1;
  }

  Object.assign(GC, { gcDragBlit, gcDragStill, gcDrawComposed, gcHoverLayerHide, gcSceneWarm, gcDrawLight, gcEl, gcExportPng, gcHighlight, gcLightFrame, gcVisibleAtTime });
  Object.assign(GC, { gcLightHold });
  Object.assign(window, { gcExportPng, gcVisibleAtTime });
})();
