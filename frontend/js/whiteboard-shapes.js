// whiteboard-shapes.js: guides, shape paths, brush tools, groups and item element caches.
// Split out of whiteboard.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: `excludeKeys` is a set of `wbMultiKey` strings, because what has to be
//: left out of the targets is *everything being dragged*, which is one item
//: for a plain drag and the whole selection for a group one. It used to be a
//: single kind and id, so a group drag would have snapped its own members to
//: each other, which is why group drags had no guides at all.
//:
//: **`at` is the box being moved or sized, and it picks which frames' margins
//: count** (INBOX 1563): a frame's four margin lines (`wbGuideBoxes.walls`)
//: are targets only for a box whose centre is inside that frame, so a card
//: far outside never snaps to a line it cannot see the use of.
function wbGuideBoxes(excludeKeys, at = null) {
  //: The board's Guides switch (Format > Board): off, nothing offers a line to snap to or draw.
  if (wbBoardBackground().guides === false) return [];
  const key = excludeKeys ? [...excludeKeys].sort().join(",") : "";
  if (wbGuideBoxCache && wbGuideBoxCache.key === key) return wbGuideBoxes.within(wbGuideBoxCache.boxes, at);
  const boxes = [];
  for (const [kind, listName] of [["node", "nodes"], ["object", "objects"]]) {
    for (const item of wbState[listName] || []) {
      if (excludeKeys && excludeKeys.has(wbMultiKey(kind, item.id))) continue;
      if (wbItemHidden(kind, item)) continue;
      const box = wbItemBBox(kind, item);
      if (!box) continue;
      const deg = wbItemRotation(kind, item);
      if (deg) {
        const r = wbRotatedBounds(box.minX, box.minY, box.maxX - box.minX, box.maxY - box.minY, deg);
        boxes.push({ minX: r.x, minY: r.y, maxX: r.x + r.w, maxY: r.y + r.h });
      } else boxes.push(box);
    }
  }
  //: **The drawn shapes too** (wb-phase2 step 4): a flowchart's boxes are
  //: sketches, so a shape dragged among them had nothing to line up with.
  //: A shape is a sketch with a `shape` or a closed path; a freehand stroke
  //: and a connector are not targets (draw.io aligns to shapes, not ink).
  for (const sketch of wbState.sketches || []) {
    if (excludeKeys && excludeKeys.has(wbMultiKey("sketch", sketch.id))) continue;
    const parsed = wbSketchParsedData(sketch);
    if (!parsed || !(parsed.shape || wbShapeLabelKind(parsed)) || wbItemHidden("sketch", sketch)) continue;
    const box = wbItemBBox("sketch", sketch);
    if (box) boxes.push(box);
  }
  //: **A frame's margins are targets inside it** (INBOX 1563, the owner: "in
  //: these frames, I cant align objects with a margin or like the header
  //: text or have nice spacing between them"). Four zero-thickness boxes, the
  //: inner left, right, top and bottom lines at the frame's own padding. They
  //: are ordinary boxes to the alignment and the equal-spacing passes, so a
  //: card lands on the margin, or the same distance from it as from its
  //: neighbour, with the guide the canvas already draws.
  for (const frame of wbState.objects || []) {
    if (frame.kind !== "frame" || (excludeKeys && excludeKeys.has(wbMultiKey("object", frame.id)))) continue;
    if (wbItemHidden("object", frame) || wbItemRotation("object", frame)) continue;
    boxes.push(...wbGuideBoxes.walls(frame, wbGuideBoxes.insets(frame)));
  }
  wbGuideBoxCache = { key, boxes };
  return wbGuideBoxes.within(boxes, at);
}

//: The boxes a gesture sees: every box, less the margins of frames the moving
//: box is not in (its centre outside the frame's outer box).
wbGuideBoxes.within = (boxes, at) => {
  if (!at || !boxes.some((b) => b.wall)) return boxes;
  const cx = at.x + at.w / 2, cy = at.y + at.h / 2;
  return boxes.filter((b) => !b.wall || (cx >= b.wall.minX && cx <= b.wall.maxX && cy >= b.wall.minY && cy <= b.wall.maxY));
};

//: A frame's four margin lines as boxes, given its insets (`{left, right,
//: top, bottom}` from its outer edge); none when the margins leave no room.
//: `only` names the one edge of a dragged box a line is for (the left line
//: is for a left edge, not for a centre or a right edge that happens to pass
//: it), and `wall` the frame's outer box, for `within`. Pure (node-tested).
wbGuideBoxes.walls = (frame, ins) => {
  if (!ins) return [];
  const wall = { minX: frame.x, minY: frame.y, maxX: frame.x + frame.width, maxY: frame.y + frame.height };
  const l = wall.minX + ins.left, r = wall.maxX - ins.right, t = wall.minY + ins.top, b = wall.maxY - ins.bottom;
  if (r <= l || b <= t) return [];
  return [
    { minX: l, maxX: l, minY: t, maxY: b, only: "left", wall },
    { minX: r, maxX: r, minY: t, maxY: b, only: "right", wall },
    { minX: l, maxX: r, minY: t, maxY: t, only: "top", wall },
    { minX: l, maxX: r, minY: b, maxY: b, only: "bottom", wall },
  ];
};

//: How far a frame's margins sit inside its edge, in board units, read from
//: what is drawn so they are the frame's own tokens and never a copy of them:
//: the side and bottom margins are `--space-7`, the panel's padding; a
//: panel's left is its header text's left edge (the title's own padding) and
//: its top is under the header and the subtitle, a margin below the lower of
//: the two. A frame whose title hangs above its edge has no header inside.
//: Null when the frame is not drawn.
wbGuideBoxes.insets = (frame) => {
  const node = wbInstances.query(`.wb-object[data-id="${frame.id}"]`);
  if (!node) return null;
  const probe = document.createElement("div");
  probe.style.position = "absolute";
  probe.style.visibility = "hidden";
  probe.style.width = "var(--space-7)";
  node.appendChild(probe);
  const pad = parseFloat(getComputedStyle(probe).width) || 0;
  probe.remove();
  if (!node.classList.contains("wb-frame-panel")) return { left: pad, right: pad, top: pad, bottom: pad };
  const border = parseFloat(getComputedStyle(node).borderLeftWidth) || 0;
  const title = node.querySelector(".wb-frame-title");
  const head = node.querySelector(".wb-frame-hint:not([hidden])") || title;
  const text = title ? title.offsetLeft + (parseFloat(getComputedStyle(title).paddingLeft) || 0) : pad;
  const below = head ? head.offsetTop + head.offsetHeight : 0;
  return { left: border + text, right: border + text, top: border + below + pad, bottom: border + pad };
};

