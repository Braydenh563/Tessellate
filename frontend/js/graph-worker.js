// Tessellate: the graph's force simulation, off the main thread.
//
// GRAPH_PLAN.md §4 ("Simulation off the main thread") and §5 Phase 1. The SVG
// renderer this replaces ran `d3.forceSimulation` on the main thread and wrote
// thousands of DOM attributes per tick, so the simulation and the pointer
// fought for the same thread and a drag stuttered. Here the simulation owns a
// worker, and the main thread only ever paints what this posts.
//
// **d3 is vendored, and `importScripts` is what a classic worker has.** The
// app ships `/vendor/d3.v7.min.js` (no CDN: the offline rule), it is a UMD
// bundle, so `importScripts` puts `d3` on this worker's own global. The CSP
// already allows it: `worker-src 'self'` is set in
// `src/tessellate/core/security.py` (checked before writing this, not assumed, 
// a directive missing there fails silently, which is the "policy silently
// refusing the work" shape CLAUDE.md names).
//
// ---------------------------------------------------------------------------
// The protocol, in both directions. Kept small on purpose: every message is
// structured-cloned, so anything that travels per frame has to be a buffer.
//
// In:
//   {type:"init", nodes:[{id,x,y,fx,fy,r}], edges:[{source,target,kind,score}],
//    params:{gravity,spread,lengthByScore}, world:{left,top,right,bottom}, alpha, epoch}
//       Replace the whole simulation. `id` is only used to map the drag/pin
//       messages below onto array indices; positions travel by index alone.
//       `epoch` is echoed on every message this run produces: see "Out".
//   {type:"params", params:{gravity,spread}}      re-tune without a rebuild
//   {type:"drag", phase:"start"|"move"|"end", id, x, y, keep}
//       start -> alphaTarget(0.3) and pin; move -> move the pin; end ->
//       alphaTarget(0) and, unless `keep`, release the pin at once into a
//       low heat (`RELEASE_ALPHA`), so the note settles near where it was put.
//   {type:"freeze", ids:[...]} / {type:"thaw"}
//       Hold everything else still for the length of a drag, the same
//       "aiming at a moving target is not a gesture" fix the SVG renderer
//       carried, kept because drag-to-link still depends on it.
//   {type:"pin", id, x, y} / {type:"unpin", id}   double-click hold / release
//   {type:"reheat", alpha}                        nudge a settled layout
//   {type:"reshuffle", seed, animate}             a new arrangement: see below
//   {type:"stop"}                                 leave the tab
//   {type:"recycle", buffer}                      hand a position buffer back
//
// Out:
//   {type:"tick", positions:Float32Array (transferred), alpha, running, epoch}
//       x,y interleaved, one pair per node, in the order `init` supplied.
//   {type:"end", alpha, epoch}
//                         the layout has settled; no further ticks are coming
//                         until something reheats it.
//
// **Why every message out carries the `epoch` its `init` came with.** Both
// directions of `postMessage` are asynchronous, so `{type:"stop"}` cannot
// unsend a tick that has already been posted: it clears the timer here and
// the tick sitting in the main thread's queue is still delivered afterwards.
// The main thread applies positions *by index*, so a tick from the previous
// simulation landing after the node array has been replaced writes the old
// solution over the new one. That is what a tree drawn as a scatter is, and
// it is why it happened only when the layout was switched while the force
// simulation was still warm. The epoch lets the reader of a message decide
// whether it is still about the graph on screen.
// ---------------------------------------------------------------------------

importScripts("/vendor/d3.v7.min.js");

let simulation = null;
let nodes = [];
let indexById = new Map();
let world = null;
let timer = null;
let dragging = false;
//: **A dropped note settles near where it was put** (INBOX 802, the owner:
//: "drag parts of the graph to different areas of the graph and have it kinda
//: settle into place there"). Released at the drop's full heat, its links
//: and its category's pull took it straight back (a note dropped 286px away
//: was 268px back within a second); held until rest, it never moved again
//: (2026-10-11). It is let go on release into a low heat instead.
//: The heat a released drag leaves the layout at: enough for the dropped
//: note and its neighbours to ease into place, too little for its links to
//: haul it back across the map.
const RELEASE_ALPHA = 0.016;
const RELEASE_ALPHA_MIN = 0.01;
// Performance mode (init.perf): the loop rests twice as long between ticks.
let perf = false;
let ticks = 0;
let epoch = 0; // whose `init` the messages going out belong to (see the protocol note above)
//: A rolling mean of how long one `simulation.tick()` takes, in ms. Reported
//: on every frame because it is the number that decides everything else: it
//: says whether a slow-feeling map is the simulation, the paint, or the
//: machine, and guessing between those three cost a round of theorising.
let tickMs = 0;

//: Buffers handed back by the main thread after it has painted them. A
//: transfer neuters the sender's copy, so without this every frame allocates a
//: fresh Float32Array: 2,000 nodes is 16 KB a frame, 60 times a second, which
//: is a megabyte of garbage a second for nothing. The main thread returns each
//: buffer in a `recycle` message; if the pool is empty (it has fallen behind)
//: we allocate rather than block.
const pool = [];

//: How many posted frames the main thread has not yet recycled. Ticking is
//: cheap and posting is not, so when it is behind we keep simulating and skip
//: the paint: the next frame it does receive is the current truth anyway.
let inFlight = 0;
const MAX_IN_FLIGHT = 2;

//: The physics, and why each number is this number.
//:
//: `velocityDecay 0.4` is the plan's (§5 Phase 1). d3's default is 0.6, which
//: is molasses: a dragged node's neighbours barely move before the step is
//: over, which is exactly the "the physics is tuned for a demo" complaint in
//: §2. 0.4 lets a neighbourhood follow a drag and still settle.
//:
//: `alphaDecay 0.0228` is d3's own default, restored deliberately, the SVG
//: renderer used 0.05 (settle in ~90 ticks) *because* every tick cost it
//: thousands of DOM writes on the main thread. Off the main thread that
//: trade is gone, and a slower decay is what makes the layout look alive.
const VELOCITY_DECAY = 0.4;
const ALPHA_DECAY = 0.0228;

//: **A layout ends, whatever the notebook's size** (audit 2026-10-05, FE-04).
//: At 0.0228 a layout takes about 300 ticks to cool below `alphaMin`; a tick
//: on a 5,000-note map is 70 to 240 ms and the loop rests as long again, so
//: the map was still moving after 30 s and the tab idled at 44% of a core,
//: repainting every tick. Two bounds now:
//:
//: - past `SETTLE_FULL_TICKS_UP_TO` notes the decay is set so the layout
//:   cools in `SETTLE_TICKS_BIG` ticks (d3's own formula for a decay that
//:   reaches alphaMin in n ticks), which a big map can afford;
//: - and whatever the size, `SETTLE_BUDGET_MS` after the last thing that
//:   moved it (an init, a drag released, a reheat), the loop stops and says
//:   `end`, as if it had cooled. Nothing is lost: a drag or a reheat starts it
//:   again from where it stands.
const SETTLE_FULL_TICKS_UP_TO = 750;
const SETTLE_TICKS_BIG = 100;
const SETTLE_BUDGET_MS = 20000;
let settleFrom = 0;

function alphaDecayFor(count) {
  if (count <= SETTLE_FULL_TICKS_UP_TO) return ALPHA_DECAY;
  const ticks = Math.max(SETTLE_TICKS_BIG, Math.round((300 * SETTLE_FULL_TICKS_UP_TO) / count));
  return 1 - Math.pow(0.001, 1 / ticks);
}
//: **Heat comes up and goes down along curves, never a step** (INBOX 1513,
//: the owner: "make the graph adjustments be more smooth and less
//: mechanical"). A change of settings, a filter or a reheat used to set
//: alpha to its full value at once, so the first tick shoved every note with
//: the whole force (66 px a note in the first quarter second, measured
//: 500 notes, `gmo/gm.js`), and the cooling then ran at whatever pace the
//: loop could make. Now alpha rises to its target over `RAMP_TICKS` along a
//: smoothstep (from rest, no first frame that jumps), the physics' friction
//: firms up along a smoothstep as the heat falls (`damping`, the last drift
//: dies instead of crawling), and less motion skips both (`still`).
//: A map already placed re-lays out from this heat, not from 1: the notes
//: keep their neighbourhoods (500 notes, Spread 50 to 80: mean move 91 px
//: against 74, the path walked 833 against 617, the same overlaps, crossings
//: and link length) and the settle is shorter.
const RELAYOUT_ALPHA = 0.5;
const RAMP_TICKS = 14;
const RAMP_FROM = 0.1;
const VELOCITY_DECAY_REST = 0.55;
const DAMP_BAND = 0.08;
const ramp = { n: 0, i: 0, from: 0, to: 0 };
let still = false;

//: The simulation's own alpha is the target at once (what a direct tick and
//: every reader of `alpha()` have always seen); `tickOnce` plays the climb.
function heatTo(target) {
  if (!simulation) return;
  const now = simulation.alpha();
  if (!ramp.n && now >= target) return;
  if (still || dragging) {
    ramp.n = 0;
    simulation.alpha(Math.max(now, target));
    return;
  }
  ramp.to = Math.max(target, ramp.n ? ramp.to : 0);
  ramp.n = RAMP_TICKS;
  ramp.i = 0;
  ramp.from = Math.min(ramp.to, Math.max(now, ramp.to * RAMP_FROM));
  simulation.alpha(ramp.to);
}

