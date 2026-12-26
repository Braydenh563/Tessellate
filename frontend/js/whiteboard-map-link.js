// whiteboard-map-link.js: topic transplant and link joins, node sizes, edge plus buttons, new topics and typeahead.
// Split out of whiteboard-map.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: The drop. `alone` is Ctrl held: the topic moves by itself and its children
//: go up to its old parent first, so nothing is orphaned and nothing travels
//: that was not asked for.
//:
//: The node is unpinned on the way: it was dragged, so `wbMapPinOnDrag` would
//: otherwise fix it exactly where the pointer let go, which is the one place
//: it should not stay now that it belongs to a different parent.
//:
//: **Laid out as the new parent's child, branch and all, and one Undo**
//: (INBOX 410: "when I relink or newly link two mindmap nodes, they clump
//: together??"). Measured with `scratchpad/ui-sweeps/maprelink.js`: on a map
//: whose layout is Free the tidy below does nothing, so a dropped branch
//: stayed exactly where the pointer let go of it, on top of the topic it was
//: dropped on, and a joined one stayed wherever it had been; a descendant
//: pinned by an earlier drag kept its old place on every layout, so the branch
//: arrived without it; and none of it could be undone, because `/move` is the
//: only write of `parent_id` and the history had no entry that makes one.
//: `before` is the positions the gesture started from (a drag's own origin),
//: so Undo puts a dragged branch back where it was picked up rather than
//: where it was dropped.
async function wbMapTransplant(d, targetId, alone, { via = "drag", before = null } = {}) {
  const boardId = window.currentBoardId;
  const index = wbMapIndex();
  const target = index.byId.get(targetId);
  if (!boardId || !target) return false;
  if (d.parent_id === targetId && !alone) return false;
  const oldParent = index.byId.has(d.parent_id) ? d.parent_id : null;
  const movedChildren = alone ? [...(index.childrenOf.get(d.id) || [])] : [];
  //: Every topic's row as it stands, for the one history entry at the end:
  //: whatever the layout moves, the undo restores, and nothing else.
  const payload = WB_KIND_INFO.object.payload;
  const rows = new Map(index.nodes.map((node) => {
    const row = payload(node);
    const from = before?.get(node.id);
    return [node.id, from ? { ...row, x: from.x, y: from.y } : row];
  }));
  const move = (id, parentId) => apiJson(
    `/whiteboard/boards/${boardId}/nodes/${id}/move`,
    { method: "PUT", body: JSON.stringify({ parent_id: parentId }) }
  );
  try {
    for (const child of movedChildren) {
      Object.assign(child, await move(child.id, oldParent));
    }
    Object.assign(d, await move(d.id, targetId));
  } catch (err) {
    toast(err.message || voiceLine("failed", "move that branch"), true);
    return false;
  }
  if (d.data?.pinned) {
    d.data = { ...d.data, pinned: false };
    await wbSaveObject(d);
  }
  //: **A branch dropped on a folded topic opens it** (INBOX 537, the owner: "I
  //: moved the separated branch and it straight up disappeared"). Measured
  //: (`boardundo.js`): a loose branch dropped on a folded topic went under it
  //: and was hidden by the fold, which reads as the branch being lost.
  if (target.data?.collapsed) {
    target.data = { ...target.data, collapsed: false };
    await wbSaveObject(target);
  }
  const branch = wbMapSubtree(wbMapIndex(), d.id);
  const landed = new Map(branch.map((node) => [node.id, { x: node.x, y: node.y }]));
  if (wbMapLayout() === "free") {
    await wbMapPlaceAsChild(d, target, branch);
  } else {
    await wbMapTidyBranch(targetId);
    if (oldParent != null) await wbMapTidyBranch(oldParent);
    //: A tidy leaves a pinned topic where it is, which is right for a topic
    //: someone placed inside its own branch and wrong for one whose whole
    //: branch has just moved: it would stay behind. So a pinned descendant
    //: travels by exactly what its moved topic travelled, which keeps the
    //: place it was given relative to it.
    const start = landed.get(d.id);
    const dx = d.x - start.x, dy = d.y - start.y;
    const carry = new Map();
    for (const node of branch) {
      if (node === d || !node.data?.pinned) continue;
      const was = landed.get(node.id);
      if (node.x !== was.x || node.y !== was.y || (!dx && !dy)) continue;
      carry.set(wbMultiKey("object", node.id), { kind: "object", id: node.id, item: node, x: was.x + dx, y: was.y + dy });
    }
    if (carry.size) {
      wbApplyBulkMove(carry, 0, 0);
      await wbSaveBulkMove(carry);
    }
  }
  const history = [{ action: "reparent", kind: "object", id: d.id, parentId: oldParent }];
  for (const child of movedChildren) {
    history.push({ action: "reparent", kind: "object", id: child.id, parentId: d.id });
  }
  for (const node of wbMapIndex().nodes) {
    const row = rows.get(node.id);
    if (!row) continue;
    const pinChanged = (node === d || node === target) && row.data !== node.data;
    if (row.x !== node.x || row.y !== node.y || pinChanged) {
      history.push({ action: "move", kind: "object", id: node.id, before: row });
    }
  }
  wbPushUndo({ action: "batch", entries: history });
  renderWhiteboardNow();
  //: A line drawn between two topics and a branch dragged onto one are the
  //: same move and want different words: the first connected something, the
  //: second moved it.
  //: The outline's Tab says nothing: the row moving in is the answer.
  if (via !== "outline") toast(via === "link"
    ? `Connected to “${wbMapLabel(target)}” as a branch.`
    : alone
      ? `Moved this topic under “${wbMapLabel(target)}”. Its branches stayed.`
      : `Moved this branch under “${wbMapLabel(target)}”.`);
  return true;
}

