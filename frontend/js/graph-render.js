// graph-render.js: groups, render, keyboard focus and fit to view.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: Which notes each group paints, from the same search the Notes tab runs.
//: Resolved per render so a group is a rule, not a snapshot. A failed search
//: paints nothing rather than everything.
async function graphResolveGroups() {
  const groups = graphGroups();
  const map = new Map();
  await Promise.all(
    groups.map(async (group, index) => {
      const reply = await apiJson(`/graph/match?q=${encodeURIComponent(group.query)}`).catch(() => null);
      for (const id of reply?.ids || []) {
        if (typeof id === "number" && !map.has(id)) map.set(id, index);
      }
    })
  );
  graphGroupOf = map;
  return groups;
}

function graphRenderGroups() {
  const list = document.getElementById("graph-groups");
  if (!list) return;
  list.replaceChildren();
  const groups = graphGroups();
  if (!groups.length) {
    const empty = document.createElement("p");
    empty.className = "muted graph-groups-empty empty-line";
    empty.textContent = "No groups yet. Add a search and its notes take one colour.";
    list.appendChild(empty);
    return;
  }
  groups.forEach((group, index) => {
    const row = document.createElement("div");
    row.className = "graph-group-row";
    row.setAttribute("role", "listitem");
    const dot = document.createElement("span");
    dot.className = "legend-dot";
    dot.style.background = graphGroupColour(index);
    const name = document.createElement("span");
    name.className = "graph-group-name";
    name.textContent = group.query;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "ghost small icon-only";
    remove.title = `Remove the group “${group.query}”`;
    remove.setAttribute("aria-label", remove.title);
    setLabel(remove, "ph:x");
    remove.addEventListener("click", () => graphSetGroups(groups.filter((_, i) => i !== index)));
    row.append(dot, name, remove);
    list.appendChild(row);
  });
}

function initGraphGroups() {
  const add = document.getElementById("graph-group-add");
  const input = document.getElementById("graph-group-query");
  if (!add || !input || add._wired) return;
  add._wired = true;
  const submit = () => {
    const query = input.value.trim();
    if (!query) return;
    const groups = graphGroups();
    if (groups.some((g) => g.query.toLowerCase() === query.toLowerCase())) {
      toast("That group already exists.");
      return;
    }
    if (groups.length >= GRAPH_GROUP_COLOURS.length) {
      toast(`Up to ${GRAPH_GROUP_COLOURS.length} groups, so each keeps its own colour.`);
      return;
    }
    input.value = "";
    graphSetGroups([...groups, { query }]);
  };
  add.addEventListener("click", submit);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      submit();
    }
  });
  graphRenderGroups();
}

//: **A way back from "around one note"** (the owner at release: "I opened it
//: in the graph and now I cant reset the graph. this is a massive usability
//: and learnability issue"). The local map's expand button, and a node's
//: "Focus" action, narrow the graph to the notes within two links of one
//: note, and nothing on screen said so or undid it. This chip beside the
//: dock's count says what the graph is showing and "Show all" restores it.
//: **It names the note** (L-graph-32, the owner: "I cant even remember which note I focused on"): Around
//: "title", the whole title in the tooltip, a click on the name centres the note. Its dot wears the open
//: card's ring and its label (graph-canvas-frame.js `focusId`). This is the one way out: the dock's separate
//: Exit focus button is gone.
function graphFocusName() {
  const node = typeof gcTab !== "undefined" && gcTab.byId ? gcTab.byId.get(graphFocusModeId) : null;
  return node?.preview || (graphFocusNamed?.id === graphFocusModeId ? graphFocusNamed.title : "") || "";
}

function graphExitFocus() {
  graphFocusModeId = null;
  recordTabVisit("graph", null);
  graphSyncFocusChip();
  renderGraph();
  toast(voiceLine("done", "Left focus mode"));
}

function graphSyncFocusChip() {
  document.getElementById("graph-focus-section")?.classList.toggle("hidden", !graphFocusModeId);
  const stats = document.getElementById("graph-stats");
  if (!stats) return;
  let chip = document.getElementById("graph-focus-chip");
  if (!graphFocusModeId) {
    chip?.remove();
    return;
  }
  if (!chip) {
    chip = document.createElement("span");
    chip.id = "graph-focus-chip";
    chip.className = "graph-focus-chip";
    const name = document.createElement("button");
    name.type = "button";
    name.className = "ghost small graph-focus-name";
    name.addEventListener("click", () => {
      const node = typeof gcTab !== "undefined" && gcTab.byId ? gcTab.byId.get(graphFocusModeId) : null;
      if (node) graphPanToNode(node);
    });
    const exit = document.createElement("button");
    exit.type = "button";
    exit.id = "graph-focus-exit";
    exit.className = "ghost small";
    exit.title = "The graph is showing only the notes near one note (Focus, in the gear, sets how far). Show every note again.";
    const icon = document.createElement("i");
    icon.className = "ph ph-x ph-lead";
    icon.setAttribute("aria-hidden", "true");
    exit.append(icon, " Show all");
    exit.addEventListener("click", graphExitFocus);
    chip.append(name, exit);
    stats.after(chip);
  }
  const title = graphFocusName();
  const name = chip.querySelector(".graph-focus-name");
  const text = title ? `Around “${title}”` : "Around one note";
  if (name.textContent !== text) name.textContent = text;
  name.title = title ? `${title}. Centre the map on this note.` : "Centre the map on this note.";
}

