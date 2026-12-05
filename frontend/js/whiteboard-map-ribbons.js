(() => {
  // whiteboard-map-ribbons.js: a map branch drawn as a filled ribbon, its weights and arrowheads, and the cubic
  // sampling under it. Split out of whiteboard-map-edges.js (LEDGER L624, the 800-line bar); loads right after it,
  // wrapped; nothing here runs at load.
  //: **A branch is a shape, not a line** (INBOX 180: "can you give the direction
  //: connectors a better and more modern professional look??", after 177 asked
  //: for Coggle's refined thick branches).
  //:
  //: Coggle's branches are not strokes: each one is a filled ribbon, wide where
  //: it leaves the parent and narrow where it reaches the child, which is what
  //: makes a map read as a tree growing outwards rather than as a diagram of
  //: boxes joined by wires. It also carries the direction the earlier report
  //: asked for without an arrowhead on every line: thick end to thin end says
  //: which way the branch runs, at every zoom, with nothing extra drawn.
  //:
  //: Sampled rather than solved: the offset curve of a cubic is not itself a
  //: cubic, so the honest way to draw one is to walk the curve, take the normal
  //: at each step, and push out by half the width wanted there. Twenty-four
  //: steps is smooth at every zoom this canvas allows (the curve is at most a
  //: few hundred units across and the error between samples is well under a
  //: pixel at 4x), and the whole ribbon is one closed path either way.
  //:
  //: Only the default curve is drawn this way. An edge explicitly set to
  //: straight, elbow or dashed through the link ring keeps its stroke: a dash
  //: is a property of a stroke and has no meaning on a fill, and a person who
  //: chose a plain line asked for a plain line.
  const WB_MAP_RIBBON_STEPS = 24;
  const WB_MAP_RIBBON_WIDE = 6.5;
  const WB_MAP_RIBBON_THIN = 2;

  //: **Per-branch thickness** (MINDMAP_PLAN.md item 177, "connection line
  //: styles: per-branch thickness, dash and arrowhead"). A multiplier rather
  //: than a width, because the same value has to scale two different drawings:
  //: the ribbon, whose two ends are 6.5 and 2 units apart, and the stroke the
  //: other three line shapes keep, which is 3px in the stylesheet. A number of
  //: pixels would have to be written twice and would drift.
  //:
  //: Three steps and not a slider: a map's lines are read against each other, so
  //: what matters is that one branch is heavier than its neighbour, and a
  //: continuum of widths nobody can tell apart is a control that only makes
  //: maps inconsistent. Medium is stored as nothing at all, like every other
  //: default this strip writes.
  const WB_MAP_EDGE_WEIGHTS = { thin: 0.55, thick: 1.7 };

  function wbMapEdgeWeight(child) {
    return WB_MAP_EDGE_WEIGHTS[wbMapThemedData(child).edge_width] || 1;
  }

  //: Whether *this* line ends in an arrowhead.
  //:
  //: The default differs by drawing, which is why this is a function and not a
  //: boolean field: a ribbon carries its direction in the taper and gets no
  //: head (a marker on a closed outline would be placed at the end of the
  //: outline, back at the parent), while a plain stroke has no taper and has
  //: had a head since the branch-direction report. `edge_arrow` overrides
  //: whichever default applies, so the strip's toggle can add a head to a
  //: ribbon and take one off a straight line.
  function wbMapEdgeHasArrow(child) {
    const set = wbMapThemedData(child).edge_arrow;
    if (set === "on") return true;
    if (set === "off") return false;
    return !wbMapEdgeIsRibbon(child);
  }

  function wbMapCubicAt(t, p0, c0, c1, p1) {
    const u = 1 - t;
    const x = u * u * u * p0.x + 3 * u * u * t * c0.x + 3 * u * t * t * c1.x + t * t * t * p1.x;
    const y = u * u * u * p0.y + 3 * u * u * t * c0.y + 3 * u * t * t * c1.y + t * t * t * p1.y;
    //: The derivative, for the normal. Taken analytically because a difference
    //: between two samples is wrong at exactly the two places it matters most,
    //: the ends, where there is no sample on one side.
    const dx = 3 * u * u * (c0.x - p0.x) + 6 * u * t * (c1.x - c0.x) + 3 * t * t * (p1.x - c1.x);
    const dy = 3 * u * u * (c0.y - p0.y) + 6 * u * t * (c1.y - c0.y) + 3 * t * t * (p1.y - c1.y);
    return { x, y, dx, dy };
  }

  function wbMapRibbonD(parent, child, layout) {
    const a = wbMapEdgeAnchors(parent, child, layout);
    //: The same four points the stroked curve is drawn from, waypoint and all
    //: (`wbMapEdgeCubic`): a ribbon that ignored the bend would be the default
    //: line shape on this map quietly refusing the control, which is the one
    //: way a feature can be "built" and do nothing on most of a map.
    const { p0, c0, c1, p1 } = wbMapEdgeCubic(a, child);
    const weight = wbMapEdgeWeight(child);
    //: An arrowhead on a ribbon is part of the ribbon, not a marker: the shape
    //: is closed, so a `marker-end` would be placed at the end of the outline,
    //: which is back at the parent. The body therefore stops short and the last
    //: sixth of the run becomes a barb and a tip, which is also the only way the
    //: head can taper out of a shape whose width is already varying.
    const arrow = wbMapEdgeHasArrow(child);
    const bodyEnd = arrow ? 0.84 : 1;
    const left = [];
    const right = [];
    const halfAt = (t) => weight * (WB_MAP_RIBBON_THIN
      + (WB_MAP_RIBBON_WIDE - WB_MAP_RIBBON_THIN) * (1 - t) * (1 - t)) / 2;
    //: More samples on a longer branch (INBOX 609): one per 40 units of chord
    //: past the 24 a short branch has always had, so the spline below is never
    //: asked to bridge a long stretch of a changing width on two points.
    const steps = Math.min(96, Math.max(WB_MAP_RIBBON_STEPS, Math.ceil(Math.hypot(p1.x - p0.x, p1.y - p0.y) / 40)));
    for (let i = 0; i <= steps; i += 1) {
      //: Eased rather than linear, so the branch keeps its weight for the first
      //: part of its run and tapers over the second, which is how a real branch
      //: (and Coggle's) looks; a straight ramp reads as a wedge.
      const t = (i / steps) * bodyEnd;
      const point = wbMapCubicAt(t, p0, c0, c1, p1);
      const length = Math.hypot(point.dx, point.dy) || 1;
      const nx = -point.dy / length;
      const ny = point.dx / length;
      const half = halfAt(t);
      left.push([point.x + nx * half, point.y + ny * half]);
      right.push([point.x - nx * half, point.y - ny * half]);
    }
    let tip = null;
    if (arrow) {
      const barb = wbMapCubicAt(bodyEnd, p0, c0, c1, p1);
      const length = Math.hypot(barb.dx, barb.dy) || 1;
      const nx = -barb.dy / length;
      const ny = barb.dx / length;
      // Wide enough to read as a head against the body it grew out of, and
      // scaled with the branch so a thin line does not get a fat point.
      const wide = Math.max(halfAt(bodyEnd) * 2.4, 3.4 * weight);
      left.push([barb.x + nx * wide, barb.y + ny * wide]);
      right.push([barb.x - nx * wide, barb.y - ny * wide]);
      const end = wbMapCubicAt(1, p0, c0, c1, p1);
      tip = [end.x, end.y];
    }
    const at = (pt) => `${wbMapTenth(pt[0])} ${wbMapTenth(pt[1])}`;
    const forward = `M${at(left[0])}${wbMapSmoothThrough(left, at)}`;
    const point = tip ? `L${at(tip)}` : "";
    right.reverse();
    const back = `L${at(right[0])}${wbMapSmoothThrough(right, at)}`;
    return `${forward}${point}${back}Z`;
  }

  //: **Each side of a ribbon is a curve, not a polyline** (INBOX 609: "on
  //: longer mind map links, I can actually see the hard bends in the line and
  //: it isnt a smooth curve"). The sides used to be the samples joined by `L`,
  //: which is smooth while a segment is a few pixels long and shows every
  //: corner once a branch runs a thousand units and the view zooms in: the
  //: sweep (`bm1005-curve.js`) measured 4.5 to 8 degrees of turn inside one
  //: unit of outline, at every sample, on four long branches.
  //:
  //: A Catmull-Rom spline through the same samples, written as one cubic per
  //: span: each span's two controls sit a sixth of the way along the chord
  //: between its neighbours, so the tangent is shared at every sample and the
  //: outline has no corner anywhere along a side (only the three it means to
  //: have: the parent end, the barb and the tip). The ends reflect their
  //: neighbour rather than repeat themselves, so the first and last spans keep
  //: their slope instead of flattening into the node.
  //: **A number to a tenth, as `${Math.round(v * 10) / 10}` writes it, from
  //: integers** (L-mindmap-25). A long ribbon is about 600 numbers, and
  //: printing the rounded double was half of `wbMapRibbonD`: the drop of a
  //: linked branch draws 300 cross-links and 150 lines through it. The two
  //: agree on every value, NaN and -0 included (`tests/test_map_ribbon_tenth.py`).
  function wbMapTenth(v) {
    const r = Math.round(v * 10);
    if (!(r % 10)) return String(r / 10);
    const a = r < 0 ? -r : r;
    return `${r < 0 ? "-" : ""}${(a - (a % 10)) / 10}.${a % 10}`;
  }

  //: The two controls are written into one pair each, not a new pair per span.
  function wbMapSmoothThrough(points, at) {
    const n = points.length;
    const c1 = [0, 0];
    const c2 = [0, 0];
    let d = "";
    for (let i = 0; i + 1 < n; i += 1) {
      const p1 = points[i];
      const p2 = points[i + 1];
      const p0 = i > 0 ? points[i - 1] : [2 * p1[0] - p2[0], 2 * p1[1] - p2[1]];
      const p3 = i + 2 < n ? points[i + 2] : [2 * p2[0] - p1[0], 2 * p2[1] - p1[1]];
      c1[0] = p1[0] + (p2[0] - p0[0]) / 6;
      c1[1] = p1[1] + (p2[1] - p0[1]) / 6;
      c2[0] = p2[0] - (p3[0] - p1[0]) / 6;
      c2[1] = p2[1] - (p3[1] - p1[1]) / 6;
      d += `C${at(c1)} ${at(c2)} ${at(p2)}`;
    }
    return d;
  }

  //: Which of the two drawings this edge gets. One place, because the render,
  //: the per-frame drag update and the class that styles it all have to agree:
  //: a ribbon painted with a stroke rule is a blob, and a stroke painted with a
  //: fill rule is invisible.
  function wbMapEdgeIsRibbon(child) {
    const themed = wbMapThemedData(child);
    return (themed.edge_style || WB_MAP_LAYOUT_EDGE[child._bl || wbMapLayout()] || "curve") === "curve" && !themed.edge_dashed;
  }
  Object.assign(window, { wbMapEdgeWeight, wbMapEdgeHasArrow, wbMapCubicAt, wbMapRibbonD, wbMapEdgeIsRibbon });
})();
