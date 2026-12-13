// Tessellate: the graph worker, link and density tuning and the group layout (loaded by graph-worker.js).
//
// How long and strong a link is, how the notes spread with their number, `tuning`, and where
// each group sits and how it is ringed.

//: **How far the map spreads, and why it must depend on how many notes there
//: are.** Reported as "the max gravity in the graph is quite separated", and
//: measured before touching anything (35 notes, settled, default sliders:
//: world box 721x760, fit zoom 0.8; 300 notes: 2162x1828, fit zoom 0.3, with
//: 138 of the 300 outside the box at zoom 1).
//:
//: A fixed charge and a fixed link length give a layout whose span grows like
//: the square root of the note count, because that is how many notes have to
//: fit around each other. The fit zoom then falls the same way, and a
//: notebook of any size opens as a field of dots you have to zoom into before
//: it says anything. The layout is *right* at every size; the default view of
//: it is not.
//:
//: So the two dials are scaled by the size of the notebook: below the
//: reference count nothing changes at all, above it the repulsion and the
//: link length come down together, which packs the map without touching the
//: shape a cluster has (that is set by the local balance between the two, and
//: they move together). The floor stops a very large notebook from being
//: squeezed into a mat: past it the fit zoom has to fall, because 5,000
//: circles genuinely do not fit on a screen at 1:1.
const DENSITY_REFERENCE = 40;
const DENSITY_FLOOR = 0.3;
const DENSITY_EXPONENT = 0.42;
//: A flat trim on top of the scaling, for the small maps the reference leaves
//: alone: at 35 notes the fit zoom was 0.8, which is not "a note is a note"
//: either, it is a map framed a fifth smaller than the screen it is on.
const SPREAD_TRIM = 0.78;

//: **A link's kind says how close its ends want to be** (INBOX 443 (1)).
//: Every line but a similarity was one length, so a note filed under another,
//: a hand-made link with a reason and a loose thread all pulled the same.
//: Now: a reasoned link (somebody said why) and a thread reply sit a little
//: closer, an entity or document tie closer still, a filing or a board's
//: reference looser. The factors are small on purpose: the shape is still
//: decided by the links, this only separates the kinds by a tenth or two.
const KIND_LENGTHS = { thread: 0.9, entity: 0.9, document: 0.9, map: 1.1, filing: 1.2 };
function KIND_LENGTH(edge) {
  if (edge.curated) return 0.92;
  return KIND_LENGTHS[edge.kind] || 1;
}
//: Springs weaker for the kinds that are context rather than structure, so a
//: board's reference or a filing line does not drag a cluster out of shape.
const KIND_STRENGTHS = { map: 0.8, filing: 0.6 };
//: d3's own 1/min(degree) stays the base. A floor under it (0.15, 0.3, 0.5)
//: was measured and rejected: 0.5 evened a hub's spokes (length CV 0.38 to
//: 0.27) but took the crossings from 18 to 25, and a crossing reads worse than
//: a spoke a few pixels long.
//: Link force (GRAPH_PLAN 514 (5)): 0.2x at the slider's left, 1x at 50, 2x
//: at the right; set by `tuning`, read here.
let linkScale = 1;
//: **A line between two categories pulls less than a line inside one**
//: (INBOX 693, "clusters by category with clear space between" and "hubs
//: central"), while Group by category is on. A note that bridges two
//: categories was hauling each one's hub out to the cluster's rim, and the
//: two clusters toward each other. Measured on the 692 fixture, the hubs'
//: distance from their cluster's middle (over its mean radius) at 1, 0.5 and
//: 0.3: 0.93, 0.78, 0.55, with the 10th-percentile gap between categories
//: 114, 130, 147. As far as the links back the categories (`groupGather`):
//: on a notebook whose links ignore them, the cross lines are most of the
//: structure and keep their full pull.
const CROSS_STRENGTH = 0.3;
function crossStrength() {
  return 1 - (1 - CROSS_STRENGTH) * groupGather().t;
}
function linkStrength(edge) {
  const a = edge.source.degree || 1;
  const b = edge.target.degree || 1;
  const across = clustered() && edge.source.group !== edge.target.group ? crossStrength() : 1;
  return (1 / Math.min(a, b)) * (KIND_STRENGTHS[edge.kind] || 1) * linkScale * across;
}