function graphCalmScheme() {
  if (!graphCalmSchemeCache) {
    graphCalmSchemeCache = d3.schemeTableau10.concat(d3.schemeSet3).map((hex) => {
      const c = d3.hsl(hex);
      c.s *= 0.78;
      return c.formatHex();
    });
  }
  return graphCalmSchemeCache;
}

function graphCategoryScale(categories) {
  const scale = d3.scaleOrdinal(categories, graphCalmScheme());
  return (name) => categoryColour(name, scale(name));
}

async function renderGraph() {
  closeGraphLinkPeek();
  const canvas = document.getElementById("graph-canvas");
  if (!canvas) return;
  canvas.classList.remove("hidden");
  //: The first draw of a visit fades in once the layout has taken its first
  //: frames, instead of showing the nodes mid-shuffle (owner, 2026-10-12:
  //: "so it isnt so in your face"). A later redraw (a switch, a filter)
  //: keeps what is on screen.
  const first = !canvas.dataset.revealed;
  if (first) canvas.classList.add("graph-entering");
  try {
    return await renderGraphCanvas();
  } finally {
    if (first) {
      canvas.dataset.revealed = "1";
      setTimeout(() => canvas.classList.remove("graph-entering"), 60);
    }
  }
}

//: The local graph's query (GRAPH_PLAN 514 (1)): depth and the three
//: switches, stored per surface ("focus" in the gear, "pane" beside a note).
//: Boards ride the map's own Maps switch on both (L-graph-8).
function graphLocalQuery(prefix, depth) {
  const on = (id) => prefs.get(`graph-${prefix}-${id}`, null) !== "0";
  const stored = Number(prefs.get(`graph-${prefix}-depth`, null));
  const hops = stored >= 1 && stored <= 5 ? stored : depth;
  return `depth=${hops}&incoming=${on("in")}&outgoing=${on("out")}&neighbours=${on("neighbours")}&include_maps=${Boolean(document.getElementById("graph-maps")?.checked)}`;
}

//: What the map asks for, from the Show switches; focus mode asks for one
//: note's neighbourhood instead.
function graphEndpoint() {
  const on = (id) => Boolean(document.getElementById(id)?.checked);
  if (graphFocusModeId) {
    return `/graph/local/${graphFocusModeId}?${graphLocalQuery("focus", 2)}&similarity=${on("graph-similarity")}`;
  }
  const flags = [
    ["graph-similarity", "similarity"],
    ["graph-entities", "include_entities"],
    ["graph-documents", "include_documents"],
    ["graph-maps", "include_maps"],
    ["graph-tags", "include_tags"],
    ["graph-unresolved", "include_unresolved"],
    ["graph-attachments", "include_attachments"],
  ];
  //: `slim=1`: the payload without the defaults (`graphFill`, below).
  return `/graph?${["slim=1", ...flags.filter(([id]) => on(id)).map(([, flag]) => `${flag}=true`)].join("&")}`;
}

//: **The slim payload, filled back** (GRAPH_PLAN, a slimmer node). The map
//: asks `/graph` with `slim=1`, and a note node comes without each key at its
//: default (routes_graph.py, `_NOTE_DEFAULTS`) and a link without its three
//: nulls: 3,145 KB at 5,000 notes before. Put back here, on arrival, so
//: every reader after the fetch (the colour rules, the panel, the local
//: pane's hand-over, the saved views) sees the shape it always read. A
//: node that carries its keys (`/graph/local`, an entity, a tag) is left as
//: it came.
function graphFill(data) {
  for (const n of data?.nodes || []) {
    if (n.kind && n.kind !== "note") continue;
    n.kind ??= "note";
    n.note_type ??= null;
    n.graph_pin_x ??= null;
    n.graph_pin_y ??= null;
    n.parent_id ??= null;
    n.has_file ??= false;
    n.pinned ??= false;
    n.map_ids ??= [];
    n.tags ??= [];
    n.access_count ??= 0;
    n.edited_at ??= null;
    n.space_id ??= "default";
  }
  for (const e of data?.edges || []) {
    if (e.kind !== "link") continue;
    e.reason ??= null;
    e.reason_confidence ??= null;
    e.link_type ??= null;
    e.two_way ??= false;
  }
  return data;
}

