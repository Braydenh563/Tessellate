// atlas-geo.js: SVG helpers and the head, limb and ear geometry.
// Split out of atlas.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: The moods Atlas can show. `cue` is what the corner companion is told when
//: Atlas moves into it (think, cheer, startle or rest); the words are the
//: mark's tooltip.
const ATLAS_MOODS = {
  calm: { words: "", cue: "rest" },
  happy: { words: "pleased", cue: "cheer" },
  delighted: { words: "delighted", cue: "cheer" },
  laughing: { words: "laughing", cue: "cheer" },
  thinking: { words: "thinking", cue: "think" },
  curious: { words: "curious", cue: "rest" },
  surprised: { words: "surprised", cue: "startle" },
  confused: { words: "puzzled", cue: "rest" },
  sleepy: { words: "dozing", cue: "rest" },
  sad: { words: "a little sad", cue: "rest" },
  proud: { words: "proud of you", cue: "cheer" },
  shy: { words: "bashful", cue: "rest" },
  determined: { words: "on it", cue: "think" },
  love: { words: "fond of you", cue: "cheer" },
  worried: { words: "worried", cue: "rest" },
  //: The desk's two attitude faces (atlascat D4): a shake, a pout or a grumble leaves it miffed, a shrug a smirk.
  miffed: { words: "miffed", cue: "rest" },
  smirk: { words: "pleased with itself", cue: "rest" },
  //: Moods for moments the app has (L-general-8500): writing a while, a thumbs up on an answer, a big import or a long
  //: streak, a late evening at rest, and just after being thrown.
  focused: { words: "concentrating", cue: "think" },
  grateful: { words: "grateful", cue: "cheer" },
  awed: { words: "amazed", cue: "startle" },
  cosy: { words: "cosy", cue: "rest" },
  playful: { words: "feeling playful", cue: "cheer" },
};

function atlasMake(tag, attrs, parent) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs || {})) el.setAttribute(key, String(value));
  if (parent) parent.appendChild(el);
  return el;
}

//: A group that turns, scales or slides about a point of the drawing: the
//: point goes on the element itself, in the drawing's units, because
//: `transform-box: view-box` reads it in the element's own user space
//: (measured in Chromium: the viewBox's offset and any parent transform do
//: not move it), so one origin serves every crop of the same drawing.
function atlasPivot(el, x, y) {
  el.classList.add("atl-o");
  el.style.transformOrigin = `${x}px ${y}px`;
  return el;
}

function atlasGroup(parent, cls, pivot) {
  const g = atlasMake("g", cls ? { class: cls } : {}, parent);
  if (pivot) atlasPivot(g, pivot[0], pivot[1]);
  return g;
}

//: **A tapered stem from a centreline** (the design note's "one
//: silhouette"): `segs` is a run of cubic segments, each [x0 y0 c1x c1y c2x
//: c2y x1 y1], and `width(t)` the stem's full width along it (t from 0 at
//: the root to 1 at the tip). The centreline is sampled, offset both ways
//: along its normal, and each side is smoothed through its samples
//: (Catmull-Rom made into cubics), so a limb is one smooth closed path with
//: a round tip (`cap`) or a soft point. Limbs, locks, wisps, the chin hand,
//: the tail and the nebula strand all come from here, which is why they
//: match.
function atlasStemSides(segs, width, samples, shift) {
  const at = (s, t) => {
    const u = 1 - t;
    const x = u * u * u * s[0] + 3 * u * u * t * s[2] + 3 * u * t * t * s[4] + t * t * t * s[6];
    const y = u * u * u * s[1] + 3 * u * u * t * s[3] + 3 * u * t * t * s[5] + t * t * t * s[7];
    const dx = 3 * u * u * (s[2] - s[0]) + 6 * u * t * (s[4] - s[2]) + 3 * t * t * (s[6] - s[4]);
    const dy = 3 * u * u * (s[3] - s[1]) + 6 * u * t * (s[5] - s[3]) + 3 * t * t * (s[7] - s[5]);
    return [x, y, dx, dy];
  };
  const left = [];
  const right = [];
  const total = segs.length * samples;
  for (let i = 0; i <= total; i += 1) {
    const k = Math.min(segs.length - 1, Math.floor(i / samples));
    const t = i / total;
    const [x, y, dx, dy] = at(segs[k], (i - k * samples) / samples);
    const len = Math.hypot(dx, dy) || 1;
    const hw = width(t) / 2;
    const sh = shift ? shift(t) : 0;
    const cx = x - (dy / len) * sh;
    const cy = y + (dx / len) * sh;
    left.push([cx - (dy / len) * hw, cy + (dx / len) * hw]);
    right.push([cx + (dy / len) * hw, cy - (dx / len) * hw]);
  }
  return { left, right };
}

const atlasFix = (v) => Math.round(v * 100) / 100;

//: The point `t` of the way along a run of cubic segments, each segment an
//: equal share of `t`, as `atlasStemSides` samples them: where a speck sits
//: on a wisp, and what the shape test measures.
function atlasSegsAt(segs, t) {
  const k = Math.min(segs.length - 1, Math.floor(t * segs.length));
  const s = segs[k];
  const v = t * segs.length - k;
  const u = 1 - v;
  return [0, 1].map((i) => u * u * u * s[i] + 3 * u * u * v * s[2 + i] + 3 * u * v * v * s[4 + i] + v * v * v * s[6 + i]);
}

