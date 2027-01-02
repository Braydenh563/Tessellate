// whiteboard-map.js: the mind map layer (split out of whiteboard.js on
// 2026-09-24).
//
// What is here: a board with a real tree on it (MINDMAP_PLAN.md §5, from
// Phase 2 on), as one contiguous block moved verbatim out of whiteboard.js:
// the map's kinds, themes, perspectives, focus, metrics and templates; the
// node builder and painter; branch drag and drop, transplant and join; the
// edges (anchors, curves, ribbons, labels, the plus points); editing a map
// (add, outdent, navigate, delete); tidy (Reingold-Tilford with variable
// node sizes); the cross-link tool; the edit strip; the node and link radial
// menus; and the map's chrome, layout and pin-on-drag. No function was
// renamed and none changed.
//
// What stayed in whiteboard.js: the concept map (`wbArrangeMindMap` and the
// `wbMindMap*` helpers just above where this block was, which work on cards
// joined by link sketches, a different data model: see this file's own
// "maps:" section comment), the selection, the object renderer that calls
// into this file, and `initWhiteboard`, which wires the map's controls.
//
// **Loaded in the Library bundle, before whiteboard.js** (`LAZY_MODULES` in
// app.js), for the reason documents-code.js gives: measured with a scope
// analysis of both files, this file's top level reads nothing from
// whiteboard.js (declarations, tables, `window.wbMapState = null` and two
// window listeners that clear this file's own cache), while whiteboard.js's
// top-level wiring names functions defined here. Listed first, every one of
// them exists before whiteboard.js runs.


// --- maps: a board with a real tree on it (MINDMAP_PLAN.md §5, Phase 2) -----
//
// The backend half (§9) already stores, serves and exports all of this. Until
// this section existed the object renderer drew only `image` and `text`, so a
// map's nodes were in the database, in `GET /tree` and in every export except
// the one place anyone would look for them, the canvas. That is the blocker
// §9.3 names, and everything below is the frontend half of it.
//
// **This is not `wbArrangeMindMap` in whiteboard.js.** That is the concept
// map: whiteboard *cards* (a card is a real note) joined by link sketches,
// with a spanning tree inferred by BFS because a link carries no direction. A
// map node is a `WhiteboardObject` with a real `parent_id`, so its tree is
// stored rather than guessed, and a `topic` can exist with no note behind it.
// MINDMAP_PLAN.md §9.2 records why the two data models stayed separate. They
// share a canvas and nothing else, and neither function here calls that one.


//: What the open board is, as far as maps are concerned: `{type, layout,
//: labels, crossLinks}`, or `null` on an ordinary whiteboard (which is every
//: board that predates this feature, and stays one).
//:
//: On `window` because library.js's gallery asks too, and a module-level
//: `let` here would be invisible to it, the same reason `window.currentBoardId`
//: lives there rather than here.
window.wbMapState = null;


// --- levels (MINDMAP_PLAN.md §14, decisions 38 to 40) ------------------------
//
// The owner, INBOX 641: "I'm still not happy on the mindmap with how the core
// nodes work". Measured (`mc1-mapcore-audit.js`): the centre, a main branch
// and a leaf drew at 13.6px, weight 400, 31px tall, identically. A map is a
// hierarchy, and XMind and Coggle both draw it as one before anybody styles
// anything: the centre big and filled, the main branches heavier, the rest
// quiet. So every topic draws as its level unless told otherwise.


// whiteboard-map-look.js: whiteboard-map-look.js: map topic fill, focus and look helpers. (moved out, L286).
//: **Focus** (§5 item 18, Kumu's): start at one node and reveal the map a
//: step at a time, so a map of two hundred nodes can be read as the six that
//: matter right now.
//:
//: Never persisted, unlike the perspective above: focus is a gesture inside
//: one reading of a map, and coming back tomorrow to a map that only shows
//: four of its nodes, with no memory of having asked for that, is a map that
//: looks broken.
let wbMapFocusState = null;


//: **The note behind a topic, shown on demand** (MINDMAP_PLAN.md decision
//: 18). The help popover's shell (`.help-popover`, placed by
//: `placeHelpPopover`), anchored to the marker or, for a topic with no note
//: yet, to the topic: not a new surface and nothing added to the canvas
//: (decision 5). It holds one plain text box and saves when it closes, the
//: theme dialog's rule that there is no OK for something you watch change.
//: Closed by Escape (spent here, so the map does not also deselect), by a
//: press anywhere else, or by opening another board. An emptied note is no
//: note, and the save is one undo step through `wbMapSetNodeStyle`.
let wbMapNoteState = null;


//: --- drag a branch onto a new parent (MINDMAP_PLAN.md §12.1 item 8) --------
//:
//: Three things, and they are one gesture: dragging a topic takes its branch
//: with it, dropping it on another topic re-parents the branch there, and
//: Ctrl held moves the topic alone and lets its children up to its old parent.


//: The highlight, and the one place it is cleared. A class rather than an
//: inline style: the CSP rejects `style=` and a drop cue that silently did
//: nothing is the fourth shape CLAUDE.md §6 lists.
let wbMapDropTargetId = null;


//: **Which of the two connections a drag is about to make, while it is in
//: flight** (MINDMAP_PLAN §13c's remainder: "nothing says which kind a drag
//: is about to make while it is in flight, only after it lands"). The topic
//: under the pointer wears the answer: the accent ring the branch drag
//: already uses for "lands under this" when the release will join the tree,
//: a dashed muted ring when it will be a cross-link; the preview line is
//: dashed for a cross-link; and the announcer says it in words, once per
//: change. Transient, so decision 5 (nothing added to the resting canvas)
//: holds. Returns the kind, or null when the pointer is not on a topic.
let wbMapLinkCueState = null;


//: A node's drawn size. The DOM first, because a map node is `height: auto`
//: (its text decides how tall it is, so nothing can clip) and the stored
//: `height` column is therefore only ever an approximation of it. Falls back
//: to the stored value, then to the creation defaults, for a node that is not
//: in the DOM at all, collapsed away, or being laid out before first paint.
//:
//: **Measured once per node between renders, not once per edge per frame**
//: (MINDMAP_PLAN.md §13a). Every edge redraw asks this for both of its ends,
//: and a drag redraws every edge of every topic it is carrying, so the two
//: lines below used to run a document-wide attribute query and a layout read
//: a few thousand times inside a single frame. A CPU profile of one 500-topic
//: drag put `querySelector` and this function's own `offsetWidth`/
//: `offsetHeight` reads at the top of the list by a wide margin; nothing else
//: on the drag path came close, and the maths around them was noise.
//:
//: A map node's *size* cannot change without something that also clears this:
//: a render (which rebuilds the element), the size grip (which deletes its
//: own node's entry as it drags), or the end of any gesture. Its *position*
//: changes constantly during a drag and is not cached here, because position
//: is read from the datum, not from the DOM. Only a real measurement is
//: cached: the fallback below is what a node that has not been laid out yet
//: returns, and freezing that would keep the wrong number after first paint.
let wbMapNodeSizeCache = null;


// --- editing a map ----------------------------------------------------------
//
// Obsidian Canvas Mindmap's set (§5 item 5), which is the de-facto standard:
// Tab is a child, Enter a sibling, Shift+Tab outdents, the arrows walk the
// tree, F2 renames and Delete takes the subtree. The point of copying it
// rather than inventing one is that these are the gestures that make a mind
// map fast; dragging boxes one at a time is a drawing tool with a tree drawn
// on it.


//: Add a child of `parentId`, select it, tidy its branch and open it for
//: typing. **A new branch is an empty thought, so it opens ready to be typed**
//:, the same rule (and the same wording) the concept map's own branch gesture
//: follows further up this file; a node that makes you go and find the way to
//: name it is the difference between a mind-mapping tool and a diagram editor.
//: **What is typed while a new topic is on its way is the topic's text**
//: (INBOX 445). Tab and Enter make the topic on the server before its editor
//: opens, 130ms at the median and 300ms at p95 on a sixty-topic map
//: (wbmapaudit.js), and every key typed in that window went to the canvas as
//: a shortcut: measured, "First branch" typed straight after Tab saved as "st
//: branch", the F having turned on focus mode on the way. The keys are held
//: here (`wbMapCatchTypeahead`, called first by the board's key handler, and
//: `wbOwnsChord`, which keeps the app's own shortcuts off them) and written
//: into the editor when it opens.
let wbMapTypeahead = null;


//: **A new topic is on the canvas and open for typing before the server has
//: answered** (audit FEAT-02, 2026-10-05). Tab used to wait for the POST,
//: then tidy and render the whole map, then wait for the tidy's save, then
//: render the whole map again: 830 to 2,000ms from the key to an editable
//: topic at 300 topics, measured, and growing with the map. Now the topic is
//: made here as a provisional row with a negative id, laid out by the same
//: tidy (positions only, applied as transforms), drawn by one render, and
//: opened for typing; the POST, the order, the tidy's save and the Undo step
//: follow in the background (`wbMapAdoptProvisional`). A save that reaches
//: the topic first waits for its real id (`wbSaveObject`), and a child added
//: under it waits for the same thing here.
let wbMapProvisionalSeq = 0;


