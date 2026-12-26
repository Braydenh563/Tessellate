// Tessellate: the graph worker, orbits and clearance (loaded by graph-worker.js).
//
// The orbit force that keeps a note near its hub, and the clearance force that keeps links
// off the notes that are not theirs.

//: **Unlinked notes keep an orbit, not a scatter** (INBOX 443 (1), the owner:
//: "the graph shape could look nicer": a few notes floating far from the
//: cluster). Measured on a 60-note, 5-category fixture
//: (`scratchpad/ui-sweeps/graphlook.js`): the ten notes with no link had
//: nothing to hold them but the weak category pull and the repulsion of
//: everything else, so they came to rest wherever those balanced: dots on the
//: map's far edge at uneven distances, which also set the fit and shrank the
//: map. Each now has a seat on a ring just outside the linked cluster. A
//: category's unlinked notes sit together on the arc facing its own place (the
//: same order `groupAnchors` uses), evenly spaced, and a category with more
//: than its arc holds spills onto a second ring a node's width further out. A
//: spring pulls each toward its seat; the repulsion and the collision still
//: act, so the ring is a tidy default rather than a wall. Only the Graph tab
//: turns it on (`params.orbit`): a local map has no unlinked notes to seat.
const ORBIT_EVERY = 8;
const ORBIT_STRENGTH = 0.16;
//: Fewer than this many linked notes is not a cluster to circle.
const ORBIT_MIN_LINKED = 3;
//: The ring hugs the cluster's silhouette rather than a circle: 36 bins of
//: angle round the linked notes' centre, each holding how far the cluster
//: reaches that way. A circle sized by the farthest note floated the seats a
//: whole map-width from the side the cluster is short on (measured: the
//: unlinked notes sat 1.24x the cluster's p90 radius out, on an elongated
//: cluster). The bins are smoothed by their widest neighbour, so a seat clears
//: a bump instead of cutting through it.
const ORBIT_BINS = 36;
//: Clear air between the cluster's outline and a seat's edge, past the seat's
//: own radius and the collide pad.
const ORBIT_CLEAR = 6;
const orbit = { on: false, groupBy: true, tick: 0, items: [], reach: null, cx: 0, cy: 0 };

function orbitReach(linked) {
  let cx = 0;
  let cy = 0;
  for (const node of linked) {
    cx += node.x;
    cy += node.y;
  }
  cx /= linked.length;
  cy /= linked.length;
  const raw = new Array(ORBIT_BINS).fill(0);
  for (const node of linked) {
    const dx = node.x - cx;
    const dy = node.y - cy;
    const bin = Math.floor(((Math.atan2(dy, dx) + Math.PI) / (2 * Math.PI)) * ORBIT_BINS) % ORBIT_BINS;
    raw[bin] = Math.max(raw[bin], Math.hypot(dx, dy) + (node.r || 8));
  }
  // An empty bin takes the nearer of its filled neighbours' reach, so a gap in
  // the cluster's outline is bridged rather than dipping to the centre.
  const mean = raw.reduce((a, b) => a + b, 0) / ORBIT_BINS;
  const smooth = raw.map((_, i) => {
    let best = 0;
    for (let d = -2; d <= 2; d++) best = Math.max(best, raw[(i + d + ORBIT_BINS) % ORBIT_BINS] * (1 - Math.abs(d) * 0.06));
    return best || mean;
  });
  // A light low-pass so neighbouring seats do not jump by a bump's height.
  const reach = smooth.map((_, i) => {
    let sum = 0;
    for (let d = -1; d <= 1; d++) sum += smooth[(i + d + ORBIT_BINS) % ORBIT_BINS];
    return sum / 3;
  });
  return { cx, cy, reach };
}

function orbitRadiusAt(angle) {
  const t = (((angle + Math.PI) / (2 * Math.PI)) % 1 + 1) % 1;
  const pos = t * ORBIT_BINS - 0.5;
  const i0 = Math.floor(pos);
  const f = pos - i0;
  const a = orbit.reach[(i0 + ORBIT_BINS) % ORBIT_BINS];
  const b = orbit.reach[(i0 + 1 + ORBIT_BINS) % ORBIT_BINS];
  return a + (b - a) * f;
}