//: **Where a re-parented branch goes on a Free map** (INBOX 410). Free means
//: the tidy never runs, so this is the one placement a free map gets: the
//: branch is moved as a whole so its topic sits where a topic added under the
//: same parent would, beside the parent and under its last child, or level
//: with the parent when it is the first. The gaps are
//: the tidy's own (`wbMapGapDepth()`, `wbMapGapBreadth()`), so a free map
//: and a tidied one space a branch alike. A free map has no growing side, so
//: "beside" is the right, where the server puts a new child of a topic on a
//: free map too (`_next_position`). "Under its last child" is under that
//: child's whole branch, so the new arrival never lands on a grandchild.
async function wbMapPlaceAsChild(d, target, branch) {
  const index = wbMapIndex();
  const moving = new Set(branch.map((node) => node.id));
  const size = (node) => wbMapNodeSize(node);
  const targetSize = size(target);
  const siblings = (index.childrenOf.get(target.id) || []).filter((node) => !moving.has(node.id));
  let x = target.x + targetSize.w + wbMapGapDepth();
  let y = target.y + (targetSize.h - size(d).h) / 2;
  if (siblings.length) {
    x = Math.min(...siblings.map((node) => node.x));
    let bottom = -Infinity;
    for (const sibling of siblings) {
      for (const node of wbMapSubtree(index, sibling.id)) bottom = Math.max(bottom, node.y + size(node).h);
    }
    y = bottom + wbMapGapBreadth();
  }
  const dx = x - d.x, dy = y - d.y;
  if (!dx && !dy) return;
  const origin = new Map();
  for (const node of branch) {
    origin.set(wbMultiKey("object", node.id), { kind: "object", id: node.id, item: node, x: node.x + dx, y: node.y + dy });
  }
  wbApplyBulkMove(origin, 0, 0);
  await wbSaveBulkMove(origin);
}

//: **A link tool, on a map, joins the tree** (INBOX 180: "I cant properly
//: reconnect things that are disconnected" and "the connections between stuff
//: in the mindmap should be different from the ones in the whiteboard").
//:
//: On a board a link is a drawn connector, and that is the whole of what it
//: is. On a map the connections *are* the structure: a node hanging off
//: nothing is a loose root, the tidy skips it, the outline does not contain
//: it, and collapsing its would-be parent leaves it on screen. Drawing a
//: curve from one topic to it looked like a repair and was not one: it made a
//: cross-link, a decoration over a tree the node still was not part of, which
//: is exactly the "I tried the link tools and they didn't work" report.
//:
//: So a link drawn between two topics, where one of them has no parent, is
//: read as the obvious thing: attach the loose one to the other. Both ends
//: are tried, because a person draws the line in whichever direction they are
//: thinking in. Two nodes that are both already in the tree keep the old
//: behaviour, a cross-link, which is a real thing to want and is already
//: drawn dashed to say it is not the tree.
//:
//: Returns true when it took the gesture, false to let the cross-link happen.
async function wbMapJoinByLink(source, target) {
  const plan = wbMapJoinPlan(source, target);
  if (!plan) return false;
  //: `wbMapTransplant` is the one mover: it moves the branch, unpins the
  //: node, tidies both ends and says what it did. A second copy of that here
  //: is how the two would drift apart.
  return wbMapTransplant(plan.child, plan.parent.id, false, { via: "link" });
}

