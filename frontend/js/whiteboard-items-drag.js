(() => {
  // whiteboard-items-drag.js: an item's move drag, start, move and end, for renderWbObjects' drag instances (L-whiteboard-78 line caps).
  // Wrapped: it shares names only through `window`; nothing here runs at load.

  // Shared by both `objDrag` (bound to the whole `.wb-object`) and `gripDrag` (bound only to `.wb-object-grip`, see
  // below): `this` is whichever element the gesture actually started on, so every DOM write goes through
  // `this.closest(".wb-object")` rather than `this` directly, the same convention `resizeDrag`'s own "drag" handler
  // already uses.
  function objDragStart(event, d) {
    if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
    // A link tool on a text box starts a *link* from it, through the same
    // three handlers the cards use, see `wbLinkItem`.
    if (window.currentTool?.startsWith("link-")) { d._linkKind = "object"; return dragStart.call(this, event, d); }
    //: Opens the size cache for the gesture; the pointer's release empties it (whiteboard-map-link.js).
    if (!wbMapNodeSizeCache) wbMapNodeSizeCache = new Map();
    d._linkedSketches = wbLinkedSketchesFor(d.id, "object");
    // A map node's tree edges are not sketches (see `wbMapEdgesFor`), so the line above finds none of them: collected
    // here for the same reason and at the same moment.
    d._mapEdges = wbMapEdgesFor(d.id);
    //: The canvas box for the whole gesture, measured at the press before any move has written: the drop target, the
    //: cull and the edge pan read it after a step's writes, where a fresh measure forces a restyle.
    wbCanvasOrigin();
    // `.raise()` deliberately does NOT happen here, moved to objDragMove: raising
    // mid-`start` breaks click synthesis (see the card drag's own `dragging`).
    // A raw, never-snapped running position, so small per-frame deltas
    // accumulate (see the card drag's own `dragStart`).
    d._rawX = d.x;
    d._rawY = d.y;
    d._dragOriginX = d.x;
    d._dragOriginY = d.y;
    d._raised = false;
    d._moveUndoBefore = WB_KIND_INFO.object.payload(d);
    d._altCopy = Boolean(event.sourceEvent?.altKey);
    d._gesture = wbBeginGesture(() => wbRestoreMove("object", d), true);
    // Bulk-move detection deliberately waits for the first real "drag" frame below, not decided here, see the
    // matching comment on the sketch drag's own "start" for the click-toggle bug that caused.
  }
  function objDragMove(event, d) {
    if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
    if (window.currentTool?.startsWith("link-")) return dragging.call(this, event, d);
    if (d._gesture?.cancelled) return;
    const step = wbTouchSlopStep(d._gesture, event);
    if (!step) return;
    if (d._bulkOrigin === undefined) {
      //: **A map node drags its branch with it** (MINDMAP_PLAN.md §12.1 item
      //: 8). Decided on the first real drag frame, like the marquee case
      //: beside it and for the same reason (see the sketch drag's own "start"
      //: comment): deciding at `start` turns a click into a bulk move.
      //: Ctrl held means the topic travels alone, and is read here because
      //: that is the frame the decision is made in.
      d._dragAlone = Boolean(event.sourceEvent?.ctrlKey || event.sourceEvent?.metaKey);
      d._bulkOrigin = wbDragIsBulkMove.starts("object", d.id, event.sourceEvent)
        ? wbCaptureBulkMoveOrigin(wbMultiKey("object", d.id))
        : wbMapBranchDragOrigin(d, d._dragAlone) || wbFrameDragOrigin(d, d._dragAlone);
      if (d._bulkOrigin?.branchOf === d.id) wbMapDragLayer.open(d._bulkOrigin, d, this.closest(".wb-object"));
    }
    //: Once per gesture, not once per move: the card drag beside this one took the same fix (INBOX 114, and see its
    //: own comment). `raise()` reappends the element even when it is already last, and a DOM move invalidates layout,
    //: so every frame's first `getBoundingClientRect` (the drop target's, below) paid for a full re-layout of the
    //: board.
    if (!d._raised) {
      d3.select(this.closest(".wb-object")).raise();
      d._raised = true;
    }
    // d3.drag's dx/dy are raw screen pixels, not board-space, the resize handles below already divide by the zoom
    // scale for exactly this reason; a plain drag has to as well, or a card/object moves faster than the cursor when
    // zoomed out and slower when zoomed in.
    const transform = d3.zoomTransform(wbInstances.container());
    d._rawX = (d._rawX ?? d.x) + step.dx / transform.k;
    d._rawY = (d._rawY ?? d.y) + step.dy / transform.k;
    const bypassSnap = event.sourceEvent?.altKey;
    //: **Snapped by how far it moved, not by where it is** (the owner:
    //: "dragging a objects doesnt stay on the mouse and goes off to the side
    //: of where my mouse was on the object when I started dragging it").
    //: Rounding the absolute position means an item that was not already on a
    //: grid line jumps up to half a cell the instant the drag begins and then
    //: stays that far from the cursor for the rest of it: the item is under
    //: your pointer when you press and beside it when you move. Rounding the
    //: *delta* keeps the grab point exactly where you took hold of it and
    //: still moves in whole grid steps, and for the ordinary case (an item
    //: that is already on the grid, because it was placed or dragged with
    //: snap on) the two are the same number.
    //: Shift keeps the move on one axis (see `wbAxisLock`).
    const lock = wbAxisLock(d._rawX - d._dragOriginX, d._rawY - d._dragOriginY, event.sourceEvent?.shiftKey);
    d.x = d._dragOriginX + (lock === "y" ? 0 : wbSnap(d._rawX - d._dragOriginX, bypassSnap));
    d.y = d._dragOriginY + (lock === "x" ? 0 : wbSnap(d._rawY - d._dragOriginY, bypassSnap));
    // Smart alignment guides: asked for directly ("draw.io and Microsoft PowerPoint have... dotted alignment rule
    // guides"). Same Alt bypass as grid-snap just above: holding it means "no snap assistance at all for this drag",
    // one concept, not two separate modifier keys to learn.
    if (!bypassSnap) {
      //: The group's own box when several things are moving, the item's when one is. Either way the delta lands on
      //: `d`, and `wbApplyBulkMove` below carries the rest of the selection by the same amount.
      const group = wbBulkGroupBox(d, "object");
      const own = wbRotatedBounds(d.x, d.y, d.width, d.height, wbItemRotation("object", d));
      const { dx, dy, guideLines } = wbAlignmentGuides(
        wbDragExcludeKeys(d, "object"),
        group ? group.x : own.x,
        group ? group.y : own.y,
        group ? group.w : own.w,
        group ? group.h : own.h,
        wbAlignTol()
      );
      if (lock !== "y") d.x += dx;
      if (lock !== "x") d.y += dy;
      wbShowAlignmentGuides(guideLines);
    } else {
      wbClearAlignmentGuides();
    }
    //: In a branch's layer the grabbed topic rides the layer's translate too.
    if (!d._bulkOrigin?.layer) d3.select(this.closest(".wb-object")).style("transform", wbItemTransform(d));
    //: The branch first and this topic's own lines after it, for the reason
    //: `wbApplyBulkMove` gives: a line drawn before its other end has moved
    //: is a line a frame behind.
    if (d._bulkOrigin) wbApplyBulkMove(d._bulkOrigin, d.x - d._dragOriginX, d.y - d._dragOriginY);
    if (d._linkedSketches?.length) wbUpdateLinkedSketches(d.id, d._linkedSketches);
    if (d._mapEdges?.length) wbUpdateMapEdges(d._mapEdges);
    wbQueueSelectionBar();
    // The topic this branch would land on, lit as you pass over it. From the
    // pointer's own position rather than the node's, because what you aim at
    // is where you are pointing, not where the box has caught up to.
    const source = wbEventPoint(event.sourceEvent);
    if (source && wbIsMap() && WB_MAP_KINDS.has(d.kind)) {
      d._dropTarget = wbMapDropTargetAt(d, source.clientX, source.clientY);
      wbMapShowDropTarget(d._dropTarget?.id ?? null);
      //: Not over a topic: a gap among its siblings, where the layout stacks
      //: them. One topic only: a group drag stays a placement.
      d._siblingSlot = d._dropTarget || d._dragAlone || d._bulkOrigin ? null : wbMapSiblingSlotAt(d, source.clientX, source.clientY);
      wbMapShowSlotCue(d._siblingSlot);
    }
  }
  //: Let go on the topic it already hangs from, nothing changes parent, so the branch goes back where it was picked
  //: up: it was saved on top of its parent, with no undo step to bring it back.
  function backFromOwnParent(d) {
    const target = d._dropTarget;
    if (!target || d._dragAlone || target.id !== d.parent_id || !d._gesture || d._gesture.cancelled) return;
    d._gesture.cancelled = true;
    d._gesture.restore?.();
  }
  async function objDragEnd(event, d) {
    if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
    if (window.currentTool?.startsWith("link-")) { const r = dragEndNode.call(this, event, d); d._linkKind = null; return r; }
    //: The branch's layer first: everything after this reads the topics' own elements.
    if (d._bulkOrigin?.layer) wbMapDragLayer.close(d._bulkOrigin);
    wbTrashTake(d._gesture, "object", d); // on the delete target: put back, then deleted (INBOX 660)
    backFromOwnParent(d);
    d._linkedSketches = null;
    // Dropped: the paths this drag held references to are about to be
    // replaced by the next render, and a stale element would be updated in
    // place forever (invisibly, since it is no longer in the document).
    d._mapEdges = null;
    wbClearAlignmentGuides();
    const bulkOrigin = d._bulkOrigin;
    // Reset unconditionally: a solo drag sets this to `null` (see
    // "drag" above), and leaving it there would make the *next* gesture's
    // `=== undefined` check think bulk-move was already decided and skip
    // redetecting it, permanently treating this object as "never bulk"
    // even after it later joins a multi-selection.
    delete d._bulkOrigin;
    //: Dropped on another topic: that is a transplant, not a placement, and
    //: it replaces the ordinary save below entirely (`/move` is the only
    //: endpoint that may write `parent_id`, and it re-lays the branch after).
    const dropTarget = d._dropTarget;
    const slot = d._siblingSlot;
    delete d._siblingSlot;
    const alone = d._dragAlone;
    delete d._dropTarget;
    delete d._dragAlone;
    wbMapClearDropTarget();
    const altCopy = d._altCopy;
    delete d._altCopy;
    if (wbEndGesture(d._gesture)) {
      delete d._gesture;
      delete d._moveUndoBefore;
      return;
    }
    delete d._gesture;
    if (dropTarget) {
      //: Where the branch was picked up, so the transplant's one Undo puts it
      //: back there rather than where it was let go (INBOX 410).
      const before = new Map();
      if (d._moveUndoBefore) before.set(d.id, { x: d._moveUndoBefore.x, y: d._moveUndoBefore.y });
      for (const entry of bulkOrigin?.values() || []) {
        if (entry.kind === "object" && !before.has(entry.id)) before.set(entry.id, { x: entry.x, y: entry.y });
      }
      delete d._moveUndoBefore;
      if (bulkOrigin) await wbSaveBulkMove(bulkOrigin);
      await wbMapTransplant(d, dropTarget.id, alone, { before });
      return;
    }
    if (slot) {
      const origins = new Map();
      if (d._moveUndoBefore) origins.set(d.id, { x: d._moveUndoBefore.x, y: d._moveUndoBefore.y });
      for (const entry of bulkOrigin?.values() || []) {
        if (entry.kind === "object" && !origins.has(entry.id)) origins.set(entry.id, { x: entry.x, y: entry.y });
      }
      delete d._moveUndoBefore;
      await wbMapDropAmongSiblings(d, slot, origins);
      return;
    }
    const moveBefore = d._moveUndoBefore;
    delete d._moveUndoBefore;
    //: **A click is not a drop, and must not save.** `objDrag` runs for a
    //: plain click too (d3-drag listens for `mousedown`, and a click is a
    //: mousedown with no movement), and this used to PUT the object every
    //: time regardless. On its own that is only a wasted request; the bug is
    //: that the PUT carries whatever `d.data` held when the gesture ended,
    //: and a click on a control *inside* the node (the chevron, the count
    //: badge, the two add buttons) fires its own save in the same tick. Two
    //: PUTs to one row with no defined order: measured on the fold chevron,
    //: one click sent `collapsed: null` and `collapsed: true` and the map
    //: kept whichever landed second, so a branch folded on screen and came
    //: back unfolded on the next refresh. Found by `mindmap.js`'s SVG export
    //: check, which counted two edges where the map had four.
    //:
    //: The same "did it really move" test the undo entry below already used,
    //: hoisted above the save so it governs both.
    const reallyMoved = !moveBefore || moveBefore.x !== d.x || moveBefore.y !== d.y;
    if (reallyMoved) await wbSaveObject(d);
    if (d._unsaved) {
      //: A drop that could not be saved (offline, or the item is gone) goes back where it was taken
      //: from, with a word, rather than staying where the server does not have it (`_unsaved`, set by
      //: the save's catch).
      delete d._unsaved;
      if (moveBefore) Object.assign(d, { x: moveBefore.x, y: moveBefore.y });
      wbScheduleRender();
      toast(voiceLine("failed", "save the move", "the item went back where it was"), true, { action: ["Reload the board", () => fetchWhiteboardState().then(wbScheduleRender)] });
      return;
    }
    const primary = moveBefore && reallyMoved
      ? { action: "move", kind: "object", id: d.id, before: moveBefore }
      : null;
    await wbFinishDrag(primary, bulkOrigin, altCopy);
    // A map node that was actually moved is now pinned, see
    // `wbMapPinOnDrag`. Gated on the same "did it really move" check the
    // undo entry uses, so a click is never mistaken for a placement.
    if (primary) await wbMapPinOnDrag(d, bulkOrigin);
  }

  //: The file's surface: what other files call (L634).
  window.wbItemsDrag = { start: objDragStart, move: objDragMove, end: objDragEnd };
})();