//: **Grouped, a loose note sits at its own category's rim** (INBOX 693, the
//: owner: "orphans gathered into a tidy group per category or at their
//: cluster's rim"; the rejected screenshot had a category's loose notes as
//: dots strung down the map's edge). The orbit round the whole map spread a
//: category's loose notes over its whole slice of the ring, a map-height of
//: arc for five dots. Now they stand in a close row (one seat apart) on the
//: outer side of their own cluster, just clear of its farthest note, facing
//: away from the map's middle; a category with no linked notes at all is a
//: small round knot (a sunflower) at its own place.
function orbitUpdateGrouped(lone) {
  const anchors = groupAnchors(ring.width);
  const cx = world ? (world.left + world.right) / 2 : 0;
  const cy = world ? (world.top + world.bottom) / 2 : 0;
  let widest = 0;
  for (const node of nodes) widest = Math.max(widest, node.r || 8);
  const seat = 2 * (widest + COLLIDE_PAD);
  const byGroup = new Map();
  for (const node of lone) {
    if (!byGroup.has(node.group)) byGroup.set(node.group, []);
    byGroup.get(node.group).push(node);
  }
  const linked = new Map();
  for (const node of nodes) {
    if (!node.degree) continue;
    if (!linked.has(node.group)) linked.set(node.group, []);
    linked.get(node.group).push(node);
  }
  for (const [group, list] of byGroup) {
    const place = anchors.get(group) || { x: 0, y: 0 };
    list.sort((a, b) => String(a.id).localeCompare(String(b.id)));
    const members = linked.get(group) || [];
    if (!members.length) {
      const golden = Math.PI * (3 - Math.sqrt(5));
      list.forEach((node, i) => {
        const r = seat * 0.62 * Math.sqrt(i + (list.length > 1 ? 0.5 : 0));
        orbit.items.push({ node, x: cx + place.x + Math.cos(i * golden) * r, y: cy + place.y + Math.sin(i * golden) * r });
      });
      continue;
    }
    let mx = 0;
    let my = 0;
    for (const node of members) {
      mx += node.x;
      my += node.y;
    }
    mx /= members.length;
    my /= members.length;
    let reach = 0;
    for (const node of members) reach = Math.max(reach, Math.hypot(node.x - mx, node.y - my) + (node.r || 8));
    const facing = Math.atan2(my - cy, mx - cx);
    const radius = reach + seat * 0.75;
    const perRow = Math.max(1, Math.floor((Math.PI * radius) / seat));
    list.forEach((node, i) => {
      const row = Math.floor(i / perRow);
      const inRow = Math.min(perRow, list.length - row * perRow);
      const r = radius + row * seat;
      const step = seat / r;
      const angle = facing + ((i % perRow) - (inRow - 1) / 2) * step;
      orbit.items.push({ node, x: mx + Math.cos(angle) * r, y: my + Math.sin(angle) * r });
    });
  }
}