function graphNodeById(id) {
  return (graphNodesRef || []).find((n) => n.id === id) || null;
}

// The nearest node roughly in `direction` from the current one. Scored by
// distance, penalised by how far off the axis it sits, so "right" prefers a
// node to the right over a nearer one that happens to be below.
function graphNeighbourInDirection(from, direction) {
  const vectors = { right: [1, 0], left: [-1, 0], up: [0, -1], down: [0, 1] };
  const [dirX, dirY] = vectors[direction] || vectors.right;
  let best = null;
  let bestScore = Infinity;
  for (const node of graphNodesRef || []) {
    if (node === from) continue;
    const dx = node.x - from.x;
    const dy = node.y - from.y;
    const along = dx * dirX + dy * dirY;
    if (along <= 0) continue; // behind us
    const across = Math.abs(dx * dirY - dy * dirX);
    const score = along + across * 2.5;
    if (score < bestScore) {
      bestScore = score;
      best = node;
    }
  }
  return best;
}

function focusGraphNode(node, { announceIt = true } = {}) {
  if (!node) return;
  graphKeyboardId = node.id;
  // Reuse the hover spotlight: keyboard focus and pointer hover mean the same
  // thing here, and two highlight systems would fight each other.
  graphHoveredId = node.id;
  applyGraphHighlight();
  // The canvas renderer rings `graphKeyboardId` in the same pass as the hover
  // ring, so moving the keyboard focus is one more frame.
  gcRequestDraw();
  //: **The camera follows the keyboard** (L-graph-39, WCAG 2.4.11): zoomed in,
  //: six of six arrow moves left the focused note off the canvas. The least
  //: pan that brings it a margin inside the edge, and none while it is in view.
  const t = graphSvg && graphZoom && Number.isFinite(node.x) ? d3.zoomTransform(graphSvg.node()) : null;
  if (t) {
    const m = 48;
    const inside = (v, size) => (v < m ? m - v : v > size - m ? size - m - v : 0);
    const dx = inside(node.x * t.k + t.x, graphDims.w);
    const dy = inside(node.y * t.k + t.y, graphDims.h);
    if (dx || dy) graphGlide(graphSvg, graphZoom, "translateBy", [dx / t.k, dy / t.k], 150);
  }
  if (announceIt) {
    const links = graphAdjacency?.get(node.id)?.size || 0;
    announce(
      `${node.preview}. ${node.category}. ` +
        `${nounCount(links, "connection")}. Press Enter to open.`
    );
  }
}

// The popup positions itself from a click's coordinates, so a keyboard open
// has to supply the equivalent point: where the node actually is on screen.
function graphNodeScreenPoint(node) {
  const box = document.getElementById("graph-box");
  const rect = box ? box.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
  // Read from the zoom behaviour rather than by parsing a `transform`
  // attribute off a `<g>`. The old version did the latter, which only ever
  // worked on the SVG renderer and quietly mis-parsed a transform d3 had
  // written as a matrix; `d3.zoomTransform` is the same number on either
  // renderer because both attach the same `d3.zoom` to their own element.
  const transform = graphSvg && graphSvg.node() ? d3.zoomTransform(graphSvg.node()) : null;
  const scale = transform ? transform.k : 1;
  const tx = transform ? transform.x : 0;
  const ty = transform ? transform.y : 0;
  return {
    clientX: rect.left + tx + node.x * scale,
    clientY: rect.top + ty + node.y * scale,
  };
}

//: Zoom and pan keys of the map box, split from initGraphKeyboard (js_size_seed); true when the key was handled.
function graphKeyboardZoomPan(event) {
  // Zoom and pan from the keyboard. Deliberately checked *before* the arrow
  // keys below, because Shift+arrow pans the view while a bare arrow moves
  // between notes: two different jobs on the same keys, which is the only
  // arrangement that leaves the plain arrows doing the thing this map is
  // mostly for. The characters are the ones every map on the web uses:
  // +/- to zoom, 0 to fit. `=` is listed with `+` because on a US layout
  // the plus is a shifted equals and nobody reaches for the shift.
  const zoomKeys = { "+": 1.3, "=": 1.3, "-": 1 / 1.3, _: 1 / 1.3 };
  if (Object.prototype.hasOwnProperty.call(zoomKeys, event.key) && graphSvg && graphZoom) {
    event.preventDefault();
    graphGlide(graphSvg, graphZoom, "scaleBy", [zoomKeys[event.key]], 200);
    announce(zoomKeys[event.key] > 1 ? "Zoomed in." : "Zoomed out.");
    return true;
  }
  if (event.key === "0" && graphNodesRef.length) {
    event.preventDefault();
    fitGraphToView(graphSvg, graphZoom, graphNodesRef, graphDims.w, graphDims.h);
    announce("Fitted the whole map to view.");
    return true;
  }
  const panBy = { ArrowRight: [-80, 0], ArrowLeft: [80, 0], ArrowUp: [0, 80], ArrowDown: [0, -80] };
  if (event.shiftKey && panBy[event.key] && graphSvg && graphZoom) {
    event.preventDefault();
    const [dx, dy] = panBy[event.key];
    // translateBy works in the transform's own (pre-scale) units, so a
    // fixed step would move a hair at high zoom and half the map at low.
    // Dividing by k keeps the movement a constant number of screen pixels.
    const k = d3.zoomTransform(graphSvg.node()).k || 1;
    graphGlide(graphSvg, graphZoom, "translateBy", [dx / k, dy / k], 150);
    return true;
  }
  return false;
}

