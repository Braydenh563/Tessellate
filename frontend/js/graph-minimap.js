// graph-minimap.js: new note, png export and the minimap.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: Where New note was asked for, kept so a later size change (its fields
//: settling, the tag row) places it again from the same point: measured,
//: it grew 30px after opening and its foot went under the status bar.
function placeGraphNewNote() {
  const popup = $("graph-new");
  if (popup.classList.contains("hidden")) return;
  const { box, room } = graphPanelRoom();
  // Never taller than the room it has, beyond that the popup scrolls
  // itself rather than growing off the edge (same fix placeGraphPopup()
  // already has; this popup was missing it, so on a short viewport its
  // Save/Close/Tags controls rendered below the fold with nothing to
  // scroll them into view).
  popup.style.maxHeight = `${Math.max(120, room - 16)}px`;
  //: Its own size, not its box on screen: it opens with `ui-grow` (scale 0.94
  //: to 1), so a rect read mid-grow is up to 6% short and no resize follows a
  //: scale to place it again. Opened at 1280x720 it was placed from 405px of
  //: its 424 and hung 11px past the map (wrap/zoom sweep, 2026-11-11).
  const size = { width: popup.offsetWidth, height: popup.offsetHeight };
  // Centre it when there's no click position (toolbar button).
  const rawX = graphLate.newAt ? graphLate.newAt.x - box.left + 12 : (box.width - size.width) / 2;
  const rawY = graphLate.newAt ? graphLate.newAt.y - box.top + 12 : 60;
  popup.style.left = `${Math.min(Math.max(rawX, 8), Math.max(8, box.width - size.width - 8))}px`;
  popup.style.top = `${Math.min(Math.max(rawY, 8), Math.max(8, room - size.height - 8))}px`;
}

//: Typed text in the New note form (L-graph-56: Esc and a click outside threw it
//: away without a word, where the note popup asks first). One card for every way out at once, the note popup's wording.
async function graphNewMayLeave() {
  const typed = ["graph-new-content", "graph-new-note-title", "graph-new-tags"].some((id) => $(id).value.trim());
  if ($("graph-new").classList.contains("hidden") || !typed) return true;
  if (!graphLate.newLeaveAsk) {
    graphLate.newLeaveAsk = confirmDialog("Discard your changes to this note?", {
      confirmLabel: "Discard changes",
      cancelLabel: "Keep editing",
    }).finally(() => {
      graphLate.newLeaveAsk = null;
    });
  }
  const leave = await graphLate.newLeaveAsk;
  if (!leave) $("graph-new-content")?.focus({ preventScroll: true });
  return leave;
}

//: True when the form closed. `force` (a saved note) skips the question; an
//: event passed by a button is not `true`, so those ask.
async function closeGraphNewNote(force) {
  if (force !== true && !(await graphNewMayLeave())) return false;
  graphNewLinkFrom = null;
  const popup = $("graph-new");
  const inside = popup.contains(document.activeElement);
  popup.classList.add("hidden");
  if (inside) focusBackTo(graphLate.newOpener, "#graph-add-node");
  graphLate.newOpener = null;
  return true;
}

async function saveGraphNewNote() {
  const content = withTitle($("graph-new-content").value.trim(), $("graph-new-note-title").value);
  const status = $("graph-new-status");
  if (!content) {
    status.textContent = "Type something first.";
    status.classList.add("error");
    return;
  }
  const tags = $("graph-new-tags")
    .value.split(",")
    .map((t) => t.trim())
    .filter(Boolean);
  status.classList.remove("error");
  status.textContent = "Adding…";
  try {
    //: Filed in the background and `#tags` read from the text, as Capture's
    //: are (INBOX 434): the map draws the note at once, wherever it lands.
    const created = await apiJson("/entries", {
      method: "POST",
      body: JSON.stringify({ content, tags, defer_filing: true, inline_tags: true, ...createNoteSafely.lock?.ask($("graph-new-private")) }),
    });
    if (created.filing_state === "pending") watchFiling(created);
    pushEntryCreateUndo(created, "Added a note to the map");
    if (graphNewLinkFrom !== null) {
      await apiJson(`/entries/${graphNewLinkFrom}/links`, {
        method: "POST",
        body: JSON.stringify({ target_id: created.id }),
      }).catch(() => {}); // the note still exists even if linking fails
    }
    const linked = graphNewLinkFrom !== null;
    closeGraphNewNote(true);
    toast(linked ? "Added and linked." : "Added to the map.");
    await loadEntries().catch(() => {});
    await renderGraph();
    // Land the eye on the note that was just created.
    graphHighlightIds = new Set([created.id]);
    applyGraphHighlight();
    setTimeout(() => {
      graphHighlightIds = null;
      applyGraphHighlight();
    }, 2500);
  } catch (error) {
    status.textContent = error.message;
    status.classList.add("error");
  }
}

