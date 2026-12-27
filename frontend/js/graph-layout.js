// graph-layout.js: pins, node radius, layout modes and tree layout helpers.
// Split out of graph.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **A pin as a step on the undo stack** (INBOX 898). `before` and `after` are
//: `{ x, y }` or null for "not pinned". Undo and Redo write the pin through
//: `PUT /graph/pin/{id}` and set it on the live node of whichever renderer is
//: drawn, so the map shows it without a reload.
//: **Only a node with a row to keep it on is written down** (B78: `PUT
//: /graph/pin/document:2` was a 422 in the owner's console). A note and a
//: document have one; a tag, an entity, a file or a topic does not, so its
//: pin holds for the session and the server is not asked. The one door for
//: every pin write, in this file and in graph-canvas.js.
function graphPinSave(id, x, y) {
  if (!/^(document:)?\d+$/.test(String(id))) return Promise.resolve(null);
  return apiJson(`/graph/pin/${id}`, { method: "PUT", body: JSON.stringify({ x, y }) });
}

async function graphSetPin(id, point) {
  const x = point ? point.x : null;
  const y = point ? point.y : null;
  await graphPinSave(id, x, y);
  const live = (typeof gcTab !== "undefined" && gcTab?.byId?.get(id)) || (graphNodesRef || []).find((n) => n.id === id);
  if (!live) return;
  live.graph_pin_x = x;
  live.graph_pin_y = y;
  live.fx = x;
  live.fy = y;
  if (point) {
    live.x = x;
    live.y = y;
  }
  if (typeof gcTab !== "undefined" && gcTab?.byId?.get(id)) {
    gcPost(point ? { type: "pin", id, x, y } : { type: "unpin", id }, gcTab);
    gcRequestDraw(gcTab);
  } else {
    renderGraph();
  }
}

//: **Pins are layout, not data, so releasing them is undoable** (K9, K10). The
//: pinned notes as `{ id, x, y }`, read off the live nodes, so an Undo can put
//: each one back exactly where it was held.
function graphPinnedRows() {
  const nodes = (typeof gcTab !== "undefined" && gcTab?.nodes) || graphNodesRef || [];
  return nodes
    .filter((n) => !n.isGroup && n.graph_pin_x != null && /^(document:)?\d+$/.test(String(n.id)))
    .map((n) => ({ id: n.id, x: n.graph_pin_x, y: n.graph_pin_y }));
}

async function graphUnpinAllNow() {
  const rows = graphPinnedRows();
  const result = await apiJson("/graph/unpin-all", { method: "POST" });
  graphHighlightIds = null;
  await renderGraph();
  //: The server's list covers what is off screen (a filter, a focus) too.
  return { rows: result.released || rows, count: result.unpinned };
}

async function graphRestorePins(rows) {
  if (!rows.length) return;
  await apiJson("/graph/pins", { method: "PUT", body: JSON.stringify({ pins: rows }) });
  await renderGraph();
}

function graphPinStep(label, changes) {
  const each = (key) => async () => {
    for (const change of changes) await graphSetPin(change.id, change[key]);
  };
  if (changes.length) pushUndo(label, each("before"), each("after"));
}

function graphNodeRadius(node) {
  //: The canvas renderer sizes a node by its *degree* (GRAPH_PLAN.md §5 Phase
  //: 1: `4 + 2·√degree`, clamped) and stores the answer on the node, because
  //: degree is the one thing about a graph a reader can check by looking. Every
  //: caller that only needs "how big is this dot", `fitGraphToView`,
  //: `graphNodeUnder`, the minimap: then gets the right number on either
  //: renderer without knowing which one drew it.
  if (node.r != null) return node.r;
  // A category heading in a tree layout is a fixed size, it has no access
  // count of its own, and sizing it by one would be inventing a number.
  if (node.isGroup) return node.id === "root" ? 14 : 11;
  
  // Sized dynamically based on PageRank centrality (hub importance) and usage.
  // This physically represents the most important notes in the Knowledge Graph.
  const centralityBonus = node.centrality ? Math.min(12, node.centrality * 800) : 0;
  const accessBonus = Math.min(6, Math.sqrt(node.access_count || 0) * 1.5);
  
  return 9 + Math.max(centralityBonus, accessBonus);
}

function graphLayout() {
  //: The contacts web is a web: the other shapes read notes' own filing and dates.
  if (window.graphPeople?.on) return "force";
  const saved = prefs.get("graph-layout", null);
  return ["force", "tree", "radial", "arc", "map", "treemap", "tessellation", "matrix", "timeline", "subway", ...graphLayout.scenes].includes(saved) ? saved : "force";
}
//: The 3D views of the notes (graph-3d.js), a group of their own in the picker.
graphLayout.scenes = ["galaxy", "brain", "islands", "city", "spiral", "ocean"];

//: **Tree, Radial and Arc compute every position, so nothing in them moves.**
//: Reported on 2026-09-09: "on the other graph view types, they all have the
//: dotted border as they are static but that shouldnt be the case ... I was
//: on the tree graph, I test double clicked on a node and it broke them all
//: out of position."
//:
//: Both halves have the same cause. A computed layout holds its nodes by
//: setting `fx`/`fy` on every one of them, and `fx != null` is exactly the
//: test the held ring and the pin toggle read: so every node in a tree wore
//: the ring that means "you pinned this", and a double click cleared one
//: node's `fx`, handing it back to the force simulation, which re-solved from
//: there and pulled the whole tree apart.
//:
//: The decision, and it is the one the layouts already imply: a computed
//: layout is read-only for position. The shape is the meaning in a tree, a
//: ring or an arc, and a node dragged out of it makes the picture a lie. So
//: no ring, no drag, no double-click pin here. Pan, zoom, hover, select and
//: the node menu are untouched: nothing that reads the graph is lost, only
//: the two gestures that would rearrange a layout the app arranged.
function graphLayoutIsComputed() {
  return graphLayout() !== "force";
}

