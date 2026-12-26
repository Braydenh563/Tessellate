// The Tessellation view (GRAPH_PLAN Q31). Every note owns one cell of a plane
// tiled with no gaps; neighbours are related notes, a category is a framed
// region. One layout, selection, legend and popup code under both looks:
//
// - Cells: a Voronoi inside each category's rectangle, a note's cell as large
//   as its links make it (the seeds are the centres of a link-weighted
//   treemap, so the tiles share the Map's area rule).
// - Hexes: one hexagon size under every category, a category's notes a compact
//   blob of it, linked notes in neighbouring hexagons.
//
// Lazy: it travels in the graph bundle (LAZY_MODULES.graph), never at boot.
// `layoutTessellation` and `fitHeaderLabel` are pure (run in node by
// tests/test_graph_tessellation.py); the drawing reads the canvas state.

(() => {
  //: What the layouts read of the notebook's links: each note's link count and
  //: its neighbours. Built from the edges the map draws, so a hidden kind or a
  //: pruned similarity line weighs nothing here either.
  //: **A visible gap between categories** (INBOX 1744, the owner's liked mock A):
  //: the frame is drawn 2px inside its rectangle (`gcDrawTreemap`), and the
  //: cells keep 5px clear of the rectangle, so two regions are 4px of frame
  //: apart and each holds its cells 3px off its own frame.
  const TESS_PAD = 5;
  const TESS_WEIGHT = 12; // links past this weigh no more, and the whole of any other Size rule's scale
  //: Half the space between two cells, and the radius their corners are softened to.
  const TESS_HALF_GAP = 1.5;
  const TESS_RADIUS = 3;

  //: A convex polygon pulled in by `d` on every side (each edge moved inward,
  //: then the polygon clipped to it), so neighbouring cells read as tiles with
  //: a gap between them. Empty when `d` swallows the polygon.
  function tessInset(poly, d) {
    const area = d3.polygonArea(poly);
    if (!area || poly.length < 3) return poly;
    const sign = area > 0 ? -1 : 1;
    let out = poly.map((p) => [p[0], p[1]]);
    for (let i = 0; i < poly.length && out.length; i++) {
      const [ax, ay] = poly[i];
      const [bx, by] = poly[(i + 1) % poly.length];
      const len = Math.hypot(bx - ax, by - ay);
      if (!len) continue;
      //: Inward normal (the winding decides which side that is).
      const nx = (-(by - ay) / len) * sign;
      const ny = ((bx - ax) / len) * sign;
      const inside = (p) => (p[0] - ax) * nx + (p[1] - ay) * ny - d;
      const next = [];
      for (let j = 0; j < out.length; j++) {
        const p = out[j];
        const q = out[(j + 1) % out.length];
        const dp = inside(p);
        const dq = inside(q);
        if (dp >= 0) next.push(p);
        if ((dp >= 0) !== (dq >= 0)) {
          const f = dp / (dp - dq);
          next.push([p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]);
        }
      }
      out = next;
    }
    return out.length >= 3 ? out : [];
  }

  //: `shareOf` is what View > Size asks for (0 to 1 a note), null for Connections: then a note's weight is its links.
  function gcTessInfo(edges, nodes = [], shareOf = null) {
    const degree = new Map();
    const near = new Map();
    const touch = (a, b) => {
      degree.set(a, (degree.get(a) || 0) + 1);
      if (!near.has(a)) near.set(a, new Set());
      near.get(a).add(b);
    };
    for (const edge of edges) {
      const a = edge.source && edge.source.id != null ? edge.source.id : edge.source;
      const b = edge.target && edge.target.id != null ? edge.target.id : edge.target;
      if (a === b) continue;
      touch(a, b);
      touch(b, a);
    }
    if (shareOf) for (const node of nodes) degree.set(node.id, TESS_WEIGHT * shareOf(node));
    return { degree, near };
  }

  //: A category's notes in the order they take their seats: the best-linked
  //: first, then each one's neighbours, so notes that are linked end up in
  //: neighbouring cells.
  function tessOrder(notes, info) {
    const degreeOf = (note) => (info && info.degree && info.degree.get(note.id)) || 0;
    const byId = new Map(notes.map((note) => [note.id, note]));
    const left = [...notes].sort((a, b) => degreeOf(b) - degreeOf(a));
    const seen = new Set();
    const order = [];
    for (const start of left) {
      if (seen.has(start.id)) continue;
      seen.add(start.id);
      const queue = [start];
      while (queue.length) {
        const note = queue.shift();
        order.push(note);
        const next = [...((info && info.near && info.near.get(note.id)) || [])]
          .map((id) => byId.get(id))
          .filter((other) => other && !seen.has(other.id))
          .sort((a, b) => degreeOf(b) - degreeOf(a));
        for (const other of next) {
          seen.add(other.id);
          queue.push(other);
        }
      }
    }
    return order;
  }

  function layoutTessellation(nodes, width, height, info, look) {
    //: Hexes are one size everywhere, so a category's area follows its note
    //: count (a hex blob cannot fill an area set by links); Cells follow the Size setting.
    const hexes = look === "hexes";
    const weight = (info && info.degree) || new Map();
    const done = layoutTreemap(nodes, width, height, hexes ? null : info);
    done.tess = { look: hexes ? "hexes" : "cells", cells: [], near: (info && info.near) || null, weight };
    if (!nodes.length) return done;
    const members = new Map();
    for (const node of done.nodes) {
      if (!members.has(node.category)) members.set(node.category, []);
      members.get(node.category).push(node);
    }
    const boxes = done.treemap.map((rect) => ({
      rect,
      notes: tessOrder(members.get(rect.category) || [], info),
      x0: rect.x0 + TESS_PAD,
      y0: rect.y0 + rect.head,
      x1: rect.x1 - TESS_PAD,
      y1: rect.y1 - TESS_PAD,
    }));
    const seat = (note, poly, w, h) => {
      const [x, y] = d3.polygonCentroid(poly);
      note.x = Number.isFinite(x) ? x : poly[0][0];
      note.y = Number.isFinite(y) ? y : poly[0][1];
      note.fx = note.x;
      note.fy = note.y;
      note.cell = { w, h };
      done.tess.cells.push({ id: note.id, category: note.category, poly, w, h });
    };
    if (hexes) {
      const R = tessHexRadius(boxes);
      const a = Math.sqrt(3) * R;
      for (const box of boxes) {
        const spots = tessHexSpots(box, R).sort((p, q) => p.d - q.d).slice(0, box.notes.length);
        box.notes.forEach((note, i) => {
          const spot = spots[i];
          if (!spot) return;
          const poly = [];
          for (let c = 0; c < 6; c++) {
            const angle = (Math.PI / 180) * (60 * c + 30);
            poly.push([spot.x + R * Math.cos(angle), spot.y + R * Math.sin(angle)]);
          }
          seat(note, poly, a, 2 * R);
        });
      }
      return done;
    }
    for (const box of boxes) {
      const bw = Math.max(box.x1 - box.x0, 1);
      const bh = Math.max(box.y1 - box.y0, 1);
      const frame = [
        [box.x0, box.y0],
        [box.x1, box.y0],
        [box.x1, box.y1],
        [box.x0, box.y1],
      ];
      if (box.notes.length === 1) {
        seat(box.notes[0], frame, bw, bh);
        continue;
      }
      //: Seeds: the centres of a treemap of the notes in their seating order,
      //: each weighing 1 plus its links, so a well-linked note's seed sits in a
      //: bigger tile and wins a bigger Voronoi cell.
      const leaves = d3
        .hierarchy({ children: box.notes.map((note) => ({ note })) })
        .sum((d) => (d.note ? 1 + Math.min(weight.get(d.note.id) || 0, TESS_WEIGHT) : 0));
      d3.treemap().size([bw, bh]).tile(d3.treemapSquarify).paddingInner(0)(leaves);
      const seeds = leaves.children.map((leaf) => [box.x0 + (leaf.x0 + leaf.x1) / 2, box.y0 + (leaf.y0 + leaf.y1) / 2]);
      const voronoi = d3.Delaunay.from(seeds).voronoi([box.x0, box.y0, box.x1, box.y1]);
      box.notes.forEach((note, i) => {
        const ring = voronoi.cellPolygon(i);
        const poly = ring ? ring.slice(0, -1) : frame;
        const xs = poly.map((p) => p[0]);
        const ys = poly.map((p) => p[1]);
        seat(note, poly, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
      });
    }
    return done;
  }

  //: The largest hexagon (centre to corner) under which every category's notes
  //: fit in its box. Capacity falls as the hexagon grows, so a binary search.
  function tessHexRadius(boxes) {
    const fits = (R) => boxes.every((box) => tessHexSpots(box, R).length >= box.notes.length);
    let lo = 1;
    let hi = 60;
    if (fits(hi)) return hi;
    while (hi - lo > 0.05) {
      const mid = (lo + hi) / 2;
      if (fits(mid)) lo = mid;
      else hi = mid;
    }
    return lo;
  }

  //: Every hexagon (pointy top) that fits whole in a box, centred in it, each
  //: with its distance from the middle so the blob grows outward from there.
  function tessHexSpots(box, R) {
    const a = Math.sqrt(3) * R;
    const bw = box.x1 - box.x0;
    const bh = box.y1 - box.y0;
    const rows = bh >= 2 * R ? Math.floor((bh - 2 * R) / (1.5 * R)) + 1 : 0;
    const cols = bw >= 1.5 * a ? Math.floor((bw - 1.5 * a) / a) + 1 : 0;
    const spots = [];
    if (!rows || !cols) return spots;
    const left = box.x0 + (bw - (cols * a + a / 2)) / 2;
    const top = box.y0 + (bh - (2 * R + 1.5 * R * (rows - 1))) / 2;
    const mx = (box.x0 + box.x1) / 2;
    const my = (box.y0 + box.y1) / 2;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const x = left + a / 2 + (r % 2 ? a / 2 : 0) + c * a;
        const y = top + R + 1.5 * R * r;
        spots.push({ x, y, d: Math.hypot(x - mx, y - my) });
      }
    }
    return spots;
  }

  //: A category's name fitted to its header, never split inside a word (INBOX
  //: 1744: "Literatur / e"). `measure(text, size)` is a string's width in px at
  //: that font size; `maxW` and `maxH` the room in px. In order, at 12px: the
  //: name and count on one line; the name alone; the name wrapped at spaces
  //: over two lines at most; then the same one size down, to 9px; last, the
  //: name's leading whole words and an ellipsis. Null when even the first word
  //: is wider than the room or no line fits: the label is left out, the title
  //: tooltip and the legend name it.
  function fitHeaderLabel(measure, name, count, maxW, maxH) {
    const label = name || "Unfiled";
    const words = label.split(/\s+/).filter(Boolean);
    for (let size = 12; size >= 9; size--) {
      const rows = Math.min(2, Math.floor(maxH / (size + 3)));
      if (rows < 1) continue;
      const full = `${label} (${count})`;
      if (measure(full, size) <= maxW) return { size, lines: [full] };
      if (measure(label, size) <= maxW) return { size, lines: [label] };
      const lines = rows > 1 ? tessWrap(measure, words, size, maxW) : null;
      if (lines && lines.length <= rows) return { size, lines };
    }
    const size = 9;
    const rows = Math.min(2, Math.floor(maxH / (size + 3)));
    if (rows < 1) return null;
    for (let n = words.length - 1; n >= 1; n--) {
      //: Never stranded on an ampersand or a dash: "Academics &…" says nothing.
      if (/^[^\p{L}\p{N}]+$/u.test(words[n - 1])) continue;
      const lines = tessWrap(measure, [...words.slice(0, n - 1), `${words[n - 1]}\u2026`], size, maxW);
      if (lines && lines.length <= rows) return { size, lines };
    }
    return null;
  }

  //: Greedy wrap at spaces only; null when a single word is wider than the room.
  function tessWrap(measure, words, size, maxW) {
    const lines = [];
    let line = "";
    for (const word of words) {
      if (measure(word, size) > maxW) return null;
      const joined = line ? `${line} ${word}` : word;
      if (measure(joined, size) <= maxW) line = joined;
      else {
        lines.push(line);
        line = word;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  //: The cells, behind the notes: each filled with its note's colour, a hairline
  //: between them, the lit ones (hovered, selected) filled stronger and ringed.
  //: One Path2D per cell is built once per layout and kept on the cell.
  //: **A new note's cell settles like the logo's third cell** (L-graph-10).
  //: The emblem's `emblem-arrive` (css/03-dashboard-widgets.css) drifts in
  //: from 7% up and right turned -10deg, overshoots to -0.8% and 1.5deg at
  //: 72%, and settles, over 1.4 s; a cell does the same in its own width.
  //: Only a note newer than every cell before (a filter that shows a
  //: category again is not an arrival), never on the first draw, and not at
  //: all under either reduced motion setting.
  const TESS_ARRIVE_MS = 1400;
  function tessArrivals(s, tess, now) {
    if (s.tessLast !== tess) {
      const before = s.tessLast;
      s.tessLast = tess;
      if (before && before.cells.length && !gcStill()) {
        const known = new Set(before.cells.map((c) => c.id));
        const newest = Math.max(...before.cells.map((c) => (typeof c.id === "number" ? c.id : -Infinity)));
        for (const cell of tess.cells) {
          if (!known.has(cell.id) && typeof cell.id === "number" && cell.id > newest) {
            (s.tessArrive || (s.tessArrive = new Map())).set(cell.id, now);
          }
        }
      }
    }
    if (!s.tessArrive || !s.tessArrive.size) return null;
    for (const [id, at] of s.tessArrive) if (now - at >= TESS_ARRIVE_MS) s.tessArrive.delete(id);
    if (!s.tessArrive.size) return null;
    //: The next frame through the canvas's own loop, inside its self-frame
    //: bound (INBOX 1643), like a composed frame still moving.
    if ((s.selfFrames = (s.selfFrames || 0) + 1) <= gcRequestDraw.selfCap) {
      s.drawAsking = true;
      try {
        gcRequestDraw(s);
      } finally {
        s.drawAsking = false;
      }
    }
    return s.tessArrive;
  }

  //: The keyframes as a pose at progress `t` (0 to 1): offsets in cell
  //: widths, the turn in radians, the opacity. Null once settled.
  function tessArrivePose(t) {
    if (!(t >= 0) || t >= 1) return null;
    const out = (u) => 1 - (1 - u) ** 3;
    const inOut = (u) => (u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2);
    const deg = Math.PI / 180;
    let dx;
    let dy;
    let turn;
    if (t < 0.72) {
      const u = out(t / 0.72);
      dx = 0.07 + (-0.008 - 0.07) * u;
      dy = -0.07 + (0.008 + 0.07) * u;
      turn = (-10 + 11.5 * u) * deg;
    } else {
      const u = inOut((t - 0.72) / 0.28);
      dx = -0.008 * (1 - u);
      dy = 0.008 * (1 - u);
      turn = 1.5 * (1 - u) * deg;
    }
    return { dx, dy, turn, alpha: Math.min(1, t / 0.2) };
  }

  //: **The cell is the note** (L-graph-131, the owner 2026-12-20: one dot
  //: floating in each cell "looks weird"). No dot is drawn in this view: the
  //: tile is filled with its category's colour, deeper for a better-linked
  //: note, and carries the note's title when the title fits inside it. Hover,
  //: the keyboard's ring, a search match and a selection are strokes on the
  //: tile's edge (`gcTessOutline`), so nothing but the cell stands for a note.
  const TESS_FONT_PX = 11;
  const TESS_LINE_PX = 13;
  const TESS_TEXT_PAD = 5;
  const TESS_MAX_LINES = 3;
  //: Text on a tile holds 4.5:1 (WCAG 1.4.3): the fill is eased back toward
  //: the ground until the ink clears it.
  const TESS_TEXT_CONTRAST = 4.5;

  function tessRgb(colour) {
    const text = String(colour || "").trim();
    if (text.startsWith("#")) return hexRgb(text);
    const parts = text.match(/[\d.]+/g);
    return parts && parts.length >= 3 ? parts.slice(0, 3).map(Number) : null;
  }

  function tessContrast(a, b) {
    const lum = (c) => c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    const [hi, lo] = [lum(a), lum(b)].sort((p, q) => q - p);
    return (hi + 0.05) / (lo + 0.05);
  }

  //: A tile's fill: the category colour mixed into the ground, from 34% for a
  //: note with no links to 58% at eight or more, opaque so a lit tile painted
  //: over a dimmed one (the hover layer) never doubles. Pure.
  function tessShade(colour, ground, ink, links) {
    const [c, g, i] = [tessRgb(colour), tessRgb(ground), tessRgb(ink)];
    if (!c || !g) return colour;
    const mix = (t) => c.map((v, n) => Math.round(g[n] + (v - g[n]) * t));
    let t = 0.34 + 0.24 * (Math.min(Math.max(links || 0, 0), 8) / 8);
    while (i && t > 0.1 && tessContrast(mix(t), i) < TESS_TEXT_CONTRAST) t -= 0.04;
    return `rgb(${mix(t).join(",")})`;
  }

  //: A colour eased toward the ink until it holds `min`:1 on the ground (WCAG
  //: 1.4.11 asks 3:1 of a mark): the pale category colours as a minimap dot or a
  //: note's rim. One that already holds it comes back as it was. Pure.
  function tessReadable(colour, ground, ink, min = 3) {
    const [c, g, i] = [tessRgb(colour), tessRgb(ground), tessRgb(ink)];
    if (!c || !g || !i || tessContrast(c, g) >= min) return colour;
    const mix = (t) => c.map((v, n) => Math.round(v + (i[n] - v) * t));
    let t = 0.05;
    while (t < 1 && tessContrast(mix(t), g) < min) t += 0.05;
    return `rgb(${mix(Math.min(t, 1)).join(",")})`;
  }

  //: Where a horizontal line crosses a convex polygon: [left, right], or null.
  function tessChord(poly, y) {
    let lo = Infinity;
    let hi = -Infinity;
    for (let n = 0; n < poly.length; n++) {
      const [ax, ay] = poly[n];
      const [bx, by] = poly[(n + 1) % poly.length];
      if ((ay < y && by < y) || (ay > y && by > y)) continue;
      const xs = ay === by ? [ax, bx] : [ax + ((y - ay) * (bx - ax)) / (by - ay)];
      for (const x of xs) {
        if (x < lo) lo = x;
        if (x > hi) hi = x;
      }
    }
    return hi > lo ? [lo, hi] : null;
  }

  //: A title fitted inside a convex tile at zoom `k` (pure; `widthOf(text)` is
  //: a string's width in screen px at `TESS_FONT_PX`). Whole words only, on
  //: up to three centred lines, each line as wide as the tile is at that
  //: height, so the words follow the cell's shape and never cross its edge
  //: (the L-graph-99 class). The fewest lines that hold the whole title win;
  //: otherwise the most lines, ending in an ellipsis. Null when not even six
  //: characters fit: the hover card and the floating name carry it then.
  function tessTitle(poly, k, text, widthOf) {
    //: The server clips a name at forty characters, mid-word, and marks it
    //: with dots: the cut word is dropped and the mark kept, so a tile never
    //: shows half a word.
    const raw = String(text || "").trim();
    const clipped = /(\.\.\.|\u2026)$/.test(raw);
    const words = raw.replace(/(\.\.\.|\u2026)$/, "").split(/\s+/).filter(Boolean);
    //: Dots after a space follow a whole word, which stays.
    if (clipped && words.length > 1 && !/\s(\.\.\.|\u2026)$/.test(raw)) words.pop();
    //: The mark rides on the last word, so it wraps with it.
    if (clipped) words[words.length - 1] += "\u2026";
    if (!words.length || poly.length < 3) return null;
    const ys = poly.map((p) => p[1]);
    const maxLines = Math.min(TESS_MAX_LINES, Math.floor(((Math.max(...ys) - Math.min(...ys)) * k - 4) / TESS_LINE_PX));
    if (maxLines < 1) return null;
    const cy = d3.polygonCentroid(poly)[1];
    const lh = TESS_LINE_PX / k;
    const pad = TESS_TEXT_PAD / k;
    const space = widthOf(" ");
    const out = (lines, whole) => ({
      whole,
      lines: lines.map((line, n) => ({
        text: line.take.join(" ") + (!whole && n === lines.length - 1 ? "\u2026" : ""),
        x: (line.lo + line.hi) / 2,
        y: line.y,
        w: (line.used + (!whole && n === lines.length - 1 ? widthOf("\u2026") : 0)) / k,
      })),
    });
    let partial = null;
    for (let count = 1; count <= maxLines; count++) {
      const y0 = cy - (count * lh) / 2;
      const lines = [];
      let w = 0;
      for (let n = 0; n < count; n++) {
        const a = tessChord(poly, y0 + n * lh);
        const b = tessChord(poly, y0 + (n + 1) * lh);
        if (!a || !b) break;
        const lo = Math.max(a[0], b[0]) + pad;
        const hi = Math.min(a[1], b[1]) - pad;
        const room = (hi - lo) * k;
        const take = [];
        let used = 0;
        while (w < words.length) {
          const need = (take.length ? used + space : 0) + widthOf(words[w]);
          if (need > room) break;
          take.push(words[w++]);
          used = need;
        }
        if (!take.length) break;
        lines.push({ lo, hi, y: y0 + (n + 0.5) * lh, take, used, room });
      }
      if (lines.length && w === words.length) return out(lines, true);
      if (lines.length === count) partial = lines;
    }
    if (!partial) return null;
    const dots = widthOf("\u2026");
    while (partial.length) {
      const last = partial[partial.length - 1];
      while (last.take.length && last.used + dots > last.room) {
        const word = last.take.pop();
        last.used -= widthOf(word) + (last.take.length ? space : 0);
      }
      if (last.take.length) break;
      partial.pop();
    }
    const shown = partial.reduce((sum, line) => sum + line.take.join(" ").length, 0);
    return shown >= 6 ? out(partial, false) : null;
  }

  //: The tile: the cell pulled in by half the gap, its corners rounded with
  //: arcs (one path, kept on the cell).
  function tessCellPath(cell) {
    if (!cell._path) {
      const path = new Path2D();
      const tile = (cell._tile = tessInset(cell.poly, TESS_HALF_GAP));
      const n = tile.length;
      if (n) {
        const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        const start = mid(tile[0], tile[1 % n]);
        path.moveTo(start[0], start[1]);
        for (let i = 1; i <= n; i++) {
          const corner = tile[i % n];
          const to = mid(corner, tile[(i + 1) % n]);
          const reach = Math.min(Math.hypot(corner[0] - start[0], corner[1] - start[1]), Math.hypot(to[0] - corner[0], to[1] - corner[1]));
          path.arcTo(corner[0], corner[1], to[0], to[1], Math.min(TESS_RADIUS, reach));
        }
        path.closePath();
      }
      cell._path = path;
    }
    return cell._path;
  }

  function tessCellOf(s, id) {
    const tess = s.tree && s.tree.tess;
    if (!tess) return null;
    if (!tess.byId) tess.byId = new Map(tess.cells.map((cell) => [cell.id, cell]));
    return tess.byId.get(id) || null;
  }

  //: The edge a ring, a selection or a hover is stroked on: the note's tile.
  //: Null outside this view (the caller draws its circle).
  function gcTessOutline(s, node) {
    const cell = tessCellOf(s, node.id);
    return cell ? tessCellPath(cell) : null;
  }

  //: The view test of this layout: a cell is in view while any of its box
  //: is, not only its centre (a cell is the target, and a large one at a
  //: close zoom has its centre off screen).
  function gcTessInView(node, view) {
    const w = (node.cell && node.cell.w) || 0;
    const h = (node.cell && node.cell.h) || 0;
    return node.x + w >= view.left && node.x - w <= view.right && node.y + h >= view.top && node.y - h <= view.bottom;
  }

  const tessWidths = new Map();
  function tessWidthOf(ctx, k) {
    return (text) => {
      let w = tessWidths.get(text);
      if (w == null) {
        if (tessWidths.size > 20000) tessWidths.clear();
        w = ctx.measureText(text).width * k;
        tessWidths.set(text, w);
      }
      return w;
    };
  }

  //: The notes of one frame, as tiles (in place of the dot sprites of every
  //: other layout; `haloByColour` is `gcCollectNodes`'s, so what is dimmed,
  //: lit, hidden or out of view is decided once, there).
  function gcPaintTessNodes(f, haloByColour) {
    const { s, ctx, k, over, litAlpha, labelsOn } = f;
    const tess = s.tree && s.tree.tess;
    if (!tess) return;
    const ground = gcTokens.ground ? `rgb(${gcTokens.ground.join(",")})` : gcTokens.card;
    if (tess.shadeFor !== gcTokens) [tess.shadeFor, tess.shades] = [gcTokens, new Map()];
    const now = performance.now();
    const arriving = over ? null : tessArrivals(s, tess, now);
    const titled = [];
    const edged = [];
    const linked = s.hoveredId != null ? (tess.near && tess.near.get(s.hoveredId)) || null : null;
    ctx.save();
    ctx.lineJoin = "round";
    for (const halo of haloByColour.values()) {
      for (const node of halo.nodes) {
        const cell = tessCellOf(s, node.id);
        node._tessTitled = false;
        if (!cell) continue;
        const path = tessCellPath(cell);
        const links = Math.min(Math.round((tess.weight && tess.weight.get(node.id)) || 0), 8);
        const key = `${halo.colour}|${links}`;
        let shade = tess.shades.get(key);
        if (!shade) tess.shades.set(key, (shade = tessShade(halo.colour, ground, gcTokens.ink, links)));
        const at = arriving && arriving.get(cell.id);
        const pose = at != null ? tessArrivePose((now - at) / TESS_ARRIVE_MS) : null;
        if (pose) {
          ctx.save();
          const [cx, cy] = d3.polygonCentroid(cell.poly);
          const [x0, x1] = d3.extent(cell.poly, (p) => p[0]);
          const size = x1 - x0;
          ctx.translate(cx + pose.dx * size, cy + pose.dy * size);
          ctx.rotate(pose.turn);
          ctx.translate(-cx, -cy);
        }
        const fade = pose ? pose.alpha : 1;
        //: A dimmed tile keeps four tenths: tiles are the whole map, and a hover that took every
        //: other one to a dot's 15% blanked it. The hover layer (`over`) fades its lit tiles in whole.
        const lit = over ? litAlpha(node._lit) : 0.4 + 0.6 * litAlpha(node._lit);
        const alpha = fade * lit * (node.type === "unresolved" ? 0.4 : 1);
        ctx.globalAlpha = alpha;
        ctx.fillStyle = shade;
        ctx.fill(path);
        if (pose) ctx.restore();
        const pointed = node.id === s.hoveredId || node._marked;
        if (pointed && node.id === s.hoveredId) edged.push([path, 2.2, alpha]);
        else if (linked && linked.has(node.id) && !node._dim) edged.push([path, 1.2, alpha * 0.7]);
        if (!pose && !node._dim && (labelsOn || pointed)) titled.push([node, cell, alpha]);
      }
    }
    ctx.strokeStyle = gcTokens.ink;
    for (const [path, width, alpha] of edged) {
      ctx.globalAlpha = alpha;
      ctx.lineWidth = width / k;
      ctx.stroke(path);
    }
    if (titled.length) {
      ctx.fillStyle = gcTokens.ink;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = `500 ${TESS_FONT_PX / k}px ${gcTokens.font}`;
      const widthOf = tessWidthOf(ctx, k);
      for (const [node, cell, alpha] of titled) {
        //: A tile too small for one short word is refused before any measuring
        //: (2,000 notes at the fit: every tile).
        if (cell.w * k < 30 || cell.h * k < TESS_LINE_PX + 4) continue;
        const text = (node.preview || "").trim().slice(0, 80);
        if (!cell._title || cell._title.k !== k || cell._title.text !== text) {
          cell._title = { k, text, fit: tessTitle(cell._tile || cell.poly, k, text, widthOf) };
        }
        const fit = cell._title.fit;
        if (!fit) continue;
        ctx.globalAlpha = alpha;
        for (const line of fit.lines) ctx.fillText(line.text, line.x, line.y);
        node._tessTitled = fit.whole;
      }
    }
    ctx.restore();
  }

  //: The floating names this view still seats: a pointed-at, keyboard, open or
  //: matched note whose title its own tile could not hold whole.
  function gcTessLoose(f, labelled) {
    const { s, hl } = f;
    return labelled.filter((node) => !node._tessTitled && (node.id === s.hoveredId || node._marked || (hl.active && hl.searchOk(node))));
  }

  //: The note whose cell holds a point, for a pointer on a cell's empty part
  //: (a dot is small; the cell is the target). Null off every cell.
  function gcTessNodeAt(x, y, s) {
    const tess = s.tree && s.tree.tess;
    if (!tess) return null;
    for (const cell of tess.cells) {
      if (!cell._box) {
        const xs = cell.poly.map((p) => p[0]);
        const ys = cell.poly.map((p) => p[1]);
        cell._box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      }
      const b = cell._box;
      if (x < b[0] || x > b[2] || y < b[1] || y > b[3] || !d3.polygonContains(cell.poly, [x, y])) continue;
      const node = s.byId.get(cell.id);
      return node && gcVisibleAtTime(node, s) ? node : null;
    }
    return null;
  }

  //: The title tooltip of the category rectangle under a point, in the Map and
  //: the Tessellation view: the whole name and the count, however the header
  //: had to shrink or leave it out.
  function gcCategoryTitleAt(x, y, s) {
    const rects = s.tree && s.tree.treemap;
    if (!rects) return "";
    const rect = rects.find((r) => x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1);
    return rect ? `${rect.category || "Unfiled"}: ${rect.count} ${rect.count === 1 ? "note" : "notes"}` : "";
  }

  //: The file's whole surface, one name (ranked row 37a): the layout and the
  //: header fit (pure, run in node by the tests), the drawing, the two hit tests
  //: and the link read the canvas and `layoutHierarchy` call.
  Object.assign(window, {
    gcTess: {
      info: gcTessInfo,
      layout: layoutTessellation,
      fit: fitHeaderLabel,
      inset: tessInset,
      paint: gcPaintTessNodes,
      outline: gcTessOutline,
      inView: gcTessInView,
      loose: gcTessLoose,
      title: tessTitle,
      shade: tessShade,
      contrast: tessContrast,
      readable: tessReadable,
      nodeAt: gcTessNodeAt,
      titleAt: gcCategoryTitleAt,
      arrivePose: tessArrivePose,
    },
  });
})();
