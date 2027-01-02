// **One land**: a tile a note, a patch a subject. The Dashboard and the Graph draw the same cells with this file, so a
// subject lies in the same place wherever you meet it (design/blend/system.md, the land). Loaded beside blend.js.

//: Where every tile stands, in cells: subjects set round the first of them, oldest first, so a new note adds a tile at
//: the edge of its patch and nothing else has to move. The size comes last, from the room there is.
blend.land = (notes, W, H, { hero = null, most = blend.land.is.tiles, small = blend.land.is.small } = {}) => {
  const per = Math.max(1, Math.ceil(notes.length / most));
  const groups = new Map();
  for (const n of notes) groups.has(n.subject) ? groups.get(n.subject).push(n) : groups.set(n.subject, [n]);
  const patches = [...groups].map(([name, all]) => ({ name, notes: all, need: Math.ceil(all.length / per), own: [], edge: new Set() }));
  const flat = Math.max(0.72, Math.min(1.5, W / Math.max(1, H)));
  blend.land.seat(patches, Math.sqrt(flat));
  const cells = blend.land.grow(patches);
  const tiles = [];
  for (const p of patches) {
    p.own.forEach((c, i) => {
      //: Read from the newest back, so with several to a tile the last tile is whole and the first takes what is left.
      const end = p.notes.length - (p.own.length - 1 - i) * per;
      const own = p.notes.slice(Math.max(0, end - per), end);
      Object.assign(c, { notes: own, note: own.at(-1), patch: p, hero: own.some((n) => n.id === hero) });
      tiles.push(c);
    });
  }
  const xs = tiles.map((c) => c.x);
  const ys = tiles.map((c) => c.y);
  const [x0, x1, y0, y1] = tiles.length ? [Math.min(...xs) - 0.87, Math.max(...xs) + 0.87, Math.min(...ys) - 1, Math.max(...ys) + 1] : [0, 1, 0, 1];
  const r = Math.max(small, Math.min(blend.land.is.large, W / (x1 - x0), H / (y1 - y0), Math.max(26, Math.min(W, H) / 13)));
  const left = (W - (x1 - x0) * r) / 2 - x0 * r;
  const top = (H - (y1 - y0) * r) / 2 - y0 * r;
  for (const c of tiles) (c.x = c.x * r + left), (c.y = c.y * r + top);
  return { r, per, tiles, patches, at: (x, y) => cells.get(blend.land.key((x - left) / r, (y - top) / r)) };
};
//: A tile stands for one note until there are more notes than tiles a finger can find; then each stands for a few.
blend.land.is = { tiles: 150, small: 9, large: 46, name: 17 };
//: The cell under a point, in units of one tile's radius: the nearest of the two rows it can be in.
blend.land.key = (x, y) => {
  let best = "";
  let near = Infinity;
  for (const k of [Math.floor(y / 1.5), Math.ceil(y / 1.5)]) {
    const q = Math.round(x / 1.7321 - (k & 1 ? 0.5 : 0));
    const d = (x - (q + (k & 1 ? 0.5 : 0)) * 1.7321) ** 2 + (y - k * 1.5) ** 2;
    if (d < near) (near = d), (best = `${q},${k}`);
  }
  return best;
};
//: Each patch is a circle as big as its notes; each takes the free place nearest the middle, touching what is there.
blend.land.seat = (patches, wide) => {
  const down = [];
  for (const p of patches) {
    p.size = Math.sqrt(p.need) * 0.53 + 0.12;
    let best = down.length ? null : { x: 0, y: 0, far: 0 };
    for (const o of down) {
      for (let turn = 0; turn < 24; turn++) {
        const x = o.x + Math.cos(turn * 0.2618) * (o.size + p.size);
        const y = o.y + Math.sin(turn * 0.2618) * (o.size + p.size);
        if (down.some((d) => Math.hypot(d.x - x, d.y - y) < (d.size + p.size) * 0.97)) continue;
        const far = Math.hypot(x / wide, y * wide);
        if (!best || far < best.far) best = { x, y, far };
      }
    }
    Object.assign(p, { x: best.x, y: best.y });
    down.push(p);
  }
};
blend.land.ways = (k) => (k & 1 ? [[1, 0], [1, 1], [0, 1], [-1, 0], [0, -1], [1, -1]] : [[1, 0], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1]]);
//: The patch furthest behind its share takes the next cell, always one that touches its own, so every patch is one piece.
blend.land.grow = (patches) => {
  const cells = new Map();
  const cell = (q, k) => ({ q, k, x: (q + (k & 1 ? 0.5 : 0)) * 1.7321, y: k * 1.5 });
  const cost = (p, c) => Math.hypot(c.x / 1.7321 - p.x, c.y / 1.7321 - p.y) + 0.14 * Math.hypot(c.x, c.y) + 0.3 * Math.abs(Math.sin(c.q * 12.9 + c.k * 7.7));
  const nearest = (p) => {
    let best = null;
    let low = Infinity;
    for (const key of p.edge) {
      if (cells.has(key)) { p.edge.delete(key); continue; }
      const c = cell(...key.split(",").map(Number));
      const d = cost(p, c);
      if (d < low) (low = d), (best = c);
    }
    return best;
  };
  //: A patch walled in by the others goes on from the nearest open cell, wherever that is: no note is left without a tile.
  const jump = (p) => {
    for (const c of cells.values()) for (const [dq, dk] of blend.land.ways(c.k)) p.edge.add(`${c.q + dq},${c.k + dk}`);
    if (!cells.size) p.edge.add("0,0");
    return nearest(p);
  };
  for (const p of patches) p.edge.add(blend.land.key(p.x * 1.7321, p.y * 1.7321));
  let open = [...patches];
  while (open.length) {
    const p = open.reduce((a, b) => (b.own.length / b.need < a.own.length / a.need ? b : a));
    const c = nearest(p) || jump(p);
    cells.set(`${c.q},${c.k}`, c);
    p.own.push(c);
    for (const [dq, dk] of blend.land.ways(c.k)) p.edge.add(`${c.q + dq},${c.k + dk}`);
    if (p.own.length === p.need) open = open.filter((x) => x !== p);
  }
  return cells;
};