document.addEventListener("paste", (event) => {
  if (event.defaultPrevented || typeof wbIsMap !== "function" || !wbIsMap()) return;
  const canvas = wbInstances.container();
  if (!canvas?.getClientRects().length) return;
  const target = event.target;
  if (target?.closest?.("input, textarea, select, [contenteditable='true'], [contenteditable='plaintext-only'], dialog, .modal-overlay")) return;
  const data = event.clipboardData;
  if (!data || [...(data.items || [])].some((item) => item.kind === "file")) return;
  //: The board's own copy is the board's paste: read here as words too, one Ctrl+V made two topics (L-mindmap-8501).
  if (wbClipboard?.stamp && (data.getData("text/html") || "").includes(`content="${wbClipboard.stamp}"`)) return;
  const text = data.getData("text/plain") || "";
  if (!text.trim()) return;
  event.preventDefault();
  wbMapPasteWithChip(text);
});


// --- tidy: Reingold–Tilford with variable node sizes (§5 item 6) ------------
//
// Implemented here rather than pulled in, because the app is offline-first and
// there is no CDN to pull from, and because `graph.js` already hand-rolls its
// own layout, so this is a sibling of existing code rather than a new
// dependency. The reference is Buchheim, Jünger and Leipert's linear-time form
// of Reingold–Tilford, with d3-flextree's extension: the distance between two
// nodes is half of each one's own size plus a gap, instead of a constant.
// Variable sizes are not a nicety here, a map node is as tall as its text.
//
// The breadth axis (siblings) is exact, per node. The depth axis is one offset
// per level, taken from the widest node on that level: that is what `d3.tree`
// itself does, and a per-node depth would let two nodes on the same level sit
// at different distances from the root, which reads as a broken tree rather
// than a tidy one.


//: **On a map, one connection tool that looks like the map's own lines**
//: (INBOX 392, the owner: "the connections in the bottom bar are different
//: from the ones the mind map nodes use"). A board offers a straight and a
//: curved link because a board has no line style of its own; a map does
//: (Straight, Curve or Elbow, `edge_style`), and offering two generic shapes
//: beside it said a cross-link was a different kind of drawing. So a map
//: shows one tool, drawn in the map's style and dashed (a cross-link's own
//: mark, §13c), and what it draws follows the same style.
//: **A cross-link on a map is drawn by the map, not by the board** (owner,
//: with a screenshot: "these links I drew using the cross-link tools are
//: different from the ones between the other mind map nodes ... I want them
//: to be the same"). Measured on that map: the branches were tapered ribbons
//: in their branch's colour leaving each topic's facing side, and the
//: cross-link was a 3px straight cyan line from the bottom anchor of one
//: topic, because a link is a board sketch and was drawn with the pen's
//: colour and the board's link geometry. So between two topics this returns
//: the branch drawing itself: `wbMapEdgePathD` and `wbMapRibbonD` between
//: the two topics' facing sides, in the map's line style, weight and taper,
//: coloured like the source topic's branch. A stand-in child carries only
//: the map's style, so the target's own tree edge (its bend, its slide) is
//: not borrowed. `null` off a map, for any end that is not a topic, and for
//: a link someone has bent by hand, which keeps the board's own bent curve.
//: Built once per render pass (the microtask reset), since a render asks
//: for every link and the index and colours are a walk of the whole map.
let wbMapCrossLinkMemo = null;


// whiteboard-map-strip.js: whiteboard-map-strip.js: the map's topic strip, its sync with the selected node  (moved out, L286).
//: A guard, not a convenience. `enhanceSelect` mirrors the real `<select>`
//: into its own opener on the `change` event only, so a value written here
//: without dispatching one leaves the visible control reading the previous
//: node's value. Dispatching it lands in this file's own change handlers,
//: which would then save the value straight back onto the node: this flag is
//: what tells them the change came from the sync rather than from a person.
let wbMapStripSyncing = false;

//: The node the open ring belongs to. Read at click time by every slot, so a
//: ring still showing across a render acts on the node it was opened for rather
//: than on whatever is selected now.
let wbMapRadialFor = null;


//: --- the link radial (MINDMAP_PLAN.md §12.1 item 4) -------------------------
//:
//: The same ring, on the line rather than on the topic. Every slot writes to
//: the **child**, because a tree edge has no row of its own: it is
//: `parent_id`, and the child is the end of it with exactly one incoming line.
//:
//: **Coggle's plain left-click on a line opens the colour wheel alone, and
//: that is deliberately not copied.** A left-click on this canvas is how you
//: clear a selection, and a tree edge is a 2px line inside a 16px target: a
//: near-miss would open a colour picker you did not ask for, on a branch you
//: were only trying to click past. The ring is the same gesture as the node's
//: (right-click, or hold on a touch screen), which is one gesture to learn
//: rather than two, and the colour well is a slot inside it.
let wbMapLinkRadialFor = null;
//: **The same ring, on the map's other kind of connection** (MINDMAP_PLAN
//: §13c). A map has two: the branch, which is the child's own `parent_id` and
//: is therefore stored on the child, and the cross-link, which is a link
//: sketch naming both ends. §13.2 measured what that cost a person: a
//: right-click on a branch opened this ring, a right-click on a cross-link
//: opened the *board's* flat menu and its context bar, so the same gesture on
//: two lines that sit beside each other gave two different surfaces with two
//: different vocabularies. One ring, told which kind it is on, is the fix
//: §13's decision 2 asked for: "the data keeps two kinds of connection; the
//: controls stop having two."
let wbMapLinkRadialCross = null;


//: --- Boundaries and summaries (MINDMAP_PLAN.md decisions 19 and 20) --------
//:
//: Both are drawn from where the topics are, on every render and every drag
//: frame (the selection bar's frame), so they grow, fold and move with the
//: branch and there is nothing stored about where they sit. A boundary goes
//: under the lines, a summary's brace and words over them; both in the
//: branch's colour, so the branch colour well is their colour control.


//: The siblings a summary on `node` covers: it and the ones after it.
function wbMapSummaryRun(index, node) {
  const span = Math.max(1, Math.round(Number(node.data?.summary_span) || 1));
  const siblings = wbMapSiblingsOf(index, node);
  const at = siblings.findIndex((s) => s.id === node.id);
  return at < 0 ? [node] : siblings.slice(at, at + span);
}

//: A cloud: the box's four sides as runs of outward bumps, drawn clockwise
//: so every arc's sweep puts its bulge outside.
function wbMapCloudD(x, y, w, h) {
  const bump = 26;
  const nx = Math.max(2, Math.round(w / bump));
  const ny = Math.max(2, Math.round(h / bump));
  const sx = w / nx;
  const sy = h / ny;
  const across = `a${sx / 2} ${Math.min(sx / 2, 9)} 0 0 1`;
  const down = `a${Math.min(sy / 2, 9)} ${sy / 2} 0 0 1`;
  let d = `M${x} ${y}`;
  for (let i = 0; i < nx; i += 1) d += ` ${across} ${sx} 0`;
  for (let i = 0; i < ny; i += 1) d += ` ${down} 0 ${sy}`;
  for (let i = 0; i < nx; i += 1) d += ` ${across} ${-sx} 0`;
  for (let i = 0; i < ny; i += 1) d += ` ${down} 0 ${-sy}`;
  return `${d} Z`;
}

//: A brace along one side of `box`, its tip pointing away from the parent.
//: Worked out along the side (`a`) and outwards from it (`o`), then turned
//: onto the side, so all four sides are one drawing.
function wbMapBraceGeometry(side, box) {
  const horizontal = side === "left" || side === "right";
  const a1 = horizontal ? box.minY : box.minX;
  const a2 = horizontal ? box.maxY : box.maxX;
  const am = (a1 + a2) / 2;
  const base = side === "right" ? box.maxX + WB_MAP_BRACE_GAP
    : side === "left" ? box.minX - WB_MAP_BRACE_GAP
    : side === "bottom" ? box.maxY + WB_MAP_BRACE_GAP
    : box.minY - WB_MAP_BRACE_GAP;
  const sign = side === "right" || side === "bottom" ? 1 : -1;
  const at = (a, o) => (horizontal ? `${base + sign * o} ${a}` : `${a} ${base + sign * o}`);
  const r = Math.min(10, (a2 - a1) / 4);
  const h = WB_MAP_BRACE_W / 2;
  const d = [
    `M${at(a1, 0)}`, `Q${at(a1, h)} ${at(a1 + r, h)}`, `L${at(am - r, h)}`,
    `Q${at(am, h)} ${at(am, WB_MAP_BRACE_W)}`, `Q${at(am, h)} ${at(am + r, h)}`,
    `L${at(a2 - r, h)}`, `Q${at(a2, h)} ${at(a2, 0)}`,
  ].join(" ");
  const out = WB_MAP_BRACE_W + 8;
  const tip = horizontal ? { x: base + sign * out, y: am } : { x: am, y: base + sign * (out + (sign > 0 ? 8 : 0)) };
  const anchor = side === "right" ? "start" : side === "left" ? "end" : "middle";
  return { d, tip, anchor };
}

function wbMapStructureGroup(zoomGroup, cls, before) {
  let group = zoomGroup.querySelector(`:scope > .${cls}`);
  if (!group) {
    group = document.createElementNS("http://www.w3.org/2000/svg", "g");
    group.setAttribute("class", cls);
    group.setAttribute("aria-hidden", "true");
    zoomGroup.insertBefore(group, before);
  }
  return group;
}

function wbMapStructureText(cls, x, y, anchor, words, colour) {
  const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
  text.setAttribute("class", cls);
  text.setAttribute("x", String(x));
  text.setAttribute("y", String(y));
  text.setAttribute("text-anchor", anchor);
  text.setAttribute("dominant-baseline", "middle");
  text.textContent = words;
  if (colour) text.style.setProperty("--wb-boundary", colour);
  return text;
}