function initGraphKeyboard() {
  const box = document.getElementById("graph-box");
  if (!box || box.dataset.keyboardReady) return;
  box.dataset.keyboardReady = "1";
  box.tabIndex = 0;
  box.setAttribute("role", "application");
  box.setAttribute(
    "aria-label",
    "Map of your notes. Arrow keys move between notes, Shift with an arrow " +
      "pans the view, plus and minus zoom, 0 fits the whole map, Enter opens " +
      "a note, Escape leaves the map."
  );

  box.addEventListener("focus", () => {
    if (!graphNodesRef?.length) return;
    // **A pan is not a request to select a note.** Reported: "sometimes when
    // I scroll and pan on the graph, a random single separated and unlinked
    // note will highlight itself and show its label". This box is
    // `tabIndex = 0`, so a press anywhere on the map focuses it, and this
    // listener then handed the keyboard to `graphNodesRef[0]`, an arbitrary
    // note, while `focusGraphNode` (below) deliberately sets the *hover* id
    // too: the canvas dims every non-neighbour to 20% and draws that one
    // note's label. Measured after a single pan drag on empty map:
    // activeElement=graph-box, hovered=1, graphKeyboardId=1, and node 1 is
    // simply the first in the payload.
    //
    // `:focus-visible` is the browser's own answer to "did this focus come
    // from the keyboard", which is exactly the question: a Tab into the map
    // should land on a note, a mouse press should not. It is checked here
    // rather than by tracking pointerdown ourselves because the browser
    // already knows about every route in (Tab, shift-Tab, a script focus
    // after a keyboard action, assistive tech) and a hand-rolled flag would
    // have to learn them one bug at a time.
    if (!box.matches(":focus-visible")) return;
    const current = graphNodeById(graphKeyboardId) || graphNodesRef[0];
    focusGraphNode(current);
  });
  box.addEventListener("blur", () => {
    graphHoveredId = null;
    applyGraphHighlight();
  });

  box.addEventListener("keydown", (event) => {
    // The map's own shortcuts (arrows to move between notes, Enter/Space to
    // open one, N to step through links, +/-/0 to zoom) live on this box
    // because it's the thing with `role="application"`, but the note popup
    // and the "Grow the map" form are both DOM descendants of it too, so
    // every keystroke typed into their textareas/inputs bubbles up here as
    // well. Reported: typing in a just-grown note wouldn't take input and
    // kept reopening the note it was grown from, that was Space/Enter, on
    // every keystroke, being read as "open the currently keyboard-selected
    // node" instead of being typed. Any real text field wins outright.
    const typingTarget =
      ["INPUT", "TEXTAREA", "SELECT"].includes(event.target?.tagName) ||
      event.target?.isContentEditable;
    if (typingTarget) return;
    //: A button inside a popup (Private, Add to map) keeps its own Space and Enter (INBOX 1736: the map ate them to open a note).
    if (event.target?.closest?.(".graph-popup")) return;
    if (!graphNodesRef?.length) return;
    const current = graphNodeById(graphKeyboardId) || graphNodesRef[0];

    if (graphKeyboardZoomPan(event)) return;

    //: INBOX 1744: C steps through the Map's and Tessellation's categories
    //: (Shift+C back), Enter selects the lit one's notes, Escape lets it go.
    const regions = gcTab.tree && gcTab.tree.treemap;
    if ((event.key === "c" || event.key === "C") && !event.ctrlKey && !event.metaKey && !event.altKey && regions && regions.length) {
      event.preventDefault();
      const at = regions.findIndex((r) => r.category === gcTab.kbCat);
      const next = regions[(at + (event.shiftKey ? -1 : 1) + regions.length) % regions.length];
      gcTab.kbCat = next.category;
      gcRequestDraw(gcTab, true);
      announce(`${next.category || "Unfiled"}, ${nounCount(next.count, "note")}. Enter selects them, Escape leaves.`);
      return;
    }
    if (gcTab.kbCat != null && (event.key === "Enter" || event.key === " " || event.key === "Escape")) {
      event.preventDefault();
      const category = gcTab.kbCat;
      gcTab.kbCat = null;
      if (event.key !== "Escape") gcCat.select(category, gcTab, event.shiftKey);
      else gcRequestDraw(gcTab, true);
      return;
    }
    if (gcTab.kbCat != null) {
      gcTab.kbCat = null;
      gcRequestDraw(gcTab, true);
    }
    const directions = {
      ArrowRight: "right",
      ArrowLeft: "left",
      ArrowUp: "up",
      ArrowDown: "down",
    };
    // Alt+arrow is the app-wide Back/Forward shortcut (app.js's own
    // DEFAULT_SHORTCUTS): without this check, this box's own bare-arrow
    // "move to the neighbour note" handler ran first (it's the keydown
    // target while the map has focus) and consumed the keystroke with its
    // own preventDefault() before the global handler had anything clean
    // left to act on, so Alt+Left silently moved the graph selection
    // instead of navigating back. Bare arrows still work exactly as before.
    if (directions[event.key] && !event.altKey) {
      event.preventDefault();
      const next = graphNeighbourInDirection(current, directions[event.key]);
      // No node that way is not an error, say so rather than silently
      // doing nothing, which reads as the keys not working.
      if (next) focusGraphNode(next);
      else announce("No note in that direction.");
      return;
    }
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      //: While Trace is on the key does what a click does: pick the note, or
      //: take it back when it is already an end.
      if (traceModeActive && !current.isGroup) {
        pickTraceEnd(current);
        return;
      }
      if (graphPopupShows(current)) closeGraphPopup(true);
      else openGraphPopup({ ...graphNodeScreenPoint(current), stopPropagation() {} }, current);
      return;
    }
    // Step through this note's own connections: the relationship the map is
    // actually for, which "nearest in a direction" doesn't follow.
    if (event.key === "n" || event.key === "N") {
      event.preventDefault();
      const linked = [...(graphAdjacency?.get(current.id) || [])];
      if (!linked.length) {
        announce("This note has no connections.");
        return;
      }
      const seen = graphNodeById(graphKeyboardId);
      const position = linked.indexOf(seen?.id);
      const nextId = linked[(position + 1) % linked.length];
      focusGraphNode(graphNodeById(nextId));
      return;
    }
    if (event.key === "Escape") {
      if (traceEscape()) {
        event.preventDefault();
        return;
      }
      if (!GraphCanvasKit.gcClearSelection(gcTab)) box.blur();
    }
  });
}