function wbClearGuideBoxCache() {
  wbGuideBoxCache = null;
}

// Every drag ends in one of these, whichever element it started on.
window.addEventListener("pointerup", wbClearGuideBoxCache, true);

window.addEventListener("pointercancel", wbClearGuideBoxCache, true);

//: Draws (or clears) the guide lines `wbAlignmentGuides` found. A "spacing"
//: line also gets its length as a label at a constant screen size (Figma's
//: distance badges), so an equal-gap guide says what the gap is.
const WB_BADGE_CLEAR_PX = 22;

// Asked for directly: the sketch pad is meant to be a lite version of the
// whiteboard, so the whiteboard should have at least everything the sketch
// pad does. It already covered pen ("draw"), line, rect, circle and
// eraser; highlighter and arrow were the two genuinely missing ones (a
// third, text, needs its own SVG element type, a `<path>` can't render
// text: and is scoped separately rather than force-fit into this list).
//: **More shapes in the flyout** (the owner, 2026-10-11: "can you add more
//: shapes"). Each is drawn in the dragged box, Shift for equal sides, and
//: stored as the library's own `custom` shape (decision 25): closed,
//: fillable, its words in `area` (fractions of its box). The outlines are the
//: General set's (board-library/general.json), so a hexagon drawn here and
//: one placed from the library are the same shape.
const wbShapeAt = (x, y, w, h) => (fx, fy) => `${+(x + fx * w).toFixed(1)} ${+(y + fy * h).toFixed(1)}`;

const wbShapePoly = (pts) => (x, y, w, h) => {
  const at = wbShapeAt(x, y, w, h);
  return `M ${pts.map(([fx, fy]) => at(fx, fy)).join(" L ")} Z`;
};

const WB_MORE_SHAPES = {
  "shape-rounded": {
    label: "Rounded rectangle", icon: "ph:rectangle",
    d: (x, y, w, h) => {
      //: Corners as curves, not arcs: the box a path is measured by
      //: (`wbItemBBox`) reads an arc's radii as a point and grew by one.
      const r = Math.min(16, w / 4, h / 4), k = r * 0.45;
      const at = wbShapeAt(x, y, 1, 1);
      return `M ${at(r, 0)} L ${at(w - r, 0)} C ${at(w - k, 0)} ${at(w, k)} ${at(w, r)} L ${at(w, h - r)} C ${at(w, h - k)} ${at(w - k, h)} ${at(w - r, h)} L ${at(r, h)} C ${at(k, h)} ${at(0, h - k)} ${at(0, h - r)} L ${at(0, r)} C ${at(0, k)} ${at(k, 0)} ${at(r, 0)} Z`;
    },
  },
  "shape-ellipse": {
    label: "Ellipse", icon: "ph:circle", area: { x: 0.15, y: 0.15, w: 0.7, h: 0.7 },
    d: (x, y, w, h) => {
      const rx = +(w / 2).toFixed(1), ry = +(h / 2).toFixed(1), at = wbShapeAt(x, y, w, h);
      return `M ${at(0, 0.5)} A ${rx} ${ry} 0 1 1 ${at(1, 0.5)} A ${rx} ${ry} 0 1 1 ${at(0, 0.5)} Z`;
    },
  },
  "shape-hexagon": {
    label: "Hexagon", icon: "ph:hexagon", area: { x: 0.15, y: 0, w: 0.7, h: 1 },
    d: wbShapePoly([[0.1875, 0], [0.8125, 0], [1, 0.5], [0.8125, 1], [0.1875, 1], [0, 0.5]]),
  },
  "shape-parallelogram": {
    label: "Parallelogram", icon: "ph:parallelogram", area: { x: 0.15, y: 0, w: 0.7, h: 1 },
    d: wbShapePoly([[0.175, 0], [1, 0], [0.825, 1], [0, 1]]),
  },
  "shape-star": {
    label: "Star", icon: "ph:star", area: { x: 0.3, y: 0.35, w: 0.4, h: 0.35 },
    d: wbShapePoly([[0.5, 0], [0.627, 0.325], [0.976, 0.346], [0.706, 0.567], [0.794, 0.904], [0.5, 0.717], [0.206, 0.904], [0.294, 0.567], [0.024, 0.346], [0.373, 0.325]].map(([fx, fy]) => [(fx - 0.024) / 0.952, fy / 0.904])),
  },
  "shape-cylinder": {
    label: "Cylinder", icon: "ph:database", area: { x: 0, y: 0.25, w: 1, h: 0.65 },
    d: (x, y, w, h) => {
      const rx = +(w / 2).toFixed(1), ry = +Math.max(2, h * 0.133).toFixed(1), at = wbShapeAt(x, y, 1, 1);
      return `M ${at(0, ry)} A ${rx} ${ry} 0 0 1 ${at(w, ry)} L ${at(w, h - ry)} A ${rx} ${ry} 0 0 1 ${at(0, h - ry)} Z M ${at(0, ry)} A ${rx} ${ry} 0 0 0 ${at(w, ry)}`;
    },
  },
  "shape-cloud": {
    label: "Cloud", icon: "ph:cloud", area: { x: 0.2, y: 0.35, w: 0.6, h: 0.5 },
    d: (x, y, w, h) => {
      //: The library's cloud, its control points read to its own bounds (8 to
      //: 160 across, 14 to 92 down) so it fills the dragged box.
      const at = wbShapeAt(x, y, w, h);
      const p = (px, py) => at((px - 8) / 152, (py - 14) / 78);
      return `M ${p(40, 90)} C ${p(12, 90)} ${p(8, 58)} ${p(32, 52)} C ${p(30, 26)} ${p(66, 18)} ${p(80, 38)} C ${p(92, 14)} ${p(136, 20)} ${p(134, 50)} C ${p(160, 54)} ${p(158, 92)} ${p(128, 90)} Z`;
    },
  },
  "shape-callout": {
    label: "Speech bubble", icon: "ph:chat-teardrop", area: { x: 0, y: 0, w: 1, h: 0.76 },
    d: wbShapePoly([[0, 0], [1, 0], [1, 0.76], [0.4, 0.76], [0.225, 1], [0.25, 0.76], [0, 0.76]]),
  },
  "shape-block-arrow": {
    label: "Block arrow", icon: "ph:arrow-fat-right", area: { x: 0, y: 0.25, w: 0.7, h: 0.5 },
    d: wbShapePoly([[0, 0.25], [0.667, 0.25], [0.667, 0], [1, 0.5], [0.667, 1], [0.667, 0.75], [0, 0.75]]),
  },
};