function orbitUpdate() {
  if (clustered() && groupOrder().length > 1) {
    orbit.items = [];
    const lone = nodes.filter((node) => node.degree === 0);
    if (lone.length) orbitUpdateGrouped(lone);
    return;
  }
  const lone = [];
  const linked = [];
  let widest = 0;
  for (const node of nodes) {
    widest = Math.max(widest, node.r || 8);
    if (node.degree === 0) lone.push(node);
    else linked.push(node);
  }
  const loneWidest = lone.reduce((m, n) => Math.max(m, n.r || 8), 0);
  orbit.items = [];
  if (!lone.length || linked.length < ORBIT_MIN_LINKED) return;
  const next = orbitReach(linked);
  if (!orbit.reach) orbit.reach = next.reach;
  else orbit.reach = orbit.reach.map((v, i) => v + (next.reach[i] - v) * 0.3);
  orbit.cx = next.cx;
  orbit.cy = next.cy;
  const seat = 2 * (widest + COLLIDE_PAD) + 10;
  const clear = loneWidest + COLLIDE_PAD + ORBIT_CLEAR;
  const order = orbit.groupBy ? groupOrder() : [];
  const slots = order.length > 1 ? order.length : 1;
  const slice = (2 * Math.PI) / slots;
  const directions = slots > 1 ? groupAnchors(1) : null;
  const byGroup = new Map();
  for (const node of lone) {
    const key = slots > 1 ? node.group : "";
    if (!byGroup.has(key)) byGroup.set(key, []);
    byGroup.get(key).push(node);
  }
  for (const [key, list] of byGroup) {
    //: Facing its category's own place: the direction of its anchor, which is
    //: not the ring's angle once the ring has been stretched to the map.
    const place = slots > 1 ? directions.get(key) : null;
    const centre = place ? Math.atan2(place.y, place.x) : -Math.PI / 2;
    list.sort((a, b) => String(a.id).localeCompare(String(b.id)));
    const probe = orbitRadiusAt(centre) + clear;
    const minStep = seat / probe;
    //: A slice that holds one seat or two (a dozen categories) takes five loose notes or more in a square block:
    //: nine stood in a column half the map high (2026-12-22). The collision parts the blocks of two neighbours.
    const fits = Math.max(1, Math.floor((slice * 0.92) / minStep));
    const block = fits < 3 && list.length > 4;
    const perRing = block ? Math.ceil(Math.sqrt(list.length)) : fits;
    list.forEach((node, i) => {
      const ring = Math.floor(i / perRing);
      const inRing = Math.min(perRing, list.length - ring * perRing);
      // A close row, one seat and a fifth apart, not the whole slice (INBOX
      // 693, "orphans placed tidily rather than floating"): five loose notes
      // were strung down a map-height of arc.
      const step = block ? minStep : Math.min(0.5, (slice * 0.92) / inRing, minStep * 1.2);
      const angle = centre + ((i % perRing) - (inRing - 1) / 2) * step;
      const radius = orbitRadiusAt(angle) + clear + ring * seat;
      orbit.items.push({ node, x: orbit.cx + Math.cos(angle) * radius, y: orbit.cy + Math.sin(angle) * radius });
    });
  }
}

function orbitForce(alpha) {
  if (!orbit.on) return;
  if (orbit.tick++ % ORBIT_EVERY === 0) orbitUpdate();
  const k = ORBIT_STRENGTH * (alpha + 0.05);
  for (const item of orbit.items) {
    item.node.vx += (item.x - item.node.x) * k;
    item.node.vy += (item.y - item.node.y) * k;
  }
}
orbitForce.initialize = () => {};

const HUB_PULL = 4;
const HOME_PULL = 1.5;

//: **A line never runs through a note it does not join** (INBOX 693, the
//: owner's screenshot of a link passing behind other notes' dots: "bit of
//: overlap"). Measured on the 692 fixture (`tests/test_graph_layout.py`):
//: 7 (line, dot) pairs where a drawn line crossed a dot it has nothing to do
//: with, and 8 on the showcase notebook in the browser
//: (`scratchpad/ui-sweeps/graph692.js`). Nothing in the forces knew a line
//: was there: the charge and the collision act between dots only.
//:
//: So every line pushes away the dots it passes too close to, and the dot
//: pushes back on the line's two ends (shared by where along the line it
//: sits): the dot steps aside and the line bends round it, which is what
//: "routed round" can mean for a line drawn from end to end. The line is the
//: one the canvas draws: the curve `gcBowPoint` bows (the same side by id,
//: the same seventh of the length, 48 at most) when Curved links is on, the
//: straight line when it is off, cut into four chords. Not scaled by alpha,
//: like the collision: a rule about what may touch has to hold at rest,
//: which is when anyone reads the map closely.
const CLEAR_GAP = 4;
const CLEAR_STRENGTH = 0.6;
const CLEAR_CELL = 40;
//: The grid is a dense array over the notes' extent; past this many cells
//: (a note flung far out) the cell doubles instead.
const CLEAR_GRID_MAX = 1 << 18;
const clearPts = new Float64Array(10);
const clearInv = new Float64Array(5);
//: **The first ticks run the force on every second one** (GR1, ranked row
//: 19): the clearance force was 5.2 s of a 9.9 s init to end on the 2,000-note
//: fixture (126 calls, 41 ms each), and the hot first 60 ticks only shape the
//: layout the later ticks and the passes then clear. `clear.lean` counts the
//: calls left in that lean stretch; an init sets it, every call after is full.
const CLEAR_LEAN_TICKS = 60;
//: A tick that runs in the lean stretch pushes twice as hard, for the one it skipped.
const CLEAR_LEAN_GAIN = 2;
//: A chord longer than this many cells reads each column's cells as one run.
const CLEAR_LONG_CELLS = 4;
//: **A long line pushes on every second tick, twice as hard** (L-graph-5, the
//: owner 2026-11-12: a coarser push if dot overlaps stay 0). Lines longer than
//: `CLEAR_SPLIT_CELLS` cells hold most of the hits; half of them take each tick.
const CLEAR_SPLIT_CELLS = 3;
const clear = {
  curved: true,
  lean: 0,
  gain: 1,
  push: 1,
  tick: 0,
  stamp: 0,
  start: new Int32Array(1),
  items: new Int32Array(0),
  sx: new Float64Array(0),
  sy: new Float64Array(0),
  sneed: new Float64Array(0),
  mark: new Int32Array(0),
};

