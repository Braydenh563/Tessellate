// Tessellate: the graph worker, untangling crossings (loaded by graph-worker.js).
//
// The budget, the crossing tests and their grids, and the first passes that move notes off
// each other and off links.

//: **A settled map is untangled once** (INBOX 1400 and 1306, the owner: the
//: force view "feels very messy to look at"). The forces only know distance,
//: never whether two lines cross, so a layout at rest keeps every crossing it
//: happened to settle into: 64 on the 36-note seed, 331 on the 150-note one
//: (`gm.js`). Once the layout is at rest, each note tries a few moves that
//: keep the map's shape, and keeps one only when it strictly lowers the count
//: of crossings on the lines it touches:
//: - trading places with one of its `UNTANGLE_NEAR` nearest notes of the same
//:   category (the clusters stay where and what they are), and
//: - a note with one link going round the note it hangs from, at the same
//:   distance, to a free spot (`UNTANGLE_TURNS` tries).
//: At most `UNTANGLE_ROUNDS` rounds and `UNTANGLE_MS` of work; the notes then
//: glide to their places (`shuffleStep`). Pinned and dropped notes stay.
//: Organic, the default shape, only.
const UNTANGLE_NEAR = 6;
const UNTANGLE_TURNS = 16;
const UNTANGLE_MOVE_LINKS = 4;
const UNTANGLE_HUB_RINGS = 4;
const UNTANGLE_ROUNDS = 4;
const UNTANGLE_REACH = 1.2;
const UNTANGLE_RELAX = 0.05;
const UNTANGLE_MS = 200;
const UNTANGLE_MS_PER_NOTE = 2;
const UNTANGLE_MS_MAX = 600;
//: A pass costs more as the map grows (186 notes: a pass needs 730 ms and was
//: cut at 200 with most of its moves unmade), so the budget is
//: `UNTANGLE_MS_PER_NOTE` a note, never under `UNTANGLE_MS` nor over
//: `UNTANGLE_MS_MAX`. The cap is the settle time: each 100 ms of a pass is 100 ms
//: before the map rests (INBOX 1400).
function untangleBudget() {
  return Math.min(UNTANGLE_MS_MAX, Math.max(UNTANGLE_MS, nodes.length * UNTANGLE_MS_PER_NOTE));
}
//: **Up to three passes, with the relax between** (INBOX 1400): the next starts
//: from where the last one's relax rested. 36 notes, mean of 6 layouts offline:
//: 53 and 57 crossings (1440 and 390 wide) with two passes, 50 and 49 with three. Past `UNTANGLE_BIG` notes a pass
//: costs a second of relax for a tenth of the crossings, so there are two; and a
//: pass that gained under `UNTANGLE_MIN_SHARE` of the crossings, or moved
//: nothing, ends them. The passes, their relax and the cleanup run in one go
//: (`settleUntangled`), never one shown glide after another.
const UNTANGLE_PASSES = 3;
const UNTANGLE_BIG = 100;
const UNTANGLE_BIG_PASSES = 2;
const UNTANGLE_MIN_SHARE = 0.03;
//: **Past `UNTANGLE_PASS_NOTES` the passes are skipped and only the cleanup
//: runs** (W34 "Incremental crossing count"): three passes of 600 ms took 1.2%
//: of the crossings at 1,200 notes and 0.5% at 2,000 (`scratchpad/hub/size.py`),
//: most of it counting crossings, against 3.2% at 800 and 8.6% at 500.
const UNTANGLE_PASS_NOTES = 1000;
function untanglePasses() {
  return nodes.length > UNTANGLE_BIG ? UNTANGLE_BIG_PASSES : UNTANGLE_PASSES;
}
const UNTANGLE_MAX_EDGES = 4000;
const untangle = { holding: false, margin: 0, cleaned: false, widest: 8, edges: [], incident: [], done: false, passes: 0, ea: null, eb: null, xs: null, ys: null, mark: null, run: null, tidy: null };