//: **A fit fills the free part of the map** (INBOX 775, the owner: "it
//: didnt zoom in or fit to my screen?? I pressed the fit button and it didnt
//: do much"). The margin was 9% of the short side on every edge, and the
//: overlays (the dock, the legend, the minimap, the zoom strip) sat inside
//: it or over the notes; measured on 34 notes at 1440x900, the dots spanned
//: 0.80 of the height. The overlays are now kept clear as insets
//: (`gcFitInsets`), and the margin inside what is left is 1.5%.
const GRAPH_FIT_MARGIN = 0.015;

//: How far a fit zooms in at most. A map of three notes reaches it; past it
//: a dot is a disc the size of a button.
const GRAPH_FIT_MAX_ZOOM = 2.5;

//: Room for a name beside a dot, in screen pixels, before the drawn names
//: are measured (`gcBalanceFit`): names keep their size under a zoom.
const GRAPH_FIT_NAME_PX = 18;

//: The most of the free width or height the names' overhang may take on one
//: side. Names are kept on the canvas where they are placed (`gcClampBox`),
//: so past this a long name is moved in rather than the map shrunk for it:
//: on a 390 phone, three names 190px wide had the balance pass zoom 34 notes
//: from k 0.72 down to 0.28, a third of the width.
const GRAPH_FIT_OVER_SHARE = 0.08;