function wbRenderMapStructure() {
  const zoomGroup = wbInstances.layer("wb-zoom-group");
  if (!zoomGroup) return;
  wbMarkZoomFar.again();
  const marked = wbIsMap() && (wbState.objects || []).some((o) => o.data?.boundary || o.data?.summary || o.data?.topic_sticky);
  if (!marked) {
    zoomGroup.querySelector(":scope > .wb-map-boundaries")?.remove();
    zoomGroup.querySelector(":scope > .wb-map-summaries")?.remove();
    return;
  }
  const NS = "http://www.w3.org/2000/svg";
  const boundaries = wbMapStructureGroup(zoomGroup, "wb-map-boundaries", zoomGroup.firstChild);
  const edges = zoomGroup.querySelector(":scope > .wb-map-edges");
  const summaries = wbMapStructureGroup(zoomGroup, "wb-map-summaries", edges ? edges.nextSibling : boundaries.nextSibling);
  //: Under the lines, always: a render can put the edge group first again.
  if (zoomGroup.firstChild !== boundaries) zoomGroup.insertBefore(boundaries, zoomGroup.firstChild);
  const index = wbMapIndex();
  const hidden = wbMapConcealed(index);
  const colors = wbMapNodeColors(index);
  const tint = (id) => colors.get(id) || "var(--accent)";
  const shapes = [];
  const marks = [];
  for (const node of index.nodes) {
    if (hidden.has(node.id)) continue;
    const style = node.data?.boundary;
    if (style) {
      //: A lasso'd set (`boundary_set`) is the union of those topics; else the branch.
      const box = Array.isArray(node.data?.boundary_set) ? wbMapLazy.setBox(index, hidden, node.data.boundary_set) : wbMapBranchBox(index, hidden, node.id);
      if (box) {
        //: Room for what hangs off a topic's edge too (its resize grip, a folded branch's
        //: count): at 12 both lay across the box (L-mindmap-8502).
        const pad = 20;
        const x = box.minX - pad;
        const y = box.minY - pad;
        const w = box.maxX - box.minX + pad * 2;
        const h = box.maxY - box.minY + pad * 2;
        const path = document.createElementNS(NS, "path");
        path.setAttribute("class", `wb-map-boundary wb-map-boundary-${style}`);
        path.setAttribute("data-topic", String(node.id));
        path.setAttribute("d", style === "cloud" ? wbMapCloudD(x, y, w, h)
          : `M${x + 16} ${y} H${x + w - 16} Q${x + w} ${y} ${x + w} ${y + 16} V${y + h - 16} Q${x + w} ${y + h} ${x + w - 16} ${y + h} H${x + 16} Q${x} ${y + h} ${x} ${y + h - 16} V${y + 16} Q${x} ${y} ${x + 16} ${y} Z`);
        //: A named fill (L-mindmap-46) is the sheet's colour for it; none keeps the branch colour.
        if (node.data?.boundary_fill) path.setAttribute("data-fill", node.data.boundary_fill);
        else path.style.setProperty("--wb-boundary", tint(node.id));
        shapes.push(path);
        const label = String(node.data?.boundary_label || "").trim();
        const labelY = y - (style === "cloud" ? 16 : 10);
        if (label) shapes.push(wbMapLazy.labelChip(x + 6, labelY, label), wbMapStructureText("wb-map-boundary-label", x + 6, labelY, "start", label, null));
      }
    }
    const sticky = String(node.data?.topic_sticky || "").trim();
    if (sticky) marks.push(...wbMapLazy.stickyMarks(node, sticky));
    const words = String(node.data?.summary || "").trim();
    const parent = node.parent_id != null ? index.byId.get(node.parent_id) : null;
    if (words && parent) {
      const run = wbMapSummaryRun(index, node).filter((s) => !hidden.has(s.id));
      let box = null;
      let own = null;
      for (const topic of run) {
        const b = wbMapBranchBox(index, hidden, topic.id);
        const size = wbMapNodeSize(topic);
        const o = { minX: topic.x, minY: topic.y, maxX: topic.x + size.w, maxY: topic.y + size.h };
        box = !b ? box : box ? { minX: Math.min(box.minX, b.minX), minY: Math.min(box.minY, b.minY), maxX: Math.max(box.maxX, b.maxX), maxY: Math.max(box.maxY, b.maxY) } : b;
        own = own ? { minX: Math.min(own.minX, o.minX), minY: Math.min(own.minY, o.minY), maxX: Math.max(own.maxX, o.maxX), maxY: Math.max(own.maxY, o.maxY) } : o;
      }
      if (box && own) {
        const ps = wbMapNodeSize(parent);
        const dx = (own.minX + own.maxX) / 2 - (parent.x + ps.w / 2);
        const dy = (own.minY + own.maxY) / 2 - (parent.y + ps.h / 2);
        const side = Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? "right" : "left") : dy >= 0 ? "bottom" : "top";
        const geom = wbMapBraceGeometry(side, box);
        const brace = document.createElementNS(NS, "path");
        brace.setAttribute("class", "wb-map-summary-brace");
        brace.setAttribute("data-topic", String(node.id));
        brace.setAttribute("d", geom.d);
        brace.style.setProperty("--wb-boundary", tint(node.id));
        marks.push(brace, wbMapStructureText("wb-map-summary-label", geom.tip.x, geom.tip.y, geom.anchor, words, null));
      }
    }
  }
  boundaries.replaceChildren(...shapes);
  summaries.replaceChildren(...marks);
}

//: Sets a boundary's or a summary's fields through the topic's one undo step.
async function wbMapSetStructure(node, patch, said = "") {
  await wbMapSetNodeStyle(node, patch);
  renderWhiteboardNow();
  if (said) wbAnnounce(said);
}

//: A boundary's label or a summary's words, asked for in the app's prompt.
//: An empty answer changes nothing (Escape is never destructive; removing is
//: its own row, `wbMapEditLink`'s rule).
async function wbMapAskStructureWords(node, field, question, confirmLabel, extra = {}) {
  const current = String(node.data?.[field] || "");
  const next = String((await promptDialog(question, current, { confirmLabel })) ?? "").trim().slice(0, 80);
  if (!next || (next === current && Object.keys(extra).every((k) => node.data?.[k] === extra[k]))) return false;
  await wbMapSetStructure(node, { [field]: next, ...extra });
  return true;
}

//: A summary over the given topics: the run from the first of them to the
//: last, in sibling order, kept on the first. Siblings only.
async function wbMapSummarise(nodes) {
  const index = wbMapIndex();
  const first = nodes[0];
  if (!first || first.parent_id == null) return;
  const siblings = wbMapSiblingsOf(index, first);
  const places = nodes.map((n) => siblings.findIndex((s) => s.id === n.id));
  if (places.some((at) => at < 0)) {
    toast("A summary covers topics side by side under one parent.", "info");
    return;
  }
  const from = Math.min(...places);
  const to = Math.max(...places);
  const head = siblings[from];
  const made = await wbMapAskStructureWords(head, "summary", "What do these topics come to? A few words beside them.",
    head.data?.summary ? "Change the summary" : "Add the summary", { summary_span: to - from + 1 });
  if (made) wbAnnounce("Summary added.");
}

//: **A map presents by branch** (decision 21): the whole map first, then each
//: trunk's branches in sibling order, each fitted with what of it is showing
//: (a folded branch is its topic). A trunk with nothing under it is a step of
//: its own. The board's bar, keys and Escape (`wbStartPresenting`).
function wbMapPresentSteps() {
  const index = wbMapIndex();
  if (!index.nodes.length) return [];
  const pad = 24;
  const branch = (id) => () => {
    const now = wbMapIndex();
    if (!now.byId.has(id)) return null;
    const b = wbMapBranchBox(now, wbMapConcealed(now), id);
    return b ? { x: b.minX - pad, y: b.minY - pad, w: b.maxX - b.minX + pad * 2, h: b.maxY - b.minY + pad * 2 } : null;
  };
  const named = (id) => () => wbMapLabel(wbMapIndex().byId.get(id) || {}) || "Topic";
  const steps = [{
    title: () => (index.roots.length === 1 ? named(index.roots[0].id)() : "The whole map"),
    box: () => {
      const b = wbContentBounds();
      return b && Number.isFinite(b.minX) ? { x: b.minX - pad, y: b.minY - pad, w: b.maxX - b.minX + pad * 2, h: b.maxY - b.minY + pad * 2 } : null;
    },
  }];
  const hidden = wbMapConcealed(index);
  for (const root of index.roots) {
    if (hidden.has(root.id)) continue;
    const kids = (index.childrenOf.get(root.id) || []).filter((k) => !hidden.has(k.id));
    for (const node of kids.length ? kids : index.roots.length > 1 ? [root] : []) {
      steps.push({ title: named(node.id), box: branch(node.id) });
    }
  }
  return steps;
}