//: **The passes and the cleanup run in slices** (INBOX 1514). A pass was one
//: call of up to `UNTANGLE_MS_MAX` (600 ms at 500 notes) and the cleanup
//: another, so a drag or new settings sent while they ran waited for the
//: call to end, and the map showed nothing for all of it. They are
//: generators now, with a checkpoint (`if (sliceOver()) yield;`) at each
//: note, turn and push; `settleUntangled` resumes one for a slice
//: (`PENDING_SLICE_MS`) at a time, and the sync callers drive it to the end
//: (`untangleLayout`, `untangleCleanup`), unchanged. Their budgets run on
//: `workNow`, the time spent inside slices, so a pass gets the same work
//: (and finds the same moves) whether it is cut into slices or not.
const sliceClock = { spent: 0, since: 0, end: Infinity };
function workNow() {
  return sliceClock.spent + Date.now() - sliceClock.since;
}
function sliceOver() {
  return Date.now() >= sliceClock.end;
}
//: One slice of `gen` ending at `end`: its result in `{ value }`, or null when it yielded.
function sliceRun(gen, end) {
  sliceClock.since = Date.now();
  sliceClock.end = end;
  const step = gen.next();
  sliceClock.spent += Date.now() - sliceClock.since;
  sliceClock.end = Infinity;
  return step.done ? { value: step.value } : null;
}

function untangleSetup(edges) {
  untangle.run = null;
  untangle.tidy = null;
  untangle.edges = [];
  untangle.incident = nodes.map(() => []);
  untangle.done = false;
  untangle.passes = 0;
  untangle.cleaned = false;
  untangle.holding = false;
  untangle.mark = null;
  untangle.best = null;
  //: Past the edge cap the stage is skipped, but its buffers are still built (empty),
  //: sized for this run: a dependent (`untangleCleanup`, `lineGridBuild`) reached on a
  //: skipped stage then sees no lines instead of null or the last run's arrays (the
  //: 2,000-note crash, audit G1). Every typed array here is allocated for the current sizes.
  for (const edge of edges.length > UNTANGLE_MAX_EDGES ? [] : edges) {
    const a = indexById.get(edge.source);
    const b = indexById.get(edge.target);
    if (a === b) continue;
    const at = untangle.edges.length;
    untangle.edges.push([a, b]);
    untangle.incident[a].push(at);
    untangle.incident[b].push(at);
  }
  untangle.ea = Int32Array.from(untangle.edges, (e) => e[0]);
  untangle.eb = Int32Array.from(untangle.edges, (e) => e[1]);
  untangle.xs = new Float64Array(nodes.length);
  untangle.ys = new Float64Array(nodes.length);
}

function segmentsCross(ax, ay, bx, by, cx, cy, dx, dy) {
  const d1 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx);
  const d2 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx);
  const d3 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
  const d4 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax);
  return d1 * d2 < 0 && d3 * d4 < 0;
}

// Crossing pairs with at least one line in `mine` (a list of edge indices).
function crossingsOn(mine) {
  const list = untangle.edges;
  const count0 = list.length;
  const mark = untangle.mark || (untangle.mark = new Uint8Array(count0));
  const ea = untangle.ea;
  const eb = untangle.eb;
  const xs = untangle.xs;
  const ys = untangle.ys;
  for (let i = 0; i < nodes.length; i++) {
    xs[i] = nodes[i].x;
    ys[i] = nodes[i].y;
  }
  for (const i of mine) mark[i] = 1;
  if (mine.length >= CROSS_GRID_MIN && count0 >= CROSS_GRID_MIN * 4) {
    const count = crossingsGridded(mine, mark);
    for (const i of mine) mark[i] = 0;
    return count;
  }
  let count = 0;
  for (const i of mine) {
    const a = ea[i];
    const b = eb[i];
    const ax = xs[a];
    const ay = ys[a];
    const bx = xs[b];
    const by = ys[b];
    const loX = Math.min(ax, bx);
    const hiX = Math.max(ax, bx);
    const loY = Math.min(ay, by);
    const hiY = Math.max(ay, by);
    for (let j = 0; j < count0; j++) {
      if (j === i) continue;
      const c = ea[j];
      const d = eb[j];
      if (c === a || c === b || d === a || d === b) continue;
      // A pair inside `mine` is met twice: count it from its lower index.
      if (j < i && mark[j]) continue;
      const cx = xs[c];
      const cy = ys[c];
      const dx = xs[d];
      const dy = ys[d];
      if ((cx < loX && dx < loX) || (cx > hiX && dx > hiX) || (cy < loY && dy < loY) || (cy > hiY && dy > hiY)) continue;
      if (segmentsCross(ax, ay, bx, by, cx, cy, dx, dy)) count += 1;
    }
  }
  for (const i of mine) mark[i] = 0;
  return count;
}