//: **What a connect drag between two topics will make**, decided without
//: making it: `{parent, child}` when the release joins one to the tree under
//: the other, `null` when it will be a cross-link (or nothing on a map). One
//: function for the drop and for the cue in flight (`wbMapLinkCue`), so the
//: cue cannot promise one kind and the release make the other.
function wbMapJoinPlan(source, target) {
  if (!wbIsMap() || !source || !target) return null;
  if (!WB_MAP_KINDS.has(source.kind) || !WB_MAP_KINDS.has(target.kind)) return null;
  const index = wbMapIndex();
  //: **The map's own first root is in the tree, not loose.** It is the one
  //: node that legitimately has no parent (`wbMapStats` counts every *other*
  //: parentless node as a loose root), so reading "no parent" as "loose"
  //: would have let a line drawn from the root to a branch hang the whole map
  //: under one of its own children.
  const mainRoot = index.roots[0] || null;
  const inTree = (node) => index.byId.has(node.parent_id) || node.id === mainRoot?.id;
  //: A node cannot be adopted by its own descendant: the server's `/move`
  //: refuses the ring, and an offer it will reject is worse than no offer.
  const subtreeOf = (node) => new Set(wbMapSubtree(index, node.id).map((o) => o.id));
  let parent = null;
  let child = null;
  if (!inTree(target) && !subtreeOf(target).has(source.id)) {
    parent = source;
    child = target;
  } else if (!inTree(source) && !subtreeOf(source).has(target.id)) {
    parent = target;
    child = source;
  }
  if (!parent || !child) return null;
  return { parent, child };
}

function wbMapLinkCue(source, target) {
  const onTopics = wbIsMap() && source && target
    && WB_MAP_KINDS.has(source.kind) && WB_MAP_KINDS.has(target.kind);
  if (!onTopics) {
    wbMapClearLinkCue();
    return null;
  }
  const plan = wbMapJoinPlan(source, target);
  const kind = plan ? "branch" : "cross-link";
  if (wbMapLinkCueState?.id === target.id && wbMapLinkCueState.kind === kind) return kind;
  wbMapClearLinkCue();
  const el = wbInstances.query(`.wb-object[data-id="${target.id}"]`);
  el?.classList.add(plan ? "wb-map-link-cue-branch" : "wb-map-link-cue-cross");
  wbMapLinkCueState = { id: target.id, kind };
  const name = (node) => `“${(wbMapLabel(node) || "Untitled").slice(0, 40)}”`;
  wbAnnounce(plan
    ? `Release to put ${name(plan.child)} under ${name(plan.parent)}.`
    : `Release to cross-link ${name(source)} and ${name(target)}.`);
  return kind;
}

function wbMapClearLinkCue() {
  if (!wbMapLinkCueState) return;
  wbInstances.query(`.wb-object[data-id="${wbMapLinkCueState.id}"]`)
    ?.classList.remove("wb-map-link-cue-branch", "wb-map-link-cue-cross");
  wbMapLinkCueState = null;
}

//: Open the library item a reference node stands for. One place, because
//: "double-click opens it" is the whole reason a reference node is different
//: from a topic with the same words in it.
//: **A note on a board opens its note, and the board is one tap back** (L-whiteboard-127).
//: The card's own button, the command and the menu come here. The toast's
//: "Show on board" returns to this board and selects the card, so the trip out
//: is not a one-way door. `flashEntry` is the app's one door to a note.
wbMapOpenReference.card = function card(nodeId) {
  const card = (wbState.nodes || []).find((n) => n.id === nodeId);
  if (!card?.entry_id || typeof flashEntry !== "function") return;
  const boardId = window.currentBoardId ?? null;
  flashEntry(card.entry_id);
  toastAction("Opened the note.", "Show on board", async () => {
    await openWhiteboardBoard(boardId);
    selectWbItem("node", nodeId);
  }, { go: { open: "board", id: boardId } });
}

function wbMapOpenReference(d) {
  const refId = d.data?.ref_id;
  if (!refId) return;
  //: `flashEntry` is the app's one door to a note: it switches to Notes,
  //: puts the "browse" sub-tab up, clears the filters that would hide the
  //: target, and scrolls to the card. This named `openEntryEditor`, which no
  //: file defines, and the `typeof` guard meant the failure was silent: a
  //: double-click on a note node fell through to the "open it from the
  //: Library" toast, which is the message for the kinds that have no door.
  if (d.kind === "note" && typeof flashEntry === "function") {
    flashEntry(refId);
    return;
  }
  if (d.kind === "document" && typeof openDocument === "function") {
    openDocument(refId);
    return;
  }
  //: A file opens in the viewer every attachment opens in (an image zoomable,
  //: a document readable); a bookmark opens its address in a new tab, held to
  //: the schemes a link on a page may have (B38: "I cant ... even go to the
  //: thing attached"; both used to send the person away to the Library).
  if (d.kind === "file") {
    openLightbox([{ filename: wbMapLabel(d), getUrl: () => mediaSrc(`/files/${refId}`) }], 0);
    return;
  }
  if (d.kind === "link") {
    apiJson("/bookmarks?limit=1000", { silent: true })
      .then((rows) => {
        const href = String((rows || []).find((row) => row.id === refId)?.url || "").trim();
        if (!WB_MAP_LINK_SCHEMES.test(href)) {
          toast("That bookmark is not a web address.", "info");
          return;
        }
        window.open(href, "_blank", "noopener,noreferrer");
      })
      .catch(() => toast("That bookmark could not be opened.", "info"));
    return;
  }
  toast(`This topic points at a ${d.kind}, which has nothing to open here.`, "info");
}