// Gravity and Spread scale the force simulation, and the tree layouts do not
// run one: their positions come from the hierarchy. Left enabled they are two
// controls that move, save, and change nothing, which reads as a broken app
// rather than an inapplicable setting. Disabled, with the reason on hover.
function setGraphPhysicsEnabled(layoutKind) {
  const applies = layoutKind === "force";
  const box = $("graph-physics");
  if (!box) return;
  //: Gravity and Spread shape Tree and Radial too, Spread the Arc
  //: (L-world-class-175, `layoutHierarchy`); Link force and the other
  //: layouts' sliders stay dimmed with the reason.
  const live = {
    force: ["graph-gravity", "graph-spread", "graph-link-force"],
    tree: ["graph-gravity", "graph-spread"],
    radial: ["graph-gravity", "graph-spread"],
    arc: ["graph-spread"],
  }[layoutKind] || [];
  const why = "Only applies to the Web layout: this layout places notes by where they are filed, so these settings do nothing here.";
  box.classList.toggle("is-disabled", !live.length);
  box.classList.toggle("is-partial", Boolean(live.length) && !applies);
  for (const id of ["graph-gravity", "graph-spread", "graph-link-force"]) {
    const slider = $(id);
    if (!slider) continue;
    const on = live.includes(id);
    slider.disabled = !on;
    // Restore the slider's own description when it applies again, rather than
    // leaving the explanation of why it did not.
    slider.title = on
      ? {
          "graph-gravity": "How strongly notes pull together",
          "graph-spread": "How far apart linked notes sit",
          "graph-link-force": "How hard each link pulls",
        }[id]
      : why;
    // The labels are separate elements, so they need the attribute too or the
    // hover explanation is missing on exactly the words being greyed out.
    const label = box.querySelector(`label[for="${id}"]`);
    if (label) label.title = on ? "" : why;
  }
  //: The View section's Shape is the Force layout's too (the owner,
  //: 2026-10-10: "the graph shape options shouldnt be enabled when on a view
  //: other than force"): the worker's shapes are sets of forces, and Tree,
  //: Radial and Arc place every note by rule. Dimmed with its reason, the
  //: same as the sliders, rather than hidden.
  //: The Tessellation view's Look row (Cells or Hexes) shows under that layout only.
  const tess = $("graph-tess-row");
  if (tess) tess.hidden = layoutKind !== "tessellation";
  const orbits = $("graph-orbits-row");
  if (orbits) orbits.hidden = layoutKind !== "galaxy";
  const lines = $("graph-lines-row");
  if (lines) lines.hidden = !applies;
  const shape = $("graph-shape");
  if (shape) {
    shape.disabled = !applies;
    shape.title = applies ? "The outline the Web layout takes" : "Web layout only: pick Web first";
    $("graph-shape-row")?.classList.toggle("is-disabled", !applies);
    const label = $("graph-shape-label");
    if (label) label.title = applies ? "" : shape.title;
  }
}

// A category level in a tree layout. It is a real node in the drawing so the
// join, the colours and the labels all work unchanged, but it is not a note,
// so anything that would open or edit one has to check.
function graphGroupNode(category) {
  return {
    id: `group:${category}`,
    isGroup: true,
    preview: category,
    category,
    access_count: 0,
    pinned: false,
  };
}

// Row height and column width for the tree. Fixed sizes, not a bounding box:
// `d3.tree().size([...])` squeezes every leaf into the panel's height, so a
// notebook with 29 notes got 18 pixels a row and the labels printed on top of
// each other (reported with a photo). `nodeSize` gives each note the room a
// label needs and lets the tree be as tall as it is, the panel pans and
// zooms, which is what those controls are for.
const TREE_ROW = 34;

const TREE_COL = 235;

// The radial is the opposite problem: it is a shape you read whole, so it has
// to fit the panel, and a fixed radius meant a 29-note notebook was drawn at
// 0.55×: every label technically present and none of them readable. Size the
// rings from the panel instead, and only grow past it when the notes need the
// circumference (below ~RADIAL_ARC pixels of arc each, labels collide).
const RADIAL_ARC = 22; // arc length a note needs on its ring

const RADIAL_LABEL = 118; // room the labels take outside the outermost ring

// A category name is written along its spoke, pointing out, so its ring has
// to clear the notes' ring by more than that name is long.
const RADIAL_GAP = 82;

// A reply hangs one shorter step outside the note it answers, and since a
// lone reply inherits its parent's angle exactly, the parent's label is
// written straight down the same spoke. That is why an intermediate note is
// labelled shorter than a leaf (RADIAL_STEM below): the step has to clear it.
const REPLY_RING = 78;

// The arc layout (§9's third hierarchy view, beside tree and radial): every
// node, category, note and reply alike, sits on one baseline, in the same
// left-to-right order a depth-first walk of the filing hierarchy would print
// them in (so a category's notes stay contiguous), and a parent-child edge is
// a shallow arc under the line instead of a tree's elbow or a radial's ring.
// It reads at a glance what tree/radial cannot: how many branches a
// notebook's filing has and how deep any one of them runs, in the width of a
// single row rather than the height of a tree or the footprint of a circle.
//: **How an arc is framed, in screen px** (lane AF, `arcFrame`). `minStep` is the readable floor
//: between neighbours (L770; 22px since L-graph-87, 1280x800 at Spread 80), `minBeside` the same for a row running down,
//: whose names sit one line high beside their dots; `end` the room at each end for a name centred
//: under its dot; `below` the dot and two rows of names under the line; `beside` the names to the
//: right of a row running down; `top` the air over the tallest arc. `rise` is `arcPath`'s ry over rx;
//: `step` the world spacing per node before Spread.
const ARC_FIT = { minStep: 22, minBeside: 9.4, end: 90, below: 56, names: 170, beside: 170, top: 18, rise: 0.6, step: 58 };

