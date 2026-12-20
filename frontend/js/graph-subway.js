// The Subway layout (L-graph-116; design brief in docs/roadmap/GRAPH_PLAN.md): categories are coloured
// lines, notes are stations on a grid, links run as horizontal, vertical or 45 degree segments with
// rounded corners, and a station that reaches three or more other lines is ringed. Pure maths
// (`layout`, `route`, run in node by tests/test_graph_subway_l116.py) and the drawing, registered as
// `gcLayouts.subway` for `layoutHierarchy` and the hooks the Matrix layout reads off `tree`.
(() => {
  const GRID = 22;
  const LINES = 9; // eight categories and one "Other"
  const OTHER = "Other categories";
  const GAP = 2; // cells between blocks
  const RADIUS = 8;
  const idKey = (n) => String(n.id);
  const cutName = (text, max) => {
    const t = String(text || "").replace(/\s+/g, " ").trim() || "Untitled";
    return t.length > max ? `${t.slice(0, max - 1)}…` : t;
  };

  //: A greedy chain: the best-linked note first, then its best-linked unvisited neighbour, else the next best-linked.
  function chainOrder(notes, info) {
    const degree = (n) => (info && info.degree && info.degree.get(n.id)) || 0;
    const rank = (a, b) => degree(b) - degree(a) || (idKey(a) < idKey(b) ? -1 : 1);
    const sorted = notes.slice().sort(rank);
    const by = new Map(sorted.map((n) => [n.id, n]));
    const seen = new Set();
    const out = [];
    for (const start of sorted) {
      let at = start;
      while (at && !seen.has(at.id)) {
        seen.add(at.id);
        out.push(at);
        let next = null;
        for (const id of (info && info.near && info.near.get(at.id)) || []) {
          const cand = by.get(id);
          if (cand && !seen.has(id) && (!next || rank(cand, next) < 0)) next = cand;
        }
        at = next;
      }
    }
    return out;
  }

  function groupLines(nodes) {
    const by = new Map();
    for (const n of nodes) {
      const key = n.category || "";
      if (!by.has(key)) by.set(key, []);
      by.get(key).push(n);
    }
    const sorted = [...by.entries()].sort((a, b) => b[1].length - a[1].length || (a[0] < b[0] ? -1 : 1));
    const lines = sorted.slice(0, LINES - 1).map(([name, notes]) => ({ name: name || "Unfiled", notes }));
    const rest = sorted.slice(LINES - 1);
    if (rest.length) lines.push({ name: OTHER, notes: rest.flatMap(([, notes]) => notes), other: true });
    return lines;
  }

  //: Each line's block is a snake of cells; the blocks are packed in shelves, the biggest first.
  function seat(lines, tree) {
    const total = lines.reduce((s, l) => s + l.order.length, 0);
    const shelfW = Math.max(4, Math.ceil(Math.sqrt(total * 1.8)));
    let x = 0;
    let y = 0;
    let shelfH = 0;
    let right = 0;
    for (const line of lines) {
      const n = line.order.length;
      const cols = Math.max(1, Math.min(shelfW, Math.ceil(Math.sqrt(n * 1.6))));
      const rows = Math.ceil(n / cols);
      if (x > 0 && x + cols > shelfW) {
        x = 0;
        y += shelfH + GAP;
        shelfH = 0;
      }
      line.order.forEach((note, i) => {
        const r = Math.floor(i / cols);
        const c = r % 2 ? cols - 1 - (i % cols) : i % cols;
        note.x = note.fx = (x + c + 0.5) * GRID;
        note.y = note.fy = (y + r + 0.5) * GRID;
        note.cell = { w: GRID, h: GRID };
        note.depth = 1;
        tree.nodes.push(note);
      });
      line.box = { x: x * GRID, y: y * GRID, w: cols * GRID, h: rows * GRID };
      right = Math.max(right, (x + cols) * GRID);
      shelfH = Math.max(shelfH, rows);
      x += cols + GAP;
    }
    return { width: right, height: (y + shelfH) * GRID };
  }

  //: The stations that reach three or more other lines, the best reach first, at most a tenth of the notes.
  function interchanges(lines, info) {
    const lineOf = new Map();
    lines.forEach((l, i) => l.order.forEach((n) => lineOf.set(n.id, i)));
    const reach = [];
    for (const [id, near] of (info && info.near) || []) {
      if (!lineOf.has(id)) continue;
      const others = new Set();
      for (const other of near) if (lineOf.has(other) && lineOf.get(other) !== lineOf.get(id)) others.add(lineOf.get(other));
      if (others.size >= 3) reach.push([id, others.size, (info.degree && info.degree.get(id)) || 0]);
    }
    reach.sort((a, b) => b[1] - a[1] || b[2] - a[2] || (String(a[0]) < String(b[0]) ? -1 : 1));
    return reach.slice(0, Math.max(3, Math.ceil(lineOf.size / 10))).map(([id]) => id);
  }

  function layoutSubway(nodes, width, height, info) {
    const tree = { nodes: [], links: [], useLinks: true, ownNames: false, subwayLayout: true };
    const lines = groupLines(nodes);
    for (const line of lines) line.order = chainOrder(line.notes, info);
    const size = seat(lines, tree);
    const rings = interchanges(lines, info);
    tree.subway = {
      grid: GRID,
      width: size.width,
      lines: lines.map((l, i) => ({ name: l.name, other: !!l.other, hue: (i * 41) % 360, order: l.order.map((n) => n.id), count: l.order.length, box: l.box })),
      interchanges: rings,
    };
    tree.frame = [{ x: -GRID, y: -GRID, corner: true }, { x: size.width + GRID, y: size.height + GRID, corner: true }];
    return tree;
  }

  // --- routes ----------------------------------------------------------------

  //: Horizontal, then 45 degrees, then horizontal (vertical, 45, vertical when the rise is the larger).
  function route(a, b) {
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const adx = Math.abs(dx);
    const ady = Math.abs(dy);
    const sx = Math.sign(dx);
    const sy = Math.sign(dy);
    if (!adx || !ady || adx === ady) return [[a.x, a.y], [b.x, b.y]];
    if (adx > ady) {
      const half = (adx - ady) / 2;
      return [[a.x, a.y], [a.x + sx * half, a.y], [a.x + sx * (half + ady), b.y], [b.x, b.y]];
    }
    const half = (ady - adx) / 2;
    return [[a.x, a.y], [a.x, a.y + sy * half], [b.x, a.y + sy * (half + adx)], [b.x, b.y]];
  }

  //: The points as one SVG path with each corner rounded by up to RADIUS.
  function rounded(points) {
    const f = (v) => v.toFixed(1);
    let d = `M${f(points[0][0])},${f(points[0][1])}`;
    for (let i = 1; i < points.length - 1; i++) {
      const [px, py] = points[i - 1];
      const [cx, cy] = points[i];
      const [nx, ny] = points[i + 1];
      const lin = Math.hypot(cx - px, cy - py);
      const lout = Math.hypot(nx - cx, ny - cy);
      const r = Math.min(RADIUS, lin / 2, lout / 2);
      const bx = cx - ((cx - px) / lin) * r;
      const by = cy - ((cy - py) / lin) * r;
      const ex = cx + ((nx - cx) / lout) * r;
      const ey = cy + ((ny - cy) / lout) * r;
      d += `L${f(bx)},${f(by)}Q${f(cx)},${f(cy)} ${f(ex)},${f(ey)}`;
    }
    const last = points[points.length - 1];
    return `${d}L${f(last[0])},${f(last[1])}`;
  }

  function polyDistance(points, x, y) {
    let best = Infinity;
    for (let i = 1; i < points.length; i++) {
      const [px, py] = points[i - 1];
      const dx = points[i][0] - px;
      const dy = points[i][1] - py;
      const len = dx * dx + dy * dy;
      const u = len ? Math.max(0, Math.min(1, ((x - px) * dx + (y - py) * dy) / len)) : 0;
      best = Math.min(best, Math.hypot(x - (px + u * dx), y - (py + u * dy)));
    }
    return best;
  }

  const hooks = (tree) => {
    tree.path = (edge) => rounded(route(edge.source, edge.target));
    tree.box = (edge) => [Math.min(edge.source.x, edge.target.x), Math.min(edge.source.y, edge.target.y), Math.max(edge.source.x, edge.target.x), Math.max(edge.source.y, edge.target.y)];
    tree.dist = (edge, x, y) => polyDistance(route(edge.source, edge.target), x, y);
    tree.edgeTitle = (edge) => `${cutName(edge.source.preview, 40)} and ${cutName(edge.target.preview, 40)}. Click to see this connection`;
    tree.miniPath = (link, toMini) =>
      route(link.source, link.target)
        .map(([x, y], i) => {
          const [mx, my] = toMini(x, y);
          return `${i ? "L" : "M"}${mx.toFixed(1)},${my.toFixed(1)}`;
        })
        .join("");
    tree.paint = (ctx, s, k) => paintLines(ctx, s, k);
    return tree;
  };

  // --- the lines -------------------------------------------------------------

  const stationPoints = (s, line) => {
    const byId = s._subwayIndex && s._subwayIndex.nodes === s.nodes ? s._subwayIndex.map : null;
    let map = byId;
    if (!map) {
      map = new Map(s.nodes.map((n) => [n.id, n]));
      s._subwayIndex = { nodes: s.nodes, map };
    }
    return line.order.map((id) => map.get(id)).filter((n) => n && Number.isFinite(n.x)).map((n) => [n.x, n.y]);
  };

  function paintLines(ctx, s, k) {
    const sw = s.tree && s.tree.subway;
    if (!sw) return;
    const GC = window.GraphCanvasKit;
    const tokens = GC.s.gcTokens;
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = Math.max(4, 2.2 / k);
    ctx.globalAlpha = s.paintMode === "dim" ? 0.18 : 0.55;
    for (const line of sw.lines) {
      const pts = stationPoints(s, line);
      if (pts.length < 2) continue;
      ctx.strokeStyle = line.other ? tokens.muted : `hsl(${line.hue} 55% 48%)`;
      ctx.stroke(new Path2D(rounded(pts)));
    }
    //: The line names, at the head of each block.
    ctx.globalAlpha = 1;
    ctx.fillStyle = tokens.ink;
    ctx.font = `600 ${Math.max(12, 12 / k)}px ${tokens.font || "sans-serif"}`;
    ctx.textBaseline = "bottom";
    ctx.textAlign = "left";
    for (const line of sw.lines) ctx.fillText(`${cutName(line.name, 22)} (${line.count})`, line.box.x, line.box.y - 4 / k);
    //: Interchanges: a ring round the station.
    ctx.strokeStyle = tokens.ink;
    ctx.lineWidth = Math.max(1.5, 1.5 / k);
    const byId = s._subwayIndex && s._subwayIndex.map;
    for (const id of sw.interchanges) {
      const n = byId && byId.get(id);
      if (!n || !Number.isFinite(n.x)) continue;
      ctx.beginPath();
      ctx.arc(n.x, n.y, Math.max(8, 4 / k), 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();
  }

  function subwayLine(tree) {
    const sw = tree && tree.subway;
    if (!sw) return "";
    return `each coloured line is a category (${nounCount(sw.lines.length, "line")}), each station a note; links run straight or at 45 degrees; a ringed station links to three or more other lines.`;
  }

  window.gcLayouts = window.gcLayouts || {};
  window.gcLayouts.subway = {
    layout: (nodes, width, height, info) => hooks(layoutSubway(nodes, width, height, info)),
    line: (s) => subwayLine(s && s.tree),
    route,
  };
})();
