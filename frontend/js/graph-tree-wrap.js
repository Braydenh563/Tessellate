//: **The Tree's shape: a bracket per category, its notes in columns** (L-graph-100: 36 notes at 1440x900
//: were one column, 15% of the width at k 0.45). A category's notes stand in columns of at most `most`
//: notes, and `most` is the height whose drawing fits the canvas at the largest zoom, so a wide canvas
//: gets a wide tree and a tall one a single column.
//: **Siblings never read as a chain** (the owner, 2026-12-22: "it kinda looks like all the nodes have one
//: which links to the next which links to the next"): the columns were filled across, one row for most
//: categories, and every line ran through the dots before its own (71 crossings on the 51-note seed). A
//: line leaves the category on a trunk, runs above the block to its column, down beside it and in to its
//: note, so it passes between dots; a column is two notes or more. A note with replies keeps a row of its
//: own under the columns, each reply one column on from the note it answers.
//: Pure maths over the d3 hierarchy: `x` is down, `y` across, as `d3.tree` has them.
window.gcLayouts.treeWrap = (() => {
  //: Screen px from one column to the next: a name of 30 characters, its dot and the trunk; then closer, the names cut
  //: sooner, where only one column more shows every row (the owner, 2026-12-26: "tree graph gets cut off at the top").
  const PITCHES = [272, 212, 172];
  const LAST = 44; // and past the last column's names, the fit's own margins
  const NARROW = 116; // the same on a phone, whose names are cut to 14 (`gcLabelText`)
  const STUB = 24; // world units from a trunk to the dots it serves
  const CURL = 36; // and from where a reply's line leaves its note's row to the reply
  const ROW = 34; // `TREE_ROW`, the rows at the default Spread
  const WHOLE = 0.4; // `frameTree` shows a tree whole down to this zoom,
  const READ = 0.5; // and past it pans at this one, where a row (34) is as tall as a name
  const GAPS = [1, 0.75, 0.5, 0.3]; // rows left empty between two categories, the most that lets every name in
  const NAMED = 16; // screen px a row needs for its name to be drawn (`gcPlaceLabels`)
  //: `most` rows in a column, or with `cols` as many columns as the widest category takes, three rows at the least.
  const rowsOf = (n, most, cols) => (cols ? Math.max(Math.min(n, 3), Math.ceil(n / cols)) : n ? Math.ceil(n / Math.ceil(n / most)) : 0);

  //: The zoom a tree of `most` notes a column would be framed at, `frameTree`'s margins counted.
  function plan(blocks, most, { width, height, row, col, name, gap, even }) {
    const cols = even ? Math.ceil(Math.max(1, ...blocks.map((b) => b.flat.length)) / most) : 0;
    let rows = (blocks.length - 1) * gap;
    let across = 1;
    for (const { flat, used } of blocks) {
      rows += rowsOf(flat.length, most, cols) + used;
      across = Math.max(across, Math.ceil(flat.length / most));
    }
    return { k: Math.min(1, (height - 20) / ((rows - 1) * row + 80), (width - LAST - across * name) / (2 * col)), most, cols };
  }

  //: A note and its replies: the rows it takes, the note level with the middle of its replies.
  function seat(point, y, top, row, step) {
    point.y = y;
    point.data.nameRoom = point.children ? step - CURL : 0;
    let used = 0;
    for (const kid of point.children || []) {
      kid.route = { curl: CURL };
      used += seat(kid, y + step, top + used * row, row, step);
    }
    const [first, last] = [point.children?.[0], point.children?.at(-1)];
    point.x = first ? (first.x + last.x) / 2 : top + row / 2;
    return used || 1;
  }

  //: The note one nearer the category on the same trunk (`route.near`), for `trunks` below.
  function along(flat, deep, rows, mid) {
    const first = [...flat.slice(0, rows), ...deep];
    first.forEach((note, i) => { note.route.near = [first[i + 1], first[i - 1]].find((n) => n && (note.x < mid ? n.x > note.x && n.x <= mid : n.x < note.x && n.x >= mid)); });
    for (let i = rows; i < flat.length; i += 1) if (i % rows) flat[i].route.near = flat[i - 1];
  }

  const nameWidth = (node) => window.GraphCanvasKit?.gcLabelWidth?.(String(node?.preview || ""), 12) ?? 0;

  function layout(laid, width, height, row, col) {
    row = Math.max(24, row);
    const blocks = (laid.children || []).map((cat) => {
      const kids = cat.children || [];
      const deep = kids.filter((k) => k.children);
      return { cat, deep, flat: kids.filter((k) => !k.children), used: deep.reduce((n, k) => n + k.leaves().length, 0) };
    });
    const widest = Math.max(1, ...blocks.map((b) => b.flat.length));
    const reach = Math.max(1, ...blocks.flatMap((b) => b.deep.map((k) => k.height + 1)));
    const planned = (gap, name, even = false) => {
      const room = { width, height, row, col, name };
      let best = plan(blocks, widest, { ...room, gap, even });
      for (let n = widest - 1; n >= 2; n -= 1) {
        const next = plan(blocks, n, { ...room, gap, even });
        if (next.k > best.k + 0.01) best = next;
      }
      return { ...best, gap, name };
    };
    //: **A dozen small categories fit whole** (the owner, 2026-12-23: the Tree is "a little too close", its first and
    //: last categories off the map): the empty rows between them were a third of its height, so they give way first.
    //: A Spread asked for wider than the canvas holds gives way too: every row in view comes before air between them.
    const pitches = width < 600 ? [NARROW] : PITCHES;
    const tries = pitches.flatMap((name) => GAPS.map((gap) => [gap, name]));
    const first = (ok, even) => tries.reduce((hit, [gap, name]) => hit || [planned(gap, name, even)].find(ok), null);
    const whole = (p) => p.k >= WHOLE;
    //: **Then every category takes the columns the largest one has** (the owner, 2026-12-26, views "too close"): 75
    //: notes at 1366x768 ran 33 px off the top, a category of 11 in two columns under one of 17 in three.
    const choose = () => first((p) => p.k * row >= NAMED) || first(whole) || first(whole, true);
    let best = choose();
    if (!best && row > ROW) {
      row = ROW;
      best = choose();
    }
    //: Fit was pressed: every note in view, however small (`graphFitWhole`).
    const all = typeof gcTab !== "undefined" && gcTab?.fitWhole;
    if (!best && all) for (const name of pitches) for (const even of [false, true]) {
      const p = planned(GAPS.at(-1), name, even);
      if (!best || p.k > best.k) best = p;
    }
    const shown = Boolean(best);
    let { k, most, cols } = (best ||= planned(GAPS[0], pitches[0]));
    const { gap, name } = best;
    laid.whole = shown; // said to Fit, which lays the tree out again to be seen whole (`graphFitWhole`)
    if (!shown) {
      //: Too tall to show whole: the columns the width holds at the zoom it is read at.
      k = READ;
      cols = 0;
      col = Math.max(130, Math.min(col, (width - LAST - name) / (2 * k)));
      most = Math.max(2, Math.ceil(widest / Math.max(1, Math.floor((width - LAST - 2 * col * k) / name))));
    }
    //: **A category's name has its room**: it stands between its dot and its notes' trunk, and "Courses & Study" was
    //: wider than that, so it was not drawn at all. The notes move out by what the width has to spare, and a name
    //: still too long is cut (`gcTreeCut`, from `nameRoom`).
    const across = Math.max(1, ...blocks.map((b) => Math.ceil(b.flat.length / Math.max(1, rowsOf(b.flat.length, most, cols)))));
    const longest = Math.max(0, ...blocks.map((b) => nameWidth(b.cat.data)));
    const wants = (longest + 30) / k + STUB - col;
    const spare = (width - LAST - across * name) / k - 2 * col;
    const at = 2 * col + Math.max(0, Math.min(wants, spare));
    const pitch = (name / k) * Math.max(1, col / 235);
    //: A reply chain too long for the width closes up to stay in it.
    const step = Math.max(72, Math.min(pitch, ((width - LAST - name) / k - at) / Math.max(1, reach - 1)));
    let top = 0;
    for (const { cat, flat, deep } of blocks) {
      const rows = rowsOf(flat.length, most, cols);
      flat.forEach((note, i) => {
        const seatRow = i % rows;
        const column = Math.floor(i / rows);
        note.x = top + (seatRow + 0.5) * row;
        note.y = at + column * pitch;
        note.route = { stub: STUB, up: column ? (seatRow + 0.5) * row : 0, first: at - col - STUB };
        //: A name ends before the next column's trunk (`gcLabelText`): too long, it met the name there and was left out.
        note.data.nameRoom = i + rows < flat.length ? pitch - STUB : 0;
      });
      let used = rows;
      for (const note of deep) {
        note.route = { stub: STUB, up: 0 };
        used += seat(note, at, top + used * row, row, step);
      }
      cat.x = top + (Math.max(1, used) * row) / 2;
      along(flat, deep, rows, cat.x);
      cat.y = col;
      cat.data.nameRoom = at - col - STUB;
      cat.route = { stub: STUB, up: 0 };
      top += (Math.max(1, used) + gap) * row;
    }
    laid.x = blocks.length ? (blocks[0].cat.x + blocks.at(-1).cat.x) / 2 : 0;
    laid.y = 0;
    return laid;
  }

  //: The zoom `frameTree` shows a tree at. "Nearly fits" is 0.4; past it the Tree pans at the zoom its columns were
  //: chosen for, and any other shape fits its width.
  const fit = (both, wide, own) => (both >= WHOLE || (own && gcTab.fitWhole) ? both : own && gcTab.layoutKind === "tree" ? READ : wide);

  return { layout, fit };
})();

