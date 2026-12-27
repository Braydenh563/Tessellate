// whiteboard-map-radial.js: the tidy scope, cross-link looks, the radial ring, stamps, topic styles, line style, branch structures and boundaries.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// Whole-map when a root gained a child: a new top-level branch changes where
// every other branch has to sit, so tidying only the new one would leave it
// sitting on top of its neighbour.
function wbMapTidyBranchScope(parentId) {
  if (WB_MAP_COLUMN_LAYOUTS.has(wbMapLayout())) return null;
  const index = wbMapIndex();
  //: A structured branch that grows moves whatever sits beside its box.
  if (index.nodes.some((o) => o.data?.branch_layout)) return null;
  const parent = parentId != null ? index.byId.get(parentId) : null;
  return parent && parent.parent_id != null ? parent.parent_id : null;
}

//: The board top bar's map controls: a "Map" chip that says what this board
//: is, the layout picker, and Tidy. All three are hidden on an ordinary
//: whiteboard rather than disabled, a control that can never apply here is
//: not a control you want to read past on every other board.
//:
//: The chip is `.library-chip`, which is the app's own filter-chip recipe
//: (DESIGN.md, "the interactive filter chip"), not a badge invented for the
//: canvas.
//: The whiteboard tools a map has no use for, by the tool name the dock
//: button carries. Freehand, the highlighter, the eraser and the fill paint on
//: a surface a map does not have; the six shapes, the sticky, the free text
//: box and the image place things a tree cannot hold, since everything on a
//: map is a node with a parent. Kept as a set rather than read off the hidden
//: sections, because this also has to answer "was the tool that is *currently*
//: selected one of these" after a board-to-map switch.
const WB_BOARD_ONLY_TOOLS = new Set([
  "draw", "highlighter", "eraser", "bucket",
  "line", "arrow", "rect", "circle", "triangle", "diamond",
  "sticky", "text", "frame",
]);

//: Which dock sections a map shows (MINDMAP_PLAN.md §12.0).
//:
//: The owner: "even though it is built off the whiteboard, it isnt the white
//: board and they needs to stay relatively separate with the mindmap having
//: controls specific to it, but the mindmap can keep important and usable
//: parts of the whiteboard." So this is a split, not a second dock: the
//: sections that only make sense on a board are marked in the markup, the
//: map's own sections are marked the other way, and the shared three (move,
//: connect, edit) carry no marker at all and are never touched here.
//: **The rail says which of the map's two connections its Connect tools
//: make** (MINDMAP_PLAN §13c). §13.3 measured the exact place the owner's
//: "there are two types of connections" is *felt*: the Connect section's two
//: buttons are the only things on screen with the word Connect on them, and
//: both make a **cross-link**. Nothing on the rail makes a branch, because a
//: branch is Tab, Enter, the ring or the node's own `+`. The words are the
//: cheapest possible fix and the one the plan asked for: on a map the tools
//: say cross-link and the section says what the other kind is and where it
//: comes from. On a board there is only one kind of link, so the board's own
//: words are left exactly as they were.
const WB_CONNECT_WORDS = {
  map: {
    section: ["Cross-link", "Join two branches without changing the tree. A branch itself is Tab, or the topic's own +"],
    "link-straight": ["Cross-link (C)", "Cross-link (C): drag from one topic to another. It is drawn in this map's own line style, dashed, and joins two branches without changing the tree"],
    "link-curved": ["Cross-link (C)", "Cross-link (C): drag from one topic to another"],
  },
  board: {
    section: ["Shapes and links", "Lines, boxes and links between things"],
    "link-straight": ["Straight connector (C)", "Straight connector (C): drag from one card to another"],
    "link-curved": ["Curved connector (Shift+C)", "Curved connector (Shift+C): drag from one card to another"],
  },
};

function wbMapCrossLinkLook(parsed) {
  const ends = wbMapCrossLinkLook.ends(parsed);
  if (!ends) return null;
  if (!wbMapCrossLinkMemo) {
    const index = wbMapIndex();
    wbMapCrossLinkMemo = { index, colors: wbMapNodeColors(index), layout: wbMapLayout(), looks: new Map() };
    queueMicrotask(() => { wbMapCrossLinkMemo = null; });
  }
  const { index, colors, layout } = wbMapCrossLinkMemo;
  const source = wbMapCrossLinkLook.shown(ends.source, index);
  const target = wbMapCrossLinkLook.shown(ends.target, index);
  if (!source || !target || source === target) return wbMapCrossLinkLook.inside;
  //: **Found once per link per pass** (W30 D26). One render asked for the same link's look three times
  //: (the path, the hand-drawn check, the label), 300 links at 4x CPU were about 640 ms of it. Keyed on
  //: everything the drawing reads from its two ends, so a node moved between two asks in one task is
  //: never answered with the old line; a branch laid out as a block (`_bl`) is not kept at all.
  const sz = (item) => (item._block ? null : wbMapNodeSize(item));
  const sourceBox = sz(source);
  const targetBox = sz(target);
  const kept = !source._bl && !target._bl && target._blTop == null && !source._block && !target._block;
  const stamp = kept
    ? `${parsed.type}|${source.id}|${target.id}|${source.x},${source.y},${source.parent_id}|${target.x},${target.y},${target.parent_id}|${sourceBox.w}x${sourceBox.h}|${targetBox.w}x${targetBox.h}|${parsed.bend ? `${parsed.bend.x},${parsed.bend.y}` : ""}|${JSON.stringify(parsed.sourceAnchor || 0)}${JSON.stringify(parsed.targetAnchor || 0)}`
    : "";
  const held = stamp ? wbMapCrossLinkMemo.looks.get(stamp) : undefined;
  if (held !== undefined) return held;
  const found = wbMapCrossLinkLook.built(parsed, source, target, index, colors, layout);
  if (stamp) wbMapCrossLinkMemo.looks.set(stamp, found);
  return found;
}