//: **Many lines at once are counted through a grid** (W34 "Incremental crossing count"). The count already
//: takes only pairs with a line in `mine`, but it read every line of the map for each of them: a category
//: turn at 2,000 notes is about 1,000 lines by 3,800, and `crossingsOn` was 587 ms of a 2.6 s settle under
//: node (96% of the untangle pass). Past `CROSS_GRID_MIN` lines, every line goes into the cells of a
//: `CROSS_GRID` square grid its box touches (a line over `CROSS_GRID_SPAN` cells a side goes on a short list
//: read by all), and each line of `mine` reads only the lines in its own cells, once each (`stamp`). The
//: pairs and the test are the brute loop's, so the count is the same (tests/test_graph_crossings_grid.py).
const CROSS_GRID_MIN = 16;
const CROSS_GRID = 48;
const CROSS_GRID_SPAN = 12;
const crossGrid = { start: null, items: null, long: null, stamp: null, seen: 0 };
function crossingsGridded(mine, mark) {
  const ea = untangle.ea;
  const eb = untangle.eb;
  const xs = untangle.xs;
  const ys = untangle.ys;
  const count0 = ea.length;
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (let i = 0; i < nodes.length; i++) {
    if (xs[i] < minX) minX = xs[i];
    if (xs[i] > maxX) maxX = xs[i];
    if (ys[i] < minY) minY = ys[i];
    if (ys[i] > maxY) maxY = ys[i];
  }
  const G = CROSS_GRID;
  const sx = G / Math.max(1e-9, maxX - minX);
  const sy = G / Math.max(1e-9, maxY - minY);
  const cellX = (x) => Math.min(G - 1, Math.max(0, Math.floor((x - minX) * sx)));
  const cellY = (y) => Math.min(G - 1, Math.max(0, Math.floor((y - minY) * sy)));
  if (!crossGrid.start || crossGrid.start.length !== G * G + 1) crossGrid.start = new Int32Array(G * G + 1);
  if (!crossGrid.stamp || crossGrid.stamp.length !== count0) {
    crossGrid.stamp = new Int32Array(count0);
    crossGrid.seen = 0;
  }
  const start = crossGrid.start;
  start.fill(0);
  const long = [];
  const box = new Int32Array(count0 * 4);
  let total = 0;
  for (let j = 0; j < count0; j++) {
    const ax = xs[ea[j]];
    const bx = xs[eb[j]];
    const ay = ys[ea[j]];
    const by = ys[eb[j]];
    const x0 = cellX(Math.min(ax, bx));
    const x1 = cellX(Math.max(ax, bx));
    const y0 = cellY(Math.min(ay, by));
    const y1 = cellY(Math.max(ay, by));
    box[j * 4] = x0;
    box[j * 4 + 1] = x1;
    box[j * 4 + 2] = y0;
    box[j * 4 + 3] = y1;
    if (x1 - x0 >= CROSS_GRID_SPAN || y1 - y0 >= CROSS_GRID_SPAN) {
      long.push(j);
      box[j * 4] = -1;
      continue;
    }
    for (let gy = y0; gy <= y1; gy++) for (let gx = x0; gx <= x1; gx++) start[gy * G + gx + 1] += 1;
    total += (x1 - x0 + 1) * (y1 - y0 + 1);
  }
  for (let c = 1; c <= G * G; c++) start[c] += start[c - 1];
  if (!crossGrid.items || crossGrid.items.length < total) crossGrid.items = new Int32Array(Math.max(total, count0 * 2));
  const items = crossGrid.items;
  const fill = start.slice(0, G * G);
  for (let j = 0; j < count0; j++) {
    if (box[j * 4] < 0) continue;
    for (let gy = box[j * 4 + 2]; gy <= box[j * 4 + 3]; gy++) {
      for (let gx = box[j * 4]; gx <= box[j * 4 + 1]; gx++) items[fill[gy * G + gx]++] = j;
    }
  }
  const stamp = crossGrid.stamp;
  let count = 0;
  const pair = (i, j, a, b, ax, ay, bx, by, loX, hiX, loY, hiY) => {
    if (j === i) return 0;
    const c = ea[j];
    const d = eb[j];
    if (c === a || c === b || d === a || d === b) return 0;
    if (j < i && mark[j]) return 0;
    const cx = xs[c];
    const cy = ys[c];
    const dx = xs[d];
    const dy = ys[d];
    if ((cx < loX && dx < loX) || (cx > hiX && dx > hiX) || (cy < loY && dy < loY) || (cy > hiY && dy > hiY)) return 0;
    return segmentsCross(ax, ay, bx, by, cx, cy, dx, dy) ? 1 : 0;
  };
  for (const i of mine) {
    if (++crossGrid.seen >= 0x7fffffff) {
      stamp.fill(0);
      crossGrid.seen = 1;
    }
    const seen = crossGrid.seen;
    const a = ea[i];
    const b = eb[i];
    const ax = xs[a];
    const ay = ys[a];
    const bx = xs[b];
    const by = ys[b];
    const loX = Math.min(ax, bx);
    const hiX = Math.max(ax, bx);
    const loY = Math.min(ay, by);
    const hiY = Math.max(ay, by);
    if (box[i * 4] < 0) {
      // A long line meets lines anywhere: it reads them all, as the brute loop does.
      for (let j = 0; j < count0; j++) count += pair(i, j, a, b, ax, ay, bx, by, loX, hiX, loY, hiY);
      continue;
    }
    for (const j of long) {
      stamp[j] = seen;
      count += pair(i, j, a, b, ax, ay, bx, by, loX, hiX, loY, hiY);
    }
    for (let gy = box[i * 4 + 2]; gy <= box[i * 4 + 3]; gy++) {
      for (let gx = box[i * 4]; gx <= box[i * 4 + 1]; gx++) {
        const cell = gy * G + gx;
        for (let k = start[cell]; k < start[cell + 1]; k++) {
          const j = items[k];
          if (stamp[j] === seen) continue;
          stamp[j] = seen;
          count += pair(i, j, a, b, ax, ay, bx, by, loX, hiX, loY, hiY);
        }
      }
    }
  }
  return count;
}