function densityScale(count) {
  const n = Math.max(Number(count) || 1, 1);
  return Math.min(1, Math.max(DENSITY_FLOOR, Math.pow(DENSITY_REFERENCE / n, DENSITY_EXPONENT)));
}

//: **A small map spreads further** (INBOX 775, the owner of 34 notes: the
//: bubbles crowd each other, "node radii are large for the spacing"). Below
//: the reference count the dials were left alone, so a map of a few notes
//: was a knot the fit could only zoom into until its clamp (k 2.5): three
//: notes filled a third of the height. The link length and the repulsion
//: grow together as the count falls, up to `SMALL_SPREAD` times at three
//: notes, which keeps a cluster's shape and gives each dot room for its name.
const SMALL_SPREAD = 2.4;
const SMALL_FROM = 3;
function smallSpread(count) {
  const n = Math.max(Number(count) || 1, 1);
  const t = Math.min(1, Math.max(0, (DENSITY_REFERENCE - n) / (DENSITY_REFERENCE - SMALL_FROM)));
  return 1 + (SMALL_SPREAD - 1) * t;
}

//: How much harder the centre pulls on a big notebook. See the forces below
//: for why this exists rather than a deeper cut to the repulsion.
const CENTRE_CEILING = 6;

function centreScale(count) {
  const n = Math.max(Number(count) || 1, 1);
  return Math.min(CENTRE_CEILING, Math.max(1, Math.sqrt(n / DENSITY_REFERENCE)));
}

//: Slider (0-100, default 50) -> force. Kept here rather than on the main
//: thread so the whole physics story is in one file: `gravity` is repulsion
//: (more gravity -> weaker repulsion -> tighter clusters) and `spread` is the
//: link's rest length. Both are 1x at 50, so an untouched notebook lays out
//: exactly as the tuned defaults intend.
function tuning(params) {
  const gravity = Number(params && params.gravity != null ? params.gravity : 50);
  const spread = Number(params && params.spread != null ? params.spread : 50);
  const gravityScale = 0.4 + gravity / 41.7; // 0.4x-2.8x
  const spreadScale = 0.5 + spread / 50; // 0.5x-2.5x
  const density = SPREAD_TRIM * densityScale(nodes.length) * smallSpread(nodes.length);
  //: Reported three times now, most recently "max gravity on the graph
  //: isnt tight enough". Weaker repulsion alone cannot close the gaps
  //: *between* components, nothing links them, so they sit wherever the
  //: initial spiral left them. The centre pull is the only force that
  //: acts across a gap. Cubed rather than squared: `(gravity/50) ** n`
  //: passes through exactly 0.25 at 0 and exactly 1 at 50 for *any* n, so
  //: raising the exponent only steepens the top half of the range, the
  //: half the report is about, and leaves the untouched-default contract
  //: at 50 exact rather than approximate. 0.25x at 0, 1x at 50 (unchanged),
  //: 6.25x at 100 (was 3.25x).
  const pull = 0.25 + 0.75 * (gravity / 50) ** 3;
  const force = Number(params && params.linkForce != null ? params.linkForce : 50);
  linkScale = force <= 50 ? 0.2 + (0.8 * force) / 50 : 1 + (force - 50) / 50;
  return {
    charge: (-340 * density) / gravityScale,
    //: Length by similarity (the Show switch, on by default): a strong
    //: relation reads as a short one, 1.3x the base length at a score of 0
    //: and 0.7x at 1, the same curve the SVG renderer has always used. A
    //: line with no score keeps the base length. Until INBOX 412 this
    //: renderer was never sent a score, so the switch did nothing here.
    linkDistance: (edge) => {
      const base = (edge.kind === "similar" ? 130 : 80) * KIND_LENGTH(edge) * density * spreadScale;
      const score = params && params.lengthByScore === false ? null : edge.score;
      if (typeof score !== "number" || Number.isNaN(score)) return base;
      return base * (1.3 - 0.6 * Math.max(0, Math.min(1, score)));
    },
    //: **A portrait map gets a portrait layout** (INBOX 430, the owner: "fit
    //: the graph to the viewport's shape (more vertical in portrait)").
    //: The pull toward the centre sets each axis's spread (a layout held by a
    //: spring spreads about 1/sqrt of its strength), and the y pull was the
    //: stronger, 0.02 to 0.015, which is a slightly wide cloud: right for a
    //: desktop map, and on a 390x698 phone map measured 344x305, 44% of its
    //: height. In portrait the x pull rises with the square of the map's
    //: aspect, so the cloud comes out the map's shape; a landscape map keeps
    //: the pulls it had. Capped at 4x, past which a column of notes one
    //: node wide is not a map.
    pullX: 0.015 * centreScale(nodes.length) * pull * portraitPull() / Math.sqrt(landscapePull()),
    pullY: 0.02 * centreScale(nodes.length) * pull * Math.sqrt(landscapePull()),
  };
}

