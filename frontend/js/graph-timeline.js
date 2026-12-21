// The Timeline layout (L-graph-115): notes left to right by `created_at`, links as arcs above the
// line, a quiet date axis under it. Pure maths (`layout`, run in node by
// tests/test_graph_timeline_l115.py) and the drawing, registered as `gcLayouts.timeline` for
// `layoutHierarchy` and the canvas hooks that read `tree.path`, `tree.box`, `tree.dist`,
// `tree.paint` (the same hooks the Matrix layout uses).
//
// Notes made on one day would sit on one spot, so each takes the first of LANES rows below the line
// that is free at its x; if every row is taken it moves right to the nearest free place (the date
// axis is then a little off for that note, never an overlap). Notes with no date sit at the newest end.
(() => {
  const WIDTH = 1400;
  const LANES = 16;
  const LANE_H = 20;
  const GAP = 18;
  const DAY = 86400000;
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const YEAR_FROM = 1100; // a span past about three years is ticked by year

  const cutName = (text, max) => {
    const t = String(text || "").replace(/\s+/g, " ").trim() || "Untitled";
    return t.length > max ? `${t.slice(0, max - 1)}…` : t;
  };

  const stamp = (n) => {
    const t = Date.parse(n.created_at || "");
    return Number.isFinite(t) ? t : null;
  };

  //: The ticks of the axis: the first of each month, or of each year past about three years.
  function axisTicks(lo, hi, xOf) {
    const years = (hi - lo) / DAY > YEAR_FROM;
    const ticks = [];
    const start = new Date(lo);
    let y = start.getUTCFullYear();
    let m = years ? 0 : start.getUTCMonth();
    for (let guard = 0; guard < 2000; guard++) {
      const t = Date.UTC(y, m, 1);
      if (t > hi) break;
      if (t >= lo) ticks.push({ t, x: xOf(t), label: years ? String(y) : m === 0 ? String(y) : MONTHS[m], major: m === 0 });
      if (years) y += 1;
      else if (++m > 11) { m = 0; y += 1; }
    }
    if (!ticks.length) ticks.push({ t: lo, x: xOf(lo), label: `${MONTHS[start.getUTCMonth()]} ${start.getUTCFullYear()}`, major: true });
    return { unit: years ? "year" : "month", ticks };
  }

  function layoutTimeline(nodes) {
    const tree = { nodes: [], links: [], useLinks: true, timelineLayout: true };
    const dated = nodes.map((n) => stamp(n)).filter((t) => t !== null);
    const lo = dated.length ? Math.min(...dated) : Date.now();
    const hi = dated.length ? Math.max(...dated) : lo;
    const span = Math.max(hi - lo, DAY);
    const xOf = (t) => ((t - lo) / span) * WIDTH;
    const order = nodes
      .map((n) => ({ n, t: stamp(n) === null ? hi : stamp(n) }))
      .sort((a, b) => a.t - b.t || (String(a.n.id) < String(b.n.id) ? -1 : 1));
    const free = new Array(LANES).fill(-Infinity);
    let used = 0;
    for (const { n, t } of order) {
      let x = xOf(t);
      let lane = free.findIndex((end) => end + GAP <= x);
      if (lane < 0) {
        lane = free.indexOf(Math.min(...free));
        x = free[lane] + GAP;
      }
      free[lane] = x;
      used = Math.max(used, lane + 1);
      n.x = n.fx = x;
      n.y = n.fy = lane * LANE_H;
      n.depth = 1;
      tree.nodes.push(n);
    }
    const right = Math.max(WIDTH, ...tree.nodes.map((n) => n.x));
    const axisY = Math.max(0, used - 1) * LANE_H + 26;
    const { unit, ticks } = axisTicks(lo, hi, xOf);
    tree.timeline = { lo, hi, span, width: right, lanes: used, axisY, unit, ticks };
    //: The arcs can rise 300 above the top row; the frame leaves room for the tallest one drawn.
    tree.frame = [{ x: -30, y: -Math.min(220, right * 0.4) - 20, corner: true }, { x: right + 30, y: axisY + 30, corner: true }];
    return tree;
  }

  // --- arcs ------------------------------------------------------------------

  const lift = (a, b) => Math.min(Math.max(Math.abs(a.x - b.x) * 0.5, 12), 300);
  const bez = (p0, p1, p2, p3, t) => {
    const u = 1 - t;
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
  };
  const arcPoint = (a, b, h, t) => [bez(a.x, a.x, b.x, b.x, t), bez(a.y, a.y - h, b.y - h, b.y, t)];

  const arcPath = (a, b) => {
    const h = lift(a, b);
    return `M${a.x.toFixed(1)},${a.y.toFixed(1)}C${a.x.toFixed(1)},${(a.y - h).toFixed(1)} ${b.x.toFixed(1)},${(b.y - h).toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;
  };

  //: Distance from (x, y) to the arc, by 24 sampled segments.
  function arcDistance(a, b, x, y) {
    const h = lift(a, b);
    let best = Infinity;
    let [px, py] = [a.x, a.y];
    for (let i = 1; i <= 24; i++) {
      const [qx, qy] = arcPoint(a, b, h, i / 24);
      const dx = qx - px;
      const dy = qy - py;
      const len = dx * dx + dy * dy;
      const u = len ? Math.max(0, Math.min(1, ((x - px) * dx + (y - py) * dy) / len)) : 0;
      best = Math.min(best, Math.hypot(x - (px + u * dx), y - (py + u * dy)));
      [px, py] = [qx, qy];
    }
    return best;
  }

  const hooks = (tree) => {
    tree.path = (edge) => arcPath(edge.source, edge.target);
    tree.box = (edge) => {
      const a = edge.source;
      const b = edge.target;
      return [Math.min(a.x, b.x), Math.min(a.y, b.y) - 0.75 * lift(a, b), Math.max(a.x, b.x), Math.max(a.y, b.y)];
    };
    tree.dist = (edge, x, y) => arcDistance(edge.source, edge.target, x, y);
    tree.edgeTitle = (edge) => `${cutName(edge.source.preview, 40)} and ${cutName(edge.target.preview, 40)}. Click to see this connection`;
    tree.miniPath = (link, toMini) => {
      const a = link.source;
      const b = link.target;
      const h = lift(a, b);
      const [ax, ay] = toMini(a.x, a.y);
      const [bx, by] = toMini(b.x, b.y);
      const [c1x, c1y] = toMini(a.x, a.y - h);
      const [c2x, c2y] = toMini(b.x, b.y - h);
      return `M${ax.toFixed(1)},${ay.toFixed(1)}C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${bx.toFixed(1)},${by.toFixed(1)}`;
    };
    tree.paint = (ctx, s, k) => paintAxis(ctx, s, k);
    return tree;
  };

  // --- the axis --------------------------------------------------------------

  //: A label every nth tick so two never touch at this zoom (about 44px of room each).
  function paintAxis(ctx, s, k) {
    const tl = s.tree && s.tree.timeline;
    if (!tl) return;
    const tokens = window.GraphCanvasKit.s.gcTokens;
    const t = s.transform || { x: 0, y: 0, k: 1 };
    const left = -t.x / k;
    const right = (s.dims.w - t.x) / k;
    const top = -t.y / k;
    const perTick = tl.ticks.length > 1 ? ((tl.ticks[tl.ticks.length - 1].x - tl.ticks[0].x) / (tl.ticks.length - 1)) * k : 1000;
    const stride = Math.max(1, Math.ceil(44 / Math.max(perTick, 1)));
    ctx.save();
    ctx.strokeStyle = tokens.muted;
    ctx.lineWidth = 1 / k;
    ctx.globalAlpha = 0.45;
    ctx.beginPath();
    ctx.moveTo(Math.max(left, -30), tl.axisY);
    ctx.lineTo(Math.min(right, tl.width + 30), tl.axisY);
    ctx.stroke();
    ctx.font = `${11 / k}px ${tokens.font || "sans-serif"}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    tl.ticks.forEach((tick, i) => {
      if (tick.x < left - 40 || tick.x > right + 40) return;
      ctx.globalAlpha = tick.major ? 0.16 : 0.07;
      ctx.beginPath();
      ctx.moveTo(tick.x, Math.min(top, -20));
      ctx.lineTo(tick.x, tl.axisY + 5 / k);
      ctx.stroke();
      //: A month beside a year label is left out when the two would touch.
      const crowd = perTick < 44 && (tl.ticks[i - 1]?.major || tl.ticks[i + 1]?.major);
      if (!tick.major && (i % stride || crowd)) return;
      ctx.globalAlpha = 1;
      ctx.fillStyle = tick.major ? tokens.ink : tokens.muted;
      ctx.fillText(tick.label, tick.x, tl.axisY + 8 / k);
    });
    ctx.restore();
  }

  function timelineLine(tree) {
    const tl = tree && tree.timeline;
    if (!tl) return "";
    return `notes run left to right by when they were made, ${tl.unit === "year" ? "by year" : "by month"}; links arc above. Notes made close together stack in rows.`;
  }

  //: `gcLayouts` is graph-matrix.js's, which lazy-entries.js loads first: one shared name, not one per layout.
  window.gcLayouts.timeline = {
    layout: (nodes) => hooks(layoutTimeline(nodes)),
    line: (s) => timelineLine(s && s.tree),
  };
})();