//: **The torso's taper** (L-world-class-873): its width at each height,
//: read off its left flank (every cubic drawn wholly left of the centre
//: line x 31, sampled 120 to a curve), so a lower body that leaves the
//: torso takes the torso's own width at the join and its outline carries
//: straight on. Below the flank it is the widest the hips get.
function atlasTorsoFlank(path) {
  const n = path.match(/-?[0-9.]+/g).map(Number);
  const half = [];
  let at = n.slice(0, 2);
  for (let i = 2; i + 5 < n.length; i += 6) {
    const p = [at, n.slice(i, i + 2), n.slice(i + 2, i + 4), n.slice(i + 4, i + 6)];
    at = p[3];
    if (Math.max(...p.map((q) => q[0])) >= 31) continue;
    for (let s = 0; s <= 120; s += 1) {
      const u = s / 120;
      const v = 1 - u;
      const k = [v * v * v, 3 * v * v * u, 3 * v * u * u, u * u * u];
      half.push([k.reduce((a, c, j) => a + c * p[j][1], 0), 31 - k.reduce((a, c, j) => a + c * p[j][0], 0)]);
    }
  }
  half.sort((a, b) => a[0] - b[0]);
  const widest = half.reduce((a, b) => (b[1] > a[1] ? b : a));
  const width = (y) => {
    for (let i = 1; i < half.length; i += 1) {
      if (half[i][0] >= y) {
        const [y0, h0] = half[i - 1];
        const [y1, h1] = half[i];
        return 2 * (h0 + ((h1 - h0) * (y - y0)) / Math.max(1e-6, y1 - y0));
      }
    }
    return 2 * widest[1];
  };
  return { width, widest };
}

//: A run of cubics cut to `t0`..`t1` (de Casteljau), for one part of a
//: wisp (INBOX 554): its segments, and `at`, the whole run's t at the
//: part's own t as `atlasStemSides` samples it (each segment an equal
//: share), so a part keeps the whole's widths and two parts meet flush.
function atlasSegsCut(segs, t0, t1) {
  const n = segs.length;
  const split = (c, u) => {
    const mix = (i, j) => [c[i] + (c[j] - c[i]) * u, c[i + 1] + (c[j + 1] - c[i + 1]) * u];
    const [a, b, d] = [mix(0, 2), mix(2, 4), mix(4, 6)];
    const e = [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u];
    const g = [b[0] + (d[0] - b[0]) * u, b[1] + (d[1] - b[1]) * u];
    const m = [e[0] + (g[0] - e[0]) * u, e[1] + (g[1] - e[1]) * u];
    return [[c[0], c[1], ...a, ...e, ...m], [...m, ...g, ...d, c[6], c[7]]];
  };
  const out = [];
  const spans = [];
  for (let k = 0; k < n; k += 1) {
    const g0 = Math.max(t0, k / n);
    const g1 = Math.min(t1, (k + 1) / n);
    if (g1 - g0 < 1e-6) continue;
    const u0 = g0 * n - k;
    const u1 = g1 * n - k;
    let c = segs[k];
    if (u1 < 1) c = split(c, u1)[0];
    if (u0 > 0) c = split(c, u0 / u1)[1];
    out.push(c);
    spans.push([g0, g1]);
  }
  const m = out.length;
  return {
    segs: out,
    at: (t) => {
      const k = Math.min(m - 1, Math.floor(t * m));
      return spans[k][0] + (t * m - k) * (spans[k][1] - spans[k][0]);
    },
  };
}

function atlasSmooth(pts) {
  const f = atlasFix;
  let d = "";
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    d += `C${f(p1[0] + (p2[0] - p0[0]) / 6)} ${f(p1[1] + (p2[1] - p0[1]) / 6)} ${f(p2[0] - (p3[0] - p1[0]) / 6)} ${f(p2[1] - (p3[1] - p1[1]) / 6)} ${f(p2[0])} ${f(p2[1])}`;
  }
  return d;
}

//: `round` closes both ends with a half circle bulging outward, for a stem
//: whose root shows: a wisp or a fringe lock (INBOX 550), where a flat
//: root read as a cut. `cap` rounds the tip alone. (Its arc used to have
//: the other sweep, so it bulged back into the stem, a notch half the
//: tip's width deep on every capped part: the chin hand, both tails and
//: their streams, his trail; atlasluster.js measured the outline turning
//: back on itself there. Both now bulge outward, the same sweep.)
function atlasStem(segs, width, { samples = 10, cap = true, shift = null, tip = null, round = false } = {}) {
  const { left, right } = atlasStemSides(segs, width, samples, shift);
  const f = atlasFix;
  const tipL = left[left.length - 1];
  const tipR = right[right.length - 1];
  const r = Math.hypot(tipL[0] - tipR[0], tipL[1] - tipR[1]) / 2;
  let end;
  if (tip) {
    //: The stem's direction at its end, from its last two centre points,
    //: and its left-hand normal (the side `left` is offset to), the frame
    //: a hand or a foot is drawn in.
    const n = left.length - 1;
    const cx = (tipL[0] + tipR[0]) / 2;
    const cy = (tipL[1] + tipR[1]) / 2;
    const px = (left[n - 1][0] + right[n - 1][0]) / 2;
    const py = (left[n - 1][1] + right[n - 1][1]) / 2;
    const len = Math.hypot(cx - px, cy - py) || 1;
    const d = [(cx - px) / len, (cy - py) / len];
    end = tip(tipL, tipR, d, [-d[1], d[0]]);
  } else if (round) {
    end = `A${f(r)} ${f(r)} 0 0 0 ${f(tipR[0])} ${f(tipR[1])}`;
  } else {
    end = cap && r > 0.05 ? `A${f(r)} ${f(r)} 0 0 0 ${f(tipR[0])} ${f(tipR[1])}` : `L${f(tipR[0])} ${f(tipR[1])}`;
  }
  const r0 = Math.hypot(left[0][0] - right[0][0], left[0][1] - right[0][1]) / 2;
  const back = round ? `A${f(r0)} ${f(r0)} 0 0 0 ${f(left[0][0])} ${f(left[0][1])}` : "";
  return `M${f(left[0][0])} ${f(left[0][1])}${atlasSmooth(left)}${end}${atlasSmooth(right.slice().reverse())}${back}Z`;
}

