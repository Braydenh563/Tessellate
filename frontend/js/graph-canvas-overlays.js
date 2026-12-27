// Tessellate: the graph canvas, hover and label overlays (graph-canvas.js and its siblings).
//
// Link sparks, drift, the hovered edge and its pill, the label layer and its width
// cache, and the trace.

(() => {
  const GC = window.GraphCanvasKit;
  const { GC_LABEL_ALL_MAX, GC_LABEL_NARROW_CUT, GC_LABEL_NARROW_W, GC_LABEL_ZOOM, GC_MIN_DOT_PX, GC_SIMILAR_BANDS, gcBowPoint, gcCurvedLinks, gcEdgePath, gcEdgeStyle, gcFadeStep, gcFadeToward, gcIsNote, gcKeyboardId, gcLabelPlates, gcRequestDraw, gcSmooth, gcStill, gcTab } = GC;

  //: A copy of the visible canvas as it is now, for `gcDrawLabels.frame`.
  gcDrawLabels.keep = function (s) {
    const base = s.labelBaseCanvas || (s.labelBaseCanvas = document.createElement("canvas"));
    if (base.width !== s.canvas.width) base.width = s.canvas.width;
    if (base.height !== s.canvas.height) base.height = s.canvas.height;
    const ctx = base.getContext("2d");
    ctx.globalCompositeOperation = "copy";
    ctx.drawImage(s.canvas, 0, 0);
    ctx.globalCompositeOperation = "source-over";
    return base;
  };

  //: **A name fading in or out repaints the names, not the map** (PF10, audit
  //: 1031: the label fades asked for a whole frame per display frame, 6 to 29 a
  //: second at 6 to 28 ms each). The whole frame that starts a label-only fade
  //: keeps the canvas as it stood before the names (`s.labelFrame.base`, taken
  //: in `gcDraw` between the names' update and their paint); each frame after it
  //: copies that back and paints the names alone. Every other request for a draw
  //: drops the copy (`gcRequestDraw`), and a camera, size, theme or hover change
  //: is refused here, so the copy is never shown for a map that has moved on.
  gcDrawLabels.frame = function (s) {
    const f = s.labelFrame;
    const t = s.transform || d3.zoomIdentity;
    if (
      !f || !s.ctx || s.ctx.canvas !== s.canvas || s.hoveredId != null || s.dragNode || s.layoutRunning ||
      f.k !== t.k || f.x !== t.x || f.y !== t.y || f.w !== s.dims.w || f.h !== s.dims.h || f.dpr !== s.dpr ||
      f.tokens !== GC.s.gcTokens || (s.selfFrames || 0) + 1 >= gcRequestDraw.selfCap
    ) {
      return false;
    }
    const started = performance.now();
    const ctx = s.ctx;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "copy";
    ctx.drawImage(f.base, 0, 0);
    ctx.globalCompositeOperation = "source-over";
    ctx.setTransform(s.dpr, 0, 0, s.dpr, 0, 0);
    ctx.save();
    ctx.translate(t.x, t.y);
    ctx.scale(t.k, t.k);
    const fading = gcDrawLabels(ctx, s, f.placed, gcFadeStep(s, gcStill()), t.k);
    ctx.restore();
    s.timing.lastFrame = performance.now() - started;
    s.timing.frames += 1;
    if (!fading) {
      s.labelFrame = null;
      s.selfFrames = 0;
      s.sceneStale = false;
      GC.gcSceneWarm(s);
      return true;
    }
    s.selfFrames = 1 + (s.selfFrames || 0);
    //: Asked as the draw (`drawAsking`), so the count holds (L-graph-88): asked as an outside
    //: request, `gcRequestDraw` zeroed it each frame and a fade that never landed ran unbounded.
    s.labelAsking = s.drawAsking = true;
    try {
      gcRequestDraw(s, true);
    } finally {
      s.labelAsking = s.drawAsking = false;
    }
    return true;
  };

  //: The line under the pointer, drawn again over the rest, wider and in its
  //: own colour, at its own lit-ness (GC_FADE_MS), so pointing at a line lights
  //: it the way pointing at a note lights the note; the one just left fades out.
  //: **Arrows are sparks, not triangles** (the owner: "make the graph arrows
  //: impressive and styled in a way unique to the app"). A four-point star,
  //: its tail long like a comet's, 70% of the way along the link where no dot
  //: covers it, in the link's own colour on a soft two-step glow; the line is
  //: wider on its source half than its target half, so the direction reads even
  //: zoomed out. All batched per bucket: one more stroke and four fills per
  //: colour, whatever the number of links.
  function gcQuadAt(a, c, b, t) {
    const u = 1 - t;
    return {
      x: u * u * a.x + 2 * u * t * c.x + t * t * b.x,
      y: u * u * a.y + 2 * u * t * c.y + t * t * b.y,
      dx: 2 * u * (c.x - a.x) + 2 * t * (b.x - c.x),
      dy: 2 * u * (c.y - a.y) + 2 * t * (b.y - c.y),
    };
  }

  function gcLinkSpark(bucket, a, bow, b, k, rich = true) {
    const c = bow || { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    // The two halves (de Casteljau at 0.5): wide from the source, thin to the target.
    const m1x = (a.x + c.x) / 2, m1y = (a.y + c.y) / 2;
    const m2x = (c.x + b.x) / 2, m2y = (c.y + b.y) / 2;
    const mx = (m1x + m2x) / 2, my = (m1y + m2y) / 2;
    if (!bucket.wide) {
      bucket.wide = new Path2D();
      bucket.sparks = new Path2D();
      bucket.glows = new Path2D();
      bucket.cores = new Path2D();
      bucket.halos = new Path2D();
    }
    bucket.wide.moveTo(a.x, a.y);
    bucket.wide.quadraticCurveTo(m1x, m1y, mx, my);
    bucket.path.moveTo(mx, my);
    bucket.path.quadraticCurveTo(m2x, m2y, b.x, b.y);
    const p = gcQuadAt(a, c, b, 0.7);
    const len = Math.hypot(p.dx, p.dy) || 1;
    const ux = p.dx / len, uy = p.dy / len;
    const tips = [
      [p.x + (ux * 7) / k, p.y + (uy * 7) / k],
      [p.x - (uy * 4.5) / k, p.y + (ux * 4.5) / k],
      [p.x - (ux * 18) / k, p.y - (uy * 18) / k],
      [p.x + (uy * 4.5) / k, p.y - (ux * 4.5) / k],
    ];
    bucket.sparks.moveTo(tips[0][0], tips[0][1]);
    for (let i = 1; i <= 4; i++) {
      const from = tips[i - 1], to = tips[i % 4];
      // Pulled in towards the centre: concave sides, a spark rather than a kite.
      bucket.sparks.quadraticCurveTo(
        p.x + 0.2 * (from[0] + to[0] - 2 * p.x), p.y + 0.2 * (from[1] + to[1] - 2 * p.y), to[0], to[1]);
    }
    if (!rich) return;
    bucket.rich = true;
    // Two discs, wide and faint then close and brighter: a soft glow for the
    // price of two fills, where a canvas blur would be one per spark.
    bucket.glows.moveTo(p.x + 8 / k, p.y);
    bucket.glows.arc(p.x, p.y, 8 / k, 0, Math.PI * 2);
    bucket.halos.moveTo(p.x + 4.5 / k, p.y);
    bucket.halos.arc(p.x, p.y, 4.5 / k, 0, Math.PI * 2);
    bucket.cores.moveTo(p.x + 1.4 / k, p.y);
    bucket.cores.arc(p.x, p.y, 1.4 / k, 0, Math.PI * 2);
  }

  function gcFillSparks(ctx, bucket, alpha) {
    ctx.setLineDash([]);
    ctx.fillStyle = ctx.strokeStyle;
    ctx.globalAlpha = Math.min(1, alpha * 2.4);
    if (bucket.rich) {
      ctx.globalAlpha = Math.min(1, alpha * 0.22);
      ctx.fill(bucket.glows);
      ctx.fill(bucket.halos);
      ctx.globalAlpha = Math.min(1, alpha * 2.4);
    }
    ctx.fill(bucket.sparks);
    if (!bucket.rich) return;
    //: A white core is what makes it a spark rather than a mark, on either
    //: theme (the card's colour read as a hole in the dark graphspark.js shot).
    ctx.fillStyle = "#ffffff";
    ctx.fill(bucket.cores);
  }

  //: The pointed-at note's arrowed links carry a drifting spark, source to
  //: target, one lap in 2.4s. **One lap per hover** (L-graph-54, the owner's lag log: gcRequestDraw
  //: 41 to 58 calls/s on a 41-note map that looked settled): a pointer resting on a note is a still
  //: map, so the spark shows the direction once and the frames stop. Says whether it is still going.
  function gcDrawDrift(ctx, s, drift, k) {
    const now = performance.now();
    if (s.driftFor !== s.hoveredId) {
      s.driftFor = s.hoveredId;
      s.driftAt = now;
    }
    const lap = (now - s.driftAt) / 2400;
    if (lap >= 1) return false;
    for (const item of drift) {
      const c = item.bow || { x: (item.a.x + item.b.x) / 2, y: (item.a.y + item.b.y) / 2 };
      const p = gcQuadAt(item.a, c, item.b, lap);
      ctx.globalAlpha = 0.9;
      ctx.fillStyle = item.bucket.tint || GC.s.gcTokens[item.bucket.style.colour] || GC.s.gcTokens.muted;
      ctx.beginPath();
      ctx.arc(p.x, p.y, 2.4 / k, 0, Math.PI * 2);
      ctx.fill();
    }
    return true;
  }

  function gcDrawEdgeHover(ctx, s, k, fadeStep, curved) {
    const hot = (s.edgeHot || []).filter((item) => item.edge !== s.hoverEdge);
    const current = (s.edgeHot || []).find((item) => item.edge === s.hoverEdge);
    if (s.hoverEdge) hot.push(current || { edge: s.hoverEdge, a: 0 });
    let fading = false;
    s.edgeHot = hot.filter((item) => {
      item.a = gcFadeToward(item.a, item.edge === s.hoverEdge ? 1 : 0, fadeStep);
      if (item.a > 0 && item.a < 1) fading = true;
      return item.a > 0;
    });
    for (const { edge, a: lit } of s.edgeHot) {
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      const style = edge.kind === "similar" ? GC_SIMILAR_BANDS[2] : gcEdgeStyle(edge);
      const tint = edge.kind !== "similar" && a.colour && a.colour === b.colour ? a.colour : null;
      ctx.strokeStyle = tint || GC.s.gcTokens[style.colour] || GC.s.gcTokens.muted;
      ctx.globalAlpha = 0.9 * gcSmooth(lit);
      ctx.lineWidth = (style.width + 2) / k;
      ctx.setLineDash([]);
      ctx.beginPath();
      if (s.tree && !s.tree.map) {
        ctx.stroke(GC.gcTreePath(s, edge));
        continue;
      }
      //: The lit line is drawn over the dots, so it starts and ends at each dot's
      //: rim, not its centre (the owner, 2026-11-03: "the links visible go to the
      //: centre and not the edge of the nodes"). Each end is pulled in toward the
      //: curve's control point, which is the curve's own direction at that end.
      //: The same curve, bowed to the same side, as the line it lights (owner,
      //: 2026-12-21: on the map of meaning a hovered link drew straight over a
      //: curved one). A plain tree has `continue`d above; the map draws curves.
      gcEdgePath(ctx, a, b, curved, edge._side, (node, toward) => gcDrawEdgeHover.rim(node, toward, k, s.dotScale));
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    return fading;
  }

  //: Where a line leaving `node` toward `toward` crosses the dot's drawn rim
  //: (its radius with the hover growth, never under the minimum dot size).
  gcDrawEdgeHover.rim = function gcEdgeRim(node, toward, k, scale = 1) {
    const r = Math.max(node.r * scale + (node._grow || 0), GC_MIN_DOT_PX / k) + 1 / k;
    const dx = toward.x - node.x;
    const dy = toward.y - node.y;
    const len = Math.hypot(dx, dy);
    if (!(len > r)) return node;
    return { x: node.x + (dx / len) * r, y: node.y + (dy / len) * r };
  };

  //: One similarity score pill, at `alpha` of its full strength.
  function gcDrawPill(ctx, pill, k, alpha) {
    const { spot, w, h, text } = pill;
    ctx.globalAlpha = 0.94 * alpha;
    ctx.fillStyle = GC.s.gcTokens.card;
    ctx.beginPath();
    ctx.roundRect(spot.left, spot.top, w, h, h / 2);
    ctx.fill();
    ctx.globalAlpha = alpha;
    ctx.lineWidth = 1 / k;
    ctx.strokeStyle = GC.s.gcTokens.accent;
    ctx.stroke();
    ctx.fillStyle = GC.s.gcTokens.accent;
    ctx.fillText(text, spot.x, spot.y);
    ctx.globalAlpha = 1;
  }

  //: **The Map of meaning names the notes at the heart of each group** (owner, 2026-11-22: "almost
  //: no labels"): its notes have few links, so the degree rule below left four names on 33 notes.
  //: The two nearest each group's middle, so a group reads as a name plate and four notes it holds.
  function gcAddMapLabels(s, labelled, drawn) {
    const already = new Set(labelled.map((node) => node.id));
    const byId = new Map(drawn.map((node) => [node.id, node]));
    for (const group of s.tree?.clusters || []) {
      const held = group.ids.map((id) => byId.get(id)).filter((node) => node && !node._dim);
      if (!held.length) continue;
      const cx = held.reduce((a, node) => a + node.x, 0) / held.length;
      const cy = held.reduce((a, node) => a + node.y, 0) / held.length;
      held.sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy));
      for (const node of held.slice(0, 4)) if (!already.has(node.id)) labelled.push(node);
    }
  }

  //: Not one whose row is in the view's margin (80 px, `gcDraw`'s): its dot may show at the edge, its name cannot.
  function gcAddEveryLabel({ view, k }, labelled, drawn) {
    const already = new Set(labelled);
    const [top, bottom, right] = [view.top + 68 / k, view.bottom - 68 / k, view.right - 76 / k];
    for (const node of drawn) if (!node._dim && node.y > top && node.y < bottom && node.x < right && !already.has(node)) labelled.push(node);
  }

  //: In a tree the line to a note's replies runs level behind its name, so there the plate hides it.
  function gcPlateAlpha(s, node) {
    return s.layoutKind === "tree" && !node.isLeaf ? 1 : 0.6;
  }

  //: The names that sit on something keep a plate with Label backgrounds off: over dots on a crowded phone (`over`),
  //: and over the line to its replies in a tree.
  const gcKeepsPlate = (s, node, spot) => spot.over || gcPlateAlpha(s, node) === 1;

  //: A name's plate stands this much over its text, in screen px: a tree at its smallest whole fit has 14 px a row.
  //: The views that are lists of names, every one of them asked for a place.
  const GC_LISTS = new Set(["tree", "treemap"]);
  const gcNamePad = (s) => (GC_LISTS.has(s.layoutKind) ? 1 : 2);
  //: Half the height of a name `size` px large, on as many lines as its seat gives it.
  const gcNameTall = (seat, size) => ((seat?.lines || 1) * size * 1.2 - size * 0.2) / 2;

  //: Where each name of `list` stands this frame, and the plates under them all: one fill per strength,
  //: before any of their words (119 fills on a tree of 2,000 notes were half a millisecond, L-graph-2702). Returns
  //: the names as drawn; `list` is left alone, since a ghost in it is kept from frame to frame.
  function gcDrawPlates(ctx, s, list, k, plates) {
    const batches = new Map();
    const seated = list.map(({ node, spot, x = node.x + spot.dx, y = node.y + spot.dy, a: lit }) => {
      const a = gcSmooth(lit) * (s.paintMode === "over" ? gcSmooth(node._lit ?? 1) : 1);
      const [nx, ny, box] = [x - spot.dx, y - spot.dy, spot.box];
      //: A name at a slant has no upright box to stand on: a halo, as a name off its plate has.
      const halo = Boolean(spot.angle) || (!plates && !gcKeepsPlate(s, node, spot));
      const name = { text: spot.text, align: spot.align, x, y, a, halo, angle: spot.angle, bold: spot.bold, lead: spot.lead, nx, ny };
      if (halo || !box) return name;
      //: **0.6, not 0.88** (the owner, 2026-12-21: "labels with heavy pill backgrounds"): at 0.88 a plate was a
      //: near-black box on the dark map's lit ground, (31, 32, 32) on (49, 51, 59). At 0.6 a line under a name is
      //: still cut to a faint trace and the plate reads as a quiet gap in the lines, not a block.
      const alpha = gcPlateAlpha(s, node) * a;
      if (!batches.has(alpha)) batches.set(alpha, new Path2D());
      batches.get(alpha).roundRect(nx + box.l, ny + box.t, box.w, box.h, 4 / k);
      return name;
    });
    ctx.fillStyle = GC.s.gcTokens.card;
    for (const [alpha, path] of batches) {
      ctx.globalAlpha = alpha;
      ctx.fill(path);
    }
    return seated;
  }

  //: Paints the labels, each at its own lit-ness (see GC_FADE_MS): the ones
  //: placed this frame fade toward full, the ones placed last frame and not now
  //: fade out where they were (held as an offset from their dot, so a settling
  //: layout carries them). **A name is drawn once**: one that changes its side leaves the old one before it shows at
  //: the new (a second copy fading over it read as doubled names while the map settled, L-general-9600), and one whose
  //: words were cut to another length just changes them. The collision pass only ever sees this
  //: frame's labels: a name on its way out holds no space. Says whether
  //: anything is still mid-fade.
  function gcDrawLabels(ctx, s, placed, fadeStep, k, beforePaint = null) {
    const lit = s.labelLit || new Map();
    const next = new Map();
    let fading = false;
    const draws = [];
    const leaving = [];
    for (const item of placed) {
      const node = s.byId.get(item.id);
      if (!node) continue;
      const spot = GC.gcNameSpot(node, item);
      if (node._labelSpot && node._labelA > 0 && node._labelSpot.key !== spot.key) {
        node._labelA = gcFadeToward(node._labelA, 0, fadeStep);
        if (node._labelA > 0) {
          fading = true;
          next.set(node.id, node);
          leaving.push({ node, spot: node._labelSpot, a: node._labelA });
          continue;
        }
      }
      node._labelSpot = spot;
      node._labelA = gcFadeToward(node._labelA || 0, 1, fadeStep);
      if (node._labelA < 1) fading = true;
      next.set(node.id, node);
      draws.push({ node, spot: node._labelSpot, a: node._labelA, x: item.x, y: item.y });
    }
    for (const [id, node] of lit) {
      if (next.has(id) || !node._labelSpot || !Number.isFinite(node.x)) continue;
      node._labelA = gcFadeToward(node._labelA || 0, 0, fadeStep);
      if (node._labelA <= 0) continue;
      fading = true;
      next.set(id, node);
      leaving.push({ node, spot: node._labelSpot, a: node._labelA });
    }
    s.labelLit = next;
    if (fading && beforePaint) beforePaint();
    if (!draws.length && !leaving.length) return fading;
    //: **The name's glyphs are set at 12 screen pixels, not `12 / k` world
    //: pixels under the zoom.** Zoomed in, `12 / k` is a 1 to 2px font, and the
    //: browser snaps each glyph's advance at that size before the transform
    //: scales it up: the owner, 2026-11-10, "those note titles are screwed up
    //: visually" ("I' m taking one I nformation"). The plate and the placement
    //: stay in world units; only the text is drawn unscaled (`say` below).
    //: No save and restore per name: they reset the font, which the canvas
    //: parses again each time (the owner's lag log, 2026-11-10: 4 to 7 ms a
    //: draw). The font is set once; each name moves to its spot in screen
    //: units, then the world transform comes straight back.
    const fontPx = 12;
    ctx.textBaseline = "middle";
    ctx.font = `500 ${fontPx}px ${GC.s.gcTokens.names}`;
    const world = ctx.getTransform();
    const r = world.a / k;
    const say = (text, x, y, stroke, angle = 0) => {
      const [c, n] = [Math.cos(angle) * r, Math.sin(angle) * r];
      ctx.setTransform(c, n, -n, c, world.a * x + world.c * y + world.e, world.b * x + world.d * y + world.f);
      if (stroke) ctx.lineWidth = 3;
      //: A Treemap's name may stand on two or three lines (`gcTreemapSeat`).
      const lines = text.split("\n");
      lines.forEach((line, i) => {
        const at = (i - (lines.length - 1) / 2) * fontPx * 1.2;
        if (stroke) ctx.strokeText(line, 0, at);
        else ctx.fillText(line, 0, at);
      });
    };
    //: **A name stands on a plate, not a halo** (INBOX 493: "labels in white
    //: over the lines"). The 3px card-coloured stroke around each glyph left
    //: every line that ran under a name showing between the letters, chopped
    //: into a white outline of the word. The plate is the label's own box in
    //: the card's colour, nearly opaque and rounded, so a line that has to run
    //: under a name (one with no clear place, see `gcPlaceLabels`) stops at the
    //: plate's edge and the word reads on a clean ground. On the map's own
    //: ground the plate is the ground, so it is invisible except where it is
    //: doing that job. The ones leaving go down first, under the ones arriving.
    //: Label backgrounds off (the default since 2026-12-22), the name is drawn on a 3px card-coloured halo
    //: instead: it stands clear of every line at rest, so there is nothing for a plate to hide (`gcKeepsPlate` has the rest).
    const plates = gcLabelPlates(s);
    if (!plates) ctx.lineJoin = "round";
    for (const list of [leaving, draws]) {
      for (const name of gcDrawPlates(ctx, s, list, k, plates)) {
        const { text, x, y, halo } = name;
        ctx.globalAlpha = name.a;
        ctx.textAlign = name.align;
        const dressed = GC.gcDressName(ctx, name, world, k);
        if (halo) {
          //: Set per name, beside the text it outlines (a colour left behind by another draw greyed them, 2026-12-13).
          ctx.strokeStyle = GC.s.gcTokens.card;
          say(text, x, y, true, name.angle);
        }
        ctx.fillStyle = GC.s.gcTokens.ink;
        say(text, x, y, false, name.angle);
        dressed();
      }
      ctx.setTransform(world);
    }
    ctx.globalAlpha = 1;
    return fading;
  }

  //: **A label's width, measured once per text, not once per zoom step**
  //: (INBOX 424c). The label font is `12 / k` px so a label keeps its size on
  //: screen, which made every frame of a wheel zoom a new font size, and the
  //: per-node cache beside the call (text and size) a miss for every label:
  //: measured at 4x CPU, sixteen wheel steps on a 400-note graph spent 152ms in
  //: `measureText` alone. A glyph advance is proportional to the font size, so
  //: the width is measured once at a fixed reference size and scaled. Keyed by
  //: the text, and dropped whenever the font the tokens name changes (a theme
  //: with its own typeface), so a width can never be for another font.
  const GC_LABEL_REF_PX = 100;

  const gcLabelWidths = new Map();

  let gcLabelWidthFont = "";
  let gcLabelWidthTokens = null; // a face that arrived late has the same name (`gcThemeChanged` reads the tokens again)

  let gcLabelMeasureCtx = null;

  function gcLabelWidth(text, size) {
    const font = `500 ${GC_LABEL_REF_PX}px ${GC.s.gcTokens.names}`;
    if (font !== gcLabelWidthFont || GC.s.gcTokens !== gcLabelWidthTokens || !gcLabelMeasureCtx) {
      gcLabelWidths.clear();
      gcLabelWidthTokens = GC.s.gcTokens;
      gcLabelWidthFont = font;
      if (!gcLabelMeasureCtx) gcLabelMeasureCtx = document.createElement("canvas").getContext("2d");
      gcLabelMeasureCtx.font = font;
    }
    let width = gcLabelWidths.get(text);
    if (width === undefined) {
      width = gcLabelMeasureCtx.measureText(text).width;
      //: A bound, not an eviction policy: a notebook's labels are a few
      //: thousand strings at most, and this only stops a pathological one
      //: (labels that change on every frame) from growing without end.
      if (gcLabelWidths.size > 20000) gcLabelWidths.clear();
      gcLabelWidths.set(text, width);
    }
    return (width * size) / GC_LABEL_REF_PX;
  }
  gcLabelWidth.forget = () => gcLabelWidths.clear(); // the texts are the notes' titles (space-swap.js)

  //: **A name is cut at a word, and the pointed-at one is whole** (INBOX 443
  //: (1), "labels truncated with ..."): every label was the first 21 characters
  //: and an ellipsis, so "Fitness plan and the ..." and "Quarterly planning wi..."
  //: stopped mid-word or on a dangling "the". Now the cut falls on a space (when
  //: one is past the middle of the limit), a trailing small word or mark is
  //: dropped, and the note under the pointer or the keyboard is shown in full
  //: (up to GC_LABEL_FULL), which is where the full name is wanted.
  const GC_LABEL_FULL = 56;

  const GC_LABEL_SMALL_WORDS = new Set([
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "to", "for", "with", "from", "by", "is", "are", "how", "what", "why",
  ]);

  function gcLabelCut(text, limit) {
    //: The word cut is the app's own `clipText` (shell-reminders.js); this only
    //: adds the small-word rule on top of it.
    const clipped = clipText(text, limit);
    //: The server cuts a title at 40 characters, in the middle of a word ("on the book club li..."): that half goes too.
    const half = clipped.length >= 40 && clipped === String(text).trim() && /(…|\.{3})$/.test(clipped);
    if (!half && (!clipped.endsWith("…") || clipped === String(text).trim())) return clipped;
    const words = clipped.replace(/[.…]+$/, "").split(" ");
    if (half && words.length > 2) words.pop();
    while (words.length > 2 && GC_LABEL_SMALL_WORDS.has(words[words.length - 1].toLowerCase())) words.pop();
    return `${words.join(" ")}…`;
  }

  //: Titles two notes share (INBOX 1300 C41), and those that share a category too (L-graph-49), so a
  //: name does not walk every note to find out; the cut-name prefixes (`gcLabelTail`) are counted anew.
  function gcDupTitles(s, nodes) {
    const count = (key) => {
      const seen = new Map();
      for (const node of nodes) {
        if (!gcIsNote(node) || !node.preview) continue;
        const name = key(node); // once: the twin key is a new string each call (L-graph-80)
        seen.set(name, (seen.get(name) || 0) + 1);
      }
      return new Set([...seen].filter(([, n]) => n > 1).map(([name]) => name));
    };
    s.dupTitles = count((node) => node.preview);
    s.dupTwinKeys = count((node) => `${node.preview}\u0000${node.category || ""}`);
    s.cutPrefixes = null;
  }

  //: **Cut names that read the same keep their ends apart** (L-graph-51: 18 names
  //: all reading "Weekly review…"). A name cut where another note's cut is the
  //: same prefix keeps the last few characters, where the titles part. The
  //: prefixes are counted once per cut length and kept until the next render.
  function gcLabelTail(text, cut, limit, s) {
    if (!cut.endsWith("…") || cut === String(text).trim()) return cut;
    const book = s.cutPrefixes || (s.cutPrefixes = new Map());
    let counts = book.get(limit);
    if (!counts) {
      counts = new Map();
      for (const n of s.nodes || []) {
        if (!n.preview) continue;
        const key = gcLabelCut(n.preview, limit);
        if (!counts.has(key)) counts.set(key, []);
        counts.get(key).push(String(n.preview).trim());
      }
      book.set(limit, counts);
    }
    const alike = counts.get(cut) || [];
    if (alike.length < 2) return cut;
    //: The end in whole words where there is one, and one ellipsis: a preview the server cut ends in its own and in
    //: half a word, so names read "What went wrong......h star..." (the owner's screenshot, 2026-12-22).
    const bare = (words) => words.replace(/[\s.…]+$/, "");
    const whole = String(text).trim();
    const words = bare(/(…|\.{3})$/.test(whole) ? bare(whole).replace(/\s\S*$/, "") : whole).split(/\s+/);
    while (words.length > 2 && GC_LABEL_SMALL_WORDS.has(words[words.length - 1].toLowerCase())) words.pop();
    const end = words.join(" ").slice(-10);
    const tail = /\s\S{3,}$/.test(end) ? end.slice(end.search(/\s/) + 1) : end.slice(-7).trimStart();
    const head = bare(cut.slice(0, Math.max(6, limit - tail.length - 1)));
    //: Alike at both ends ("Design notes 1…spacing" eighty times over): the part that differs is shown instead.
    const twins = alike.filter((name) => name !== whole && name.startsWith(head) && name.endsWith(tail));
    let same = 0;
    while (twins.length && same < whole.length && twins.every((name) => name[same] === whole[same])) same += 1;
    const from = whole.lastIndexOf(" ", same) + 1;
    //: The first word stays: in a Tree it is often all that says which branch this is.
    const first = whole.split(" ")[0];
    const kept = from > first.length + 1 && limit - first.length - 1 >= 6 ? first : "";
    if (twins.length && from > 0 && from < whole.length) return `${kept}…${gcLabelCut(whole.slice(from), limit - kept.length - 1)}`;
    return `${head}…${tail}`;
  }

  //: **The cut follows the free width** (L-graph-61): `room` is the screen px beside the name
  //: (`gcLabelRooms`). The cut above is the floor; a name whose room holds more keeps that many
  //: characters (this name's own mean width at the 12 px name size), the whole name where it fits.
  function gcLabelRoomCut(text, limit, room) {
    const whole = String(text).trim();
    if (!(room > 0) || whole.length <= limit) return limit;
    const per = gcLabelWidth(whole, 12) / whole.length;
    return Math.max(limit, Math.min(GC_LABEL_FULL, Math.floor(room / per) - 1));
  }

  //: A tree's names: shorter on a phone, and for a note with replies, so the line to them shows past it.
  function gcTreeCut(node, s) {
    //: A category's stands before its notes' trunk (`treeWrap.layout`): cut to that room (`gcLabelText`), never left out.
    if (s.layoutKind === "tree" && node.isGroup && node.nameRoom) return GC_LABEL_FULL;
    if (s.layoutKind === "tree" && s.dims?.w < GC_LABEL_NARROW_W) return GC_LABEL_NARROW_CUT;
    return s.layoutKind === "tree" && node.isLeaf === false && !node.isGroup ? 20 : 30;
  }

  //: The views that already show a note's category: its box, its branch or its cell.
  const GC_FILED = new Set(["tree", "radial", "treemap", "tessellation"]);

  //: `text` cut until it takes no more than `px` on screen.
  function gcCutToPx(text, px) {
    let out = text;
    for (let n = text.length - 1; n >= 4 && gcLabelWidth(out, 12) > px; n--) out = gcLabelCut(text, n);
    return out;
  }

  //: A tree's name has the way to the next column (`treeWrap.layout`), at any zoom; any other, what it was `asked` for.
  function gcTreeReach(node, s, asked) {
    return s.layoutKind === "tree" && node.nameRoom ? [true, Math.max(24, Math.floor(node.nameRoom * s.transform.k - 24))] : [false, asked];
  }

  function gcLabelText(node, s = gcTab, asked = 0) {
    const [reach, room] = gcTreeReach(node, s, asked);
    //: A hub (four links or more) has the room of its own halo and is the name
    //: the map is read by, so it keeps ten characters more than the crowd.
    const hub = (s.adj.get(node.id) || { size: 0 }).size >= 4;
    //: **A phone's names are shorter** (INBOX 1400: at the fit a 390 px map
    //: named 2 of 36 notes, `gm.js`): a 26-character name is 170 px there, near
    //: half the map's width, and the room pass turned nearly all of them away.
    //: Below `GC_LABEL_NARROW_W` the cut is `GC_LABEL_NARROW_CUT` characters
    //: (a hub's a few more); the whole name is on hover and in the panel.
    const narrow = !s.tree && s.dims && s.dims.w < GC_LABEL_NARROW_W;
    //: **At the overview of a big map the names are short too** (L-graph-20 G7: 500 notes, 2 of 12 hubs named
    //: because a 26 to 36 character name is 170 to 230 px and every place was under a dot): the same cut as a phone's.
    const overview = !s.tree && Boolean(s.transform && s.nodes) && s.nodes.length > GC_LABEL_ALL_MAX && s.transform.k <= GC_LABEL_ZOOM;
    //: **Just past the gate a big map is still a crowd** (L-general-170: at 2x on 417 notes most notes
    //: have four links, so most names were 36 characters, 230 px, and few had room): the hub's ten more
    //: wait for twice the name zoom.
    const crowd = () => s.nodes.length > GC_LABEL_ALL_MAX && s.transform.k < GC_LABEL_ZOOM * 2;
    const text = node.preview || "";
    const cut0 = s.tree
      ? s.tree.radial ? 16 : gcTreeCut(node, s)
      : narrow || overview
        ? GC_LABEL_NARROW_CUT + (hub ? 6 : 0)
        : hub && !(s.transform && s.nodes && crowd()) ? 36 : 26;
    const pointed = !s.tree && (node.id === s.hoveredId || node.id === gcKeyboardId(s));
    //: **A name is worked out once for what it is made from** (L-graph-129: the cut, the room's cut and the shared-prefix
    //: tail were 30 ms a frame of a search at 2,000 notes, the same names every key). The titles' set (`gcDupTitles`)
    //: is replaced by each render, which is also when the prefix counts are.
    const kept = node._labelKept;
    if (kept && kept.s === s && kept.dup === s.dupTitles && kept.text === text && kept.cut0 === cut0 && kept.room === room && kept.pointed === pointed) return kept.out;
    const made = () => {
      const limit = s.tree || !(room > 0) ? cut0 : gcLabelRoomCut(text, cut0, room);
      const whole = gcLabelCut(text, pointed ? GC_LABEL_FULL : limit);
      const fitted = (tail) => (reach ? gcCutToPx(whole, room - gcLabelWidth(tail, 12)) : whole);
      const cut = fitted("");
      //: A title another note shares says where this one is filed, or, filed
      //: together, when it was written (INBOX 1300 C41).
      if (!s.dupTitles || !s.dupTitles.has(text)) return pointed ? cut : gcLabelTail(text, cut, limit, s);
      //: Looked up in the set the render built, not found by a walk of every note per name (L-graph-49).
      const twin = s.dupTwinKeys ? s.dupTwinKeys.has(`${text}\u0000${node.category || ""}`) : false;
      if (!twin && GC_FILED.has(s.layoutKind)) return cut; //: said once, by where it stands
      const at = Date.parse(node.created_at || "");
      const where = twin && Number.isFinite(at) ? clockOptions.day(new Date(at), { month: "short", day: "numeric" }) : node.category || "Unfiled";
      return `${fitted(` (${where})`)} (${where})`;
    };
    const out = made();
    node._labelKept = { s, dup: s.dupTitles, text, cut0, room, pointed, out };
    return out;
  }

  //: The trace overlay. Drawn from the `graphTrace`/`graphTraceRoutes` state
  //: that trace mode, the route chips and the readout (graph.js) fill in.
  function gcDrawTrace(ctx, k, s = gcTab) {
    if (s.size !== "full") return;
    const routes = graphTraceRoutes.length
      ? graphTraceRoutes
      : graphTrace
        ? [{ steps: graphTrace.steps }]
        : [];
    if (!routes.length || !s.byId) return;
    const colours = [GC.s.gcTokens.accent, GC.s.gcTokens.ok, GC.s.gcTokens.warn];
    const isArc = s.tree && s.tree.arc;
    //: Steps follow the link style like every other line (`gcEdgePath`), and a head sits on the curve's middle.
    const curved = !s.tree && gcCurvedLinks(s);
    const drawRoute = (route, index, selected) => {
      ctx.strokeStyle = colours[index % 3];
      ctx.globalAlpha = selected ? 0.85 : 0.42;
      ctx.lineWidth = (selected ? 4 : 2) / k;
      ctx.setLineDash(selected ? [] : [6 / k, 5 / k]);
      ctx.lineCap = "round";
      ctx.beginPath();
      for (const step of route.steps || []) {
        const from = s.byId.get(step.source);
        const to = s.byId.get(step.target);
        if (!from || !to || !Number.isFinite(from.x) || !Number.isFinite(to.x)) continue;
        if (isArc) {
          ctx.stroke(new Path2D(tracePath(from, to)));
        } else {
          gcEdgePath(ctx, from, to, curved);
        }
      }
      if (!isArc) ctx.stroke();
      //: The way along the route: a head at each step's middle, in screen pixels
      //: (so it reads at any zoom), skipped where the step is too short to hold one.
      const size = (selected ? 6 : 4.5) / k;
      ctx.fillStyle = colours[index % 3];
      ctx.setLineDash([]);
      for (const step of route.steps || []) {
        const from = s.byId.get(step.source);
        const to = s.byId.get(step.target);
        if (!from || !to || !Number.isFinite(from.x) || !Number.isFinite(to.x)) continue;
        const length = Math.hypot(to.x - from.x, to.y - from.y);
        if (length < size * 4 || (isArc && Math.abs(to.x - from.x) < 0.5)) continue;
        //: An arc layout draws the step as `tracePath`'s ellipse: its top (or bottom)
        //: is level, so the head sits there pointing along the way.
        const right = to.x >= from.x;
        const rise = Math.abs(to.x - from.x) < 0.5 ? 0 : Math.abs(to.x - from.x) * 0.45;
        const mid = !isArc && curved ? gcQuadAt(from, gcBowPoint(from, to), to, 0.5) : null;
        const angle = isArc ? (right ? 0 : Math.PI) : mid ? Math.atan2(mid.dy, mid.dx) : Math.atan2(to.y - from.y, to.x - from.x);
        const mx = mid ? mid.x : (from.x + to.x) / 2;
        const my = mid ? mid.y : (from.y + to.y) / 2 + (isArc ? (right ? -rise : rise) : 0);
        ctx.save();
        ctx.translate(mx, my);
        ctx.rotate(angle);
        ctx.beginPath();
        ctx.moveTo(size, 0);
        ctx.lineTo(-size, size * 0.8);
        ctx.lineTo(-size, -size * 0.8);
        ctx.closePath();
        ctx.fill();
        ctx.restore();
      }
    };
    routes.forEach((route, index) => {
      if (index === graphTraceIndex) return; // drawn last so it wins the overlap
      drawRoute(route, index, false);
    });
    if (routes[graphTraceIndex]) drawRoute(routes[graphTraceIndex], graphTraceIndex, true);
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
  }

  //: The alternate route whose line is under a world point (6px either side on screen),
  //: so a dashed path can be clicked to become the one read. The chosen route is not
  //: offered: its line belongs to the link peek like any other. Straight lines only;
  //: an arc layout is picked by its chip.
  function gcTraceRouteAt(x, y, s = gcTab) {
    if (s.size !== "full" || s.tree?.arc || graphTraceRoutes.length < 2 || !s.byId) return -1;
    const tolerance = 6 / ((s.transform && s.transform.k) || 1);
    const curved = !s.tree && gcCurvedLinks(s);
    let best = -1;
    let bestDistance = tolerance;
    graphTraceRoutes.forEach((route, index) => {
      if (index === graphTraceIndex) return;
      for (const step of route.steps || []) {
        const a = s.byId.get(step.source);
        const b = s.byId.get(step.target);
        if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
        const c = curved ? gcBowPoint(a, b) : null;
        //: A curve is found as its eight chords (the chord strays under a unit from the bow at this size).
        const n = c ? 8 : 1;
        let px = a.x;
        let py = a.y;
        for (let i = 1; i <= n; i++) {
          const q = c ? gcQuadAt(a, c, b, i / n) : b;
          const dx = q.x - px;
          const dy = q.y - py;
          const u = Math.max(0, Math.min(1, ((x - px) * dx + (y - py) * dy) / (dx * dx + dy * dy || 1)));
          const distance = Math.hypot(px + u * dx - x, py + u * dy - y);
          if (distance < bestDistance) {
            bestDistance = distance;
            best = index;
          }
          px = q.x;
          py = q.y;
        }
      }
    });
    return best;
  }

  //: The drawn notes `discs` in a grid sized to the names `items`, so a big map costs a few cell reads per label
  //: rather than a scan of every note, and the two questions `gcPlaceLabels` asks of a place there.
  function gcDotGrid(items, discs) {
    let cell = 0;
    for (const item of items) cell = Math.max(cell, item.bottom - item.top, 1);
    cell = Math.max(cell * 4, 1);
    const grid = new Map();
    for (const disc of discs) {
      const x0 = Math.floor((disc.x - disc.r) / cell);
      const x1 = Math.floor((disc.x + disc.r) / cell);
      const y0 = Math.floor((disc.y - disc.r) / cell);
      const y1 = Math.floor((disc.y + disc.r) / cell);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const key = `${cx},${cy}`;
          if (!grid.has(key)) grid.set(key, []);
          grid.get(key).push(disc);
        }
      }
    }
    //: One walk over the grid cells a box (grown by `pad`, and `margin` cells more) touches; `hit` is asked of
    //: each dot filed there and the first true ends it. The two questions below differ only in what they ask.
    const scan = (box, pad, margin, hit) => {
      const x0 = Math.floor((box.left - pad) / cell) - margin;
      const x1 = Math.floor((box.right + pad) / cell) + margin;
      const y0 = Math.floor((box.top - pad) / cell) - margin;
      const y1 = Math.floor((box.bottom + pad) / cell) + margin;
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          for (const disc of grid.get(`${cx},${cy}`) || []) if (hit(disc)) return true;
        }
      }
      return false;
    };
    const coversDisc = (box) =>
      scan(box, 0, 0, (disc) => {
        if (disc.id === box.id) return false;
        const nx = Math.max(box.left, Math.min(disc.x, box.right));
        const ny = Math.max(box.top, Math.min(disc.y, box.bottom));
        return (nx - disc.x) ** 2 + (ny - disc.y) ** 2 < disc.r * disc.r;
      });
    //: **A name is nearer its own dot than any other** (INBOX 1300 C41, the
    //: owner: "labels overlap nodes"; measured at the fit on the 57-note seed,
    //: 6 of 16 names stood nearer another note's dot, and so read as its
    //: name). A place where some other dot is closer than its own is no place.
    const own = new Map(discs.map((disc) => [disc.id, disc]));
    const edgeGap = (box, disc) => {
      const nx = Math.max(box.left, Math.min(disc.x, box.right));
      const ny = Math.max(box.top, Math.min(disc.y, box.bottom));
      return Math.max(0, Math.hypot(nx - disc.x, ny - disc.y) - disc.r);
    };
    const nearerOther = (box) => {
      const mine = own.get(box.id);
      if (!mine) return false;
      const reach = edgeGap(box, mine);
      return scan(box, reach, 1, (disc) => disc.id !== box.id && edgeGap(box, disc) < reach);
    };
    return { own, coversDisc, nearerOther };
  }

  Object.assign(GC, { GC_LISTS, gcNameTall, gcDotGrid, gcTraceRouteAt, gcDrawDrift, gcDrawEdgeHover, gcDrawLabels, gcDrawPill, gcDrawTrace, gcDupTitles, gcFillSparks, gcAddEveryLabel, gcAddMapLabels, gcLabelText, gcNamePad, gcLabelCut, gcLabelWidth, gcLinkSpark });
})();
