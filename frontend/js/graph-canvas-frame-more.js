// Tessellate: the graph canvas, the frame's later passes (graph-canvas.js and its siblings).
//
// Landmark labels, node painting, rings, label seating, score pills and the frame's end.

(() => {
  const GC = window.GraphCanvasKit;
  const {
    gcDotR, GC_KIND_DASH, GC_LABEL_ALL_MAX, GC_LABEL_ALL_SMALL, GC_LABEL_FORCE_MAX, GC_LABEL_HUB_DEGREE, GC_LABEL_ITEMS_MAX, GC_LABEL_LIST_MAX,
    GC_LABEL_LANDMARKS, GC_LABEL_LANDMARK_HUBS, GC_LABEL_LANDMARK_SHARE, GC_LABEL_SPARE_FACTOR, GC_LOD_PX, GC_MIN_DOT_PX, gcBornAlpha,
    gcBoxLineCount, gcCat, gcDegreeOrder, gcDrawLeaving, gcDrawnOrder, gcFadeToward, gcGlideFinish, gcHoverMark, gcKeyboardId, gcLineGrid,
    gcLitAlpha, gcNodeSprite, gcOverlayBoxes, gcPlaceLabels, gcPlacePill, gcRequestDraw, gcSmooth, gcTab, gcTickSnaps,
  } = GC;

  //: **How many names the overview asks for: a share of the notes, and no more than the map has room for**
  //: (28,000 px a name). The owner has said it three times: 0.3.31 ("the labels on the graph are a bit much"),
  //: INBOX 693 (hubs only by default) and 2026-12-22 ("my graph looks really busy again"). The last came back
  //: because a rule here asked for every name on a map of 100 notes or fewer, for an audit that read bare dots as
  //: a fault. A bare dot is the design: zoom, hover, focus and search name it, and Text fade names them all.
  //: `tests/test_graph_calm_1222.py` holds the share.
  function gcLandmarkCount(s, big, grouped) {
    const room = Math.max(5, Math.floor((s.dims.w * s.dims.h) / 28000));
    return Math.min(room, big || grouped ? GC_LABEL_LANDMARKS : Math.max(8, Math.round(s.nodes.length * GC_LABEL_LANDMARK_SHARE)));
  }

  function gcPhoneMap(s) {
    return s.dims.w < 600 && (s.coarse ??= matchMedia("(pointer: coarse)").matches);
  }

  function gcAddLandmarkLabels(f, labelled, drawn) {
    const { s, k, labelsOn, labelZoom } = f;
    //: The overview's landmarks: see GC_LABEL_LANDMARKS. Only when the zoom gate
    //: is what kept every other label off, and only notes with a real
    //: neighbourhood (degree 2 or more), so a map of islands does not name
    //: twelve arbitrary dots. They join the queue below as ordinary labels:
    //: the collision pass decides whether each has room.
    if (!labelsOn || labelled.length >= drawn.length) return;
    if (GC.gcNamesItself(s)) return GC.gcAddMapLabels(s, labelled, drawn);
    //: **A tree's rows and columns are spaced for names** (graph-tree-wrap.js), so every note asks for its place beside
    //: its dot (the owner, 2026-12-22: most dots had none; the third below queued 21 of 63) and takes it where free.
    //: A Treemap's rows the same.
    if (GC.GC_LISTS.has(s.layoutKind)) return GC.gcAddEveryLabel(f, labelled, drawn);
    if (k <= labelZoom && s.nodes.length > GC_LABEL_ALL_SMALL) {
      const already = new Set(labelled.map((node) => node.id));
      const degree = (node) => GC.gcNameWeight(node, s);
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
      const count = gcLandmarkCount(s, big, grouped);
      const heads = grouped && !big; // hubs only, a head for each category
      const minDegree = big ? 2 : 0;
      let pool;
      if (!heads) {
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
      if (heads) {
        const top = new Map();
        for (const node of pool) {
          const best = top.get(node.category || "");
          if (degree(node) >= 2 && (!best || degree(node) > degree(best))) top.set(node.category || "", node);
        }
        const first = new Set(top.values());
        pool = pool.filter((node) => first.has(node) || degree(node) >= GC_LABEL_HUB_DEGREE);
        pool.sort((a, b) => Number(first.has(b)) - Number(first.has(a)) || degree(b) - degree(a));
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
    //: A big tree opens at 0.5, its dots 4 to 6 px: plain ones, as at the 0.35 it opened at before (L-graph-2702).
    const plain = s.layoutKind === "tree" && s.nodes.length > GC_LABEL_ALL_MAX ? 1.5 : 1;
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
        if (rWorld * pixelScale < GC_LOD_PX * plain && !node._grow) {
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
      ctx.fillStyle = GC.gcLodInk(s, batch.colour);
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

  //: **What a dot is, told inside it**: a thing that is not a note is an open ring of its colour, a note held in
  //: place has a pinhole. Both were strokes round the dot that at 6px read as grit, and as a selection. Held is said
  //: in the force layout only: every other one holds each node by `fx` (2026-09-09: "they all have the dotted border").
  //: A favourite has no mark on the map (the owner, 2026-12-24, of its gold ring: "i dont like it", and of the star
  //: that took its place: "i dont like the star icon"): it is named sooner, and its card says it is one.
  function gcDrawInsets(f, ringed) {
    const { s, ctx, litAlpha } = f;
    ctx.fillStyle = GC.s.gcTokens.card;
    for (const item of ringed) {
      const node = item.node;
      const held = node.fx != null && s.layoutKind === "force";
      if ((!held && !GC_KIND_DASH[node.type]) || node.type === "contact" || gcTess.outline(s, node)) continue;
      ctx.globalAlpha = litAlpha(node._lit) * item.ringFade;
      const r = gcDotR(node, s);
      ctx.beginPath();
      ctx.arc(node.x, node.y, r * (GC_KIND_DASH[node.type] ? 0.52 : 0.3), 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function gcDrawRings(f, ringed) {
    const { s, ctx, k, over, litAlpha } = f;
    // The ordinary ring (`.graph-core { stroke: var(--card) }`) in one pass.
    ctx.globalAlpha = 1;
    if (!over) { GC.gcDrawSelection(ctx, k, s); GC.gcDrawTraceEnds(ctx, k, s); }
    if (!s.paintMode) GC.gcDrawLasso(ctx, k, s);
    //: A grouped Matrix is walked by its squares, which it lights itself: the note standing in for a category is not ringed.
    if (s.tree?.matrix?.mode === "groups") return;
    gcDrawInsets(f, ringed);
    for (const item of ringed) {
      const node = item.node;
      ctx.globalAlpha = litAlpha(node._lit) * item.ringFade;
      const tile = gcTess.outline(s, node); //: A Tessellation note's ring is its tile's edge (L-graph-131): no dot to ring.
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
      } else if (node.type === "contact" || (tile && (node.pinned || GC_KIND_DASH[node.type]))) {
        //: A tile has no dot to cut a mark out of, so its edge says it.
        ctx.strokeStyle = GC.s.gcTokens.ink;
        ctx.lineWidth = (tile ? 1.25 : 2) / k;
        if (tile) ctx.globalAlpha *= 0.6;
        ctx.setLineDash((GC_KIND_DASH[node.type] || []).map((v) => v / k));
      } else if (node.pinned || node.fx != null || GC_KIND_DASH[node.type]) {
        continue; //: told inside the dot (`gcDrawInsets`)
      } else {
        // Unreachable while `ringed` only takes the nodes the branches above
        // name; kept so a future ring condition added to that test cannot draw
        // with whatever stroke the previous node happened to leave set.
        ctx.strokeStyle = GC.s.gcTokens.accent;
        ctx.lineWidth = 2.5 / k;
      }
      ctx.stroke(...(tile ? [tile] : []));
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

  //: The selected and pointed-at names, a few hits, and a shared trait's hub, whose spokes say nothing without its name.
  const gcNamedAnyway = (node, rank, forceHits) => rank === 0 || node.type === "trait" || (rank === 1 && forceHits);

  //: Which claim a name makes on room: 0 asked for by name, 1 a search hit, 2 the rest.
  function gcLabelRankOf(f) {
    const { s, hl } = f;
    return (node) =>
      node.id === s.hoveredId || node.id === gcKeyboardId(s) || node.id === hl.current || node.id === f.focusId
        ? 0
        : hl.active && hl.searchOk(node)
          ? 1
          : 2;
  }

  function gcLandmarksInView(f, drawn) {
    const { s, k } = f;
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
    const links = (node) => GC.gcNameWeight(node, s);
    //: Each note's link count is read once (L-graph-1506: the sort read it at every comparison, 2,000 notes in view).
    const ranked = drawn.filter((node) => !node._dim && seen(node)).map((node) => [node, links(node)]).filter((e) => e[1] >= 2).sort((a, b) => b[1] - a[1]);
    //: A note as well linked as the tenth is a landmark too: which of a tie is "the tenth" is only the order.
    const floor = ranked.length > GC_LABEL_LANDMARK_HUBS ? ranked[GC_LABEL_LANDMARK_HUBS - 1][1] : 0;
    const landmarkIds = new Set(ranked.filter((e, i) => i < GC_LABEL_LANDMARK_HUBS || e[1] >= floor).map((e) => e[0].id));
    return { seen, links, landmarkIds };
  }

  //: A list (Tree, Treemap) asks for each category's names in turn: in one order the categories at the end of it
  //: got none of the frame's items, bare dots under three headings (413 notes, 2026-12-27).
  function gcTakeTurns(keyed) {
    const seen = new Map();
    for (const key of keyed) {
      const of = key.node.category || "";
      key.turn = seen.get(of) || 0;
      seen.set(of, key.turn + 1);
    }
    return keyed.sort((a, b) => a.rank - b.rank || a.turn - b.turn);
  }

  //: The queue in the order it claims room (`seatable`), and who in it is asked for or a landmark.
  function gcLabelQueue(f, labelled, drawn, book, beside) {
    const { s } = f;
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
    const labelRank = gcLabelRankOf(f);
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
    const { seen, links, landmarkIds } = gcLandmarksInView(f, drawn);
    //: Each name's sort key is read once, not at each comparison (L-graph-1506: 2,000 search hits read it 44,000 times).
    const keyed = labelled.map((node) => ({ node, rank: labelRank(node), mark: landmarkIds.has(node.id) ? 0 : 1, links: links(node) }));
    const hits = keyed.reduce((n, key) => n + (key.rank === 1 ? 1 : 0), 0);
    const forceHits = hits <= GC_LABEL_FORCE_MAX;
    //: The landmarks in view claim their space first (L-general-170), then the best-connected.
    keyed.sort((a, b) => a.rank - b.rank || a.mark - b.mark || b.links - a.links);
    const list = GC.GC_LISTS.has(s.layoutKind);
    if (list) gcTakeTurns(keyed);
    keyed.forEach((key, i) => (labelled[i] = key.node));
    book.labelsWanted = labelled.length;
    book.labelsPriority = 0;
    //: Only the ranked head becomes items (L-graph-97), and no dot off the canvas is named (audit c3).
    const seatable = labelled.slice(0, list ? GC_LABEL_LIST_MAX : GC_LABEL_ITEMS_MAX).filter((node) => beside || seen(node));
    return { items: [], made: 0, at: new Map(), seatable, labelRank, forceHits, landmarkIds };
  }

  //: A name's own place: its treemap cell, beside its dot (the plate clears the dot at any zoom), or under it.
  function gcNamePlace(f, node, seat, beside, width, padX) {
    if (seat) return { x: seat.x, y: node.y, left: seat.left, align: seat.align };
    if (!beside) return { x: node.x, y: node.y + gcDotR(node, f.s) + 13, left: node.x - width / 2 - padX, align: "center" };
    const x = node.x + gcDotR(node, f.s) + padX + 3 / Math.min(1, f.k);
    return { x, y: node.y, left: x - padX, align: "left" };
  }

  //: The queue's names as boxes, or null when `pause` says the slice is spent: `held` keeps the queue and
  //: the place reached. Cutting and measuring a few hundred names was one 98 ms task on 3,000 notes settling.
  //: `held.at` takes where each named dot stood when its box was made, which `gcSeatMoved` carries the box from.
  function gcLabelItems(f, labelled, drawn, book, size, beside, held = {}, pause = () => false) {
    const { s, k } = f;
    if (!held.items) {
      Object.assign(held, gcLabelQueue(f, labelled, drawn, book, beside));
      if (pause()) return null;
    }
    const { items, seatable, labelRank, forceHits, landmarkIds } = held;
    const padX = 4 / k;
    const padY = GC.gcNamePad(s) / k;
    //: Past the name zoom (`gcDotScale` below 1) a name may cross a line (`GC_LABEL_ZOOM_SHARE`).
    const zoomed = !beside && Boolean(s.dotZoomed);
    //: **A phone's overview names its landmarks on plates** (L-graph-68, the owner's call): at the phone fit no place is
    //: free of a dot, so these may sit over dots, on their plate; every other name keeps "never over dots".
    const overview = !beside && k <= f.labelZoom;
    const plate = overview && gcPhoneMap(s);
    //: The overview at rest: a name stands clean beside its own dot or waits for the zoom (`gcPlaceLabels`).
    const rest = overview && !s.tree;
    //: Beside-dot layouts have their rows' room; a name under its dot has what its neighbours leave.
    if (held.rooms === undefined) {
      held.rooms = beside ? null : gcLabelRooms(f, seatable, drawn);
      if (pause()) return null;
    }
    const rooms = held.rooms;
    let done = held.made;
    for (const node of seatable) {
      if (done-- > 0) continue;
      held.made += 1;
      held.at.set(node.id, [node.x, node.y]);
      let text = GC.gcLabelText(node, s, rooms && rooms.get(node));
      // `measureText` is cheap but not free at a few hundred labels a frame,
      // and the answer only changes when the text or the zoom does. The zoom
      // is only a scale: see `gcLabelWidth` for why that is not a re-measure.
      if (node._labelText !== text || node._labelSize !== size) {
        node._labelText = text;
        node._labelSize = size;
        node._labelWidth = GC.gcLabelWidth(text, size);
      }
      const seat = beside && s.tree.treemap?.length ? GC.gcTreemapSeat(s, node, size, padX) : null;
      if (seat === false) continue;
      if (seat) text = node._labelText;
      const width = node._labelWidth;
      const { x, y, left, align } = gcNamePlace(f, node, seat, beside, width, padX);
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
      const tall = GC.gcNameTall(seat, size);
      const half = size / 2 + padY;
      const alts = beside ? [] : gcLabelAlts(node, r, k, width, padX, half);
      // The id and the rank ride along with the geometry because the only
      // way to ask "do the labels on screen overlap" from outside a canvas is
      // to be handed the boxes: a screenshot of a pile of words and a
      // screenshot of a clean map are the same bytes to a sweep.
      items.push({
        id: node.id,
        rank,
        force: gcNamedAnyway(node, rank, forceHits),
        left,
        right: left + width + padX * 2,
        top: y - tall - padY,
        bottom: y + tall + padY,
        text,
        x,
        y,
        align,
        alts,
        landmark: landmarkIds.has(node.id),
        plated: plate && landmarkIds.has(node.id),
        cand: Boolean(f.candIds?.has(node.id)),
        cross: zoomed,
        rest,
      });
      //: Asked after every name: one with a room cut not counted yet walks every preview (`gcLabelTail`).
      if (held.made < seatable.length && pause()) return null;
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
    //: A layout whose dots stand in rows seats its own names (graph-row-names.js).
    const rows = GC.gcRowNames(f, drawn, book);
    if (rows) return { book, placedLabels: rows };
    if (labelled.length && s.paintMode !== "dim") {
      const size = 12 / k;
      // Divided by the zoom so a label is a constant size on screen: the whole
      // context is scaled by k, and a fixed font size would make labels grow
      // with the map until three of them filled the card.
      ctx.font = `500 ${size}px ${GC.s.gcTokens.font}`;
      // A tree's rows are 34px apart, so a label under the node lands on the next row's; beside it is the only
      // place it fits. The web reads better with the label under the dot. (Radial and arc labels are centred
      // under the node rather than rotated onto the spoke: GRAPH_PLAN.md's "Built" section.)
      //: **The Map of meaning is a web, not rows** (L-graph-86, the owner: the map "is hard to read"):
      //: beside its dot, a name had that one place, and 5 of 15 on 41 notes found it taken.
      const beside = Boolean(s.tree) && !s.tree.map && !s.tree.radial;
      ctx.textAlign = beside ? "left" : "center";
      ctx.textBaseline = "middle";
      ctx.lineJoin = "round";
      ctx.lineWidth = 3 / k;
      ctx.strokeStyle = GC.s.gcTokens.card;
      ctx.fillStyle = GC.s.gcTokens.ink;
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
      //: Decided here, built by the seating (`gcSeatStep`): on a sliced map the first build is a slice of its own.
      //: The Map of meaning keeps its names off the lines within a group (L-graph-86; `gcLineGrid` skips those between).
      const lineless = Boolean(over || (s.tree && !s.tree.map) || s.dragNode || costly || s.alpha > 0.03);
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
      const job = { f, s, labelled, drawn, book, size, beside, lineless, curvedLinks, frame, blocked, slice: { i: 0, cand: 0, plated: 0, pause: () => false } };
      if (gcSeatSlices(f)) return { book, placedLabels: gcSeatSliced(job) };
      if (!gcSeatRest(job)) gcSeatStep(job, job.slice.pause);
      placedLabels = job.placed;
      book.labelBoxes = placedLabels;
      book.labelsDrawn = placedLabels.length;
      //: A scene seating made in the frame (a drag) is kept as a finished one, and one still in slices,
      //: made from older inputs, is dropped.
      if (!over && !s.paintMode && s.size === "full") {
        s.seatJob = null;
        const { labelsWanted: wanted, labelsPriority: priority } = book;
        s.seatKept = { sig: gcSeatSig(job), nodes: s.nodes, k, t, walls: blocked, frame, at: job.at, placed: placedLabels, wanted, priority };
      }
    }
    return { book, placedLabels };
  }

  //: **Label seating in slices on a map dear to draw** (L-graph-67: 2,000 notes at 4x CPU seated every
  //: name inside the frame, 118 to 150 ms on the first frame and 16 to 64 ms on each of the twenty after
  //: it, most of them a fade or a fit glide over an unchanged seating). There the seating runs between
  //: frames in slices of `GC_SEAT_SLICE_MS`, and each frame draws the last finished seating, moved with
  //: its dots; when a seating finishes the map is drawn again, and a frame whose inputs (`gcSeatSig`)
  //: are those of the kept seating starts none. A seating cut into slices is the seating the frame would
  //: have made (`gcPlaceLabels`' `slice`), so the map at rest is named exactly as before. A fit's balance
  //: check waits for the seating it reads (`gcSeatPending`); a hover, the keyboard, a drag, a layer and a pane seat in the frame.
  const GC_SEAT_SLICE_MS = 16;
  const GC_SEAT_SLICE_NODES = 1000;
  //: A map's first seating measures every name cold (L-graph-6800: 250 notes at 4x CPU, 107 to 184 ms in the
  //: first frame), so from this size it runs in slices too and the names arrive just after the dots.
  const GC_SEAT_FIRST_NODES = 100;

  function gcSeatSlices(f) {
    const { s } = f;
    //: A name pointed at, or the keyboard's, is drawn in the frame that asks for it.
    if (f.over || s.size !== "full" || s.dragNode || s.paintMode || s.hoveredId != null || gcKeyboardId(s) != null) return false;
    return gcTickSnaps(s) || s.nodes.length >= (s.seatKept ? GC_SEAT_SLICE_NODES : GC_SEAT_FIRST_NODES);
  }

  //: One step of a seating: the label boxes, then the dots and the line grid, then the placing,
  //: which resumes from `job.slice`. True when the seating is done (`job.placed`).
  function gcSeatStep(job, pause) {
    const { f, s } = job;
    if (!job.items) {
      job.held ||= {};
      job.items = gcLabelItems(f, job.labelled, job.drawn, job.book, job.size, job.beside, job.held, pause);
      if (!job.items) return false;
      job.at = job.held.at;
      if (pause()) return false;
    }
    if (!job.discs) {
      //: The dots a label may not cover: every note drawn this frame, at the
      //: size it is drawn (hover growth included).
      job.discs = job.drawn.map((node) => ({ id: node.id, x: node.x, y: node.y, r: gcDotR(node, s) }));
      if (pause()) return false;
    }
    if (job.lines === undefined) {
      job.lines = job.lineless ? null : gcLineGrid(s, job.curvedLinks);
      if (pause()) return false;
    }
    const { items, discs, lines } = job;
    job.placed = gcPlaceLabels(items, discs, lines ? (box, limit) => gcBoxLineCount(lines, box, limit) : null, job.blocked, job.frame, f.candCap, job.slice);
    return Boolean(job.placed);
  }

  //: **The rest layer's bands share one seating** (L-graph-83: the hover warm paints the rest layer in
  //: eight bands, and each seated every name again, 18 to 41 ms a band at 4x CPU on 2,000 notes). A band
  //: whose inputs (`gcSeatSig`) are those of the last rest seating takes it; any other seats and is kept.
  function gcSeatRest(job) {
    const { s, book } = job;
    if (s.paintMode !== "rest") return false;
    const sig = gcSeatSig(job);
    const kept = s.seatRest;
    if (kept && kept.nodes === s.nodes && kept.sig === sig) {
      job.placed = kept.placed;
      book.labelsWanted = kept.wanted;
      book.labelsPriority = kept.priority;
      return true;
    }
    gcSeatStep(job, job.slice.pause);
    s.seatRest = { sig, nodes: s.nodes, placed: job.placed, wanted: book.labelsWanted, priority: book.labelsPriority };
    return true;
  }

  //: What a seating is made from, as one string: the camera, the canvas, every drawn dot's place and
  //: size, which notes are queued and which are asked for, what no name may cover, and the line switch.
  function gcSeatSig(job) {
    const { f, s, labelled, drawn, blocked } = job;
    const { k, t, hl } = f;
    let sum = 0;
    for (const node of drawn) if (Number.isFinite(node.x)) sum += node.x * 1.618 + node.y * 0.577 + gcDotR(node, s) * 0.31;
    const asked = [s.hoveredId, gcKeyboardId(s), hl.current, f.focusId, f.candCap, f.candIds?.size, f.labelZoom, s.dotZoomed];
    const hits = hl.active ? labelled.map((node) => (hl.searchOk(node) ? 1 : 0)).join("") : "";
    const walls = blocked.map((b) => `${b.left},${b.top},${b.right},${b.bottom}`).join(";");
    return [k, t.x, t.y, s.dims.w, s.dims.h, job.beside, job.lineless, job.curvedLinks, s.timeCutoff, GC.s.gcTokens.font, sum, drawn.length, asked.join(), hits, walls, labelled.map((node) => node.id).join()].join("|");
  }

  //: The frame's names on a sliced map: the kept seating when nothing it was made from has moved, else
  //: that seating carried along with its dots (and scaled with the zoom) while a new one is made.
  function gcSeatSliced(job) {
    const { s, book } = job;
    const sig = gcSeatSig(job);
    const kept = s.seatKept;
    const same = kept && kept.nodes === s.nodes && kept.sig === sig;
    const near = !same && gcSeatNear(kept, job, sig);
    if (!same && !near && (!s.seatJob || s.seatJob.nodes !== s.nodes)) gcSeatStart(job, sig);
    if (!kept) return [];
    const placed = same ? kept.placed : gcSeatMoved(kept, s, job.f.k);
    book.labelsWanted = kept.wanted;
    book.labelsPriority = kept.priority;
    book.labelBoxes = placed;
    book.labelsDrawn = placed.length;
    return placed;
  }

  //: **A camera moved under 1% keeps its names** (L-graph-82): each nudge of a settle's fit reseated and
  //: faded every name, 320 to 420 ms a frame at 4x CPU on 2,000 notes; at rest the kept seating is carried.
  function gcSeatNear(kept, job, sig) {
    const { s } = job;
    if (!kept || kept.nodes !== s.nodes || s.layoutRunning || s.dragNode) return false;
    return Math.abs(job.f.k / kept.k - 1) < 0.01 && gcSeatLoose(kept.sig) === gcSeatLoose(sig) && gcSeatClear(kept, job);
  }

  //: Whether the kept names may stay under the camera as it is now: what no name may cover is still there,
  //: and no name, carried to where its dot is, has come under it or past the canvas's edge. A panel keeps its place
  //: on the screen and a topic's plate its place on the map, so each is looked for in both: held to the map's units
  //: alone, a nudge of 4 px moved every panel and seated every name again, a second whole paint of a map
  //: just shown (L-general-3214).
  function gcSeatClear(kept, job) {
    const { frame, blocked, f } = job;
    const at = (t, k, b) => [b.left * k + t.x, b.top * k + t.y, b.right * k + t.x, b.bottom * k + t.y].map(Math.round).join();
    const plain = { x: 0, y: 0 };
    const [onScreen, onMap] = [new Set(blocked.map((b) => at(f.t, f.k, b))), new Set(blocked.map((b) => at(plain, 1, b)))];
    if (!kept.walls.every((b) => onScreen.has(at(kept.t, kept.k, b)) || onMap.has(at(plain, 1, b)))) return false;
    const meets = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
    const free = (n, box, walls) => n.left >= box.left && n.right <= box.right && n.top >= box.top && n.bottom <= box.bottom && !walls.some((b) => meets(n, b));
    //: A name seated in the way (one always named) is no worse off there now.
    const held = new Set(kept.placed.filter((n) => !free(n, kept.frame, kept.walls)).map((n) => n.id));
    return gcSeatMoved(kept, job.s, f.k).every((n) => held.has(n.id) || free(n, frame, blocked));
  }

  //: A seating's inputs without the camera (zoom, pan), the dot sum, whose radii follow the zoom, and the
  //: walls, which move with the camera (`gcSeatClear` reads those).
  function gcSeatLoose(sig) {
    return sig.split("|").filter((_, i) => i > 2 && i !== 10 && i !== 14).join("|");
  }

  function gcSeatStart(job, sig) {
    const { s } = job;
    job.sig = sig;
    job.nodes = s.nodes;
    job.book = {};
    s.seatJob = job;
    const run = () => {
      if (s.seatJob !== job) return;
      const end = performance.now() + GC_SEAT_SLICE_MS;
      //: The placing reads the slice's own `pause`, so it is set there: left as the frame's (never), a
      //: sliced seating placed every name in one task, 77 ms of it on 3,000 notes.
      job.slice.pause = () => performance.now() > end;
      if (!gcSeatStep(job, job.slice.pause)) {
        setTimeout(run, 0);
        return;
      }
      s.seatJob = null;
      const { nodes, f: { k, t }, blocked: walls, frame, at, placed, book: { labelsWanted: wanted, labelsPriority: priority } } = job;
      s.seatKept = { sig, nodes, k, t, walls, frame, at, placed, wanted, priority };
      //: A fit waiting on these names moves first, so one frame draws both (L-graph-2601).
      GC.gcFitWhenSeated(s, job.placed);
      gcRequestDraw(s);
    };
    setTimeout(run, 0);
  }

  //: Whether a fit's balance check waits for the seating in slices: for one seating only, so a layout
  //: still moving (each frame a new seating) is balanced on the last finished one, as the frame's own was.
  function gcSeatPending(s) {
    const job = s.seatJob;
    const wait = Boolean(job) && (!s.fitWait || s.fitWait === job);
    s.fitWait = wait ? job : null;
    return wait;
  }

  //: The kept seating moved with its dots: each box keeps its offset from its own dot, scaled by the
  //: zoom it was seated at over the zoom now, so a name stays its size on screen and beside its dot.
  function gcSeatMoved(kept, s, k) {
    const scale = kept.k / k;
    const out = [];
    for (const box of kept.placed) {
      const node = s.byId.get(box.id);
      const at = kept.at.get(box.id);
      if (!node || !at || !Number.isFinite(node.x)) continue;
      const mx = (v) => node.x + (v - at[0]) * scale;
      const my = (v) => node.y + (v - at[1]) * scale;
      out.push({ ...box, x: mx(box.x), y: my(box.y), left: mx(box.left), right: mx(box.right), top: my(box.top), bottom: my(box.bottom) });
    }
    return out;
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
    const { s, ctx, k, t, hl, over, started, easing, gliding, labelBase, othersFading, placedLabels, fading } = f;
    ctx.restore();
    if (f.quiet) return;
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
      //: A hidden frame (`unseen`, L-graph-81) is no base for a composed one: its camera is the fit's guess.
      s.sceneStale = busy || f.unseen;
      if (!s.sceneStale) GC.gcSceneWarm(s);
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

  Object.assign(GC, { gcAddLandmarkLabels, gcDrawRings, gcDrawScorePills, gcFrameEnd, gcLabelRooms, gcPaintNodes, gcSeatLabels, gcSeatPending });
})();