//: **d3-force's quadtree forces on typed arrays** (audit 1031 row 19: the
//: worker's own settle at 2,000 notes; `forceManyBody` was 45% of it and
//: `forceCollide` 25%). Each is the same force as d3-force's, step for step:
//: d3-quadtree's cover, add and split are replayed on flat arrays, the cells
//: are visited in its order and every sum is made in its order, so the pushes
//: match to the last bit and a layout comes out exactly where it did
//: (tests/test_graph_flat_forces.py). What goes is the object a leaf and a cell
//: each allocated a tick (a third of the time was the collector). The notes
//: they push are d3's own objects (`vx`, `vy`).
//: A cell is `kids[4 * c + k]`: 0 (empty), a cell number + 1, or -(leaf + 1);
//: a leaf is a chain of notes at one spot, the newest first.
function flatTree() {
  const t = {
    kids: new Int32Array(4 * 64),
    cells: 0,
    leafNote: new Int32Array(64),
    leafNext: new Int32Array(64),
    leaves: 0,
    root: 0,
    box: [0, 0, 0, 0],
  };
  const grow = (array, size) => {
    const next = new array.constructor(size);
    next.set(array);
    return next;
  };
  t.newCell = () => {
    if (t.cells * 4 + 4 > t.kids.length) t.kids = grow(t.kids, t.kids.length * 2);
    t.kids.fill(0, 4 * t.cells, 4 * t.cells + 4);
    return t.cells++;
  };
  t.newLeaf = (note) => {
    if (t.leaves >= t.leafNote.length) {
      t.leafNote = grow(t.leafNote, t.leaves * 2);
      t.leafNext = grow(t.leafNext, t.leaves * 2);
    }
    t.leafNote[t.leaves] = note;
    t.leafNext[t.leaves] = -1;
    return t.leaves++;
  };
  // d3-quadtree `addAll` on an empty tree: the unit square under the least corner, doubled until the greatest is in.
  t.cover = (xs, ys, count) => {
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (let i = 0; i < count; i++) {
      if (xs[i] < x0) x0 = xs[i];
      if (xs[i] > x1) x1 = xs[i];
      if (ys[i] < y0) y0 = ys[i];
      if (ys[i] > y1) y1 = ys[i];
    }
    if (x0 > x1) return false;
    let bx0 = Math.floor(x0);
    let by0 = Math.floor(y0);
    let bx1 = bx0 + 1;
    let by1 = by0 + 1;
    let z = 1;
    while (bx0 > x1 || x1 >= bx1 || by0 > y1 || y1 >= by1) {
      const k = ((y1 < by0) << 1) | (x1 < bx0);
      z *= 2;
      if (k === 0) {
        bx1 = bx0 + z;
        by1 = by0 + z;
      } else if (k === 1) {
        bx0 = bx1 - z;
        by1 = by0 + z;
      } else if (k === 2) {
        bx1 = bx0 + z;
        by0 = by1 - z;
      } else {
        bx0 = bx1 - z;
        by0 = by1 - z;
      }
    }
    t.box = [bx0, by0, bx1, by1];
    return true;
  };
  t.build = (xs, ys, count) => {
    t.cells = 0;
    t.leaves = 0;
    t.root = 0;
    if (!t.cover(xs, ys, count)) return;
    const [bx0, by0, bx1, by1] = t.box;
    for (let i = 0; i < count; i++) {
      const x = xs[i];
      const y = ys[i];
      if (x !== x || y !== y) continue; // a NaN is left out, as d3's addAll does (`cover` skips it too)
      const leaf = t.newLeaf(i);
      if (!t.root) {
        t.root = -(leaf + 1);
        continue;
      }
      let at = 0;
      let slot = 0;
      let node = t.root;
      let lx0 = bx0;
      let ly0 = by0;
      let lx1 = bx1;
      let ly1 = by1;
      let placed = false;
      while (node > 0) {
        const xm = (lx0 + lx1) / 2;
        const ym = (ly0 + ly1) / 2;
        const right = x >= xm ? 1 : 0;
        const bottom = y >= ym ? 1 : 0;
        if (right) lx0 = xm;
        else lx1 = xm;
        if (bottom) ly0 = ym;
        else ly1 = ym;
        at = node;
        slot = (bottom << 1) | right;
        node = t.kids[4 * (at - 1) + slot];
        if (!node) {
          t.kids[4 * (at - 1) + slot] = -(leaf + 1);
          placed = true;
          break;
        }
      }
      if (placed) continue;
      // `node` is a leaf already standing here.
      const other = -node - 1;
      const ox = xs[t.leafNote[other]];
      const oy = ys[t.leafNote[other]];
      if (x === ox && y === oy) {
        t.leafNext[leaf] = other;
        if (at) t.kids[4 * (at - 1) + slot] = -(leaf + 1);
        else t.root = -(leaf + 1);
        continue;
      }
      let parent = at;
      let parentSlot = slot;
      let a;
      let b;
      do {
        const made = t.newCell() + 1;
        if (parent) t.kids[4 * (parent - 1) + parentSlot] = made;
        else t.root = made;
        parent = made;
        const xm = (lx0 + lx1) / 2;
        const ym = (ly0 + ly1) / 2;
        if (x >= xm) lx0 = xm;
        else lx1 = xm;
        if (y >= ym) ly0 = ym;
        else ly1 = ym;
        a = ((y >= ym ? 1 : 0) << 1) | (x >= xm ? 1 : 0);
        b = ((oy >= ym ? 1 : 0) << 1) | (ox >= xm ? 1 : 0);
        parentSlot = a;
      } while (a === b);
      t.kids[4 * (parent - 1) + b] = node;
      t.kids[4 * (parent - 1) + a] = -(leaf + 1);
    }
  };
  return t;
}

//: d3.forceManyBody: one strength for every note (as the worker sets it).
function quadCharge() {
  let strength = -30;
  let distanceMax2 = Infinity;
  let theta2 = 0.81;
  let list = [];
  let random = Math.random;
  const t = flatTree();
  let xs = new Float64Array(0);
  let ys = new Float64Array(0);
  let cellValue = new Float64Array(64);
  let cellX = new Float64Array(64);
  let cellY = new Float64Array(64);
  let leafValue = new Float64Array(64);
  const stack = new Int32Array(4096);
  const stackBox = new Float64Array(4096 * 4);
  const jiggle = () => (random() - 0.5) * 1e-6;
  function accumulate() {
    const { kids, leafNote, leafNext } = t;
    if (leafValue.length < t.leaves) leafValue = new Float64Array(t.leafNote.length);
    if (cellValue.length < t.cells) {
      cellValue = new Float64Array(t.kids.length / 4);
      cellX = new Float64Array(cellValue.length);
      cellY = new Float64Array(cellValue.length);
    }
    for (let l = 0; l < t.leaves; l++) {
      let sum = 0;
      for (let at = l; at >= 0; at = leafNext[at]) sum += strength;
      leafValue[l] = sum;
    }
    // A cell is made after its parent, so the last made is summed first.
    for (let c = t.cells - 1; c >= 0; c--) {
      let sum = 0;
      let weight = 0;
      let sx = 0;
      let sy = 0;
      for (let k = 0; k < 4; k++) {
        const q = kids[4 * c + k];
        if (!q) continue;
        let value;
        let qx;
        let qy;
        if (q > 0) {
          value = cellValue[q - 1];
          qx = cellX[q - 1];
          qy = cellY[q - 1];
        } else {
          value = leafValue[-q - 1];
          qx = xs[leafNote[-q - 1]];
          qy = ys[leafNote[-q - 1]];
        }
        const w = Math.abs(value);
        if (w) {
          sum += value;
          weight += w;
          sx += w * qx;
          sy += w * qy;
        }
      }
      cellX[c] = sx / weight;
      cellY[c] = sy / weight;
      cellValue[c] = sum;
    }
  }
  function force(alpha) {
    const count = list.length;
    if (xs.length !== count) {
      xs = new Float64Array(count);
      ys = new Float64Array(count);
    }
    for (let i = 0; i < count; i++) {
      xs[i] = list[i].x;
      ys[i] = list[i].y;
    }
    t.build(xs, ys, count);
    if (!t.root) return;
    accumulate();
    const { kids, leafNote, leafNext } = t;
    const [bx0, by0, bx1, by1] = t.box;
    for (let i = 0; i < count; i++) {
      const node = list[i];
      const nx = xs[i];
      const ny = ys[i];
      stack[0] = t.root;
      stackBox[0] = bx0;
      stackBox[1] = by0;
      stackBox[2] = bx1;
      stackBox[3] = by1;
      let top = 1;
      while (top > 0) {
        top -= 1;
        const q = stack[top];
        const x0 = stackBox[top * 4];
        const y0 = stackBox[top * 4 + 1];
        const x1 = stackBox[top * 4 + 2];
        const y1 = stackBox[top * 4 + 3];
        const isCell = q > 0;
        let value;
        let qx;
        let qy;
        if (isCell) {
          value = cellValue[q - 1];
          qx = cellX[q - 1];
          qy = cellY[q - 1];
        } else {
          value = leafValue[-q - 1];
          qx = xs[leafNote[-q - 1]];
          qy = ys[leafNote[-q - 1]];
        }
        if (!value) continue;
        let x = qx - nx;
        let y = qy - ny;
        const w = x1 - x0;
        let l = x * x + y * y;
        if ((w * w) / theta2 < l) {
          if (l < distanceMax2) {
            if (x === 0) {
              x = jiggle();
              l += x * x;
            }
            if (y === 0) {
              y = jiggle();
              l += y * y;
            }
            if (l < 1) l = Math.sqrt(l);
            node.vx += (x * value * alpha) / l;
            node.vy += (y * value * alpha) / l;
          }
          continue;
        }
        if (isCell) {
          const xm = (x0 + x1) / 2;
          const ym = (y0 + y1) / 2;
          for (let k = 3; k >= 0; k--) {
            const child = kids[4 * (q - 1) + k];
            if (!child) continue;
            stack[top] = child;
            stackBox[top * 4] = k & 1 ? xm : x0;
            stackBox[top * 4 + 1] = k & 2 ? ym : y0;
            stackBox[top * 4 + 2] = k & 1 ? x1 : xm;
            stackBox[top * 4 + 3] = k & 2 ? y1 : ym;
            top += 1;
          }
          continue;
        }
        if (l >= distanceMax2) continue;
        let leaf = -q - 1;
        if (leafNote[leaf] !== i || leafNext[leaf] >= 0) {
          if (x === 0) {
            x = jiggle();
            l += x * x;
          }
          if (y === 0) {
            y = jiggle();
            l += y * y;
          }
          if (l < 1) l = Math.sqrt(l);
        }
        for (; leaf >= 0; leaf = leafNext[leaf]) {
          if (leafNote[leaf] === i) continue;
          const push = (strength * alpha) / l;
          node.vx += x * push;
          node.vy += y * push;
        }
      }
    }
  }
  force.initialize = (nodeList, rng) => {
    list = nodeList;
    random = rng;
  };
  force.strength = (value) => {
    if (value === undefined) return strength;
    strength = +value;
    return force;
  };
  force.distanceMax = (value) => {
    distanceMax2 = value * value;
    return force;
  };
  force.theta = (value) => {
    theta2 = value * value;
    return force;
  };
  return force;
}