const WB_BRUSH_TOOLS = new Set(["draw", "line", "rect", "circle", "highlighter", "arrow", "triangle", "diamond", ...Object.keys(WB_MORE_SHAPES)]);

//: **The highlighter is a marker that multiplies** (WHITEBOARD_PLAN.md
//: decision 7: "marker with `mix-blend-mode: multiply` at 40% opacity, width
//: 12 to 24, Shift for straight"), which is what FigJam and Apple Freeform
//: both do and what makes two crossing strokes read as two passes of one pen
//: rather than as a third, lighter colour.
//:
//: **The numbers are not here any more.** Decision 7's other half, decided
//: 2026-09-20: the quick-sketch pad and this board are two renderers of one
//: highlighter, and what they share is `HIGHLIGHTER_STYLE` in `media.js` (the
//: alpha, the multiplier, the 12 to 24 clamp, the cap and join, and the blend
//: per backdrop). This file only asks it. The board and the pad were 0.4 with
//: multiply against 0.35 with no blend before that.
const WB_HIGHLIGHTER_ALPHA = HIGHLIGHTER_STYLE.alpha;

//: Every highlighter stroke on the board, re-blended for the mode that is on
//: now. `renderWhiteboard` already sets the blend on every render, so this
//: exists for the one case a render does not follow: the theme changing under
//: a board that is already open. The observer below is the hook (a mode
//: change is an attribute write on `<html>`, and `applyResolvedMode` in
//: settings.js is reached from the toggle, the presets and the OS media
//: query alike, so watching the attribute cannot miss a route the way
//: listening to one of the three could).
function wbRefreshHighlighterBlend() {
  const blend = wbHighlighterBlend();
  for (const path of document.querySelectorAll(".sketch-path")) {
    if (path.style.mixBlendMode) path.style.mixBlendMode = blend;
  }
  const drawing = wbInstances.query("#wb-overlay-zoom-group > path.wb-live-highlighter");
  if (drawing) drawing.style.mixBlendMode = blend;
}

new MutationObserver(wbRefreshHighlighterBlend).observe(document.documentElement, {
  attributes: true,
  attributeFilter: ["data-mode"],
});

//: The four closed shape tools fill applies to, a pen/highlighter/line/
//: arrow stroke has no enclosed area a fill would read as filling. Module
//: scope (not inside `initWhiteboard`) since both the live-draw handlers
//: and `renderWhiteboard` (a separate top-level function) need it.
//: `custom` is a shape from the library (a built-in set or one saved from a
//: drawing, WHITEBOARD_PLAN decision 25): closed, fillable, takes text in its
//: `label_area` (fractions of its box) or the whole box.
const WB_FILLABLE_SHAPES = new Set(["rect", "circle", "triangle", "diamond", "custom"]);

//: **Crop a picture to a shape** (`data.crop`; INBOX 1313 row 13). Corner
//: points as shares of the picture's box, so one table draws the board's CSS
//: clip and the export's path at any size. An ellipse is a circle on a square.
const WB_CROPS = {
  ellipse: null,
  diamond: [[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]],
  hexagon: [[0.25, 0], [0.75, 0], [1, 0.5], [0.75, 1], [0.25, 1], [0, 0.5]],
  triangle: [[0.5, 0], [1, 1], [0, 1]],
};

//: **Voting dots** (Miro's; INBOX 1313 row 14): `data.votes`, how many dots a
//: board item holds, drawn as a pill on its top-right corner. Added and taken
//: off from the Board menu and Ctrl+K, one Undo step each
//: for every selected item; zero is none and is not stored.
const WB_VOTE_MAX = 99;

//: **A workshop timer**: a countdown pill at the board's top, from the Board
//: menu's Workshop group. Kept in the page only (a workshop is now, not a
//: property of the board), read against the clock rather than counted, so a
//: backgrounded tab is still right. One timeout at a time, aimed at the next
//: change of the shown second, and none once it ends or is stopped.
const wbTimer = { end: 0, tick: 0, bar: null, time: null };