//: The line itself, square with small rounded corners, hung from its two ends so it follows them in a glide.
//: A reply's runs level behind its note's name and curves only at the end.
window.gcLayouts.treeWrap.path = ({ source: a, target: b, route }) => {
  if (route.on) {
    const [x, by] = [b.x - route.on, Math.sign(b.y - a.y) * 7];
    return `M${x},${a.y - by}L${x},${b.y - by}Q${x},${b.y} ${x + 7},${b.y}L${b.x},${b.y}`;
  }
  if (route.curl) {
    const [from, mid] = [b.x - route.curl, b.x - route.curl / 2];
    return `M${a.x},${a.y}L${from},${a.y}C${mid},${a.y} ${mid},${b.y} ${b.x},${b.y}`;
  }
  const trunk = b.x - route.stub;
  const turn = a.x + route.first;
  const over = b.y - route.up;
  const via = route.up ? [[turn, a.y], [turn, over], [trunk, over], [trunk, b.y]] : [[trunk, a.y], [trunk, b.y]];
  const points = [[a.x, a.y], ...via, [b.x, b.y]].filter((p, i, all) => !i || Math.hypot(p[0] - all[i - 1][0], p[1] - all[i - 1][1]) > 0.01);
  const at1 = (p) => `${Math.round(p[0] * 10) / 10},${Math.round(p[1] * 10) / 10}`; // two thousand of these a paint
  let d = `M${at1(points[0])}`;
  for (let i = 1; i < points.length - 1; i += 1) {
    const [from, at, to] = [points[i - 1], points[i], points[i + 1]];
    const cut = (p) => {
      const long = Math.hypot(p[0] - at[0], p[1] - at[1]);
      const r = Math.min(7, long / 2) / long;
      return [at[0] + (p[0] - at[0]) * r, at[1] + (p[1] - at[1]) * r];
    };
    d += `L${at1(cut(from))}Q${at1(at)} ${at1(cut(to))}`;
  }
  return `${d}L${at1(points.at(-1))}`;
};

//: **A trunk is drawn once** (L-graph-2702): each note's own line is the whole way from its category, so a category of
//: 140 laid 140 strokes on one trunk, most of them for notes off screen. For a map at rest each note's line is only
//: its step along the trunk from the note before it: the same picture, and a note out of view costs nothing.
window.gcLayouts.treeWrap.trunks = (edges) => {
  const by = new Map(edges.map((e) => [e.route, e]));
  return edges.map((e) => {
    const near = by.get(e.route?.near?.route)?.target;
    return near ? ({ kind: e.kind, source: near, target: e.target, route: { on: e.route.stub } }) : e;
  });
};