//: d3.forceCollide (one iteration, strength 1): the radii are read once, when
//: the force is given its notes, as d3 does. A cell's `r` is its widest note.
function quadCollide(radius) {
  let list = [];
  let random = Math.random;
  let radii = new Float64Array(0);
  let xs = new Float64Array(0);
  let ys = new Float64Array(0);
  let cellR = new Float64Array(64);
  const t = flatTree();
  const stack = new Int32Array(4096);
  const stackBox = new Float64Array(4096 * 4);
  const jiggle = () => (random() - 0.5) * 1e-6;
  function force() {
    const count = list.length;
    // The tree is made at where each note is heading: d3 passes `x + vx`.
    for (let i = 0; i < count; i++) {
      xs[i] = list[i].x + list[i].vx;
      ys[i] = list[i].y + list[i].vy;
    }
    t.build(xs, ys, count);
    if (!t.root) return;
    const { kids, leafNote } = t;
    if (cellR.length < t.cells) cellR = new Float64Array(t.kids.length / 4);
    for (let c = t.cells - 1; c >= 0; c--) {
      let r = 0;
      for (let k = 0; k < 4; k++) {
        const q = kids[4 * c + k];
        if (!q) continue;
        const qr = q > 0 ? cellR[q - 1] : radii[leafNote[-q - 1]];
        if (qr > r) r = qr;
      }
      cellR[c] = r;
    }
    const [bx0, by0, bx1, by1] = t.box;
    for (let i = 0; i < count; i++) {
      const node = list[i];
      const ri = radii[i];
      const ri2 = ri * ri;
      // Read now, not at the build: the pushes of the notes before this one have moved it.
      const xi = node.x + node.vx;
      const yi = node.y + node.vy;
      stack[0] = t.root;
      stackBox[0] = bx0;
      stackBox[1] = by0;
      stackBox[2] = bx1;
      stackBox[3] = by1;
      let top = 1;
      while (top > 0) {
        top -= 1;
        const q = stack[top];
        const x0 = stackBox[top * 4];
        const y0 = stackBox[top * 4 + 1];
        const x1 = stackBox[top * 4 + 2];
        const y1 = stackBox[top * 4 + 3];
        if (q < 0) {
          // Only the head of a chain at one spot takes part, as in d3.
          const j = leafNote[-q - 1];
          if (j <= i) continue;
          const other = list[j];
          let rj = radii[j];
          const r = ri + rj;
          let x = xi - other.x - other.vx;
          let y = yi - other.y - other.vy;
          let l = x * x + y * y;
          if (l < r * r) {
            if (x === 0) {
              x = jiggle();
              l += x * x;
            }
            if (y === 0) {
              y = jiggle();
              l += y * y;
            }
            l = ((r - (l = Math.sqrt(l))) / l) * 1;
            rj *= rj;
            rj /= ri2 + rj;
            x *= l;
            node.vx += x * rj;
            y *= l;
            node.vy += y * rj;
            rj = 1 - rj;
            other.vx -= x * rj;
            other.vy -= y * rj;
          }
          continue;
        }
        const r = ri + cellR[q - 1];
        if (x0 > xi + r || x1 < xi - r || y0 > yi + r || y1 < yi - r) continue;
        const xm = (x0 + x1) / 2;
        const ym = (y0 + y1) / 2;
        for (let k = 3; k >= 0; k--) {
          const child = kids[4 * (q - 1) + k];
          if (!child) continue;
          stack[top] = child;
          stackBox[top * 4] = k & 1 ? xm : x0;
          stackBox[top * 4 + 1] = k & 2 ? ym : y0;
          stackBox[top * 4 + 2] = k & 1 ? x1 : xm;
          stackBox[top * 4 + 3] = k & 2 ? y1 : ym;
          top += 1;
        }
      }
    }
  }
  force.initialize = (nodeList, rng) => {
    list = nodeList;
    random = rng;
    radii = new Float64Array(list.length);
    xs = new Float64Array(list.length);
    ys = new Float64Array(list.length);
    for (let i = 0; i < list.length; i++) radii[i] = radius(list[i], i, list);
  };
  return force;
}

function tickOnce() {
  if (ramp.n) {
    ramp.i += 1;
    simulation.alpha(ramp.from + (ramp.to - ramp.from) * smoothstep(ramp.i / ramp.n));
    if (ramp.i >= ramp.n) ramp.n = 0;
  }
  if (!dragging && !still) {
    const cool = ramp.n ? 0 : smoothstep(1 - simulation.alpha() / DAMP_BAND);
    simulation.velocityDecay(VELOCITY_DECAY + (VELOCITY_DECAY_REST - VELOCITY_DECAY) * cool);
  }
  frameTick(() => simulation.tick());
}

