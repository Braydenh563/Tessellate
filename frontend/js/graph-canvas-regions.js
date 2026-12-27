// Tessellate: the graph canvas, topic regions (graph-canvas.js and its siblings).
//
// The painted regions behind the notes (nebulae, treemap, topic hulls, the meaning
// names) and the topic plates a person opens, renames and recolours.

(() => {
  const GC = window.GraphCanvasKit;
  const { gcTab } = GC;

  //: **Which glow a note belongs to: the notes of its colour it is linked to**, not every note of that colour. One wash
  //: per colour sat at the middle of all its notes, so a category in two places lit the empty map between them. A
  //: colour with no three notes linked keeps one wash for all of it, at half strength: it names no group. Worked out once per render (`s.epoch`).
  function gcClumps(s) {
    if (s.clumps?.epoch === s.epoch && s.clumps.edges === s.edges) return s.clumps.of;
    const up = new Map(s.nodes.map((node) => [node, node]));
    const root = (node) => {
      while (up.get(node) !== node) node = up.set(node, up.get(up.get(node))).get(node);
      return node;
    };
    for (const { source, target } of s.edges) {
      if (source?.colour === target?.colour && up.has(source) && up.has(target)) up.set(root(source), root(target));
    }
    const size = new Map();
    for (const node of s.nodes) size.set(root(node), (size.get(root(node)) || 0) + 1);
    const linked = new Set(s.nodes.filter((node) => size.get(root(node)) > 2).map((node) => node.colour));
    const of = new Map();
    for (const node of s.nodes) of.set(node.id, linked.has(node.colour) ? size.get(root(node)) > 2 && root(node) : node.colour);
    s.clumps = { epoch: s.epoch, edges: s.edges, of };
    return of;
  }

  //: One clump's glow: an ellipse along the way its notes lie (their spread's two axes), bright through its middle and
  //: gone by its edge, with no line where it ends.
  function gcDrawGlow(ctx, g, rgba, strength, inView) {
    const [cx, cy] = [g.x / g.n, g.y / g.n];
    const [xx, yy, xy] = [g.xx / g.n - cx * cx, g.yy / g.n - cy * cy, g.xy / g.n - cx * cy];
    const [mid, off] = [(xx + yy) / 2, Math.hypot((xx - yy) / 2, xy)];
    const reach = (spread) => Math.sqrt(Math.max(0, spread)) * 2 + 60;
    const [long, short] = [reach(mid + off), reach(mid - off)];
    if (!inView({ x: cx, y: cy, r: long })) return;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(Math.atan2(2 * xy, xx - yy) / 2);
    ctx.scale(1, short / long);
    const wash = ctx.createRadialGradient(0, 0, 0, 0, 0, long);
    for (const [at, share] of [[0, 1], [0.35, 0.72], [0.65, 0.28], [0.85, 0.07], [1, 0]]) wash.addColorStop(at, `${rgba}${(strength * share).toFixed(3)})`);
    ctx.fillStyle = wash;
    ctx.beginPath();
    ctx.arc(0, 0, long, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  //: **A nebula behind each cluster.** The one thing a map of a notebook can
  //: show that a list cannot is where the mass is, and seven clusters of
  //: same-coloured dots say it only once the eye has done the grouping. A wide,
  //: very faint radial wash of the cluster's colour behind each group does the
  //: grouping for the eye, in the same language as the app's background art
  //: (a soft field, not a drawn shape). Seven gradients a frame; a hull would
  //: be a shape, and shapes lie about where a cluster ends.
  function gcDrawNebulae(ctx, s, inView) {
    const nebulaBox = s.size === "full" ? GC.gcEl("graph-nebula") : null;
    if (nebulaBox ? !nebulaBox.checked : prefs.get("graph-nebula", null) === "0") return;
    if (GC.look) return GC.look.ground(ctx, s, gcClumps(s));
    //: Dark is what the ground is, read from the card token the rest of the map
    //: paints with: the "system" choice has no data-theme attribute at all, so
    //: the attribute called a dark OS light and the wash blended wrongly.
    const ground = hexRgb(GC.s.gcTokens.card);
    const dark = ground ? ground[0] + ground[1] + ground[2] < 384 : document.documentElement.getAttribute("data-theme") === "dark";
    //: Through glass over a background the ground is busy and never flat, so the glow is told twice as strongly there
    //: (the owner, 2026-12-24: "cluster glow is hard to see on glass").
    const { glass, bgArt } = document.documentElement.dataset;
    const strength = (dark ? 0.2 : 0.13) * (glass !== "off" && bgArt === "on" ? 1.6 : 1);
    const clumpOf = gcClumps(s);
    const groups = new Map();
    for (const node of s.nodes) {
      const key = clumpOf.get(node.id);
      if (!key || !Number.isFinite(node.x) || !GC.gcVisibleAtTime(node, s)) continue;
      let g = groups.get(key);
      if (!g) groups.set(key, (g = { colour: node.colour, share: key === node.colour ? 0.5 : 1, n: 0, x: 0, y: 0, xx: 0, yy: 0, xy: 0 }));
      g.n += 1;
      g.x += node.x;
      g.y += node.y;
      g.xx += node.x ** 2;
      g.yy += node.y ** 2;
      g.xy += node.x * node.y;
    }
    //: Additive in dark mode, so two washes that overlap brighten where the
    //: clusters meet instead of muddying to brown; on a light ground the plain
    //: blend is the one that stays faint.
    const previous = ctx.globalCompositeOperation;
    if (dark) ctx.globalCompositeOperation = "lighter";
    for (const g of groups.values()) {
      const rgb = g.n < 3 ? null : hexRgb(g.colour);
      if (rgb) gcDrawGlow(ctx, g, `rgba(${rgb.join(", ")}, `, strength * g.share, inView);
    }
    ctx.globalCompositeOperation = previous;
  }

  //: GRAPH_PLAN VC11: the Treemap layout's category rectangles, behind the
  //: notes. Each is the category's colour as a faint wash, a rim and its name and
  //: count in the header the layout left for it (`layoutTreemap`); the gap
  //: between two categories is drawn here, an inset, so the areas stay exact.
  //: The name is clipped to its rectangle and left out of one too small to read.
  //: **A layout is framed where its notes are going** (the owner, 2026-12-13: the map of meaning
  //: "doesnt auto fit properly"). A panel shown while the notes glide refits (`gcRefitForPanels`),
  //: and it read them on their way: 15px out of the row the map's notes wait in, so 22 of 41 opened
  //: above the view (3 of 7 runs at 2000x1100).
  //: Where a floored arc is centred: the middle of the `win`-wide stretch holding the most notes,
  //: kept inside the line (`frameTree`, L-graph-85), so the view opens on the notebook's busiest run, not its empty middle.
  //: Of stretches as busy, the one nearest the middle (an evenly spaced line opens centred, as before).
  function gcArcDensestCentre(vals, win) {
    const v = vals.filter(Number.isFinite).sort((a, b) => a - b);
    if (!v.length) return 0;
    const lo = v[0];
    const hi = v[v.length - 1];
    const mid = (lo + hi) / 2;
    if (hi - lo <= win) return mid;
    const clamp = (c) => Math.min(hi - win / 2, Math.max(lo + win / 2, c));
    let best = mid;
    let most = 0;
    for (let i = 0, j = 0; i < v.length; i++) {
      while (j < v.length && v[j] <= v[i] + win) j++;
      //: The stretch's own notes centred: v[i] to v[j - 1].
      const c = clamp((v[i] + v[j - 1]) / 2);
      if (j - i > most || (j - i === most && Math.abs(c - mid) < Math.abs(best - mid))) { most = j - i; best = c; }
    }
    return best;
  }
  function gcTreeFrameNodes(tree, nodes) {
    if (tree.frame) return tree.frame;
    return tree.treemap && tree.treemap.length
      ? tree.treemap.flatMap((r) => [{ x: r.x0, y: r.y0, corner: true }, { x: r.x1, y: r.y1, corner: true }])
      : nodes.map((n) => (n._toX === undefined ? n : { x: n._toX, y: n._toY, depth: n.depth }));
  }

  function gcDrawTreemap(ctx, s, k) {
    const rects = s.tree && s.tree.treemap;
    if (!rects || !rects.length) return;
    //: The Tessellation view draws its cells itself, and now leaves a gap
    //: between regions (`TESS_PAD`), so its frames are the Map's: one header
    //: grammar, one border, one wash (INBOX 1744).
    ctx.save();
    ctx.lineJoin = "round";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    const inset = 1.5;
    const heads = (s.treemapHeads = {});
    const overlays = GC.gcOverlayBoxes(s, s.transform || d3.zoomIdentity);
    for (const rect of rects) {
      const x = rect.x0 + inset;
      const y = rect.y0 + inset;
      const w = rect.x1 - rect.x0 - 2 * inset;
      const h = rect.y1 - rect.y0 - 2 * inset;
      if (w <= 0 || h <= 0) continue;
      const colour = s.colourOf({ isGroup: true, category: rect.category });
      ctx.globalAlpha = 0.07;
      ctx.fillStyle = colour;
      ctx.fillRect(x, y, w, h);
      ctx.globalAlpha = 0.5;
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.5 / k;
      ctx.strokeRect(x, y, w, h);
      //: A header that is a target (INBOX 1744): the pointer's or the keyboard's
      //: category gets its band lit and a full-strength rim.
      if (rect.category === s.hoverCat || rect.category === s.kbCat) {
        ctx.globalAlpha = 0.22;
        ctx.fillRect(x, y, w, Math.min(h, (rect.head || 18) - inset));
        ctx.globalAlpha = 1;
        ctx.lineWidth = 2.5 / k;
        ctx.strokeRect(x, y, w, h);
      }
      //: Q31 (INBOX 1300 C37: "Thoug... (2)"): a category's name is never cut.
      //: `fitHeaderLabel` keeps the count while it fits, then drops it, then
      //: wraps the name, then shrinks it; a header too small for even that
      //: shows no text and the rectangle's title tooltip names it.
      const measure = (t, size) => {
        ctx.font = `600 ${size / k}px ${GC.s.gcTokens.font}`;
        return ctx.measureText(t).width * k;
      };
      const head = rect.head || 18;
      //: Room in screen px: the lines the header was made tall for, at a zoom
      //: where it is smaller than its text (k < 1) the same lines still draw.
      const lines = Math.round((head - 18) / 14) + 1;
      //: Clear of the corner furniture (L-graph-12's pair: the minimap sat on
      //: "Uncategorised (103)", the fitted Tessellation's top-left header).
      //: The fit leaves the minimap and zoom strip alone (INBOX 802), so the
      //: name starts past any overlay on its band, and drops out if no room is left.
      let start = x + 6 / k;
      for (const box of overlays) {
        if (box.bottom > y && box.top < y + head / k && box.left <= start && box.right > start) start = box.right + 6 / k;
      }
      const room = x + w - 6 / k - start;
      const fit = room > 0 ? gcTess.fit(measure, rect.category, rect.count, room * k, lines * 15) : null;
      heads[rect.category] = fit ? fit.lines.join(" ") : "";
      if (!fit) continue;
      ctx.globalAlpha = 1;
      ctx.fillStyle = GC.s.gcTokens.ink;
      //: The header shrinks with the map and its words did not: on a map fitted at 0.75 the cells cut the names' feet.
      const share = Math.max(0.7, Math.min(1, (head * k - 1) / (fit.lines.length * (fit.size + 3) + 1)));
      ctx.font = `600 ${(fit.size * share) / k}px ${GC.s.gcTokens.font}`;
      fit.lines.forEach((line, i) => ctx.fillText(line, start, y + (((i + 0.5) * (fit.size + 3) + (share < 1 ? 0 : 2)) * share) / k));
    }
    ctx.restore();
  }

  //: B71 (INBOX 904, "so messy and stuck together I couldn't read it"): each
  //: topic's name wants the spot straight above its outline's highest point,
  //: and two topics with near tops wanted the same one, or a plate covered
  //: another topic's dots. Seats the plates in the order given (the larger
  //: topics first): the plate's own spot, then slid along the outline's top
  //: edge, then lifted a row at a time, and the first seat clear of every seated
  //: plate and every dot wins; a crowd with no clear seat takes the one with
  //: the fewest hits. `entries` are {topic, cx, top, minX, maxX, w} in world
  //: units (`top` the outline's highest y, `w` the plate's full width), `dots`
  //: {x, y, r}. Returns {topic, x, left, right, top, bottom} in the same order.
  function gcSeatTopicPlates(entries, dots, k) {
    const h = 17 / k;
    const gap = 10 / k;
    const cell = 48 / k;
    const grid = new Map();
    for (const d of dots) {
      const key = Math.floor(d.x / cell) + "," + Math.floor(d.y / cell);
      if (!grid.has(key)) grid.set(key, []);
      grid.get(key).push(d);
    }
    const dotHits = (box) => {
      let n = 0;
      for (let gx = Math.floor((box.left - 12 / k) / cell); gx <= Math.floor((box.right + 12 / k) / cell); gx++) {
        for (let gy = Math.floor((box.top - 12 / k) / cell); gy <= Math.floor((box.bottom + 12 / k) / cell); gy++) {
          for (const d of grid.get(gx + "," + gy) || []) {
            const r = d.r + 2 / k;
            if (d.x + r > box.left && d.x - r < box.right && d.y + r > box.top && d.y - r < box.bottom) n++;
          }
        }
      }
      return n;
    };
    const seated = [];
    for (const e of entries) {
      const lo = e.minX + e.w / 2;
      const hi = e.maxX - e.w / 2;
      const own = Math.min(Math.max(e.cx, Math.min(lo, hi)), Math.max(lo, hi));
      const slides = [0, -0.6, 0.6, -1.2, 1.2].map((m) => Math.min(Math.max(own + m * e.w, Math.min(lo, hi)), Math.max(lo, hi)));
      let best = null;
      for (let lift = 0; lift < 8 && !(best && best.cost === 0); lift++) {
        for (const x of slides) {
          const bottom = e.top - gap - lift * (h + 3 / k);
          const box = { topic: e.topic, x, left: x - e.w / 2, right: x + e.w / 2, top: bottom - h, bottom };
          let cost = dotHits(box);
          for (const p of seated) if (box.left < p.right + 3 / k && p.left < box.right + 3 / k && box.top < p.bottom + 2 / k && p.top < box.bottom + 2 / k) cost += 100;
          // Own spot wins a tie; each step off it costs a little, so a plate
          // is not lifted for nothing.
          cost += (lift * 0.02) + (Math.abs(x - own) > 0 ? 0.01 : 0);
          if (!best || cost < best.cost) best = { ...box, cost };
          if (cost < 0.5) break;
        }
        if (best && best.cost < 0.5) break;
      }
      const { cost, ...seat } = best;
      seated.push(seat);
    }
    return seated;
  }

  //: GRAPH_PLAN KG6: under the Topic colour rule, each topic of three or more
  //: drawn notes gets its outline (a convex hull padded past its dots) and its
  //: name on a plate above it, in the topic's colour. Full tab only.
  function gcDrawTopicHulls(ctx, s, k) {
    //: The plates, in world units, for the label pass to keep names off (KG6).
    s.topicPlates = [];
    //: The force layout only (the owner, round 2, of a tree and an arc: topic
    //: hulls "squashed into a thin column", plates stacked on the line): a
    //: computed layout puts a topic's notes where their filing says, so its
    //: outline is a sliver across the others. The colours still say it.
    if (s.size !== "full" || s.tree || graphColourMode() !== "topic" || !graphStructure?.topics) return;
    const byTopic = new Map();
    const topicOf = graphStructure.topic_of || {};
    for (const node of s.nodes) {
      const topic = topicOf[String(node.id)];
      if (topic === undefined || !Number.isFinite(node.x) || !GC.gcVisibleAtTime(node, s)) continue;
      if (!byTopic.has(topic)) byTopic.set(topic, []);
      const pad = (node.r || 6) + 10;
      for (let i = 0; i < 8; i++) byTopic.get(topic).push([node.x + pad * Math.cos(i * Math.PI / 4), node.y + pad * Math.sin(i * Math.PI / 4)]);
    }
    const names = new Map(graphStructure.topics.map((t) => [t.id, t.name]));
    ctx.save();
    ctx.lineJoin = "round";
    ctx.font = `600 ${12 / k}px ${GC.s.gcTokens.font}`;
    const shapes = [];
    for (const [topic, points] of byTopic) {
      if (points.length < 24) continue;
      const hull = d3.polygonHull(points);
      if (!hull || !GC.gcSitsTogether(hull, points.length / 8, s.nodes)) continue;
      const top = hull.reduce((a, b) => (b[1] < a[1] ? b : a));
      const text = names.get(topic) || "";
      shapes.push({
        topic, hull, text, size: points.length,
        entry: {
          topic, cx: top[0], top: top[1], w: ctx.measureText(text).width + 10 / k,
          minX: hull.reduce((a, b) => Math.min(a, b[0]), Infinity), maxX: hull.reduce((a, b) => Math.max(a, b[0]), -Infinity),
        },
      });
    }
    //: The larger topic keeps the spot nearest its outline; a smaller one yields.
    shapes.sort((a, b) => b.size - a.size);
    const dots = [];
    for (const node of s.nodes) if (!node.isGroup && Number.isFinite(node.x) && GC.gcVisibleAtTime(node, s)) dots.push({ x: node.x, y: node.y, r: node.r || 6 });
    const seats = gcSeatTopicPlates(shapes.map((p) => p.entry), dots, k);
    shapes.forEach((shape, i) => {
      const { topic, hull, text } = shape;
      const seat = seats[i];
      const colour = s.topicColour ? s.topicColour(String(topic)) : GC.s.gcTokens.muted;
      ctx.beginPath();
      hull.forEach(([x, y], j) => (j ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.globalAlpha = 0.06;
      ctx.fillStyle = colour;
      ctx.fill();
      ctx.globalAlpha = 0.45;
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.5 / k;
      ctx.setLineDash([6 / k, 4 / k]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 0.88;
      ctx.fillStyle = GC.s.gcTokens.card;
      ctx.fillRect(seat.left, seat.top, seat.right - seat.left, seat.bottom - seat.top);
      s.topicPlates.push({ left: seat.left, right: seat.right, top: seat.top, bottom: seat.bottom, topic });
      //: The name in ink (a light topic colour is under 3:1 on the plate); the
      //: plate's edge carries the colour.
      ctx.globalAlpha = 1;
      ctx.lineWidth = 1.5 / k;
      ctx.strokeRect(seat.left, seat.top, seat.right - seat.left, seat.bottom - seat.top);
      ctx.fillStyle = GC.s.gcTokens.ink;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text, seat.x, (seat.top + seat.bottom) / 2);
    });
    ctx.restore();
  }

  //: **The Map of meaning names its groups** (owner, 2026-11-22: "almost no
  //: labels, no sense of what it means"). `/graph/projection` sends clusters
  //: of notes that sit together, each named by the words its notes share; here
  //: each is a faint outline and its name on a plate above it, seated clear of
  //: the dots and of the other plates (`gcSeatTopicPlates`), and entered in
  //: `topicPlates` so a note's own name keeps off it. The map's one muted line
  //: says when notes are placed by shared words, not meaning, and how to get
  //: the real map.
  function gcDrawMeaningNames(ctx, s, k) {
    const tree = s.size === "full" ? s.tree : null;
    if (!tree || !tree.map) return;
    const placed = new Map(s.nodes.filter((n) => Number.isFinite(n.x) && !n.isGroup).map((n) => [n.id, n]));
    const shapes = [];
    ctx.save();
    ctx.font = `600 ${12 / k}px ${GC.s.gcTokens.font}`;
    for (const group of tree.clusters || []) {
      const points = [];
      for (const id of group.ids) {
        const node = placed.get(id);
        if (!node || !GC.gcVisibleAtTime(node, s)) continue;
        const pad = (node.r || 6) + 10;
        for (let i = 0; i < 8; i++) points.push([node.x + pad * Math.cos(i * Math.PI / 4), node.y + pad * Math.sin(i * Math.PI / 4)]);
      }
      if (points.length < 24) continue;
      const hull = d3.polygonHull(points);
      if (!hull) continue;
      const top = hull.reduce((a, b) => (b[1] < a[1] ? b : a));
      shapes.push({
        id: group.id, hull, text: group.label, size: points.length,
        entry: {
          topic: group.id, cx: top[0], top: top[1], w: ctx.measureText(group.label).width + 10 / k,
          minX: hull.reduce((a, b) => Math.min(a, b[0]), Infinity), maxX: hull.reduce((a, b) => Math.max(a, b[0]), -Infinity),
        },
      });
    }
    shapes.sort((a, b) => b.size - a.size);
    const dots = [];
    for (const node of placed.values()) if (GC.gcVisibleAtTime(node, s)) dots.push({ x: node.x, y: node.y, r: node.r || 6 });
    const seats = gcSeatTopicPlates(shapes.map((p) => p.entry), dots, k);
    s.topicPlates = s.topicPlates || [];
    shapes.forEach((shape, i) => {
      const seat = seats[i];
      ctx.beginPath();
      shape.hull.forEach(([x, y], j) => (j ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.globalAlpha = 0.05;
      ctx.fillStyle = GC.s.gcTokens.accent;
      ctx.fill();
      ctx.globalAlpha = 0.88;
      ctx.fillStyle = GC.s.gcTokens.card;
      ctx.fillRect(seat.left, seat.top, seat.right - seat.left, seat.bottom - seat.top);
      s.topicPlates.push({ left: seat.left, right: seat.right, top: seat.top, bottom: seat.bottom, topic: shape.id });
      ctx.globalAlpha = 1;
      ctx.fillStyle = GC.s.gcTokens.ink;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(shape.text, seat.x, (seat.top + seat.bottom) / 2);
    });
    ctx.restore();
    if (tree.source === "words") {
      ctx.save();
      const pad = s.paintPad || { x: 0, y: 0 }; // a layer painted wider than the map starts that far outside it
      ctx.setTransform(s.dpr, 0, 0, s.dpr, s.dpr * pad.x, s.dpr * pad.y);
      ctx.font = `12px ${GC.s.gcTokens.font}`;
      ctx.fillStyle = GC.s.gcTokens.muted;
      ctx.textBaseline = "bottom"; // screen px, clear of the legend, zoom strip and corner map
      const long = "Placed by shared words, not meaning. Install the search model in Settings for the real map.";
      const text = ctx.measureText(long).width <= s.dims.w - 24 ? long : "Placed by shared words, not meaning.";
      ctx.textAlign = "center";
      ctx.fillText(text, s.dims.w / 2, gcNoticeBase(s.dims, ctx.measureText(text).width, GC.gcOverlayBoxes(s, { x: 0, y: 0, k: 1 })));
      ctx.restore();
    }
  }

  //: Above whatever floats along the bottom: it assumed a 400px legend (audit a3, c3).
  function gcNoticeBase(dims, width, boxes) {
    let base = dims.h - 10;
    for (const b of [...boxes].sort((a, b) => b.top - a.top)) if (b.left < (dims.w + width) / 2 && b.right > (dims.w - width) / 2 && b.top < base && b.bottom > base - 14) base = b.top - 6;
    return base;
  }
  //: GRAPH_PLAN KG6: a topic's card. A summary is asked for, never fetched on
  //: its own (a model pass); cached here and on the server by its notes; Stop
  //: abandons the ask. With no model the server answers from the shared terms.
  const gcTopicSummaries = new Map();

  let gcTopicAsk = null;

  function gcHideTopic() {
    gcTopicAsk?.abort();
    gcTopicAsk = null;
    document.getElementById("graph-topic")?.classList.add("hidden");
  }

  function gcShowTopic(topic, colour) {
    const box = document.getElementById("graph-topic");
    if (!box) return;
    gcTopicAsk?.abort();
    const key = [...topic.ids].sort((a, b) => a - b).join(",");
    const head = document.createElement("div");
    head.className = "graph-topic-head";
    const dot = document.createElement("span");
    dot.className = "graph-topic-dot";
    dot.style.setProperty("--topic-colour", colour);
    const name = document.createElement("strong");
    name.textContent = topic.name;
    //: The count is a muted line under the name, not a third item beside it: it
    //: wrapped to two lines as soon as the rename field took the name's room.
    const size = document.createElement("span");
    size.className = "muted graph-topic-count";
    size.textContent = nounCount(topic.size, "note");
    //: INBOX 547: a topic's name is found, and can be replaced by one of your
    //: own; an empty name brings the found one back.
    const tools = document.createElement("div");
    tools.className = "graph-topic-tools";
    const rename = smallButton("ph:pencil-simple", "Rename the topic", () => gcRenameTopicInline(topic, name, tools));
    rename.classList.add("icon-only");
    tools.append(rename);
    if (topic.named) {
      const back = smallButton("ph:arrow-counter-clockwise", `Use the found name, ${topic.found_name}`, () => gcSaveTopicName(topic, ""));
      back.classList.add("icon-only");
      tools.append(back);
    }
    tools.append(kebabMenu(gcTopicMenuRows(topic), `More actions for the topic ${topic.name}`));
    const close = smallButton("ph:x", "Close the topic", gcHideTopic);
    close.classList.add("icon-only");
    tools.append(close);
    head.append(dot, name, tools, size);
    const terms = document.createElement("p");
    terms.className = "muted graph-topic-terms";
    terms.textContent = topic.terms.length ? `Shared: ${topic.terms.map((t) => `${t.term} (${t.notes})`).join(", ")}` : "Nothing its notes share stands out.";
    //: Ledger L11: the category most of its notes already sit in, said, so the
    //: hand-off below can offer it rather than a name made up from the topic.
    const home = topic.category?.name || "";
    const homeLine = document.createElement("p");
    homeLine.className = "muted graph-topic-terms";
    if (home) homeLine.textContent = `Mostly in ${home} (${topic.category.count} of ${nounCount(topic.size, "note")}).`;
    const summary = document.createElement("p");
    summary.className = "graph-topic-summary";
    summary.setAttribute("aria-live", "polite");
    const actions = document.createElement("div");
    actions.className = "row graph-topic-actions";
    const say = (row) => {
      //: No model answered: the composer's extractive summary, said so (K8).
      summary.textContent = (row.source === "terms" ? "Summary (no AI): " : "") + row.summary;
    };
    const ask = smallButton("ph:sparkle Summarise", "One sentence about these notes: your local model writes it, or the composer does when none answers", async () => {
      const controller = new AbortController();
      gcTopicAsk = controller;
      setBusy(ask, true, "Summarising…");
      const stop = smallButton("ph:stop Stop", "Stop asking", () => controller.abort());
      actions.appendChild(stop);
      const row = await apiJson("/graph/topics/summary", {
        method: "POST",
        readOnly: true,
        silent: true,
        signal: controller.signal,
        body: JSON.stringify({ ids: topic.ids, name: topic.name, terms: topic.terms.map((t) => t.term) }),
      }).catch(() => null);
      stop.remove();
      setBusy(ask, false);
      if (gcTopicAsk === controller) gcTopicAsk = null;
      if (!row) {
        if (controller.signal.aborted) summary.textContent = "Stopped.";
        else summary.textContent = "The summary could not be made.";
        return;
      }
      if (row.source === "model") gcTopicSummaries.set(key, row);
      say(row);
    });
    //: A topic becomes a category only when asked (ledger 945, GRAPH_PLAN
    //: "Topics and categories": neither writes the other on its own). One
    //: move with one Undo, the batch bar's own (`moveNotesToCategory`).
    const file = smallButton("ph:folder-simple-plus File as a category", "File these notes under one category, named for the topic", async () => {
      const wanted = (await promptDialog(`File these ${nounCount(topic.size, "note")} under the category`, home || topic.name.replace(/^#/, ""), { confirmLabel: "File", check: categoryNameProblem })).trim();
      if (wanted) await moveNotesToCategory(topic.ids, wanted);
    });
    actions.append(ask, file);
    const known = gcTopicSummaries.get(key);
    if (known) say(known);
    box.replaceChildren(head, terms, ...(home ? [homeLine] : []), summary, actions);
    box.classList.remove("hidden");
  }

  //: **Merge and remove, saved as overrides** (ledger L711, the owner,
  //: 2026-11-12): laid over the worked-out topics by the notes they cover, one
  //: Undo each; the reset brings the automatic grouping back.
  async function gcTopicsRepaint() {
    if (typeof noteTopicsCache !== "undefined") noteTopicsCache.clear();
    gcHideTopic();
    await renderGraph();
  }

  async function gcTopicEditUndo(label, request) {
    const row = await request().catch((e) => { toast(`The topics were not changed: ${e?.message || e}`, true, { action: ["Try again", () => gcTopicEditUndo(label, request)] }); return null; });
    if (!row) return;
    pushRequestUndo(label, "/graph/topics/edits", "PUT", row.was, row.edits, gcTopicsRepaint);
    await gcTopicsRepaint();
  }

  const gcTopicPost = (route, ids) => () => apiJson(route, { method: "POST", body: JSON.stringify({ ids }) });

  //: The merges and the removals are kept apart: either can stay. The route answers what was there before.
  async function gcResetTopicEdits() {
    const made = graphStructure?.topic_edits || { merges: 0, removed: 0 };
    const items = [];
    if (made.merges) items.push({ key: "merges", label: `Merged topics (${made.merges})`, detail: "They are found apart again" });
    if (made.removed) items.push({ key: "excluded", label: `Notes taken out of topics (${made.removed})`, detail: "They are grouped again" });
    const picked = await askReset("Reset topic edits", items, { same: "There are no topic edits to reset." });
    if (!picked) return;
    const put = (edits) => apiJson("/graph/topics/edits", { method: "PUT", body: JSON.stringify(edits) });
    return gcTopicEditUndo("Reset the topic edits", async () => {
      const row = await put({ merges: [], excluded: [] });
      if (picked.length === items.length) return row;
      const kept = await put({ merges: picked.includes("merges") ? [] : row.was.merges, excluded: picked.includes("excluded") ? [] : row.was.excluded });
      return { edits: kept.edits, was: row.was };
    });
  }

  //: The topic card's ⋯ (`kebabMenu`): merge into another topic (a submenu of
  //: the others, largest first), remove this one, and the reset when any edit
  //: is saved. Removing ungroups the notes; none is deleted.
  function gcTopicMenuRows(topic) {
    const others = (graphStructure?.topics || []).filter((t) => t.id !== topic.id).slice(0, 12);
    const rows = [];
    if (others.length) {
      rows.push({
        label: "ph:arrows-merge Merge with",
        title: "Join this topic and another into one",
        items: others.map((t) => ({
          label: `${t.name} (${t.size})`,
          title: `Join these notes and ${nounCount(t.size, "note")} into one topic`,
          run: () => gcTopicEditUndo(`Merged the topics “${topic.name}” and “${t.name}”`, gcTopicPost("/graph/topics/merge", [...topic.ids, ...t.ids])),
        })),
      });
    }
    rows.push({
      label: "ph:eye-slash Remove topic",
      title: "Ungroup these notes, none deleted",
      description: "Ungroup these notes: none is deleted, and Undo or a reset brings the topic back",
      run: () => gcTopicEditUndo(`Removed the topic “${topic.name}”`, gcTopicPost("/graph/topics/remove", topic.ids)),
    });
    return rows;
  }

  //: A topic's name, saved (INBOX 547's route): an empty name brings the found
  //: one back. Every place that shows the name is brought up to date here: the
  //: legend, the open card, the plate on the next frame, and the note cards'
  //: chips (`noteTopicsCache`, notes-list.js) the next time they draw.
  async function gcSaveTopicName(topic, wanted) {
    const found = topic.found_name || topic.name;
    const was = topic.named ? topic.name : "";
    const row = await apiJson("/graph/topics/name", { method: "PUT", body: JSON.stringify({ ids: topic.ids, name: wanted }) }).catch((error) => {
      toast(voiceLine("failed", "rename the topic", error.message), true);
      return null;
    });
    if (!row) return false;
    pushRequestUndo(`Renamed the topic “${found}”`, "/graph/topics/name", "PUT", { ids: topic.ids, name: was }, { ids: topic.ids, name: wanted }, async () => {
      if (typeof noteTopicsCache !== "undefined") noteTopicsCache.clear();
      await renderGraph();
    });
    topic.found_name = found;
    topic.named = Boolean(row.name);
    topic.name = row.name || found;
    const item = document.querySelector(`#graph-legend [data-topic="${topic.id}"]`);
    if (item?.lastChild) item.lastChild.textContent = `${topic.name} (${topic.size})`;
    if (typeof noteTopicsCache !== "undefined") noteTopicsCache.clear();
    if (!document.getElementById("graph-topic")?.classList.contains("hidden")) gcShowTopic(topic, gcTopicColour(topic));
    GC.gcRequestDraw();
    return true;
  }

  //: **Renamed where it is written** (the owner, 2026-10-10: "I cant rename a
  //: topic??", "I still cant edit topics in the graph or anywhere else"). The
  //: only way in was a pencil on a card that only a legend entry under one
  //: colour rule opened. Now a field opens over the name itself: on the map's
  //: plate (double-click), on the topic's card and on a note's panel (their
  //: pencils). Enter or leaving the field saves, Escape keeps the old name, and
  //: an empty name brings the found one back. `anchor` is an element whose
  //: place the field takes; with none it sits over the topic's plate.
  function gcRenameTopicInline(topic, anchor = null, tools = null) {
    const s = gcTab;
    const box = s.canvas?.parentElement;
    document.querySelector(".graph-topic-rename")?.remove();
    const field = document.createElement("input");
    field.type = "text";
    field.maxLength = 80;
    field.className = "graph-topic-rename";
    field.value = topic.name;
    field.setAttribute("aria-label", `Rename the topic ${topic.name}`);
    field.title = "Enter to save, Escape to keep";
    field.setAttribute("aria-description", "Enter to save, Escape to keep the name; empty brings the found name back");
    if (anchor) {
      anchor.classList.add("hidden");
      anchor.after(field);
    } else {
      const plate = (s.topicPlates || []).find((p) => p.topic === topic.id);
      if (!plate || !box) return;
      const t = s.transform || d3.zoomIdentity;
      field.classList.add("is-floating");
      const width = Math.max(140, (plate.right - plate.left) * t.k + 24);
      //: **The plate's own size** (OPEN row 795): the field stood 42px tall
      //: over a 17px plate. It takes the plate's height, a few pixels over for
      //: its border, centred on it, in the plate's own 12px type.
      const plateH = (plate.bottom - plate.top) * t.k;
      const height = Math.round(plateH + 6);
      field.style.width = `${width}px`;
      field.style.height = `${height}px`;
      field.style.left = `${t.applyX((plate.left + plate.right) / 2) - width / 2}px`;
      field.style.top = `${t.applyY(plate.top) - (height - plateH) / 2}px`;
      box.appendChild(field);
    }
    let [done, edit] = [false, null];
    const finish = async (save) => {
      if (done) return;
      done = true;
      const wanted = field.value.trim();
      const held = document.activeElement === field || edit?.contains(document.activeElement);
      field.remove();
      edit?.remove();
      tools?.classList.remove("hidden");
      anchor?.classList.remove("hidden");
      if (held) tools?.focus(); // back on the pencil, not at the page's start
      if (save && wanted !== topic.name) await gcSaveTopicName(topic, wanted);
    };
    //: On the card the name edits in place with Save and Cancel where the
    //: pencil and X were. Their mousedown is kept off the field so its blur
    //: (which saves) does not fire before the press that means Cancel.
    if (tools) {
      edit = document.createElement("div");
      edit.className = "graph-topic-tools";
      const save = smallButton("ph:check", "Save the name", () => finish(true));
      const cancel = smallButton("ph:x", "Keep the old name", () => finish(false));
      for (const b of [save, cancel]) {
        b.classList.add("icon-only");
        b.addEventListener("mousedown", (event) => event.preventDefault());
      }
      edit.append(save, cancel);
      tools.classList.add("hidden");
      tools.after(edit);
    }
    field.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Enter") finish(true);
      else if (event.key === "Escape") finish(false);
    });
    field.addEventListener("blur", () => finish(true));
    field.focus();
    field.select();
  }

  //: The topic whose name plate is under a world point (plates are drawn under
  //: the Topic colour rule, `gcDrawTopicHulls`), or null.
  function gcPlateAtWorld(x, y, s = gcTab) {
    if (s.size !== "full" || s.bubbles || !s.topicPlates?.length || !graphStructure?.topics) return null;
    const slop = 3 / ((s.transform && s.transform.k) || 1);
    const plate = s.topicPlates.find((p) => x >= p.left - slop && x <= p.right + slop && y >= p.top - slop && y <= p.bottom + slop);
    return plate ? graphStructure.topics.find((topic) => topic.id === plate.topic) || null : null;
  }

  //: **A category's region is a target** (INBOX 1744, the owner: "on the other graph views that show
  //: categories, I should be able to select and interact with them as well"): in the Map and Tessellation the header
  //: band of its rectangle, in Tree and Radial its group node, on a map zoomed far out its bubble (`gcBubbleAt`).
  //: Click selects its notes, double-click frames it, right-click or a hold
  //: opens the category's own menu, and C then Enter does the first from the
  //: keyboard (graph.js). Tab only: a pane has no selection dock.
  const gcCat = (() => {
    function at(x, y, s = gcTab) {
      if (s.tree?.bandAt) return s.tree.bandAt(s, x, y);
      const rects = s.size === "full" && s.tree && s.tree.treemap;
      if (!rects) return GC.gcGroupAt(s, x, y);
      return rects.find((r) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y0 + (r.head || 18) + 1) || null;
    }

    //: The category a press means: a group node's (Tree, Radial), or the header
    //: band's (Map, Tessellation) when no note is under it; undefined otherwise.
    function of(node, x, y, s = gcTab) {
      if (node) return node.isGroup && node.id !== "root" ? node.category : undefined;
      const band = GC.gcBubbleAt(x, y, s) || at(x, y, s);
      return band ? band.category : undefined;
    }

    function categoryNotes(category, s = gcTab) {
      return s.nodes.filter((n) => !n.isGroup && n.category === category && Number.isFinite(n.x) && GC.gcVisibleAtTime(n, s));
    }

    //: The same selection the lasso makes (`s.selected`, the dock), replacing it,
    //: or added to it with Shift as a second lasso sweep is.
    function select(category, s = gcTab, add = false) {
      const notes = categoryNotes(category, s);
      if (!add) s.selected.clear();
      for (const n of notes) s.selected.add(n.id);
      GC.gcSelectionChanged(s);
      GC.gcRequestDraw(s);
      const name = category || "Unfiled";
      announce(notes.length ? `Selected ${nounCount(notes.length, "note")} in ${name}.` : `${name} has no notes on this map.`);
    }

    function frame(rect, s = gcTab) {
      s.userZoomed = true;
      const reach = s.zoom.scaleExtent();
      frameTree(s.svg, s.zoom, [{ x: rect.x0, y: rect.y0, corner: true }, { x: rect.x1, y: rect.y1, corner: true }], s.dims.w, s.dims.h, false);
      s.zoom.scaleExtent(reach); //: How far out the map goes is the whole map's, not one category's.
    }

    //: The category's menu: the rows every other place offers one (`categoryMenuItems`,
    //: notes-list.js) after the two the map adds.
    function menu(category, clientX, clientY, s = gcTab) {
      const rect = (s.tree && s.tree.treemap || []).find((r) => r.category === category);
      const items = [{ label: "ph:selection-all Select its notes", title: `Select every note in ${category || "Unfiled"} on this map`, run: () => select(category, s) }];
      if (rect) items.push({ label: "ph:corners-out Frame it", title: "Zoom to this category", run: () => frame(rect, s) });
      const meta = typeof categoryMeta !== "undefined" && category ? categoryMeta.get(category) : null;
      if (meta && category !== "Uncategorised") items.push(...categoryMenuItems(meta));
      openMenuAtPoint(items, `Actions for ${category || "Unfiled"}`, clientX, clientY, document.getElementById("graph-box"));
    }
    //: The shown hover card as a box in world units, for the names to keep off.
    function cardBoxes(s, t) {
      const card = s._hoverCard;
      if (!card || card.hidden || card._ax == null) return [];
      return [{ left: (card._ax - t.x) / t.k, right: (card._ax + (card._w || 0) - t.x) / t.k, top: (card._ay - t.y) / t.k, bottom: (card._ay + (card._h || 0) - t.y) / t.k }];
    }
    return { at, of, select, frame, menu, cardBoxes };
  })();

  function gcPlateTitle(topic, s = gcTab) {
    if (!topic) return "";
    return s.layoutKind === "force"
      ? `${topic.name}: drag to move the topic, double-click to rename, click for its card`
      : `${topic.name}: double-click to rename, click for its card`;
  }

  //: A topic's drawn notes: what a drag by its name carries.
  function gcTopicMembers(topic, s = gcTab) {
    const ids = new Set(topic.ids.map(String));
    return s.nodes.filter((node) => ids.has(String(node.id)) && Number.isFinite(node.x) && GC.gcVisibleAtTime(node, s));
  }

  //: The note a topic is held by: its most linked one (`core_id`), or the
  //: first drawn member when that one is filtered out.
  function gcTopicCore(topic, s = gcTab) {
    const members = gcTopicMembers(topic, s);
    return members.find((node) => String(node.id) === String(topic.core_id)) || members[0] || null;
  }

  //: A topic opened: its notes lit and its card shown, as its legend entry does.
  function gcOpenTopic(topic) {
    graphHighlightIds = new Set(topic.ids);
    applyGraphHighlight();
    gcShowTopic(topic, gcTopicColour(topic));
  }

  //: A topic's colour as the map draws it (`s.topicColour`, set per render).
  function gcTopicColour(topic, s = gcTab) {
    return s.topicColour ? s.topicColour(String(topic.id)) : GC.s.gcTokens.muted;
  }

  //: **The map's dots keep clear of each other** (the owner, 2026-12-13: the map of meaning "is
  //: hard to read", about ten dots stacked in one place). The projection puts notes that mean alike
  //: on one point (41 notes on 4 points with no meaning model, 178 dots on dots), so each dot is
  //: pushed clear of its neighbours, with room for a name, and pulled back to its own point: the map
  //: keeps its shape. A coarser push than the force layout's clearance (GRAPH_PLAN decision,
  //: `clearanceForce`: allowed while the overlaps stay within budget). Seeded, so it reads the same each time.
  const GC_MAP_GAP = 16;
  const GC_MAP_STEPS = 20000;
  //: Kept for the projection it was made from: a render with the same points (a filter, a slider)
  //: reads it back, not 80 ms again at 500 notes. Past 2,000 notes the map is a cloud read by its
  //: names over each group, and the push would cost a third of a second.
  let gcMapKept = { key: "", at: [] };
  function gcMapSpread(nodes) {
    if (nodes.length < 2 || nodes.length > 2000) return;
    const key = nodes.map((n) => `${n.id}:${Math.round(n.x)}:${Math.round(n.y)}`).join(",");
    if (key === gcMapKept.key) {
      nodes.forEach((n, i) => Object.assign(n, gcMapKept.at[i]));
      return;
    }
    const room = nodes.map((n, index) => ({ index, x: n.x, y: n.y, vx: 0, vy: 0, px: n.x, py: n.y, r: graphNodeRadius(n) + GC_MAP_GAP }));
    let seed = 1;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    //: The forces stepped here, not by `d3.forceSimulation`, which starts a timer of its own.
    const forces = [d3.forceX((n) => n.px).strength(0.08), d3.forceY((n) => n.py).strength(0.08), d3.forceCollide((n) => n.r).iterations(2)];
    for (const force of forces) force.initialize(room, random);
    let alpha = 1;
    //: A fixed budget of steps over all the dots (measured in Chromium: 41 notes in 5 ms, 2,000 in 113 ms).
    for (let tick = Math.max(8, Math.min(80, Math.round(GC_MAP_STEPS / nodes.length))); tick > 0; tick--) {
      alpha *= 0.977;
      for (const force of forces) force(alpha);
      for (const p of room) {
        p.x += p.vx *= 0.6;
        p.y += p.vy *= 0.6;
      }
    }
    gcMapKept = { key, at: room.map((p) => ({ x: p.x, y: p.y })) };
    nodes.forEach((n, i) => Object.assign(n, gcMapKept.at[i]));
  }
  graphLate.mapSpread = gcMapSpread;

  //: **A note with references wears a small mark** (L-graph-127): a quiet ink dot at the upper right of
  //: the node, with a card-coloured hairline so it holds on any colour. Two pixels of radius on screen
  //: at every zoom, none where the node itself is under `GC_LOD_PX`, and none for a note the search dims.
  function gcDrawRefMarks(f, drawn) {
    const { s, ctx, k } = f;
    const pixelScale = k * (s.dpr || 1);
    for (const node of drawn) {
      if (!node.has_refs || node._dim) continue;
      const r = GC.gcDotR(node, s);
      if (r * pixelScale < 3) continue;
      ctx.globalAlpha = Math.min(0.9, GC.gcLitAlpha(node._lit));
      ctx.beginPath();
      ctx.arc(node.x + r * 0.72, node.y - r * 0.72, 2.2 / k, 0, Math.PI * 2);
      ctx.fillStyle = GC.s.gcTokens.ink;
      ctx.fill();
      ctx.lineWidth = 1 / k;
      ctx.strokeStyle = GC.s.gcTokens.card;
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  Object.assign(GC, { gcDrawRefMarks, gcSaveTopicName, gcCat, gcDrawMeaningNames, gcDrawNebulae, gcDrawTopicHulls, gcDrawTreemap, gcHideTopic, gcOpenTopic, gcPlateAtWorld, gcPlateTitle, gcRenameTopicInline, gcResetTopicEdits, gcShowTopic, gcTopicCore, gcTopicMembers, gcTopicSummaries, gcTreeFrameNodes, gcArcDensestCentre });
  Object.assign(window, { gcCat, gcOpenTopic, gcRenameTopicInline, gcTopicMembers, gcTopicSummaries, gcTreeFrameNodes });
})();
