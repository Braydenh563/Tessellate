(() => {
  // whiteboard-marks.js: where a board's marks sit (the comment count, the lock and the link mark).
  // Wrapped, and no name of its own on `window`: `whiteboard-comments.js` loads first, and this file hangs
  // `shape` and `pass` on `wbPaintCommentMarks`, which that file and the locks call at run time.
  //: --- Where the marks sit (L-general-3291) ------------------------------------
  //: MARK-PLACE-BEGIN (pure: tests/test_wb_comment_badge.py runs it in node)
  //: The owner: "bit hard to tell which object the comment is attached to". Each mark is
  //: **inside its own object's corner**, so it touches no neighbour before that object, and
  //: folds to a dot where the object is small on screen. A shape is `{cx, cy, w, h, a}` in
  //: board units (`a`: the tilt left after quarter turns); `size` is the mark's, in screen
  //: px. `sx` -1 is the left corner, `sy` -1 the bottom one, `used` what the corner already
  //: holds, `straddle` a short object full of words (a map topic): half out of its top edge.
  function wbMarkPlace(shape, k, size, { sx = 1, sy = 1, used = 0, straddle = false, grip = 6 } = {}) {
    const { cx, cy, w, h, a = 0, ink, closed } = shape;
    const onW = w * k, onH = h * k;
    const edge = straddle && onW >= 72 && onH >= 24;
    const full = edge || (onW >= 96 && onH >= 44);
    const dot = full ? 0 : Math.max(6, Math.min(10, Math.round(Math.min(onW, onH) / 2)));
    const [mw, mh] = dot ? [dot, dot] : size;
    //: `grip` px in from the corner: clear of the resize grip standing on it.
    const pad = dot ? 1 : grip;
    //: A dot's press area: 24px, but never more than half a small object, which stays its own.
    const hit = dot ? Math.max(dot + 4, Math.min(24, Math.min(onW, onH) / 2)) : 0;
    //: An open line has no inside: its mark sits on the ink.
    if (ink && !closed) return { x: ink.x - (sx * used) / k, y: ink.y, dot, hit };
    //: How far in from the corner the middle goes, on each of the shape's own axes.
    const cos = Math.cos(a), sin = Math.sin(a);
    const inX = ((mw * Math.abs(cos) + mh * Math.abs(sin)) / 2 + pad + used) / k;
    const inY = edge ? 0 : ((mw * Math.abs(sin) + mh * Math.abs(cos)) / 2 + pad) / k;
    const u0 = ink ? ink.x - cx : (sx * w) / 2, v0 = ink ? ink.y - cy : (-sy * h) / 2;
    const u = Math.sign(u0) * Math.max(0, Math.abs(u0) - inX), v = Math.sign(v0) * Math.max(0, Math.abs(v0) - inY);
    return { x: cx + u * cos - v * sin, y: cy + u * sin + v * cos, dot, hit };
  }

  //: Whether a board point is under a shape.
  function wbMarkCovers({ cx, cy, w, h, a = 0 }, x, y) {
    const dx = x - cx, dy = y - cy;
    return Math.abs(dx * Math.cos(a) + dy * Math.sin(a)) <= w / 2 && Math.abs(dy * Math.cos(a) - dx * Math.sin(a)) <= h / 2;
  }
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

  //: A drawing's corner is a point on its ink: the one nearest that corner of its box (a
  //: circle's box corner is off the circle by 41% of its radius). Kept per path.
  const wbMarkInkCache = new Map();
  function wbMarkInk(shape, sx, sy) {
    const key = `${sx},${sy} ${shape.d}`;
    let found = wbMarkInkCache.get(key);
    if (found) return found;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", shape.d);
    const length = path.getTotalLength();
    const x = sx > 0 ? shape.box.maxX : shape.box.minX, y = sy > 0 ? shape.box.minY : shape.box.maxY;
    let best = Infinity;
    for (let i = 0; i <= 200; i++) {
      const at = path.getPointAtLength((length * i) / 200);
      const away = Math.hypot(at.x - x, at.y - y);
      if (away < best) {
        best = away;
        found = { x: at.x, y: at.y };
      }
    }
    if (wbMarkInkCache.size > 400) wbMarkInkCache.clear();
    wbMarkInkCache.set(key, found);
    return found;
  }

  wbPaintCommentMarks.shape = wbMarkShape;

  //: One paint's reading of the board: the zoom, and what lies over what. A corner under
  //: another card or box is not used, or the mark would read as that one's.
  wbPaintCommentMarks.pass = () => {
    const k = d3.zoomTransform(wbInstances.container()).k || 1;
    const shapes = new Map();
    //: A finger's resize grip reaches further in.
    const grip = matchMedia("(pointer: coarse)").matches ? 12 : 6;
    let stack = null;
    const shapeOf = (kind, item) => {
      const key = wbMultiKey(kind, item.id);
      if (!shapes.has(key)) shapes.set(key, wbMarkShape(kind, item));
      return shapes.get(key);
    };
    const under = (key, x, y) => {
      stack ??= wbStackOrder();
      for (let i = stack.length - 1; i >= 0 && stack[i].key !== key; i--) {
        const { kind, item } = stack[i];
        //: A frame is behind what is on it, and a drawing is mostly air.
        if (kind === "sketch" || item.kind === "frame") continue;
        const shape = shapeOf(kind, item);
        if (shape && wbMarkCovers(shape, x, y)) return true;
      }
      return false;
    };
    //: `pin` moved to where `mark` (of `size` screen px) goes; null when the item is not drawn.
    const mark = (pin, button, kind, item, size, { sx = 1, sy = 1, used = 0 } = {}) => {
      const shape = shapeOf(kind, item);
      pin.hidden = !shape;
      if (!shape) return null;
      const key = wbMultiKey(kind, item.id);
      const straddle = wbIsMap() && WB_MAP_KINDS.has(item.kind);
      let at = null;
      for (const [x, y] of [[sx, sy], [-sx, sy], [sx, -sy], [-sx, -sy]]) {
        const ink = shape.d ? wbMarkInk(shape, x, y) : null;
        const tried = wbMarkPlace(ink ? { ...shape, ink, closed: /z\s*$/i.test(shape.d) } : shape, k, size, { sx: x, sy: y, used, straddle, grip });
        at ??= tried;
        if (!under(key, tried.x, tried.y)) {
          at = tried;
          break;
        }
      }
      pin.style.left = `${at.x}px`;
      pin.style.top = `${at.y}px`;
      button.classList.toggle("is-dot", Boolean(at.dot));
      //: A dot's press area is its `::after`, sized in `em` of this font.
      button.style.width = button.style.height = at.dot ? `${at.dot}px` : "";
      button.style.fontSize = at.dot ? `${at.hit}px` : "";
      return at;
    };
    return { k, grip, mark };
  };
})();
