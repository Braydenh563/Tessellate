// The names of a layout whose dots stand in rows (owner, 2026-12-22: "names hang at four different depths with no
// pattern, most dots have none"), and the fit of a layout that lays itself out for the room it is given.
// `gcSeatLabels` asks here when the tree says how its names stand (`tree.rowNames`):
// - "slant" (Arc): one row of dots, every name at one steady slant from one line under them, thinned evenly and by
//   importance where the dots are closer than a line of text, cut only where the map or a panel over it ends;
// - "beside" (Timeline): each name beside its dot in the room to the next one, else on a short leader over or under it.
// Each name is measured against every note in its row, not only those in view, so a pan changes no name.
(() => {
  const GC = window.GraphCanvasKit;
  const { gcDotR, gcFitInsets, gcKeyboardId, gcTab, gcVisibleAtTime } = GC;
  const PX = 12; // the name size (`gcDrawLabels`)
  const LINE = 12.8; // px between two names of one row, line to line
  const HALF = 8; // half a name's height with its air
  const BOLD = 1.07; // a heading's 600 weight against the 500 the widths are measured at
  const LONG = 42; // characters of a name at most; the whole of it is on hover
  const SHORT = 44; // px a cut name needs to say anything
  const SLANTS = [45, 60];

  //: `text` cut to `px` of width, or "" when too little of it would show.
  function cutTo(text, px, bold, least = SHORT) {
    const wide = (t) => GC.gcLabelWidth(t, PX) * (bold ? BOLD : 1);
    const whole = GC.gcLabelCut(String(text || "").trim(), LONG);
    const full = wide(whole);
    if (full <= px) return { text: whole, width: full };
    if (px < least) return null;
    for (let limit = Math.floor((whole.length * px) / full); limit > 3; limit--) {
      const cut = GC.gcLabelCut(whole, limit);
      if (wide(cut) <= px) return { text: cut, width: wide(cut) };
    }
    return null;
  }

  //: Where a note stands, or is going while a layout change glides.
  const spotOf = (s, n) => (s.gliding && n._toX !== undefined ? { x: n._toX, y: n._toY } : { x: n.x, y: n.y });

  //: The row's notes with their places and sizes, left to right, and in the order their names are seated:
  //: the categories, the notebook, then the best connected.
  function rowBook(f) {
    const { s, k, hl } = f;
    const asked = new Set([s.hoveredId, gcKeyboardId(s), hl.current, f.focusId].filter((id) => id != null));
    const notes = [];
    for (const node of s.nodes) {
      if (!Number.isFinite(node.x) || !gcVisibleAtTime(node, s)) continue;
      const at = spotOf(s, node);
      notes.push({ node, x: at.x * k, y: at.y * k, r: gcDotR(node, s) * k, weight: GC.gcNameWeight(node, s) + (node.isGroup ? (node.id === "root" ? 5e5 : 1e6) : 0), asked: asked.has(node.id) });
    }
    notes.sort((a, b) => a.x - b.x || a.y - b.y);
    return { notes, order: notes.slice().sort((a, b) => Number(b.asked) - Number(a.asked) || b.weight - a.weight || a.x - b.x) };
  }

  //: The seated name as the canvas draws it (`gcDrawLabels`), in map units, its box carried with its dot.
  function item(f, note, name, spot) {
    const { s, k, hl } = f;
    const { node } = note;
    const [ox, oy] = [node.x - note.x / k, node.y - note.y / k];
    const wx = (v) => v / k + ox;
    const wy = (v) => v / k + oy;
    const xs = spot.quad.map((p) => p[0]);
    const ys = spot.quad.map((p) => p[1]);
    return {
      id: node.id,
      rank: note.asked ? 0 : hl.active && hl.searchOk(node) ? 1 : 2,
      force: note.asked,
      text: name.text,
      x: wx(spot.x),
      y: wy(spot.y),
      align: spot.align,
      angle: spot.angle || 0,
      bold: Boolean(node.isGroup),
      over: note.asked,
      lead: spot.lead ? { x0: wx(spot.lead[0]), y0: wy(spot.lead[1]), x1: wx(spot.lead[2]), y1: wy(spot.lead[3]) } : null,
      left: wx(Math.min(...xs)),
      right: wx(Math.max(...xs)),
      top: wy(Math.min(...ys)),
      bottom: wy(Math.max(...ys)),
      poly: spot.quad.map(([x, y]) => [wx(x), wy(y)]),
    };
  }

  //: Whether a name is drawn this frame: its dot is drawn and lit, and names are on, or it was asked for.
  function shown(f, drawn) {
    const lit = new Set(drawn.filter((n) => !n._dim));
    const named = new Set(f.hl.active ? drawn.filter((n) => f.hl.searchOk(n)) : []);
    return (note) => lit.has(note.node) && (f.labelsOn || note.asked || named.has(note.node));
  }

  // --- one row: every name at a slant ----------------------------------------

  //: The slant a row's names take, chosen by the fit and kept as you zoom: 45 degrees, or 60 where only that lets two
  //: neighbours clear each other. A row down the map (a phone) has its names level, beside the dots.
  const slantFor = (step) => SLANTS.find((deg) => step * Math.sin((deg * Math.PI) / 180) >= LINE) || SLANTS[1];

  //: How far a name can run from (x, y) before the map or a panel over it ends, in px. `walls` are screen boxes in the
  //: same units, `edge` the map's own.
  function runOf(x, y, cos, sin, walls, edge) {
    let far = Math.min(sin ? (edge.bottom - y) / sin : Infinity, (edge.right - x) / cos);
    const half = PX / 2;
    for (const w of walls) {
      if (w.bottom <= y - half || w.right <= x - half) continue;
      const down = sin ? Math.max(0, (w.top - half * cos - y) / sin) : w.top < y + half ? 0 : Infinity;
      const meet = Math.max(down, (w.left - half * sin - x) / cos, 0);
      const [mx, my] = [x + meet * cos, y + meet * sin];
      if (mx <= w.right + half * sin && my <= w.bottom + half * cos) far = Math.min(far, meet);
    }
    return far;
  }

  function slantNames(f, drawn, walls, edge) {
    const { s, k } = f;
    const { notes, order } = rowBook(f);
    if (!notes.length) return [];
    const down = Boolean(s.tree.vertical);
    const turn = down ? 0 : ((s.tree.slant || SLANTS[0]) * Math.PI) / 180;
    const [cos, sin] = [Math.cos(turn), Math.sin(turn)];
    const gap = down ? LINE : LINE / sin;
    const off = Math.min(16, Math.max(...notes.map((n) => n.r))) + 6;
    const draws = shown(f, drawn);
    //: Taken places by their slot along the row: only a name's two neighbours are asked.
    const slots = new Map();
    //: A layout of several rows (Subway) ends each row's names at the next one (`nameFloor`).
    const slotOf = (note, at, d = 0) => `${note.node.nameFloor ?? ""}|${Math.floor(at / gap) + d}`;
    const free = (note, at) => [-1, 0, 1].every((d) => !(Math.abs(slots.get(slotOf(note, at, d)) - at) < gap - 0.01));
    const [hx, hy] = [-sin * (PX / 2), cos * (PX / 2)];
    const out = [];
    for (const note of order) {
      const at = down ? note.y : note.x;
      if (!note.asked && !free(note, at)) continue;
      slots.set(slotOf(note, at), at);
      if (!draws(note)) continue;
      const [x, y] = down ? [note.x + off, note.y] : [note.x, note.y + off + hy];
      const name = cutTo(note.node.preview, runOf(x, y, cos, sin, walls, { right: edge.right, bottom: Math.min(edge.bottom, (note.node.nameFloor ?? Infinity) * k) }) - 6, Boolean(note.node.isGroup), 24);
      if (!name) continue;
      const [ux, uy] = [cos * name.width, sin * name.width];
      const quad = [[x - hx, y - hy], [x + ux - hx, y + uy - hy], [x + ux + hx, y + uy + hy], [x + hx, y + hy]];
      out.push(item(f, note, name, { x, y, align: "left", angle: turn, quad }));
    }
    return out;
  }

  // --- many rows: each name beside its dot -----------------------------------

  const boxQuad = (l, r, y) => [[l, y - HALF], [r, y - HALF], [r, y + HALF], [l, y + HALF]];

  //: The room from `x` along the line at `y`, `dir` 1 right or -1 left, before a dot, a seated name, a panel or the edge.
  function roomFrom(field, note, x, y, dir, most) {
    let room = Math.min(most, dir > 0 ? field.edge.right - x : x - field.edge.left);
    const meet = (near, far) => {
      const at = dir > 0 ? near - x : x - far;
      if (dir > 0 ? far > x : near < x) room = Math.min(room, at);
    };
    for (let i = field.from(dir > 0 ? x - 60 : x - most - 60); i < field.notes.length && room > 0; i++) {
      const q = field.notes[i];
      if (q.x - 60 > (dir > 0 ? x + room : x)) break;
      if (q !== note && Math.abs(q.y - y) < q.r + HALF - 1) meet(q.x - q.r - 6, q.x + q.r + 6);
    }
    for (const b of [...field.taken, ...field.walls]) if (b.top < y + HALF && b.bottom > y - HALF) meet(b.left - 6, b.right + 6);
    return room;
  }

  function besideNames(f, drawn, walls, edge) {
    const { notes, order } = rowBook(f);
    const draws = shown(f, drawn);
    const xs = notes.map((n) => n.x);
    const from = (x) => {
      let [lo, hi] = [0, xs.length];
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (xs[mid] < x) lo = mid + 1;
        else hi = mid;
      }
      return lo;
    };
    const field = { notes, walls, edge, taken: [], from };
    const out = [];
    const inView = (n) => n.x > edge.left - 20 && n.x < edge.right + 20 && n.y > edge.top - 20 && n.y < edge.bottom + 20;
    const put = (note, name, x, y, dir, lead) => {
      const box = dir > 0 ? [x, x + name.width] : [x - name.width, x];
      field.taken.push({ left: box[0], right: box[1], top: y - HALF, bottom: y + HALF });
      out.push(item(f, note, name, { x, y, align: dir > 0 ? "left" : "right", lead, quad: boxQuad(box[0], box[1], y) }));
    };
    //: Beside its dot, on the side that shows the most of the name, the right where both show it whole.
    const beside = (note, least) => {
      const sides = [];
      for (const dir of [1, -1]) {
        const x = note.x + dir * (note.r + 6);
        const name = cutTo(note.node.preview, note.asked ? 1e4 : roomFrom(field, note, x, note.y, dir, 320), false, least);
        if (!name || (note.asked && (dir > 0 ? x + name.width > edge.right : x - name.width < edge.left))) continue;
        sides.push([name, x, dir]);
      }
      if (!sides.length) return false;
      const [name, x, dir] = sides.length > 1 && sides[1][0].width > sides[0][0].width ? sides[1] : sides[0];
      put(note, name, x, note.y, dir, null);
      return true;
    };
    const leader = (note) => {
      for (const up of [-1, 1, -2, 2, -3, 3]) {
        const y = note.y + up * (HALF * 2 + 2) + Math.sign(up) * note.r * 0.5;
        if (y - HALF < edge.top || y + HALF > edge.bottom) continue;
        const x = note.x + note.r + 12;
        const name = cutTo(note.node.preview, roomFrom(field, note, x, y, 1, 320), false, SHORT * 1.5);
        if (!name) continue;
        put(note, name, x, y, 1, [note.x + note.r * 0.7, note.y + Math.sign(up) * note.r * 0.7, x - 3, y]);
        return true;
      }
      return false;
    };
    const wanted = order.filter((note) => draws(note) && inView(note));
    const left = wanted.filter((note) => !beside(note, SHORT));
    for (const note of left) leader(note);
    return out;
  }

  // --- the seating -----------------------------------------------------------

  //: The frame's names for a row layout, or null for any other, which seats its own.
  function gcRowNames(f, drawn, book) {
    const { s, k, t } = f;
    const how = s.paintMode !== "dim" && s.tree && s.tree.rowNames;
    if (!how) return null;
    const blocked = [...GC.gcOverlayBoxes(s, t), ...GC.gcCat.cardBoxes(s, t)];
    const scale = (b) => ({ left: b.left * k, right: b.right * k, top: b.top * k, bottom: b.bottom * k });
    //: A fitted map's names keep to its clear band too (`gcFitRoom`); one panned or zoomed names up to the edge.
    const inset = s.userZoomed ? 4 : Math.max(4, (s.fitRoom || 0) * 0.75);
    const edge = { left: -t.x + inset, top: -t.y + inset, right: s.dims.w - t.x - inset, bottom: s.dims.h - t.y - inset };
    if (Number.isFinite(s.tree.nameFloor)) edge.bottom = Math.min(edge.bottom, s.tree.nameFloor * k, s.tree.foot ? s.tree.foot(s) * k - 2 : Infinity);
    for (const [left, top, right, bottom] of s.tree.nameWalls || []) blocked.push({ left, top, right, bottom });
    const placed = (how === "slant" ? slantNames : besideNames)(f, drawn, blocked.map(scale), edge);
    book.labelsWanted = drawn.length;
    book.labelsPriority = placed.filter((b) => b.rank < 2).length;
    book.labelBoxes = placed;
    book.labelsDrawn = placed.length;
    return placed;
  }

  // --- drawing -----------------------------------------------------------------

  //: A name's place against its dot, so it moves with it, and the key that says it has changed place.
  function gcNameSpot(node, item) {
    const dy = item.y - node.y;
    const angle = item.angle || 0;
    const lead = item.lead;
    return {
      key: `${item.align}|${Math.abs(dy) < 1e-6 ? 0 : Math.sign(dy)}|${angle}|${item.text}`,
      dx: item.x - node.x,
      dy,
      align: item.align,
      text: item.text,
      over: item.over === true,
      angle,
      bold: item.bold,
      lead: lead ? [lead.x0 - node.x, lead.y0 - node.y, lead.x1 - node.x, lead.y1 - node.y] : null,
      box: { l: item.left - node.x, t: item.top - node.y, w: item.right - item.left, h: item.bottom - item.top },
    };
  }

  const plain = () => {};

  //: What a name wears besides its words: a heading its weight, one off its dot the short line to it. Returns what puts
  //: the pen back; most names wear nothing and cost nothing (a font set is parsed again every time).
  function gcDressName(ctx, name, world, k) {
    if (name.lead) {
      const [x0, y0, x1, y1] = name.lead;
      ctx.setTransform(world);
      ctx.strokeStyle = GC.s.gcTokens.muted;
      ctx.lineWidth = 1 / k;
      ctx.beginPath();
      ctx.moveTo(name.nx + x0, name.ny + y0);
      ctx.lineTo(name.nx + x1, name.ny + y1);
      ctx.stroke();
    }
    if (!name.bold) return plain;
    const font = ctx.font;
    ctx.font = font.replace(/^\d+/, "600");
    return () => void (ctx.font = font);
  }

  // --- the fit -------------------------------------------------------------------

  //: **A layout that lays itself out for its room** (`tree.fill`, the Timeline): the part of the map no panel covers, the
  //: minimap costing its corner only. Laid out again only when that room changes, so a note dragged aside stays there
  //: while it does not. Returns the camera that shows it, or null for any other layout.
  function gcFillRoom(s, width, height) {
    if (!s.tree || !s.tree.fill || s.tree.solid) return null;
    const ins = gcFitInsets(s, false);
    const room = { width: Math.max(1, width - ins.left - ins.right), height: Math.max(1, height - ins.top - ins.bottom), corner: null };
    if (ins.corner && ins.corner.left - ins.left < 40) room.corner = { right: ins.corner.right - ins.left, bottom: ins.corner.bottom - ins.top };
    const key = JSON.stringify(room);
    if (s.tree.filled !== key) {
      s.tree.fill(room);
      s.tree.filled = key;
      s.quadtreeDirty = true;
      graphMinimapQueuePaint();
    }
    const [a, b] = s.tree.frame;
    const k = Math.min(1, room.width / (b.x - a.x), room.height / (b.y - a.y));
    const home = d3.zoomIdentity.translate(ins.left - a.x * k, ins.top - a.y * k).scale(k);
    return (s.tree.home = home);
  }

  //: Whether an arc drawing really runs under the corner its box touches: the row, or an arc's height over that stretch.
  //: A row framed as if the corner were there loses a third of the map to it.
  function gcArcOver(frame, tree, corner, x, y) {
    if (!tree || tree.vertical) return true;
    const links = tree.links || [];
    const base = frame.ty + frame.scale * ((links[0]?.source._toY ?? links[0]?.source.y) || 0);
    const [from, to] = [corner.left - x - 12, corner.right - x + 12];
    let top = base - 14;
    for (const l of links) {
      const [p, q] = [l.source, l.target].map((n) => frame.tx + frame.scale * (n._toX ?? n.x));
      const [mid, half] = [(p + q) / 2, Math.abs(q - p) / 2];
      const at = (Math.min(to, Math.max(from, mid)) - mid) / half;
      if (Math.abs(at) < 1) top = Math.min(top, base - half * ARC_FIT.rise * frame.riseBy * Math.sqrt(1 - at * at));
    }
    return top + y < corner.bottom + 12;
  }

  //: What a fit leaves on an arc's tree: how flat its arcs are and how its names hang.
  function gcArcSettle(tree, frame) {
    if (!tree) return;
    for (const l of tree.links || []) l.riseBy = frame.riseBy;
    tree.slant = slantFor(frame.step * frame.scale);
  }

  function gcFrameFilled(svg, zoomBehavior, width, height, instant) {
    if (GC.gcFitSolid(gcTab, instant)) return;
    const framed = gcFillRoom(gcTab, width, height);
    graphZoomFloor(svg, zoomBehavior, framed.k);
    if (instant) svg.interrupt().call(zoomBehavior.transform, framed);
    else graphGlide(svg, zoomBehavior, "transform", [framed], 700);
  }

  Object.assign(GC, { gcArcOver, gcArcSettle, gcDressName, gcFillRoom, gcFrameFilled, gcNameSpot, gcRowNames });
})();
