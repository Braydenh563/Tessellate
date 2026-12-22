// Tessellate: the graph, drawn to a Canvas 2D surface.
//
// GRAPH_PLAN.md section 4 ("Renderer: Canvas 2D first") and section 5 Phase 1. This is the
// other half of `graph-worker.js`: the worker decides where the notes are,
// this paints them, and neither one touches the DOM per node.
//
// **Why this exists at all** (section 2.1, measured before it was written): the SVG
// renderer builds one `<g>` per node with a circle, a halo, a shine and a
// label, plus two `<line>`s per edge, and rewrites every one of their
// attributes through d3's selection API on every tick. At a few hundred notes
// that is thousands of DOM attribute writes per frame on the same thread the
// pointer is being handled on, which is why dragging stuttered. Here a frame
// is a few hundred canvas path operations regardless of how many notes there
// are, and the simulation is not even on this thread.
//
// It is loaded as a classic script *after* graph.js and before app.js, so
// `renderGraph()` in graph.js can dispatch to `renderGraphCanvas()` by name at
// call time. Nothing in app.js's own top-level wiring names anything in here.
//
// What is deliberately shared with graph.js rather than re-implemented: the
// note popup, the new-note form, the link panel, trace, the minimap, saved
// views, keyboard driving, `fitGraphToView` and the tree/radial/arc layout
// maths. Those are all renderer-agnostic, they work on `graphNodesRef` and on
// `graphSvg`/`graphZoom`, and this file points those at the canvas.
//
// **One kit, many files** (L-world-class-914): the renderer is this file plus the
// `graph-canvas-*.js` siblings, each a closure of its own, loaded after this one in the
// order `lazy-entries.js` lists. They share `window.GraphCanvasKit` (`GC`): the functions
// and tunables a sibling uses from another file, and `GC.s`, the one object that holds the
// state two files both write. This file holds the surface, the tunables, label placement,
// the edge look, the sizing and the node sprites.