// Where each ring goes. Every constraint here is a thing that was measured
// going wrong: categories too tight to name, notes too tight to label, the
// whole circle too big for the panel, or, just as bad, needlessly small in
// a panel with room to spare.
function radialRings(leafCount, groupCount, rings, width, height) {
  // The floor matters as much as the arc: a dozen categories all radiating
  // from a 58px ring read as one blob at the centre, whatever the maths said
  // about them technically not touching. It grows with the count, because
  // four categories on that same ring only look sparse.
  const inner = Math.max((groupCount * RADIAL_ARC) / (2 * Math.PI), 40 + groupCount * 3);
  const room = Math.max(Math.min(width, height) / 2 - 12, 130) - RADIAL_LABEL;
  const extra = rings > 2 ? REPLY_RING : 0;
  const notes = Math.max(
    (leafCount * RADIAL_ARC) / (2 * Math.PI),
    inner + RADIAL_GAP,
    // Fill the panel when it is bigger than the minimum, a readable circle
    // is a big one. `frameTree` zooms out when the minimum wins instead.
    Math.min(room - extra, 320)
  );
  return { inner, notes, outer: notes + extra };
}

//: True when following `node`'s replies-to chain comes back to it. A loop
//: would make the hierarchy infinite, so such a note hangs off its category.
function replyLoops(node, byId) {
  const seen = new Set([node.id]);
  for (let at = byId.get(node.parent_id); at; at = byId.get(at.parent_id)) {
    if (seen.has(at.id)) return true;
    seen.add(at.id);
  }
  return false;
}

//: GRAPH_PLAN VC11 (D3's hierarchy layouts as a category overview): the
//: notebook as a treemap, one rectangle a category with its area in proportion
//: to how many notes it holds, each note a dot in a cell of its category's
//: rectangle. Replies are cells of their category like any note: the shape is
//: about where the notes are filed, not about what answers what, so it draws
//: no lines (`links` is empty) and a category's rectangles tile the whole
//: width and height with no padding between them, so the areas stay exact; the
//: gap between two categories is drawn, not laid out (`gcDrawTreemap`). Each
//: note keeps its cell's size so its dot never outgrows it.
function layoutTreemap(nodes, width, height, info) {
  const byCategory = new Map();
  for (const node of nodes) {
    if (!byCategory.has(node.category)) byCategory.set(node.category, []);
    byCategory.get(node.category).push(node);
  }
  const done = { nodes: [], links: [], radial: false, arc: false, vertical: false, treemap: [] };
  if (!nodes.length) return done;
  //: **A tile's area follows its links** (Q31): a note weighs 1 plus its
  //: links, capped at 12 so one hub cannot take the page; no `info` weighs
  //: every note 1, which is the plain count.
  const weightOf = (note) => 1 + Math.min((info && info.degree && info.degree.get(note.id)) || 0, 12);
  //: **A box of two notes is still a box with names**: no category is given less than `least` of the page (Shed, 2
  //: of 413, was a 22 px sliver with neither a heading nor a name).
  const weights = new Map([...byCategory].map(([category, notes]) => [category, notes.reduce((n, note) => n + weightOf(note), 0)]));
  const least = 0.025 * [...weights.values()].reduce((a, b) => a + b, 0);
  const root = d3
    .hierarchy({
      children: [...byCategory].map(([category, notes]) => ({ category, children: notes.map((note) => ({ note })) })),
    })
    .sum((d) => (d.note ? weightOf(d.note) * Math.max(1, least / weights.get(d.note.category)) : 0))
    .sort((a, b) => b.value - a.value);
  //: A category header is one line (18) when the name fits the rectangle's
  //: width and two (32) when it must wrap at a space or end on a whole word and
  //: an ellipsis; a name is never split inside a word (INBOX 1744). The width
  //: of a character is a guess at 12px semibold; `fitHeaderLabel` measures for
  //: real when it draws.
  function treemapHeaderH(name, count, width) {
    const room = Math.max(24, width - 12);
    return (name || "Unfiled").length * 7 <= room ? 18 : 32;
  }
  //: How a box `w` by `h` seats its `n` notes: the `head`, named in columns of rows, and the `rest`, dots alone.
  const line = width < 800 ? 28 : 22; // a named row; a phone's map is fitted smaller
  function treemapRows(n, w, h) {
    let [cols, best] = [0, 0];
    for (let c = 1; c <= n && (c === 1 || w / c >= 130); c++) {
      const row = h / Math.ceil(n / c);
      const score = row < line - 2 ? 0 : Math.min(1, w / c / 200) * Math.min(1, row / 28);
      if (score > 0 && score >= best) [cols, best] = [c, score];
    }
    const block = (count, across, named, top, tall) => {
      const rows = Math.max(1, Math.ceil(count / across));
      return { n: count, cols: across, rows, named, top, cell: { w: w / across, h: tall / rows } };
    };
    if (cols) return { head: block(n, cols, true, 0, h) };
    cols = Math.max(1, Math.floor(w / 170));
    //: Dots 16 apart where the names still have a row, and never more than three quarters of the box named.
    let lines = Math.floor((h * 0.75) / line);
    const side = (count) => Math.sqrt((w * Math.max(1, h - count * line)) / Math.max(1, n - count * cols));
    while (lines > 0 && (lines * cols >= n || side(lines) < 16)) lines--;
    const named = lines * cols;
    const left = h - lines * line;
    const across = Math.max(1, Math.min(n - named, Math.ceil(Math.sqrt(((n - named) * w) / Math.max(1, left)))));
    return { head: block(named, cols, true, 0, lines * line), rest: block(n - named, across, false, lines * line, Math.max(1, left)) };
  }
  const heads = new Map();
  d3
    .treemap()
    .size([width, height])
    .tile(d3.treemapSquarify)
    .paddingInner((d) => (d.depth === 0 ? 0 : 2))
    .paddingTop((d) => {
      if (d.depth !== 1) return 0;
      const head = treemapHeaderH(d.data.category, d.children.length, d.x1 - d.x0);
      heads.set(d.data.category, head);
      return head;
    })(root);
  const seats = new Map();
  for (const group of root.children) {
    done.treemap.push({
      category: group.data.category,
      count: group.children.length,
      weight: group.value,
      head: heads.get(group.data.category) || 18,
      x0: group.x0,
      y0: group.y0,
      x1: group.x1,
      y1: group.y1,
    });
    //: **A box is read as columns of rows, the most linked first** (the owner, 2026-12-26: half the dots unnamed though
    //: there is room). A cell of its own size put each dot in the middle of a tile and its name over the next one's dot:
    //: 20 of 42 named at 1366. As many columns as leave a name its width and a row its height; a box too full to name
    //: every note names its most linked in such rows and fills what is left with even dots.
    const [n, w, h] = [group.children.length, group.x1 - group.x0 - 8, group.y1 - group.y0 - (heads.get(group.data.category) || 18) - 6];
    const plan = treemapRows(n, w, h);
    group.children.forEach((leaf, i) => {
      const node = leaf.data.note;
      const part = i < plan.head.n ? plan.head : plan.rest;
      const at = i < plan.head.n ? i : i - plan.head.n;
      const { cols, rows, cell } = part;
      const left = group.x0 + 4 + (part.named ? Math.floor(at / rows) : at % cols) * cell.w;
      node.x = left + (part.named ? Math.min(cell.w / 2, 20) : cell.w / 2);
      node.y = group.y1 - 3 - h + part.top + ((part.named ? at % rows : Math.floor(at / cols)) + 0.5) * cell.h;
      node.fx = node.x;
      node.fy = node.y;
      node.cell = { ...cell, right: left + cell.w };
      node.depth = 2;
      node.isLeaf = true;
      node.shared = false;
      done.nodes.push(node);
      seats.set(node, part.named ? at % rows : n);
    });
  }
  //: Every box's first rows before any box's last: a full map names no more than `GC_LABEL_ITEMS_MAX` at once, in this order.
  done.nodes.sort((a, b) => seats.get(a) - seats.get(b));
  return done;
}

