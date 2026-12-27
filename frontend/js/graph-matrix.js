// The Matrix layout (L-graph-114): the notes along both axes, a filled square
// where two are linked. Pure maths (`layout`, run in node by
// tests/test_graph_matrix_l114.py) and the drawing, registered as
// `gcLayouts.matrix` for `layoutHierarchy` and the canvas hooks that read
// `tree.path`, `tree.box`, `tree.dist`, `tree.paint` (see graph-lay-hooks).
//
// **The cap, decided (L-graph-114):** a matrix of single notes is read at about
// 300 rows. Past `MATRIX_CAP` the rows and columns are the categories (at most
// `MATRIX_GROUPS`, the smallest folded into one "Other categories"), each
// square shaded by how many links join the two, the notes sit in a grid inside
// their category's block, and the map says so on its face. Nothing is dropped
// without a word: filter or search to fewer notes for the full matrix.
(() => {
  const MATRIX_CAP = 300;
  const MATRIX_GROUPS = 40;
  const CELL = 24;
  const STEP = 14;
  const BLOCK_MIN = 56;
  const BLOCK_GAP = 10;
  //: **Names are read, never shrunk** (L-graph-10100: they were 9 px at 1366). The app's smallest text is 12 px, so a
  //: row has its name from `NAMED` px up, and a grid that cannot give every row that opens at `READ` px a row on its
  //: first rows, scrolled under names that stay. Fit to screen still shows it whole, by category.
  const TEXT = 12;
  const NAMED = 13;
  const READ = 15;
  const LINE = 17;
  const OTHER = "Other categories";

  //: A note's whole title where the map has it; `preview` is cut at 40 letters.
  const nameOf = (n) => n.title || n.preview;
  const idText = (n) => String(n.id);
  const cutName = (text, max) => {
    const t = String(text || "").replace(/\s+/g, " ").trim() || "Untitled";
    return t.length > max ? `${t.slice(0, max - 1)}…` : t;
  };

  //: Categories biggest first, a category's notes best-linked first; both ties by name or id, so the
  //: same notebook is the same matrix on every visit.
  function matrixOrder(nodes, info) {
    const degree = (n) => (info && info.degree && info.degree.get(n.id)) || 0;
    const by = new Map();
    for (const n of nodes) {
      const key = n.category || "";
      if (!by.has(key)) by.set(key, []);
      by.get(key).push(n);
    }
    for (const list of by.values()) list.sort((a, b) => degree(b) - degree(a) || (idText(a) < idText(b) ? -1 : 1));
    return [...by.entries()]
      .sort((a, b) => b[1].length - a[1].length || (a[0] < b[0] ? -1 : 1))
      .map(([category, notes]) => ({ category, notes }));
  }

  //: The cell squares of one link, in world px: where its two notes cross, both ways round.
  function cellRects(a, b, cell = CELL) {
    const side = cell - 2;
    const rect = (cx, cy) => [cx - side / 2, cy - side / 2, side, side];
    return a === b || (a.x === b.x && a.y === b.y) ? [rect(a.x, a.y)] : [rect(a.x, b.y), rect(b.x, a.y)];
  }

  const textWidth = (text, px) => window.GraphCanvasKit?.gcLabelWidth?.(text, px) ?? text.length * px * 0.55;
  //: A name cut to `room` px. A short last word stays ("Budget and da… 314"): it is what tells a run of like names apart.
  function fitText(text, room, px) {
    const whole = cutName(text, 200);
    if (textWidth(whole, px) <= room) return whole;
    const last = /\s\S{1,6}$/.exec(whole)?.[0] || "";
    const tail = textWidth(last, px) < room / 2 ? last : "";
    let n = Math.max(3, Math.floor((whole.length * room) / textWidth(whole, px)));
    while (n > 3 && textWidth(`${whole.slice(0, n - 1).trimEnd()}…${tail}`, px) > room) n -= 1;
    return `${whole.slice(0, n - 1).trimEnd()}…${tail}`;
  }

  //: **The names' room is measured, then the grid takes the rest** (the owner, 2026-12-26: "the matrix is a little hard to
  //: read visually"). Screen px at zoom `k` in a room of `w` by `h`: `L` the row names, `T` the column names, `R` the
  //: categories down the right. A name has what it asks for as far as the room allows; what the grid leaves is the names' too.
  const isNamed = (m, k) => m.mode !== "groups" && m.cell * k >= NAMED;
  //: The column names' share of the height when the grid overflows it anyway: at 0.3 they were cut with room above.
  const HEAD_SHARE = 0.42;

  function headRoom(m, w, h, k) {
    const long = isNamed(m, k) ? m.wide.notes : m.wide.groups;
    const R = m.mode === "groups" ? 10 : Math.max(48, Math.min(m.wide.groups + 6, w * 0.16));
    const side = (least, share, most, spare) => Math.min(long, Math.max(least, share, Math.min(most, spare)));
    return { L: side(96, w * 0.27, 300, w - R - m.extent * k), T: side(84, h * HEAD_SHARE, 300, h - m.extent * k), R };
  }

  //: The zoom that shows the whole grid: with every name if its rows are tall enough for them, else by category.
  function wholeZoom(m, w, h) {
    const extent = Math.max(m.extent, 1);
    const fit = (guess) => {
      const { L, T, R } = headRoom(m, w, h, guess);
      //: What a name may take past its share is what the grid leaves, so the share alone is counted here.
      return Math.max(0.02, Math.min(1, (w - R - Math.min(L, Math.max(96, w * 0.27))) / extent, (h - Math.min(T, Math.max(84, h * HEAD_SHARE))) / extent));
    };
    const named = fit(1);
    if (m.mode === "groups" || isNamed(m, named)) return named;
    return Math.min(fit(0.01), (NAMED - 0.01) / m.cell);
  }

  //: A square tall enough to read its name beside.
  const readZoom = (m) => Math.min(1, READ / (m.mode === "groups" ? BLOCK_MIN : m.cell));

  function measure(m, names, groups, width, height) {
    const longest = (list, px) => Math.max(0, ...list.map((name) => textWidth(cutName(name, 60), px))) + 18;
    m.wide = { notes: longest(names, TEXT), groups: longest(groups, TEXT) * 1.06 };
    const [w, h] = [(width || 1200) - 24, (height || 800) - 24 - 3 * LINE];
    const k = wholeZoom(m, w, h);
    const { L, T, R } = headRoom(m, w, h, k);
    return [{ x: -L / k, y: -(T + 3 * LINE) / k, corner: true }, { x: m.extent + R / k, y: m.extent + 4 / k, corner: true }];
  }

  function seatCells(order, tree, width, height) {
    let i = 0;
    const bands = [];
    for (const { category, notes } of order) {
      bands.push({ category, from: i, to: i + notes.length });
      for (const n of notes) {
        n.x = n.fx = (i + 0.5) * CELL;
        n.y = n.fy = (i + 0.5) * CELL;
        n.cell = { w: CELL, h: CELL };
        n.depth = 1;
        n._matrixIndex = i;
        tree.nodes.push(n);
        i += 1;
      }
    }
    const index = new Map(tree.nodes.map((n) => [n.id, n._matrixIndex]));
    tree.matrix = { mode: "cells", cell: CELL, n: i, bands, notes: tree.nodes.slice(), index, extent: i * CELL };
    tree.useLinks = true;
    tree.frame = measure(tree.matrix, tree.nodes.map(nameOf), bands.map((b) => b.category || "Unfiled"), width, height);
  }

  //: Over the cap: the groups, their blocks along the axis, the notes in a grid in their own block.
  function seatGroups(order, info, tree, width, height) {
    const groups = order.slice(0, MATRIX_GROUPS - 1).map((g) => ({ category: g.category, notes: g.notes.slice() }));
    const rest = order.slice(MATRIX_GROUPS - 1);
    if (rest.length) groups.push({ category: OTHER, notes: rest.flatMap((g) => g.notes), holds: rest.map((g) => g.category) });
    let at = 0;
    const of = new Map();
    const blocks = groups.map((g, gi) => {
      const side = Math.ceil(Math.sqrt(g.notes.length));
      const size = Math.max(BLOCK_MIN, side * STEP);
      const block = { category: g.category, count: g.notes.length, from: at, to: at + size, holds: g.holds || [g.category] };
      g.notes.forEach((n, i) => {
        const pad = (size - side * STEP) / 2;
        n.x = n.fx = at + pad + ((i % side) + 0.5) * STEP;
        n.y = n.fy = at + pad + (Math.floor(i / side) + 0.5) * STEP;
        n.cell = { w: STEP, h: STEP };
        n.depth = 1;
        of.set(n.id, gi);
        tree.nodes.push(n);
      });
      at += size + BLOCK_GAP;
      return block;
    });
    const counts = blocks.map(() => blocks.map(() => 0));
    let links = 0;
    for (const [id, near] of (info && info.near) || []) {
      if (!of.has(id)) continue;
      for (const other of near) {
        if (!of.has(other)) continue;
        counts[of.get(id)][of.get(other)] += 1;
        links += 1;
      }
    }
    //: Each pair is told from both ends; on the diagonal that is twice the pair.
    blocks.forEach((_, i) => (counts[i][i] /= 2));
    const extent = Math.max(0, at - BLOCK_GAP);
    //: `notes` and `index` as a grid of notes has them, so the keys walk the categories by the same rule: a row's own is its best-linked note.
    tree.matrix = { mode: "groups", blocks, counts, extent, max: Math.max(1, ...counts.flat()), links: links / 2, cap: MATRIX_CAP, n: blocks.length, notes: groups.map((g) => g.notes[0]), index: of };
    tree.useLinks = false;
    tree.frame = measure(tree.matrix, [], blocks.map((b) => `${b.category || "Unfiled"} (${b.count})`), width, height);
  }

  function layoutMatrix(nodes, width, height, info) {
    const tree = { nodes: [], links: [], matrixLayout: true, ownNames: true, useLinks: false };
    if (!nodes.length) return Object.assign(tree, { matrix: { mode: "cells", cell: CELL, n: 0, bands: [], notes: [], index: new Map(), extent: 0 }, frame: [{ x: 0, y: 0, corner: true }, { x: 1, y: 1, corner: true }] });
    const order = matrixOrder(nodes, info);
    if (nodes.length <= MATRIX_CAP) seatCells(order, tree, width, height);
    else seatGroups(order, info, tree, width, height);
    return tree;
  }

  // --- the hooks the canvas reads off `tree` ---------------------------------

  const grouped = (tree) => tree.matrix && tree.matrix.mode === "groups";

  function blockAt(tree, v) {
    const blocks = tree.matrix.blocks;
    for (let i = 0; i < blocks.length; i++) if (v >= blocks[i].from && v <= blocks[i].to) return i;
    return -1;
  }

  const hooks = (tree) => {
    const cell = tree.matrix.cell;
    tree.path = (edge) => {
      if (grouped(tree)) return "";
      return cellRects(edge.source, edge.target, cell).map(([x, y, w, h]) => `M${x},${y}h${w}v${h}h${-w}z`).join("");
    };
    tree.box = (edge) => {
      const a = edge.source;
      const b = edge.target;
      if (grouped(tree)) return [a.x, a.y, a.x, a.y];
      return [Math.min(a.x, b.x) - cell / 2, Math.min(a.y, b.y) - cell / 2, Math.max(a.x, b.x) + cell / 2, Math.max(a.y, b.y) + cell / 2];
    };
    //: How far a point is from the nearer of the link's two squares; 0 inside one.
    tree.dist = (edge, x, y) => {
      if (grouped(tree)) return Infinity;
      let best = Infinity;
      for (const [rx, ry, w, h] of cellRects(edge.source, edge.target, cell)) {
        best = Math.min(best, Math.hypot(Math.max(rx - x, 0, x - rx - w), Math.max(ry - y, 0, y - ry - h)));
      }
      return best;
    };
    //: The map says the pair itself (`paintPair`): a tooltip over it would say it twice.
    tree.edgeTitle = tree.titleAt = () => "";
    tree.pointAt = pointAt;
    tree.bandAt = bandAt;
    //: The dots of a grouped grid too small to aim at: their square answers for them.
    tree.crowded = (s) => grouped(tree) && STEP * (s.transform?.k || 1) < 12;
    tree.noteAt = noteAt;
    tree.step = step;
    tree.walk = walk;
    //: A dot scrolled under the names is not drawn: the hover layer paints over them.
    tree.under = (node) => Boolean(tree.matrix.edge) && (node.x < tree.matrix.edge.x || node.y < tree.matrix.edge.y);
    //: The keys on a square: the map says the pair, so the note's card stays out of its way (`gcHoverCardFrame`).
    tree.pairing = () => Boolean(tree.matrix.at?.keys) && (grouped(tree) || tree.matrix.at.row !== tree.matrix.at.col);
    tree.unpoint = () => (tree.matrix.at = null);
    if (!tree.nodes.length) return tree;
    tree.camera = camera;
    tree.scroll = scroll;
    tree.opens = (s, x, y) => opens(s, x === undefined ? tree.matrix.at?.keys && tree.matrix.at : squareAt(s, x, y));
    tree.pairEdge = (s, from) => pairEdge(s, tree.matrix, tree.matrix.at?.keys && tree.matrix.notes[tree.matrix.at.row] === from ? tree.matrix.at : null);
    tree.miniPath = (link, toMini) => {
      if (grouped(tree)) return "";
      return cellRects(link.source, link.target, cell)
        .map(([x, y, w, h]) => {
          const [ax, ay] = toMini(x, y);
          const [bx, by] = toMini(x + w, y + h);
          return `M${ax.toFixed(1)},${ay.toFixed(1)}h${Math.max(bx - ax, 1).toFixed(1)}v${Math.max(by - ay, 1).toFixed(1)}h${(-Math.max(bx - ax, 1)).toFixed(1)}z`;
        })
        .join("");
    };
    tree.paint = paintMatrix;
    tree.front = frontMatrix;
    return tree;
  };

  // --- drawing ---------------------------------------------------------------

  const kit = () => window.GraphCanvasKit;
  const ink = () => kit().s.gcTokens;
  const fontOf = (px, k, weight = 400) => `${weight} ${px / k}px ${ink().font || "sans-serif"}`;
  const viewOf = (s, k) => {
    const t = s.transform || { x: 0, y: 0 };
    return { left: -t.x / k, top: -t.y / k, right: (s.dims.w - t.x) / k, bottom: (s.dims.h - t.y) / k };
  };
  //: The row and the column being looked at: under the pointer, moved to by the keys, or the note either is on.
  const lookedAt = (s, m) => {
    const id = s.hoveredId ?? kit().gcKeyboardId(s) ?? null;
    //: A pair the keys were on goes when they are on another note (a search, Tab).
    if (m.at && !(m.at.keys && m.notes[m.at.row]?.id !== id)) return m.at;
    const i = id == null ? -1 : m.index?.get(id) ?? -1;
    return i < 0 ? null : { row: i, col: i };
  };
  //: One note looked at (its dot, its name, or the keys on it): it and the notes it links to stay lit.
  function kinOf(s, m, at) {
    const i = !at ? -1 : at.row < 0 ? at.col : at.col < 0 || at.row === at.col ? at.row : -1;
    const id = m.notes?.[i]?.id;
    return id === undefined ? null : new Set([id, ...(s.adj?.get(id) || [])]);
  }
  const span = (m, i) => (m.mode === "groups" ? [m.blocks[i].from, m.blocks[i].to] : [i * m.cell, (i + 1) * m.cell]);

  //: Under the notes: the ruling, the categories' own squares and the links.
  function paintMatrix(ctx, s, k) {
    const m = s.tree && s.tree.matrix;
    if (!m || !m.extent) return;
    ctx.save();
    if (m.mode === "groups") paintBlocks(ctx, s, m, k, viewOf(s, k));
    else paintCells(ctx, s, m, k, viewOf(s, k));
    ctx.restore();
  }

  function paintCells(ctx, s, m, k, view) {
    const { cell, extent } = m;
    const hl = kit().gcHighlight(s);
    const dimmed = s.paintMode === "dim";
    const at = lookedAt(s, m);
    const kin = kinOf(s, m, at);
    const own = kin && m.notes[Math.max(at.row, at.col)];
    const colour = (category) => s.colourOf({ isGroup: true, category });
    //: A line between rows, so a square far from its name is followed back to it; stronger where a category ends.
    const lines = (at, alpha) => {
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      for (const v of at) ctx.moveTo(0, v), ctx.lineTo(extent, v), ctx.moveTo(v, 0), ctx.lineTo(v, extent);
      ctx.stroke();
    };
    ctx.strokeStyle = ink().ink;
    ctx.lineWidth = 1 / k;
    if (cell * k >= 7) lines(Array.from({ length: m.n + 1 }, (_, i) => i * cell), 0.06);
    lines([0, ...m.bands.map((band) => band.to * cell)], 0.16);
    for (const band of m.bands) {
      const [lo, size] = [band.from * cell, (band.to - band.from) * cell];
      ctx.globalAlpha = 0.1;
      ctx.fillStyle = colour(band.category);
      ctx.fillRect(lo, lo, size, size);
    }
    for (const edge of s.edges) {
      const [a, b] = [edge.source, edge.target];
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      if (Math.max(a.x, b.x) + cell < Math.min(view.left, view.top) || Math.min(a.x, b.x) - cell > Math.max(view.right, view.bottom)) continue;
      const lit = own && dimmed ? a === own || b === own : !dimmed && (!hl.active || (hl.searchOk(a) && hl.searchOk(b)));
      const same = (a.category || "") === (b.category || "");
      ctx.fillStyle = ctx.strokeStyle = same ? colour(a.category) : ink().muted;
      ctx.globalAlpha = lit ? 0.9 : 0.15;
      for (const [x, y, w, h] of cellRects(a, b, cell)) {
        if (edge.kind !== "similar") ctx.fillRect(x, y, w, h);
        else ctx.lineWidth = 2, ctx.strokeRect(x + w * 0.2, y + h * 0.2, w * 0.6, h * 0.6);
      }
    }
  }

  function paintBlocks(ctx, s, m, k, view) {
    const log = Math.log(1 + m.max);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = fontOf(TEXT, k, 600);
    m.blocks.forEach((row, i) => {
      m.blocks.forEach((col, j) => {
        const c = m.counts[i][j];
        if (col.to < view.left || col.from > view.right || row.to < view.top || row.from > view.bottom) return;
        const [w, h] = [col.to - col.from, row.to - row.from];
        ctx.globalAlpha = c ? 0.08 + (0.5 * Math.log(1 + c)) / log : 0.03;
        ctx.fillStyle = ink().accent;
        ctx.fillRect(col.from, row.from, w, h);
        //: How many, in words a shade cannot say; the notes themselves stand in the diagonal's squares.
        if (!c || i === j || h * k < 14 || w * k < 8 + String(c).length * 7) return;
        ctx.globalAlpha = 1;
        ctx.fillStyle = ink().ink;
        ctx.fillText(String(c), col.from + w / 2, row.from + h / 2);
      });
    });
  }

  //: **Over the notes: the names, the lit row and column, and the pair in words.** The names stay at the map's edge when
  //: it is moved or zoomed, as a table's headings do, so a square is never without its two names.
  function frontMatrix(ctx, s, k) {
    const m = s.tree && s.tree.matrix;
    if (!m || !m.extent) return;
    const view = viewOf(s, k);
    //: Measured a few times a second and not at every frame of a pan: it reads five boxes from the page.
    if (!m.face || m.face.w !== s.dims.w || m.face.h !== s.dims.h || performance.now() - m.face.at > 200) m.face = faceOf(s, m);
    const ins = m.face.ins;
    const at = lookedAt(s, m);
    m.head = headsAt(s, m, k);
    m.edge = { x: Math.max(0, view.left + m.head.L / k), y: Math.max(0, view.top + m.head.T / k) };
    ctx.save();
    ctx.textBaseline = "middle";
    if (at) paintLit(ctx, m, k, at);
    const stuck = { x: m.edge.x > 0, y: m.edge.y > 0 };
    ctx.fillStyle = ink().card;
    ctx.globalAlpha = 1;
    if (stuck.x) ctx.fillRect(view.left, view.top, m.edge.x - view.left, view.bottom - view.top);
    if (stuck.y) ctx.fillRect(view.left, view.top, view.right - view.left, m.edge.y - view.top);
    const wanted = isNamed(m, k) ? noteHeads(s, m, k, at) : groupHeads(s, m, k, at);
    for (const head of wanted) paintHead(ctx, m, k, head, view, Boolean(at));
    if (isNamed(m, k)) paintBands(ctx, s, m, k, view);
    if (m.mode === "groups") paintWithin(ctx, m, k);
    if (s.size === "full") paintFace(ctx, s, m, k, view);
    if (at) paintPair(ctx, s, m, k, at, view, ins);
    ctx.restore();
  }

  // --- where the grid stands ---------------------------------------------------

  //: What stands round the grid, in screen px: the bars, the minimap's corner (it shows while part of the map is out of
  //: view, so it is read whether or not it shows now), and the lines that say what the map is.
  function faceOf(s, m) {
    const ins = kit().gcFitInsets(s, false);
    const mini = s.size === "full" && globalThis.document?.getElementById("graph-minimap");
    const [box, map] = [mini?.getClientRects().length && mini.getBoundingClientRect(), s.canvas?.getBoundingClientRect?.()];
    const corner = box && map && box.left - map.left < 40 && box.top - map.top < s.dims.h / 3 ? { right: box.right - map.left + 8, bottom: box.bottom - map.top + 4 } : null;
    const free = s.dims.w - ins.left - ins.right;
    const said = s.size === "full" ? faceLines(s, m, Math.min(760, corner && free > 480 ? s.dims.w - corner.right - ins.right : free)) : [];
    return { at: performance.now(), w: s.dims.w, h: s.dims.h, ins, corner, said, tall: said.length ? said.length * LINE + 10 : 0 };
  }

  //: Where the grid may start, in screen px from the map's left and top: past the names, the face's lines and the minimap.
  function headsAt(s, m, k) {
    const { ins, corner, tall } = m.face;
    const [w, h] = [s.dims.w - ins.left - ins.right - 12, s.dims.h - ins.top - ins.bottom - tall - 12];
    const { L, T, R } = headRoom(m, w, h, k);
    const head = { L: ins.left + L, T: ins.top + tall + T, names: { L, T }, R };
    const over = corner && (m.extent * k > w - L - R || m.extent * k > h - T);
    if (over) [head.L, head.T] = [Math.max(head.L, corner.right), Math.max(head.T, corner.bottom)];
    return head;
  }

  //: Where the grid's top left corner may be at zoom `k`, [lowest, highest] on each axis; one place where it fits.
  function travel(s, m, k) {
    const { ins } = m.face;
    const { L, T, R } = headsAt(s, m, k);
    const size = m.extent * k;
    const along = (from, to) => (size <= to - from ? null : [to - size, from]);
    const [right, bottom] = [s.dims.w - ins.right - R, s.dims.h - ins.bottom - 8];
    return { x: along(L, right) || [L + (right - L - size) / 2, L + (right - L - size) / 2], y: along(T, bottom) || [T, T] };
  }

  //: **The camera the grid opens with** (`frameTree`): whole when its names can be read, else its first rows at a size
  //: they can. Fit to screen asks for all of it (`s.fitWhole`). `box`: a category's own squares, as large as they can be read.
  function camera(s, box) {
    const m = s.tree.matrix;
    m.face = faceOf(s, m);
    const { ins, tall } = m.face;
    const [w, h] = [s.dims.w - ins.left - ins.right - 12, s.dims.h - ins.top - ins.bottom - tall - 12];
    const whole = (m.whole = wholeZoom(m, w, h));
    const read = Math.max(whole, readZoom(m));
    if (!box) {
      const k = s.fitWhole ? whole : read;
      const { x, y } = travel(s, m, k);
      const [row, col] = (s.shownOnly?.pair || []).map((category) => (m.bands?.find((b) => b.category === category)?.from || 0) * m.cell * k);
      return { k, whole, x: Math.max(x[0], x[1] - (col || 0)), y: Math.max(y[0], y[1] - (row || 0)) };
    }
    const { L, T } = headsAt(s, m, read);
    const k = Math.max(read, Math.min(1, (s.dims.w - L - ins.right) / (box[1].x - box[0].x), (s.dims.h - T - ins.bottom) / (box[1].y - box[0].y)));
    const at = headsAt(s, m, k);
    return { k, whole, x: at.L - box[0].x * k, y: at.T - box[0].y * k };
  }

  //: The wheel moves the rows, as it does a table's; no further than the first and the last of them.
  function scroll(s, dx, dy) {
    const m = s.tree.matrix;
    const t = s.transform;
    if (!m.face) return;
    const { x, y } = travel(s, m, t.k);
    const move = (at, by, [lo, hi]) => (by ? Math.max(Math.min(lo, at), Math.min(Math.max(hi, at), at - by)) - at : 0);
    const [mx, my] = [move(t.x, dx, x), move(t.y, dy, y)];
    if (!mx && !my) return;
    s.userZoomed = true;
    s.fitCheck = 0;
    s.svg.interrupt().call(s.zoom.translateBy, mx / t.k, my / t.k);
  }

  const headPx = (m, k) => Math.max(TEXT, Math.min(14, m.cell * k - 3));

  function noteHeads(s, m, k, at) {
    const px = headPx(m, k);
    const kin = kinOf(s, m, at);
    return m.notes.map((n, i) => ({ kin: kin?.has(n.id), mid: (i + 0.5) * m.cell, text: nameOf(n), px, weight: 400, row: at?.row === i, col: at?.col === i }));
  }

  //: A category too thin for a line of its own gives way to the one before it; the one looked at never does.
  function spaced(heads, k) {
    let last = -Infinity;
    return heads.filter((h) => {
      if (!h.row && !h.col && (h.mid - last) * k < NAMED) return false;
      last = h.mid;
      return true;
    });
  }

  function groupHeads(s, m, k, at) {
    if (m.mode === "groups") return spaced(m.blocks.map((b, i) => ({ mid: (b.from + b.to) / 2, text: b.category || "Unfiled", tail: ` (${b.count})`, px: TEXT, weight: 600, row: at?.row === i, col: at?.col === i })), k);
    const heads = m.bands.map((b) => ({ mid: ((b.from + b.to) / 2) * m.cell, text: b.category || "Unfiled", px: 12, weight: 600, colour: s.colourOf({ isGroup: true, category: b.category }) }));
    const kept = spaced(heads, k);
    //: The two notes looked at are named over their categories, on a plate.
    for (const [side, i] of [["row", at?.row], ["col", at?.col]]) if (i >= 0) kept.push({ mid: (i + 0.5) * m.cell, text: nameOf(m.notes[i]), px: 12, weight: 600, plate: true, only: side, [side]: true });
    return kept;
  }

  function paintHead(ctx, m, k, head, view, looking) {
    //: What there really is between the grid and the edge of the map (or whatever stands along it).
    const { ins, tall } = m.face;
    const room = { x: Math.min(300, (m.edge.x - view.left) * k - ins.left) - 14, y: Math.min(300, (m.edge.y - view.top) * k - ins.top - tall) - 14 };
    const say = (lit, width, far) => {
      const text = `${fitText(head.text, width - (head.tail ? textWidth(head.tail, head.px) : 0), head.px)}${head.tail || ""}`;
      ctx.font = fontOf(head.px, k, lit ? 700 : head.kin ? 600 : head.weight);
      if (head.plate) {
        ctx.fillStyle = ink().card;
        const w = ctx.measureText(text).width + 8 / k;
        ctx.fillRect(far ? 0 : -w, -9 / k, w, 18 / k);
      }
      ctx.globalAlpha = lit || head.kin || !looking ? 1 : 0.55;
      ctx.fillStyle = lit ? ink().accent : ink().ink;
      ctx.fillText(text, 0, 0);
      ctx.globalAlpha = 1;
    };
    if (head.only !== "col" && head.mid > m.edge.y && head.mid < view.bottom) {
      ctx.save();
      ctx.translate(m.edge.x - 8 / k, head.mid);
      ctx.textAlign = "right";
      say(head.row, room.x, false);
      ctx.restore();
    }
    if (head.only !== "row" && head.mid > m.edge.x && head.mid < view.right) {
      ctx.save();
      ctx.translate(head.mid, m.edge.y - 8 / k);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "left";
      say(head.col, room.y, true);
      ctx.restore();
    }
  }

  //: Down the right side, each category's stretch of rows: a bar of its colour and its name.
  function paintBands(ctx, s, m, k, view) {
    const x = m.extent + 6 / k;
    let last = -Infinity;
    ctx.textAlign = "left";
    ctx.font = fontOf(12, k, 600);
    for (const band of m.bands) {
      const [lo, hi] = [Math.max(band.from * m.cell, m.edge.y), band.to * m.cell];
      if (hi <= lo) continue;
      ctx.fillStyle = s.colourOf({ isGroup: true, category: band.category });
      ctx.fillRect(x, lo + 1 / k, 3 / k, Math.max(1 / k, hi - lo - 2 / k));
      const mid = Math.max((lo + Math.min(hi, view.bottom)) / 2, last + 14 / k);
      last = mid;
      ctx.fillStyle = ink().ink;
      ctx.fillText(fitText(band.category || "Unfiled", m.head.R - 18, 12), x + 9 / k, mid);
    }
  }

  function paintLit(ctx, m, k, at) {
    ctx.fillStyle = ctx.strokeStyle = ink().accent;
    ctx.globalAlpha = 0.16;
    const [row, col] = [at.row >= 0 && span(m, at.row), at.col >= 0 && span(m, at.col)];
    if (row) ctx.fillRect(0, row[0], m.extent, row[1] - row[0]);
    if (col) ctx.fillRect(col[0], 0, col[1] - col[0], m.extent);
    if (!row || !col) return;
    ctx.globalAlpha = 1;
    ctx.lineWidth = 2 / k;
    ctx.strokeRect(col[0], row[0], col[1] - col[0], row[1] - row[0]);
  }

  //: **What the map shows and what to do, on its face** (L-graph-10100): a bold line, a quiet one, and what each mark is,
  //: wrapped to `wide` px and kept over the names however far the rows are scrolled.
  function faceLines(s, m, wide) {
    const touch = globalThis.matchMedia?.("(pointer: coarse)")?.matches;
    const [press, point] = touch ? ["Tap", "Tap"] : ["Click", "Point at"];
    const narrow = wide < 540;
    const k = s.transform?.k || 1;
    const all = m.extent * k <= Math.min(s.dims.h, s.dims.w) && k <= (m.whole || 0) * 1.001;
    const zoom = `${touch ? "Pinch" : "Ctrl and scroll"} to zoom`;
    const more = !all ? ` ${touch ? "Drag" : "Scroll"} for more rows${touch ? "" : `, ${zoom}`}.` : isNamed(m, k) ? "" : ` ${zoom} in for every name.`;
    const grouped = m.mode === "groups";
    const what = grouped ? "A number is how many links join two categories." : "A filled square: the note on its row and the note above it are linked.";
    const act = grouped
      ? `${press} one to see its notes, a row each.${narrow ? "" : ` ${m.blocks.reduce((sum, b) => sum + b.count, 0)} notes are too many for that at once.`}`
      : `${point} a square to read both names.${narrow ? "" : more}`;
    const lines = [...wrapped(what, true, wide), ...wrapped(act, false, wide)];
    return grouped ? lines : [...lines, ...keyLines(s, m, wide)];
  }

  function wrapped(text, strong, wide) {
    const lines = [];
    let line = "";
    for (const word of text.split(" ")) {
      if (line && textWidth(`${line} ${word}`, TEXT) * (strong ? 1.08 : 1) > wide) lines.push({ text: line, strong }), (line = "");
      line = line ? `${line} ${word}` : word;
    }
    return [...lines, { text: line, strong }];
  }

  //: What each kind of square is, as many to a line as fit.
  function keyLines(s, m, wide) {
    const lines = [];
    const marks = [["Linked, one category", s.colourOf({ isGroup: true, category: m.bands[0].category }), true], ["Linked, two categories", null, true]];
    if (s.edges.some((e) => e.kind === "similar")) marks.push(["Alike, not linked", null, false]);
    let row = null;
    for (const [words, colour, full] of marks) {
      const size = textWidth(words, TEXT) + 32;
      if (!row || row.at + size > wide + 16) lines.push((row = { marks: [], at: 0 }));
      row.marks.push({ words, colour, full, x: row.at });
      row.at += size;
    }
    return lines;
  }

  function paintFace(ctx, s, m, k, view) {
    const { ins, corner, said } = m.face;
    const wide = Math.max(...said.map((line) => line.at || textWidth(line.text, TEXT) * (line.strong ? 1.08 : 1)));
    const from = corner && s.dims.w - ins.left - ins.right > 480 ? corner.right : ins.left;
    //: Over the names where there is room for it, never past the map's right edge.
    const left = Math.max(from, Math.min((m.edge.x - view.left) * k - m.head.names.L, s.dims.w - ins.right - wide));
    ctx.save();
    ctx.translate(view.left + left / k, view.top + (ins.top + LINE / 2) / k);
    ctx.scale(1 / k, 1 / k);
    ctx.textAlign = "left";
    said.forEach((line, i) => {
      const y = i * LINE;
      ctx.font = fontOf(TEXT, 1, line.strong ? 600 : 400);
      ctx.fillStyle = line.marks || line.strong ? ink().ink : ink().muted;
      if (!line.marks) return ctx.fillText(line.text, 0, y);
      for (const { words, colour, full, x } of line.marks) {
        ctx.fillStyle = ctx.strokeStyle = colour || ink().muted;
        ctx.lineWidth = 1.5;
        if (full) ctx.fillRect(x, y - 5, 10, 10);
        else ctx.strokeRect(x + 1, y - 4, 8, 8);
        ctx.fillStyle = ink().ink;
        ctx.fillText(words, x + 15, y);
      }
    });
    ctx.restore();
  }

  //: A category's links among its own notes, on a plate over their dots.
  function paintWithin(ctx, m, k) {
    ctx.textAlign = "center";
    ctx.font = fontOf(TEXT, k, 600);
    m.blocks.forEach((b, i) => {
      const [text, mid] = [String(m.counts[i][i]), (b.from + b.to) / 2];
      const w = text.length * 7 + 10;
      if (!m.counts[i][i] || (b.to - b.from) * k < Math.max(w + 6, 24) || mid < m.edge.x || mid < m.edge.y) return;
      ctx.fillStyle = ink().card;
      ctx.beginPath();
      ctx.roundRect(mid - w / 2 / k, mid - 9 / k, w / k, 18 / k, 5 / k);
      ctx.fill();
      ctx.fillStyle = ink().ink;
      ctx.fillText(text, mid, mid);
    });
  }

  //: The two names and what is between them, on a plate beside the square.
  function paintPair(ctx, s, m, k, at, view, ins) {
    if (at.row < 0 || at.col < 0 || (at.row === at.col && m.mode !== "groups")) return;
    //: Off the map, or under the names: the names are lit still, and there is no square to stand beside.
    if (span(m, at.row)[1] < m.edge.y || span(m, at.col)[1] < m.edge.x || span(m, at.row)[0] > view.bottom || span(m, at.col)[0] > view.right) return;
    const lines = pairWords(s, m, at);
    const px = 12;
    const w = Math.max(...lines.map((line, i) => textWidth(line, px) * (i === 2 ? 1.06 : 1))) + 20;
    const h = lines.length * 17 + 12;
    const [x0, x1] = [(span(m, at.col)[0] - view.left) * k, (span(m, at.col)[1] - view.left) * k];
    const [y0, y1] = [(span(m, at.row)[0] - view.top) * k, (span(m, at.row)[1] - view.top) * k];
    const right = s.dims.w - ins.right;
    const x = x1 + 10 + w <= right ? x1 + 10 : Math.max(ins.left, Math.min(x0 - 10 - w, right - w));
    const y = y1 + 10 + h <= s.dims.h - ins.bottom ? y1 + 10 : Math.max(ins.top, y0 - 10 - h);
    ctx.save();
    ctx.translate(view.left + x / k, view.top + y / k);
    ctx.scale(1 / k, 1 / k);
    ctx.beginPath();
    ctx.roundRect(0, 0, w, h, 8);
    ctx.fillStyle = ink().card;
    ctx.strokeStyle = ink().muted;
    ctx.lineWidth = 1;
    ctx.fill();
    ctx.globalAlpha = 0.5;
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.textAlign = "left";
    lines.forEach((line, i) => {
      ctx.font = fontOf(px, 1, i === lines.length - 1 ? 600 : 400);
      ctx.fillStyle = i === lines.length - 1 ? ink().accent : ink().ink;
      ctx.fillText(line, 10, 15 + i * 17);
    });
    ctx.restore();
  }

  // --- pointing and keys -----------------------------------------------------

  //: The link between two places on the axis, or undefined; worked out once for a set of edges.
  function pairEdge(s, m, at) {
    if (m.mode === "groups" || !at) return undefined;
    if (m.pairsOf !== s.edges) {
      m.pairsOf = s.edges;
      m.pairs = new Map();
      const key = (a, b) => `${m.index.get(a.id)},${m.index.get(b.id)}`;
      for (const e of s.edges) for (const pair of [key(e.source, e.target), key(e.target, e.source)]) if (e.kind !== "similar" || !m.pairs.has(pair)) m.pairs.set(pair, e);
    }
    return m.pairs.get(`${at.row},${at.col}`);
  }

  function pairWords(s, m, at) {
    if (m.mode === "groups") {
      const name = (i) => m.blocks[i].category || "Unfiled";
      const links = nounCount(m.counts[at.row][at.col], "link");
      return at.row === at.col ? [name(at.row), nounCount(m.blocks[at.row].count, "note"), `${links} among them`] : [name(at.row), name(at.col), `${links} between them`];
    }
    const edge = pairEdge(s, m, at);
    const state = !edge ? "Not linked" : edge.kind === "similar" ? "Alike, not linked" : "Linked";
    return [cutName(nameOf(m.notes[at.row]), 60), cutName(nameOf(m.notes[at.col]), 60), state];
  }

  //: The place under a world point: a square is a row and a column, a name only its own; null off the grid and its names.
  function placeAt(s, m, x, y) {
    const k = s.transform?.k || 1;
    const { edge, head, extent } = m;
    const near = head && x >= edge.x - head.names.L / k && y >= edge.y - head.names.T / k && x < extent && y < extent;
    if (!near || (x < edge.x && y < edge.y)) return null;
    const line = (v) => (m.mode === "groups" ? blockAt(s.tree, v) : Math.floor(v / m.cell));
    const at = { row: y >= edge.y ? line(y) : -1, col: x >= edge.x ? line(x) : -1 };
    const gap = (y >= edge.y && at.row < 0) || (x >= edge.x && at.col < 0);
    return gap ? null : at;
  }

  //: Lights the place under the pointer; true when it has changed. Off the grid, a pair the keys are on stays.
  function pointAt(s, x, y) {
    const m = s.tree.matrix;
    const [at, was] = [placeAt(s, m, x, y), m.at];
    if (!at && was?.keys) return false;
    m.at = at;
    return at?.row !== was?.row || at?.col !== was?.col;
  }

  //: The category whose bar or name is under a world point (a press selects its notes), as a box of its own squares.
  function bandAt(s, x, y) {
    const m = s.tree.matrix;
    const k = s.transform?.k || 1;
    if (!m.head) return null;
    const grouped = m.mode === "groups";
    const place = grouped ? placeAt(s, m, x, y) : null;
    const beside = !grouped && x > m.extent && x < m.extent + m.head.R / k;
    const i = beside ? m.bands.findIndex((b) => y >= b.from * m.cell && y < b.to * m.cell) : place && (place.row < 0 || place.col < 0) ? Math.max(place.row, place.col) : -1;
    if (i < 0) return null;
    const [lo, hi] = grouped ? span(m, i) : [m.bands[i].from * m.cell, m.bands[i].to * m.cell];
    return { category: (grouped ? m.blocks : m.bands)[i].category, x0: lo, y0: lo, x1: hi, y1: hi };
  }

  //: The note whose name is under a world point, so a name is hovered and pressed as its dot is.
  function noteAt(s, x, y) {
    const m = s.tree.matrix;
    if (m.mode === "groups" || !isNamed(m, s.transform?.k || 1)) return null;
    const edge = m.edge || { x: 0, y: 0 };
    if ((x < edge.x) === (y < edge.y)) return null;
    const [out, along] = x < edge.x ? [edge.x - x, y] : [edge.y - y, x];
    if (along < 0 || along > m.extent || out * (s.transform?.k || 1) > (x < edge.x ? m.head.names.L : m.head.names.T)) return null;
    return m.notes[Math.min(m.n - 1, Math.floor(along / m.cell))] || null;
  }

  //: The square under a world point, or null.
  function squareAt(s, x, y) {
    const at = placeAt(s, s.tree.matrix, x, y);
    return at && at.row >= 0 && at.col >= 0 ? at : null;
  }

  //: **A square of a grid too big for a row each opens its own notes**: the categories a press on it leaves on the map,
  //: or null where there is nothing to open (a grid of notes, or two categories still past the cap).
  function opens(s, at) {
    const m = s.tree.matrix;
    if (m.mode !== "groups" || !at) return null;
    const blocks = [...new Set([at.row, at.col])].map((i) => m.blocks[i]);
    if (blocks.reduce((sum, b) => sum + b.count, 0) > MATRIX_CAP) return null;
    //: The square pressed, so its notes' own squares are what the grid opens on (`camera`).
    return Object.assign(new Set(blocks.flatMap((b) => b.holds)), { pair: [m.blocks[at.row].holds[0], m.blocks[at.col].holds[0]] });
  }

  //: An arrow key: up and down go to another row, left and right along it, a square at a time (`by` of them for the page keys).
  function step(s, from, direction, by = 1) {
    const m = s.tree.matrix;
    const start = m.index?.get(from?.id);
    if (start === undefined) return null;
    const at = m.at?.keys && m.notes[m.at.row] === from ? { ...m.at } : { row: start, col: start };
    const [axis, sign] = { up: ["row", -1], down: ["row", 1], left: ["col", -1], right: ["col", 1] }[direction];
    const diagonal = at.row === at.col && axis === "row";
    at[axis] = Math.max(0, Math.min(m.n - 1, at[axis] + sign * by));
    if (diagonal) at.col = at.row;
    m.at = { ...at, keys: true };
    const middle = (i) => (span(m, i)[0] + span(m, i)[1]) / 2;
    const [row, col, state] = pairWords(s, m, at);
    const own = at.row === at.col;
    const words = m.mode === "groups" ? `${row}${own ? "" : ` and ${col}`}: ${state}.${opens(s, at) ? " Press Enter for its notes, a row each." : ""}` : own ? `${row}, row ${at.row + 1} of ${m.n}.` : `${row} and ${col}: ${state}.`;
    return { node: m.notes[at.row], spot: { x: middle(at.col), y: middle(at.row) }, words };
  }

  //: N: the next link along the row the keys are on, round to its first after its last; null where the row has none.
  function walk(s, from) {
    const m = s.tree.matrix;
    const row = m.index?.get(from?.id);
    if (row === undefined) return null;
    const cols = Array.from({ length: m.n }, (_, col) => col).filter((col) => col !== row && (m.mode === "groups" ? m.counts[row][col] : pairEdge(s, m, { row, col })));
    if (!cols.length) return null;
    const seen = m.at?.keys && m.at.row === row && m.at.col !== row ? m.at.col : -1;
    const col = cols.find((c) => c > seen) ?? cols[0];
    m.at = { row, col, keys: true };
    const middle = (i) => (span(m, i)[0] + span(m, i)[1]) / 2;
    const [a, b, state] = pairWords(s, m, m.at);
    return { node: from, spot: { x: middle(col), y: middle(row) }, words: `${a} and ${b}: ${state}. ${cols.indexOf(col) + 1} of ${cols.length}.` };
  }

  //: What the map says about itself, on its face when grouped and in the stats line's tooltip always.
  function matrixLine(tree) {
    const m = tree && tree.matrix;
    if (m && m.mode === "groups") {
      const notes = m.blocks.reduce((sum, b) => sum + b.count, 0);
      return `${notes} notes are too many for a row each (${m.cap} at most), so this is grouped by category: a square says how many links join the two. Click one for its own notes, a row each.`;
    }
    return "each square is a link between the note on its row and the note on its column; point at one for both names. Notes are filed by category, best-linked first.";
  }

  //: The layouts' one shared registry, made here because lazy-entries.js loads this layout first.
  window.gcLayouts = window.gcLayouts || {};
  window.gcLayouts.matrix = {
    layout: (nodes, width, height, info) => hooks(layoutMatrix(nodes, width, height, info)),
    line: (s) => matrixLine(s && s.tree),
    cellRects,
    cap: MATRIX_CAP,
  };
})();