//: **Hands and feet** (the owner's read of rounds 3 and 4, INBOX 427:
//: "hands and feet"; the sprite sheet's small mittens with a thumb and its
//: little turned-out feet). Each is the end of its limb's own path, drawn
//: in place of the round cap from the stem's left tip round to its right,
//: so the limb stays one outline with no seam at the wrist or the ankle:
//: the edge layer strokes it once and the fill fills it once. Points are
//: in the stem's frame (forward along the limb, sideways along its left
//: normal), scaled by `k`, and `thumb` or `toe` says which side (+1 the
//: left normal, -1 the right) the thumb sticks out on, or the toes point
//: to. The hand: a palm a little wider than the wrist, two soft finger
//: swells at the end, and a thumb leaving the palm's inner side at a
//: third of its length. The foot: a sole at ankle height plus three, toes
//: out to one side and a small heel to the other.
function atlasTipShape(points, k) {
  return (tipL, tipR, d, L) => {
    const hw = Math.hypot(tipL[0] - tipR[0], tipL[1] - tipR[1]) / 2;
    const mx = (tipL[0] + tipR[0]) / 2;
    const my = (tipL[1] + tipR[1]) / 2;
    const at = ([fwd, side]) => {
      const sd = side > 0 ? hw + (side - 1) * k : side < 0 ? -hw + (side + 1) * k : 0;
      return [mx + d[0] * fwd * k + L[0] * sd, my + d[1] * fwd * k + L[1] * sd];
    };
    return atlasSmooth([tipL, ...points.map(at), tipR]);
  };
}

//: The side values: 1 and -1 are the wrist's own edges, more is out past
//: them (in units of `k`), and 0 the centre line.
//:
//: **Round 6, the owner: "fix and improve the arms".** At every size the
//: old hand read as a claw: its fingertips had a notch in them (two
//: swells, `[4.1, 0.5] [3.9, -0.2] [4.2, -0.9]`), and at 64 to 120px that
//: notch is two pixels and looks like a pincer. The hand is a mitten now:
//: the palm widens a little past the wrist, the fingers are one soft round
//: end, and the thumb leaves the palm's inner side clearly, a third of the
//: way along, so the shape says "hand" by its outline alone.
//:
//: **Round 8 (the owner's close-ups: "mitten blobs ... they should read as
//: small, shaped hands (a thumb, a slight finger split, tapered from the
//: wrist)").** The mitten was 4.45 long and 4.75 across at a 2.6 wrist, a
//: paddle twice the wrist's width. Now the palm leaves the wrist with no
//: step and widens only a little (to 0.4 past it), the fingers end in two
//: soft lobes with a split between them (0.45 deep: a crease, not the
//: claw's notch round 6 took out), and the thumb leaves the inner side at
//: a third of the length and ends in its own rounded tip, 4 long in all.
const ATLAS_HAND_POINTS = [
  [0.9, 1.15], [1.9, 1.3], [2.8, 1.2], [3.5, 1.0], [3.95, 0.6], [4.0, 0.22], [3.55, 0.02],
  [3.9, -0.22], [3.85, -0.62], [3.45, -0.9], [2.8, -1.0], [2.35, -1.15], [2.1, -1.75],
  [1.7, -2.15], [1.3, -2.05], [1.15, -1.55], [0.7, -1.05],
];

//: Round 7 (INBOX 430, the owner: "redesign the masculine limbs"): the
//: foot was a flat paddle, a sole three units deep with the toes five out
//: to the side, which read as a dark oval stuck under a stick. Now it is a
//: small soft foot that leaves the ankle with no step: the instep slopes
//: down and out to a rounded toe a little past the ankle, the sole is
//: shallow and the heel only a rounding of the ankle's back.
//: **Round 8** (the owner: "clumpy flat feet ... feet with a clear heel and
//: toe"): the instep slopes from the ankle to a rounded toe that tips up a
//: little at its end, the sole rises into an arch between the ball and the
//: heel, and the heel is its own rounded bump behind the ankle, so the
//: outline reads heel, arch, ball, toe.
//:
//: **Round 8, again** (the owner, of the sheet above: "the feet look like
//: they are facing the opposite direction"): a foot in profile, its toe
//: five units out to the side, read as pointing away from the body. The
//: figure faces us, so the foot does too: the toe comes forward (down the
//: drawing) and a little out, under the ankle, and the heel is the rounded
//: bump behind it on the inner side; the foot is 3.3 long and reaches 2.6
//: out, where it reached 4.75.
const ATLAS_FOOT_POINTS = [
  [0.8, 1.5], [1.6, 2.1], [2.4, 2.6], [3.0, 2.5], [3.25, 1.8], [3.3, 0.9], [3.15, 0.0],
  [2.9, -0.7], [2.6, -1.15], [2.35, -1.5], [1.9, -1.75], [1.35, -1.6], [0.8, -1.2],
];

//: Mirrored **and walked the other way round**: a tip is drawn from the
//: stem's left edge round to its right (`atlasTipShape`), so a mirror that
//: kept the order started on the wrong side, crossed the ankle and came
//: back, which drew the right foot apart from its leg (the owner: "the foot
//: on the right ... looks disconnected from the leg") and the left hand's
//: thumb the same way.
const atlasMirrorPoints = (pts) => pts.map(([fwd, side]) => [fwd, -side]).reverse();