//: **A link into a folded branch runs to the topic that holds it** (L-mindmap-6600): it hung from the empty place the
//: hidden topic had. The topic a link's end is drawn at: itself, else the nearest one above it on show.
wbMapCrossLinkLook.shown = function (node, index) {
  const memo = wbMapCrossLinkMemo;
  memo.hidden ||= wbMapConcealed(index);
  let at = node;
  for (let hops = 0; at && memo.hidden.has(at.id) && hops < 64; hops++) at = index.byId.get(at.parent_id);
  return at && !memo.hidden.has(at.id) ? at : null;
};
//: Both ends inside one fold, or out of the view: a link with no line.
wbMapCrossLinkLook.inside = Object.freeze({ line: "", d: "", ribbon: false, colour: "", width: 0 });

//: Whether a link is drawn by the map (both ends topics on a map), without drawing it.
wbMapCrossLinkLook.ends = function (parsed) {
  if (!wbIsMap() || !parsed?.type?.startsWith("link-")) return null;
  const source = wbLinkItem(parsed.sourceKind || "node", parsed.sourceId);
  const target = wbLinkItem(parsed.targetKind || "node", parsed.targetId);
  return source && target && WB_MAP_KINDS.has(source.kind) && WB_MAP_KINDS.has(target.kind) ? { source, target } : null;
};

wbMapCrossLinkLook.built = function (parsed, source, target, index, colors, layout) {
  //: A leaf has no colour of its own (null in the map): it wears its
  //: branch's, so the nearest coloured ancestor is the one its line has.
  //: A root has none at all, so a link from one takes the target's branch,
  //: and failing both, the accent an uncoloured map line already draws in.
  const branchColour = (from) => {
    for (let at = from, hops = 0; at && hops < 64; hops++) {
      const own = colors.get(at.id);
      if (own) return own;
      at = at.parent_id != null ? index.byId.get(at.parent_id) : null;
    }
    return "";
  };
  const colour = branchColour(source) || branchColour(target) || currentAccentHex();
  //: Bent by hand: the board's own bent curve, still in the branch's colour
  //: and weight, since a bend is the one shape the map's lines cannot hold.
  if (parsed.bend && (parsed.bend.x || parsed.bend.y)) {
    const ends = wbResolveLinkEndpoints(parsed);
    if (!ends) return null;
    const line = wbLinkPathD("link-curved", ends.source, ends.target, null, 3, parsed.bend);
    return { line, d: line, ribbon: false, colour, width: 3 };
  }
  const style = wbMapTheme().edge_style || "curve";
  //: An end dropped on one of a topic's side ports keeps that side (K31):
  //: a board anchor is two fractions of the box, and a port on an edge's
  //: middle names the side the map's own pinned ends use.
  const sideOf = (f) => (!f ? null : f.y <= 0 ? "top" : f.y >= 1 ? "bottom" : f.x <= 0 ? "left" : f.x >= 1 ? "right" : null);
  const ghost = {
    ...target,
    _cross: true,
    data: { edge_style: style, edge_line: style === "curve" ? "tapered" : "even", edge_from: sideOf(parsed.sourceAnchor), edge_to: sideOf(parsed.targetAnchor) },
  };
  const line = wbMapEdgePathD(source, ghost, layout);
  const free = !ghost.data.edge_from && !ghost.data.edge_to;
  const round = free && (wbMapLevelLooks.calm() && wbMapCrossLinkLook.round(source, target, index, layout, line)
    || wbMapCrossLinkLook.overCentre(source, target, index, line));
  if (round) return { line: round, d: round, ribbon: false, colour, width: 2 * wbMapEdgeWeight(ghost) };
  const ribbon = wbMapEdgeIsRibbon(ghost);
  return {
    line,
    d: ribbon ? wbMapRibbonD(source, ghost, layout) : line,
    ribbon,
    colour,
    width: 3 * wbMapEdgeWeight(ghost),
  };
};

