// Tessellate: the graph canvas, the frame's later passes (graph-canvas.js and its siblings).
//
// Landmark labels, node painting, rings, label seating, score pills and the frame's end.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcDotR, GC_KIND_DASH, GC_LABEL_ALL_MAX, GC_LABEL_ALL_SMALL, GC_LABEL_FORCE_MAX, GC_LABEL_HUB_DEGREE, GC_LABEL_LANDMARKS, GC_LABEL_LANDMARK_HUBS, GC_LABEL_LANDMARK_SHARE, GC_LABEL_SPARE_FACTOR, GC_LOD_PX, GC_MIN_DOT_PX, gcBornAlpha, gcBoxLineCount, gcCat, gcDrawLeaving, gcFadeToward, gcGlideFinish, gcHoverMark, gcKeyboardId, gcLineGrid, gcLitAlpha, gcNodeSprite, gcOverlayBoxes, gcPlaceLabels, gcPlacePill, gcRequestDraw, gcSmooth, gcTab, gcTickSnaps } = GC;

  //: The notes best-connected first, kept until the notes or the links are replaced.
  function gcDegreeOrder(s, degree) {
    const c = s._degreeOrder;
    if (c && c.nodes === s.nodes && c.adj === s.adj && c.n === s.nodes.length && c.e === s.edges.length) return c;
    const order = s.nodes.slice().sort((a, b) => degree(b) - degree(a));
    s._degreeOrder = { nodes: s.nodes, adj: s.adj, n: s.nodes.length, e: s.edges.length, order, degrees: order.map(degree) };
    return s._degreeOrder;
  }

  function gcDrawnOrder(drawn, degree) {
    const order = drawn.slice().sort((a, b) => degree(b) - degree(a));
    return { order, degrees: order.map(degree) };
  }

  function gcAddLandmarkLabels(f, labelled, drawn) {
    const { s, k, labelsOn, labelZoom } = f;
    //: The overview's landmarks: see GC_LABEL_LANDMARKS. Only when the zoom gate
    //: is what kept every other label off, and only notes with a real
    //: neighbourhood (degree 2 or more), so a map of islands does not name
    //: twelve arbitrary dots. They join the queue below as ordinary labels:
    //: the collision pass decides whether each has room.
    //: **The Map of meaning names the notes at the heart of each group** (owner, 2026-11-22: "almost
    //: no labels"): its notes have few links, so the degree rule below left four names on 33 notes.
    //: The two nearest each group's middle, so a group reads as a name plate and four notes it holds.
    if (labelsOn && s.tree?.map && labelled.length < drawn.length) {
      const already = new Set(labelled.map((node) => node.id));
      const byId = new Map(drawn.map((node) => [node.id, node]));
      for (const group of s.tree.clusters || []) {
        const held = group.ids.map((id) => byId.get(id)).filter((node) => node && !node._dim);
        if (!held.length) continue;
        const cx = held.reduce((a, node) => a + node.x, 0) / held.length;
        const cy = held.reduce((a, node) => a + node.y, 0) / held.length;
        held.sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy));
        for (const node of held.slice(0, 4)) if (!already.has(node.id)) labelled.push(node);
      }
      return;
    }
    if (labelsOn && labelled.length < drawn.length && k <= labelZoom && s.nodes.length > GC_LABEL_ALL_SMALL) {
      const already = new Set(labelled.map((node) => node.id));
      const degree = (node) => (s.adj.get(node.id) || { size: 0 }).size;
      // A big map keeps its dozen hubs of degree 2+; a mid-sized one names
      // its best-connected third, a lone note included only if it has a link.
      //: **Hubs only, in every shape but Organic** (INBOX 693, the
      //: owner: "labels for hubs only by default plus collision-free placement
      //: for the rest at zoom"). Measured on the showcase notebook at the fit,
      //: the best-connected third named 23 notes, leaves among them, and the
      //: names were what made a cluster look busy. Grouped, the overview names
      //: each category's hub (its best-connected note, two links or more) and
      //: any other note with `GC_LABEL_HUB_DEGREE` links, at most
      //: GC_LABEL_LANDMARKS; the rest are named past the zoom gate.
      // Every shape but Organic (`_straight`), whose overview keeps its
      // best-connected third on pills, the look the owner kept.
      const grouped = s.straightFor === s.nodes ? s.straightAll : s.nodes.some((node) => node._straight);
      const big = s.nodes.length > GC_LABEL_ALL_MAX;
      const count = big || grouped
        ? GC_LABEL_LANDMARKS
        : Math.max(8, Math.round(s.nodes.length * GC_LABEL_LANDMARK_SHARE));
      const minDegree = big ? 2 : 0;
      let pool;
      if (!(grouped && !big)) {
        //: **By the cached degree order, stopping at the quota** (L-graph-37: this filter and sort over every
        //: drawn note was the biggest self-time of a hover frame at 2,000 notes under 4x CPU). The order is
        //: rebuilt only when the notes or the links change, not on each frame.
        const want = count * GC_LABEL_SPARE_FACTOR;
        //: A hover frame draws only its lit notes: those few, sorted (stable, as the cached order is),
        //: not a walk of the whole map's order past every unlit note (L-graph-37).
        const { order, degrees } = f.over ? gcDrawnOrder(drawn, degree) : gcDegreeOrder(s, degree);
        let inDrawn = null; // built only once a lit note is found: a hover dims nearly every note
        pool = [];
        for (let i = 0; i < order.length && degrees[i] >= minDegree && pool.length < want; i++) {
          const node = order[i];
          if (node._dim || already.has(node.id)) continue;
          inDrawn ||= new Set(drawn);
          if (inDrawn.has(node)) pool.push(node);
        }
      } else pool = drawn.filter((node) => !node._dim && !already.has(node.id) && degree(node) >= minDegree);
      if (grouped && !big) {
        const top = new Map();
        for (const node of pool) {
          const best = top.get(node.category || "");
          if (degree(node) >= 2 && (!best || degree(node) > degree(best))) top.set(node.category || "", node);
        }
        const heads = new Set(top.values());
        pool = pool.filter((node) => heads.has(node) || degree(node) >= GC_LABEL_HUB_DEGREE);
        pool.sort((a, b) => Number(heads.has(b)) - Number(heads.has(a)) || degree(b) - degree(a));
      }
      //: Spares (GC_LABEL_SPARE_FACTOR) queue behind the hubs; `gcPlaceLabels` stops at `count` placed.
      const landmarks = pool.slice(0, count * GC_LABEL_SPARE_FACTOR);
      f.candIds = new Set(landmarks.map((node) => node.id));
      f.candCap = count;
      for (const node of landmarks) labelled.push(node);
    }
  }

  function gcPaintNodes(f, haloByColour, hotHalos) {
    const { s, ctx, k, over } = f;
    //: scale; the sizes are rounded to whole pixels, which keeps the cache to
    //: a few dozen entries per colour.
    const pixelScale = k * (s.dpr || 1);
    //: **Level of detail** (audit 2026-10-05, FE-04). A node smaller on screen
    //: than `GC_LOD_PX` is a dot whose glow and rim are a pixel or less, and
    //: `drawImage` of its sprite was the largest single cost on a 5,000-note
    //: map (7.8 s of a 32 s profile). Those dots are gathered into one path per
    //: colour and lit-ness and filled once each; a node large enough for its
    //: rim to be seen keeps its sprite.
    const lodPaths = new Map();
    let lodNodes = 0;
    const bornAt = performance.now();
    s.bornPending = false;
    for (const halo of haloByColour.values()) {
      for (const node of halo.nodes) {
        const born = gcBornAlpha(node, bornAt);
        if (born < 1) s.bornPending = true;
        let alpha = gcLitAlpha(node._lit) * born;
        if (over) alpha = gcSmooth(node._lit) * born;
        if (node.type === "unresolved") alpha *= 0.4;
        const rWorld = Math.max(gcDotR(node, s), GC_MIN_DOT_PX / k);
        if (rWorld * pixelScale < GC_LOD_PX && !node._grow) {
          const key = `${halo.colour}|${Math.round(alpha * 8)}`;
          let batch = lodPaths.get(key);
          if (!batch) {
            batch = { colour: halo.colour, alpha: Math.round(alpha * 8) / 8, path: new Path2D() };
            lodPaths.set(key, batch);
          }
          batch.path.moveTo(node.x + rWorld, node.y);
          batch.path.arc(node.x, node.y, rWorld, 0, Math.PI * 2);
          lodNodes += 1;
          continue;
        }
        ctx.globalAlpha = alpha;
        //: The node keeps the sprite it drew last (Brief 100): the cache key
        //: was a new string for every node on every frame of a hover fade.
        const px = Math.max(2, Math.round(rWorld * pixelScale));
        if (node._spritePx !== px || node._spriteEpoch !== s.epoch || node._spriteFor !== GC.s.gcTokens) {
          const hub = (s.adj.get(node.id)?.size || 0) >= 3;
          node._sprite = gcNodeSprite(halo.colour, px, hub);
          node._spritePx = px;
          node._spriteEpoch = s.epoch;
          node._spriteFor = GC.s.gcTokens;
        }
        const sprite = node._sprite;
        const halfWorld = sprite.half / pixelScale;
        ctx.drawImage(sprite.canvas, node.x - halfWorld, node.y - halfWorld, halfWorld * 2, halfWorld * 2);
      }
    }
    for (const batch of lodPaths.values()) {
      ctx.globalAlpha = batch.alpha;
      ctx.fillStyle = batch.colour;
      ctx.fill(batch.path);
    }
    if (!over) s.lodNodes = lodNodes;
    if (!over) gcDrawLeaving(ctx, s, bornAt);
    //: The hovered node's halo, lit, and its hairline (`gcHoverMark.draw`). At
    //: most two nodes are here, each one `drawImage` and one arc stroke;
    //: multiplying by `heat` is what makes both ease in and out with the size,
    //: including on the node being left, whose `heat` is counting down.
    for (const hot of hotHalos) {
      if (hot.node._dim) continue;
      gcHoverMark.draw(ctx, hot.node, hot.heat * gcSmooth(hot.node._lit), k, pixelScale);
    }
  }

  function gcDrawRings(f, ringed) {
    const { s, ctx, k, over, litAlpha } = f;
    // The ordinary ring (`.graph-core { stroke: var(--card) }`) in one pass.
    ctx.globalAlpha = 1;

    if (!over) { GC.gcDrawSelection(ctx, k, s); GC.gcDrawTraceEnds(ctx, k, s); }
    for (const item of ringed) {
      const node = item.node;
      ctx.globalAlpha = litAlpha(node._lit) * item.ringFade;
      ctx.beginPath();
      ctx.arc(node.x, node.y, gcDotR(node, s), 0, Math.PI * 2);
      if (node === s.dropTarget) {
        ctx.strokeStyle = GC.s.gcTokens.ok;
        ctx.lineWidth = 4 / k;
      } else if (item.onPath) {
        ctx.strokeStyle = GC.s.gcTokens.accent;
        ctx.lineWidth = 3.5 / k;
      } else if (item.focused) {
        //: The focus ring, offset (`gcHoverMark.draw`'s comment): a fresh path
        //: at the gap rather than on the node's edge.
        ctx.beginPath();
        ctx.arc(node.x, node.y, gcDotR(node, s) + (gcHoverMark.ringGap + gcHoverMark.ringW / 2) / k, 0, Math.PI * 2);
        ctx.strokeStyle = GC.s.gcTokens.accent;
        ctx.lineWidth = gcHoverMark.ringW / k;
      } else if (item.matched) {
        ctx.strokeStyle = GC.s.gcTokens.accent;
        ctx.lineWidth = 3 / k;
      } else if (node.fx != null && s.layoutKind === "force") {
        // Held in place by a drag or a double-click: the same dashed ink ring
        // `.graph-held` draws, so a held note looks held on both renderers.
        //
        //: Force layout only. Tree, radial and arc hold every node by setting
        //: `fx`/`fy` from the computed hierarchy, so this test was true for all
        //: of them at once and the whole board wore the ring that means "you
        //: pinned this". Reported on 2026-09-09: "on the other graph view
        //: types, they all have the dotted border as they are static but that
        //: shouldnt be the case".
        ctx.strokeStyle = GC.s.gcTokens.ink;
        ctx.lineWidth = 2 / k;
        ctx.setLineDash([3 / k, 2 / k]);
      } else if (node.pinned) {
        ctx.strokeStyle = GC.s.gcTokens.warn;
        ctx.lineWidth = 2 / k;
      } else if (GC_KIND_DASH[node.type]) {
        ctx.strokeStyle = GC.s.gcTokens.ink;
        ctx.lineWidth = 2 / k;
        if (node.type === "unresolved") ctx.globalAlpha *= 0.5;
        ctx.setLineDash(GC_KIND_DASH[node.type].map((v) => v / k));
      } else {
        // Unreachable while `ringed` only takes the nodes the branches above
        // name; kept so a future ring condition added to that test cannot draw
        // with whatever stroke the previous node happened to leave set.
        ctx.strokeStyle = GC.s.gcTokens.accent;
        ctx.lineWidth = 2.5 / k;
      }
      ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.globalAlpha = 1;
  }

  function gcLabelAlts(node, r, k, width, padX, half) {
    return [
        { x: node.x, y: node.y - r - 13 / k, align: "center" },
        { x: node.x + r + 6 / k, y: node.y, align: "left" },
        { x: node.x - r - 6 / k, y: node.y, align: "right" },
        //: The four corners (INBOX 493), off the dot's diagonal: a hub's
        //: lines leave it in every direction, and between two of them is
        //: often the only place its name can stand clear of all of them.
        { x: node.x + r * 0.72 + 3 / k, y: node.y + r * 0.72 + 9 / k, align: "left" },
        { x: node.x - r * 0.72 - 3 / k, y: node.y + r * 0.72 + 9 / k, align: "right" },
        { x: node.x + r * 0.72 + 3 / k, y: node.y - r * 0.72 - 9 / k, align: "left" },
        { x: node.x - r * 0.72 - 3 / k, y: node.y - r * 0.72 - 9 / k, align: "right" },
        //: Then a step further out (INBOX 693): a name may no longer sit
        //: on a dot or a line, and a hub in the middle of its cluster
        //: (the layout puts it there now) has a leaf or a spoke at every
        //: near place. Measured on the showcase notebook at the fit:
        //: without these, three of its seven category hubs went unnamed.
        { x: node.x, y: node.y + r + 27 / k, align: "center" },
        { x: node.x, y: node.y - r - 27 / k, align: "center" },
        { x: node.x + r + 20 / k, y: node.y + 12 / k, align: "left" },
        { x: node.x - r - 20 / k, y: node.y + 12 / k, align: "right" },
        { x: node.x + r + 20 / k, y: node.y - 12 / k, align: "left" },
        { x: node.x - r - 20 / k, y: node.y - 12 / k, align: "right" },
      ].map((spot) => {
        const l = spot.align === "center" ? spot.x - width / 2 : spot.align === "left" ? spot.x : spot.x - width;
        return { ...spot, left: l - padX, right: l + width + padX, top: spot.y - half, bottom: spot.y + half };
      });
  }

  //: **The free width beside each name, in screen px** (L-graph-61: every name was cut at 26 to 36
  //: characters, 14 on a phone, even at k 3.66 with room beside it). A name centred under its dot
  //: may reach the nearest other dot at its height, less 4 px; two names that then meet are the
  //: placer's to part (`gcPlaceLabels`). Halving the gap left 9 of 16 names cut at k 3.66 on 40
  //: notes, against 3 of 15. The dots are sorted by height once a frame, so each name reads only its band.
  function gcLabelRooms(f, labelled, drawn) {
    const { s, k } = f;
    const dots = drawn.map((node) => ({ node, x: node.x, y: node.y, r: gcDotR(node, s) })).sort((a, b) => a.y - b.y);
    const rooms = new Map();
    const bandPx = 20 / k;
    let reach = 0;
    for (const dot of dots) reach = Math.max(reach, dot.r);
    for (const node of labelled) {
      const r = gcDotR(node, s);
      let lo = 0, hi = dots.length;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (dots[mid].y < node.y - r - reach - bandPx) lo = mid + 1;
        else hi = mid;
      }
      let free = Infinity;
      for (let i = lo; i < dots.length && dots[i].y <= node.y + r + reach + bandPx; i++) {
        const dot = dots[i];
        if (dot.node === node || Math.abs(dot.y - node.y) > Math.max(r, dot.r) + bandPx) continue;
        free = Math.min(free, 2 * (Math.abs(dot.x - node.x) - dot.r) - 8 / k);
      }
      //: The view's own edges bound it too: a name past the edge is not read.
      const left = (node.x * k + f.t.x), right = s.dims.w - left;
      rooms.set(node, Math.max(0, Math.min(free * k, 2 * Math.min(left, right))));
    }
    return rooms;
  }

  function gcLabelItems(f, labelled, drawn, book, size, beside) {
    const { s, k, hl } = f;
    // **Labels do not stack.** Reported with a screenshot: with the Labels
    // tickbox on, a fitted map drew all of them (every board under
    // `GC_LABEL_ALL_MAX`), and in the dense middle of a force layout that is
    // a pile of overlapping words that says less than no label at all.
    //
    // So a label is drawn only if its own text box is still free. The order
    // decides which one wins the space, and it is not the order the nodes
    // happen to be in: whatever the pointer or the keyboard is on first (it
    // was asked for by name), then the search hits (the reason someone
    // typed), then the best-connected notes, which are the ones a map is
    // read by. Those two priority classes are drawn even when they clash,
    // because a label you asked for and cannot see is a bug, not tidiness.
    // The rest come back on hover or above `GC_LABEL_ZOOM`, which is the
    // gesture the map already teaches.
    //
    // The overlap test is a linear scan of what has been placed: the placed
    // set is bounded by the frame's area over a label's, a few dozen, so
    // this is thousands of number comparisons and no allocation, not the
    // quadtree it looks like it wants.
    const labelRank = (node) =>
      node.id === s.hoveredId || node.id === gcKeyboardId(s) || node.id === hl.current || node.id === f.focusId
        ? 0
        : hl.active && hl.searchOk(node)
          ? 1
          : 2;
    // **A search that matches half the notebook is not a request for half the
    // notebook's labels.** Found by the probe on the 300-note fixture:
    // searching a word every note contains made all 264 hits rank 1, and rank
    // 1 was drawn through any clash, so the pile the collision pass exists to
    // prevent came straight back through the search box. A handful of hits is
    // a question about those notes and each one keeps its label whatever it
    // lands on; past that it is a filter, and a filter's job is done by the
    // dimming, with the labels queued ahead of everything else and still
    // subject to the same test as everything else. The hovered or
    // keyboard-focused note is never in this trade: there is exactly one of
    // it, and it was pointed at.
    //: **The landmarks** are the ten best-connected notes in view, what the
    //: map is read by. They were let sit on a dot (GRAPH_PLAN.md, "Decision
    //: made, 2026-09-26"); since INBOX 693 they are not ("labels never over
    //: dots or lines", the owner), and only keep the right to the place
    //: crossing the fewest lines when none crosses none (`gcPlaceLabels`).
    //: In view, not map-wide (L-general-170): zoomed in, the map's hubs are mostly off the canvas.
    const { t } = f;
    const seen = (node) => {
      const x = node.x * k + t.x;
      const y = node.y * k + t.y;
      return x >= 0 && x <= s.dims.w && y >= 0 && y <= s.dims.h;
    };
    const links = (node) => (s.adj.get(node.id) || { size: 0 }).size;
    const ranked = drawn.filter((node) => !node._dim && links(node) >= 2 && seen(node)).sort((a, b) => links(b) - links(a));
    //: A note as well linked as the tenth is a landmark too: which of a tie is "the tenth" is only the order.
    const floor = ranked.length > GC_LABEL_LANDMARK_HUBS ? links(ranked[GC_LABEL_LANDMARK_HUBS - 1]) : 0;
    const landmarkIds = new Set(ranked.filter((node, i) => i < GC_LABEL_LANDMARK_HUBS || links(node) >= floor).map((node) => node.id));
    const hits = labelled.reduce((n, node) => n + (labelRank(node) === 1 ? 1 : 0), 0);
    const forceHits = hits <= GC_LABEL_FORCE_MAX;
    labelled.sort((a, b) => {
      const rank = labelRank(a) - labelRank(b);
      if (rank) return rank;
      //: The landmarks in view claim their space first (L-general-170).
      const mark = Number(landmarkIds.has(b.id)) - Number(landmarkIds.has(a.id));
      if (mark) return mark;
      const degreeA = (s.adj.get(a.id) || { size: 0 }).size;
      const degreeB = (s.adj.get(b.id) || { size: 0 }).size;
      return degreeB - degreeA;
    });
    book.labelsWanted = labelled.length;
    book.labelsPriority = 0;
    const padX = 4 / k;
    const padY = 2 / k;
    //: Past the name zoom (`gcDotScale` below 1) a name may cross a line (`GC_LABEL_ZOOM_SHARE`).
    const zoomed = !beside && Boolean(s.dotZoomed);
    //: **A phone's overview names its landmarks on plates** (L-graph-68, the owner's call): at the phone fit no place is
    //: free of a dot, so these may sit over dots, on their plate; every other name keeps "never over dots".
    const plate = !beside && k <= f.labelZoom && s.dims.w < 600 && (s.coarse ??= matchMedia("(pointer: coarse)").matches);
    const items = [];
    const rooms = beside ? null : gcLabelRooms(f, labelled, drawn);
    for (const node of labelled) {
      const text = GC.gcLabelText(node, s, rooms && rooms.get(node));
      // `measureText` is cheap but not free at a few hundred labels a frame,
      // and the answer only changes when the text or the zoom does. The zoom
      // is only a scale: see `gcLabelWidth` for why that is not a re-measure.
      if (node._labelText !== text || node._labelSize !== size) {
        node._labelText = text;
        node._labelSize = size;
        node._labelWidth = GC.gcLabelWidth(text, size);
      }
      const width = node._labelWidth;
      const x = beside ? node.x + gcDotR(node, s) + 7 : node.x;
      const y = beside ? node.y : node.y + gcDotR(node, s) + 13;
      const left = (beside ? x : x - width / 2) - padX;
      const rank = labelRank(node);
      if (rank < 2) book.labelsPriority += 1;
      //: **Where else the name may go** when its own place is taken. Under the
      //: dot is the web's reading position and stays first; then above it,
      //: then to its right, then to its left. Measured on the 417-note
      //: fixture at 2x: under-only named none of the ten best-connected notes
      //: in view, because in the dense middle "under" is always another dot.
      //: A tree keeps its one place (beside), which its row spacing is built
      //: around.
      const r = gcDotR(node, s);
      const half = size / 2 + padY;
      const alts = beside ? [] : gcLabelAlts(node, r, k, width, padX, half);
      // The id and the rank ride along with the geometry because the only
      // way to ask "do the labels on screen overlap" from outside a canvas is
      // to be handed the boxes: a screenshot of a pile of words and a
      // screenshot of a clean map are the same bytes to a sweep.
      items.push({
        id: node.id,
        rank,
        force: rank === 0 || (rank === 1 && forceHits),
        left,
        right: left + width + padX * 2,
        top: y - size / 2 - padY,
        bottom: y + size / 2 + padY,
        text,
        x,
        y,
        align: beside ? "left" : "center",
        alts,
        landmark: landmarkIds.has(node.id),
        plated: plate && landmarkIds.has(node.id),
        cand: Boolean(f.candIds?.has(node.id)),
        cross: zoomed,
      });
    }
    return items;
  }

  function gcSeatLabels(f, labelled, drawn) {
    const { s, ctx, k, t, over, curvedLinks } = f;
    // --- labels -------------------------------------------------------------
    //: What the debug surface and the fit balance read is the scene's labels; the
    //: last hover frame's are kept apart (`hoverLabelBoxes`) so the fit never reads them.
    const book = over ? (s.hoverBook = {}) : s;
    //: **The dim layer places no labels, so it must not clear the scene's** (L-graph-37 painted the
    //: map in layers: the rest pass seated the names, then the dim pass wiped them, and the debug
    //: surface and the fit balance read 0 drawn of 0 wanted).
    if (s.paintMode !== "dim") {
      book.labelsWanted = 0;
      book.labelsDrawn = 0;
      book.labelsPriority = 0;
      // Cleared per frame, not only written per frame: a map whose labels have
      // just been switched off would otherwise report the boxes of the last frame
      // that had any.
      book.labelBoxes = [];
    }
    let placedLabels = [];
    if (labelled.length && s.paintMode !== "dim") {
      const size = 12 / k;
      // Divided by the zoom so a label is a constant size on screen: the whole
      // context is scaled by k, and a fixed font size would make labels grow
      // with the map until three of them filled the card.
      ctx.font = `500 ${size}px ${GC.s.gcTokens.font}`;
      // A tree's rows are 34px apart, so a label under the node lands on the
      // next row's; beside it is the only place it fits. The web spreads in two
      // dimensions and reads better with the label under the dot. (Radial and
      // arc labels are centred under the node here rather than rotated onto the
      // spoke, which is the one place this renderer is visibly plainer than the
      // SVG one: recorded in GRAPH_PLAN.md's "Built" section.)
      const beside = Boolean(s.tree) && !s.tree.radial && (!s.tree.arc || s.tree.vertical);
      ctx.textAlign = beside ? "left" : "center";
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
      ctx.lineWidth = 3 / k;
      ctx.strokeStyle = GC.s.gcTokens.card;
      ctx.fillStyle = GC.s.gcTokens.ink;
      const items = gcLabelItems(f, labelled, drawn, book, size, beside);
      //: The dots a label may not cover: every note drawn this frame, at the
      //: size it is drawn (hover growth included).
      const discs = drawn.map((node) => ({
        id: node.id,
        x: node.x,
        y: node.y,
        r: gcDotR(node, s),
      }));
      // `paint-order: stroke` on `.graph-label`, the halo goes down first so a
      // label stays legible over an edge or another node.
      //: Not while the layout is still moving (or a dot is being dragged):
      //: every position would change the grid each frame, at 1.5ms a build on
      //: 1,100 links, for names that are moving anyway. The names step to
      //: their clear places when it settles, cross-fading (`gcDrawLabels`).
      //: The hover places its few labels against its own notes only: no line grid.
      //: Names keep off the lines once the layout is at rest, or nearly so on
      //: a map cheap to draw: rebuilt per tick it was a fifth of each tick's
      //: draw at 2,000 notes (audit 1029 row 35).
      const costly = s.layoutRunning && gcTickSnaps(s);
      const lines = over || s.tree || s.dragNode || costly || s.alpha > 0.03 ? null : gcLineGrid(s, curvedLinks);
      // The canvas itself, a few pixels in: a name is never cut by its edge
      // (INBOX 693, labels "cut by the viewport"; `gcPlaceLabels`).
      const inset = 4 / k;
      const frame = {
        left: -t.x / k + inset,
        top: -t.y / k + inset,
        right: (s.dims.w - t.x) / k - inset,
        bottom: (s.dims.h - t.y) / k - inset,
      };
      //: The card is placed first so the names are seated around where it is
      //: (INBOX 1744: dot names ran under the hover card).
      GC.gcHoverCardFrame(s);
      const blocked = [...(s.topicPlates || []), ...gcOverlayBoxes(s, t), ...gcCat.cardBoxes(s, t)];
      const placed = gcPlaceLabels(items, discs, lines ? (box, limit) => gcBoxLineCount(lines, box, limit) : null, blocked, frame, f.candCap, GC.gcLabelFar);
      placedLabels = placed;
      book.labelBoxes = placed;
      book.labelsDrawn = placed.length;
    }
    return { book, placedLabels };
  }

  function gcDrawScorePills(f, drawn, book) {
    const { s, ctx, k, layer, fadeStep, scoreFor } = f;
    // --- the pointed-at note's similarity scores -------------------------------
    //: Kumu's focus and Obsidian's hover both answer "what is this one joined
    //: to"; a similarity line also has "how closely", which a line's weight
    //: only ranks. So the note in focus writes the number on each of its
    //: similarity lines, at the middle, as a small pill over everything else
    //: (the lines it sits on are the only ones not dimmed). A percentage
    //: rather than a cosine, because "72%" reads and "0.72" is a statistic.
    //: The pills fade in with the note they belong to, and the last note's
    //: fade out where they were (see GC_FADE_MS).
    if (layer) s.simScoreLabels = [];
    if (!layer && scoreFor !== s.pillFor) {
      if (s.pillDrawn?.length && s.pillA > 0) s.pillGhost = { list: s.pillDrawn, a: s.pillA };
      s.pillA = 0;
      s.pillFor = scoreFor;
      s.pillDrawn = [];
    }
    if (!layer && s.pillGhost) {
      s.pillGhost.a = gcFadeToward(s.pillGhost.a, 0, fadeStep);
      if (s.pillGhost.a > 0) {
        f.fading = true;
        ctx.font = `600 ${11 / k}px ${GC.s.gcTokens.font}`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        for (const pill of s.pillGhost.list) GC.gcDrawPill(ctx, pill, k, gcSmooth(s.pillGhost.a));
      } else {
        s.pillGhost = null;
      }
    }
    if (s.simScoreLabels.length) {
      s.pillA = gcFadeToward(s.pillA || 0, 1, fadeStep);
      if (s.pillA < 1) f.fading = true;
      s.pillDrawn = [];
      const size = 11 / k;
      ctx.font = `600 ${size}px ${GC.s.gcTokens.font}`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      //: Obstacles: the labels this frame placed, the pills placed so far, and
      //: every drawn dot at the size it is drawn plus a hair of clearance.
      const boxes = book.labelBoxes.slice();
      //: A dimmed dot is drawn at 20% and is not what the reader is looking
      //: at, so a pill may sit over it; a lit one may not.
      const dots = drawn
        .filter((node) => !node._dim)
        .map((node) => ({ x: node.x, y: node.y, r: gcDotR(node, s) + 2 / k }));
      // Strongest first, so if space runs out it is the weakest that overlaps.
      const pills = s.simScoreLabels.slice().sort((p, q) => q.score - p.score);
      s.simScoreLabels = [];
      for (const pill of pills) {
        const text = `${Math.round(pill.score * 100)}%`;
        const w = ctx.measureText(text).width + 8 / k;
        const h = size + 5 / k;
        const spot = gcPlacePill(pill.from, pill.to, w, h, boxes, dots);
        if (!spot.placed) continue;
        boxes.push(spot);
        s.simScoreLabels.push({ id: pill.to.id, score: pill.score, ...spot });
        const drawn = { spot, w, h, text };
        s.pillDrawn.push(drawn);
        GC.gcDrawPill(ctx, drawn, k, gcSmooth(s.pillA));
      }
    }
  }

  function gcFrameEnd(f, drawn) {
    const { s, ctx, k, t, hl, over, layer, started, easing, gliding, labelBase, othersFading, placedLabels, fading } = f;
    ctx.restore();
    if (layer) return;
    GC.gcHoverCardFrame(s);
    if (s === gcTab && typeof graphPopupId !== "undefined" && graphPopupId !== null) placeGraphPopup();
    s.timing.lastFrame = performance.now() - started;
    s.timing.frames += 1;
    // **Only a frame with something in it stops the clock.** A frame drawn
    // before the first positions exist is a blank canvas, and calling that "the
    // first frame" would be measuring nothing and reporting a good number for
    // it: the exact shape of self-deception the gate exists to prevent.
    if (!s.timing.firstFrame && s.timing.dataAt && drawn.length) {
      s.timing.firstFrame = performance.now() - s.timing.dataAt;
    }
    //: One more frame while the hover is still growing or shrinking. Nothing
    //: is scheduled once `gcHoverStep` reports it has arrived, so an idle graph
    //: costs no frames at all.
    s.pathsStale = gliding && Boolean(s.glideMs);
    const busy = fading || gliding || s.bornPending;
    if (over) s.overBusy = busy || easing;
    const namesOnly =
      labelBase && !othersFading && !gliding && !s.bornPending && !easing && !s.pillGhost && !s.simScoreLabels.length &&
      s.hoveredId == null && !s.layoutRunning && !s.dragNode;
    s.labelFrame = namesOnly
      ? { base: labelBase, placed: placedLabels, k, x: t.x, y: t.y, w: s.dims.w, h: s.dims.h, dpr: s.dpr, tokens: GC.s.gcTokens }
      : null;
    if (!s.paintMode) {
      //: Nothing but the hover is left moving: the next frame can be composed,
      //: from the hover this one showed.
      s.sceneStale = busy;
      if (!busy) GC.gcSceneWarm(s);
      s.dimA = hl.hovering || hl.searching ? 1 : 0;
      s.overCentres = new Map(hl.hovering ? [[s.hoveredId, 1]] : []);
    }
    //: A fade of the whole map keeps painting whole frames; a hover's ease, or
    //: anything the hover layer moves, asks for a composed one.
    const cheap = over || !busy;
    //: **A frame that asks for itself has an end** (INBOX 1630, "raf 278ms on
    //: graph ... 53 calls/s" while still): a fade or a hover ease lasts under a
    //: fifth of a second, so a map still asking for its own next frame after
    //: 300 of them in a row has a value that is not landing. The next
    //: frame lands every fade at once (`s.fadeSnap`); if it is still asking
    //: after that, the loop stops and waits for the next real change.
    //: INBOX 1643 ("54 calls/s" for 10 s after that cap): the cap skipped a
    //: glide and a fade-in, which are the other two things a frame asks for
    //: itself, so a value stuck there still drew every frame. All four count
    //: now, and any request from outside the draw (a tick, a pointer, a
    //: resize) starts the count again (`gcRequestDraw`), so a tick-driven glide
    //: is never cut short; only a chain the draw keeps going alone is.
    if (easing || fading || gliding || s.bornPending) {
      s.selfFrames = (s.selfFrames || 0) + 1;
      if (s.selfFrames === gcRequestDraw.selfCap) {
        s.fadeSnap = true;
        gcGlideFinish(s);
        for (const node of s.nodes) node._born = undefined;
      } else if (s.selfFrames > gcRequestDraw.selfCap) {
        s.selfFrames = 0;
        return;
      }
    } else {
      s.selfFrames = 0;
    }
    s.drawAsking = true;
    try {
      if (cheap && (easing || busy)) gcRequestDraw(s, true);
      else if (namesOnly) {
        //: Its own next frame, so the kept canvas stays (`gcRequestDraw`).
        s.labelAsking = true;
        gcRequestDraw(s, true);
      } else if (easing || fading || gliding || s.bornPending) gcRequestDraw(s);
    } finally {
      s.labelAsking = false;
      s.drawAsking = false;
    }
  }

  Object.assign(GC, { gcAddLandmarkLabels, gcDrawRings, gcDrawScorePills, gcFrameEnd, gcLabelRooms, gcPaintNodes, gcSeatLabels });
})();
