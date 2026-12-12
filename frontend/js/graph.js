// Tessellate: Graph view subsystem (extracted from app.js).
//
// This is the "Graph" tab: the Obsidian-style force-directed map, its
// alternate layouts (tree/radial/arc), path tracing between two notes,
// drag-to-link, cluster colouring, keyboard driving, the node-edit popup,
// and "grow the map" (§9, §41). D3 is vendored locally (frontend/vendor): 
// the offline rule allows no CDN.
//
// Loaded as a THIRD classic (non-module) <script> tag, BEFORE app.js: see
// index.html. That order is not arbitrary and not interchangeable with the
// whiteboard.js split that preceded this one: app.js's own top-level wiring
// (the "$(\"graph-similarity\").addEventListener(\"change\", renderGraph)"
// cluster, and half a dozen like it, popup close/save, new-note save, the
// resize handler) passes functions and reads `let`s defined below *as bare
// identifiers, evaluated the moment that line of app.js runs*, not inside a
// closure, not put off to a later event. In the original single file this
// worked regardless of position because function declarations hoist across
// the whole script; split into two <script> tags, each tag is its own
// hoisting scope, so if app.js ran first those lines would throw
// `ReferenceError: renderGraph is not defined` and: because that is
// synchronous top-level script code, abort the rest of app.js's own wiring
// partway through, not just the graph feature. So this file has to have
// already run before app.js reaches that code, meaning this script tag comes
// first. (whiteboard.js has no such bare top-level references into this
// file or into app.js, everything it calls across files happens inside a
// function body: which is why it could stay ordered after app.js.)
//
// This file's own top-level code needs only `document` (for the Escape-key
// handler that closes an open trace) and literal constants, nothing here
// needs app.js or whiteboard.js to have run first. It does need `d3` from
// /vendor/d3.v7.min.js, which the existing script order already guarantees.
//
// Everything else here calls back into app.js's shared helpers (`$`, `api`,
// `apiJson`, `toast`, `confirmDialog`, `switchTab`, `renderInlineMarkdown`,
// `loadEntries`, and more) the same way whiteboard.js does: at runtime,
// inside a function body, by which point every script has loaded.

// --- graph view (Wave E) ----------------------------------------------------------
// An Obsidian-style force-directed map. D3 is vendored locally
// (frontend/vendor): the offline rule allows no CDN.

let graphHiddenCategories = new Set(); // legend toggles (Wave M)
// Refs kept so the on-screen zoom buttons can drive the same behaviour as
// scroll-zoom, and hover-highlight can look up a node's neighbours.
let graphSvg = null;
let graphZoom = null;
let graphNodesRef = null;


// A saved view's node positions (GRAPH_PLAN Phase 5, INBOX 275's neighbour
// row), one render's worth. `graphApplyView` stashes `view.positions` here;
// the next `renderGraphCanvas()` (graph-canvas.js)
// its own `set()` calls trigger reads and clears it, and every render after
// that (the same `graphApplyView` call fires several more, one per control
// it restores: layout, colour, physics, entities...) just inherits the
// seeded positions forward through `prior`, the same as any other re-render
// already does. See that function's node-build step for the decision this
// exists to carry out: a restored arrangement holds, it does not re-settle.
let graphPendingViewPositions = null;
//: A no-op kept for the label tickbox's handler (wiring.js): the canvas draws
//: its names in the frame, so there is no label layer to catch up.
let graphCatchUpLabels = () => {};
let graphDims = { w: 0, h: 0 };
// Set once the camera has auto-framed the map for the tab's current visit,
// and cleared again by switchTab() on the next fresh entry, see the two
// uses below for why. `renderGraph()` alone can't tell "just opened the
// tab" from "a filter checkbox changed" apart; the caller has to say which.
let graphAutoFitDone = false;
let graphHoveredId = null; // node the pointer is over (spotlight its links)
let graphAdjacency = null; // Map<id, Set<neighbourId>>


// --- graph layouts (§9) -----------------------------------------------------------
//
// Asked for directly: "can you add different types of graph views… like tree
// graph diagrams and the like". A layout decides *where* a note goes; the
// styling is a separate question. Force is the default because it shows the
// links; the trees are here because most notebooks have far more filing than
// links, and a force graph of mostly-unlinked notes is a cloud of dots.
//
// The hierarchy is real data, not an invention: notebook → category → note,
// with a note's replies (`parent_id`, the train-of-thought threads) nested
// under the note they answer, so a thread reads as one branch.


// --- tracing a path between two notes (§9) -----------------------------------
//
// The question a graph answers better than any list, *how are these two
// related?*: and the one this view could not answer at all. Everything above
// shows you **that** notes connect; this shows you the route, and names each
// step: a link somebody made, a reply, or a tag the two share.
//
// The search itself is on the server (`entry/paths.py`, `GET /graph/path`) and
// is shared with the AI's `path_between` tool, deliberately: a picture and an
// answer that disagree about what is connected is worse than either alone.

//: The traced path, or null. `{ ids: [...], steps: [...] }`, ids in order, so
//: the drawing can look up consecutive pairs without re-deriving them.
let graphTrace = null;

//: **Every route between the two notes, best first, and which one is showing.**
//: Asked for directly: "allow for multiple paths to be displayed if they
//: exist." `/graph/path` now returns `routes: [...]` alongside the best one it
//: always returned, so `graphTrace` above keeps meaning "the route currently
//: being read" and nothing that already depended on it had to change.
//:
//: The map draws *all* of them at once, each in its own colour, with the
//: selected one solid and the rest ghosted, because the answer to "is that the
//: only way these connect?" is a picture, and switching between routes one at a
//: time never shows you that there are three.
let graphTraceRoutes = [];
let graphTraceIndex = 0;

// The two pickers, filled from whatever the map is currently showing. Rebuilt
// on every render because the map's contents change: and the selection is
// carried across, since a rebuild that silently forgets which notes you were
// asking about is a control that undoes your work.
let traceModeActive = false;
let traceFromNode = null;
let traceToNode = null;


// Escape leaves the mode. A mode you can only leave by finding the button
// that started it is a trap, and this one changes what clicking does.
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !traceModeActive) return;
  // Any *visible* overlay, not merely a present one, and `querySelectorAll`,
  // not `querySelector`. Nine `.modal-overlay` elements sit in the markup
  // permanently with `.hidden` on them, so asking for the first one matched a
  // hidden element every time and Escape appeared to do nothing; asking
  // whether *the first* is visible would then miss a dialog further down the
  // document. Escape belongs to whatever is on top of the trace panel.
  const overlays = [...document.querySelectorAll(".modal-overlay, .confirm-overlay")];
  if (overlays.some((el) => !el.classList.contains("hidden"))) return;
  setTracePanelOpen(false);
});

// --- Trace, redesigned (§41) ------------------------------------------------------
//
// Reported as "annoying and pretty much unusable", and it was, for one reason
// that made everything else about it worse: **the map did not respond.**
// `traceModeActive` was set and consulted nowhere, so picking the two ends
// meant using two `<select>` elements that listed every note in the notebook
// by its opening words. On any real notebook that is a scroll through hundreds
// of near-identical lines, to choose two notes that are visible on screen.
//
// It is a two-click mode now: turn Trace on, click a note, click another. The
// panel stops being a form and becomes a readout of where you are, which end
// you are choosing, what is chosen, and a way to swap or undo it. Escape
// leaves. The rules that make a mode bearable rather than a trap:
//
// - it always says what the next click will do (`renderTraceState`);
// - one click back: Undo removes the last end rather than resetting both;
// - Swap, because "actually, the other direction" is the commonest correction
//   and re-picking both to get it is the thing that made this infuriating;
// - clicking the same note twice is a no-op with a reason, not a silent
//   failure or a path from a note to itself.


// --- drag one note onto another to link them (§9) ----------------------------
//
// The map already had a link gesture, Link in the popup, then click the other
// note: which works and is two dialogs deep. Dropping one note on another is
// the gesture people try first, and it costs nothing to support: the drag
// behaviour is already there to move nodes about.
//
// The whole risk here is an *accidental* link, since every drag now ends over
// something or nothing. Three things answer that, and all three are needed:
// the target lights up while you are over it, the drop has to land on the
// note's own circle rather than near it, and the link that results is
// undoable from the toast.

//: How much of a miss still counts as a hit. Zero would demand pixel accuracy
//: on a moving target; the node's own radius plus this is the circle you are
//: actually aiming at.
//:
//: Raised from 6 after driving the gesture in a browser. A note is a 9px
//: circle, so six pixels of slop meant hitting a 15px target that is *drifting*
//:, dragging reheats the simulation, so everything else keeps moving while
//: you aim. Fourteen makes it a comfortable 23px and is still far short of the
//: nearest neighbour, so a drop in open space still links nothing.
//: The slop is the 14 in `graphNodeRadius(other) + 14` below (a constant of its own cost a shared-scope name).