//: A whole category turns or mirrors about its middle when that lowers the
//: crossings on its lines: its links out then face the categories they join.
const UNTANGLE_TURN_STEPS = 8;
//: Within the pass's budget (`until`, audit 1029 row 35): each turn counts the
//: crossings on all of a category's lines, and at 2,000 notes the 10 x 16
//: turns took 7.2 s in one call against a budget of 0.6 s.
//: **A turn only where it can pay** (W34 "Incremental crossing count"): past
//: `UNTANGLE_TURN_LINES` lines a category's turn never won (gain 0 at 500,
//: 800, 1,200 and 2,000 notes, `scratchpad/hub/size.py`) and each try counted
//: every line it touches, most of the pass's budget at 2,000 notes. Such a
//: category is left to the per-note moves.
const UNTANGLE_TURN_LINES = 160;
function* untangleGroupsSteps(still, until = Infinity) {
  const groups = new Map();
  nodes.forEach((node, i) => {
    if (still(node)) return;
    if (!groups.has(node.group)) groups.set(node.group, []);
    groups.get(node.group).push(i);
  });
  let gained = 0;
  for (const members of groups.values()) {
    if (workNow() >= until) break;
    if (sliceOver()) yield;
    if (members.length < 2) continue;
    const lines = [...new Set(members.flatMap((i) => untangle.incident[i]))];
    if (!lines.length || lines.length > UNTANGLE_TURN_LINES) continue;
    const x0 = members.map((i) => nodes[i].x);
    const y0 = members.map((i) => nodes[i].y);
    const cx = x0.reduce((a, b) => a + b, 0) / members.length;
    const cy = y0.reduce((a, b) => a + b, 0) / members.length;
    const before = crossingsOn(lines);
    let best = before;
    let bestAt = null;
    for (let mirror = 0; mirror < 2; mirror++) {
      for (let step = 0; step < UNTANGLE_TURN_STEPS && workNow() < until; step++) {
        if (!mirror && !step) continue;
        if (sliceOver()) yield;
        const angle = (2 * Math.PI * step) / UNTANGLE_TURN_STEPS;
        const cos = Math.cos(angle);
        const sin = Math.sin(angle);
        members.forEach((i, k) => {
          const dx = (mirror ? -1 : 1) * (x0[k] - cx);
          const dy = y0[k] - cy;
          nodes[i].x = cx + dx * cos - dy * sin;
          nodes[i].y = cy + dx * sin + dy * cos;
        });
        const after = crossingsOn(lines);
        if (after < best) {
          best = after;
          bestAt = members.map((i) => [nodes[i].x, nodes[i].y]);
        }
      }
    }
    members.forEach((i, k) => {
      nodes[i].x = bestAt ? bestAt[k][0] : x0[k];
      nodes[i].y = bestAt ? bestAt[k][1] : y0[k];
    });
    gained += before - best;
  }
  return gained;
}

