// Tessellate: the graph worker, the untangle clean-up and settling (loaded by graph-worker.js).
//
// The clean-up steps, the layout, order and fan passes, keeping the best result, and
// settling an untangled layout.

//: **What is left on a line is pushed off it, once, at the end** (INBOX 1400).
//: The notes that stand on a line when the last relax rests stay there: the clearance
//: force is a push the links pull back, and in a crowded category no ring of
//: spots round the note is both clear of lines and of notes (tried; 5 of 13
//: stayed). So the last step is a projection, not a force: up to
//: `UNTANGLE_CLEAN_ITERS` times, each note nearer a line than its radius and
//: `UNTANGLE_CLEAN_MARGIN` steps straight off it (the note that is free, else
//: the line's two ends), and notes pushed into each other part. Nothing
//: pulls back, and no note travels past `UNTANGLE_CLEAN_FAR`. Half the turns
//: of round 4 (60): 6 layouts offline left 15 notes on lines at 186 notes with 30
//: and 18 with 60, 1.3 and 1.5 at 36, so the later turns cost time and moved nothing.
const UNTANGLE_CLEAN_ITERS = 30;
const UNTANGLE_CLEAN_MARGIN = 3;
const UNTANGLE_CLEAN_FAR = 40;
const UNTANGLE_CLEAN_SLACK = 12;
//: A note between two lines closer than its width cannot be pushed off one
//: without the other: it steps to the nearest spot, in rings round where it
//: stands, that is clear of every line and note, at the fewest crossings it
//: adds (at most `UNTANGLE_CLEAN_COST`; a note on a line reads worse).
const UNTANGLE_CLEAN_RINGS = 8;
const UNTANGLE_CLEAN_TURNS = 16;
const UNTANGLE_CLEAN_COST = 3;
const UNTANGLE_CLEAN_SWEEPS = 3;
// The squared distance from the note to line `k`, from the points filed with it (the chord too when it is drawn curved).
function lineGridGap(note, k) {
  const grid = lineGrid;
  const count = grid.count[k];
  for (let i = 0; i < count * 2; i++) clearPts[i] = grid.pts[k * 10 + i];
  clearChordInv(count);
  clearNearest(note, count);
  return Math.min(clearNear[0], untangleChordD2(note, nodes[untangle.ea[k]], nodes[untangle.eb[k]]));
}

//: **Nearest first** (round 6). The step-off ran in index order and is cut by
//: its clock, so the notes the clock reached late stayed on their lines whatever
//: they needed. The notes on a line are ordered by how far into it they stand
//: (the radius and margin less the distance to the line, the deepest of the lines
//: it is on): the shallow ones cost one ring each, so more notes are off a
//: line when the clock runs out. Needs the line grid.
function untangleStepOrder(free) {
  const ea = untangle.ea;
  const eb = untangle.eb;
  const order = [];
  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i];
    if (!free(node)) continue;
    const need = (node.r || 8) + untangle.margin;
    let deepest = 0;
    for (const k of lineGridNear(node.x, node.y)) {
      if (ea[k] === i || eb[k] === i || !lineGridTouches(node, k)) continue;
      deepest = Math.max(deepest, need - Math.sqrt(lineGridGap(node, k)));
    }
    if (deepest > 0) order.push([deepest, i]);
  }
  order.sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  return order.map((entry) => entry[1]);
}

function untangleStepOff(i) {
  const node = nodes[i];
  const mine = untangle.incident[i];
  const x0 = node.x;
  const y0 = node.y;
  const before = mine.length ? crossingsOn(mine) : 0;
  const step = (node.r || 8) + CLEAR_GAP;
  let best = null;
  let cost = UNTANGLE_CLEAN_COST + 1;
  for (let ring = 1; ring <= UNTANGLE_CLEAN_RINGS; ring++) {
    for (let t = 0; t < UNTANGLE_CLEAN_TURNS; t++) {
      const angle = (2 * Math.PI * t) / UNTANGLE_CLEAN_TURNS;
      node.x = x0 + Math.cos(angle) * step * ring;
      node.y = y0 + Math.sin(angle) * step * ring;
      if (!untangleInside(node) || !untangleFree(node, node.x, node.y, COLLIDE_PAD / 2)) continue;
      if (untangleOnLine(i) || untangleLineOver(i)) continue;
      const added = mine.length ? crossingsOn(mine) - before : 0;
      if (added < cost) {
        cost = added;
        best = [node.x, node.y];
      }
    }
    if (best && cost <= 0) break;
  }
  node.x = best ? best[0] : x0;
  node.y = best ? best[1] : y0;
}