function clearCurve(a, b) {
  // Drawn straight in every shape but Organic, whose long curves are its
  // look (the canvas's `gcBowPoint`, `_straight`), and when Curved links is off.
  if (!clear.curved || ring.shape !== "organic") {
    clearPts[0] = a.x;
    clearPts[1] = a.y;
    clearPts[2] = b.x;
    clearPts[3] = b.y;
    clearChordInv(2);
    return 2;
  }
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const len = Math.hypot(dx, dy) || 1;
  const bow = Math.min(len * 0.14, 48) * (String(a.id) < String(b.id) ? 1 : -1);
  const cx = (a.x + b.x) / 2 - (dy / len) * bow;
  const cy = (a.y + b.y) / 2 + (dx / len) * bow;
  for (let i = 0; i <= 4; i++) {
    const u = i / 4;
    clearPts[i * 2] = (1 - u) * (1 - u) * a.x + 2 * (1 - u) * u * cx + u * u * b.x;
    clearPts[i * 2 + 1] = (1 - u) * (1 - u) * a.y + 2 * (1 - u) * u * cy + u * u * b.y;
  }
  clearChordInv(5);
  return 5;
}

//: The nearest point of the drawn line to `node`: [squared distance, x, y,
//: how far along the line (0 at `a`, 1 at `b`)]. The nearest chord is found
//: on distance alone and its foot point worked out once, not for each chord
//: on the way (the force asks this for about 25 notes a line a tick at
//: 2,000 notes). It reads each chord's 1 / length squared from `clearInv`,
//: made once a line (not once a note) by whoever fills `clearPts`:
//: `clearCurve`, or `clearChordInv` after a copy from the line grid.
const clearNear = [0, 0, 0, 0];
function clearChordInv(count) {
  for (let i = 1; i < count; i++) {
    const dx = clearPts[i * 2] - clearPts[i * 2 - 2];
    const dy = clearPts[i * 2 + 1] - clearPts[i * 2 - 1];
    clearInv[i] = 1 / (dx * dx + dy * dy || 1);
  }
}
function clearNearest(node, count) {
  const x = node.x;
  const y = node.y;
  let best = Infinity;
  let at = 1;
  let along = 0;
  for (let i = 1; i < count; i++) {
    const ax = clearPts[i * 2 - 2];
    const ay = clearPts[i * 2 - 1];
    const dx = clearPts[i * 2] - ax;
    const dy = clearPts[i * 2 + 1] - ay;
    let u = (x - ax) * dx + (y - ay) * dy;
    u *= clearInv[i];
    u = u < 0 ? 0 : u > 1 ? 1 : u;
    const ex = x - ax - u * dx;
    const ey = y - ay - u * dy;
    const d = ex * ex + ey * ey;
    if (d < best) {
      best = d;
      at = i;
      along = u;
    }
  }
  const px = clearPts[at * 2 - 2];
  const py = clearPts[at * 2 - 1];
  clearNear[0] = best;
  clearNear[1] = px + along * (clearPts[at * 2] - px);
  clearNear[2] = py + along * (clearPts[at * 2 + 1] - py);
  clearNear[3] = (at - 1 + along) / (count - 1);
}