//: The alphaTarget a drag raises the simulation to, and the plan's number.
//: High enough that the neighbourhood reorganises around where you put the
//: node, low enough that the rest of the map is not thrown into the air.
const DRAG_ALPHA = 0.3;
//: **A small pull heats a small part of the map** (INBOX 839, the owner:
//: "small adjustments and graph nodes being pulled in slightly are glitchy and
//: jittery, not smooth"). Raising the target to 0.3 the moment a node is
//: pressed reheated all 34 notes of a test map for an 8px nudge: every one
//: moved more than 2px, the busiest travelled 52px and a frame stepped 3.7px
//: (measured, graphjitter.js). The target now follows how far the node has
//: been carried from where it was pressed: `DRAG_ALPHA_MIN` for a nudge, the
//: full 0.3 once it is `DRAG_FULL_DISTANCE` world units away, eased between,
//: and the alpha only ever rises to it, so a release still decays.
const DRAG_ALPHA_MIN = 0.04;
const DRAG_FULL_DISTANCE = 90;
//: **A dragged note's own neighbours follow it** (graph100-1011, "neighbours
//: barely follow a drag": 20 to 50 of the 340 units the note in hand moved,
//: because each neighbour's pull toward its category outweighed one link). For
//: the length of a drag the notes it links to keep this share of their pull
//: home and are off the tether, and a soft elastic (`carryForce`) draws each
//: toward where it stood relative to the held note; on release both are gone
//: and the layout settles them as before. Measured on the real worker (200
//: notes in 7 categories, six notes of 4 to 6 links dragged 340 units and held
//: 90 ticks): neighbours moved 102 of 340 before, 208 after; 156 against 81
//: once settled after the drop. In the app (graphdrag1018.js, 200 notes, a
//: 308 unit drag held 1.5 s): 0.28 of the distance before, 0.48 after; 0.28
//: against 0.40 once settled (tests/test_graph_neighbours_follow.py).
const FOLLOW_PULL = 0.25;
const CARRY = 0.2;
const carry = { node: null, followers: [] };
function markFollowers(node, on) {
  carry.node = on ? node : null;
  carry.followers = [];
  const links = simulation && simulation.force("link") ? simulation.force("link").links() : [];
  for (const link of links) {
    const other = link.source === node ? link.target : link.target === node ? link.source : null;
    if (!other || typeof other !== "object") continue;
    other.following = on;
    //: Let go, the leash comes back over `TETHER_EASE_TICKS`, not in one tick.
    if (!on) other.tetherEase = 0;
    if (on && other.fx == null) carry.followers.push({ node: other, dx: other.x - node.x, dy: other.y - node.y });
  }
}
//: The links alone leave a neighbour behind (40% of the carry at 90 ticks), so
//: while a note is held each follower is also drawn toward where it stood
//: relative to it, a soft elastic, not a rigid carry: the links and the charge
//: still shape the neighbourhood around it.
function carryForce(alpha) {
  const held = carry.node;
  if (!held) return;
  const hx = held.fx != null ? held.fx : held.x;
  const hy = held.fy != null ? held.fy : held.y;
  for (const f of carry.followers) {
    if (f.node.fx != null) continue;
    f.node.vx += (hx + f.dx - f.node.x) * CARRY * alpha;
    f.node.vy += (hy + f.dy - f.node.y) * CARRY * alpha;
  }
}
carryForce.initialize = () => {};
//: **A small drag is a local nudge** (INBOX 1517, the owner: "the more I
//: slightly move nodes on the graph, all of it really starts to bunch up and
//: get closer together until they are all really close"). A drag reheats the
//: whole simulation, and a map the untangle passes arranged is not the force
//: layout's own resting shape, so every nudge let all of it relax toward that
//: shape a little: ten 8 unit drags changed the layout's size by 7% at 40 notes
//: and the notes 150+ units away from the held one moved 3.8px a drag (a
//: control with no drag moved nothing; tests/test_graph_drag_local_1517.py).
//: So every note but the held one is held where it stood until the map
//: rests, by a share of `1 - smoothstep(reach / DRAG_FULL_DISTANCE)`
//: (`nudge.w`): whole for a nudge, none once the note has been carried a real
//: distance, so a deliberate move still reorganises the map around it. The
//: notes it links to are let go on release, to ease round the drop (the page
//: freezes all the others while the pointer is down, `gcDragBegin`), and a
//: held note the moving one runs into is let go to the collision. Held
//: neighbours, not carried ones: carried along, a nudge's neighbourhood
//: stretched its links to the rest (ten 8 unit drags at 40 notes, mean link
//: 1.004 to 1.018 by the layout, against 0.995 to 0.997 held).
//:
//: **A release that moved nothing leaves the map as it was** (INBOX 1531, a
//: CI finding: with Tidy spacing off, ten releases with no movement shortened
//: a 40-note map's links 3.4%, and two links of free neighbourhood shortened
//: them 3.6% for ten 8 unit drags). A drag whose note never went
//: `NUDGE_STILL` world units from where it was taken puts every note back
//: where the drag found it (`nudge.xs`), with no heat and no tick after; and a
//: release leaves only the heat the drag's reach earns (`nudgeHeat`), so a
//: nudge settles where it was let go.
const NUDGE_STILL = 0.5;
const nudge = { held: [], movers: [], w: 0, reach: 0, xs: null, ys: null };
function nudgeStart(node, joining) {
  const links = simulation && simulation.force("link") ? simulation.force("link").links() : [];
  const near = new Set([node]);
  for (const link of links) {
    if (link.source === node && typeof link.target === "object") near.add(link.target);
    else if (link.target === node && typeof link.source === "object") near.add(link.source);
  }
  //: A selection moved together sends a start for each note: one drag, one
  //: snapshot, and none of the moved notes held back.
  if (joining && nudge.xs && nudge.xs.length === nodes.length) {
    nudge.held = nudge.held.filter((f) => f.node !== node);
    for (const f of nudge.held) if (near.has(f.node)) f.linked = true;
    nudge.movers.push(node);
    return;
  }
  nudge.reach = 0;
  nudge.w = 1;
  nudge.xs = Float64Array.from(nodes, (n) => n.x);
  nudge.ys = Float64Array.from(nodes, (n) => n.y);
  nudge.held = [];
  nudge.movers = [node];
  for (const other of nodes) {
    if (other === node || other.fx != null || !Number.isFinite(other.x)) continue;
    nudge.held.push({ node: other, x: other.x, y: other.y, linked: near.has(other) });
  }
}
//: Every note back where the drag found it, at rest. A note the reader holds
//: (a pin, or a carried note not yet let go) keeps its own place.
function nudgeRestore(released) {
  if (!nudge.xs || nudge.xs.length !== nodes.length) return;
  nodes.forEach((n, i) => {
    if (n.fx != null && n !== released) return;
    n.x = nudge.xs[i];
    n.y = nudge.ys[i];
    n.vx = 0;
    n.vy = 0;
  });
}
function nudgeReach(distance) {
  nudge.reach = Math.max(nudge.reach, distance);
  const t = Math.min(1, nudge.reach / DRAG_FULL_DISTANCE);
  nudge.w = 1 - t * t * (3 - 2 * t);
}
//: A held note stands still, but the forces that act at no heat (the tether)
//: keep adding to its velocity under the hold: let go, that stored velocity
//: was a single-tick step (LEDGER L8). It leaves still, with the leash eased in.
function nudgeLetGo(list) {
  for (const f of list) {
    f.node.vx = 0;
    f.node.vy = 0;
    f.node.tetherEase = 0;
  }
}
function nudgeEnd() {
  nudgeLetGo(nudge.held);
  nudge.held = [];
  nudge.movers = [];
  nudge.w = 0;
  nudge.xs = null;
  nudge.ys = null;
}
//: The share of `RELEASE_ALPHA` a release leaves: what the hold gave up. From
//: the reach, which outlives the hold: a carried note let go after the map
//: rested still gets its own drag's share.
function nudgeHeat() {
  const t = Math.min(1, nudge.reach / DRAG_FULL_DISTANCE);
  return t * t * (3 - 2 * t);
}
//: A held note within collision reach of a moving one (the note in hand, or
//: one carried with it in a selection) is let go: held, the two would stay
//: overlapped.
function nudgeBumped(n) {
  const r = collideRadius(n);
  for (const m of nudge.movers) {
    if (m !== n && Math.hypot(n.x - m.x, n.y - m.y) < r + collideRadius(m)) return true;
  }
  return false;
}
function nudgeForce() {
  const w = nudge.w;
  if (!w) return;
  const keep = 1 - w;
  let bumped = false;
  for (const f of nudge.held) {
    const n = f.node;
    if (n.fx != null) continue;
    if (nudgeBumped(n)) {
      f.free = bumped = true;
      continue;
    }
    n.x = f.x + (n.x - f.x) * keep;
    n.y = f.y + (n.y - f.y) * keep;
    n.vx *= keep;
    n.vy *= keep;
  }
  if (bumped) nudge.held = nudge.held.filter((f) => !f.free);
}
nudgeForce.initialize = () => {};
let dragOrigin = null;
function dragHeat(x, y) {
  if (!dragOrigin) return DRAG_ALPHA;
  const t = Math.min(1, Math.hypot(x - dragOrigin.x, y - dragOrigin.y) / DRAG_FULL_DISTANCE);
  return DRAG_ALPHA_MIN + (DRAG_ALPHA - DRAG_ALPHA_MIN) * t * t * (3 - 2 * t);
}
//: **A fresh layout is warmed before it is shown** (INBOX 738, the owner:
//: "the graph always loads in really zoomed in before it rights itself with
//: the fitted zoom"). The notes start on a small spiral and spread over a few
//: hundred ticks; the first fit framed the spiral (k 2.5, the clamp) and the
//: camera then pulled back to k 0.79 as the map spread. Asked for by `init`
//: (`warm`, only while the canvas is still hidden for its first fit), the
//: worker steps without posting until the layout is at rest and untangled
//: (`pending`, `introInto`) or the budget is spent, so the first frame anyone
//: sees is framed on the settled shape. A small or middling notebook is
//: there inside the budget; a big one spends it and eases out the rest of
//: the way, as before. `WARM_ALPHA` (the main thread's own 0.08) is where a
//: live layout's cooling starts to take several ticks a frame (`loop`).
const WARM_MS = 1200;
const WARM_ALPHA = 0.08;
//: **A map with no untangling to come is shown once it stands, not once the budget is gone** (L-general-4808). At 2,203
//: notes the budget bought 101 steps, and from the 60th (heat 0.06) the map is within 3% by 10% of the size it rests at, its
//: median note 1% of the width from its place: the rest is the last drift, which the live loop shows moving.
const WARM_SHOWN_ALPHA = 0.06;
//: **The warm-up is then shown, not skipped** (INBOX 775, the owner: "I
//: prefered the force and movement how the graph used to be, theres no
//: movement to it now" and "when the graph readjusts it just appears
//: there"). Warming out of sight fixed the zoomed-in first frames and took
//: the motion with it: measured on 34 notes, a node travelled 26 px on
//: screen after the reveal, all of it the last drift. With `intro` (the main
//: thread asks for it unless the reader wants less motion) the warm-up's
//: own ticks are kept and played back, one a frame as the live layout
//: steps (the owner, round 2: "look at how the movement is in main"; main's
//: live settle and this playback have the same physics at the same pace),
//: once the camera is framed on where they end (`frame`, posted first).
const INTRO_FRAME_MS = 16;
//: The first frame is held this many frames while the canvas fades in, so
//: the start of the movement is seen rather than spent behind the fade.
const INTRO_HOLD = 8;
//: Positions kept for the playback, in floats: past this a big map's
//: warm-up is not recorded (it spends its budget in a few ticks anyway,
//: and the live layout is what moves).
const INTRO_MAX_FLOATS = 2000000;
const intro = { frames: [], alphas: [], shown: null };

//: **The settled map is the last frame, and the playback flows into it**
//: (the owner, 2026-10-27: "the opening of the graph is very very not
//: plesant to look at all the adjusting and it is very ridgid and
//: mechanical. I want it to be smooth and flowy"). The warm-up now goes all
//: the way: cooled to rest, untangled and cleaned (`settleUntangled`, run in
//: slices by `pending`) before the first post, inside `WARM_MS`. The
//: playback then starts near that map,
//: a little drawn in about its middle (`BLOOM`) behind the fade, or from
//: where the notes stood on a map already showing, and lets the forces move
//: it, one tick a frame, while each frame is drawn toward the settled map by
//: a smoothstep (`frame = physics + (settled - physics) * s`): the forces'
//: own motion at the start, exactly the settled map, at rest, at the end.
//: Nothing ticks after it. A map too big to settle in the budget is shown
//: where the budget left it and cools live, as before.
const BLOOM = 0.9;
const BLOOM_ALPHA = 0.1;
const BLOOM_FRAMES = 60;
//: From where the notes stood (a relayout of a map on screen): more heat and
//: longer, since the way can be the width of the map.
const RESTART_ALPHA = 0.3;
const RESTART_FRAMES = 90;