function layoutHierarchy(nodes, kind, width, height, info, physics) {
  //: **Gravity and Spread shape these layouts too** (L-world-class-175, IDEAS.md
  //: "Gravity and spread have no effect on the graph's other layouts"). Spread
  //: is the room between neighbouring notes (a tree's rows, the radial's notes
  //: ring, the arc's step); Gravity is how close a note sits to what it is
  //: filed under (a tree's columns, the radial's category ring). 50 is the
  //: layout as it was; 0 is three quarters of it, 100 twice, the floor kept
  //: where a row would get shorter than a label is tall.
  const scale = (value) => {
    const v = Math.min(100, Math.max(0, Number(value ?? 50)));
    return v <= 50 ? 1 - (0.25 * (50 - v)) / 50 : 1 + (v - 50) / 50;
  };
  const spreadBy = scale(physics?.spread);
  const nearBy = scale(100 - Number(physics?.gravity ?? 50));
  if (window.gcLayouts && window.gcLayouts[kind]) return window.gcLayouts[kind].layout(nodes, width, height, info, physics); //: Matrix, Timeline, Subway: a file each (graph-matrix.js and siblings).
  if (kind === "map") return graphLate.layoutMap(nodes, width, height);
  if (kind === "treemap") return layoutTreemap(nodes, width, height, info);
  if (kind === "tessellation") return gcTess.layout(nodes, width, height, info, prefs.get("graph-tess-look", null));
  // Build parent → children from the notes themselves.
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const groups = new Map();
  for (const node of nodes) {
    if (!groups.has(node.category)) groups.set(node.category, graphGroupNode(node.category));
  }
  const root = { id: "root", isGroup: true, preview: "Notebook", category: "", access_count: 0 };
  const children = new Map([[root.id, [...groups.values()]]]);
  for (const group of groups.values()) children.set(group.id, []);
  //: Every note's list exists before any is filled: a reply listed ahead of
  //: the note it answers looked its parent's list up before that note's own
  //: turn had made it, and `undefined.push` threw on every tree, radial and
  //: arc layout of such a notebook (the owner's log, INBOX 579: "switching
  //: the graph layout does nothing").
  for (const node of nodes) children.set(node.id, []);
  for (const node of nodes) {
    // A reply hangs off the note it answers, wherever that note is filed,
    // splitting a thread across categories would lose the thing it is.
    const parent =
      node.parent_id != null && byId.has(node.parent_id) && !replyLoops(node, byId)
        ? byId.get(node.parent_id)
        : groups.get(node.category);
    children.get(parent.id).push(node);
  }

  const laid = d3.hierarchy(root, (d) => children.get(d.id) || []);
  const radial = kind === "radial";
  const arc = kind === "arc";
  //: **In a portrait map the arc runs down, not across** (INBOX 430, "Arc view
  //: doesn't fit the screen"). One baseline slot per note is a line
  //: `count x ARC_FIT.step` long, and laid across a 362px phone map it is the
  //: short side of the screen: measured with `graphphone.js`, 430 notes drew
  //: 6,221px wide at the fit's floor. Down the long side it is half the
  //: squeeze, and the arcs bow to the left of it with the labels to the
  //: right, the way the tree writes them (`arcPath`, graph-canvas.js).
  const vertical = arc && height > width * 1.15;
  if (arc) {
    // Pre-order: a category is visited before any of its notes, and each
    // note before its own replies, so walking the hierarchy in this order
    // and handing out one baseline slot per stop keeps every branch
    // contiguous, the same property `separation` gives the tree and radial
    // layouts a different way.
    let slot = 0;
    laid.eachBefore((point) => {
      point.x = vertical ? 0 : slot * ARC_FIT.step * spreadBy;
      point.y = vertical ? slot * ARC_FIT.step * spreadBy : 0;
      slot += 1;
    });
  } else if (radial) {
    // `d3.tree`, not `d3.cluster`: cluster rings a node by its *height*, so a
    // category that happened to contain a thread was drawn one ring closer in
    // than its siblings and the circle came out ragged. Here a ring means a
    // depth, notebook, category, note, reply, which is what the view says
    // it means.
    d3
      .tree()
      .size([2 * Math.PI, 1])
      // Notes under different categories need more air than siblings, and the
      // gap has to shrink as the circle grows, the standard radial rule.
      // Categories get a wedge of their own on top of that, or the ones with
      // a single note in them end up sharing a slot with their neighbour.
      .separation((a, b) =>
        a.depth === 1 ? 2 : (a.parent === b.parent ? 1 : 2) / a.depth
      )(laid);
    const rings = radialRings(
      // Those wedges are real circumference, so count them: sizing the ring
      // off the notes alone would under-measure it by a third.
      (laid.leaves().length || 1) + groups.size,
      groups.size,
      laid.height || 1,
      width,
      height
    );
    //: Spread opens the notes ring (never below the circumference its notes
    //: need); Gravity moves the category ring out toward its notes or back in.
    const around = (((laid.leaves().length || 1) + groups.size) * RADIAL_ARC) / (2 * Math.PI);
    rings.notes = Math.max(around, rings.inner + RADIAL_GAP, rings.notes * spreadBy);
    rings.outer = rings.notes + (rings.outer - rings.notes) * nearBy;
    rings.inner = Math.max(24, rings.notes - (rings.notes - rings.inner) * nearBy);
    const deep = Math.max((laid.height || 1) - 2, 1);
    laid.each((point) => {
      if (!point.depth) point.y = 0;
      else if (point.depth === 1) point.y = rings.inner;
      else {
        point.y = rings.notes + ((point.depth - 2) / deep) * (rings.outer - rings.notes);
      }
    });
  } else {
    gcLayouts.treeWrap.layout(laid, width, height, TREE_ROW * spreadBy, TREE_COL * nearBy); //: graph-tree-wrap.js: a bracket per category, long lists in columns.
  }

  const placed = [];
  const links = [];
  laid.each((point) => {
    const node = point.data;
    if (radial) {
      // d3's radial convention: x is the angle, y the distance out.
      node.angle = point.x;
      node.radius = point.y;
      node.x = point.y * Math.cos(point.x - Math.PI / 2);
      node.y = point.y * Math.sin(point.x - Math.PI / 2);
    } else if (arc) {
      // Already the real coordinates, assigned above, once, in traversal
      // order, and never touched again.
      node.x = point.x;
      node.y = point.y;
    } else {
      node.x = point.y; // depth runs left → right
      node.y = point.x;
    }
    node.fx = node.x;
    node.fy = node.y;
    node.depth = point.depth;
    node.isLeaf = !point.children;
    // A lone child inherits its parent's row (or, on the radial, its angle),
    // so the parent's label is written straight down the line joining them.
    // Only *that* parent has to keep its label short.
    node.shared = Boolean(point.children?.some((child) => child.x === point.x));
    placed.push(node);
    if (point.parent) {
      links.push({
        source: point.parent.data,
        target: node,
        // By what it hangs from, not by `parent_id`: a reply whose thread
        // loops, or whose parent is filtered off the map, is filed.
        kind: point.parent.data.isGroup ? "filing" : "thread",
        route: point.route, // a tree's bracket (graph-tree-wrap.js)
      });
    }
  });
  return { nodes: placed, links, radial, arc, vertical, rowNames: arc && "slant", whole: laid.whole };
}

