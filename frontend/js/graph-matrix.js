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
  const CELL = 18;
  const STEP = 14;
  const BLOCK_MIN = 56;
  const BLOCK_GAP = 10;
  const NAME_W = 190;
  const NAME_CUT = 26;
  const CAPTION_PX = 34;
  const LABEL_PX = 84;
  const OTHER = "Other categories";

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

  //: The caption is under the grid, not over the column names (L-graph-2136: at 2,000 notes the names reached
  //: 86 px above a grid framed for 52, through the caption). It is 12 px text, so its room is screen px
  //: turned to world by the scale the frame will land near; the names keep the margin they had.
  //: **The margin is as deep as a name is long on screen** (a group name and its count are about 84 px at 12 px
  //: text), not a fixed world size: at 0.27 the 190 world units were 51 px and the names ran 66 px past them.
  function framePoints(extent, width, height, matrix) {
    const room = Math.min(width || 1200, height || 800);
    const k = Math.max(0.02, Math.min(1, (room - LABEL_PX - CAPTION_PX - 40) / Math.max(extent, 1)));
    const margin = Math.max(NAME_W, LABEL_PX / k);
    if (matrix) matrix.margin = margin;
    return [{ x: -margin, y: -margin, corner: true }, { x: extent + 10, y: extent + 10 + CAPTION_PX / k, corner: true }];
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
    tree.matrix = { mode: "cells", cell: CELL, n: i, bands, extent: i * CELL };
    tree.useLinks = true;
    tree.frame = framePoints(i * CELL, width, height, tree.matrix);
  }

  //: Over the cap: the groups, their blocks along the axis, the notes in a grid in their own block.
  function seatGroups(order, info, tree, width, height) {
    const groups = order.slice(0, MATRIX_GROUPS - 1).map((g) => ({ category: g.category, notes: g.notes.slice() }));
    const rest = order.slice(MATRIX_GROUPS - 1);
    if (rest.length) groups.push({ category: OTHER, notes: rest.flatMap((g) => g.notes) });
    let at = 0;
    const of = new Map();
    const blocks = groups.map((g, gi) => {
      const side = Math.ceil(Math.sqrt(g.notes.length));
      const size = Math.max(BLOCK_MIN, side * STEP);
      const block = { category: g.category, count: g.notes.length, from: at, to: at + size, side };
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
    tree.matrix = { mode: "groups", blocks, counts, extent, max: Math.max(1, ...counts.flat()), links: links / 2, cap: MATRIX_CAP };
    tree.useLinks = false;
    tree.frame = framePoints(extent, width, height, tree.matrix);
  }

  function layoutMatrix(nodes, width, height, info) {
    const tree = { nodes: [], links: [], matrixLayout: true, ownNames: true, useLinks: false };
    if (!nodes.length) return Object.assign(tree, { matrix: { mode: "cells", cell: CELL, n: 0, bands: [], extent: 0 }, frame: framePoints(0, width, height) });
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

  function matrixTitleAt(tree, x, y) {
    if (!grouped(tree)) return "";
    const j = blockAt(tree, x);
    const i = blockAt(tree, y);
    if (i < 0 || j < 0) return "";
    const m = tree.matrix;
    const name = (b) => b.category || "Unfiled";
    const c = m.counts[i][j];
    const links = nounCount(c, "link");
    return i === j ? `${name(m.blocks[i])}: ${nounCount(m.blocks[i].count, "note")}, ${links} among them` : `${name(m.blocks[i])} and ${name(m.blocks[j])}: ${links}`;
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
    tree.edgeTitle = (edge) => `${cutName(edge.source.preview, 40)} and ${cutName(edge.target.preview, 40)}. Click to see this connection`;
    tree.titleAt = (x, y) => matrixTitleAt(tree, x, y);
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
    tree.paint = (ctx, s, k) => paintMatrix(ctx, s, k);
    return tree;
  };

  // --- drawing ---------------------------------------------------------------

  function paintMatrix(ctx, s, k) {
    const tree = s.tree;
    const m = tree && tree.matrix;
    if (!m) return;
    const GC = window.GraphCanvasKit;
    const tokens = GC.s.gcTokens;
    const t = s.transform || { x: 0, y: 0, k: 1 };
    const view = { left: -t.x / k, top: -t.y / k, right: (s.dims.w - t.x) / k, bottom: (s.dims.h - t.y) / k };
    ctx.save();
    ctx.font = `${11 / k}px ${tokens.font || "sans-serif"}`;
    ctx.fillStyle = tokens.muted;
    ctx.textBaseline = "middle";
    if (grouped(tree)) paintGroups(ctx, s, m, k, tokens, view);
    else paintCells(ctx, s, m, k, tokens, view);
    ctx.restore();
  }

  function paintCells(ctx, s, m, k, tokens, view) {
    const hl = window.GraphCanvasKit.gcHighlight(s);
    const cell = m.cell;
    const dimmed = s.paintMode === "dim";
    //: The category bands: a quiet square on the diagonal for each, so the order reads at any zoom.
    ctx.globalAlpha = 0.07;
    ctx.fillStyle = tokens.ink;
    m.bands.forEach((band, i) => {
      if (i % 2) return;
      const lo = band.from * cell;
      ctx.fillRect(lo, lo, (band.to - band.from) * cell, (band.to - band.from) * cell);
    });
    for (const edge of s.edges) {
      const a = edge.source;
      const b = edge.target;
      if (!a || !b || !Number.isFinite(a.x) || !Number.isFinite(b.x)) continue;
      const bx = tree_box(a, b, cell);
      if (bx[2] < view.left || bx[0] > view.right || bx[3] < view.top || bx[1] > view.bottom) continue;
      const lit = !dimmed && (!hl.active || (hl.searchOk(a) && hl.searchOk(b))) && (!hl.hovering || a.id === s.hoveredId || b.id === s.hoveredId);
      ctx.globalAlpha = lit ? 0.4 : 0.08;
      ctx.fillStyle = edge.kind === "similar" ? tokens.accent : tokens.ink;
      for (const [x, y, w, h] of cellRects(a, b, cell)) ctx.fillRect(x, y, w, h);
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = tokens.muted;
    paintNames(ctx, s, m, k, view);
  }

  const tree_box = (a, b, cell) => [Math.min(a.x, b.x) - cell / 2, Math.min(a.y, b.y) - cell / 2, Math.max(a.x, b.x) + cell / 2, Math.max(a.y, b.y) + cell / 2];

  //: A name cut to the margin the frame leaves it at this zoom (a letter is about 0.55 of the font).
  const fitName = (text, k, px, max, margin = NAME_W) => cutName(text, Math.max(4, Math.min(max, Math.floor(((margin - 8) * k) / (px * 0.55)))));

  //: A name at every row and column the screen has room for: every one when a cell is 11px or more,
  //: every nth below that, none under 4px (the category names then say where you are).
  function paintNames(ctx, s, m, k, view) {
    const per = m.cell * k;
    if (per < 4 || (((m.margin || NAME_W) - 8) * k) / (11 * 0.55) < 8) return paintBandNames(ctx, s, m, k);
    const stride = Math.max(1, Math.ceil(11 / per));
    const byIndex = new Array(m.n);
    for (const n of s.nodes) if (n._matrixIndex !== undefined) byIndex[n._matrixIndex] = n;
    const from = Math.max(0, Math.floor(Math.min(view.top, view.left) / m.cell) - 1);
    const to = Math.min(m.n - 1, Math.ceil(Math.max(view.bottom, view.right) / m.cell) + 1);
    ctx.fillStyle = tokensInk();
    for (let i = from - (from % stride); i <= to; i += stride) {
      const n = byIndex[i];
      if (!n) continue;
      const name = fitName(n.preview, k, 11, NAME_CUT, m.margin);
      const at = (i + 0.5) * m.cell;
      if (at >= view.top && at <= view.bottom) {
        ctx.textAlign = "right";
        ctx.fillText(name, -5 / k, at);
      }
      if (at >= view.left && at <= view.right) {
        ctx.save();
        ctx.translate(at, -5 / k);
        ctx.rotate(-Math.PI / 2);
        ctx.textAlign = "left";
        ctx.fillText(name, 0, 0);
        ctx.restore();
      }
    }
  }

  const tokensInk = () => window.GraphCanvasKit.s.gcTokens.ink;

  //: The category names in the margin, at the middle of their band, when no note names fit.
  function paintBandNames(ctx, s, m, k) {
    ctx.fillStyle = tokensInk();
    ctx.font = `600 ${12 / k}px ${window.GraphCanvasKit.s.gcTokens.font || "sans-serif"}`;
    for (const band of m.bands) {
      const mid = ((band.from + band.to) / 2) * m.cell;
      const name = fitName(band.category || "Unfiled", k, 12, 22, m.margin);
      ctx.textAlign = "right";
      ctx.fillText(name, -5 / k, mid);
      ctx.save();
      ctx.translate(mid, -5 / k);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "left";
      ctx.fillText(name, 0, 0);
      ctx.restore();
    }
  }

  function paintGroups(ctx, s, m, k, tokens, view) {
    const log = Math.log(1 + m.max);
    m.blocks.forEach((row, i) => {
      m.blocks.forEach((col, j) => {
        const c = m.counts[i][j];
        if (col.to < view.left || col.from > view.right || row.to < view.top || row.from > view.bottom) return;
        ctx.globalAlpha = c ? 0.08 + (0.5 * Math.log(1 + c)) / log : 0.03;
        ctx.fillStyle = tokens.accent;
        ctx.fillRect(col.from, row.from, col.to - col.from, row.to - row.from);
      });
    });
    ctx.globalAlpha = 1;
    ctx.fillStyle = tokens.ink;
    ctx.font = `600 ${12 / k}px ${tokens.font || "sans-serif"}`;
    for (const b of m.blocks) {
      const mid = (b.from + b.to) / 2;
      //: The count is part of the room: cut the category to what is left of the margin after it.
      const tail = ` (${b.count})`;
      const room = Math.max(4, Math.floor((((m.margin || NAME_W) - 8) * k) / (12 * 0.55)) - tail.length);
      const name = `${cutName(b.category || "Unfiled", Math.min(20, room))}${tail}`;
      ctx.textAlign = "right";
      ctx.fillText(name, -5 / k, mid);
      ctx.save();
      ctx.translate(mid, -5 / k);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "left";
      ctx.fillText(name, 0, 0);
      ctx.restore();
    }
    ctx.textAlign = "left";
    ctx.fillStyle = tokens.muted;
    ctx.font = `${12 / k}px ${tokens.font || "sans-serif"}`;
    const said = matrixLine(s.tree);
    ctx.fillText(said, -(m.margin || NAME_W), m.extent + 10 + 20 / k);
  }

  //: What the map says about itself, on its face when grouped and in the stats line's tooltip always.
  function matrixLine(tree) {
    const m = tree && tree.matrix;
    if (m && m.mode === "groups") {
      const notes = m.blocks.reduce((sum, b) => sum + b.count, 0);
      return `${notes} notes are more than a matrix of notes can show (${m.cap}), so it is grouped by category. Filter or search to fewer for one square per link.`;
    }
    return "each square is a link between the note on its row and the note on its column; notes are filed by category, best-linked first.";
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