//: **A cross-link goes round the topics between its ends** (decision 49; 98 of them ran through a topic's words on a
//: map of 250). The line it would draw is kept when it is clear. Otherwise it leaves one topic sideways, runs down a
//: gap between two columns and comes back in, by the shortest gap that touches nothing. Null when no gap is clear,
//: or none is better than the plain line. A tree that grows down is the same walk with the axes swapped. A radial
//: or free map has no columns, so there the line bows instead (`wbMapCrossLinkLook.bow`).
wbMapCrossLinkLook.round = function (source, target, index, layout, line) {
  const down = layout === "tree-down" || layout === "org";
  const columns = layout !== "radial" && layout !== "free";
  const memo = wbMapCrossLinkMemo;
  if (!memo.boxes) {
    memo.hidden ||= wbMapConcealed(index);
    memo.boxes = index.nodes.filter((o) => !memo.hidden.has(o.id)).map((o) => {
      const { w, h } = wbMapNodeSize(o);
      return down ? { id: o.id, l: o.y, r: o.y + h, t: o.x, b: o.x + w } : { id: o.id, l: o.x, r: o.x + w, t: o.y, b: o.y + h };
    });
  }
  if (columns && !memo.lanes) {
    const half = Math.max(12, wbMapGapDepth() / 2);
    const seen = new Set();
    memo.lanes = [];
    for (const lane of memo.boxes.flatMap((b) => [b.l - half, b.r + half])) {
      const slot = Math.round(lane / 12);
      if (!seen.has(slot)) memo.lanes.push(lane);
      seen.add(slot);
    }
  }
  const from = memo.boxes.find((b) => b.id === source.id);
  const to = memo.boxes.find((b) => b.id === target.id);
  if (!from || !to) return null;
  const others = memo.boxes.filter((b) => b !== from && b !== to);
  const hits = (x1, y1, x2, y2, most) => {
    const l = Math.min(x1, x2) - 2, r = Math.max(x1, x2) + 2, t = Math.min(y1, y2) - 2, b = Math.max(y1, y2) + 2;
    let n = 0;
    for (const o of others) if (o.l < r && o.r > l && o.t < b && o.b > t && ++n >= most) break;
    return n;
  };
  const plain = wbMapCrossLinkLook.through(line, others, down);
  if (!plain) return null;
  if (!columns) return wbMapCrossLinkLook.bow(from, to, others, plain, memo.boxes.find((b) => b.id === index.roots[0]?.id) || from);
  const sy = (from.t + from.b) / 2;
  const ty = (to.t + to.b) / 2;
  //: Two links down one gap are two lines, not one.
  const beside = (((source.id * 7 + target.id * 3) % 5) - 2) * 4;
  let best = null;
  const side = (box, x) => (x > box.r ? box.r : x < box.l ? box.l : null);
  //: In on a side no branch uses where one is as good: on the side its own line comes in, the link reads as a branch.
  const busy = (box, end) => {
    const up = memo.boxes.find((b) => b.id === index.byId.get(box.id)?.parent_id);
    return up && (end === box.l) === (up.l < box.l) ? 240 : 0;
  };
  const ways = memo.lanes
    .map((lane) => ({ x: lane + beside, sx: side(from, lane + beside), tx: side(to, lane + beside) }))
    .filter((way) => way.sx != null && way.tx != null)
    .map((way) => ({ ...way, cost: Math.abs(way.x - way.sx) + Math.abs(way.x - way.tx) + busy(from, way.sx) + busy(to, way.tx) }))
    .sort((a, b) => a.cost - b.cost);
  let least = plain;
  for (const way of ways) {
    const n = hits(way.sx, sy, way.x, sy, least) + hits(way.x, sy, way.x, ty, least) + hits(way.x, ty, way.tx, ty, least);
    if (n >= least) continue;
    least = n;
    best = way;
    if (!n) break;
  }
  if (!best) return null;
  const { x, sx, tx } = best;
  const turn = Math.sign(ty - sy) || 1;
  const bend = Math.min(20, Math.abs(ty - sy) / 2, Math.abs(x - sx), Math.abs(x - tx));
  const tenth = (v) => Math.round(v * 10) / 10;
  const at = (a, b) => (down ? `${tenth(b)} ${tenth(a)}` : `${tenth(a)} ${tenth(b)}`);
  return `M${at(sx, sy)}L${at(x - Math.sign(x - sx) * bend, sy)}Q${at(x, sy)} ${at(x, sy + turn * bend)}`
    + `L${at(x, ty - turn * bend)}Q${at(x, ty)} ${at(x - Math.sign(x - tx) * bend, ty)}L${at(tx, ty)}`;
};

//: **A radial or free map's way round is one bow**: the column walk ran right round a branch there (2.25 times the
//: distance, L-mindmap-6651). The smallest of five bows that clears the most topics, the centre's side first; the
//: widest is under 1.4 times the distance. Null when none beats the plain line.
wbMapCrossLinkLook.bow = function (from, to, others, plain, centre) {
  const mid = (box) => ({ x: (box.l + box.r) / 2, y: (box.t + box.b) / 2 });
  const a = mid(from), b = mid(to), c = mid(centre);
  const dx = b.x - a.x, dy = b.y - a.y;
  const nx = -dy, ny = dx;
  const inward = Math.sign((c.x - (a.x + b.x) / 2) * nx + (c.y - (a.y + b.y) / 2) * ny) || 1;
  //: Where the way to `q` leaves a box.
  const leave = (box, q) => {
    const m = mid(box), vx = q.x - m.x, vy = q.y - m.y;
    const f = Math.min(1, (box.r - box.l) / 2 / Math.abs(vx || 1e-9), (box.b - box.t) / 2 / Math.abs(vy || 1e-9));
    return { x: m.x + vx * f, y: m.y + vy * f };
  };
  const steps = Math.max(24, Math.ceil(Math.hypot(dx, dy) / 12));
  const tenth = (v) => Math.round(v * 10) / 10;
  const at = (p) => `${tenth(p.x)} ${tenth(p.y)}`;
  let best = null;
  let least = plain;
  for (const bow of [0, 0.2, 0.4, 0.6, 0.8]) {
    for (const way of bow ? [inward, -inward] : [1]) {
      const q = { x: (a.x + b.x) / 2 + nx * bow * way, y: (a.y + b.y) / 2 + ny * bow * way };
      const p = leave(from, q), r = leave(to, q);
      const third = (end) => ({ x: end.x + (q.x - end.x) * (2 / 3), y: end.y + (q.y - end.y) * (2 / 3) });
      const line = `M${at(p)}C${at(third(p))} ${at(third(r))} ${at(r)}`;
      const n = wbMapCrossLinkLook.through(line, others, false, steps);
      if (n >= least) continue;
      least = n;
      best = line;
      if (!n) return best;
    }
  }
  return best;
};