function wbMapNodeSize(d) {
  //: A structured branch's whole block stands in for its root while the map
  //: around it is laid out (`wbMapStructuredPositions`).
  if (d._block) return d._block;
  const size = wbMapNodeSize.measured(d);
  const narrow = wbMapNodeSize.narrow(d);
  return narrow && size.w > narrow ? { w: narrow, h: size.h } : size;
}

//: **A radial map's leaves are drawn narrower** (L373): a leaf is the widest
//: thing on the outer ring, and the ring's arc is spent on box widths, so a
//: 31-topic map of 6 branches of 4 laid out 1927 x 1791 and fitted at 31%.
//: Only an unsized leaf below the centre (`_leaf` is set by `wbMapIndex`);
//: the render writes the same width (`renderWbObjects`), so the layout and the
//: drawn box agree. 0 means the topic keeps its own width, as one that hugs its
//: words does: 120 less its padding broke a short name over three lines.
wbMapNodeSize.narrow = (d) =>
  !wbMapNodeSize.hugs(d) && d._leaf && d.parent_id != null && !d.data?.sized && !d.data?.collapsed && wbMapLayout() === "radial" ? 120 : 0;

//: The width the render writes on an object: a topic on a calm map is as wide
//: as its words, up to the sheet's own limit (`[data-look="calm"]`), unless
//: somebody sized it; every other object is its stored width.
wbMapNodeSize.css = (d) => {
  if (!WB_MAP_KINDS.has(d.kind)) return `${d.width}px`;
  const narrow = wbMapNodeSize.narrow(d);
  if (narrow) return `${narrow}px`;
  //: A picture nobody sized stands 160 wide (16:9, its title under it): 220 square towered over its 44px siblings.
  if (d.data?.image && !d.data.sized && wbMapLevelLooks.calm()) return "calc(162px + var(--space-2) * 2)";
  return wbMapNodeSize.hugs(d) ? "max-content" : `${d.width}px`;
};

wbMapNodeSize.hugs = (d) => WB_MAP_KINDS.has(d.kind) && !d.data?.sized && !d.data?.image && wbMapLevelLooks.calm();

wbMapNodeSize.measured = (d) => {
  //: A branch with its own structure, standing in for its whole box while
  //: the map around it is laid out (`wbMapStructuredPositions`).
  if (d._block) return d._block;
  const cached = wbMapNodeSizeCache?.get(d.id);
  if (cached) return cached;
  const el = wbInstances.query(`.wb-object[data-id="${d.id}"]`);
  if (el && el.offsetHeight && !el.classList.contains("wb-culled")) { // a culled placeholder reads 62 for a 44 topic (L-mindmap-28)
    const size = { w: el.offsetWidth, h: el.offsetHeight };
    if (!wbMapNodeSizeCache) wbMapNodeSizeCache = new Map();
    wbMapNodeSizeCache.set(d.id, size);
    return size;
  }
  return { w: d.width || WB_MAP_NODE_W, h: d.height || WB_MAP_NODE_H };
};

//: A cache missing topics (a pointerup empties it) filled in one walk before
//: a layout reads every topic, not one lookup and one layout read each
//: (L-mindmap-13: 3 to 6 ms of a 41-topic Tab at 6x).
wbMapNodeSize.fill = (nodes) => {
  if (nodes.some((o) => !o._block && !wbMapNodeSizeCache?.has(o.id))) wbIndexMapNodeElements();
};

function wbClearMapNodeSizeCache() {
  wbMapNodeSizeCache = null;
}

//: **Every topic's element and box in one pass, for the gesture that is about
//: to want all of them** (MINDMAP_PLAN.md §13a). Picking up a topic with a
//: branch under it needs, on its first frame, the element of every topic it
//: is carrying and the box of both ends of every edge between them: one
//: `querySelector` each is five hundred separate walks of the document, and
//: the first layout read after each of them is a fresh flush. One
//: `querySelectorAll` and one batch of reads is the same information for one
//: walk and one flush, which is what turns the pick-up from a stall into a
//: frame.
//:
//: First element wins, matching what `wbMapNodeSize`'s own `querySelector`
//: would have returned had two layers ever carried the same id. Only real
//: measurements are kept, for the reason `wbMapNodeSize` gives.
//:
//: `linkEndsOnly` measures just the objects a connector ends on, through the item index with no walk
//: of the page: a board's connectors need their ends' boxes and nothing else (W30).
function wbIndexMapNodeElements(linkEndsOnly = false) {
  const byId = new Map();
  if (!wbMapNodeSizeCache) wbMapNodeSizeCache = new Map();
  if (linkEndsOnly) {
    const ends = new Set();
    for (const sketch of wbState.sketches || []) {
      if (typeof sketch.data !== "string" || !sketch.data.includes("link-")) continue;
      try {
        const parsed = JSON.parse(sketch.data);
        if (parsed.sourceKind === "object") ends.add(Number(parsed.sourceId));
        if (parsed.targetKind === "object") ends.add(Number(parsed.targetId));
      } catch { /* not a link */ }
    }
    for (const id of ends) {
      const el = wbItemElement("object", id);
      if (!el || wbMapNodeSizeCache.has(id) || !el.offsetHeight || el.classList.contains("wb-culled")) continue;
      wbMapNodeSizeCache.set(id, { w: el.offsetWidth, h: el.offsetHeight });
    }
    return byId;
  }
  for (const el of wbInstances.queryAll(".wb-object[data-id]")) {
    const id = Number(el.dataset.id);
    if (byId.has(id)) continue;
    byId.set(id, el);
    if (!wbMapNodeSizeCache.has(id) && el.offsetHeight && !el.classList.contains("wb-culled")) {
      wbMapNodeSizeCache.set(id, { w: el.offsetWidth, h: el.offsetHeight });
    }
  }
  return byId;
}