//: **Rounded corners** (draw.io's "rounded", `data.round`): every corner of a
//: path made only of M, L and Z becomes a quadratic curve that starts and
//: ends a radius from it, held to half of each side so two corners never
//: cross. A path with any other command is returned as it came.
//: `shaftOnly` rounds the first subpath and leaves the rest as it came: a
//: connector's arrowheads are the subpaths after its line, and a rounded tip
//: would be a different head.
function wbRoundedPathD(d, radius, shaftOnly = false) {
  const r = Number(radius);
  if (!(r > 0) || typeof d !== "string") return d;
  if (shaftOnly) {
    const cut = d.indexOf("M", 1);
    return cut < 0 ? wbRoundedPathD(d, r) : `${wbRoundedPathD(d.slice(0, cut).trim(), r)} ${d.slice(cut)}`;
  }
  const tokens = d.match(/[A-Za-z]|-?\d*\.?\d+(?:e[-+]?\d+)?/g) || [];
  const subpaths = [];
  let current = null;
  for (let i = 0; i < tokens.length; i += 1) {
    const cmd = tokens[i];
    if (cmd !== "M" && cmd !== "L" && cmd !== "Z") return d;
    if (cmd === "Z") {
      if (current) current.closed = true;
      continue;
    }
    const x = Number(tokens[i + 1]);
    const y = Number(tokens[i + 2]);
    if (!Number.isFinite(x) || !Number.isFinite(y)) return d;
    i += 2;
    if (cmd === "M") {
      current = { pts: [[x, y]], closed: false };
      subpaths.push(current);
    } else if (current) {
      const last = current.pts[current.pts.length - 1];
      if (last[0] !== x || last[1] !== y) current.pts.push([x, y]);
    }
  }
  const f = (n) => String(Math.round(n * 100) / 100);
  const at = (p, q, dist) => {
    const len = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
    return [p[0] + ((q[0] - p[0]) / len) * dist, p[1] + ((q[1] - p[1]) / len) * dist];
  };
  const out = [];
  for (const { pts, closed } of subpaths) {
    if (closed && pts.length > 1) {
      const [first] = pts;
      const [lastPt] = pts.slice(-1);
      if (first[0] === lastPt[0] && first[1] === lastPt[1]) pts.pop();
    }
    const n = pts.length;
    if (n < 3 && !closed) {
      out.push(`M${f(pts[0][0])} ${f(pts[0][1])}${n > 1 ? ` L${f(pts[1][0])} ${f(pts[1][1])}` : ""}`);
      continue;
    }
    const corner = (i) => {
      const prev = pts[(i - 1 + n) % n];
      const next = pts[(i + 1) % n];
      const here = pts[i];
      const rr = Math.min(r, Math.hypot(prev[0] - here[0], prev[1] - here[1]) / 2, Math.hypot(next[0] - here[0], next[1] - here[1]) / 2);
      return { a: at(here, prev, rr), b: at(here, next, rr), here };
    };
    if (closed) {
      const c0 = corner(0);
      let text = `M${f(c0.b[0])} ${f(c0.b[1])}`;
      for (let i = 1; i < n; i += 1) {
        const c = corner(i);
        text += ` L${f(c.a[0])} ${f(c.a[1])} Q${f(c.here[0])} ${f(c.here[1])} ${f(c.b[0])} ${f(c.b[1])}`;
      }
      text += ` L${f(c0.a[0])} ${f(c0.a[1])} Q${f(c0.here[0])} ${f(c0.here[1])} ${f(c0.b[0])} ${f(c0.b[1])} Z`;
      out.push(text);
    } else {
      let text = `M${f(pts[0][0])} ${f(pts[0][1])}`;
      for (let i = 1; i < n - 1; i += 1) {
        const c = corner(i);
        text += ` L${f(c.a[0])} ${f(c.a[1])} Q${f(c.here[0])} ${f(c.here[1])} ${f(c.b[0])} ${f(c.b[1])}`;
      }
      text += ` L${f(pts[n - 1][0])} ${f(pts[n - 1][1])}`;
      out.push(text);
    }
  }
  return out.join(" ");
}

//: A property of `wbRoundedPathD`, not a name of its own: the shared scope is at its cap (test_global_scope_ratchet).
//: **Curved lines** (draw.io's "curved", `data.curve`): a path made only of M, L and Z
//: becomes a Catmull-Rom spline through the same points, as cubics, so the line is smooth
//: and still passes through every point. Fewer than three points, or any other command,
//: comes back as it came; `shaftOnly` leaves a connector's arrowheads alone, as the rounding does.
wbRoundedPathD.curved = function (d, shaftOnly = false) {
  if (typeof d !== "string") return d;
  if (shaftOnly) {
    const cut = d.indexOf("M", 1);
    return cut < 0 ? wbRoundedPathD.curved(d) : `${wbRoundedPathD.curved(d.slice(0, cut).trim())} ${d.slice(cut)}`;
  }
  const tokens = d.match(/[A-Za-z]|-?\d*\.?\d+(?:e[-+]?\d+)?/g) || [];
  const pts = [];
  let closed = false;
  for (let i = 0; i < tokens.length; i += 1) {
    if (tokens[i] === "Z") closed = true;
    else if (tokens[i] === "M" || tokens[i] === "L") {
      if ((tokens[i] === "M") !== (i === 0) || pts.length > 0 && closed) return d;
      pts.push([Number(tokens[i + 1]), Number(tokens[i + 2])]);
      i += 2;
    } else return d;
  }
  if (closed && pts.length > 1 && pts[0][0] === pts.at(-1)[0] && pts[0][1] === pts.at(-1)[1]) pts.pop();
  const n = pts.length;
  if (n < 3 || pts.some((p) => !Number.isFinite(p[0]) || !Number.isFinite(p[1]))) return d;
  const f = (v) => String(Math.round(v * 100) / 100);
  const pick = (i) => (closed ? pts[(i + n) % n] : pts[Math.max(0, Math.min(n - 1, i))]);
  let text = `M${f(pts[0][0])} ${f(pts[0][1])}`;
  for (let i = 0; i < (closed ? n : n - 1); i += 1) {
    const [p0, p1, p2, p3] = [pick(i - 1), pick(i), pick(i + 1), pick(i + 2)];
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    text += ` C${f(c1[0])} ${f(c1[1])} ${f(c2[0])} ${f(c2[1])} ${f(p2[0])} ${f(p2[1])}`;
  }
  return closed ? `${text} Z` : text;
};

// The visible half of Select, asked for directly ("select... as a real
// tool, not folded into pan"). Re-applied after every `wbScheduleRender()`
// (elements are rebuilt on each render, so a class set on the old DOM node
// would vanish silently) as well as right after a click.
const WB_SELECTOR_BY_KIND = {
  sketch: (id) => `.sketch-group[data-id="${id}"]`,
  node: (id) => `.node-card[data-id="${id}"]`,
  object: (id) => `.wb-object[data-id="${id}"]`,
};

const wbMultiKey = (kind, id) => `${kind}:${id}`;

