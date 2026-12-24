// whiteboard-map-drag.js: dragging a topic's whole branch: its start positions, the drag layer, and the drop targets
// (a topic to adopt it, a slot among siblings). Split out of whiteboard-map-node.js (LEDGER L624, the 800-line bar):
// plain top-level functions in the shared global scope, called at run time only.

//: The whole branch's starting positions, in the shape `wbApplyBulkMove`
//: already understands. Reusing the marquee's own machinery rather than
//: writing a second mover: it already recomputes from a fixed baseline each
//: frame (rather than compounding a delta), and it already keeps each moved
//: node's tree edges and link sketches live, both of which this needs and
//: neither of which is obvious until they are missing.
function wbMapBranchDragOrigin(d, alone) {
  if (alone || !wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  const index = wbMapIndex();
  const keys = wbMapSubtree(index, d.id)
    .filter((o) => o.id !== d.id)
    .map((o) => wbMultiKey("object", o.id));
  const origin = keys.length ? wbCaptureBulkMoveOrigin(null, keys, { carried: true }) : null;
  if (origin) origin.branchOf = d.id;
  return origin;
}

//: **A dragged branch is one layer** (L-mindmap-17). Every topic of it moved
//: by its own transform and every line inside it was rebuilt each step
//: (`wbMapRibbonD`, 27ms a step at 200 topics), though the whole branch moves
//: by one delta: measured by mapperf.js, 92ms of main-thread CPU a step at 200
//: topics against a 17ms budget. So the topics go into one element and the
//: lines with both ends in the branch into one SVG group, each carrying the
//: drag's translate, and a link with both ends inside is translated too. What
//: is still drawn per step is what crosses the branch's edge: the grabbed
//: topic's line up to its parent, and links to topics outside.
//:
//: The layer is undone by `wbMapDragLayer.close` at the drop and before any
//: render, so nothing else ever sees a topic outside `#wb-html-layer`'s own
//: children for longer than a gesture.
//:
//: **The smaller side is the one moved** (L-mindmap-18). Moving an element
//: restyles it and everything in it, about 50us an element on this app's
//: stylesheet, so lifting a 500-topic branch into the layer cost 200 to 350ms
//: on the first step (mapperf.js, CDP ThreadTime). When the branch is most
//: of the board it stays put: the board layer and the edge group carry the
//: drag's translate, and the topics and lines outside the branch go into a
//: layer that carries the opposite one. Whatever else the board layer holds
//: (pins, an editor) is held still by its own `translate`, so it is never
//: moved. The mid-line `+` layer rides with the branch: its buttons are
//: invisible until hovered and the drop's render places them again, and a
//: translate on it re-layerized its thousand buttons, 20 to 34ms a step.
//: Below `stayAt` members either side costs a few milliseconds, and lifting
//: keeps the branch above every topic it passes.
//: One shared name for the three steps (the global-scope ratchet).
const wbMapDragLayer = {
  live: null,
  stayAt: 32,

  open(origin, d, grabbedEl) {
    const html = wbInstances.query("#wb-html-layer");
    const edgeGroup = wbInstances.query("#wb-zoom-group .wb-map-edges");
    if (!origin || origin.layer || !html || !edgeGroup || !grabbedEl) return null;
    const ids = new Set([d.id]);
    for (const entry of origin.values()) if (entry.kind === "object") ids.add(entry.id);
    const inside = (edge) => ids.has(edge.parent.id) && ids.has(edge.child.id);
    const ends = (parsed) => (parsed.sourceKind === "object" && ids.has(parsed.sourceId)) && (parsed.targetKind === "object" && ids.has(parsed.targetId));
    //: The members in the order the layer holds them, so they go back in it.
    const itemOf = new Map([[grabbedEl, d]]);
    for (const entry of origin.values()) if (entry.el) itemOf.set(entry.el, entry.item);
    const all = [...html.children];
    const els = all.filter((el) => itemOf.has(el));
    const stay = els.length >= wbMapDragLayer.stayAt && all.length - els.length < els.length;
    const el = document.createElement("div");
    el.setAttribute("class", "wb-map-drag-layer");
    const edges = document.createElementNS("http://www.w3.org/2000/svg", "g");
    edges.setAttribute("class", "wb-map-drag-edges");
    const item = (child) => child.classList.contains("wb-object") || child.classList.contains("wb-card");
    const carried = stay ? all.filter((child) => !itemOf.has(child) && item(child)) : els;
    const home = carried.map((member) => [member, member.nextSibling, itemOf.get(member)]);
    //: Above every topic it passes, as the one grabbed topic was by its raise:
    //: the ranks are inline (`stackRank`), so this reads no layout. Staying,
    //: the still layer goes first at rank 0, under every member.
    el.style.zIndex = stay ? "0" : String(Math.max(0, ...all.map((child) => Number(child.style.zIndex) || 0)) + 1);
    for (const member of carried) el.appendChild(member);
    //: After the `+` layer, which is first: ahead of it, its `:first-child` ended and 499 icons were restyled.
    const lead = html.firstElementChild?.classList.contains("wb-map-plus-layer") ? html.firstElementChild.nextSibling : html.firstChild;
    html.insertBefore(el, stay ? lead : null);
    //: Each line and link once, however many members listed it.
    const innerEdges = new Map();
    const innerLinks = new Map();
    const sort = (list, keep) => list.filter((item) => {
      if (item.parent ? !inside(item) : !ends(item.parsed)) return true;
      if (item.parent) innerEdges.set(item.el, item);
      else innerLinks.set(item.sketch.id, item);
      return keep;
    });
    d._mapEdges = sort(d._mapEdges || [], false);
    d._linkedSketches = sort(d._linkedSketches || [], false);
    for (const entry of origin.values()) {
      if (entry.mapEdges) entry.mapEdges = sort(entry.mapEdges, false);
      if (entry.linked) entry.linked = sort(entry.linked, false);
      if (entry.movedLinks) entry.movedLinks = sort(entry.movedLinks, false);
    }
    //: A line the capture made rigid (both topics moving) is an inside line:
    //: the layer carries it. Rewritten per move as well, its `d` was 25 to
    //: 29ms of every step of a 500-topic branch (mapperf drag median 12 to 72ms).
    for (const rigid of origin.rigidEdges || []) if (inside(rigid.edge)) innerEdges.set(rigid.edge.el, rigid.edge);
    origin.rigidEdges = (origin.rigidEdges || []).filter((rigid) => !inside(rigid.edge));
    //: So is a rigid link inside: the layer translates its group, and `holdLinks` draws it after the drop.
    //: Left rigid too, the drop's save rewrote all 300 paths in the drop frame (mapperf 25.2 to 57.8ms).
    origin.rigidLinks = (origin.rigidLinks || []).filter((rigid) => !innerLinks.has(rigid.pair.sketch.id));
    const innerWraps = new Set([...innerEdges.values()].map((edge) => edge.el.parentNode).filter(Boolean));
    const wraps = stay ? [...edgeGroup.children].filter((wrap) => !innerWraps.has(wrap)) : [...innerWraps];
    for (const wrap of wraps) edges.appendChild(wrap);
    edgeGroup.appendChild(edges);
    //: A link's group, found once (the same lookup `wbUpdateLinkedSketches`
    //: keeps), in one pass over the groups: a query per link was a walk of
    //: the document each, 300 of them for a branch carrying 300 links.
    const links = [...innerLinks.values()];
    const groups = new Map();
    if (links.some((pair) => !pair.el?.isConnected)) {
      for (const group of wbInstances.queryAll(".sketch-group[data-id]")) if (!groups.has(group.dataset.id)) groups.set(group.dataset.id, group);
    }
    for (const pair of links) if (!pair.el?.isConnected) pair.el = groups.get(String(pair.sketch.id)) || null;
    const linkStay = stay ? wbMapDragLayer.linkStay(edgeGroup, links) : null;
    //: The branch's sizes as the pick-up measured them: a move resizes no
    //: topic, and the pointerup empties the cache before the drop draws the
    //: inside lines, which then measured every topic again (a query and a
    //: forced layout each, 30 to 57ms of a 50-topic drop).
    const sizes = new Map();
    for (const id of ids) {
      const size = wbMapNodeSizeCache?.get(id);
      if (size) sizes.set(id, size);
    }
    origin.layer = {
      el, edges, home, innerEdges: [...innerEdges.values()], links, grabbed: d, sizes,
      stay: stay ? {
        html, edgeGroup, links: linkStay, members: els.map((member) => [member, itemOf.get(member)]),
        fixed: all.filter((child) => !itemOf.has(child) && !item(child) && !child.classList.contains("wb-map-plus-layer")),
      } : null,
    };
    wbMapDragLayer.live = origin;
    return origin.layer;
  },

  //: One step of the drag: a few writes, whatever the branch's size.
  move(layer, dx, dy) {
    const sign = layer.stay ? -1 : 1;
    layer.dx = dx;
    layer.dy = dy;
    layer.el.style.transform = `translate(${sign * dx}px, ${sign * dy}px)`;
    layer.edges.setAttribute("transform", `translate(${sign * dx} ${sign * dy})`);
    if (layer.stay) {
      //: The board layer's own transform is the zoom's, so the drag rides on
      //: the separate `translate` property, which applies outside it: in
      //: screen pixels, so scaled by the zoom.
      const k = d3.zoomTransform(wbInstances.container()).k || 1;
      layer.stay.html.style.translate = `${dx * k}px ${dy * k}px`;
      const links = layer.stay.links;
      (links ? links.zoom : layer.stay.edgeGroup).setAttribute("transform", `translate(${dx} ${dy})`);
      for (const still of layer.stay.fixed) still.style.translate = `${-dx}px ${-dy}px`;
      for (const still of links?.fixed || []) still.style.translate = `${-dx}px ${-dy}px`;
    }
    for (const pair of layer.links) if (!layer.stay?.links?.carried.has(pair.el)) pair.el?.setAttribute("transform", `translate(${dx} ${dy})`);
  },

  //: **The links inside a staying branch ride the board's own group** (L-mindmap-31). A translate
  //: on each link's group a step restyled all 300 of them at the pick-up (327 elements, 3 to 4.7ms
  //: at 4x, CDP); moving them into one group to share a translate re-attached them, worse (8ms). A
  //: staying branch is most of the board, so the zoom group (whose own transform is none: the zoom
  //: is CSS on its SVG) carries the drag, the edge group with it, and the few children that are not
  //: carried links take the opposite `translate`. Null when the links are not most of its children.
  linkStay(edgeGroup, links) {
    const zoom = edgeGroup.parentNode;
    if (!zoom || zoom.id !== "wb-zoom-group" || zoom.getAttribute("transform") != null) return null;
    const carried = new Set(links.map((pair) => pair.el).filter((el) => el?.parentNode === zoom));
    if (carried.size < wbMapDragLayer.stayAt) return null;
    const fixed = [...zoom.children].filter((child) => child !== edgeGroup && !carried.has(child));
    return fixed.length < carried.size ? { zoom, carried, fixed } : null;
  },

  //: Whether a topic is outside the cull's ground both where it is and `dx, dy` back.
  offScreenBoth(item, dx, dy) {
    const w = item.width || WB_CARD_DEFAULT_SIZE.w;
    const h = item.height || WB_CARD_DEFAULT_SIZE.h;
    return wbCullNow.outside(wbCullNow.drawn, item.x, item.y, w, h) && wbCullNow.outside(wbCullNow.drawn, item.x - dx, item.y - dy, w, h);
  },

  //: Let go (or a render is about to run): every topic back where it was in
  //: the layer, carrying its own transform at its new place, and every inside
  //: line and link drawn once there, untranslated.
  close(origin = wbMapDragLayer.live) {
    const layer = origin?.layer;
    if (wbMapDragLayer.live === origin) wbMapDragLayer.live = null;
    if (!layer) return;
    origin.layer = null;
    const html = layer.el.parentNode;
    if (layer.stay) {
      layer.stay.html.style.translate = "";
      layer.stay.edgeGroup.removeAttribute("transform");
      layer.stay.links?.zoom.removeAttribute("transform");
      for (const still of layer.stay.fixed) still.style.translate = "";
      for (const still of layer.stay.links?.fixed || []) still.style.translate = "";
      for (const [member, item] of layer.stay.members) {
        //: **A topic off screen where it was and where it lands stays put until the cull shows it**
        //: (mapperf 500: writing all 499 transforms restyled every topic, 75ms of the drop's
        //: frame). It is hidden (`wb-culled`) and nowhere on screen either way; the cull places
        //: it as it comes on (`_wbPlaceLater`), and a render places every topic anyway.
        if (member.classList.contains("wb-culled") && wbMapDragLayer.offScreenBoth(item, layer.dx || 0, layer.dy || 0)) {
          member._wbPlaceLater = true;
          continue;
        }
        member.style.transform = wbItemTransform(item);
      }
    }
    for (let i = layer.home.length - 1; i >= 0; i -= 1) {
      const [member, next, item] = layer.home[i];
      if (!layer.stay) member.style.transform = wbItemTransform(item);
      if (html) html.insertBefore(member, next && next.parentNode === html ? next : null);
    }
    layer.el.remove();
    const edgeGroup = layer.edges.parentNode;
    for (const wrap of [...layer.edges.children]) edgeGroup?.appendChild(wrap);
    layer.edges.remove();
    const redrawEdges = wbMapDragLayer.holdEdges(layer);
    if (layer.sizes.size) {
      if (!wbMapNodeSizeCache) wbMapNodeSizeCache = new Map();
      for (const [id, size] of layer.sizes) if (!wbMapNodeSizeCache.has(id)) wbMapNodeSizeCache.set(id, size);
    }
    if (redrawEdges.length) wbUpdateMapEdges(redrawEdges, { onScreen: true });
    const redraw = wbMapDragLayer.holdLinks(layer);
    for (const pair of redraw) pair.el?.removeAttribute("transform");
    if (redraw.length) wbUpdateLinkedSketches(layer.grabbed.id, redraw);
  },

  //: **A link the whole drop carried keeps its translate** (L-mindmap-25: redrawing the 300 links
  //: inside a 500-topic branch was 45 to 80ms of its drop frame, mapperf). Both its ends moved by
  //: the drop's one delta, so the line it would be drawn as is the one it shows, moved by that
  //: delta: a map cross-link's drawing reads only its two ends' boxes, and a whole-tenth delta
  //: moves every number its ribbon prints by exactly that much. Bent, waypointed or carrying a
  //: connector's end, or a delta off the tenth, it is drawn now. A held link is drawn from its data
  //: when the page is next idle, by the next writer of its path (`wbUpdateLinkedSketches`, a
  //: render), or before anything reads it (a press, a key, the export). Returns the ones to draw.
  held: new Map(),
  holdLinks(layer) {
    const dx = layer.dx || 0;
    const dy = layer.dy || 0;
    const tenth = (v) => Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
    if ((!dx && !dy) || !tenth(dx) || !tenth(dy) || !layer.links.length) return layer.links;
    const edgy = (wbState.sketches || []).some((s) => typeof s.data === "string" && (s.data.includes('"sourceEdge"') || s.data.includes('"targetEdge"')));
    const redraw = [];
    for (const pair of layer.links) {
      const parsed = pair.parsed;
      const plain = pair.el?.isConnected && !(parsed.bend && (parsed.bend.x || parsed.bend.y)) && !parsed.points?.length && wbMapCrossLinkLook.ends(parsed);
      if (plain && !(edgy && wbFmtState.linkEdge?.dependents(pair.sketch.id).length)) {
        wbMapDragLayer.held.set(pair.el, pair);
        //: A link the board's group carried (`linkStay`) takes its own translate now.
        if (layer.stay?.links?.carried.has(pair.el)) pair.el.setAttribute("transform", `translate(${dx} ${dy})`);
      } else redraw.push(pair);
    }
    //: Not before the drop's own frame is painted: an idle slice there landed in it (mapperf 500, 84 to 98ms).
    //: One frame deep, through `wbMapCache.defer` so a board switch cancels it (audit 1028 B32): an idle
    //: wait asked inside the drop's frame starts after that frame is painted. One frame, not a loop.
    //: The press and key listeners go on now: a second grab inside the wait must draw first (review of c4fc07107).
    if (wbMapDragLayer.held.size || wbMapDragLayer.heldEdges) {
      wbMapDragLayer.arm();
      wbMapCache.defer(() => wbMapDragLayer.settleLater(), 1);
    }
    return redraw;
  },

  //: **The lines inside the branch keep the drop's translate too** (L-mindmap-20). Each inside line's wrap
  //: carries the delta as a `transform`, which is the line the redraw would make; `settleEdges` draws them
  //: from the data a few at a time when the page is idle, or all at once before anything reads them (a
  //: press, a key, the export, a render), as the held links. A delta off the tenth, or a branch under
  //: `stayAt`, draws at once.
  heldEdges: null,
  holdEdges(layer) {
    const dx = layer.dx || 0;
    const dy = layer.dy || 0;
    const tenth = (v) => Math.abs(v * 10 - Math.round(v * 10)) < 1e-6;
    if ((!dx && !dy) || !tenth(dx) || !tenth(dy) || layer.innerEdges.length < wbMapDragLayer.stayAt) return layer.innerEdges;
    wbMapDragLayer.settleEdges();
    const held = [];
    for (const edge of layer.innerEdges) {
      edge.el.parentNode?.setAttribute("transform", `translate(${dx} ${dy})`);
      held.push(edge);
    }
    wbMapDragLayer.heldEdges = held;
    wbMapDragLayer.arm();
    wbMapCache.defer(() => wbMapDragLayer.settleLater(), 1);
    return [];
  },

  //: Draws held lines, taking each one's translate off as it is drawn; with an idle `deadline`, as many as its time allows.
  settleEdges(deadline = null) {
    const held = wbMapDragLayer.heldEdges;
    if (!held) return;
    while (held.length) {
      if (deadline && !deadline.didTimeout && deadline.timeRemaining() < 2) return wbMapDragLayer.settleLater();
      const edge = held.pop();
      wbUpdateMapEdges([edge], { onScreen: true });
      edge.el.parentNode?.removeAttribute("transform");
    }
    wbMapDragLayer.heldEdges = null;
  },

  //: Draws the held links now; with an idle `deadline`, as many as its time allows.
  settle(deadline = null) {
    wbMapDragLayer.settleEdges(deadline);
    for (const pair of wbMapDragLayer.held.values()) {
      //: A wait that timed out has no time left by definition; it draws the rest rather than ask again.
      if (deadline && !deadline.didTimeout && deadline.timeRemaining() < 2) return wbMapDragLayer.settleLater();
      wbUpdateLinkedSketches(null, [pair]);
    }
  },

  //: The render writes every link's path itself, so it only takes the translates off first.
  release() {
    wbMapDragLayer.settleEdges();
    for (const el of wbMapDragLayer.held.keys()) el.removeAttribute("transform");
    wbMapDragLayer.held.clear();
  },

  arm() {
    if (!wbMapDragLayer.armed) {
      wbMapDragLayer.armed = true;
      for (const type of ["pointerdown", "keydown"]) document.addEventListener(type, () => wbMapDragLayer.settle(), true);
    }
  },

  settleLater() {
    const later = window.requestIdleCallback || ((fn) => wbMapCache.defer(fn));
    later((deadline) => wbMapDragLayer.settle(deadline), { timeout: 1000 });
  },
};


//: The topic under the pointer that this branch could be dropped on, or null.
//:
//: **Geometry, not `elementFromPoint`.** The dragged node follows the pointer,
//: so it is the element under it for the whole gesture; the usual answer is to
//: turn its pointer events off mid-drag, which is a second state to get wrong.
//: The board already knows where everything is, so this asks it.
//:
//: A node's own descendants are excluded because dropping a branch inside
//: itself is the ring `/move` refuses, and an offer the server will reject is
//: worse than no offer.
function wbMapDropTargetAt(d, clientX, clientY) {
  const container = wbInstances.container();
  if (!container || !wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  //: The one conversion every pointer read shares (`wbClientToBoard`): its
  //: origin is the per-gesture box, not a fresh measurement, since this runs
  //: on every frame of a branch drag after that frame wrote every moved
  //: edge's geometry, and it counts a scaled canvas as the hand-made sum did not.
  const [bx, by] = wbClientToBoard(clientX, clientY);
  const index = wbMapIndex();
  const forbidden = new Set(wbMapSubtree(index, d.id).map((o) => o.id));
  const hidden = wbMapConcealed(index);
  for (const node of index.nodes) {
    if (forbidden.has(node.id) || hidden.has(node.id)) continue;
    const size = wbMapNodeSize(node);
    if (bx >= node.x && bx <= node.x + size.w && by >= node.y && by <= node.y + size.h) {
      return node;
    }
  }
  return null;
}

//: **Reorder by dragging** (XMind, MindNode): a topic let go between two of
//: its siblings, in a layout that stacks them, takes that place, shown while
//: it is held by a line across the gap. The axis the siblings run along, per
//: layout; the rest (radial, Free, the column layouts) keep the drag a pin.
const WB_MAP_SLOT_AXIS = { "tree-right": "y", "tree-left": "y", "tree-both": "y", "logic-right": "y", "tree-down": "x", org: "x" };

//: The gap among its siblings the pointer is in, or null: off the siblings'
//: band, a trunk, or the place it already has.
function wbMapSiblingSlotAt(d, clientX, clientY) {
  if (!wbIsMap() || !WB_MAP_KINDS.has(d.kind)) return null;
  const index = wbMapIndex();
  const node = index.byId.get(d.id);
  const parent = node && index.byId.get(node.parent_id);
  const layout = node?._bl || wbMapLayout();
  const axis = WB_MAP_SLOT_AXIS[layout];
  if (!parent || !axis) return null;
  const [bx, by] = wbClientToBoard(clientX, clientY);
  const point = { x: bx, y: by };
  const box = (o) => ({ ...wbMapNodeSize(o), x: o.x, y: o.y });
  const hidden = wbMapConcealed(index);
  const pc = box(parent).x + box(parent).w / 2;
  const showing = wbMapSiblingsOf(index, node).filter((o) => !hidden.has(o.id));
  //: Both sides of a trunk are one list; the side the pointer is on is the one meant.
  const side = layout === "tree-both" ? showing.filter((o) => o.id === node.id || (o.x + box(o).w / 2 < pc) === (bx < pc)) : showing;
  const [along, size, cross, span] = axis === "y" ? ["y", "h", "x", "w"] : ["x", "w", "y", "h"];
  //: In the order they are drawn, which a laid-out branch shares with its keys.
  //: The dragged one counts from where it was picked up.
  const home = (o) => (o !== node ? o[along] : (along === "y" ? d._dragOriginY : d._dragOriginX) ?? o[along]);
  side.sort((p, q) => home(p) - home(q));
  const others = side.filter((o) => o.id !== node.id);
  if (!others.length) return null;
  const lo = Math.min(...others.map((o) => o[cross])), hi = Math.max(...others.map((o) => o[cross] + box(o)[span]));
  const first = others[0], last = others[others.length - 1];
  const reach = Math.max(...others.map((o) => box(o)[size]));
  if (point[cross] < lo - 24 || point[cross] > hi + 24) return null;
  if (point[along] < first[along] - reach || point[along] > last[along] + box(last)[size] + reach) return null;
  const at = others.filter((o) => o[along] + box(o)[size] / 2 < point[along]).length;
  const before = others[at - 1] || null, after = others[at] || null;
  const mine = side.indexOf(node);
  if ((side[mine - 1] || null) === before && (side[mine + 1] || null) === after) return null;
  const gap = before && after ? (before[along] + box(before)[size] + after[along]) / 2
    : before ? before[along] + box(before)[size] + 8 : after[along] - 8;
  const line = axis === "y" ? { x1: lo, y1: gap, x2: hi, y2: gap } : { x1: gap, y1: lo, x2: gap, y2: hi };
  return { parentId: parent.id, key: wbMapKeyBetween(before, after), line };
}

//: The line across the gap, in the overlay so it draws over the topics.
function wbMapShowSlotCue(slot) {
  let cue = document.getElementById("wb-map-slot-cue");
  if (!slot) {
    cue?.remove();
    return;
  }
  if (!cue) {
    cue = document.createElementNS("http://www.w3.org/2000/svg", "line");
    cue.id = "wb-map-slot-cue";
    cue.setAttribute("class", "wb-map-slot-cue");
    cue.setAttribute("pointer-events", "none");
    wbInstances.layer("wb-overlay-zoom-group")?.appendChild(cue);
  }
  for (const [k, v] of Object.entries(slot.line)) cue.setAttribute(k, String(v));
}

//: The drop: the topic takes the slot's key, loses a pin it had (it was
//: placed by the layout now), and the branch is laid out again, all one Undo
//: step from where the drag picked it up (`origins`).
async function wbMapDropAmongSiblings(d, slot, origins) {
  const index = wbMapIndex();
  const before = new Map(index.nodes.map((o) => [o.id, WB_KIND_INFO.object.payload(o)]));
  for (const [id, at] of origins) Object.assign(before.get(id) || {}, at);
  const { pinned: _pin, ...rest } = d.data || {};
  d.data = { ...rest, order: slot.key };
  await wbSaveObject(d);
  await wbMapTidy({ onlyBranch: wbMapTidyBranchScope(slot.parentId), quiet: true });
  renderWhiteboardNow();
  const entries = [];
  for (const obj of wbMapIndex().nodes) {
    const was = before.get(obj.id);
    if (was && (was.x !== obj.x || was.y !== obj.y || was.data !== obj.data)) entries.push({ action: "move", kind: "object", id: obj.id, before: was });
  }
  if (entries.length) wbPushUndo(entries.length === 1 ? entries[0] : { action: "batch", entries });
  wbAnnounce("Moved to that place among its siblings.");
}

function wbMapShowDropTarget(id) {
  if (wbMapDropTargetId === id) return;
  wbMapClearDropTarget();
  if (id == null) return;
  wbInstances.query(`.wb-object[data-id="${id}"]`)?.classList.add("wb-map-drop-target");
  wbMapDropTargetId = id;
}

function wbMapClearDropTarget() {
  wbMapShowSlotCue(null);
  if (wbMapDropTargetId == null) return;
  wbInstances.query(`.wb-object[data-id="${wbMapDropTargetId}"]`)
    ?.classList.remove("wb-map-drop-target");
  wbMapDropTargetId = null;
}
