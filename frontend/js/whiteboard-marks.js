(() => {
  // whiteboard-marks.js: where a board's marks sit (the comment count, the lock and the link mark).
  // Wrapped, and no name of its own on `window`: `whiteboard-comments.js` loads first, and this file hangs
  // `shape` and `pass` on `wbPaintCommentMarks`, which that file and the locks call at run time.
  //: --- Where the marks sit (L-general-3291) ------------------------------------
  //: MARK-PLACE-BEGIN (pure: tests/test_wb_comment_badge.py runs it in node)
  //: The owner: "bit hard to tell which object the comment is attached to". Each mark is
  //: **inside its own object's corner**, clear of every other object, and folds to a dot
  //: where the object is small on screen. A shape is `{cx, cy, w, h, a}` in board units
  //: (`a`: the tilt left after quarter turns); `size` is the mark's, in screen px. `sx` -1
  //: is the left corner, `sy` -1 the bottom one, `used` px already taken along the edge,
  //: `straddle` a short object full of words (a map topic): out of its top edge, `fold`
  //: a dot whatever the size. Answers the middle (`x`, `y`, board units), the `dot`'s
  //: size (0: the pill), `hit` the press area's side and `pw`, `ph` what it takes (px).

  //: Whether an object has room for a mark is asked of the comment's pill, so the three
  //: marks fold together.
  const WB_MARK_PILL = [36, 22];

  //: How a mark is drawn on a shape: `edge` (out of a topic's top), its `dot` (0: the
  //: pill), `hit` the press area's side and `room` what a dot is inset in.
  function wbMarkFold({ w, h, a = 0, ink, closed }, k, size, { straddle = false, grip = 6, fold = false } = {}) {
    const onW = w * k, onH = h * k;
    //: An open line has no inside and no short side: it is measured along.
    const line = Boolean(ink) && !closed;
    const side = line ? Math.hypot(onW, onH) : Math.min(onW, onH);
    const edge = !fold && straddle && onW >= 72 && onH >= 24;
    //: Wide, or tall with the pill's width to spare (a sticky turned on its side).
    const across = WB_MARK_PILL[0] * Math.abs(Math.cos(a)) + WB_MARK_PILL[1] * Math.abs(Math.sin(a)) + grip + 6;
    const wide = line ? side >= 4 * WB_MARK_PILL[0] : (onW >= 96 && onH >= 44) || (onH >= 96 && onW >= across);
    //: **The press area.** Under half the short side, inside the corner: the middle of an
    //: object always selects it and a mark takes under a quarter (of a line, a quarter of
    //: its length). Under 24px it takes none (the menu and the keys open the thread there).
    if (!fold && (edge || wide)) {
      const quarter = (line ? side * side : onW * onH) / 4;
      const along = quarter / size[0];
      //: Grown from the pill's height to 2px short of the edge it stands `grip` in from: a
      //: hit test rounds, and at 1px the row outside the item pressed its neighbour.
      return { line, edge, dot: 0, hit: Math.floor(Math.min(along > size[0] ? Math.sqrt(quarter) : along, size[1] + 2 * grip - 4)), room: 0 };
    }
    const dot = Math.max(6, Math.min(10, Math.round(Math.min(onW, onH) / 2)));
    const hit = side < 24 ? 0 : Math.max(dot, Math.min(24, line ? Math.floor(side / 4) : Math.floor(side / 2) - 2));
    //: A dot's press area ends a pixel inside the edge: a neighbour may start at it.
    return { line, edge, dot, hit, room: Math.max(hit, dot) + 2 };
  }

  function wbMarkPlace(shape, k, size, { sx = 1, sy = 1, used = 0, straddle = false, grip = 6, fold = false } = {}) {
    const { cx, cy, w, h, a = 0, ink } = shape;
    const cos = Math.cos(a), sin = Math.sin(a);
    const { line, edge, dot, hit, room } = wbMarkFold(shape, k, size, { straddle, grip, fold });
    const [mw, mh] = dot ? [room, room] : size;
    const taken = dot ? { dot, hit, pw: hit || dot, ph: hit || dot } : { dot, hit, pw: Math.max(mw, hit), ph: Math.max(mh, hit) };
    //: An open line's mark sits on the ink.
    if (line) return { x: ink.x - (sx * used) / k, y: ink.y, ...taken };
    //: `grip` px in from the corner: clear of the resize grip standing on it.
    const pad = dot ? 0 : grip;
    //: How far in from the corner the middle goes, on each of the shape's own axes. A
    //: topic's words start 11 board units down: its mark reaches no further in.
    const inX = ((mw * Math.abs(cos) + mh * Math.abs(sin)) / 2 + pad + used) / k;
    const inY = (edge ? Math.min(mh / 2, 11 * k) - mh / 2 : (mw * Math.abs(sin) + mh * Math.abs(cos)) / 2 + pad) / k;
    const u0 = ink ? ink.x - cx : (sx * w) / 2, v0 = ink ? ink.y - cy : (-sy * h) / 2;
    const u = Math.sign(u0) * Math.max(0, Math.abs(u0) - inX), v = Math.sign(v0) * Math.max(0, Math.abs(v0) - inY);
    return { x: cx + u * cos - v * sin, y: cy + u * sin + v * cos, ...taken };
  }

  //: Whether a board point is in a shape.
  function wbMarkCovers({ cx, cy, w, h, a = 0 }, x, y) {
    const dx = x - cx, dy = y - cy;
    return Math.abs(dx * Math.cos(a) + dy * Math.sin(a)) <= w / 2 && Math.abs(dy * Math.cos(a) - dx * Math.sin(a)) <= h / 2;
  }
  //: A shape's four corners, as board points.
  function wbMarkCorners({ cx, cy, w, h, a = 0 }) {
    const cos = Math.cos(a), sin = Math.sin(a);
    return [[-w, -h], [w, -h], [w, h], [-w, h]].map(([u, v]) => [cx + (u * cos - v * sin) / 2, cy + (u * sin + v * cos) / 2]);
  }
  //: The board box `[x0, y0, x1, y1]` a mark takes: what is drawn or pressed.
  const wbMarkBox = (at, k) => [at.x - at.pw / k / 2, at.y - at.ph / k / 2, at.x + at.pw / k / 2, at.y + at.ph / k / 2];
  const wbMarkClash = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

  //: Whether a polygon meets an upright box. By a hair inside it: objects side by side
  //: share an edge, and neither is on the other.
  function wbMarkMeets(points, [left, top, right, bottom]) {
    const x0 = left + 0.01, y0 = top + 0.01, x1 = right - 0.01, y1 = bottom - 0.01;
    const mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    let around = false;
    for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
      const [ax, ay] = points[j], [bx, by] = points[i];
      //: Does this edge pass through the box (Liang and Barsky's clip)?
      let from = 0, to = 1, out = false;
      for (const [p, q] of [[ax - bx, ax - x0], [bx - ax, x1 - ax], [ay - by, ay - y0], [by - ay, y1 - ay]]) {
        if (!p) out ||= q < 0;
        else if (p < 0) from = Math.max(from, q / p);
        else to = Math.min(to, q / p);
      }
      if (!out && from <= to) return true;
      //: No edge in it, and yet the box may be wholly within.
      if (ay > my !== by > my && mx < ax + ((my - ay) * (bx - ax)) / (by - ay)) around = !around;
    }
    return around;
  }

  //: **The spot a mark takes.** In order: its corner and the other three (beside a mark
  //: already there); a part of the object still in sight; for the count (`dots`), the
  //: same as a dot; beside the mark of a twin lying on it. Nothing in sight: `covered`,
  //: and the mark goes out of sight with its object. `over` and `under` are the objects
  //: above and below as `{ points, shape }`, `taken` the boxes of the marks placed,
  //: `inkAt` a drawing's ink nearest a corner and `spare` more points along it.
  function wbMarkSpot(shape, k, size, { sx = 1, sy = 1, straddle = false, grip = 6, dots = false, inkAt = null, spare = null, over = [], under = [], taken = [] } = {}) {
    const { cx, cy, w, h, a = 0 } = shape;
    const corners = [[sx, sy], [-sx, sy], [sx, -sy], [-sx, -sy]];
    const own = wbMarkCorners({ ...shape, w: w + 1 / k, h: h + 1 / k });
    const place = (x, y, more) => wbMarkPlace(inkAt ? { ...shape, ink: inkAt(x, y) } : shape, k, size, { sx: x, sy: y, straddle, grip, ...more });
    const free = (at, covers) => {
      const box = wbMarkBox(at, k);
      if (taken.some((other) => wbMarkClash(other, box))) return false;
      if (at.hit && box[0] <= cx && box[2] >= cx && box[1] <= cy && box[3] >= cy) return false;
      if (covers.some((o) => wbMarkMeets(o.points, box))) return false;
      //: Where it sticks out of its own object it may touch no neighbour, one below too.
      const held = [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]].every(([x, y]) => wbMarkCovers({ ...shape, w: w + 1 / k, h: h + 1 / k }, x, y));
      return held || (wbMarkMeets(own, box) && !under.some((o) => wbMarkMeets(o.points, box)));
    };
    const look = (covers, fold) => {
      for (const [x, y] of corners) {
        let at = place(x, y, { fold });
        const box = wbMarkBox(at, k);
        const there = taken.filter((other) => wbMarkClash(other, box));
        if (there.length) {
          const past = x > 0 ? box[2] - Math.min(...there.map((t) => t[0])) : Math.max(...there.map((t) => t[2])) - box[0];
          at = place(x, y, { fold, used: past * k + 2 });
        }
        if (free(at, covers)) return { ...at, covered: false, home: x === sx && y === sy };
      }
      //: The part still in sight, nearest the mark's own corner first.
      const base = place(sx, sy, { fold, straddle: false });
      let tries = spare;
      if (!inkAt) {
        const cos = Math.abs(Math.cos(a)), sin = Math.abs(Math.sin(a));
        const hw = w / 2 - (base.pw * cos + base.ph * sin) / k / 2, hh = h / 2 - (base.pw * sin + base.ph * cos) / k / 2;
        tries = [];
        for (let i = 0; hw >= 0 && hh >= 0 && i <= 36; i++) {
          const u = hw * ((i % 7) / 3 - 1) * sx, v = hh * (Math.floor(i / 7) / 2.5 - 1) * sy;
          tries.push({ x: cx + u * Math.cos(a) - v * Math.sin(a), y: cy + u * Math.sin(a) + v * Math.cos(a), far: Math.hypot(u * sx - hw, v * sy + hh) });
        }
        tries.sort((p, q) => p.far - q.far);
      }
      for (const { x, y } of tries || []) {
        const at = { ...base, x, y };
        if (free(at, covers)) return { ...at, covered: false, home: false };
      }
      return null;
    };
    const first = place(sx, sy, {});
    const found = look(over, false) || (dots && !first.dot ? look(over, true) : null);
    if (found) return found;
    //: A twin (the same place and size) with a mark: this one stands beside it.
    const twin = ({ shape: o }) => Math.max(Math.abs(o.cx - cx), Math.abs(o.cy - cy), Math.abs(o.w - w), Math.abs(o.h - h)) <= 8;
    const box = wbMarkBox(first, k);
    const stacked = over.some(twin) && taken.some((other) => wbMarkClash(other, box)) ? look(over.filter((o) => !twin(o)), false) : null;
    if (stacked) return stacked;
    //: Covered is about the part on its own object: a dot bigger than a speck of an
    //: object sticks out over whatever is next to it.
    const part = [Math.max(box[0], cx - w / 2), Math.max(box[1], cy - h / 2 - 1 / k), Math.min(box[2], cx + w / 2 + 1 / k), Math.min(box[3], cy + h / 2)];
    return { ...first, covered: over.some((o) => wbMarkMeets(o.points, part)), home: true };
  }

  //: Whether a drawing hides what is under it: a closed shape with a fill. Smoothed ink
  //: is a filled outline of a stroke, and stays a stroke here.
  const wbMarkFills = (data) => Boolean(data?.fill && data.fill !== "none" && data.fill !== "transparent" && data.fillOpacity !== 0 && !data.ink && /z\s*$/i.test(data.d));
  //: MARK-PLACE-END

  //: An item's shape as drawn, or null when it is not (hidden, folded away).
  function wbMarkShape(kind, item) {
    if (wbItemHidden(kind, item)) return null;
    if (kind !== "sketch" && !wbItemElement(kind, item.id)?.offsetWidth) return null;
    const live = item._dragLiveD || item._liveD;
    const box = typeof live === "string" ? wbPathBBox(live) : wbItemBBox(kind, item);
    if (!box) return null;
    //: A sketch's turn is in its path already.
    const turn = kind === "sketch" ? 0 : item.rotation || 0;
    const quarter = Math.round(turn / 90);
    let w = box.maxX - box.minX, h = box.maxY - box.minY;
    if (quarter % 2) [w, h] = [h, w];
    const shape = { cx: (box.minX + box.maxX) / 2, cy: (box.minY + box.maxY) / 2, w, h, a: ((turn - quarter * 90) * Math.PI) / 180, box };
    if (kind === "sketch") shape.d = live || wbSketchParsedData(item)?.d;
    return shape;
  }

  //: A drawing's ink as 201 points along its path, kept per path.
  const wbMarkInkCache = new Map();
  function wbMarkOutline(d) {
    let points = wbMarkInkCache.get(d);
    if (points) return points;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", d);
    const length = path.getTotalLength();
    points = Array.from({ length: 201 }, (_, i) => path.getPointAtLength((length * i) / 200)).map(({ x, y }) => [x, y]);
    if (wbMarkInkCache.size > 400) wbMarkInkCache.clear();
    wbMarkInkCache.set(d, points);
    return points;
  }

  //: A drawing's corner is a point on its ink: the one nearest that corner of its box (a
  //: circle's box corner is off the circle by 41% of its radius).
  function wbMarkInk(shape, sx, sy) {
    const x = sx > 0 ? shape.box.maxX : shape.box.minX, y = sy > 0 ? shape.box.minY : shape.box.maxY;
    const [px, py] = wbMarkOutline(shape.d).reduce((best, at) => (Math.hypot(at[0] - x, at[1] - y) < Math.hypot(best[0] - x, best[1] - y) ? at : best));
    return { x: px, y: py };
  }

  wbPaintCommentMarks.shape = wbMarkShape;

  //: One paint's reading of the board: the zoom, what lies over what, and the marks
  //: placed so far (`take`: a mark placed by an earlier paint, the lock's).
  wbPaintCommentMarks.pass = () => {
    const k = d3.zoomTransform(wbInstances.container()).k || 1;
    const shapes = new Map();
    const taken = [];
    //: A finger's resize grip reaches further in.
    const grip = matchMedia("(pointer: coarse)").matches ? 12 : 6;
    let stack = null, ranks = null;
    const shapeOf = (kind, item) => {
      const key = wbMultiKey(kind, item.id);
      if (!shapes.has(key)) shapes.set(key, wbMarkShape(kind, item));
      return shapes.get(key);
    };
    const rank = (kind, item) => {
      if (!stack) {
        stack = wbStackOrder();
        ranks = new Map(stack.map((entry, i) => [entry.key, i]));
      }
      return ranks.get(wbMultiKey(kind, item.id)) ?? stack.length;
    };
    //: What an object hides, as `{ points, shape, x0, y0, x1, y1 }`; null for a frame
    //: (it is behind what is on it) and for a drawing that is mostly air.
    const solid = (entry) => {
      if (entry.solid !== undefined) return entry.solid;
      const { kind, item } = entry;
      const fills = kind !== "sketch" || wbMarkFills(wbSketchParsedData(item));
      const shape = fills && item.kind !== "frame" ? shapeOf(kind, item) : null;
      const points = shape && (shape.d ? wbMarkOutline(shape.d) : wbMarkCorners(shape));
      const xs = points?.map((p) => p[0]), ys = points?.map((p) => p[1]);
      return (entry.solid = points ? { points, shape, x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) } : null);
    };
    //: The objects near a shape, above it and below.
    const around = (kind, item, shape) => {
      const own = rank(kind, item);
      const reach = 48 / k + Math.max(shape.w, shape.h) / 2;
      const over = [], under = [];
      stack.forEach((entry, i) => {
        const near = i !== own && solid(entry);
        if (near && near.x0 < shape.cx + reach && near.x1 > shape.cx - reach && near.y0 < shape.cy + reach && near.y1 > shape.cy - reach) (i > own ? over : under).push(near);
      });
      return { over, under };
    };
    //: `pin` moved to where `mark` (of `size` screen px) goes; null when it is not drawn:
    //: the item is not, or the mark folds and has no dot (`dots`: the count alone).
    const mark = (pin, button, kind, item, size, { sx = 1, sy = 1, dots = false } = {}) => {
      const shape = shapeOf(kind, item);
      let at = null;
      if (shape) {
        const straddle = wbIsMap() && WB_MAP_KINDS.has(item.kind);
        const ink = shape.d
          ? { inkAt: (x, y) => wbMarkInk(shape, x, y), spare: [150, 50, 170, 30].map((i) => wbMarkOutline(shape.d)[i]).map(([x, y]) => ({ x, y })) }
          : {};
        const drawn = shape.d ? { ...shape, closed: /z\s*$/i.test(shape.d) } : shape;
        at = wbMarkSpot(drawn, k, size, { sx, sy, straddle, grip, dots, taken, ...ink, ...around(kind, item, shape) });
        if (at.dot && !dots) at = null;
      }
      pin.hidden = !at;
      pin.wbBox = null;
      if (!at) return null;
      pin.classList.toggle("is-covered", at.covered);
      if (!at.covered) taken.push((pin.wbBox = wbMarkBox(at, k)));
      pin.style.left = `${at.x}px`;
      pin.style.top = `${at.y}px`;
      button.classList.toggle("is-dot", Boolean(at.dot));
      //: The press area is the `::after`: a dot's is sized in `em` of this font, a pill's
      //: by the floor it reads, set for this item (a small one caps it).
      button.style.width = button.style.height = at.dot ? `${at.dot}px` : "";
      button.style.fontSize = at.dot ? `${at.hit}px` : "";
      button.style.pointerEvents = at.hit ? "" : "none";
      button.style.setProperty("--target-min", at.dot ? "" : `${at.hit}px`);
      return at;
    };
    return { k, grip, mark, rank, take: (box) => box && taken.push(box) };
  };
})();