//: The camera that puts `box` (world units: minX, maxX, minY, maxY) in the
//: middle of the free part of a `width` x `height` map. `insets` are the
//: overlays' depth on each edge and `over` the drawing's overhang past the
//: box (names), both in screen pixels, so neither scales with the zoom. The
//: floor is the fix for "zooms out like crazy": no single outlier can push
//: the whole map below a still-readable scale.
function graphFitFrame(box, width, height, insets = null, over = null) {
  const edge = (o, side) => (o && Number.isFinite(o[side]) ? Math.max(0, o[side]) : 0);
  const freeW = Math.max(1, width - edge(insets, "left") - edge(insets, "right"));
  const freeH = Math.max(1, height - edge(insets, "top") - edge(insets, "bottom"));
  const hang = (side) => Math.min(edge(over, side), GRAPH_FIT_OVER_SHARE * (side === "left" || side === "right" ? freeW : freeH));
  const margin = Math.min(freeW, freeH) * GRAPH_FIT_MARGIN;
  const spanX = Math.max(box.maxX - box.minX, 1);
  const spanY = Math.max(box.maxY - box.minY, 1);
  const raw = Math.min(
    (freeW - 2 * margin - hang("left") - hang("right")) / spanX,
    (freeH - 2 * margin - hang("top") - hang("bottom")) / spanY
  );
  const k = Math.max(0.25, Math.min(GRAPH_FIT_MAX_ZOOM, raw));
  const cx = edge(insets, "left") + freeW / 2;
  const cy = edge(insets, "top") + freeH / 2;
  return {
    k,
    x: cx - ((box.minX + box.maxX) * k + hang("right") - hang("left")) / 2,
    y: cy - ((box.minY + box.maxY) * k + hang("bottom") - hang("top")) / 2,
  };
}

// Zoom/pan so every node fits with a margin (Wave N).
function fitGraphToView(svg, zoomBehavior, nodes, width, height, instant = false) {
  if (!nodes.length) return;
  //: The minimap's box is drawn from where the notes stood at its last paint
  //: (throttled while a layout moves). A fit after a reshuffle or a settle
  //: repaints it, so its viewport rectangle is measured against these notes.
  graphMinimapQueuePaint();
  //: **A computed layout fits the way it first opened** (the owner,
  //: 2026-11-11, Tessellation: the fit "is too zoomed in and cuts off at the
  //: edges"). The button, 0 and the menu framed the dots, so a treemap's or a
  //: tessellation's headers and outer cells fell off the view; the whole map
  //: goes through `frameTree` and its rectangles. A subset (a group) still
  //: frames its own dots.
  const whole = typeof gcTab !== "undefined" && gcTab.svg === svg ? gcTab : null;
  if (whole?.tree && nodes.length >= whole.nodes.length) {
    frameTree(svg, zoomBehavior, gcTreeFrameNodes(whole.tree, whole.nodes), width, height, whole.tree.radial, whole.tree.arc, instant);
    return;
  }
  // Reported: fit-to-view "zooms out like crazy so you only see the generic
  // cluster blobs". It bounded only the node *centres*, and its scale had no
  // floor (`graphFitFrame` has one). The box is each dot's own extent; a
  // name's room is in screen pixels (`GRAPH_FIT_NAME_PX`), and the tab's
  // canvas then balances on the names it actually drew (`gcBalanceFit`).
  const box = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
  for (const n of nodes) {
    const r = graphNodeRadius(n);
    box.minX = Math.min(box.minX, n.x - r);
    box.maxX = Math.max(box.maxX, n.x + r);
    box.minY = Math.min(box.minY, n.y - r);
    box.maxY = Math.max(box.maxY, n.y + r);
  }
  //: The Arc layout is one line of dots with its arcs rising above it, and the
  //: arcs are not nodes, so the box was a strip and the line sat mid-screen
  //: with the arcs cut off the top (owner, 2026-10-12: "it needs to fit a lot
  //: lower on the screen"). The widest arc stands about a third of the line's
  //: length over it; frame that too, so the line settles low and the arcs fit.
  if (graphLayout() === "arc" && nodes.length === (typeof gcTab !== "undefined" && gcTab.nodes ? gcTab.nodes.length : nodes.length)) {
    box.minY -= arcRise(typeof gcTab !== "undefined" ? gcTab.tree?.links : null, (box.maxX - box.minX) * 0.32);
  }
  const tab = typeof gcTab !== "undefined" && gcTab.svg === svg;
  //: Fitted to the whole map is a view a panel may refit (`gcRefitForPanels`);
  //: framed on some of it (a topic) is a place the person was taken to.
  if (tab) gcTab.userZoomed = nodes.length !== gcTab.nodes.length;
  const name = GRAPH_FIT_NAME_PX;
  const fit = graphFitFrame(box, width, height, tab ? gcFitInsets(gcTab) : null, { left: name, right: name, top: name, bottom: name });
  const scale = fit.k;
  const tx = fit.x;
  const ty = fit.y;
  //: **A transform is never built out of a number that is not one.** This is
  //: the app's own producer of the zoom transform, and d3 stores what it is
  //: handed: one NaN here becomes a NaN `k`, `x` and `y` on the node, and
  //: every later reader of it (the minimap's viewport rectangle, the zoom
  //: strip, a saved view) reads NaN out again, for as long as the person
  //: stays on the tab. `Math.max(0.25, Math.min(2.5, NaN))` is NaN, so the
  //: clamps in `graphFitFrame` are not the guard they look like: `Math.min` and
  //: `Math.max` propagate NaN rather than clamping it away, which is how an
  //: undefined width or a node with no position reaches this line looking
  //: clamped. Skipping the fit leaves the camera where it is, which is what
  //: a fit that cannot be computed should do.
  if (!graphMinimapFinite(tx, ty, scale)) return;
  //: The glide to the fitted view is travel, so a reader who asked for less
  //: motion gets the framed map at once (INBOX 443 (1)): the fit lands twice
  //: while a layout settles, and two half-second pans are the most movement
  //: this tab makes on its own.
  const framed = d3.zoomIdentity.translate(tx, ty).scale(scale);
  //: Instant is applied now (see `frameTree`): a zero-length transition
  //: still lands a frame late.
  //: The tab's canvas then balances the fit on what it actually drew
  //: (`gcBalanceFit`): the pad above is a guess at the labels.
  const balance = () => {
    //: The whole map only: a fit to some of it (a topic, `showTopicInGraph`)
    //: is framed on those notes, and balancing on all of them would undo it.
    if (typeof gcTab !== "undefined" && gcTab.svg === svg && nodes.length === gcTab.nodes.length) {
      gcTab.fitCheck = 2;
      gcRequestDraw(gcTab);
    }
  };
  if (instant) {
    svg.interrupt().call(zoomBehavior.transform, framed);
    balance();
  } else graphGlide(svg, zoomBehavior, "transform", [framed], 500).on("end", balance);
}

