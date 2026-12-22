// sketch-ink.js: the quick sketch's marks, and everything about them that needs no page (the owner, 2026-12-22: "can
// the quick sketch feature be enhanced and redesigned somewhat and expanded a bit??").
//
// The pad drew straight into pixels, so a saved sketch could only be painted over. Now each mark is kept as what it is
// (a pencil line, a box, some text, a picture) in a list, and the pixels are that list painted in order. That one change
// carries the rest: Undo is an earlier list, a sketch opens again with its marks, a moved shape stays sharp, and "Open on
// a board" hands the board real items.
//
// A mark is a plain object, never changed once it is on the page (Undo holds the same ones):
//   pencil, brush, highlighter  c w pts [[x, y, pressure]] pen
//   line, arrow                 c w x1 y1 x2 y2
//   rect, ellipse               c f m w x y bw bh     (m: outline, both or fill)
//   poly                        c f m w pts [[x, y]]
//   text                        c s x y w h text
//   pic                         x y w h src           (a canvas: a picture, a fill, or what an eraser left)
//
// The pad hands it a canvas context to paint on; nothing here reads the document, so node runs it
// (tests/test_sketch_ink_1222.py) and tools/sketch-standalone/ loads it as it is.

(() => {
  "use strict";
  const parts = (window.SketchParts = window.SketchParts || {});
  const STROKES = new Set(["pencil", "brush", "highlighter"]);
  const FILL_TOLERANCE = 32;

  // --- Geometry (tests/test_sketch_pad.py) -----------------------------------------------

  //: The box a drag from (x0, y0) to (x, y) draws: corner to corner, or with
  //: Alt the press is the centre; Shift makes the sides equal, keeping the
  //: direction of the drag so the shape grows towards the pointer.
  function spBox(x0, y0, x, y, mods = {}) {
    let dx = x - x0;
    let dy = y - y0;
    if (mods.shift) {
      const side = Math.max(Math.abs(dx), Math.abs(dy));
      dx = Math.sign(dx || 1) * side;
      dy = Math.sign(dy || 1) * side;
    }
    if (mods.alt) return { x: x0 - Math.abs(dx), y: y0 - Math.abs(dy), w: 2 * Math.abs(dx), h: 2 * Math.abs(dy) };
    return { x: Math.min(x0, x0 + dx), y: Math.min(y0, y0 + dy), w: Math.abs(dx), h: Math.abs(dy) };
  }

  //: The point at the same distance from (x0, y0) on the nearest multiple of
  //: 45 degrees.
  function spSnap45(x0, y0, x, y) {
    const step = Math.PI / 4;
    const angle = Math.round(Math.atan2(y - y0, x - x0) / step) * step;
    const d = Math.hypot(x - x0, y - y0);
    return { x: x0 + Math.round(Math.cos(angle) * d * 1000) / 1000, y: y0 + Math.round(Math.sin(angle) * d * 1000) / 1000 };
  }

  //: A line's two ends: Shift snaps the far end, Alt mirrors it through the
  //: press so the press is the middle.
  function spLineEnds(x0, y0, x, y, mods = {}) {
    const end = mods.shift ? spSnap45(x0, y0, x, y) : { x, y };
    const start = mods.alt ? { x: 2 * x0 - end.x, y: 2 * y0 - end.y } : { x: x0, y: y0 };
    return { x1: start.x, y1: start.y, x2: end.x, y2: end.y };
  }

  //: An arrow's shaft and head. The shaft stops at the head's base: run to
  //: the tip, its round cap poked out past a thick arrow's point. A head
  //: longer than the line shrinks to it, so it never reaches behind the start.
  function spArrow(l, size) {
    const angle = Math.atan2(l.y2 - l.y1, l.x2 - l.x1);
    const len = Math.min(size * 3 + 8, Math.hypot(l.x2 - l.x1, l.y2 - l.y1));
    const wing = (turn) => ({ x: l.x2 - len * Math.cos(angle + turn), y: l.y2 - len * Math.sin(angle + turn) });
    const back = len * Math.cos(Math.PI / 6);
    const shaft = { x1: l.x1, y1: l.y1, x2: l.x2 - back * Math.cos(angle), y2: l.y2 - back * Math.sin(angle) };
    return { shaft, head: [{ x: l.x2, y: l.y2 }, wing(-Math.PI / 6), wing(Math.PI / 6)] };
  }

  //: The brush's outline as [x, y] points from the host's `getStroke` (perfect-freehand, handed in so the pad stays
  //: self-contained); [] without one. A pen's pressure is kept, a mouse's simulated from speed (L-whiteboard-107).
  function spBrushRing(getStroke, points, size, pen, last = false) {
    if (!getStroke || !points.length) return [];
    return getStroke(points, { size: size * 1.4, thinning: 0.5, smoothing: 0.55, streamline: 0.4, simulatePressure: !pen, last });
  }

  // --- The bucket ---------------------------------------------------------------------------

  //: The pixels a fill from (sx, sy) reaches: every 4-connected pixel whose
  //: colour is within `tol` of the seed's on each channel, then one pixel
  //: more, so the fill tucks under an antialiased edge instead of leaving a
  //: pale seam inside it. A scanline walk over typed arrays.
  function spFloodMask(data, w, h, sx, sy, tol = FILL_TOLERANCE) {
    const mask = new Uint8Array(w * h);
    const p0 = (sy * w + sx) * 4;
    const seed = [data[p0], data[p0 + 1], data[p0 + 2], data[p0 + 3]];
    const near = (i) => {
      const p = i * 4;
      return Math.abs(data[p] - seed[0]) <= tol && Math.abs(data[p + 1] - seed[1]) <= tol
        && Math.abs(data[p + 2] - seed[2]) <= tol && Math.abs(data[p + 3] - seed[3]) <= tol;
    };
    const stack = [sx, sy];
    while (stack.length) {
      const y = stack.pop();
      let x = stack.pop();
      let i = y * w + x;
      if (mask[i]) continue;
      while (x > 0 && !mask[i - 1] && near(i - 1)) { x -= 1; i -= 1; }
      spFillRun(mask, near, stack, w, h, x, y);
    }
    return spGrow(mask, w, h);
  }

  //: One run of a scanline fill, rightwards from (x, y), queueing the first
  //: pixel of each run above and below it.
  function spFillRun(mask, near, stack, w, h, x, y) {
    let up = false;
    let down = false;
    for (let i = y * w + x; x < w && !mask[i] && near(i); x += 1, i += 1) {
      mask[i] = 1;
      if (y > 0) {
        const open = !mask[i - w] && near(i - w);
        if (open && !up) stack.push(x, y - 1);
        up = open;
      }
      if (y < h - 1) {
        const open = !mask[i + w] && near(i + w);
        if (open && !down) stack.push(x, y + 1);
        down = open;
      }
    }
  }

  function spGrow(mask, w, h) {
    const out = mask.slice();
    for (let y = 0; y < h; y += 1) {
      for (let x = 0; x < w; x += 1) {
        const i = y * w + x;
        if (mask[i]) continue;
        if ((x > 0 && mask[i - 1]) || (x < w - 1 && mask[i + 1]) || (y > 0 && mask[i - w]) || (y < h - 1 && mask[i + w])) out[i] = 1;
      }
    }
    return out;
  }

  // --- Boxes ----------------------------------------------------------------------------------

  function around(points, pad) {
    let [x1, y1, x2, y2] = [Infinity, Infinity, -Infinity, -Infinity];
    for (const [x, y] of points) {
      if (x < x1) x1 = x;
      if (x > x2) x2 = x;
      if (y < y1) y1 = y;
      if (y > y2) y2 = y;
    }
    return { x: x1 - pad, y: y1 - pad, w: x2 - x1 + 2 * pad, h: y2 - y1 + 2 * pad };
  }

  //: The box that holds all of a mark's paint: its line's width, an arrow's wings and a brush's swell included.
  function box(op) {
    if (op.t === "pic" || op.t === "text") return { x: op.x, y: op.y, w: op.w, h: op.h };
    if (STROKES.has(op.t)) return around(op.pts, op.w * (op.t === "brush" ? 1 : 0.71) + 2);
    if (op.t === "poly") return around(op.pts, op.w / 2 + 2);
    if (op.t === "rect" || op.t === "ellipse") return around([[op.x, op.y], [op.x + op.bw, op.y + op.bh]], op.w / 2 + 2);
    const ends = [[op.x1, op.y1], [op.x2, op.y2]];
    if (op.t === "arrow") ends.push(...spArrow(op, op.w).head.map((p) => [p.x, p.y]));
    return around(ends, op.w / 2 + 2);
  }

  const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  const holds = (a, b) => b.x >= a.x && b.y >= a.y && b.x + b.w <= a.x + a.w && b.y + b.h <= a.y + a.h;

  function union(boxes) {
    return around(boxes.flatMap((b) => [[b.x, b.y], [b.x + b.w, b.y + b.h]]), 0);
  }

  function boxOf(ops) {
    return ops.length ? union(ops.map(box)) : null;
  }

  // --- Changing marks -------------------------------------------------------------------------

  //: Turns the marks a box touched into one picture of what is on the page now, for the changes a shape cannot carry (an
  //: eraser through it, a piece of it moved away). The box grows until no other mark overlaps it, so the picture takes
  //: exactly those marks' place and nothing else changes. `grab(box)` reads the pixels: a `pic`, or null for none left.
  function collapse(ops, dirty, grab) {
    const hit = new Set();
    let area = dirty;
    for (let grew = true; grew;) {
      grew = false;
      for (const op of ops) {
        if (hit.has(op) || !meets(area, box(op))) continue;
        hit.add(op);
        area = union([area, box(op)]);
        grew = true;
      }
    }
    if (!hit.size) return ops;
    const baked = grab(boxOf([...hit]));
    const at = ops.findIndex((op) => hit.has(op));
    const out = ops.filter((op) => !hit.has(op));
    if (baked) out.splice(ops.slice(0, at).filter((op) => !hit.has(op)).length, 0, baked);
    return out;
  }

  //: A mark carried from one box to another: moved, and scaled when the boxes differ in size.
  function fit(op, from, to) {
    const sx = to.w / (from.w || 1);
    const sy = to.h / (from.h || 1);
    const px = (x) => to.x + (x - from.x) * sx;
    const py = (y) => to.y + (y - from.y) * sy;
    const scale = Math.sqrt(Math.abs(sx * sy));
    const next = { ...op };
    if (op.pts) next.pts = op.pts.map(([x, y, ...rest]) => [px(x), py(y), ...rest]);
    if ("x" in op) Object.assign(next, { x: px(op.x), y: py(op.y) });
    if ("bw" in op) Object.assign(next, { bw: op.bw * sx, bh: op.bh * sy });
    if ("x1" in op) Object.assign(next, { x1: px(op.x1), y1: py(op.y1), x2: px(op.x2), y2: py(op.y2) });
    if (op.t === "text" || op.t === "pic") Object.assign(next, { w: op.w * sx, h: op.h * sy });
    else next.w = op.w * scale;
    if (op.s) next.s = op.s * sy;
    return next;
  }

  //: A line within four degrees of level, upright or a diagonal was meant to be: it is turned to it about its middle.
  function steady(l) {
    const angle = Math.atan2(l.y2 - l.y1, l.x2 - l.x1);
    const step = Math.PI / 4;
    const near = Math.round(angle / step) * step;
    if (Math.abs(angle - near) > Math.PI / 45) return l;
    const half = Math.hypot(l.x2 - l.x1, l.y2 - l.y1) / 2;
    const [cx, cy] = [(l.x1 + l.x2) / 2, (l.y1 + l.y2) / 2];
    const [dx, dy] = [Math.cos(near) * half, Math.sin(near) * half];
    return { x1: cx - dx, y1: cy - dy, x2: cx + dx, y2: cy + dy };
  }

  //: A box nearly as wide as it is tall was meant to be square, a ring round.
  function even(b) {
    if (Math.abs(b.bw - b.bh) > 0.12 * Math.max(b.bw, b.bh)) return b;
    const side = (b.bw + b.bh) / 2;
    return { x: b.x + (b.bw - side) / 2, y: b.y + (b.bh - side) / 2, bw: side, bh: side };
  }

  //: A held stroke as the clean shape it was drawn as, in its own colour and width, or null when it is not one.
  //: `recognise` is ink-shapes.js's; its answer is a path, whose numbers are all this needs.
  function tidy(stroke, recognise) {
    const found = recognise?.(stroke.pts);
    if (!found) return null;
    const n = (found.d.match(/-?[\d.]+/g) || []).map(Number);
    const ink = { c: stroke.c, w: stroke.w };
    if (found.kind === "line" || found.kind === "arrow") return { t: found.kind, ...ink, ...steady({ x1: n[0], y1: n[1], x2: n[2], y2: n[3] }) };
    const shape = { ...ink, f: stroke.c, m: "outline" };
    if (found.kind === "rect") return { t: "rect", ...shape, ...even({ x: n[0], y: n[1], bw: n[2], bh: n[3] }) };
    if (found.kind === "ellipse") return { t: "ellipse", ...shape, ...even({ x: n[0], y: n[1] - n[3], bw: 2 * n[2], bh: 2 * n[3] }) };
    const pts = [];
    for (let i = 0; i + 1 < n.length; i += 2) pts.push([n[i], n[i + 1]]);
    return { t: "poly", ...shape, pts };
  }

  // --- Painting ---------------------------------------------------------------------------------

  function trace(ctx, pts) {
    ctx.beginPath();
    pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    //: A press that never moved is a dot.
    if (pts.length === 1) ctx.lineTo(pts[0][0] + 0.01, pts[0][1]);
  }

  //: With no `getStroke` the brush is a curve through the midpoints with a soft edge.
  function softBrush(ctx, op) {
    ctx.shadowBlur = Math.min(8, op.w / 2);
    ctx.shadowColor = op.c;
    const [first, ...rest] = op.pts;
    ctx.beginPath();
    ctx.moveTo(first[0], first[1]);
    if (!rest.length) ctx.lineTo(first[0] + 0.01, first[1]);
    let last = first;
    for (const p of rest) {
      ctx.quadraticCurveTo(last[0], last[1], (last[0] + p[0]) / 2, (last[1] + p[1]) / 2);
      last = p;
    }
    ctx.stroke();
  }

  const PAINT = {
    pencil(ctx, op) {
      trace(ctx, op.pts);
      ctx.stroke();
    },
    brush(ctx, op, env) {
      const ring = spBrushRing(env.getStroke, op.pts, op.w, op.pen, op.done);
      if (!ring.length) return softBrush(ctx, op);
      trace(ctx, ring);
      ctx.closePath();
      ctx.fill();
      return undefined;
    },
    //: One band at one strength wherever it crosses itself: a single path.
    highlighter(ctx, op, env) {
      ctx.lineCap = "square";
      ctx.globalAlpha = env.highlighter.alpha;
      ctx.globalCompositeOperation = env.highlighter.blendOnLight || "multiply";
      trace(ctx, op.pts);
      ctx.stroke();
    },
    line(ctx, op) {
      trace(ctx, [[op.x1, op.y1], [op.x2, op.y2]]);
      ctx.stroke();
    },
    arrow(ctx, op) {
      const { shaft, head } = spArrow(op, op.w);
      trace(ctx, [[shaft.x1, shaft.y1], [shaft.x2, shaft.y2]]);
      ctx.stroke();
      trace(ctx, head.map((p) => [p.x, p.y]));
      ctx.closePath();
      ctx.fill();
    },
    rect(ctx, op) {
      ctx.beginPath();
      ctx.rect(op.x, op.y, op.bw, op.bh);
      finish(ctx, op);
    },
    ellipse(ctx, op) {
      ctx.beginPath();
      ctx.ellipse(op.x + op.bw / 2, op.y + op.bh / 2, Math.max(0.5, op.bw / 2), Math.max(0.5, op.bh / 2), 0, 0, Math.PI * 2);
      finish(ctx, op);
    },
    poly(ctx, op) {
      trace(ctx, op.pts);
      if (op.open) return ctx.stroke();
      ctx.closePath();
      return finish(ctx, op);
    },
    text(ctx, op, env) {
      ctx.font = `${op.s}px ${env.font || "sans-serif"}`;
      ctx.textBaseline = "top";
      op.text.split("\n").forEach((line, i) => ctx.fillText(line, op.x + 2, op.y + 2 + i * op.s * 1.25));
    },
    pic(ctx, op) {
      ctx.drawImage(op.src, op.x, op.y, op.w, op.h);
    },
  };

  function finish(ctx, op) {
    ctx.fillStyle = op.f;
    if (op.m !== "outline") ctx.fill();
    if (op.m !== "fill") ctx.stroke();
  }

  //: `env`: { getStroke, highlighter, font }.
  function paint(ctx, op, env) {
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = op.w || 1;
    ctx.strokeStyle = ctx.fillStyle = op.c || "#000000";
    PAINT[op.t](ctx, op, env);
    ctx.restore();
  }

  Object.assign(parts, {
    ink: { spBox, spSnap45, spLineEnds, spArrow, spBrushRing, spFloodMask, box, boxOf, union, meets, holds, collapse, fit, tidy, paint, STROKES },
  });
})();
