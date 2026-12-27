// Tessellate: the graph canvas, fit and motion (graph-canvas.js and its siblings).
//
// Fitting the view around the panels, the tween from the prior layout, the fades and
// glides, cooling, and the one draw request that schedules a frame.

(() => {
  const GC = window.GraphCanvasKit;
  const { GC_DIM_ALPHA, gcBowPoint, gcCurvedLinks, gcStill, gcTab, gcTreeFrameNodes } = GC;

  //: Lives here, not with the overlays: this file and the frame load before them and read it from the kit.
  //: **One edge, one path** (the owner: "trace or similarity links dont follow the link types"). Every
  //: line stroked for an edge adds its segment here, so straight, curved and organic match by construction.
  //: `path` is a Path2D or a context, `curved` is `gcCurvedLinks(s) && !s.tree`, `trim(node, toward)` pulls
  //: an end in (the hover line's rim), `out` is the draw loop's scratch point; returns the bow or null.
  function gcEdgePath(path, a, b, curved, side = null, trim = null, out = null) {
    const bow = curved ? gcBowPoint(a, b, out, side) : null;
    const from = trim ? trim(a, bow || b) : a;
    const to = trim ? trim(b, bow || a) : b;
    path.moveTo(from.x, from.y);
    if (bow) path.quadraticCurveTo(bow.x, bow.y, to.x, to.y);
    else path.lineTo(to.x, to.y);
    return bow;
  }

  const GC_HOVER_GROW = 3;         // half the gap from a core to its own halo

  //: The dots' own extent, in world units.
  function gcDotsBox(dots) {
    const box = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity };
    for (const { x, y, r = 6 } of dots) {
      const reach = r || 6;
      box.minX = Math.min(box.minX, x - reach);
      box.maxX = Math.max(box.maxX, x + reach);
      box.minY = Math.min(box.minY, y - reach);
      box.maxY = Math.max(box.maxY, y + reach);
    }
    return box;
  }

  //: How far the names and plates reach past the dots, in screen pixels: constant under a zoom.
  function gcOverhang(dots, names, k) {
    const past = { left: 0, right: 0, top: 0, bottom: 0 };
    for (const name of names) {
      past.left = Math.max(past.left, (dots.minX - name.left) * k);
      past.right = Math.max(past.right, (name.right - dots.maxX) * k);
      past.top = Math.max(past.top, (dots.minY - name.top) * k);
      past.bottom = Math.max(past.bottom, (name.bottom - dots.maxY) * k);
    }
    return past;
  }

  //: **The last look leaves a map that still stands clear alone** (the owner, 2026-12-23: opening "zooms out a little and
  //: goes back"): 75 notes at 1366x768 opened 0.743, 0.765, then 0.709 when the layout came to rest, two of the three for
  //: a name a few pixels into the band. Half the band is slack; past it the map is framed again.
  function gcStands(box, over, insets, { transform: t, dims, fitRoom = 0 }, passes, k) {
    if (passes || !insets || k >= t.k * 1.04) return false;
    const slack = fitRoom / 2;
    return t.applyX(box.minX) - over.left >= insets.left - slack && dims.w - t.applyX(box.maxX) - over.right >= insets.right - slack
      && t.applyY(box.minY) - over.top >= insets.top - slack && dims.h - t.applyY(box.maxY) - over.bottom >= insets.bottom - slack;
  }

  //: **A fit is balanced on what was drawn** (the owner, 2026-10-10, two
  //: screenshots: "this is my graph's fitted view and it is a bit off",
  //: "thats more fitted"). `fitGraphToView` pads every dot by the same 34
  //: world units for a label that only some dots get, and only under them, so
  //: the fitted map sat high or low and off to a side: measured on 60 notes at
  //: 1440x900, margins left 318, right 351, top 96, bottom 80. After a fit
  //: lands, the next frame's dots, placed names and topic plates are measured
  //: on screen and the camera is set once so the drawing is centred with the
  //: fit's own margin on the axis that limits it. The names keep their screen
  //: size whatever the zoom, so the scale is solved with their overhang held
  //: fixed rather than scaled with the dots.
  //: `passes` more are allowed after this one: a new zoom places a different
  //: set of names, so a second look settles what the first changed.
  //: How far the middle of the drawing would move on screen, in px, from the view `t` to the view `to`.
  function gcOffMiddle(to, t, box) {
    const [midX, midY] = [(box.minX + box.maxX) / 2, (box.minY + box.maxY) / 2];
    return Math.hypot(to.x - t.x + midX * (to.k - t.k), to.y - t.y + midY * (to.k - t.k));
  }

  //: Within a pixel and a percent is already balanced: no motion for nothing. After one fit, so is a map a little small
  //: for its frame, unless it is off its middle by more than a dot's width: a Radial rested 40 px left.
  function gcNearFrame(to, t, box, settled) {
    if (Math.abs(to.k / t.k - 1) < 0.01 && Math.abs(to.x - t.x) < 1.5 && Math.abs(to.y - t.y) < 1.5) return true;
    return Boolean(settled) && to.k >= t.k && to.k < t.k * 1.04 && gcOffMiddle(to, t, box) < 16;
  }

  function gcBalanceFit(s, placed, passes = 0) {
    //: Not gated on `userZoomed`: the Fit button is pressed after a pan, and
    //: a gesture after the fit clears `fitCheck` instead (the zoom handler).
    //: Nor while the warm-up plays (`gcFrameIntro`): the drawn notes are on
    //: their way to the frame, not in it.
    if (s.size !== "full" || !s.nodes.length || !s.svg || !s.zoom || s.intro || s.fitPart) return;
    const t = s.transform;
    const W = s.dims.w;
    const H = s.dims.h;
    //: **A tree-kind layout's dots are where they are going** (`_toX`; L-graph-94): `x` is the old place until
    //: the glide ends, so a fit run first measured the previous layout and zoomed the new one to 1.23.
    const at = (node) => (s.tree && node._toX !== undefined ? { x: node._toX, y: node._toY, r: node.r } : node);
    const shown = s.nodes.filter((n) => Number.isFinite(at(n).x) && Number.isFinite(at(n).y) && GC.gcVisibleAtTime(n, s)).map(at);
    if (!shown.length) return;
    const box = gcDotsBox(shown);
    const over = gcOverhang(box, [...(placed || []), ...(s.topicPlates || [])], t.k);
    if (s.tree?.arc) return GC.gcBalanceArc(s, placed, W, H, t);
    //: The next fit starts from these margins, not from a guess; and after one that did, a map a little small for its
    //: frame stays there: a last nudge inwards read as the camera changing its mind.
    const settled = s.fitOver?.used;
    s.fitOver = { over, kind: s.layoutKind };
    const insets = gcFitInsets(s);
    const floor = gcFitFloor(s);
    const { k, x, y } = graphFitClear(graphFitFrame(box, W, H, insets, over, floor), box, W, H, insets, over, shown, (n) => n.r || 6, floor, true);
    if (!graphMinimapFinite(x, y, k)) return;
    if (gcNearFrame({ x, y, k }, t, box, settled)) return;
    if (gcOffMiddle({ x, y, k }, t, box) < 16 && gcStands(box, over, insets, s, passes, k)) return;
    const framed = d3.zoomIdentity.translate(x, y).scale(k);
    const still = gcStill();
    //: **A costly map balances in one step** (L-graph-82): each pass and each 220 ms glide frame was a
    //: new camera, a reseat and a fade, 320 to 420 ms a frame at 4x CPU on 2,000 notes; one instant move.
    const once = gcTickSnaps(s);
    const again = () => {
      if (passes <= 0 || once) return;
      s.fitCheck = passes;
      gcRequestDraw(s);
    };
    if (once || still || s.canvas?.style.opacity === "0") {
      s.svg.interrupt().call(s.zoom.transform, framed);
      again();
    } else graphGlide(s.svg, s.zoom, "transform", [framed], 220).on("end", again);
  }

  //: The overlays a fit keeps the notes out from under, as the depth each one
  //: takes from an edge of the map, in screen pixels (`graphFitFrame`): the
  //: dock along the top, the legend along the bottom, and whichever panel is
  //: open over the map (the owner, INBOX 792: fitting "should be based on what
  //: panels are currently showing and the screen resolution/size"). Each is
  //: counted against the edge it costs the least of the map's width or height
  //: to clear. A closed panel has no box and costs nothing.
  //: **The minimap is one, folded or not** (the owner, 2026-11-30: it hid
  //: nodes). INBOX 802 kept it out because a 178px box reserved a column and
  //: put a fitted map 132px off centre; it folds to one button now and the
  //: fit takes the box that is showing (its fade does not count, so the frame
  //: never depends on it).
  //: **The zoom buttons are one too** (the owner, 2026-12-26: "some graphs clash with the zoom buttons"): they were
  //: clear only while the key stood beside them, and with it folded the Treemap ran under them to the map's edge.
  const GC_FIT_OVERLAYS = [
    "#graph-card > .graph-overlay > .dock",
    "#graph-card .graph-legend-row",
    "#graph-selection-dock",
    "#graph-trace",
    "#graph-topic",
    "#graph-minimap",
    "#graph-zoom",
  ];

  //: **A menu is not a panel** (the owner, 2026-10-11, and 2026-12-22: "idk if the layout should even
  //: adjust based on if the options panel is open or not"). Options and Help float over the map: no fit
  //: counts them (a layout picked from the open panel kept its 351 px inset after it closed), so every
  //: layout frames the same with them open or shut. Names still keep out from under them. The dock is
  //: counted, but its menu opening inside it does not refit.
  //: While a fit still waits to be balanced on the names (`fitCheck`) they are not kept clear either, or the balance would measure fewer.
  const GC_FLOATING = ["#graph-options", "#graph-help-panel", "#graph-scene-key", ".legend-open > .graph-legend-key"];
  const GC_FIT_MENUS = "#graph-card > .graph-overlay > .dock, #graph-selection-dock"; // the selected notes' bar stands on the key's line

  const GC_FIT_GAP = 4;

  //: **The clear band a fit leaves inside the map's edge** (the owner, 2026-12-26: "the graph goes too close to the
  //: edges"; 25 px on the left, 35 on the right, one dot under the edge at 2000 wide, while the dock gave the top 60).
  //: A share of the map's short side, so a phone keeps its room: it holds a dot's glow and its grow under the pointer.
  //: A side an overlay stands on takes half, for the overlay's own box already parts it from the edge. A layout of
  //: tiles is a filled shape with its own border and takes half everywhere.
  const GC_FIT_ROOM = 0.045;
  function gcFitRoom(s, c) {
    const room = Math.max(16, Math.min(56, Math.min(c.width, c.height) * GC_FIT_ROOM));
    return s.layoutKind === "treemap" || s.layoutKind === "tessellation" ? room / 2 : room;
  }

  //: **The overlays a name is kept out from under**, in world units for this
  //: frame (INBOX 1300 C41: at 1.8x on the 57-note seed, 6 names were drawn
  //: under the dock, the legend, the minimap or the zoom strip, half read).
  //: The fit's overlays plus the corner furniture the fit leaves alone. Read
  //: from the DOM at most every 300ms (a layout read per frame is not free),
  //: then mapped through this frame's transform.
  function gcOverlayBoxes(s, t) {
    if (s.size !== "full" || !s.canvas) return [];
    if (!s._overlayRects || performance.now() - s._overlayAt > 300) gcReadOverlays(s, s.canvas.getBoundingClientRect());
    return s._overlayRects.filter((r) => !(r.floats && s.fitCheck > 0)).map((r) => ({
      left: (r.left - t.x) / t.k,
      right: (r.right - t.x) / t.k,
      top: (r.top - t.y) / t.k,
      bottom: (r.bottom - t.y) / t.k,
    }));
  }

  function gcReadOverlays(s, c) {
    s._overlayAt = performance.now();
    s._overlayRects = [];
    for (const selector of [...GC_FIT_OVERLAYS, ...GC_FLOATING]) {
      const b = gcShownRect(selector);
      if (!b || !b.width || !b.height || b.right <= c.left || b.left >= c.right || b.bottom <= c.top || b.top >= c.bottom) continue;
      //: A minimap faded out over a map seen whole hides no name: the Treemap's widest box had its name pushed in for it.
      if (selector === "#graph-minimap" && document.querySelector(".graph-minimap-redundant:not(:hover, :focus-within)")) continue;
      s._overlayRects.push({ left: b.left - c.left, right: b.right - c.left, top: b.top - c.top, bottom: b.bottom - c.top, floats: GC_FLOATING.includes(selector) });
    }
  }

  //: **The minimap is a corner, not a column** (the owner, 2026-12-07: the fit sat right, 350 px
  //: empty on the left against 45 on the right). Its box cost less as a left inset than a top one, so
  //: the fit reserved it over the whole height: measured on 41 notes at 2000x1180, margins 707 / 358.
  //: It comes back as `corner`, and `graphFitClear` keeps the dots out from under that rectangle only;
  //: `band` (a tree's frame, which has no dots to test) still takes it as a side.
  function gcFitInsets(s = gcTab, band = false) {
    const insets = { top: 0, right: 0, bottom: 0, left: 0 };
    if (s.size !== "full" || !s.canvas || !s.dims.w || !s.dims.h) return insets;
    //: Inside the canvas's resize job, the boxes its read half took (`gcFitRead`).
    const read = s.fitRead;
    const c = read ? read.c : s.canvas.getBoundingClientRect();
    if (!c.width || !c.height) return insets;
    for (const [i, selector] of GC_FIT_OVERLAYS.entries()) {
      const b = read ? read.boxes[i] : gcShownRect(selector);
      if (!b) continue;
      if (!b.width || !b.height || b.right <= c.left || b.left >= c.right || b.bottom <= c.top || b.top >= c.bottom) continue;
      if (!band && selector === "#graph-minimap") {
        const g = GC_FIT_GAP;
        insets.corner = { left: b.left - c.left - g, right: b.right - c.left + g, top: b.top - c.top - g, bottom: b.bottom - c.top + g };
        continue;
      }
      const depth = {
        top: b.bottom - c.top,
        bottom: c.bottom - b.top,
        left: b.right - c.left,
        right: c.right - b.left,
      };
      const cost = (side) => depth[side] / (side === "top" || side === "bottom" ? c.height : c.width);
      const side = selector === "#graph-zoom" ? "bottom" : ["top", "bottom", "left", "right"].reduce((best, next) => (cost(next) < cost(best) ? next : best));
      insets[side] = Math.max(insets[side], depth[side] + GC_FIT_GAP);
    }
    const room = (s.fitRoom = gcFitRoom(s, c)); // kept for the names, which ask on every frame (`gcRowNames`)
    for (const side of ["top", "right", "bottom", "left"]) insets[side] += insets[side] ? room / 2 : room;
    return insets;
  }

  //: A shown box's rect, or null. No client rects is not displayed; `offsetParent` would also skip a
  //: fixed sheet, which is the phone's panel.
  function gcShownRect(selector) {
    const el = document.querySelector(selector);
    return el && !el.hidden && el.getClientRects().length ? el.getBoundingClientRect() : null;
  }

  //: The fit's boxes, read in the read half of the canvas's resize job (L-graph-89), where the layout
  //: is clean: the canvas sits static at its box's content corner, at the size `gcResize` gives it next.
  //: The boxes the names keep clear of (`gcOverlayBoxes`) come from the same read.
  function gcFitRead(s, own) {
    const r = own?.contentRect;
    if (s.size !== "full" || !r || !r.width || !r.height) return null;
    const at = own.target.getBoundingClientRect();
    const left = at.left + r.x;
    const top = at.top + r.y;
    const width = Math.round(r.width);
    const height = Math.round(r.height);
    const c = { left, top, width, height, right: left + width, bottom: top + height };
    gcReadOverlays(s, c);
    return { c, boxes: GC_FIT_OVERLAYS.map(gcShownRect) };
  }

  //: **A panel opening or closing refits a map that was fitted** (INBOX 792).
  //: The overlays are watched by the canvas's own ResizeObserver (a panel
  //: shown or hidden is a box going to or from no size); a camera the person
  //: moved keeps where it is, and nothing refits before the first fit or
  //: while the warm-up plays (`gcFrameIntro`).
  //: **Not while the map is read again** (`refitPending`, L-graph-20 G29): a return to the tab shows the
  //: panels during the read, and the refit glided the old picture 25 px toward a frame the first tick then
  //: replaced with an instant one, a heavy frame at each step (4x CPU, 2,000 notes).
  function gcRefitForPanels(s) {
    if (s.userZoomed || s.intro || s.refitPending || !s.zoom || !s.svg || !s.nodes?.length) return;
    if (s.tree) frameTree(s.svg, s.zoom, gcTreeFrameNodes(s.tree, s.nodes), s.dims.w, s.dims.h, s.tree.radial, s.tree.arc);
    else if (s.fittedOnce) fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h);
  }

  //: Auto-fit turned back on: with it off a resize marks the camera as moved for good
  //: (`userZoomed`), so the switch clears that and frames the map again.
  function gcAutoFitTurnedOn(s = gcTab) {
    if (!s) return;
    s.userZoomed = false;
    gcRefitForPanels(s);
  }

  //: **A computed layout moves in from the map that was there** (the owner,
  //: round 2: "I just change views or reset it and it just suddenly
  //: changes"). A tree, radial or arc has no simulation to carry the notes
  //: across, so each note seen before glides from where it stood to its new
  //: place, eased over `GC_LAYOUT_MS`, and a note new to the picture (a
  //: category's heading) fades in where it lands (`node._born`). Less motion
  //: keeps the cut.
  const GC_LAYOUT_MS = 700;

  function gcTweenFromPrior(s, nodes, prior, move = true) {
    if (gcStill()) return;
    if (s.tree?.solid) return;
    const now = performance.now();
    let moved = 0;
    //: **A new note settles into its cell** (INBOX 1744): in the Map and the
    //: Tessellation a note added to a map that was already there glides in from
    //: its category's header to its place, as it fades in, where a cut left the
    //: whole map to shuffle under it. Only a few at a time: a filter coming off
    //: is a crowd, and that fades in place as before.
    const rects = move && prior.size && s.tree && s.tree.treemap ? new Map(s.tree.treemap.map((r) => [r.category, r])) : null;
    const fresh = rects ? nodes.filter((n) => !prior.has(n.id)).length : 0;
    for (const node of nodes) {
      const was = prior.get(node.id);
      if (!was || !Number.isFinite(was.x) || !Number.isFinite(was.y)) {
        node._born = now;
        const home = rects && fresh <= 12 ? rects.get(node.category) : null;
        if (home) {
          node._fromX = (home.x0 + home.x1) / 2;
          node._fromY = home.y0 + (home.head || 18) / 2;
          node._toX = node.x;
          node._toY = node.y;
          node.x = node._fromX;
          node.y = node._fromY;
          moved += 1;
        }
        continue;
      }
      if (!move) continue;
      node._fromX = was.x;
      node._fromY = was.y;
      node._toX = node.x;
      node._toY = node.y;
      node.x = was.x;
      node.y = was.y;
      moved += 1;
    }
    if (!moved) return;
    s.glideFrom = now;
    //: On the same token as `frameTree`'s camera, so frame and notes arrive
    //: together; 1ms, not 0, is a cut (0 means "glide by tick").
    s.glideMs = Math.max(1, graphGlideMs(GC_LAYOUT_MS));
    s.gliding = true;
  }

  //: How far a note new to the picture has faded in, 0 to 1 (`node._born`).
  const GC_BORN_MS = 320;

  function gcBornAlpha(node, now) {
    if (node._born === undefined) return 1;
    const share = (now - node._born) / GC_BORN_MS;
    if (share >= 1) {
      node._born = undefined;
      return 1;
    }
    return Math.max(0, share);
  }

  //: **A note leaving the picture fades out where it stood** (a hidden
  //: category, a filter, a local view's neighbours, a deleted note): drawn as
  //: it was, its own sprite and its lines, fading over `GC_BORN_MS`, with no
  //: hit tests or labels. Measured before (Brief 100, `graph100.js`, hiding a
  //: category of 200 on the 2,000-note map): past 300 notes nothing faded at
  //: all, and below it the dot lost its rim and glow and its lines in the
  //: first frame, a flat disc being all that faded. Less motion cuts, as a note
  //: arriving does.
  const GC_LEAVING_MAX = 2500;

  function gcMarkLeaving(s, before, nodes) {
    s.leaving = null;
    if (!before?.length || gcStill()) return;
    const now = performance.now();
    const staying = new Set(nodes.map((n) => n.id));
    const gone = before.filter((n) => !staying.has(n.id) && Number.isFinite(n.x) && Number.isFinite(n.y) && n.colour);
    if (!gone.length || gone.length > GC_LEAVING_MAX) return;
    const scale = (s.transform?.k || 1) * (s.dpr || 1);
    const goneIds = new Set(gone.map((n) => n.id));
    const lines = new Path2D();
    const curved = !s.tree && gcCurvedLinks(s);
    let lineCount = 0;
    for (const edge of s.edges || []) {
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !(goneIds.has(a.id) || goneIds.has(b.id))) continue;
      if (!Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      gcEdgePath(lines, a, b, curved);
      lineCount += 1;
    }
    s.leaving = {
      at: now,
      lines: lineCount ? lines : null,
      ghosts: gone.map((n) => ({
        x: n.x,
        y: n.y,
        r: n.r || 6,
        colour: n.colour,
        sprite: n._sprite || null,
        half: n._sprite ? n._sprite.half / scale : 0,
        alpha: n._dim ? GC_DIM_ALPHA : 1,
      })),
    };
  }

  //: Their lines, under every dot: stroked with the edge pass.
  function gcDrawLeavingLines(ctx, s, now) {
    if (!s.leaving?.lines) return;
    const share = (now - s.leaving.at) / GC_BORN_MS;
    if (share >= 1) return;
    ctx.globalAlpha = 0.35 * (1 - gcEaseOut(share));
    ctx.strokeStyle = GC.s.gcTokens.muted;
    ctx.lineWidth = 1 / (s.transform?.k || 1);
    ctx.stroke(s.leaving.lines);
  }

  function gcDrawLeaving(ctx, s, now) {
    if (!s.leaving) return;
    const share = (now - s.leaving.at) / GC_BORN_MS;
    if (share >= 1) {
      s.leaving = null;
      return;
    }
    const fade = 1 - gcEaseOut(share);
    for (const ghost of s.leaving.ghosts) {
      ctx.globalAlpha = ghost.alpha * fade;
      if (ghost.sprite) {
        ctx.drawImage(ghost.sprite.canvas, ghost.x - ghost.half, ghost.y - ghost.half, ghost.half * 2, ghost.half * 2);
        continue;
      }
      ctx.fillStyle = ghost.colour;
      ctx.beginPath();
      ctx.arc(ghost.x, ghost.y, ghost.r, 0, Math.PI * 2);
      ctx.fill();
    }
    s.bornPending = true;
  }

  //: `1 - (1 - t)^3`: fast away from the start, settling at the end. The same
  //: shape as the `cubic-bezier(0.2, 0.8, 0.3, 1)` the stylesheet uses for the
  //: SVG renderer's version of this, so the two renderers feel the same.
  function gcEaseOut(t) {
    const c = Math.min(1, Math.max(0, t));
    return 1 - (1 - c) * (1 - c) * (1 - c);
  }

  //: Called when the hovered node changes. Whatever was growing starts
  //: shrinking from wherever it had got to, so a fast sweep across a cluster
  //: does not leave a node stuck large.
  function gcHoverChanged(nextId, s = gcTab) {
    s.hoverFrom = s.hoverEase < 1 && s.hoverTo != null ? s.hoverTo : s.hoverFrom;
    if (s.hoverEase >= 1) s.hoverFrom = s.hoverTo;
    s.hoverTo = nextId;
    s.hoverStart = performance.now();
    s.hoverEase = 0;
  }

  //: How much bigger this node is drawing right now, in world units. Zero for
  //: every node that is neither entering nor leaving the hover, which is all but
  //: two of them.
  //: **Past the name zoom a dot keeps its size on screen** (L-graph-36: dots
  //: grew with the zoom and covered a third of the canvas at every zoom, so 0
  //: of 230 notes in view were named at k 2 on 500 notes; 64 of 130 at k 2.67
  //: now, 42 with the square root). The layout's radius, `node.r`, is untouched.
  //: **A crowded view keeps its dots at the fit's share of the canvas** (L-graph-65: at 2,000 notes the
  //: dots covered 10 percent of the canvas at the fit and 36 at k 1, and the names went from 12 to 0).
  //: `cover` is the share the dots in view would cover at the layout's size; past `GC_DOT_CROWD` they
  //: are drawn smaller so they cover that much, never under `GC_DOT_CROWD_MIN` of their size.
  const GC_DOT_CROWD = 0.06;
  const GC_DOT_CROWD_MIN = 0.3;
  function gcDotScale(k, gate, cover = 0) {
    const crowd = cover > GC_DOT_CROWD ? Math.max(GC_DOT_CROWD_MIN, Math.sqrt(GC_DOT_CROWD / cover)) : 1;
    return Math.min(k > gate ? gate / k : 1, crowd);
  }

  //: The radius a dot is drawn, hit and kept clear at this frame.
  function gcDotR(node, s = gcTab) {
    return node.r * (s.dotScale || 1) + (node._grow || 0);
  }

  function gcHoverGrow(node, base, s = gcTab) {
    if (node.id === s.hoverTo) return base * s.hoverEase;
    if (node.id === s.hoverFrom) return base * (1 - s.hoverEase);
    return 0;
  }

  //: Advances the ease and says whether another frame is owed. Called once per
  //: draw, before anything is measured, so every radius in that frame agrees.
  function gcHoverStep(s = gcTab) {
    if (s.hoverEase >= 1) return false;
    //: A reader who has asked for less motion gets the size change without the
    //: travel: the node is simply already large. Removing the growth as well
    //: would leave them with no hover feedback on this renderer at all, since
    //: there is no CSS here to give them a colour change instead.
    const still = gcStill();
    const ms = GC.s.gcTokens.hoverMs ?? 190; // the hover grow, before the theme tokens are read
    s.hoverEase = still || !ms ? 1 : gcEaseOut((performance.now() - s.hoverStart) / ms);
    if (s.hoverEase >= 1) {
      s.hoverEase = 1;
      s.hoverFrom = null;
      return false;
    }
    return true;
  }

  //: **What the hover changes fades; nothing pops** (the owner, 2026-10-04:
  //: "when I hover over parts of the graph, the labels and stuff just suddenly
  //: appear and it is very visually confronting"). The node growth above eased,
  //: but everything else a hover changes flipped in one frame: every dot and
  //: line outside the neighbourhood dropped to its dim alpha, the names of the
  //: dimmed notes vanished, the hovered note's name and its similarity scores
  //: appeared, and its ring was drawn at full strength (measured,
  //: `scratchpad/ui-sweeps/graphfade.js`: each went from rest to its end in the
  //: first frame, nothing in between). Now every one of them carries a
  //: lit-ness (0 dim or gone, 1 full) that travels toward its target by the
  //: frame's share of GC_FADE_MS and is drawn through a smoothstep, so a fast
  //: sweep across a cluster reverses from wherever each one had got to rather
  //: than restarting. A label that moves to another of its four places, or
  //: changes its words (the hovered note's whole title), cross-fades: the old
  //: one is left as a ghost fading out where it was. Reduced motion lands
  //: every one of them on the first frame.
  const GC_FADE_MS = 180;


  function gcSmooth(t) {
    const c = Math.min(1, Math.max(0, t));
    return c * c * (3 - 2 * c);
  }

  function gcFadeToward(value, target, step) {
    if (value == null) return target;
    return value < target ? Math.min(target, value + step) : Math.max(target, value - step);
  }

  //: The alpha a dot (or its ring) is drawn at for a lit-ness.
  function gcLitAlpha(lit) {
    return GC_DIM_ALPHA + (1 - GC_DIM_ALPHA) * gcSmooth(lit);
  }

  //: This frame's step. A draw after an idle spell (the first frame of a hover)
  //: counts as one ordinary frame, so a fade never starts by jumping a third of
  //: the way; a slow frame mid-fade still advances by its real time, capped.
  function gcFadeStep(s, still) {
    const now = performance.now();
    const last = s.fadeLast || 0;
    s.fadeLast = now;
    const ms = GC.s.gcTokens.fadeMs ?? GC_FADE_MS;
    //: **A dear map lands on its first frame** (L-graph-2601): past 20 ms of script a full frame, plus its
    //: raster, a 180 ms fade was two long tasks that showed one step between (2,000 notes, 4x CPU).
    if (still || !ms || s.fadeSnap || (s.drawCost > 20 && s.nodes?.length >= 1000)) {
      s.fadeSnap = false;
      s.hoverEase = 1;
      return 1;
    }
    //: **A frame the last frame asked for is not an idle spell** (L-graph-82): on 2,000 notes at 4x
    //: CPU a frame is 300 to 480 ms of raster, and reading that gap as idle (one 16.7 ms step) kept
    //: the landing rule below from firing, so a name fade took about 14 full frames.
    const gap = now - last;
    const dt = gap > 100 && !(s.selfFrames > 0) ? 16.7 : Math.min(gap, 64);
    //: **A fade the frames cannot play is landed, not dragged** (L-graph-37): on a big map each fade
    //: frame is two full-canvas blends, and at 45 ms a frame the 200 ms fade was four slow frames
    //: in a row (hover p95 50 at 4x CPU on 2,000 notes). The frame that sees the gap lands it.
    if (dt >= 45 && (s.nodes ? s.nodes.length : 0) >= 1000) {
      s.hoverEase = 1;
      return 1;
    }
    return dt / ms;
  }

  // --- the draw ------------------------------------------------------------------

  //: The glide between two worker ticks (INBOX 586; see the tick handler in
  //: `gcStartWorker`): how long it lasts follows how far apart ticks are
  //: arriving, between one display frame and the slowest duty cycle the worker
  //: takes on a big map.
  const GC_GLIDE_MIN_MS = 16;

  const GC_GLIDE_MAX_MS = 120;

  //: **A map that costs more than this to draw is drawn once a tick** (audit
  //: 1029 row 35): 2,000 notes drew 472 full frames for 141 ticks, 417 of them
  //: glides at about 13 ms each. The cost is smoothed over full draws only (a
  //: hover or a pan composes from layers and says nothing about the scene).
  const GC_GLIDE_COST_MS = 8;

  function gcNoteDrawCost(s, ms) {
    s.drawCost = s.drawCost == null ? ms : s.drawCost * 0.7 + ms * 0.3;
  }

  function gcTickSnaps(s) {
    return (s.drawCost || 0) > GC_GLIDE_COST_MS;
  }

  //: **A layout that is cooling is drawn a few times a second, not every tick**
  //: (perf3 1031, lagfix item 4: the owner saw 51 draws a second on a layout
  //: still cooling). Below `GC_COOL_ALPHA` the notes only shift a few pixels a
  //: tick (measured: 1 to 22 screen px at alpha 0.001, never under half a pixel
  //: while a few notes keep settling), so a draw per tick, every 16 ms on a fast
  //: machine, buys nothing the eye can follow. Such a tick is drawn when the
  //: notes have moved `GC_COOL_MOVE_PX` from where they were last drawn, and
  //: at most every `GC_COOL_DRAW_MS` (80 ms, 12 a second); a draw held back is made when that time
  //: is up, so the map never rests a step behind the layout.
  const GC_COOL_ALPHA = 0.05;

  const GC_COOL_MOVE_PX = 0.5;

  const GC_COOL_DRAW_MS = 80;

  //: **Motion the eye can follow is drawn about as often as it can be paid
  //: for** (INBOX 1513: "less mechanical"). The 80 ms cap above was a flat rule,
  //: so a cooling layout still moving 3 to 5 px a tick stepped at 12 Hz (500
  //: notes, `gmo/gm.js`). A tick that carries a note `GC_COOL_SNAP_PX` (screen
  //: px, summed since the last draw) is drawn after `GC_COOL_SHARE` times the
  //: last full draw's cost (a sixth of the main thread at most), never sooner
  //: than a display frame; the 80 ms cap holds for the slow drift it was
  //: written for.
  const GC_COOL_SNAP_PX = 1.5;

  const GC_COOL_SHARE = 6;

  const GC_COOL_MIN_MS = 16;

  //: **A costly map is drawn four times a second while hot** (L-graph-110: 2,000 notes at 4x, 59 long tasks in
  //: 30 s): above `GC_COOL_HOT_ALPHA`, a draw costing over `GC_COOL_HOT_COST_MS` waits `GC_COOL_HOT_MS`; a hand never.
  const GC_COOL_HOT_ALPHA = 0.3;
  const GC_COOL_HOT_MS = 250;
  const GC_COOL_HOT_COST_MS = 8;

  //: Points every note at the tick's position and answers how far (document
  //: units) the one furthest from where it was last drawn now is.
  function gcAimNodes(s, positions, count) {
    let drift = 0;
    for (let i = 0; i < count; i++) {
      const node = s.nodes[i];
      // A node being dragged is authoritative on this side: its position
      // came from the pointer this frame and the worker's copy is one
      // message behind.
      if (node === s.dragNode) continue;
      // From where the last glide was headed (or, the first time, from
      // where the note is), to the new tick.
      node._fromX = node._toX === undefined ? node.x : node._toX;
      node._fromY = node._toY === undefined ? node.y : node._toY;
      node._toX = positions[i * 2];
      node._toY = positions[i * 2 + 1];
      drift = Math.max(drift, Math.abs(node._toX - node.x), Math.abs(node._toY - node.y));
    }
    return drift;
  }

  //: A cooling layout, the notes not in the hand.
  const gcCooling = (s) => s.alpha < GC_COOL_ALPHA && !s.dragNode;

  //: Whether a tick puts the notes at its place at once rather than gliding to
  //: it. A cooling layout does: a glide asks for a frame per display frame
  //: until it ends, and ticks arriving every 16 ms keep restarting it, so the
  //: cap below would hold the ticks' draws back and the glides would draw at
  //: the display's rate anyway (synthetic ticks at 62 a second: 279 draws in 4 s).
  const gcTickSettles = (s) => gcTickSnaps(s) || gcCooling(s);

  //: Drawn.
  function gcDrawTick(s, now) {
    s.lastTickDraw = now;
    s.heldDrift = 0;
    gcRequestDraw(s);
  }

  //: What a tick asks of the canvas. `heldDrift` adds up what ticks moved the
  //: notes since the last draw (more than the true gap, never less), so a map
  //: that settles at each tick (`gcTickSettles`) cannot wander off unseen.
  function gcCoolGap(s, seen) {
    if (seen < GC_COOL_SNAP_PX) return GC_COOL_DRAW_MS;
    return Math.min(GC_COOL_DRAW_MS, Math.max(GC_COOL_MIN_MS, (s.drawCost || 0) * GC_COOL_SHARE));
  }

  function gcTickDraw(s, now, drift) {
    s.heldDrift = (s.heldDrift || 0) + drift;
    const seen = s.heldDrift * (s.transform?.k || 1);
    //: **A frame is owed only to motion the eye can see** (INBOX 1519): a hot
    //: layout that has not moved a note half a pixel (a reheat of a placed map)
    //: is no more drawn than a cooling one. A note in the hand always is.
    const hot = !s.dragNode && s.alpha > GC_COOL_HOT_ALPHA && (s.drawCost || 0) > GC_COOL_HOT_COST_MS;
    if (!hot && !gcCooling(s)) return s.dragNode || seen >= GC_COOL_MOVE_PX ? gcDrawTick(s, now) : undefined;
    if (seen < GC_COOL_MOVE_PX || s.coolTimer) return;
    const wait = (s.lastTickDraw || 0) + (hot ? GC_COOL_HOT_MS : gcCoolGap(s, seen)) - now;
    if (wait <= 0) return gcDrawTick(s, now);
    s.coolTimer = setTimeout(() => {
      s.coolTimer = 0;
      gcDrawTick(s, performance.now());
    }, wait);
  }

  //: At rest, whatever the last ticks moved and no draw showed is drawn.
  function gcDrawHeld(s) {
    if (s.heldDrift) gcDrawTick(s, performance.now());
  }

  //: Moves every note the share of the way from the tick before to the last
  //: one that the time since the last one says, over the interval that brought
  //: it, and reports whether there is more of the glide to draw. A note in the hand, and a note a new
  //: render replaced, carry no target and are left alone.
  function gcGlideStep(s) {
    if (!s.gliding) return false;
    //: A layout change is one long eased glide (`gcTweenFromPrior`); a tick's is short and linear.
    const raw = Math.min(1, (performance.now() - s.glideFrom) / (s.glideMs || s.tickGap || GC_GLIDE_MIN_MS));
    const share = s.glideMs ? gcSmooth(raw) : raw;
    // Linear, not eased: glides follow one another tick after tick, and an eased
    // one would speed up and slow down inside every interval, a pulse of its own.
    for (const node of s.nodes) {
      if (node._toX === undefined || node === s.dragNode) continue;
      node.x = node._fromX + (node._toX - node._fromX) * share;
      node.y = node._fromY + (node._toY - node._fromY) * share;
    }
    s.quadtreeDirty = true;
    if (raw >= 1) {
      //: The corner map was painted before the notes set off (audit b3, c3).
      if (s.glideMs && s.size === "full") graphMinimapQueuePaint();
      gcGlideFinish(s);
    }
    return raw < 1;
  }

  function gcGlideFinish(s) {
    if (!s.gliding) return;
    s.gliding = false;
    s.glideMs = 0;
    for (const node of s.nodes) {
      if (node._toX === undefined) continue;
      if (node !== s.dragNode) {
        node.x = node._toX;
        node.y = node._toY;
      }
      node._toX = undefined;
      node._toY = undefined;
    }
    s.quadtreeDirty = true;
  }

  //: **A map on a hidden tab is not drawn.** Leaving Graph stops the worker,
  //: but its last ticks are already on their way and each asks for a frame:
  //: measured, 37 draws and 60 ms (240 ms at 4x CPU) after the press on the
  //: next tab, in the window where that tab's own page is being drawn. The
  //: tab's map only; a local map lives in a panel that decides for itself.
  //: Coming back is `switchTab` -> `renderGraph`, which draws in full.
  function gcTabHidden(s) {
    if (s.size !== "full") return false;
    const page = document.getElementById("tab-graph");
    return !!page && page.classList.contains("hidden");
  }

  //: Whether the camera is within `GC_COOL_MOVE_PX` of where the last frame
  //: drew it: a pan or zoom of the whole map by less than half a pixel (the
  //: scale's share is the width of the map it scales, at the canvas's edge).
  function gcCameraStill(s) {
    const was = s.drawnCamera;
    const t = s.transform;
    if (!was || !t) return false;
    const edge = Math.max(s.dims?.w || 0, s.dims?.h || 0);
    return Math.max(Math.abs(t.x - was.x), Math.abs(t.y - was.y), Math.abs(t.k - was.k) * edge) < GC_COOL_MOVE_PX;
  }

  //: **A map hidden until its first fit is not drawn** (GR1 1101). Behind the
  //: first fade the camera is still the default one (zoom 1, the starting spiral
  //: spilling far past the card), so a frame there is the costliest there is and
  //: shows nothing: 2,000 notes at 4x CPU drew 15 such frames, a 1 to 2 s raster
  //: each, back to back, and the worker's start and first tick waited behind
  //: them (first tick at 25 s). The fit draws (`gcRevealAfterBalance`), and so
  //: does `gcReveal`, whatever shows the map.
  //: Frames in a row the draw may ask for by itself (about 5 s at 60 fps); a property, not a global.
  gcRequestDraw.selfCap = 300;

  const gcUnframed = (s) => s.canvas?.style.opacity === "0" && !s.fittedOnce;

  //: `cheap`: only the camera or the hover changed, so the frame may be composed
  //: from the scene layers (`gcDrawComposed`); anything else repaints them.
  function gcRequestDraw(s = gcTab, cheap = false) {
    if (!s.drawAsking) s.selfFrames = 0;
    //: Anything but the label fade's own next frame means the picture under the
    //: names may have changed (`gcDrawLabels.frame`).
    if (!s.labelAsking) s.labelFrame = null;
    if (!cheap) s.sceneStale = true;
    if (s.drawQueued || !s.ctx || gcTabHidden(s) || gcUnframed(s)) return;
    s.drawQueued = true;
    requestAnimationFrame(() => {
      s.drawQueued = false;
      //: Asked for before Graph was left, due after (L-graph-90: an 83 ms frame on the next tab's press).
      if (gcTabHidden(s)) return;
      const full = s.sceneStale;
      const drawn = performance.now();
      s.lightDrawn = false;
      GC.gcDraw(s);
      if (full && !s.lightDrawn) gcNoteDrawCost(s, performance.now() - drawn);
      if (s.minimapQueued) {
        s.minimapQueued = false;
        //: The first picture of the map is a full paint of the minimap too (24ms at 4x CPU): a task of its own, not the arrival's.
        if (graphMinimapProjection) graphMinimapFrame();
        else setTimeout(graphMinimapFrame);
      }
    });
  }

  //: **A frame the map asks of itself**, from its own draw or from a timer that draw set. Counted, so nothing the map
  //: does alone can go on past the cap: its settle and rest timers asked as if from outside, which set the count
  //: back to nothing each time, and a rebuild that kept starting again drew for as long as Graph was open
  //: (L-general-6359: 28 to 42 draws a second with nobody at the screen).
  gcRequestDraw.own = (s, cheap = true) => {
    if ((s.selfFrames = (s.selfFrames || 0) + 1) > gcRequestDraw.selfCap) return;
    s.drawAsking = true;
    try {
      gcRequestDraw(s, cheap);
    } finally {
      s.drawAsking = false;
    }
  };

  //: **The minimap rides the draw's frame.** A pan used to repaint it
  //: synchronously on every pointer event: measured over a forty-move pan,
  //: forty full repaints, each one four passes over every node and three
  //: document lookups, plus up to 700 fresh `<circle>` elements. Only the last
  //: of those can be seen, exactly as with the canvas itself, so it belongs in
  //: the frame with the draw rather than in the event. What does happen in the
  //: event is the thing that has to: `gcTransform` is the new matrix before the
  //: handler returns, so anything reading the camera reads the current one.
  function gcRequestMinimapFrame(s = gcTab) {
    //: There is one minimap and it belongs to the tab. A pane panning its own
    //: camera must not move the picture of a map it is not drawing.
    if (s.size !== "full") {
      gcRequestDraw(s, true);
      return;
    }
    s.minimapQueued = true;
    gcRequestDraw(s, true);
  }

  //: The canvas's box or a panel over the map changed size (`s.sizeJob`'s write).
  function gcSizeChanged(s, entries, own) {
    //: A tab flip folds the box to 0x0: the entry says so, and reading
    //: `clientWidth` in `gcResize` made the flip pay a style pass here.
    if (own && !own.contentRect.width && s.dims.w) return;
    const before = { ...s.dims };
    const wasReal = s.dimsReal !== false;
    if (!GC.gcResize(s, own?.contentRect)) {
      if (entries.some((entry) => entry.target.id !== s.boxId && !entry.target.matches(GC_FIT_MENUS))) gcRefitForPanels(s);
      return;
    }
    //: **The map stays framed when its card changes size** (INBOX 613, the
    //: owner: "the graph doesn properly fit to the area and showing or not
    //: showing panels"). A camera nobody has moved is framed again; one the
    //: person moved keeps its middle in the middle, so a panel opening or
    //: closing beside it never leaves the map off to one side.
    if (s.zoom && s.svg && before.w && before.h && s.nodes?.length) {
      if (!s.userZoomed && s.size === "full" && wasReal && !graphAutoFitOn()) s.userZoomed = true;
      //: A tree, radial or arc is framed by `frameTree`, as on first draw;
      //: the force fit read the arc's dots alone and overshot (1920x1080).
      if (!s.userZoomed && s.tree) frameTree(s.svg, s.zoom, gcTreeFrameNodes(s.tree, s.nodes), s.dims.w, s.dims.h, s.tree.radial, s.tree.arc, !wasReal);
      else if (!s.userZoomed) fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h, !wasReal);
      else if (!s.tree?.solid) s.svg.call(s.zoom.translateBy, (s.dims.w - before.w) / 2 / s.transform.k, (s.dims.h - before.h) / 2 / s.transform.k);
    }
    gcRequestDraw(s);
  }

  Object.assign(GC, { gcDotR, gcEdgePath, gcDotScale, GC_FIT_GAP, GC_FIT_MENUS, GC_FIT_OVERLAYS, GC_GLIDE_MAX_MS, GC_GLIDE_MIN_MS, GC_HOVER_GROW, gcAimNodes, gcAutoFitTurnedOn, gcBalanceFit, gcBornAlpha, gcCameraStill, gcDrawHeld, gcDrawLeaving, gcDrawLeavingLines, gcFadeStep, gcFadeToward, gcFitInsets, gcFitRead, gcGlideFinish, gcGlideStep, gcHoverChanged, gcHoverGrow, gcHoverStep, gcLitAlpha, gcMarkLeaving, gcOverlayBoxes, gcRefitForPanels, gcRequestDraw, gcSizeChanged, gcRequestMinimapFrame, gcSmooth, gcTabHidden, gcTickDraw, gcTickSettles, gcTickSnaps, gcTweenFromPrior });
  Object.assign(window, { gcAutoFitTurnedOn, gcFitInsets, gcRequestDraw });
})();