//: One node's measurement dropped, for the gesture that is changing that one
//: node's box while it runs (the size grip). Clearing the whole cache there
//: would put the board-wide re-measure back into every frame of a resize.
function wbForgetMapNodeSize(id) {
  wbMapNodeSizeCache?.delete(id);
}

// Every drag ends in one of these, whichever element it started on, and the
// same two events already clear the alignment guides' own box cache.
window.addEventListener("pointerup", wbClearMapNodeSizeCache, true);

window.addEventListener("pointercancel", wbClearMapNodeSizeCache, true);

//: Where an edge leaves its parent and where it meets its child, by layout, 
//: right/left for a map that grows sideways, bottom/top for one that grows
//: down. `radial` and `free` have no fixed direction, so the axis is chosen
//: per edge from whichever delta is larger, which is what makes a radial map's
//: edges leave a node on the side the child is actually on.
//: A topic dragged beside its parent in a map that grows down: a line out of
//: the parent's bottom into the child's top would double back (the owner,
//: 2026-10-26: "refuses to connect to the side"), so it joins side to side.
//: Only when the two are about level; a level of a tree is always further apart.
function wbMapBesideParent(parent, p, child, c) {
  const gapX = Math.max(child.x - (parent.x + p.w), parent.x - (child.x + c.w));
  const gapY = Math.max(child.y - (parent.y + p.h), parent.y - (child.y + c.h));
  return gapX > 0 && gapY < Math.min(p.h, c.h) / 2;
}

// whiteboard-map-edges.js: whiteboard-map-edges.js: map line geometry, ribbons, edge paths and their paint. (moved out, L286).
//: One edge's geometry written onto the elements it already has.
//:
//: **A custom property, not a `stroke` attribute**, and the difference is the
//: whole branch-colour feature. `.wb-map-edge` declares `stroke` in
//: 07-whiteboard-misc.css, and a presentation attribute is a declaration at
//: the bottom of the cascade, below every author rule however unspecific: so
//: the attribute was dead markup and every edge on every map drew in the
//: accent. Measured on a five-edge map: three distinct `stroke` attributes
//: from the branch palette, one computed colour, `rgb(70, 100, 240)`, which
//: is `--accent`. `tests/test_svg_paint_attributes.py` is the lint that found
//: it, and `el.style` sits above the stylesheet where the attribute sat
//: below. Removed as well as set, which a rebuilt element never had to do:
//: a branch that loses its colour has to lose it on the line too.
//: **A line's label follows the pointer, in board units.** The first
//: version rode d3-drag's `dx`, which is measured in the edge layer's SVG
//: space; that layer is scaled by the board's CSS zoom, which Chromium's
//: `getScreenCTM` does not see, so at any zoom but 1x the label ran ahead of
//: or behind the hand (owner: "it goes a bit off my mouse"). It also stopped
//: only the mouse event, after the canvas had already taken the pointerdown
//: and started a selection box. This takes the pointer itself: the screen
//: delta divided by the zoom, captured so a fast drag cannot lose it, and a
//: stopped pointerdown so nothing behind the label reacts. One undo step,
//: through `wbMapSetNodeStyle`, on release.
function wbWireEdgeLabelDrag(text, wrap) {
  text.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    const childId = Number(wrap.querySelector(".wb-map-edge")?.dataset.child);
    const node = wbMapIndex().byId.get(childId);
    if (!node) return;
    event.stopPropagation();
    event.preventDefault();
    const container = wbInstances.container();
    const k = d3.zoomTransform(container).k || 1;
    const startX = event.clientX;
    const startY = event.clientY;
    const fromDx = Number(node.data?.edge_label_dx) || 0;
    const fromDy = Number(node.data?.edge_label_dy) || 0;
    const baseX = Number(text.getAttribute("x")) - fromDx;
    const baseY = Number(text.getAttribute("y")) - fromDy;
    let dx = fromDx;
    let dy = fromDy;
    text.setPointerCapture(event.pointerId);
    text.classList.add("is-dragging");
    const move = (e) => {
      dx = fromDx + (e.clientX - startX) / k;
      dy = fromDy + (e.clientY - startY) / k;
      text.setAttribute("x", String(baseX + dx));
      text.setAttribute("y", String(baseY + dy));
    };
    const done = async () => {
      text.removeEventListener("pointermove", move);
      text.removeEventListener("pointerup", done);
      text.removeEventListener("pointercancel", done);
      text.classList.remove("is-dragging");
      if (Math.round(dx) === fromDx && Math.round(dy) === fromDy) return;
      await wbMapSetNodeStyle(node, { edge_label_dx: Math.round(dx), edge_label_dy: Math.round(dy) });
      wbScheduleRender();
    };
    text.addEventListener("pointermove", move);
    text.addEventListener("pointerup", done);
    text.addEventListener("pointercancel", done);
  });
}