// --- colouring by cluster (§9) -----------------------------------------------
//
// A layout says where a note goes; this says what its colour *means*. By
// category is the filing, which is what somebody decided to call it. By
// cluster is the structure: which notes can actually reach each other through
// links, replies and shared tags. The two are often nothing like each other,
// and that difference is the most useful thing the map can show.

//: The last structure fetched, so the legend and the stats line agree with the
//: colours without three round trips.
let graphStructure = null;


//: Legend toggles for the non-category rules, keyed "rule:value". Category
//: keeps its own set (graphHiddenCategories) because saved views already
//: store it under that name.
let graphHiddenKeys = new Set();

//: id -> group index, rebuilt on every render from the live search results.
let graphGroupOf = new Map();


let graphFocusModeId = null;
//: What the focus chip calls the note before its node has arrived (the card's own title, set where Focus is pressed).
let graphFocusNamed = null;


//: **The map's category colours.** Its own ordinal scale supplies the
//: automatic colour (a category's place in the sorted list, so the same
//: notebook always draws the same), and `categoryColour` (notes-list.js) puts the one
//: the person chose over it, so the legend, the nodes, the minimap and the
//: local map all agree with the dots in Notes. A colour chosen while the map
//: is on screen redraws it.
//:
//: **A calmer palette** (INBOX 493, the owner: "is there a way to make my
//: graphed notes look nicer??"). The automatic colours are Tableau's ten then
//: Set3, each taken to 78% of its saturation at the same hue and lightness,
//: so five clusters read as five families rather than five signals while
//: every dot keeps its contrast with the ground (lightness is untouched). A
//: colour the person chose is drawn as chosen, which is what keeps it the
//: same as its dot in Notes.
let graphCalmSchemeCache = null;
document.addEventListener("categorycolours", () => {
  if (!document.getElementById("tab-graph")?.classList.contains("hidden")) afterFrames(renderGraph);
});


// --- driving the graph from the keyboard ------------------------------------------
// The graph was the one tab that failed a keyboard-first test outright: every
// way of reaching a note was a mouse gesture, so the whole map, and the notes
// only reachable through it, was unusable without a pointer.
//
// A tab stop per node is not the answer; a big map would be hundreds of stops
// to get past. The map takes one stop, and inside it the arrow keys move to
// the nearest note in that direction, which is the way you already think about
// a map. Tab out again in one press.

let graphKeyboardId = null; // the note the keyboard is "on", or null


// Dim everything except nodes that match the search box AND (when hovering)
// the hovered note plus its direct neighbours; edges stay bright only when
// both ends survive. Search (Wave M) and hover-spotlight share one pass so
// they can't contradict each other.
// Set by "≈ Similar" to spotlight an explicit set of notes; cleared by the
// next search or refresh.
let graphHighlightIds = null;


//: Focusing the box paints the dimmed layer the search is drawn over, in an
//: idle moment, so the first key costs what the others do (about 250 ms at
//: 2,000 notes, once, otherwise paid inside the first keystroke).
$("graph-search").addEventListener("focus", () => {
  if (typeof gcTab === "undefined") return;
  const warm = () => {
    gcTab.warmDim = true;
    gcRequestDraw(gcTab, true);
  };
  if (window.requestIdleCallback) requestIdleCallback(warm, { timeout: 400 });
  else setTimeout(warm, 0);
});

// --- graph node popup: edit a note without leaving the map -------------------

let graphPopupId = null;
let graphPopupAnchor = null;
//: What the note said when it arrived. Save is a primary action and a primary
//: action that is always on screen stops meaning "do this": the panel is
//: opened to *read* a note far more often than to edit one (GRAPH_PLAN Phase
//: 6). Comparing against the loaded text, rather than listening for any
//: keystroke, means typing a word and deleting it again puts the button away.
let graphPopupClean = { content: "", tags: "" };


//: **The peek: what a line on the map is, where it was clicked** (the owner,
//: 2026-10-04: "I cant click on links to see their reason in the graph??").
//: A click on a link went straight to the panel below, a modal editor, and a
//: thread, a similarity or a map's line answered nothing. Now any of them
//: opens the popover shell (`.help-popover`, DESIGN.md's popover tier) at the
//: pointer: the kind, the reason and how sure the app is of it, the two
//: notes (each opens its own panel), and for a link, Edit reason (the panel)
//: and Remove. Escape, a press elsewhere or a redraw closes it.
let graphLinkPeek = null;


document.addEventListener(
  "keydown",
  (event) => {
    if (event.key !== "Escape" || !graphLinkPeek) return;
    event.preventDefault();
    event.stopPropagation();
    closeGraphLinkPeek();
    document.getElementById("graph-box")?.focus(); //: back on the map, not the page (L-graph-47)
  },
  true
);
document.addEventListener("pointerdown", (event) => {
  if (graphLinkPeek && !graphLinkPeek.panel.contains(event.target) && event.target.id !== "graph-canvas") closeGraphLinkPeek();
});


// Show a note's images in the popup, biggest reason being sketches.
//
// A sketch is stored as a note carrying the caption plus a PNG attachment, so
// on the map it is an ordinary node and the popup showed its caption and
// nothing else. There was no way to see the drawing from the graph at all, 
// "Open" only took you to the Notes tab, where you still had to find the card
// and click its thumbnail. Reported as "sketches don't open from the graph",
// and that is exactly right: the one thing the note is *about* was missing.
//: **And the same for everything that is not a picture.** Reported: "files and
//: attachments dont render in the timeline and popups." This popup and the
//: timeline's both filtered to `is_image` and dropped the rest, so a note
//: whose whole point is the PDF attached to it opened a popup with nothing in
//: it: no hint that anything was attached, which reads as the note having
//: lost the file. `fileCard` is the app's own control for an attached file
//: (the note cards, the chat transcript and the widgets all use it); this
//: surface was the one place a file did not appear at all.
//: **A note's pictures are in two places, and this used to look in one.**
//: Reported (INBOX 183, the owner): "the graph popups dont render images or
//: files", with a screenshot of a node panel for an image with nothing in it.
//: Reproduced before it was touched: a note carrying a real *attachment* drew
//: its thumbnail correctly (naturalWidth 2 on a 2x2 probe) and a note whose
//: picture is a library upload referenced from its own markdown drew nothing
//: at all, `#graph-popup-media` hidden with 0 children. Pasted, dropped and
//: AI-attached pictures all end up as `![alt](/media/...)` in the body and
//: there is no column that mirrors them (`noteAnyImage` in library.js says the
//: same thing about the other direction), so a panel that reads only
//: `entry.attachments` is blind to the commonest kind of image note there is.
//:
//: Only this app's own stored files: `ownFileLinks` (att-chip.js) is the one rule.


let graphPopupActionsEntry = null; // the note the row was last drawn for


$("graph-box")?.addEventListener("focusout", (event) => {
  if (!$("graph-box").contains(event.relatedTarget)) clearGraphKeyboardFocus();
});
$("graph-box")?.addEventListener("pointerdown", () => {
  if (graphKeyboardId !== null) clearGraphKeyboardFocus();
});


// --- grow the map: add a note as a new node ----------------------------------
// The graph stops being read-only here, you can extend your notebook from the
// map itself, and a note grown from an existing one is linked to it, so the
// new node appears already connected.

let graphNewLinkFrom = null; // note id the new one should link to, if any


// --- export as PNG (ROADMAP.md gap 3) --------------------------------------


// --- minimap + saved views (ROADMAP §85.4 items 7) ---------------------------

//
// Both exist for the same reason, named in the roadmap's own words: once a
// notebook is dense enough that the force layout stops being readable, there
// is "nothing to re-find a specific arrangement", no overview of where you
// are in the map, and no way to come back to a combination of filters that
// worked.

let graphMinimapProjection = null; // the last full paint's placement, reused by graphMinimapFrame

//: **The links, which the minimap did not draw at all** (INBOX 164: "the graph
//: minimap needs an upgrade"). Measured on a 172-note map: 172 dots, 0 edges.
//: A scatter of points says where the notes are; what makes one part of a graph
//: recognisable from another is what is joined to what, and that was the half
//: the overview left out. The note beside `graphMinimapPaint` saying the minimap
//: "has no edges" was a cost decision, and this is the cost: built once per
//: render rather than once per paint (a cooling layout paints every eighth
//: tick), drawn at a hard cap, and a line is two coordinates with no hit
//: testing, which is a different thing from the canvas's own edge pass.
//: The cap is the 600 in `edgeStride` below.
let graphMinimapPairs = null;
let graphMinimapPairsFrom = null; // the adjacency map those pairs were built from