// --- Build up branch by branch (INBOX 1774, MINDMAP_PLAN 2026-11-11) -------
//
//: **Presenting a map from the centre out**, a branch and a level at a time:
//: the central topic(s) alone, then for each branch in the order Present
//: branches walks, the branch topic, then its next level, to its last visible
//: level, then the whole map. A folded branch stays out, so folding first
//: trims the talk. What step i shows is everything revealed in steps 0 to i,
//: worked out from the map, so Home, End, a typed page and the page picker
//: all land right, and Previous hides exactly one step's part. Hidden is a
//: view like Study's (decision 36): nothing is folded, saved or put on the
//: Undo list, so the map is as it was after Escape and a shared map works.
//: Outer to inner is the same steps backwards (End, then Previous).
//: `plan`, `hiddenAt`, `ring`, `depths` and `levels` are pure, so the whole
//: object is the marked region, run in node by
//: `tests/test_map_build_up_1774.py` (the other methods read the board only
//: when called). `run` is the plan being presented.
// WB-MAP-BUILD-BEGIN
const wbMapBuild = {
  on: false,
  hidden: new Set(),
  steps: [],
  run: [],
  //: `folded` is what `wbMapHidden` answers: topics under a folded one.
  plan(index, folded) {
    const out = [];
    const seen = new Set();
    const roots = index.roots.filter((r) => !folded.has(r.id));
    for (const r of roots) seen.add(r.id);
    out.push({ kind: "centre", id: null, root: null, level: 0, reveal: roots.map((r) => r.id) });
    for (const root of roots) {
      for (const branch of index.childrenOf.get(root.id) || []) {
        if (folded.has(branch.id) || seen.has(branch.id)) continue;
        let ring = [branch];
        for (let level = 1; ring.length; level += 1) {
          ring = ring.filter((n) => !seen.has(n.id));
          if (!ring.length) break;
          for (const n of ring) seen.add(n.id);
          out.push({ kind: "branch", id: branch.id, root: root.id, level, reveal: ring.map((n) => n.id) });
          ring = ring.flatMap((n) => (index.childrenOf.get(n.id) || []).filter((k) => !folded.has(k.id)));
        }
      }
    }
    //: Anything the walk did not reach still ends on a whole map.
    const left = index.nodes.filter((n) => !folded.has(n.id) && !seen.has(n.id)).map((n) => n.id);
    out.push({ kind: "whole", id: null, root: null, level: 0, reveal: left });
    return out;
  },
  //: Everything shown at step `at` is the union of steps 0 to `at`; this is
  //: what is not.
  hiddenAt(plan, at) {
    const hidden = new Set(plan.flatMap((s) => s.reveal));
    for (const s of plan.slice(0, at + 1)) for (const id of s.reveal) hidden.delete(id);
    return hidden;
  },
  //: The ring one more or one less level changes: every visible folded
  //: topic at the shallowest depth (`fold` false), or every visible open
  //: topic with a branch at the deepest (`fold` true). A trunk is depth 1.
  ring(index, folded, dir) {
    const depth = wbMapBuild.depths(index);
    const want = dir < 0;
    let best = null;
    let ids = [];
    for (const node of index.nodes) {
      if (folded.has(node.id) || !(index.childrenOf.get(node.id) || []).length) continue;
      if (Boolean(node.data?.collapsed) === want) continue;
      const d = depth.get(node.id);
      if (d === undefined) continue;
      if (best === null || (want ? d > best : d < best)) {
        best = d;
        ids = [];
      }
      if (d === best) ids.push(node.id);
    }
    return { ids, fold: want };
  },
  depths(index) {
    const depth = new Map();
    const queue = index.roots.map((r) => [r, 1]);
    while (queue.length) {
      const [node, d] = queue.shift();
      if (depth.has(node.id)) continue;
      depth.set(node.id, d);
      for (const kid of index.childrenOf.get(node.id) || []) queue.push([kid, d + 1]);
    }
    return depth;
  },
  //: How many levels are showing now.
  levels(index, folded) {
    let most = 0;
    for (const [id, d] of wbMapBuild.depths(index)) if (!folded.has(id)) most = Math.max(most, d);
    return most;
  },
  //: The box a step fits: the trunk's topic plus what of the branch is showing.
  box(at) {
    const step = wbMapBuild.run[at];
    const now = wbMapIndex();
    const pad = 24;
    let ids;
    if (step.kind === "branch") {
      const shown = new Set(wbMapBuild.run.slice(0, at + 1).flatMap((s) => s.reveal));
      ids = [step.root, ...wbMapSubtree(now, step.id).map((n) => n.id).filter((id) => shown.has(id))];
    } else if (step.kind === "centre") {
      ids = step.reveal;
    } else {
      const b = wbContentBounds();
      return b && Number.isFinite(b.minX) ? { x: b.minX - pad, y: b.minY - pad, w: b.maxX - b.minX + pad * 2, h: b.maxY - b.minY + pad * 2 } : null;
    }
    let box = null;
    for (const id of ids) {
      const node = now.byId.get(id);
      if (!node) continue;
      const size = wbMapNodeSize(node);
      const r = { minX: node.x, minY: node.y, maxX: node.x + size.w, maxY: node.y + size.h };
      box = box ? { minX: Math.min(box.minX, r.minX), minY: Math.min(box.minY, r.minY), maxX: Math.max(box.maxX, r.maxX), maxY: Math.max(box.maxY, r.maxY) } : r;
    }
    return box ? { x: box.minX - pad, y: box.minY - pad, w: box.maxX - box.minX + pad * 2, h: box.maxY - box.minY + pad * 2 } : null;
  },
  title(at) {
    const step = wbMapBuild.run[at];
    const name = (id) => wbMapLabel(wbMapIndex().byId.get(id) || {}) || "Topic";
    if (step.kind === "centre") {
      const roots = wbMapIndex().roots;
      return roots.length === 1 ? name(roots[0].id) : "The central topics";
    }
    if (step.kind === "whole") return "The whole map";
    return step.level === 1 ? name(step.id) : `${name(step.id)}, level ${step.level}`;
  },
  start() {
    //: One presentation at a time: a second start would take the camera it already holds.
    if (wbPresent) return;
    const index = wbMapIndex();
    const plan = wbMapBuild.plan(index, wbMapHidden(index));
    if (!plan.some((s) => s.kind === "branch")) {
      toast("Nothing to build up yet: add a branch first.");
      return;
    }
    wbMapBuild.run = plan;
    wbMapBuild.steps = plan.map((s, i) => ({
      title: () => wbMapBuild.title(i),
      box: () => wbMapBuild.box(i),
      reveal: s.reveal,
      enter: () => wbMapBuild.enter(i),
    }));
    wbMapBuild.on = true;
    wbMapBuild.hidden = wbMapBuild.hiddenAt(plan, 0);
    renderWhiteboardNow();
    wbStartPresenting();
    //: The shell could not open (no board to present on): put the map back whole.
    if (!wbPresent) wbMapBuild.end();
  },
  //: The shell calls this as step `at` is shown: set what is hidden from the
  //: step alone, so any jump lands right, and ring what just appeared.
  enter(at) {
    if (!wbMapBuild.on || !wbMapBuild.run[at]) return;
    wbMapBuild.hidden = wbMapBuild.hiddenAt(wbMapBuild.run, at);
    renderWhiteboardNow();
    wbMapBuild.unring();
    if (wbMapBuild.run[at].kind === "whole") return;
    const stage = wbInstances.container();
    for (const id of wbMapBuild.run[at].reveal) {
      stage?.querySelector(`.wb-object[data-id="${id}"]`)?.classList.add("flash-target", "flash");
    }
  },
  unring() {
    for (const el of wbInstances.queryAll(".wb-object.flash-target")) el.classList.remove("flash-target", "flash");
  },
  //: Called by `wbStopPresenting`: the map draws whole again.
  end() {
    if (!wbMapBuild.on) return;
    wbMapBuild.on = false;
    wbMapBuild.hidden = new Set();
    wbMapBuild.steps = [];
    wbMapBuild.run = [];
    wbMapBuild.unring();
    renderWhiteboardNow();
  },
};
// WB-MAP-BUILD-END

// --- Study the map (MINDMAP_PLAN §12.3 item 5, decision 36) ----------------
//
//: **Presenting, with each branch's topics hidden until recalled.** The
//: questions are the trunks' branches that have topics under them, in the
//: order Present branches walks; each step shows the branch topic alone,
//: "Show" (or Enter) draws what is under it, and "Knew it" or "Not yet"
//: marks it and moves on. Hidden is a view, like focus: nothing is folded
//: or written. The marks are kept per map on this device (`wbStudy:<id>`),
//: and a branch missed last time says so in its step.
//: `revealed` holds the note questions whose answer has been shown.
const wbStudy = {
  on: false, hidden: new Set(), revealed: new Set(), steps: [], marks: {}, boardId: null,
  key() {
    return `wbStudy:${wbStudy.boardId}`;
  },
  //: Through the one door to saved settings (prefs.js), which already
  //: survives blocked storage and an unreadable value.
  load() {
    return prefs.json(wbStudy.key(), {}) || {};
  },
  save() {
    try {
      prefs.set(wbStudy.key(), JSON.stringify(wbStudy.marks));
    } catch {
      // storage blocked (a private window): the run still works, unremembered
    }
  },
};