async function exportGraphPng() {
  // The canvas is exported as it is: no clone, no inlining of every computed
  // style (`canvas.toBlob`). The one thing it still has to do by hand is the
  // background, a transparent PNG over a dark page reads as "half my graph is
  // missing" the moment it is opened anywhere else, so the frame is repainted
  // onto an opaque copy.
  const liveCanvas = document.getElementById("graph-canvas");
  if (!liveCanvas || liveCanvas.classList.contains("hidden") || !graphNodesRef || !graphNodesRef.length) {
    toast("Nothing to export yet.", "info");
    return;
  }
  // GRAPH_PLAN Phase 4: exactly the visible frame, re-rendered at 2x with
  // the legend and a caption painted on (gcExportPng); the live bitmap is
  // the fallback if the renderer is not wired yet.
  const out =
    gcExportPng(2) ||
    (() => {
      const fallback = document.createElement("canvas");
      fallback.width = liveCanvas.width;
      fallback.height = liveCanvas.height;
      const ctx = fallback.getContext("2d");
      ctx.fillStyle = resolvedTheme() === "dark" ? "#12141c" : "#eef1f5";
      ctx.fillRect(0, 0, fallback.width, fallback.height);
      ctx.drawImage(liveCanvas, 0, 0);
      return fallback;
    })();
  try {
    const blob = await new Promise((resolve, reject) =>
      out.toBlob((result) => (result ? resolve(result) : reject(new Error("Couldn't export the graph."))), "image/png")
    );
    await saveFile("graph.png", blob);
  } catch (error) {
    toast(error.message || voiceLine("failed", "export the graph"), true);
  }
}

//: The four corners the minimap can be pinned to, and where that choice lives.
//: Top-left is the default because it is the one corner nothing else claims, 
//: the toolbar owns the top strip, the agent monitor bottom-left, and the zoom
//: buttons bottom-right (which is what the old hard-coded position collided
//: with).
const GRAPH_MINIMAP_CORNERS = ["off", "tl", "tr", "bl", "br"];

const GRAPH_MINIMAP_CORNER_KEY = "graph-minimap-corner";

//: Per-device workspace state, beside the corner: see `applyMinimapSize`.
const GRAPH_MINIMAP_SIZE_KEY = "graph-minimap-size";

const GRAPH_MINIMAP_W = 168;

const GRAPH_MINIMAP_H = 112;

//: Every link once, as `[aId, bId]`. `graphAdjacency` holds both directions, so
//: a naive walk draws every line twice, which at 600 lines of 0.5px is visibly
//: heavier ink for no more information. Keyed on the adjacency map's own
//: identity: `renderGraph` replaces it whenever the set of notes or links
//: changes, so this recomputes exactly then and never on a pan.
function graphMinimapEdgePairs() {
  if (graphMinimapPairsFrom === graphAdjacency && graphMinimapPairs) return graphMinimapPairs;
  const pairs = [];
  if (graphAdjacency) {
    for (const [from, neighbours] of graphAdjacency) {
      for (const to of neighbours) {
        //: One direction only, by a stable comparison rather than a `Set` of
        //: joined keys: String() because an id can arrive as a number from the
        //: API and as a string from a tree layout's own copies.
        if (String(from) < String(to)) pairs.push([from, to]);
      }
    }
  }
  graphMinimapPairs = pairs;
  graphMinimapPairsFrom = graphAdjacency;
  return pairs;
}

// Where the nodes are, scaled into the minimap box. Recomputed on every paint
// rather than cached: the force layout keeps moving until it cools, so a
// cached extent would be wrong for the first few seconds, which is exactly
// when someone is watching it settle.
//: **An overview of nothing is not an overview.** Reported with a screenshot
//: of the empty graph: *"the empty minimap goes behind the top bar and sits
//: right in the corner with no gap. the mini map probably shouldnt even
//: appear when the graph is empty."* Both halves are the same fact. The paint
//: below has always bailed out when there was nothing to plot, which left the
//: box itself on screen holding an empty rectangle, and measured
//: (`scratchpad/ui-sweeps/graphminimap.js`) the empty state lays the card out
//: differently enough that the box lands at y=73 against a dock ending at
//: y=132, so it is drawn under the top bar as well. A box with no dots has
//: nothing to say either way, so it goes.
//:
//: `hidden` rather than a new class, because that is what the corner setting
//: already toggles, and `applyMinimapPosition` re-adds it on the next paint:
//: the two cannot fight, since neither ever removes `hidden` for a graph that
//: has no nodes.
function graphMinimapShown(shown) {
  const box = document.getElementById("graph-minimap");
  //: Never over the person's own choice: "off" is a setting, and a graph
  //: filling up is not a reason to overrule it.
  if (!box || prefs.get(GRAPH_MINIMAP_CORNER_KEY, null) === "off") return;
  box.classList.toggle("hidden", !shown);
}

function graphMinimapCanShow() {
  if (document.hidden) return false;
  if (prefs.get(GRAPH_MINIMAP_CORNER_KEY, null) === "off") return false;
  const page = document.getElementById("tab-graph");
  return !page || !page.classList.contains("hidden");
}

function graphMinimapQueuePaint() {
  if (!graphMinimapCanShow()) {
    graphMinimapStale = true;
    return;
  }
  if (graphMinimapQueued) return;
  graphMinimapQueued = requestAnimationFrame(() => {
    graphMinimapQueued = 0;
    graphMinimapPaint();
  });
}