//: How many of these boxes a drawn line passes through, read at `steps` points of its own path (one cubic, or a run
//: of straight pieces).
//: **A link between the two main branches ran behind the centre box**, so it could not be seen: it bows over it.
wbMapCrossLinkLook.overCentre = function (source, target, index, line) {
  const root = index.roots[0];
  if (!root || root === source || root === target) return null;
  const box = (o) => {
    const { w, h } = wbMapNodeSize(o);
    return { l: o.x, r: o.x + w, t: o.y, b: o.y + h };
  };
  const centre = box(root);
  if (!wbMapCrossLinkLook.through(line, [centre], false, 48)) return null;
  return wbMapCrossLinkLook.bow(box(source), box(target), [centre], 1, centre);
};

wbMapCrossLinkLook.through = function (line, boxes, down, steps = 24) {
  const nums = String(line).match(/-?\d*\.?\d+(?:e-?\d+)?/gi)?.map(Number) || [];
  const pts = [];
  for (let i = 0; i + 1 < nums.length; i += 2) pts.push(down ? { x: nums[i + 1], y: nums[i] } : { x: nums[i], y: nums[i + 1] });
  const cubic = /C/i.test(line) && pts.length === 4;
  const on = [];
  for (let i = 0; i <= steps; i++) {
    if (cubic) on.push(wbMapCubicAt(i / steps, ...pts));
    else {
      const along = (i / steps) * (pts.length - 1), k = Math.min(pts.length - 2, Math.floor(along)), f = along - k;
      on.push({ x: pts[k].x + (pts[k + 1].x - pts[k].x) * f, y: pts[k].y + (pts[k + 1].y - pts[k].y) * f });
    }
  }
  const xs = on.map((q) => q.x), ys = on.map((q) => q.y);
  const l = Math.min(...xs), r = Math.max(...xs), t = Math.min(...ys), u = Math.max(...ys);
  //: Only a box the line's own frame reaches is read point by point: 250 topics, most nowhere near.
  return boxes.filter((b) => b.l < r && b.r > l && b.t < u && b.b > t && on.some((q) => q.x > b.l && q.x < b.r && q.y > b.t && q.y < b.b)).length;
};

//: Where a drawn line starts and ends, read off its own path: the first
//: `M x y` and the last pair of numbers, which is the end point in every
//: command the map's lines use (L, C, and the elbow's run of Ls). The link's
//: handles sit here, so on a map they are on the line that is drawn rather
//: than on the board's anchor the link was first dropped on.
function wbPathEnds(d) {
  const nums = String(d).match(/-?\d*\.?\d+(?:e-?\d+)?/gi)?.map(Number) || [];
  if (nums.length < 4) return null;
  return {
    source: { x: nums[0], y: nums[1] },
    target: { x: nums[nums.length - 2], y: nums[nums.length - 1] },
  };
}

function wbMapCrossLinkType() {
  const style = window.wbMapState?.theme?.edge_style || "curve";
  return style === "straight" ? "link-straight" : "link-curved";
}

const WB_MAP_LINK_GLYPH = {
  curve: "M4 20 C4 11 20 13 20 4",
  straight: "M4 20 L20 4",
  elbow: "M4 20 L12 20 L12 4 L20 4",
};

function wbSyncMapLinkGlyph(button, isMap) {
  const svg = button?.querySelector("svg");
  if (!svg) return;
  let glyph = svg.querySelector("path.wb-map-link-glyph");
  for (const child of svg.children) {
    if (child !== glyph) child.classList.toggle("hidden", isMap);
  }
  if (!isMap) {
    glyph?.remove();
    return;
  }
  if (!glyph) {
    glyph = document.createElementNS("http://www.w3.org/2000/svg", "path");
    glyph.setAttribute("class", "wb-map-link-glyph");
    glyph.setAttribute("stroke-dasharray", "3 3");
    svg.appendChild(glyph);
  }
  glyph.setAttribute("d", WB_MAP_LINK_GLYPH[window.wbMapState?.theme?.edge_style] || WB_MAP_LINK_GLYPH.curve);
}

function wbSyncConnectWords(isMap) {
  const words = WB_CONNECT_WORDS[isMap ? "map" : "board"];
  //: Found by its role in the rail, not by its label: the label is what this
  //: function rewrites, so a lookup by `aria-label="Connect"` found nothing
  //: once a map had renamed it, and a board opened after a map kept the map's
  //: words.
  const section = document.querySelector("#wb-tool-group [data-tool=\"link-straight\"]")?.closest(".wb-tool-section");
  if (section) {
    const label = section.querySelector(".wb-tool-section-label");
    if (label) {
      label.textContent = words.section[0];
      label.title = words.section[1];
    }
    //: The group's own accessible name as well as the word in it: the label
    //: is `1x1` on screen (the rail's sections are named for a screen reader,
    //: not drawn), so the `aria-label` is what a screen reader actually says
    //: here and leaving it as "Connect" would keep the old vocabulary in the
    //: one place it is read aloud.
    section.setAttribute("aria-label", words.section[0]);
  }
  for (const tool of ["link-straight", "link-curved"]) {
    const button = document.querySelector(`#wb-tool-group [data-tool="${tool}"]`);
    if (!button) continue;
    button.setAttribute("aria-label", words[tool][0]);
    button.title = words[tool][1];
  }
  const straight = document.querySelector('#wb-tool-group [data-tool="link-straight"]');
  const curved = document.querySelector('#wb-tool-group [data-tool="link-curved"]');
  if (curved) curved.hidden = isMap;
  wbSyncMapLinkGlyph(straight, isMap);
}