const atlasHand = (thumb, k = 1) => atlasTipShape(thumb < 0 ? ATLAS_HAND_POINTS : atlasMirrorPoints(ATLAS_HAND_POINTS), k);

const atlasFoot = (toe, k = 1) => atlasTipShape(toe > 0 ? ATLAS_FOOT_POINTS : atlasMirrorPoints(ATLAS_FOOT_POINTS), k);

//: A limb that ends in a hand or a foot tapers to the wrist or ankle and
//: stops there; the shape takes over. No paw swell.
const atlasLimbTo = (root, end) => (t) => root - (root - end) * Math.min(1, t * 1.15) ** 0.9;

//: **A shaped limb** (round 7): the taper with a muscle's swell on it, a
//: calf or a forearm, `swell` units at `at` of the way down and gone either
//: side of it, so the limb narrows to a knee or an elbow and fills again
//: before the ankle or the wrist. A straight taper read as a tube.
const atlasLimbShaped = (root, end, at, swell) => (t) => root - (root - end) * t ** 0.8 + swell * Math.exp(-(((t - at) / 0.16) ** 2));

//: The stem's upper side alone, as an open path: the lighter leading edge
//: of a lock of the mane.
function atlasStemEdge(segs, width, samples) {
  const { right } = atlasStemSides(segs, width, samples);
  const f = atlasFix;
  return `M${f(right[0][0])} ${f(right[0][1])}${atlasSmooth(right)}`;
}

//: Star specks as one path: each a circle of two arcs, so a sky of them is
//: one node rather than thirty (the companion's figure pays per node).
function atlasSpecks(parent, list, cls = "atl-speck") {
  const f = atlasFix;
  const d = list.map(([x, y, r]) => `M${f(x - r)} ${f(y)}a${r} ${r} 0 1 0 ${f(2 * r)} 0a${r} ${r} 0 1 0 ${f(-2 * r)} 0`).join("");
  return atlasMake("path", { class: cls, d }, parent);
}

//: The lower body's weave (L742): 18 small specks along the dress and the trail, [t, across, r] like `dust`, in rows that never line up.
atlasSpecks.weave = () => Array.from({ length: 18 }, (_, i) => [0.28 + i * 0.037, ((i * 0.37) % 1 - 0.5) * 0.7, 0.07 + (i % 3) * 0.02]);

//: A width that eases from `a` at the root to `b` at the tip.
const atlasTaper = (a, b) => (t) => a + (b - a) * (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t));

//: The drawing's landmarks, in the companion's 64 by 92 box: a soft build
//: with a rounded oval head a little taller than wide, a third of the
//: height, sitting on the body with no neck (the owner: "it doesn't need
//: to be a large round head"; the ghostly sheet's head), the head from 8
//: to 38.4, the body to 73, the tendril legs to the soles' line at 90, the
//: raised hands at -7.
const ATLAS_GEO = {
  eyes: [[24.4, 27, 1], [37.6, 27, -1]],
  brows: [[24.4, 20.6, 1], [37.6, 20.6, -1]],
  cheeks: [[21.4, 32], [40.6, 32]],
  mouth: [31, 35.2],
  ear: [[21, 14], [41, 14]],
  hair: [31, 10],
  wisps: [[[28.6, 10, 29.2, 7, 30.2, 4.6, 31.4, 2.2], 3, 0.6], [[31.6, 9.6, 33.2, 6.4, 35.6, 4.2, 38.2, 3.4], 3.2, 0.6], [[34.6, 10.4, 36.6, 8.6, 38.8, 7.6, 41.2, 7.6], 2.6, 0.5]],
  //: The rings of light: three concentric ellipses about the head at cheek
  //: level, tilted, each with a planet or a glint on it, at [angle, size,
  //: colour]. Placed as the reference has them, unevenly.
  rings: [
    { r: 22, glints: [[174, 1.1, "amber"], [332, 0.7, "star"]] },
    { r: 29, glints: [[158, 1.7, "amber"], [349, 1, "pale"]] },
    { r: 36, glints: [[190, 1.45, "lilac"], [300, 1.15, "teal"], [96, 0.75, "star"]] },
  ],
  //: Tilted a little further (round 7, the owner: "tilt the celestial
  //: rings a little"): -11 degrees, where -5 read as level.
  ringFrame: { cx: 31, cy: 31, flat: 0.34, tilt: -11 },
  //: The constellation inside the body (round 6, the owner: "refine the
  //: atlas character chest stars, they should be faded constelations"): a
  //: small asterism across the chest and down the belly, the heart first
  //: (the mood's star), then the stars in the order the line visits them,
  //: [x, y, r, brightness]. Uneven, as a real one is: a short arc over the
  //: heart and a tail running down to the left, one branch to the right.
  constellation: [[31.2, 46.2, 0.72, 0.85], [27, 44.6, 0.5, 0.55], [24.8, 48.6, 0.42, 0.45], [34.6, 50.2, 0.55, 0.6], [32.4, 54.4, 0.5, 0.5], [28.6, 57, 0.42, 0.42], [36.4, 57.4, 0.38, 0.38]],
  //: The hairlines between them, by index: the arc over the heart, the
  //: tail and the branch. Not every star is joined to the heart, which is
  //: what made the old one read as a badge rather than a constellation.
  constellationLines: [[2, 1], [1, 0], [0, 3], [3, 4], [4, 5], [4, 6]],
  neck: [31, 37],
  feet: [31, 90],
  chin: [31, 30],
  shoulders: [[24.6, 41], [37.4, 41]],
  hips: [[27.2, 60], [34.8, 60]],
  tail: [34, 60],
};