function untangleCleanup() {
  sliceClock.since = Date.now();
  sliceClock.end = Infinity;
  const step = untangleCleanupSteps().next();
  sliceClock.spent += Date.now() - sliceClock.since;
  return step.value;
}

function* untangleCleanupSteps() {
  // Each half of the cleanup (the pushes, the step-offs) gets half of what a pass gets.
  const half = untangleBudget() / 2;
  const until = workNow() + half;
  const free = (node) => node.fx == null && !node.placed;
  const startX = nodes.map((n) => n.x);
  const startY = nodes.map((n) => n.y);
  const ea = untangle.ea;
  const eb = untangle.eb;
  // The (line, note) pairs near enough to matter and the note pairs near
  // enough to meet, found once: a push moves a note a few steps, not across the map.
  untangleReach();
  untangle.margin = UNTANGLE_CLEAN_MARGIN + UNTANGLE_CLEAN_SLACK;
  lineGridBuild(untangle.widest + untangle.margin);
  // Line by line, then note by note, as the pushes below were tuned in that order.
  const pairs = [];
  let stuck = false;
  for (let m = 0; m < nodes.length; m++) {
    const node = nodes[m];
    for (const k of lineGridNear(node.x, node.y)) {
      if (ea[k] !== m && eb[k] !== m && lineGridTouches(node, k)) pairs.push(k * nodes.length + m);
    }
  }
  pairs.sort((p, q) => p - q);
  // A line's drawn points are kept with it (`lineCurveFile`) and filed again only when one of its ends moved: `stale`.
  const stale = new Uint8Array(ea.length);
  const touched = (idx) => {
    for (const k of untangle.incident[idx]) stale[k] = 1;
  };
  untangle.margin = UNTANGLE_CLEAN_MARGIN;
  for (let i = 0; i < nodes.length && !stuck; i++) stuck = untangleOnLine(i);
  const meet = [];
  // Every pair is looked at (n²/2: 2M at 2,000 notes), so the radii are read once and the square test comes before the root.
  const spread = stuck ? nodes.map(collideRadius) : [];
  const gap = 2 * UNTANGLE_CLEAN_SLACK;
  for (let i = 0; stuck && i < nodes.length; i++) {
    const ni = nodes[i];
    for (let j = i + 1; j < nodes.length; j++) {
      // The collision force's own radii: a smaller gap would be pushed back open by the next tick.
      const need = spread[i] + spread[j];
      const dx = ni.x - nodes[j].x;
      const dy = ni.y - nodes[j].y;
      const reach = need + gap;
      if (dx * dx + dy * dy < reach * reach * 1.000001 && Math.hypot(dx, dy) < reach) meet.push([i, j, need]);
    }
  }
  for (let iter = 0; stuck && iter < UNTANGLE_CLEAN_ITERS && workNow() < until; iter++) {
    let moved = false;
    for (const at of pairs) {
      if (sliceOver()) yield;
      const k = Math.floor(at / nodes.length);
      const m = at % nodes.length;
      const a = nodes[ea[k]];
      const b = nodes[eb[k]];
      const node = nodes[m];
      const need = (node.r || 8) + untangle.margin;
      if (stale[k]) {
        lineCurveFile(k);
        stale[k] = 0;
      }
      if (!lineGridTouches(node, k)) continue;
      // The nearest point of the drawn line (curve or chord, whichever is nearer), from the points filed with it.
      for (let c = 0; c < lineGrid.count[k] * 2; c++) clearPts[c] = lineGrid.pts[k * 10 + c];
      clearChordInv(lineGrid.count[k]);
      clearNearest(node, lineGrid.count[k]);
      let qx = clearNear[1];
      let qy = clearNear[2];
      let d = Math.sqrt(clearNear[0]);
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const u = Math.max(0, Math.min(1, ((node.x - a.x) * dx + (node.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
      const cd = Math.hypot(node.x - a.x - u * dx, node.y - a.y - u * dy);
      if (cd < d) {
        d = cd;
        qx = a.x + u * dx;
        qy = a.y + u * dy;
      }
      let nx = node.x - qx;
      let ny = node.y - qy;
      const len = Math.hypot(nx, ny);
      if (len > 1e-6) {
        nx /= len;
        ny /= len;
      } else {
        const chord = Math.hypot(dx, dy) || 1;
        nx = -dy / chord;
        ny = dx / chord;
      }
      const push = need - d + 1;
      if (free(node)) {
        node.x += nx * push;
        node.y += ny * push;
        touched(m);
      } else if (free(a) || free(b)) {
        const share = (free(a) ? 1 : 0) + (free(b) ? 1 : 0);
        if (free(a)) {
          a.x -= (nx * push) / share;
          a.y -= (ny * push) / share;
          touched(ea[k]);
        }
        if (free(b)) {
          b.x -= (nx * push) / share;
          b.y -= (ny * push) / share;
          touched(eb[k]);
        }
      } else continue;
      moved = true;
    }
    // Notes pushed into each other part, except in the last quarter of the
    // turns: the lines have the last word, nothing ticks after them (`untangle.holding`).
    if (iter < UNTANGLE_CLEAN_ITERS * 0.75) {
      for (const [pi, qi, need] of meet) {
        if (sliceOver()) yield;
        const p = nodes[pi];
        const q = nodes[qi];
        const dx = q.x - p.x;
        const dy = q.y - p.y;
        const d = Math.hypot(dx, dy);
        if (d >= need) continue;
        const nx = d > 1e-6 ? dx / d : 1;
        const ny = d > 1e-6 ? dy / d : 0;
        const gap = need - d;
        const share = (free(p) ? 1 : 0) + (free(q) ? 1 : 0);
        if (!share) continue;
        if (free(p)) {
          p.x -= (nx * gap) / share;
          p.y -= (ny * gap) / share;
          touched(pi);
        }
        if (free(q)) {
          q.x += (nx * gap) / share;
          q.y += (ny * gap) / share;
          touched(qi);
        }
        moved = true;
      }
    }
    if (!moved) break;
  }
  // A note that travelled too far is put back: the point is to clear a line, not to move the map.
  nodes.forEach((node, i) => {
    if (Math.hypot(node.x - startX[i], node.y - startY[i]) > UNTANGLE_CLEAN_FAR) {
      node.x = startX[i];
      node.y = startY[i];
    }
  });
  untangle.margin = 1;
  untangleReach();
  lineGridBuild(untangle.widest + UNTANGLE_CLEAN_MARGIN + UNTANGLE_CLEAN_SLACK);
  nodeGridBuild(untangle.widest + COLLIDE_PAD / 2 + UNTANGLE_CLEAN_MARGIN);
  const stepUntil = workNow() + half;
  // A sweep that moved a note may have opened room for one it could not move: the notes still on a line go again while the clock lasts.
  for (let sweep = 0, any = true; any && sweep < UNTANGLE_CLEAN_SWEEPS && workNow() < stepUntil; sweep++) {
    any = false;
    for (const i of untangleStepOrder(free)) {
      if (workNow() >= stepUntil) break;
      if (sliceOver()) yield;
      // An earlier step may have cleared this one's line.
      if (!untangleOnLine(i)) continue;
      const x0 = nodes[i].x;
      const y0 = nodes[i].y;
      untangleStepOff(i);
      // It moved: its lines are filed again and it is in another cell for the next note.
      if (nodes[i].x !== x0 || nodes[i].y !== y0) {
        lineGridRefile(i);
        nodeGridMove(i);
        any = true;
      }
    }
  }
  lineGrid.live = false;
  nodeGrid.live = false;
  untangle.margin = 0;
  untangleUntouch(startX, startY);
  untangle.holding = untangleGlide(startX, startY) > 0;
  return untangle.holding ? 1 : 0;
}

//: The pushes' last quarter lets the lines win over the spacing, and the
//: put-back above ignores who moved into the old spot, so a cleanup could leave
//: two notes touching with nothing ticking after it (`untangle.holding`):
//: 3 seeds in 12 of tests/test_graph_layout.py's map before 2026-10-27, 0 now.
//: A moved note within 2 px of another is first parted from it by the shortfall
//: (a few px, so it stays off its line); one still touching after that goes back
//: to where it rested. Putting back alone cost 10 to 20 more notes on a line at
//: 300 notes. Each put-back round puts at least one note back, so it ends.
const UNTANGLE_TOUCH = 2;
const UNTANGLE_PART_ROUNDS = 6;
function untangleTouching(i) {
  const node = nodes[i];
  const ri = node.r || 8;
  for (let j = 0; j < nodes.length; j++) {
    const other = nodes[j];
    const need = ri + (other.r || 8) + UNTANGLE_TOUCH;
    const dx = other.x - node.x;
    if (other === node || dx >= need || dx <= -need) continue;
    const dy = other.y - node.y;
    if (dy >= need || dy <= -need || dx * dx + dy * dy >= need * need) continue;
    return j;
  }
  return -1;
}
function untangleUntouch(startX, startY) {
  const moved = (i) => nodes[i].x !== startX[i] || nodes[i].y !== startY[i];
  const free = (node) => node.fx == null && !node.placed;
  for (let round = 0, any = true; any && round < UNTANGLE_PART_ROUNDS; round++) {
    any = false;
    for (let i = 0; i < nodes.length; i++) {
      if (!moved(i)) continue;
      const j = untangleTouching(i);
      if (j < 0) continue;
      const p = nodes[i];
      const q = nodes[j];
      const dx = q.x - p.x;
      const dy = q.y - p.y;
      const d = Math.hypot(dx, dy);
      const nx = d > 1e-6 ? dx / d : 1;
      const ny = d > 1e-6 ? dy / d : 0;
      const short = (p.r || 8) + (q.r || 8) + UNTANGLE_TOUCH - d + 0.5;
      const share = (free(p) ? 1 : 0) + (free(q) ? 1 : 0);
      if (!share) continue;
      if (free(p)) {
        p.x -= (nx * short) / share;
        p.y -= (ny * short) / share;
      }
      if (free(q)) {
        q.x += (nx * short) / share;
        q.y += (ny * short) / share;
      }
      any = true;
    }
  }
  for (let any = true; any; ) {
    any = false;
    for (let i = 0; i < nodes.length; i++) {
      if (!moved(i)) continue;
      const j = untangleTouching(i);
      if (j < 0) continue;
      //: Of the two, the one that does not land back on a line, if the other moved too.
      let back = i;
      if (moved(j)) {
        const x = nodes[i].x;
        const y = nodes[i].y;
        nodes[i].x = startX[i];
        nodes[i].y = startY[i];
        const onLine = untangleOnLine(i);
        nodes[i].x = x;
        nodes[i].y = y;
        if (onLine) back = j;
      }
      nodes[back].x = startX[back];
      nodes[back].y = startY[back];
      any = true;
    }
  }
}

// A moved note stays inside its category's reach (the farthest of its notes
// from their middle when the pass began), so a move never stretches the map.
function untangleReach() {
  const groups = new Map();
  for (const node of nodes) {
    if (!groups.has(node.group)) groups.set(node.group, []);
    groups.get(node.group).push(node);
  }
  untangle.reach = new Map();
  untangle.widest = nodes.reduce((w, n) => Math.max(w, n.r || 8), 0);
  for (const [group, list] of groups) {
    const cx = list.reduce((a, n) => a + n.x, 0) / list.length;
    const cy = list.reduce((a, n) => a + n.y, 0) / list.length;
    const far = list.reduce((a, n) => Math.max(a, Math.hypot(n.x - cx, n.y - cy)), 0);
    untangle.reach.set(group, { cx, cy, far });
  }
}
function untangleInside(node) {
  const home = untangle.reach && untangle.reach.get(node.group);
  //: The hub's outer ring is placed on this very edge, so a hair of slack keeps
  //: it inside whichever way the last bit rounds (one ulp flipped a test).
  return !home || Math.hypot(node.x - home.cx, node.y - home.cy) <= home.far * UNTANGLE_REACH + 1e-6;
}

function untangleLayout() {
  sliceClock.since = Date.now();
  sliceClock.end = Infinity;
  const step = untangleLayoutSteps().next();
  sliceClock.spent += Date.now() - sliceClock.since;
  return step.value;
}

function* untangleLayoutSteps() {
  // Organic only: Clusters places its hubs at each category's heart and its
  // bridges on the rim (`hubForce`, `rimOffset`), Galaxy by degree; a move
  // here would undo what those shapes are for.
  if (untangle.done || !untangle.edges.length || ring.shape !== "organic") return 0;
  untangle.done = true;
  const until = workNow() + untangleBudget();
  const still = (node) => node.fx != null || node.placed;
  const startX = nodes.map((n) => n.x);
  const startY = nodes.map((n) => n.y);
  untangleReach();
  untangle.total = crossingsOn(untangle.edges.map((_, i) => i));
  untangle.gain = 0;
  for (let round = 0; round < UNTANGLE_ROUNDS && workNow() < until; round++) {
    let gained = yield* untangleGroupsSteps(still, until);
    for (let i = 0; i < nodes.length && workNow() < until; i++) {
      if (sliceOver()) yield;
      const node = nodes[i];
      const mine = untangle.incident[i];
      if (still(node) || !mine.length) continue;
      // Trade places with a near note of the same category.
      const near = [];
      for (let j = 0; j < nodes.length; j++) {
        const other = nodes[j];
        if (j === i || other.group !== node.group || still(other)) continue;
        near.push([Math.hypot(other.x - node.x, other.y - node.y), j]);
      }
      near.sort((p, q) => p[0] - q[0]);
      for (const [, j] of near.slice(0, UNTANGLE_NEAR)) {
        if (sliceOver()) yield;
        const other = nodes[j];
        const both = [...new Set([...mine, ...untangle.incident[j]])];
        const before = crossingsOn(both);
        if (!before) continue;
        [node.x, other.x] = [other.x, node.x];
        [node.y, other.y] = [other.y, node.y];
        const after = crossingsOn(both);
        if (after < before) {
          gained += before - after;
          continue;
        }
        [node.x, other.x] = [other.x, node.x];
        [node.y, other.y] = [other.y, node.y];
      }
      // A note with few links tries spots round each note it joins, at the
      // distance it stands from it now; a well-linked one, spots across its
      // category's reach (where its lines cross least is where it belongs).
      const before = crossingsOn(mine);
      if (!before) continue;
      const x0 = node.x;
      const y0 = node.y;
      let best = before;
      let bestAt = null;
      if (mine.length > UNTANGLE_MOVE_LINKS) {
        const home = untangle.reach.get(node.group);
        if (!home) continue;
        for (let ring = 1; ring <= UNTANGLE_HUB_RINGS; ring++) {
          const r = (home.far * UNTANGLE_REACH * ring) / UNTANGLE_HUB_RINGS;
          for (let t = 0; t < UNTANGLE_TURNS; t++) {
            if (sliceOver()) yield;
            const angle = (2 * Math.PI * t) / UNTANGLE_TURNS;
            node.x = home.cx + Math.cos(angle) * r;
            node.y = home.cy + Math.sin(angle) * r;
            const after = crossingsOn(mine);
            if (after < best && untangleFree(node, node.x, node.y, COLLIDE_PAD)) {
              best = after;
              bestAt = [node.x, node.y];
            }
          }
        }
        node.x = bestAt ? bestAt[0] : x0;
        node.y = bestAt ? bestAt[1] : y0;
        if (bestAt) gained += before - best;
        continue;
      }
      for (const line of mine) {
        const other = nodes[untangle.ea[line] === i ? untangle.eb[line] : untangle.ea[line]];
        const reach = Math.max(1, Math.hypot(x0 - other.x, y0 - other.y));
        const from = Math.atan2(y0 - other.y, x0 - other.x);
        for (let t = mine.length === 1 ? 1 : 0; t < UNTANGLE_TURNS; t++) {
          if (sliceOver()) yield;
          const angle = from + (2 * Math.PI * t) / UNTANGLE_TURNS;
          node.x = other.x + Math.cos(angle) * reach;
          node.y = other.y + Math.sin(angle) * reach;
          const after = crossingsOn(mine);
          if (after < best && untangleInside(node) && untangleFree(node, node.x, node.y, COLLIDE_PAD)) {
            best = after;
            bestAt = [node.x, node.y];
          }
        }
      }
      node.x = bestAt ? bestAt[0] : x0;
      node.y = bestAt ? bestAt[1] : y0;
      if (bestAt) gained += before - best;
    }
    for (let i = 0; i < nodes.length && workNow() < until; i++) {
      if (still(nodes[i]) || untangle.incident[i].length <= UNTANGLE_MOVE_LINKS) continue;
      gained += yield* untangleOrderSteps(i, still, until);
      gained += yield* untangleFanSteps(i, still, until);
    }
    untangle.gain += gained;
    if (!gained) break;
  }
  return untangleGlide(startX, startY);
}

//: **A hub's neighbours take the order their other lines lead** (INBOX 1306, W34 "Hub crossings"). The pair
//: swaps below are local: a hub whose fan is turned or mirrored as a whole needs many swaps that each cost
//: crossings, so they never start. Here the neighbours keep the spots they hold, sorted by angle round the
//: hub, and are dealt into them in the order of the angle to each one's other neighbours (its own angle when
//: it has none), at every turn of the deal and in both directions; the deal with the fewest crossings on
//: their lines is kept when it beats the start. Spots are reused, never made, so no note lands on another.
function* untangleOrderSteps(i, still, until = Infinity) {
  const hub = nodes[i];
  const around = [];
  for (const line of untangle.incident[i]) {
    const j = untangle.ea[line] === i ? untangle.eb[line] : untangle.ea[line];
    if (j !== i && !still(nodes[j]) && !around.includes(j)) around.push(j);
  }
  const n = around.length;
  if (n < 3) return 0;
  const angle = (x, y) => Math.atan2(y - hub.y, x - hub.x);
  const want = around.map((j) => {
    let sx = 0;
    let sy = 0;
    let k = 0;
    for (const line of untangle.incident[j]) {
      const o = untangle.ea[line] === j ? untangle.eb[line] : untangle.ea[line];
      if (o === i || o === j) continue;
      sx += nodes[o].x;
      sy += nodes[o].y;
      k += 1;
    }
    return k ? angle(sx / k, sy / k) : angle(nodes[j].x, nodes[j].y);
  });
  const slots = around.map((j) => [nodes[j].x, nodes[j].y]).sort((a, b) => angle(a[0], a[1]) - angle(b[0], b[1]));
  const order = around.map((_, k) => k).sort((a, b) => want[a] - want[b]);
  const lines = [...new Set(around.flatMap((j) => untangle.incident[j]))];
  const start = around.map((j) => [nodes[j].x, nodes[j].y]);
  const before = crossingsOn(lines);
  if (!before) return 0;
  let best = before;
  let bestDeal = null;
  for (let dir = 1; dir >= -1; dir -= 2) {
    for (let turn = 0; turn < n; turn++) {
      if (workNow() >= until) break;
      if (sliceOver()) yield;
      order.forEach((k, at) => {
        const slot = slots[(((dir * at + turn) % n) + n) % n];
        nodes[around[k]].x = slot[0];
        nodes[around[k]].y = slot[1];
      });
      const after = crossingsOn(lines);
      if (after < best && around.every((j) => untangleInside(nodes[j]))) {
        best = after;
        bestDeal = around.map((j) => [nodes[j].x, nodes[j].y]);
      }
    }
  }
  const keep = bestDeal || start;
  around.forEach((j, k) => {
    nodes[j].x = keep[k][0];
    nodes[j].y = keep[k][1];
  });
  //: Then a run of the fan turned end to end (a 2-opt on the order round the hub): the notes on the spots
  //: from `a` to `b` take them in reverse, kept when that lowers the crossings and all stay in reach.
  const seat = around.slice().sort((p, q) => angle(nodes[p].x, nodes[p].y) - angle(nodes[q].x, nodes[q].y));
  for (let a = 0; a < n - 1; a++) {
    for (let b = a + 1; b < n; b++) {
      if (workNow() >= until) return before - best;
      if (sliceOver()) yield;
      const run = seat.slice(a, b + 1);
      const at = run.map((j) => [nodes[j].x, nodes[j].y]);
      run.forEach((j, k) => {
        nodes[j].x = at[run.length - 1 - k][0];
        nodes[j].y = at[run.length - 1 - k][1];
      });
      const after = crossingsOn(lines);
      if (after < best && run.every((j) => untangleInside(nodes[j]))) {
        best = after;
        seat.splice(a, run.length, ...run.slice().reverse());
        continue;
      }
      run.forEach((j, k) => {
        nodes[j].x = at[k][0];
        nodes[j].y = at[k][1];
      });
    }
  }
  return before - best;
}

//: **A hub's neighbours trade places** (graph-1030:35: the rings move the hub, nothing moved the order its lines
//: leave in). Two of a hub's neighbours, of any category, swap spots when that lowers the crossings on their lines
//: and both stay in their category's reach and clear of the rest. Measured on the 36-note seed, mean of 18
//: layouts: 54.9 crossings to 52.0, 44.0 to 41.7 of them on the hubs' lines. Spreading them at even angles in the
//: order their other lines lead, and turning the order round the hub, gained nothing (0 of 17 hubs tried).
function* untangleFanSteps(i, still, until = Infinity) {
  const around = [];
  for (const line of untangle.incident[i]) {
    const j = untangle.ea[line] === i ? untangle.eb[line] : untangle.ea[line];
    if (!still(nodes[j]) && !around.includes(j)) around.push(j);
  }
  let gained = 0;
  for (let p = 0; p < around.length; p++) {
    for (let q = p + 1; q < around.length; q++) {
      if (workNow() >= until) return gained;
      if (sliceOver()) yield;
      const u = nodes[around[p]];
      const v = nodes[around[q]];
      const both = [...new Set([...untangle.incident[around[p]], ...untangle.incident[around[q]]])];
      const before = crossingsOn(both);
      if (!before) continue;
      [u.x, v.x] = [v.x, u.x];
      [u.y, v.y] = [v.y, u.y];
      const after = crossingsOn(both);
      if (after < before && untangleInside(u) && untangleInside(v) && untangleFree(u, u.x, u.y, COLLIDE_PAD) && untangleFree(v, v.x, v.y, COLLIDE_PAD)) {
        gained += before - after;
        continue;
      }
      [u.x, v.x] = [v.x, u.x];
      [u.y, v.y] = [v.y, u.y];
    }
  }
  return gained;
}

// The move is shown, not jumped: back to the start, then a glide (`shuffleStep`).
function untangleGlide(startX, startY) {
  let moved = 0;
  nodes.forEach((node, i) => {
    if (node.x === startX[i] && node.y === startY[i]) return;
    moved += 1;
    node.tx = node.x;
    node.ty = node.y;
    node.x = startX[i];
    node.y = startY[i];
  });
  return moved;
}

//: **Settled, untangled and cleaned before anything is shown** (the owner,
//: 2026-10-27: "a bunch of nodes started individually rearranging themselves
//: sliding instantly into position one after the other and then it just
//: stayed like that"). The passes waited for rest and each glided its moves
//: in 12 frames, the first closing a quarter of the way (134 px in one frame
//: on the 36-note seed, 37 frames over 20 px), with a relax, a second pass, a
//: third and the cleanup after it: four bursts over 4 s, 10.6 s to rest at
//: 300 notes (`graphopen.js`). Now the cooling, every pass with its relax and
//: the cleanup run here in one go, nothing posted, and whoever called shows
//: the result as one motion. False when `until` came first (a big map): the
//: live loop cools the rest and calls this again at rest.
function landTargets() {
  for (const node of nodes) {
    if (node.tx === undefined) continue;
    node.x = node.tx;
    node.y = node.ty;
    node.tx = undefined;
    node.ty = undefined;
  }
}

function coolToRest(until) {
  while (simulation.alpha() >= simulation.alphaMin() && Date.now() < until) {
    simulation.tick();
    ticks += 1;
    clampToWorld();
  }
  return simulation.alpha() < simulation.alphaMin();
}

//: Passes not yet run, or the cleanup after them. A drag marks them spent.
function untangleOwed() {
  return !untangle.done || (untangle.passes > 0 && (untangle.passes < untanglePasses() || !untangle.cleaned));
}

//: `deadline`: a pass or cleanup that would not end by then is not begun,
//: and the answer is "late" (the opening shows the map at rest and goes on
//: out of sight, `pendingStep`). `cap`: no pass is begun that would leave the
//: cleanup no time before it; the passes left are given up, the cleanup runs
//: (notes left on a line show more than a crossing a pass would have saved).
//: **The least crossed layout of the passes is the one cleaned** (W34 "Hub crossings"). Each relax after a
//: pass lets the links pull the moved notes back: on the 36-note hub seeds a pass took 71 crossings to 28
//: and the relax gave back 38 of them. So the layout is kept after each pass and each relax, and the one
//: with the fewest crossings goes to the cleanup, which clears what a pass brought close (notes that meet,
//: a line through a dot) as it does after a relax.
function untangleKeepBest() {
  const all = untangle.edges.map((_, k) => k);
  const now = crossingsOn(all);
  if (untangle.best && untangle.best.count <= now) return;
  untangle.best = { count: now, xs: nodes.map((n) => n.x), ys: nodes.map((n) => n.y) };
}
function untangleTakeBest() {
  const best = untangle.best;
  untangle.best = null;
  if (!best || best.xs.length !== nodes.length) return;
  if (best.count >= crossingsOn(untangle.edges.map((_, k) => k))) return;
  nodes.forEach((node, i) => {
    if (node.fx != null) return;
    node.x = best.xs[i];
    node.y = best.ys[i];
  });
}

function settleUntangled(until, deadline, cap) {
  if (!coolToRest(until)) return false;
  const late = (runs = 1) => deadline && Date.now() + runs * untangleBudget() > deadline;
  while (untangle.run || !untangle.done || (untangle.passes > 0 && untangle.passes < untanglePasses())) {
    if (!untangle.run) {
      //: **All the passes or none before the map is shown** (L-general-3120): from about 260 notes the second never fitted, so
      //: the first (600 ms, and its relax) kept a map at rest from 300 ms unseen until 1,150, half untangled, and the rest glided.
      if (late(untanglePasses() - untangle.passes)) return "late";
      if ((cap && Date.now() + 2 * untangleBudget() > cap) || nodes.length > UNTANGLE_PASS_NOTES) {
        untangle.done = true;
        untangle.passes = UNTANGLE_PASSES;
        break;
      }
      untangle.done = false;
      untangle.run = untangleLayoutSteps();
    }
    //: A pass in progress is resumed for the rest of this slice (`sliceRun`).
    const out = sliceRun(untangle.run, until);
    if (!out) return false;
    untangle.run = null;
    if (!out.value) break;
    landTargets();
    untangle.passes += 1;
    if (untangle.gain < Math.max(2, untangle.total * UNTANGLE_MIN_SHARE)) untangle.passes = UNTANGLE_PASSES;
    untangleKeepBest();
    // A low heat lets the collision and the line clearance settle what the
    // moves brought close (a swap can put a hub where a small note stood).
    simulation.alpha(UNTANGLE_RELAX);
    if (!coolToRest(until)) return false;
    untangleKeepBest();
  }
  untangle.done = true;
  if (untangle.passes > 0 && !untangle.cleaned && !untangle.tidy) untangleTakeBest();
  if (untangle.passes > 0 && !untangle.cleaned) {
    if (!untangle.tidy) {
      if (late()) return "late";
      // No links past the cap (G1): nothing to clear, but marked cleaned so it is not owed again.
      if (untangle.edges.length) untangle.tidy = untangleCleanupSteps();
      else untangle.cleaned = true;
    }
    if (untangle.tidy) {
      const out = sliceRun(untangle.tidy, until);
      if (!out) return false;
      untangle.tidy = null;
      untangle.cleaned = true;
      if (out.value) landTargets();
    }
  }
  for (const node of nodes) {
    node.vx = 0;
    node.vy = 0;
  }
  //: The cleanup has the last word: no tick after it (a tick would let the
  //: links draw the notes it pushed off a line back onto it).
  untangle.holding = true;
  return true;
}