// Asked for directly, more than once: "changing properties of shapes and
// text boxes... fill, border". Single-selection only: the same reasoning
// Grouping: asked for directly (Ctrl+G / Ctrl+Shift+G). Unlike
// `wbMultiSelection` (in-memory, gone on reload), a group's id is persisted
// on every member's own `group_id` column, so clicking any one member later
// reselects the whole set, the other half of this feature lives in
// `wbHandleItemClick` below.
//
//: **Groups nest** (the owner, INBOX 1354: "if I have 7 items and group 5 but
//: then highlight the grouped 5 and the other two can it group them all again
//: and then if I ungroup them the 5 will also remain grouped?"). `group_id` is
//: a chain, outermost first, joined by `>`: the 5 hold `outer>inner`, the 2
//: hold `outer`. Grouping puts a new id in front; ungrouping takes the one the
//: selection shares off. The column is 40 characters, so new ids are 6 and a
//: chain is five deep at most; an old 36-character id is re-keyed short, on
//: every member at once, the first time it is nested.
const WB_GROUP_SEP = ">";

const WB_GROUP_MAX_LEN = 40;

//: **The element a card or object is drawn as, looked up once, not per call**
//: (INBOX 424a). `wbItemBBox` is asked about every member of a selection on
//: every drag frame (through the selection bar's `wbSelectionBounds`), and
//: each ask opened with a document-wide attribute query: measured at 4x CPU,
//: dragging a 20-item selection 40 moves on a 250-object board spent 2.6s of
//: its 8.6s in `querySelector`. The same `isConnected` test
//: `wbBulkMoveElement` uses keeps it honest: a render that replaced the
//: element disconnects the cached one, so the next ask finds the new one.
//: `renderWhiteboard` empties the map so a deleted item's detached element is
//: not held on to.
const wbItemElCache = new Map();

//: **A miss is as cheap as a hit** (audit 1031 BD3). Opening the 302-item
//: board asked for every item's element before the first render had made one,
//: and each miss walked the whole document: 115 of the open's 848 ms at 4x. The
//: cards and objects are the children of `#wb-html-layer`, so one pass over
//: them builds a key index, rebuilt when the layer's child count moves or a
//: render empties the cache; a lookup is then one `Map.get`.
const wbItemElIndex = { byKey: new Map(), count: -1, last: null };

//: **What a fit fits into: the canvas the person can see** (INBOX 792, the
//: owner: "the fitting to screen features ... should be based on what panels
//: are currently showing and the screen resolution/size"). The canvas is one
//: box under the top bar, the tools dock, the sidebar and the Format panel,
//: so a fit to the box parked content under them. The free area is the box
//: less whichever of those is showing, each taken off the side it sits on
//: (a wide one off the top or bottom, a tall one off the left or right), in
//: the box's own coordinates. A window too narrow to leave a third of the box
//: (the sidebar a sheet over a phone) keeps its sides, since a fit into a
//: sliver is worse than one that runs under a sheet.
const WB_FIT_OCCLUDERS = ["#wb-topbar", "#wb-tools-panel", "#wb-sidebar", "#wb-format"];

//: **The camera from the keyboard, as InDesign has it** (the owner,
//: 2026-11-01, INBOX 1509: "ctrl +/- to zoom out and zoom in foccused on
//: selected objects or in general on the whiteboard if focused on it like
//: with adobe indesign"). Ctrl or Cmd with + or = steps in and with - steps
//: out by the zoom buttons' own factors, about the selection's centre when
//: something is selected, else the view's centre (`wbZoomAnchor`, the
//: pointer left out: a key is not aimed). Ctrl+0 fits the board, Ctrl+1 is
//: 100% about the same point. Measured before: one Ctrl+= zoomed the board
//: 1.2x and the whole app from 100% to 105% as well, because the app zoom's
//: capture listener took the same key; while the board has the focus the key
//: is the board's alone, so this stops it there. Never while typing (the
//: app zoom keeps the key then), and not while a dialog or a panel outside
//: the board holds the focus. `e.code`, because Ctrl+= arrives as "+" or "="
//: depending on the layout.
const WB_ZOOM_KEYS = {
  Equal: () => wbZoomStep(1.2, { usePointer: false }),
  NumpadAdd: () => wbZoomStep(1.2, { usePointer: false }),
  Minus: () => wbZoomStep(0.8, { usePointer: false }),
  NumpadSubtract: () => wbZoomStep(0.8, { usePointer: false }),
  Digit0: () => wbZoomToFit(),
  Numpad0: () => wbZoomToFit(),
  Digit1: () => wbZoomTo100(),
  Numpad1: () => wbZoomTo100(),
};

//: **A narrow canvas centres the map's root** (blind test 1031, 390px: a fit
//: framed a 7-topic template at 0.24, so a 17px topic read at 4px). A map now
//: opens at 1:1 everywhere (owner, 2026-12-21); on a canvas this narrow or less
//: the root is centred and the margin is 16px rather than 64. The canvas width
//: is the test rather than the pointer: a narrow desktop window has the same
//: problem.
const WB_MAP_PHONE_MAX_WIDTH = 600;

//: **A phone opens a board at a readable zoom** (L-whiteboard-147: a 390px
//: screen fitted a 1500px board at 21%, sticky text about 3px). Fit still
//: wins when it reads; under this floor the board opens at the floor, from
//: its own top left, and the Fit control stays in the zoom field.
const WB_BOARD_PHONE_MIN_SCALE = 0.5;

//: **Each board keeps its own view for the session.** Boards and maps share
//: one d3 camera, so opening a second board used to inherit the first one's
//: pan and zoom, which on a map read as "nowhere". The view is remembered per
//: board id on the way out and put back on the way in, but only if some of the
//: content would be on screen with it; otherwise the board is framed afresh.
const wbBoardViews = new Map();

function wbRememberBoardView() {
  const id = window.currentBoardId;
  const container = wbInstances.container();
  if (id == null || !container || !container.clientWidth || typeof wbZoom === "undefined") return;
  const t = d3.zoomTransform(container);
  //: `fitted`: the camera is still where a fit put it, so nobody chose it. A view like that is not kept: the content may have grown since, and the board is fitted again on return (the owner, 2026-12-07: switching boards "doesnt refocus on the centre of the content or fit it").
  const fitted = Boolean(wbFit.on);
  wbBoardViews.set(id, { x: t.x, y: t.y, k: t.k, fitted });
  //: Past a reload too (per device, like the board's background image): the view a board was last shown at is the one it reopens at.
  prefs.set(`wb-view-${id}`, JSON.stringify({ x: t.x, y: t.y, k: t.k, fitted }));
}