//: The head: a soft oval a little taller than wide, fuller at the cheeks
//: than at the crown, the chin one gentle curve that runs into the body
//: (its outline stops at the cheeks, `ATLAS_HEAD_EDGE`, so there is no
//: chin line).
//: **An oval, not a ball** (INBOX 563, the owner: "the large round heads on
//: both the atlas avatars are giving fnaf and a little scary"): 24.5 wide
//: where it was 26.8, so it is 1.24 times as tall as wide (1.13 before),
//: widest at the cheekbones and tapering softly to the chin.
const ATLAS_HEAD_PATH = "M31 38.4C25.4 38.4 19.6 33.8 18.8 25.6C18.6 16.4 23.6 8 31 8C38.4 8 43.4 16.4 43.2 25.6C42.4 33.8 36.6 38.4 31 38.4Z";

//: The icon's tail: a short curl from under the right shoulder, star at the tip.
ATLAS_GEO.miniTail = atlasStem([[42, 47, 49, 46, 54, 40.5, 50.4, 36.2], [50.4, 36.2, 48, 33.6, 46.4, 32, 48.4, 29.4]],
  (t) => 5.6 - 4.4 * t, { samples: 12 });

//: The head's gloss: a thin crescent that follows the left temple, clear of the hairline and the brow.
ATLAS_GEO.browSheen = "M20.7 22.4Q20.9 17.4 24 14.2Q24.9 13.5 25.2 14.3Q22.7 17.6 21.9 22.3Q21.3 23.7 20.7 22.4Z";

const ATLAS_HEAD_EDGE = "M19.4 31C17.6 20.6 23 8 31 8C39 8 44.4 20.6 42.6 31";

//: The left ear: a wisp of flame that leaves the crown's shoulder, leans
//: out and back, its outer edge flicked into two small tongues, its tip
//: soft; inside it the inner ear, the same shape inset, filled with
//: galaxy. Its base is a curve inside the head. The right ear is the
//: mirror.
const ATLAS_EAR_L = atlasScalePath("M19.2 17C16.6 15.6 14.6 13.4 13.6 11.4C13.1 10.4 11.8 10 12 9.2C12.2 8.5 13.4 8.8 13.9 8.2C13.3 6.6 12.5 4.8 13.1 3.2C13.4 2.4 14.5 2.7 15 2.1C15.2 0.9 15.6 -0.3 16.5 -0.4C17.5 -0.5 18.2 1.2 18.9 2.6C20.6 6 23.2 8.8 27.2 11.2C24 11.8 21 13.8 19.2 17Z", 1.08, 23, 15.6);

const ATLAS_EAR_IN_L = atlasScalePath("M20.2 14.2C18.2 12.6 16.6 10.4 16.2 7.8C16 6.4 16.6 5.2 17.4 5.2C18.2 5.2 18.6 6.2 19 7C20.4 9.4 22.2 10.8 24.8 11.8C23 12.4 21.4 13.2 20.2 14.2Z", 1.08, 23, 15.6);

const ATLAS_EAR_TIP_L = [15.9, 0.1];

//: Scales a hand-drawn path about a point (only M, C, L, Q and Z appear in
//: the paths this is used on).
function atlasScalePath(d, k, cx, cy) {
  return d.replace(/([MCLQ])([^MCLQZ]*)/g, (m, cmd, body) => {
    const n = body.trim().split(/[\s,]+/).map(Number);
    return cmd + n.map((v, i) => +(i % 2 ? cy + (v - cy) * k : cx + (v - cx) * k).toFixed(2)).join(" ");
  });
}

//: Which look: Atlas's own setting when it is Masculine or Feminine
//: (Settings, Appearance, Atlas look). On Auto (the default) or with
//: nothing stored, it follows Face looks when that says Masculine or
//: Feminine; when that is Neutral it follows the look the person chose for
//: their own face (Profile, Your look), the one thing on the page that
//: says how they like a figure drawn; with neither it is the main look
//: (the owner: the male version is the main one; the feminine one is its
//: own look). `atlasLookReason()` says which of the four decided, for
//: Settings and the lab.
function atlasLook() {
  return atlasLookReason().look;
}

function atlasLookReason() {
  let own = null;
  try {
    own = prefs.get("atlas-look", null);
  } catch {
    own = null;
  }
  if (own === "feminine" || own === "masculine") return { look: own, reason: "chosen" };
  const faces = typeof appearancePref === "function" ? appearancePref("face-look", "mixed") : "mixed";
  if (faces === "feminine" || faces === "masculine") return { look: faces, reason: "face-looks" };
  let mine = null;
  try {
    mine = typeof ownNameMarkStyle === "function" ? ownNameMarkStyle().look : null;
  } catch {
    mine = null;
  }
  if (mine === "feminine" || mine === "masculine") return { look: mine, reason: "your-look" };
  return { look: "masculine", reason: "default" };
}

function atlasMirror(d) {
  //: Mirrors a path about x = 31 by reflecting every x. Only the commands
  //: `atlasStem` and the hand-drawn paths use (M, C, A, L, Z) appear, so
  //: the arc's sweep flag is the one flag to flip.
  return d.replace(/([MCLA])([^MCLAZ]*)/g, (m, cmd, body) => {
    const n = body.trim().split(/[\s,]+/).map(Number);
    if (cmd === "A") return `A${n[0]} ${n[1]} ${n[2]} ${n[3]} ${1 - n[4]} ${(62 - n[5]).toFixed(2)} ${n[6]}`;
    return cmd + n.map((v, i) => (i % 2 ? v : +(62 - v).toFixed(2))).join(" ");
  });
}