// --- Names ---------------------------------------------------------------------------------------------------------------
//: **A name lies whole on its own subject's tiles**, clear of dots and lines; else beside its patch, on open ground; else it
//: waits for the pointer. It never crosses into another subject, which is how two names used to run into each other.
blend.land.wide = (words, size) => {
  const pen = (blend.land.pen ||= document.createElement("canvas").getContext("2d"));
  pen.font = `600 ${size}px Lexend, sans-serif`;
  return pen.measureText(words).width;
};
blend.land.forms = (name, size) => {
  const words = name.split(" ");
  const forms = [[name]];
  const cuts = words.slice(1).map((_, i) => [words.slice(0, i + 1).join(" "), words.slice(i + 1).join(" ")]);
  const wide = (lines) => Math.max(...lines.map((l) => blend.land.wide(l, size)));
  if (cuts.length) forms.push(cuts.reduce((a, b) => (wide(b) < wide(a) ? b : a)));
  return forms.map((lines) => ({ lines, hw: wide(lines) / 2 + 3, hh: size * (lines.length > 1 ? 1.02 : 0.42) }));
};
blend.land.names = (land, { W, H, size = blend.land.is.name, clear = [] }) => {
  const { r, tiles, patches, at } = land;
  const put = [];
  const step = r * 1.7321;
  const taken = (x, y, f) => clear.some((c) => Math.abs(c.x - x) < f.hw + c.r && Math.abs(c.y - y) < f.hh + c.r) || put.some((n) => Math.abs(n.x - x) < n.hw + f.hw + 8 && Math.abs(n.y - y) < n.hh + f.hh + 4);
  const all = (x, y, f, test) => {
    for (let i = 0; i <= 8; i++) for (const j of [-1, 0, 1]) if (!test(at(x - f.hw + (f.hw * i) / 4, y + j * f.hh))) return false;
    return true;
  };
  const inside = (p, f, mid) => {
    let best = null;
    for (const c of p.own) {
      for (let i = -4; i <= 4; i++) {
        for (let j = -2; j <= 2; j++) {
          const x = c.x + (i * step) / 8;
          const y = c.y + (j * r) / 4;
          const v = Math.hypot(x - mid.x, y - mid.y);
          if ((best && v >= best.v) || taken(x, y, f) || !all(x, y, f, (o) => o?.patch === p && !o.hero)) continue;
          best = { x, y, v, ...f };
        }
      }
    }
    return best;
  };
  //: Beside its patch, nearer to it than to any other, and inside the picture.
  const outside = (p, f) => {
    let best = null;
    for (const c of p.own) {
      for (let turn = 0; turn < 24; turn++) {
        for (const gap of [2, 10, 22]) {
          const x = c.x + Math.cos(turn * 0.2618) * (step / 2 + 4 + gap + f.hw);
          const y = c.y + Math.sin(turn * 0.2618) * (r + 3 + gap + f.hh);
          if (x < f.hw || x > W - f.hw || y < f.hh + 2 || y > H - f.hh - 2 || taken(x, y, f) || !all(x, y, { hw: f.hw + 4, hh: f.hh + 3 }, (o) => !o)) continue;
          const reach = (t) => Math.hypot(Math.max(0, Math.abs(t.x - x) - f.hw), Math.max(0, Math.abs(t.y - y) - f.hh));
          const v = reach(c);
          if ((best && v >= best.v) || tiles.some((t) => t.patch !== p && reach(t) < v + 6)) continue;
          best = { x, y, v, ...f, out: true };
        }
      }
    }
    return best;
  };
  for (const p of [...patches].sort((a, b) => b.own.length - a.own.length)) {
    const forms = blend.land.forms(p.name, size);
    const mid = { x: p.own.reduce((a, t) => a + t.x, 0) / p.own.length, y: p.own.reduce((a, t) => a + t.y, 0) / p.own.length };
    let spot = null;
    for (const f of forms) spot ||= inside(p, f, mid);
    for (const f of [...forms].reverse()) spot ||= outside(p, f);
    if (spot) put.push({ ...spot, name: p.name, size });
  }
  return put;
};