// WB-MAP-STUDY-BEGIN
//: The questions: each trunk's children with a branch under them, in sibling
//: order (`childrenOf` is already sorted), and every topic under each one.
//: Pure, so `tests/test_map_study.py` runs it in node. With `marks` (the
//: map's record on this device) the order is spaced (decision 36): a branch
//: missed last time first, then those due for review (a streak of knowing it
//: waits 0, 1, 3, 7, 14 then 30 days, most overdue first), then any never
//: asked, in the map's order, then those not due yet, soonest first.
function wbMapStudyQuestions(index, marks = null, now = 0) {
  const out = [];
  const under = (id) => {
    const all = [];
    const stack = [...(index.childrenOf.get(id) || [])];
    const seen = new Set();
    while (stack.length) {
      const node = stack.pop();
      if (seen.has(node.id)) continue;
      seen.add(node.id);
      all.push(node.id);
      stack.push(...(index.childrenOf.get(node.id) || []));
    }
    return all;
  };
  for (const root of index.roots) {
    for (const branch of index.childrenOf.get(root.id) || []) {
      const hides = under(branch.id);
      if (hides.length) out.push({ id: branch.id, hides });
    }
  }
  //: **The note behind a topic as the answer** (the plan's open half of item
  //: 5): a topic with a note that is not already a branch question asks for
  //: its note, which "Show" reads out. Appended in map order after the
  //: branches, so the walk through the boxes does not jump back and forth.
  //: A topic under a branch question is out: it is hidden until that branch
  //: is shown, so it has no box to walk to.
  const asked = new Set(out.flatMap((q) => [q.id, ...q.hides]));
  const seen = new Set();
  const walk = (node) => {
    if (seen.has(node.id)) return;
    seen.add(node.id);
    const answer = String(node.data?.note || "").trim();
    if (answer && !asked.has(node.id)) out.push({ id: node.id, hides: [], answer });
    for (const child of index.childrenOf.get(node.id) || []) walk(child);
  };
  for (const root of index.roots) walk(root);
  if (!marks || !Object.keys(marks).length) return out;
  const rank = (q) => {
    const m = marks[q.id];
    if (!m) return [2, 0];
    if (m.last === "missed") return [0, m.at || 0];
    const over = now - (m.at || 0) - [0, 1, 3, 7, 14, 30][Math.min(m.streak || 1, 5)] * 86400000;
    return over >= 0 ? [1, -over] : [3, -over];
  };
  const keyed = out.map((q, i) => ({ q, i, r: rank(q) }));
  keyed.sort((a, b) => a.r[0] - b.r[0] || a.r[1] - b.r[1] || a.i - b.i);
  return keyed.map((k) => k.q);
}

//: What "Recalled 3 of 5" counts, and the line a step carries from last time.
function wbMapStudyTally(questions, marks) {
  const knew = questions.filter((q) => marks[q.id]?.last === "knew").length;
  const missed = new Set(questions.filter((q) => marks[q.id]?.last === "missed").map((q) => q.id));
  return { knew, of: questions.length, missed };
}
// WB-MAP-STUDY-END

//: The steps the presenting shell walks: one per question, fitted to what
//: is showing of the branch (the question alone, then the answer).
function wbMapStudySteps() {
  const pad = 24;
  return wbStudy.steps.map((q) => ({
    id: q.id,
    title: () => {
      const label = wbMapLabel(wbMapIndex().byId.get(q.id) || {}) || "Topic";
      const shown = wbMapStudyShown(q);
      const was = wbStudy.marks[q.id]?.last === "missed" ? " (not yet, last time)" : "";
      if (q.answer) return shown ? `${label}: ${q.answer.replace(/\s+/g, " ")}` : `What is the note on “${label}”?${was}`;
      return shown ? label : `What is under “${label}”?${was}`;
    },
    box: () => {
      const now = wbMapIndex();
      if (!now.byId.has(q.id)) return null;
      const b = wbMapBranchBox(now, wbMapConcealed(now), q.id);
      return b ? { x: b.minX - pad, y: b.minY - pad, w: b.maxX - b.minX + pad * 2, h: b.maxY - b.minY + pad * 2 } : null;
    },
  }));
}

//: Whether a question's answer is on screen: its branch drawn, or its note read.
function wbMapStudyShown(q) {
  return q.answer ? wbStudy.revealed.has(q.id) : !q.hides.some((id) => wbStudy.hidden.has(id));
}

//: `inOrder` asks in the map's order instead of the spaced one.
function wbMapStartStudy({ inOrder = false } = {}) {
  const marks = wbStudy.load();
  const questions = wbMapStudyQuestions(wbMapIndex(), inOrder ? null : marks, Date.now());
  if (!questions.length) {
    toast("Nothing to recall yet: a branch with topics under it, or a topic with a note, is a question.");
    return;
  }
  wbStudy.on = true;
  wbStudy.boardId = window.currentBoardId;
  wbStudy.steps = questions;
  wbStudy.hidden = new Set(questions.flatMap((q) => q.hides));
  wbStudy.revealed = new Set();
  wbStudy.marks = marks;
  renderWhiteboardNow();
  wbStartPresenting();
  wbMapStudySyncBar();
  //: After the shell's own focus on Next (a frame on), so Enter shows.
  wbMapCache.defer(() => document.getElementById("wb-study-show")?.focus({ preventScroll: true }), 2);
}

//: Show, then the two marks: the bar's study buttons follow the step.
function wbMapStudySyncBar() {
  const step = wbStudy.on && wbPresent ? wbStudy.steps[wbPresent.at] : null;
  const shown = step ? wbMapStudyShown(step) : false;
  document.getElementById("wb-study-show")?.classList.toggle("hidden", !step || shown);
  document.getElementById("wb-study-knew")?.classList.toggle("hidden", !step || !shown);
  document.getElementById("wb-study-missed")?.classList.toggle("hidden", !step || !shown);
}

function wbMapStudyShow() {
  const step = wbPresent && wbStudy.steps[wbPresent.at];
  if (!step) return;
  for (const id of step.hides) wbStudy.hidden.delete(id);
  if (step.answer) wbStudy.revealed.add(step.id);
  renderWhiteboardNow();
  wbPresentShow(wbPresent.at);
  wbMapStudySyncBar();
  document.getElementById("wb-study-knew")?.focus({ preventScroll: true });
}

function wbMapStudyMark(knew) {
  const step = wbPresent && wbStudy.steps[wbPresent.at];
  if (!step) return;
  const was = wbStudy.marks[step.id] || { knew: 0, missed: 0 };
  //: `streak` (times in a row it was known) and `at` (when) place it in the spaced order.
  wbStudy.marks[step.id] = { ...was, [knew ? "knew" : "missed"]: (was[knew ? "knew" : "missed"] || 0) + 1, last: knew ? "knew" : "missed", streak: knew ? (was.last === "knew" ? was.streak || 1 : 0) + 1 : 0, at: Date.now() };
  wbStudy.save();
  if (wbPresent.at < wbStudy.steps.length - 1) {
    wbPresentShow(wbPresent.at + 1);
    wbMapStudySyncBar();
    document.getElementById("wb-study-show")?.focus({ preventScroll: true });
    return;
  }
  const tally = wbMapStudyTally(wbStudy.steps, wbStudy.marks);
  wbStopPresenting();
  toast(voiceLine("done", `Recalled ${tally.knew} of ${tally.of} branches`));
}

//: Called by `wbStopPresenting`: the map draws whole again.
function wbMapEndStudy() {
  if (!wbStudy.on) return;
  wbStudy.on = false;
  wbStudy.hidden = new Set();
  wbStudy.revealed = new Set();
  wbMapStudySyncBar();
  renderWhiteboardNow();
}

// --- The outline (MINDMAP_PLAN §12.2 item 8, the audit's M3) ---------------
//
//: **The map as an indented list, edited in place and kept in step both
//: ways** (decision 33). A panel beside the canvas (the board sidebar's
//: place and shell, `.whiteboard-sidebar`), one text field per topic in the
//: tree's own order (`wbMapIndex`, siblings by `wbMapBySiblingOrder`), so
//: the outline, the exports and the canvas agree. The keys are an outliner's
//: (Workflowy, XMind's outliner): Enter adds a topic after this one, Tab
//: makes it a child of the one above, Shift+Tab moves it out a level,
//: Backspace on an empty topic removes it, the arrows move between rows, and
//: Escape hands the keys back to the canvas. Every change goes through the
//: canvas's own functions (the add, `wbMapTransplant`, `wbMapOutdent`, the
//: rename's save), so Undo, the tidy and the server are the canvas's. Typing
//: draws the topic's label on the canvas as it goes, without a render; the
//: name is saved when the row is left.
//: Set while the outline's Enter makes a topic, so the add path opens the
//: outline's row for typing instead of the canvas editor (`wbMapEditNode`).
const wbOutlineState = { adding: false };

//: The outline is the sidebar's Outline tab (WHITEBOARD_PLAN decision 26), so
//: it is open while that tab is the one showing.
function wbOutlineShowing() {
  const panel = document.getElementById("wb-sidebar-panel");
  return Boolean(panel && !panel.classList.contains("hidden") && wbSideState().tab === "outline" && wbIsMap());
}

function wbOutlineToggle(on = !wbOutlineShowing()) {
  if (on && wbIsMap()) wbOpenSidebar("outline", { focus: false });
  else if (!on && wbOutlineShowing()) wbCloseSidebar();
}

//: A map opening, or the board switching to one that is not: the sidebar
//: keeps its own tab (`wbSyncSidebarKind`); the rows and the switch follow.
function wbOutlineAfterSurface() {
  wbOutlineSync(true);
}

//: The selected topic's row, or the first, takes the keys.
function wbOutlineFocusSelected() {
  const tree = document.getElementById("wb-outline-tree");
  const row = tree?.querySelector('.wb-outline-row[aria-selected="true"]') || tree?.querySelector(".wb-outline-row");
  if (row?._node) wbOutlineFocus(row._node);
}

function wbOutlineRowsNow() {
  const index = wbMapIndex();
  const rows = [];
  const walk = (node, depth) => {
    rows.push({ node, depth });
    for (const child of index.childrenOf.get(node.id) || []) walk(child, depth + 1);
  };
  for (const root of index.roots) walk(root, 1);
  return rows;
}