//: **A landscape map gets a landscape layout too** (INBOX 1400, the owner:
//: the force view "feels very messy"). The 430 rule shaped portrait only, so
//: on a 1440x900 desktop the 36-note seed came out 0.48 of the canvas wide
//: and 0.80 tall (`gm.js` in the 1026 remaining file): the fit was set by the
//: height and the names had half the width to share. Here the y pull rises
//: and the x pull falls by the same root, so the cloud's overall size holds
//: and only its shape changes, aimed at the canvas's shape and capped at
//: `LANDSCAPE_PULL_MAX` (past which a band of notes is not a map).
const LANDSCAPE_PULL_MAX = 3;
function landscapePull() {
  const aspect = world && Number.isFinite(world.aspect) && world.aspect > 0 ? world.aspect : 1;
  if (aspect >= 1) return 1;
  return Math.min(LANDSCAPE_PULL_MAX, Math.max(1, (0.015 / 0.02) / (aspect * aspect)));
}

function portraitPull() {
  const aspect = world && Number.isFinite(world.aspect) ? world.aspect : 1;
  if (aspect <= 1) return 1;
  //: (0.02 / 0.015) squares the two pulls level, then the aspect's square
  //: shapes it: extent ratio ~ sqrt(pullX / pullY) = aspect.
  return Math.min(4, (0.02 / 0.015) * aspect * aspect);
}

//: **Notes of a category gather** (INBOX 431 (6), the owner: the default
//: layout "looks messy and is distributed weirdly"). Measured on a
//: 150-note, 8-category fixture: every note with no link was pushed out by
//: the repulsion into a sparse ring round the whole map, a quarter of the
//: notes as loose dots with nothing to say where they belong, and a
//: category's notes were spread across the map wherever their links took
//: them. Each category now has a place on a ring round the centre, in order
//: of size, and its notes lean toward it: a loose note firmly (it has
//: nothing else to hold it), a linked one gently (its links still decide
//: its neighbourhood). Off with "Group by category" in the View menu, which
//: puts back the single centre exactly.
//: **Categories gather harder, as far as the links say they are clusters**
//: (INBOX 443 (1)). Measured on the 60-note fixture: of each dot's four nearest
//: dots, 56% shared its colour with the pull at 0.025 and anchors 22 per root
//: of the count out; 89% at 0.05 and 28, with fewer crossings (22 to 18). But
//: on a 300-note fixture whose links ignore categories the same gather doubled
//: the crossings (6,414 to 13,922): a pull toward a place the links do not go
//: is a fight. So the gather scales with `cohesion`, the share of the notebook's
//: links (not similarity lines) that join two notes of one category: the old
//: 0.025 and 22 at or under GROUP_COHESION_LOW, the new 0.05 and 28 at or over
//: GROUP_COHESION_HIGH, a straight line between. The links still decide a
//: neighbourhood's inside; this only decides where it sits.
const GROUP_PULL_BASE = 0.025;
const GROUP_PULL_TOP = 0.05;
const GROUP_RADIUS_BASE = 22;
const GROUP_RADIUS_TOP = 28;
const GROUP_COHESION_LOW = 0.2;
const GROUP_COHESION_HIGH = 0.6;
let cohesion = 1;