// Straight diagonals read as loose string: a tree's lines are graph-tree-wrap.js's, a radial's follow the rings.
function hierarchyPath(link, radial) {
  if (link.route) return gcLayouts.treeWrap.path(link);
  const { source: a, target: b } = link;
  if (radial) {
    return d3
      .linkRadial()
      .angle((d) => d.angle)
      .radius((d) => d.radius)({ source: a, target: b });
  }
  const mid = (a.x + b.x) / 2;
  return `M${a.x},${a.y}C${mid},${a.y} ${mid},${b.y} ${b.x},${b.y}`;
}

// The arc layout's own edge shape: every node sits on the same baseline (see
// `layoutHierarchy`'s `arc` branch), so a parent-child edge is a flattened
// half-ellipse dipping below the line rather than a tree's elbow or a
// radial's ring-following curve. A pre-order walk always visits a parent
// before its children, so `a.x < b.x` here always: the arc only ever needs
// to sweep one way.
function arcPath(link) {
  const { source: a, target: b } = link;
  //: A baseline running down (a portrait map, `layoutHierarchy`): the same
  //: flattened half-ellipse turned on its side, bowing left of the line so
  //: the labels to its right stay clear.
  if (Math.abs(b.x - a.x) < 0.5 && b.y !== a.y) {
    const half = Math.max(Math.abs(b.y - a.y) / 2, 1);
    return `M${a.x},${a.y}A${half * ARC_FIT.rise * (link.riseBy ?? 1)},${half} 0 0,${a.y <= b.y ? 0 : 1} ${b.x},${b.y}`;
  }
  const rx = Math.max((b.x - a.x) / 2, 1);
  const ry = rx * ARC_FIT.rise * (link.riseBy ?? 1); // flatter than a true semicircle, a full one over a
  // long span dominates the map more than the connection it is drawing; `riseBy` (`arcFrame`)
  // flattens every arc alike so the tallest fits the view.
  return `M${a.x},${a.y}A${rx},${ry} 0 0,1 ${b.x},${b.y}`;
}