function wbOutlineRowEl(node, depth) {
  const row = document.createElement("div");
  row.className = "wb-outline-row";
  row.setAttribute("role", "treeitem");
  row.setAttribute("aria-level", String(depth));
  row.style.setProperty("--outline-depth", String(depth - 1));
  row._node = node;
  const field = document.createElement("input");
  field.type = "text";
  field.className = "wb-outline-text";
  field.value = wbMapLabel(node);
  field.setAttribute("aria-label", `Topic, level ${depth}`);
  field.spellcheck = true;
  //: **A row reads until it is asked to be edited** (INBOX 792, the owner: "i
  //: dont think i should be typing in these outline options in the sidebar
  //: unless i like double click on them or press an edit button"). A read-only
  //: field still takes focus and the arrow keys, so the list walks like a
  //: tree; a double click, F2, Enter or the pencil on the row opens it
  //: (`wbOutlineEdit`), Enter saves and Escape puts the old name back.
  field.readOnly = true;
  row.appendChild(field);
  //: A reference's name is the note or file behind it, not the map's to edit.
  if (node.kind !== "topic") {
    field.title = "Its name comes from the linked item";
    field.setAttribute("aria-description", "This topic's name comes from the item it points at. Press F2 on the map to give it a caption.");
  } else {
    const pencil = document.createElement("button");
    pencil.type = "button";
    pencil.className = "ghost small icon-only wb-outline-edit";
    pencil.tabIndex = -1;
    pencil.title = "Rename this topic (F2)";
    pencil.setAttribute("aria-label", "Rename this topic");
    setLabel(pencil, "ph:pencil-simple");
    row.appendChild(pencil);
  }
  //: The topic's markers and due day, then its labels, as cells under its
  //: words (decision 34): the canvas's own painting, so the two agree.
  const cells = document.createElement("div");
  cells.className = "wb-outline-cells";
  const marks = document.createElement("span");
  marks.className = "wb-map-markers wb-outline-marks";
  const tags = document.createElement("span");
  tags.className = "wb-outline-tags";
  cells.append(marks, tags);
  row.appendChild(cells);
  wbMarkerUi.match.cells(row);
  return row;
}

//: Brings a row's cells up to date; each repaints only when its content changed.
function wbOutlineEditing(row) {
  return Boolean(row?.classList.contains("is-editing"));
}

//: Opens a row's field for typing; `select` takes the whole name so the first
//: key replaces it, as a new topic's "New topic" is.
function wbOutlineEdit(row, { select = false } = {}) {
  const field = row?.firstChild;
  if (!field || row._node.kind !== "topic") return;
  row.classList.add("is-editing");
  field.readOnly = false;
  field.focus({ preventScroll: true });
  if (select) field.select();
  else field.setSelectionRange(field.value.length, field.value.length);
}

//: Back to reading. `cancel` puts the saved name back first, on the canvas too.
function wbOutlineStopEdit(row, { cancel = false } = {}) {
  const field = row?.firstChild;
  if (!field) return;
  if (cancel) {
    field.value = wbMapLabel(row._node);
    wbOutlineMirror(row._node, field.value);
  }
  field.readOnly = true;
  row.classList.remove("is-editing");
}

//: Called after every render of the board (`wbScheduleRender`,
//: `renderWhiteboardNow`): rows rebuilt only when the tree's shape changed,
//: otherwise only the names and the selection mark are brought up to date,
//: and never the field being typed in.
function wbOutlineSync(force = false) {
  if (!wbOutlineShowing()) return;
  const tree = document.getElementById("wb-outline-tree");
  if (!tree) return;
  const rows = wbOutlineRowsNow();
  const shape = rows.map((r) => `${r.node.id}:${r.depth}`).join(",");
  const focused = tree.contains(document.activeElement) ? document.activeElement : null;
  const selected = wbSelectedItem?.kind === "object" ? wbSelectedItem.id : null;
  if (force || shape !== tree.dataset.shape) {
    //: The field being typed in survives a rebuild whole: its text (not yet
    //: saved) and its selection, so a new topic adopting its real id while
    //: "New topic" is selected does not leave the next key typed before it.
    const focusNode = focused?.closest(".wb-outline-row")?._node || null;
    const wasEditing = wbOutlineEditing(focused?.closest(".wb-outline-row"));
    const typing = focused
      ? { value: focused.value, start: focused.selectionStart, end: focused.selectionEnd }
      : null;
    tree.replaceChildren(...rows.map((r) => wbOutlineRowEl(r.node, r.depth)));
    tree.dataset.shape = shape;
    if (focusNode) {
      wbOutlineFocus(focusNode);
      const row = wbOutlineRowOf(focusNode);
      const field = row?.firstChild;
      if (field && field === document.activeElement) {
        if (wasEditing) wbOutlineEdit(row);
        field.value = typing.value;
        field.setSelectionRange(typing.start, typing.end);
      }
    }
  }
  const now = tree.contains(document.activeElement) ? document.activeElement : null;
  let at = 0;
  for (const row of tree.children) {
    const field = row.firstChild;
    const label = wbMapLabel(row._node);
    if (!(field === now && wbOutlineEditing(row)) && field.value !== label) field.value = label;
    row.setAttribute("aria-selected", String(row._node.id === selected));
    wbMarkerUi.match.cells(row, rows[at++].node);
  }
}

function wbOutlineRowOf(node) {
  const tree = document.getElementById("wb-outline-tree");
  if (!tree) return null;
  for (const row of tree.children) if (row._node === node || row._node.id === node.id) return row;
  return null;
}

function wbOutlineFocus(node, { caret = null, select = false } = {}) {
  const field = wbOutlineRowOf(node)?.firstChild;
  if (!field) return;
  field.focus({ preventScroll: true });
  field.scrollIntoView({ block: "nearest" });
  if (select) wbOutlineEdit(wbOutlineRowOf(node), { select: true });
  else {
    const at = caret == null ? field.value.length : Math.min(caret, field.value.length);
    field.setSelectionRange(at, at);
  }
}

//: The name on the canvas as it is typed, without a render: the label's own
//: inline drawing, the one a rename on the canvas ends with.
function wbOutlineMirror(node, text) {
  const el = wbInstances.query(`.wb-object[data-id="${node.id}"] .wb-map-text`);
  if (el && el !== document.activeElement) (wbMapInlineText(el, text), wbTextLinks(el));
}

//: The rename's save, as the canvas makes it: one Undo step for a real
//: change, folded into the add while the topic is still new (FEAT-15).
async function wbOutlineCommit(node, field) {
  if (node.kind !== "topic") return;
  const live = (wbState.objects || []).find((o) => o === node || o.id === node.id);
  if (!live) return;
  const edited = field.value.trim() || WB_MAP_NEW_TOPIC;
  if (live.data.content === edited) return;
  if (live._creating) await live._creating;
  wbHistoryFor();
  const top = wbStacks.undo[wbStacks.undo.length - 1];
  const madeIt = (e) => e?.action === "create" && e.kind === "object" && e.id === live.id;
  if (!(live._fresh && (madeIt(top) || (top?.action === "batch" && top.entries.some(madeIt))))) {
    wbPushUndo({ action: "move", kind: "object", id: live.id, before: WB_KIND_INFO.object.payload(live) });
  }
  delete live._fresh;
  live.data = { ...live.data, content: edited };
  const step = wbStacks.undo[wbStacks.undo.length - 1];
  await wbSaveObject(live);
  wbBuildMapNode.nameMap(live);
  wbScheduleRender();
  //: The canvas rename's own rule: a new name is a new size, so the layout makes room.
  wbMapNodeSizeCache?.delete(live.id);
  await wbMapTidy.makeRoom(live, step);
}

async function wbOutlineIndent(node, field) {
  await wbOutlineCommit(node, field);
  if (node._creating && !(await node._creating)) return;
  const index = wbMapIndex();
  const siblings = wbMapSiblingsOf(index, node);
  const above = siblings[siblings.findIndex((s) => s.id === node.id) - 1];
  if (!above) {
    wbAnnounce("This topic is already the first in its branch.");
    return;
  }
  const kids = index.childrenOf.get(above.id) || [];
  const order = wbMapKeyBetween(kids[kids.length - 1] || null, null);
  if (order != null) {
    node.data = { ...node.data, order };
    await wbSaveObject(node);
  }
  await wbMapTransplant(node, above.id, false, { via: "outline" });
  wbOutlineSync(true);
  wbOutlineFocus(node, { caret: field.selectionStart });
}

async function wbOutlineOutdent(node, field) {
  await wbOutlineCommit(node, field);
  if (node._creating && !(await node._creating)) return;
  const index = wbMapIndex();
  const parent = node.parent_id != null ? index.byId.get(node.parent_id) : null;
  if (!parent) {
    wbAnnounce("This is already a top-level topic.");
    return;
  }
  //: Right after its old parent, where an outliner puts it, rather than
  //: wherever its old key happens to sort among its new siblings.
  const aunts = wbMapSiblingsOf(index, parent);
  const next = aunts[aunts.findIndex((s) => s.id === parent.id) + 1] || null;
  node.data = { ...node.data, order: wbMapKeyBetween(parent, next) };
  await wbSaveObject(node);
  await wbMapOutdent(node.id);
  wbOutlineSync(true);
  wbOutlineFocus(node, { caret: field.selectionStart });
}