function groupCohesion(edges) {
  let joined = 0;
  let same = 0;
  for (const edge of edges) {
    if (edge.kind === "similar") continue;
    joined += 1;
    if (nodes[indexById.get(edge.source)].group === nodes[indexById.get(edge.target)].group) same += 1;
  }
  return joined ? same / joined : 1;
}

function groupGather() {
  const t = Math.max(0, Math.min(1, (cohesion - GROUP_COHESION_LOW) / (GROUP_COHESION_HIGH - GROUP_COHESION_LOW)));
  return {
    t,
    pull: GROUP_PULL_BASE + (GROUP_PULL_TOP - GROUP_PULL_BASE) * t,
    radius: GROUP_RADIUS_BASE + (GROUP_RADIUS_TOP - GROUP_RADIUS_BASE) * t,
  };
}
const GROUP_STRETCH_MAX = 3;

//: **Which categories sit side by side is decided by the lines between
//: them** (INBOX 693, the owner: "cross-cluster links drawn short ... no long
//: arcs spanning the canvas"). The ring was dealt by size, so two categories
//: joined by five lines could sit on opposite sides of the map and every one
//: of those lines crossed it. Now the ring is walked greedily: start at the
//: largest category, and each next place goes to the category with the most
//: lines to the one just placed (and, a little, to the first, since the ring
//: closes), size breaking a tie. A reshuffle starts at a seeded category and
//: lets the seed break near-ties, so it deals a different ring that is still
//: one where neighbours are the categories that talk to each other.
function groupOrder() {
  const sizes = new Map();
  for (const node of nodes) sizes.set(node.group, (sizes.get(node.group) || 0) + 1);
  const bySize = [...sizes.keys()].sort((a, b) => sizes.get(b) - sizes.get(a) || a.localeCompare(b));
  //: **Organic orders its ring by the links too** (INBOX 1400): categories
  //: that share the most lines sit side by side, as Clusters has done, so a
  //: line between two categories crosses the gap between neighbours rather
  //: than the map. Measured with the untangle pass on the 150-note seed
  //: (`off.js`, three layouts): 437 crossings by size, 284 with both. A
  //: reshuffle starts the ring at a seeded category and leans on chance.
  if (bySize.length < 3) return bySize;
  const rand = ring.seed ? seededRandom(ring.seed) : null;
  const link = (a, b) => ring.affinity.get(a < b ? `${a}\u0000${b}` : `${b}\u0000${a}`) || 0;
  const order = [rand ? bySize[Math.floor(rand() * bySize.length)] : bySize[0]];
  const left = new Set(bySize.filter((g) => g !== order[0]));
  while (left.size) {
    const last = order[order.length - 1];
    let pick = null;
    let top = -Infinity;
    for (const group of left) {
      const score = link(last, group) + 0.5 * link(order[0], group) + sizes.get(group) * 1e-3 + (rand ? rand() * 0.6 : 0);
      if (score > top) {
        top = score;
        pick = group;
      }
    }
    order.push(pick);
    left.delete(pick);
  }
  return order;
}

//: **The arrangement's seed** (INBOX 692, the owner: "can you add a resuffle
//: button or feature to the graph to rearrange how the graph sits"). Zero is
//: the default map; a reshuffle picks a new one, and the main thread sends it
//: with every `init` after, so a re-render keeps the categories where the
//: reshuffle dealt them rather than pulling them back round to the default.
//: `turn` is the ring's starting angle, from the same seed.
const ring = { seed: 0, turn: -Math.PI / 2, width: 0, on: true, affinity: new Map(), inner: new Map(), shape: "organic" };

