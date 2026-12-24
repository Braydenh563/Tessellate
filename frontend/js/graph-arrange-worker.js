// Tessellate: the graph worker, hubs, tethers, shapes and the arrangement (loaded by graph-worker.js).
//
// The hub, tether, shape and leaf forces, how grouping and the tidy switch pick which forces
// run, and a reshuffle.

//: **A hub stands in the middle of its own notes** (INBOX 693, "hubs
//: central"). The pull toward the category's place alone could not do it:
//: measured on the 692 fixture, a star's hub sat 1.29x its cluster's mean
//: radius from the cluster's middle, because its lines to the notes that
//: bridge categories drew it inward while its leaves were held out at the
//: category's place, so the cluster read as a fringe hanging off its hub.
//: Each note that is a hub in its category (`node.hub`, at least
//: `HUB_MIN`, with three or more links inside it) now leans toward the middle
//: of its same-category neighbours, as hard as the square of how much of a
//: hub it is: the leaves are where the category's place puts them and the
//: hub stands among them.
const HUB_CENTRE = 0.5;
const HUB_MIN = 0.5;
function hubForce(alpha) {
  if (!clustered()) return;
  for (const node of nodes) {
    if (!node.peers || node.hub < HUB_MIN || node.fx != null) continue;
    let x = 0;
    let y = 0;
    for (const peer of node.peers) {
      x += peer.x;
      y += peer.y;
    }
    const k = HUB_CENTRE * node.hub * node.hub * alpha;
    node.vx += (x / node.peers.length - node.x) * k;
    node.vy += (y / node.peers.length - node.y) * k;
  }
}
hubForce.initialize = () => {};

//: **A note stays within reach of its own category** (INBOX 904 B70, the
//: owner: "why does this node wanna be all the way down there?? the graph
//: force structuring is still a bit messy"). A linked note whose lines go to
//: another category is pulled by them harder than the soft category pull holds
//: it, and came to rest a whole cluster away from its own: measured on a
//: 46-note, 8-category notebook (`scratchpad/ui-sweeps/graph1017-b70.js`), the
//: farthest note stood 3 to 8 times the median nearest-same-category distance
//: from its category, stretching the category's outline across the map with
//: it. This is a leash, not a place: nothing acts inside `TETHER_SLACK` times
//: the category's own typical reach (the median distance of its notes from
//: their median point, never under `TETHER_FLOOR`), and past it the note is drawn
//: back by `TETHER_PULL` of the excess a tick. Not scaled by alpha, like the
//: collision: it is a rule about where a note may be at rest. Loose notes keep
//: their orbit seats, a pin is never moved, and a category of fewer than
//: three has no outline to hold to.
const TETHER_SLACK = 1.4;
const TETHER_FLOOR = 70;
const TETHER_PULL = 0.4;
const TETHER_MIN_GROUP = 3;
//: **The leash comes back over a few ticks after a drag** (LEDGER L8: a 7 px
//: single-tick step after a release). A note the held one linked to is off the
//: tether for the drag (`following`); the tether is not scaled by alpha, so on
//: release a neighbour left far past its limit took the whole excess as one
//: velocity kick: one tick still, 43 world units the next (tests/
//: test_graph_release_step.py). `tetherEase` climbs 0 to 1 and scales the pull;
//: the notes a drag froze (`thaw`) start it too.
const TETHER_EASE_TICKS = 30;
const tether = { groups: new Map() };
const median = (values) => {
  const sorted = values.slice().sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
};
function tetherForce() {
  if (!ring.on) return;
  const groups = tether.groups;
  groups.clear();
  for (const node of nodes) {
    let list = groups.get(node.group);
    if (!list) groups.set(node.group, (list = []));
    list.push(node);
  }
  for (const list of groups.values()) {
    if (list.length < TETHER_MIN_GROUP) continue;
    // The middle is the median of each axis, not the mean: the note the leash
    // is holding must not drag the middle toward itself (a mean over four
    // notes let one stray note hold the limit 300 away).
    const cx = median(list.map((n) => n.x));
    const cy = median(list.map((n) => n.y));
    const typical = median(list.map((n) => Math.hypot(n.x - cx, n.y - cy)));
    const limit = Math.max(TETHER_FLOOR, typical * TETHER_SLACK);
    for (const node of list) {
      if (!node.degree || node.fx != null || node.placed || node.following) continue;
      let ease = 1;
      if (node.tetherEase < 1) {
        node.tetherEase = Math.min(1, node.tetherEase + 1 / TETHER_EASE_TICKS);
        ease = smoothstep(node.tetherEase);
      }
      const dx = cx - node.x;
      const dy = cy - node.y;
      const d = Math.hypot(dx, dy);
      if (d <= limit) continue;
      const k = ((d - limit) * TETHER_PULL * ease) / d;
      node.vx += dx * k;
      node.vy += dy * k;
    }
  }
}
tetherForce.initialize = () => {};