//: **At most one paint a frame, and none nobody can see** (INBOX 424b).
//: The layout's ticks ask for a repaint (every eighth one, and every one the
//: worker sends while a node is dragged), and each paint used to rebuild the
//: whole overview: measured at 4x CPU, a 40-move node drag on a 400-note,
//: 1,200-link graph spent 1.56s in `graphMinimapPaint`, most of it
//: `createElementNS`, `setAttribute` and `replaceChildren` for about 1,000
//: elements whose count had not changed. Now the ticks queue a paint, the
//: frame runs it once, the paint moves the existing dots and lines rather
//: than making new ones, and a minimap that is switched off, on a tab that is
//: not showing, or in a window that is hidden is not painted at all: it is
//: marked stale and painted when it can be seen again.
let graphMinimapQueued = 0;
let graphMinimapStale = false;


//: The other half of the skip above: a paint that was passed over while the
//: window was hidden happens when it comes back. (A tab switch back to Graph
//: renders the map, which paints the minimap in full.)
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && graphMinimapStale) graphMinimapQueuePaint();
});


function initGraphMinimap() {
  const svg = document.getElementById("graph-minimap-svg");
  if (!svg || svg._wired) return;
  svg._wired = true;
  // Where in canvas coordinates a pointer event over the minimap is pointing.
  // Null whenever the map has not been painted yet (`_toCanvas` is set by
  // graphMinimapPaint) or the zoom behaviour is not up, which is every call
  // before the first render.
  const canvasPointFor = (event) => {
    if (!svg._toCanvas || !graphSvg || !graphZoom) return null;
    const rect = svg.getBoundingClientRect();
    return svg._toCanvas(
      ((event.clientX - rect.left) / rect.width) * GRAPH_MINIMAP_W,
      ((event.clientY - rect.top) / rect.height) * GRAPH_MINIMAP_H
    );
  };

  // Centre the map on a canvas point at a given scale. `animate` is off while
  // a drag is in flight: a 250ms transition per pointermove queues dozens of
  // overlapping tweens and the map lurches behind the cursor instead of
  // tracking it. A single click still animates, because a jump that teleports
  // loses you your bearings.
  const centreOn = (cx, cy, scale, animate) => {
    //: The minimap's own way of writing the transform, and it reads
    //: `graphDims` and a projected point, so it is guarded for the reason
    //: `fitGraphToView` is.
    if (!graphMinimapFinite(graphDims.w, graphDims.h, cx, cy, scale)) return;
    const target = d3.zoomIdentity
      .translate(graphDims.w / 2, graphDims.h / 2)
      .scale(scale)
      .translate(-cx, -cy);
    if (animate) graphGlide(graphSvg, graphZoom, "transform", [target], 250);
    else graphSvg.call(graphZoom.transform, target);
  };

  const jump = (event, animate = true) => {
    const point = canvasPointFor(event);
    if (!point) return;
    // Keep the zoom level, change only where it is centred, a click on the
    // minimap is for navigating. Zooming from here is the wheel, below.
    centreOn(point[0], point[1], d3.zoomTransform(graphSvg.node()).k, animate);
  };

  // Press and hold to scrub the map around, rather than clicking, looking,
  // clicking again. Pointer events (not mouse) so a finger on a tablet drags
  // the same way; pointer capture so leaving the little box mid-drag keeps
  // sending moves here instead of dropping the drag where the cursor left.
  let dragging = false;
  svg.addEventListener("pointerdown", (event) => {
    if (event.button !== undefined && event.button !== 0) return;
    if (!canvasPointFor(event)) return;
    dragging = true;
    svg.setPointerCapture?.(event.pointerId);
    svg.classList.add("graph-minimap-dragging");
    // The press itself centres, so a plain click still works, there is no
    // separate click listener any more, which is what stopped a click from
    // firing this and then a second, animated jump on mouseup.
    jump(event, true);
    event.preventDefault();
  });
  svg.addEventListener("pointermove", (event) => {
    if (!dragging) return;
    jump(event, false);
  });
  const endDrag = (event) => {
    if (!dragging) return;
    dragging = false;
    svg.releasePointerCapture?.(event.pointerId);
    svg.classList.remove("graph-minimap-dragging");
  };
  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", endDrag);

  // Wheel (and a trackpad pinch, which browsers deliver as a wheel event with
  // ctrlKey set) zooms about the point under the cursor, the same gesture the
  // main canvas already answers to. `passive: false` because preventDefault is
  // the whole point: without it the page scrolls behind the minimap.
  svg.addEventListener(
    "wheel",
    (event) => {
      const point = canvasPointFor(event);
      if (!point) return;
      event.preventDefault();
      const current = d3.zoomTransform(graphSvg.node());
      // deltaY is device-dependent (lines vs pixels vs a pinch's fine steps),
      // so only its sign is trusted; the step is ours.
      const factor = event.deltaY < 0 ? 1.2 : 1 / 1.2;
      const extent = graphZoom.scaleExtent ? graphZoom.scaleExtent() : [0.1, 8];
      const scale = Math.max(extent[0], Math.min(extent[1], current.k * factor));
      centreOn(point[0], point[1], scale, false);
    },
    { passive: false }
  );
  // One control for both "is it showing" and "where", see index.html on why
  // these were merged rather than sitting beside each other.
  //
  // Per-device workspace state, so localStorage beside `graph-layout` and the
  // saved views below, not preferences.
  const applyMinimapPosition = (choice) => {
    const box = document.getElementById("graph-minimap");
    if (!box) return;
    const chosen = GRAPH_MINIMAP_CORNERS.includes(choice) ? choice : "tl";
    for (const c of GRAPH_MINIMAP_CORNERS) box.classList.remove(`graph-minimap-${c}`);
    //: Choosing a corner is not, on its own, a claim that there is anything
    //: to show. This used to `toggle("hidden", chosen === "off")`, which
    //: un-hid the box unconditionally, and since it runs after the first
    //: render it put the empty box back on screen every time. `graphMinimapPaint`
    //: below has the last word: it hides the box again when there are no dots.
    if (chosen === "off") {
      box.classList.add("hidden");
    } else {
      box.classList.add(`graph-minimap-${chosen}`);
      box.classList.remove("hidden");
      graphMinimapPaint();
    }
    const picker = document.getElementById("graph-minimap-corner");
    if (picker) picker.value = chosen;
  };

  // Existing installs kept only "hidden or not" under an older key. Read it
  // once so nobody who had deliberately turned the minimap off has it come
  // back on after an update; the new key takes over from the first change.
  const storedCorner = prefs.get(GRAPH_MINIMAP_CORNER_KEY, null);
  const legacyHidden = prefs.get("graph-minimap-hidden", null) === "1";
  applyMinimapPosition(storedCorner || (legacyHidden ? "off" : "tl"));

  document.getElementById("graph-minimap-corner")?.addEventListener("change", (event) => {
    const choice = event.target.value;
    prefs.set(GRAPH_MINIMAP_CORNER_KEY, choice);
    applyMinimapPosition(choice);
  });

  //: **Two sizes** (GRAPH_PLAN Phase 6b, INBOX 78). 168x112 is a glance; on a
  //: dense notebook, or a large screen where a corner of the canvas costs
  //: nothing, it is too small to aim with, and the answer people reach for is
  //: to zoom the whole graph out instead, which is the opposite of what the
  //: minimap is for. The large size is the same picture at 1.5x: the box is
  //: scaled in CSS, the viewBox is untouched, and every measurement in here
  //: already divides by the element's own rendered width, so nothing about the
  //: projection or the drag has to know which size is on.
  //:
  //: In the dock menu beside Position rather than as a control on the map
  //: itself: the map is `aria-hidden` decoration that happens to be
  //: draggable, and a focusable button inside an aria-hidden box is a control
  //: no screen reader can reach.
  const applyMinimapSize = (choice) => {
    const box = document.getElementById("graph-minimap");
    if (!box) return;
    const chosen = choice === "lg" ? "lg" : "sm";
    box.classList.toggle("graph-minimap-lg", chosen === "lg");
    const picker = document.getElementById("graph-minimap-size");
    if (picker) picker.value = chosen;
  };
  applyMinimapSize(prefs.get(GRAPH_MINIMAP_SIZE_KEY, null));
  document.getElementById("graph-minimap-size")?.addEventListener("change", (event) => {
    const choice = event.target.value;
    prefs.set(GRAPH_MINIMAP_SIZE_KEY, choice);
    applyMinimapSize(choice);
  });
}