//: Exactly `count` element children of `tag` in `group`, reusing the ones
//: already there: a layout tick moves the notes, it does not add or remove
//: any, so after the first paint this appends and removes nothing.
function graphMinimapChildren(group, count, tag, className) {
  const kids = group.children;
  while (kids.length > count) group.lastElementChild.remove();
  //: **Made in one parse, not one by one** (W26, 2,000 notes: the first paint
  //: made about 1,300 elements one at a time and was a 47 ms task).
  //: An SVG group parses its own markup as SVG, so the whole run of missing
  //: elements is one string and one parse.
  if (kids.length < count) {
    const one = `<${tag}${className ? ` class="${className}"` : ""}></${tag}>`;
    group.insertAdjacentHTML("beforeend", one.repeat(count - kids.length));
  }
  return kids;
}

//: One attribute, written only when it changed. The last value lives on the
//: element itself, so the check is a property read rather than a
//: `getAttribute`; a settled map redrawn for a drag of one note rewrites the
//: handful of dots that moved, not all of them.
function graphMinimapSet(el, name, value) {
  const key = `_mm_${name}`;
  if (el[key] === value) return;
  el[key] = value;
  el.setAttribute(name, value);
}

//: The arcs of an arc layout as paths (L-graph-92); `toMini` maps a map point to the picture.
graphMinimapPaint.arcs = (edgesGroup, arcLinks, toMini) => {
  if (edgesGroup.dataset.kind !== "arc") {
    edgesGroup.replaceChildren();
    edgesGroup.dataset.kind = "arc";
  }
  const paths = graphMinimapChildren(edgesGroup, arcLinks.length, "path", "graph-minimap-edge graph-minimap-arc");
  for (let i = 0; i < paths.length; i++) {
    const [ax, ay] = toMini(arcLinks[i].source.x, arcLinks[i].source.y);
    const [bx, by] = toMini(arcLinks[i].target.x, arcLinks[i].target.y);
    const along = Math.abs(bx - ax) < 0.01 && by !== ay;
    const half = Math.max((along ? Math.abs(by - ay) : bx - ax) / 2, 0.5);
    const rise = half * ARC_FIT.rise * (arcLinks[i].riseBy ?? 1);
    const d = along
      ? `M${ax.toFixed(1)},${ay.toFixed(1)}A${rise.toFixed(1)},${half.toFixed(1)} 0 0,${ay <= by ? 0 : 1} ${bx.toFixed(1)},${by.toFixed(1)}`
      : `M${ax.toFixed(1)},${ay.toFixed(1)}A${half.toFixed(1)},${rise.toFixed(1)} 0 0,1 ${bx.toFixed(1)},${by.toFixed(1)}`;
    graphMinimapSet(paths[i], "d", d);
  }
};

//: A layout that draws its own links (Matrix, Timeline, Subway: `tree.miniPath`) as paths, at most 600.
graphMinimapPaint.paths = (edgesGroup, tree, toMini) => {
  if (edgesGroup.dataset.kind !== "own") edgesGroup.replaceChildren();
  edgesGroup.dataset.kind = "own";
  const stride = Math.max(1, Math.ceil(tree.links.length / 600));
  const shown = tree.links.filter((l, i) => i % stride === 0 && l.source && l.target && Number.isFinite(l.source.x) && Number.isFinite(l.target.x));
  const paths = graphMinimapChildren(edgesGroup, shown.length, "path", "graph-minimap-edge");
  for (let i = 0; i < paths.length; i++) graphMinimapSet(paths[i], "d", tree.miniPath(shown[i], toMini));
};

//: The straight links of the other layouts, at most 600 of them.
graphMinimapPaint.lines = (edgesGroup, nodes, toMini) => {
  if (["arc", "own"].includes(edgesGroup.dataset.kind)) edgesGroup.replaceChildren();
  edgesGroup.dataset.kind = "";
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const pairs = graphMinimapEdgePairs();
  const edgeStride = Math.max(1, Math.ceil(pairs.length / 600));
  const ends = [];
  for (let i = 0; i < pairs.length; i += edgeStride) {
    const from = byId.get(pairs[i][0]);
    const to = byId.get(pairs[i][1]);
    if (from && to) ends.push(from, to);
  }
  const lines = graphMinimapChildren(edgesGroup, ends.length / 2, "line", "graph-minimap-edge");
  for (let i = 0; i < lines.length; i++) {
    const [ax, ay] = toMini(ends[i * 2].x, ends[i * 2].y);
    const [bx, by] = toMini(ends[i * 2 + 1].x, ends[i * 2 + 1].y);
    const line = lines[i];
    graphMinimapSet(line, "x1", ax.toFixed(1));
    graphMinimapSet(line, "y1", ay.toFixed(1));
    graphMinimapSet(line, "x2", bx.toFixed(1));
    graphMinimapSet(line, "y2", by.toFixed(1));
  }
};