//: **The force layout's shape** (INBOX 693, the owner: "different preferred
//: shapes or ways of structuring the force graph", and of the layout the
//: notebook had: "maybe it or a slightly refined version can be an
//: option"). `params.shape`, one of:
//: - "organic", the default: the forces this layout had before 693 (a loose
//:   tree, categories leaning toward places on a ring, long gentle curves),
//:   with the fixes every shape has: no line through a dot it does not join
//:   (`clearanceForce`), a hub's leaves round it in order (`leafForce`),
//:   loose notes in a close row, room between dots;
//: - "clusters": each category a compact round cluster on a ring with even
//:   gutters (`groupAnchors`), hubs at the middle, bridges on the rim;
//: - "galaxy": one clump, no category places, the best-connected notes
//:   drawn to the middle (`shapeForce`);
//: A fourth, Rings (rings out from the focused or the most-linked note), was
//: built and measured and left out: as forces it either laid a branch along
//: its ring as a line or, with a radial tree as targets, crossed or
//: flattened every other component (graph692.js: fit zoom 0.3 to 0.53, a
//: line through a dot, other components overlapping the root's).
const SHAPES = new Set(["organic", "clusters", "galaxy"]);
function clustered() {
  return ring.shape === "clusters";
}

//: **The category that joins the others stands in the middle** (INBOX 693:
//: "hubs central", and cross-cluster lines short). On the showcase notebook
//: one category (Ideas) is nearly all bridges: its notes link to four other
//: categories and hardly to each other. On the ring its lines crossed the
//: map to every far side; in the middle each runs one ring-radius. Chosen
//: when at least four categories are drawn and one has lines to three or
//: more others, more of them than it has inside itself; the one with the
//: most such lines wins.
function bridgeGroup(groups) {
  if (groups.length < 4) return null;
  let best = null;
  let most = 0;
  for (const group of groups) {
    let across = 0;
    let partners = 0;
    for (const other of groups) {
      if (other === group) continue;
      const count = ring.affinity.get(group < other ? `${group}\u0000${other}` : `${other}\u0000${group}`) || 0;
      across += count;
      if (count) partners += 1;
    }
    if (partners >= 3 && across > (ring.inner.get(group) || 0) && across > most) {
      most = across;
      best = group;
    }
  }
  return best;
}

