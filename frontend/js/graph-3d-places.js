// graph-3d-places.js: four more scenes of the notes, as numbers only (no drawing, no page; tests/test_graph_scenes.py runs
// it in node). Each reads one thing off the notebook that the others do not: Islands how well a category's notes hold
// together, City how long each note is and how lately it was changed, Spiral the time of year each was written, Ocean how
// long each has been left alone. A scene is `{at, rings, faces, points, lines, signs, foot}`: where the notes stand, the solid
// parts (`{pos, tint, light}`, three corners a face), the small lights, thin lines, the words that stand in it, and for a
// note with a body its foot. `tint` is a note's index, whose colour the part takes, or one of `S.TONE`.
(() => {
  const S = window.Graph3d;
  const { TAU, clamp, dice, idSeed, catOrder } = S;
  const DAY = 86400000;
  const TONE = { land: -1, water: -2, floor: -3, light: -4 };
  const GOLDEN = 2.399963229728653;
  const byName = (a, b) => (a < b ? -1 : 1);

  //: The faces of a scene, added a triangle at a time. `light` is how much of the sun each gets, by the way it looks (two
  //: walls of a corner are never lit alike), `shade` what each corner adds to it, so a wall is darker at its foot.
  //: `closed`: every face is seen from its front alone (its corners run left about), so the painters leave out the backs.
  const SUN = [0.2, 0.76, 0.62];
  function solid({ closed = false, up = false } = {}) {
    const [pos, tint, light, whose, shade] = [[], [], [], [], []];
    return {
      //: `own`: the note this is a part of, which goes when the note does (the time slider); most parts are no note's.
      face(a, b, c, tone, lift = 0, own = -1, dim = null) {
        if (up && (b[2] - a[2]) * (c[0] - a[0]) < (b[0] - a[0]) * (c[2] - a[2])) [b, c] = [c, b];
        const [u, v] = [b.map((n, k) => n - a[k]), c.map((n, k) => n - a[k])];
        const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
        const long = Math.hypot(...n) || 1;
        pos.push(...a, ...b, ...c);
        tint.push(tone);
        whose.push(own);
        shade.push(...(dim || [0, 0, 0]));
        light.push(clamp(0.5 + 0.5 * Math.abs((n[0] * SUN[0] + n[1] * SUN[1] + n[2] * SUN[2]) / long) + lift, 0, 1.3));
      },
      quad(a, b, c, d, tone, lift, own, dim = null) {
        this.face(a, b, c, tone, lift, own, dim && [dim[0], dim[1], dim[2]]);
        this.face(a, c, d, tone, lift, own, dim && [dim[0], dim[2], dim[3]]);
      },
      done: () => ({
        closed, shade: Float32Array.from(shade), pos: Float32Array.from(pos),
        tint: Int32Array.from(tint), light: Float32Array.from(light), whose: Int32Array.from(whose),
      }),
    };
  }
  //: Small lights: `{pos, tint, size, alpha}`, one number run each.
  function lights() {
    const [pos, tint, size, alpha, whose] = [[], [], [], [], []];
    return {
      put(at, tone, big, a, own = -1) { pos.push(...at); tint.push(tone); size.push(big); alpha.push(a); whose.push(own); },
      done: () => ({ pos: Float32Array.from(pos), tint: Int32Array.from(tint), size: Float32Array.from(size), alpha: Float32Array.from(alpha), whose: Int32Array.from(whose) }),
    };
  }
  //: The notes of each category, largest category first, best linked note first: `[name, [index]]`.
  function groups(nodes) {
    const own = new Map(catOrder(nodes).map(([name]) => [name, []]));
    nodes.forEach((node, i) => own.get(node.category ?? "").push(i));
    for (const list of own.values()) list.sort((a, b) => nodes[b].links - nodes[a].links || byName(nodes[a].id, nodes[b].id));
    return [...own];
  }
  //: Round pieces of the radii given, side by side without touching: each where it is nearest the pieces it is tied to.
  function pack(radii, ties, gap) {
    const placed = [];
    const EDGE = 40; // with very many, a piece looks for its place beside the last ones only: they are the shore by then
    for (let i = 0; i < radii.length; i += 1) {
      const kin = placed.map((p, j) => ({ ...p, w: ties(i, j) })).filter((p) => p.w);
      const sum = kin.reduce((t, p) => t + p.w, 0);
      const [px, pz] = sum ? [kin.reduce((t, p) => t + p.x * p.w, 0) / sum, kin.reduce((t, p) => t + p.z * p.w, 0) / sum] : [0, 0];
      let best = i ? null : { x: 0, z: 0, r: radii[0] };
      const beside = (hosts) => { for (const o of hosts) for (let k = 0; k < 24; k += 1) {
        const a = (k / 24) * TAU + i;
        const reach = o.r + radii[i] + gap;
        const spot = { x: o.x + Math.cos(a) * reach, z: o.z + Math.sin(a) * reach, r: radii[i] };
        if (placed.some((p) => Math.hypot(p.x - spot.x, p.z - spot.z) < p.r + spot.r + gap * 0.98)) continue;
        spot.cost = Math.hypot(spot.x, spot.z) + 0.35 * Math.hypot(spot.x - px, spot.z - pz);
        if (!best || spot.cost < best.cost) best = spot;
      } };
      beside(placed.slice(-EDGE));
      if (!best) beside(placed);
      placed.push(best);
    }
    const far = Math.max(...placed.map((p) => Math.hypot(p.x, p.z) + p.r), 0.001);
    return { placed, scale: 1 / far };
  }
  const between = (nodes, pairs) => {
    const tied = new Map();
    for (const [a, b] of pairs) {
      const key = [nodes[a].category ?? "", nodes[b].category ?? ""].sort().join("\n");
      tied.set(key, (tied.get(key) || 0) + 1);
    }
    return (a, b) => tied.get([a, b].sort().join("\n")) || 0;
  };

  // --- islands --------------------------------------------------------------------
  //: Every category an island as big as its share. A note stands as high as it is linked, so what holds together is a
  //: mountain; one with no links lies on the water off its own island. Links from island to island are bridges.
  function islands(nodes, pairs = []) {
    const at = new Float32Array(nodes.length * 3);
    const own = groups(nodes);
    if (!own.length) return { at, rings: [] };
    const tied = between(nodes, pairs);
    const lands = own.map(([name, list]) => {
      const dry = list.filter((i) => nodes[i].links > 0);
      const adrift = list.filter((i) => !(nodes[i].links > 0));
      const land = 0.9 * Math.sqrt(dry.length + 1.4);
      const lanes = Math.ceil(adrift.length / Math.max(6, land * 5));
      return { name, dry, adrift, land, lanes, r: land + (lanes ? 0.55 + lanes * 0.75 : 0.35) };
    });
    const { placed, scale } = pack(lands.map((l) => l.r), (i, j) => tied(lands[i].name, lands[j].name), 0.5);
    const most = Math.max(1, ...nodes.map((n) => n.links));
    const [mesh, spray, signs] = [solid({ closed: true, up: true }), lights(), []];
    const seaAt = 1.12;
    lands.forEach((land, li) => {
      const { x: cx, z: cz } = placed[li];
      const roll = dice(idSeed(`island ${land.name}`));
      const [p1, p2] = [roll() * TAU, roll() * TAU];
      const shore = (a) => land.land * (1 + 0.1 * Math.sin(a * 2 + p1) + 0.07 * Math.sin(a * 3 + p2));
      const dots = land.dry.map((i, j) => {
        const r = land.land * 0.86 * Math.sqrt((j + (land.dry.length > 1 ? 0.35 : 0)) / Math.max(1, land.dry.length));
        const a = j * GOLDEN + p1;
        const edge = (r / land.land) * shore(a);
        return { i, x: Math.cos(a) * edge, z: Math.sin(a) * edge, up: 0.2 + land.land * 0.62 * Math.sqrt(nodes[i].links / most) };
      });
      //: The ground: at each place the height of the notes round it, down to the water at the shore.
      const height = (x, z) => {
        let [sum, weight] = [0.12, 0.25];
        for (const d of dots) {
          const w = 1 / (0.12 + ((d.x - x) ** 2 + (d.z - z) ** 2) ** 1.5);
          sum += d.up * w;
          weight += w;
        }
        const out = Math.hypot(x, z) / shore(Math.atan2(z, x));
        return (sum / weight) * clamp((1.02 - out) * 1.7, 0, 1);
      };
      const put = (x, y, z) => [(cx + x) * scale, y * scale, (cz + z) * scale];
      for (const d of dots) at.set(put(d.x, height(d.x, d.z) + 0.16, d.z), d.i * 3);
      const [rings, round] = [clamp(Math.round(2 + land.land * 1.3), 3, 11), clamp(Math.round(10 + land.land * 4), 12, 44)];
      const grid = Array.from({ length: rings + 1 }, (_, k) => Array.from({ length: round }, (_, m) => {
        const a = ((m + (k % 2) * 0.5) / round) * TAU;
        const r = (k / rings) * shore(a) * (k === rings ? 1.03 : 1);
        const [x, z] = [Math.cos(a) * r, Math.sin(a) * r];
        const y = k === rings ? -0.12 : height(x, z) + (roll() - 0.5) * 0.1;
        return put(x, y, z);
      }));
      const tint = (land.dry[0] ?? land.adrift[0]);
      for (let k = 0; k < rings; k += 1) for (let m = 0; m < round; m += 1) {
        const [o, odd] = [(m + 1) % round, k % 2];
        const [a, b, c, d] = [grid[k][m], grid[k][o], grid[k + 1][m], grid[k + 1][o]];
        const tone = k === rings - 1 ? TONE.land : tint;
        if (k) mesh.face(a, b, odd ? d : c, tone);
        mesh.face(odd ? a : b, c, d, tone);
      }
      land.adrift.forEach((i, j) => {
        const lane = j % land.lanes;
        const a = (j / land.adrift.length) * TAU + p2 + lane * 0.3;
        const r = land.land + 0.6 + (lane + roll() * 0.35) * 0.75;
        at.set(put(Math.cos(a) * r, 0.08, Math.sin(a) * r), i * 3);
      });
      const top = Math.max(0.3, ...dots.map((d) => d.up));
      signs.push({ at: put(0, top + 0.75, 0), text: land.name, list: own[li][1] });
      for (let k = 0; k < 40 + land.land * 14; k += 1) {
        const a = roll() * TAU;
        spray.put(put(Math.cos(a) * shore(a) * (1.05 + roll() * 0.05), 0.02, Math.sin(a) * shore(a) * (1.05 + roll() * 0.05)), TONE.light, 0.008, 0.5);
      }
    });
    const roll = dice(31);
    for (let k = 0; k < 1500; k += 1) {
      const [r, a] = [Math.sqrt(roll()) * seaAt, roll() * TAU];
      spray.put([Math.cos(a) * r, -0.004, Math.sin(a) * r], TONE.water, 0.006 + 0.008 * roll(), 0.2 + 0.4 * roll());
    }
    disc(mesh, seaAt, -0.012, TONE.water);
    return { at, rings: [], faces: mesh.done(), points: spray.done(), signs };
  }
  function disc(mesh, r, y, tone, parts = 60) {
    const spot = (k) => [Math.cos((k / parts) * TAU) * r, y, Math.sin((k / parts) * TAU) * r];
    for (let k = 0; k < parts; k += 1) mesh.face([0, y, 0], spot(k + 1), spot(k), tone, -0.1);
  }

  // --- the city -------------------------------------------------------------------
  //: A box shared out among `shares` (largest first), each piece near square: `{x, z, w, d}` in the order given.
  function lots(shares, box) {
    if (shares.length < 2) return shares.length ? [box] : [];
    const total = shares.reduce((a, b) => a + b, 0);
    let [cut, sum] = [1, shares[0]];
    while (cut < shares.length - 1 && sum + shares[cut] / 2 < total / 2) sum += shares[cut++];
    const t = sum / total;
    const { x, z, w, d } = box;
    const [one, two] = w >= d ? [{ x, z, w: w * t, d }, { x: x + w * t, z, w: w * (1 - t), d }] : [{ x, z, w, d: d * t }, { x, z: z + d * t, w, d: d * (1 - t) }];
    return [...lots(shares.slice(0, cut), one), ...lots(shares.slice(cut), two)];
  }
  const LIT_DAYS = 45; // a note changed this long ago has a third of its windows lit
  //: Every category a district, every note a building as tall as the note is long, more windows lit the later it was changed.
  function city(nodes, pairs = [], now = Date.now()) {
    const at = new Float32Array(nodes.length * 3);
    const foot = new Float32Array(nodes.length * 3);
    const own = groups(nodes);
    if (!own.length) return { at, rings: [], foot, half: 0.02 };
    const side = 1.5;
    //: A category of one note still has a plot a building stands on.
    const least = Math.min(0.06, 0.5 / own.length) * nodes.length;
    const plots = lots(own.map(([, list]) => Math.max(least, list.length + 0.8)), { x: -side / 2, z: -side / 2, w: side, d: side });
    const [mesh, glow, signs] = [solid({ closed: true }), lights(), []];
    const street = clamp(0.055 - own.length * 0.0015, 0.02, 0.05);
    const inside = (plot) => [plot.w, plot.d].map((v) => Math.max(v - street, v * 0.6));
    const cells = own.map(([, list], k) => {
      const [w, d] = inside(plots[k]);
      let cell = Math.sqrt((w * d) / list.length);
      while (Math.floor(w / cell) * Math.floor(d / cell) < list.length) cell *= 0.97;
      return cell;
    });
    const size = Math.min(0.12, ...cells);
    const half = size * 0.36;
    const longest = Math.max(80, ...nodes.map((n) => n.words || 0));
    const windows = clamp(Math.floor(16000 / nodes.length), 6, 60);
    own.forEach(([name, list], k) => {
      const plot = plots[k];
      const [w, d] = inside(plot);
      const [mx, mz] = [plot.x + plot.w / 2, plot.z + plot.d / 2];
      const cols = Math.max(1, Math.floor(w / cells[k] + 1e-6));
      const rows = Math.ceil(list.length / cols);
      const flat = (y, tone, lift, grow = 0) => {
        const [a, b] = [w / 2 + grow, d / 2 + grow];
        mesh.quad([mx - a, y, mz - b], [mx - a, y, mz + b], [mx + a, y, mz + b], [mx + a, y, mz - b], tone, lift);
      };
      flat(0.002, list[0], -0.2);
      const spots = list.map((_, j) => {
        const [c, r] = [j % cols, Math.floor(j / cols)];
        const wide = r === rows - 1 ? list.length - cols * (rows - 1) : cols;
        return [mx + (c - (wide - 1) / 2) * (w / cols), mz + (r - (rows - 1) / 2) * (d / rows)];
      });
      //: The longest notes stand in the middle of their district.
      const middle = spots.map((_, j) => j).sort((a, b) => Math.hypot(spots[a][0] - mx, spots[a][1] - mz) - Math.hypot(spots[b][0] - mx, spots[b][1] - mz));
      const tall = [...list].sort((a, b) => (nodes[b].words || 0) - (nodes[a].words || 0) || byName(nodes[a].id, nodes[b].id));
      tall.forEach((i, j) => {
        const [x, z] = spots[middle[j]];
        const h = 0.02 + 0.55 * ((nodes[i].words || 0) / longest) ** 0.75;
        at.set([x, h, z], i * 3);
        foot.set([x, 0, z], i * 3);
        tower(mesh, glow, { x, z, h, half, i, windows, lit: Math.exp(-Math.max(0, now - nodes[i].at2) / DAY / LIT_DAYS), roll: dice(idSeed(nodes[i].id)) });
      });
      signs.push({ at: [mx, 0.02, plot.z + plot.d - street / 2], text: name, list });
    });
    const edge = side / 2 + 0.05;
    mesh.quad([-edge, -0.004, -edge], [-edge, -0.004, edge], [edge, -0.004, edge], [edge, -0.004, -edge], TONE.floor, -0.1);
    return { at, rings: [], foot, half, faces: mesh.done(), points: glow.done(), signs };
  }
  function tower(mesh, glow, { x, z, h, half, i, windows, lit, roll }) {
    const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [x + a * half, z + b * half]);
    //: Its own tone, and dark at the foot: neighbours of one colour stay two buildings.
    const tone = (roll() - 0.5) * 0.2;
    c.forEach(([ax, az], k) => {
      const [bx, bz] = c[(k + 1) % 4];
      mesh.quad([ax, 0, az], [ax, h, az], [bx, h, bz], [bx, 0, bz], i, tone, i, [-0.34, 0, 0, -0.34]);
    });
    mesh.quad([c[0][0], h, c[0][1]], [c[3][0], h, c[3][1]], [c[2][0], h, c[2][1]], [c[1][0], h, c[1][1]], i, 0.2 + tone, i);
    const across = half > 0.02 ? 3 : 2;
    const floors = clamp(Math.min(Math.floor(h / 0.026), Math.floor(windows / across / 4)), 1, 20);
    for (let f = 0; f < floors; f += 1) for (let k = 0; k < 4; k += 1) for (let m = 0; m < across; m += 1) {
      if (roll() > lit) continue;
      const t = ((m + 0.5) / across) * 2 - 1;
      const [dx, dz] = [[t, -1.03], [1.03, t], [t, 1.03], [-1.03, t]][k];
      glow.put([x + dx * half, (h * (f + 0.6)) / floors, z + dz * half], TONE.light, Math.min(0.011, half * 0.4), 0.95, i);
    }
  }

  // --- the spiral -----------------------------------------------------------------
  //: One turn of the stair, by how long the notebook has run: an hour, a day, a week, a month or a year of the person's own
  //: calendar, the first that takes no more than `most` turns.
  //: Days, months and hours in the person's own language and clock, read as the stair is built.
  const saidAt = (dates, how) => dates.map((date) => date.toLocaleString(undefined, how));
  const TURNS = [
    { kind: "hour", ms: DAY / 24, most: 6, parts: () => ["On the hour", "Quarter past", "Half past", "Quarter to"] },
    { kind: "day", ms: DAY, parts: () => saidAt([0, 6, 12, 18].map((hour) => new Date(2024, 0, 1, hour)), turnNames().hour) },
    { kind: "week", ms: DAY * 7, parts: () => saidAt([1, 2, 3, 4, 5, 6, 7].map((day) => new Date(2024, 0, day)), { weekday: "long" }) },
    { kind: "month", ms: DAY * 30.44, parts: () => ["1st of the month", "8th", "16th", "23rd"] },
    { kind: "year", ms: DAY * 365.25, parts: () => saidAt([0, 3, 6, 9].map((month) => new Date(2024, month, 1)), { month: "long" }) },
  ];
  function turnStart(kind, ms) {
    const d = new Date(ms);
    const [y, m, day] = [d.getFullYear(), d.getMonth(), d.getDate()];
    if (kind === "hour") return [new Date(y, m, day, d.getHours()), new Date(y, m, day, d.getHours() + 1)];
    if (kind === "day") return [new Date(y, m, day), new Date(y, m, day + 1)];
    if (kind === "week") return [new Date(y, m, day - ((d.getDay() + 6) % 7)), new Date(y, m, day - ((d.getDay() + 6) % 7) + 7)];
    if (kind === "month") return [new Date(y, m, 1), new Date(y, m + 1, 1)];
    return [new Date(y, 0, 1), new Date(y + 1, 0, 1)];
  }
  const turnNames = () => ({
    hour: { hour: "numeric", minute: "2-digit", ...clockOptions() },
    day: { day: "numeric", month: "short" }, week: { day: "numeric", month: "short" }, month: { month: "short", year: "numeric" }, year: { year: "numeric" },
  });
  const BRIEF = 20 * 60000; // notes all written within this have no calendar to stand by
  const CROWD = 8; // nor when a step holds more than this and a third of them: brought in together, they share a date
  //: The stair of notes that share a date: a step to each, in the order written, and the real date where a turn begins.
  function stairOfNotes(nodes, order, at) {
    const n = order.length;
    const round = Math.max(8, Math.min(24, Math.ceil(n / 3)), Math.ceil(n / 12)); // steps to a turn: never over twelve turns
    const rise = clamp(1.7 / (n / round), 0.14, 0.5);
    const [tall, inner, outer] = [(rise * n) / round, 0.44, 0.7];
    const spot = (k, r, y) => { const a = (k / round) * TAU; return [Math.sin(a) * r, y, Math.cos(a) * r]; };
    const level = (k) => (k / round) * rise - tall / 2;
    const [mesh, lines, signs] = [solid(), [], []];
    const [bits, tread] = [Math.max(1, Math.round(30 / round)), Math.min(0.03, rise / round)];
    order.forEach((i, k) => {
      const y = level(k);
      at.set(spot(k + 0.5, (inner + outer) / 2, y + 0.03), i * 3);
      for (let b = 0; b < bits; b += 1) {
        const [f, t] = [k + b / bits, k + (b + 1) / bits];
        mesh.quad(spot(f, inner, y), spot(f, outer, y), spot(t, outer, y), spot(t, inner, y), i, 0.08, i);
        mesh.quad(spot(f, outer, y - tread), spot(t, outer, y - tread), spot(t, outer, y), spot(f, outer, y), i, -0.12, i);
      }
      mesh.quad(spot(k, inner, y - tread), spot(k, outer, y - tread), spot(k, outer, y), spot(k, inner, y), i, -0.2, i);
    });
    const [first, last] = [nodes[order[0]].at, nodes[order[n - 1]].at];
    const oneDay = new Date(first).toDateString() === new Date(last).toDateString();
    const when = (ms) => new Date(ms).toLocaleString(undefined, oneDay ? turnNames().hour : { day: "numeric", month: "short", year: "numeric" });
    const put = (k, text) => signs.push({ at: spot(k, outer + 0.1, level(k) + 0.02), text });
    put(0, `First, ${when(first)}${oneDay ? `, ${new Date(first).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}` : ""}`);
    let told = when(first);
    const every = round * Math.ceil(n / round / 6);
    for (let k = every; k < n - round / 2; k += every) {
      const text = when(nodes[order[k]].at);
      if (text !== told) put(k, (told = text));
    }
    if (n > 1) put(n - 0.5, `Latest, ${when(last)}`);
    return { at, rings: [], faces: mesh.done(), points: lights().done(), lines, signs, stair: "order" };
  }
  //: Time as a stair, the oldest note at the foot. The same time of year (or month, week or day) stands in one line up the
  //: side; notes written at one time stand one behind another, so a busy stretch is a bulge.
  function spiral(nodes) {
    const at = new Float32Array(nodes.length * 3);
    if (!nodes.length) return { at, rings: [] };
    const times = nodes.map((n) => n.at);
    const [first, last] = [Math.min(...times), Math.max(...times)];
    const turn = TURNS.find((t) => (last - first) / t.ms <= (t.most || 16)) || TURNS.at(-1);
    const starts = [];
    for (let at0 = first; ;) {
      const [from, to] = turnStart(turn.kind, at0);
      starts.push([+from, +to]);
      if (+to > last) break;
      at0 = +to;
    }
    const n = starts.length;
    const rise = clamp(1.7 / n, 0.07, 0.42);
    const tall = rise * n;
    const inner = 0.5;
    const spot = (turns, r) => { const a = turns * TAU; return [Math.sin(a) * r, turns * rise - tall / 2, Math.cos(a) * r]; };
    const place = (ms) => { let k = 0; while (k < n - 1 && ms >= starts[k][1]) k += 1; return k + (ms - starts[k][0]) / (starts[k][1] - starts[k][0]); };
    const steps = Math.max(24, Math.min(96, Math.round(900 / n)));
    const seats = new Map();
    const order = nodes.map((_, i) => i).sort((a, b) => times[a] - times[b] || byName(nodes[a].id, nodes[b].id));
    for (const i of order) {
      const turns = place(times[i]);
      const key = Math.floor(turns * steps);
      seats.set(key, [...(seats.get(key) || []), { i, turns }]);
    }
    const most = Math.max(...[...seats.values()].map((s) => s.length));
    if (last - first < BRIEF || most > Math.max(CROWD, nodes.length * 0.3)) return stairOfNotes(nodes, order, at);
    const gap = Math.min(0.055, 0.5 / most);
    const [mesh, spark, lines, signs] = [solid(), lights(), [], []];
    for (const list of seats.values()) list.forEach(({ i, turns }, j) => {
      const [x, y, z] = spot(turns, inner + 0.03 + j * gap);
      at.set([x, y + 0.02, z], i * 3);
    });
    const wide = (k) => inner + 0.05 + ((seats.get(k)?.length || 0) * gap);
    for (let k = 0; k < n * steps; k += 1) {
      const [a, b] = [k / steps, (k + 1) / steps];
      const own = seats.get(k);
      mesh.quad(spot(a, inner - 0.05), spot(a, wide(k)), spot(b, wide(k)), spot(b, inner - 0.05), own ? own[0].i : TONE.land, own ? 0.05 : 0.1);
      lines.push({ from: spot(a, inner - 0.05), to: spot(b, inner - 0.05), alpha: 0.4 });
    }
    const parts = turn.parts();
    parts.forEach((text, k) => {
      const t = k / parts.length;
      const [low, high] = [spot(t, inner - 0.05), spot(t + n - 1, inner - 0.05)];
      lines.push({ from: [low[0], low[1], low[2]], to: [low[0], high[1], low[2]], alpha: 0.35 });
      const a = t * TAU;
      signs.push({ at: [Math.sin(a) * (inner + 0.16), -tall / 2 - 0.07, Math.cos(a) * (inner + 0.16)], text });
    });
    const every = Math.ceil(n / 7);
    starts.forEach(([from], k) => {
      if (k % every) return;
      signs.push({ at: spot(k + 0.02, inner - 0.12), text: new Date(from).toLocaleDateString(undefined, turnNames()[turn.kind]) });
    });
    return { at, rings: [], faces: mesh.done(), points: spark.done(), lines, signs, stair: turn.kind };
  }

  // --- the ocean ------------------------------------------------------------------
  const DEPTHS = [[7, "A week"], [30, "A month"], [90, "Three months"], [365, "A year"], [1095, "Three years"]];
  const [TOP, BED] = [0.72, -0.72];
  //: A note floats when it was just changed and sinks the longer it is left, quickly at first and then more slowly.
  //: `reach` is the days the sea bed stands for: past the note left longest, so a young notebook fills its water too.
  const sunk = (days, reach) => TOP - 0.03 - (TOP - BED - 0.12) * (Math.log1p(days / 3) / Math.log1p(reach / 3));
  function ocean(nodes, pairs = [], now = Date.now()) {
    const at = new Float32Array(nodes.length * 3);
    if (!nodes.length) return { at, rings: [] };
    const age = nodes.map((n) => Math.max(0, now - n.at2) / DAY);
    const reach = Math.max(30, ...age);
    const own = groups(nodes);
    const tied = between(nodes, pairs);
    const { placed, scale } = pack(own.map(([, list]) => Math.sqrt(list.length + 0.5)), (i, j) => tied(own[i][0], own[j][0]), 0.45);
    const [mesh, snow, lines, signs] = [solid(), lights(), [], []];
    const depths = [];
    own.forEach(([name, list], k) => {
      const { x, z, r } = placed[k];
      list.forEach((i, j) => {
        const roll = dice(idSeed(nodes[i].id));
        const [far, a] = [r * 0.94 * Math.sqrt((j + 0.5) / list.length), j * GOLDEN + k];
        at.set([(x + Math.cos(a) * far) * scale, sunk(age[i], reach) + (roll() - 0.5) * 0.02, (z + Math.sin(a) * far) * scale], i * 3);
      });
      const top = Math.max(...list.map((i) => at[i * 3 + 1]));
      signs.push({ at: [x * scale, top + 0.09, z * scale], text: name, list });
    });
    const around = 72;
    const ring = (y, alpha) => { for (let k = 0; k < around; k += 1) {
      const spot = (m) => [Math.cos((m / around) * TAU) * 1.08, y, Math.sin((m / around) * TAU) * 1.08];
      lines.push({ from: spot(k), to: spot(k + 1), alpha });
    } };
    ring(TOP, 0.75);
    signs.unshift({ at: [0, TOP, 1.08], text: "Changed today", rim: 1.08 });
    for (const [days, text] of DEPTHS) if (days < reach * 0.8) {
      const y = sunk(days, reach);
      depths.push(y);
      ring(y, 0.28);
      signs.unshift({ at: [0, y, 1.08], text: `${text} ago`, rim: 1.08 });
    }
    //: The bed: low dunes.
    const dune = (x, z) => BED - 0.03 + 0.035 * Math.sin(x * 5 + 1) * Math.cos(z * 4) + 0.02 * Math.sin(x * 11 + z * 7);
    const [rings, round] = [9, 48];
    const bed = (k, m) => { const [r, a] = [(k / rings) * 1.08, ((m % round) / round) * TAU]; const [x, z] = [Math.cos(a) * r, Math.sin(a) * r]; return [x, dune(x, z), z]; };
    for (let k = 0; k < rings; k += 1) for (let m = 0; m < round; m += 1) {
      if (k) mesh.face(bed(k, m), bed(k, m + 1), bed(k + 1, m), TONE.floor);
      mesh.face(bed(k, m + 1), bed(k + 1, m + 1), bed(k + 1, m), TONE.floor);
    }
    const roll = dice(47);
    //: The surface is a film of water with light on it, and motes hang below it, fewer the deeper.
    const film = 420;
    for (let k = 0; k < 2200; k += 1) {
      const [r, a, t] = [Math.sqrt(roll()) * 1.06, roll() * TAU, roll()];
      const [sheet, high] = [k < film, k < 900];
      const y = high ? TOP + (roll() - 0.5) * 0.012 : BED + (TOP - BED) * Math.sqrt(t);
      const [tint, size, alpha] = sheet ? [TONE.water, 0.075, 0.2] : high ? [TONE.light, 0.011, 0.5] : [TONE.water, 0.009, 0.2 + 0.35 * t];
      snow.put([Math.cos(a) * r, y, Math.sin(a) * r], tint, size, alpha);
    }
    return { at, rings: [], faces: mesh.done(), points: snow.done(), lines, signs };
  }

  Object.assign(S, { TONE, islands, city, spiral, ocean, sunk });
})();
