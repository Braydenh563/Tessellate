(() => {
  // whiteboard-path-move.js: a sketch's path data moved, scaled and rotated (`wbTransformPathD`, its translator),
  // and the box a path covers (`wbPathBBox`). Split out of whiteboard-handles.js (LEDGER L624, the 800-line bar);
  // loads right after it, wrapped; nothing here runs at load.
  
  // --- Sketch move/resize (ROADMAP.md Tier 2 §11 / user-reported: "can't
  // move objects drawn on the whiteboard", "can't resize... can't shorten
  // lines") -------------------------------------------------------------------
  //
  // Cards and objects have real x/y/width/height columns; a sketch is just an
  // SVG path string (`d`), so "move" and "resize" both mean rewriting the
  // coordinates inside that string rather than moving a positioned element.
  // This is *not* a general SVG path parser, it only has to round-trip
  // exactly the commands this app's own drawing tools ever emit (see the
  // `pointermove` handler above: `M`/`L` for pen and lines, `C` for link
  // curves, `h`/`v`/`Z` for rect, `a` for circle): a path from anywhere else
  // was never a possibility, so there is no reason to handle SVG's full
  // command set.
  //: `rotate` (degrees, about `anchorX`/`anchorY`) is what a sketch didn't
  //: have: cards and objects rotate (a drag handle + a stored `rotation`
  //: column), but a sketch *is* its path data, and rotating a path correctly
  //: needs care `dx`/`sx` alone don't: `h`/`v` (a purely horizontal/vertical
  //: relative line: this app's own rect tool emits them) can't represent a
  //: rotated line at all, since rotating "purely horizontal" by anything
  //: other than a multiple of 90° makes it not horizontal any more, so each
  //: becomes an absolute `L` instead once rotation is non-zero. `a` (the
  //: circle tool's arc pairs) stays relative, a rotation adds straight onto
  //: the arc's own `x-axis-rotation` parameter and rotates its endpoint
  //: delta; `rx`/`ry`/large-arc/sweep are unchanged, which is exact for a
  //: *pure* rotation (no reflection): this app never emits a negative
  //: scale, so that combination doesn't need handling here.
  function wbTransformPathD(d, { dx = 0, dy = 0, sx = 1, sy = 1, rotate = 0, anchorX = 0, anchorY = 0 } = {}) {
    const theta = (rotate * Math.PI) / 180;
    const cos = Math.cos(theta), sin = Math.sin(theta);
    const mapPoint = (x, y) => {
      const scaledX = anchorX + (x - anchorX) * sx;
      const scaledY = anchorY + (y - anchorY) * sy;
      const relX = scaledX - anchorX, relY = scaledY - anchorY;
      return [anchorX + relX * cos - relY * sin + dx, anchorY + relX * sin + relY * cos + dy];
    };
    // A relative delta scales the same way a point's offset from the anchor
    // does, but never translates (dx/dy are a position's own change, not a
    // vector's).
    const mapDelta = (ddx, ddy) => {
      const scaledX = ddx * sx, scaledY = ddy * sy;
      return [scaledX * cos - scaledY * sin, scaledX * sin + scaledY * cos];
    };
    const tokens = d.match(/[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?/g);
    if (!tokens) return d;
    let i = 0, px = 0, py = 0; // current point, tracked only for h/v → L under rotation
    const out = [];
    while (i < tokens.length) {
      const cmd = tokens[i++];
      if (cmd === "M" || cmd === "L") {
        const x = parseFloat(tokens[i++]), y = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(x, y);
        out.push(cmd, mx, my);
        px = x; py = y;
      } else if (cmd === "C") {
        const n = [];
        for (let k = 0; k < 6; k++) n.push(parseFloat(tokens[i++]));
        const [x1, y1] = mapPoint(n[0], n[1]);
        const [x2, y2] = mapPoint(n[2], n[3]);
        const [x3, y3] = mapPoint(n[4], n[5]);
        out.push(cmd, x1, y1, x2, y2, x3, y3);
        px = n[4]; py = n[5];
      } else if (cmd === "h") {
        const ddx = parseFloat(tokens[i++]);
        if (rotate) {
          const [mx, my] = mapPoint(px + ddx, py);
          out.push("L", mx, my);
        } else {
          out.push(cmd, ddx * sx);
        }
        px += ddx;
      } else if (cmd === "v") {
        const ddy = parseFloat(tokens[i++]);
        if (rotate) {
          const [mx, my] = mapPoint(px, py + ddy);
          out.push("L", mx, my);
        } else {
          out.push(cmd, ddy * sy);
        }
        py += ddy;
      } else if (cmd === "a") {
        const rx = parseFloat(tokens[i++]) * sx, ry = parseFloat(tokens[i++]) * sy;
        const rot = parseFloat(tokens[i++]) + rotate, large = tokens[i++], sweep = tokens[i++];
        const edx = parseFloat(tokens[i++]), edy = parseFloat(tokens[i++]);
        const [mdx, mdy] = mapDelta(edx, edy);
        out.push(cmd, rx, ry, rot, large, sweep, mdx, mdy);
        px += edx; py += edy;
      } else if (cmd === "A") {
        //: The circle tool writes absolute arcs (`wbEllipseDrawD`), and this walk
        //: knew only the relative spelling, so it fell into the "unrecognised
        //: token" branch below and handed the path back unchanged: a circle
        //: could be selected and never moved, resized or rotated (the owner,
        //: 2026-09-14: "I still cant drag and select shapes"; measured in
        //: `scratchpad/ui-sweeps/marquee.js`, the pen strokes moved and every
        //: circle stayed). The endpoint is a point, so it maps as one.
        const rx = parseFloat(tokens[i++]) * sx, ry = parseFloat(tokens[i++]) * sy;
        const rot = parseFloat(tokens[i++]) + rotate, large = tokens[i++], sweep = tokens[i++];
        const ex = parseFloat(tokens[i++]), ey = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(ex, ey);
        out.push(cmd, rx, ry, rot, large, sweep, mx, my);
        px = ex; py = ey;
      } else if (cmd === "H") {
        const x = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(x, py);
        out.push("L", mx, my);
        px = x;
      } else if (cmd === "V") {
        const y = parseFloat(tokens[i++]);
        const [mx, my] = mapPoint(px, y);
        out.push("L", mx, my);
        py = y;
      } else if (cmd === "Z" || cmd === "z") {
        out.push(cmd);
      } else {
        return d; // an unrecognised token: leave the path untouched rather than corrupt it
      }
    }
    return out.join(" ");
  }

  //: **A path compiled once for a rigid move** (L-ui-modernisation-61): a
  //: function of `(dx, dy)` giving the same path that far away, or null for a
  //: path that is not a list of absolute points (a relative command, an arc or
  //: a one-axis `H`/`V` would need the pen tracked, which is
  //: `wbTransformPathD`'s job). A branch drag offsets every link inside the
  //: branch on every frame; tokenising each one per frame, or drawing its
  //: ribbon again from its two ends, was most of the frame.
  wbTransformPathD.translator = function (d) {
    const tokens = typeof d === "string" ? d.match(/-?\d*\.?\d+(?:[eE][-+]?\d+)?|[A-Za-z]/g) : null;
    if (!tokens) return null;
    const heads = [];
    const nums = [];
    const ys = [];
    let text = "";
    let y = false;
    for (const tok of tokens) {
      if (/[A-Za-z]/.test(tok)) {
        if (!"MLCQSTZ".includes(tok)) return null;
        text = (text === " " ? "" : text) + tok;
        y = false;
        continue;
      }
      heads.push(text);
      nums.push(Math.round(parseFloat(tok) * 100));
      ys.push(y);
      y = !y;
      text = " ";
    }
    const tail = text === " " ? "" : text;
    //: In hundredths, written as whole numbers and a looked-up fraction: a
    //: fractional number's text is the slow part of the frame, and integers
    //: and table reads came out four times faster for the same string (87ms
    //: against 362ms for 60,000 paths of 32 numbers, about one 200-topic drag).
    const write = wbTransformPathD.translator.write;
    return (dx, dy) => {
      const x = Math.round(dx * 100);
      const yy = Math.round(dy * 100);
      let out = "";
      for (let i = 0; i < nums.length; i++) out += heads[i] + write(nums[i] + (ys[i] ? yy : x));
      return out + tail;
    };
  };
  //: A whole number of hundredths as the text of the number: "-0.05" for -5,
  //: "12.5" for 1250. ".05" for 5, ".5" for 50, nothing for 0 is how one ends.
  wbTransformPathD.translator.fractions = Array.from({ length: 100 }, (_, r) => (r === 0 ? "" : r % 10 === 0 ? `.${r / 10}` : `.${String(r).padStart(2, "0")}`));
  wbTransformPathD.translator.write = (v) => {
    const a = v < 0 ? -v : v;
    return (v < 0 ? "-" : "") + Math.floor(a / 100) + wbTransformPathD.translator.fractions[a % 100];
  };

  //: The bounding box of a path this app drew, walked the same way a real SVG
  //: renderer would (tracking the pen's current point through relative
  //: commands) rather than just min/maxing every raw number, `h`/`v`/`a`'s
  //: numbers are deltas and radii, not coordinates, and mixing them into a
  //: coordinate min/max would produce a nonsense box.
  function wbPathBBox(d) {
    const tokens = d.match(/[MLCHVAZmlchvaz]|-?\d*\.?\d+(?:[eE]-?\d+)?/g);
    if (!tokens) return null;
    let i = 0, px = 0, py = 0;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    const visit = (x, y) => {
      minX = Math.min(minX, x); minY = Math.min(minY, y);
      maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
    };
    while (i < tokens.length) {
      const cmd = tokens[i++];
      if (cmd === "M" || cmd === "L") {
        px = parseFloat(tokens[i++]); py = parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "C") {
        const n = [];
        for (let k = 0; k < 6; k++) n.push(parseFloat(tokens[i++]));
        visit(n[0], n[1]); visit(n[2], n[3]); visit(n[4], n[5]);
        px = n[4]; py = n[5];
      } else if (cmd === "h") {
        px += parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "v") {
        py += parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "a" || cmd === "A") {
        const rx = parseFloat(tokens[i++]), ry = parseFloat(tokens[i++]);
        i += 3; // x-axis-rotation, large-arc-flag, sweep-flag: unused for a bbox
        let ex = parseFloat(tokens[i++]), ey = parseFloat(tokens[i++]);
        //: The circle tool writes absolute arcs (`A`, `wbEllipseDrawD`), and this
        //: parser only knew the relative spelling: a circle's box collapsed to
        //: its first point, so a marquee dragged over one selected nothing
        //: unless it happened to cover that point (INBOX 252, the owner: "when
        //: I drag over shapes with the select tool, they dont get selected").
        if (cmd === "A") { ex -= px; ey -= py; }
        // Exact for the axis-aligned circle/ellipse this tool ever draws: two
        // half-arcs whose shared chord's midpoint is the ellipse's own centre.
        const midX = px + ex / 2, midY = py + ey / 2;
        visit(midX - rx, midY - ry);
        visit(midX + rx, midY + ry);
        px += ex; py += ey;
      } else if (cmd === "H") {
        px = parseFloat(tokens[i++]);
        visit(px, py);
      } else if (cmd === "V") {
        py = parseFloat(tokens[i++]);
        visit(px, py);
      }
      // Z/z closes back to the last M, doesn't move the pen for bbox purposes.
    }
    return isFinite(minX) ? { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY } : null;
  }
  Object.assign(window, { wbTransformPathD, wbPathBBox });
})();
