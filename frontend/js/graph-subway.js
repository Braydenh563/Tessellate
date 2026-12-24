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
  const NAME_MIN = 13; // map units: a line name is never drawn smaller than this
  const NAME_CAP = 40; // nor bigger, however far out the fit is
  const NAME_MAX = 26; // characters of a name before it is cut
  const GUTTER_LINKS = 1200; // up to this many links, routes keep to the gutters (about 70 ms in all)
  const CHAR = 0.6; // a character's width as a share of the font size, for the band and the routing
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

  //: A note's cell; one on its way to its place is sent to the new one instead. `floor` ends its slanted name.
  function place(note, col, row, floor) {
    const [x, y] = [(col + 0.5) * GRID, (row + 0.5) * GRID];
    if (note._toX === undefined) [note.x, note.y] = [x, y];
    else [note._toX, note._toY] = [x, y];
    note.fx = x;
    note.fy = y;
    note.cell = { w: GRID, h: GRID };
    note.depth = 1;
    note.nameFloor = floor;
  }

  //: **The open map** (owner, 2026-12-22: a dot has its name while there is room): each line one row of stations with
  //: room under it for their names at a slant, at the screen's own size, the longest names and the widest steps that fit
  //: this room. The minimap costs the shelves beside it, no others. Null when no such map fits.
  function openSeat(lines, room) {
    const [w, h] = [Math.floor(room.width / GRID), Math.floor(room.height / GRID)];
    const corner = room.corner ? { right: Math.ceil(room.corner.right / GRID), bottom: Math.ceil(room.corner.bottom / GRID) } : { right: 0, bottom: 0 };
    const nameCols = (l) => Math.ceil((Math.min(`${l.name} (${l.order.length})`.length, NAME_MAX) * CHAR * NAME_MIN) / GRID);
    const shelves = (under, step, side) => {
      const [tall, right] = [2 + under, w - under + 1];
      const spots = [];
      let [x, y, rows, reach] = [Math.max(side, corner.right + side - 1), 0, 1, 0];
      for (const line of lines) {
        const cols = Math.max((line.order.length - 1) * step + 1, nameCols(line));
        if (spots.length && x + cols > right && spots[spots.length - 1].y === y) {
          y += tall;
          rows++;
          x = y < corner.bottom ? Math.max(side, corner.right + side - 1) : side;
        }
        if (x + cols > right || y + tall > h) return null;
        spots.push({ x, y, cols });
        reach = Math.max(reach, x + cols);
        x += cols + GAP;
      }
      const [across, down] = [Math.floor((right - reach) / 2), Math.min(3, Math.floor((h - y - tall) / rows))];
      //: What is left over goes above and below alike (the owner, 2026-12-23: the map hung from the top bar).
      const above = Math.floor((h - y - tall - (rows - 1) * down) / 2);
      for (const at of spots) [at.x, at.y] = [at.x + across, at.y + (at.y / tall) * down + above];
      return { spots, step, under };
    };
    //: Two cells at the left leave the links a way down there; a full map goes without.
    for (const side of [2, 1])
      for (const under of [7, 6, 5, 4, 3])
        for (const step of [3, 2, 1]) {
          const got = shelves(under, step, side);
          if (got) return got;
        }
    return null;
  }

  function seatOpen(lines, open) {
    lines.forEach((line, i) => {
      const { x, y, cols } = open.spots[i];
      line.order.forEach((note, j) => place(note, x + j * open.step, y + 1, (y + 2 + open.under) * GRID));
      line.box = { x: x * GRID, y: (y + 1) * GRID, w: cols * GRID, h: GRID };
    });
  }

  //: Each line's block is a snake of cells under a band of `bandRows` cells that holds the line's name; the
  //: blocks are packed in shelves, the biggest first. A block is at least as wide as its name wants (up to
  //: one row of its stations), so a small line reads as one row rather than a cut name.
  //: The shelf is as wide as makes the packed blocks' area take the canvas's shape (`aspect`, width over height).
  function seat(lines, put, bandRows, nameCols, aspect) {
    const shape = lines.map((line) => {
      const n = line.order.length;
      const cols = Math.max(1, Math.ceil(Math.sqrt(n * 1.6)), Math.min(n, nameCols(line)));
      return { cols, rows: Math.ceil(n / cols) + bandRows };
    });
    const area = shape.reduce((sum, b) => sum + (b.cols + GAP) * (b.rows + GAP), 0);
    const shelfW = Math.max(4, ...shape.map((b) => b.cols), Math.ceil(Math.sqrt(area * aspect)));
    let x = 0;
    let y = 0;
    let shelfH = 0;
    let right = 0;
    for (const [i, line] of lines.entries()) {
      const { cols, rows } = shape[i];
      if (x > 0 && x + cols > shelfW) {
        x = 0;
        y += shelfH + GAP;
        shelfH = 0;
      }
      const top = y + bandRows;
      if (put)
        line.order.forEach((note, i) => {
          const r = Math.floor(i / cols);
          place(note, x + (r % 2 ? cols - 1 - (i % cols) : i % cols), top + r);
        });
      line.box = { x: x * GRID, y: top * GRID, w: cols * GRID, h: (rows - bandRows) * GRID };
      right = Math.max(right, (x + cols) * GRID);
      shelfH = Math.max(shelfH, rows);
      x += cols + GAP;
    }
    return { width: right, height: (y + shelfH) * GRID };
  }

  //: The name band: the font (in map units) that reads at 12 px at the zoom the map is expected to fit at,
  //: and the cells it takes. Two passes, since the band itself makes the map taller.
  function nameBand(lines, width, height, aspect) {
    let font = NAME_MIN;
    let rows = 1;
    const label = (l) => `${l.name} (${l.order.length})`;
    const cols = (f) => (l) => Math.ceil((Math.min(label(l).length, NAME_MAX) * CHAR * f) / GRID);
    for (let pass = 0; pass < 2; pass++) {
      const size = seat(lines, null, rows, cols(font), aspect);
      const k = Math.min(1, (width || 800) / (size.width + 2 * GRID), (height || 600) / (size.height + 2 * GRID));
      //: The free canvas is smaller than the whole one (bars, minimap), so the fit lands about a fifth lower.
      font = Math.min(NAME_CAP, Math.max(NAME_MIN, 12 / Math.max(k * 0.8, 0.05)));
      rows = Math.ceil((font + 6) / GRID);
    }
    return { font, rows, cols: cols(font) };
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
    tree.nodes = lines.flatMap((l) => l.order);
    const rings = interchanges(lines, info);
    packed(tree, lines, rings, width || 800, height || 600);
    tree.fill = (room) => {
      const open = openSeat(lines, room);
      tree._routes = new Map();
      if (!open) return packed(tree, lines, rings, room.width - (room.corner ? room.corner.right : 0), room.height, room);
      seatOpen(lines, open);
      [tree.rowNames, tree.slant, tree.nameWalls] = ["slant", 45, null];
      describe(tree, lines, rings, { font: NAME_MIN, rows: 1 }, room.width);
      //: The links leave over their stations, and rather pass round a line's names than through them; none runs under the minimap.
      tree.subway.labels.over = true;
      if (room.corner) tree.subway.labels.push([-2 * GRID, -2 * GRID, room.corner.right, room.corner.bottom]);
      tree.subway.labels.boxes = lines.map(({ box }) => ({ x: box.x, y: box.y + GRID, w: box.w, h: open.under * GRID }));
      tree.frame = [{ x: 0, y: 0, corner: true }, { x: room.width, y: room.height, corner: true }];
    };
    return tree;
  }

  //: The map too big for that: blocks of stations packed close, framed whole beside the minimap.
  function packed(tree, lines, rings, width, height, room = null) {
    const aspect = Math.min(3, Math.max(0.5, width / height));
    const band = nameBand(lines, width, height, aspect);
    const size = seat(lines, true, band.rows, band.cols, aspect);
    tree.rowNames = "beside";
    describe(tree, lines, rings, band, size.width);
    tree.nameWalls = tree.subway.labels.slice();
    const [w, h] = [size.width + 2 * GRID, size.height + 2 * GRID];
    const k = Math.min(1, width / w, height / h);
    const [x, y] = room ? [size.width / 2 - (room.width - width / 2) / k, size.height / 2 - height / 2 / k] : [-GRID, -GRID];
    tree.frame = [{ x, y, corner: true }, { x: x + (room ? room.width / k : w), y: y + (room ? height / k : h), corner: true }];
  }

  //: What the drawing and the routes read: the lines with their names' places, and the ringed stations.
  function describe(tree, lines, interchanges, band, width) {
    const names = lines.map((l) => {
      const room = l.box.w + GAP * GRID - GRID / 2;
      const text = cutName(l.name, Math.max(4, Math.min(NAME_MAX, Math.floor(room / (CHAR * band.font)) - String(l.order.length).length - 3)));
      const label = `${text} (${l.order.length})`;
      const w = Math.min(room, label.length * CHAR * band.font);
      return { text: label, x: l.box.x, y: l.box.y - 4, rect: [l.box.x, l.box.y - band.rows * GRID + 2, l.box.x + w, l.box.y - 2] };
    });
    tree.subway = {
      grid: GRID,
      width,
      font: band.font,
      lines: lines.map((l, i) => ({ name: l.name, other: !!l.other, hue: (i * 41) % 360, order: l.order.map((n) => n.id), count: l.order.length, box: l.box, label: names[i] })),
      labels: Object.assign(names.map((n) => n.rect), { boxes: lines.map((l) => l.box) }),
      interchanges,
    };
  }

  // --- routes ----------------------------------------------------------------

  //: Does the segment p-q cross the rectangle [x0, y0, x1, y1]? (Liang-Barsky clip.)
  function hits(p, q, r) {
    if (Math.max(p[0], q[0]) < r[0] || Math.min(p[0], q[0]) > r[2] || Math.max(p[1], q[1]) < r[1] || Math.min(p[1], q[1]) > r[3]) return false;
    let t0 = 0;
    let t1 = 1;
    const dx = q[0] - p[0];
    const dy = q[1] - p[1];
    for (const [pp, qq] of [[-dx, p[0] - r[0]], [dx, r[2] - p[0]], [-dy, p[1] - r[1]], [dy, r[3] - p[1]]]) {
      if (!pp) {
        if (qq < 0) return false;
      } else {
        const t = qq / pp;
        if (pp < 0) t0 = Math.max(t0, t);
        else t1 = Math.min(t1, t);
        if (t0 > t1) return false;
      }
    }
    return true;
  }

  const crossings = (pts, labels) => {
    let n = 0;
    for (let i = 1; i < pts.length; i++) for (const r of labels) if (hits(pts[i - 1], pts[i], r)) n++;
    return n;
  };

  //: Drop repeated points and the middle of three in a straight line.
  function simplify(pts) {
    const out = [];
    for (const p of pts) {
      const last = out[out.length - 1];
      if (last && Math.abs(last[0] - p[0]) < 1e-6 && Math.abs(last[1] - p[1]) < 1e-6) continue;
      if (out.length >= 2) {
        const [ax, ay] = out[out.length - 2];
        const cross = (last[0] - ax) * (p[1] - ay) - (last[1] - ay) * (p[0] - ax);
        if (Math.abs(cross) < 1e-6) out.pop();
      }
      out.push(p);
    }
    return out;
  }

  //: A link between two stations. Neighbouring stations join straight (or at 45 degrees across a shared
  //: corner). Any other link steps half a cell at 45 degrees into the channel between the stations' rows and
  //: columns and runs along channels, horizontal and vertical, so it never crosses a station: stations sit at
  //: cell centres and channels on cell edges. Of the channel routes (one bend either way, then two bends
  //: through a nearby channel) it takes the first that crosses no line name, else the one crossing fewest.
  function route(a, b, labels, gutters) {
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    if (Math.abs(dx) <= GRID + 1e-6 && Math.abs(dy) <= GRID + 1e-6) return [[a.x, a.y], [b.x, b.y]];
    const H = GRID / 2;
    const sx = Math.sign(dx) || 1;
    const sy = Math.sign(dy) || 1;
    const over = labels && labels.over;
    const ca = [a.x + sx * H, a.y + (over ? -1 : sy) * H];
    const cb = [b.x + (dx ? -sx : sx) * H, b.y + (over ? -1 : dy ? -sy : sy) * H];
    const wrap = (mid) => simplify([[a.x, a.y], ca, ...mid, cb, [b.x, b.y]]);
    //: With `gutters`, the channel search leads: it keeps a link in the gutters between blocks where it can, so
    //: links do not mesh over other lines' stations. It costs about 0.06 ms a link, so a map of more than
    //: GUTTER_LINKS links routes by the shapes below alone (still clear of stations and names).
    const searched = gutters && labels && labels.boxes ? channelSearch(ca, cb, labels) : null;
    if (searched) return wrap(searched);
    const first = Math.abs(dx) >= Math.abs(dy) ? [[[cb[0], ca[1]]], [[ca[0], cb[1]]]] : [[[ca[0], cb[1]]], [[cb[0], ca[1]]]];
    let best = null;
    let bestHits = Infinity;
    const tryMid = (mid) => {
      const pts = wrap(mid);
      const n = labels && labels.length ? crossings(pts, labels) : 0;
      if (n < bestHits) {
        best = pts;
        bestHits = n;
      }
      return n === 0;
    };
    for (const mid of first) if (tryMid(mid)) return best;
    //: Two bends: through the horizontal channels between (and a few beyond) the ends, nearest the middle first,
    //: then the vertical ones.
    //: Channels on the cell edges just past each name's ends and below its band come first after the middle
    //: ones, since a name is what the plain routes ran into.
    const steps = (from, to, edges) => {
      const mid = (from + to) / 2;
      const out = [];
      for (let v = Math.min(from, to) - 3 * GRID; v <= Math.max(from, to) + 3 * GRID + 1e-6; v += GRID) out.push(v);
      out.sort((p, q) => Math.abs(p - mid) - Math.abs(q - mid)).splice(8);
      const snap = (v, up) => (up ? Math.ceil(v / GRID) : Math.floor(v / GRID)) * GRID + (from - Math.floor(from / GRID) * GRID);
      for (const [lo, hi] of edges) out.push(snap(hi, true), snap(lo, false));
      return out;
    };
    const near = (labels || []).filter((r) => r[2] > Math.min(ca[0], cb[0]) - 6 * GRID && r[0] < Math.max(ca[0], cb[0]) + 6 * GRID);
    for (const y of steps(ca[1], cb[1], near.map((r) => [r[1], r[3]]))) if (tryMid([[ca[0], y], [cb[0], y]])) return best;
    for (const x of steps(ca[0], cb[0], near.map((r) => [r[0], r[2]]))) if (tryMid([[x, ca[1]], [x, cb[1]]])) return best;
    const found = labels && labels.length ? channelSearch(ca, cb, labels) : null;
    return found ? wrap(found) : best;
  }

  //: The channel grid round the names, worked out once per set of names: which cell edges a name's band covers.
  function channelGrid(labels) {
    if (labels._grid) return labels._grid;
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (const r of [...labels, ...(labels.boxes || []).map((b) => [b.x, b.y, b.x + b.w, b.y + b.h])]) {
      x0 = Math.min(x0, r[0]);
      y0 = Math.min(y0, r[1]);
      x1 = Math.max(x1, r[2]);
      y1 = Math.max(y1, r[3]);
    }
    const left = Math.floor(x0 / GRID) - 8;
    const top = Math.floor(y0 / GRID) - 8;
    const cols = Math.ceil(x1 / GRID) + 8 - left + 1;
    const rows = Math.ceil(y1 / GRID) + 8 - top + 1;
    const shut = new Uint8Array(cols * rows); // bit 1: the edge to the right, bit 2: the edge below
    for (const r of labels) {
      //: One division a line: a line with two reads as a regex literal to the one-reader scan (tests/test_one_reader.py).
      const j0 = Math.max(0, Math.floor(r[1] / GRID) - top);
      const j1 = Math.min(rows - 1, Math.ceil(r[3] / GRID) - top);
      const i0 = Math.max(0, Math.floor(r[0] / GRID) - left);
      const i1 = Math.min(cols - 1, Math.ceil(r[2] / GRID) - left);
      for (let j = j0; j <= j1; j++)
        for (let i = i0; i <= i1; i++) {
          const x = (i + left) * GRID;
          const y = (j + top) * GRID;
          if (hits([x, y], [x + GRID, y], r)) shut[j * cols + i] |= 1;
          if (hits([x, y], [x, y + GRID], r)) shut[j * cols + i] |= 2;
        }
    }
    //: A corner on or inside a block costs three a cell to pass, one in the gutters.
    const slow = new Uint8Array(cols * rows);
    for (const b of labels.boxes || [])
      for (let j = Math.max(0, Math.round(b.y / GRID) - top); j <= Math.min(rows - 1, Math.round((b.y + b.h) / GRID) - top); j++)
        for (let i = Math.max(0, Math.round(b.x / GRID) - left); i <= Math.min(cols - 1, Math.round((b.x + b.w) / GRID) - left); i++) slow[j * cols + i] = 1;
    labels._grid = { left, top, cols, rows, shut, slow };
    return labels._grid;
  }

  //: The fewest cells and bends (a bend costs three cells) from corner ca to corner cb along channels that no
  //: name covers, by a bucket queue over (corner, heading); the turning points, or null past the grid's edge.
  function channelSearch(ca, cb, labels) {
    const g = channelGrid(labels);
    const at = (p) => [Math.round(p[0] / GRID) - g.left, Math.round(p[1] / GRID) - g.top];
    const [si, sj] = at(ca);
    const [ti, tj] = at(cb);
    const inside = (i, j) => i >= 0 && j >= 0 && i < g.cols && j < g.rows;
    if (!inside(si, sj) || !inside(ti, tj)) return null;
    const MOVES = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    const open = (i, j, d) => {
      if (d === 0) return i + 1 < g.cols && !(g.shut[j * g.cols + i] & 1);
      if (d === 1) return i > 0 && !(g.shut[j * g.cols + i - 1] & 1);
      if (d === 2) return j + 1 < g.rows && !(g.shut[j * g.cols + i] & 2);
      return j > 0 && !(g.shut[(j - 1) * g.cols + i] & 2);
    };
    //: A* over a bucket queue (every step costs at least one, so cells left to go never overestimate); the
    //: buffers live on the grid and a stamp marks this search's entries, so a route allocates nothing.
    const size = g.cols * g.rows * 4;
    if (!g.cost) {
      g.cost = new Int32Array(size);
      g.from = new Int32Array(size);
      g.stamp = new Int32Array(size);
      g.run = 0;
    }
    const run = ++g.run;
    const { cost, from, stamp } = g;
    const known = (s) => stamp[s] === run;
    const buckets = [];
    const left = (s) => {
      const cell = s >> 2;
      const i = cell % g.cols;
      return Math.abs(i - ti) + Math.abs((cell - i) / g.cols - tj);
    };
    const push = (c, s) => (buckets[c + left(s)] || (buckets[c + left(s)] = [])).push(s);
    for (let d = 0; d < 4; d++) {
      const s = (sj * g.cols + si) * 4 + d;
      stamp[s] = run;
      cost[s] = 0;
      from[s] = -1;
      push(0, s);
    }
    for (let f = 0; f < buckets.length; f++) {
      const list = buckets[f];
      if (!list) continue;
      for (let q = 0; q < list.length; q++) {
        const s = list[q];
        const c = cost[s];
        if (c + left(s) !== f) continue;
        const d = s & 3;
        const cell = s >> 2;
        const i = cell % g.cols;
        const j = (cell - i) / g.cols;
        if (i === ti && j === tj) {
          const corners = [];
          let k = s;
          let last = -1;
          while (k >= 0) {
            const kc = k >> 2;
            if ((k & 3) !== last) corners.push([((kc % g.cols) + g.left) * GRID, (Math.floor(kc / g.cols) + g.top) * GRID]);
            last = k & 3;
            k = from[k];
          }
          return corners.reverse();
        }
        for (let nd = 0; nd < 4; nd++) {
          if (!open(i, j, nd)) continue;
          const n = ((j + MOVES[nd][1]) * g.cols + i + MOVES[nd][0]) * 4 + nd;
          const nc = c + (g.slow[n >> 2] || g.slow[cell] ? 3 : 1) + (nd !== d && c > 0 ? 2 : 0);
          if (!known(n) || nc < cost[n]) {
            stamp[n] = run;
            cost[n] = nc;
            from[n] = s;
            push(nc, n);
          }
        }
      }
    }
    return null;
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

  //: Routes are worked out once per pair of station positions and kept on the tree: the frame draws every
  //: link's path, box and hit distance each time, and a route searches channels.
  function cachedRoute(tree, edge) {
    const a = edge.source;
    const b = edge.target;
    const key = `${a.id}|${b.id}`;
    const kept = tree._routes.get(key);
    if (kept && kept.ax === a.x && kept.ay === a.y && kept.bx === b.x && kept.by === b.y) return kept.pts;
    const pts = route(a, b, tree.subway.labels, (tree.links || []).length <= GUTTER_LINKS);
    tree._routes.set(key, { ax: a.x, ay: a.y, bx: b.x, by: b.y, pts });
    return pts;
  }

  const hooks = (tree) => {
    tree._routes = new Map();
    const pts = (edge) => cachedRoute(tree, edge);
    tree.path = (edge) => rounded(pts(edge));
    tree.box = (edge) => {
      let x0 = Infinity;
      let y0 = Infinity;
      let x1 = -Infinity;
      let y1 = -Infinity;
      for (const [x, y] of pts(edge)) {
        x0 = Math.min(x0, x);
        y0 = Math.min(y0, y);
        x1 = Math.max(x1, x);
        y1 = Math.max(y1, y);
      }
      return [x0, y0, x1, y1];
    };
    tree.dist = (edge, x, y) => polyDistance(pts(edge), x, y);
    tree.edgeTitle = (edge) => `${cutName(edge.source.preview, 40)} and ${cutName(edge.target.preview, 40)}. Click to see this connection`;
    tree.miniPath = (link, toMini) =>
      pts(link)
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
    //: The line names, in the band over each block that the routes keep clear of. Drawn at the band's
    //: size in map units (about 12 px at the fitted zoom), so a name never grows out of its band.
    ctx.globalAlpha = 1;
    ctx.fillStyle = tokens.ink;
    ctx.font = `600 ${sw.font}px ${tokens.font || "sans-serif"}`;
    ctx.textBaseline = "bottom";
    ctx.textAlign = "left";
    for (const line of sw.lines) ctx.fillText(line.label.text, line.label.x, line.label.y, line.label.rect[2] - line.label.rect[0]);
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

  //: `gcLayouts` is graph-matrix.js's, which lazy-entries.js loads first: one shared name, not one per layout.
  window.gcLayouts.subway = {
    layout: (nodes, width, height, info) => hooks(layoutSubway(nodes, width, height, info)),
    line: (s) => subwayLine(s && s.tree),
    route,
    hits,
  };
})();
