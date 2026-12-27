// **Other arrangements of the same tiles** (design/blend/system.md, "Pictures of the notebook"): the Graph's Tree, Timeline,
// Radial, Arc, Treemap, Tessellation, Subway, Matrix and Map of meaning. Each takes the notes and the room and answers what `blend.land` answers: where every tile stands,
// and what is written beside them. blend-graph.js draws all of them, and moves the tiles from one to the next.
(() => {
  const TAU = Math.PI * 2;
  const ROW = 23; // a note in a list, and the least a finger or an eye needs of it
  const voice = getComputedStyle(document.documentElement).getPropertyValue("--own-words") || "serif";
  const pen = document.createElement("canvas").getContext("2d");
  const wide = (text, size) => ((pen.font = `${size}px ${voice}`), pen.measureText(text).width);
  const cut = (text, size, room) => {
    if (wide(text, size) <= room) return text;
    let [low, high] = [0, text.length];
    while (low < high) {
      const mid = (low + high + 1) >> 1;
      if (wide(`${text.slice(0, mid).trimEnd()}…`, size) <= room) low = mid; else high = mid - 1;
    }
    return low > 3 ? `${text.slice(0, low).trimEnd()}…` : "";
  };
  //: The words in as many lines as they need, or nothing: a name is whole or it is not there.
  //: `room` may be a line's own; `short` lets the last line end in "…" where the words run out of lines.
  const wrap = (text, size, room, most, short) => {
    const lines = [""];
    const has = (i) => (Array.isArray(room) ? room[i] : room);
    for (const word of text.split(/\s+/)) {
      const at = lines.length - 1;
      const longer = `${lines[at]} ${word}`.trim();
      if (wide(longer, size) <= has(at)) lines[at] = longer;
      else if (at + 1 < most && lines[at] && wide(word, size) <= has(at + 1)) lines.push(word);
      else {
        if (!short) return null;
        lines[at] = cut(longer, size, has(at));
        return lines[at] ? lines : null;
      }
    }
    return lines;
  };
  //: The biggest value in [low, high] that `fits`, to a twentieth.
  const biggest = (low, high, fits) => {
    if (fits(high)) return high;
    while (high - low > 0.05) {
      const mid = (low + high) / 2;
      if (fits(mid)) low = mid; else high = mid;
    }
    return low;
  };
  const subjects = (notes) => {
    const groups = new Map();
    for (const n of notes) groups.has(n.subject) ? groups.get(n.subject).push(n) : groups.set(n.subject, [n]);
    return [...groups].map(([name, all]) => ({ name, notes: all, own: [] })).sort((a, b) => b.notes.length - a.notes.length || (a.name < b.name ? -1 : 1));
  };
  const tile = (patch, note, x, y, more) => {
    const t = { x, y, note, notes: [note], patch, ...more };
    patch.own.push(t);
    return t;
  };
  const done = (patches, more) => ({ per: 1, patches, tiles: patches.flatMap((p) => p.own), heads: [], marks: [], lines: "", ...more });

  //: **On a phone a page is as tall as its names need**, and is read down like any other: set out at its true size, then
  //: brought in to where the whole is on the screen, with `start` the way back to a size it is read at.
  const scroll = (lay) => (notes, W, H, more) => {
    const tall = notes.length * (120 * 88 / W);
    if (W > 560 || tall <= H || notes.length > 400) return lay(notes, W, H, more);
    const land = lay(notes, W, tall, more);
    const s = H / tall;
    const x0 = (W - W * s) / 2;
    const set = (flat) => flat.map((v, i) => v * s + (i % 2 ? 0 : x0));
    for (const t of land.tiles) {
      [t.x, t.y] = set([t.x, t.y]);
      if (t.points) t.points = set(t.points);
      if (t.box) t.box = set(t.box);
      if (t.poly) t.poly = t.poly.map(set);
    }
    for (const one of [...land.heads, ...land.tiles.map((t) => t.label).filter(Boolean)]) {
      [one.x, one.y] = set([one.x, one.y]);
      one.size *= s;
    }
    return { ...land, r: land.r * s, start: 1 / s, x0 };
  };

  // --- Tree: an outline of each subject, every name to be read, a note under the one it is joined to ----------------------
  const outline = (patch, joined) => {
    const left = new Map(patch.notes.map((n) => [n.id, n]));
    const kin = (n) => [...(joined.get(n.id) || [])].filter((id) => left.has(id));
    const links = new Map(patch.notes.map((n) => [n, kin(n).length]));
    const first = (a, b) => links.get(b) - links.get(a) || b.at - a.at;
    const rows = [];
    const put = (row) => (rows.push(row), row.under.forEach(put));
    //: Nearest first, so a note hangs from the best joined of those it could, and an outline stays shallow.
    for (const top of [...patch.notes].sort(first)) {
      if (!left.delete(top.id)) continue;
      const row = { note: top, depth: 0, under: [] };
      for (const line = [row]; line.length; ) {
        const on = line.shift();
        for (const n of kin(on.note).map((id) => left.get(id)).sort(first)) {
          left.delete(n.id);
          const own = { note: n, depth: on.depth + 1, above: on, under: [] };
          on.under.push(own);
          line.push(own);
        }
      }
      put(row);
    }
    return rows;
  };
  const tree = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const all = patches.map((p) => ({ patch: p, rows: outline(p, joined) }));
    const total = notes.length + patches.length * 2;
    //: Set in columns at one size, then made smaller only if the page cannot hold them.
    const set = (s) => {
      const [w, h] = [W / s, H / s];
      const across = Math.max(1, Math.floor((w + 24) / 200));
      const tall = Math.floor(h / ROW);
      if (across * tall < total) return null;
      const down = Array(across).fill(0);
      const parts = [];
      for (const { patch, rows } of all) {
        for (let from = 0; from < rows.length; ) {
          const at = down.indexOf(Math.min(...down));
          const own = rows.slice(from, from + tall - 1);
          if (down[at] + own.length + 1 > tall) return null;
          parts.push({ patch, rows: own, at, top: down[at], first: !from });
          down[at] += own.length + 2;
          from += own.length;
        }
      }
      return { parts, w: Math.min(320, (w + 24) / across), across };
    };
    const s = biggest(0.02, 1.15, set);
    const { parts, w } = set(s) || { parts: [], w: 200 };
    const heads = [];
    let lines = "";
    for (const { patch, rows, at, top, first } of parts) {
      const [x, y] = [at * w * s, (top + 0.5) * ROW * s];
      heads.push({ x, y, size: 15 * s, name: patch.name, words: first ? patch.name : `${patch.name}, more`, side: "start" });
      rows.forEach((row, i) => {
        const [tx, ty] = [x + (7 + Math.min(row.depth, 4) * 15) * s, y + (i + 1) * ROW * s];
        const from = 16 * s;
        row.tile = tile(patch, row.note, tx, ty, { label: { x: tx + from, y: ty, size: 14 * s, lines: [cut(row.note.name, 14, w - 36 - Math.min(row.depth, 4) * 15)], side: "start" }, end: x + (w - 12) * s });
        const above = row.above?.tile;
        if (!above || above.y >= ty) return;
        const down = Math.round(above.x) + 0.5;
        lines += `M${down} ${row === row.above.under.at(-1) ? `${(above.y + 9 * s).toFixed(1)}V` : ""}${Math.round(ty) + 0.5}H${(tx - 9 * s).toFixed(1)}`;
      });
    }
    return done(patches, {
      r: 6.5 * s, small: true, told: true, heads, lines,
      start: s < 0.8 ? 1 / s : 1,
      hit: (x, y) => patches.flatMap((p) => p.own).find((t) => Math.abs(y - t.y) <= (ROW / 2) * s && x > t.x - 14 * s && x < t.end) || null,
    });
  };

  // --- Timeline: a lane a subject, each note at the day it was written, stacked where there were several ------------------
  const timeline = (notes, W, H) => {
    const patches = subjects(notes);
    const days = notes.map((n) => +n.at).sort((a, b) => a - b);
    const [a, b] = [days[0], Math.max(days.at(-1), days[0] + 86400000)];
    //: A busy month gets more room than a silent one, so one old note does not press the rest against the edge.
    const along = (at) => 0.55 * ((at - a) / (b - a)) + 0.45 * (d3.bisectRight(days, at) / days.length);
    const beside = W > 560 ? Math.min(168, Math.max(...patches.map((p) => blend.land.wide(p.name, 14))) + 24) : 0;
    const [head, foot] = [beside ? 10 : 24, 30];
    const set = (r) => {
      const step = r * 1.7321;
      const across = Math.max(1, Math.floor((W - beside - step) / step));
      let y = 0;
      const lanes = patches.map((p) => {
        const stacks = new Map();
        const own = p.notes.map((note) => {
          const at = Math.round(along(+note.at) * (across - 1));
          const up = stacks.get(at) || 0;
          stacks.set(at, up + 1);
          return { note, at, up };
        });
        const tall = head + r * (1.5 * (Math.max(...stacks.values()) - 1) + 2);
        y += tall + 6;
        return { p, own, base: y - 6 };
      });
      return { lanes, y, step };
    };
    const r = biggest(1, 17, (size) => set(size).y <= H - foot);
    const { lanes, y, step } = set(r);
    const gap = Math.min(26, (H - foot - y) / lanes.length);
    const heads = [];
    let lines = "";
    lanes.forEach(({ p, own, base }, i) => {
      const floor = base + gap * (i + 0.5);
      for (const o of own) tile(p, o.note, beside + step / 2 + o.at * step + (o.up % 2 ? step / 2 : 0), floor - r - o.up * 1.5 * r);
      heads.push({ x: 0, y: beside ? floor - r : floor - r * 2 - 12, size: 14, name: p.name, words: p.name, side: "start" });
      lines += `M${beside} ${(floor + 4).toFixed(1)}H${W}`;
    });
    //: The months, or the weeks of a short stretch, each where its first day falls; a name needs its own room.
    const marks = [];
    const end = y + gap * lanes.length;
    const weekly = b - a < 75 * 86400000;
    const day = new Date(new Date(a).getFullYear(), new Date(a).getMonth(), weekly ? new Date(a).getDate() - ((new Date(a).getDay() + 6) % 7) : 1);
    let month = -1;
    for (; day <= b; weekly ? day.setDate(day.getDate() + 7) : day.setMonth(day.getMonth() + 1)) {
      const x = beside + (+day <= a ? 0 : along(+day) * (W - beside - step));
      if (marks.length && x - marks.at(-1).x < 64) continue;
      if (x > W - 40) break;
      const how = weekly ? { day: "numeric", ...(day.getMonth() !== month && { month: "short" }) } : { month: "short", ...((!marks.length || !day.getMonth()) && { year: "numeric" }) };
      month = day.getMonth();
      marks.push({ x, y: end + 18, words: day.toLocaleDateString(undefined, how) });
      if (marks.length > 1) lines += `M${Math.round(x - 6) + 0.5} 0V${end.toFixed(1)}`;
    }
    return done(patches, { r, heads, lines, marks });
  };

  // --- Radial: the most joined in the middle (or the newest), a slice a subject ------------------------------------------
  const radial = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const newest = $("graph-orbits")?.value === "age";
    const total = notes.length;
    //: Whole rings, each with its share; then the turn is dealt out, so a subject is a slice of all of them.
    const rings = [];
    for (let held = 0; held < total; ) {
      const out = 2.3 + rings.length * 1.86;
      const room = Math.floor((TAU * out) / 1.9);
      rings.push({ out, room });
      held += room;
    }
    const all = rings.reduce((sum, ring) => sum + ring.room, 0);
    let owed = total;
    rings.forEach((ring, i) => {
      ring.own = i === rings.length - 1 ? owed : Math.min(owed, Math.round((ring.room / all) * total));
      owed -= ring.own;
    });
    const spots = rings.flatMap(({ out, own }) => Array.from({ length: own }, (_, i) => ({ out, at: ((i + 0.5) / own) * TAU }))).sort((a, b) => a.at - b.at || a.out - b.out);
    const names = W > 560 ? 120 : 0;
    const r = Math.min(26, Math.min(W / 2 - names, H / 2 - 28) / (rings.at(-1).out + 1));
    const far = (rings.at(-1).out + 1) * r;
    const [cx, cy] = [W / 2, H / 2];
    let from = 0;
    for (const p of patches) {
      const own = spots.slice(from, (from += p.notes.length)).sort((a, b) => a.out - b.out || a.at - b.at);
      const queue = [...p.notes].sort((a, b) => (newest ? 0 : (joined.get(b.id)?.size || 0) - (joined.get(a.id)?.size || 0)) || b.at - a.at);
      const turns = own.map((s) => s.at);
      p.mid = (Math.min(...turns) + Math.max(...turns)) / 2 - Math.PI / 2;
      own.forEach((s, i) => tile(p, queue[i], cx + Math.sin(s.at) * s.out * r, cy - Math.cos(s.at) * s.out * r));
    }
    const heads = patches.map((p) => {
      const { mid } = p;
      const right = Math.cos(mid) >= 0;
      return { x: cx + Math.cos(mid) * (far + 14), y: cy + Math.sin(mid) * (far + 14), size: 14, name: p.name, words: p.name, side: right ? "start" : "end" };
    });
    //: Down each side the names keep a line's height between them.
    for (const side of ["start", "end"]) {
      const own = heads.filter((h) => h.side === side).sort((a, b) => a.y - b.y);
      own.forEach((h, i) => i && (h.y = Math.max(h.y, own[i - 1].y + 19)));
      const over = own.length ? own.at(-1).y - (H - 8) : 0;
      if (over > 0) [...own].reverse().forEach((h, i, up) => (h.y = Math.min(h.y - (i ? 0 : over), i ? up[i - 1].y - 19 : Infinity)));
    }
    return done(patches, { r, heads: names ? heads : [] });
  };

  // --- Arc: every note on one line, and every link a bridge over it ------------------------------------------------------
  const arc = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const pitch = Math.min(34, W / (notes.length + patches.length * 1.4));
    const r = pitch / 1.7321;
    const base = Math.round(H * 0.8);
    let x = (W - pitch * (notes.length + (patches.length - 1) * 1.4)) / 2 + pitch / 2;
    const seat = new Map();
    const heads = [];
    const ends = [];
    let lines = "";
    for (const p of patches) {
      const first = x;
      for (const n of p.notes) seat.set(n.id, tile(p, n, x, base)), (x += pitch);
      const mid = (first + x - pitch) / 2;
      x += pitch * 1.4;
      const half = blend.land.wide(p.name, 14) / 2;
      const at = Math.max(half, Math.min(W - half, mid));
      let row = 0;
      while (ends[row] > at - half - 14) row += 1;
      ends[row] = at + half;
      const y = base + r + 22 + row * 20;
      heads.push({ x: at, y, size: 14, name: p.name, words: p.name, side: "middle" });
      if (row) lines += `M${mid.toFixed(1)} ${(base + r + 5).toFixed(1)}V${(y - 11).toFixed(1)}`;
    }
    const lift = Math.min(1, (base - r - 10) / (W / 2));
    const curve = (a, b, k = 1) => {
      const [from, to] = a.x < b.x ? [a, b] : [b, a];
      const half = (to.x - from.x) / 2;
      const top = from.y - r * k;
      return `M${from.x.toFixed(1)} ${top.toFixed(1)}A${half.toFixed(1)} ${(half * lift).toFixed(1)} 0 0 1 ${to.x.toFixed(1)} ${top.toFixed(1)}`;
    };
    let bridges = "";
    for (const [id, to] of joined) for (const other of to) if (id < other && seat.has(id) && seat.has(other)) bridges += curve(seat.get(id), seat.get(other));
    return done(patches, {
      r, heads, lines, bridges, curve, small: true,
      hit: (px, py) => (py < base - 26 || py > base + 18 ? null : [...seat.values()].reduce((a, b) => (Math.abs(b.x - px) < Math.abs(a.x - px) ? b : a), seat.values().next().value)),
    });
  };

  // --- Treemap: the page shared out, more of it to a note more is joined to -----------------------------------------------
  const WIDE = 1.75;
  const box = (x0, y0, x1, y1) => [(x0 + x1) / 2, y0, x1, y0, x1, y1, (x0 + x1) / 2, y1, x0, y1, x0, y0];
  const treemap = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const root = d3.hierarchy({ children: patches.map((p) => ({ patch: p, children: p.notes.map((note) => ({ note, patch: p })) })) })
      .sum((d) => (d.note ? 1 + (joined.get(d.note.id)?.size || 0) * 0.35 : 0)).sort((a, b) => b.value - a.value);
    //: Laid out on a narrower page and drawn out to this one, so the boxes come wide, as the names in them are.
    d3.treemap().size([(W + 12) / WIDE, H + 12]).tile(d3.treemapSquarify.ratio(1)).paddingTop((d) => (d.depth === 1 ? 24 : 0)).paddingRight((d) => (d.depth === 1 ? 10 / WIDE : 0)).paddingBottom((d) => (d.depth === 1 ? 10 : 0))(root);
    root.each((d) => ((d.x0 *= WIDE), (d.x1 = d.x1 * WIDE - 2), (d.y1 -= 2)));
    const heads = [];
    const frames = [];
    for (const one of root.children || []) {
      const { patch } = one.data;
      frames.push({ patch, x0: one.x0, y0: one.y0 + 24, x1: one.x1 - 8, y1: one.y1 - 8 });
      if (blend.land.wide(patch.name, 14) <= one.x1 - one.x0) heads.push({ x: one.x0, y: one.y0 + 11, size: 14, name: patch.name, words: patch.name, side: "start" });
      for (const { data, x0, y0, x1, y1 } of one.children) {
        const label = { x: x0 + 8, side: "start" };
        for (const size of [14, 12, 10, 8, 6.5, 5, 4, 3, 2]) {
          if (label.lines) break;
          const pad = Math.min(8, size * 0.6);
          const most = Math.floor((y1 - y0 - pad * 1.5) / (size * 1.3));
          label.lines = most > 0 && wrap(data.note.name, size, x1 - x0 - pad * 2, most);
          Object.assign(label, { size, x: x0 + pad, y: y0 + pad + size * 0.55, top: true });
        }
        tile(patch, data.note, (x0 + x1) / 2, (y0 + y1) / 2, { points: box(x0, y0, x1, y1), box: [x0, y0, x1, y1], label: label.lines ? label : null });
      }
    }
    return done(patches, {
      r: Math.min(20, Math.sqrt((W * H) / Math.max(1, notes.length)) / 3), told: true, heads, frames,
      hit: (x, y) => patches.flatMap((p) => p.own).find(({ box: [x0, y0, x1, y1] }) => x >= x0 && x <= x1 && y >= y0 && y <= y1) || null,
    });
  };

  // --- Tessellation: each subject a frame, its notes the pieces that fill it, larger for a note more is joined to ---------
  const pieces = (seeds, x0, y0, x1, y1) => {
    let own = seeds;
    let cells = null;
    //: Each seed goes to the middle of its own piece, a few times over: the pieces come out even, and none is a splinter.
    for (let i = 0; i < 24; i++) {
      const v = d3.Delaunay.from(own).voronoi([x0, y0, x1, y1]);
      cells = own.map((_, n) => (v.cellPolygon(n) || [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]).slice(0, -1));
      own = own.map(([x, y], n) => { const [cx, cy] = d3.polygonCentroid(cells[n]); return [x + (cx - x) * 0.8 || x, y + (cy - y) * 0.8 || y]; });
    }
    return cells;
  };
  const SIZES = [14, 12, 11, 8, 6.5, 5, 4, 3, 2];
  const NUDGES = [[0, 0], [0, -7], [0, 7], [-7, 0], [7, 0], [0, -14], [0, 14], [-14, 0], [14, 0]];
  const tessellation = (notes, W, H, { joined }) => {
    const page = treemap(notes, W, H, { joined });
    page.frames.forEach(({ patch, x0, y0, x1, y1 }) => {
      const was = patch.own.splice(0);
      const spread = (i) => ((i * 0.618) % 1) - 0.5; // set off the grid, always the same way
      const seeds = was.map((t, i) => [t.x + spread(i + 1) * (t.box[2] - t.box[0]) * 0.7, t.y + spread(i * 2 + 2) * (t.box[3] - t.box[1]) * 0.7]);
      pieces(seeds, x0, y0, x1, y1).forEach((poly, i) => {
        const cell = gcTess.inset(poly, 1);
        const own = cell.length > 2 ? cell : poly;
        const [cx, cy] = d3.polygonCentroid(own);
        const at = notes.length < 300 ? NUDGES : [[0, 0]];
        const fits = (size, short) => at.reduce((found, [dx, dy]) => found || within(own, was[i].note.name, size, cx + dx, cy + dy, short), null);
        const label = SIZES.reduce((found, size) => found || fits(size) || (size === 11 ? fits(size, true) : null), null);
        tile(patch, was[i].note, cx, cy, { points: own.flat(), poly: own, label });
      });
    });
    const tiles = page.patches.flatMap((p) => p.own);
    return { ...page, tiles, hit: (x, y) => tiles.find((t) => d3.polygonContains(t.poly, [x, y])) || null };
  };
  //: A name set in the middle of a piece, every line inside its edges, or nothing.
  const within = (poly, name, size, cx, cy, short) => {
    const tall = size * 1.3;
    const reach = (y) => {
      const xs = poly.flatMap(([ax, ay], i) => {
        const [bx, by] = poly[(i + 1) % poly.length];
        return ay <= y !== by <= y ? [ax + ((y - ay) / (by - ay)) * (bx - ax)] : [];
      });
      return xs.length > 1 ? Math.min(cx - Math.min(...xs), Math.max(...xs) - cx) : 0;
    };
    for (let rows = short ? 3 : 1; rows < 5; rows++) {
      const at = (i) => cy + (i - (rows - 1) / 2) * tall;
      const room = Array.from({ length: rows }, (_, i) => 2 * (Math.min(reach(at(i) - size * 0.6), reach(at(i) + size * 0.6)) - size * 0.4));
      const lines = wrap(name, size, room, rows, short);
      if (lines && lines.length === rows) return { x: cx, y: cy - ((lines.length - 1) / 2) * tall, size, lines, side: "middle" };
    }
    return null;
  };

  // --- Subway: a line a subject, a stop a note, a white stop where another line can be reached ---------------------------
  const subway = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const of = new Map(patches.flatMap((p) => p.notes.map((n) => [n.id, p])));
    const [PITCH, HEAD, TALL, GAP] = [38, 34, 128, 44];
    const set = (s, any) => {
      const most = Math.floor((W / s - 60) / PITCH);
      if (most < 3) return null;
      const rows = [];
      for (const p of patches) for (let from = 0; from < p.notes.length; from += most) {
        const own = p.notes.slice(from, from + most);
        const long = own.length * PITCH + GAP;
        const row = rows.find((r) => r.long + long <= W / s - 20) || rows[rows.push({ long: 0, lines: [] }) - 1];
        row.lines.push({ p, own, x: row.long, more: from > 0, on: from + most < p.notes.length });
        row.long += long;
      }
      return any || rows.length * TALL * s <= H ? rows : null;
    };
    const small = W < 560;
    //: A phone's lines are as long as the phone is wide, and there are as many as that takes.
    const lines_ = small && set(1, true);
    const s = small ? Math.min(1, H / (lines_.length * TALL)) : biggest(0.02, 1.1, set);
    const rows = (small ? lines_ : set(s)) || [];
    const x0 = small ? (W - W * s) / 2 : 0;
    const right = small ? x0 + W * s : W;
    const tall = Math.min(150 * s, H / Math.max(1, rows.length));
    const heads = [];
    const strokes = [];
    rows.forEach(({ lines }, i) => {
      const y = i * tall + HEAD * s;
      for (const { p, own, x, more, on } of lines) {
        const at = (n) => x0 + (x + 8 + n * PITCH) * s;
        heads.push({ x: x0 + x * s, y: y - 22 * s, size: 14 * s, name: p.name, words: more ? `${p.name}, on` : p.name, side: "start" });
        strokes.push({ name: p.name, width: 6 * s, d: `M${(more ? at(0) - 8 * s : at(0)).toFixed(1)} ${y.toFixed(1)}H${(on ? right : at(own.length - 1)).toFixed(1)}` });
        own.forEach((note, n) => tile(p, note, at(n), y, {
          change: [...(joined.get(note.id) || [])].some((id) => of.has(id) && of.get(id) !== p),
          label: { x: at(n) - 2 * s, y: y + 19 * s, size: 13 * s, lines: [cut(note.name, 13, 116)], side: "start", turn: 42 },
        }));
      }
    });
    const tiles = patches.flatMap((p) => p.own);
    const [cos, sin] = [Math.cos(0.733), Math.sin(0.733)];
    return done(patches, {
      r: 8.5 * s, small: true, told: true, heads, strokes, x0, start: s < 0.75 ? 1 / s : 1,
      //: A stop, or anywhere along its name.
      hit: (x, y) => tiles.find((t) => {
        const [dx, dy] = [x - t.x, y - t.y];
        const [along, off] = [dx * cos + dy * sin, dy * cos - dx * sin];
        return Math.hypot(dx, dy) < 16 * s || (along > 0 && along < 136 * s && Math.abs(off - 4 * s) < 11 * s);
      }) || null,
    });
  };

  // --- Matrix: every note a row and a column, a square where two are joined ----------------------------------------------
  const matrix = (notes, W, H, { joined }) => {
    const patches = subjects(notes);
    const beside = W > 560 ? Math.max(...patches.map((p) => blend.land.wide(p.name, 14))) + 24 : 0;
    const gap = 3;
    const step = Math.min(30, (Math.min(W - beside, H) - gap * (patches.length - 1)) / notes.length);
    const size = step * notes.length + gap * (patches.length - 1);
    const left = Math.max(beside, (W - size) / 2);
    const top = Math.max(0, (H - size) / 2);
    const seat = new Map();
    const heads = [];
    const grounds = [];
    const square = (x, y, half) => `M${(x - half).toFixed(1)} ${(y - half).toFixed(1)}h${(half * 2).toFixed(1)}v${(half * 2).toFixed(1)}h${(-half * 2).toFixed(1)}Z`;
    let at = 0;
    for (const p of patches) {
      const long = step * p.notes.length;
      grounds.push({ name: p.name, d: square(left + at + long / 2, top + at + long / 2, long / 2) });
      heads.push({ x: left - 14, y: top + at + Math.min(long / 2, 40), size: 14, name: p.name, words: p.name, side: "end" });
      p.notes.forEach((note, i) => {
        const v = at + (i + 0.5) * step;
        const [x, y, h] = [left + v, top + v, step * 0.42];
        seat.set(note.id, tile(p, note, x, y, { points: box(x - h, y - h, x + h, y + h), label: { x: left + v + step * 0.7, y, size: step * 0.8, lines: [note.name], side: "start" } }));
      });
      at += long + gap;
    }
    heads.forEach((h, i) => i && (h.y = Math.max(h.y, heads[i - 1].y + 19)));
    const cells = new Map(patches.map((p) => [p.name, ""]));
    let across = "";
    for (const [id, to] of joined) for (const other of to) {
      const [a, b] = [seat.get(id), seat.get(other)];
      if (!a || !b) continue;
      if (a.patch === b.patch) cells.set(a.patch.name, cells.get(a.patch.name) + square(b.x, a.y, step * 0.42));
      else across += square(b.x, a.y, step * 0.42);
    }
    const tiles = [...seat.values()];
    return done(patches, {
      r: Math.max(step * 0.5, 3), small: true, told: true, square: true, heads: beside ? heads : [], grounds,
      cells: [...cells].map(([name, d]) => ({ name, d })).concat({ d: across }),
      //: How it is read: along the row of one, down the column of the other.
      curve: (a, b) => `M${a.x.toFixed(1)} ${a.y.toFixed(1)}H${b.x.toFixed(1)}V${b.y.toFixed(1)}`,
      hit: (x, y) => (x < left || x > left + size ? null : tiles.find((t) => Math.abs(t.y - y) <= step / 2) || null),
    });
  };

  // --- Map of meaning: the same ground laid by what the notes say, a tile beside the ones most like it --------------------
  const map = (notes, W, H) => {
    if (!graphLate.projection || Date.now() - graphLate.projection.at > 60000) graphLate.layoutMap([], W, H);
    const { points, clusters } = graphLate.projection;
    const patches = subjects(notes);
    const known = notes.filter((n) => points.has(n.id));
    const rest = notes.filter((n) => !points.has(n.id));
    if (!known.length) return blend.land(notes, W, H, { most: 3000, small: 5 });
    const under = rest.length ? 64 : 0;
    const r = Math.min(30, Math.sqrt((W * (H - under)) / (known.length * 2.6 * 2.1)));
    const [w, h] = [r * 1.7321, r * 1.5];
    const [cols, rows] = [Math.floor(W / w - 0.5), Math.floor((H - under - r * 2) / h) + 1];
    const spot = (c, i) => [(c + 0.5 + (i % 2 ? 0.5 : 0)) * w + (W - (cols + 0.5) * w) / 2, r + i * h];
    //: By rank as much as by place, so a crowd spreads and a stray does not leave the page empty.
    const ranked = (key) => new Map([...known].sort((a, b) => points.get(a.id)[key] - points.get(b.id)[key]).map((n, i) => [n.id, (i + 0.5) / known.length]));
    const [rx, ry] = [ranked("x"), ranked("y")];
    const free = [];
    for (let i = 0; i < rows; i++) for (let c = 0; c < cols; c++) free.push([c, i, ...spot(c, i)]);
    const want = known.map((n) => {
      const p = points.get(n.id);
      return { n, x: W * (0.08 + 0.84 * (0.45 * p.x + 0.55 * rx.get(n.id))), y: (H - under) * (0.08 + 0.84 * (0.45 * p.y + 0.55 * ry.get(n.id))) };
    });
    want.sort((a, b) => Math.hypot(a.x - W / 2, a.y - H / 2) - Math.hypot(b.x - W / 2, b.y - H / 2));
    const of = new Map(patches.flatMap((p) => p.notes.map((n) => [n.id, p])));
    const seat = new Map();
    for (const one of want) {
      let best = 0;
      let least = Infinity;
      free.forEach(([, , x, y], i) => { const d = (x - one.x) ** 2 + (y - one.y) ** 2; if (d < least) (least = d), (best = i); });
      const [[, , x, y]] = free.splice(best, 1);
      seat.set(one.n.id, tile(of.get(one.n.id), one.n, x, y));
    }
    rest.forEach((n, i) => tile(of.get(n.id), n, r + (i % Math.floor(W / w)) * w, H - r));
    //: What each part is about, said over the middle of it.
    const heads = [];
    for (const group of [...clusters].sort((a, b) => b.ids.length - a.ids.length)) {
      const own = group.ids.map((id) => seat.get(id)).filter(Boolean);
      if (own.length < 3 || heads.length > 9) continue;
      const half = blend.land.wide(group.label, 14) / 2 + 6;
      const x = Math.max(half, Math.min(W - half, d3.median(own, (t) => t.x)));
      const y = d3.median(own, (t) => t.y);
      if (!heads.some((o) => Math.abs(o.y - y) < 24 && Math.abs(o.x - x) < half + o.half)) heads.push({ x, y, half, size: 14, words: group.label, side: "middle" });
    }
    if (rest.length) heads.push({ x: 0, y: H - r * 2 - 14, size: 14, words: "Not placed yet", side: "start" });
    return done(patches, { r, heads, over: true });
  };

  const says = {
    land: () => "Every note where its subject is.",
    force: () => "Pulled together by their links.",
    tree: () => "Each note under the one it is joined to.",
    timeline: () => "Left to right, the day each was written.",
    radial: () => ($("graph-orbits")?.value === "age" ? "Nearer the middle, the newer." : "Nearer the middle, the more it is joined."),
    arc: () => "Every link, a bridge between two notes.",
    treemap: () => "More room for a note more is joined to.",
    tessellation: () => "Every note a piece of its subject.",
    subway: () => "Each subject a line, its oldest note first. A white stop is joined to another line.",
    matrix: () => "Every note a row and a column, a square where two are joined.",
    map: () => (graphLate.projection?.source === "words" ? "Notes that share words sit together. The search model, in Settings, places them by meaning." : "Notes that mean alike sit together."),
  };
  blend.ways = { says, tree, timeline, radial, arc, treemap: scroll(treemap), tessellation: scroll(tessellation), subway, matrix, map };
})();