async function wbOutlineAddAfter(node, field) {
  await wbOutlineCommit(node, field);
  wbOutlineState.adding = true;
  try {
    await wbMapAddSibling(node.id);
  } finally {
    wbOutlineState.adding = false;
  }
}

//: The add path's hand-over (`wbMapEditNode`): the new row, selected so the
//: first key replaces "New topic", as the canvas editor does.
function wbOutlineTakeNewTopic(id) {
  wbOutlineSync(true);
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (node) wbOutlineFocus(node, { select: true });
}

async function wbOutlineRemoveEmpty(node) {
  const index = wbMapIndex();
  if ((index.childrenOf.get(node.id) || []).length || index.nodes.length <= 1) return false;
  const rows = wbOutlineRowsNow();
  const at = rows.findIndex((r) => r.node.id === node.id);
  const before = rows[at - 1]?.node || rows[at + 1]?.node || null;
  if (node._creating) await node._creating;
  await wbMapDeleteSubtree(node.id);
  wbOutlineSync(true);
  if (before) {
    selectWbItem("object", before.id);
    wbOutlineFocus(before);
  }
  return true;
}

function wbOutlineStep(field, by) {
  const rows = [...document.getElementById("wb-outline-tree").children];
  const at = rows.indexOf(field.closest(".wb-outline-row"));
  const to = rows[at + by];
  if (to) wbOutlineFocus(to._node);
}

//: The outline panel is part of the board canvas, built when a board first opens (row 21).
onSurface("board", () => {
  document.getElementById("wb-outline-tree")?.addEventListener("input", (event) => {
    const row = event.target.closest(".wb-outline-row");
    if (row && row._node.kind === "topic" && wbOutlineEditing(row)) wbOutlineMirror(row._node, event.target.value);
  });

  //: An input always matches `:focus-visible`, so a click wore the keyboard's ring; the stylesheet drops it by this class.
  document.getElementById("wb-outline-tree")?.addEventListener("pointerdown", (event) => event.currentTarget.classList.add("by-pointer"));

  document.getElementById("wb-outline-tree")?.addEventListener("dblclick", (event) => {
    const row = event.target.closest(".wb-outline-row");
    if (row && event.target.matches(".wb-outline-text")) wbOutlineEdit(row);
  });

  document.getElementById("wb-outline-tree")?.addEventListener("click", (event) => {
    const pencil = event.target.closest(".wb-outline-edit");
    if (pencil) wbOutlineEdit(pencil.closest(".wb-outline-row"), { select: true });
  });

  document.getElementById("wb-outline-tree")?.addEventListener("focusin", (event) => {
    const row = event.target.closest(".wb-outline-row");
    if (!row || row._node.id < 0) return;
    if (wbSelectedItem?.kind !== "object" || wbSelectedItem.id !== row._node.id) selectWbItem("object", row._node.id);
    for (const other of row.parentElement.children) other.setAttribute("aria-selected", String(other === row));
  });

  document.getElementById("wb-outline-tree")?.addEventListener("focusout", (event) => {
    const row = event.target.closest(".wb-outline-row");
    if (!row || !event.target.matches(".wb-outline-text")) return;
    if (wbOutlineEditing(row)) wbOutlineStopEdit(row);
    wbOutlineCommit(row._node, event.target);
  });

  document.getElementById("wb-outline-tree")?.addEventListener("keydown", (event) => {
    event.currentTarget.classList.remove("by-pointer");
    const field = event.target;
    const row = field.closest?.(".wb-outline-row");
    if (!row || event.ctrlKey || event.metaKey || event.altKey) return;
    if (!field.matches(".wb-outline-text")) return;
    const node = row._node;
    const editing = wbOutlineEditing(row);
    const done = () => {
      event.preventDefault();
      event.stopPropagation();
    };
    if (event.key === "F2" && !editing) {
      done();
      wbOutlineEdit(row);
    } else if (event.key === "Enter" && event.shiftKey) {
      done();
      wbOutlineAddAfter(node, field);
    } else if (event.key === "Enter") {
      done();
      if (editing) {
        wbOutlineStopEdit(row);
        wbOutlineCommit(node, field);
      } else wbOutlineEdit(row);
    } else if (event.key === "Tab") {
      done();
      if (event.shiftKey) wbOutlineOutdent(node, field);
      else wbOutlineIndent(node, field);
    } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      done();
      wbOutlineStep(field, event.key === "ArrowUp" ? -1 : 1);
    } else if (event.key === "Backspace" && editing && field.value === "" && node.kind === "topic") {
      done();
      wbOutlineRemoveEmpty(node);
    } else if (event.key === "Escape") {
      done();
      if (editing) {
        wbOutlineStopEdit(row, { cancel: true });
        return;
      }
      wbInstances.container()?.focus({ preventScroll: true });
    }
  });

});

// --- Markers (MINDMAP_PLAN §12.2 item 4, the audit's M4) --------------------
//
//: **A topic's markers** (decision 34): a priority 1 to 5, how far along it
//: is, a flag, and up to six icons, drawn in a row before the label
//: (`wbMapPaintMarkers`), set in one popover from the topic's menu
//: (`wbMapOpenMarkers`), and used to dim every topic that does not carry one
//: (`wbMapSetMarkerFilter`). The icons are a fixed set from the vendored
//: Phosphor font, never emoji: an emoji is drawn by the operating system,
//: differently on each, and not at all in an SVG or PNG export.
const WB_MAP_MARKER_ICONS = [
  ["star", "Star"], ["heart", "Heart"], ["lightbulb", "Idea"], ["question", "Question"],
  ["warning", "Warning"], ["check-circle", "Yes"], ["x-circle", "No"], ["thumbs-up", "For"],
  ["thumbs-down", "Against"], ["lightning", "Urgent"], ["target", "Goal"], ["clock", "Waiting"],
];
const WB_MAP_MARKER_ICON_NAMES = new Map(WB_MAP_MARKER_ICONS);
const WB_MAP_MARKERS_MAX = 6;

function wbMapMarkerParts(data) {
  const priority = Number.isInteger(data?.priority) && data.priority >= 1 && data.priority <= 5 ? data.priority : null;
  const progress = Number.isInteger(data?.progress) && data.progress >= 0 && data.progress <= 100 ? data.progress : null;
  const flag = data?.flag === true;
  const icons = Array.isArray(data?.markers)
    ? data.markers.filter((name) => typeof name === "string" && /^[a-z0-9-]{1,40}$/.test(name)).slice(0, WB_MAP_MARKERS_MAX)
    : [];
  //: A due day (decision 37), checked as the server checks it.
  const due = typeof data?.due === "string" && /^\d{4}-\d{2}-\d{2}$/.test(data.due) ? data.due : null;
  //: A start day (the Gantt view), the same shape; a bar needs both.
  const start = typeof data?.start === "string" && /^\d{4}-\d{2}-\d{2}$/.test(data.start) ? data.start : null;
  //: The time on the due day (L371), only beside a due day.
  const dueTime = due && typeof data?.due_time === "string" && /^([01]\d|2[0-3]):[0-5]\d$/.test(data.due_time) ? data.due_time : null;
  return { priority, progress, flag, icons, due, dueTime, start };
}

//: "12 Oct", and whether that day has gone (local midnight to midnight).
//: With a `start` too, "5 Oct to 12 Oct"; a `start` alone (no due day), "from 5 Oct".
//: With a `time` ("09:30") the due day reads "20 Nov, 9:30 am" and is gone only once that time has.
function wbMapDueWords(due, start = null, time = null) {
  const now = new Date();
  const today = new Date(now);
  today.setHours(0, 0, 0, 0);
  const say = (text) => {
    const [y, m, d] = text.split("-").map(Number);
    const day = new Date(y, m - 1, d);
    return { day, words: day.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(y !== today.getFullYear() ? { year: "numeric" } : {}) }) };
  };
  const end = say(due || start);
  const from = due && start ? say(start).words : null;
  const words = from ? `${from} to ${end.words}` : due ? end.words : `from ${end.words}`;
  if (!time || !due || from) return { words, past: Boolean(due) && end.day < today };
  const [h, m] = time.split(":").map(Number);
  const at = new Date(end.day);
  at.setHours(h, m);
  return { words: `${words}, ${at.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", ...clockOptions() })}`, past: at < now };
}

//: What the row says to a screen reader and in its tooltip, in the order it
//: is drawn.
function wbMapMarkerWords(parts) {
  const words = [];
  if (parts.priority) words.push(`priority ${parts.priority}`);
  if (parts.progress != null) words.push(parts.progress === 100 ? "done" : parts.progress === 0 ? "not started" : `${parts.progress}% done`);
  if (parts.flag) words.push("flagged");
  if (parts.due) {
    const due = wbMapDueWords(parts.due, null, parts.dueTime);
    words.push(due.past ? `was due ${due.words}` : `due ${due.words}`);
  }
  if (parts.start) words.push(`starts ${wbMapDueWords(parts.start).words}`);
  for (const icon of parts.icons) words.push((WB_MAP_MARKER_ICON_NAMES.get(icon) || icon).toLowerCase());
  const text = words.join(", ");
  return text ? text[0].toUpperCase() + text.slice(1) : "";
}

