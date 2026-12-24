// The Timeline layout (L-graph-115): notes left to right by `created_at`, links as arcs above them,
// the date line at the foot. Pure maths (`layout`, run in node by tests/test_graph_timeline_l115.py and
// test_graph_timeline_fill_1222.py) and the drawing, registered as `gcLayouts.timeline` for
// `layoutHierarchy` and the canvas hooks that read `tree.path`, `tree.box`, `tree.dist`,
// `tree.paint` (the same hooks the Matrix layout uses).
//
// **It is laid out for the room it is given** (`tree.fill`, called by each fit): one unit is one screen px
// while the notes fit, and a notebook of many hundreds is laid out larger and drawn smaller. Notes stand in
// rows over the date line, each with room for its name to its right; the arcs take the height left above.
//
// **The dates are not evenly spaced, and the line says so.** A busy week is given more of the width and an empty
// month less (`dateScale`); every month keeps its own mark, a stretched one its days, and a stretch drawn much
// shorter than it lasted wears a break. Notes with no date stand at the newest end.
(() => {
  const LANES = 16; // rows of notes at most
  const DOT_GAP = 14; // from one dot to the next in its row, centre to centre, at least
  const ROW_MIN = 17; // px between rows that carry names
  const ROW_TIGHT = 13; // and past MANY notes, where most have none
  const ROW_MAX = 30;
  const MANY = 300;
  const AXIS_ROOM = 24; // px under the date line, for its words
  const AIR = 1.4; // laid out this much larger than the room at least, so dots and arcs stand back from their names
  //: px at each end: a phone keeps its width, a wide screen stands the first and last notes off the edge (the owner,
  //: 2026-12-23: "a little too close"; 2026-12-24: "still a little large").
  const sideOf = (width) => Math.max(16, Math.min(96, width * 0.07));
  const SKY = 0.38; // the share of the height the arcs keep at least
  const NAME_MAX = 210; // px of name a note is given room for
  const NAME_MIN = 84;
  const NAME_GAP = 12; // between a dot and its name, and the name and the next dot
  const CROWD = 0.75; // how far the scale follows the notes rather than the days
  const BREAK_GAP = 110; // from one break in the line to the next, at least
  const DAY = 86400000;
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const YEAR_FROM = 1100; // a span past about three years is ticked by year

  const cutName = (text, max) => {
    const t = String(text || "").replace(/\s+/g, " ").trim() || "Untitled";
    return t.length > max ? `${t.slice(0, max - 1)}…` : t;
  };

  const stamp = (n) => {
    const t = Date.parse(n.created_at || "");
    return Number.isFinite(t) ? t : null;
  };

  //: **Where a date stands**, as a share of the width: each stretch of days takes a quarter of its room from how
  //: long it is and the rest from how many notes were made in it, smoothed over its neighbours so the scale bends
  //: and never jumps. Always rising, so no date passes another.
  function dateScale(times, lo, hi) {
    const span = Math.max(hi - lo, DAY);
    const n = Math.max(12, Math.min(240, Math.round(span / DAY)));
    const count = new Float64Array(n + 4);
    const at = (t) => Math.min(n - 1, Math.max(0, Math.floor(((t - lo) / span) * n)));
    for (const t of times) {
      const i = at(t) + 2;
      for (const [d, w] of [[-2, 0.1], [-1, 0.2], [0, 0.4], [1, 0.2], [2, 0.1]]) count[i + d] += w;
    }
    const total = count.slice(2, n + 2).reduce((a, b) => a + b, 0) || 1;
    const sum = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) sum[i + 1] = sum[i] + (1 - CROWD) / n + (CROWD * count[i + 2]) / total;
    return (t) => {
      const u = Math.min(1, Math.max(0, (t - lo) / span)) * n;
      const i = Math.min(n - 1, Math.floor(u));
      return (sum[i] + (sum[i + 1] - sum[i]) * (u - i)) / sum[n];
    };
  }

  //: The ticks of the axis: the first of each month, or of each year past about three years, and where the line starts.
  function axisTicks(lo, hi, xOf) {
    const years = (hi - lo) / DAY > YEAR_FROM;
    const ticks = [];
    const start = new Date(lo);
    const named = (y, m) => (years || m === 0 ? String(y) : MONTHS[m]);
    let y = start.getUTCFullYear();
    let m = years ? 0 : start.getUTCMonth();
    const first = { t: lo, x: xOf(lo), label: named(y, m), major: false, from: true };
    for (let guard = 0; guard < 2000; guard++) {
      const t = Date.UTC(y, m, 1);
      if (t > hi) break;
      if (t >= lo) ticks.push({ t, x: xOf(t), label: named(y, m), major: m === 0 });
      if (years) y += 1;
      else if (++m > 11) { m = 0; y += 1; }
    }
    if (!ticks.length) ticks.push({ ...first, label: `${MONTHS[start.getUTCMonth()]} ${start.getUTCFullYear()}`, major: true });
    else if (ticks[0].x - first.x > 40) ticks.unshift(first);
    return { unit: years ? "year" : "month", ticks };
  }

  //: The stretches with no note that are drawn at under two thirds of what an even scale would give them: the longest
  //: first, and no two near each other, so a quiet season wears one mark and not one for every note in it.
  function quietBreaks(times, lo, hi, xOf, width) {
    const span = Math.max(hi - lo, DAY);
    const out = [];
    for (let i = 1; i < times.length; i++) {
      const even = ((times[i] - times[i - 1]) / span) * width;
      const drawn = xOf(times[i]) - xOf(times[i - 1]);
      if (even > 48 && drawn < even * 0.66) out.push({ x: (xOf(times[i]) + xOf(times[i - 1])) / 2, days: Math.round((times[i] - times[i - 1]) / DAY) });
    }
    const kept = [];
    for (const b of out.sort((a, c) => c.days - a.days)) if (kept.every((q) => Math.abs(q.x - b.x) >= BREAK_GAP)) kept.push(b);
    return kept.sort((a, c) => a.x - c.x);
  }

  const textWidth = (n) => {
    const text = cutName(n.preview, 30);
    const kit = window.GraphCanvasKit;
    return kit && kit.gcLabelWidth ? kit.gcLabelWidth(text, 12) : text.length * 6.4;
  };
  const dotR = (n) => n.r || 6;

  //: How many rows, how far apart (screen px), and how much larger than the screen the drawing is laid out.
  function shape(count, room) {
    const tall = (room.height - AXIS_ROOM) * (1 - SKY);
    const row = count > MANY ? ROW_TIGHT : ROW_MIN;
    const most = Math.max(2, Math.min(LANES, Math.floor(tall / row)));
    const dots = count * (DOT_GAP + 4);
    const free = Math.max(room.width - 2 * sideOf(room.width), 80) * most * 0.72;
    const named = Math.min(count, 12) * NAME_MIN;
    return { most, tall, row, over: Math.max(AIR, dots / Math.max(free - named, free / 3)) };
  }

  //: Which notes are given room for a name: all of them while they fit, else the best connected, then the newest.
  function namedNotes(order, info, spare) {
    const degree = (n) => (info && info.degree && info.degree.get(n.id)) || 0;
    const wants = new Map();
    let left = spare;
    const full = order.reduce((sum, { n }) => sum + Math.min(NAME_MAX, textWidth(n)) + NAME_GAP, 0);
    const most = full <= spare ? NAME_MAX : NAME_MIN + 26;
    for (const { n } of order.slice().sort((a, b) => degree(b.n) - degree(a.n) || b.t - a.t || (String(a.n.id) < String(b.n.id) ? -1 : 1))) {
      const w = Math.min(most, textWidth(n)) + NAME_GAP;
      if (left < w) break;
      left -= w;
      wants.set(n, w);
    }
    wants.whole = full <= spare;
    return wants;
  }

  //: Each note to a row: one where its name has room too, else where it cuts the least of the name before it, else,
  //: with a dot in every row, the first free place to the right. A linked note takes the highest free row, under its
  //: arcs, and any other the lowest, so an arc crosses few names. Returns how far a note was pushed off its date at
  //: most, and how much of the names was lost.
  function seatRows(order, wants, lanes, right, linked, held) {
    const dotEnd = held.slice();
    const nameEnd = held.slice();
    let last = -Infinity;
    let pushed = 0;
    let lost = 0;
    for (const item of order) {
      const { n } = item;
      const r = dotR(n);
      let x = Math.max(item.x, last);
      const clear = (l) => dotEnd[l] + r <= x;
      if (!dotEnd.some((_, l) => clear(l))) {
        const to = Math.min(...dotEnd) + r;
        pushed = Math.max(pushed, to - item.x);
        x = to;
      }
      const want = wants.get(n) || 0;
      const left = x + r + want > right; // its name goes to its left, at the newest end
      const [from, to] = left ? [x - r - want, x + r] : [x - r, x + r + want];
      const up = linked(n);
      let lane = -1;
      let cost = Infinity;
      for (let i = 0; i < lanes; i++) {
        const l = up ? i : lanes - 1 - i;
        if (!clear(l)) continue;
        const cut = Math.max(0, nameEnd[l] - from);
        if (cut < cost) [lane, cost] = [l, cut];
        if (!cost) break;
      }
      item.x = last = x;
      item.lane = lane;
      lost += cost;
      dotEnd[lane] = x + Math.max(DOT_GAP - 6, r + 4);
      nameEnd[lane] = to;
    }
    return { pushed, lost };
  }

  function layoutTimeline(nodes, width, height, info) {
    const tree = { nodes: [], links: [], useLinks: true, timelineLayout: true };
    const dated = nodes.map((n) => stamp(n)).filter((t) => t !== null).sort((a, b) => a - b);
    const lo = dated.length ? dated[0] : Date.now();
    let hi = dated.length ? dated[dated.length - 1] : lo;
    //: **A notebook of one day** (a first day, an import) has no dates to stand by: its notes stand in the order they
    //: were written, evenly, where one moment for all of them was one crushed column at the left edge.
    const oneDay = nodes.length > LANES && hi - lo < DAY; // fewer stand one over another, and read
    if (oneDay) hi = lo + DAY;
    const share = oneDay ? (t) => (t - lo) / DAY : dateScale(dated, lo, hi);
    const order = nodes
      .map((n) => ({ n, t: stamp(n) === null ? hi : stamp(n), lane: 0, x: 0 }))
      .sort((a, b) => a.t - b.t || (String(a.n.id) < String(b.n.id) ? -1 : 1));
    if (oneDay) order.forEach((item, i) => { item.t = lo + (i / (order.length - 1)) * DAY; });
    tree.nodes = order.map((item) => item.n);
    //: `room` is the free part of the map in screen px, `corner` a box at its top that no note may stand under.
    tree.fill = (room) => fillRoom(tree, { order, dated, lo, hi, share, info }, room);
    tree.fill({ width: width || 1000, height: height || 600, corner: null });
    return tree;
  }

  function fillRoom(tree, book, room) {
    const { order, dated, lo, hi, share, info } = book;
    const { most, tall, row, over: first } = shape(order.length, room);
    const side = sideOf(room.width);
    const linkedIds = new Set((tree.links || []).flatMap((l) => [l.source.id ?? l.source, l.target.id ?? l.target]));
    const linked = (n) => linkedIds.has(n.id) || Boolean(info && info.degree && info.degree.get(n.id));
    let at = null;
    for (let over = first, tries = 0; tries < 9; over *= 1.2, tries++) at = seatAt(over);
    return finish(at);

    //: One try at `over` times the screen's size; kept as it is once no note stands off its date.
    function seatAt(over) {
      if (at && at.pushed <= DOT_GAP * 2) return at;
      const [w, h] = [room.width * over, room.height * over];
      const single = hi === lo;
      const xOf = (t) => (single ? w * 0.3 : side * over + share(t) * (w - 2 * side * over));
      const lanesFor = (lanes) => {
        const spare = (w - 2 * side * over) * lanes * 0.8 - order.length * (DOT_GAP + 4);
        const named = namedNotes(order, info, spare / over);
        const wants = new Map([...named].map(([n, px]) => [n, px * over]));
        const step = Math.max(row, Math.min(ROW_MAX, tall / lanes)) * over;
        const top = h - AXIS_ROOM * over - 12 * over - (lanes - 0.5) * step;
        const corner = room.corner;
        const held = Array.from({ length: lanes }, (_, l) => (corner && top + l * step < corner.bottom * over + 8 ? corner.right * over + 8 : -Infinity));
        for (const item of order) item.x = xOf(item.t);
        return { over, w, h, xOf, lanes, step, top, whole: named.whole, ...seatRows(order, wants, lanes, w - 6 * over, linked, held) };
      };
      //: As few rows as give every name its room, so no bare band stands between the linked notes and the rest and the
      //: arcs keep the height left over; all of them where that is not to be had.
      const rows = Math.max(1, Math.min(most, order.length));
      if (order.length <= MANY)
        for (let lanes = Math.min(3, rows); lanes < rows; lanes++) {
          const seat = lanesFor(lanes);
          if (seat.whole && !seat.lost && seat.pushed <= 1) return seat;
        }
      return lanesFor(rows);
    }

    function finish(seat) {
      const { over, w, h, xOf, lanes, step, top } = seat;
      for (const { n, x, lane } of order) {
        const y = top + lane * step;
        //: A note on its way to its place is sent to the new one instead.
        if (n._toX === undefined) [n.x, n.y] = [x, y];
        else [n._toX, n._toY] = [x, y];
        n.fx = x;
        n.fy = y;
        n.depth = 1;
      }
      const right = Math.max(w - side * over, order.length ? order[order.length - 1].x : 0);
      const axisY = h - AXIS_ROOM * over;
      const { unit, ticks } = axisTicks(lo, hi, xOf);
      const spanOf = (l) => Math.abs((l.source.fx ?? l.source.x) - (l.target.fx ?? l.target.x));
      const longest = (tree.links || []).reduce((a, l) => Math.max(a, spanOf(l) || 0), 0) || w;
      const sky = Math.max(top - 14 * over, 20 * over);
      tree.timeline = {
        lo, hi, span: Math.max(hi - lo, DAY), left: side * over, width: right, lanes, axisY, unit, ticks, over, xOf,
        breaks: quietBreaks(dated, lo, hi, xOf, w - 2 * side * over),
        //: The arcs are scaled alike, so the longest reaches the top of the room.
        rise: Math.min(1.3, sky / (0.75 * Math.max(longest * 0.5, 40))),
      };
      for (const l of tree.links || []) l.riseBy = tree.timeline.rise; // the kept path of an arc is keyed by it (`gcTreePath`)
      tree.nameFloor = axisY - 2 * over; // no name under the date line, where its words stand
      tree.frame = [{ x: 0, y: 0, corner: true }, { x: Math.max(w, right + side * over), y: h, corner: true }];
      return tree.frame;
    }
  }

  // --- arcs ------------------------------------------------------------------

  const liftBy = (tree, a, b) => Math.max(Math.abs(a.x - b.x) * 0.5, 12) * tree.timeline.rise;
  const bez = (p0, p1, p2, p3, t) => {
    const u = 1 - t;
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
  };
  const arcPoint = (a, b, h, t) => [bez(a.x, a.x, b.x, b.x, t), bez(a.y, a.y - h, b.y - h, b.y, t)];

  const arcPath = (a, b, h) =>
    `M${a.x.toFixed(1)},${a.y.toFixed(1)}C${a.x.toFixed(1)},${(a.y - h).toFixed(1)} ${b.x.toFixed(1)},${(b.y - h).toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;

  //: Distance from (x, y) to the arc, by 24 sampled segments.
  function arcDistance(a, b, h, x, y) {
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
    const lift = (edge) => liftBy(tree, edge.source, edge.target);
    tree.path = (edge) => arcPath(edge.source, edge.target, lift(edge));
    tree.box = (edge) => {
      const a = edge.source;
      const b = edge.target;
      return [Math.min(a.x, b.x), Math.min(a.y, b.y) - 0.75 * lift(edge), Math.max(a.x, b.x), Math.max(a.y, b.y)];
    };
    tree.dist = (edge, x, y) => arcDistance(edge.source, edge.target, lift(edge), x, y);
    tree.edgeTitle = (edge) => `${cutName(edge.source.preview, 40)} and ${cutName(edge.target.preview, 40)}. Click to see this connection`;
    tree.miniPath = (link, toMini) => {
      const a = link.source;
      const b = link.target;
      const h = lift(link);
      const [ax, ay] = toMini(a.x, a.y);
      const [bx, by] = toMini(b.x, b.y);
      const [c1x, c1y] = toMini(a.x, a.y - h);
      const [c2x, c2y] = toMini(b.x, b.y - h);
      return `M${ax.toFixed(1)},${ay.toFixed(1)}C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${bx.toFixed(1)},${by.toFixed(1)}`;
    };
    tree.paint = (ctx, s, k) => paintAxis(ctx, s, k);
    tree.front = (ctx, s, k) => paintAxis(ctx, s, k, true);
    tree.foot = axisAt;
    //: Its names go beside their dots, in the room the rows keep for them (graph-row-names.js).
    tree.rowNames = "beside";
    return tree;
  };

  // --- the axis --------------------------------------------------------------

  //: The marks between two ticks at this zoom, finest first that has room: every day with its weekday, every day,
  //: every Monday, or every month of a year. `[]` when none has.
  function fineTicks(tl, from, to, k) {
    const px = (tl.xOf(to) - tl.xOf(from)) * k;
    const days = (to - from) / DAY;
    if (days < 2 || px < 60) return [];
    const each = px / days;
    const out = [];
    if (tl.unit === "year") {
      const step = px / (days / 30.44);
      if (step < 34) return [];
      for (let y = new Date(from).getUTCFullYear(), m = new Date(from).getUTCMonth() + 1, t; (t = Date.UTC(y, m, 1)) < to; m++) if (new Date(t).getUTCMonth()) out.push({ x: tl.xOf(t), label: MONTHS[new Date(t).getUTCMonth()] });
      return out;
    }
    const every = each >= 20 ? 1 : each * 7 >= 34 ? 7 : 0;
    if (!every) return [];
    for (let t = Math.floor(from / DAY) * DAY + DAY; t < to; t += DAY) {
      const day = new Date(t);
      if (every === 7 && day.getUTCDay() !== 1) continue;
      out.push({ x: tl.xOf(t), label: each >= 52 ? `${DAYS[day.getUTCDay()]} ${day.getUTCDate()}` : String(day.getUTCDate()) });
    }
    return out;
  }

  //: Every mark the date line wears at this zoom: the months and years where two never touch, the days or weeks
  //: between them where there is room, and nothing nearer than its own words to the mark before it.
  function axisMarks(tl, k, wide) {
    const main = [];
    const room = (a, b) => Math.abs(a.x - b.x) * k;
    const need = (a, b) => (wide(a.label) + wide(b.label)) / 2 + 10;
    for (const tick of tl.ticks.slice().sort((a, b) => Number(b.major) - Number(a.major) || Number(Boolean(a.from)) - Number(Boolean(b.from)) || a.x - b.x))
      if (main.every((m) => room(m, tick) >= need(m, tick))) main.push(tick);
    main.sort((a, b) => a.x - b.x);
    const fine = [];
    tl.ticks.forEach((tick, i) => {
      for (const f of fineTicks(tl, tick.t, tl.ticks[i + 1]?.t ?? tl.hi, k))
        if (main.every((m) => room(m, f) >= need(m, f)) && (!fine.length || room(fine[fine.length - 1], f) >= need(fine[fine.length - 1], f))) fine.push(f);
    });
    return { main, fine };
  }

  //: The marks are worked out once a zoom, not once a frame.
  function marksAt(tl, k, tokens) {
    const kept = tl.marks;
    if (kept && kept.k === k && kept.font === tokens.font) return kept;
    const kit = window.GraphCanvasKit;
    tl.marks = { k, font: tokens.font, ...axisMarks(tl, k, (text) => kit.gcLabelWidth(text, 11)) };
    return tl.marks;
  }

  //: Where the date line stands: its own place, or the foot of the view where a zoom or a pan has taken that out of
  //: sight, so a closer look never loses its dates.
  function axisAt(s) {
    const { timeline, home } = s.tree;
    const t = s.transform || { y: 0, k: 1 };
    return home ? Math.min(timeline.axisY, (home.y + timeline.axisY * home.k - t.y) / t.k) : timeline.axisY;
  }

  //: Painted twice a frame: the upright rules under the notes, then the line, its marks and its words over them.
  function paintAxis(ctx, s, k, front = false) {
    const tl = s.tree && s.tree.timeline;
    if (!tl) return;
    const tokens = window.GraphCanvasKit.s.gcTokens;
    const t = s.transform || { x: 0, y: 0, k: 1 };
    const seen = (x) => x > (-t.x - 60) / k && x < (s.dims.w - t.x + 60) / k;
    const { main, fine } = marksAt(tl, k, tokens);
    const top = Math.max(-t.y / k, 0);
    const y = axisAt(s);
    ctx.save();
    if (front && y < tl.axisY - 1 / k) {
      ctx.globalAlpha = 0.92;
      ctx.fillStyle = tokens.card;
      ctx.fillRect(-t.x / k, y, s.dims.w / k, (s.dims.h - t.y) / k - y);
    }
    ctx.strokeStyle = tokens.muted;
    ctx.lineWidth = 1 / k;
    const rule = (alpha, segments) => {
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      for (const [x0, y0, x1, y1] of segments) ctx.moveTo(x0, y0), ctx.lineTo(x1, y1);
      ctx.stroke();
    };
    if (!front) {
      rule(0.16, main.filter((m) => m.major && seen(m.x)).map((m) => [m.x, top, m.x, y + 5 / k]));
      rule(0.08, main.filter((m) => !m.major && !m.from && seen(m.x)).map((m) => [m.x, top, m.x, y + 5 / k]));
      return ctx.restore();
    }
    const breaks = tl.breaks.filter((b) => seen(b.x));
    //: The line itself, open at each break, whose two strokes stand where it is cut.
    const cuts = breaks.flatMap((b) => [b.x - 4 / k, b.x + 4 / k]);
    const ends = [tl.left, ...cuts, tl.width];
    rule(0.45, Array.from({ length: ends.length / 2 }, (_, i) => [ends[2 * i], y, ends[2 * i + 1], y]));
    rule(0.8, breaks.flatMap((b) => [-4, 4].map((d) => [b.x + (d - 2.5) / k, y + 5 / k, b.x + (d + 2.5) / k, y - 5 / k])));
    rule(0.45, fine.filter((m) => seen(m.x)).map((m) => [m.x, y, m.x, y + 3 / k]));
    ctx.font = `${11 / k}px ${tokens.font || "sans-serif"}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = tokens.ink;
    for (const m of [...fine, ...main]) {
      if (!seen(m.x)) continue;
      ctx.globalAlpha = main.includes(m) ? 1 : 0.75; // the muted ink over a category's glow was 4.1:1
      ctx.fillText(m.label, m.x, y + 7 / k);
    }
    ctx.restore();
  }

  function timelineLine(tree) {
    const tl = tree && tree.timeline;
    if (!tl) return "";
    const cut = tl.breaks.length ? ", and a break in the line marks a quiet stretch drawn short" : "";
    return `notes run left to right by when they were made; links arc above. A busy ${tl.unit === "year" ? "season" : "week"} is drawn wider${cut}.`;
  }

  //: `gcLayouts` is graph-matrix.js's, which lazy-entries.js loads first: one shared name, not one per layout.
  window.gcLayouts.timeline = {
    layout: (nodes, width, height, info) => hooks(layoutTimeline(nodes, width, height, info)),
    line: (s) => timelineLine(s && s.tree),
    marks: (tl, k) => axisMarks(tl, k, (text) => text.length * 6),
  };
})();
