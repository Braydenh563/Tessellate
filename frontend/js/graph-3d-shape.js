// graph-3d-shape.js: where everything stands in the 3D views of the notes (L-graph-2803), as numbers only: no drawing,
// no page, no notes' words. `galaxy` puts the best linked notes in the middle and the rest on orbits, `brain` puts each
// category on its own part of a brain, whose shape is made here from a few sums (no model file, so no licence). The
// camera, what it sees and which names have room are here too, so the graph (graph-3d.js) and the screensaver
// (screensaver-galaxy.js) turn the same picture, and node can test it (tests/test_graph_3d.py).
(() => {
  const TAU = Math.PI * 2;
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  //: The same roll for the same seed: a scene that is built again (a filter, a return to the tab) stands where it stood.
  function dice(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  //: A note's own roll, from its id: a note added beside it does not move it off its orbit.
  function idSeed(id) {
    let h = 2166136261;
    for (const c of String(id)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return h >>> 0;
  }

  // --- the galaxy ---------------------------------------------------------------
  const RINGS = [3, 9];
  const INNER = 0.13;
  const ringCount = (n) => clamp(Math.round(Math.sqrt(n) * 0.5), ...RINGS);
  const ringRadius = (k, rings) => INNER + (1 - INNER) * (rings > 1 ? k / (rings - 1) : 0);

  //: The categories, largest first: the order they take round every orbit, which is what makes them arms.
  function catOrder(nodes) {
    const count = new Map();
    for (const node of nodes) count.set(node.category ?? "", (count.get(node.category ?? "") || 0) + 1);
    return [...count].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
  }

  //: `nodes`: `{id, category, links, at}` (`at` in ms). Fills orbits from the middle outward, by links or newest first.
  function galaxy(nodes, by = "links") {
    const rank = (a, b) => (by === "age" ? b.at - a.at : b.links - a.links || b.at - a.at) || (a.id < b.id ? -1 : 1);
    const order = nodes.map((node, i) => ({ ...node, i })).sort(rank);
    const rings = Math.min(ringCount(order.length), Math.max(1, order.length));
    const total = Array.from({ length: rings }, (_, k) => ringRadius(k, rings)).reduce((sum, r) => sum + r, 0);
    const cats = new Map(catOrder(nodes).map(([name], i) => [name, i]));
    const at = new Float32Array(nodes.length * 3);
    const out = [];
    let from = 0;
    let share = 0;
    for (let k = 0; k < rings; k += 1) {
      const r = ringRadius(k, rings);
      share += r / total;
      const to = k === rings - 1 ? order.length : Math.max(from + 1, Math.round(order.length * share));
      const own = order.slice(from, to);
      from = to;
      if (!own.length) continue;
      out.push({ r, first: own[0], last: own[own.length - 1], count: own.length });
      own.sort((a, b) => cats.get(a.category ?? "") - cats.get(b.category ?? "") || (a.id < b.id ? -1 : 1));
      const gap = (1 - INNER) / Math.max(1, rings - 1);
      own.forEach((node, j) => {
        const roll = dice(idSeed(node.id));
        //: Alone in the middle, the one best linked note is the centre itself.
        const lone = k === 0 && own.length === 1;
        const far = lone ? 0 : r + (roll() - 0.5) * gap * 0.5;
        const a = ((j + 0.5 + (roll() - 0.5) * 0.5) / own.length) * TAU + k * 0.42;
        const lift = (roll() + roll() - 1) * (0.05 + 0.12 * Math.exp(-r * 4));
        at.set([Math.cos(a) * far, lone ? 0 : lift, Math.sin(a) * far], node.i * 3);
      });
    }
    return { at, rings: out };
  }

  //: The dust along the orbits, thick where notes are and in their colours; `tint` is a node's index, or -1 for plain.
  function dust(at, rings, count, seed = 7) {
    const roll = dice(seed);
    const n = at.length / 3;
    const pos = new Float32Array(count * 3);
    const tint = new Int32Array(count).fill(-1);
    for (let i = 0; i < count; i += 1) {
      const near = n && roll() < 0.55 ? Math.floor(roll() * n) : -1;
      if (near >= 0) {
        const [x, y, z] = at.subarray(near * 3, near * 3 + 3);
        const r = Math.hypot(x, z) + (roll() - 0.5) * 0.05;
        const a = Math.atan2(z, x) + (roll() + roll() - 1) * 0.34;
        pos.set([Math.cos(a) * r, y * 0.6 + (roll() - 0.5) * 0.03, Math.sin(a) * r], i * 3);
        tint[i] = near;
      } else {
        const ring = rings[Math.floor(roll() ** 0.7 * rings.length)] || { r: 0.5 };
        const r = ring.r + (roll() + roll() + roll() - 1.5) * 0.03;
        const a = roll() * TAU;
        pos.set([Math.cos(a) * r, (roll() + roll() - 1) * 0.02, Math.sin(a) * r], i * 3);
      }
    }
    return { pos, tint };
  }

  //: Stars all round, far enough off that turning moves them together.
  function stars(count, seed = 11) {
    const roll = dice(seed);
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i += 1) {
      const [y, a] = [roll() * 2 - 1, roll() * TAU];
      const flat = Math.sqrt(1 - y * y);
      const far = 9 + roll() * 6;
      pos.set([Math.cos(a) * flat * far, y * far, Math.sin(a) * flat * far], i * 3);
    }
    return pos;
  }

  // --- the brain ----------------------------------------------------------------
  const SMALLER = 1.06; // the front to back half length the sums below come to
  //: The folds: one wave bent by two others wanders as a brain's do. 0 deep in a groove, 1 on a ridge.
  function fold(x, y, z) {
    const bend = 1.7 * Math.sin(4.3 * y + 1.1 + 1.2 * Math.sin(3.1 * z)) + 1.5 * Math.sin(5.1 * z + 2.3 * x);
    return Math.min(1, Math.abs(Math.sin(8.5 * x + 6 * y + bend + 5.5 * z)) * 1.5);
  }
  //: One half's surface in the direction `d` (x across, y up, z to the front); `side` is -1 or 1.
  function half(d, side) {
    const [dx, dy, dz] = d;
    const inner = dx * side < 0;
    const narrow = 1 - 0.2 * Math.max(0, dz) ** 2 - 0.1 * Math.max(0, -dz) ** 2;
    let x = side * 0.035 + (inner ? dx * 0.05 : dx * 0.62 * narrow);
    let y = dy * (dy < 0 ? 0.46 : 0.66) * (1 - 0.1 * Math.max(0, dz));
    let z = dz * 0.98;
    let shade = 1;
    if (!inner) {
      //: The temporal lobe: a swelling low at the side, and the long groove over it.
      const lobe = Math.exp(-((dx * side - 0.72) ** 2 + (dy + 0.5) ** 2 + (dz - 0.28) ** 2) / 0.16);
      x += side * lobe * 0.05;
      y -= lobe * 0.13;
      z += lobe * 0.05;
      const groove = Math.exp(-(((dy + 0.2 - 0.3 * dz) / 0.06) ** 2)) * clamp((dz + 0.35) * 4, 0, 1) * clamp((0.85 - dz) * 5, 0, 1);
      const ridge = fold(x * side, y, z);
      const deep = 1 - 0.075 * (1 - ridge) - 0.09 * groove;
      [x, y, z] = [x * deep, y * deep, z * deep];
      shade = clamp(ridge - groove, 0, 1);
    } else shade = 0.55 * fold(0.2, y, z);
    return { at: [x / SMALLER, y / SMALLER + 0.08, z / SMALLER], shade };
  }
  //: Directions spread evenly over a ball (the golden angle).
  function spread(i, n) {
    const y = 1 - (2 * (i + 0.5)) / n;
    const flat = Math.sqrt(Math.max(0, 1 - y * y));
    const a = i * 2.399963229728653;
    return [Math.cos(a) * flat, y, Math.sin(a) * flat];
  }

  //: The points that draw the brain itself: both halves, the cerebellum under the back, the stem. `shade` 0 to 1.
  function brainCloud(count) {
    const roll = dice(23);
    const pos = [];
    const shade = [];
    const put = (at, tone) => { pos.push(...at); shade.push(tone); };
    const cortex = Math.round(count * 0.84);
    for (let i = 0; i < cortex; i += 1) {
      const d = spread(i, cortex);
      const one = half(d, d[0] < 0 ? -1 : 1);
      //: Fewer points in the grooves, so the folds are read from the points' own thickness.
      if (roll() > 0.25 + 0.75 * one.shade) continue;
      put(one.at, one.shade);
    }
    const back = Math.round(count * 0.12);
    for (let i = 0; i < back; i += 1) {
      const d = spread(i, back);
      const leaf = Math.abs(Math.sin(d[1] * 17));
      if (roll() > 0.3 + leaf) continue;
      const r = 1 - 0.05 * (1 - leaf);
      put([d[0] * 0.4 * r, -0.4 + d[1] * 0.2 * r, -0.56 + d[2] * 0.27 * r], 0.75 * leaf);
    }
    for (let i = 0; i < count * 0.04; i += 1) {
      const [t, a] = [roll(), roll() * TAU];
      const r = 0.105 - 0.045 * t;
      put([Math.cos(a) * r, -0.3 - 0.56 * t, -0.2 - 0.16 * t + Math.sin(a) * r], 0.6);
    }
    return { pos: Float32Array.from(pos), shade: Float32Array.from(shade) };
  }

  //: `n` places on the outside of the brain, evenly spread, a little proud of it.
  function brainSpots(n) {
    for (let many = Math.ceil(n * 1.35) + 6; ; many = Math.ceil(many * 1.2)) {
      const spots = [];
      for (let i = 0; i < many; i += 1) {
        const d = spread(i, many);
        const side = d[0] < 0 ? -1 : 1;
        //: Not at the seam between the halves nor right underneath, where a note would never be seen.
        if (d[0] * side < 0.16 || d[1] < -0.86) continue;
        spots.push(half(d, side).at.map((v) => v * 1.025));
      }
      if (spots.length >= n) return Array.from({ length: n }, (_, i) => spots[Math.floor((i * spots.length) / n)]);
    }
  }
  //: Cuts the places in two across their longest side, the categories in two by their count, until each has its own part:
  //: every part is one piece, and as big as its category.
  function parts(spots, cats, out) {
    if (cats.length === 1) {
      out.set(cats[0][0], spots);
      return out;
    }
    const total = cats.reduce((sum, [, count]) => sum + count, 0);
    let [cut, count] = [0, 0];
    while (cut < cats.length - 1 && (cut === 0 || count + cats[cut][1] / 2 <= total / 2)) count += cats[cut++][1];
    const span = [0, 1, 2].map((axis) => Math.max(...spots.map((p) => p[axis])) - Math.min(...spots.map((p) => p[axis])));
    const axis = span.indexOf(Math.max(...span));
    const sorted = [...spots].sort((a, b) => b[axis] - a[axis]);
    parts(sorted.slice(0, count), cats.slice(0, cut), out);
    return parts(sorted.slice(count), cats.slice(cut), out);
  }
  function brain(nodes) {
    const at = new Float32Array(nodes.length * 3);
    if (!nodes.length) return { at, rings: [] };
    const home = parts(brainSpots(nodes.length), catOrder(nodes), new Map());
    for (const [name, spots] of home) {
      const mid = [0, 1, 2].map((axis) => spots.reduce((sum, p) => sum + p[axis], 0) / spots.length);
      const off = (p) => Math.hypot(p[0] - mid[0], p[1] - mid[1], p[2] - mid[2]);
      const near = [...spots].sort((a, b) => off(a) - off(b));
      const own = nodes.map((node, i) => ({ node, i })).filter(({ node }) => (node.category ?? "") === name);
      own.sort((a, b) => b.node.links - a.node.links || (a.node.id < b.node.id ? -1 : 1));
      own.forEach(({ i }, j) => at.set(near[j], i * 3));
    }
    return { at, rings: [] };
  }

  // --- the camera ---------------------------------------------------------------
  const FOCAL = 1.25; // of the shorter side: a gentle perspective
  const NEAR = 0.05;
  const START = { galaxy: { yaw: 0.5, pitch: 0.62 }, brain: { yaw: -0.95, pitch: 0.24 }, islands: { yaw: 0.5, pitch: 0.55 }, city: { yaw: 0.62, pitch: 0.6 }, spiral: { yaw: 0.3, pitch: 0.3 }, ocean: { yaw: 0.4, pitch: 0.34 } };
  const camera = (kind) => ({ ...START[kind], dist: 3, x: 0, y: 0, z: 0 });

  //: What a camera makes of a point, on a view `w` by `h` whose middle is `cx`, `cy`: left, top and how far off.
  function lens(cam, view) {
    const [sy, cy, sp, cp] = [Math.sin(cam.yaw), Math.cos(cam.yaw), Math.sin(cam.pitch), Math.cos(cam.pitch)];
    const focal = FOCAL * Math.min(view.w, view.h);
    return {
      focal, cam, view, NEAR,
      turn: [cy, 0, -sy, -sy * sp, cp, -cy * sp, sy * cp, sp, cy * cp],
      see(x, y, z, out) {
        [x, y, z] = [x - cam.x, y - cam.y, z - cam.z];
        const flat = sy * x + cy * z;
        const depth = cam.dist - (sp * y + cp * flat);
        out[2] = depth;
        if (depth < NEAR) return false;
        out[0] = view.cx + ((cy * x - sy * z) * focal) / depth;
        out[1] = view.cy - ((cp * y - sp * flat) * focal) / depth;
        return true;
      },
    };
  }
  //: The nearest the camera may stand with every point `at` inside `room` (left, top, right, bottom), at its own angle.
  function fit(cam, view, at, room) {
    const [w, h] = [Math.max(40, room.right - room.left), Math.max(40, room.bottom - room.top)];
    const middle = { ...view, cx: (room.left + room.right) / 2, cy: (room.top + room.bottom) / 2 };
    const out = [0, 0, 0];
    //: The near side is drawn bigger, so the picture hangs to one side of the point looked at: its box is what is fitted.
    const drawn = (dist) => {
      const eye = lens({ ...cam, x: 0, y: 0, z: 0, dist }, middle);
      const box = [middle.cx, middle.cy, middle.cx, middle.cy];
      for (let i = 0; i < at.length; i += 3) {
        if (!eye.see(at[i], at[i + 1], at[i + 2], out)) return null;
        for (const k of [0, 1]) [box[k], box[k + 2]] = [Math.min(box[k], out[k]), Math.max(box[k + 2], out[k])];
      }
      return box;
    };
    const holds = (dist) => {
      const box = drawn(dist);
      return Boolean(box) && box[2] - box[0] <= w && box[3] - box[1] <= h;
    };
    let [lo, hi] = [1.3, 14];
    if (holds(lo)) hi = lo;
    for (let i = 0; i < 16 && hi - lo > 0.005; i += 1) {
      const mid = (lo + hi) / 2;
      if (holds(mid)) hi = mid;
      else lo = mid;
    }
    const [left, top, right, bottom] = drawn(hi) || [0, 0, middle.cx * 2, middle.cy * 2];
    return { dist: hi, cx: middle.cx * 2 - (left + right) / 2, cy: middle.cy * 2 - (top + bottom) / 2 };
  }
  //: The angles that bring a point to the front, a little above level.
  const facing = (x, y, z) => ({ yaw: Math.atan2(x, z), pitch: clamp(Math.atan2(y, Math.hypot(x, z) || 0.001) * 0.7 + 0.2, -1.2, 1.2) });
  const nearTurn = (from, to) => from + ((((to - from) % TAU) + TAU * 1.5) % TAU) - Math.PI;

  // --- the names ----------------------------------------------------------------
  //: Which names have room, in the order given: `{x, y, r, w, must, hold}` in view pixels. A name goes beside its dot, or under
  //: or over it, never over another name nor a dot marked `hold`; `must` (the note pointed at) is kept inside the view. The answer is
  //: `{of, x, y, w, h}` for each that has a place, at most `most` of them. None but a `must` goes under one of the `panels` over the map.
  function seat(list, view, most, high = 18, panels = []) {
    const cell = 64;
    const taken = new Map();
    const cells = function* (b) {
      for (let i = Math.floor(b.x / cell); i <= Math.floor((b.x + b.w) / cell); i += 1)
        for (let j = Math.floor(b.y / cell); j <= Math.floor((b.y + b.h) / cell); j += 1) yield i * 4099 + j;
    };
    const free = (b) => {
      for (const key of cells(b))
        for (const o of taken.get(key) || []) {
          if ((o.dot || o.panel) && (b.of.must || o.dot === b.of)) continue;
          if (b.x < o.x + o.w + 4 && o.x < b.x + b.w + 4 && b.y < o.y + o.h + 3 && o.y < b.y + b.h + 3) return false;
        }
      return true;
    };
    const hold = (box) => {
      for (const key of cells(box)) taken.set(key, [...(taken.get(key) || []), box]);
    };
    for (const { left, top, right, bottom } of panels) hold({ panel: true, x: left, y: top, w: right - left, h: bottom - top });
    for (const one of list) if (one.hold) hold({ dot: one, x: one.x - one.r, y: one.y - one.r, w: one.r * 2, h: one.r * 2 });
    const out = [];
    for (const one of list) {
      if (out.length >= most) break;
      const gap = one.r + 5;
      const [mid, half] = [one.y - high / 2, one.x - one.w / 2];
      const tries = [[one.x + gap, mid], [one.x - gap - one.w, mid], [half, one.y + gap], [half, one.y - gap - high]];
      //: The name of a part of the scene looks further round for room: an island nobody named is a riddle.
      if (one.part) for (const k of [1, 2, 3]) for (const [x, y] of tries.slice(0, 4)) tries.push([x, y - k * (high + 4)], [x, y + k * (high + 4)]);
      for (let [x, y] of tries) {
        if (one.must) [x, y] = [clamp(x, 4, Math.max(4, view.w - one.w - 4)), clamp(y, 4, Math.max(4, view.h - high - 4))];
        const box = { of: one, x, y, w: one.w, h: high };
        if (x < 4 || y < 4 || x + one.w > view.w - 4 || y + high > view.h - 4 || !free(box)) continue;
        hold(box);
        out.push(box);
        break;
      }
    }
    return out;
  }
  //: How many names a view this big carries before they are a crowd.
  const nameRoom = (view) => clamp(Math.round((view.w * view.h) / 40000), 6, 26);

  window.Graph3d = { TAU, clamp, dice, idSeed, catOrder, galaxy, dust, stars, brain, brainCloud, camera, lens, fit, facing, nearTurn, seat, nameRoom };
})();