//: **A phrase in the search is a filter** (CHAT_PLAN section 2, the graph's
//: row): "connected to Harbor", "untouched since June", "tagged work",
//: "pinned" light the notes they leave, read and resolved by the server
//: (`GET /read/filter`, ai/filters.py; this file reads no words itself). The
//: words left over still match the preview. A box with no filter in it
//: (`ids` null) is the plain search it always was.
//: `words`: the notes holding the words on the meaning layer (L628: request
//: words dropped, a slip folded), lit beside the literal match.
const graphPhrase = { q: "", ids: null, rest: "", words: null, waiting: false, timer: 0 };

//: The server is asked after a pause, not per key: the plain words are matched
//: in the page at once, and a phrase that is a filter replaces them when the
//: answer comes. `waiting` is true from the first key to the answer, so the
//: count does not say "No matches" for the half-typed filter it is about to read.
function graphReadPhrase(query) {
  if (graphPhrase.q === query) return;
  graphPhrase.q = query;
  graphPhrase.ids = null;
  graphPhrase.words = null;
  clearTimeout(graphPhrase.timer);
  graphPhrase.waiting = Boolean(query);
  if (!query) return;
  graphPhrase.timer = setTimeout(() => {
    apiJson("/read/filter?q=" + encodeURIComponent(query) + `&tz_offset_minutes=${-new Date().getTimezoneOffset()}`, { silent: true })
      .then((got) => {
        if (graphPhrase.q !== query) return;
        graphPhrase.waiting = false;
        if (got.ids) {
          graphPhrase.ids = new Set(got.ids);
          graphPhrase.rest = (got.rest || "").toLowerCase();
        }
        if (got.word_ids) graphPhrase.words = new Set(got.word_ids);
        applyGraphHighlight(true);
      })
      .catch(() => {
        if (graphPhrase.q === query) graphPhrase.waiting = false;
      });
  }, 150);
}

//: **The search's matches, found once per change** (audit 1029 G10). The
//: canvas used to lowercase a note's preview every time it asked "does this
//: one match?": several times a note, and once per line end, every frame. Now
//: it asks a set. The key is the node array, the query and what the server
//: said about a phrase, so a hover or a pan reuses the last answer untouched.
const graphSearch = { nodes: null, size: 0, query: "", phrase: null, rest: "", words: null, ids: null, list: [], at: -1, current: null };

//: A note's lowercase name, kept on the node and made again only when the
//: preview itself changed (an edit, a rename): the label index.
function graphPreviewLower(node) {
  if (node._lcOf !== node.preview) {
    node._lcOf = node.preview;
    node._lc = String(node.preview || "").toLowerCase();
  }
  return node._lc;
}

function graphNodeMatches(node, query) {
  const held = graphPhrase.q === query && Boolean(graphPhrase.words?.has(node.id));
  if (graphPhrase.ids && graphPhrase.q === query) {
    return graphPhrase.ids.has(node.id) && (!graphPhrase.rest || held || graphPreviewLower(node).includes(graphPhrase.rest));
  }
  return !query || held || graphPreviewLower(node).includes(query);
}