function wbMapEdgeApply(wrap, geom) {
  //: By class, not by position: the group's order is the hit test's (the
  //: invisible twin has to sit above the visible line), so reaching for a
  //: child by index here would tie this to that order for no reason.
  const path = wrap.querySelector("path.wb-map-edge");
  path.setAttribute("class", geom.className);
  path.setAttribute("d", geom.d);
  if (geom.colour) path.style.setProperty("--wb-map-edge-colour", geom.colour);
  else path.style.removeProperty("--wb-map-edge-colour");
  const hit = wrap.querySelector(".wb-map-edge-hit");
  hit.setAttribute("d", geom.line);
  //: The grips only once built (`wbRenderMapEdges.grips`), which places them
  //: itself from the topics as they are then.
  const handle = wrap.querySelector(".wb-map-edge-handle");
  if (handle) {
    handle.setAttribute("cx", String(geom.grip.x));
    handle.setAttribute("cy", String(geom.grip.y));
    wbMapPlaceEdgeEnds(path, geom.ends);
    for (const grip of [handle, ...(path._wbEnds || [])]) {
      if (geom.colour) grip.style.setProperty("--wb-map-edge-colour", geom.colour);
      else grip.style.removeProperty("--wb-map-edge-colour");
    }
  }
  let text = wrap.querySelector(".wb-map-edge-label");
  if (!geom.label) {
    text?.remove();
    return;
  }
  if (!text) {
    text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("class", "wb-map-edge-label");
    //: The two ends, which is how `wbMapEdgeContext` finds it again.
    text.dataset.parent = path.dataset.parent;
    text.dataset.child = path.dataset.child;
    //: Centred on the line's own midpoint (INBOX 818), where it was 0.4em
    //: above it; the card-coloured halo is what lets it read on the line.
    text.setAttribute("dominant-baseline", "central");
    // bounding-box creates a solid hit area matching the text's box, preventing mis-clicks
    text.style.pointerEvents = "bounding-box";
    text.addEventListener("dblclick", (e) => {
      e.stopPropagation();
      const childId = Number(wrap.querySelector(".wb-map-edge").dataset.child);
      if (childId) wbMapLabelEdge(childId);
    });

    wbWireEdgeLabelDrag(text, wrap);

    wrap.appendChild(text);
  }
  text.setAttribute("x", String(geom.lx));
  text.setAttribute("y", String(geom.ly));
  text.textContent = geom.label;
  const [size, bold, ink, chip] = geom.look.split("|");
  text.style.fontSize = size ? `${size}px` : "";
  text.style.fontWeight = bold ? "700" : "";
  text.style.fill = ink;
  text.classList.toggle("wb-map-edge-label-chip", Boolean(chip));
}

//: Where the mid-line `+` sits: a short step along the line from the handle,
//: towards the child, so a line's two controls are side by side on it rather
//: than one on top of the other (see `WB_MAP_EDGE_CONTROL_GAP`).
//:
//: Along the line and not merely along the chord: the step is taken down the
//: curve's own tangent at its middle, the elbow's own crossing leg, or the
//: kinked straight line's second half, so the `+` stays on the line it
//: inserts into whatever shape that line is and however far it has been bent.
//: On a line too short to hold both, the step shrinks rather than running the
//: `+` off the end.
function wbMapEdgePlusPoint(parent, child, layout) {
  const a = wbMapEdgeAnchors(parent, child, layout);
  const style = wbMapEdgeStyle(child);
  const middle = wbMapEdgeHandlePoint(parent, child, layout);
  let dx;
  let dy;
  let room = Math.hypot(a.x2 - a.x1, a.y2 - a.y1);
  if (style === "elbow") {
    // The leg the turn sits on, which is the one that crosses the edge's axis.
    dx = a.horizontal ? 0 : a.x2 - a.x1;
    dy = a.horizontal ? a.y2 - a.y1 : 0;
    if (a.pinned) {
      //: The leg the handle is on, read off the corners themselves.
      const pts = wbMapElbow.cornerPoints(a, wbMapEdgeWaypoint(a, child));
      dx = pts[2].x - pts[1].x;
      dy = pts[2].y - pts[1].y;
    }
    room = Math.hypot(dx, dy);
  } else if (style === "straight") {
    const w = wbMapEdgeWaypoint(a, child);
    dx = a.x2 - w.x;
    dy = a.y2 - w.y;
  } else {
    const c = wbMapEdgeCubic(a, child);
    const tangent = wbMapCubicAt(0.5, c.p0, c.c0, c.c1, c.p1);
    dx = tangent.dx;
    dy = tangent.dy;
  }
  // Two siblings at the same height make a horizontal elbow with no crossing
  // leg at all: the line is straight, and the step goes along it instead.
  if (!dx && !dy) {
    dx = a.x2 - a.x1;
    dy = a.y2 - a.y1;
    room = Math.hypot(dx, dy);
  }
  const len = Math.hypot(dx, dy) || 1;
  const step = Math.min(WB_MAP_EDGE_CONTROL_GAP, room * 0.35);
  return { x: middle.x + (dx / len) * step, y: middle.y + (dy / len) * step };
}