function untangleFree(node, x, y, gap) {
  // `wide` is the farthest any note can matter, so most notes are turned down on one comparison each.
  const wide = gap + Math.max(untangle.widest, node.r || 8);
  if (nodeGrid.live && wide <= nodeGrid.cell) {
    // The cleanup's grid: the 3 by 3 cells round (x, y) hold every note within `wide` (a cell is wider).
    for (const j of nodeGridNear(x, y)) {
      const other = nodes[j];
      if (other === node) continue;
      const dx = other.x - x;
      const dy = other.y - y;
      const need = gap + Math.max(other.r || 8, node.r || 8);
      if (dx * dx + dy * dy < need * need) return false;
    }
    return true;
  }
  for (let i = 0; i < nodes.length; i++) {
    const other = nodes[i];
    const dx = other.x - x;
    if (dx >= wide || dx <= -wide || other === node) continue;
    const dy = other.y - y;
    if (dy >= wide || dy <= -wide) continue;
    const need = gap + Math.max(other.r || 8, node.r || 8);
    if (dx * dx + dy * dy < need * need) return false;
  }
  return true;
}

//: **A uniform grid of notes** (INBOX 1400, round 6). `untangleFree` and
//: `untangleLineOver` asked every note about every candidate spot, and the
//: step-off tries up to 128 spots a note: at 400 notes that was a third of the
//: cleanup's clock. A dense array of cells (the map is clamped to its world, so
//: no hash is needed) with each note on a linked list of its cell; a cell is
//: `NODE_GRID_FILL` of the reach a note can matter from, so the 3 by 3 cells
//: round a spot hold every note that can touch it. The step-off moves one note at
//: a time, so a move is `nodeGridMove`. A spot outside the cells it was built over
//: is clamped to the edge cell, the same way a note is, so near stays near.
const NODE_GRID_FILL = 0.75;
const NODE_GRID_MIN = 16;
const NODE_GRID_CELLS = 40000;
const nodeGrid = { live: false, cell: 0, across: 0, down: 0, x0: 0, y0: 0, head: null, next: null, at: null, seen: null, stamp: 0, found: [] };

function nodeGridCell(u, v) {
  const grid = nodeGrid;
  return Math.min(grid.down - 1, Math.max(0, v)) * grid.across + Math.min(grid.across - 1, Math.max(0, u));
}

function nodeGridBuild(reach) {
  const grid = nodeGrid;
  let loX = Infinity;
  let hiX = -Infinity;
  let loY = Infinity;
  let hiY = -Infinity;
  for (const node of nodes) {
    if (node.x < loX) loX = node.x;
    if (node.x > hiX) hiX = node.x;
    if (node.y < loY) loY = node.y;
    if (node.y > hiY) hiY = node.y;
  }
  let cell = Math.max(NODE_GRID_MIN, Math.ceil(reach / NODE_GRID_FILL));
  while (((hiX - loX) / cell + 1) * ((hiY - loY) / cell + 1) > NODE_GRID_CELLS) cell *= 2;
  grid.cell = cell;
  grid.x0 = loX;
  grid.y0 = loY;
  grid.across = Math.floor((hiX - loX) / cell) + 1;
  grid.down = Math.floor((hiY - loY) / cell) + 1;
  grid.head = new Int32Array(grid.across * grid.down).fill(-1);
  grid.next = new Int32Array(nodes.length);
  grid.at = new Int32Array(nodes.length);
  if (!grid.seen || grid.seen.length < nodes.length) grid.seen = new Uint32Array(nodes.length);
  for (let i = 0; i < nodes.length; i++) {
    const at = nodeGridCell(Math.floor((nodes[i].x - loX) / cell), Math.floor((nodes[i].y - loY) / cell));
    grid.next[i] = grid.head[at];
    grid.head[at] = i;
    grid.at[i] = at;
  }
  grid.live = true;
}

// The note at `i` moved: it goes to the list of the cell it stands in now.
function nodeGridMove(i) {
  const grid = nodeGrid;
  const to = nodeGridCell(Math.floor((nodes[i].x - grid.x0) / grid.cell), Math.floor((nodes[i].y - grid.y0) / grid.cell));
  const from = grid.at[i];
  if (to === from) return;
  if (grid.head[from] === i) grid.head[from] = grid.next[i];
  else {
    let j = grid.head[from];
    while (grid.next[j] !== i) j = grid.next[j];
    grid.next[j] = grid.next[i];
  }
  grid.next[i] = grid.head[to];
  grid.head[to] = i;
  grid.at[i] = to;
}

