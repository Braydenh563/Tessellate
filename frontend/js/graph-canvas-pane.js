// Tessellate: the graph canvas, time play, the debug surface and the local pane (graph-canvas.js and its siblings).
//
// Play on the time slider, the read-only debug surface, the map beside an open note, and
// the last wiring: it loads last, so the exports at its foot name every file's work.

(() => {
  const GC = window.GraphCanvasKit;
  const { GC_PEEK_KINDS, GC_MAX_RADIUS, gcSelectionChanged, gcWorldPoint, gcSaveTopicName, gcAutoFitTurnedOn, gcBowPoint, gcCat, gcCurvedLinks, gcEdgeAtWorld, gcEnsureCanvas, gcExportPng, gcFitInsets, gcMaxDegree, gcNodeAtWorld, gcOpenTopic, gcPost, gcRadius, gcReadTokens, gcRenameTopicInline, gcRequestDraw, gcReshuffle, gcResize, gcStartWorker, gcStill, gcStop, gcSurface, gcTab, gcThemeChanged, gcTogglePin, gcTopicMembers, gcTopicSummaries, gcTreeFrameNodes, gcVisibleAtTime, gcWorkerParams, gcWorldFor, renderGraphCanvas } = GC;

  // --- Phase 4: Play on the time slider --------------------------------------------------
  //: Sweeps the cutoff from the first note to the last over about eight
  //: seconds, so the notebook grows on screen in the order it was written.
  //: A touch on the slider, or a second press, stops it where it is.
  let gcTimePlayFrame = null;

  function graphWireTimePlay(slider, set) {
    const button = document.getElementById("graph-time-play");
    if (!button || button._wired) return;
    button._wired = true;
    const setPlaying = (on) => {
      button.setAttribute("aria-pressed", String(on));
      button.title = on ? "Pause" : "Play through time";
      setLabel(button, on ? "ph:pause" : "ph:play");
      button.setAttribute("aria-label", button.title);
      //: A date announced every frame of a play is noise: said again at the stop.
      document.getElementById("graph-time-label")?.setAttribute("aria-live", on ? "off" : "polite");
    };
    const stop = () => {
      if (gcTimePlayFrame) cancelAnimationFrame(gcTimePlayFrame);
      gcTimePlayFrame = null;
      setPlaying(false);
    };
    button.addEventListener("click", () => {
      if (gcTimePlayFrame) {
        stop();
        return;
      }
      const min = Number(slider.min);
      const max = Number(slider.max);
      if (!(max > min)) return;
      const duration = 8000;
      const startValue = Number(slider.value) >= max ? min : Number(slider.value);
      const startAt = performance.now() - ((startValue - min) / (max - min)) * duration;
      setPlaying(true);
      const tick = (now) => {
        const value = Math.min(max, min + ((now - startAt) / duration) * (max - min));
        slider.value = value;
        set(value);
        if (value >= max) {
          stop();
          return;
        }
        gcTimePlayFrame = requestAnimationFrame(tick);
      };
      gcTimePlayFrame = requestAnimationFrame(tick);
    });
    slider.addEventListener("pointerdown", stop);
    setPlaying(false);
  }

  // --- the read-only debug surface -------------------------------------------------
  //
  //: `window.__graphDebug` exists so the gate script (scratchpad/ui-sweeps/
  //: graph.js) can assert that a control changed *what is drawn* rather than
  //: only that the control moved. It is deliberately a getter returning a frozen
  //: snapshot: nothing outside this file can write to it, so it cannot become a
  //: back door into the renderer's state, and reading it can never change what
  //: the next frame draws.
  Object.defineProperty(window, "__graphDebug", {
    configurable: false,
    get() {
      const t = gcTab.transform || { x: 0, y: 0, k: 1 };
      return Object.freeze({
        renderer: gcTab.canvas && !gcTab.canvas.classList.contains("hidden") ? "canvas" : "svg",
        nodes: gcTab.nodes.length,
        edges: gcTab.edges.length,
        layout: gcTab.layoutKind,
        colourMode: graphColourMode(),
        transform: Object.freeze({ x: t.x, y: t.y, k: t.k }),
        hovered: graphHoveredId,
        focusModeId: graphFocusModeId,
        hiddenCategories: Object.freeze([...graphHiddenCategories]),
        timeCutoff: gcTab.timeCutoff,
        trace: graphTrace ? Object.freeze([...graphTrace.ids]) : null,
        traceEnds: Object.freeze([traceFromNode?.id ?? null, traceToNode?.id ?? null]),
        highlight: graphHighlightIds ? graphHighlightIds.size : 0,
        alpha: gcTab.alpha,
        ticks: gcTab.ticks,
        tickMs: gcTab.tickMs,
        lodNodes: gcTab.lodNodes || 0,
        labelsWanted: gcTab.labelsWanted,
        labelsDrawn: gcTab.labelsDrawn,
        labelsPriority: gcTab.labelsPriority,
        // Capped: this is a debug read on every frame's worth of geometry, and
        // a 2,000-label frame would put a megabyte through the getter.
        labelBoxes: gcTab.labelBoxes.slice(0, 300).map((b) => Object.freeze({ ...b })),
        hoverLabelsWanted: gcTab.hoverBook?.labelsWanted || 0,
        hoverLabelBoxes: (gcTab.hoverBook?.labelBoxes || []).slice(0, 300).map((b) => Object.freeze({ ...b })),
        firstFrameMs: gcTab.timing.firstFrame,
        lastFrameMs: gcTab.timing.lastFrame,
        frames: gcTab.timing.frames,
        radii: Object.freeze(gcTab.nodes.slice(0, 40).map((n) => n.r)),
        colours: Object.freeze(gcTab.nodes.slice(0, 40).map((n) => n.colour)),
        positions: Object.freeze(
          gcTab.nodes.slice(0, 40).map((n) => Object.freeze([Math.round(n.x), Math.round(n.y)]))
        ),
        // Enough geometry for a sweep to check the *shape* of a computed
        // layout rather than only that one was chosen: which node is where,
        // how deep the hierarchy put it, and where each edge's two ends are.
        // `positions` above cannot answer "does depth increase away from the
        // root" or "do two edges cross", which are the two questions the tree
        // report turns on. Capped like the labels, and for the same reason.
        nodeGeometry: Object.freeze(
          gcTab.nodes.slice(0, 300).map((n) =>
            Object.freeze({
              id: n.id,
              x: Math.round(n.x * 10) / 10,
              y: Math.round(n.y * 10) / 10,
              r: n.r,
              depth: n.depth == null ? null : n.depth,
              group: Boolean(n.isGroup),
            })
          )
        ),
        edgeGeometry: Object.freeze(
          gcTab.edges.slice(0, 300).map((e) =>
            Object.freeze([
              Math.round(e.source.x * 10) / 10,
              Math.round(e.source.y * 10) / 10,
              Math.round(e.target.x * 10) / 10,
              Math.round(e.target.y * 10) / 10,
            ])
          )
        ),
      });
    },
  });

  // --- GRAPH_PLAN Phase 4: the local map beside an open note or document ------------
  //
  //: The last open item of Phase 4, and the reason the surface object above
  //: exists. The pane is a second `gcSurface` at `size: "pane"`: its own canvas,
  //: camera, worker and hover state, so the Graph tab's node array, zoom and
  //: minimap are untouched by anything that happens in it. It draws
  //: `/graph/local` at depth 1 for whatever is open, wires none of the chrome
  //: (no legend, no minimap, no time slider, no lasso, no node menu), and a
  //: click on one of its notes opens that note rather than a popup anchored to a
  //: canvas the reader is not looking at.

  GC.s.graphPaneSurface = null;

  //: What the pane is drawn for. "Follow what is open" is called from three
  //: places and most calls change nothing, so this is what makes the common case
  //: a comparison rather than a fetch and a relayout.
  GC.s.graphPaneShownId = null;

  //: Draw the pane again for what it shows now (graph.js, after a depth or direction box changes).
  function graphPaneRerender() {
    if (GC.s.graphPaneShownId != null) renderGraphPane(GC.s.graphPaneShownId);
  }

  function graphPaneEnsure() {
    if (GC.s.graphPaneSurface) return GC.s.graphPaneSurface;
    GC.s.graphPaneSurface = gcSurface({
      size: "pane",
      boxId: "graph-pane-box",
      canvasId: "graph-pane-canvas",
      //: The pane's notes open where the reader already is. `flashEntry` is the
      //: app's own "go to this note", the same one the graph's node popup, the
      //: search results and a wiki link use.
      onNodeClick: (node) => {
        if (node.isGroup || typeof flashEntry !== "function") return;
        flashEntry(node.id);
      },
    });
    return GC.s.graphPaneSurface;
  }

  //: The pane's colours are the tab's colours when the tab has drawn, and its own
  //: category scale when it has not. A local map whose "Work" notes are a
  //: different colour from the same notes on the Graph tab is worse than no
  //: colour at all, and the tab's `colourOf` already carries the rule, the groups
  //: and the cluster structure the reader chose.
  function graphPaneColour(data) {
    if (gcTab.nodes.length) return gcTab.colourOf;
    const scale = categoryDotColour;
    return (node) => scale(node.category);
  }

  async function renderGraphPane(entryId) {
    const pane = document.getElementById("graph-pane");
    if (!pane || pane.hidden) return;
    const s = graphPaneEnsure();
    if (!gcEnsureCanvas(s)) return;
    const count = document.getElementById("graph-pane-count");
    const empty = document.getElementById("graph-pane-empty");
    const sequence = ++s.renderSeq;
    if (entryId == null) {
      GC.s.graphPaneShownId = null;
      s.epoch += 1;
      gcStop(s);
      s.nodes = [];
      s.edges = [];
      s.adj = new Map();
      s.byId = new Map();
      s.quadtreeDirty = true;
      if (count) count.textContent = "No note open";
      if (empty) empty.hidden = false;
      gcRequestDraw(s);
      return;
    }
    const data = await apiJson(`/graph/local/${entryId}?${graphLocalQuery("pane", 1)}`).catch(() => null);
    if (!data || sequence !== s.renderSeq) return;
    GC.s.graphPaneShownId = entryId;
    gcReadTokens(s);

    const nodes = data.nodes.map((n) => ({ ...n }));
    const edges = data.edges.map((e) => ({ ...e }));
    s.byId = new Map(nodes.map((n) => [n.id, n]));
    s.adj = new Map(nodes.map((n) => [n.id, new Set()]));
    for (const edge of edges) {
      const from = edge.source && edge.source.id != null ? edge.source.id : edge.source;
      const to = edge.target && edge.target.id != null ? edge.target.id : edge.target;
      if (s.adj.has(from)) s.adj.get(from).add(to);
      if (s.adj.has(to)) s.adj.get(to).add(from);
      edge.source = s.byId.get(from) || edge.source;
      edge.target = s.byId.get(to) || edge.target;
      edge._path2d = null;
    }
    const colourOf = graphPaneColour(data);
    s.colourOf = colourOf;
    const maxDegree = gcMaxDegree(s, nodes);
    for (const node of nodes) {
      node.r = gcRadius(node, (s.adj.get(node.id) || { size: 0 }).size, maxDegree);
      node.colour = colourOf(node);
    }
    gcResize(s);
    //: The same spiral the tab lays down before the worker has said anything, and
    //: for the same reason: without it the first frame after the payload lands is
    //: a blank canvas.
    const centreX = s.dims.w / 2;
    const centreY = s.dims.h / 2;
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    nodes.forEach((node, index) => {
      const radius = 10 * Math.sqrt(0.5 + index);
      node.x = centreX + radius * Math.cos(index * goldenAngle);
      node.y = centreY + radius * Math.sin(index * goldenAngle);
    });
    s.epoch += 1;
    s.nodes = nodes;
    s.edges = edges;
    s.layoutKind = "force";
    s.tree = null;
    s.quadtreeDirty = true;
    //: A pane is opened fresh at every note, so the camera frames the new
    //: neighbourhood every time rather than keeping the last one's.
    s.autoFitDone = false;
    s.fittedOnce = false;
    s.userZoomed = false;
    if (count) {
      count.textContent = nounCount(nodes.length, "note");
    }
    if (empty) empty.hidden = nodes.length > 1;
    gcStartWorker(nodes, edges, gcWorldFor(nodes.length, s.dims.w, s.dims.h), s);
    gcRequestDraw(s);
  }

  //: **Where the pane hangs, and what it is about.** Both answers change with the
  //: tab, and the app has no event that says so (one `CustomEvent` exists in the
  //: whole frontend, for an inline image), so this is called from the three
  //: places that already know: `switchTab`, `flashEntry` and `openDocument`, each
  //: wrapped once at boot by `graphPaneWire`. A poll would have to run for the
  //: life of the page to catch three moments that announce themselves.
  function graphPaneFollow() {
    const pane = document.getElementById("graph-pane");
    if (!pane) return;
    const tab = prefs.get("activeTab", null) || "notes";
    const hostId = tab === "notes" ? "sidebar" : tab === "documents" ? "doc-sidebar" : null;
    if (!hostId) {
      pane.hidden = true;
      //: A hidden pane's worker has nothing to solve for. The nodes keep their
      //: positions, so coming back is a redraw rather than a fresh explosion.
      if (GC.s.graphPaneSurface) gcStop(GC.s.graphPaneSurface);
      return;
    }
    const host = document.getElementById(hostId);
    if (!host) return;
    if (pane.parentElement !== host) host.appendChild(pane);
    const wanted =
      tab === "notes"
        ? typeof lastOpenedEntryId === "number"
          ? lastOpenedEntryId
          : null
        : graphPaneDocumentNote();
    //: **The pane arrives with the thing it is about, and leaves with it.** A
    //: panel headed "Local map" reading "No note open" is 263px of chrome with
    //: nothing in it, and the sidebar it hangs in has about 130px of room at
    //: 1440 once the categories and Most used have had theirs: measured with
    //: `errors.js`, an always-present pane put the column at 968 inside 761, so
    //: a reader who had opened nothing paid the whole cost of a map of nothing.
    //: The column scrolls either way (`overflow-y: auto`), so this is about
    //: what is worth scrolling past rather than about a clip.
    pane.hidden = wanted == null;
    if (pane.hidden) {
      if (GC.s.graphPaneSurface) gcStop(GC.s.graphPaneSurface);
      GC.s.graphPaneShownId = null;
      return;
    }
    if (wanted === GC.s.graphPaneShownId && GC.s.graphPaneSurface && GC.s.graphPaneSurface.nodes.length) {
      gcRequestDraw(GC.s.graphPaneSurface);
      return;
    }
    renderGraphPane(wanted);
  }

  //: A document is not a node on `/graph/local`, which walks notes. The pane
  //: beside one is the local map of the notes that document draws on, which is
  //: the same relationship the Documents sidebar already lists; the first of them
  //: is the one it centres on.
  function graphPaneDocumentNote() {
    if (typeof currentDoc !== "object" || !currentDoc) return null;
    const notes = currentDoc.notes || currentDoc.entries || [];
    const first = notes[0];
    if (first == null) return null;
    if (typeof first !== "object") return first;
    return first.id != null ? first.id : first.entry_id != null ? first.entry_id : null;
  }

  function graphPaneWire() {
    const pane = document.getElementById("graph-pane");
    if (!pane || pane.dataset.wired === "yes") return;
    pane.dataset.wired = "yes";

    const toggle = document.getElementById("graph-pane-toggle");
    if (toggle) {
      toggle.addEventListener("click", () => {
        const collapsed = pane.dataset.collapsed === "true";
        pane.dataset.collapsed = collapsed ? "false" : "true";
        toggle.setAttribute("aria-expanded", collapsed ? "true" : "false");
        toggle.title = collapsed ? "Hide the local map" : "Show the local map";
        toggle.setAttribute("aria-label", toggle.title);
        const icon = toggle.querySelector("i");
        if (icon) icon.className = collapsed ? "ph ph-caret-down" : "ph ph-caret-right";
        //: The box had no size while it was collapsed, so the canvas has to be
        //: measured again on the way back or it paints into the dimensions it
        //: last had.
        if (collapsed && GC.s.graphPaneSurface) {
          gcResize(GC.s.graphPaneSurface);
          gcRequestDraw(GC.s.graphPaneSurface);
        }
      });
    }

    const focus = document.getElementById("graph-pane-focus");
    if (focus) {
      focus.addEventListener("click", () => {
        if (GC.s.graphPaneShownId == null) return;
        graphFocusModeId = GC.s.graphPaneShownId;
        switchTab("graph");
        renderGraph();
      });
    }

    //: Wrapped rather than called from inside each: `app.js` and `documents.js`
    //: are not the graph's files, and three edits across two of them to announce
    //: something the graph is the only consumer of is a worse trade than one
    //: wrapper each here, next to the thing that needs them.
    for (const name of ["switchTab", "flashEntry", "openDocument"]) {
      const original = window[name];
      if (typeof original !== "function" || original.__graphPaneWrapped) continue;
      const wrapped = function (...args) {
        const result = original.apply(this, args);
        if (result && typeof result.then === "function") {
          return result.then((value) => {
            graphPaneFollow();
            return value;
          });
        }
        graphPaneFollow();
        return result;
      };
      //: The original's own fields ride along: `switchTab.sectionOnScreen` read through the wrapper was undefined, so every tab press threw once the map had opened.
      Object.assign(wrapped, original, { __graphPaneWrapped: true });
      window[name] = wrapped;
    }
    graphPaneFollow();
  }

  onDomReady(graphPaneWire);

  //: The map arrives over two `--ui-slow` (Brief 100): over `--ui-fast` it was
  //: one frame on a busy machine, which read as the graph simply appearing.
  //: The token is 0 with interface animations off, so that case cuts.
  //: **A soft placeholder while the first map is on its way** (Brief 100, the
  //: owner: "it kinda just appears after the page loads"). Measured on a first
  //: open (scratchpad/g100 load.js FIRST=1): the tab's skeleton went and the
  //: card stood empty for 430 to 730ms while /graph, the worker and its
  //: warm-up ran, then the map arrived. The box breathes a faint glow from the
  //: render's start until the canvas reveals (`gcReveal`), an empty or failed
  //: read, or 6s, whichever is first; the glow fades as the map fades in
  //: (graph-lazy.css).
  function gcArriving(s, on) {
    const box = document.getElementById(s.boxId);
    if (!box) return;
    box.classList.toggle("graph-arriving", on);
    //: A page still arriving waits for its map (`pageArrives`), and shows both as one.
    if (!on) s.arrived = s.arrived?.();
    else if (!s.arrived) pageArrives.over(box)?.wait(new Promise((go) => { s.arrived = go; }), true);
    clearTimeout(s.arrivingTimer);
    if (on) s.arrivingTimer = setTimeout(() => box.classList.remove("graph-arriving"), 6000);
  }

  //: Shown once the first fit has balanced on the names it drew
  //: (`gcBalanceFit`, hidden, so instant): shown at the guess, the balance was a
  //: 3.5% zoom hop 50 ms after the first paint (36 notes, less motion, where the
  //: reveal is a cut). The draw that balances reveals (`gcDraw`); the
  //: timer is for a draw that never comes.
  function gcRevealAfterBalance(s) {
    if (s.canvas?.style.opacity !== "0") return gcReveal(s);
    s.revealAfterFit = true;
    gcRequestDraw(s);
    clearTimeout(s.revealTimer);
    let waits = 8;
    const late = () => {
      if (!s.revealAfterFit) return;
      //: Names being seated, or a draw on its way, end in a draw that reveals: shown before it, the map was
      //: painted whole with the names of the first guess and whole again with its own (L-general-3214).
      if ((s.seatJob || s.drawQueued) && waits-- > 0) return void (s.revealTimer = setTimeout(late, 250));
      s.revealAfterFit = false;
      gcReveal(s);
    };
    s.revealTimer = setTimeout(late, 250);
  }

  function gcReveal(s) {
    s.shown = true;
    gcArriving(s, false);
    if (s.canvas && s.canvas.style.opacity === "0") {
      //: Cut, not faded, for a reader who asked for less motion (Brief 100:
      //: "reduced motion keeps everything instant"); the token alone follows
      //: Interface animations, which play under the system hint.
      s.canvas.style.transition = gcStill() || pageArrives.over(s.canvas) ? "none" : "opacity var(--ui-slow) var(--ease-out)";
      s.canvas.style.opacity = "";
      gcRequestDraw(s);
    }
  }

  //: A getter, not a copy: `gcTokens` is replaced on a theme change.
  Object.defineProperty(window, "gcTokens", { configurable: false, get: () => GC.s.gcTokens });

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  //: The sweeps' hands on its own names (scratchpad/ui-sweeps/graphlinkpeek), on a name already shared so
  //: the shared scope does not grow (test_global_scope_ratchet). Nothing in the app reads it.
  renderGraphCanvas.sweep = {
    curvedLinks: gcCurvedLinks,
    bowPoint: gcBowPoint,
    peekKinds: GC_PEEK_KINDS,
    edgeAtWorld: gcEdgeAtWorld,
    nodeAtWorld: gcNodeAtWorld,
    worldFor: gcWorldFor,
    saveTopicName: gcSaveTopicName,
    maxRadius: GC_MAX_RADIUS,
    worldPoint: gcWorldPoint,
    selectionChanged: gcSelectionChanged,
    //: The pane's surface is made on its first open, so it is read when asked.
    get pane() {
      return graphPaneSurface;
    },
  };

  //: The least share of its rise an arc may keep once the names are seated: none asked of a long row.
  const gcArcLeast = (s) => s.arcClear.least ?? ARC_CLEAR_RISE;

  //: **An arc is balanced by moving, not zooming** (L-graph-91): its scale is solved with the height its
  //: arcs leave (`arcFrame`), so the dots, the names AND the tallest arc's apex are centred in the free
  //: part of the map at that zoom.
  function gcBalanceArc(s, placed, W, H, t) {
    let cMinX, cMinY, cMaxX, cMaxY;
    //: The dots' own places are where they are going (`_toX`), as `gcTreeFrameNodes` frames them.
    cMinX = cMinY = Infinity;
    cMaxX = cMaxY = -Infinity;
    for (const b of [...(placed || []), ...(s.topicPlates || [])]) {
      cMinX = Math.min(cMinX, b.left); cMaxX = Math.max(cMaxX, b.right);
      cMinY = Math.min(cMinY, b.top); cMaxY = Math.max(cMaxY, b.bottom);
    }
    for (const n of s.nodes) {
      if (!GC.gcVisibleAtTime(n, s)) continue;
      const nx = n._toX ?? n.x, ny = n._toY ?? n.y;
      if (!Number.isFinite(nx)) continue;
      const r = n.r || 6;
      cMinX = Math.min(cMinX, nx - r); cMaxX = Math.max(cMaxX, nx + r);
      cMinY = Math.min(cMinY, ny - r); cMaxY = Math.max(cMaxY, ny + r);
    }
    const down = Boolean(s.tree.vertical);
    //: A link drawn right to left rises as high as any: unsigned, or the frame left its arc out (L-general-8552).
    const apex = (l) => Math.max(Math.abs(down ? l.target.y - l.source.y : l.target.x - l.source.x) / 2, 1) * ARC_FIT.rise;
    for (const l of s.tree.links || []) {
      const rise = apex(l) * (l.riseBy ?? 1);
      if (down) cMinX = Math.min(cMinX, l.source.x - rise);
      else cMinY = Math.min(cMinY, l.source.y - rise);
    }
    const free = gcFitInsets(s, Boolean(s.arcBand));
    //: A cleared arc (`gcFrameArc`) is centred in what the corner's room leaves, not in the whole free map.
    for (const k of Object.keys(s.arcClear || {})) free[k] = Math.max(free[k] || 0, s.arcClear[k]);
    const left = free.left || 0, top = free.top || 0;
    const fw = W - left - (free.right || 0), fh = H - top - (free.bottom || 0);
    //: The names hang deeper than the frame's allowance, so the cleared row is squashed again once they are
    //: seated: the tallest arc gives up what the names and arcs overshoot the room by, to `ARC_CLEAR_RISE`.
    const over = s.arcClear && !down ? ((cMaxY - cMinY) * t.k - fh) / t.k : 0;
    const tall = Math.max(0, ...(s.tree.links || []).map((l) => apex(l) * (l.riseBy ?? 1)));
    if (over > 0.5 && tall > over) {
      const cut = (tall - over) / tall;
      if (Math.min(...s.tree.links.map((l) => (l.riseBy ?? 1) * cut)) >= gcArcLeast(s)) {
        for (const l of s.tree.links) l.riseBy = (l.riseBy ?? 1) * cut;
        cMinY += over;
        graphMinimapQueuePaint();
        gcRequestDraw(s);
      }
    }
    const sx = left + (fw - (cMaxX - cMinX) * t.k) / 2 - cMinX * t.k;
    const sy = top + (fh - (cMaxY - cMinY) * t.k) / 2 - cMinY * t.k;
    const dx = Math.abs(t.x - sx) < 1.5 ? 0 : sx - t.x;
    const dy = Math.abs(t.y - sy) < 1.5 ? 0 : sy - t.y;
    if (!dx && !dy) return;
    //: Only an axis the names or arcs pushed off centre moves, by at most the free room on it.
    const moved = d3.zoomIdentity.translate(t.x + dx, t.y + dy).scale(t.k);
    if (!graphMinimapFinite(moved.x, moved.y, moved.k)) return;
    s.svg.interrupt().call(s.zoom.transform, moved);
    return;
  }

  //: **The room an arc gives a corner overlay on its cross axis** (L-graph-1500): the corner's depth past the
  //: nearer side's inset, added to both sides so the drawing stays centred on the free canvas. A band side
  //: (`gcFitInsets(s, true)`) took the whole length of the row for it: k 0.252, centre 7.5% right at 1280x800.
  //: The least share of its rise an arc may keep to clear the corner this way; below it the band is used.
  const ARC_CLEAR_RISE = 0.4;

  function gcArcClear(corner, W, H, vertical, ins) {
    const [lo, hi, size, a, z] = vertical ? [corner.left, corner.right, W, "left", "right"] : [corner.top, corner.bottom, H, "top", "bottom"];
    const near = lo < size - hi;
    const extra = Math.max(0, near ? hi - ins[a] : size - lo - ins[z]);
    const out = { top: ins.top, bottom: ins.bottom, left: ins.left, right: ins.right };
    out[a] += extra;
    out[z] += extra;
    return out;
  }

  //: A row too long to fit is panned, so it runs under a side corner however far it is inset (2,000 notes,
  //: L-general-8552): it starts past the minimap across the row instead, and `gcBalanceArc` centres it there
  //: (`arcClear`). One side only: with the corner's room on both, the names alone overshot what was left and
  //: the longest arcs ran back under the minimap. A row that fits is inset as before (`arcBand`).
  function gcArcBandInsets(a, ins, band, vertical, width, height, own) {
    const long = vertical ? a.box.bottom - a.box.top > height : a.box.right - a.box.left > width;
    //: `least`: a long row's arcs are already flat, so `gcBalanceArc` may flatten them further to make room for the names.
    const room = { top: ins.top, bottom: ins.bottom, left: ins.left, right: ins.right, least: 0 };
    if (long && vertical) room.left = Math.max(room.left, ins.corner.right);
    else if (long) room.top = Math.max(room.top, ins.corner.bottom);
    if (own) [gcTab.arcBand, gcTab.arcClear] = long ? [false, room] : [true, null];
    return long ? room : band;
  }

  //: The widest name a tree draws, in screen px: its dot's gap plus the cut name at the label size (L-graph-1800).
  //: Given the last dot's `far` and a zoom `k`: how far any name runs past that dot.
  function gcTreeNameWidth(s, far = 0, k = 0) {
    if (!s.tree || s.tree.map || s.tree.radial || s.tree.arc) return 0;
    let widest = 0;
    const at = { ...s, transform: { k: k || 1 } }; // the names as they are cut at that zoom
    for (const n of s.nodes) widest = Math.max(widest, GC.gcLabelWidth(GC.gcLabelText(n, at) || "", 12) - (k ? (far - (n._toX ?? n.x)) * k : 0));
    return widest > 0 ? widest + 14 : 0;
  }

  //: Says when a fit shows part of the map, once, and takes the words down when the next one shows it all.
  function gcSayPart(part) {
    if (part === Boolean(gcTab.fitPart)) return;
    gcTab.fitPart = part;
    if (!part) for (const said of document.querySelectorAll("#toast-box .toast")) if (said.about === "graph-part") dismissToast(said);
    //: Said only while the Graph is on screen: a fit that finishes after a tab switch
    //: put this toast over Notes (L-ui-modernisation-445). "info", so leaving the Graph takes it down (`infoOff`).
    if (part && !document.getElementById("tab-graph")?.classList.contains("hidden")) toast("Showing part of the map. Press Fit to screen to see every note.", "info", { about: "graph-part" });
  }

  //: **An arc is framed as if the minimap were not there, until the drawing would meet it** (L-graph-92:
  //: with the minimap open the row shifted 235 px right, 450 against 215). A side inset only when the
  //: unshifted drawing meets the minimap's corner: its real arcs there (`gcArcOver`), not the whole box. Moved here from `frameTree` for file size.
  function gcFrameArc(svg, zoomBehavior, nodes, width, height, instant, own) {
    const inside = (w, h, ins) => ({ w: Math.max(1, w - ins.left - ins.right), h: Math.max(1, h - ins.top - ins.bottom) });
    let ins = own ? gcFitInsets(gcTab, false) : null;
    const corner = ins && ins.corner;
    const fullSize = { width, height };
    if (ins) {
      const f = inside(width, height, ins);
      width = f.w;
      height = f.h;
    }
    let offX = ins ? ins.left : 0;
    let offY = ins ? ins.top : 0;
    const tree = typeof gcTab !== "undefined" ? gcTab.tree : null;
    const xs0 = nodes.map((n) => n.x);
    const vertical = tree?.arc ? Boolean(tree.vertical) : Math.max(...xs0) - Math.min(...xs0) < 0.5 && nodes.length > 1;
    let a = arcFrame(nodes, tree?.links, width, height, vertical);
    const meets = (box, x = offX, y = offY) => corner && box.right + x > corner.left && box.left + x < corner.right && box.bottom + y > corner.top && box.top + y < corner.bottom;
    const over = (f, x = offX, y = offY) => meets(f.box, x, y) && GC.gcArcOver(f, tree, corner, x, y);
    if (own) [gcTab.arcBand, gcTab.arcClear] = [false, null];
    let cleared = false;
    if (over(a)) {
      const room = gcArcClear(corner, fullSize.width, fullSize.height, vertical, ins);
      const side = (k) => room[k];
      const f = inside(fullSize.width, fullSize.height, room);
      const b = arcFrame(nodes, tree?.links, f.w, f.h, vertical);
      const [bx, by] = [side("left"), side("top")];
      cleared = !over(b, bx, by) && b.riseBy >= ARC_CLEAR_RISE && b.scale >= a.scale * 0.98;
      if (cleared) [a, offX, offY] = [b, bx, by];
      if (cleared && own) gcTab.arcClear = room;
    }
    if (!cleared && over(a)) {
      ins = gcArcBandInsets(a, ins, gcFitInsets(gcTab, true), vertical, width, height, own);
      const f = inside(fullSize.width, fullSize.height, ins);
      offX = ins.left;
      offY = ins.top;
      a = arcFrame(nodes, tree?.links, f.w, f.h, vertical);
    }
    GC.gcArcSettle(tree, a);
    if (own) graphMinimapQueuePaint(); //: its arcs are flattened with these
    if (!graphMinimapFinite(a.tx, a.ty, a.scale)) return;
    const framed = d3.zoomIdentity.translate(a.tx + offX, a.ty + offY).scale(a.scale);
    graphZoomFloor(svg, zoomBehavior, a.scale);
    //: The names are seated after this frame: centre the drawing on them too (`gcBalanceFit`, L-graph-91),
    //: once the camera has arrived.
    const balance = () => {
      if (!own) return;
      gcTab.fitCheck = 2;
      gcRequestDraw(gcTab);
    };
    if (instant) {
      svg.interrupt().call(zoomBehavior.transform, framed);
      balance();
    } else graphGlide(svg, zoomBehavior, "transform", [framed], 700).on("end", balance);
  }

  Object.assign(GC, { gcBalanceArc, gcFrameArc, gcSayPart, gcTreeNameWidth, gcArriving, gcReveal, gcRevealAfterBalance, graphWireTimePlay });
  Object.assign(window, { graphPaneRerender });
})();