//: **A dot holds 3:1 on its panel** (L-graph-103, WCAG 1.4.11): the category colour, eased toward
//: the ink where it is too pale (measured on white: green 1.8, pink 1.9 at full strength). The
//: panel's colours are read once per theme (`gcThemeChanged` makes a new token object).
graphMinimapPaint.fill = (box, colour) => {
  const tokens = window.GraphCanvasKit?.s.gcTokens;
  let look = graphMinimapPaint.look;
  if (!look || look.tokens !== tokens) {
    const style = getComputedStyle(box);
    //: A mixed token computes to `color(srgb 1 1 1)`, channels 0 to 1.
    const ground = style.backgroundColor.replace(/^color\(srgb ([\d.]+) ([\d.]+) ([\d.]+).*$/, (_, ...c) => `rgb(${c.slice(0, 3).map((v) => Math.round(v * 255)).join(",")})`);
    look = graphMinimapPaint.look = { tokens, ground, ink: style.getPropertyValue("--ink").trim(), fills: new Map() };
  }
  if (!look.fills.has(colour)) look.fills.set(colour, gcTess.readable(colour, look.ground, look.ink));
  return look.fills.get(colour);
};

function graphMinimapPaint() {
  if (graphMinimapQueued) {
    cancelAnimationFrame(graphMinimapQueued);
    graphMinimapQueued = 0;
  }
  graphMinimapStale = false;
  const svg = document.getElementById("graph-minimap-svg");
  if (!svg || !graphNodesRef?.length) {
    graphMinimapShown(false);
    return;
  }
  //: An arc layout's notes sit where they are going (`_toX`); the others the tree does not place are left out.
  const arcs = typeof gcTab !== "undefined" && gcTab.tree?.arc ? gcTab.tree : null;
  const nodes = graphNodesRef.filter((n) => Number.isFinite(n.x) && Number.isFinite(n.y) && (!arcs || n._toX !== undefined));
  const px = (n) => (arcs ? n._toX : n.x);
  const py = (n) => (arcs ? n._toY : n.y);
  if (!nodes.length) {
    graphMinimapShown(false);
    return;
  }
  graphMinimapShown(true);

  const xs = nodes.map(px);
  const ys = nodes.map(py);
  let minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  let minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  //: **An arc layout's minimap draws its arcs** (L-graph-92: its notes share one baseline, so the straight
  //: lines between them were one dotted line that said nothing). The picture takes the tallest arc's room.
  const spot = (n) => ({ x: n._toX ?? n.x, y: n._toY ?? n.y });
  const arcLinks = arcs ? arcs.links.map((l) => ({ source: spot(l.source), target: spot(l.target), riseBy: l.riseBy })).filter((l) => Number.isFinite(l.source.x) && Number.isFinite(l.target.x)) : [];
  const arcRise = (l) => (Math.abs(l.target.x - l.source.x) < 0.5 ? Math.abs(l.target.y - l.source.y) : l.target.x - l.source.x) / 2 * ARC_FIT.rise * (l.riseBy ?? 1);
  for (const l of arcLinks) {
    if (arcs.vertical) minX = Math.min(minX, l.source.x - arcRise(l));
    else minY = Math.min(minY, l.source.y - arcRise(l));
  }
  // A single node, or a perfectly straight line of them, gives a zero-width
  // extent and a division by zero further down.
  const spanX = Math.max(maxX - minX, 1);
  const spanY = Math.max(maxY - minY, 1);
  const pad = 6;
  const scale = Math.min(
    (GRAPH_MINIMAP_W - pad * 2) / spanX,
    (GRAPH_MINIMAP_H - pad * 2) / spanY
  );
  const toMini = (x, y) => [
    pad + (x - minX) * scale + (GRAPH_MINIMAP_W - pad * 2 - spanX * scale) / 2,
    pad + (y - minY) * scale + (GRAPH_MINIMAP_H - pad * 2 - spanY * scale) / 2,
  ];

  const dots = document.getElementById("graph-minimap-dots");
  const frame = document.getElementById("graph-minimap-frame");
  if (!dots || !frame) return;

  //: **The links, under the dots.** Strided for the same reason the dots are,
  //: and with the same kind of stride: evenly, so a dense notebook draws the
  //: whole shape faintly rather than one corner of it solidly. A line whose
  //: other end is not in this render (a filtered-out note) is skipped rather
  //: than drawn to the origin, which is the obvious way for this to produce a
  //: starburst out of the top-left corner.
  const edgesGroup = document.getElementById("graph-minimap-edges");
  const own = typeof gcTab !== "undefined" && gcTab.tree?.miniPath ? gcTab.tree : null;
  if (edgesGroup && own) {
    graphMinimapPaint.paths(edgesGroup, own, toMini);
  } else if (edgesGroup && arcs) {
    graphMinimapPaint.arcs(edgesGroup, arcLinks, toMini);
  } else if (edgesGroup) {
    graphMinimapPaint.lines(edgesGroup, nodes, toMini);
  }

  // One <circle> per node, over the lines above. Deliberately not reusing the
  // main render path: the minimap has no labels, no arrowheads, no halos and no
  // hit-testing, so a flat SVG of lines and dots is both cheaper and clearer
  // than a scaled clone of a canvas that is already too dense to read, which is
  // the problem this is here to solve, not to reproduce in miniature. The edges
  // came back because the *shape* of a graph is its links (INBOX 164); the rest
  // of that list stays out.
  //: **One dot per note stops being one dot per note past a few hundred.**
  //: The box is 168x112 with a 1.6px dot: about 700 dots is the point at which
  //: another one lands on top of an existing one and adds nothing but a DOM
  //: element. Measured on the 2,000-note fixture, rebuilding all 2,000
  //: `<circle>`s while a drag was in flight was a real, repeated main-thread
  //: cost for a picture that looked identical, so a big notebook is sampled
  //: at an even stride instead. Evenly, not randomly or by prefix: a
  //: contiguous slice would draw one corner of the map and leave the rest
  //: blank, and a random sample would shimmer between repaints.
  const MINIMAP_MAX_DOTS = 700;
  const stride = Math.max(1, Math.ceil(nodes.length / MINIMAP_MAX_DOTS));
  const circles = graphMinimapChildren(dots, Math.ceil(nodes.length / stride), "circle", null);
  for (let i = 0, c = 0; i < nodes.length; i += stride, c++) {
    const node = nodes[i];
    const [mx, my] = toMini(px(node), py(node));
    const dot = circles[c];
    graphMinimapSet(dot, "cx", mx.toFixed(1));
    graphMinimapSet(dot, "cy", my.toFixed(1));
    graphMinimapSet(dot, "r", "1.6");
    graphMinimapSet(dot, "fill", node.colour ? graphMinimapPaint.fill(svg.parentElement, node.colour) : "currentColor");
  }

  //: **Where you are, and not only what you can see.** The viewport rectangle
  //: answers "which part of the map is on screen"; it cannot answer "where is
  //: the note I am reading", which on a 172-dot cloud is the question someone
  //: opens an overview to ask. A ring around the note that is selected, or the
  //: one the keyboard is on: the two ways a note becomes "the one in hand", and
  //: both of them already have state this can read rather than a new one to
  //: keep in step. Drawn after the dots so the ring is not buried under one.
  const here = document.getElementById("graph-minimap-here");
  if (here) {
    const marked = new Set();
    if (typeof gcSelected !== "undefined" && gcSelected) {
      for (const id of gcSelected) marked.add(id);
    }
    if (graphKeyboardId != null) marked.add(graphKeyboardId);
    const rings = document.createDocumentFragment();
    //: A cap, because a lasso can select hundreds and a hundred rings is a
    //: second, brighter dot cloud over the first. Past a handful the selection
    //: is the shape of the map rather than a place in it.
    let drawn = 0;
    //: Nothing in hand is the common case on every tick: no walk, and no
    //: `replaceChildren` of an empty group with an empty fragment.
    for (const node of marked.size ? nodes : []) {
      if (!marked.has(node.id) || drawn >= 12) continue;
      const [mx, my] = toMini(px(node), py(node));
      const ring = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      ring.setAttribute("class", "graph-minimap-here");
      ring.setAttribute("cx", mx.toFixed(1));
      ring.setAttribute("cy", my.toFixed(1));
      ring.setAttribute("r", "3.4");
      rings.appendChild(ring);
      drawn += 1;
    }
    if (drawn || here.firstChild) here.replaceChildren(rings);
  }

  // Clicking the minimap centres the map on that point. Stored on the element
  // so the handler (wired once, below) can invert the projection without
  // recomputing the extent it was painted with.
  svg._toCanvas = (mx, my) => [
    minX + (mx - pad - (GRAPH_MINIMAP_W - pad * 2 - spanX * scale) / 2) / scale,
    minY + (my - pad - (GRAPH_MINIMAP_H - pad * 2 - spanY * scale) / 2) / scale,
  ];
  //: Kept so a pan can move the rectangle without repainting the dots: the
  //: projection is a property of where the *notes* are, and a pan does not
  //: move a note. See `graphMinimapFrame`.
  graphMinimapProjection = { toMini, frame };
  graphMinimapFrame();
}

//: **Every camera move glides on the motion token** (Brief 100 (d), INBOX
//: 802: reset and recentre ease the view). The moves had seven durations of
//: their own, 150 to 700ms, and only the fit asked about reduced motion, and
//: only the system's: the zoom buttons, the arrow keys and Locate glided
//: with the app's own reduced motion on. Each keeps its length relative to the
//: others, scaled by `--ui-slow` (0.2s, `gcTokens.hoverMs`), and is 0 when
//: either setting asks for less motion or the token is off.
function graphGlideMs(base) {
  if (typeof gcStill === "function" && gcStill()) return 0;
  const token = typeof gcTokens !== "undefined" && gcTokens.hoverMs != null ? gcTokens.hoverMs : 200;
  return Math.round((base * token) / 200);
}

//: **An interrupted glide hands its speed to the next** (LEDGER L10). A camera
//: glide cut off by another (a second arrow key, a zoom button pressed in the
//: middle of a fit) started the new one from rest on d3's cubic ease, so the
//: view stalled at the join and then ramped up again. The new glide's ease is
//: a critically damped spring entered at the speed the old one had: progress
//: `1 - (1 + (w - s) t) e^(-w t)`, `s` the opening slope along the way to the
//: new target (`graphGlideKit.slope`), `w` such that it has settled by the end of
//: the glide. A glide that interrupts nothing keeps the cubic ease. The view
//: is the vector (x, y, k * 400): a zoom step weighs about as much as a pan.
const graphGlideKit = {
  settle: 9,
  kscale: 400,
  last: { node: null, t: 0, tPrev: 0, view: null, live: false },
  vec(view) {
    return [view.x, view.y, view.k * graphGlideKit.kscale];
  },
  //: The opening slope, per second as a share of the way, of a glide from `from`
  //: to `to` (views as vectors) entered at velocity `vel` (units per second).
  slope(vel, from, to) {
    const way = to.map((v, i) => v - from[i]);
    const along = way.reduce((sum, v) => sum + v * v, 0);
    if (along < 1e-6) return 0;
    return way.reduce((sum, v, i) => sum + v * vel[i], 0) / along;
  },
  //: The spring as an ease: 0 at 0, 1 at 1, slope `slope` per second at the start.
  spring(slope, ms) {
    const omega = graphGlideKit.settle / (ms / 1000);
    const open = Math.max(-omega, Math.min(2 * omega, slope));
    return (t) => {
      if (t <= 0) return 0;
      if (t >= 1) return 1;
      const tau = (t * ms) / 1000;
      return 1 - (1 + (omega - open) * tau) * Math.exp(-omega * tau);
    };
  },
  //: Where a glide of this kind ends, worked out the way d3-zoom does, to aim the
  //: slope; d3 still computes its own end and the glide arrives there.
  target(node, zoom, method, args, view) {
    if (method === "transform") return args[0];
    if (method === "translateBy") return view.translate(args[0], args[1]);
    const [[x0, y0], [x1, y1]] = zoom.extent().call(node);
    const cx = (x0 + x1) / 2;
    const cy = (y0 + y1) / 2;
    if (method === "translateTo") return d3.zoomIdentity.translate(cx - args[0] * view.k, cy - args[1] * view.k).scale(view.k);
    const [lo, hi] = zoom.scaleExtent();
    const k = Math.max(lo, Math.min(hi, view.k * args[0]));
    const [px, py] = view.invert([cx, cy]);
    return d3.zoomIdentity.translate(cx - px * k, cy - py * k).scale(k);
  },
  //: The speed the last glide had when this one began, or null when none was
  //: running (it ended, or the view has been still for a while).
  entry(node, view, now) {
    const last = graphGlideKit.last;
    const span = last.t - last.tPrev;
    if (last.node !== node || !last.live || !last.view || now - last.t > 100 || span < 2 || span > 100) return null;
    const before = graphGlideKit.vec(last.view);
    const here = graphGlideKit.vec(view);
    return here.map((v, i) => ((v - before[i]) * 1000) / span);
  },
};

//: Glide the view: `zoom[method](...args)` on a transition of `base` ms (on the
//: motion token, 0 for less motion), entering at the speed of a glide it cut off.
function graphGlide(svg, zoom, method, args, base) {
  const ms = graphGlideMs(base);
  const trans = svg.transition().duration(ms);
  if (ms <= 0) return trans.call(zoom[method], ...args);
  const node = svg.node();
  let ease = null;
  let from = 0;
  trans.ease((t) => {
    const now = performance.now();
    const view = d3.zoomTransform(node);
    if (!ease) {
      ease = d3.easeCubicInOut;
      const vel = graphGlideKit.entry(node, view, now);
      if (vel && Math.hypot(...vel) > 20) {
        const kit = graphGlideKit;
        const slope = kit.slope(vel, kit.vec(view), kit.vec(kit.target(node, zoom, method, args, view)));
        //: The first frame's elapsed time was already spent by the glide cut off,
        //: so the spring counts from there (else that frame moves twice).
        if (slope !== 0) {
          ease = kit.spring(slope, ms);
          from = Math.min(t, 0.99);
        }
      }
    }
    const last = graphGlideKit.last;
    Object.assign(last, { node, tPrev: last.node === node ? last.t : 0, t: now, view, live: t < 1 });
    return ease(from ? (t - from) / (1 - from) : t);
  });
  return trans.call(zoom[method], ...args);
}

//: Every number that reaches an SVG attribute goes through here first. Named
//: rather than inlined because it is checked in three places in this file and
//: the shape of the bug it prevents (one NaN, four broken attributes, a
//: console full of parse errors and a rectangle that vanishes) is the same
//: every time.
function graphMinimapFinite(...values) {
  return values.every((value) => Number.isFinite(value));
}

//: **The viewport rectangle alone, for a pan.**
//:
//: Which part of the map is on screen is the only thing a pan or a zoom
//: changes about the minimap: the dots are where the notes are, and a pan
//: does not move a note. Repainting the whole minimap on every pointer event
//: of a pan was measured at four passes over every node, three document
//: lookups and up to 700 fresh `<circle>` elements per event, for a picture
//: identical to the one already on screen apart from this rectangle. The full
//: paint still runs where the positions really did change: the simulation's
//: ticks, a relayout, a saved view.
function graphMinimapFrame() {
  if (!graphMinimapProjection) {
    graphMinimapPaint();
    return;
  }
  const { toMini, frame } = graphMinimapProjection;
  if (!frame.isConnected) {
    graphMinimapProjection = null;
    graphMinimapPaint();
    return;
  }
  const transform = graphSvg ? d3.zoomTransform(graphSvg.node()) : null;
  //: **The guard checks what it reads, all of it.** It used to check
  //: `graphDims.w` and stop there, which left `graphDims.h` and the whole
  //: transform unchecked. Measured, intermittently, on a four thousand note
  //: notebook: 112 console errors in one sweep, `<rect> attribute x: Expected
  //: length, "NaN"` and the same for y, width and height, twenty-eight times
  //: over. Captured at the moment of the write, `graphDims` was 800x540 and
  //: every node position was finite; `d3.zoomTransform` itself held NaN in
  //: `k`, `x` and `y`, and `invert` on a NaN transform is NaN, which lands in
  //: four attributes at once. d3 stores whatever transform it is handed and
  //: has no opinion about NaN, so a reader has to have one.
  //:
  //: `fitGraphToView` below refuses to *build* such a transform now, which is
  //: the producer this app controls. This is the reader's half, and it is
  //: worth keeping separately: the browser's own zoom gestures write the
  //: transform too, and a rectangle left where it was beats four attributes
  //: the SVG cannot parse.
  if (!transform || !graphMinimapFinite(transform.k, transform.x, transform.y)) return;
  if (!graphMinimapFinite(graphDims.w, graphDims.h) || !graphDims.w) return;
  const [x0, y0] = transform.invert([0, 0]);
  const [x1, y1] = transform.invert([graphDims.w, graphDims.h]);
  const [fx0, fy0] = toMini(x0, y0);
  const [fx1, fy1] = toMini(x1, y1);
  // Clamped to the minimap's own box. Zoomed far enough out, the viewport is
  // wider than every node in the map, so the raw rectangle runs past the edge
  //, measured at 201x39 inside a 168x112 box. The SVG would clip it anyway,
  // but a rectangle with two edges off-screen reads as "the frame is broken"
  // rather than "you are looking at all of it"; clamped, it sits flush with
  // the border and says the second thing.
  const clampedX0 = Math.max(0, Math.min(fx0, fx1));
  const clampedY0 = Math.max(0, Math.min(fy0, fy1));
  const clampedX1 = Math.min(GRAPH_MINIMAP_W, Math.max(fx0, fx1));
  const clampedY1 = Math.min(GRAPH_MINIMAP_H, Math.max(fy0, fy1));
  const frameW = Math.max(0, clampedX1 - clampedX0);
  const frameH = Math.max(0, clampedY1 - clampedY0);
  //: Last line of defence, and cheap: `toMini` is a closure over a previous
  //: paint's extent, so the four numbers above can go non-finite for a reason
  //: neither guard above can see. Leaving the rectangle where it was is
  //: always better than writing "NaN" into an attribute.
  if (!graphMinimapFinite(clampedX0, clampedY0, frameW, frameH)) return;
  frame.setAttribute("x", clampedX0.toFixed(1));
  frame.setAttribute("y", clampedY0.toFixed(1));
  frame.setAttribute("width", frameW.toFixed(1));
  frame.setAttribute("height", frameH.toFixed(1));
  //: **An overview of what you can already see is not an overview** (GRAPH_PLAN
  //: Phase 6b, INBOX 78: the minimap's "UX and utility"). Zoomed out far enough
  //: that every note is on screen, the rectangle is the whole box and the map
  //: says nothing at all, while still taking a corner of the canvas and a
  //: click. It fades out there and comes back the moment you zoom in.
  //:
  //: The test is the rectangle's own area against the box, not the transform's
  //: scale: "everything fits" is a fact about this graph's extent at this
  //: window size, and a scale threshold would be wrong on the next notebook.
  //: 0.985 rather than 1 because the clamps above land a hair inside the box.
  const box = document.getElementById("graph-minimap");
  if (box) {
    const covered = frameW * frameH >= GRAPH_MINIMAP_W * GRAPH_MINIMAP_H * 0.985;
    box.classList.toggle("graph-minimap-redundant", covered);
  }
}

// --- the dock's real height, in the token everything clears it by ------------
//
// `--graph-dock-h` (02-chat-graph.css) is a calc of one row of controls, and
// the dock is not one row at every width: measured at a 700px viewport it
// wraps to 111px while the token still read 51px. Everything that clears the
// dock reads that token, so at that width the minimap's top corners sat 60px
// too high, underneath the dock they exist to stay clear of, and the options
// panel was capped against a top that did not exist.
//
// The same answer, for the same reason, as `initHeaderHeightToken` in phone-shell.js:
// a ResizeObserver writes the measured height back into the token everything
// already reads, so nothing gains a second property to learn. Through the
// CSSOM rather than a `style=` attribute, which this app's CSP refuses. No
// feedback loop is possible: the dock's height comes from its own content and
// nothing inside it is sized from this token.
function initGraphDockHeightToken() {
  const card = document.getElementById("graph-card");
  const dock = card?.querySelector('.dock[data-dock-name="graph"]');
  if (!card || !dock) return;
  if (dock._heightWired) return;
  dock._heightWired = true;
  //: **A job in the one resize phase** (prefs.js `observeSize`, L-graph-89): an observer of its own ran
  //: after the phase's writes, so its first read paid the layout they left (425 of 650 ms forced over a
  //: 1440 to 720 resize at 4x CPU on 500 notes). Its reads land in the phase's read half now.
  //: One job serves the rail too (`initGraphRailToken`): its strips' entries come here, and only the
  //: dock's own entry sizes this token.
  card._chromeJob = {
    read: (entries) => {
      const own = entries?.find((x) => x.target === dock);
      return { h: own ? Math.round(own.borderBoxSize[0].blockSize) : 0, rail: card._railRead?.() };
    },
    write: ({ h, rail }) => {
      // Zero while the tab is not on screen (the card is display:none until
      // then), and a zero here would stack the minimap and the selection bar
      // on top of the dock at the next paint. The stylesheet's own calc stands
      // until there is a real measurement to replace it with.
      //: Written only when it moved: an equal write still dirties the card's style for the next reader.
      if (h > 0 && h !== card._dockH) {
        card._dockH = h;
        card.style.setProperty("--graph-dock-h", `${h}px`);
      }
      card._railWrite?.(rail);
    },
  };
  //: No direct `write()` here: observing delivers the first entry before the first paint, and a
  //: read at parse time forced a layout (11ms on 2,000 notes) for a number the entry carries.
  observeSize(dock, card._chromeJob);
}

//: **The rail the map's furniture hangs from** (audit 1029 G24, 1306 residue).
//: The Trace strip and its result sit in the overlay column, full width, under
//: the dock; the minimap's top corners were placed from the dock alone and sat
//: under them (8,861 px² of overlap at 1440x900). The offset is how far the
//: lowest shown strip reaches below the dock, 0 while none is shown (a hidden
//: strip has no box), and `--graph-chrome-top` grows by it on the card.
function graphRailOffset(strips, dockBottom) {
  const shown = strips.filter((s) => s.bottom > s.top);
  return shown.length ? Math.max(0, Math.round(Math.max(...shown.map((s) => s.bottom)) - dockBottom)) : 0;
}

function initGraphRailToken() {
  const card = document.getElementById("graph-card");
  const dock = card?.querySelector('.dock[data-dock-name="graph"]');
  const strips = card ? [...card.querySelectorAll(".graph-overlay > .graph-trace, .graph-overlay > .graph-trace-result")] : [];
  //: Rides the dock's job in the one resize phase (`initGraphDockHeightToken`, run first), no second
  //: observer: the boxes are read in its read half, where the layout is clean.
  if (!dock || !strips.length || !card._chromeJob || card._railWired) return;
  card._railWired = true;
  card._railRead = () => graphRailOffset(strips.map((el) => el.getBoundingClientRect()), dock.getBoundingClientRect().bottom);
  card._railWrite = (offset) => {
    if (offset === card._railOffset) return;
    card._railOffset = offset;
    //: The existing token plus the rail, so no second property is declared
    //: (the stylesheet's custom-property count only falls); cleared at 0.
    if (offset) card.style.setProperty("--graph-chrome-top", `calc(var(--space-3) * 2 + var(--graph-dock-h) + ${offset}px)`);
    else card.style.removeProperty("--graph-chrome-top");
  };
  for (const el of strips) observeSize(el, card._chromeJob);
}

//: **A toast over the map stands above the legend** (INBOX 1400: it met the
//: legend row's box at 1440 and the zoom strip at 390). The toast box's bottom
//: is the legend row's own distance from the window's bottom plus a step, kept
//: current by an observer and on resize; graph-lazy.css steps it left of the
//: zoom strip. Written on the box itself, never as a property on the page, and
//: cleared while the row is not drawn (another tab, or the legend hidden),
//: where the toast keeps the place its stylesheet gives it.
function initGraphToastClearance() {
  const row = document.querySelector("#graph-card .graph-legend-row");
  const box = document.getElementById("toast-box");
  if (!row || !box || row._liftWired) return;
  row._liftWired = true;
  const read = () => {
    const at = row.getBoundingClientRect();
    return at.height > 0 ? Math.max(0, Math.round(window.innerHeight - at.top)) : 0;
  };
  const apply = (lift) => {
    box.style.bottom = lift > 0 ? `${lift + 8}px` : "";
  };
  //: Off the graph tab nothing is read: the rect forced a layout on every tab switch once the graph had been seen (L-ui-modernisation-421).
  const write = () => apply(row.closest(".tab-page.hidden") ? 0 : read());
  //: `toastLift` clears the box's bottom on every toast; it runs this right after (L-graph-34).
  box._keepClear = write;
  //: The popups' observer (`watchGraphPopupSize`) calls `graphPlace` on any element it watches,
  //: so the legend row rides it rather than owning a second observer.
  //: Read in the observer's read pass, written in its place pass (lane GR left the read
  //: inside the write: 5 to 18ms of forced layout per resize run).
  let lift = 0;
  watchGraphPopupSize(row, () => apply(lift), () => { lift = row.closest(".tab-page.hidden") ? 0 : read(); });
  onViewportResize({ read, write: apply }); // the one resize phase (prefs.js)
  //: **No read at wiring** (L-general-1107: the lazy graph bundle's top-level call read the legend row's rect as the page
  //: showed, 127ms of forced style at 4x inside the press). A shown row is measured by the observer's read pass above, which
  //: reports as soon as the row has a box; a hidden one only has its lift cleared here.
  if (row.closest(".tab-page.hidden")) apply(0);
}

// Wired at parse time as well as from the first render: the token has to be
// right before the tab is first looked at, and the render path that calls it
// below does not run at all while the notebook has nothing to draw. Both
// calls are idempotent (`_heightWired`), and the observer's first callback
// arrives with a real height as soon as the card stops being display:none.
initGraphDockHeightToken();

initGraphRailToken();

initGraphToastClearance();

//: Run once the whole minimap is in: this file loads after graph.js, which declares the fold key.
wireMinimapFold();