// Folded in whole from whiteboard-path-move.js (L-general-111: the boards pack's request count); nothing below runs before this file loads.
(() => {
  // a sketch's path data moved, scaled and rotated (`wbTransformPathD`, its translator),
  // and the box a path covers (`wbPathBBox`). Split out of whiteboard-handles.js (LEDGER L624, the 800-line bar);
  // loads right after it, wrapped; nothing here runs at load.
  
  // --- Sketch move/resize (ROADMAP.md Tier 2 §11 / user-reported: "can't
  // move objects drawn on the whiteboard", "can't resize... can't shorten
  // lines") -------------------------------------------------------------------
  //
  // Cards and objects have real x/y/width/height columns; a sketch is just an
  // SVG path string (`d`), so "move" and "resize" both mean rewriting the
  // coordinates inside that string rather than moving a positioned element.
  // This is *not* a general SVG path parser, it only has to round-trip
  // exactly the commands this app's own drawing tools ever emit (see the
  // `pointermove` handler above: `M`/`L` for pen and lines, `C` for link
  // curves, `h`/`v`/`Z` for rect, `a` for circle): a path from anywhere else
  // was never a possibility, so there is no reason to handle SVG's full
  // command set.
  //: `rotate` (degrees, about `anchorX`/`anchorY`) is what a sketch didn't
  //: have: cards and objects rotate (a drag handle + a stored `rotation`
  //: column), but a sketch *is* its path data, and rotating a path correctly
  //: needs care `dx`/`sx` alone don't: `h`/`v` (a purely horizontal/vertical
  //: relative line: this app's own rect tool emits them) can't represent a
  //: rotated line at all, since rotating "purely horizontal" by anything
  //: other than a multiple of 90° makes it not horizontal any more, so each
  //: becomes an absolute `L` instead once rotation is non-zero. `a` (the
  //: circle tool's arc pairs) stays relative, a rotation adds straight onto
  //: the arc's own `x-axis-rotation` parameter and rotates its endpoint
  //: delta; `rx`/`ry`/large-arc/sweep are unchanged, which is exact for a
  //: *pure* rotation (no reflection): this app never emits a negative
  //: scale, so that combination doesn't need handling here.
  function wbTransformPathD(d, { dx = 0, dy = 0, sx = 1, sy = 1, rotate = 0, anchorX = 0, anchorY = 0 } = {}) {
    const theta = (rotate * Math.PI) / 180;
    const cos = Math.cos(theta), sin = Math.sin(theta);
    const mapPoint = (x, y) => {
      const scaledX = anchorX + (x - anchorX) * sx;
      const scaledY = anchorY + (y - anchorY) * sy;
      const relX = scaledX - anchorX, relY = scaledY - anchorY;
      return [anchorX + relX * cos - relY * sin + dx, anchorY + relX * sin + relY * cos + dy];
    };
    // A relative delta scales the same way a point's offset from the anchor
    // does, but never translates (dx/dy are a position's own change, not a
    // vector's).
    const mapDelta = (ddx, ddy) => {
      const scaledX = ddx * sx, scaledY = ddy * sy;
      return [scaledX * cos - scaledY * sin, scaledX * sin + scaledY * cos];
    };
    const tokens = d.match(/[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?/g);
    if (!tokens) return d;
    let i = 0, px = 0, py = 0; // current point, tracked only for h/v → L under rotation
    const out = [];
    while (i < tokens.length) {
      const cmd = tokens[i++];
      if (cmd === "M" || cmd === "L") {
        const x = parseFloat(tokens[i++]), y = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(x, y);
        out.push(cmd, mx, my);
        px = x; py = y;
      } else if (cmd === "C") {
        const n = [];
        for (let k = 0; k < 6; k++) n.push(parseFloat(tokens[i++]));
        const [x1, y1] = mapPoint(n[0], n[1]);
        const [x2, y2] = mapPoint(n[2], n[3]);
        const [x3, y3] = mapPoint(n[4], n[5]);
        out.push(cmd, x1, y1, x2, y2, x3, y3);
        px = n[4]; py = n[5];
      } else if (cmd === "h") {
        const ddx = parseFloat(tokens[i++]);
        if (rotate) {
          const [mx, my] = mapPoint(px + ddx, py);
          out.push("L", mx, my);
        } else {
          out.push(cmd, ddx * sx);
        }
        px += ddx;
      } else if (cmd === "v") {
        const ddy = parseFloat(tokens[i++]);
        if (rotate) {
          const [mx, my] = mapPoint(px, py + ddy);
          out.push("L", mx, my);
        } else {
          out.push(cmd, ddy * sy);
        }
        py += ddy;
      } else if (cmd === "a") {
        const rx = parseFloat(tokens[i++]) * sx, ry = parseFloat(tokens[i++]) * sy;
        const rot = parseFloat(tokens[i++]) + rotate, large = tokens[i++], sweep = tokens[i++];
        const edx = parseFloat(tokens[i++]), edy = parseFloat(tokens[i++]);
        const [mdx, mdy] = mapDelta(edx, edy);
        out.push(cmd, rx, ry, rot, large, sweep, mdx, mdy);
        px += edx; py += edy;
      } else if (cmd === "A") {
        //: The circle tool writes absolute arcs (`wbEllipseDrawD`), and this walk
        //: knew only the relative spelling, so it fell into the "unrecognised
        //: token" branch below and handed the path back unchanged: a circle
        //: could be selected and never moved, resized or rotated (the owner,
        //: 2026-09-14: "I still cant drag and select shapes"; measured in
        //: `scratchpad/ui-sweeps/marquee.js`, the pen strokes moved and every
        //: circle stayed). The endpoint is a point, so it maps as one.
        const rx = parseFloat(tokens[i++]) * sx, ry = parseFloat(tokens[i++]) * sy;
        const rot = parseFloat(tokens[i++]) + rotate, large = tokens[i++], sweep = tokens[i++];
        const ex = parseFloat(tokens[i++]), ey = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(ex, ey);
        out.push(cmd, rx, ry, rot, large, sweep, mx, my);
        px = ex; py = ey;
      } else if (cmd === "H") {
        const x = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(x, py);
        out.push("L", mx, my);
        px = x;
      } else if (cmd === "V") {
        const y = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(px, y);
        out.push("L", mx, my);
        py = y;
      } else if (cmd === "Z" || cmd === "z") {
        out.push(cmd);
      } else {
        return d; // an unrecognised token: leave the path untouched rather than corrupt it
      }
    }
    return out.join(" ");
  }

  //: **A path compiled once for a rigid move** (L-ui-modernisation-61): a
  //: function of `(dx, dy)` giving the same path that far away, or null for a
  //: path that is not a list of absolute points (a relative command, an arc or
  //: a one-axis `H`/`V` would need the pen tracked, which is
  //: `wbTransformPathD`'s job). A branch drag offsets every link inside the
  //: branch on every frame; tokenising each one per frame, or drawing its
  //: ribbon again from its two ends, was most of the frame.
  wbTransformPathD.translator = function (d) {
    const tokens = typeof d === "string" ? d.match(/-?\d*\.?\d+(?:[eE][-+]?\d+)?|[A-Za-z]/g) : null;
    if (!tokens) return null;
    const heads = [];
    const nums = [];
    const ys = [];
    let text = "";
    let y = false;
    for (const tok of tokens) {
      if (/[A-Za-z]/.test(tok)) {
        if (!"MLCQSTZ".includes(tok)) return null;
        text = (text === " " ? "" : text) + tok;
        y = false;
        continue;
      }
      heads.push(text);
      nums.push(Math.round(parseFloat(tok) * 100));
      ys.push(y);
      y = !y;
      text = " ";
    }
    const tail = text === " " ? "" : text;
    //: In hundredths, written as whole numbers and a looked-up fraction: a
    //: fractional number's text is the slow part of the frame, and integers
    //: and table reads came out four times faster for the same string (87ms
    //: against 362ms for 60,000 paths of 32 numbers, about one 200-topic drag).
    const write = wbTransformPathD.translator.write;
    return (dx, dy) => {
      const x = Math.round(dx * 100);
      const yy = Math.round(dy * 100);
      let out = "";
      for (let i = 0; i < nums.length; i++) out += heads[i] + write(nums[i] + (ys[i] ? yy : x));
      return out + tail;
    };
  };
  //: A whole number of hundredths as the text of the number: "-0.05" for -5,
  //: "12.5" for 1250. ".05" for 5, ".5" for 50, nothing for 0 is how one ends.
  wbTransformPathD.translator.fractions = Array.from({ length: 100 }, (_, r) => (r === 0 ? "" : r % 10 === 0 ? `.${r / 10}` : `.${String(r).padStart(2, "0")}`));
  wbTransformPathD.translator.write = (v) => {
    const a = v < 0 ? -v : v;
    return (v < 0 ? "-" : "") + Math.floor(a / 100) + wbTransformPathD.translator.fractions[a % 100];
  };

  //: The bounding box of a path this app drew, walked the same way a real SVG
  //: renderer would (tracking the pen's current point through relative
  //: commands) rather than just min/maxing every raw number, `h`/`v`/`a`'s
  //: numbers are deltas and radii, not coordinates, and mixing them into a
  //: coordinate min/max would produce a nonsense box.
  function wbPathBBox(d) {
    const tokens = d.match(/[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?/g);
    if (!tokens) return null;
    let i = 0, px = 0, py = 0;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    const visit = (x, y) => {
      minX = Math.min(minX, x); minY = Math.min(minY, y);
      maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
    };
    while (i < tokens.length) {
      const cmd = tokens[i++];
      if (cmd === "M" || cmd === "L") {
        px = parseFloat(tokens[i++]); py = parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "C") {
        const n = [];
        for (let k = 0; k < 6; k++) n.push(parseFloat(tokens[i++]));
        visit(n[0], n[1]); visit(n[2], n[3]); visit(n[4], n[5]);
        px = n[4]; py = n[5];
      } else if (cmd === "h") {
        px += parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "v") {
        py += parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "a" || cmd === "A") {
        const rx = parseFloat(tokens[i++]), ry = parseFloat(tokens[i++]);
        i += 3; // x-axis-rotation, large-arc-flag, sweep-flag: unused for a bbox
        let ex = parseFloat(tokens[i++]), ey = parseFloat(tokens[i++]);
        //: The circle tool writes absolute arcs (`A`, `wbEllipseDrawD`), and this
        //: parser only knew the relative spelling: a circle's box collapsed to
        //: its first point, so a marquee dragged over one selected nothing
        //: unless it happened to cover that point (INBOX 252, the owner: "when
        //: I drag over shapes with the select tool, they dont get selected").
        if (cmd === "A") { ex -= px; ey -= py; }
        // Exact for the axis-aligned circle/ellipse this tool ever draws: two
        // half-arcs whose shared chord's midpoint is the ellipse's own centre.
        const midX = px + ex / 2, midY = py + ey / 2;
        visit(midX - rx, midY - ry);
        visit(midX + rx, midY + ry);
        px += ex; py += ey;
      } else if (cmd === "H") {
        px = parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "V") {
        py = parseFloat(tokens[i++]);
        visit(px, py);
      }
      // Z/z closes back to the last M, doesn't move the pen for bbox purposes.
    }
    return isFinite(minX) ? { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY } : null;
  }
  Object.assign(window, { wbTransformPathD, wbPathBBox });
})();