//: **The minimap folds to one button** (the owner: it sat over nodes). The fit
//: counts whichever box is showing as a panel (`GC_FIT_OVERLAYS`), folded or
//: not and faded or not, so nothing is framed under it and its fade cannot
//: change the frame.
//: Declared here, not with the other minimap keys in graph-minimap.js, so nothing in graph.js can reach it before it exists (a split once left a load-time read ahead of it).
const GRAPH_MINIMAP_FOLD_KEY = "graph-minimap-collapsed";
function wireMinimapFold() {
  const box = document.getElementById("graph-minimap");
  const button = document.getElementById("graph-minimap-toggle");
  if (!box || !button || button._wired) return;
  button._wired = true;
  const apply = (folded) => {
    box.classList.toggle("graph-minimap-folded", folded);
    button.setAttribute("aria-expanded", String(!folded));
    const label = folded ? "Show the minimap" : "Fold the minimap";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.firstElementChild.className = folded ? "ph ph-arrows-out-simple" : "ph ph-arrows-in-simple";
  };
  apply(prefs.get(GRAPH_MINIMAP_FOLD_KEY, null) === "1");
  button.addEventListener("click", () => {
    const folded = !box.classList.contains("graph-minimap-folded");
    prefs.set(GRAPH_MINIMAP_FOLD_KEY, folded ? "1" : "0");
    apply(folded);
  });
}

// --- saved views -------------------------------------------------------------
//
// A "view" is every control that changes *what the map shows and how*, plus
// where you were looking. Stored in localStorage rather than the database on
// purpose: these are per-device workspace state of the same kind as
// `graph-layout` and the sidebar widths already kept there (see
// MIRRORED_UI_EXTRAS in app.js), not notebook content that belongs in a
// backup.
const GRAPH_VIEWS_KEY = "graph-saved-views";

function graphSavedViews() {
  try {
    const parsed = prefs.json(GRAPH_VIEWS_KEY, []);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return []; // corrupt or hand-edited: an empty list beats a broken tab
  }
}

function graphCaptureView() {
  const transform = graphSvg ? d3.zoomTransform(graphSvg.node()) : null;
  return {
    layout: prefs.get("graph-layout", null) || "force",
    //: The Tessellation's Look rides with the layout it belongs to (INBOX 1744).
    tessLook: prefs.get("graph-tess-look", null) === "hexes" ? "hexes" : "cells",
    colour: prefs.get("graph-colour", null) || "",
    hiddenCategories: [...graphHiddenCategories],
    hiddenKeys: [...graphHiddenKeys],
    //: The link-kind chips (a view saved with Contradicts off came back with it on).
    hiddenLinkKinds: prefs.json("graph-hidden-link-kinds", []),
    groups: graphGroups(),
    // graph.md section 1: `#graph-physics` is the Physics *section*
    // (`.dock-menu-section`, index.html), not a checkbox -- it was never
    // anything a saved view could read `.checked` off, so every view stored
    // `physics: true` no matter what the sliders said. "Physics", to a
    // reader, means what Gravity and Spread are set to, so a view captures
    // those two directly now, the same values `renderGraph()` itself reads
    // out of localStorage (graph.js line ~1713).
    gravity: document.getElementById("graph-gravity")?.value ?? "50",
    spread: document.getElementById("graph-spread")?.value ?? "50",
    time: document.getElementById("graph-time-slider")?.value ?? null,
    // Same bug, two more controls: the ids below were never on the page
    // (the checkboxes are `#graph-entities`/`#graph-documents`; app.js binds
    // their "change" listener to those two ids, not to the ones this
    // function used to read), so a saved view's Entities/Documents state was
    // always the `?? false`
    // fallback, regardless of what was actually shown when it was saved.
    entities: document.getElementById("graph-entities")?.checked ?? false,
    documents: document.getElementById("graph-documents")?.checked ?? false,
    orphans: document.getElementById("graph-hide-orphans")?.checked ?? false,
    transform: transform ? { x: transform.x, y: transform.y, k: transform.k } : null,
    // GRAPH_PLAN Phase 5, "positions on a saved view" (INBOX 275's neighbour
    // row): the one thing a saved view used to lose. Every visible node's
    // current spot, force layout or not (a tree/radial/arc one is
    // recomputed deterministically on restore and never reads this back,
    // see `graphApplyView`/`renderGraphCanvas`, but capturing it uniformly
    // costs nothing and keeps this function from having to know the
    // layout). `graphNodesRef` is the live node array the canvas
    // draws from, so this is "what is actually on screen", not a stale copy.
    positions: Object.fromEntries(
      (graphNodesRef || [])
        .filter((n) => Number.isFinite(n.x) && Number.isFinite(n.y))
        .map((n) => [n.id, { x: n.x, y: n.y }])
    ),
  };
}

async function graphSaveCurrentView() {
  const name = (await promptDialog("Name this view", "", { confirmLabel: "Save view" })).trim();
  if (!name) return;
  const views = graphSavedViews().filter((v) => v.name !== name); // same name replaces
  views.push({ name, ...graphCaptureView() });
  prefs.set(GRAPH_VIEWS_KEY, JSON.stringify(views));
  renderGraphViews();
  toast(voiceLine("done", `Saved the view “${name}”`));
}

function graphApplyView(view) {
  const set = (id, value) => {
    const el = document.getElementById(id);
    if (!el || value === null || value === undefined) return;
    if (el.type === "checkbox") el.checked = Boolean(value);
    else el.value = value;
    el.dispatchEvent(new Event("change", { bubbles: true }));
  };
  // GRAPH_PLAN Phase 5, "positions on a saved view". The `set()` calls below
  // each dispatch a real "change" and several of them (layout, colour,
  // physics, entities, documents, orphans) independently call `renderGraph`,
  // which is async and guards itself against a stale call with its own
  // sequence number (`renderGraphCanvas`'s `s.renderSeq`): every render but
  // the *last one dispatched here that actually renders* bails before it
  // reaches the node-building step below, so setting this once, before any
  // of them fire, and letting the render consume-and-clear it, is race-free
  // without this function needing to know which `set()` call that will be.
  graphPendingViewPositions =
    view.positions && Object.keys(view.positions).length ? view.positions : null;
  //: Before the layout's change event, which lays the cells out with it.
  if (view.tessLook === "cells" || view.tessLook === "hexes") {
    prefs.set("graph-tess-look", view.tessLook);
    const look = $("graph-tess-look");
    if (look) look.value = view.tessLook;
  }
  prefs.set("graph-layout", view.layout);
  if (view.colour) prefs.set("graph-colour", view.colour);
  //: The layout is a list (INBOX 670; it was a radio group, which `set()` on
  //: its `<div>` wrote a `value` expando on and fired "change" from, so the
  //: map was right and the View menu still showed the old layout). The list
  //: is set by value among its own options, so a saved string that no option
  //: carries leaves it alone rather than blank.
  const layoutSelect = $("graph-layout");
  if (layoutSelect && [...layoutSelect.options].some((o) => o.value === view.layout)) {
    layoutSelect.value = view.layout;
    layoutSelect.dispatchEvent(new Event("change", { bubbles: true }));
  }
  set("graph-colour", view.colour);
  // Real controls, not the section div: `set()` dispatches "change" on each,
  // which is exactly what the gravity/spread listener (app.js, "Physics
  // sliders: persist, then rebuild the simulation with the new forces")
  // already listens for, so restoring a view re-persists and re-renders
  // through the same path dragging the slider does.
  set("graph-gravity", view.gravity);
  set("graph-spread", view.spread);
  set("graph-entities", view.entities);
  set("graph-documents", view.documents);
  set("graph-hide-orphans", view.orphans);
  set("graph-time-slider", view.time);
  graphHiddenCategories = new Set(view.hiddenCategories || []);
  graphHiddenKeys = new Set(view.hiddenKeys || []);
  //: Stored, then read back by `gcRenderFilterChips` on the render the changes above kick off.
  if (Array.isArray(view.hiddenLinkKinds)) prefs.set("graph-hidden-link-kinds", JSON.stringify(view.hiddenLinkKinds));
  if (Array.isArray(view.groups)) {
    prefs.set(GRAPH_GROUPS_KEY, JSON.stringify(view.groups));
    graphRenderGroups();
  }

  // The transform lands *after* the rebuild those change events kick off, 
  // restoring the pan/zoom first would only have it overwritten by the
  // auto-fit that runs when a fresh layout settles.
  setTimeout(() => {
    if (!view.transform || !graphSvg || !graphZoom) return;
    graphSvg.call(
      graphZoom.transform,
      d3.zoomIdentity.translate(view.transform.x, view.transform.y).scale(view.transform.k)
    );
    graphMinimapPaint();
  }, 400);
  toast(`Showing “${view.name}”.`);
}