//: The playback into the settled map the notes now stand on, from where they
//: stood (`startX`, `startY`) or, behind the fade, from the settled map drawn in.
function introInto(startX, startY, record, bloom) {
  intro.frames = [];
  intro.alphas = [];
  const count = bloom ? BLOOM_FRAMES : RESTART_FRAMES;
  if (!record || nodes.length * 2 * (count + INTRO_HOLD) > INTRO_MAX_FLOATS) return;
  const endX = nodes.map((n) => n.x);
  const endY = nodes.map((n) => n.y);
  let cx = 0;
  let cy = 0;
  for (const node of nodes) {
    cx += node.x / nodes.length;
    cy += node.y / nodes.length;
  }
  nodes.forEach((node, i) => {
    if (node.fx != null) return;
    node.x = bloom ? cx + (endX[i] - cx) * BLOOM : startX[i];
    node.y = bloom ? cy + (endY[i] - cy) * BLOOM : startY[i];
  });
  simulation.alpha(bloom ? BLOOM_ALPHA : RESTART_ALPHA);
  // The forces' own path, one tick per frame of playback.
  const path = [];
  const heat = [];
  for (let t = 0; t <= count; t++) {
    path.push(Float32Array.from(nodes.flatMap((n) => [n.x, n.y])));
    heat.push(simulation.alpha());
    simulation.tick();
    clampToWorld();
  }
  //: Walked at an eased pace (`smoothstep` of the time, so the first frames
  //: leave rest slowly: one tick a frame from the start was a 12 px step out
  //: of the hold, 36 notes) and drawn toward the settled map by the same
  //: curve, so the last frames come to rest on it.
  const frames = [];
  const alphas = [];
  for (let f = 0; f <= count; f++) {
    const u = f / count;
    const s = smoothstep(u);
    const at = count * s;
    const k = Math.min(count - 1, Math.floor(at));
    const w = at - k;
    const p = path[k];
    const q = path[k + 1];
    const frame = new Float32Array(nodes.length * 2);
    for (let i = 0; i < frame.length; i++) {
      const x = p[i] + (q[i] - p[i]) * w;
      const end = i % 2 ? endY[(i - 1) / 2] : endX[i / 2];
      frame[i] = x + (end - x) * s;
    }
    frames.push(frame);
    alphas.push(heat[k]);
  }
  nodes.forEach((node, i) => {
    node.x = endX[i];
    node.y = endY[i];
    node.vx = 0;
    node.vy = 0;
  });
  simulation.alpha(0);
  // Framed on where it ends, drawn from where it starts.
  self.postMessage({ type: "frame", epoch, positions: Float32Array.from(endX.flatMap((x, i) => [x, endY[i]])), start: frames[0].slice() });
  for (let i = 0; i < INTRO_HOLD; i++) {
    intro.frames.push(frames[0].slice());
    intro.alphas.push(alphas[0]);
  }
  intro.frames.push(...frames);
  intro.alphas.push(...alphas);
}

//: One frame of the playback. While the main thread is behind, the frame is
//: kept for the next turn rather than dropped.
function introStep() {
  if (inFlight > MAX_IN_FLIGHT) return;
  const frame = intro.frames.shift();
  const alpha = intro.alphas.shift();
  intro.shown = frame.slice();
  inFlight += 1;
  self.postMessage({ type: "tick", epoch, positions: frame, alpha, ticks, tickMs, running: true, intro: true }, [frame.buffer]);
}

//: A playback stopped part way leaves the notes where it showed them, so a
//: drag starts from the map on screen, not from the settled one under it.
function introCancel() {
  if (intro.frames.length && intro.shown && intro.shown.length === nodes.length * 2) {
    untangle.holding = false;
    nodes.forEach((node, i) => {
      if (node.fx != null) return;
      node.x = intro.shown[i * 2];
      node.y = intro.shown[i * 2 + 1];
    });
  }
  intro.frames = [];
  intro.alphas = [];
  intro.shown = null;
}
//: Collide radius = the node's drawn radius + this. The SVG renderer used
//: +24, which on a 2,000-note map is a collision field an order of magnitude
//: wider than the node and pushes the layout into a lattice against its own
//: world walls. Six is "labels do not sit on top of each other".
//:
//: **Twelve on a notebook of up to 100 notes, easing to six by 300** (INBOX 443
//: (1), "uneven spacing"). Measured on the 60-note fixture
//: (`scratchpad/ui-sweeps/graphlook.js`), the spread of each linked dot's gap
//: to its nearest neighbour (coefficient of variation) fell with the pad:
//: 0.44 at 6, 0.40 at 12, 0.32 at 16, while crossings rose 18, 21, 24. Twelve
//: is the knee. The pad shrinks with the count because the collision field is
//: what a big map spends its span on (the +24 above): six is the number that
//: was measured for the 300 to 2,000 note fixtures (a 300-note fixture with
//: links that ignore categories drew 8,188 crossings with the pad at nine and
//: the rest of this pass in, against 6,414 before, so the easing now ends at 300).
const COLLIDE_PAD_MAX = 12;
const COLLIDE_PAD_MIN = 6;
let COLLIDE_PAD = COLLIDE_PAD_MAX;
function collidePadFor(count) {
  const n = Math.max(1, Number(count) || 1);
  if (n <= 100) return COLLIDE_PAD_MAX;
  if (n >= 300) return COLLIDE_PAD_MIN;
  return COLLIDE_PAD_MAX - ((COLLIDE_PAD_MAX - COLLIDE_PAD_MIN) * Math.log2(n / 100)) / Math.log2(3);
}
//: The collision force's radius: at least a radius of air each side (INBOX
//: 693, "minimum node gap of about 2 node radii").
function collideRadius(node) {
  return Math.max((node.r || 8) + COLLIDE_PAD, 2 * (node.r || 8));
}
// The rest of the simulation loads here, in the order it ran when this was one file
// (a classic worker has one global scope, so the pieces share every name):
importScripts("/js/graph-forces-worker.js");
importScripts("/js/graph-clearance-worker.js");
importScripts("/js/graph-arrange-worker.js");
importScripts("/js/graph-untangle-worker.js");
importScripts("/js/graph-untangle-more-worker.js");


//: **One motion to the settled map, every note together** (the same report:
//: "I want it to be smooth and flowy"). A layout untangled at rest, after a
//: change of settings, a reshuffle or a big map's live settle, moves from
//: where it stands to where `settleUntangled` put it along one smoothstep:
//: from rest, to rest, no first frame that jumps and no last one that snaps.
//: 45 frames is 0.75 s; a swap of 100 px peaks at 3.3 px a frame.
const SETTLE_GLIDE_FRAMES = 45;
const settleGlide = { left: 0, sx: null, sy: null };

function settleGlideFrom(startX, startY) {
  let moved = 0;
  nodes.forEach((node, i) => {
    if (node.x === startX[i] && node.y === startY[i]) return;
    moved += 1;
    node.tx = node.x;
    node.ty = node.y;
  });
  if (!moved) return 0;
  settleGlide.sx = Float64Array.from(startX);
  settleGlide.sy = Float64Array.from(startY);
  settleGlide.left = SETTLE_GLIDE_FRAMES;
  settleGlideStep();
  return moved;
}

function smoothstep(u) {
  return u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u);
}

function settleGlideStep() {
  settleGlide.left -= 1;
  const e = smoothstep(1 - settleGlide.left / SETTLE_GLIDE_FRAMES);
  nodes.forEach((node, i) => {
    if (node.tx === undefined) return;
    node.x = settleGlide.sx[i] + (node.tx - settleGlide.sx[i]) * e;
    node.y = settleGlide.sy[i] + (node.ty - settleGlide.sy[i]) * e;
    if (settleGlide.left === 0) {
      node.tx = undefined;
      node.ty = undefined;
    }
  });
}

//: Stopped where it is: a drag or new settings act on the map on screen.
function settleGlideCancel() {
  if (!settleGlide.left) return;
  settleGlide.left = 0;
  for (const node of nodes) {
    node.tx = undefined;
    node.ty = undefined;
  }
}

//: **The settle out of sight runs in slices** (`PENDING_SLICE_MS` a turn),
//: so the worker still hears a drag or new settings while it works, and
//: nothing is posted until it is done: the screen keeps what it showed (the
//: map at rest, or nothing behind the first fade). Nobody watches it cool,
//: so it cools faster than a live layout (`PENDING_TICKS` from full heat to
//: rest, d3's formula, against about 300 live, where the slow decay is what
//: makes the motion look alive). Done, it hands over: the opening's playback
//: (`introInto`) or the one glide (`settleGlideFrom`). An opening that has
//: not settled by `WARM_MS` is shown at rest and the rest glided to later;
//: no pass begins after `PENDING_MAX_MS` less the cleanup's time, and one
//: still cooling at `PENDING_CUT_MS` is shown as it is (less motion waits
//: for the settled map, to `PENDING_STILL_MS` and `PENDING_STILL_CUT_MS`).
const PENDING_SLICE_MS = 30;
const PENDING_TICKS = 150;
const PENDING_MAX_MS = 4000;
const PENDING_CUT_MS = 6000;
const PENDING_STILL_MS = 2400;
const PENDING_STILL_CUT_MS = 3000;
const pending = { on: false, open: false, record: false, bloom: false, from: 0, sx: null, sy: null, snapX: null, snapY: null, alpha: 0, untangle: null };

//: The last map that was whole: between slices and never mid-pass, where
//: notes stand on trial places. Where a pass or cleanup that is given up
//: (`pendingAbandon`) puts the notes back.
function pendingSnap() {
  if (untangle.run || untangle.tidy) return;
  nodes.forEach((node, i) => {
    pending.snapX[i] = node.x;
    pending.snapY[i] = node.y;
  });
}

function pendingAbandon() {
  if (!untangle.run && !untangle.tidy) return;
  untangle.run = null;
  untangle.tidy = null;
  nodes.forEach((node, i) => {
    node.tx = undefined;
    node.ty = undefined;
    if (node.fx != null) return;
    node.x = pending.snapX[i];
    node.y = pending.snapY[i];
  });
}