window.addEventListener("pagehide", wbRememberBoardView);

//: The view a board was left on in an earlier visit; anything that is not three finite numbers is no view.
wbRememberBoardView.stored = (id) => {
  try {
    const view = JSON.parse(prefs.get(`wb-view-${id}`, "null"));
    return view && Number.isFinite(view.x) && Number.isFinite(view.y) && Number.isFinite(view.k) && view.k > 0 ? view : null;
  } catch {
    return null;
  }
};

// as the resize handles above, there is no one set of properties to show
// for a mixed multi-selection. A node (note card) and an image object have
// nothing here to edit yet (a card's own text is the note; an image has no
// stroke/fill of its own), so the panel just stays hidden for those.
//: **Which of the bar's tool settings each held tool actually reads**
//: (INBOX 445), by the `data-wb-tool-setting` each control carries. The bar
//: used to show all four for fourteen tools: the pen offered arrowheads and a
//: fill, a link offered a size, a dash and a fill it never reads (a link takes
//: the rail's ink and nothing else), and the eraser, the sticky, the text box
//: and the fill bucket offered settings none of them use. A control that does
//: nothing when changed reads as broken. A tool missing here shows no bar;
//: the ink well on the rail is still its colour.
const WB_TOOL_SETTINGS = {
  draw: ["size", "dash"],
  highlighter: ["size"],
  line: ["size", "ends", "head", "dash"],
  arrow: ["size", "ends", "head", "dash"],
  //: A link takes the rail's ink and its ends (dog2 item 13: drawn with the
  //: Link tool it had no head and no way to ask for one). It shares the
  //: Arrow tool's ends, which start at an end arrow.
  "link-straight": ["ends", "head"],
  "link-curved": ["ends", "head"],
  rect: ["size", "dash", "fill"],
  circle: ["size", "dash", "fill"],
  triangle: ["size", "dash", "fill"],
  diamond: ["size", "dash", "fill"],
  ...Object.fromEntries(Object.keys(WB_MORE_SHAPES).map((tool) => [tool, ["size", "dash", "fill"]])),
};

// Only the fields that are style. Deliberately not `d` (the geometry), not
// `type`, not position: pasting a style must never move or reshape the
// thing it lands on.
const WB_SKETCH_STYLE_KEYS = [
  "color", "width", "dash", "fill", "fillOpacity", "opacity", "noStroke", "startCap", "endCap", "startCapSize", "endCapSize",
  "dashPattern", "round", "curve", "flow", "gradient", "fillStyle", "jumpSize", "gapStart", "gapEnd", "arrowBody", "arrowHead",
  "shadow", "shadow_x", "shadow_y", "shadow_blur",
];

const WB_OBJECT_STYLE_KEYS = ["color", "bg", "border_color", "font_size", "radii", "pad", "shadow", "shadow_x", "shadow_y", "shadow_blur"];

//: **Reset style** (INBOX 747, the owner: "there's no way to reset a object
//: back to default style"). Every look field a kind's controls can set is
//: taken off, so the item draws as a new one of its kind would: the theme's
//: ink, no fill, a solid 3-wide line, its text at the default size. What it
//: says, where it is, its ends' marks and a connector's route are kept. A
//: sticky goes back to the first paper; a map topic back to following its
//: map and level (`wbMapResetToBranch`'s keys). One undo step for the lot.
const WB_SKETCH_RESET_KEYS = [
  "color", "width", "dash", "fill", "fillOpacity", "opacity", "noStroke", "alpha", "shadow", "shadow_x", "shadow_y", "shadow_blur", "rough", "jumps", "round", "curve", "dashPattern", "flow", "gradient", "fillStyle", "jumpSize", "gapStart", "gapEnd", "arrowBody", "arrowHead",
  "startCapSize", "endCapSize", "label_size", "label_color", "label_bold", "label_italic", "label_underline", "label_strike", "label_font", "label_align", "label_valign", "label_lh", "label_ls", "label_shadow", "glass", "fill_image", "label_dir", "label_alpha",
];

const WB_OBJECT_RESET_KEYS = ["color", "bg", "border_color", "font_size", "bold", "italic", "underline", "strike", "font_family", "align", "valign", "line_height", "letter_spacing", "text_shadow", "text_dir", "text_alpha", "alpha", "shadow", "shadow_x", "shadow_y", "shadow_blur", "radii", "pad", "fold"];

//: **The kind to controls table** (WHITEBOARD_PLAN.md decision 2). One row
//: per thing that can be selected, saying which of the context bar's groups
//: it shows and which sections of the "..." menu it opens. A new kind of
//: object gets its controls by adding a row here, not by adding a panel.
//:
//: The keys are the selection's shape, not the storage kind: a `sketch` is a
//: drawn line, an arrow or a closed shape and those take different controls,
//: and an `object` is a text box or a picture. `wbContextKindOf` below turns
//: a selection into one of these names.
const WB_CONTEXT_CONTROLS = {
  // Nothing selected, a drawing tool held: what the next stroke will use.
  tool: { bar: ["tool"], more: ["more-style"] },
  line: { bar: ["ink", "caps", "capsize", "stroke"], more: ["more-link", "more-order", "more-style"] },
  shape: { bar: ["ink", "stroke", "fill"], more: ["more-link", "more-order", "more-shape", "more-style"] },
  link: { bar: ["ink", "route", "caps", "capsize", "stroke"], more: ["more-style"] },
  text: { bar: ["ink", "text"], more: ["more-link", "more-order", "more-style", "more-card"] },
  // `acts`: what the item is selected for, in words (command ids; `wbFillActs`).
  image: { bar: ["acts"], acts: ["image-crop", "image-replace"], more: ["more-link", "more-order", "more-style"] },
  table: { bar: ["acts"], acts: ["table-add-row", "table-add-column"], more: ["more-link", "more-order", "more-style"] },
  frame: { bar: ["acts"], acts: ["frame-rename", "fit-frame", "export-frame"], more: [] },
  reference: { bar: ["acts"], acts: ["open-source"], more: ["more-link", "more-order"] },
  // A note card's look comes from the note.
  note: { bar: ["acts"], acts: ["open-source"], more: ["more-order", "more-mindmap", "more-notes"] },
  multi: { bar: ["arrange"], more: ["more-order", "more-tidy", "more-notes"] },
  //: Several topics on a map (INBOX 617, `wbMapMultiTopics`): the map's own
  //: verbs, never the board's arrange and order, which fight the layout.
  mapmulti: { bar: ["mapmulti"], more: [] },
};