//: **A `+` at the middle of every line, to put a topic between two others**
//: (MINDMAP_PLAN.md §12.1 item 5, Coggle's own mid-point add). The other half
//: of that item, the `+` at the far end of a branch, is the node's own
//: `.wb-map-add` and has been there since Phase 2.
//:
//: Drawn in `#wb-html-layer` rather than in the edge group, and that is the
//: whole reason this is a separate pass: the layer carries the same pan and
//: zoom the edges do, so a button placed at board coordinates lands on the
//: line and scales with it, *and* it can be a real `button.ghost.small
//: .icon-only` from the app's own ramp instead of a shape drawn in SVG that
//: would be a control nothing else in the app looks like.
//:
//: Invisible until the pointer is on it (CSS), which is what keeps a map of
//: two hundred lines from being a map of two hundred buttons.
function wbRenderMapEdgePluses(edges, layout, only = null) {
  const host = wbInstances.layer("wb-html-layer");
  if (!host) return;
  let layer = host.querySelector(".wb-map-plus-layer");
  if (!wbIsMap()) {
    layer?.remove();
    return;
  }
  if (!layer) {
    layer = document.createElement("div");
    layer.className = "wb-map-plus-layer";
    //: First, never last: raising a topic to drag it past a last layer ended that
    //: layer's `:last-child`, which restyled every button in it (998 at 500
    //: topics, 22ms or 72ms of the pick-up by luck). Under the topics either way.
    host.prepend(layer);
  }
  //: **Kept, keyed by their two ends, and moved rather than rebuilt**
  //: (FEAT-02's 100ms gate). Every render threw away a button per line and
  //: built it again with its icon and four listeners: 300 created and 300
  //: removed on every Tab at 301 topics, each a style recalculation, which
  //: the selection bar's read then paid for (traced: 33 to 60ms, 2,100
  //: elements). Now a button is built once per line, placed when its line's
  //: middle moved, and the layer reordered only where the tree's order and
  //: the layer's disagree (`mapstrip.js` pairs the first line with the first
  //: `+`).
  const cache = layer._wbPluses instanceof Map ? layer._wbPluses : (layer._wbPluses = new Map());
  //: Stale buttons out first, for `wbRenderMapEdges`'s reason.
  wbMapDropStale(cache, new Set(edges.map((edge) => edge.key)));
  edges.forEach(({ parent, child, key }, slot) => {
    let button = cache.get(key);
    if (!(only && button && !only.has(parent.id) && !only.has(child.id))) {
      const middle = wbMapEdgePlusPoint(parent, child, layout);
      if (!button) cache.set(key, (button = wbMapEdgePlusButton(parent.id, child.id)));
      button.style.left = `${middle.x - 12}px`;
      button.style.top = `${middle.y - 12}px`;
    }
    if (layer.childNodes[slot] !== button) layer.insertBefore(button, layer.childNodes[slot] || null);
  });
}