//: **An arc is framed by all it draws** (lane AF, the owner 2026-12-13, recurring: "arc view still
//: doesnt fit properly", 2000x1100, the row off the right edge and the drawing in the bottom 60%).
//: The earlier fits framed the dots plus world-unit pads, and floored the zoom at a fixed 0.45
//: (L770): a zoom is not a spacing, so at Spread 100 (a 116px step) a readable 0.31 fit was
//: lifted to 0.45 and 13 of 51 nodes left the map. Here the floor is a screen step
//: (`ARC_FIT.minStep`), the pads are screen px (names are drawn at their own size whatever the
//: zoom), and every arc is flattened alike (`riseBy`) so the tallest fits the height the names
//: leave; arcs and names are centred across the view and the row along it. Pure: `nodes` are where
//: the dots are going, `links` the tree's, and the caller sets `riseBy` on them.
function arcFrame(nodes, links, width, height, vertical) {
  const pos = (n, axis) => (axis === "x" ? (n._toX ?? n.x) : (n._toY ?? n.y));
  const along = vertical ? "y" : "x";
  const ats = nodes.map((n) => pos(n, along));
  const lo = Math.min(...ats);
  const hi = Math.max(...ats);
  const length = hi - lo;
  const step = nodes.length > 1 && length > 0 ? length / (nodes.length - 1) : ARC_FIT.step;
  const room = vertical ? height : width;
  const across = vertical ? width : height;
  const end = vertical ? ARC_FIT.top : ARC_FIT.end;
  //: Room for the names hung at a slant under the row: two fifths of the height, within reason (graph-row-names.js).
  const under = vertical ? ARC_FIT.beside : Math.max(ARC_FIT.below, Math.min(ARC_FIT.names, across * 0.4));
  const fit = length > 0 ? (room - 2 * end) / length : 1;
  const floor = Math.min(1, (vertical ? ARC_FIT.minBeside : ARC_FIT.minStep) / step);
  //: **An arc that fits at a quarter is framed whole** (L-graph-85, the owner 2026-12-13: "the arc
  //: view doesnt fit properly again"): the L770 floor (0.45) cut both ends at Spread 100, 24 of 41
  //: dots in view at 1280x800. At 0.25 a dot is still 2px or more; below it the floor stays.
  //: A row down a phone is framed whole to 7 px a dot (its names are thinned): the floor ran it under the key.
  const ARC_WHOLE_FIT = 0.25;
  //: L-graph-71's band: a row that nearly fits (three quarters of the floor, or `ARC_WHOLE_FIT`) is
  //: framed whole; a row far too long keeps the readable floor and is panned along (L770).
  const lowest = fit >= Math.min(ARC_WHOLE_FIT, floor * 0.75) ? 0 : floor;
  const scale = Math.max(lowest, Math.min(1, fit));
  let natural = 0;
  for (const l of links || []) natural = Math.max(natural, (Math.abs(pos(l.target, along) - pos(l.source, along)) / 2) * ARC_FIT.rise);
  const space = Math.max(0, across - ARC_FIT.top - under);
  const riseBy = natural > 0 ? Math.min(1, space / (natural * scale)) : 1;
  const riseS = natural * riseBy * scale;
  const block = ARC_FIT.top + riseS + under;
  const baseS = Math.max(0, (across - block) / 2) + ARC_FIT.top + riseS;
  const baseW = nodes.length ? pos(nodes[0], vertical ? "x" : "y") : 0;
  //: A floored arc opens on its densest stretch (L-graph-85, `gcArcDensestCentre`).
  const dense = scale > fit && typeof GraphCanvasKit !== "undefined"
    ? GraphCanvasKit.gcArcDensestCentre(ats, (room - 2 * end) / scale)
    : (lo + hi) / 2;
  const alongT = room / 2 - scale * dense;
  const acrossT = baseS - scale * baseW;
  //: The drawing's box in the frame's own px (`box`), for the caller's overlap test: the row's ends, the
  //: tallest arc and the names under it (L-graph-92).
  const row = [alongT + scale * lo, alongT + scale * hi];
  const cross = [baseS - riseS, baseS + under];
  const box = vertical ? { left: cross[0], right: cross[1], top: row[0], bottom: row[1] } : { left: row[0], right: row[1], top: cross[0], bottom: cross[1] };
  return { scale, riseBy, step, box, tx: vertical ? acrossT : alongT, ty: vertical ? alongT : acrossT };
}

//: A layout laid out for the room there is, or one that sets its own camera (a Matrix); false when it is neither.
function frameByLayout(svg, zoomBehavior, nodes, width, height, instant) {
  if (gcTab.tree?.fill) {
    GraphCanvasKit.gcFrameFilled(svg, zoomBehavior, width, height, instant);
    return true;
  }
  const cam = gcTab.tree?.camera?.(gcTab, nodes === gcTab.tree.frame ? null : nodes);
  if (!cam) return false;
  //: Its own words say there are more rows (graph-matrix.js), so no toast does.
  GraphCanvasKit.gcSayPart(false);
  graphZoomFloor(svg, zoomBehavior, cam.whole);
  if (!graphMinimapFinite(cam.x, cam.y, cam.k)) return true;
  const to = d3.zoomIdentity.translate(cam.x, cam.y).scale(cam.k);
  if (instant) svg.interrupt().call(zoomBehavior.transform, to);
  else graphGlide(svg, zoomBehavior, "transform", [to], 700);
  return true;
}