// The notes in the 3 by 3 cells round (x, y), each once. The list is reused by the next call.
function nodeGridNear(x, y) {
  const grid = nodeGrid;
  const found = grid.found;
  found.length = 0;
  const u = Math.floor((x - grid.x0) / grid.cell);
  const v = Math.floor((y - grid.y0) / grid.cell);
  for (let b = Math.max(0, Math.min(grid.down - 1, v) - 1); b <= Math.min(grid.down - 1, Math.max(0, v) + 1); b++) {
    for (let a = Math.max(0, Math.min(grid.across - 1, u) - 1); a <= Math.min(grid.across - 1, Math.max(0, u) + 1); a++) {
      for (let j = grid.head[b * grid.across + a]; j >= 0; j = grid.next[j]) found.push(j);
    }
  }
  return found;
}

// How many cells the box covers.
function nodeGridCovers(loX, hiX, loY, hiY) {
  const grid = nodeGrid;
  const u0 = Math.min(grid.across - 1, Math.max(0, Math.floor((loX - grid.x0) / grid.cell)));
  const u1 = Math.min(grid.across - 1, Math.max(0, Math.floor((hiX - grid.x0) / grid.cell)));
  const v0 = Math.min(grid.down - 1, Math.max(0, Math.floor((loY - grid.y0) / grid.cell)));
  const v1 = Math.min(grid.down - 1, Math.max(0, Math.floor((hiY - grid.y0) / grid.cell)));
  return (u1 - u0 + 1) * (v1 - v0 + 1);
}

// The notes in the cells the box covers (a note outside the box may be among them). The list is reused by the next call.
function nodeGridBox(loX, hiX, loY, hiY) {
  const grid = nodeGrid;
  const found = grid.found;
  found.length = 0;
  const u0 = Math.min(grid.across - 1, Math.max(0, Math.floor((loX - grid.x0) / grid.cell)));
  const u1 = Math.min(grid.across - 1, Math.max(0, Math.floor((hiX - grid.x0) / grid.cell)));
  const v0 = Math.min(grid.down - 1, Math.max(0, Math.floor((loY - grid.y0) / grid.cell)));
  const v1 = Math.min(grid.down - 1, Math.max(0, Math.floor((hiY - grid.y0) / grid.cell)));
  for (let v = v0; v <= v1; v++) {
    for (let u = u0; u <= u1; u++) {
      for (let j = grid.head[v * grid.across + u]; j >= 0; j = grid.next[j]) found.push(j);
    }
  }
  return found;
}

//: **What the passes leave on a line is cleared once, at the end** (INBOX 1400).
//: `untangleFree` looks at notes only, so three passes left 7 notes on lines
//: (`tests/test_graph_layout.py`). A check on every move kept them off but cost
//: the passes a fifth of their gain (36 notes, mean of 6 layouts: 61 crossings
//: with it, 50 without), so the passes move freely and `untangleCleanup` clears
//: what they and the relax left. `untangleNear` says whether a note is within
//: its radius and `untangle.margin` of a line: the curve the canvas draws
//: (`clearCurve`) or the chord (a hub's lines are drawn straight).
const UNTANGLE_LINE_BOW = 30;
function untangleChordD2(note, a, b) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const u = Math.max(0, Math.min(1, ((note.x - a.x) * dx + (note.y - a.y) * dy) / (dx * dx + dy * dy || 1)));
  return (note.x - a.x - u * dx) ** 2 + (note.y - a.y - u * dy) ** 2;
}

// `clearPts` holds the drawn curve of the line (`points` of them): is the note within `need` of it or of the chord?
function untangleNearCurve(note, a, b, points, need) {
  clearNearest(note, points);
  return Math.min(untangleChordD2(note, a, b), clearNear[0]) < need * need;
}

function untangleNear(note, a, b) {
  const d2 = untangleChordD2(note, a, b);
  const need = (note.r || 8) + untangle.margin;
  // The curve bows at most `UNTANGLE_LINE_BOW` from its chord: a note farther than that is not near, and the curve is skipped.
  const far = need + UNTANGLE_LINE_BOW;
  if (d2 >= far * far) return false;
  return untangleNearCurve(note, a, b, clearCurve(a, b), need);
}

//: **A uniform grid of line segments** (INBOX 1400, round 5). Asking every
//: line about every note made the cleanup cost 220 to 320 ms at 186 notes for
//: no gain, so it was skipped above `UNTANGLE_BIG` and about 45 notes stayed on
//: lines. Each line (its chord and, when drawn curved, its 5-point curve) is
//: filed in the cells a sample every half cell along it falls in; a cell is
//: `LINE_GRID_FILL` of the reach a note can be from a line it overlaps (the
//: widest note plus the largest margin), so the lines that can touch a note are
//: all in the 3 by 3 cells round it. The grid is a list of candidates only:
//: `untangleNear` still decides. It is exact while the notes stand where they
//: did when `lineGridBuild` ran, so it is rebuilt after a note moves and
//: `lineGrid.live` is cleared when the cleanup ends (`untangleOnLine` then scans).
const LINE_GRID_FILL = 0.75;
const LINE_GRID_MIN = 32;
const LINE_GRID_ROW = 1048576;
const lineGrid = { live: false, cell: 0, cells: new Map(), seen: null, stamp: 0, found: [], pts: null, count: null, box: null };