//: The row before the label. Rebuilt only when what it shows changed, so a
//: render of an unchanged map writes nothing here.
function wbMapPaintMarkers(host, data) {
  const parts = wbMapMarkerParts(data);
  const key = `${parts.priority}|${parts.progress}|${parts.flag}|${parts.icons.join(",")}|${parts.due}|${parts.dueTime}|${parts.start}`;
  if (host.dataset.key === key) return;
  host.dataset.key = key;
  host.replaceChildren();
  const words = wbMapMarkerWords(parts);
  host.hidden = !words;
  if (!words) {
    host.removeAttribute("role");
    host.removeAttribute("aria-label");
    host.removeAttribute("title");
    return;
  }
  host.setAttribute("role", "img");
  host.setAttribute("aria-label", words);
  host.title = words;
  if (parts.priority) {
    const badge = document.createElement("span");
    badge.className = "wb-map-mark wb-map-mark-priority";
    badge.dataset.priority = String(parts.priority);
    badge.textContent = String(parts.priority);
    host.appendChild(badge);
  }
  if (parts.progress != null) {
    const pie = document.createElement("span");
    pie.className = "wb-map-mark wb-map-mark-progress";
    pie.style.setProperty("--progress", `${parts.progress}%`);
    host.appendChild(pie);
  }
  const glyph = (name, extra = "") => {
    const i = document.createElement("i");
    i.className = `ph ph-${name} wb-map-mark${extra}`;
    host.appendChild(i);
  };
  if (parts.flag) glyph("flag", " wb-map-mark-flag");
  if (parts.due || parts.start) {
    const when = wbMapDueWords(parts.due, parts.start, parts.dueTime);
    const chip = document.createElement("span");
    chip.className = `wb-map-mark wb-map-mark-due${when.past ? " is-past" : ""}`;
    chip.textContent = when.words;
    host.appendChild(chip);
  }
  for (const icon of parts.icons) glyph(icon);
}

// whiteboard-map-marks.js: whiteboard-map-marks.js: map markers, dim and filter views, build-from-document  (moved out, L286).
//: Whether a topic is one of the person's notes rather than
//: words typed on the map: the only kind Expand from my notes reads.
function wbMapIsNoteTopic(node) {
  return Boolean(node && node.kind === "note" && node.data?.ref_id);
}

//: **Expand from my notes** (MINDMAP_PLAN 12.3 item 2). For a topic that is a
//: note: its own headings and the notes it links to, from the server's
//: `/expand`, which needs no model. The same picker and the same add as
//: Branches from my notes, so one Undo step takes the ticked ones back.
async function wbMapExpandFromNote(node) {
  const boardId = window.currentBoardId;
  if (!node || !boardId) return;
  wbAnnounce("Reading the note behind this topic.");
  let got = null;
  try {
    got = await apiJson(`/whiteboard/boards/${boardId}/nodes/${node.id}/expand`, { method: "POST" });
  } catch (err) {
    toast(err.message || "This topic could not be expanded.", true);
    return;
  }
  const rows = (got?.suggestions || []).map((s, i) => ({ id: i, ...s }));
  if (!rows.length) {
    toast("Everything in this note, its headings and the notes it links to, is already on the map.");
    return;
  }
  const chosen = await wbMapBranchPicker(rows, {
    title: "Expand from your note",
    about: `Under “${got.topic}”, from the note's headings and the notes it links to.`,
    node,
    meta: (row) => [row.kind === "link" ? "A note it links to" : `A heading in “${row.note_title}”`],
  });
  await wbMapAddChosenBranches(node, boardId, chosen);
}

//: **Ghost topics** (MINDMAP_PLAN, the features audit's Phase G): the
//: suggestions both branch doors offer, drawn faded under the topic they
//: would hang from. Tab takes the one in focus (it firms up), Enter adds the
//: taken ones (the one in focus when none is taken), Escape drops them all;
//: a click takes or lets go. Resolves with the taken rows as `{text, note_id}`,
//: or null when dropped, so `wbMapAddChosenBranches` is still the one add and
//: one Undo step takes them back. A fixed layer at the topic's screen box,
//: in the board view (its one stacking context, where the strip's level is 2)
//: rather than the canvas, so the canvas never clips it; it closes when the board
//: is moved, zoomed or clicked, since it would no longer sit under its topic.
function wbMapBranchPicker(rows, { title, about, meta, node }) {
  return new Promise((resolve) => {
    document.querySelector(".wb-ghosts")?.remove();
    const anchor = wbMapNodeScreenBox(node);
    const layer = document.createElement("div");
    layer.className = "wb-ghosts";
    layer.setAttribute("role", "group");
    layer.style.zIndex = "2";
    layer.setAttribute("aria-label", title);
    const taken = new Set();
    const buttons = rows.map((row) => {
      const ghost = document.createElement("button");
      ghost.type = "button";
      ghost.className = "wb-ghost";
      ghost.setAttribute("aria-pressed", "false");
      const text = document.createElement("span");
      text.className = "wb-ghost-text";
      text.textContent = row.text;
      const from = document.createElement("span");
      from.className = "wb-ghost-from";
      from.textContent = (meta?.(row) || []).join(" ");
      ghost.append(text, from);
      ghost.addEventListener("click", () => toggle(ghost, row));
      layer.append(ghost);
      return ghost;
    });
    //: **Add and Drop for a finger or a mouse**, the diagram ghosts' two (diagram-suggest.js) (L-mindmap-7250): Enter and Escape were the only ways in and out.
    const acts = document.createElement("div");
    acts.className = "wb-ghost-acts";
    const picked = (from) => from.map((r) => ({ text: r.text, note_id: r.note_id }));
    const add = smallButton("Add all", "Add the topics you took, or all of them (Enter)",
      () => finish(picked(taken.size ? rows.filter((r) => taken.has(r.id)) : rows)), false);
    acts.append(smallButton("Drop", "Drop the suggestions (Escape)", () => finish(null)), add);
    layer.append(acts);
    const toggle = (ghost, row, on = !taken.has(row.id)) => {
      if (on) taken.add(row.id);
      else taken.delete(row.id);
      ghost.classList.toggle("is-taken", on);
      ghost.setAttribute("aria-pressed", String(on));
      setLabel(add, taken.size ? `Add ${nounCount(taken.size, "topic")}` : "Add all");
    };
    let stopResize = () => {};
    const finish = (chosen) => {
      window.removeEventListener("pointerdown", outside, true);
      window.removeEventListener("wheel", away, true);
      stopResize();
      layer.remove();
      wbInstances.container()?.focus?.();
      resolve(chosen);
    };
    const away = () => finish(null);
    const outside = (event) => {
      if (!layer.contains(event.target)) finish(null);
    };
    layer.addEventListener("keydown", (event) => {
      const at = buttons.indexOf(document.activeElement);
      if (at < 0 && event.key !== "Escape") return;
      //: Taken here, not passed on: the map's own Enter adds a sibling topic
      //: and Tab a child, and the layer is gone by the time they would run.
      if (["Escape", "Tab", "Enter", "ArrowDown", "ArrowUp"].includes(event.key)) event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        wbAnnounce("Suggestions dropped.");
        finish(null);
      } else if (event.key === "Tab") {
        //: Tab takes, Shift+Tab lets go: the walk is the arrows'.
        event.preventDefault();
        toggle(buttons[at], rows[at], !event.shiftKey);
        buttons[Math.min(at + (event.shiftKey ? 0 : 1), buttons.length - 1)].focus();
      } else if (event.key === "Enter") {
        event.preventDefault();
        finish(picked(taken.size ? rows.filter((r) => taken.has(r.id)) : [rows[at]]));
      } else if ({ ArrowDown: 1, ArrowUp: -1 }[event.key]) {
        event.preventDefault();
        buttons[(at + { ArrowDown: 1, ArrowUp: -1 }[event.key] + buttons.length) % buttons.length].focus();
      }
    });
    (document.getElementById("library-view-whiteboard") || document.body).append(layer);
    const room = layer.getBoundingClientRect();
    const left = anchor ? Math.min(Math.max(anchor.left, 8), window.innerWidth - room.width - 8) : 8;
    const top = anchor ? Math.min(anchor.bottom + 8, window.innerHeight - room.height - 8) : 8;
    layer.style.left = `${Math.max(left, 8)}px`;
    layer.style.top = `${Math.max(top, 8)}px`;
    window.addEventListener("pointerdown", outside, true);
    window.addEventListener("wheel", away, { capture: true, passive: true });
    stopResize = onViewportResize({ write: away }); // the one resize phase (prefs.js)
    buttons[0]?.focus();
    wbAnnounce(`${rows.length} suggested branch${rows.length === 1 ? "" : "es"}. ${about} Tab takes one, Enter adds, Escape drops them.`);
  });
}

async function wbMapAddChosenBranches(node, boardId, chosen) {
  if (!chosen?.length || window.currentBoardId !== boardId) return;
  let made = [];
  await wbRecordGesture(async () => {
    try {
      made = await apiJson(`/whiteboard/boards/${boardId}/nodes/${node.id}/branches`, {
        method: "POST",
        body: JSON.stringify({ items: chosen }),
      });
    } catch (err) {
      toast(err.message || "The branches could not be added.", true);
      return;
    }
    wbState.objects = [...(wbState.objects || []), ...made];
    if (node.data?.collapsed) {
      node.data = { ...node.data, collapsed: false };
      await wbSaveObject(node);
    }
    renderWhiteboardNow();
    if (wbMapLayout() !== "free") await wbMapTidy({ onlyBranch: wbMapTidyBranchScope(node.id), quiet: true });
  });
  if (!made.length) return;
  selectWbItem("object", made[0].id);
  wbAnnounce(`Added ${made.length} branch${made.length === 1 ? "" : "es"} from your notes. ${keysOr("undo", "Undo")} takes them back.`);
}