// A tall tree does not want to be squeezed into the panel: zoomed to fit, 29
// rows of text become illegible. Fit the *width*, never magnify past 1:1, and
// start at the top, the panel pans, and a readable tree you scroll beats a
// complete one you can't read.
function frameTree(svg, zoomBehavior, nodes, width, height, radial, arc = false, instant = false) {
  //: In the part of the map the overlays and open panels leave (INBOX 792, `gcFitInsets`), as the force fit is.
  const own = typeof gcTab !== "undefined" && gcTab.svg === svg;
  if (own) {
    if (arc || gcTab.tree?.fill) GraphCanvasKit.gcSayPart(false);
    gcTab.fitCheck = 0; // a balance still waiting from the last layout measured that one's dots (L-graph-94)
  }
  if (arc && nodes.length) return GraphCanvasKit.gcFrameArc(svg, zoomBehavior, nodes, width, height, instant, own);
  if (own && frameByLayout(svg, zoomBehavior, nodes, width, height, instant)) return;
  //: A map seen whole hides the minimap (`graph-minimap-redundant`), so its corner is free: the column kept for it put a
  //: Tree 80 px right of centre (the owner, 2026-12-26: "quite to the right").
  const whole = nodes.length > 0 && nodes.every((n) => n.corner);
  const ins = own ? gcFitInsets(gcTab, false) : { left: 0, top: 0, right: 0, bottom: 0 };
  const { left: offX, top: offY } = ins;
  width = Math.max(1, width - offX - ins.right);
  height = Math.max(1, height - offY - ins.bottom);
  const xs = nodes.map((n) => n.x);
  const ys = nodes.map((n) => n.y);
  //: Labels stick out past their node (right in a tree, every side on a radial; no element to measure on a canvas).
  //: **A tree's names are measured, not padded** (L-graph-1800: a fixed 200 px put the column 10.7% right of
  //: centre at 1280x800): `over` is how far the names run past the last dot in screen px. The longest one alone, wherever
  //: it stood, put 42 notes 60 px right of centre (the owner, 2026-12-26: "quite to the right"), so it is asked again
  //: at the zoom it gives, below.
  const named = !radial && own && !whole;
  let over = named ? GraphCanvasKit.gcTreeNameWidth(gcTab) : 0;
  const [loX, hiX, loY, hiY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const around = (left, top, wide, high) => ({ x: loX - left, y: loY - top, width: hiX - loX + wide, height: hiY - loY + high });
  const boxOf = () => {
    //: **A treemap is framed by its rectangles** (the caller passes their corners, `corner: true`): the headers sit
    //: above and beside the dots, so the dots' own box would crop them.
    if (whole) return around(0, 0, 0, 0);
    //: **A radial's names hang under its dots on every side**, so its pad is the same left and right. The tree's +200
    //: put the ring 60px left of the view's centre (the owner, 2026-10-10: "it put me on a random corner").
    if (radial) return around(90, 30, 180, 60);
    return over ? around(8, 30, 16, 60) : around(40, 30, 200, 60);
  };
  const box = boxOf();
  const minX = box.x - 10;
  const maxX = box.x + box.width + 10;
  const minY = box.y - 10;
  const maxY = box.y + box.height + 10;
  const spanX = Math.max(maxX - minX, 1);
  const spanY = Math.max(maxY - minY, 1);
  // A radial is a shape you read whole, so both dimensions have to fit. A
  // tree grows downwards without limit, so squeezing it into the panel is
  // exactly what made 29 rows unreadable, but a notebook that *nearly* fits
  // is worth a small zoom-out to see whole, and only falls back to panning
  // when the price of fitting would be text you can't read.
  const down = (height - 20) / spanY;
  const bothFit = () => {
    let both = Math.min((width - 20 - over) / spanX, down);
    for (let pass = 0; named && over && pass < 3; pass++) {
      over = GraphCanvasKit.gcTreeNameWidth(gcTab, hiX, Math.min(1, both));
      both = Math.min((width - 20 - over) / spanX, down);
    }
    return both;
  };
  const both = bothFit();
  //: An arc is framed by `arcFrame` (above). A tree fits when it nearly does and otherwise fits its width.
  //: "Nearly" was 0.8; at 0.55 a 34-note tree ran a column off the top and
  //: bottom of the map (the owner, round 2, and INBOX 792: fit "should be
  //: based on ... the screen resolution/size"), so it is 0.4 now.
  const fit = radial || whole ? both : gcLayouts.treeWrap.fit(both, (width - 20 - over) / spanX, own);
  //: A radial the same (measured before: 1,051px across a 362px phone map
  //: and a 997px tablet one at the 0.35 floor).
  const floor = radial || whole || (own && gcTab.fitWhole) ? 0 : 0.35;
  const scale = Math.max(floor, Math.min(1, fit));
  graphZoomFloor(svg, zoomBehavior, scale);
  //: Where it does not fit, **its first row stands clear at the top**, the rest below, and a toast says so (the owner,
  //: 2026-12-26: the "tree graph gets cut off at the top when fitted"). The root was centred (INBOX 430: "sits at the
  //: top instead of centred"), which cut the first rows under the bar; a tree that fits is centred still, and one is
  //: laid out to fit wherever its names can be read (`treeWrap.layout`).
  const tall = spanY * scale > height - 19;
  if (own) GraphCanvasKit.gcSayPart(tall && !radial && !whole);
  const seat = () => [
    spanX * scale + over <= width - 20 ? (width - over) / 2 - (scale * (minX + maxX)) / 2 : 10 - scale * minX,
    tall ? 10 - scale * minY : height / 2 - (scale * (minY + maxY)) / 2,
  ];
  const [tx, ty] = seat();
  //: Same rule as `fitGraphToView`: see the note beside its own check.
  if (!graphMinimapFinite(tx, ty, scale)) return;
  const framed = d3.zoomIdentity.translate(tx + offX, ty + offY).scale(scale);
  //: Instant is applied now, not as a zero-length transition: d3 runs that
  //: on its next timer frame, and the canvas paints one frame before it.
  //: As long as the notes' own glide (`GC_LAYOUT_MS`), so frame and notes
  //: arrive together.
  //: **A radial is balanced on its names too** (L-graph-93: the disc was 67% of the height at 2000x1100, a
  //: cap of 1:1 on a shape read whole): once the camera has arrived `gcBalanceFit` fits the dots and the
  //: names they drew to the map less its overlays, magnifying past 1:1 where the room allows.
  //: The Map of meaning too: its topic plates stand outside the dots' box, and one sat under the dock (2026-12-26).
  const balance = () => {
    if (!own || !(radial || gcTab.tree?.map)) return;
    gcTab.fitCheck = 2;
    gcRequestDraw(gcTab);
  };
  if (instant) {
    svg.interrupt().call(zoomBehavior.transform, framed);
    balance();
  } else graphGlide(svg, zoomBehavior, "transform", [framed], 700).on("end", balance);
}

// The graph was redrawn, so the two picked nodes are stale objects from the
// previous layout. Re-point them at the new ones by id, dropping them instead
// would mean a filter change silently threw away the trace you were reading.
function fillTracePickers(nodes) {
  const byId = new Map(nodes.map((n) => [String(n.id), n]));
  if (traceFromNode) traceFromNode = byId.get(String(traceFromNode.id)) || null;
  if (traceToNode) traceToNode = byId.get(String(traceToNode.id)) || null;
  renderTraceState();
}

function setTracePanelOpen(open) {
  traceModeActive = open;
  if (!open) clearTrace({ quiet: true });
  $("graph-trace").classList.toggle("hidden", !open);
  $("graph-trace-toggle")?.setAttribute("aria-expanded", String(open));
  $("graph-trace-toggle")?.setAttribute("aria-pressed", String(open));
  $("graph-trace-toggle")?.classList.toggle("is-on", open);
  // A mode has to look like one. Without this the map behaves differently
  // from a moment ago with nothing on screen saying so, which is the
  // difference between a tool and a glitch: the cursor becomes a crosshair
  // over the nodes and the graph card picks up a tinted edge.
  $("graph-card")?.classList.toggle("is-tracing", open);
  prefs.set("graph-trace-open", open ? "1" : "0");
  if (open) {
    renderTraceState();
    //: Coming back to the tab with a trace already run (a note in the path was
    //: opened) shows that trace, not the opening prompt over it. Both ends
    //: picked and no answer yet: one is on its way, so its line stays.
    if (graphTrace) renderTraceReadout({ ...graphTrace, hops: graphTrace.steps.length });
    else if (!traceFromNode || !traceToNode) showTraceMessage(traceHint());
  }
}

function pickTraceEnd(node) {
  if (!node) return;
  //: A second click on a picked end takes it back (the owner, 2026-11-30: the
  //: start could only be left by Undo, and clicking it again said it was
  //: "already the start"). The click that picked it is the click that unpicks.
  if (traceFromNode && String(traceFromNode.id) === String(node.id)) {
    unpickTraceEnd("from");
    return;
  }
  if (traceToNode && String(traceToNode.id) === String(node.id)) {
    unpickTraceEnd("to");
    return;
  }
  if (!traceFromNode && traceToNode) {
    // The start was unpicked and the end kept: this click is the new start.
    traceFromNode = node;
  } else if (!traceFromNode || traceToNode) {
    // Starting over: a third click begins a new trace rather than doing
    // nothing, which is what someone who has read the answer wants next.
    traceFromNode = node;
    traceToNode = null;
    graphTrace = null;
    graphTraceRoutes = [];
    graphTraceIndex = 0;
  } else {
    traceToNode = node;
  }
  renderTraceState();
  //: The ring on the picked note needs a frame whether or not a path follows.
  drawTrace();
  applyGraphHighlight();
  if (traceFromNode && traceToNode) runTrace();
  else showTraceMessage(traceHint());
}

//: In Trace the search box picks an end too: the one note a search has come down to (a picked row always is one).
pickTraceEnd.searched = (list) => {
  const [node] = list;
  if (!traceModeActive || list.length !== 1) return;
  if ([traceFromNode, traceToNode].some((end) => end && String(end.id) === String(node.id))) return;
  pickTraceEnd(node);
  graphSearchClear();
};

//: What the next click or tap does, the bar's one line until there is an answer.
function traceHint() {
  return traceFromNode ? "Now pick the note to end at, on the map or by searching" : "Pick the note to start from, on the map or by searching";
}

//: Takes one end back and the path with it: a path needs both. The other end
//: stays picked, so a wrong start costs one click and not two.
function unpickTraceEnd(which) {
  if (which === "from") traceFromNode = null;
  else traceToNode = null;
  graphTrace = null;
  graphTraceRoutes = [];
  graphTraceIndex = 0;
  renderTraceState();
  drawTrace();
  applyGraphHighlight();
  showTraceMessage(traceHint());
}

function traceLabel(node) {
  const text = (node?.preview || "").trim();
  return text.length > 32 ? `${text.slice(0, 31)}…` : text || `note #${node?.id}`;
}
