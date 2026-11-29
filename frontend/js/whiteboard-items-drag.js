(() => {
  // whiteboard-items-drag.js: the item drag, resize and rotate handlers of renderWbObjects (L-whiteboard-78 line caps).
  // Wrapped: it shares names only through `window`, each part receiving and returning what it uses; nothing here runs at load.

  function renderWbObjectsPart1() {
    wbScheduleStickyDates();

    // Shared by both `objDrag` (bound to the whole `.wb-object`) and
    // `gripDrag` (bound only to `.wb-object-grip`, see below): `this` is
    // whichever element the gesture actually started on, so every DOM write
    // goes through `this.closest(".wb-object")` rather than `this` directly,
    // the same convention `resizeDrag`'s own "drag" handler already uses.
    function objDragStart(event, d) {
      if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
      // A link tool on a text box starts a *link* from it, through the same
      // three handlers the cards use, see `wbLinkItem`.
      if (window.currentTool?.startsWith("link-")) { d._linkKind = "object"; return dragStart.call(this, event, d); }
      d._linkedSketches = wbLinkedSketchesFor(d.id, "object");
      // A map node's tree edges are not sketches (see `wbMapEdgesFor`), so the
      // line above finds none of them: collected here for the same reason and
      // at the same moment.
      d._mapEdges = wbMapEdgesFor(d.id);
      // `.raise()` deliberately does NOT happen here, moved to objDragMove.
      // See the matching comment on the card drag's own `dragging` for the
      // real bug this caused (raising mid-`start` breaks the browser's click
      // synthesis, so a plain click-to-select on an object never fired).
      // See the matching comment on the card drag's own `dragStart`: a raw,
      // never-snapped running position, so small per-frame deltas actually
      // accumulate instead of being rounded away against the previous
      // frame's already-snapped value.
      d._rawX = d.x;
      d._rawY = d.y;
      d._dragOriginX = d.x;
      d._dragOriginY = d.y;
      d._raised = false;
      d._moveUndoBefore = WB_KIND_INFO.object.payload(d);
      d._altCopy = Boolean(event.sourceEvent?.altKey);
      d._gesture = wbBeginGesture(() => wbRestoreMove("object", d), true);
      // Bulk-move detection deliberately waits for the first real
      // "drag" frame below, not decided here, see the matching comment on
      // the sketch drag's own "start" for the click-toggle bug that caused.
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
        d._bulkOrigin = wbDragIsBulkMove("object", d.id)
          ? wbCaptureBulkMoveOrigin(wbMultiKey("object", d.id))
          : wbMapBranchDragOrigin(d, d._dragAlone) || wbFrameDragOrigin(d, d._dragAlone);
      }
      //: Once per gesture, not once per move: the card drag beside this one
      //: took the same fix (INBOX 114, and see its own comment). `raise()`
      //: reappends the element even when it is already last, and a DOM move
      //: invalidates layout, so every frame's first `getBoundingClientRect`
      //: (the drop target's, below) paid for a full re-layout of the board.
      if (!d._raised) {
        d3.select(this.closest(".wb-object")).raise();
        d._raised = true;
      }
      // d3.drag's dx/dy are raw screen pixels, not board-space, the
      // resize handles below already divide by the zoom scale for exactly
      // this reason; a plain drag has to as well, or a card/object moves
      // faster than the cursor when zoomed out and slower when zoomed in.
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
      // Smart alignment guides: asked for directly ("draw.io and Microsoft
      // PowerPoint have... dotted alignment rule guides"). Same Alt bypass as
      // grid-snap just above: holding it means "no snap assistance at all
      // for this drag", one concept, not two separate modifier keys to learn.
      if (!bypassSnap) {
        //: The group's own box when several things are moving, the item's when
        //: one is. Either way the delta lands on `d`, and `wbApplyBulkMove`
        //: below carries the rest of the selection by the same amount.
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
      d3.select(this.closest(".wb-object")).style("transform", wbItemTransform(d));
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
      const source = event.sourceEvent;
      if (source && wbIsMap() && WB_MAP_KINDS.has(d.kind)) {
        d._dropTarget = wbMapDropTargetAt(d, source.clientX, source.clientY);
        wbMapShowDropTarget(d._dropTarget?.id ?? null);
        //: Not over a topic: a gap among its siblings, where the layout stacks
        //: them. One topic only: a group drag stays a placement.
        d._siblingSlot = d._dropTarget || d._dragAlone || d._bulkOrigin ? null : wbMapSiblingSlotAt(d, source.clientX, source.clientY);
        wbMapShowSlotCue(d._siblingSlot);
      }
    }
    return { objDragMove, objDragStart };
  }

  function renderWbObjectsPart2() {
    async function objDragEnd(event, d) {
      if (window.currentTool === "eraser" || window.currentTool === "delete" || window.currentTool === "bucket") return;
      if (window.currentTool?.startsWith("link-")) { const r = dragEndNode.call(this, event, d); d._linkKind = null; return r; }
      //: Dropped on the delete target: put back, then deleted (INBOX 660).
      wbTrashTake(d._gesture, "object", d);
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
      if (primary) await wbMapPinOnDrag(d);
    }
    return { objDragEnd };
  }

  //: The file's surface: what other files call (L634).
  window.wbItemsDrag = { part1: renderWbObjectsPart1, part2: renderWbObjectsPart2 };
})();
