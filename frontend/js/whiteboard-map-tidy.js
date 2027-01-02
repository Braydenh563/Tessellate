// whiteboard-map-tidy.js: restoring deleted rows, the tidy tree walk, column layouts and the layout positions.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: Put a deleted subtree back, parents first, and return the new ids of its
//: top rows (the ones whose parent was not deleted with them).
//:
//: **Two writes per topic, so it comes back as it was.** `POST .../nodes`
//: is the only route that sets `parent_id` (it runs the cycle check) and it
//: takes the text and the colour alone, so a restored topic used to come back
//: plain: its shape, fill, icon, picture, fold, size and place among its
//: siblings gone. The `PUT` after it writes the rest of the row as it was.
//:
//: **Its cross-links come back too, between the restored topics**: each end
//: that was inside the branch is translated to the new id, an end outside it
//: keeps its own (it still exists). And **every older history entry that
//: named a restored topic is rewritten** (`wbRemapUndoIds`), because the new
//: topics have new ids and the stacks would otherwise point at nothing.
async function wbMapRestoreRows(rows, links = []) {
  const boardId = window.currentBoardId;
  const remap = new Map();
  const tops = [];
  for (const row of rows) {
    // **A parent that was not itself deleted keeps its own id.** The first
    // version fell back to `null` whenever `remap` had no entry, which is
    // true for exactly one row, the top of the deleted subtree, whose
    // parent is still sitting on the board. So the branch came back as a
    // *root* instead of reattaching where it was taken from. Only a parent
    // inside `rows` needs translating, because only those have new ids.
    const parent = row.parent_id == null
      ? null
      : remap.get(row.parent_id) ?? row.parent_id;
    const body = {
      kind: row.kind,
      parent_id: parent,
      text: row.data?.content || "",
      x: row.x,
      y: row.y,
    };
    if (row.data?.ref_id != null) body.ref_id = row.data.ref_id;
    if (row.data?.color) body.color = row.data.color;
    try {
      const made = await apiJson(`/whiteboard/boards/${boardId}/nodes`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      const full = await apiJson(`/whiteboard/objects/${made.id}`, {
        method: "PUT",
        body: JSON.stringify({
          kind: made.kind,
          board_id: made.board_id,
          //: A topic never moved sorts by its id, and it has a new one: the old id keeps its place among its siblings.
          data: { ...made.data, order: row.id, ...(row.data || {}) },
          x: row.x,
          y: row.y,
          z: row.z ?? made.z,
          width: row.width ?? made.width,
          height: row.height ?? made.height,
          rotation: row.rotation ?? null,
          group_id: row.group_id ?? null,
        }),
      });
      remap.set(row.id, made.id);
      if (!remap.has(row.parent_id) || row.parent_id == null) tops.push(made.id);
      wbState.objects.push({ ...made, ...full, parent_id: made.parent_id });
    } catch (err) {
      toast(err.message || voiceLine("failed", "restore that topic"), true);
      break;
    }
  }
  const linkRemap = new Map();
  for (const link of links) {
    let data;
    try {
      data = JSON.parse(link.data);
    } catch {
      continue;
    }
    if (!data || typeof data !== "object") continue;
    const ends = [["sourceId", "sourceKind"], ["targetId", "targetKind"]];
    let whole = true;
    for (const [idKey, kindKey] of ends) {
      if ((data[kindKey] || "node") !== "object") continue;
      if (remap.has(data[idKey])) data[idKey] = remap.get(data[idKey]);
      // An end that is neither restored nor still on the board (the restore
      // stopped part way, or the far topic was deleted since) would be a line
      // to nowhere, which the server cleans up everywhere else.
      else if (!(wbState.objects || []).some((o) => o.id === data[idKey])) whole = false;
    }
    if (!whole) continue;
    try {
      const made = await apiJson("/whiteboard/sketches", {
        method: "POST",
        body: JSON.stringify({
          data: JSON.stringify(data),
          board_id: link.board_id ?? boardId,
          x: link.x ?? 0,
          y: link.y ?? 0,
          z: link.z ?? 0,
          group_id: link.group_id ?? null,
        }),
      });
      linkRemap.set(link.id, made.id);
      wbState.sketches = wbState.sketches || [];
      wbState.sketches.push(made);
    } catch (err) {
      toast(err.message || voiceLine("failed", "restore a link"), true);
    }
  }
  wbRemapUndoIds(remap, linkRemap);
  return tops;
}

//: One tidy pass. `roots` are wrapper objects `{obj, children}`; everything
//: else on a wrapper is the algorithm's own bookkeeping.
function wbTidyFirstWalk(v, breadthOf, gap) {
  if (!v.children.length) {
    v.prelim = v.number > 0 && v.parent
      ? v.parent.children[v.number - 1].prelim + wbTidyDistance(v, v.parent.children[v.number - 1], breadthOf, gap)
      : 0;
    return;
  }
  let defaultAncestor = v.children[0];
  for (const w of v.children) {
    wbTidyFirstWalk(w, breadthOf, gap);
    defaultAncestor = wbTidyApportion(w, defaultAncestor, breadthOf, gap);
  }
  wbTidyExecuteShifts(v);
  const midpoint = (v.children[0].prelim + v.children[v.children.length - 1].prelim) / 2;
  const left = v.number > 0 && v.parent ? v.parent.children[v.number - 1] : null;
  if (left) {
    v.prelim = left.prelim + wbTidyDistance(v, left, breadthOf, gap);
    v.mod = v.prelim - midpoint;
  } else {
    v.prelim = midpoint;
  }
}

//: How far apart two nodes on the same level must sit: half of each one's own
//: breadth plus the gap. The constant this replaces is the whole difference
//: between a tidy tree of identical boxes and one of real, differently-sized
//: nodes: with a constant, a tall node overlaps its neighbours and a short
//: one leaves a hole. `gap` is asked of the two (`wbMapSpacing.between`).
function wbTidyDistance(a, b, breadthOf, gap) {
  return (breadthOf(a) + breadthOf(b)) / 2 + gap(a, b);
}

function wbTidyNextLeft(v) {
  return v.children.length ? v.children[0] : v.thread;
}

function wbTidyNextRight(v) {
  return v.children.length ? v.children[v.children.length - 1] : v.thread;
}

function wbTidyMoveSubtree(wm, wp, shift) {
  const subtrees = wp.number - wm.number;
  if (!subtrees) return;
  wp.change -= shift / subtrees;
  wp.shift += shift;
  wm.change += shift / subtrees;
  wp.prelim += shift;
  wp.mod += shift;
}

function wbTidyExecuteShifts(v) {
  let shift = 0;
  let change = 0;
  for (let i = v.children.length - 1; i >= 0; i -= 1) {
    const w = v.children[i];
    w.prelim += shift;
    w.mod += shift;
    change += w.change;
    shift += w.shift + change;
  }
}

function wbTidyAncestor(vim, v, defaultAncestor) {
  return vim.ancestor && vim.ancestor.parent === v.parent ? vim.ancestor : defaultAncestor;
}

//: The part that makes the tree *tidy*: walk the right contour of everything
//: to the left and the left contour of this subtree in step, and push this
//: subtree right by however much they overlap. The threads (`nextLeft` /
//: `nextRight` falling back to `.thread`) are what keep it linear-time instead
//: of re-walking whole subtrees.
function wbTidyApportion(v, defaultAncestor, breadthOf, gap) {
  const left = v.number > 0 && v.parent ? v.parent.children[v.number - 1] : null;
  if (!left) return defaultAncestor;
  let vip = v;
  let vop = v;
  let vim = left;
  let vom = vip.parent.children[0];
  let sip = vip.mod;
  let sop = vop.mod;
  let sim = vim.mod;
  let som = vom.mod;
  while (wbTidyNextRight(vim) && wbTidyNextLeft(vip)) {
    vim = wbTidyNextRight(vim);
    vip = wbTidyNextLeft(vip);
    vom = wbTidyNextLeft(vom);
    vop = wbTidyNextRight(vop);
    vop.ancestor = v;
    const shift = vim.prelim + sim - (vip.prelim + sip) + wbTidyDistance(vim, vip, breadthOf, gap);
    if (shift > 0) {
      wbTidyMoveSubtree(wbTidyAncestor(vim, v, defaultAncestor), v, shift);
      sip += shift;
      sop += shift;
    }
    sim += vim.mod;
    sip += vip.mod;
    som += vom.mod;
    sop += vop.mod;
  }
  if (wbTidyNextRight(vim) && !wbTidyNextRight(vop)) {
    vop.thread = wbTidyNextRight(vim);
    vop.mod += sim - sop;
  }
  if (wbTidyNextLeft(vip) && !wbTidyNextLeft(vom)) {
    vom.thread = wbTidyNextLeft(vip);
    vom.mod += sip - som;
    return v;
  }
  return defaultAncestor;
}

//: **The structures XMind has beyond the tree** (MINDMAP_PLAN 15, row 6):
//: a timeline, a fishbone and a tree table. Each lays a main branch out as a
//: column, the topic then its whole branch one row each, indented by depth,
//: and differs only in where the columns go: along an axis through the
//: centre (timeline, branches below and above in turn), off a spine that
//: runs left from the head (fishbone, pairs above and below), or side by
//: side under the centre (tree table). A new topic moves its neighbours'
//: columns, so these tidy the whole map on an add (`wbMapTidyBranchScope`).
const WB_MAP_COLUMN_LAYOUTS = new Set(["timeline", "fishbone", "tree-table"]);

//: The line a layout draws when neither the topic nor the map's look sets
//: one: right angles for the logic chart and the table, straight ribs for
//: the fishbone.
const WB_MAP_LAYOUT_EDGE = Object.freeze({ "logic-right": "elbow", "tree-table": "elbow", fishbone: "straight" });

const WB_MAP_INDENT = 24;

//: Every layout by its picker's words, in the picker's order (index.html's
//: `#wb-map-layout`, `tests/test_map_layouts.py` holds the two together).
const WB_MAP_LAYOUT_NAMES = Object.freeze([
  ["tree-right", "Tree, to the right"], ["tree-left", "Tree, to the left"], ["tree-both", "Tree, both sides"],
  ["tree-down", "Tree, downward"], ["radial", "Radial"], ["logic-right", "Logic chart"], ["timeline", "Timeline"],
  ["fishbone", "Fishbone"], ["tree-table", "Tree table"], ["free", "Free"],
]);

function wbMapEdgeStyle(child) {
  const layout = child._bl || wbMapLayout();
  //: A calm timeline's branches are lists of plain words: a curve down the middle ran through every one of them.
  const list = layout === "timeline" && wbMapLevelLooks.calm() ? "elbow" : "curve";
  return wbMapThemedData(child).edge_style || WB_MAP_LAYOUT_EDGE[layout] || list;
}

function wbMapColumnPositions(index, layout) {
  const positions = new Map();
  const size = (o) => wbMapNodeSize(o);
  const gapB = wbMapGapBreadth();
  const gapD = wbMapGapDepth();
  const kidsOf = (o) => (o.data?.collapsed ? [] : index.childrenOf.get(o.id) || []);
  //: A branch as rows: each descendant of `top` with its depth under it.
  const rowsUnder = (top) => {
    const out = [];
    const walk = (o, depth) => {
      for (const kid of kidsOf(o)) {
        out.push({ o: kid, depth });
        walk(kid, depth + 1);
      }
    };
    walk(top, 0);
    return out;
  };
  const extent = (rows) => {
    let w = 0;
    let h = 0;
    for (const r of rows) {
      const s = size(r.o);
      w = Math.max(w, r.depth * WB_MAP_INDENT + s.w);
      h += s.h + gapB;
    }
    return { w, h: rows.length ? h - gapB : 0 };
  };
  //: Rows from `y` down, or up from `y` (each row's bottom at the cursor),
  //: nearest first either way, so a branch reads away from its topic.
  //: `edge` set, rows hang from a right edge instead: each indents in from it.
  const stack = (rows, x, y, up, edge) => {
    let cursor = y;
    const at = (r, s) => (edge == null ? x + r.depth * WB_MAP_INDENT : edge - r.depth * WB_MAP_INDENT - s.w);
    for (const r of rows) {
      const s = size(r.o);
      if (up) {
        cursor -= s.h;
        positions.set(r.o.id, { x: at(r, s), y: cursor });
        cursor -= gapB;
      } else {
        positions.set(r.o.id, { x: at(r, s), y: cursor });
        cursor += s.h + gapB;
      }
    }
  };
  const [root, ...others] = index.roots;
  const rs = size(root);
  const kids = kidsOf(root);
  positions.set(root.id, { x: 0, y: 0 });
  let bottom = rs.h;
  if (layout === "timeline") {
    const axis = rs.h / 2;
    let x = rs.w + gapD;
    //: Calm, the list stands one step in, so its lines run down beside it (`wbMapEdgeAnchors`) as a tree table's do.
    const step = wbMapLevelLooks.calm() ? 1 : 0;
    kids.forEach((kid, i) => {
      const ks = size(kid);
      const rows = rowsUnder(kid).map((r) => ({ o: r.o, depth: r.depth + step }));
      const ext = extent(rows);
      positions.set(kid.id, { x, y: axis - ks.h / 2 });
      if (i % 2 === 0) stack(rows, x, axis + ks.h / 2 + gapB, false);
      else stack(rows, x, axis - ks.h / 2 - gapB, true);
      bottom = Math.max(bottom, axis + ks.h / 2 + gapB + ext.h);
      x += Math.max(ks.w, ext.w) + gapD;
    });
  } else if (layout === "tree-table") {
    const top = rs.h + gapD;
    let x = 0;
    for (const kid of kids) {
      const ks = size(kid);
      const rows = rowsUnder(kid).map((r) => ({ o: r.o, depth: r.depth + 1 }));
      const ext = extent(rows);
      positions.set(kid.id, { x, y: top });
      stack(rows, x, top + ks.h + gapB, false);
      bottom = Math.max(bottom, top + ks.h + gapB + ext.h);
      x += Math.max(ks.w, ext.w) + gapB;
    }
    //: The centre over the middle of its columns.
    positions.set(root.id, { x: Math.max(0, (x - gapB - rs.w) / 2), y: 0 });
  } else {
    //: Fishbone: the head on the right, pairs of main branches above and
    //: below a spine at its middle, each pair one slot further left, the
    //: main topic farthest from the spine and its causes between.
    const spine = rs.h / 2;
    let right = -gapD;
    for (let i = 0; i < kids.length; i += 2) {
      const pair = kids.slice(i, i + 2).map((kid) => {
        //: Indented one step, as a tree table's rows are, so the line to a
        //: second cause drops beside the first instead of through it (L-mindmap-12).
        const rows = rowsUnder(kid).map((r) => ({ o: r.o, depth: r.depth + 1 }));
        return { kid, rows, ext: extent(rows), ks: size(kid) };
      });
      const w = Math.max(...pair.map((b) => Math.max(b.ks.w, b.ext.w)));
      const x = right - w;
      //: The column hangs from its right edge, so the rib's foot at the main
      //: topic's spine-side corner stands clear of the causes, which indent
      //: in from it; hung from the left, a tall stack's right edge reached
      //: past that corner and a shallow rib clipped it (L-ui-modernisation-105).
      pair.forEach((b, side) => {
        const tall = b.ks.h + (b.rows.length ? gapB + b.ext.h : 0);
        const edge = x + w;
        const topX = edge - b.ks.w;
        if (side === 0) {
          const y = spine - gapD - tall;
          positions.set(b.kid.id, { x: topX, y });
          stack(b.rows, x, y + b.ks.h + gapB, false, edge);
        } else {
          stack(b.rows, x, spine + gapD, false, edge);
          positions.set(b.kid.id, { x: topX, y: spine + gapD + tall - b.ks.h });
          bottom = Math.max(bottom, spine + gapD + tall);
        }
      });
      right = x - gapD;
    }
  }
  //: Any other root, with its branch, in a column under everything.
  let y = bottom + gapD;
  for (const other of others) {
    positions.set(other.id, { x: 0, y });
    const rows = rowsUnder(other).map((r) => ({ o: r.o, depth: r.depth + 1 }));
    stack(rows, 0, y + size(other).h + gapB, false);
    y += size(other).h + gapB + extent(rows).h + gapD;
  }
  //: The first root keeps its place, as in `wbMapTidyPositions`.
  const anchor = positions.get(root.id);
  const dx = root.x - anchor.x;
  const dy = root.y - anchor.y;
  for (const pos of positions.values()) {
    pos.x += dx;
    pos.y += dy;
  }
  return positions;
}

//: The tidy positions for every map node, as `Map(id -> {x, y})`.
//:
//: Pure: it reads sizes and the tree and returns coordinates, touching neither
//: the DOM nor the network. That is what lets `wbMapTidy` below run the whole
//: layout, then paint once and save once, §8's "auto-layout must run off the
//: paint path", which is a real constraint here because the whiteboard already
//: had a lag bug of exactly that shape (task #71).
function wbMapTidyPositions(index, layout) {
  if (!index.roots.length) return new Map();
  const tops = index.nodes.filter((o) => o.data?.branch_layout && !o.data?.collapsed && index.childrenOf.get(o.id)?.length);
  if (tops.length) return wbMapStructuredPositions(index, layout, tops);
  return layout === "free" ? new Map() : wbMapLayoutPositions(index, layout);
}

//: **A branch with its own structure is laid out first, then stands in the
//: map as one box** (XMind's per-branch structure). Innermost first: each
//: such branch is laid out alone as its own layout, its box measured, and in
//: the layout round it the topic is a folded stand-in that big
//: (`_block`, read by `wbMapNodeSize`), so nothing outside can overlap it.
//: Then every stand-in is opened back out at the place it was given. On a
//: Free map only the structured branches move, round their own topic.
function wbMapStructuredPositions(index, layout, tops) {
  const depth = (o) => {
    let d = 0;
    for (let at = o; at?.parent_id != null && d < 500; at = index.byId.get(at.parent_id)) d += 1;
    return d;
  };
  const order = tops.map((o) => [o, depth(o)]).sort((a, b) => b[1] - a[1]).map(([o]) => o);
  const proxies = new Map();
  const blocks = new Map();
  const swap = (o) => proxies.get(o.id) || o;
  const expand = (positions) => {
    for (const [id, block] of blocks) {
      const at = positions.get(id);
      if (!at || !proxies.has(id)) continue;
      //: A fishbone's head is on its right; one whose parent is to its left
      //: is turned round, so the line in meets the head, not the tail.
      const pid = proxies.get(id).parent_id;
      const parent = positions.get(pid) || index.byId.get(pid);
      const turn = block.fish && parent && parent.x < at.x;
      for (const [inner, r] of block.rel) {
        const x = turn ? block.w - r.x - wbMapNodeSize(index.byId.get(inner)).w : r.x;
        positions.set(inner, { x: at.x + x, y: at.y + r.y });
      }
    }
    return positions;
  };
  for (const top of order) {
    //: The top without its own mark, or the layouts that call back into
    //: `wbMapTidyPositions` (both sides, the logic chart) would find it again.
    const root = { ...top, data: { ...top.data, branch_layout: null } };
    const members = wbMapSubtree(index, top.id).map((o) => (o.id === top.id ? root : swap(o)));
    const sub = {
      nodes: members,
      byId: new Map(members.map((o) => [o.id, o])),
      childrenOf: new Map(members.map((o) => [o.id, (index.childrenOf.get(o.id) || []).map(swap)])),
      roots: [root],
    };
    const positions = expand(wbMapLayoutPositions(sub, top.data.branch_layout));
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const [id, pos] of positions) {
      const s = wbMapNodeSize(index.byId.get(id));
      minX = Math.min(minX, pos.x);
      minY = Math.min(minY, pos.y);
      maxX = Math.max(maxX, pos.x + s.w);
      maxY = Math.max(maxY, pos.y + s.h);
    }
    const rel = new Map([...positions].map(([id, pos]) => [id, { x: pos.x - minX, y: pos.y - minY }]));
    blocks.set(top.id, { rel, w: maxX - minX, fish: top.data.branch_layout === "fishbone" });
    proxies.set(top.id, { ...top, data: { ...top.data, collapsed: true }, _block: { w: maxX - minX, h: maxY - minY } });
  }
  if (layout === "free") {
    //: Each outermost structured branch round its own topic, where it is.
    const out = new Map();
    for (const top of order) {
      if (top._bl) continue;
      const own = blocks.get(top.id).rel.get(top.id);
      out.set(top.id, { x: top.x - own.x, y: top.y - own.y });
    }
    return expand(out);
  }
  const outer = {
    nodes: index.nodes.map(swap),
    childrenOf: new Map([...index.childrenOf].map(([id, list]) => [id, list.map(swap)])),
    roots: index.roots.map(swap),
  };
  outer.byId = new Map(outer.nodes.map((o) => [o.id, o]));
  return expand(wbMapLayoutPositions(outer, layout));
}