function clearPush(node, a, b) {
  const need = (node.r || 8) + CLEAR_GAP;
  if (clearNear[0] >= need * need) return;
  const dist = Math.sqrt(clearNear[0]);
  let nx;
  let ny;
  if (dist > 1e-6) {
    nx = (node.x - clearNear[1]) / dist;
    ny = (node.y - clearNear[2]) / dist;
  } else {
    // Dead on the line: step off it square to the line's direction.
    const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
    nx = -(b.y - a.y) / len;
    ny = (b.x - a.x) / len;
  }
  const push = (need - dist) * CLEAR_STRENGTH * clear.push;
  // A held note does not move; whoever is free takes the whole step.
  const along = clearNear[3];
  const nodeFree = node.fx == null ? 1 : 0;
  const aFree = a.fx == null ? 1 - along : 0;
  const bFree = b.fx == null ? along : 0;
  const share = nodeFree + (aFree + bFree) / 2;
  if (!share) return;
  node.vx += (nx * push * nodeFree) / share;
  node.vy += (ny * push * nodeFree) / share;
  a.vx -= (nx * push * aFree) / (2 * share);
  a.vy -= (ny * push * aFree) / (2 * share);
  b.vx -= (nx * push * bFree) / (2 * share);
  b.vy -= (ny * push * bFree) / (2 * share);
}

//: Whether a line pushes this tick, and how hard (`clear.push`): a long one on
//: every second tick at twice the tick's gain.
function clearSplitTurn(a, b) {
  const split = Math.abs(b.x - a.x) + Math.abs(b.y - a.y) > CLEAR_SPLIT_CELLS * CLEAR_CELL;
  clear.push = split ? clear.gain * 2 : clear.gain;
  return !split || (clear.tick + a.index + b.index) % 2 === 0;
}