//: **A bridge stands on its cluster's rim, facing what it joins** (INBOX
//: 693, the owner: cross-cluster lines "short"). Pulled to the middle of its
//: category's place, a note whose lines go to other categories drew every
//: one of them across its own cluster first. Its place is now offset toward
//: the places of the categories it links to, by as much of its cluster's
//: radius as its lines leave home (`node.away`): a leaf of its own category
//: stays in the middle, a pure bridge stands at the edge nearest its
//: partners. `axis` 0 is x, 1 is y.
const RIM_REACH = 0.85;
function rimOffset(node, anchors, axis) {
  if (!clustered() || !node.outs || !node.away) return 0;
  const home = anchors.get(node.group);
  let dx = 0;
  let dy = 0;
  for (const group of node.outs) {
    const place = anchors.get(group);
    if (!place) continue;
    dx += place.x - home.x;
    dy += place.y - home.y;
  }
  const len = Math.hypot(dx, dy);
  if (!len) return 0;
  return ((axis ? dy : dx) / len) * home.r * RIM_REACH * node.away;
}

//: **Galaxy** (INBOX 693, see `SHAPES`) draws each note toward the middle
//: as hard as the square of how connected it is, so the hubs make the core
//: and the leaves the arms. Loose notes keep the orbit round the outside
//: (`orbitForce`).
const GALAXY_PULL = 0.2;

function shapeForce(alpha) {
  if (ring.shape !== "galaxy") return;
  const cx = world ? (world.left + world.right) / 2 : 0;
  const cy = world ? (world.top + world.bottom) / 2 : 0;
  let most = 1;
  for (const node of nodes) most = Math.max(most, node.degree);
  for (const node of nodes) {
    if (!node.degree) continue;
    const k = GALAXY_PULL * (node.degree / most) ** 2 * alpha;
    node.vx += (cx - node.x) * k;
    node.vy += (cy - node.y) * k;
  }
}
shapeForce.initialize = () => {};