function wbOpenMapRadial(node) {
  //: The ring lives in the page board's view (L-whiteboard-60): in an embed the plain menu opens instead.
  if (!wbInstances.onPage) return false;
  const ring = document.getElementById("wb-map-radial");
  const container = wbInstances.container();
  const host = document.getElementById("library-view-whiteboard");
  if (!ring || !container || !host || !node) return false;
  const box = wbItemBBox("object", node);
  if (!box) return false;
  // The node's centre in the view's own coordinates, through the live zoom
  // transform: the same route `wbUpdateSelectionBar` takes, because a ring
  // placed from the pointer instead would sit off-centre on every node whose
  // edge you happened to right-click.
  const t = d3.zoomTransform(container);
  const rect = container.getBoundingClientRect();
  const hostRect = host.getBoundingClientRect();
  const cx = rect.left - hostRect.left + t.applyX((box.minX + box.maxX) / 2);
  const cy = rect.top - hostRect.top + t.applyY((box.minY + box.maxY) / 2);
  wbMapRadialFor = node.id;
  //: The node's box on screen, not on the board: the slots are a fixed size in
  //: px whatever the zoom, so what the ring has to clear is what the node
  //: measures at the zoom in force.
  const shift = wbPlaceMapRadial(ring, host, cx, cy, {
    w: (box.maxX - box.minX) * t.k,
    h: (box.maxY - box.minY) * t.k,
  });
  //: **The topic goes with its ring.** A ring slid in from an edge is a ring
  //: whose hole no longer holds its topic, and the hole is the point of a pie
  //: (measured on a map's first topic, under the top bar: slid 118px down,
  //: the topic was behind the Add child sector). So the board pans by the
  //: same amount, once, and the topic is in the middle of the hole wherever
  //: it was on screen. Not animated: the ring is already drawn at the end
  //: position, and a board easing towards it would be a topic sliding
  //: through its own ring.
  if (shift && (shift.dx || shift.dy)) {
    d3.select(container).call(wbZoom.translateBy, shift.dx / t.k, shift.dy / t.k);
  }
  wbSyncMapRadialAlt(false);
  const collapse = document.getElementById("wb-radial-collapse");
  if (collapse) {
    const folded = Boolean(node.data?.collapsed);
    const label = folded ? "Open this branch again (C)" : "Fold this branch away (C)";
    collapse.title = label;
    collapse.setAttribute("aria-label", label);
    const name = collapse.querySelector(".wb-map-radial-name");
    if (name) name.textContent = folded ? "Unfold" : "Fold";
    //: A leaf has nothing to fold. Disabled rather than gone: a ring whose
    //: slots move about with the node under them is a ring nobody can learn.
    collapse.disabled = (wbMapIndex().childrenOf.get(node.id) || []).length === 0;
    const glyph = collapse.querySelector("i");
    if (glyph) glyph.className = `ph ph-caret-circle-${folded ? "right" : "down"}`;
  }
  wbMarkMapRadialNode(node.id);
  wbUpdateSelectionBar();
  return true;
}

//: The node an open ring acts on, or null. Every slot goes through this so a
//: ring whose node has since been deleted closes instead of throwing.
function wbMapRadialNode() {
  if (wbMapRadialFor == null) return null;
  const node = (wbState.objects || []).find((o) => o.id === wbMapRadialFor);
  if (!node || !WB_MAP_KINDS.has(node.kind)) {
    wbCloseMapRadial();
    return null;
  }
  return node;
}

//: Everything the strip and the radial can set on a node, in one list, so a
//: copy carries what the original wore and "reset to the branch" clears
//: exactly the same set. A key added to one and not the other is how a copy
//: quietly loses its colour.
//:
//: The line's own four (`edge_style`, `edge_dashed`, `edge_width`,
//: `edge_arrow`) belong here for the same reason its label always did: they
//: are written from the strip and the link ring onto the node, so a branch
//: copied without them comes out drawn differently from the one it was copied
//: from. The first two were missing until item 177 added the other two, which
//: is what made the gap worth closing rather than recording again: half a
//: line's look travelling with a copy is worse than none of it.
const WB_MAP_STYLE_KEYS = [
  "color", "bold", "italic", "font_size", "align", "icon", "link", "edge_label",
  "edge_label_dx", "edge_label_dy", "edge_label_size", "edge_label_bold", "edge_label_color", "edge_label_chip",
  "shape", "core", "spine", "fill", "effect", "edge_style", "edge_line", "branch_line", "edge_dashed", "edge_width", "edge_arrow",
  //: The waypoint on the line (§12.1 item 5's third) belongs with the other
  //: four for the same reason: it is written from the line itself onto the
  //: node, and a branch copied without it comes out drawn differently from the
  //: one it was copied from.
  "edge_bend", "edge_slide", "edge_from", "edge_to",
];