function renderGraphViews() {
  const select = document.getElementById("graph-view-picker");
  if (!select) return;
  const views = graphSearch.mirrorViews(graphSavedViews());
  select.replaceChildren();
  const blank = document.createElement("option");
  blank.value = "";
  blank.textContent = views.length ? "Saved views…" : "No saved views";
  select.appendChild(blank);
  for (const view of views) {
    const option = document.createElement("option");
    option.value = view.name;
    option.textContent = view.name;
    select.appendChild(option);
  }
  select.disabled = !views.length;
  //: **A disabled control says why it is disabled.** Found by the vibecoded
  //: sweep (`scratchpad/ui-sweeps/vibecheck.js`), which counts exactly this:
  //: a greyed control with no title and no described-by leaves the reader
  //: with no way to find out what would turn it back on, which reads as the
  //: app being broken rather than as nothing having been saved yet.
  const why = "Save a view first: the Save this view row in this menu";
  select.title = views.length ? "Jump to a saved view" : why;
  const remove = document.getElementById("graph-view-delete");
  if (remove) {
    remove.disabled = !views.length;
    remove.title = views.length ? "Delete the view chosen above" : why;
  }
}

function initGraphViews() {
  const select = document.getElementById("graph-view-picker");
  if (!select || select._wired) return;
  select._wired = true;
  select.addEventListener("change", () => {
    const view = graphSavedViews().find((v) => v.name === select.value);
    if (view) graphApplyView(view);
  });
  initGraphGroups();
  document.getElementById("graph-view-save")?.addEventListener("click", graphSaveCurrentView);
  document.getElementById("graph-view-delete")?.addEventListener("click", async () => {
    const name = select.value;
    if (!name) {
      toast("Pick a view to delete first.");
      return;
    }
    if (!(await confirmDialog(`Delete the saved view “${name}”?`))) return;
    prefs.set(
      GRAPH_VIEWS_KEY,
      JSON.stringify(graphSavedViews().filter((v) => v.name !== name))
    );
    renderGraphViews();
    toast("View deleted.");
  });
  renderGraphViews();
}

//: Tidy spacing (INBOX 1529) is drawn on the first visit, beside Group by
//: category, not shipped in index.html (the boot element cap, test_boot_diet3).
(function graphTidyRow() {
  const group = $("graph-group")?.closest("label");
  if (!group || $("graph-tidy")) return;
  const row = document.createElement("label");
  row.className = group.className;
  row.title = "Dots move off the lines they would sit on; slower to settle on a large notebook";
  const name = document.createElement("span");
  name.textContent = "Tidy spacing";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.id = "graph-tidy";
  row.append(name, box);
  group.after(row);
})();

//: The remembered on-by-default switches, restored when graph.js loads: the
//: canvas renderer (the default) never ran the SVG render that used to do it,
//: so Curved links, Cluster glow and Label backgrounds came back on after a
//: reload while drawn from the box.
const GRAPH_STORED_SWITCHES = ["graph-curved", "graph-label-plates", "graph-nebula", "graph-length-score", "graph-group", "graph-card-on",
  "graph-focus-in", "graph-focus-out", "graph-focus-neighbours", "graph-pane-in", "graph-pane-out", "graph-pane-neighbours", "graph-autofit"];
//: Off by default, so stored "1" means on; and the sliders' stored values.
const GRAPH_STORED_OFF = ["graph-arrows", "graph-tidy"];
const GRAPH_STORED_SLIDERS = ["graph-label-fade", "graph-link-width", "graph-focus-depth", "graph-pane-depth"];
function graphRestoreSwitches() {
  for (const id of GRAPH_STORED_SWITCHES) {
    const box = $(id);
    if (box) box.checked = prefs.get(id, null) !== "0";
  }
  for (const id of GRAPH_STORED_OFF) if ($(id)) $(id).checked = prefs.get(id, null) === "1";
  for (const id of GRAPH_STORED_SLIDERS) {
    const stored = prefs.get(id, null);
    if ($(id) && stored !== null && Number.isFinite(Number(stored))) $(id).value = stored;
  }
}
graphRestoreSwitches();

//: The owner, 2026-10-26: views "need to better fit the user's screen and
//: readjust to fit when switching between views (maybe make that togglable
//: but on by default)". Off keeps the camera across a layout change or resize.
function graphAutoFitOn() {
  return prefs.get("graph-autofit", null) !== "0";
}
$("graph-autofit")?.addEventListener("change", (event) => {
  prefs.set("graph-autofit", event.target.checked ? "1" : "0");
  if (event.target.checked) gcAutoFitTurnedOn();
});
$("graph-arrows")?.addEventListener("change", (event) => {
  prefs.set("graph-arrows", event.target.checked ? "1" : "0");
  gcRequestDraw();
});
for (const id of ["graph-label-fade", "graph-link-width"]) {
  $(id)?.addEventListener("input", () => gcRequestDraw());
  $(id)?.addEventListener("change", (event) => {
    prefs.set(id, event.target.value);
    gcRequestDraw();
  });
}
for (const prefix of ["focus", "pane"]) {
  for (const id of ["depth", "in", "out", "neighbours"]) {
    $(`graph-${prefix}-${id}`)?.addEventListener("change", (event) => {
      const box = event.target;
      prefs.set(box.id, box.type === "checkbox" ? (box.checked ? "1" : "0") : box.value);
      if (prefix === "focus") {
        if (graphFocusModeId) renderGraph();
      } else if (typeof graphPaneRerender === "function") {
        graphPaneRerender();
      }
    });
  }
}

$("graph-card-on")?.addEventListener("change", (event) => {
  prefs.set("graph-card-on", event.target.checked ? "1" : "0");
  gcRequestDraw();
});
$("graph-label-plates")?.addEventListener("change", (event) => {
  prefs.set("graph-label-plates", event.target.checked ? "1" : "0");
  gcRequestDraw();
});

// INBOX 692: a new arrangement of the force layout, animated, then framed
// (`gcReshuffle`, graph-canvas.js). Wired here, in the graph's own bundle,
// beside the other Physics controls, so it can never be pressed before the
// function it calls has loaded.
$("graph-reshuffle")?.addEventListener("click", () => {
  if (!gcReshuffle()) toast("Reshuffle works on the force layout: pick Force under Layout first.");
});

//: Moved from wiring.js (2026-10-10, the boot script budget): see the note
//: left there.
// On-screen zoom controls drive the same d3 zoom behaviour as scroll/pinch.
//: **The map's head menus shut each other** (INBOX 796, the owner:
//: "dropdown menus in the graph dont close when another is opened causing a
//: visual clash and overlay for all 3 of these buttons"). The '?' and the
//: gear stop their click from reaching the page, so their own outside-click
//: close does not undo them, which also kept every other menu's
//: outside-click close from running. Caught on the way down, before either
//: handler runs: the others close, the one pressed then does what it does.
//: In the tab's own bundle: the boot scripts have no bytes left.
const GRAPH_HEAD_MENUS = "#graph-help-toggle, #graph-options-toggle, #graph-more-menu > summary";
function graphCloseOtherMenus(opener) {
  closeActionMenus();
  for (const entry of [...openHelpPopovers]) if (entry.trigger !== opener) entry.close();
  for (const menu of document.querySelectorAll("details.dock-menu[open]")) {
    if (!menu.contains(opener)) menu.open = false;
  }
  const panel = $("graph-options");
  if (panel && !panel.classList.contains("hidden") && !$("graph-options-toggle").contains(opener)) setGraphOptionsOpen(false);
}
document.addEventListener("click", (event) => {
  const opener = event.target.closest?.(GRAPH_HEAD_MENUS);
  if (opener) graphCloseOtherMenus(opener);
}, true);