//: **A hub's leaves fan out round it, none crowding the next** (INBOX 693,
//: the owner, of a dense cluster: "stuff like this can get potentially hard
//: to read", leaves packed so tight their lines tangled). Every note with
//: three or more leaves (notes linked to it alone) takes them in the order
//: of their angles round it, and any two neighbours closer than a seat
//: (two collision radii) at the leaves' distance are eased apart along the
//: circle. Spokes from one point in angle order cannot cross each other, so
//: this keeps them apart without moving the fan: setting the leaves evenly
//: all the way round was tried first and turned a category's fan toward its
//: neighbours (purity on the 60-note fixture 0.80 to 0.71, test_graph_look).
const LEAF_PULL = 0.5;
function leafForce(alpha) {
  for (const hub of nodes) {
    const leaves = hub.leaves;
    if (!leaves || leaves.length < 3) continue;
    const at = leaves.map((leaf) => [Math.atan2(leaf.y - hub.y, leaf.x - hub.x), leaf]);
    at.sort((a, b) => a[0] - b[0]);
    let reach = 0;
    let widest = 0;
    for (const [, leaf] of at) {
      reach += Math.hypot(leaf.x - hub.x, leaf.y - hub.y);
      widest = Math.max(widest, leaf.r || 8);
    }
    reach = Math.max(1, reach / at.length);
    const want = (2 * Math.max(widest + COLLIDE_PAD, 2 * widest)) / reach;
    if (want * at.length >= 2 * Math.PI) continue;
    for (let i = 0; i < at.length; i++) {
      const [a0, a] = at[i];
      const [b0, b] = at[(i + 1) % at.length];
      const gap = (((b0 - a0) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
      if (gap >= want) continue;
      // Ease the pair apart along the circle, half each.
      const push = ((want - gap) / 2) * reach * LEAF_PULL * alpha;
      if (a.fx == null) {
        a.vx += Math.sin(a0) * push;
        a.vy -= Math.cos(a0) * push;
      }
      if (b.fx == null) {
        b.vx -= Math.sin(b0) * push;
        b.vy += Math.cos(b0) * push;
      }
    }
  }
}
leafForce.initialize = () => {};

//: Whether categories have places: always for Clusters, never for Galaxy
//: (one clump is its point), and Organic as Group by category
//: says.
function groupingOn(params) {
  if (ring.shape === "clusters") return true;
  if (ring.shape !== "organic") return false;
  return !params || params.groupBy !== false;
}

function applyGrouping(params) {
  if (!simulation || !simulation.force("groupX")) return;
  orbit.on = Boolean(params && params.orbit === true);
  orbit.groupBy = !params || params.groupBy !== false;
  orbit.tick = 0;
  clear.curved = !params || params.curved !== false;
  const on = groupingOn(params);
  const cx = world ? (world.left + world.right) / 2 : 0;
  const cy = world ? (world.top + world.bottom) / 2 : 0;
  const spread = 0.5 + Number(params && params.spread != null ? params.spread : 50) / 50;
  const gather = groupGather();
  // Clusters measures its places in link lengths (`groupAnchors`); Organic
  // keeps the base ring, a radius grown with the root of the note count.
  ring.width =
    (clustered()
      ? SPREAD_TRIM * densityScale(nodes.length) * spread
      : Math.sqrt(nodes.length) * gather.radius * spread) * smallSpread(nodes.length);
  ring.on = on;
  ring.params = params;
  const anchors = on ? groupAnchors(ring.width) : new Map();
  const at = (node) => anchors.get(node.group);
  //: **A category's hub stands at its place** (INBOX 693, "hubs central"):
  //: measured on the 692 fixture, the best-connected note of each category
  //: sat 1.57x its cluster's mean radius from the cluster's middle, dragged
  //: to the edge by its lines to the notes that bridge categories, so a
  //: cluster read as a fringe round nothing. Its pull toward the place rises
  //: with the square of how connected it is within its category (`node.hub`,
  //: 0 to 1), so the leaves are untouched and the hub is the middle the rest
  //: arrange round.
  //: **A note whose lines all leave its category still lives in it** (INBOX
  //: 693, the owner: "small ideas/reading nodes float between clusters with
  //: no clear home"). Its pull home rises with the share of its lines that
  //: go to other categories (`node.away`, 0 to 1), so a bridge stands at the
  //: edge of its own cluster facing the ones it joins, not in the gap.
  //: A note the reader dropped (`placed`) has no home pull: it settles where
  //: it was put, and a reheat's other forces still move it.
  const pull = (node) =>
    at(node) && !node.placed
      ? (node.following ? FOLLOW_PULL : 1) * (node.degree === 0
        ? orbit.on
          ? 0.02
          : 0.12
        : clustered()
          ? gather.pull * (1 + HUB_PULL * node.hub * node.hub) * (1 + HOME_PULL * node.away)
          : gather.pull * (1 + HOME_PULL * node.away))
      : 0;
  simulation
    .force("groupX")
    .x((node) => cx + (at(node) ? at(node).x + rimOffset(node, anchors, 0) : 0))
    .strength(pull);
  simulation
    .force("groupY")
    .y((node) => cy + (at(node) ? at(node).y + rimOffset(node, anchors, 1) : 0))
    .strength(pull);
}

//: The Tidy spacing switch, sent in the params (graph-canvas.js `gcWorkerParams`).
function tidyOn(params) {
  return !!(params && params.tidy === true);
}

function applyForces(params) {
  if (!simulation) return;
  applyGrouping(params);
  simulation.force("clear", tidyOn(params) ? clearanceForce : null);
  const tuned = tuning(params);
  simulation.force("charge").strength(tuned.charge);
  simulation.force("link").distance(tuned.linkDistance).strength(linkStrength);
  simulation.force("x").strength(tuned.pullX);
  simulation.force("y").strength(tuned.pullY);
}

//: Keep the layout inside its own world. Carried over from the SVG tick
//: handler, and it exists for a reported bug: every drag reheats the
//: simulation, a reheated repulsion pushes the outermost notes further out,
//: and nothing ever pulls them back, after a few drags the edge of the map
//: was off the edge of the box with no way to know it was there. The world is
//: a square sized by the note count (see the main thread's `gcWorldFor`), not
//: the viewport, so the forces and not the walls decide the arrangement.
//: **Reshuffle** (INBOX 692): the categories are dealt round the ring in a
//: new order from a new angle (`setRingSeed`), every note that is not held
//: is given a new starting place near its category's new place (a hub near
//: the middle, a leaf further out, at a seeded random angle), and the layout
//: starts again from there at full heat. The move to the new places is
//: drawn, not jumped: `SHUFFLE_STEPS` frames along one smoothstep (from
//: rest, to rest; a quarter of what was left in the first frame was a lurch,
//: 2,400 px in one draw at 500 notes), before the simulation takes over, so
//: the eye can follow each note to where it went. A pinned note stays put: a
//: pin is the person's own decision about where it goes.
const SHUFFLE_STEPS = 36;
const shuffle = { left: 0, total: 1 };

function reshuffle(seed, animate) {
  setRingSeed(seed || 1);
  applyForces(ring.params);
  const rand = seededRandom((Number(seed) >>> 0) ^ 0x85ebca6b);
  const cx = world ? (world.left + world.right) / 2 : 0;
  const cy = world ? (world.top + world.bottom) / 2 : 0;
  const anchors = ring.on ? groupAnchors(ring.width) : new Map();
  const sizes = new Map();
  for (const node of nodes) sizes.set(node.group, (sizes.get(node.group) || 0) + 1);
  for (const node of nodes) {
    if (node.fx != null) continue;
    const at = anchors.get(node.group);
    const size = at ? sizes.get(node.group) : nodes.length;
    const reach = (at ? at.r * 0.8 : 18 * Math.sqrt(size)) * (1 - 0.7 * (node.hub || 0));
    const angle = rand() * 2 * Math.PI;
    const r = reach * Math.sqrt(rand());
    node.sx = Number.isFinite(node.x) ? node.x : cx;
    node.sy = Number.isFinite(node.y) ? node.y : cy;
    node.tx = cx + (at ? at.x : 0) + Math.cos(angle) * r;
    node.ty = cy + (at ? at.y : 0) + Math.sin(angle) * r;
  }
  orbit.reach = null;
  orbit.tick = 0;
  shuffle.total = animate ? SHUFFLE_STEPS : 1;
  shuffle.left = shuffle.total;
  simulation.alphaTarget(0).alpha(0);
  heatTo(1);
}

//: One frame of the drawn move; the last one lands every note exactly.
function shuffleStep() {
  shuffle.left -= 1;
  const last = shuffle.left === 0;
  const e = smoothstep(1 - shuffle.left / shuffle.total);
  for (const node of nodes) {
    if (node.tx === undefined) continue;
    node.x = last ? node.tx : node.sx + (node.tx - node.sx) * e;
    node.y = last ? node.ty : node.sy + (node.ty - node.sy) * e;
    node.vx = 0;
    node.vy = 0;
    if (last) {
      node.tx = undefined;
      node.ty = undefined;
    }
  }
}

//: **The settled map takes the free canvas's own shape** (owner, 2026-12-22: "my graph looks really busy again").
//: The pulls lean that way (`landscapePull`), but the links and the round of unlinked notes hold the cloud near a
//: circle: 42 notes used 34% of a 1280 map's free width and 89% of its height, so the names shared a third of the
//: room. Once, at the end of a settle, the short axis is drawn out about the middle until the cloud has the frame's
//: ratio (`world.frame`, height over width). Only ever outward, along one axis: no gap shrinks, no line crosses a new
//: one, and a map already that shape asks for nothing, so a second settle does not stretch it again. A pinned note
//: stays, and the rest are drawn out from the pins; a map mostly held (notes added to a settled one) is left alone.
const FRAME_STRETCH_MAX = 2.2;
//: **The drawn-out map keeps its shape while it moves.** The forces rest at the undrawn one, so each drag let the cloud
//: slide back toward a circle (1,365 units wide to 1,063 after four). A live tick runs where the forces are at rest:
//: the drawn axis is folded back for the tick and drawn out again after it (`frameTick`), so what moves is the drag.
let frameShape = null;
//: A map laid out afresh has no drawn-out shape yet; one mostly held (notes added to it) keeps the one it has.
function frameForget() {
  if (nodes.filter((n) => n.fx != null).length * 4 <= nodes.length) frameShape = null;
}
//: **A map restored at rest gets its shape back** (L-graph-2750): only a settle drew one out, so in a fresh worker the
//: first drag let a saved view contract toward a circle (42 notes, 1,061 units wide to 599). The forces rest near a
//: circle, so what the cloud is longer by, one axis to the other, is what it was drawn out by. Only for a cloud that
//: has the frame's own ratio: one the person arranged another way is theirs.
function frameRecall() {
  if (frameShape || !world || !(world.frame > 0) || nodes.length < 4) return;
  const span = (key) => [Math.min(...nodes.map((n) => n[key])), Math.max(...nodes.map((n) => n[key]))];
  const [x, y] = [span("x"), span("y")];
  const ratio = (y[1] - y[0]) / (x[1] - x[0]);
  if (!(ratio > 0) || !Number.isFinite(ratio) || Math.abs(Math.log(ratio / world.frame)) > 0.3) return;
  const wide = ratio < 1;
  const factor = Math.min(wide ? 1 / ratio : ratio, FRAME_STRETCH_MAX);
  if (factor > 1.02) frameShape = { key: wide ? "x" : "y", middle: (wide ? x[0] + x[1] : y[0] + y[1]) / 2, factor };
}
function frameTick(tick) {
  const { key, middle, factor } = frameShape || {};
  if (!key) return tick();
  const other = key === "x" ? { v: "vx", f: "fx", d: "dx" } : { v: "vy", f: "fy", d: "dy" };
  const draw = (by) => {
    const at = (value) => middle + (value - middle) * by;
    for (const node of nodes) {
      node[key] = at(node[key]);
      node[other.v] *= by;
      if (node[other.f] != null) node[other.f] = at(node[other.f]);
    }
    for (const f of nudge.held) f[key] = at(f[key]);
    for (const f of carry.followers) f[other.d] *= by;
  };
  draw(1 / factor);
  tick();
  draw(factor);
}
function frameStretch() {
  if (!world || !(world.frame > 0) || nodes.length < 4) return 1;
  const held = nodes.filter((n) => n.fx != null);
  if (held.length * 4 > nodes.length) return 1;
  const span = (key) => {
    const at = nodes.map((n) => n[key]);
    return [Math.min(...at), Math.max(...at)];
  };
  const [x0, x1] = span("x");
  const [y0, y1] = span("y");
  const ratio = (y1 - y0) / (x1 - x0) / world.frame;
  if (!Number.isFinite(ratio) || !ratio) return 1;
  const wide = ratio > 1;
  const [low, high] = wide ? [x0, x1] : [y0, y1];
  const key = wide ? "x" : "y";
  const middle = held.length ? held.reduce((sum, n) => sum + n[key], 0) / held.length : (low + high) / 2;
  const half = (wide ? world.right - world.left : world.bottom - world.top) / 2 - 40;
  const factor = Math.min(wide ? ratio : 1 / ratio, FRAME_STRETCH_MAX, half / Math.max(high - middle, middle - low, 1));
  frameShape = factor > 1.02 ? { key, middle, factor } : null;
  if (!frameShape) return 1;
  for (const node of nodes) if (node.fx == null) node[key] = middle + (node[key] - middle) * factor;
  return factor;
}
