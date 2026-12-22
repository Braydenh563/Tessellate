// sketch-file.js: the quick sketch's page as something to keep: inside its own PNG, so a saved sketch opens again with
// its marks (the owner, 2026-12-22), and as items for a board ("Open on a board"). Pure, and node-tested, like
// sketch-ink.js, which it adds to (`SketchParts.ink`).
//
// The page rides in the picture because the picture is what the note holds: no second file to lose, nothing for the
// server to know, and any other program shows the same image. A sketch saved before this has no page inside it and opens
// as a picture under the ink, as it always did.

(() => {
  "use strict";
  const { ink } = window.SketchParts;
  const { STROKES, spArrow } = ink;

  // --- The PNG ----------------------------------------------------------------------------

  //: Lower, lower, upper, UPPER: optional, private, and not safe to copy, so an image editor that changes the pixels drops
  //: it and the picture never carries a page it no longer shows.
  const CHUNK = "skET";
  const SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10];
  let table = null;

  function crc32(bytes) {
    table ||= Uint32Array.from({ length: 256 }, (_, n) => {
      let c = n;
      for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      return c >>> 0;
    });
    let crc = 0xffffffff;
    for (const b of bytes) crc = table[(crc ^ b) & 255] ^ (crc >>> 8);
    return (crc ^ 0xffffffff) >>> 0;
  }

  //: Each chunk as { name, start, end, data }, or [] when the bytes are not a PNG.
  function chunks(png) {
    if (SIGNATURE.some((b, i) => png[i] !== b)) return [];
    const view = new DataView(png.buffer, png.byteOffset, png.byteLength);
    const out = [];
    for (let at = 8; at + 12 <= png.length;) {
      const size = view.getUint32(at);
      const end = at + 12 + size;
      if (end > png.length) return [];
      out.push({ name: String.fromCharCode(...png.subarray(at + 4, at + 8)), start: at, end, data: png.subarray(at + 8, end - 4) });
      at = end;
    }
    return out;
  }

  //: The PNG with `text` inside it, in place of any page it already carried.
  function writePng(png, text) {
    const found = chunks(png);
    const last = found.find((c) => c.name === "IEND");
    if (!last) return png;
    const data = new TextEncoder().encode(text);
    const chunk = new Uint8Array(12 + data.length);
    const view = new DataView(chunk.buffer);
    view.setUint32(0, data.length);
    chunk.set([...CHUNK].map((c) => c.charCodeAt(0)), 4);
    chunk.set(data, 8);
    view.setUint32(8 + data.length, crc32(chunk.subarray(4, 8 + data.length)));
    const kept = found.filter((c) => c.name !== CHUNK && c !== last).map((c) => png.subarray(c.start, c.end));
    const pieces = [png.subarray(0, 8), ...kept, chunk, png.subarray(last.start, last.end)];
    const out = new Uint8Array(pieces.reduce((n, p) => n + p.length, 0));
    let at = 0;
    for (const piece of pieces) {
      out.set(piece, at);
      at += piece.length;
    }
    return out;
  }

  function readPng(png) {
    const chunk = chunks(png).find((c) => c.name === CHUNK);
    return chunk ? new TextDecoder().decode(chunk.data) : null;
  }

  // --- The page as text and back ------------------------------------------------------------

  const tenth = (n) => Math.round(n * 10) / 10;

  function tenths(op) {
    const out = { ...op };
    for (const [key, value] of Object.entries(op)) if (typeof value === "number") out[key] = tenth(value);
    if (op.pts) out.pts = op.pts.map(([x, y, p]) => (p === undefined ? [tenth(x), tenth(y)] : [tenth(x), tenth(y), Math.round(p * 100) / 100]));
    return out;
  }

  //: `toUrl(canvas)` gives a picture as a data URL.
  function pack(doc, toUrl) {
    const ops = doc.ops.map((op) => (op.t === "pic" ? { ...tenths(op), src: toUrl(op.src) } : tenths(op)));
    return JSON.stringify({ v: 1, w: doc.w, h: doc.h, paper: doc.paper, pattern: doc.pattern, under: doc.under ? toUrl(doc.under) : null, ops });
  }

  //: Where the picture under the ink lies: whole, in the middle of the page.
  function underBox(doc) {
    const k = Math.min(doc.w / doc.under.width, doc.h / doc.under.height);
    const [w, h] = [doc.under.width * k, doc.under.height * k];
    return { x: (doc.w - w) / 2, y: (doc.h - h) / 2, w, h };
  }

  //: A picture without what the marks over it hide or the page's edge cuts off. **A face under a black box must not still
  //: be in the file**: the person sees it gone, and a saved sketch is a picture they may hand to someone.
  function seen(src, b, above, env) {
    const over = above.filter((op) => ink.meets(ink.box(op), b));
    if (!over.length && ink.holds({ x: 0, y: 0, ...env.page }, b)) return src;
    const [w, h] = [src.width, src.height];
    const onPicture = (ctx) => ctx.setTransform(w / b.w, 0, 0, h / b.h, (-b.x * w) / b.w, (-b.y * h) / b.h);
    const cover = env.canvas(w, h).getContext("2d", { willReadFrequently: true });
    onPicture(cover);
    for (const op of over) ink.paint(cover, op, env);
    const out = env.canvas(w, h);
    const ctx = out.getContext("2d", { willReadFrequently: true });
    onPicture(ctx);
    ctx.beginPath();
    ctx.rect(0, 0, env.page.w, env.page.h);
    ctx.clip();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(src, 0, 0);
    const [left, hides] = [ctx.getImageData(0, 0, w, h), cover.getImageData(0, 0, w, h).data];
    //: Only full paint hides: a highlighter's band is seen through.
    for (let i = 3; i < hides.length; i += 4) if (hides[i] > 250) left.data.fill(0, i - 3, i + 1);
    ctx.putImageData(left, 0, 0);
    return out;
  }

  //: The paint of `mark` that `cover` (the page's size, every mark above drawn on it) hides, cleared from it. What is
  //: hidden: `all`, `some` that could be read, or nothing. Read as a cell of a text's line gone whole, or a quarter of a
  //: stroke: a line across a word, or one stroke over another, changes neither.
  function strip(mark, cover, op) {
    const { ctx, canvas, box: b } = mark;
    const [w, h] = [canvas.width, canvas.height];
    const own = ctx.getImageData(0, 0, w, h);
    const over = cover.getImageData(Math.round(b.x * ink.RES), Math.round(b.y * ink.RES), w, h).data;
    const [across, down] = op.t === "text" ? [0.3 * op.s * ink.RES, 1.25 * op.s * ink.RES] : [w, h];
    const cells = new Map();
    for (let i = 3, n = 0; i < own.data.length; i += 4, n += 1) {
      if (!own.data[i]) continue;
      const key = Math.floor((n % w) / across) + 1e4 * Math.floor(n / w / down);
      const cell = cells.get(key) || cells.set(key, { ink: 0, hid: 0 }).get(key);
      cell.ink += 1;
      if (over[i] <= 250) continue;
      cell.hid += 1;
      own.data[i] = 0;
    }
    ctx.putImageData(own, 0, 0);
    const all = [...cells.values()];
    if (all.every((c) => c.hid === c.ink)) return "all";
    if (op.t === "text") return all.some((c) => c.hid === c.ink) ? "some" : "";
    return ink.STROKES.has(op.t) && all.some((c) => c.hid * 4 >= c.ink) ? "some" : "";
  }

  //: The page as it may be kept in a file, only as far as it shows: a picture without its hidden part, a mark that is
  //: hidden whole left out, and words or handwriting partly blacked out kept as the pixels still to be seen.
  function shown(doc, env) {
    const cover = env.canvas(doc.w * ink.RES, doc.h * ink.RES).getContext("2d", { willReadFrequently: true });
    cover.setTransform(ink.RES, 0, 0, ink.RES, 0, 0);
    const kept = [];
    for (let i = doc.ops.length - 1; i >= 0; i -= 1) {
      const op = doc.ops[i];
      const above = doc.ops.slice(i + 1);
      if (op.t === "pic") kept.unshift({ ...op, src: seen(op.src, op, above, env) });
      else {
        const mark = above.some((o) => ink.meets(ink.box(o), ink.box(op))) ? ink.alone(op, env) : null;
        const hidden = mark ? strip(mark, cover, op) : "";
        const left = hidden === "some" ? ink.taken(mark, env) : op;
        if (hidden !== "all" && left) kept.unshift(left);
      }
      ink.paint(cover, op, env);
    }
    return { ...doc, ops: kept, under: doc.under && seen(doc.under, underBox(doc), doc.ops, env) };
  }

  const HEX = /^#[0-9a-f]{6}$/i;
  const PICTURE = /^data:image\/png;base64,[A-Za-z0-9+/]+=*$/;
  const MODES = new Set(["outline", "both", "fill"]);
  const finite = (...values) => values.every((v) => typeof v === "number" && Number.isFinite(v) && Math.abs(v) < 1e5);
  const points = (list, least) => Array.isArray(list) && list.length >= least && list.length < 50000 && list.every((p) => Array.isArray(p) && p.length >= 2 && finite(...p));
  const shaped = (op) => HEX.test(op.f) && MODES.has(op.m);

  //: What makes each kind of mark one this pad could have written.
  const VALID = {
    pencil: (op) => points(op.pts, 1),
    brush: (op) => points(op.pts, 1),
    highlighter: (op) => points(op.pts, 1),
    line: (op) => finite(op.x1, op.y1, op.x2, op.y2),
    arrow: (op) => finite(op.x1, op.y1, op.x2, op.y2),
    rect: (op) => shaped(op) && finite(op.x, op.y, op.bw, op.bh),
    ellipse: (op) => shaped(op) && finite(op.x, op.y, op.bw, op.bh),
    poly: (op) => shaped(op) && points(op.pts, 3),
    text: (op) => typeof op.text === "string" && op.text.length < 20000 && finite(op.x, op.y, op.h, op.s),
    pic: (op) => PICTURE.test(op.src) && finite(op.x, op.y, op.h),
  };

  function validOp(op) {
    if (!op || !Object.hasOwn(VALID, op.t) || !finite(op.w) || op.w < 0) return false;
    return (op.t === "pic" || HEX.test(op.c)) && VALID[op.t](op);
  }

  function validPage(doc) {
    return doc?.v === 1 && finite(doc.w, doc.h) && doc.w >= 100 && doc.h >= 100 && doc.w <= 2000 && doc.h <= 2000
      && Array.isArray(doc.ops) && doc.ops.length <= 20000 && doc.ops.every(validOp);
  }

  //: The page from its text, or null when it is not one of ours: a picture can come from anywhere, so a page is taken
  //: whole or not at all. `load(dataUrl)` turns each picture back into a canvas.
  async function unpack(text, load) {
    let doc = null;
    try {
      doc = JSON.parse(text);
    } catch {
      return null;
    }
    if (!validPage(doc)) return null;
    try {
      const ops = await Promise.all(doc.ops.map(async (op) => (op.t === "pic" ? { ...op, src: await load(op.src) } : op)));
      const under = PICTURE.test(doc.under || "") ? await load(doc.under) : null;
      return { w: doc.w, h: doc.h, paper: HEX.test(doc.paper) ? doc.paper : "none", pattern: String(doc.pattern || "plain"), under, ops };
    } catch {
      return null;
    }
  }

  // --- The page on a board --------------------------------------------------------------------

  const at = (x, y) => `${tenth(x)} ${tenth(y)}`;
  const path = (pts) => `M ${pts.map(([x, y]) => at(x, y)).join(" L ")}`;

  //: A curve through the midpoints, as the board's own pen draws one.
  function curve(pts) {
    if (pts.length < 3) return path(pts.length > 1 ? pts : [pts[0], [pts[0][0] + 0.1, pts[0][1]]]);
    let d = `M ${at(pts[0][0], pts[0][1])}`;
    for (let i = 1; i < pts.length - 1; i += 1) {
      const [x, y] = pts[i];
      d += ` Q ${at(x, y)} ${at((x + pts[i + 1][0]) / 2, (y + pts[i + 1][1]) / 2)}`;
    }
    return `${d} L ${at(...pts[pts.length - 1])}`;
  }

  function shapePath(op) {
    if (op.t === "poly") return `${path(op.pts)} Z`;
    if (op.t === "rect") return `M ${at(op.x, op.y)} h ${tenth(op.bw)} v ${tenth(op.bh)} h ${tenth(-op.bw)} Z`;
    const [rx, ry] = [tenth(op.bw / 2), tenth(op.bh / 2)];
    return `M ${at(op.x, op.y + op.bh / 2)} a ${rx} ${ry} 0 1 0 ${tenth(op.bw)} 0 a ${rx} ${ry} 0 1 0 ${tenth(-op.bw)} 0`;
  }

  const SHAPE = { rect: "rect", ellipse: "circle", poly: "custom" };

  //: One mark as the board's own data for a drawn item (whiteboard-shapes.js).
  function sketchData(op, highlighter) {
    const data = { color: op.c, width: Math.max(1, tenth(op.w)) };
    if (op.t === "highlighter") return { ...data, shape: "highlighter", opacity: highlighter.alpha, d: curve(op.pts) };
    if (STROKES.has(op.t)) return { ...data, shape: "draw", d: curve(op.pts) };
    if (op.t === "line") return { ...data, shape: "line", startCap: "none", endCap: "none", d: path([[op.x1, op.y1], [op.x2, op.y2]]) };
    if (op.t === "arrow") {
      const [tip, left, right] = spArrow(op, op.w).head.map((p) => [p.x, p.y]);
      return { ...data, shape: "arrow", startCap: "none", endCap: "arrow", d: `${path([[op.x1, op.y1], [op.x2, op.y2]])} ${path([left, tip, right])}` };
    }
    const out = { ...data, shape: SHAPE[op.t], d: shapePath(op) };
    if (op.m !== "outline") Object.assign(out, { fill: op.f, fillOpacity: 1 });
    if (op.m === "fill") out.noStroke = true;
    return out;
  }

  //: An object's box as the board takes one: 20 at the least each way.
  const placed = (b, z, [dx, dy] = [0, 0]) => ({ x: b.x, y: b.y, z, width: Math.max(20, Math.ceil(b.w) + dx), height: Math.max(20, Math.ceil(b.h) + dy) });

  //: The page as `POST /whiteboard/boards/{id}/paste` items, the paper behind as a plain sheet unless it is see-through. A
  //: picture's item carries its canvas in `pic`: the host uploads it and writes the address in.
  function boardItems(doc, highlighter) {
    const items = [];
    const add = (rest) => items.push({ key: `k${items.length}`, ...rest });
    const sketch = (data, z) => add({ sketch: { data: JSON.stringify(data), x: 0, y: 0, z } });
    if (doc.paper !== "none") sketch({ shape: "rect", color: doc.paper, width: 1, noStroke: true, fill: doc.paper, fillOpacity: 1, d: shapePath({ t: "rect", x: 0, y: 0, bw: doc.w, bh: doc.h }) }, 0);
    const later = [];
    if (doc.under) later.push({ pic: doc.under, object: { kind: "image", ...placed(underBox(doc), 1), data: { alt: "The picture under a sketch" } } });
    doc.ops.forEach((op, i) => {
      const z = i + 2;
      const place = placed(op, z, op.t === "text" ? [24, 16] : [0, 0]);
      if (op.t === "text") add({ object: { kind: "text", ...place, data: { content: op.text, color: op.c, font_size: Math.min(200, Math.round(op.s)) } } });
      else if (op.t === "pic") later.push({ pic: op.src, object: { kind: "image", ...place, data: { alt: "Part of a sketch" } } });
      else sketch(sketchData(op, highlighter), z);
    });
    later.forEach(add);
    return items;
  }

  Object.assign(ink, { writePng, readPng, pack, unpack, shown, underBox, boardItems });
})();
