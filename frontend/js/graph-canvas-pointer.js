// Tessellate: the graph canvas, hit-testing and the pointer (graph-canvas.js and its siblings).
//
// Which node or edge is under a point, then zoom, drag, click and the pin toggle.

(() => {
  const GC = window.GraphCanvasKit;
  //: d3 listens for fingers only where an element has `ontouchstart` or a touch screen was counted as it bound: one plugged in
  //: later, or a remote session's, could not pinch or drag here (L-world-class-1018).
  Element.prototype.ontouchstart ??= null;
  const { gcDotR, GC_DRAG_THRESHOLD_PX, GC_MAX_RADIUS, GC_SLOP_PX, gcBowPoint, gcBowScratch, gcCameraStill, gcCat, gcCurvedLinks, gcHoverChanged, gcOpenTopic, gcPlateAtWorld, gcPlateTitle, gcRenameTopicInline, gcRequestDraw, gcRequestMinimapFrame, gcSetHovered, gcTab, gcTopicCore, gcTopicMembers, gcVisibleAtTime } = GC;

  // --- hit-testing ----------------------------------------------------------------

  //: A `d3.quadtree` over the node positions (§4: "Hit-testing via a quadtree,
  //: not per-node DOM events"). Rebuilt lazily: marked dirty by every draw, and
  //: actually rebuilt only when something asks what is under the pointer, which
  //: is at most once a frame and only while the pointer is over the map.
  function gcTreeIndex(s = gcTab) {
    if (s.quadtree && !s.quadtreeDirty) return s.quadtree;
    s.quadtree = d3
      .quadtree()
      .x((n) => n.x)
      .y((n) => n.y)
      .addAll(s.nodes.filter((n) => Number.isFinite(n.x) && Number.isFinite(n.y)));
    s.quadtreeDirty = false;
    return s.quadtree;
  }

  //: The node under a point given in world coordinates, or null. The search
  //: radius is generous by exactly the slop a pointer needs at the current zoom:
  //: a 4px dot at k=0.3 is a one-pixel target otherwise.
  function gcNodeAtWorld(x, y, s = gcTab, dotOnly = false) {
    if (s.tree?.solid) return s.tree.solid.noteAt(x, y);
    if (!s.nodes.length || s.bubbles) return null; //: Zoomed out to bubbles, a press is a category's (`gcBubbleAt`).
    //: Q31, L-graph-131: in the Tessellation view the cell is the note and no
    //: dot is drawn, so the whole cell answers a hover and a click. A gesture
    //: (`dotOnly`: the pan filter, the lasso) finds no note at all: cells tile
    //: the whole view, so a cell that refused the pan left only borders to drag
    //: by (the owner, 2026-11-11: "it's hard to drag pan on the tessellation view").
    if (s.tree && s.tree.tess) return dotOnly ? null : gcTess.nodeAt(x, y, s);
    const slop = GC_SLOP_PX / ((s.transform && s.transform.k) || 1);
    const found = gcTreeIndex(s).find(x, y, GC_MAX_RADIUS + slop + 8);
    return found && gcVisibleAtTime(found, s) && Math.hypot(found.x - x, found.y - y) <= gcDotR(found, s) + slop ? found : null;
  }

  //: **A finger has its own point** (L-graph-35): `d3.pointer` follows
  //: `sourceEvent` to a TouchEvent and reads its `clientX`, which a TouchEvent
  //: lacks, so the zoom filter and the drag subject found no note under a
  //: finger and a drag that began on a note panned the map. The touch itself
  //: is measured instead (a Touch has `clientX`).
  function gcWorldPoint(event, s = gcTab) {
    let src = event;
    while (src.sourceEvent) src = src.sourceEvent;
    const finger = src.changedTouches?.[0] || src.touches?.[0];
    //: **The canvas's box is read once per 120 ms, not once per pointer event**
    //: (L-graph-37: `d3.pointer` measured it every move, 73 ms of the 2,000-note
    //: hover profile at 4x, a layout read after each frame's paint).
    const now = performance.now();
    if (!s._ptrRect || now - s._ptrRectAt > 120) {
      s._ptrRect = s.canvas.getBoundingClientRect();
      s._ptrRectAt = now;
    }
    const from = finger || src;
    const point = [from.clientX - s._ptrRect.left - s.canvas.clientLeft, from.clientY - s._ptrRect.top - s.canvas.clientTop];
    const t = s.transform || d3.zoomIdentity;
    return t.invert(point);
  }

  //: The line under a point, for the hover and the link peek (the owner,
  //: 2026-10-04: "I cant click on links to see their reason in the graph??").
  //: Every relation drawn between two notes answers, not only a `link`: a
  //: thread, a similarity and a map's reference have something to say too.
  //: Linear over the edges: about 10,000 distance checks a pointer move on
  //: 1,100 lines, and an index kept in step with a moving layout would cost
  //: more. 8px either side of the line on screen at any zoom.
  const GC_PEEK_KINDS = new Set(["link", "thread", "similar", "map", "contact"]);

  //: **Lines are found by a grid, not a walk of every line** (L-graph-49: 210 ms of
  //: the 2,000-note hover profile). Each peekable line is filed in the 128-unit
  //: cells its box (ends and bow) covers; a point reads only its own cells. The
  //: grid is kept for as long as the quadtree it was built with is current, so it
  //: is rebuilt exactly when a position may have moved, and a map at rest builds it once.
  const GC_EDGE_CELL = 128;
  function gcEdgeGrid(s) {
    const tree = gcTreeIndex(s);
    if (s.edgeGrid && s.edgeGrid.tree === tree && s.edgeGrid.edges === s.edges) return s.edgeGrid;
    const cells = new Map();
    const curved = !s.tree && gcCurvedLinks(s);
    for (const edge of s.edges) {
      if (!GC_PEEK_KINDS.has(edge.kind)) continue;
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      const c = curved ? gcBowPoint(a, b, gcBowScratch, edge.lane) : a;
      //: A layout that draws its own shape (`tree.box`) says where it reaches: the matrix's squares, a timeline's arcs.
      const own = s.tree && s.tree.box ? s.tree.box(edge) : null;
      const x0 = Math.floor((own ? own[0] : Math.min(a.x, b.x, c.x)) / GC_EDGE_CELL);
      const x1 = Math.floor((own ? own[2] : Math.max(a.x, b.x, c.x)) / GC_EDGE_CELL);
      const y0 = Math.floor((own ? own[1] : Math.min(a.y, b.y, c.y)) / GC_EDGE_CELL);
      const y1 = Math.floor((own ? own[3] : Math.max(a.y, b.y, c.y)) / GC_EDGE_CELL);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const key = cx * 100003 + cy;
          const list = cells.get(key);
          if (list) list.push(edge);
          else cells.set(key, [edge]);
        }
      }
    }
    s.edgeGrid = { tree, edges: s.edges, cells, curved };
    return s.edgeGrid;
  }

  //: What the map under a point is called when no note, line or plate answers: a layout's own words, or the category rectangle's.
  function gcTitleAt(x, y, s) {
    const cloud = GC.gcGroupAt(s, x, y);
    if (cloud) return `${cloud.name}: ${nounCount(cloud.count, "note")}`;
    return s.tree && s.tree.titleAt ? s.tree.titleAt(x, y) : gcTess.titleAt(x, y, s);
  }

  function gcEdgeAtWorld(x, y, s = gcTab) {
    if (s.tree?.solid) return s.tree.solid.edgeAt(x, y);
    if (s.bubbles) return null;
    const tolerance = 8 / ((s.transform && s.transform.k) || 1);
    let best = null;
    let bestDistance = tolerance;
    const { cells, curved } = gcEdgeGrid(s);
    const seen = new Set();
    const cx0 = Math.floor((x - tolerance) / GC_EDGE_CELL);
    const cx1 = Math.floor((x + tolerance) / GC_EDGE_CELL);
    const cy0 = Math.floor((y - tolerance) / GC_EDGE_CELL);
    const cy1 = Math.floor((y + tolerance) / GC_EDGE_CELL);
    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cy = cy0; cy <= cy1; cy++) {
        for (const edge of cells.get(cx * 100003 + cy) || []) {
          if (seen.has(edge)) continue;
          seen.add(edge);
          if (GC.gcInRibbon(s, edge)) continue;
          const distance = gcEdgeDistance(edge, x, y, tolerance, curved, s);
          if (distance < bestDistance) {
            bestDistance = distance;
            best = edge;
          }
        }
      }
    }
    return best;
  }

  function gcEdgeDistance(edge, x, y, tolerance, curved, s) {
    const a = edge.source;
    const b = edge.target;
    //: The layout's own shape measures itself (`tree.dist`, graph-matrix.js and its siblings).
    if (s.tree && s.tree.dist) return gcVisibleAtTime(a, s) && gcVisibleAtTime(b, s) ? s.tree.dist(edge, x, y) : Infinity;
    //: A line whose box (its ends, and the bow a curve stays inside) is out of
    //: reach is passed over before any distance is measured.
    const c = curved ? gcBowPoint(a, b, gcBowScratch, edge.lane) : a;
    if (
      x < Math.min(a.x, b.x, c.x) - tolerance ||
      x > Math.max(a.x, b.x, c.x) + tolerance ||
      y < Math.min(a.y, b.y, c.y) - tolerance ||
      y > Math.max(a.y, b.y, c.y) + tolerance
    ) {
      return Infinity;
    }
    if (!gcVisibleAtTime(a, s) || !gcVisibleAtTime(b, s)) return Infinity;
    if (curved) {
      //: Sampled along the curve it is drawn as: eight steps are a pixel or
      //: two of error on a 150px line, well inside the tolerance.
      let distance = Infinity;
      for (let i = 0; i <= 8; i++) {
        const u = i / 8;
        const px = (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * c.x + u * u * b.x;
        const py = (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * c.y + u * u * b.y;
        distance = Math.min(distance, Math.hypot(px - x, py - y));
      }
      return distance;
    }
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const lengthSq = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / lengthSq));
    return Math.hypot(a.x + t * dx - x, a.y + t * dy - y);
  }

  // --- pointer, zoom and drag -----------------------------------------------------


  function gcWireInteraction(s = gcTab) {
    if (s.wired || !s.canvas) return;
    s.wired = true;
    const selection = d3.select(s.canvas);

    const zoom = gcMakeZoom(s);
    selection.call(zoom).on("dblclick.zoom", null);
    //: A middle press that keeps its default starts the page's autoscroll
    //: (Windows) before the first move; its release is a paste on Linux. The
    //: board refuses both the same way (`initWhiteboard`).
    //: Capture, because d3-zoom's own mousedown listener stops the event.
    s.canvas.addEventListener("mousedown", (event) => {
      if (event.button === 1) event.preventDefault();
    }, true);
    s.canvas.addEventListener("auxclick", (event) => {
      if (event.button === 1) event.preventDefault();
    }, true);

    // The rest of the app drives zoom through `graphSvg`/`graphZoom`, the
    // +/-/fit buttons, the keyboard, the minimap, saved views, `fitGraphToView`.
    // Pointing those two at the canvas is what makes every one of them keep
    // working without a line of change: `d3.zoom` does not care what element it
    // is attached to, and `d3.zoomTransform` reads the transform off the node.
    //: Only the tab publishes them. A pane keeps its camera on its own surface,
    //: so the zoom strip and the minimap go on driving the tab while a pane is
    //: open beside a note.
    s.svg = selection;
    s.zoom = zoom;
    if (s.size === "full") {
      graphSvg = selection;
      graphZoom = zoom;
    }

    selection.call(gcMakeDrag(s));
    gcWirePointer(s);
    gcWireClicks(s);
    //: The lasso, the right-click menu and the selection dock all read elements
    //: that exist once, on the Graph tab. A pane wires none of them.
    if (s.size === "full") {
      GC.gcWireLasso(s);
      GC.gcWireNodeMenu(s);
      GC.gcWireSelectionDock(s);
    }
  }

  //: **The zoom buttons say when there is no further** (L-graph-47). `aria-disabled`,
  //: not `disabled`: a button that goes disabled under the focus drops the focus.
  const GC_ZOOM_RANGE = [0.05, 5];
  function gcZoomLimits(k, floor) {
    for (const [id, atLimit] of [["graph-zoom-out", k <= floor * 1.001], ["graph-zoom-in", k >= GC_ZOOM_RANGE[1] * 0.999]]) {
      const button = document.getElementById(id);
      if (button && button.getAttribute("aria-disabled") !== String(atLimit)) button.setAttribute("aria-disabled", String(atLimit));
    }
  }

  //: **A Matrix is a table, so the wheel moves its rows** (L-graph-10100), Shift or a sideways wheel its columns; with Ctrl
  //: (a trackpad's pinch) it zooms as on every map. True when it was taken.
  function gcWheelScrolls(event, s) {
    if (!s.tree?.scroll || event.ctrlKey || event.metaKey) return false;
    event.preventDefault();
    const unit = [1, 20, s.dims.h * 0.8][event.deltaMode] || 1;
    const [dx, dy] = event.shiftKey && !event.deltaX ? [event.deltaY, 0] : [event.deltaX, event.deltaY];
    s.tree.scroll(s, dx * unit, dy * unit);
    s.tree.pointAt(s, ...gcWorldPoint(event, s));
    return true;
  }

  function gcMakeZoom(s) {
    return d3
      .zoom()
      .scaleExtent(GC_ZOOM_RANGE)
      //: The default extent reads `clientWidth` on every gesture's first use: a forced layout (30ms on 2,000 notes).
      .extent(() => [[0, 0], [s.dims.w, s.dims.h]])
      .wheelDelta(zoomWheelDelta)
      //: A press that wobbles under the drag threshold is still a click: a
      //: Tessellation cell pans from anywhere now, and d3's default of 0px ate
      //: the click of any hand that moved a pixel.
      .clickDistance(GC_DRAG_THRESHOLD_PX)
      // A drag that starts on a node moves the node; anywhere else pans. Without
      // this filter d3-zoom claims the gesture first and a node can never be
      // picked up.
      .filter((event) => {
        //: The Galaxy and the Brain turn under the pointer (graph-3d.js). Their wheel is taken here, by the zoom's own
        //: listener: a second non-passive one on the canvas held up every scroll (L-general-523).
        if (s.tree?.solid) {
          if (event.type === "wheel") {
            event.preventDefault();
            const box = s.canvas.getBoundingClientRect();
            s.tree.solid.zoomBy(2 ** zoomWheelDelta(event), [event.clientX - box.left, event.clientY - box.top], false);
          }
          return false;
        }
        if (event.type === "wheel") {
          if (gcWheelScrolls(event, s)) return false;
          if (!s.panning) GC.gcZoomFloor(s);
          return true;
        }
        //: **The wheel pressed down pans from anywhere, over a node too** (B37:
        //: "pressing down the scroll wheel and dragging sometimes glitches a
        //: little initially"). Only the primary button was let through, so a
        //: middle drag moved the camera 1.8px of 93 and the press kept its
        //: default (Windows' autoscroll circle, below). The node drag declines
        //: any button but the primary on its own.
        if (event.button === 1) return true;
        if (event.button) return false;
        // Shift and drag on empty map is the lasso, not a pan.
        if (event.shiftKey) return false;
        //: Two fingers are a pinch wherever they land (L-graph-35: a finger now finds the note under it).
        if (event.touches?.length > 1) {
          GC.gcZoomFloor(s);
          return true;
        }
        const [x, y] = gcWorldPoint(event, s);
        //: Nor a topic's name plate in the force layout: that is its handle.
        return !gcNodeAtWorld(x, y, s, true) && !(s.layoutKind === "force" && gcPlateAtWorld(x, y, s));
      })
      .on("start", (event) => {
        s.panning = true;
        //: The wheel is the pointer taking over, as a press is: the keyboard's note let go keeps no name lit.
        if (event.sourceEvent && s === gcTab) clearGraphKeyboardFocus();
        gcSetHovered(s, null);
        gcRequestDraw(s, true);
      })
      .on("zoom", (event) => {
        //: **A touch lasso is refused here rather than in `.filter`.** The
        //: filter runs once, at the start of the gesture, and a hold that arms
        //: the lasso (`gcArmTouchLasso`) happens 500ms *inside* a gesture
        //: d3-zoom has already claimed as a one-finger pan: by the time the
        //: lasso exists there is nothing left to filter. So the pan is thrown
        //: away while a lasso is being drawn, and d3's own stored transform is
        //: pinned back to what is on screen so the refusal cannot accumulate:
        //: every later move is measured from where the map actually is, and
        //: lifting the finger leaves the camera exactly where the hold found
        //: it. `__zoom` is the property `d3.zoomTransform` reads.
        if (s.lasso) {
          s.canvas.__zoom = s.transform;
          return;
        }
        // `sourceEvent` is set for a real gesture and null for a programmatic
        // transform, which is how "the user went to look at something" is told
        // apart from "the renderer framed the map".
        //: A gesture also cancels a pending fit balance (`gcBalanceFit`): the
        //: user has taken the camera, a late correction would yank it back.
        if (event.sourceEvent) {
          s.userZoomed = true;
          s.fitCheck = 0;
        }
        s.transform = event.transform;
        if (s.size === "full") gcZoomLimits(event.transform.k, event.target.scaleExtent()[0]);
        //: The camera alone moved: the frame is the scene, moved (`gcDrawComposed`).
        s.cameraAt = performance.now();
        //: **A glide's sub-pixel steps are not drawn** (INBOX 1519): an eased
        //: fit spends a tenth of its frames at each end moving the map under half
        //: a pixel. The "end" event draws wherever the camera came to rest.
        if (!event.sourceEvent && gcCameraStill(s)) {
          s.minimapQueued = s.size === "full";
          return;
        }
        gcRequestMinimapFrame(s);
      })
      .on("end", () => {
        s.panning = false;
        gcRequestDraw(s, true);
        GC.gcKeyRest(s);
      });
  }

  function gcMakeDrag(s) {
    return d3
        .drag()
        // **The canvas, not its parent.** d3-drag's default container is
        // `this.parentNode`, so without this the pointer would be measured
        // against `#graph-box` while the subject's coordinates are measured
        // against the canvas: an offset that is zero today and stops being zero
        // the moment anything is laid out above the canvas inside the box.
        .container(() => s.canvas)
        //: d3's own rule, and never a second finger: that one is the pinch's.
        .filter((event) => !event.ctrlKey && !event.button && !(event.touches?.length > 1))
        .subject((event) => {
          //: **Nothing is dragged in a computed layout.** A tree, a ring or an
          //: arc *is* its shape, and a node pulled out of it makes the picture
          //: a lie; the position also comes back on the next relayout, so the
          //: gesture would not even hold. A null subject means d3-drag declines
          //: the gesture and the zoom behaviour keeps the pointer, so panning
          //: still works where a drag used to start.
          if (s.layoutKind !== "force") return null;
          const [x, y] = gcWorldPoint(event, s);
          const node = gcNodeAtWorld(x, y, s);
          //: A topic's name plate is its handle (the owner, 2026-10-10: "I
          //: want to be able to drag whole topics around on the graph"): the
          //: drag takes the topic's most linked note and carries the rest.
          const topic = node ? null : gcPlateAtWorld(x, y, s);
          const held = node || (topic && gcTopicCore(topic, s));
          if (!held) return null;
          const [sx, sy] = (s.transform || d3.zoomIdentity).apply([held.x, held.y]);
          return { node: held, topic, x: sx, y: sy };
        })
        //: **A press is not a drag until it has moved** (INBOX 587, the owner:
        //: "when I click nodes on the graph, it moves the graph slightly??").
        //: d3-drag says `start` on the press itself, and the press used to pin
        //: the node, freeze the map but its neighbours and tell the worker a
        //: drag had begun, which reheats the simulation: every click on a note
        //: set its neighbours moving and the layout drifted a little each time.
        //: Now `start` only remembers the press; the drag begins once the
        //: pointer is `GC_DRAG_THRESHOLD_PX` from it (`gcDragBegin`, with the
        //: press's own event, so the node is taken from where it was), and a
        //: press that never travels is a click, which tells the worker nothing.
        .on("start", (event) => {
          event.subject.pressed = event;
        })
        .on("drag", (event) => {
          const pressed = event.subject.pressed;
          if (pressed) {
            if (Math.hypot(event.x - pressed.x, event.y - pressed.y) < GC_DRAG_THRESHOLD_PX) return;
            event.subject.pressed = null;
            gcDragBegin(pressed, s);
          }
          gcDragMove(event, s);
        })
        .on("end", (event) => {
          if (event.subject.pressed) {
            event.subject.pressed = null;
            //: A click. `holdFired` is a long press that opened the node's menu
            //: (see `gcDragEnd`).
            if (s.holdFired) {
              // a hold opened the node's menu: nothing more
            } else if (event.subject.topic) gcOpenTopic(event.subject.topic);
            else GC.gcClickNode(event.sourceEvent, event.subject.node, s);
            gcRequestDraw(s);
            return;
          }
          gcDragEnd(event, s);
        });
  }

  function gcDragBegin(event, s) {
    const node = event.subject.node;
    s.dragNode = node;
    node._dragStartX = node.x;
    node._dragStartY = node.y;
    node._wasPinned = node.fx != null;
    //: **Shift is what pins.** INBOX 96, the owner: "my original annoyance
    //: was that I'd try to drag a node or cluster around and it would just
    //: snap back ... but I move a node a little and then I have to unpin
    //: it and there's got to be a better way." Both halves of that are one
    //: rule: a plain drag places a node and lets the map settle around it,
    //: an explicit pin holds it against the simulation for good. Read at
    //: `start` rather than at `end` because the modifier is part of the
    //: gesture the reader began, and a Shift pressed or released mid-drag
    //: would otherwise change what the gesture meant halfway through.
    node._dragShift = Boolean(event.sourceEvent && event.sourceEvent.shiftKey);
    //: **Alt is what links** (audit 1029 G15: a plain drag onto another note
    //: opened "How are these connected?"). Shift already pins, so the link
    //: takes the other modifier, read here for the same reason.
    node._dragAlt = Boolean(event.sourceEvent && event.sourceEvent.altKey);
    //: A topic moved by its name stays where it is put, as a group: a
    //: released group would drift back into the layout one note at a time.
    s.dragTopic = event.subject.topic || null;
    if (s.dragTopic) node._dragShift = true;
    const [wx, wy] = (s.transform || d3.zoomIdentity).invert([event.x, event.y]);
    node.fx = wx;
    node.fy = wy;
    GC.gcPost({ type: "drag", phase: "start", id: node.id, x: wx, y: wy }, s);
    //: **A lasso selection moves as one** (GRAPH_PLAN, "Decision changed,
    //: 2026-09-09", its one open line: "a dragged cluster moving together
    //: the same way"). Grabbing a note that is part of a selection of two
    //: or more carries the rest at their offsets from it, each under the
    //: same rule as the note in hand: a plain drag places, Shift pins, and
    //: a note that was pinned stays pinned at its new place. A note outside
    //: the selection drags alone, as it always has.
    const carriedNodes = s.dragTopic
      ? gcTopicMembers(s.dragTopic, s)
      : s.selected.has(node.id) && s.selected.size > 1
        ? GC.gcSelectedNodes(s)
        : null;
    s.dragGroup =
      carriedNodes
        ? carriedNodes
            .filter((other) => other !== node && !other.isGroup)
            .map((other) => ({
              node: other,
              dx: other.x - node.x,
              dy: other.y - node.y,
              startX: other.x,
              startY: other.y,
              wasPinned: other.fx != null,
            }))
        : [];
    for (const mate of s.dragGroup) {
      mate.node.fx = wx + mate.dx;
      mate.node.fy = wy + mate.dy;
      GC.gcPost({ type: "drag", phase: "start", id: mate.node.id, x: mate.node.fx, y: mate.node.fy }, s);
    }
    // **Everything holds still except this note's own neighbours.**
    //
    // Two rules were in conflict here and both are real. The SVG renderer
    // froze the entire map for the length of a drag, because drag-to-link
    // asks you to aim at a note and aiming at a moving target is not a
    // gesture: that was a direct report. But GRAPH_PLAN.md §3 asks for
    // the opposite thing, and it is the whole point of this phase:
    // "dragging feels physical (the neighbours follow and the rest
    // settles)". Freezing everything makes a drag a pointer-follow with a
    // simulation running behind it that cannot move anything.
    //
    // Freezing everything *except the direct neighbourhood* satisfies both:
    // the notes attached to the one in your hand come along, which is the
    // physicality, and every other note on the map holds the position you
    // are aiming at, which is the gesture.
    const following = s.adj.get(node.id) || new Set();
    const carried = new Set(s.dragGroup.map((mate) => mate.node.id));
    GC.gcPost({
      type: "freeze",
      ids: s.nodes
        .filter((n) => n !== node && n.fx == null && !following.has(n.id) && !carried.has(n.id))
        .map((n) => n.id),
    }, s);
  }

  function gcDragMove(event, s) {
    const node = event.subject.node;
    const [wx, wy] = (s.transform || d3.zoomIdentity).invert([event.x, event.y]);
    node.fx = wx;
    node.fy = wy;
    node.x = wx;
    node.y = wy;
    s.quadtreeDirty = true;
    GC.gcPost({ type: "drag", phase: "move", id: node.id, x: wx, y: wy }, s);
    for (const mate of s.dragGroup) {
      mate.node.fx = mate.node.x = wx + mate.dx;
      mate.node.fy = mate.node.y = wy + mate.dy;
      GC.gcPost({ type: "drag", phase: "move", id: mate.node.id, x: mate.node.fx, y: mate.node.fy }, s);
    }
    s.dropTarget = GC.gcDropTargetFor(s, node, { x: wx, y: wy });
    gcRequestDraw(s);
  }

  function gcDragEnd(event, s) {
    const node = event.subject.node;
    s.dragNode = s.dragStill = null;
    const over = s.dropTarget;
    s.dropTarget = null;
    const movedFar =
      Math.abs(node.x - node._dragStartX) > 2 || Math.abs(node.y - node._dragStartY) > 2;
    //: A plain drag places the node and releases it: the worker's own
    //: `keep: false` path clears `fx`/`fy` and lets `alphaTarget(0)`
    //: decay, so the node settles from where it was dropped with its
    //: neighbours rather than snapping back to where it came from. That
    //: decay is the "better way" the report asks for, and it was already
    //: written; what was wrong is that a moved node never reached it,
    //: because any drag over 2px counted as a pin.
    //:
    //: A zero-distance drag is still a click and pins nothing, and a node
    //: that was already pinned stays pinned at its new place: dragging a
    //: pinned node is a reposition, not a request to release it.
    const keep = node._dragShift || node._wasPinned;
    GC.gcPost({ type: "drag", phase: "end", id: node.id, keep }, s);
    const pins = [];
    const steps = [];
    for (const mate of s.dragGroup) {
      const mateKeeps = node._dragShift || mate.wasPinned;
      GC.gcPost({ type: "drag", phase: "end", id: mate.node.id, keep: mateKeeps }, s);
      const mateMoved =
        Math.abs(mate.node.x - mate.startX) > 2 || Math.abs(mate.node.y - mate.startY) > 2;
      if (!mateKeeps) {
        mate.node.fx = null;
        mate.node.fy = null;
      } else if (mateMoved) {
        //: The same "only a real pin is written down" rule as the note in
        //: hand, below.
        mate.node.graph_pin_x = mate.node.fx;
        mate.node.graph_pin_y = mate.node.fy;
        pins.push({ id: mate.node.id, x: mate.node.fx, y: mate.node.fy });
        steps.push({ id: mate.node.id, before: mate.wasPinned ? { x: mate.startX, y: mate.startY } : null, after: { x: mate.node.fx, y: mate.node.fy } });
      }
    }
    //: One write for the carried notes (`PUT /graph/pins`): a topic of forty
    //: was forty requests.
    const savePins = () => apiJson("/graph/pins", { method: "PUT", body: JSON.stringify({ pins }) })
      .catch(() => toast("The moved notes were not pinned where you left them.", true, { action: ["Try again", savePins] }));
    s.dragGroup = [];
    const wasTopic = s.dragTopic;
    s.dragTopic = null;
    GC.gcPost({ type: "thaw" }, s);
    if (!keep) {
      node.fx = null;
      node.fy = null;
    }
    if (over && movedFar) {
      linkByDrop(node, over);
    } else if (!movedFar && !s.holdFired) {
      //: **A hold is not a tap that took a while.** In a force layout a
      //: click on a node *is* a zero-distance drag, and this is where it
      //: is turned into one, so a long press that opened the node's menu
      //: ended here as well and opened that node's panel underneath it:
      //: measured at 390, the menu was still on screen with the panel in
      //: front of it holding the focus. `holdFired` is set by the hold
      //: and cleared by the next press on the canvas
      //: (`gcWireNodeMenu`), so it says "this gesture was a hold" and
      //: nothing about the one after it.
      if (wasTopic) gcOpenTopic(wasTopic);
      else GC.gcClickNode(event.sourceEvent, node, s);
    } else if (!node.isGroup && keep) {
      //: Only a real pin is written down. A placement that the simulation
      //: is free to relax has no position worth surviving a reload, and
      //: saving one was what made every small nudge into a pin the reader
      //: then had to find and undo.
      node.graph_pin_x = node.fx;
      node.graph_pin_y = node.fy;
      //: A topic carried by its core note is one write with its mates
      //: (ledger 931: it was the group's PUT plus this one).
      steps.push({
        id: node.id,
        before: node._wasPinned ? { x: node._dragStartX, y: node._dragStartY } : null,
        after: { x: node.fx, y: node.fy },
      });
      if (pins.length) pins.push({ id: node.id, x: node.fx, y: node.fy });
      else graphPinSave(node.id, node.graph_pin_x, node.graph_pin_y).catch((error) => {
        //: The placement holds in memory; a failed save loses it at the next reload, so it is said (L-graph-48).
        toast(voiceLine("failed", "keep that note's place", error.message), true);
      });
    }
    if (steps.length) graphPinStep(steps.length === 1 ? "Moved a pinned note" : `Moved ${steps.length} pinned notes`, steps);
    if (pins.length) savePins();
    gcRequestDraw(s);
  }

  //: The pointer over the canvas: what is under it is hovered, titled and ringed.
  function gcWirePointer(s) {
    //: **One hover test a frame** (L-graph-37): a pointer reports up to four moves a frame and only
    //: the last can be seen, so the move is kept and read once, in the next frame (`afterFrames`,
    //: the shared frame helper, not a loop of its own).
    s.canvas.addEventListener("pointermove", (event) => {
      if (s.panning || s.dragNode) return;
      const queued = s.pointerMove;
      s.pointerMove = event;
      if (!queued) afterFrames(() => (s.bubbles ? GC.gcBubbleHover : gcPointerHover)(s), 1);
    });
    s.canvas.addEventListener("pointerleave", () => {
      s.pointerMove = null;
      if (s.tree?.pointAt?.(s, NaN, NaN)) gcRequestDraw(s);
      if (s.hoveredId == null && !s.hoverEdge && !s.hoverPlate && s.hoverCat == null) return;
      if (s.hoverCat != null) s.hoverCat = null;
      gcSetHovered(s, null);
      gcHoverChanged(null, s);
      s.hoverEdge = null;
      s.hoverPlate = null;
      s.canvas.classList.remove("graph-edge-hover", "graph-plate-hover", "graph-cat-hover");
      s.canvas.title = "";
      gcRequestDraw(s, true);
    });
  }

  const gcEdgeTitle = (edge, s) => (s.tree?.pointAt ? "" : edge.why) || (s.tree?.edgeTitle ? s.tree.edgeTitle(edge) : "Click to see this connection");

  //: The note under a move or a press. A Matrix lights the row and column there too, and a note's name answers as its dot.
  function gcPointedNote(x, y, s) {
    if (s.tree?.pointAt?.(s, x, y)) gcRequestDraw(s);
    if (s.tree?.crowded?.(s)) return null;
    return gcNodeAtWorld(x, y, s) || s.tree?.noteAt?.(s, x, y) || null;
  }

  //: The pointer's last move this frame: what is under it is hovered, titled and ringed. A move that
  //: keeps the same note, line, plate and band under it changes nothing and draws nothing.
  function gcPointerHover(s) {
    const event = s.pointerMove;
    s.pointerMove = null;
    if (!event || s.panning || s.dragNode) return;
    const [x, y] = gcWorldPoint(event, s);
    const node = gcPointedNote(x, y, s);
    const id = node ? node.id : null;
    //: A line answers the pointer only where no note does, and only on the
    //: tab, whose click opens the peek (`openGraphLinkPeek`, graph.js).
    const edge = !node && s.size === "full" ? gcEdgeAtWorld(x, y, s) : null;
    //: A topic's name plate says what it does (the owner could not find how
    //: to rename one): the hand cursor, and the two gestures on its title.
    const plate = !node && !edge && s.size === "full" ? gcPlateAtWorld(x, y, s) : null;
    if (plate !== s.hoverPlate) {
      s.hoverPlate = plate;
      s.canvas.classList.toggle("graph-plate-hover", Boolean(plate) && s.layoutKind === "force");
      if (!node && !edge) s.canvas.title = gcPlateTitle(plate, s);
    }
    //: Q31: a category's rectangle names itself in a title tooltip; its header
    //: band is a target (INBOX 1744): the hand cursor, a rim, and what it does.
    const band = !node && !edge && !plate ? gcCat.at(x, y, s) : null;
    const group = node && node.isGroup && node.id !== "root" ? node.category : null;
    const hoverCat = band ? band.category : group;
    if (hoverCat !== (s.hoverCat ?? null)) {
      s.hoverCat = hoverCat;
      s.canvas.classList.toggle("graph-cat-hover", hoverCat != null);
      gcRequestDraw(s, true);
    }
    if (!node && !edge && !plate && s.tree && (s.tree.treemap || s.tree.titleAt)) {
      const title = gcTitleAt(x, y, s) + (band ? ". Click selects, double-click frames" : "");
      if (s.canvas.title !== title) s.canvas.title = title;
    }
    if (id !== s.hoveredId || edge !== s.hoverEdge) {
      if (id !== s.hoveredId) {
        gcSetHovered(s, id);
        gcHoverChanged(id, s);
      }
      s.hoverEdge = edge;
      s.canvas.classList.toggle("graph-edge-hover", Boolean(edge));
      // The native tooltip the SVG renderer got from a `<title>` child. A
      // canvas has no children, so the canvas itself carries whichever one
      // applies.
      //: On the tab a note answers with its hover card (`gcHoverCardFrame`),
      //: so the native tooltip is only the pane's.
      s.canvas.title = node ? (s.size === "full" ? "" : GC.gcTooltip(node, s)) : edge ? gcEdgeTitle(edge, s) : plate ? gcPlateTitle(plate, s) : gcTitleAt(x, y, s) + (band ? ". Click selects, double-click frames" : "");
      gcRequestDraw(s, true);
    }
  }

  //: A click and a double click on the canvas, by what is under the pointer.
  function gcWireClicks(s) {
    s.canvas.addEventListener("click", (event) => {
      const [x, y] = gcWorldPoint(event, s);
      const hit = gcPointedNote(x, y, s);
      if (hit) {
        //: **A node is clicked here in every layout but force.** Reported:
        //: "the note node popups dont show on any of the graph views when I
        //: click on a node except for the force view." In a force layout a
        //: click on a node is a zero-distance drag, and d3-drag's `end`
        //: turns it into one (`gcClickNode`), which is why this used to
        //: return. But a computed layout has no drag at all: `subject()`
        //: deliberately returns null for tree, radial and arc so a node
        //: cannot be pulled out of a shape that *is* the meaning, and with
        //: no drag there is no `end` and nothing ever opened the popup.
        //: The click event is the only thing those three layouts get, so it
        //: is where their click lives.
        if (s.layoutKind === "force" || s.holdFired) return;
        GC.gcClickNode(event, hit, s);
        return;
      }
      //: The link panel, the node popup and the new-note form are the Graph
      //: tab's, and all three are placed against `#graph-box`. A pane that
      //: opened one would put it over a map on another tab.
      if (s.size !== "full") return;
      const bubble = GC.gcBubbleAt(x, y, s);
      if (bubble) {
        GC.gcBubbleOpen(bubble, s);
        return;
      }
      const band = gcCat.at(x, y, s);
      if (band) {
        gcCat.select(band.category, s, event.shiftKey);
        return;
      }
      //: In force a plate's click is the drag's (`gcOpenTopic` at its end).
      const plate = s.layoutKind === "force" ? null : gcPlateAtWorld(x, y, s);
      if (plate) {
        gcOpenTopic(plate);
        return;
      }
      const route = GC.gcTraceRouteAt(x, y, s);
      if (route >= 0) {
        selectTraceRoute(route);
        return;
      }
      const edge = gcEdgeAtWorld(x, y, s);
      if (edge) {
        openGraphLinkPeek(edge, event, s.nodes);
        return;
      }
      closeGraphLinkPeek();
      closeGraphPopup();
      closeGraphNewNote();
      GC.gcShowOnly(s.tree?.opens?.(s, x, y));
    });

    s.canvas.addEventListener("dblclick", (event) => {
      const [x, y] = gcWorldPoint(event, s);
      const node = gcNodeAtWorld(x, y, s);
      const band = node ? null : gcCat.at(x, y, s);
      if (band) {
        gcCat.frame(band, s);
        return;
      }
      const plate = node || s.size !== "full" ? null : gcPlateAtWorld(x, y, s);
      if (plate) {
        gcRenameTopicInline(plate);
        return;
      }
      if (!node) {
        // Grow the map: double-click empty space to add a note right there.
        //: The tab only, same reason as the click above: the form is placed
        //: against the tab's own box.
        if (s.size === "full" && !window.graphPeople?.on) openGraphNewNote(event);
        return;
      }
      //: A double click in a computed layout used to clear that one node's
      //: `fx`/`fy` and hand it to the force simulation, which then re-solved
      //: from there and pulled the rest of the tree apart with it: reported as
      //: "I test double clicked on a node and it broke them all out of
      //: position". There is no pin to toggle where every position is computed.
      if (s.layoutKind !== "force") return;
      gcTogglePin(node, s);
      announce(node.fx != null ? "Pinned. Double-click again to unpin." : "Unpinned.");
    });
  }

  function gcTogglePin(node, s = gcTab) {
    const wasPinned = node.fx != null;
    if (wasPinned) {
      node.fx = null;
      node.fy = null;
      GC.gcPost({ type: "unpin", id: node.id }, s);
    } else {
      node.fx = node.x;
      node.fy = node.y;
      GC.gcPost({ type: "pin", id: node.id, x: node.x, y: node.y }, s);
    }
    gcRequestDraw(s);
    if (node.isGroup) return;
    node.graph_pin_x = wasPinned ? null : node.fx;
    node.graph_pin_y = wasPinned ? null : node.fy;
    graphPinStep(wasPinned ? "Unpinned a note" : "Pinned a note", [{
      id: node.id,
      before: wasPinned ? { x: node.x, y: node.y } : null,
      after: node.graph_pin_x == null ? null : { x: node.graph_pin_x, y: node.graph_pin_y },
    }]);
    //: A refused pin looked pinned and was gone after a reload (L-graph-48): it is said.
    graphPinSave(node.id, node.graph_pin_x, node.graph_pin_y).catch((error) => {
      toast(voiceLine("failed", wasPinned ? "unpin that note" : "pin that note", error.message), true);
    });
  }

  Object.assign(GC, { GC_PEEK_KINDS, gcEdgeAtWorld, gcEdgeGrid, gcNodeAtWorld, gcTogglePin, gcWireInteraction, gcWorldPoint, gcZoomLimits });
  Object.assign(window, { gcTogglePin });
})();