//: Every group the table can name, so hiding "everything else" lists none.
const WB_CONTEXT_GROUPS = ["acts", "tool", "ink", "route", "caps", "capsize", "stroke", "fill", "paper", "text", "arrange", "mapmulti"];

//: **After Enter names a card, letters name it again** (audit 2026-10-05,
//: UX-06). The editor's Enter left the card selected and the next word typed
//: went to the board's tool keys: "Flowers" picked five tools and drew a
//: stray shape. Now, until the selection moves on, a printable key on that
//: card opens it for typing with the key as its first letter (XMind's rule
//: for a selected topic); Tab and Enter still branch. Elsewhere a letter is
//: still a tool key. The focus is left where it was, not moved to the
//: canvas as a map's is (decision 27): a focused board canvas reads Tab as
//: "walk the items" (`wbWalkItems`), which would take the branch key away.
const wbAddGate = { cardRetypeId: null, picking: false, renderHold: null, barDeferred: false, barDeferredQueued: false, panBarHold: null, panBarTimer: 0 };

//: **A finger carries nothing until it has travelled, and a second finger
//: carries nothing at all** (INBOX 888, the owner: "I tried pinching to zoom
//: out on my phone when on the whiteboard and instead I accidentally started
//: moving a note"). Measured at 390x844 with real two-finger touch events
//: (`scratchpad/ui-sweeps/wbpinch.js`): the first finger of a pinch landed on
//: a note, the card's drag began on the touch-start and followed it, and the
//: second finger either started a second drag (on the same note, so the pinch
//: never reached the zoom: scale 1 to 1) or went to the zoom while the first
//: finger kept dragging (a note moved 12px and 61px, a text box 206px and
//: 373px away). Three parts:
//:   1. `wbTouchSlopStep`: a touch drag only starts to move its item once the
//:      finger has travelled `WB_TOUCH_SLOP` screen pixels, and then moves it
//:      by the whole distance so far, so nothing is lost. A mouse and a pen
//:      keep their instant drag.
//:   2. `wbIsSecondTouch`, in the three item drags' filters: a touch-start
//:      with two fingers down is never a drag, so the event reaches d3-zoom
//:      (which registers every finger on the screen, not only the new one).
//:   3. The window's touch-start listener in `initWhiteboard`: a second finger
//:      puts any drag in flight back (`wbCancelGesture`, the same restore
//:      Escape uses), so the first finger's travel before the second landed
//:      leaves no trace.
const WB_TOUCH_SLOP = 8;

//: `gesture` is `d._gesture`, the object `wbBeginGesture` made for this drag, so
//: the running total starts at zero with every drag. `unit` is how many screen
//: pixels one of the event's units is: 1 for a card (screen pixels), the zoom
//: scale for a shape (its drag measures in board units). Returns the movement
//: to apply, or null while the finger is still inside the slop.
//:
//: **A mouse gets a slop too, of 3px** (the owner, INBOX 1354: moving and
//: editing "is very finicky"). Without one, a click that slipped 2px moved
//: the shape 2px and, because d3 then swallows the click, selected nothing.
//: `WB_CLICK_SLOP` is the same distance given to the drags' `clickDistance`,
//: so a press that moved less than it is a click and nothing else.
const WB_CLICK_SLOP = 3;

//: **Drag to delete** (INBOX 660, the owner: "I want to be able to drag
//: elements on the whiteboard and mindmap onto a popup delete button to
//: delete them"; Miro, Freeform and every phone home screen do it). While a
//: card, a box, a shape or a map topic is carried, a target floats at the
//: foot of the canvas (`.wb-trash`, a `.whiteboard-floating-panel`, so the
//: glass-off list already holds it); the pointer over it turns it to the
//: error ink and says "Release to delete". Let go there and the drag is put
//: back first (the gesture's own `restore`, so nothing moved is saved), then
//: what was carried is deleted as one Undo step (`wbRecordGesture`, the
//: selection's own delete) with a toast offering Undo. A topic takes its
//: branch, as its Delete does (the server deletes the subtree). Escape, or a
//: drop anywhere else, leaves it a plain move or no move. Keyboard people
//: keep Delete; the target is pointer-only and hidden from the tree, and its
//: two states are said in the board's live region.
//:
//: It sits above the edge auto-pan's band (3.5rem, `wbEdgePan.band`), so the
//: board does not scroll away while the pointer travels to it, and the pan
//: holds still while the pointer is over it.
const wbTrash = { el: null, rect: null, down: [0, 0], drop: null };

//: A sidebar item being dragged (a Library tile you made, a Layers row): `drop` runs if it is let go on the target.
//: Called from that list's dragstart; its dragend calls `wbTrash.dndEnd`.
wbTrash.dndBegin = (drop) => {
  const el = wbTrashTarget();
  if (!el) return;
  wbTrash.drop = drop;
  wbTrashSetHot(false);
  el.classList.add("wb-trash-dnd");
  el.classList.remove("hidden");
};

wbTrash.dndEnd = () => {
  wbTrash.drop = null;
  wbTrash.el?.classList.remove("wb-trash-dnd");
  wbTrashSetHot(false);
  wbTrashHide();
};

//: `pass` is true for the rest of one synchronous render (a microtask clears
//: it): every stroke asks for the same colour, and building the signature
//: below walked the root's attributes 280 times a render (W30, 2.4 ms).
const wbBoardBgCache = { sig: "", value: "", pass: false, out: "" };