function wbMapLayoutPositions(index, layout) {
  //: XMind's logic chart is the sideways tree with right-angled lines
  //: (`WB_MAP_LAYOUT_EDGE`); the places are the same.
  if (layout === "logic-right") return wbMapTidyPositions(index, "tree-right");
  if (WB_MAP_COLUMN_LAYOUTS.has(layout)) return wbMapColumnPositions(index, layout);
  //: **Both sides, Coggle's signature** (MINDMAP_PLAN §12.0's own list of
  //: eight layouts, §13.4: "tree-left and both-sides are missing, and
  //: both-sides is Coggle's signature"). It is not a third algorithm: it is
  //: this one twice, with the trunk's children split between the two runs and
  //: the left run mirrored, which is exactly what a both-sides map *is*. Both
  //: runs anchor on the same trunk (the shift at the bottom of this function
  //: keeps `roots[0]` where it already was), so the two halves meet on it
  //: without any arithmetic here.
  //:
  //: **By weight, in order, greedily**: each branch goes to whichever side is
  //: currently lighter, counting the whole subtree rather than the branch
  //: itself. Alternating was the first version and it is wrong on any map
  //: that is not already balanced: measured on a 40-topic map whose four
  //: branches held 1, 1, 1 and 36 topics, alternating put 37 on one side and
  //: 2 on the other, because it counts branches and a person sees topics.
  //: Greedy by weight gives the best split that keeps the branches in the
  //: order they were written, which is the property a person notices second.
  if (layout === "tree-both") {
    const trunk = index.roots[0];
    const kids = index.childrenOf.get(trunk.id) || [];
    if (kids.length < 2) return wbMapTidyPositions(index, "tree-right");
    const rightKids = [];
    const leftKids = [];
    let rightWeight = 0;
    let leftWeight = 0;
    //: **A branch stays on its side** (the owner, 2026-10-10: "New mind map
    //: nodes don't take into account direction of flow for that branch").
    //: Measured: one topic added under a left branch re-ran the greedy split
    //: and sent two other branches across the trunk (A R, B L, C L, D R to
    //: A R, B L, C R, D L). Once the map is already split, each branch that
    //: has a place keeps the side it is drawn on; only a new one (`_fresh`,
    //: or not yet given an id) is dealt to the lighter side. A map not yet
    //: split (just switched to this layout) is dealt from scratch.
    const trunkMid = trunk.x + wbMapNodeSize(trunk).w / 2;
    const placed = (kid) => !kid._fresh && kid.id > 0 && Number.isFinite(kid.x);
    const sideOf = (kid) => (kid.x + wbMapNodeSize(kid).w / 2 < trunkMid ? "left" : "right");
    const drawn = kids.filter(placed).map(sideOf);
    const split = drawn.includes("left") && drawn.includes("right");
    //: The placed branches are weighed before a new one is dealt (bug sweep
    //: 2026-10-12: a new topic sorts first among its siblings, so it was
    //: dealt against empty sides and went right every time, 7 of 8).
    if (split) {
      for (const kid of kids) {
        if (!placed(kid)) continue;
        const weight = wbMapSubtree(index, kid.id).length;
        if (sideOf(kid) === "left") leftWeight += weight;
        else rightWeight += weight;
      }
    }
    for (const kid of kids) {
      const weight = wbMapSubtree(index, kid.id).length;
      if (split && placed(kid)) {
        (sideOf(kid) === "left" ? leftKids : rightKids).push(kid);
        continue;
      }
      if (rightWeight <= leftWeight) {
        rightKids.push(kid);
        rightWeight += weight;
      } else {
        leftKids.push(kid);
        leftWeight += weight;
      }
    }
    //: One side taking everything is not a both-sides map: with a single
    //: branch, or with one branch heavier than every other put together, the
    //: honest answer is the sideways tree it would have been anyway.
    if (!rightKids.length || !leftKids.length) return wbMapTidyPositions(index, "tree-right");
    const side = (keep, onlyTrunk) => ({
      ...index,
      roots: onlyTrunk ? [trunk] : index.roots,
      childrenOf: new Map([...index.childrenOf, [trunk.id, keep]]),
    });
    //: The right run keeps every other root as well, so a map with a second
    //: trunk lays that one out once; the left run is the first trunk's own
    //: branches and nothing else.
    const right = wbMapTidyPositions(side(rightKids, false), "tree-right");
    const left = wbMapTidyPositions(side(leftKids, true), "tree-left");
    const both = new Map(right);
    for (const [id, pos] of left) if (id !== trunk.id) both.set(id, pos);
    return both;
  }
  const vertical = layout === "tree-down" || layout === "radial";
  //: A map that grows to the left is the sideways tree with the depth axis
  //: negated, and the node's own width taken off it because `x` is a left
  //: edge: without that, each level would start where the last one ended and
  //: the boxes would overlap by their own widths.
  const leftward = layout === "tree-left";
  // Breadth is the axis siblings spread along: heights for a map that grows
  // sideways, widths for one that grows downward. Radial spreads siblings
  // around a ring, so its breadth is a width too, arc length, before it is
  // turned into an angle.
  wbMapNodeSize.fill?.(index.nodes);
  const sizes = new Map(index.nodes.map((o) => [o.id, wbMapNodeSize(o)]));
  //: **Radial measures breadth in angle, not in pixels**, and that is not a
  //: refinement: it is what makes the layout correct near the middle. The
  //: breadth axis becomes the angle, so a fixed pixel gap buys a *wide* angle
  //: at the first ring and a narrow one at the fifth: laid out in pixels, the
  //: nodes closest to the root overlap each other while the outer rings sit in
  //: empty space. Measured before this existed: two overlapping boxes out of
  //: five on the first radial layout. Dividing each node's width by its own
  //: ring number asks for the angle that width actually needs at that radius,
  //: which is d3's own `separation(a, b) / a.depth` in another form. The gap
  //: is folded in here for the same reason, so the distance function keeps
  //: working in one unit.
  const radial = layout === "radial";
  //: How much of a ring a topic takes: its width, or for a structured branch standing in as one
  //: box (`_block`) its longer side, because a tall block taken for its width overlapped its neighbour.
  const wbMapRadialSpan = (obj, size) => {
    const s = size || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H };
    return obj?._block ? Math.max(s.w, s.h) : s.w;
  };
  const breadthOf = (w) => {
    if (!w.obj) return 0; // the virtual root below has no size of its own
    const s = sizes.get(w.obj.id) || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H };
    if (radial) return (wbMapRadialSpan(w.obj, s) + wbMapGapBreadth()) / Math.max(1, w.depth);
    return vertical ? s.w : s.h;
  };
  const gap = radial ? () => 0 : wbMapSpacing.between();

  // One virtual root over the real ones, so a map with two top-level topics
  // is laid out as one tree rather than two overlapping ones. It is dropped
  // before any coordinate is written.
  const wrap = (obj, parent, number, depth) => {
    const node = {
      obj, parent, number, depth, children: [],
      prelim: 0, mod: 0, shift: 0, change: 0, thread: null, ancestor: null,
    };
    node.ancestor = node;
    const kids = obj ? index.childrenOf.get(obj.id) || [] : index.roots;
    // A collapsed branch is not laid out: its children are not on screen, and
    // reserving room for them would leave a hole where the fold is.
    if (!obj || !obj.data?.collapsed) {
      kids.forEach((child, i) => node.children.push(wrap(child, node, i, depth + 1)));
    }
    return node;
  };
  //: **Radial with several top-level topics puts them on the first ring**
  //: (boardfix-1108): they were all depth 0, so radius 0, and sat on one
  //: another (measured: four roots, 6 overlapping pairs of 10 boxes). The
  //: virtual root takes the centre instead; one root still stands on it.
  const virtual = wrap(null, null, 0, radial && index.roots.length > 1 ? 0 : -1);

  wbTidyFirstWalk(virtual, breadthOf, gap);

  // Depth offsets: one per level, from the widest (or tallest) node on it.
  const perDepth = [];
  const collect = (w) => {
    if (w.obj) {
      const s = sizes.get(w.obj.id) || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H };
      perDepth[w.depth] = Math.max(perDepth[w.depth] || 0, vertical ? s.h : s.w);
    }
    w.children.forEach(collect);
  };
  collect(virtual);
  const ring = Math.max(...perDepth.filter(Number.isFinite), WB_MAP_NODE_W) + wbMapGapDepth();
  const offsets = [0];
  for (let d = 1; d < perDepth.length; d += 1) {
    // Radial does not use these: its radius per ring is worked out below,
    // from the span the first walk actually produced.
    offsets[d] = offsets[d - 1] + (perDepth[d - 1] || 0) + wbMapGapDepth();
  }

  const flat = [];
  const second = (w, m) => {
    if (w.obj) flat.push({ obj: w.obj, breadth: w.prelim + m, depth: w.depth });
    for (const child of w.children) second(child, m + w.mod);
  };
  second(virtual, 0);
  if (!flat.length) return new Map();

  const positions = new Map();
  if (layout === "radial") {
    // x as angle, y as radius, the same call `d3.tree().size([2π, 1])` makes
    // and the same reading of it: the breadth axis, normalised, *is* the angle.
    // The span is padded so the first and last branch do not meet back at the
    // top: by the *smallest* node extent in the layout, which is one node's
    // worth of angle at the outermost ring. Padding by a raw pixel constant
    // was wrong for the same reason the breadths above are divided by depth:
    // it is not a quantity in this unit at all.
    const extentOf = (f) =>
      (wbMapRadialSpan(f.obj, sizes.get(f.obj.id)) + wbMapGapBreadth()) / Math.max(1, f.depth);
    const min = Math.min(...flat.map((f) => f.breadth));
    const max = Math.max(...flat.map((f) => f.breadth));
    const span = max - min + Math.min(...flat.map(extentOf)) || 1;
    //: **The rings grow when the circle runs out of room**, and without this
    //: a radial map overlaps itself as soon as it has more nodes than one
    //: turn can hold. The breadth axis is normalised onto 2π, so the factor
    //: from a breadth unit to an angle is `2π / span`, while the arc a node
    //: needs at depth `d` is its own breadth divided by the ring spacing (the
    //: breadths above are already divided by depth for exactly this reason).
    //: The two agree only while `span <= 2π * ring`; past that the normalise
    //: silently compresses every node into less arc than it occupies. So the
    //: spacing is whichever is larger, which spreads a big map over wider
    //: rings instead of stacking it on top of itself, and is a no-op on any
    //: map small enough that the base spacing was already sufficient.
    //: Measured (WHITEBOARD_PLAN Phase 4, `wbphase4.js`): 30 nodes in radial
    //: gave 6 overlapping pairs, the worst 38x28 board units, and 0 after.
    //: Arc length is the centres' distance, but boxes meet at their corners, so a
    //: wide block beside a narrow topic can still touch (a structured branch
    //: standing in as one box, measured 6 units). The rings widen by a tenth
    //: until no two boxes overlap, at most twelve times; a no-op on a clear map.
    let ringRadius = Math.max(ring, span / (2 * Math.PI));
    for (let tries = 0; tries < 12; tries += 1) {
      positions.clear();
      for (const f of flat) {
        const size = sizes.get(f.obj.id) || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H };
        const angle = ((f.breadth - min) / span) * 2 * Math.PI - Math.PI / 2;
        const radius = f.depth * ringRadius;
        // Centres, then back to the top-left corner an object's `x`/`y` mean.
        positions.set(f.obj.id, {
          x: radius * Math.cos(angle) - size.w / 2,
          y: radius * Math.sin(angle) - size.h / 2,
        });
      }
      const boxes = flat.map((f) => ({ ...positions.get(f.obj.id), ...(sizes.get(f.obj.id) || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H }) }));
      const touching = boxes.some((a, i) => boxes.slice(i + 1).some((c) =>
        Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x) > 1 && Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y) > 1));
      if (!touching) break;
      ringRadius *= 1.1;
    }
  } else {
    for (const f of flat) {
      const size = sizes.get(f.obj.id) || { w: WB_MAP_NODE_W, h: WB_MAP_NODE_H };
      const along = offsets[f.depth] || 0;
      positions.set(f.obj.id, vertical
        ? { x: f.breadth - size.w / 2, y: along }
        : { x: leftward ? -along - size.w : along, y: f.breadth - size.h / 2 });
    }
  }

  // Shift the whole layout so the first root keeps the position it already
  // had. "Tidy this map" means tidy it, not "recentre my board", the same
  // choice, for the same reason, `wbArrangeMindMap` makes further up.
  const anchor = positions.get(index.roots[0].id);
  if (anchor) {
    const dx = index.roots[0].x - anchor.x;
    const dy = index.roots[0].y - anchor.y;
    for (const pos of positions.values()) {
      pos.x += dx;
      pos.y += dy;
    }
  }
  return positions;
}