function clearanceForce() {
  clear.gain = 1;
  if (clear.lean > 0) {
    clear.lean -= 1;
    if (clear.lean % 2 === 0) return;
    clear.gain = CLEAR_LEAN_GAIN;
  }
  const links = simulation && simulation.force("link") ? simulation.force("link").links() : [];
  if (!links.length) return;
  let widest = 0;
  for (const node of nodes) widest = Math.max(widest, node.r || 8);
  const reach = widest + CLEAR_GAP;
  clear.tick += 1;
  //: **The notes by cell in two typed arrays, not a Map of lists** (audit
  //: 1029 row 35): a long line's corridor reads hundreds of cells, nearly
  //: all empty, and a Map lookup on a number key was most of this force's
  //: time (2,000 notes, 3,800 links spread over the world: 195 ms a call).
  //: Counting sort over the notes' extent; reads outside it are skipped.
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const node of nodes) {
    if (!Number.isFinite(node.x) || !Number.isFinite(node.y)) continue;
    if (node.x < minX) minX = node.x;
    if (node.x > maxX) maxX = node.x;
    if (node.y < minY) minY = node.y;
    if (node.y > maxY) maxY = node.y;
  }
  if (minX > maxX) return;
  let cell = CLEAR_CELL;
  let cols = Math.floor(maxX / cell) - Math.floor(minX / cell) + 1;
  let rows = Math.floor(maxY / cell) - Math.floor(minY / cell) + 1;
  while (cols * rows > CLEAR_GRID_MAX) {
    cell *= 2;
    cols = Math.floor(maxX / cell) - Math.floor(minX / cell) + 1;
    rows = Math.floor(maxY / cell) - Math.floor(minY / cell) + 1;
  }
  const gx0 = Math.floor(minX / cell);
  const gy0 = Math.floor(minY / cell);
  const cells = cols * rows;
  if (clear.start.length < cells + 1) clear.start = new Int32Array(cells + 1);
  if (clear.items.length < nodes.length) clear.items = new Int32Array(nodes.length);
  const start = clear.start;
  const items = clear.items;
  start.fill(0, 0, cells + 1);
  const cellOf = (node) =>
    Number.isFinite(node.x) && Number.isFinite(node.y)
      ? (Math.floor(node.x / cell) - gx0) * rows + Math.floor(node.y / cell) - gy0
      : -1;
  for (const node of nodes) {
    const at = cellOf(node);
    if (at >= 0) start[at + 1] += 1;
  }
  for (let i = 1; i <= cells; i++) start[i] += start[i - 1];
  //: Filled in the notes' order, as the lists were, so pushes sum the same.
  //: The cell-sorted coordinates are kept beside the indices (`sx`, `sy`,
  //: `sneed`), so the scan reads three flat arrays and touches a note's
  //: object only when the note is within reach of the chord.
  const count = nodes.length;
  if (clear.sx.length < count) {
    clear.sx = new Float64Array(count);
    clear.sy = new Float64Array(count);
    clear.sneed = new Float64Array(count);
    clear.mark = new Int32Array(count);
  }
  const { sx, sy, sneed, mark } = clear;
  const fill = start.slice(0, cells);
  for (let index = 0; index < count; index++) {
    const node = nodes[index];
    const at = cellOf(node);
    if (at < 0) continue;
    const slot = fill[at]++;
    items[slot] = index;
    sx[slot] = node.x;
    sy[slot] = node.y;
    sneed[slot] = (node.r || 8) + CLEAR_GAP;
  }
  //: A mark per note says it was already asked for this line; stamps only
  //: grow, so the marks are cleared once, when the stamp first outgrows them.
  if (clear.stamp > 2000000000) {
    mark.fill(0);
    clear.stamp = 0;
  }
  for (const link of links) {
    const a = link.source;
    const b = link.target;
    const stamp = ++clear.stamp;
    if (!clearSplitTurn(a, b)) continue;
    const points = clearCurve(a, b);
    const ai = a.index;
    const bi = b.index;
    //: Chord by chord, not the whole line's box: a note within `reach` of the
    //: line is within it of a chord, so the cells round each chord hold every
    //: note the box did. A long diagonal line's box is mostly empty air (the
    //: 300-note seed: this force was 64% of a tick, 7 of 11 ms).
    //: And only the chord's corridor, not its box (audit 1029 row 35): each
    //: column of cells takes the rows the chord crosses within it, padded by
    //: the reach. A long diagonal's box at 2,000 notes asked 290,000 notes a
    //: tick, 81% of the worker's time.
    for (let c = 1; c < points; c++) {
      const ax = clearPts[c * 2 - 2];
      const ay = clearPts[c * 2 - 1];
      const dx = clearPts[c * 2] - ax;
      const dy = clearPts[c * 2 + 1] - ay;
      const inv = clearInv[c];
      const long = Math.abs(dx) > CLEAR_LONG_CELLS * cell || Math.abs(dy) > CLEAR_LONG_CELLS * cell;
      const slope = dx ? dy / dx : 0;
      const lo = Math.min(ax, ax + dx);
      const hi = Math.max(ax, ax + dx);
      const x1 = Math.min(Math.floor((hi + reach) / cell), gx0 + cols - 1);
      for (let gx = Math.max(Math.floor((lo - reach) / cell), gx0); gx <= x1; gx++) {
        const ya = dx ? ay + slope * (Math.max(lo, gx * cell - reach) - ax) : ay;
        const yb = dx ? ay + slope * (Math.min(hi, (gx + 1) * cell + reach) - ax) : ay + dy;
        const y1 = Math.min(Math.floor((Math.max(ya, yb) + reach + 1) / cell), gy0 + rows - 1);
        const column = (gx - gx0) * rows - gy0;
        const y0 = Math.max(Math.floor((Math.min(ya, yb) - reach - 1) / cell), gy0);
        //: A long chord's column is read as one run of slots, not cell by cell
        //: (`CLEAR_LONG_CELLS`): the cells of a column are contiguous in the
        //: sorted arrays, so the same notes are asked in the same order.
        for (let gy = y0; gy <= y1; gy += long ? y1 - y0 + 1 : 1) {
          const end = start[column + (long ? y1 : gy) + 1];
          for (let k = start[column + gy]; k < end; k++) {
            const at = items[k];
            if (at === ai || at === bi || mark[at] === stamp) continue;
            // Clear of this chord: no push from it, and a chord it is near
            // finds it in its own corridor.
            const px = sx[k] - ax;
            const py = sy[k] - ay;
            let u = (px * dx + py * dy) * inv;
            u = u < 0 ? 0 : u > 1 ? 1 : u;
            const ex = px - u * dx;
            const ey = py - u * dy;
            const need = sneed[k];
            if (ex * ex + ey * ey >= need * need) continue;
            mark[at] = stamp;
            const node = nodes[at];
            clearNearest(node, points);
            clearPush(node, a, b);
          }
        }
      }
    }
  }
}
clearanceForce.initialize = () => {};