// The shared half of undo and redo: pop one entry off `from`, apply its
// inverse, and push what would undo *that* onto `to`. Undo and redo are
// each other's mirror image: pop from one stack, push the reverse onto
// the other: so one function drives both rather than two near-duplicates
// that could drift apart.
//: Per-kind: the collection endpoint, which key in `wbState` holds it, and
//: how to turn a live item back into a POST body. One table rather than a
//: three-way ternary repeated at every call site, adding the "object" kind
//: (images/text boxes) here is the only change `wbApplyHistoryEntry` needed
//: to cover them too.
const WB_KIND_INFO = {
  sketch: {
    base: "/whiteboard/sketches",
    list: "sketches",
    payload: (d) => ({ data: d.data, board_id: d.board_id, x: d.x, y: d.y, z: d.z, group_id: d.group_id ?? null }),
  },
  node: {
    base: "/whiteboard/nodes",
    list: "nodes",
    payload: (d) => ({
      entry_id: d.entry_id, board_id: d.board_id, x: d.x, y: d.y, z: d.z,
      width: d.width ?? null, height: d.height ?? null, rotation: d.rotation ?? null,
      group_id: d.group_id ?? null, locked: Boolean(d.locked), comments: d.comments ?? null,
      hidden: Boolean(d.hidden),
    }),
  },
  object: {
    base: "/whiteboard/objects",
    list: "objects",
    payload: (d) => ({
      kind: d.kind, data: d.data, board_id: d.board_id,
      x: d.x, y: d.y, z: d.z, width: d.width, height: d.height,
      rotation: d.rotation ?? null, group_id: d.group_id ?? null,
    }),
  },
};

// whiteboard-frames.js: whiteboard-frames.js: frames: create, fit, turn, title, draw (decision 14). (moved out, L286).
const WB_PLACE_MIN = { text: { w: 60, h: 32 }, sticky: { w: 80, h: 60 }, frame: { w: 120, h: 80 } };
//: A path as straight pieces with cubics and arcs sampled, for where a link meets an outline (L-whiteboard-1906); it hangs off `wbRoundedPathD`, the path reader this file already exports, so it adds no global.
wbRoundedPathD.flat = function (d) {
  const tokens = (d || "").match(/[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?/g);
  if (!tokens) return [];
  const segs = [];
  let i = 0, px = 0, py = 0, sx = 0, sy = 0, cmd = "";
  const num = () => parseFloat(tokens[i++]);
  const lineTo = (x, y) => { segs.push([px, py, x, y]); px = x; py = y; };
  const cubic = (x1, y1, x2, y2, x, y) => {
    const x0 = px, y0 = py;
    for (let k = 1; k <= 12; k++) {
      const t = k / 12, u = 1 - t;
      lineTo(u * u * u * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t * t * t * x, u * u * u * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t * t * t * y);
    }
  };
  const arc = (rx, ry, rot, large, sweep, x, y) => { // SVG endpoint arc (F.6.5) turned into a centre, sampled
    rx = Math.abs(rx); ry = Math.abs(ry);
    if (!rx || !ry || (x === px && y === py)) { lineTo(x, y); return; }
    const phi = (rot * Math.PI) / 180, cp = Math.cos(phi), sp = Math.sin(phi);
    const dx = (px - x) / 2, dy = (py - y) / 2;
    const x1 = cp * dx + sp * dy, y1 = -sp * dx + cp * dy;
    const lam = (x1 * x1) / (rx * rx) + (y1 * y1) / (ry * ry);
    if (lam > 1) { rx *= Math.sqrt(lam); ry *= Math.sqrt(lam); }
    const sq = Math.max(0, (rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1) / (rx * rx * y1 * y1 + ry * ry * x1 * x1));
    const k0 = (large === sweep ? -1 : 1) * Math.sqrt(sq);
    const cx1 = (k0 * rx * y1) / ry, cy1 = (-k0 * ry * x1) / rx;
    const cx = cp * cx1 - sp * cy1 + (px + x) / 2, cy = sp * cx1 + cp * cy1 + (py + y) / 2;
    const ang = (ux, uy, vx, vy) => Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy);
    const t1 = ang(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry);
    let dt = ang((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry);
    if (!sweep && dt > 0) dt -= 2 * Math.PI;
    if (sweep && dt < 0) dt += 2 * Math.PI;
    const n = Math.max(6, Math.ceil(Math.abs(dt) / (Math.PI / 12)));
    for (let k = 1; k <= n; k++) {
      const t = t1 + (dt * k) / n;
      lineTo(cp * rx * Math.cos(t) - sp * ry * Math.sin(t) + cx, sp * rx * Math.cos(t) + cp * ry * Math.sin(t) + cy);
    }
    px = x; py = y;
  };
  while (i < tokens.length) {
    if (/^[A-Za-z]$/.test(tokens[i])) cmd = tokens[i++];
    if (i >= tokens.length && cmd !== "Z" && cmd !== "z") break;
    switch (cmd) {
      case "M": px = num(); py = num(); sx = px; sy = py; cmd = "L"; break;
      case "m": px += num(); py += num(); sx = px; sy = py; cmd = "l"; break;
      case "L": lineTo(num(), num()); break;
      case "l": { const x = px + num(); lineTo(x, py + num()); break; }
      case "H": lineTo(num(), py); break;
      case "h": lineTo(px + num(), py); break;
      case "V": lineTo(px, num()); break;
      case "v": lineTo(px, py + num()); break;
      case "C": { const a = num(), b = num(), c = num(), e = num(), x = num(); cubic(a, b, c, e, x, num()); break; }
      case "c": { const a = px + num(), b = py + num(), c = px + num(), e = py + num(), x = px + num(); cubic(a, b, c, e, x, py + num()); break; }
      case "A": { const rx = num(), ry = num(), rot = num(), lg = num(), sw = num(), x = num(); arc(rx, ry, rot, lg, sw, x, num()); break; }
      case "a": { const rx = num(), ry = num(), rot = num(), lg = num(), sw = num(), x = px + num(); arc(rx, ry, rot, lg, sw, x, py + num()); break; }
      case "Z": case "z": lineTo(sx, sy); cmd = ""; break;
      default: i += 1;
    }
  }
  return segs;
};