//: **A map that arrived from a file or a proposal is laid out once, as it
//: opens** (audit FEAT-05, 2026-10-05). The server places an import as a
//: ladder, one row per topic, which is readable but is not the layout the
//: map names; the first Tab then tidied one branch against a ladder and the
//: branches overlapped. One whole-map tidy at open, no undo entry (a tidy
//: never records one), then the view is framed again.
//: `onlyStacked` (a board opening, L-mindmap-45): a map built through the nodes route stacks a deep or wide map on
//: itself, so it is tidied only when two topics overlap; one the person laid out is left as it is.
//: A map the server built and nobody has opened is that ladder too: it names both sides and has nothing on the left
//: (`wbMapTidyFresh.unsided`), so it is laid out now, rightward when the first screen to show it is a phone's. Every topic still
//: stands on the ladder's own grid then: a map laid out, then emptied on its left, is somebody's and stays as it is.

//: **What a new map grows like** (L-mindmap-6654): both ways, or to the right on a phone, where 30 topics both ways
//: put 6 in view and rightward put 30.
wbMapTidyFresh.layout = function wbNewMapLayout() {
  return window.innerWidth <= WB_MAP_PHONE_MAX_WIDTH ? "tree-right" : "tree-both";
};

wbMapTidyFresh.unsided = function wbMapUnsided() {
  const topics = (wbState.objects || []).filter((o) => WB_MAP_KINDS.has(o.kind));
  const byId = new Map(topics.map((o) => [o.id, o]));
  const { col, row } = wbMapTidyFresh.ladder;
  const onLadder = (o) => {
    const parent = byId.get(o.parent_id);
    return !parent || (o.x - parent.x === col && (o.y - parent.y) % row === 0 && !o.data?.pinned);
  };
  return topics.every(onLadder) && topics.some((root) => !byId.has(root.parent_id) && topics.filter((o) => o.parent_id === root.id).length > 1);
};
//: `MAP_COL` and `MAP_ROW` of entry/board_tree.py, held to them by test_map_new_layout_6654.py.
wbMapTidyFresh.ladder = { col: 320, row: 170 };

