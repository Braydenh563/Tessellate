// Tessellate: the graph canvas, what the Web says before anything is pointed at (graph-canvas.js and its siblings).
//
// Each category's cloud wears its name and count, and on a big map seen
// whole its best-connected note too; there the lines between two categories are one ribbon, as wide as their number.

(() => {
  const GC = window.GraphCanvasKit;

  const GC_CLOUD_LEAST = 3; //: Two notes are a pair, not a region.
  const GC_CLOUD_CORE = 0.8; //: The share of a category's notes, nearest its middle, that is its cloud: strays do not move its name.
  const GC_CLOUD_OWN = 0.5; //: The least share of the dots in its middle half that are its own: under it the category is scattered, not a cloud.
  const GC_HUB_CUT = 34;
  const GC_NAME_PX = 15;
  const GC_MOST_LEAST_W = 900; //: Under this the longer line of a name runs past the map's side (820 px: two of seven).

  //: Names and counts are the category's, so only the Web coloured by category wears them.
  function gcGroupsOn(s) {
    if (s.size !== "full" || s.layoutKind !== "force" || s.tree) return false;
    return graphColourMode() === "category";
  }

  const gcMedian = (list) => list.sort((a, b) => a - b)[list.length >> 1];

  //: Each category's cloud: its middle, its box and its best-connected note, largest first.
  function gcClouds(s) {
    const by = new Map();
    for (const n of s.nodes) {
      if (n.isGroup || !Number.isFinite(n.x) || !GC.gcVisibleAtTime(n, s)) continue;
      if (!by.has(n.category)) by.set(n.category, []);
      by.get(n.category).push(n);
    }
    const clouds = [];
    for (const [category, notes] of by) {
      if (notes.length < GC_CLOUD_LEAST) continue;
      const [x, y] = [gcMedian(notes.map((n) => n.x)), gcMedian(notes.map((n) => n.y))];
      const far = (n) => (n.x - x) ** 2 + (n.y - y) ** 2;
      const outward = notes.map((n) => [far(n), n]).sort((a, b) => a[0] - b[0]);
      //: A name set down among other categories' dots says they are its own (21 unlinked notes: "General" stood in grey ones).
      const half = outward[notes.length >> 1][0];
      let within = 0;
      for (const others of by.values()) for (const n of others) within += far(n) <= half;
      if ((notes.length >> 1) + 1 < within * GC_CLOUD_OWN) continue;
      const near = outward.slice(0, Math.ceil(notes.length * GC_CLOUD_CORE));
      const cloud = { category, count: notes.length, x, y, r: Math.sqrt(near.at(-1)[0]), x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity, hub: null };
      for (const [, n] of near) {
        const r = n.r || 6;
        cloud.x0 = Math.min(cloud.x0, n.x - r);
        cloud.x1 = Math.max(cloud.x1, n.x + r);
        cloud.y0 = Math.min(cloud.y0, n.y - r);
        cloud.y1 = Math.max(cloud.y1, n.y + r);
      }
      const links = (n) => s.adj.get(n.id)?.size || 0;
      cloud.hub = notes.reduce((best, n) => (links(n) > links(best) ? n : best));
      if (links(cloud.hub) < 2) cloud.hub = null;
      clouds.push(cloud);
    }
    return clouds.sort((a, b) => b.count - a.count);
  }

  //: A big map seen whole: too many notes to name, too many lines to follow.
  const gcSeenWhole = (s, k) => s.nodes.length > GC.GC_LABEL_ALL_MAX && k <= GC.gcLabelZoom();

  //: **A name stands against its own cloud**, above it or below, where it hides the fewest notes: lifted clear of
  //: every dot, as a topic's plate is, one stood over its neighbour's cloud and another left the map.
  //: `was` is each name's last place: it is kept until another is clearly better, so no name hops as the map is zoomed.
  function gcSeatNames(clouds, dots, k, was, dotScale = 1) {
    const seats = [];
    const [west, east] = [Math.min(...clouds.map((c) => c.x0)), Math.max(...clouds.map((c) => c.x1))];
    for (const c of clouds) {
      const [w, h] = [c.lineW + 14 / k, (c.most ? 38 : 22) / k];
      //: No seat is within the cloud's own rows, so only the dots just above and below them are ever asked about.
      const pad = 24 / k;
      const near = dots.filter((d) => (d.y < c.y0 + pad ? d.y > c.y0 - h * 3 - pad : d.y > c.y1 - pad && d.y < c.y1 + h * 3 + pad) && Math.abs(d.x - c.x) < c.x1 - c.x0 + w);
      let best = null;
      for (const slide of [0, -0.2, 0.2, -0.4, 0.4, -0.6, 0.6]) {
        const left = c.x + slide * (c.x1 - c.x0) - w / 2;
        for (let step = 0; step < 10; step++) {
          const away = (step >> 1) * h * 0.3 + 4 / k;
          const top = step % 2 ? c.y1 + away : c.y0 - away - h;
          const place = `${slide} ${step}`;
          const box = { cloud: c, place, left, right: left + w, top, bottom: top + h };
          //: Past the map's own width a name makes the fit smaller, or is cut by the edge.
          const past = Math.max(0, west - box.left, box.right - east);
          let cost = Math.abs(slide) + step * 0.15 + (past / w) * 8 - (was.get(c.category) === place ? 3 : 0);
          for (const d of near) {
            //: Beside another category's note the name would read as that note's, so it is kept further off.
            const own = d.category === c.category;
            const r = d.r * dotScale + (own ? 0 : 8 / k);
            if (d.x + r > box.left && d.x - r < box.right && d.y + r > box.top && d.y - r < box.bottom) cost += own ? 1 : 2;
          }
          for (const p of seats) if (box.left < p.right && p.left < box.right && box.top < p.bottom && p.top < box.bottom) cost += 100;
          if (!best || cost < best.cost) best = { ...box, cost };
        }
      }
      was.set(c.category, best.place);
      seats.push(best);
    }
    return seats;
  }

  //: Each cloud's words and their widths, in world units: the zoom sizes them, from widths measured once (`gcLabelWidth`).
  function gcGroupWords(s, k, clouds, whole) {
    for (const cloud of clouds) {
      cloud.name = cloud.category || "Unfiled";
      cloud.ringed = whole ? cloud.hub : null;
      cloud.most = cloud.ringed && s.dims.w >= GC_MOST_LEAST_W ? `Most linked: ${GC.gcLabelCut(cloud.ringed.preview || "Untitled", GC_HUB_CUT)}` : "";
      cloud.nameW = GC.gcLabelWidth(cloud.name, GC_NAME_PX / k) * 1.04; // set a weight heavier than it is measured
      cloud.lineW = Math.max(cloud.nameW + 8 / k + GC.gcLabelWidth(cloud.count.toLocaleString(), 12 / k), GC.gcLabelWidth(cloud.most, 12 / k));
    }
  }

  //: The clouds and the dots a name may hide, measured once for a map at rest: a zoom moves neither.
  function gcMeasured(s, key) {
    if (key && s.groupSet?.measured?.key === key && s.groupSet.of === s.nodes) return s.groupSet.measured;
    const dots = s.nodes.filter((n) => !n.isGroup && Number.isFinite(n.x) && GC.gcVisibleAtTime(n, s)).map(({ x, y, r = 6, category }) => ({ x, y, r, category }));
    return { key, clouds: gcClouds(s), dots };
  }

  //: The clouds, seated and counted; kept while only the camera pans, which moves nothing on the map.
  function gcGroupSet(s, k) {
    const still = !s.layoutRunning && !s.gliding;
    const key = [k, s.epoch, s.dims.w, s.timeCutoff].join();
    if (still && s.groupSet?.key === key && s.groupSet.of === s.nodes) return s.groupSet;
    const measured = gcMeasured(s, still && [s.epoch, s.timeCutoff].join());
    const { clouds, dots } = measured;
    const whole = gcSeenWhole(s, k);
    gcGroupWords(s, k, clouds, whole);
    const was = (s.groupWas ||= new Map());
    const sides = [...was].join();
    const plates = gcSeatNames(clouds, dots, k, was, s.dotScale);
    if (still && sides !== [...was].join()) gcFitForNames(s);
    return (s.groupSet = { key: still && key, of: s.nodes, measured, plates, ties: whole ? gcGroupTies(s, clouds) : null });
  }

  //: The fit was balanced on where the names stood: one that changes side at the fitted zoom could land under the bar,
  //: so the map is framed once more, and only while the person has not moved it.
  function gcFitForNames(s) {
    if (s.userZoomed || s.fitCheck || !s.fitOver || s.groupFit === s.epoch) return;
    s.groupFit = s.epoch;
    s.fitCheck = 1;
  }

  //: The names' seats, before the notes' own names are seated (they keep off `topicPlates`), and the ribbons.
  //: A hidden frame at rest seats them too: the first fit is balanced on it (`gcBalanceFit`). One of a map still settling
  //: does not: fifteen of those measured 2,000 notes for 490 ms, for names nobody saw.
  function gcSeatGroups({ ctx, s, k, hl, unseen }) {
    s.groupPlates = s.groupTies = null;
    if ((unseen && s.layoutRunning) || !gcGroupsOn(s)) return;
    const { plates, ties } = gcGroupSet(s, k);
    if (plates.length < 2) return;
    s.groupPlates = plates;
    s.topicPlates = plates.map(({ left, right, top, bottom }) => ({ left, right, top, bottom })); // no topic wears a plate in this colour rule
    if (ties && !hl.active && !unseen) gcDrawRibbons(ctx, s, k, (s.groupTies = ties), hl.hovering);
  }

  //: A line between two named clouds. A contradiction is a warning, never one of a number.
  function gcTied({ groupOf }, { source, target, link_type: type }) {
    return type !== "contradicts" && source.category !== target.category && groupOf.has(source.category) && groupOf.has(target.category);
  }

  //: The lines between two categories, counted; each category's two strongest are the ones to see first.
  function gcGroupTies(s, clouds) {
    const at = (s.groupOf = new Map(clouds.map((c) => [c.category, c])));
    const ties = new Map();
    for (const edge of s.edges) {
      if (!gcTied(s, edge)) continue;
      const [a, b] = [at.get(edge.source.category), at.get(edge.target.category)];
      const key = [a.name, b.name].sort().join("\n");
      const tie = ties.get(key) || { a, b, n: 0, main: false };
      tie.n += 1;
      ties.set(key, tie);
    }
    const all = [...ties.values()].sort((a, b) => b.n - a.n);
    for (const c of clouds) for (const tie of all.filter((t) => t.a === c || t.b === c).slice(0, 2)) tie.main = true;
    return all;
  }

  //: Whether this line is drawn as part of a ribbon now.
  const gcInRibbon = (s, edge) => Boolean(s.groupTies && gcTied(s, edge));

  //: The lines still drawn one by one: a hover's and a dragged note's always are.
  const gcOutsideRibbons = (s) => (s.groupTies ? s.edges.filter((edge) => !gcInRibbon(s, edge)) : s.edges);
  //: A world map names its own places and a ribboned Web its own best-connected notes, so neither wants landmarks.
  const gcNamesItself = (s) => Boolean(s.tree?.map || s.groupTies);

  function gcDrawRibbons(ctx, s, k, ties, dimmed) {
    ctx.save();
    ctx.lineCap = "round";
    for (const { a, b, n, main } of [...ties].reverse()) {
      const [dx, dy] = [b.x - a.x, b.y - a.y];
      const far = Math.hypot(dx, dy) || 1;
      const [from, to] = [Math.min(0.45, a.r / far), Math.min(0.45, b.r / far)];
      const ends = [a.x + dx * from, a.y + dy * from, b.x - dx * to, b.y - dy * to];
      const fade = ctx.createLinearGradient(...ends);
      fade.addColorStop(0, GC.gcLodInk(s, s.colourOf({ isGroup: true, category: a.category })));
      fade.addColorStop(1, GC.gcLodInk(s, s.colourOf({ isGroup: true, category: b.category })));
      ctx.globalAlpha = dimmed ? 0.08 : main ? 0.55 : 0.3;
      ctx.lineWidth = (main ? 2 + 7 * (n / ties[0].n) : 1) / k;
      ctx.strokeStyle = fade;
      ctx.beginPath();
      ctx.moveTo(ends[0], ends[1]);
      ctx.quadraticCurveTo((ends[0] + ends[2]) / 2 - dy * 0.08, (ends[1] + ends[3]) / 2 + dx * 0.08, ends[2], ends[3]);
      ctx.stroke();
    }
    ctx.restore();
  }

  function gcDrawGroupNames(ctx, s, k) {
    if (!s.groupPlates) return;
    const { card, ink, muted, font } = GC.s.gcTokens;
    ctx.save();
    ctx.textBaseline = "middle";
    for (const { cloud: c, left, right, top, bottom } of s.groupPlates) {
      const colour = GC.gcLodInk(s, s.colourOf({ isGroup: true, category: c.category }));
      if (c.ringed) {
        ctx.beginPath();
        ctx.arc(c.ringed.x, c.ringed.y, (c.ringed.r || 6) * (s.dotScale || 1) + 4 / k, 0, Math.PI * 2);
        ctx.lineWidth = 2 / k;
        ctx.strokeStyle = ink;
        ctx.stroke();
      }
      ctx.globalAlpha = 0.9;
      ctx.fillStyle = card;
      ctx.beginPath();
      ctx.roundRect(left, top, right - left, bottom - top, 6 / k);
      ctx.fill();
      ctx.globalAlpha = 1;
      //: The words are set in screen pixels: a font of a pixel or two, scaled up, spaces its letters wrongly.
      ctx.save();
      ctx.translate(left + 7 / k, top + 11 / k);
      ctx.scale(1 / k, 1 / k);
      ctx.textAlign = "left";
      ctx.font = `600 ${GC_NAME_PX}px ${font}`;
      ctx.fillStyle = colour;
      ctx.fillText(c.name, 0, 0);
      ctx.font = `400 12px ${font}`;
      ctx.fillStyle = muted;
      ctx.fillText(c.count.toLocaleString(), c.nameW * k + 8, 0);
      ctx.fillStyle = ink;
      if (c.most) ctx.fillText(c.most, 0, 17);
      ctx.restore();
    }
    ctx.restore();
  }

  //: A cloud's name is a target like a Treemap's header: its cloud, for `gcCat.at`.
  function gcGroupAt(s, x, y) {
    if (s.bubbles || !s.groupPlates || !gcGroupsOn(s)) return null;
    return s.groupPlates.find((p) => x >= p.left && x <= p.right && y >= p.top && y <= p.bottom)?.cloud || null;
  }

  Object.assign(GC, { gcDrawGroupNames, gcGroupAt, gcGroupsOn, gcInRibbon, gcNamesItself, gcOutsideRibbons, gcSeatGroups, gcSeenWhole });
})();