function graphZoomBy(factor) {
  if (!graphZoom || !graphSvg) return;
  //: The zoom buttons move the camera as a gesture does: no settle fit or
  //: panel refit may take it back (INBOX 792).
  if (typeof gcTab !== "undefined" && gcTab.svg === graphSvg) gcTab.userZoomed = true;
  graphGlide(graphSvg, graphZoom, "scaleBy", [factor], 200);
}
//: **The zoom strip is one Tab stop** (audit 1031 G20: Tab from the map's box
//: walked zoom in, zoom out, fit and full screen, four stops, before the status
//: bar). The focused button is the stop; the arrows, Home and End move between
//: them, as a toolbar does (`wireToolbarRoving`, which the Library's editor
//: owns and this tab may not have loaded).
function graphZoomRoving(strip) {
  const buttons = [...strip.querySelectorAll("button")];
  const rove = (to) => buttons.forEach((button) => { button.tabIndex = button === to ? 0 : -1; });
  strip.setAttribute("role", "toolbar");
  strip.setAttribute("aria-orientation", "horizontal");
  rove(buttons[0]);
  strip.addEventListener("focusin", (event) => {
    if (buttons.includes(event.target)) rove(event.target);
  });
  strip.addEventListener("keydown", (event) => {
    const at = buttons.indexOf(event.target);
    const to = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
    if (at < 0 || to === undefined || !buttons[to]) return;
    event.preventDefault();
    buttons[to].focus();
  });
}
graphZoomRoving($("graph-zoom"));
//: **The same keys as the board** (L-world-class-351, `WB_ZOOM_KEYS`): Ctrl or
//: Cmd with + or = zooms in, with - out, with 0 fits, while the map is the tab
//: in view and nothing is being typed; the bare + - 0 on the focused map stay.
//: Capture phase, so the app zoom does not take the same key as well.
window.addEventListener("keydown", (event) => {
  if (!(event.ctrlKey || event.metaKey) || event.altKey || document.body.dataset.tab !== "graph") return;
  const run = { Equal: () => graphZoomBy(1.3), NumpadAdd: () => graphZoomBy(1.3), Minus: () => graphZoomBy(1 / 1.3), NumpadSubtract: () => graphZoomBy(1 / 1.3), Digit0: () => $("graph-zoom-fit").click(), Numpad0: () => $("graph-zoom-fit").click() }[event.code];
  const typing = event.target?.closest?.("input, textarea, select, [contenteditable=true], dialog[open]");
  if (!run || typing || document.querySelector("dialog[open]")) return;
  event.preventDefault();
  event.stopPropagation();
  run();
}, true);
$("graph-zoom-in").addEventListener("click", (event) => event.currentTarget.getAttribute("aria-disabled") !== "true" && graphZoomBy(1.3));
$("graph-zoom-out").addEventListener("click", (event) => event.currentTarget.getAttribute("aria-disabled") !== "true" && graphZoomBy(1 / 1.3));
$("graph-zoom-fit").addEventListener("click", () => {
  if (graphNodesRef && graphNodesRef.length) {
    fitGraphToView(graphSvg, graphZoom, graphNodesRef, graphDims.w, graphDims.h);
  }
});

function toggleGraphFullscreen() {
  const card = $("graph-card");
  if (card) {
    const isFull = card.classList.toggle("graph-fullscreen");
    // **Full screen hides the app chrome** (INBOX 29: "the top bar stays").
    // The card has covered the screen for a while, inset by one step and
    // fixed, but the top bar, the tab bar inside it and the status bar were
    // still laid out under it and still showing through that inset, so full
    // screen read as a card sitting on the app rather than as the map having
    // the screen. The class goes on <body> because the chrome is not inside
    // the card: what is hidden is listed in 02-chat-graph.css beside the
    // `.graph-fullscreen` rule itself.
    document.body.classList.toggle("graph-fullscreen-on", isFull);
    // The single zoom-cluster button now does both jobs a separate "Close
    // Full Screen" toolbar button used to split between them, asked for
    // directly: "move the close full screen button in the graph to be next
    // to the new graph button or smth so it isnt making an extra row." That
    // second button (`#graph-fullscreen-close`, toolbar) called this exact
    // same function and existed only because this one gave no sign it also
    // exits: so rather than relocate a redundant second button, this one
    // now says which of its two jobs it will do next.
    const fsBtn = $("graph-fullscreen");
    if (fsBtn) {
      fsBtn.title = isFull ? "Leave full screen (Esc)" : "Full screen (Esc to leave)";
      fsBtn.setAttribute("aria-label", isFull ? "Leave full screen" : "Full screen");
      fsBtn.setAttribute("aria-pressed", String(isFull));
      const icon = fsBtn.querySelector("i");
      if (icon) icon.className = isFull ? "ph ph-arrows-in" : "ph ph-arrows-out";
    }
    window.dispatchEvent(new Event('resize'));
    if (graphNodesRef && graphNodesRef.length) {
      setTimeout(() => {
        const box = $("graph-box");
        graphDims.w = box.clientWidth || 800;
        graphDims.h = box.clientHeight || 540;
        // The canvas resizes itself from its ResizeObserver; only the camera is refitted.
        if (isFull) {
          fitGraphToView(graphSvg, graphZoom, graphNodesRef, graphDims.w, graphDims.h);
        }
      }, 50);
    }
  }
}

$("graph-fullscreen")?.addEventListener("click", toggleGraphFullscreen);

// INBOX 693: the force layout's Shape (`gcShape`, the worker's `SHAPES`).
// Remembered; a change re-lays the map out from where every note stands, so
// the notes travel to the new shape rather than jumping to it.
(() => {
  const shape = $("graph-shape");
  if (!shape) return;
  // graph-canvas.js (and `gcShape`) loads after this file: an unknown value
  // leaves a select empty, so that is the test for one.
  shape.value = prefs.get("graph-shape", null) || "organic";
  if (!shape.value) shape.value = "organic";
  shape.addEventListener("change", () => {
    prefs.set("graph-shape", shape.value);
    graphHighlightIds = null;
    //: **A new shape is framed again once it settles** (L-graph-46: Clusters left
    //: 4 notes off screen, the fit having been done for the old shape). A camera
    //: the person moved (`userZoomed`) keeps where it is.
    if (!(typeof gcTab !== "undefined" && gcTab?.userZoomed)) graphAutoFitDone = false;
    renderGraph();
  });
})();

// Q31: the Tessellation view's Look. Remembered; a change re-lays the cells out.
(() => {
  const look = $("graph-tess-look");
  if (!look) return;
  look.value = prefs.get("graph-tess-look", null) === "hexes" ? "hexes" : "cells";
  look.addEventListener("change", () => {
    prefs.set("graph-tess-look", look.value);
    renderGraph();
  });
})();

$("graph-curved")?.addEventListener("change", (event) => {
  prefs.set("graph-curved", event.target.checked ? "1" : "0");
  //: The layout keeps dots clear of the lines as drawn (the worker's
  //: `clearanceForce`, INBOX 693), and a curve and a straight line pass
  //: different dots, so the forces hear about it and the map eases round.
  if (!gcTab.tree) gcPost({ type: "params", params: gcWorkerParams(gcTab), still: gcStill() });
  gcRequestDraw();
});

//: The cluster wash is on by default and remembered off (the owner: "the
//: nebulae could be a togglable feature??"); like Curved links it is a redraw.
$("graph-nebula")?.addEventListener("change", (event) => {
  prefs.set("graph-nebula", event.target.checked ? "1" : "0");
  gcRequestDraw();
});

//: Link length by similarity changes the forces, so it is a relayout rather
//: than a redraw (the owner: "distance based on similarity score or smth??").
$("graph-length-score")?.addEventListener("change", (event) => {
  prefs.set("graph-length-score", event.target.checked ? "1" : "0");
  renderGraph();
});
//: Tidy spacing changes the forces too (graph-worker.js `tidyOn`).
$("graph-tidy")?.addEventListener("change", (event) => {
  prefs.set("graph-tidy", event.target.checked ? "1" : "0");
  renderGraph();
});
//: Group by category changes the forces too (graph-worker.js `applyGrouping`).
$("graph-group")?.addEventListener("change", (event) => {
  prefs.set("graph-group", event.target.checked ? "1" : "0");
  renderGraph();
});

//: The Match strength row shows only while Similarity is on (INBOX 412): a
//: cutoff for lines that are not drawn is a control that does nothing. Its
//: value is remembered like the other Show settings and read by the render
//: (`gcSimilarityCutoff`), so a change is a relayout: fewer lines means
//: fewer springs, and the clusters should move apart when they go.
function graphSyncSimilarityRow() {
  const row = document.getElementById("graph-similarity-min-row");
  const box = document.getElementById("graph-similarity");
  if (row && box) row.classList.toggle("hidden", !box.checked);
  const slider = document.getElementById("graph-similarity-min");
  if (slider) {
    const value = Number(slider.value);
    slider.setAttribute(
      "aria-valuetext",
      value <= 55 ? "Each note's two closest matches" : `Matches of ${value}% and above`
    );
  }
}
(() => {
  const slider = document.getElementById("graph-similarity-min");
  if (!slider) return;
  let stored = null;
  try {
    stored = prefs.get("graph-similarity-min", null);
  } catch (error) {
    stored = null;
  }
  if (stored && Number.isFinite(Number(stored))) slider.value = stored;
  slider.addEventListener("input", graphSyncSimilarityRow);
  slider.addEventListener("change", () => {
    try {
      prefs.set("graph-similarity-min", slider.value);
    } catch (error) {
      /* A browser with storage refused still filters, it just forgets. */
    }
    renderGraph();
  });
  document.getElementById("graph-similarity")?.addEventListener("change", graphSyncSimilarityRow);
  graphSyncSimilarityRow();
})();