async function wbMapTidyFresh({ onlyStacked = false } = {}) {
  if (!wbIsMap() || wbMapLayout() === "free") return;
  const unsided = onlyStacked && wbMapLayout() === "tree-both" && wbMapTidyFresh.unsided();
  if (onlyStacked && !unsided) {
    const boxes = (wbState.objects || []).filter((o) => WB_MAP_KINDS.has(o.kind)).map((o) => wbItemBBox("object", o)).filter(Boolean).sort((p, q) => p.minX - q.minX);
    const stacked = boxes.some((p, i) => boxes.slice(i + 1).some((q) => q.minX < p.maxX - 2 && q.minY < p.maxY - 2 && q.maxY > p.minY + 2));
    if (!stacked) return;
  }
  //: Run as plain rather than as a recorded gesture (`wbRecordGesture`): the
  //: map arrived this way, and an Undo that un-tidied it would be a step
  //: nobody took.
  wbStacks.depth += 1;
  try {
    if (unsided && wbMapTidyFresh.layout() === "tree-right") await wbMapSetLayout("tree-right", { quiet: true });
    else await wbMapTidy({ quiet: true });
  } finally {
    wbStacks.depth -= 1;
  }
  wbFrameMapOnOpen();
}

//: Re-tidy one branch after a node was added to it, when the layout asks for
//: it. Silent by design: this runs as part of Tab, and a toast per keystroke
//: while building a map out is noise, not feedback.
async function wbMapTidyBranch(parentId) {
  if (!wbIsMap() || !wbMapLaysOut()) return;
  await wbMapTidy({ onlyBranch: wbMapTidyBranchScope(parentId), quiet: true });
}