(() => {
  window.GraphCanvasKit = { s: {} };
  const GC = window.GraphCanvasKit;

  function gcSurface(options = {}) {
    return {
      size: options.size || "full",
      boxId: options.boxId || "graph-box",
      canvasId: options.canvasId || "graph-canvas",
      //: What a click on a node does on this surface. Null means the Graph
      //: tab's own behaviour (trace, link, the node popup).
      onNodeClick: options.onNodeClick || null,

      canvas: null, // the <canvas> element
      ctx: null,
      dpr: 1,
      dims: { w: 0, h: 0 },
      observer: null,
      drawQueued: false,
      minimapQueued: false,
      //: The pan/zoom behaviour and the d3 selection it is attached to. The tab
      //: also publishes these as `graphSvg`/`graphZoom`, which is what every
      //: camera helper in graph.js drives; a pane keeps them to itself.
      svg: null,
      zoom: null,
      //: The live pan/zoom matrix. Kept here as well as on the element (d3
      //: stores it there) because every draw needs it and `d3.zoomTransform` is
      //: a property lookup plus a null check on a hot path.
      transform: null,

      worker: null,
      //: **Which simulation a message from the worker belongs to.** Bumped every
      //: time the node array is replaced, sent with each `init`, and echoed on
      //: every tick. A `{type:"stop"}` cannot unsend a tick already posted (both
      //: directions of `postMessage` are asynchronous), and the tick handler
      //: writes positions *by index*, so a tick from the previous run landing
      //: after a relayout overwrites the new positions with the old ones.
      //: Measured: the tree switched to 500 ms into a warm force simulation came
      //: back with its depth-1 nodes spread over 351 px and its depth-2 nodes
      //: over 778 px, where a tree has every node of one depth at one x. That is
      //: the scatter reported as "the tree view on the graph is still broken",
      //: and it also explains why it was intermittent: at six other moments in
      //: the same cooling curve the same switch was clean. A computed layout
      //: never sends an `init` at all, so its epoch can match nothing and every
      //: tick arriving under it is dropped.
      epoch: 0,
      //: A slow payload that has been overtaken by a newer render must not paint
      //: over it. A canvas has nothing to clear, so this is the guard.
      renderSeq: 0,

      //: The drawing's own copy of the graph. On the tab `nodes` is the same
      //: array `graphNodesRef` points at, so everything in graph.js that walks
      //: the nodes (the keyboard, the minimap, `fitGraphToView`, drag-to-link)
      //: sees exactly what is on screen. Edges have their `source`/`target`
      //: resolved to node objects once per render rather than per frame.
      nodes: [],
      edges: [],
      adj: new Map(),
      byId: new Map(),
      quadtree: null,
      quadtreeDirty: true,
      layoutKind: "force",
      tree: null, // the laid-out hierarchy for tree/radial/arc, else null
      timeCutoff: null,
      colourOf: () => "#888",

      //: Set while a pan/zoom gesture is in flight, so a node sliding under a
      //: stationary cursor does not register as a hover. Same reasoning the SVG
      //: renderer's `graphIsPanning` carries; here it is cheaper, because there
      //: is no CSS `:hover` to fight as well.
      panning: false,
      wired: false,
      dropTarget: null,
      dragNode: null,
      //: The rest of a lasso selection travelling with `dragNode`, each with its
      //: offset from it and whether it was pinned before the gesture.
      dragGroup: [],
      //: The node the pointer is over. The tab mirrors it into
      //: `graphHoveredId`, which the node popup reads.
      hoveredId: null,
      hoverTo: null, // the node id growing
      hoverFrom: null, // the node id shrinking back
      hoverStart: 0,
      hoverEase: 1, // 0 to 1 across the two above

      //: GRAPH_PLAN Phase 4. A lasso (Shift and drag on empty map) selects
      //: notes; the selection dock acts on them. `lasso` holds world points
      //: while a lasso is being drawn, `selected` the ids it caught (or
      //: Shift-clicks added). `hiddenIds` is the right-click "Hide" for this
      //: visit only: it is not a saved preference, and the legend says how many
      //: are hidden. All three are the Graph tab's; a pane wires none of them.
      selected: new Set(),
      lasso: null,
      hiddenIds: new Set(),

      //: "the camera has framed this graph once already". The tab keeps the same
      //: fact in `graphAutoFitDone`, which switchTab clears on a fresh visit; a
      //: pane has no tab visit to hang it on and keeps its own. `fittedOnce` and
      //: `userZoomed` are why there are two fits and why the second one is
      //: conditional: see the tick handler.
      autoFitDone: false,
      fittedOnce: false,
      userZoomed: false,

      //: Timing for the gate (§5 Phase 1) and for `window.__graphDebug`.
      //: `firstFrame` is measured from the moment the payload has arrived to the
      //: end of the first paint, which is what the plan's "< 300 ms after data
      //: arrives" means.
      timing: { dataAt: 0, firstFrame: 0, lastFrame: 0, frames: 0 },
      //: The last thing the worker said about itself: how hot the layout still
      //: is, and how many steps it has taken. Reported on the debug surface
      //: because a slow-looking map is two separable questions, is the
      //: simulation crawling or is the paint dropping frames, and guessing which
      //: cost a round of theorising before this was here.
      alpha: 0,
      ticks: 0,
      tickMs: 0,
      //: How many labels the last frame wanted, how many it could place without
      //: one landing on another, and how many of those were asked for by name
      //: (the hovered or keyboard-focused note, and the search hits, which are
      //: drawn whether or not they clash). On the debug surface because "the
      //: labels are unreadable" and "the labels are fine" look identical from
      //: outside the canvas. `labelBoxes` is what the last frame actually
      //: placed, in world coordinates, read by `scratchpad/ui-sweeps/graph2.js`.
      labelsWanted: 0,
      labelsDrawn: 0,
      labelsPriority: 0,
      labelBoxes: [],

      //: The composed frame (`gcDrawComposed`): the scene layers and the camera
      //: they were painted at, whether anything but the camera or the hover has
      //: changed since, and the hover drawn over them.
      scene: null,
      sceneStale: true,
      paintMode: null,
      paintBand: null,
      restBuild: null,
      restSpare: null,
      dimA: 0,
      overCentres: new Map(),
      overLit: new Map(),
      searchOver: false,
      warmDim: false,
    };
  }

  //: The Graph tab's surface: the one every existing caller means.
  const gcTab = gcSurface({ size: "full", boxId: "graph-box", canvasId: "graph-canvas" });

  //: **Where a surface ends and the tab's globals begin.** Three facts are read
  //: outside this file by things that only ever meant the tab: whether the
  //: camera has framed the map already (`graphAutoFitDone`, cleared by
  //: switchTab on a fresh visit) and which node the pointer is over
  //: (`graphHoveredId`, read by the node popup). The tab's
  //: surface writes through to both; a pane keeps them to itself, so hovering a
  //: note in the pane cannot light a node up on the tab behind it.
  function gcAutoFitDone(s) {
    return s.size === "full" ? graphAutoFitDone : s.autoFitDone;
  }

  function gcSetAutoFitDone(s, value) {
    if (s.size === "full") graphAutoFitDone = value;
    else s.autoFitDone = value;
  }

  //: Which node the keyboard is on. `graphKeyboardId` is driven by the Graph
  //: tab's own arrow-key handler, so it means nothing on a pane and must not
  //: draw a focus ring there on whichever note happens to share the id.
  function gcKeyboardId(s) {
    return s.size === "full" ? graphKeyboardId : null;
  }

  function gcSetHovered(s, id) {
    s.hoveredId = id;
    if (s.size === "full") graphHoveredId = id;
  }

  //: **The tab's state under its old names**, for graph.js's renderer-agnostic
  //: helpers and for the sweeps in `scratchpad/ui-sweeps/`, both of which read
  //: `gcNodes`, `gcTransform`, `gcSelected` and friends as bare globals. They
  //: were module-level `let`s until the surface object above; these getters keep
  //: every one of those readers working, and read-only, against the tab.
  for (const [name, prop] of [
    ["gcNodes", "nodes"],
    ["gcEdges", "edges"],
    ["gcAdj", "adj"],
    ["gcById", "byId"],
    ["gcCanvas", "canvas"],
    ["gcCtx", "ctx"],
    ["gcDims", "dims"],
    ["gcTransform", "transform"],
    ["gcSelected", "selected"],
    ["gcLasso", "lasso"],
    ["gcColourOf", "colourOf"],
    ["gcTimeCutoff", "timeCutoff"],
    ["gcLayoutKind", "layoutKind"],
    ["graphHiddenIds", "hiddenIds"],
  ]) {
    Object.defineProperty(window, name, { configurable: false, get: () => gcTab[prop] });
  }

  //: The app's colour tokens, read once per render. One document, one theme,
  //: so every surface reads the same ones. `let`: a theme change hands out a new
  //: object (`gcThemeChanged`), because every cache below (the scene, the label
  //: copy, each node's sprite) is keyed on this object's identity.
  GC.s.gcTokens = {};

  //: Node radius, GRAPH_PLAN.md §5 Phase 1: `4 + 2*sqrt(degree)`, clamped to
  //: [4, 18]. Degree is counted client-side from the edges until Phase 5 sends
  //: it on the payload. The SVG renderer sized by PageRank centrality instead,
  //: which is a number the reader cannot verify by looking, degree is "how many
  //: lines come out of this dot", which is the one thing a graph makes visible.
  //: The busiest note's link count, which `graphSizeRadius` scales against.
  function gcMaxDegree(s, nodes) {
    let max = 0;
    for (const node of nodes) if (!node.isGroup) max = Math.max(max, (s.adj.get(node.id) || { size: 0 }).size);
    return max;
  }

  //: **One size scale, [5, 15]** (INBOX 443 (1), "a few large nodes with glow
  //: halos"; was [4, 18]). The busiest note drew at 18 beside a leaf at 6.5 and
  //: an unlinked note at 4, which put the biggest dot at nine times the
  //: smallest one's area; now the biggest is five times it (15 against 6.5 and
  //: 5), still plainly the hub, no longer a blob that its own glow doubled.
  const GC_MIN_RADIUS = 5;

  const GC_MAX_RADIUS = 15;

  //: How far past a dot's edge a press still counts as on it, in screen pixels. A
  //: finger gets 20 (audit 1029 G13): with the smallest dot that is a 44px target,
  //: the floor; the nearest dot within it wins (`gcTreeIndex().find`).
  const GC_SLOP_PX = window.matchMedia?.("(pointer: coarse)")?.matches ? 20 : 6;

  function gcRadius(node, degree, maxDegree = 0) {
    if (node.isGroup) return node.id === "root" ? 14 : 11;
    //: By the View menu's Size rule (`graphSizeRadius`, graph.js): connections
    //: by default, the rule this function always drew.
    return graphSizeRadius(node, degree, GC_MIN_RADIUS, GC_MAX_RADIUS, maxDegree);
  }

  //: Zoom at which labels come on by themselves (§5 Phase 1). Below it a label
  //: is unreadable anyway and 2,000 of them are a grey wash; above it there is
  //: room for them. A hovered or spotlit node always shows its own.
  const GC_LABEL_ZOOM = 1.4;

  //: Past the name zoom a name may cross a line, on its plate, until this share of the notes in view is named
  //: (L-graph-36: 504 refused for a line alone at k 3.5 on 500 notes; never over a dot, INBOX 693).
  const GC_LABEL_ZOOM_SHARE = 0.5;
  //: **A dot is never smaller than a fingertip can see** (1031 GR4: the median
  //: dot on a phone was 1.9 px across the radius). The floor is on screen
  //: pixels, only for a coarse pointer, drawn only: the hit slop is its own.
  const GC_MIN_DOT_PX = window.matchMedia?.("(pointer: coarse)")?.matches ? 2.5 : 0;

  //: Below this radius on screen, in device pixels, a node is drawn as a plain
  //: dot in a batched path rather than as its sprite (see the node pass in
  //: `gcDraw`): its rim and glow are a pixel or less there.
  const GC_LOD_PX = 4;

  //: How far, in screen pixels, a press on a node has to travel before it is a
  //: drag rather than a click (INBOX 587; see the drag handlers in
  //: `gcWireInteraction`). Three is the usual slop for a mouse and a finger alike.
  const GC_DRAG_THRESHOLD_PX = 3;

  const GC_LABEL_ALL_MAX = 400;

  //: How many search hits are still few enough to be answers rather than a
  //: filter, and so are drawn even where they overlap something already there.
  //: See the label pass in `gcDraw` for what happens past it.
  const GC_LABEL_FORCE_MAX = 12;
  const GC_LABEL_ITEMS_MAX = 300; // names turned into items per frame; the rest of the ranked list cannot be seated

  //: **Landmarks** (`scratchpad/ui-sweeps/graphlabels.js`). Below the zoom gate
  //: on a map past GC_LABEL_ALL_MAX, the best-connected notes in view still get
  //: their names, up to this many and only where there is room: a map is read
  //: by its hubs, and on the 417-note fixture the fitted map drew no label at
  //: all, so its overview named nothing. A dozen is what a 1440 window holds at
  //: the fit without the names turning into the grey wash the gate exists for.
  const GC_LABEL_LANDMARKS = 12;

  //: Of those, how many of the best-connected in view may be named over another
  //: dot when nowhere else is free; see the label pass in `gcDraw`.
  const GC_LABEL_LANDMARK_HUBS = 10;

  //: Candidates queued per landmark wanted: a hub with no free place is replaced by the next one that has.
  const GC_LABEL_SPARE_FACTOR = 10;

  //: **Every name only on a small map** (owner, 0.3.31: "the labels on the
  //: graph are a bit much", a 35-note map named every dot at the fit). Past
  //: this many notes the fitted overview names its best-connected third (the
  //: landmarks pass, `GC_LABEL_LANDMARK_SHARE`), and zooming past
  //: GC_LABEL_ZOOM, hovering or searching still names the rest.
  const GC_LABEL_ALL_SMALL = 20;

  const GC_LABEL_LANDMARK_SHARE = 0.35;

  //: A note with this many links is a hub, named at the overview of a grouped
  //: map besides each category's best-connected note (INBOX 693).
  const GC_LABEL_HUB_DEGREE = 5;

  const GC_LABEL_NARROW_W = 600;

  const GC_LABEL_NARROW_CUT = 14;

  //: How far a non-neighbour dims while something is hovered (§5 Phase 1).
  const GC_DIM_ALPHA = 0.2;

  //: Every colour comes from the app's tokens (§6). Read off the canvas element
  //: rather than `:root` so whatever cascade actually applies, theme, a user
  //: theme, the dark-mode block, is the one that answers.
  function gcReadTokens(s = gcTab) {
    const style = getComputedStyle(s.canvas || document.documentElement);
    const get = (name, fallback) => (style.getPropertyValue(name) || "").trim() || fallback;
    Object.assign(GC.s.gcTokens, {
      muted: get("--muted", "#8b93a7"),
      accent: get("--accent", "#4f7cff"),
      error: get("--error", "#d2453c"),
      ok: get("--ok", "#2f9e6b"),
      warn: get("--warn", "#c98a17"),
      ink: get("--ink", "#1b1f2a"),
      card: get("--card", "#ffffff"), skin: document.documentElement.dataset.graphSkin || "",
      font: get("--ui-font", "system-ui, sans-serif"),
      //: The hover's two durations are the stylesheet's motion tokens (Brief
      //: 100, DESIGN.md "Motion"), so the canvas eases with the rest of the
      //: app and is instant where the app's interface animations are off.
      fadeMs: gcMs(get("--ui-slow", "0.2s")),
      hoverMs: gcMs(get("--ui-slow", "0.2s")),
    });
  }

  //: **A theme change repaints the map** (owner: light and dark on the graph
  //: left the node outlines and label chips in the old theme). The tokens were
  //: read when a map rendered and never again, and each cache is keyed on the
  //: identity of `gcTokens`, so a new object makes every one miss once. One
  //: read and one redraw per change, on the app's own announcement of one
  //: (`refreshArtForTheme`, which the toggle, the OS scheme and a palette all
  //: reach, after the new attribute is set): no observer of its own, no
  //: polling, nothing per frame.
  function gcThemeChanged() {
    const old = GC.s.gcTokens;
    GC.s.gcTokens = {};
    gcReadTokens(gcTab);
    for (const s of [gcTab, GC.s.graphPaneSurface]) if (s && old.card && old.card !== GC.s.gcTokens.card) GC.gcThemeGhost(s, GC.s.gcTokens.fadeMs);
    gcSpriteCache.clear();
    gcHoverMark.cache.clear();
    for (const s of [gcTab, GC.s.graphPaneSurface]) if (s && s.ctx) GC.gcRequestDraw(s);
  }

  //: A CSS time ("0.16s", "120ms") in milliseconds.
  function gcMs(value) {
    const n = parseFloat(value);
    if (!Number.isFinite(n)) return 0;
    return /ms\s*$/.test(value) ? n : n * 1000;
  }

  //: **Less motion, by every switch that means it** (Brief 100): the system's
  //: setting, and the app's own reduced motion and Performance mode
  //: (`data-motion`, settings.js). The canvas read only the first, so the app's
  //: switch left the map easing while the rest of the page stood still.
  function gcStill() {
    return reducedMotionWanted();
  }

  //: The edge recipes, transcribed from `.graph-edge*` in
  //: css/02-chat-graph.css. **Filing is solid** (2026-12-22): a reply's line
  //: is the dashed one, so an answer never reads as one more filed note. Transcribed rather than read back out of the
  //: cascade because a canvas has no elements to ask: there is no
  //: `.graph-edge-similar` in the DOM to run `getComputedStyle` against. The
  //: colours still come from tokens (above), so a theme change moves both.
  //: A link is thinner than the names and the dots are strong (2026-12-22, "really busy again"); how strong its
  //: colour is stays, held to 3:1 by `tests/test_graph_edge_contrast_38.py`. Link thickness still scales it.
  const GC_EDGE_STYLES = {
    link: { width: 1.1, alpha: 1, dash: null, colour: "ink" },
    thread: { width: 1.4, alpha: 1, dash: [7, 4], colour: "ink" },
    similar: { width: 1.2, alpha: 1, dash: [2, 5], colour: "accent" },
    map: { width: 1.3, alpha: 0.9, dash: [1, 4], colour: "accent" },
    filing: { width: 1.3, alpha: 0.35, dash: null, colour: "ink" },
    entity: { width: 1.6, alpha: 1, dash: null, colour: "ink" },
    //: KG5: two entities named together in two notes or more.
    comention: { width: 1.2, alpha: 0.9, dash: [1, 3], colour: "accent" },
    document: { width: 1.6, alpha: 1, dash: null, colour: "ink" },
    tagged: { width: 1.1, alpha: 1, dash: [2, 3], colour: "ink" },
    attachment: { width: 1.2, alpha: 0.9, dash: null, colour: "ink" },
    unresolved: { width: 1, alpha: 0.3, dash: [3, 4], colour: "ink" },
  };

  //: Nodes that are not notes (GRAPH_PLAN 514 adds tags, files and unwritten
  //: [[names]]): never opened in the popup, ringed in their own dash.
  const GC_KIND_DASH = { entity: [3, 2], document: [1, 3], tag: [4, 2], attachment: [1, 3], unresolved: [2, 2], private: [1, 2] };

  function gcIsNote(node) {
    return !node.isGroup && !GC_KIND_DASH[node.type];
  }

  //: **A link between two notes of one colour takes that colour** (INBOX 443
  //: (1), the owner: "the graph shape could look nicer"; the edges were all one
  //: blue-grey). The line inside a category now says which category it is in, so
  //: the clusters read as clusters before a label does, and the neutral grey
  //: lines are left to mean what they should: a bridge between two. Bucketed by
  //: colour, so the stroke state is still set once per colour (five categories
  //: is five buckets, not five hundred strokes). The kinds that are not a
  //: relation between two notes of a colour (a similarity, a board's reference,
  //: a filing line, a contradiction) keep their own recipe. The number is the
  //: least opacity a tinted line of that kind is drawn at.
  const GC_EDGE_TINTED = { link: 1, thread: 1, entity: 1, document: 1 };

  //: A line between two category clusters, while grouped: this much of its
  //: kind's width and opacity (the line pass in `gcDraw`, INBOX 693).
  const GC_CROSS_WIDTH = 0.65;

  const GC_CROSS_ALPHA = 0.5;

  //: **A hub's spokes are straight and quiet** (INBOX 1400 and 1306, the owner:
  //: "a brown hub with many crossing edges", "feels very messy"). On the 36-note
  //: seed one note held 24 of 64 links and 39 of 64 crossings, its spokes drawn
  //: as 24 bows fanning across every cluster. A note is a hub at
  //: `gcHubSpokeMin` links (three times the map's mean, never under
  //: `GC_HUB_SPOKES`); its lines run straight, so they read as rays from one
  //: place, and a ray to another category is drawn at `GC_HUB_SPOKE_ALPHA` of
  //: the quiet bridge, until the pointer is on the hub or its far end.
  const GC_HUB_SPOKES = 8;

  const GC_HUB_SPOKE_ALPHA = 0.55;

  function gcHubSpokeMin(degrees) {
    const list = Array.from(degrees || []).filter((d) => Number.isFinite(d));
    if (!list.length) return Infinity;
    const mean = list.reduce((a, b) => a + b, 0) / list.length;
    return Math.max(GC_HUB_SPOKES, Math.ceil(mean * 3));
  }

  // GRAPH-SIM-BEGIN
  //: **Similarity is a backbone, not every pair** (INBOX 412, the owner: "when
  //: I tick similarity on the graph, this happens, is there a way to make it
  //: more visually understandable or parsable??"). Measured on a 42-note
  //: notebook with vectors shaped like bge-small's: the server sent its cap of
  //: 200 similarity lines against 24 links, up to 20 on one note, every one the
  //: same dotted blue, and their springs pulled six topics into one ball with
  //: 1,701 crossings. An embedding model scores almost everything in a notebook
  //: as a little alike, so "above a cutoff" is most pairs.
  //:
  //: What the tools that draw weighted networks for a living do, read before
  //: this was written: Gephi and InfraNodus thin by weight before drawing and
  //: then map the weight onto the stroke (thickness, opacity); Kumu scales a
  //: connection's width by its strength and focuses a selection's
  //: neighbourhood; Obsidian and Logseq fade everything a hovered note is not
  //: joined to; Heptabase does not draw inferred relations at all and lists
  //: them beside the card instead. The fit here is the first two plus the
  //: fade that was already on this map: each note keeps its `k` closest
  //: matches (a k-nearest-neighbour graph: a line survives if it is one of the
  //: k strongest of *either* end, so a note that is nobody's favourite still
  //: shows its own two), graded by score, beneath the links.
  //:
  //: `k` is 2 (GRAPH_PLAN, "Decisions made, 2026-09-24"): measured on the same
  //: notebook, 2 left 58 lines and 39 crossings, 3 left 80 lines and 84
  //: crossings; both kept the six topics apart, so the fewer lines win.
  const GC_SIM_TOP_K = 2;

  //: The server's own floor (`SIMILARITY_EDGE_THRESHOLD` in routes_graph.py):
  //: the slider starts here, which means "no extra cutoff".
  const GC_SIM_FLOOR = 0.55;

  function gcPruneSimilarity(edges, options = {}) {
    const k = options.k == null ? GC_SIM_TOP_K : options.k;
    const threshold = options.threshold == null ? GC_SIM_FLOOR : options.threshold;
    const endId = (end) => (end && end.id != null ? end.id : end);
    const byNote = new Map();
    const eligible = [];
    edges.forEach((edge, index) => {
      if (edge.kind !== "similar") return;
      // A line with no score cannot be graded, and drawing it at full strength
      // would make the one line nothing is known about the loudest.
      if (typeof edge.score !== "number" || !(edge.score >= threshold)) return;
      eligible.push(index);
      for (const end of [endId(edge.source), endId(edge.target)]) {
        if (!byNote.has(end)) byNote.set(end, []);
        byNote.get(end).push(index);
      }
    });
    const keep = new Set();
    for (const indices of byNote.values()) {
      // Strongest first; a tie goes to the line listed first, so the same
      // notebook always draws the same lines.
      indices.sort((a, b) => edges[b].score - edges[a].score || a - b);
      for (const index of indices.slice(0, k)) keep.add(index);
    }
    return edges.filter((edge, index) => edge.kind !== "similar" || keep.has(index));
  }

  //: Three strengths, not a continuous ramp: the canvas strokes one batched
  //: path per style, and three are enough for the eye to rank (a fourth step
  //: of opacity at these levels is not seen). Graded against the range that is
  //: actually drawn rather than against 0..1, because every model has its own
  //: baseline: bge-small put this notebook's lines between 0.64 and 0.83, and
  //: on an absolute scale all of them would have landed in one band.
  //:
  //: The strongest band stays below a link's own opacity, so a similarity line
  //: never out-shouts a connection somebody made. One dash for all three: the
  //: dash says "inferred", the weight says "how strongly".
  const GC_SIMILAR_BANDS = [
    { width: 0.8, alpha: 0.16, dash: [4, 4], colour: "accent" },
    { width: 1.2, alpha: 0.28, dash: [4, 4], colour: "accent" },
    { width: 1.8, alpha: 0.42, dash: [4, 4], colour: "accent" },
  ];

  function gcSimilarityBand(score, lo, hi) {
    if (!(hi > lo)) return 2;
    const t = Math.max(0, Math.min(1, (score - lo) / (hi - lo)));
    return t < 1 / 3 ? 0 : t < 2 / 3 ? 1 : 2;
  }

  //: **Labels do not land on labels or on other notes.** `items` are label
  //: boxes in the order they should win space (world units, `force` set on the
  //: ones drawn whatever they cover); `discs` are the drawn notes. A label that
  //: covers another note's dot hides the dot, which is the one thing on the
  //: map that is clickable. Measured before: 13 of 18 placed labels sat on a
  //: dot. The dots go into a grid so a big map costs a few cell reads per
  //: label rather than a scan of every note. `blocked` are boxes no label may
  //: take at all (the topic plates, KG6), forced ones included where they can.
  //: **In slices** (L-graph-67): with `slice` ({ pause }), the walk over `items` stops when `pause()`
  //: says the slice's time is up and returns null; the next call with the same `slice` resumes at its
  //: `i`, its `placed` and counters kept, so a seating cut into any number of slices is the same seating.
  function gcPlaceLabels(items, discs, lineCount = null, blocked = [], bounds = null, candCap = Infinity, slice = null) {
    let cell = 0;
    for (const item of items) cell = Math.max(cell, item.bottom - item.top, 1);
    cell = Math.max(cell * 4, 1);
    const grid = new Map();
    for (const disc of discs) {
      const x0 = Math.floor((disc.x - disc.r) / cell);
      const x1 = Math.floor((disc.x + disc.r) / cell);
      const y0 = Math.floor((disc.y - disc.r) / cell);
      const y1 = Math.floor((disc.y + disc.r) / cell);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const key = `${cx},${cy}`;
          if (!grid.has(key)) grid.set(key, []);
          grid.get(key).push(disc);
        }
      }
    }
    //: One walk over the grid cells a box (grown by `pad`, and `margin` cells more) touches; `hit` is asked of
    //: each dot filed there and the first true ends it. The two questions below differ only in what they ask.
    const scan = (box, pad, margin, hit) => {
      const x0 = Math.floor((box.left - pad) / cell) - margin;
      const x1 = Math.floor((box.right + pad) / cell) + margin;
      const y0 = Math.floor((box.top - pad) / cell) - margin;
      const y1 = Math.floor((box.bottom + pad) / cell) + margin;
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          for (const disc of grid.get(`${cx},${cy}`) || []) if (hit(disc)) return true;
        }
      }
      return false;
    };
    const coversDisc = (box) =>
      scan(box, 0, 0, (disc) => {
        if (disc.id === box.id) return false;
        const nx = Math.max(box.left, Math.min(disc.x, box.right));
        const ny = Math.max(box.top, Math.min(disc.y, box.bottom));
        return (nx - disc.x) ** 2 + (ny - disc.y) ** 2 < disc.r * disc.r;
      });
    //: **A name is nearer its own dot than any other** (INBOX 1300 C41, the
    //: owner: "labels overlap nodes"; measured at the fit on the 57-note seed,
    //: 6 of 16 names stood nearer another note's dot, and so read as its
    //: name). A place where some other dot is closer than its own is no place.
    const own = new Map(discs.map((disc) => [disc.id, disc]));
    const edgeGap = (box, disc) => {
      const nx = Math.max(box.left, Math.min(disc.x, box.right));
      const ny = Math.max(box.top, Math.min(disc.y, box.bottom));
      return Math.max(0, Math.hypot(nx - disc.x, ny - disc.y) - disc.r);
    };
    const nearerOther = (box) => {
      const mine = own.get(box.id);
      if (!mine) return false;
      const reach = edgeGap(box, mine);
      return scan(box, reach, 1, (disc) => disc.id !== box.id && edgeGap(box, disc) < reach);
    };
    //: A place past the edge of the canvas is no place (INBOX 693: names "cut
    //: by the viewport"); `bounds` is the canvas in world units.
    const outside = (box) =>
      bounds !== null &&
      (box.left < bounds.left || box.right > bounds.right || box.top < bounds.top || box.bottom > bounds.bottom);
    const clashes = (box) => {
      if (outside(box)) return true;
      for (const list of [placed, blocked]) for (const other of list) {
        const gap = list === placed ? (box.bottom - box.top) / 8 : 0; // two names 2px apart at 12px type, not 0.2 (L-ui-modernisation-1369)
        if (
          box.left < other.right + gap &&
          box.right + gap > other.left &&
          box.top < other.bottom + gap &&
          box.bottom + gap > other.top
        ) {
          return true;
        }
      }
      return false;
    };
    const at = slice || { i: 0, cand: 0, plated: 0 };
    const placed = (at.placed ??= []);
    //: **A name never sits on a line when it has anywhere else to go** (INBOX
    //: 493, the owner's screenshot: "labels in white over the lines"). Of its
    //: places (built in `gcDraw`) that are free of every placed label and
    //: every other dot, the first that crosses no line wins; with none, the
    //: one crossing the fewest, earlier places breaking a tie. Without a line
    //: count that is the first free place, the rule this always had. The box
    //: moves there whole, so `labelBoxes` still says exactly where the text
    //: is, and the plate it is drawn on (`gcDrawLabels`) hides any line left
    //: beneath it.
    let fewest = Infinity;
    const best = (spots, ok) => {
      let pick = null;
      fewest = Infinity;
      for (const spot of spots) {
        if (!ok(spot)) continue;
        //: Past six lines a place is simply crowded; counting on would only
        //: rank two bad places, at a cost every frame.
        const lines = lineCount ? lineCount(spot, Math.min(fewest, 6)) : 0;
        if (lines === 0) {
          fewest = 0;
          return spot;
        }
        if (lines < fewest) (fewest = lines), (pick = spot);
      }
      return pick;
    };
    //: **Never on a dot, never on a line, when there is any choice** (INBOX
    //: 693, the owner's decision: "labels never over dots or lines").
    //: Measured on the showcase notebook at the fit (graph692.js), 3 to 7
    //: names sat on another note's dot and 5 to 14 had a line through them.
    //: Two things gave way:
    //: - a landmark (one of the best-connected notes) was let sit on a dot (GRAPH_PLAN, decision of 2026-09-26,
    //:   measured on a 417-note map whose dense middle had no free place); the owner's newer decision ends the
    //:   waiver: a landmark with no place off every dot is left off at this zoom like any other name, and
    //:   zooming in gives it one. Room kept clear for a hub's name by the layout was tried twice and rejected (a
    //:   lane beside each hub, then a box under it): at the overview a name is about as wide as its cluster, so
    //:   clearing room for it pulled the clusters into streaks and the fit zoom from 0.77 to 0.48;
    //: - an ordinary name went to the place crossing the fewest lines; now a name that would sit on a line is
    //:   left off until the view gives it room (zoom in, or point at the note: its name is drawn on hover
    //:   whatever it covers). Names asked for by name and landmarks still take their least-crossed place, on
    //:   the plate that hides the line under it (`gcDrawLabels`), because an overview with no hub named is not clearer.
    //: **Spares behind the hubs** (L-graph-20 G7: 500 notes, 12 hubs asked for,
    //: 2 drawn). A hub in the dense middle has no free place; the overview
    //: queues more candidates than it wants and stops at `candCap` placed, so
    //: the best-connected notes that have room are named instead.
    //: **A crowd still names its hubs**: at rest the walk is made a second time when fewer than half the names
    //: asked for found a clean place (500 notes: 1 of 12), and there a hub takes the place crossing the fewest lines.
    const rounds = Number.isFinite(candCap) ? 2 : 1;
    const waits = (box, again) =>
      again
        ? !box.rest || at.cand + at.plated >= candCap / 2 || placed.some((spot) => spot.id === box.id)
        : box.cand && !box.force && at.cand >= candCap;
    const seat = (box, again) => {
      const spots = [box, ...(box.alts || []).map((spot) => ({ ...box, ...spot, alts: undefined }))];
      const clear = (spot) => !clashes(spot) && !coversDisc(spot) && !nearerOther(spot);
      if (box.force) {
        //: Asked for by name: drawn whatever it lands on, at the clearest
        //: place that covers no label and no dot if there is one.
        return best(spots, clear) || best(spots, (spot) => !clashes(spot) && !coversDisc(spot)) || gcClampBox(box, bounds);
      }
      const pick = box.rest ? seatAtRest(box, spots.slice(0, GC_REST_SPOTS), clear, again) : seatZoomed(box, spots, clear);
      if (pick) {
        if (box.cand) at.cand += 1;
        return pick;
      }
      //: On a phone's overview, while still under half are named, a landmark with none stands on its plate over the
      //: dots, clear of names (L-graph-68: 500 notes named none).
      const over = again && box.plated && best(spots, (spot) => !clashes(spot));
      if (over) at.plated += 1;
      return over ? { ...over, over: true } : null;
    };
    //: **At rest every name is clean or absent** (owner, 2026-12-22: names "over links and far from their dot", about
    //: ten grey leaders that read as links): right beside its own dot (`GC_REST_SPOTS`), on no line, or left for the
    //: zoom, the hover, the focus or the search; the next best connected with room is named instead. The leader a
    //: name could be led out on (L-general-170) is gone: it was the largest part of what made the map look busy.
    const seatAtRest = (box, spots, clear, again) => {
      const pick = best(spots, clear);
      return fewest === 0 || (again && (box.landmark || box.cand)) ? pick : null;
    };
    //: A landmark, or a spare under the cap (L-graph-65: else 0 names at k 1 on 2,000 notes), takes the least-crossed
    //: clear place, else the ring (`gcLabelRing`); any other name only a line-free place.
    //: A tree's name (set beside, `align` left) has the one place: led out, it piled names at the map's edges (L-graph-96).
    const seatZoomed = (box, spots, clear) => {
      const mark = box.landmark || box.cand;
      const pick = best(spots, clear) || (mark && box.align !== "left" ? best(gcLabelRing(box, own.get(box.id)), clear) : null);
      const crosses = () => box.cross && placed.length < Math.ceil(discs.length * GC_LABEL_ZOOM_SHARE);
      return mark || fewest === 0 || crosses() ? pick : null;
    };
    for (; at.i < items.length * rounds; at.i++) {
      if (slice && slice.pause()) return null;
      const box = items[at.i % items.length];
      const again = at.i >= items.length;
      if (waits(box, again)) continue;
      const spot = seat(box, again);
      if (spot) placed.push(spot);
    }
    return placed;
  }
  //: The places touching the dot: under it, above, right, left and the four corners (`gcLabelAlts` begins with these).
  const GC_REST_SPOTS = 8;
  const GC_RING_ANGLES = [90, 270, 0, 180, 45, 135, 315, 225];
  //: Places for a hub's name further out round its own dot `mine`, nearest first (L-general-88).
  function gcLabelRing(box, mine) {
    if (!mine) return [];
    const w = box.right - box.left;
    const h = box.bottom - box.top;
    const out = [];
    for (const gap of [2, h * 0.6, h * 1.4]) {
      for (const deg of GC_RING_ANGLES) {
        const a = (deg * Math.PI) / 180;
        const ux = Math.cos(a);
        const uy = Math.sin(a);
        const d = mine.r + gap + Math.abs(ux) * (w / 2) + Math.abs(uy) * (h / 2);
        const dx = mine.x + ux * d - (box.left + box.right) / 2;
        const dy = mine.y + uy * d - (box.top + box.bottom) / 2;
        out.push({ ...box, x: box.x + dx, y: box.y + dy, left: box.left + dx, right: box.right + dx, top: box.top + dy, bottom: box.bottom + dy, alts: undefined });
      }
    }
    return out;
  }

  //: A box moved the least it must to lie inside `bounds` (a name asked for by
  //: name, with nowhere clear to go, still reads whole at the canvas's edge).
  function gcClampBox(box, bounds) {
    if (!bounds) return box;
    const dx = Math.max(0, bounds.left - box.left) - Math.max(0, box.right - bounds.right);
    const dy = Math.max(0, bounds.top - box.top) - Math.max(0, box.bottom - bounds.bottom);
    if (!dx && !dy) return box;
    return { ...box, x: box.x + dx, y: box.y + dy, left: box.left + dx, right: box.right + dx, top: box.top + dy, bottom: box.bottom + dy };
  }

  //: **The drawn links as a grid of short segments**, for `gcPlaceLabels` to
  //: ask whether a name would sit on one. World units, so a zoom keeps it; it
  //: is rebuilt only when a position, the link set or the curve switch moved
  //: (the signature is one pass of additions over the dots, far cheaper than
  //: the rebuild it saves on every hover frame of a settled map). A curved
  //: link is cut into eight chords of its bow, a long straight one into
  //: pieces no longer than a cell, and each piece is filed under the cells its
  //: box touches.
  const GC_LINE_CELL = 48;

  function gcLineGrid(s, curved) {
    let sig = s.nodes.length * 7 + s.edges.length * 13 + (curved ? 1 : 0) + (s.tree?.map ? 2 : 0) + (s.timeCutoff || 0);
    for (const node of s.nodes) if (Number.isFinite(node.x)) sig += node.x * 1.618 + node.y;
    if (s.lineGrid && s.lineGrid.sig === sig) return s.lineGrid;
    const cells = new Map();
    const file = (ax, ay, bx, by) => {
      const x0 = Math.floor(Math.min(ax, bx) / GC_LINE_CELL);
      const x1 = Math.floor(Math.max(ax, bx) / GC_LINE_CELL);
      const y0 = Math.floor(Math.min(ay, by) / GC_LINE_CELL);
      const y1 = Math.floor(Math.max(ay, by) / GC_LINE_CELL);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const key = cx * 100003 + cy;
          let list = cells.get(key);
          if (!list) cells.set(key, (list = []));
          list.push(ax, ay, bx, by);
        }
      }
    };
    for (const edge of s.edges) {
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      if (!GC.gcVisibleAtTime(a, s) || !GC.gcVisibleAtTime(b, s)) continue;
      //: **On the Map of meaning a line between two groups keeps no name off** (L-graph-86): it is quiet, under a plate.
      if (s.tree?.map && edge.link_type !== "contradicts" && a._bridgeCat != null && b._bridgeCat != null && a._bridgeCat !== b._bridgeCat) continue;
      let px = a.x;
      let py = a.y;
      if (curved) {
        const c = gcBowPoint(a, b);
        //: Chords by length, not eight a link (W26: the build was 18 to 31 ms on
        //: 3,796 links, a long task by itself): a chord of a cell's length
        //: strays under a unit from the bow (sag <= 24 units, / n squared).
        const n = Math.min(8, Math.max(2, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / GC_LINE_CELL)));
        for (let i = 1; i <= n; i++) {
          const u = i / n;
          const x = (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * c.x + u * u * b.x;
          const y = (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * c.y + u * u * b.y;
          file(px, py, x, y);
          px = x;
          py = y;
        }
      } else {
        const n = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / GC_LINE_CELL));
        for (let i = 1; i <= n; i++) {
          const x = a.x + ((b.x - a.x) * i) / n;
          const y = a.y + ((b.y - a.y) * i) / n;
          file(px, py, x, y);
          px = x;
          py = y;
        }
      }
    }
    s.lineGrid = { sig, cells };
    return s.lineGrid;
  }

  //: How many filed segments pass through the box (a Liang-Barsky clip,
  //: written out so a frame of a few hundred labels allocates nothing),
  //: counting no further than `limit`: the caller only wants to know whether a
  //: place beats the best one so far. A segment filed under several cells
  //: counts once, in the cell where it enters the box (L-graph-36).
  function gcClipEdge(p, q, t) {
    if (p === 0) return q >= 0;
    const r = q / p;
    if (p < 0) {
      if (r > t[1]) return false;
      if (r > t[0]) t[0] = r;
    } else {
      if (r < t[0]) return false;
      if (r < t[1]) t[1] = r;
    }
    return true;
  }

  const gcClipT = [0, 1];

  function gcBoxLineCount(grid, box, limit = Infinity) {
    let count = 0;
    const x0 = Math.floor(box.left / GC_LINE_CELL);
    const x1 = Math.floor(box.right / GC_LINE_CELL);
    const y0 = Math.floor(box.top / GC_LINE_CELL);
    const y1 = Math.floor(box.bottom / GC_LINE_CELL);
    const t = gcClipT;
    for (let cx = x0; cx <= x1; cx++) {
      for (let cy = y0; cy <= y1; cy++) {
        const list = grid.cells.get(cx * 100003 + cy);
        if (!list) continue;
        for (let i = 0; i < list.length; i += 4) {
          const ax = list[i];
          const ay = list[i + 1];
          const dx = list[i + 2] - ax;
          const dy = list[i + 3] - ay;
          t[0] = 0;
          t[1] = 1;
          if (
            gcClipEdge(-dx, ax - box.left, t) &&
            gcClipEdge(dx, box.right - ax, t) &&
            gcClipEdge(-dy, ay - box.top, t) &&
            gcClipEdge(dy, box.bottom - ay, t) &&
            Math.floor((ax + dx * t[0]) / GC_LINE_CELL) === cx &&
            Math.floor((ay + dy * t[0]) / GC_LINE_CELL) === cy
          ) {
            count += 1;
            if (count >= limit) return count;
          }
        }
      }
    }
    return count;
  }

  //: Where a score pill goes on a line from the note in focus (`a`) to one of
  //: its matches (`b`): the first spot along the line, nearer the match than
  //: the middle so the number reads as belonging to that note, where the pill
  //: covers no label, no other pill and no dot. Measured first at the middle
  //: of every line: on a fitted 42-note map, six pills around one note piled
  //: onto each other and onto two labels, because lines to close matches are
  //: short. `t` is the fraction of the way from `a` to `b`. When nowhere is
  //: free the answer says so (`placed: false`) and the caller leaves that pill
  //: out rather than stacking it: every score is also in the note's tooltip
  //: (`gcTooltip`), which has room for all of them, and a pile of overlapping
  //: pills was the measured failure this exists to prevent (10 overlaps among
  //: six pills at the fitted zoom). Zooming in makes the room.
  const GC_PILL_STOPS = [0.62, 0.5, 0.74, 0.38, 0.84, 0.28];

  function gcPlacePill(a, b, w, h, boxes, discs) {
    const free = (box) => {
      for (const other of boxes) {
        if (box.left < other.right && box.right > other.left && box.top < other.bottom && box.bottom > other.top) {
          return false;
        }
      }
      for (const disc of discs) {
        const nx = Math.max(box.left, Math.min(disc.x, box.right));
        const ny = Math.max(box.top, Math.min(disc.y, box.bottom));
        if ((nx - disc.x) ** 2 + (ny - disc.y) ** 2 < disc.r * disc.r) return false;
      }
      return true;
    };
    const at = (stop) => {
      const x = a.x + (b.x - a.x) * stop;
      const y = a.y + (b.y - a.y) * stop;
      return { x, y, left: x - w / 2, right: x + w / 2, top: y - h / 2, bottom: y + h / 2 };
    };
    for (const stop of GC_PILL_STOPS) {
      const box = at(stop);
      if (free(box)) return { ...box, placed: true };
    }
    return { ...at(0.5), placed: false };
  }

  // GRAPH-SIM-END

  //: The Similarity cutoff slider (`#graph-similarity-min`, 55 to 95), as a
  //: score. Read from storage rather than the control so a pane beside a note,
  //: which has no slider, draws the same lines the tab does.
  function gcSimilarityCutoff() {
    let stored = null;
    try {
      stored = prefs.get("graph-similarity-min", null);
    } catch (error) {
      stored = null;
    }
    const value = Number(stored);
    if (!stored || !Number.isFinite(value)) return GC_SIM_FLOOR;
    return Math.max(GC_SIM_FLOOR, Math.min(0.95, value / 100));
  }

  const GC_EDGE_REASONED = { width: 1.4, alpha: 0.62, dash: null, colour: "accent" };

  const GC_EDGE_CONTRADICTS = { width: 2.2, alpha: 0.85, dash: [6, 4], colour: "error" };

  //: **Curved links are the default** (INBOX 443 (1), the owner: "the graph
  //: shape could look nicer"; the lines were straight). Read from the switch
  //: itself, like the labels, so what the menu shows and what is drawn cannot
  //: disagree (the owner: "it is showing curved links even when it is visibly
  //: off??"); the stored value only stands in for a pane, which has no switch,
  //: and a notebook that never touched it is on.
  function gcCurvedLinks(s = gcTab) {
    const box = s.size === "full" ? GC.gcEl("graph-curved") : null;
    return box ? box.checked : prefs.get("graph-curved", null) !== "0";
  }

  //: A quadratic curve bowed to one side by a seventh of its length (48px at
  //: most), the side chosen by the endpoints' ids so the same link bows the
  //: same way whichever end the simulation lists first, and a link that is
  //: drawn twice (both directions) lands on itself. Shared by the paint and the
  //: pointer's hit test, which has to find the line where it is drawn.
  //: Label backgrounds (the owner: "can we make the dark background behind the
  //: graph labels togglable??"): read like Arrows. **Off unless asked for** since 2026-12-22 (the owner, a second
  //: time about them: "looks really busy again"): a name at rest stands on no line now, so a box behind it hides
  //: nothing and is only one more shape. A choice already stored is kept.
  function gcLabelPlates(s = gcTab) {
    const box = s.size === "full" ? GC.gcEl("graph-label-plates") : null;
    return box ? box.checked : prefs.get("graph-label-plates", null) === "1";
  }

  //: Text fade (GRAPH_PLAN 514 (5)): the zoom past which a big map names every
  //: note, 2.6 at the left to 0.2 at the right, GC_LABEL_ZOOM at 50.
  function gcLabelZoom() {
    const v = Number(GC.gcEl("graph-label-fade")?.value ?? prefs.get("graph-label-fade", null) ?? 50);
    return 2.6 - 0.024 * (Number.isFinite(v) ? v : 50);
  }

  //: Link thickness: 0.4x at the left, 1x at 50, 2.2x at the right.
  function gcLinkWidth() {
    const v = Number(GC.gcEl("graph-link-width")?.value ?? prefs.get("graph-link-width", null) ?? 50);
    const at = Number.isFinite(v) ? v : 50;
    return at <= 50 ? 0.4 + (0.6 * at) / 50 : 1 + (1.2 * (at - 50)) / 50;
  }

  function gcArrows(s = gcTab) {
    const box = s.size === "full" ? GC.gcEl("graph-arrows") : null;
    return box ? box.checked : prefs.get("graph-arrows", null) === "1";
  }

  //: **A line between two categories is straight** (INBOX 693, the owner:
  //: "cross-cluster links drawn short, straight or one gentle bend ... no long
  //: arcs spanning the canvas"): while notes gather by category (`_cluster`,
  //: set in `renderGraphCanvas`), its bow is its midpoint, so every caller
  //: (paint, hover, hit test, the label pass's line grid) draws and finds it
  //: straight. The worker's `clearCurve` makes the same exception.
  //: `out` and `side` are the draw loop's (Brief 100: no allocation per edge per
  //: frame on a 2,000-note map): a scratch point written in place, and the side
  //: the edge keeps for its render. Every other caller gets a fresh point.
  function gcBowPoint(a, b, out = null, side = null) {
    const point = out || { x: 0, y: 0 };
    if (a._straight || a._hub || b._hub || (a._cluster != null && a._cluster !== b._cluster)) {
      point.x = (a.x + b.x) / 2;
      point.y = (a.y + b.y) / 2;
      return point;
    }
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const len = Math.hypot(dx, dy) || 1;
    const bow = Math.min(len * 0.14, 48) * (side || (String(a.id) < String(b.id) ? 1 : -1));
    point.x = (a.x + b.x) / 2 - (dy / len) * bow;
    point.y = (a.y + b.y) / 2 + (dx / len) * bow;
    return point;
  }

  //: An edge's look for one render (Brief 100): its recipe, its tint, its
  //: confidence and its quiet cross-cluster variant depend on the render's
  //: colours and similarity range, not on the frame, so they are worked out
  //: once per render (`s.epoch`) rather than spread into new objects for every
  //: edge on every frame of a hover fade. `_keys` holds each bucket key as it
  //: is first needed, so a frame builds no strings either.
  const gcBowScratch = { x: 0, y: 0 };

  function gcEdgeLook(edge, a, b, simLo, simHi, epoch) {
    edge._styleEpoch = epoch;
    edge._keys = [];
    edge._side = String(a.id) < String(b.id) ? 1 : -1;
    const similar = edge.kind === "similar" && typeof edge.score === "number";
    edge._similar = similar;
    let style = similar ? GC_SIMILAR_BANDS[gcSimilarityBand(edge.score, simLo, simHi)] : gcEdgeStyle(edge);
    //: Same colour at both ends: the line wears it (see GC_EDGE_TINTED).
    const tint =
      !similar && edge.link_type !== "contradicts" && GC_EDGE_TINTED[edge.kind] && a.colour && a.colour === b.colour
        ? a.colour
        : null;
    if (tint) style = { ...style, alpha: Math.max(style.alpha, GC_EDGE_TINTED[edge.kind]) };
    //: How sure, as thickness and strength (INBOX 693, the legend's second
    //: channel): a reason the app deduced (`reason_confidence`, 0 to 1)
    //: draws its link from 0.6x to 1.2x, so a guess reads lighter than a
    //: reason in someone's words, which keeps its full line.
    if (edge.kind === "link" && typeof edge.reason_confidence === "number") {
      const sure = 0.6 + 0.6 * Math.max(0, Math.min(1, edge.reason_confidence));
      style = { ...style, width: style.width * sure, alpha: Math.min(1, style.alpha * sure) };
    }
    edge._tint = tint;
    edge._style = style;
    //: Quiet between two categories in every Force shape (INBOX 1300 C41:
    //: bridges drew at 0.40 beside 0.55 inside a category, and a long one
    //: through a cluster read as part of it); Clusters' own rule is the same.
    edge._cross =
      edge.link_type !== "contradicts" &&
      ((a._cluster != null && a._cluster !== b._cluster) ||
        (a._bridgeCat != null && b._bridgeCat != null && a._bridgeCat !== b._bridgeCat));
    edge._quietStyle = edge._cross
      ? { ...style, width: style.width * GC_CROSS_WIDTH, alpha: style.alpha * GC_CROSS_ALPHA * (a._hub || b._hub ? GC_HUB_SPOKE_ALPHA : 1) }
      : style;
  }

  function gcEdgeStyle(edge) {
    if (edge.link_type === "contradicts") return GC_EDGE_CONTRADICTS;
    if (edge.kind === "link" && edge.reason) return GC_EDGE_REASONED;
    return GC_EDGE_STYLES[edge.kind] || GC_EDGE_STYLES.link;
  }

  // --- the surface, sized for the device ----------------------------------------

  //: DPR-aware sizing. A canvas has two sizes, the CSS box and the pixel
  //: buffer: and getting that wrong is the single most common way a canvas
  //: renderer ships blurry. The buffer is the box times the device pixel ratio,
  //: and every draw starts by scaling the context by the same number so the
  //: drawing code can go on thinking in CSS pixels.
  function gcResize(s = gcTab, rect = null) {
    if (!s.canvas) return false;
    const box = document.getElementById(s.boxId);
    //: `rect` is the observer entry's content box: the observer fires after
    //: other observers' writes, where `clientWidth` paid a style pass (9 to 31ms
    //: measured on 2,000 notes); the entry carries the size already.
    const cw = rect ? Math.round(rect.width) : box ? box.clientWidth : 0;
    const ch = rect ? Math.round(rect.height) : box ? box.clientHeight : 0;
    //: **A box with no size is folded, not small** (the owner, 2026-10-10: "I
    //: collapsed and opened the local map and the stuff disappeared??"). The
    //: local map's body collapses to nothing; this read that as the 800x540
    //: fallback, the observer framed the map for a box that size (k 0.48 to
    //: 1.16, the middle at 294,189 of a 226x176 canvas) and nothing put it back
    //: on the way open, so every note was off the canvas. A drawn map keeps
    //: the size it last had while its box is folded or hidden; the fallback is
    //: for a box never measured.
    if (box && s.dims.w && (!cw || !ch)) return false;
    const width = cw || 800;
    const height = ch || 540;
    const dpr = window.devicePixelRatio || 1;
    if (width === s.dims.w && height === s.dims.h && dpr === s.dpr) return false;
    s.dims = { w: width, h: height };
    //: Whether this size was read off a laid-out box, not the fallback for one
    //: never measured (a map drawn while its tab is hidden): the resize
    //: observer reframes a fallback-sized map at once instead of gliding.
    s.dimsReal = Boolean(cw && ch);
    s.dpr = dpr;
    s.canvas.width = Math.max(1, Math.round(width * dpr));
    s.canvas.height = Math.max(1, Math.round(height * dpr));
    s.canvas.style.width = `${width}px`;
    s.canvas.style.height = `${height}px`;
    //: graph.js's camera helpers (`fitGraphToView`, the zoom strip, the minimap)
    //: read the tab's size from `graphDims`. A pane must not move it under them.
    if (s.size === "full") graphDims = { w: width, h: height };
    return true;
  }

  function gcEnsureCanvas(s = gcTab) {
    if (s.canvas) return s.canvas;
    s.canvas = document.getElementById(s.canvasId);
    if (!s.canvas) return null;
    //: **Not `desynchronized`.** The performance pass (2026-09-27) turned it on
    //: and measured the settle on a software-rendered sandbox: 937 to 1,091ms
    //: of main thread a second down to 97 to 163, the copy of the canvas into
    //: each compositor frame skipped. On the owner's GPU window it painted the
    //: map's transparent background black, and it came back only while a menu
    //: over the map forced ordinary compositing (INBOX 430, with screenshots):
    //: a low-latency canvas is handed to the screen as an opaque overlay, so
    //: its alpha never meets the page behind it. A visible fault beats a CPU
    //: figure from a machine with no GPU, so it is off; the settle cost on a
    //: software-only machine is back to what it was.
    s.ctx = s.canvas.getContext("2d");
    s.transform = d3.zoomIdentity;
    gcResize(s);
    // The card resizes for reasons no `resize` event fires for: the sidebar
    // opening, the legend collapsing, fullscreen. A ResizeObserver is the only
    // thing that sees all of them (§5 Phase 1 asks for one by name).
    //: **A job in the one resize phase** (prefs.js `observeSize`, L-graph-89, L-general-543): an
    //: observer of its own ran after the phase's writes and `gcResize`'s, so the fit's box reads paid
    //: a layout (105 ms forced over a 1440 to 720 resize at 4x CPU on 500 notes). The fit's boxes are
    //: read in the read half (`gcFitRead`), before any write; the canvas is sized in the write half.
    if (!s.sizeJob) {
      s.sizeJob = {
        read: (entries) => {
          let own = entries?.find((entry) => entry.target.id === s.boxId);
          //: Only an overlay changed: the box's size is read here too, or `gcResize` read
          //: `clientWidth` after the phase's writes (13 to 25 ms forced over the resize run).
          //: `#graph-box` has no padding, so its client box is its content box.
          const box = own ? null : document.getElementById(s.boxId);
          if (box) own = { target: box, contentRect: { x: 0, y: 0, width: box.clientWidth, height: box.clientHeight } };
          s.fitRead = GC.gcFitRead(s, own);
          return { entries: entries || [], own };
        },
        write: ({ entries, own }) => {
          try {
            GC.gcSizeChanged(s, entries, own);
          } finally {
            s.fitRead = null;
          }
        },
      };
      const box = document.getElementById(s.boxId);
      if (box) observeSize(box, s.sizeJob);
      if (s.size === "full") for (const el of document.querySelectorAll(GC.GC_FIT_OVERLAYS.join(","))) observeSize(el, s.sizeJob);
    }
    GC.gcWireInteraction(s);
    return s.canvas;
  }

  // --- hovering a node -----------------------------------------------------------
  //: Asked for: "can you make graph nodes temporarily expand to fill their glow
  //: bubble when I hover over them or smth?? I feel like the graph nodes could
  //: look slightly nicer, cooler, more professional and more modern. visually".
  //:
  //: Every node is already drawn with a halo 6px outside its core, and until now
  //: the only thing hovering one changed was a ring around it. The dot now grows
  //: out to that halo and the halo steps a little further out and brightens, so
  //: the glow stays a glow around the node rather than something the node has
  //: swallowed.
  //:
  //: **Animated here rather than in CSS.** The SVG renderer could do this with a
  //: `:hover` rule; this one paints to a canvas, which has no elements to hover
  //: and no transitions. So the eased value is held as one number and the draw
  //: loop is asked for frames only while it is moving: `gcHoverFrom`/`gcHoverTo`
  //: name the node it is leaving and the node it is entering, and both are
  //: eased, so moving the pointer straight from one node to the next shrinks the
  //: first while the second grows instead of snapping.
  //:
  //: The cost is bounded by construction: at most two nodes are ever mid-ease,
  //: the animation is 140ms, and when nothing is easing `gcHoverEase` is exactly
  //: 1 and no frames are requested at all.
  //: **Toned down after the first version was shown.** The owner: "the halo
  //: growth on the nodes is a bit visually jarring tbh". It was the full 6, so
  //: the smallest nodes jumped 67% wider in 140ms while their halo pushed out
  //: another 3 and brightened by half again: three things moving at once, and
  //: the smaller the node the louder it read. Half the distance, half the light
  //: and a little longer to travel it keeps the gesture (the node comes forward
  //: under the pointer) without the pop.
  //: **A node is a sprite, not three arcs.** The owner on the flat discs with
  //: a halo ring: "the visual part of the main graph design needs a better
  //: look", and on a first attempt with a highlight dot: "makes it look like a
  //: bowling ball". So: one soft radial fill per node (a little lighter at the
  //: centre, the category colour at the edge, no dot), a one-pixel rim a shade
  //: darker than the fill so the disc has an edge against any background, and
  //: a glow outside it that is wide and faint for a hub and narrow for a leaf.
  //: Drawn once per colour and size into an offscreen canvas at the current
  //: zoom and pixel ratio, then `drawImage`d, which is what keeps a
  //: two-thousand-node map inside the frame budget: a radial gradient per node
  //: per frame would not be.
  const gcSpriteCache = new Map();

  function gcHexToRgb(colour) {
    const m = /^#([0-9a-f]{6})$/i.exec(String(colour || "").trim());
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  //: **The node itself** (Brief 100 (c), the owner: "improve the visual look
  //: of nodes (keep the glow the same). just change the nodes themnselves").
  //: Still flat in spirit (a gradient body read as "fake or too realistic", a
  //: highlight dot as "a bowling ball"): the category colour with the faintest
  //: shade across it, 8% lighter at the upper left to 8% deeper at the far
  //: edge, which gives the disc a surface without a light source, and a crisp
  //: one-pixel rim a quarter deeper in its own colour, so a dot on a dot or on
  //: a line keeps its edge. A colour that is not a hex code keeps the flat
  //: disc. The glow, drawn before this, is untouched.
  function gcMixRgb(rgb, toward, share) {
    return `rgb(${rgb.map((v) => Math.round(v + (toward - v) * share)).join(", ")})`;
  }

  //: **The rim must clear 3:1 on a light ground** (audit 1029 G12/G21): the
  //: automatic colours (Tableau, Set3) are 1.0 to 2.7 against the map's ground as
  //: a disc, so the thin edge is the part that reads, and a quarter deeper left
  //: the palest at 1.9. Half deeper puts the worst of the 22 at 3.8 (3.0 sampled off the painted sprite at 45%). A dark ground
  //: (or a card token this cannot read) keeps the quarter.
  function gcRimShare() {
    const ground = gcHexToRgb(GC.s.gcTokens.card);
    return ground && ground[0] * 0.299 + ground[1] * 0.587 + ground[2] * 0.114 > 160 ? 0.5 : 0.25;
  }

  function gcPaintCore(c, half, r, colour) {
    const rgb = gcHexToRgb(colour);
    c.beginPath();
    c.arc(half, half, r, 0, Math.PI * 2);
    if (!rgb || r < 3) {
      c.fillStyle = colour;
      c.fill();
      return;
    }
    const shade = c.createRadialGradient(half - r * 0.35, half - r * 0.35, 0, half, half, r);
    shade.addColorStop(0, gcMixRgb(rgb, 255, 0.08));
    shade.addColorStop(0.6, colour);
    shade.addColorStop(1, gcMixRgb(rgb, 0, 0.08));
    c.fillStyle = shade;
    c.fill();
    c.beginPath();
    c.arc(half, half, r - 0.5, 0, Math.PI * 2);
    c.lineWidth = 1;
    c.strokeStyle = gcMixRgb(rgb, 0, gcRimShare());
    c.stroke();
  }

  function gcNodeSprite(colour, radiusPx, hub) {
    const r = Math.max(2, Math.round(radiusPx));
    const { skin, card } = GC.s.gcTokens, key = `${colour}|${r}|${hub ? 1 : 0}|${card}|${skin}`;
    let sprite = gcSpriteCache.get(key);
    if (sprite) return sprite;
    if (gcSpriteCache.size > 600) gcSpriteCache.clear();
    //: Flat, like every other mark in the app (DESIGN.md: one fill, one edge,
    //: no rendered light): the category colour as a disc (shaded a breath by
    //: `gcPaintCore`, Brief 100 (c)), a ring in the
    //: card's own colour so a node reads clear of the links it sits on, and
    //: for a hub only, a soft bloom of its colour behind it. A gradient body
    //: was tried and read as "fake or too realistic"; a highlight dot as "a
    //: bowling ball". Neither belongs in an interface of flat glass.
    //: Every node glows a little (the owner: "I didnt mind the soft glow");
    //: a hub's glow is wider and a shade stronger, which is how a hub is told.
    //: **Calmer** (INBOX 443 (1)): the bloom reached 1.2 radii past a hub at
    //: 24% and 0.7 past a leaf at 16%, so on 30 dots the glows overlapped into a
    //: haze. Now 0.8 and 0.45 radii at 15% and 9%; a hub is still told by the
    //: wider, stronger one, and the hover lights the halo back up. A star's (L-graph-117) is its light, wider and brighter.
    const glow = skin === "sky" ? Math.round(r * (hub ? 1.6 : 1.1)) + 3 : hub ? Math.round(r * 0.8) + 3 : Math.round(r * 0.45) + 2;
    const ring = Math.max(1, Math.round(r * 0.18));
    const half = r + ring + glow + 1;
    const size = half * 2;
    const canvas = document.createElement("canvas");
    canvas.width = size;
    canvas.height = size;
    const c = canvas.getContext("2d");
    if (gcHexToRgb(colour)) {
      const bloom = c.createRadialGradient(half, half, r * 0.9, half, half, half);
      const rgb = gcHexToRgb(colour).join(", ");
      bloom.addColorStop(0, `rgba(${rgb}, ${skin === "sky" ? (hub ? 0.45 : 0.3) : hub ? 0.15 : 0.09})`);
      bloom.addColorStop(1, `rgba(${rgb}, 0)`);
      c.fillStyle = bloom;
      c.beginPath();
      c.arc(half, half, half, 0, Math.PI * 2);
      c.fill();
    }
    c.fillStyle = GC.s.gcTokens.card || "#ffffff";
    c.beginPath();
    c.arc(half, half, r + ring, 0, Math.PI * 2);
    c.fill();
    gcPaintCore(c, half, r, GC.gcSkinColour(colour, skin));
    sprite = { canvas, half };
    gcSpriteCache.set(key, sprite);
    return sprite;
  }

  // --- the hover and focus state (INBOX 1723) ------------------------------------
  //: The owner: "Im iffy about the blue ring that surrounds hovered over nodes
  //: in the graph ... it just feels a little out of place". It was a 3.5px
  //: accent stroke laid on the node's own edge (measured 4px of solid #78a8ff
  //: on dark), the one flat, heavy, off-palette mark on a map of soft glows and
  //: one-pixel rims.
  //:
  //: **Chosen: the node's own light, not a ring of ours.** Of the three
  //: directions (a halo plus hairline, a scale-up, the neighbourhood lighting
  //: while the rest dims), the last two were already here (`gcHoverGrow`,
  //: `GC_DIM_ALPHA`), so what was out of place was only the mark. A pointer
  //: hover is now a soft halo in the node's own colour, fading out over about
  //: half a radius, and a crisp 1.5px hairline 2px clear of the edge in that
  //: colour drawn toward the ink (lighter on dark, deeper on light), the way
  //: the app's controls answer a hover with a tint and a hairline rather than a
  //: border. A hover says "this one"; the hover card does the telling.
  //:
  //: **Focus stays an accent ring, offset** (WCAG 2.4.7): the keyboard's note,
  //: the open card's and the search's current hit keep `--accent`, now 2px and
  //: 3px clear of the node like every focus outline in the app
  //: (`outline-offset`), so it reads as focus rather than as a stroke on the
  //: dot, and measures over 3:1 against the map in both themes.
  //:
  //: **Cheap:** the halo is a sprite, one per colour, size and theme
  //: (`gcHoverMark.cache`), drawn at the node's base size and scaled with the
  //: ease, so an ease allocates nothing after its first frame; reduced motion
  //: lands `heat` at 1 at once (`gcHoverStep`).
  //:
  //: One shared name for all of it (`tests/test_global_scope_ratchet.py`: the
  //: 28 classic scripts share one scope, and its count only goes down).
  const gcHoverMark = {
    cache: new Map(),
    lineGap: 2, // px between the node's edge and the hairline
    lineW: 1.5, // px
    ringGap: 3, // px, the app's focus `outline-offset`
    ringW: 2, // px, the app's focus outline width

    sprite(colour, radiusPx) {
      const r = Math.max(2, Math.round(radiusPx));
      const key = `${colour}|${r}|${GC.s.gcTokens.card}|${GC.s.gcTokens.ink}`;
      let sprite = this.cache.get(key);
      if (sprite) return sprite;
      if (this.cache.size > 120) this.cache.clear();
      const rgb = gcHexToRgb(colour);
      const ink = gcHexToRgb(GC.s.gcTokens.ink);
      const half = r + Math.round(r * 0.55) + 8;
      const canvas = document.createElement("canvas");
      canvas.width = half * 2;
      canvas.height = half * 2;
      if (rgb) {
        const c = canvas.getContext("2d");
        const tint = rgb.join(", ");
        const g = c.createRadialGradient(half, half, r, half, half, half);
        g.addColorStop(0, `rgba(${tint}, 0.34)`);
        g.addColorStop(0.35, `rgba(${tint}, 0.14)`);
        g.addColorStop(1, `rgba(${tint}, 0)`);
        c.fillStyle = g;
        c.beginPath();
        c.arc(half, half, half, 0, Math.PI * 2);
        c.arc(half, half, r, 0, Math.PI * 2, true);
        c.fill("evenodd");
      }
      //: The hairline's colour: the node's own drawn 30% toward the ink, so it
      //: is the node's colour, crisp against either ground.
      const line = rgb && ink ? `rgb(${rgb.map((v, i) => Math.round(v + (ink[i] - v) * 0.3)).join(", ")})` : colour;
      sprite = { canvas, half, r, line };
      this.cache.set(key, sprite);
      return sprite;
    },

    //: One hovered node's halo and hairline at `alpha` (its heat times its
    //: lit-ness). A note that also holds the focus ring skips the hairline:
    //: two concentric lines would be the ring again.
    draw(ctx, node, alpha, k, pixelScale) {
      if (!(alpha > 0)) return;
      const rWorld = GC.gcDotR(node);
      const sprite = this.sprite(node.colour, node.r * pixelScale);
      const halfWorld = (sprite.half / pixelScale) * (rWorld / node.r);
      ctx.globalAlpha = alpha;
      ctx.drawImage(sprite.canvas, node.x - halfWorld, node.y - halfWorld, halfWorld * 2, halfWorld * 2);
      if (node._marked) return;
      ctx.strokeStyle = sprite.line;
      ctx.lineWidth = this.lineW / k;
      ctx.beginPath();
      ctx.arc(node.x, node.y, rWorld + (this.lineGap + this.lineW / 2) / k, 0, Math.PI * 2);
      ctx.stroke();
    },
  };

  Object.assign(GC, { GC_DIM_ALPHA, GC_DRAG_THRESHOLD_PX, GC_KIND_DASH, GC_LABEL_ALL_MAX, GC_LABEL_ALL_SMALL, GC_LABEL_FORCE_MAX, GC_LABEL_HUB_DEGREE, GC_LABEL_ITEMS_MAX, GC_LABEL_LANDMARKS, GC_LABEL_LANDMARK_HUBS, GC_LABEL_LANDMARK_SHARE, GC_LABEL_NARROW_CUT, GC_LABEL_NARROW_W, GC_LABEL_SPARE_FACTOR, GC_LABEL_ZOOM, GC_LOD_PX, GC_MAX_RADIUS, GC_MIN_DOT_PX, GC_SIMILAR_BANDS, GC_SIM_FLOOR, GC_SLOP_PX, gcArrows, gcAutoFitDone, gcBowPoint, gcBowScratch, gcBoxLineCount, gcCurvedLinks, gcEdgeLook, gcEdgeStyle, gcEnsureCanvas, gcHexToRgb, gcHoverMark, gcHubSpokeMin, gcIsNote, gcKeyboardId, gcLabelPlates, gcLabelZoom, gcLineGrid, gcLinkWidth, gcMaxDegree, gcNodeSprite, gcPlaceLabels, gcPlacePill, gcPruneSimilarity, gcRadius, gcReadTokens, gcResize, gcSetAutoFitDone, gcSetHovered, gcSimilarityCutoff, gcStill, gcSurface, gcTab, gcThemeChanged });
  Object.assign(window, { gcStill, gcTab, gcThemeChanged });
})();