// --- reset to defaults ---------------------------------------------------------
//
// INBOX 412, the owner: "there is no reset the graph settings to default
// option either". Obsidian's graph has one in the corner of its settings box
// ("Restore default settings"); the app's own precedent is Settings >
// Appearance's "Reset to defaults" and the shortcuts' one, and a reset that
// can be taken back is `toastAction`'s Undo (DESIGN.md, the recipe index).
//
// **What a reset covers.** Every control that changes how the map is drawn:
// the layout and the colour rule (View menu), the physics, every Show switch,
// the similarity cutoff, the time filter, the minimap, and the categories or
// kinds hidden from the legend. **What it leaves alone:** groups and saved
// views, which are things somebody made and named rather than settings, and
// which folds of the panel are open, which is where the reader is rather
// than what the map looks like. `tests/test_graph_similarity.py` fails if a
// control is added to the panel's persisted set without joining this table.
//
// Values are what the markup and the readers default to: `graphLayout()`
// falls back to force, the colour select's first option is category, the
// sliders start at 50, the minimap at top left and small, and `"max"` puts
// the time slider at its "All time" end, which is a number only a render
// knows.
const GRAPH_DEFAULTS = {
  layout: "force",
  "graph-tess-look": "cells",
  "graph-colour": "category",
  "graph-size": "connections",
  "graph-gravity": "50",
  "graph-spread": "50",
  "graph-link-force": "50",
  "graph-similarity": false,
  "graph-similarity-min": "55",
  "graph-entities": false,
  "graph-documents": false,
  "graph-maps": false,
  "graph-tags": false,
  "graph-attachments": false,
  "graph-unresolved": false,
  "graph-arrows": false,
  "graph-autofit": true,
  "graph-label-fade": "50",
  "graph-link-width": "50",
  "graph-focus-depth": "2",
  "graph-focus-in": true,
  "graph-focus-out": true,
  "graph-focus-neighbours": true,
  "graph-hide-orphans": false,
  "graph-labels": true,
  "graph-curved": true,
  "graph-label-plates": true,
  "graph-card-on": true,
  "graph-nebula": true,
  "graph-length-score": true,
  "graph-group": true,
  "graph-tidy": false,
  "graph-time-slider": "max",
  "graph-minimap-corner": "tl",
  "graph-minimap-size": "sm",
  hiddenCategories: [],
  hiddenKeys: [],
  hiddenLinkKinds: [],
};

//: The same shape as `GRAPH_DEFAULTS`, read off the controls as they stand,
//: so Undo puts back exactly what the reset replaced.
function graphCaptureSettings() {
  const out = {};
  for (const [key, fallback] of Object.entries(GRAPH_DEFAULTS)) {
    if (key === "layout") {
      out.layout = graphLayout();
    } else if (key === "hiddenCategories") {
      out.hiddenCategories = [...graphHiddenCategories];
    } else if (key === "hiddenKeys") {
      out.hiddenKeys = [...graphHiddenKeys];
    } else if (key === "hiddenLinkKinds") {
      out.hiddenLinkKinds = prefs.json("graph-hidden-link-kinds", []);
    } else {
      const el = document.getElementById(key);
      if (!el) out[key] = fallback;
      else if (el.type === "checkbox") out[key] = el.checked;
      else if (key === "graph-time-slider") out[key] = Number(el.value) >= Number(el.max) ? "max" : el.value;
      else out[key] = el.value;
    }
  }
  return out;
}

function graphSettingsEqual(a, b) {
  return Object.keys(GRAPH_DEFAULTS).every(
    (key) => JSON.stringify(a[key]) === JSON.stringify(b[key])
  );
}