//: A soft swell toward the end of a limb: the mitten or the paw, rounder
//: than the limb above it, with no step where it starts.
const atlasPaw = (t, from, by) => (t <= from ? 0 : by * (1 - Math.cos(Math.PI * Math.min(1, (t - from) / (1 - from)))) / 2);

//: The limbs, each a soft tendril from a root inside the body (the second
//: reference sheet's ghostly base: "soft, tapering, tendril-like legs with
//: no feet ... arms the same soft tapered tendrils with rounded tips, and
//: the shoulders merge into the body"). Legs: from inside the hips, down
//: and drifting, curling a little at the tip. Arms: from the shoulder,
//: curving out and down to a rounded tip. The raised arms reach the
//: companion's hand line (-7) for hanging and cheering.
//: A limb's width: a taper from the root to a narrow ankle or wrist, then
//: the small rounded paw (the owner, of the curled tendril tips: "the
//: feet and hands are inverted weird").
const atlasLimbWidth = (root, paw) => (t) => root - (root - 1.4) * Math.min(1, t * 1.15) ** 0.9 + atlasPaw(t, 0.72, paw);

//: The legs differ: the left carries the weight, straight, the right
//: rests a little out and forward (a slight contrapposto), so the stance
//: is not a doll's.
//: The legs leave the hips at 58, inside the torso, and reach the ankle
//: at 87 with the foot's sole on the soles' line: a third of the height
//: is leg, as the sprite sheet's Stand has it (the torso used to run to 68
//: over legs that began at 61, so a fifth of the height showed as leg).
//: **Round 7, the legs redrawn** (the owner: "redesign the masculine limbs
//: (arms, hands, legs, feet)"; "less obviously built from separate
//: shapes"). They were two straight tubes, 6.2 wide at the hip and 2.6 at
//: the ankle, rooted at 58 just inside the torso's hem, whose round bottom
//: then sat across their tops like a lid. Now each leaves the hip higher,
//: at 54, deep in the torso, fuller (7), so the hip is one slope out of the
//: body; runs in a slight S, the knee a touch inward, the calf filling
//: again below it (`atlasLimbShaped`), to a slim 2.2 ankle; and ends in the
//: smaller foot above.
const ATLAS_LEG_L = atlasStem([[27.3, 54, 26, 66.4, 27.4, 76.4, 26.5, 87]], atlasLimbShaped(7, 2.2, 0.66, 0.55), { samples: 16, tip: atlasFoot(1, 1) });

const ATLAS_LEG_R = atlasStem([[34.7, 54, 36.8, 66.4, 37.4, 77, 38.3, 86.6]], atlasLimbShaped(7, 2.2, 0.66, 0.55), { samples: 16, tip: atlasFoot(-1, 1) });

//: The right arm hangs with its inner side toward the body, the viewer's
//: left, which is the stem's left normal: the thumb is on +1. The left
//: arm is this one mirrored, thumb and all.
//:
//: **The arm, rebuilt (round 6).** Measured on the full drawing: the old
//: arm's root was the torso's own edge (37.6, 40.6), so the shoulder showed
//: as a notch between the chin and the arm, and a 4.8 to 2.2 taper over 14
//: units made a thin tube with a knob on it. Now the root is inside the
//: chest (35.8), under the chin, so the shoulder is one slope out of the
//: body; the arm is fuller at the shoulder (5.8) and tapers to a 2.6 wrist
//: along a gentle outward curve with the elbow's bend in it, so it hangs a
//: little away from the belly rather than stuck to it; and the hand is 15%
//: larger, enough to read as a hand in the 64px companion.
//: Round 7: the shoulder fuller still (6.6) and deeper in the chest, so
//: no seam shows where it leaves the body; a forearm's swell below the
//: elbow and a slimmer wrist (2.3); the hand a little smaller (1.05), the
//: mitten in proportion to the wrist rather than a paddle on a stick.
const ATLAS_ARM_R = atlasStem([[35.2, 40.6, 40.6, 41.4, 44, 46.4, 45, 54]], atlasLimbShaped(6.6, 2.3, 0.62, 0.4), { samples: 16, tip: atlasHand(1, 1.05) });

//: Raised, the inner side is the right normal.
const ATLAS_HOLD_R = atlasStem([[35.6, 41, 46.4, 34.4, 53, 16.6, 53, -2.2]], atlasLimbShaped(6.6, 2.3, 0.62, 0.4), { samples: 18, tip: atlasHand(-1, 1.05) });

const ATLAS_LIMBS = {
  legs: [["l", ATLAS_LEG_L], ["r", ATLAS_LEG_R]],
  arms: [["l", atlasMirror(ATLAS_ARM_R)], ["r", ATLAS_ARM_R]],
  holds: [["l", atlasMirror(ATLAS_HOLD_R)], ["r", ATLAS_HOLD_R]],
};

//: The body: one soft outline from under the chin, out round the belly,
//: in at the waist and flaring just enough at the hips for the tendril
//: legs to grow out of it.
const ATLAS_TORSO_PATH = "M25.4 35.6C22 41 20.8 47.4 21.6 53.4C22.4 57.4 24 60.6 26.8 62.6C29.4 64.4 33.8 64.4 36.4 62.6C39.2 60.6 40.8 57.4 41 53.4C41.2 47.4 39.8 41 36.6 35.6Z";

//: The torso's outline without its hem: the path's first two curves (down
//: the left flank to the hem's corner) and its last two (from the other
//: corner up the right flank), as two open strokes. Both torsos are drawn
//: the same way, five curves from the left shoulder round to the right.
function atlasTorsoEdge(d) {
  const start = d.match(/^M[^C]+/)[0];
  const curves = d.match(/C[^CZ]+/g);
  const at = (c) => c.trim().split(/[\s,]+/).slice(-2).join(" ");
  //: The hem is the middle curve: five for hers, seven for his shoulder arcs.
  const h = (curves.length - 1) / 2;
  return `${start}${curves.slice(0, h).join("")}M${at(curves[h])}${curves.slice(h + 1).join("")}`;
}