//: One mid-line `+`, built once for the line between two topics.
function wbMapEdgePlusButton(parentId, childId) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ghost small icon-only wb-map-edge-plus";
  // The two ends, so `wbSyncMapEdgeHandles` can stand this button aside
  // for the waypoint handle, which lives at the same point on the line.
  button.dataset.parent = String(parentId);
  button.dataset.child = String(childId);
  button.title = "Put a topic between these two";
  button.setAttribute("aria-label", "Put a topic between these two");
  //: Out of the tab order (decision 49): one stop per line, 30 on a map of 30, before anything after the map. From the
  //: keyboard it is Ctrl+Enter on the lower topic.
  button.tabIndex = -1;
  // Placed by `wbRenderMapEdgePluses`: half the button's own 1.5rem off
  // the *line's* middle, not the anchors' (a bent line, §12.1 item 5's
  // third, no longer passes through the halfway point between its ends),
  // in board units, which is what this layer is measured in.
  const glyph = document.createElement("i");
  glyph.className = "ph ph-plus";
  glyph.setAttribute("aria-hidden", "true");
  button.appendChild(glyph);
  button.addEventListener("pointerdown", (event) => event.stopPropagation());
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    wbMapInsertBetween(parentId, childId);
  });
  //: **It sits exactly where you would right-click the line**, so it has
  //: to pass that gesture on. Found by the sweep the moment this landed:
  //: the link ring stopped opening at a line's middle, because an
  //: invisible button was in front of the hit stroke and a right-click on
  //: a button is not a click. Forwarding it means the whole line answers
  //: the same gesture, middle included.
  button.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    event.stopPropagation();
    wbOpenMapLinkRadial(childId, event.clientX, event.clientY);
  });
  //: And the hold, for the same reason: a finger has no second button, so
  //: the button that sits on the line's middle has to answer the line's
  //: own gesture there too. `wireLongPress` (navigation.js) is the app's one
  //: hold, and it swallows the click the lift makes, which this button's
  //: own click (insert a topic here) would otherwise run the moment the
  //: ring opened.
  wireLongPress(button, (event, point) => wbOpenMapLinkRadial(childId, point.x, point.y));
  return button;
}

//: The selected object, if it is a map node on a map. Everything keyboard
//: below goes through this rather than reading `wbSelectedItem` directly, so
//: "am I editing a map right now" is decided in one place.
function wbSelectedMapNode() {
  if (!wbIsMap() || wbSelectedItem?.kind !== "object") return null;
  const obj = (wbState.objects || []).find((o) => o.id === wbSelectedItem.id);
  return obj && WB_MAP_KINDS.has(obj.kind) ? obj : null;
}

//: Add one node, letting the **server** place it (§9.3: "Omit `x`/`y` and the
//: server places it"). A client that invents coordinates gets them wrong, and
//: gets them wrong differently from the AI tools and the OPML import, which is
//: how one map ends up looking like three tools' opinions of a map.
//: What a topic is called before you have called it anything.
//:
//: **Not an empty string**, which is what the first version created and what
//: looking at the result showed the problem with: five nodes on screen, four
//: of them blank white boxes with no way to tell a node you had not named yet
//: from a rendering fault. `wbMindMapAddCard` above reached the same
//: conclusion for the concept map and calls its own "New branch"; the label is
//: selected on creation, so the first keystroke replaces it either way.
const WB_MAP_NEW_TOPIC = "New topic";

async function wbMapCreateNode({ parentId = null, kind = "topic", text = WB_MAP_NEW_TOPIC, refId = null } = {}) {
  const boardId = window.currentBoardId;
  if (!boardId) return null;
  const body = { kind, parent_id: parentId, text };
  if (refId != null) body.ref_id = refId;
  try {
    const created = await apiJson(`/whiteboard/boards/${boardId}/nodes`, {
      method: "POST",
      body: JSON.stringify(body),
    });
    wbState.objects = wbState.objects || [];
    wbState.objects.push(created);
    wbPushUndo({ action: "create", kind: "object", id: created.id });
    return created;
  } catch (err) {
    toast(err.message || voiceLine("failed", "add that topic"), true);
    return null;
  }
}

//: Two seconds at most: a create that failed somewhere this file did not
//: foresee must not leave every key on the board swallowed.
function wbMapTypeaheadLive() {
  if (wbMapTypeahead && performance.now() - wbMapTypeahead.at > 2000) wbMapTypeahead = null;
  return Boolean(wbMapTypeahead);
}

//: **Enter in that window is the Enter that ends the name** (measured
//: 2026-10-04: Tab, "First branch", Enter typed at speed saved two empty
//: topics, because the Enter reached the map's own Enter and added a sibling
//: before the first topic's editor had opened, and the sibling's create then
//: started a fresh, empty typeahead). It is held as `commit`, and the editor
//: closes on the typed text as soon as it opens. Keys after it are swallowed
//: rather than appended: they were typed after the name was finished, and a
//: shortcut fired from them would act on a topic that is not there yet.
//: Since 2026-10-10 Enter in the editor is a line break (the owner: "Pressing
//: enter when typing on a mindmap node makes a new node instead of a new
//: line"), so an Enter typed ahead is one too, and Escape is the key held
//: as `commit`, the editor's own way to end a name.
function wbMapCatchTypeahead(e) {
  if (!wbMapTypeaheadLive() || e.ctrlKey || e.metaKey || e.altKey) return false;
  if (e.key === "Escape") {
    e.preventDefault();
    wbMapTypeahead.commit = true;
    return true;
  }
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    if (!wbMapTypeahead.commit) wbMapTypeahead.text += "\n";
    return true;
  }
  if (e.key.length !== 1) return false;
  e.preventDefault();
  if (!wbMapTypeahead.commit) wbMapTypeahead.text += e.key;
  return true;
}