function lineGridAdd(k, x0, y0, x1, y1) {
  const grid = lineGrid;
  const cell = grid.cell;
  const dx = x1 - x0;
  const dy = y1 - y0;
  const steps = Math.max(1, Math.ceil(Math.hypot(dx, dy) / (cell / 2)));
  for (let s = 0; s <= steps; s++) {
    const key = Math.floor((x0 + (dx * s) / steps) / cell) * LINE_GRID_ROW + Math.floor((y0 + (dy * s) / steps) / cell);
    let list = grid.cells.get(key);
    if (!list) grid.cells.set(key, (list = []));
    // Samples of one line run cell to cell: only the last entry can repeat.
    if (list[list.length - 1] !== k) list.push(k);
  }
}

// Keep the points line `k` is drawn through where it stands now, for `lineGridTouches`; the cells are untouched.
function lineCurveFile(k) {
  const grid = lineGrid;
  const points = clearCurve(nodes[untangle.ea[k]], nodes[untangle.eb[k]]);
  const at = k * 10;
  let loX = Infinity;
  let hiX = -Infinity;
  let loY = Infinity;
  let hiY = -Infinity;
  for (let i = 0; i < points; i++) {
    const x = clearPts[i * 2];
    const y = clearPts[i * 2 + 1];
    grid.pts[at + i * 2] = x;
    grid.pts[at + i * 2 + 1] = y;
    if (x < loX) loX = x;
    if (x > hiX) hiX = x;
    if (y < loY) loY = y;
    if (y > hiY) hiY = y;
  }
  grid.count[k] = points;
  grid.box[k * 4] = loX;
  grid.box[k * 4 + 1] = hiX;
  grid.box[k * 4 + 2] = loY;
  grid.box[k * 4 + 3] = hiY;
  return points;
}

// File line `k` where it stands now: its points, and the cells its chord and curve pass through.
function lineGridFile(k) {
  const points = lineCurveFile(k);
  for (let i = 1; i < points; i++) lineGridAdd(k, clearPts[i * 2 - 2], clearPts[i * 2 - 1], clearPts[i * 2], clearPts[i * 2 + 1]);
  // The chord is the line unless it is drawn curved, and then it is filed too.
  if (points > 2) lineGridAdd(k, nodes[untangle.ea[k]].x, nodes[untangle.ea[k]].y, nodes[untangle.eb[k]].x, nodes[untangle.eb[k]].y);
}

function lineGridBuild(reach) {
  const grid = lineGrid;
  const count = untangle.ea.length;
  grid.cell = Math.max(LINE_GRID_MIN, Math.ceil(reach / LINE_GRID_FILL));
  grid.cells.clear();
  if (!grid.seen || grid.seen.length < count) {
    grid.seen = new Uint32Array(count);
    grid.pts = new Float64Array(count * 10);
    grid.count = new Uint8Array(count);
    grid.box = new Float64Array(count * 4);
    grid.stamp = 0;
  }
  for (let k = 0; k < count; k++) lineGridFile(k);
  grid.live = true;
}

// The lines of the note at `i` moved with it: file them again. The cells
// they left keep their entry (a candidate that is not near is turned down by `lineGridTouches`).
function lineGridRefile(i) {
  for (const k of untangle.incident[i]) lineGridFile(k);
}