// --- Drawing -------------------------------------------------------------------------------------------------------------
blend.land.hex = (x, y, size) => [0, 1, 2, 3, 4, 5].map((i) => `${(x + size * Math.sin((i * Math.PI) / 3)).toFixed(1)},${(y - size * Math.cos((i * Math.PI) / 3)).toFixed(1)}`).join(" ");
//: One group a subject, so its colour is said once and its steps come from the style sheet; then the borders between
//: subjects, wider than the gap inside one, so the shapes hold with no colour at all.
blend.land.draw = (svg, land, now = Date.now()) => {
  const { r, patches } = land;
  let borders = "";
  for (const p of patches) {
    const group = blend.svg("g", { class: "blend-subject" }, svg);
    group.style.setProperty("--subject", categoryDotColour(p.name));
    for (const t of p.own) {
      const days = (now - t.note.at) / 86400000;
      const age = days < 3 ? "new" : days < 15 ? "mid" : "old";
      t.shape = blend.svg("polygon", { points: t.points?.join(" ") || blend.land.hex(t.x, t.y, r - 1.2), class: `blend-tile is-${age}` }, group);
      if (!land.at) continue;
      blend.land.ways(t.k).forEach(([dq, dk], i) => {
        const other = i < 3 && land.at(t.x + (dq + (dk ? (t.k & 1 ? -0.5 : 0.5) : 0)) * r * 1.7321, t.y + dk * r * 1.5);
        if (!other || other.patch === p) return;
        const end = (a) => `${(t.x + r * Math.cos(a)).toFixed(1)} ${(t.y + r * Math.sin(a)).toFixed(1)}`;
        borders += `M${end((Math.PI / 3) * i - Math.PI / 6)}L${end((Math.PI / 3) * i + Math.PI / 6)}`;
      });
    }
  }
  if (borders) blend.svg("path", { class: "blend-borders", d: borders, "stroke-width": r > 26 ? 6 : 4.6 }, svg);
  //: The note the sentence is about stands out by its edge, which no colour can hide.
  const hero = land.tiles.find((t) => t.hero);
  if (hero) blend.svg("polygon", { points: blend.land.hex(hero.x, hero.y, r - 1.2), class: "blend-hero" }, svg);
};
//: A notebook with nothing in it: the land as it waits, in outline, and the one tile your first note takes.
blend.land.bare = (W, H, write) => {
  const rings = 4;
  const r = Math.max(8, Math.min(34, W / ((2 * rings + 1) * 1.7321), H / (3 * rings + 2)));
  const svg = blend.svg("svg", { class: "blend-bare", viewBox: `0 0 ${W} ${H}`, width: W, height: H, "aria-hidden": "true" });
  for (let k = -rings; k <= rings; k += 1) {
    for (let q = Math.max(-rings, -k - rings); q <= Math.min(rings, rings - k); q += 1) {
      const far = Math.max(Math.abs(q), Math.abs(k), Math.abs(q + k));
      const [x, y] = [W / 2 + (q + k / 2) * 1.7321 * r, H / 2 + k * 1.5 * r];
      const tile = blend.svg("polygon", { points: blend.land.hex(x, y, r - 1.2), class: far ? `is-${far}` : "is-first" }, svg);
      if (!far) tile.addEventListener("click", write), blend.svg("path", { d: `M${x - r / 3} ${y}h${(2 * r) / 3}M${x} ${y - r / 3}v${(2 * r) / 3}` }, svg);
    }
  }
  return svg;
};
blend.land.write = (svg, names, open) => {
  for (const n of names) {
    const word = blend.svg("text", { class: "blend-patch-name", "font-size": n.size }, svg);
    word.dataset.subject = n.name;
    n.lines.forEach((line, i) => (blend.svg("tspan", { x: n.x.toFixed(1), y: (n.y + n.size * 0.35 + (n.lines.length > 1 ? (i - 0.5) * n.size * 1.18 : 0)).toFixed(1) }, word).textContent = line));
    word.addEventListener("click", () => open(n.name));
  }
};
//: A line from one note to another, bowed a little so that two in a row stay two.
blend.land.curve = (a, b) => `M${a.x.toFixed(1)} ${a.y.toFixed(1)}Q${((a.x + b.x) / 2).toFixed(1)} ${((a.y + b.y) / 2 - Math.hypot(a.x - b.x, a.y - b.y) * 0.12).toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
//: The notes a note is joined to, either way round.
blend.land.joined = (note, notes) => [...new Set([...note.to, ...notes.filter((n) => n.to.includes(note.id)).map((n) => n.id)])];

//: **Many counts over time are tiles too** (the owner, 2026-12-27: "i dont like the thin line graphs"): a day a tile, in
//: weeks as on a calendar, the stronger the more, with its number on it. Hours and months stand twelve to a row. A few
//: counts keep their bars, which are wide then. ask-chart.js asks for this, and its pointer, keys and press work on it.
blend.land.counts = (chart, width, says) => {
  const { by, rows, title } = chart;
  const few = { day: 10, week: 18, month: 16, hour: 12 }[by];
  if (!few || !["bar", "line", "area"].includes(chart.kind) || rows.length <= few || rows.length > 120) return null;
  if (rows.some((row) => !Number.isInteger(row.value) || row.value < 0 || row.value2 != null || row.text)) return null;
  const [LEFT, GAP, coarse] = [52, 4, matchMedia("(pointer: coarse)").matches];
  const across = by === "day" ? 7 : width - LEFT < 12 * 34 ? 6 : 12;
  const at = (label) => new Date(by === "hour" ? 2026 : +label.slice(0, 4), by === "hour" ? 0 : label.slice(5, 7) - 1, by === "hour" ? 1 : +(label.slice(8, 10) || 1), by === "hour" ? parseInt(label, 10) : 12);
  const dates = rows.map((row) => at(row.label));
  const skip = { day: (dates[0].getDay() + 6) % 7, month: dates[0].getMonth() % across, hour: dates[0].getHours() % across }[by] || 0;
  const place = dates.map((d, i) => skip + (by === "day" ? blend.dayGap(dates[0], d) : i));
  const w = Math.min(64, (width - LEFT + GAP) / across - GAP);
  const h = coarse ? 44 : 32;
  const said = { day: { weekday: "narrow" }, month: { month: w < 34 ? "narrow" : "short" } }[by];
  const heads = said && (by === "day" || across === 12);
  const top = heads ? 22 : 0;
  const line = (d) => (by === "hour" ? d.toLocaleTimeString([], { hour: "numeric", ...clockOptions() }) : d.toLocaleDateString(undefined, by === "month" ? { month: "short", year: "2-digit" } : { day: "numeric", month: "short" }));
  const most = Math.max(1, ...rows.map((row) => row.value));
  const high = top + (Math.floor(place.at(-1) / across) + 1) * (h + GAP) - GAP;
  const svg = blend.svg("svg", { viewBox: `0 0 ${width} ${high}`, class: "ask-chart-svg blend-counts", role: "group", "aria-label": `${title || "Chart"}, a tile for each ${by}` });
  svg.dataset.row = across;
  const word = (x, y, text, name, home = svg) => (blend.svg("text", { x, y, class: name }, home).textContent = text);
  if (heads) for (let i = 0; i < across; i += 1) word(LEFT + i * (w + GAP) + w / 2, 12, (by === "day" ? new Date(2026, 5, 1 + i) : new Date(2026, i, 1)).toLocaleDateString(undefined, said), "blend-counts-head");
  let row = -1;
  place.forEach((slot, i) => {
    const [x, y, { value }] = [LEFT + (slot % across) * (w + GAP), top + Math.floor(slot / across) * (h + GAP), rows[i]];
    if (Math.floor(slot / across) !== row) word(0, y + h / 2 + 4, line(dates[i]), "blend-counts-when");
    row = Math.floor(slot / across);
    const tile = blend.svg("g", { class: "ask-chart-pt", tabindex: i ? -1 : 0, role: chart.onPick ? "button" : "img", "aria-label": says(chart, rows[i]), "data-i": i }, svg);
    const box = { x, y, width: w, height: h, rx: 6 };
    blend.svg("rect", { ...box, class: "blend-count", "fill-opacity": value ? (0.12 + 0.38 * (value / most)).toFixed(3) : 0.04 }, tile);
    if (value) word(x + w / 2, y + h / 2 + 4, value.toLocaleString(undefined, value > 999 ? { notation: "compact", maximumFractionDigits: 1 } : {}), "blend-count-n", tile);
    blend.svg("rect", { ...box, class: "ask-chart-hit" }, tile);
  });
  return svg;
};