//: **Reaction stamps and votes** (Miro; MINDMAP_PLAN 14.4): six Phosphor
//: glyphs, not emoji, for decision 34's reason (an emoji is drawn
//: differently by every system), each with its count.
const WB_MAP_STAMPS = Object.freeze([
  ["up", "thumbs-up", "Vote"], ["heart", "heart", "Love it"], ["star", "star", "Star"],
  ["check", "check-circle", "Agree"], ["question", "question", "Question"], ["fire", "fire", "Hot"],
]);

//: **A stamp is a toggle per person** (INBOX 1493, "no wqay tp remove a stamp
//: vote"): a press adds yours, a second press takes yours back; `stamped` names
//: the stamps that are yours, each one counted in `stamps` too. A count from
//: before the toggle has no owner, so it comes down with the chip's menu:
//: Remove one ("one") or Clear all ("all"). Pure: returns the patch and the
//: words for the live region, or null when there is nothing to do.
function wbMapStampPatch(data, name, how) {
  const known = WB_MAP_STAMPS.find(([n]) => n === name);
  if (!known) return null;
  const stamps = { ...(data?.stamps || {}) };
  let mine = (Array.isArray(data?.stamped) ? data.stamped : []).filter((n) => stamps[n] > 0 && n !== name);
  const owned = Array.isArray(data?.stamped) && data.stamped.includes(name);
  const count = stamps[name] || 0;
  let said;
  if (how === "toggle" && owned) {
    stamps[name] = count - 1;
    said = `${known[2]}: yours taken back.`;
  } else if (how === "toggle") {
    if (count >= 999) return null;
    stamps[name] = count + 1;
    mine.push(name);
    said = `${known[2]}: yours added.`;
  } else if (!count) {
    return null;
  } else if (how === "one") {
    stamps[name] = count - 1;
    if (owned && stamps[name] > 0) mine.push(name);
    said = `${known[2]}: one removed.`;
  } else {
    delete stamps[name];
    said = `${known[2]}: cleared.`;
  }
  if (!(stamps[name] > 0)) delete stamps[name];
  return { stamps: Object.keys(stamps).length ? stamps : null, stamped: mine.length ? mine : null, said };
}

//: One press, one Undo step.
async function wbMapStampSet(node, name, how) {
  const patch = node ? wbMapStampPatch(node.data, name, how) : null;
  if (patch) await wbMapSetExtra(node, { stamps: patch.stamps, stamped: patch.stamped }, patch.said);
}

//: One stamp's chip, on a topic or on a board item: a press toggles yours, and its options open from the chip itself
//: (right-click, a touch hold, or Shift+F10 on it), so no second button stands beside each one.
function wbStampChip(name, glyph, said, count, yours, press) {
  const chip = document.createElement("button");
  chip.type = "button";
  chip.className = "wb-map-stamp";
  chip.dataset.stamp = name;
  chip.setAttribute("aria-pressed", String(yours));
  chip.setAttribute("aria-keyshortcuts", "Shift+F10");
  const act = yours ? "press to take yours back" : "press to add yours";
  chip.title = `${said}: ${act}; right-click or hold to remove`;
  chip.setAttribute("aria-label", `${said}, ${count}${yours ? ", yours included" : ""}. ${act[0].toUpperCase()}${act.slice(1)}; Shift+F10 for more.`);
  const icon = document.createElement("i");
  icon.className = `ph ph-${glyph}`;
  icon.setAttribute("aria-hidden", "true");
  chip.append(icon, String(count));
  const options = () => {
    const box = chip.getBoundingClientRect();
    openMenuAtPoint([
      makeMenuItem("Remove one", "Takes one off the count", () => press("one")),
      { ...makeMenuItem("Clear all", `Every count of this stamp; ${keysOr("undo", "Undo")} brings them back`, () => press("all")), danger: true },
    ], `${said} stamp options`, box.left, box.bottom, chip);
  };
  chip.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    event.stopPropagation();
    options();
  });
  chip.addEventListener("keydown", (event) => {
    if (event.key !== "ContextMenu" && !(event.key === "F10" && event.shiftKey)) return;
    event.preventDefault();
    event.stopPropagation();
    options();
  });
  wireLongPress(chip, options);
  return chip;
}

//: A topic's callout (canvasdepth2), read off its own data: content. The
//: card wraps (`data-extras`) only while it carries one, so every other topic
//: keeps the one row it has always been.
function wbMapPaintExtras(node, data) {
  const words = typeof data.callout === "string" ? data.callout.trim() : "";
  const callout = wbMapCache.part(node, "callout", Boolean(words));
  if (callout) {
    callout.hidden = !words;
    if (callout.textContent !== words) callout.textContent = words;
    callout.title = words ? "Callout: double-click to change it" : "";
  }
  const labels = Array.isArray(data.labels) ? data.labels.filter((l) => typeof l === "string" && l.trim()) : [];
  const stamps = WB_MAP_STAMPS.filter(([name]) => data.stamps?.[name] > 0);
  const tags = wbMapCache.part(node, "tags", labels.length > 0 || stamps.length > 0);
  if (tags) {
    tags.hidden = !labels.length && !stamps.length;
    const mine = Array.isArray(data.stamped) ? data.stamped : [];
    const key = `${labels.join("\u0000")}|${stamps.map(([name]) => `${name}${data.stamps[name]}${mine.includes(name) ? "m" : ""}`).join(",")}`;
    if (tags.dataset.key !== key) {
      tags.dataset.key = key;
      tags.replaceChildren(...labels.map((label) => {
        const chip = document.createElement("span");
        chip.className = "wb-map-tag";
        chip.textContent = label;
        return chip;
      }), ...stamps.map(([name, glyph, said]) => wbStampChip(name, glyph, said, data.stamps[name], mine.includes(name),
        (how) => wbMapStampSet(wbMapLiveDatum({ id: Number(node.dataset.id) }), name, how))));
    }
    tags.title = labels.length ? "Labels: double-click to change them" : "";
  }
  if (words || labels.length || stamps.length) node.dataset.extras = "";
  else delete node.dataset.extras;
}