function pendingStart(open, record, bloom) {
  pending.on = true;
  pending.open = open;
  pending.record = record;
  pending.bloom = bloom;
  pending.from = Date.now();
  pending.sx = nodes.map((n) => n.x);
  pending.sy = nodes.map((n) => n.y);
  pending.snapX = Float64Array.from(pending.sx);
  pending.snapY = Float64Array.from(pending.sy);
  pending.alpha = simulation.alpha();
  pending.untangle = { done: untangle.done, passes: untangle.passes, cleaned: untangle.cleaned };
  simulation.alphaDecay(1 - Math.pow(0.001, 1 / PENDING_TICKS));
  if (ramp.n) simulation.alpha(ramp.to);
  ramp.n = 0;
  simulation.velocityDecay(VELOCITY_DECAY);
}

function pendingEnd() {
  pending.on = false;
  simulation.alphaDecay(alphaDecayFor(nodes.length));
}

//: Called off by a message: the notes go back to where the screen shows
//: them, at the heat they had, and the passes are owed again.
function pendingCancel() {
  if (!pending.on) return;
  pendingEnd();
  untangle.run = null;
  untangle.tidy = null;
  nodes.forEach((node, i) => {
    node.tx = undefined;
    node.ty = undefined;
    if (node.fx != null) return;
    node.x = pending.sx[i];
    node.y = pending.sy[i];
    node.vx = 0;
    node.vy = 0;
  });
  simulation.alpha(pending.alpha);
  Object.assign(untangle, pending.untangle);
  untangle.holding = false;
}

function pendingStep() {
  //: Less motion waits for the settled map (`cap`) instead of a paint at
  //: `WARM_MS` followed by a glide: one frame, a little later at 300 notes.
  //: Its own cap is shorter: the canvas shows itself at 4 s whatever happens
  //: (`gcStartWorker`), which would show the spiral and then the map.
  const still = pending.open && !pending.record;
  const deadline = pending.open && !still ? pending.from + WARM_MS : 0;
  const cap = pending.from + (still ? PENDING_STILL_MS : PENDING_MAX_MS);
  const done = settleUntangled(Date.now() + PENDING_SLICE_MS, deadline, cap);
  if (done === true) {
    pendingEnd();
    frameStretch();
    if (pending.open) introInto(pending.sx, pending.sy, pending.record, pending.bloom);
    else settleGlideFrom(pending.sx, pending.sy);
    return;
  }
  pendingSnap();
  const spent = Date.now() - pending.from;
  const whole = !untangle.run && !untangle.tidy;
  //: Cooled but not untangled by the budget; shown once the pass in hand is done (it ran whole before).
  const stands = pending.open && !still && nodes.length > UNTANGLE_PASS_NOTES && simulation.alpha() < WARM_SHOWN_ALPHA;
  const late = pending.open && !still && (done === "late" || (spent > WARM_MS && untangle.passes > 0));
  if (late && whole) {
    // Cooled but not untangled by the budget (300 notes): shown as it
    // stands, the rest worked out of sight and glided to (`settleGlideFrom`).
    pending.open = false;
    pending.sx = nodes.map((n) => n.x);
    pending.sy = nodes.map((n) => n.y);
    pending.snapX = Float64Array.from(pending.sx);
    pending.snapY = Float64Array.from(pending.sy);
    pending.alpha = simulation.alpha();
    pending.untangle = { done: untangle.done, passes: untangle.passes, cleaned: untangle.cleaned };
    post(false);
  } else if (!late && pending.open && (stands || spent > (still ? PENDING_STILL_CUT_MS : WARM_MS))) {
    // Too big to cool out of sight: shown as it is, the rest cooled live.
    pendingAbandon();
    pendingEnd();
    untangle.holding = false;
    post(false);
  } else if (!pending.open && spent > PENDING_CUT_MS) {
    // Still cooling well past the cap (thousands of notes): what the passes
    // moved lands, the rest is given up, one glide.
    pendingAbandon();
    pendingEnd();
    untangle.done = true;
    untangle.passes = UNTANGLE_PASSES;
    untangle.cleaned = true;
    untangle.holding = false;
    landTargets();
    frameStretch();
    settleGlideFrom(pending.sx, pending.sy);
  }
}

function clampToWorld() {
  if (!world) return;
  for (const node of nodes) {
    const pad = (node.r || 8) + 12;
    node.x = Math.max(world.left + pad, Math.min(world.right - pad, node.x));
    node.y = Math.max(world.top + pad, Math.min(world.bottom - pad, node.y));
  }
}

function post(final, xs = null, ys = null) {
  if (inFlight > MAX_IN_FLIGHT && !final) return;
  const wanted = nodes.length * 2;
  let buffer = pool.pop();
  if (!buffer || buffer.length !== wanted) buffer = new Float32Array(wanted);
  for (let i = 0; i < nodes.length; i++) {
    buffer[i * 2] = xs ? xs[i] : nodes[i].x;
    buffer[i * 2 + 1] = ys ? ys[i] : nodes[i].y;
  }
  inFlight += 1;
  self.postMessage(
    {
      type: "tick",
      epoch,
      positions: buffer,
      //: The heat it is climbing to while it climbs: a layout in its first ticks
      //: is hot, not cooling (the page throttles draws and waits to fit by this).
      alpha: simulation ? (ramp.n ? ramp.to : simulation.alpha()) : 0,
      // How many times the simulation has stepped since `init`. Posted because
      // a frame the main thread paints and a step the worker takes are no
      // longer the same event, and a slow layout could otherwise be either
      // "the simulation is crawling" or "the paint is dropping frames" with no
      // way to tell which from the outside. It is one integer per frame.
      ticks,
      tickMs,
      running: !final,
    },
    [buffer.buffer]
  );
}

const LIVE_STEP_MS = 8;
const LIVE_MAX_STEPS = 4;

function stopLoop() {
  if (timer !== null) {
    clearTimeout(timer);
    timer = null;
  }
}

//: One tick per frame, self-scheduled. A dedicated worker has no
//: `requestAnimationFrame` (that lives on the window and, for a worker, only
//: inside an OffscreenCanvas context), so the 60 Hz cadence the plan asks for
//: is a timeout that subtracts the time the tick itself took.
function loop() {
  timer = null;
  if (!simulation) return;
  if (pending.on) {
    pendingStep();
    timer = setTimeout(loop, pending.on ? 0 : 16);
    return;
  }
  if (intro.frames.length) {
    introStep();
    timer = setTimeout(loop, INTRO_FRAME_MS);
    return;
  }
  if (shuffle.left > 0) {
    shuffleStep();
    clampToWorld();
    post(false);
    timer = setTimeout(loop, 16 * (perf ? 2 : 1));
    return;
  }
  if (settleGlide.left > 0) {
    settleGlideStep();
    post(false);
    timer = setTimeout(loop, 16 * (perf ? 2 : 1));
    return;
  }
  //: Untangled and cleaned is the last thing (`settleUntangled`): the map
  //: ends where it put the notes, with no tick after.
  if (untangle.holding) {
    untangle.holding = false;
    post(true);
    self.postMessage({ type: "end", alpha: simulation.alpha(), epoch });
    return;
  }
  const started = Date.now();
  //: **A cheap tick is not one a frame** (INBOX 1400: the map took 4.5 to
  //: 5.8 s to come to rest, `gm.js`). Once nothing is held, ticks that cost
  //: little run together up to `LIVE_STEP_MS` a frame, so the last of the
  //: cooling, motion too small to follow, takes a few frames, not a few
  //: hundred. Only the cooling of a new layout (an init, a reshuffle, new
  //: settings: the runs `untangle` waits on); a drag and the ease after a
  //: drop keep one tick a frame, their pace is the pointer's.
  const quick = !dragging && untangleOwed() && simulation.alpha() < WARM_ALPHA;
  //: Ticks a frame grow with the cooling along a smoothstep (1 at `WARM_ALPHA`),
  //: not from one to forty at once: a speed-up that starts as a lurch is what
  //: the end of a settle looked like (INBOX 1513).
  const cap = ramp.n ? 1 : 1 + Math.round((LIVE_MAX_STEPS - 1) * smoothstep(1 - simulation.alpha() / WARM_ALPHA));
  let steps = 0;
  do {
    tickOnce();
    ticks += 1;
    steps += 1;
  } while (quick && steps < cap && Date.now() - started < LIVE_STEP_MS && simulation.alpha() >= simulation.alphaMin());
  const cost = Date.now() - started;
  tickMs = ticks === steps ? cost / steps : tickMs * 0.9 + (cost / steps) * 0.1;
  clampToWorld();
  const overBudget = !dragging && Date.now() - settleFrom > SETTLE_BUDGET_MS;
  const calmed = !dragging && calmPass(nodes, simulation.alpha(), ramp.n > 0 || shuffle.left > 0);
  const settled = !dragging && (simulation.alpha() < simulation.alphaMin() || overBudget) || calmed;
  //: At rest and not yet untangled: the passes, their relax and the cleanup
  //: run out of sight (`pending`) and the map moves to the result in one glide.
  if (settled && !dragging && untangleOwed()) {
    post(false);
    pendingStart(false, false, false);
    timer = setTimeout(loop, 0);
    return;
  }
  if (settled) {
    nudgeEnd();
    post(true);
    self.postMessage({ type: "end", alpha: simulation.alpha(), epoch });
    return;
  }
  post(false);
  // **The worker yields as much time as it took, and this is the measurement
  // that made the whole feature work.**
  //
  // The obvious loop is "tick, then sleep whatever is left of the 16 ms
  // frame". On a notebook where a tick costs less than a frame that is right.
  // On the 2,000-note fixture a tick costs 74 ms, so there is never anything
  // left, the loop re-enters immediately, and the worker holds its thread flat
  // out for as long as the layout is hot. Measured in Chromium: an *idle*
  // 2,000-note map (nothing being dragged, the simulation merely still
  // cooling) ran the page at 2.5 fps with the main thread only 13% busy, 
  // the renderer simply could not get scheduled. The same map once the
  // simulation stopped ran at 58.7 fps with 9 ms frames. So the simulation
  // was not competing with the paint for the main thread any more; it was
  // competing with it for the CPU, which moving it to a worker does nothing
  // about on its own.
  //
  // A duty cycle fixes it: yield roughly as long as the tick took, so the
  // simulation gets about half a core and the renderer gets the other half.
  // On a machine where a tick is cheap this changes nothing (the `16 - cost`
  // branch wins). On a big notebook it halves how fast the layout converges
  // and hands back a map you can actually drag while it does, which is the
  // right trade during a drag, because the thing being looked at is the
  // pointer, not the convergence.
  //
  // The share is stricter while a drag is in flight. Then the frame the person
  // is actually watching is the one following their pointer, and a
  // neighbourhood that reorganises at 10 Hz under a pointer that tracks at
  // 60 Hz looks right; the reverse does not.
  timer = setTimeout(loop, loopYield(cost));
}