//: The notes `query` lights: `list` newest first (the order Enter walks them
//: in) and `ids` as a set, null for an empty box. A group is a heading over
//: notes, not a note, so it is never one. A new answer starts the walk again.
function graphSearchFor(nodes, query) {
  const g = graphSearch;
  const phrase = graphPhrase.q === query ? graphPhrase.ids : null;
  const words = graphPhrase.q === query ? graphPhrase.words : null;
  if (g.nodes === nodes && g.size === nodes.length && g.query === query && g.phrase === phrase && g.rest === graphPhrase.rest && g.words === words) return g;
  Object.assign(g, { nodes, size: nodes.length, query, phrase, rest: graphPhrase.rest, words, at: -1, current: null });
  g.list = query ? nodes.filter((n) => !n.isGroup && graphNodeMatches(n, query)) : [];
  g.list.sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")) || a.id - b.id);
  g.ids = query ? new Set(g.list.map((n) => n.id)) : null;
  return g;
}

function graphSearchNodes() {
  return (typeof gcTab !== "undefined" && gcTab.nodes) || graphNodesRef || [];
}

//: "No matches", "1 match", "134 matches": the count beside the box (G11).
function graphSearchCountText(n) {
  return n ? nounCount(n, "match", "matches") : "No matches";
}

//: The set for what is in the box now, and the count said beside it. The count
//: stays empty while a phrase that may be a filter is still being read.
function graphSearchRefresh(query) {
  const found = graphSearchFor(graphSearchNodes(), query);
  const box = $("graph-search-count");
  const text = !query || (graphPhrase.waiting && !found.list.length) ? "" : graphSearchCountText(found.list.length);
  if (box && box.textContent !== text) box.textContent = text;
  //: The matches as a visually hidden list (L-world-class-901): the map is a
  //: canvas, so a screen reader gets the notes it lights from here. Rebuilt only
  //: when the match set changes (`found.list` is a new array whenever it is
  //: recomputed), empty and `hidden` with no search.
  const list = $("graph-search-list");
  const items = query ? found.list : [];
  if (list && list._src !== items) {
    list._src = items;
    list.replaceChildren(
      ...items.map((n) => {
        const li = document.createElement("li");
        li.dataset.id = String(n.id);
        li.textContent = n.preview || "Untitled note";
        return li;
      })
    );
    list.hidden = !items.length;
  }
  return found;
}

//: `cheap` is a change of the query alone: the scene the canvas painted is
//: still right, so the frame is composed from it (`gcDrawComposed`). Anything
//: else that lands here may have changed what the scene shows.
function applyGraphHighlight(cheap) {
  const query = $("graph-search").value.trim().toLowerCase();
  if (query) graphHighlightIds = null; // typing takes over the spotlight
  graphReadPhrase(query);
  graphSearchRefresh(query);
  // Reported: no way to cancel the "≈ Similar" highlight - it only ever
  // reset as a side effect of something else (typing over it, or a full
  // refresh). Same shape as the focus chip: shown exactly while there's
  // something to clear, synced here since this is the one function every
  // path that sets or resets graphHighlightIds already runs through.
  $("graph-highlight-clear")?.classList.toggle("hidden", !graphHighlightIds);
  // The four-way spotlight (search, the "similar notes" set, a traced path,
  // the hover neighbourhood) is computed inside the canvas draw, from this
  // same state, see `gcHighlight`, so all this has to do is ask for a frame.
  gcRequestDraw(gcTab, cheap === true);
}

//: Typing re-reads the matches at once (about 0.6 ms at 2,000 notes) and asks
//: for a frame; `gcRequestDraw` keeps one frame queued, so a burst of keys is
//: one redraw. The pause that used to sit here made the first letters wait for
//: nothing: what is slow is the repaint, not the match (audit 1029 G10).
//: **At most one highlight a `GRAPH_SEARCH_GAP_MS`, the first at once** (perf
//: 1031 row 19, GR3: 2,000 notes at 4x, thirteen keys, one redraw per key). The
//: first letter still lands as it is typed; the letters after it wait for the
//: gap and the last of them is drawn, so a burst is two redraws, not one a key.
const GRAPH_SEARCH_GAP_MS = 180;

function graphSearchTyped() {
  const typed = graphSearchTyped;
  const wait = (typed.at || 0) + GRAPH_SEARCH_GAP_MS - performance.now();
  clearTimeout(typed.timer);
  if (wait <= 0) {
    typed.at = performance.now();
    applyGraphHighlight(true);
    return;
  }
  typed.timer = setTimeout(() => {
    typed.at = performance.now();
    applyGraphHighlight(true);
  }, wait);
}

$("graph-search").addEventListener("input", graphSearchTyped);

//: GRAPH_PLAN 514: what each new control redraws. The kinds of node are a fetch (renderGraph),
//: the drawing ones a frame, the local ones a fetch of their own surface.
for (const id of ["graph-tags", "graph-attachments", "graph-unresolved"]) $(id)?.addEventListener("change", (event) => GraphCanvasKit.graphShowSwitched(event));