//: Labels as one comma-separated answer; an empty answer from a topic that
//: has some keeps them (Escape is never destructive), removing is its row.
async function wbMapEditLabels(node) {
  if (!node) return;
  const current = Array.isArray(node.data?.labels) ? node.data.labels : [];
  const answer = String((await promptDialog("Labels for this topic, separated by commas (up to eight).", current.join(", "),
    { confirmLabel: current.length ? "Change the labels" : "Add the labels" })) ?? "");
  const next = [...new Set(answer.split(",").map((l) => l.trim().slice(0, 30)).filter(Boolean))].slice(0, 8);
  if (!next.length || next.join(",") === current.join(",")) return;
  await wbMapSetExtra(node, { labels: next }, current.length ? "Labels changed." : "Labels added.");
}

//: Add, change or (with an empty answer from a filled one) keep a callout;
//: removing is its own menu row, `wbMapEditLink`'s rule for Escape.
async function wbMapEditCallout(node) {
  if (!node) return;
  const current = String(node.data?.callout || "");
  const next = String((await promptDialog("What should the callout over this topic say?", current,
    { confirmLabel: current ? "Change the callout" : "Add the callout" })) ?? "").trim().slice(0, 200);
  if (!next || next === current) return;
  await wbMapSetExtra(node, { callout: next }, current ? "Callout changed." : "Callout added.");
}

//: A callout, labels or stamps changed: the field and the tidy that makes
//: room for the taller card are one Undo step.
async function wbMapSetExtra(node, patch, said) {
  await wbRecordGesture(async () => {
    await wbMapSetNodeStyle(node, patch);
    renderWhiteboardNow();
    if (wbMapLaysOut()) await wbMapTidy({ quiet: true });
  });
  renderWhiteboardNow();
  if (said) wbAnnounce(said);
}

//: What the line into a topic says. Stored on the child, which is the end of
//: a tree edge that has exactly one of them (see the schema's own comment),
//: and drawn by `wbRenderMapEdges`.
async function wbMapLabelEdge(id) {
  const index = wbMapIndex();
  const node = index.byId.get(id);
  if (!node) return;
  if (!index.byId.has(node.parent_id)) {
    toast("A trunk has no line into it to label.");
    return;
  }
  const current = node.data?.edge_label || "";
  const answer = await promptDialog(
    "What does the line into this topic say?",
    current,
    { confirmLabel: current ? "Change the label" : "Add the label" }
  );
  //: **An empty answer changes nothing.** `promptDialog` resolves `""` for
  //: Escape, Cancel and an empty field alike, so "empty removes it" would
  //: make Escape destructive. Removing is its own row in the node menu
  //: ("Take the label off the line"), the way Unlink is for a link.
  const text = String(answer ?? "").trim();
  if (!text) return;
  await wbMapSetNodeStyle(node, { edge_label: text.slice(0, 80) });
  renderWhiteboardNow();
}

//: "Back to the branch" (§12.0: "'Reset to branch' on any node"). Drops every
//: key the strip and the radial can set, in one list rather than one button
//: per property, which is what makes it usable as the way out of a node you
//: have over-decorated.
async function wbMapResetToBranch(id) {
  const node = (wbState.objects || []).find((o) => o.id === id);
  if (!node) return;
  const own = WB_MAP_STYLE_KEYS.filter((key) => node.data?.[key] != null);
  const may = await wbResetSelectedStyle.ask(own);
  if (!may) return;
  await wbMapSetNodeStyle(node, Object.fromEntries(own.filter(may).map((key) => [key, null])));
  renderWhiteboardNow();
  //: What it goes back to depends on whether the map says anything (§13e):
  //: on a themed map a reset topic follows the map, and a toast that said
  //: "the branch's own look" over a topic that just took the map's would be
  //: describing the wrong thing.
  //: Every topic has a level now (§14), so what it goes back to is that.
  toast(Object.keys(wbMapTheme()).length
    ? "Back to following this map and its level."
    : "Back to its level's look and its branch's colour.");
}

//: **What Copy style carries from a topic** (MINDMAP_PLAN.md decision 42):
//: how it is drawn, never what it is. Not the icon, the core mark, the link,
//: the line's label or its waypoint: a pasted look that renamed a topic's
//: icon or bent its line would be pasting content.
const WB_MAP_PASTE_STYLE_KEYS = [
  "color", "bold", "italic", "font_size", "align", "shape", "spine", "fill", "effect",
  "edge_style", "edge_line", "branch_line", "edge_dashed", "edge_width", "edge_arrow",
];

