// sketch-select.js: what the quick sketch can take hold of: a mark, a box of them, a pasted or dropped picture. Pick,
// move, resize, copy, cut, paste, delete (the owner, 2026-12-22: "expanded a bit").
//
// `S.sel` is a selection in hand: `ops` the marks held, `rest` the page without them, `from` the box they fill on the page
// and `at` where they are now. Nothing on the page changes until it lands, so one move, however many steps it took, is one
// Undo; a selection looked at and let go is none. A mark the box cuts through is cut there (`ink.split`).
//
// `SketchParts.select(P)` is called by sketch-pad.js as it builds.

(() => {
  "use strict";
  const parts = (window.SketchParts = window.SketchParts || {});
  const MARK = "application/x-quick-sketch";
  const CORNERS = [[0, 0], [1, 0], [1, 1], [0, 1]];

  //: The box a corner pulled to (x, y) makes, the opposite corner still. Its shape is kept unless `free`; never through
  //: itself, never under 4.
  function pulled(from, corner, x, y, free) {
    const [cx, cy] = CORNERS[corner];
    const [ax, ay] = [from.x + from.w * (1 - cx), from.y + from.h * (1 - cy)];
    let w = Math.max(4, cx ? x - ax : ax - x);
    let h = Math.max(4, cy ? y - ay : ay - y);
    if (!free) {
      const k = Math.max(w / from.w, h / from.h, 4 / from.w, 4 / from.h);
      [w, h] = [from.w * k, from.h * k];
    }
    return { x: cx ? ax : ax - w, y: cy ? ay : ay - h, w, h };
  }

  Object.assign(parts, { grip: { pulled } });

  //: The pad this file is part of, and what it builds with: one pad stands at a time (sketch-pad.js), so its parts are
  //: this file's own functions.
  let P = null;
  let { S } = {};
  const { ink } = parts;
  let clip = null;

  const inBox = (b, p, slack = 0) => p.x >= b.x - slack && p.x <= b.x + b.w + slack && p.y >= b.y - slack && p.y <= b.y + b.h + slack;
  const same = (a, b) => a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h;
  const moved = (sel) => sel.fresh || !same(sel.from, sel.at);

  // In hand

  function hold(ops, rest, extra = {}) {
    const from = ink.boxOf(ops);
    S.sel = { ops, rest, from, at: { ...from }, ...extra };
    draw();
  }

  //: The marks held, painted once and then moved as one picture: a hundred strokes follow the pointer as lightly as one.
  function image(sel) {
    if (sel.img) return sel.img;
    sel.img = P.canvas(Math.max(1, sel.from.w * ink.RES), Math.max(1, sel.from.h * ink.RES));
    const ctx = sel.img.getContext("2d");
    ctx.setTransform(ink.RES, 0, 0, ink.RES, -sel.from.x * ink.RES, -sel.from.y * ink.RES);
    for (const op of sel.ops) ink.paint(ctx, op, P.env());
    return sel.img;
  }

  function draw() {
    const sel = S.sel;
    P.clearPreview();
    P.inHand();
    if (!sel) return;
    const up = moved(sel);
    P.paintInk(up ? sel.rest : S.doc.ops);
    const ctx = S.el.previewCtx;
    if (up) ctx.drawImage(image(sel), sel.at.x, sel.at.y, sel.at.w, sel.at.h);
    frame(ctx, sel.at, true);
  }

  //: The dashed box in dark and light, seen on any paper, and its four corners.
  function frame(ctx, b, corners) {
    const px = 1 / S.zoom;
    ctx.save();
    ctx.lineWidth = px;
    ctx.setLineDash([6 * px, 4 * px]);
    for (const [colour, offset] of [["#1f2430", 0], ["#ffffff", 6 * px]]) {
      ctx.strokeStyle = colour;
      ctx.lineDashOffset = offset;
      ctx.strokeRect(b.x, b.y, b.w, b.h);
    }
    ctx.setLineDash([]);
    ctx.fillStyle = "#ffffff";
    ctx.strokeStyle = "#1f2430";
    for (const [cx, cy] of corners ? CORNERS : []) {
      ctx.beginPath();
      ctx.arc(b.x + b.w * cx, b.y + b.h * cy, 5 * px, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    ctx.restore();
  }

  //: The mark under the pointer, the top one first: its paint for a line or a picture, its box for text.
  function under(p) {
    const slack = 5 / Math.min(1, S.zoom);
    for (let i = S.doc.ops.length - 1; i >= 0; i -= 1) {
      const op = S.doc.ops[i];
      if (!inBox(ink.box(op), p, slack)) continue;
      if (op.t === "text" || ink.touches(op, p, slack, P.env())) return i;
    }
    return -1;
  }

  const without = (at) => S.doc.ops.filter((_, i) => i !== at);

  // The pointer

  function down(p, e) {
    const sel = S.sel;
    const reach = (e.pointerType === "touch" ? 22 : 11) / S.zoom;
    const corner = sel ? CORNERS.findIndex(([cx, cy]) => Math.hypot(p.x - sel.at.x - sel.at.w * cx, p.y - sel.at.y - sel.at.h * cy) <= reach) : -1;
    if (corner >= 0) {
      S.drag = { kind: "grip", corner, was: { ...sel.at } };
      return;
    }
    if (!sel || !inBox(sel.at, p)) {
      land();
      const at = under(p);
      if (at < 0) {
        S.drag = { kind: "marquee", x0: p.x, y0: p.y };
        return;
      }
      hold([S.doc.ops[at]], without(at));
    }
    S.drag = { kind: "move", x0: p.x, y0: p.y, was: { ...S.sel.at } };
  }

  function move(p) {
    const d = S.drag;
    S.sel.at = { ...d.was, x: Math.round(d.was.x + p.x - d.x0), y: Math.round(d.was.y + p.y - d.y0) };
    //: A press that never moved keeps the place it had, to the fraction.
    if (Math.abs(p.x - d.x0) < 1 && Math.abs(p.y - d.y0) < 1) S.sel.at = { ...d.was };
    draw();
  }

  function resize(p, e) {
    const free = e.shiftKey && !S.sel.ops.some((op) => op.t === "text");
    S.sel.at = pulled(S.drag.was, S.drag.corner, p.x, p.y, free);
    draw();
    P.showBox(`${Math.round(S.sel.at.w)} × ${Math.round(S.sel.at.h)}`);
  }

  const marquee = (p) => ink.spBox(S.drag.x0, S.drag.y0, Math.max(0, Math.min(S.doc.w, p.x)), Math.max(0, Math.min(S.doc.h, p.y)));

  function sweep(p) {
    const b = marquee(p);
    P.clearPreview();
    frame(S.el.previewCtx, b, false);
    P.showBox(`${Math.round(b.w)} × ${Math.round(b.h)}`);
  }

  function take(p, _e, d) {
    S.drag = d;
    const b = marquee(p);
    S.drag = null;
    P.clearPreview();
    if (b.w < 2 || b.h < 2) return;
    const { inside, outside } = ink.split(S.doc.ops, b, P.env());
    if (inside.length) hold(inside, outside);
    else P.say("Nothing in that box.");
  }

  // What is done with it

  function drop() {
    S.sel = null;
    P.clearPreview();
    P.paintInk(S.doc.ops);
    P.inHand();
  }

  function land() {
    const sel = S.sel;
    if (!sel) return false;
    const ops = moved(sel) ? [...sel.rest, ...sel.ops.map((op) => ink.fit(op, sel.from, sel.at))] : null;
    drop();
    if (ops) P.change({ ops });
    return true;
  }

  function remove() {
    const sel = S.sel;
    if (!sel) return false;
    drop();
    if (sel.rest.length !== S.doc.ops.length || !sel.fresh) P.change({ ops: sel.rest });
    return true;
  }

  function all() {
    P.setTool("select");
    land();
    if (S.doc.ops.length) hold([...S.doc.ops], []);
    else P.say("Nothing to select yet.");
  }

  function nudge(dx, dy) {
    Object.assign(S.sel.at, { x: S.sel.at.x + dx, y: S.sel.at.y + dy });
    draw();
  }

  //: A mark or a picture laid on the page in hand, to be put where it belongs before it lands.
  function float(ops, box) {
    P.setTool("select");
    land();
    hold(ops, S.doc.ops, { fresh: true });
    S.sel.at = box || S.sel.at;
    draw();
  }

  //: A picture at its own size, or at most four fifths of the page, in the middle.
  function picture(src) {
    const { doc } = S;
    const k = Math.min(1, (doc.w * 0.8) / src.width, (doc.h * 0.8) / src.height);
    const [w, h] = [src.width * k, src.height * k];
    float([{ t: "pic", x: (doc.w - w) / 2, y: (doc.h - h) / 2, w, h, src }]);
    P.say("Drag it into place, or a corner to resize it.");
  }

  // The clipboard: the browser's own copy, cut and paste, so the keys are the ones the person's system uses.

  function copy(e, cut) {
    if (!S.sel) return;
    const { ops, from, at } = S.sel;
    clip = { ops: ops.map((op) => ink.fit(op, from, at)), key: String(Date.now()) };
    e.clipboardData.setData(MARK, clip.key);
    e.preventDefault();
    if (cut) remove();
    P.say(cut ? "Cut." : "Copied.");
  }

  //: What was copied last wins: a sketch's own marks while the clipboard still says so, else a picture from anywhere.
  function paste(e) {
    const file = [...(e.clipboardData?.files || [])].find((f) => f.type.startsWith("image/"));
    if (clip && e.clipboardData?.getData(MARK) === clip.key) {
      const b = ink.boxOf(clip.ops);
      const step = 16;
      float(clip.ops, { ...b, x: Math.min(b.x + step, S.doc.w - 20), y: Math.min(b.y + step, S.doc.h - 20) });
      clip = { ...clip, ops: clip.ops.map((op) => ink.fit(op, S.sel.from, S.sel.at)) };
    } else if (file) P.addPicture(file);
    else return;
    e.preventDefault();
  }

  parts.select = function sketchSelect(pad) {
    P = pad;
    ({ S } = pad);
    return { down, move, resize, sweep, take, land, remove, all, nudge, draw, drop, under, without, picture, copy, paste };
  };
})();