//: Thinking, a hand at the chin (the reference sheet): the right arm bent
//: up, drawn over the face in the head's own group.
//: The elbow drops outside the ribs, the fist sits under the chin and one finger lies along the jaw:
//: a stub straight from the shoulder read as a lump on the chest.
const ATLAS_CHIN_HAND = [
  atlasStem([[38.2, 42.6, 44, 43.8, 49.4, 47.6, 47.4, 49.8], [47.4, 49.8, 45.4, 51.8, 43.6, 43.4, 39.6, 37.6]], atlasLimbWidth(4.4, 3), { samples: 14 }),
  atlasStem([[41, 38.8, 39.8, 37.4, 38, 36.8, 35.8, 37.4]], atlasLimbWidth(4.4, 3.4), { samples: 8 }),
  atlasStem([[40.6, 37.4, 42, 35.2, 42.6, 33, 42.2, 30.6]], atlasLimbWidth(2.6, 1.9), { samples: 8 }),
].join("");

//: **A jointed arm** (INBOX 564, the owner: "fix how the arms connect to
//: the atlas bodies and how they are used in transitions"). An arm is two
//: drawn segments, shoulder to elbow and elbow to wrist, and the shoulder's
//: turn is its group's (the CSS's angle, eased by the rig). The elbow and
//: the wrist bend the outline itself, so the arm stays one smooth stem at
//: any bend, with no seam: the forearm and the wrist's handle turn by the
//: elbow's `bend` about the elbow, the two handles either side of the
//: elbow by half of it (so the curve keeps one tangent through the joint),
//: and the last handle by the `wrist` as well, which turns the hand. Both
//: in degrees, clockwise on screen.
function atlasTurnAbout(p, c, deg) {
  const a = (deg * Math.PI) / 180;
  const [dx, dy] = [p[0] - c[0], p[1] - c[1]];
  return [c[0] + dx * Math.cos(a) - dy * Math.sin(a), c[1] + dx * Math.sin(a) + dy * Math.cos(a)];
}

function atlasArmSegs(segs, bend, wrist) {
  const [s0, s1] = segs;
  const E = [s0[6], s0[7]];
  const c2 = atlasTurnAbout([s0[4], s0[5]], E, bend / 2);
  const c3 = atlasTurnAbout([s1[2], s1[3]], E, bend / 2);
  const W = atlasTurnAbout([s1[6], s1[7]], E, bend);
  const c4 = atlasTurnAbout(atlasTurnAbout([s1[4], s1[5]], E, bend), W, wrist);
  return [[s0[0], s0[1], s0[2], s0[3], ...c2, ...E], [...E, ...c3, ...c4, ...W]];
}

function atlasArmPath(rig, bend, wrist) {
  return atlasStem(bend || wrist ? atlasArmSegs(rig.segs, bend, wrist) : rig.segs, rig.width, { samples: 14, tip: rig.hand });
}

//: Where the hand went: the transform that carries what the rest hand
//: holds (a bell, a cast's stars) to the bent arm's hand, as an SVG attribute.
//: `from` is the geometry the held thing was drawn at, when the arm is now drawn to a mood's pose.
function atlasArmHand(rig, bend, wrist, from = rig, spin = 0) {
  const W0 = [from.segs[1][6], from.segs[1][7]];
  const [, b] = atlasArmSegs(rig.segs, bend, wrist);
  const f = atlasFix;
  return `translate(${f(b[6] - W0[0])} ${f(b[7] - W0[1])}) rotate(${f(bend + wrist + spin)} ${W0[0]} ${W0[1]})`;
}

//: **A mood's arms** (L-general-8500, "tell the moods apart"). Turning two hanging arms about their shoulders
//: gave every quiet mood the same stance, so a mood that has a gesture of its own draws the arm to it instead:
//: [elbow, wrist] for the right arm (`atlasPoseGeo.shapes`), the left being its mirror about the body's middle (x = 31). The shoulder is
//: each look's own, so the root never leaves the torso; no node is added, only the stem's outline changes.
//: Mood: [right, left]. A mood not named keeps its turned arms (the chin hand, the wave, the raised hands).
const ATLAS_MOOD_ARMS = {
  love: ["heart", "heart"], shy: ["together", "together"], worried: ["close", "close"], proud: ["hips", "hips"],
  determined: ["fist", "hips"], laughing: ["middle", "open"], miffed: ["huff", "huff"], smirk: [null, "hips"],
  focused: ["type", "type"], grateful: ["heart", "open"], awed: ["cheek", "cheek"], cosy: ["middle", "middle"], playful: ["open", "hips"],
  listen: ["ear", null],
  //: Where a reach ends (`atlasRigFrame.reaches`): at the mouth, the nose, the crown, over the eyes, round himself.
  sip: ["lips", null], achoo: ["nose", null], puzzle: ["crown", null], palm: ["eyes", null], hold: ["wrap", "wrap"],
  rub: ["lid", null], spoon: ["fore", "lap"], blow: ["fore", null], knit: ["needle", "needle"],
};