//: Every control is set the way a person would set it: its value, then the
//: event its own handler listens for, so each one persists and redraws
//: through the path it already has (the same move `graphApplyView` makes).
//: The redraws that pile up are cheap: `renderGraphCanvas` drops every
//: render but the last by its sequence number.
function graphApplySettings(settings) {
  const layout = $("graph-layout");
  if (layout && layout.value !== settings.layout && [...layout.options].some((o) => o.value === settings.layout)) {
    layout.value = settings.layout;
    layout.dispatchEvent(new Event("change", { bubbles: true }));
  }
  graphHiddenCategories = new Set(settings.hiddenCategories || []);
  graphHiddenKeys = new Set(settings.hiddenKeys || []);
  prefs.set("graph-hidden-link-kinds", JSON.stringify(settings.hiddenLinkKinds || []));
  for (const [key, value] of Object.entries(settings)) {
    if (key === "layout" || key === "hiddenCategories" || key === "hiddenKeys" || key === "hiddenLinkKinds") continue;
    const el = document.getElementById(key);
    if (!el) continue;
    if (el.type === "checkbox") {
      if (el.checked === Boolean(value)) continue;
      el.checked = Boolean(value);
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (key === "graph-time-slider") {
      // The time slider answers `input` (graph-canvas.js, `graphSyncTimeSlider`).
      el.value = value === "max" ? el.max : value;
      el.dispatchEvent(new Event("input", { bubbles: true }));
    } else if (String(el.value) !== String(value)) {
      el.value = value;
      el.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }
  graphSyncSimilarityRow();
  setGraphPhysicsEnabled(settings.layout);
  // One more, for the legend filters, which have no control of their own to
  // fire an event on.
  renderGraph();
}

//: Reset also lets go of every pinned note (K9, the owner: "resetting the
//: graph to defaults doesnt unstick stuck nodes, should it?"): a pin is a
//: layout the person made, and the Undo in the toast puts them back.
async function graphResetToDefaults() {
  const before = graphCaptureSettings();
  const pins = graphPinnedRows();
  if (graphSettingsEqual(before, GRAPH_DEFAULTS) && !pins.length) {
    toast("The map is already on its default settings.");
    return;
  }
  let released = pins;
  const reset = async () => {
    if (pins.length) released = (await graphUnpinAllNow().catch(() => null))?.rows || pins;
    graphApplySettings(GRAPH_DEFAULTS);
  };
  await reset();
  offerUndo(
    "Reset the map's settings",
    pins.length ? `Map settings reset, ${pins.length} pinned note${pins.length === 1 ? "" : "s"} released.` : "Map settings reset to defaults.",
    async () => {
      graphApplySettings(before);
      await graphRestorePins(released);
      toast("Map settings restored.");
    },
    reset
  );
}

document.getElementById("graph-options-reset")?.addEventListener("click", graphResetToDefaults);

//: (Moved from wiring.js: the helpers it calls live in this lazy bundle.)
// Direct instruction: "I want to be able to unroot and reset the graph to
// free float if I want with a button." One request releases every pinned
// node at once (routes_graph.py's unpin_all_nodes) rather than tracking
// each one down to double-click it individually; renderGraph() afterwards
// re-fetches from /graph, which is what actually clears fx/fy, the same
// path #graph-refresh already uses, so a freshly unpinned layout settles
// through the ordinary simulation rather than a special-cased one.
for (const id of ["graph-unpin-all", "graph-unpin-all-menu"]) document.getElementById(id)?.addEventListener("click", async (event) => {
  // The first rides the Physics fold's own `<summary>` (index.html), so a
  // press on it is also a press on the disclosure. `preventDefault` cancels
  // the summary's activation behaviour and nothing else: a `type="button"`
  // has no default action of its own to lose. The second is the ⋯ menu's.
  event.preventDefault();
  document.getElementById("graph-more-menu")?.removeAttribute("open");
  try {
    const { rows, count } = await graphUnpinAllNow();
    if (!count) return toast("Nothing was pinned.");
    offerUndo(
      "Unpinned every note",
      `${nounCount(count, "note")} released: the layout can move freely again.`,
      () => graphRestorePins(rows),
      () => graphUnpinAllNow()
    );
  } catch (error) {
    toast(error.message || voiceLine("failed", "unpin the graph"), true);
  }
});

// --- the graph's controls on a phone: one sheet (moved from wiring.js) -------------------------------
// UI_MODERNISATION_PLAN Phase 11 item 4, "the docks as one bottom sheet with
// the colour rule, groups and views". At 390 the Graph tab answers a question
// about the map in one of three places: the gear's floating panel (physics,
// what to show, time, groups, the minimap, suggest links), the View menu
// (layout, the colour rule, Trace, the legend) and the ⋯ menu (saved views,
// export). Each opens *over* the 362x653 map it is about, and the first of
// them covers 42% of it.
//
// One sheet instead, from the gear, holding all three in that order: what the
// map is, then what it shows, then what is saved. The same elements, moved in
// while it is open and put back on close, so every handler, every id and every
// saved preference is the one that was already there; nothing about this
// surface is built twice. Above 600 the gear opens its panel and the ⋯ is a
// menu.
//
// The two `<details>` are hidden by the stylesheet below 600 rather than
// emptied, because what is in them moves and comes back: an opener whose menu
// is somewhere else is an opener that opens nothing.

//: `#graph-options` moves as itself, keeping its class, so the rules written
//: for `.graph-options .dock-menu-section` still reach its sections inside
//: the sheet; the two menus' children move into a holder wearing the menu
//: list's own classes, for the same reason. What is deliberately left behind
//: is the folded arrange zone: below 1100 `foldDockArrange` parks the View
//: menu *inside* the ⋯ menu's list, so taking that list's children whole
//: would bring an emptied View menu into the sheet under the rows that came
//: out of it.
function graphControlsSheetParts() {
  const moreList = document.querySelector("#graph-more-menu .dock-menu-list");
  const options = $("graph-options");
  const groups = [];
  if (options) groups.push({ holder: "options", nodes: [options] });
  if (moreList) {
    groups.push({
      holder: "menu",
      nodes: [...moreList.children].filter(
        (el) => !el.classList.contains("dock-arrange") && !el.classList.contains("dock-arrange-label")
      ),
    });
  }
  return groups.filter((group) => group.nodes.length);
}

function openGraphControlsSheet(opener) {
  if (graphSheetClose) return;
  const groups = graphControlsSheetParts();
  if (!groups.length) return;
  // Where each node came from, taken before anything moves: a node's parent
  // and the sibling it sat in front of are what put it back exactly.
  const home = [];
  for (const group of groups) {
    for (const node of group.nodes) home.push({ node, parent: node.parentNode, next: node.nextSibling });
  }
  const panel = $("graph-options");
  const wasHidden = panel ? panel.classList.contains("hidden") : true;
  opener?.setAttribute("aria-expanded", "true");
  graphSheetClose = openSheet({
    label: "Map controls",
    name: "graph",
    returnFocus: opener,
    build: (card) => {
      const body = document.createElement("div");
      body.className = "graph-controls-body";
      for (const group of groups) {
        if (group.holder === "options") {
          for (const node of group.nodes) {
            node.classList.remove("hidden");
            body.appendChild(node);
          }
          continue;
        }
        const holder = document.createElement("div");
        holder.className = "doc-dock-menu-list dock-menu-list";
        for (const node of group.nodes) holder.appendChild(node);
        body.appendChild(holder);
      }
      card.appendChild(body);
    },
    onClose: () => {
      for (const spot of home) spot.parent.insertBefore(spot.node, spot.next);
      if (panel && wasHidden) panel.classList.add("hidden");
      graphSheetClose = null;
      opener?.setAttribute("aria-expanded", "false");
    },
  });
}

//: The graph tab's controls, wired when this file loads (the tab's first open), not from a boot script.
onSurface("graph", () => {
  //: **The concept-map door, in the tab people look for it in.** Reported: "the
  //: concept map feature is there in the graph but I have no clue how to use it,
  //: it isnt a labeled feature and is it even there actually??" It was real and
  //: it was three levels away -- Library, then a sub-tab called Boards & maps,
  //: then "+ Create", then "New concept map". This tab is already the map of
  //: your notes; the only difference is that this one is drawn for you. So the
  //: counterpart gets a labelled button here that lands on the maps themselves.
  //: Awaited: the sub-tab's handler is library.js's, fetched on the Library's
  //: first visit, and a press before it arrived landed on the All view
  //: (tests/test_new_document_opens_new.py).
  $("graph-concept-maps")?.addEventListener("click", async () => {
    await switchTab("library");
    document.querySelector('#library-subtabs button[data-target="library-view-whiteboard"]')?.click();
    // The sub-tab click can leave the last board open on the canvas; a button
    // called "Mind maps" has to arrive at the list of them.
    wbShowBoardsLanding();
  });
  $("graph-refresh").addEventListener("click", () => {
    graphHighlightIds = null; // a refresh clears any "similar notes" spotlight
    renderGraph();
  });
  $("graph-export-png")?.addEventListener("click", exportGraphPng);
  $("graph-similarity").addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));
  $("graph-entities")?.addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));
  $("graph-documents")?.addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));
  $("graph-maps")?.addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));
  $("graph-options-toggle").addEventListener("click", (event) => {
    // The click must not reach the document listener below, which would read
    // the panel it has just opened as a click outside it and close it again.
    event.stopPropagation();
    if (window.matchMedia(PHONE_TABS).matches) {
      if (graphSheetClose) graphSheetClose();
      else openGraphControlsSheet(event.currentTarget);
      return;
    }
    setGraphOptionsOpen($("graph-options").classList.contains("hidden"));
  });
  // Trace (§9), folded away the same way Options is (§37F): it is a mode you
  // step into to ask one question, not a strip worth drawing on every visit.
  // Closing it does not clear an active trace: the path stays drawn on the map
  // itself, the same as Options' sliders keep their values while hidden.
  $("graph-trace-toggle").addEventListener("click", () => {
    const open = $("graph-trace").classList.contains("hidden");
    setTracePanelOpen(open);
    if (open && !graphSheetClose) setGraphOptionsOpen(false);
  });
  $("graph-highlight-clear").addEventListener("click", () => {
    graphHighlightIds = null;
    applyGraphHighlight();
    toast("Highlight cleared.");
  });
  //: The trace strip's X leaves trace mode, strip and result both, the same
  //: as Escape: it used to be `clearTrace()`, which kept the mode on and only
  //: reset the two ends, under a tooltip that said it left (INBOX 421 d).
  $("graph-trace-clear").addEventListener("click", () => setTracePanelOpen(false));
  // The legend's own collapse: asked for twice: "the categories toggle line
  // needs to be collapsible or redesigned." A fixed row taken from the
  // canvas whether or not anyone reads it; collapsing it reclaims that row
  // entirely. Persisted like the graph's other view preferences
  // (graph-colour, right above) rather than reset every visit.
  (() => {
    const row = document.querySelector(".graph-legend-row");
    const toggle = $("graph-legend-toggle");
    if (!row || !toggle) return;
    const apply = (collapsed) => {
      row.classList.toggle("legend-collapsed", collapsed);
      toggle.setAttribute("aria-expanded", !collapsed);
      toggle.title = collapsed ? "Show the legend" : "Hide the legend";
      toggle.setAttribute("aria-label", toggle.title);
      // A menu item, not the bare caret it was when it sat in the strip: the
      // dock's View menu (Phase 8) names what each row does, and a row that is
      // only an arrow names nothing.
      setLabel(toggle, collapsed ? "ph:eye Show legend" : "ph:eye-slash Hide legend");
    };
    apply(prefs.get("graphLegendCollapsed", null) === "1");
    toggle.addEventListener("click", () => {
      const collapsed = !row.classList.contains("legend-collapsed");
      apply(collapsed);
      prefs.set("graphLegendCollapsed", collapsed ? "1" : "0");
    });
  })();
  // What the colours mean, remembered like the layout is, it is a property of
  // how you read your notebook, not of one visit.
  $("graph-colour").addEventListener("change", (event) => {
    prefs.set("graph-colour", event.target.value);
    renderGraph();
  });
  // What the sizes mean (INBOX 430), remembered the same way.
  $("graph-size").addEventListener("change", (event) => {
    prefs.set("graph-size", event.target.value);
    renderGraph();
  });
  $("graph-hide-orphans").addEventListener("change", renderGraph);
  // Labels toggle just flips a class, no need to rebuild the whole map.
  $("graph-labels").addEventListener("change", (e) => {
    $("graph-box").classList.toggle("graph-labels-hidden", !e.target.checked);
    // The canvas renderer reads the tickbox in its own draw (a label is drawn or
    // it is not: there is no layer to fade), so it needs one more frame.
    if (typeof gcRequestDraw === "function") gcRequestDraw();
    // The layer's positions are skipped while it is hidden (see graph.js's tick
    // handler: it is one <g> per note, transformed ~300 times a settle, and
    // moving something invisible is work nobody can see). A settled simulation
    // has no further ticks, so turning them back on has to reposition them here
    // or the names sit detached from their notes until something redraws.
    graphCatchUpLabels();
  });
  // Node popup: edit a note in place on the map.
  $("graph-popup-close").addEventListener("click", () => closeGraphPopup());
  $("graph-popup-save").addEventListener("click", () => saveGraphPopup());
  // "Open in Notes" now lives in the popup's action row (renderGraphPopupActions).
  // Clicking empty canvas dismisses the popups.
  $("graph-add-node").addEventListener("click", () => openGraphNewNote(null));
  $("graph-new-close").addEventListener("click", closeGraphNewNote);
  $("graph-new-save").addEventListener("click", saveGraphNewNote);
  $("graph-new-private").addEventListener("click", async (e) => (await ensureModule("quickNote")) && createNoteSafely.lock.flip(e.currentTarget));
  $("graph-new-content").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) saveGraphNewNote();
  });
});