//: A topic's look as a patch: every key, `null` where it says nothing, so a
//: paste makes the target look the same rather than adding to what it had.
function wbMapTopicStyle(node) {
  const style = {};
  for (const key of WB_MAP_PASTE_STYLE_KEYS) {
    const value = node?.data?.[key];
    style[key] = value === undefined || value === "" ? null : value;
  }
  return style;
}

function wbCloseMapLinkRadial() {
  const ring = document.getElementById("wb-map-link-radial");
  if (!ring || ring.classList.contains("hidden")) return;
  if (ring.contains(document.activeElement)) wbInstances.container()?.focus({ preventScroll: true });
  ring.classList.add("hidden");
  wbMapLinkRadialFor = null;
  wbMapLinkRadialCross = null;
}

//: A cross-link, read from a sketch row: its parsed data plus both topics,
//: or null for a sketch that is not one (an ordinary board connector, a link
//: to a card, a line whose ends are gone). One reader, because every slot
//: below and the renderer's own dashed class all have to agree about what
//: counts as a cross-link.
function wbMapCrossLinkInfo(sketchId) {
  if (!wbIsMap()) return null;
  const sketch = (wbState.sketches || []).find((x) => x.id === sketchId);
  if (!sketch) return null;
  let data = null;
  try {
    data = JSON.parse(sketch.data);
  } catch {
    return null;
  }
  if (!data || !String(data.type || "").startsWith("link-")) return null;
  const index = wbMapIndex();
  const source = index.byId.get(data.sourceId);
  const target = index.byId.get(data.targetId);
  if (!source || !target) return null;
  return { sketch, data, source, target, index };
}

//: A waypoint handle shown or hidden, with the line's `<g>` that shows its ends.
function wbMapEdgeShown(handle, on) {
  handle.classList.toggle("is-shown", on);
  const path = handle._wbPath;
  const grips = [handle, ...path._wbEnds];
  if (on) {
    path._wbHost.append(...grips);
    wbInstances.layer("wb-overlay-zoom-group").appendChild(path._wbHost);
    return;
  }
  const label = path.parentNode.querySelector(".wb-map-edge-label");
  for (const grip of grips) path.parentNode.insertBefore(grip, label);
  path._wbHost.remove();
}

//: A branch's own structure, by the words its menu uses (XMind's list).
const WB_MAP_BRANCH_STRUCTURES = Object.freeze([
  ["logic-right", "Logic chart"], ["tree-down", "Org chart"], ["tree-table", "Tree table"], ["timeline", "Timeline"],
  ["fishbone", "Fishbone"], ["tree-both", "Map, both sides"], ["tree-right", "Tree, to the right"],
  ["tree-left", "Tree, to the left"], ["radial", "Radial"],
]);

//: Give a branch its own structure, or `null` to follow the map again: the
//: field and the tidy it causes are one Undo step.
async function wbMapSetBranchLayout(node, value) {
  if (!node) return;
  await wbRecordGesture(async () => {
    await wbMapSetNodeStyle(node, { branch_layout: value });
    await wbMapTidy({ quiet: true });
  });
  renderWhiteboardNow();
  const name = WB_MAP_BRANCH_STRUCTURES.find(([v]) => v === value)?.[1];
  wbAnnounce(name ? `This branch is laid out as ${name.toLowerCase()}.` : "This branch follows the map's layout again.");
}

//: **Dragging a node pins it.** The other half of the tidy bargain above: a
//: position you chose by hand is a decision, and the next Tidy has to leave it
//: alone or the gesture is pointless. Called from the object drag's own end
//: handler, and only for a real move on a map, a click that happened to
//: register as a zero-length drag must not silently pin anything.
//:
//: **The pin is drawn on the one topic, not by a render** (L-mindmap-26). The
//: render it used to schedule redrew every line the drop had moved: at 500
//: topics 93ms, landing in the next gesture's first frame (mapperf.js, the
//: branch pick-up after a first node drag, 162.6ms). The pin is one class (a
//: dashed border, no size change), and the only other thing that render
//: placed was the moved topics' mid-line `+` buttons, placed here for those
//: topics alone. `origin` is the drag's bulk origin, the branch it carried.
async function wbMapPinOnDrag(d, origin = null) {
  if (!wbIsMap() || !WB_MAP_KINDS.has(d.kind) || d.data?.pinned) return;
  d.data = { ...d.data, pinned: true };
  await wbSaveObject(d);
  wbItemElement("object", d.id)?.classList.add("wb-map-pinned");
  const moved = new Set([d.id]);
  for (const entry of origin?.values?.() || []) if (entry.kind === "object") moved.add(entry.item.id);
  wbRenderMapEdges({ only: moved, plusesOnly: true });
}

const WB_MAP_BRACE_GAP = 10;

const WB_MAP_BRACE_W = 14;

//: The box round a topic and every topic under it that is showing.
function wbMapBranchBox(index, hidden, id) {
  let box = null;
  for (const node of wbMapSubtree(index, id)) {
    if (hidden.has(node.id)) continue;
    const size = wbMapNodeSize(node);
    const r = { minX: node.x, minY: node.y, maxX: node.x + size.w, maxY: node.y + size.h };
    box = box
      ? { minX: Math.min(box.minX, r.minX), minY: Math.min(box.minY, r.minY), maxX: Math.max(box.maxX, r.maxX), maxY: Math.max(box.maxY, r.maxY) }
      : r;
  }
  return box;
}