//: **Audit 1029 row 35: the duty cycle only where it is needed.** The half
//: core above was measured when the canvas drew every frame between ticks; it
//: now draws a costly map once a tick (`gcTickSnaps`, graph-canvas.js), and
//: 2,000 notes at half a core took 28.7 s to come to rest. So a costly tick
//: is followed by a short turn (`LOOP_YIELD_MS`, long enough to hear a drag),
//: except during a drag and in performance mode, which settings.js turns on
//: by itself at two cores or fewer: those keep the duty cycle.
const LOOP_YIELD_MS = 8;
function loopYield(cost) {
  // Performance mode: the yield doubles, so the simulation takes at most a
  // quarter of a core and a small laptop keeps its frames for the paint.
  const rest = perf ? 2 : 1;
  if (cost < 12) return Math.max(4, 16 - cost) * rest;
  if (!dragging && !perf) return LOOP_YIELD_MS;
  return Math.min(120, cost * (dragging ? 2 : 1)) * rest;
}

//: **A layout ends when its motion stops, not when its alpha does** (INBOX
//: 1519: draws and ticks for seconds after the notes had stopped moving
//: anywhere the eye can tell). The cooling to `alphaMin` is a fixed 300
//: ticks and the last third of them move the median note 0.35 world units a
//: post (500 notes, measured), so on a big map the tail is seconds of ticks
//: and frames for nothing. A pass is calm when at most a tenth of the notes
//: moved more than `STILL_STEP` world units since the pass before (about half
//: a pixel at the fit's usual scale; the first ten notes are never the
//: ignored ones, so a note being eased into place keeps its map moving);
//: `STILL_PASSES` calm passes in a row,
//: with the heat already low and not climbing, end the layout as the floor
//: would have. A drag, a ramp or a pass with real motion starts the count
//: again. The first pass only records where the notes are.
const STILL_STEP = 1;
const STILL_SHARE = 0.1;
const STILL_SMALL = 10;
const STILL_PASSES = 3;
const STILL_ALPHA = 0.006;
const calm = { n: 0, xs: null, ys: null };
function calmPass(nodeList, alpha, hot) {
  const count = nodeList.length;
  const first = !calm.xs || calm.xs.length !== count;
  if (first) {
    calm.xs = new Float32Array(count);
    calm.ys = new Float32Array(count);
  }
  let moved = 0;
  for (let i = 0; i < count; i++) {
    const node = nodeList[i];
    if (!first && Math.abs(node.x - calm.xs[i]) + Math.abs(node.y - calm.ys[i]) > STILL_STEP) moved++;
    calm.xs[i] = node.x;
    calm.ys[i] = node.y;
  }
  const quiet = !first && !hot && alpha < STILL_ALPHA && moved <= Math.max(0, Math.floor((count - STILL_SMALL) * STILL_SHARE));
  calm.n = quiet ? calm.n + 1 : 0;
  return calm.n >= STILL_PASSES;
}

//: Every message that moves the layout comes through here, so this is where
//: the settle budget starts again.
function run() {
  calm.n = 0;
  settleFrom = Date.now();
  if (timer === null && simulation) timer = setTimeout(loop, 0);
}

//: Anything the person does stops the playback where it is: a drag, a pin,
//: a reshuffle act on the live layout, from where the notes are on screen.
//: The settle glide stops the same way, and the hold with it: the message
//: moves the map again.
const INTRO_KEEPS = new Set(["recycle", "init"]);