//: The arm's two segments bent to a mood's [elbow, wrist], from the same shoulder; null when this side keeps its rest shape.
function atlasPoseGeo(rig, mood, side) {
  const name = ATLAS_MOOD_ARMS[mood]?.[side === "r" ? 0 : 1];
  if (!rig || !name) return null;
  const at = (p) => (side === "r" ? p : [62 - p[0], p[1]]);
  const [E, W] = atlasPoseGeo.shapes[name].map(at);
  const S = [rig.segs[0][0], rig.segs[0][1]];
  const mix = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  const lean = [(W[0] - S[0]) / 6, (W[1] - S[1]) / 6];
  const upper = [...S, ...mix(S, E, 1 / 3), E[0] - lean[0], E[1] - lean[1], ...E];
  const fore = [...E, E[0] + lean[0], E[1] + lean[1], ...mix(W, E, 1 / 3), ...W];
  return { segs: [upper, fore], width: rig.width, hand: rig.hand };
}

atlasPoseGeo.shapes = {
  heart: [[41.5, 48], [33, 46.5]],
  together: [[40, 49.5], [32.3, 54]],
  close: [[40.5, 49], [33, 43.5]],
  hips: [[45, 46.5], [38.5, 54]],
  fist: [[45, 46], [42.5, 37.5]],
  middle: [[41.5, 50], [32.5, 53]],
  huff: [[40, 49.5], [42.5, 57.5]],
  open: [[45.5, 45.5], [48.5, 38.5]],
  type: [[46, 49], [44, 41]],
  cheek: [[44.5, 46.5], [40, 38.8]],
  ear: [[46.5, 41.5], [42.5, 31.5]],
  lips: [[44.5, 47.5], [33.6, 38.6]],
  nose: [[45, 45], [32.6, 34]],
  crown: [[49, 33], [41.5, 17.5]],
  eyes: [[46.5, 38.5], [25.5, 27.5]],
  lid: [[47, 38], [37.2, 28.4]],
  fore: [[45.5, 54], [40.6, 50.4]],
  lap: [[42, 51.5], [32.5, 54.5]],
  needle: [[44, 51.5], [38, 52]],
  wrap: [[42, 51], [24.5, 46.5]],
};

//: A stem part way (`k`, 0 to 1) from one arm to another: the two have the same handles, so every point goes straight across.
atlasPoseGeo.mix = function atlasMixGeo(a, b, k) {
  return { ...a, segs: a.segs.map((seg, i) => seg.map((v, n) => v + (b.segs[i][n] - v) * k)), mid: true };
};

//: A soft lobe for a hem's end (her dress's, his cloak's): a little
//: longer than it is wide, fuller on the side it curls from, leaving each
//: side along it, so nothing on the outline is a corner.
function atlasHemTip(tipL, tipR, d) {
  const r = Math.hypot(tipR[0] - tipL[0], tipR[1] - tipL[1]) / 2;
  const pts = [tipL];
  for (let i = 1; i < 16; i += 1) {
    const u = i / 16;
    const k = r * 1.1 * Math.sin(Math.PI * u) ** 0.6 * (1 + 0.3 * (1 - 2 * u));
    pts.push([tipL[0] + (tipR[0] - tipL[0]) * u + d[0] * k, tipL[1] + (tipR[1] - tipL[1]) * u + d[1] * k]);
  }
  pts.push(tipR);
  return atlasSmooth(pts);
}

//: The paths generated per look: the tail's ribbon (the owner: "a stream
//: of cosmic water or a ribbon like pokemon tail ... not as furry but
//: kinda at the same time"): one continuous tapered stem, and inside it
//: two narrower streams, a pale one and a lilac one, whose centrelines
//: weave from side to side across it out of phase, so the ribbon reads as
//: twisted silk and water; the mane's locks; and, for both, the small
//: tuft of wisps on the crown.
//: **Tuning** (the avatar lab, `tools/avatar-lab.html`): a page may set
//: `window.ATLAS_TUNE` before atlas.js loads, or set it and call `atlasBuild()`
//: and `atlasRepaint()` afterwards, to try values without editing this file. Every key is
//: optional; the defaults are the drawing as designed:
//:
//:   bodyWidth      1     the torso's width about its centre line
//:   headSize       1     the head, ears and mane about the neck
//:   tailLength     1     the tail's reach from its root
//:   tailCurl       0     degrees the tail's last sweep turns (+ is up)
//:   strandOpacity  1     the galaxy strand and its coil
//:   starSize       1     the chest constellation's heart star
//:   lockCount      0     the mane's locks (0 is the look's own count)
//:   colours        {}    CSS palette overrides on the drawing:
//:                        hi, lt, md, dp, rim, navy, glow, line, blush
//:
//: The geometry that depends on these is built by `atlasBuild`, once at
//: load; the rest are custom properties set on each drawing (`atlasDraw`).
const ATLAS_TUNE_DEFAULTS = { bodyWidth: 1, headSize: 1, tailLength: 1, tailCurl: 0, strandOpacity: 1, starSize: 1, lockCount: 0, colours: {} };

const ATLAS_TUNE_COLOURS = ["hi", "lt", "md", "dp", "rim", "navy", "glow", "line", "blush"];

function atlasTune() {
  const given = (typeof window !== "undefined" && window.ATLAS_TUNE && typeof window.ATLAS_TUNE === "object") ? window.ATLAS_TUNE : {};
  const tune = { ...ATLAS_TUNE_DEFAULTS };
  for (const key of Object.keys(ATLAS_TUNE_DEFAULTS)) {
    if (key === "colours") continue;
    const v = Number(given[key]);
    if (given[key] !== undefined && Number.isFinite(v)) tune[key] = v;
  }
  tune.colours = {};
  for (const key of ATLAS_TUNE_COLOURS) if (typeof given.colours?.[key] === "string") tune.colours[key] = given.colours[key];
  return tune;
}

const ATLAS_WISPS = ATLAS_GEO.wisps.map(([seg, w0, w1]) => atlasStem([seg], atlasTaper(w0, w1), { samples: 8, cap: false }));