// `untangleNear` for line `k` from the points filed with it: the same distance to the curve and the chord, no curve rebuilt.
function lineGridTouches(note, k) {
  const grid = lineGrid;
  const need = (note.r || 8) + untangle.margin;
  const at = k * 10;
  const bx = k * 4;
  if (note.x < grid.box[bx] - need || note.x > grid.box[bx + 1] + need || note.y < grid.box[bx + 2] - need || note.y > grid.box[bx + 3] + need) return false;
  const pts = grid.pts;
  const last = at + grid.count[k] * 2 - 2;
  const need2 = need * need;
  let prevX = pts[at];
  let prevY = pts[at + 1];
  for (let i = at + 2; i <= last; i += 2) {
    const dx = pts[i] - prevX;
    const dy = pts[i + 1] - prevY;
    const u = Math.max(0, Math.min(1, ((note.x - prevX) * dx + (note.y - prevY) * dy) / (dx * dx + dy * dy || 1)));
    if ((note.x - prevX - u * dx) ** 2 + (note.y - prevY - u * dy) ** 2 < need2) return true;
    prevX = pts[i];
    prevY = pts[i + 1];
  }
  if (grid.count[k] > 2) {
    const dx = pts[last] - pts[at];
    const dy = pts[last + 1] - pts[at + 1];
    const u = Math.max(0, Math.min(1, ((note.x - pts[at]) * dx + (note.y - pts[at + 1]) * dy) / (dx * dx + dy * dy || 1)));
    if ((note.x - pts[at] - u * dx) ** 2 + (note.y - pts[at + 1] - u * dy) ** 2 < need2) return true;
  }
  return false;
}

// The lines that may be within the grid's reach of (x, y), each once. The list is reused by the next call.
function lineGridNear(x, y) {
  const grid = lineGrid;
  const cx = Math.floor(x / grid.cell);
  const cy = Math.floor(y / grid.cell);
  const found = grid.found;
  found.length = 0;
  grid.stamp += 1;
  for (let u = cx - 1; u <= cx + 1; u++) {
    for (let v = cy - 1; v <= cy + 1; v++) {
      const list = grid.cells.get(u * LINE_GRID_ROW + v);
      if (!list) continue;
      for (let at = 0; at < list.length; at++) {
        const k = list[at];
        if (grid.seen[k] === grid.stamp) continue;
        grid.seen[k] = grid.stamp;
        found.push(k);
      }
    }
  }
  return found;
}

// `lineGridNear` and the test in one walk that stops at the first line over the note at `i`: a spot in a crowded map is mostly on one.
function lineGridHit(i) {
  const grid = lineGrid;
  const node = nodes[i];
  const cx = Math.floor(node.x / grid.cell);
  const cy = Math.floor(node.y / grid.cell);
  grid.stamp += 1;
  for (let u = cx - 1; u <= cx + 1; u++) {
    for (let v = cy - 1; v <= cy + 1; v++) {
      const list = grid.cells.get(u * LINE_GRID_ROW + v);
      if (!list) continue;
      for (let at = 0; at < list.length; at++) {
        const k = list[at];
        if (grid.seen[k] === grid.stamp) continue;
        grid.seen[k] = grid.stamp;
        if (untangle.ea[k] !== i && untangle.eb[k] !== i && lineGridTouches(node, k)) return true;
      }
    }
  }
  return false;
}

// Does a line the note at `i` does not join pass over it?
function untangleOnLine(i) {
  const node = nodes[i];
  const ea = untangle.ea;
  const eb = untangle.eb;
  if (lineGrid.live) return lineGridHit(i);
  for (let k = 0; k < ea.length; k++) {
    const a = nodes[ea[k]];
    const b = nodes[eb[k]];
    if (a !== node && b !== node && untangleNear(node, a, b)) return true;
  }
  return false;
}

// Does a line of the note at `i` pass over a note it does not join?
function untangleLineOver(i) {
  const ea = untangle.ea;
  const eb = untangle.eb;
  const reach = untangle.widest + untangle.margin + UNTANGLE_LINE_BOW;
  for (const k of untangle.incident[i]) {
    const a = nodes[ea[k]];
    const b = nodes[eb[k]];
    const loX = Math.min(a.x, b.x) - reach;
    const hiX = Math.max(a.x, b.x) + reach;
    const loY = Math.min(a.y, b.y) - reach;
    const hiY = Math.max(a.y, b.y) + reach;
    // The notes in the line's box: the cells it covers when they are fewer than the notes, else all of them.
    const near = nodeGrid.live && nodeGridCovers(loX, hiX, loY, hiY) < nodes.length / 3 ? nodeGridBox(loX, hiX, loY, hiY) : null;
    let points = 0;
    for (let c = 0, count = near ? near.length : nodes.length; c < count; c++) {
      const other = near ? nodes[near[c]] : nodes[c];
      if (other === a || other === b || other.x < loX || other.x > hiX || other.y < loY || other.y > hiY) continue;
      const need = (other.r || 8) + untangle.margin;
      const far = need + UNTANGLE_LINE_BOW;
      if (untangleChordD2(other, a, b) >= far * far) continue;
      // The curve is built once for the line, when the first note is near its chord, not once for each note.
      if (!points) points = clearCurve(a, b);
      if (untangleNearCurve(other, a, b, points, need)) return true;
    }
  }
  return false;
}