self.onmessage = (event) => {
  const message = event.data || {};
  if (!INTRO_KEEPS.has(message.type)) {
    introCancel();
    settleGlideCancel();
    pendingCancel();
    untangle.holding = false;
  }
  switch (message.type) {
    case "init": {
      stopLoop();
      dragging = false;
      carry.node = null;
      carry.followers = [];
      nudgeEnd();
      perf = message.perf === true;
      still = message.still === true;
      ramp.n = 0;
      epoch = message.epoch || 0;
      ticks = 0;
      inFlight = 0;
      pool.length = 0;
      nodes = (message.nodes || []).map((n) => ({
        id: n.id,
        x: Number.isFinite(n.x) ? n.x : undefined,
        y: Number.isFinite(n.y) ? n.y : undefined,
        vx: 0,
        vy: 0,
        fx: n.fx == null ? null : n.fx,
        fy: n.fy == null ? null : n.fy,
        r: n.r || 8,
        group: n.group || "",
        degree: 0,
      }));
      //: A restored view's saved notes, held where they were seeded from the
      //: first step and released by the page's `thaw` once the notes it never
      //: saved have settled (graph-canvas.js, `held`).
      (message.nodes || []).forEach((n, i) => {
        const node = nodes[i];
        if (!n.held || node.fx != null || node.x === undefined) return;
        node.fx = node.x;
        node.fy = node.y;
        node.frozenByDrag = true;
      });
      frameForget();
      indexById = new Map(nodes.map((n, i) => [n.id, i]));
      world = message.world || null;
      Object.assign(orbit, { reach: null, items: [] });
      COLLIDE_PAD = collidePadFor(nodes.length);
      const edges = (message.edges || [])
        .filter((e) => indexById.has(e.source) && indexById.has(e.target))
        .map((e) => ({ source: e.source, target: e.target, kind: e.kind, score: e.score, curated: e.curated === true }));
      for (const edge of edges) {
        const a = nodes[indexById.get(edge.source)];
        const b = nodes[indexById.get(edge.target)];
        a.degree += 1;
        b.degree += 1;
      }
      cohesion = groupCohesion(edges);
      untangleSetup(edges);
      // Each note's leaves: the notes linked to it and to nothing else (`leafForce`).
      for (const edge of edges) {
        const a = nodes[indexById.get(edge.source)];
        const b = nodes[indexById.get(edge.target)];
        if (a === b) continue;
        if (b.degree === 1 && a.degree > 1) (a.leaves || (a.leaves = [])).push(b);
        if (a.degree === 1 && b.degree > 1) (b.leaves || (b.leaves = [])).push(a);
      }
      // How many lines join each pair of categories (`groupOrder`).
      ring.affinity = new Map();
      ring.cache = null;
      ring.inner = new Map();
      for (const edge of edges) {
        const a = nodes[indexById.get(edge.source)].group;
        const b = nodes[indexById.get(edge.target)].group;
        if (a === b) {
          ring.inner.set(a, (ring.inner.get(a) || 0) + 1);
          continue;
        }
        const key = a < b ? `${a}\u0000${b}` : `${b}\u0000${a}`;
        ring.affinity.set(key, (ring.affinity.get(key) || 0) + 1);
      }
      //: How much of a hub each note is within its own category (0 to 1):
      //: its links to notes of the same category over the most any note of
      //: that category has. See `HUB_PULL`.
      const within = new Map();
      for (const edge of edges) {
        const a = nodes[indexById.get(edge.source)];
        const b = nodes[indexById.get(edge.target)];
        if (a === b) continue;
        if (a.group !== b.group) {
          // The categories it reaches out to (`rimOffset`).
          (a.outs || (a.outs = [])).push(b.group);
          (b.outs || (b.outs = [])).push(a.group);
          continue;
        }
        a.inner = (a.inner || 0) + 1;
        b.inner = (b.inner || 0) + 1;
        (a.peers || (a.peers = [])).push(b);
        (b.peers || (b.peers = [])).push(a);
        within.set(a.group, Math.max(within.get(a.group) || 0, a.inner, b.inner));
      }
      for (const node of nodes) {
        node.hub = within.get(node.group) ? (node.inner || 0) / within.get(node.group) : 0;
        node.away = node.degree ? 1 - (node.inner || 0) / node.degree : 0;
        if (node.peers && node.peers.length < 3) node.peers = null;
      }
      setRingSeed(message.seed);
      // Before the link force is built: its strengths read it (`crossStrength`).
      ring.shape = SHAPES.has(message.params && message.params.shape) ? message.params.shape : "organic";
      ring.on = groupingOn(message.params);
      shuffle.left = 0;
      const tuned = tuning(message.params);
      clear.lean = CLEAR_LEAN_TICKS;
      simulation = d3
        .forceSimulation(nodes)
        .velocityDecay(VELOCITY_DECAY)
        .alphaDecay(alphaDecayFor(nodes.length))
        .force(
          "link",
          d3
            .forceLink(edges)
            .id((d) => d.id)
            .distance(tuned.linkDistance)
            .strength(linkStrength)
        )
        .force(
          "charge",
          quadCharge()
            .strength(tuned.charge)
            // **`distanceMax` is the single biggest cost lever on a big
            // notebook, and it is a modelling choice as well as a speed one.**
            // Without it every note repels every other note however far apart
            // they are, which is both the expensive half of the Barnes-Hut
            // traversal and wrong: two notes a whole screen apart having a
            // measurable opinion about each other is what collapses a graph
            // into one round blob and hides its clusters (§2.2, "gravity that
            // pulls everything into one clump" is the same defect from the
            // other side). Beyond this radius the force is simply zero, so a
            // cluster is shaped by its own members. 900 is roughly a screen at
            // the fitted zoom and about ten times the link distance.
            .distanceMax(clustered() ? GROUPED_CHARGE_REACH : 900)
            // d3's default is 0.9. A slightly coarser Barnes-Hut approximation
            // costs accuracy nobody can see at this node size and buys a real
            // fraction of the per-tick cost on thousands of nodes.
            .theta(1.1)
        )
        // **A weak centre, not a strong one, and weak relative to how many
        // notes it is holding.** §2's complaint is "gravity that pulls
        // everything into one clump": a strong centring force flattens the
        // structure the repulsion just produced. These two are strong enough
        // that a detached cluster drifts back into frame eventually and weak
        // enough that clusters keep their shape.
        //
        // The scaling is the other half of `densityScale`, and it is the dial
        // that actually decides the *total* span: trimming the repulsion alone
        // runs into the collision radius (measured on the 300-note fixture:
        // the median nearest-neighbour gap was already down at 33px against a
        // collide diameter of 26, so there was nothing left to squeeze out of
        // it) while the centre keeps pulling the whole cloud in without
        // changing anything about how a cluster is arranged inside itself. It
        // is 1x up to the reference count, so a small notebook is untouched.
        .force("x", d3.forceX(0).strength(tuned.pullX))
        .force("y", d3.forceY(0).strength(tuned.pullY))
        .force("groupX", d3.forceX(0).strength(0))
        .force("groupY", d3.forceY(0).strength(0))
        .force("orbit", orbitForce)
        //: Tidy spacing (INBOX 1529, off by default): the line-clearance
        //: pass is 53,000 checks a tick at 2,000 notes, so it runs only when
        //: the reader turns it on.
        .force("clear", tidyOn(message.params) ? clearanceForce : null)
        .force("hub", hubForce)
        .force("tether", tetherForce)
        .force("carry", carryForce)
        .force("nudge", nudgeForce)
        .force("shape", shapeForce)
        .force("leaf", leafForce)
        .force(
          "collide",
          // At least a radius of air each side (INBOX 693, "minimum node gap of
          // about 2 node radii"): a big hub was only its pad from its neighbour.
          quadCollide(collideRadius)
        )
        // d3 starts its own timer on construction; every tick here is driven
        // by `loop` instead, so that one is turned off immediately.
        .stop();
      if (world) {
        const cx = (world.left + world.right) / 2;
        const cy = (world.top + world.bottom) / 2;
        simulation.force("x").x(cx);
        simulation.force("y").y(cy);
      }
      applyGrouping(message.params);
      //: A map that is already on screen heats up along the ramp; an opening
      //: (`warm`) is out of sight and starts hot.
      //: Counted from the message: d3 places every note without a spot when it is built.
      const placed = (message.nodes || []).filter((n) => Number.isFinite(n.x)).length;
      const again = placed * 2 > nodes.length && !message.warm;
      const heat = message.alpha == null ? 1 : again ? Math.min(message.alpha, RELAYOUT_ALPHA) : message.alpha;
      simulation.velocityDecay(VELOCITY_DECAY);
      if (message.warm || heat < 0.2) simulation.alpha(heat);
      else {
        simulation.alpha(0);
        heatTo(heat);
      }
      // New notes: a playback, glide or settle of the old ones is dropped, not restored.
      intro.frames = [];
      intro.alphas = [];
      intro.shown = null;
      settleGlide.left = 0;
      pending.on = false;
      untangle.holding = false;
      //: **A layout restored at rest stays there** (audit G6; GRAPH_PLAN, the
      //: map opens settled). Alpha 0 with every note placed is a saved or held
      //: map that was untangled before it was kept: owing the passes again ran
      //: them and their relax over it, every note moved (500 notes: RMS 99 px).
      //: Nothing is stepped: it is posted as it came, at rest. A later message that heats it runs as before.
      if (message.alpha === 0 && nodes.every((n) => n.x !== undefined)) {
        frameRecall();
        untangle.done = true;
        untangle.passes = UNTANGLE_PASSES;
        untangle.cleaned = true;
        post(true);
        self.postMessage({ type: "end", alpha: 0, epoch });
        break;
      }
      if (message.warm) pendingStart(true, message.intro === true, message.bloom === true);
      run();
      break;
    }
    case "params":
      nudgeEnd();
      untangle.done = false;
      untangle.passes = 0;
      untangle.cleaned = false;
      untangle.holding = false;
      applyForces(message.params);
      if (message.still !== undefined) still = message.still === true;
      heatTo(0.3);
      run();
      break;
    case "drag": {
      if (!simulation) break;
      const index = indexById.get(message.id);
      if (index === undefined) break;
      const node = nodes[index];
      if (message.phase === "start") {
        const joining = dragging;
        dragging = true;
        ramp.n = 0;
        // A note the reader moves is not followed by a reshuffle of others.
        untangle.done = true;
        untangle.passes = UNTANGLE_PASSES;
        untangle.cleaned = true;
        untangle.holding = false;
        dragOrigin = { x: node.x, y: node.y };
        markFollowers(node, true);
        nudgeStart(node, joining);
        if (ring.params) applyGrouping(ring.params);
        const heat = dragHeat(message.x, message.y);
        simulation.alphaTarget(heat).alpha(Math.max(simulation.alpha(), heat));
        node.fx = message.x;
        node.fy = message.y;
      } else if (message.phase === "move") {
        node.fx = message.x;
        node.fy = message.y;
        if (dragOrigin) nudgeReach(Math.hypot(message.x - dragOrigin.x, message.y - dragOrigin.y));
        const heat = dragHeat(message.x, message.y);
        simulation.alphaTarget(heat).alpha(Math.max(simulation.alpha(), heat));
      } else {
        dragging = false;
        dragOrigin = null;
        markFollowers(node, false);
        if (message.keep && ring.params) applyGrouping(ring.params);
        // alphaTarget(0) rather than a stop: the release is meant to *decay*,
        // which is what makes the neighbourhood settle after you let go
        // instead of freezing mid-rearrangement.
        simulation.alphaTarget(0);
        if (nudge.xs && nudge.reach < NUDGE_STILL) {
          // Moved nothing: the map as the drag found it, no heat (`NUDGE_STILL`).
          if (!message.keep) {
            node.fx = null;
            node.fy = null;
          }
          nudgeRestore(node);
          nudge.held = [];
          nudge.w = 0;
          simulation.alpha(0);
          // No tick after: the forces that act at no heat (the collision, the
          // tether) would move it again (the loop's `untangle.holding`).
          untangle.holding = true;
          run();
          break;
        }
        //: **Moved is not pinned** (the owner, 2026-10-11: "moving nodes
        //: keeps them stuck there, they should only be stuck in place if I
        //: double click on them ... if the user moves them, they should
        //: settle into place in that general position"; GRAPH_PLAN decision
        //: 2026-10-11). Held at the drop until the map rested, it was
        //: let go into a layout with no heat left and never moved again.
        //: Now it is let go on release into a layout cooled to a low heat
        //: (`RELEASE_ALPHA`): its links settle it near the drop, not back
        //: where it came from (graphdragsettle.js: under 60px from the drop).
        if (!message.keep) {
          node.fx = null;
          node.fy = null;
          simulation.alpha(Math.min(Math.max(simulation.alpha(), RELEASE_ALPHA_MIN), RELEASE_ALPHA) * nudgeHeat());
          //: A note the reader put somewhere is on its leash no longer: the
          //: tether is a rule for where the layout leaves a note, and it
          //: pulled a dropped one 296px back toward its category.
          node.placed = true;
          // Its own links ease round where it was put; the rest stay held.
          nudgeLetGo(nudge.held.filter((f) => f.linked));
          nudge.held = nudge.held.filter((f) => !f.linked);
          if (ring.params) applyGrouping(ring.params);
        }
      }
      run();
      break;
    }
    case "freeze":
      for (const id of message.ids || []) {
        const index = indexById.get(id);
        if (index === undefined) continue;
        const node = nodes[index];
        if (node.fx != null) continue; // already held by the user
        node.fx = node.x;
        node.fy = node.y;
        node.frozenByDrag = true;
      }
      run();
      break;
    case "thaw":
      for (const node of nodes) {
        if (!node.frozenByDrag) continue;
        node.fx = null;
        node.fy = null;
        node.frozenByDrag = false;
        node.tetherEase = 0;
      }
      run();
      break;
    case "pin": {
      const index = indexById.get(message.id);
      if (index === undefined) break;
      nodes[index].fx = message.x;
      nodes[index].fy = message.y;
      run();
      break;
    }
    case "unpin": {
      const index = indexById.get(message.id);
      if (index === undefined) break;
      nodes[index].fx = null;
      nodes[index].fy = null;
      heatTo(0.2);
      run();
      break;
    }
    case "reheat":
      if (!simulation) break;
      heatTo(message.alpha || 0.3);
      run();
      break;
    case "reshuffle":
      if (!simulation) break;
      nudgeEnd();
      if (message.still !== undefined) still = message.still === true;
      untangle.done = false;
      untangle.passes = 0;
      untangle.cleaned = false;
      untangle.holding = false;
      reshuffle(message.seed, message.animate !== false);
      run();
      break;
    case "stop":
      stopLoop();
      nudgeEnd();
      dragging = false;
      carry.node = null;
      carry.followers = [];
      break;
    case "recycle":
      inFlight = Math.max(0, inFlight - 1);
      if (message.buffer && pool.length < 3) pool.push(new Float32Array(message.buffer));
      break;
    default:
      break;
  }
};