//: mulberry32: small, fast and good enough for placing dots; the point is
//: that it is seeded, so a test (and a person) gets the same map twice.
function seededRandom(seed) {
  let a = seed >>> 0 || 1;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function setRingSeed(seed) {
  ring.seed = Number(seed) >>> 0;
  ring.turn = ring.seed ? -Math.PI / 2 + seededRandom(ring.seed ^ 0x9e3779b9)() * 2 * Math.PI : -Math.PI / 2;
}

//: **Each category's place, sized by the category, with an even gutter
//: between neighbours** (INBOX 693, the owner: "compact round clusters per
//: category ... packed evenly on a ring or grid with consistent gutters ...
//: aspect close to the viewport"). The places were evenly spaced angles on
//: one ring whose radius grew with the whole notebook, so a big category
//: crowded its neighbour and a small one sat in a wide gap. Now each category
//: is given a disc (`GROUP_DISC` times the root of its size: the area a
//: cluster of that many notes takes at the link length), and the ring is the
//: smallest ellipse round which every disc touches its neighbours' with
//: `GROUP_GUTTER` between them. The ellipse is as much wider than tall as
//: the canvas is (within `GROUP_STRETCH_MAX`), so the map fills the view it
//: is fitted to. Both in units of the link length (`unit`), so the sliders
//: and the notebook's size scale the whole arrangement together. Only as far
//: as the links back the categories (`groupGather`): on a notebook whose links
//: ignore them the ring stays round, because stretching it moved a 300-note
//: fixture's crossings 20% for no gain in fill.
//:
//: The numbers, measured on the showcase notebook (graph692.js, 1440x900):
//: discs of 46 and gutters of 70 left 97 world units between categories and
//: the lines between them 316 long on average; 28 and 30 brought those to
//: 61 and 217 with no two dots touching. The map's box came out about 0.7
//: of the canvas's shape when the ring was aimed at the canvas's shape
//: exactly (the clusters are rounder than their ring, and the centre pull
//: is round), so it is aimed `GROUP_ASPECT_GAIN` past it: 1.4 gave 0.81,
//: 1.8 gave 0.89.
const GROUP_DISC = 28;
const GROUP_GUTTER = 30;
const GROUP_ASPECT_GAIN = 1.8;
//: **Grouped, a note's repulsion reaches across its own cluster and no
//: further** (900 otherwise: see `distanceMax` at the force's build). Two
//: clusters a gutter apart pushed each other a whole cluster further, which
//: is what the gutter is for; the places (`groupAnchors`) now set the space
//: between categories and the charge only the space inside one.
const GROUPED_CHARGE_REACH = 250;

//: How much room a category's disc takes: its linked notes count whole, its
//: loose ones half (they sit in a row at the rim, `orbitUpdate`).
function groupDiscs(unit) {
  const weight = new Map();
  for (const node of nodes) weight.set(node.group, (weight.get(node.group) || 0) + (node.degree ? 1 : 0.5));
  const discs = new Map();
  for (const [group, w] of weight) discs.set(group, GROUP_DISC * Math.sqrt(w) * unit);
  return discs;
}

//: Places `radii` round an ellipse of axis ratio `e` (x over y) starting at
//: `turn`, each the given distance (`gaps`) from the one before along the
//: chord, and returns the angles and how far round the last one closes.
function ellipseWalk(rho, e, gaps) {
  const at = (theta) => [rho * e * Math.cos(theta), (rho / e) * Math.sin(theta)];
  const angles = [ring.turn];
  let theta = ring.turn;
  for (let i = 0; i < gaps.length - 1; i++) {
    const [x0, y0] = at(theta);
    let lo = 0;
    let hi = Math.PI;
    for (let k = 0; k < 30; k++) {
      const mid = (lo + hi) / 2;
      const [x1, y1] = at(theta + mid);
      if (Math.hypot(x1 - x0, y1 - y0) < gaps[i]) lo = mid;
      else hi = mid;
    }
    theta += hi;
    angles.push(theta);
  }
  const [xa, ya] = at(theta);
  const [xb, yb] = at(ring.turn);
  // How far the closing chord falls short of (positive) or overruns its gap.
  const closing = theta - ring.turn < 2 * Math.PI ? Math.hypot(xb - xa, yb - ya) - gaps[gaps.length - 1] : -1;
  return { angles, closing, at };
}

//: The ring for `gaps` (centre to centre, neighbour to neighbour, each plus
//: `extra`) on an ellipse of axis ratio `e`: the smallest one that closes.
function ringFor(gaps, e, extra) {
  const spaced = gaps.map((g) => g + extra);
  let lo = 0;
  let hi = spaced.reduce((a, b) => a + b, 0);
  for (let k = 0; k < 40; k++) {
    const rho = (lo + hi) / 2;
    if (ellipseWalk(rho, e, spaced).closing < 0) lo = rho;
    else hi = rho;
  }
  const walk = ellipseWalk(hi, e, spaced);
  walk.rho = hi;
  return walk;
}

//: Organic's category places: the base layout's ring, unchanged (INBOX
//: 443 (1)). Evenly spaced angles on a ring `width` out; a landscape map
//: stretches it along x and squashes it along y by the root of the aspect,
//: as far as the links back the categories (`groupGather`).
function groupAnchorsOrganic(width) {
  const groups = groupOrder();
  const anchors = new Map();
  if (groups.length < 2) return anchors;
  const aspect = world && Number.isFinite(world.aspect) && world.aspect > 0 ? Math.min(world.aspect, 1) : 1;
  const t = groupGather().t;
  const stretchX = 1 + (Math.min(ORGANIC_STRETCH_MAX, 1 / Math.sqrt(aspect)) - 1) * t;
  const squashY = 1 + (Math.max(1 / ORGANIC_STRETCH_MAX, Math.sqrt(aspect)) - 1) * t;
  groups.forEach((group, i) => {
    const angle = ring.turn + (2 * Math.PI * i) / groups.length;
    anchors.set(group, { x: Math.cos(angle) * width * stretchX, y: Math.sin(angle) * width * squashY, r: 0 });
  });
  return anchors;
}
const ORGANIC_STRETCH_MAX = 1.6;

function groupAnchors(unit) {
  if (!clustered()) return groupAnchorsOrganic(unit);
  const view =world && Number.isFinite(world.aspect) && world.aspect > 0 ? 1 / world.aspect : 1;
  const t = groupGather().t;
  const key = `${unit}|${ring.seed}|${view}|${t}`;
  if (ring.cache && ring.cache.key === key) return ring.cache.anchors;
  const all = groupOrder();
  const anchors = new Map();
  ring.cache = { key, anchors };
  if (all.length < 2) return anchors;
  const discs = groupDiscs(unit);
  const middle = bridgeGroup(all);
  const groups = middle ? all.filter((g) => g !== middle) : all;
  const radii = groups.map((g) => discs.get(g));
  const gutter = GROUP_GUTTER * unit;
  const gaps = radii.map((r, i) => r + radii[(i + 1) % radii.length] + gutter);
  const meanR = radii.reduce((a, b) => a + b, 0) / radii.length;
  if (groups.length === 2) {
    // Two categories: side by side along the canvas's longer side.
    const across = view >= 1 ? [1, 0] : [0, 1];
    anchors.set(groups[0], { x: (-across[0] * gaps[0]) / 2, y: (-across[1] * gaps[0]) / 2, r: radii[0] });
    anchors.set(groups[1], { x: (across[0] * gaps[0]) / 2, y: (across[1] * gaps[0]) / 2, r: radii[1] });
    return anchors;
  }
  //: How far the ring's nearest point must be from the middle when a
  //: category stands there: its disc, a gutter and the widest ring disc.
  const clearMiddle = middle ? discs.get(middle) + gutter + Math.max(...radii) : 0;
  let e = 1;
  let walk = null;
  // The ellipse's shape and size, together: the size so the ring closes
  // with every gutter even (and, round a middle category, as much wider
  // than even as clears it, shared by every gutter alike), the shape so the
  // map's box (the ring plus a disc's reach) is the canvas's shape. Three
  // rounds settle both.
  for (let round = 0; round < 3; round++) {
    walk = ringFor(gaps, e, 0);
    if (middle && walk.rho * Math.min(e, 1 / e) < clearMiddle) {
      let lo = 0;
      let hi = clearMiddle * 2 * Math.PI;
      for (let k = 0; k < 30; k++) {
        const mid = (lo + hi) / 2;
        if (ringFor(gaps, e, mid).rho * Math.min(e, 1 / e) < clearMiddle) lo = mid;
        else hi = mid;
      }
      walk = ringFor(gaps, e, hi);
    }
    const aimed = view >= 1 ? view * GROUP_ASPECT_GAIN : view / GROUP_ASPECT_GAIN;
    const target = Math.max(1 / GROUP_STRETCH_MAX, Math.min(GROUP_STRETCH_MAX, aimed));
    // Box width over height is (rho e + R) / (rho / e + R); solve for e.
    const want = 1 + (target - 1) * t;
    const r = meanR / walk.rho;
    // want (1/e + r) = e + r  ->  e^2 + e r (1 - want) - want = 0
    const b = r * (1 - want);
    e = Math.max(1 / GROUP_STRETCH_MAX, Math.min(GROUP_STRETCH_MAX, (-b + Math.sqrt(b * b + 4 * want)) / 2));
  }
  groups.forEach((group, i) => {
    const [x, y] = walk.at(walk.angles[i]);
    anchors.set(group, { x, y, r: radii[i] });
  });
  if (middle) anchors.set(middle, { x: 0, y: 0, r: discs.get(middle) });
  return anchors;
}
