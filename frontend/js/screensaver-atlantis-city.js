// screensaver-atlantis-city.js: what stands in Atlantis. Every building has a plan, drawn from the run's seed (how many
// columns, how tall, which fell, what leans), and is raised from it twice: as the sea left it, and as it was. The masonry
// itself is screensaver-mason.js; where things stand and what they do, screensaver-atlantis.js.
(() => {
  const P = screensaverPaint;
  const { css, tone, mix, clamp, TAU } = P;
  const list = (n, make) => Array.from({ length: n }, (_, i) => make(i));
  const GOLD = [214, 172, 88];
  const BRONZE = [92, 142, 122];
  const CLOTH = [[176, 62, 58], [52, 104, 148], [206, 158, 72], [116, 72, 128]];

  const GREENS = [[92, 116, 78], [112, 122, 74], [78, 104, 88], [128, 110, 82], [120, 86, 88]];

  //: A line a ruin's top follows: whole on one side, falling to a stump on the other, with bites out of it.
  function broken(roll, wide, high, low = 0.35) {
    const [turn, line, from] = [roll() < 0.5, P.wave(roll, 3 / wide, 3), roll.of(0.25, 0.75)];
    return (x) => { const u = turn ? 1 - x / wide : x / wide; return high * clamp(1 - (1 - low) * P.ease(from, 1.08, u) + 0.16 * line(x)
      * (u > from * 0.6), low * 0.6, 1); };
  }
  //: A banner on a wall as it was, with a wave on it.
  function banner(b, x, y, z, wide, long, colour) {
    const [[l, t], [r]] = [b.at(x - wide / 2, y, z), b.at(x + wide / 2, y, z)];
    const foot = t + long * b.size(z);
    b.form((c) => { c.moveTo(l, t); c.lineTo(r, t); c.lineTo(r, foot); c.lineTo((l + r) / 2, foot - (r - l) * 0.4); c.lineTo(l, foot); },
      b.across(l, r, [[0, tone(colour, 0.8)], [0.3, tone(colour, 1.2)], [0.55, tone(colour, 0.85)], [0.8, tone(colour, 1.15)], [1, tone(colour, 0.8)]]), 0.3);
    P.disc(b.ctx, (l + r) / 2, (t + foot) / 2 - 6, (r - l) * 0.24, css(GOLD));
    P.line(b.ctx, [[l - 5, t], [r + 5, t]], 5, css(GOLD));
  }
  //: Weed along a ledge; `y` may be a line it follows, and only grows where that line is over `least`.
  function grown(b, x0, x1, y, z, many, hangs = 0, least = -1e9) {
    const { roll } = b;
    const tint = roll.pick(GREENS);
    for (let i = 0; i < (x1 - x0) / 60 * many; i += 1) {
      const x = roll.of(x0, x1);
      const high = typeof y === "function" ? y(x) : y;
      if (high > least) b.weed(x, high, z, mix(tint, roll.pick(GREENS), roll() * 0.6), hangs);
    }
  }

  // --- a temple on its hill of steps -----------------------------------------------------
  const temple = {
    size: [1240, 900], foot: 96, gap: 700,
    plan: (roll) => {
      const n = roll.pick([6, 6, 8]);
      const stands = list(n, () => roll() > 0.3);
      stands[roll() < 0.5 ? 0 : n - 1] = true;
      return { n, steps: Math.round(roll.of(6, 10)), tall: roll.of(300, 370), order: roll.pick(["leaf", "scroll", "plain"]), kind: roll.pick(["wave", "key", "leaf"]), stands,
        stump: list(n, () => roll.of(0.16, 0.7)), kept: roll() < 0.35 ? 1 : roll.of(0.36, 0.8), wall: roll(), rise: roll.of(20, 25) };
    },
    raise(b, plan, whole) {
      const { n, steps, tall, order, kind, rise } = plan;
      const { roll, vx } = b;
      const [y0, half, r] = [steps * rise, 470, n === 8 ? 27 : 33];
      const x = (i) => vx - half + 60 + i * (half * 2 - 120) / (n - 1);
      const up = (i) => whole || plan.stands[i];
      const back = tone(b.stone, 0.72);
      b.lid(vx - half - 24, vx + half + 24, y0, 0, 330, b.stone);
      const top = whole ? () => y0 + tall : ((line) => (at) => y0 + line(at - vx + half))(broken(roll, half * 2, tall * 0.96, 0.4));
      b.wall(vx - half + 70, vx + half - 70, top, { y0, z: 300, thick: 40, colour: back });
      b.opening({ x: vx, y: y0, w: 150, h: Math.min(tall * 0.8, 270), round: false }, { z: 300, thick: 46, colour: back, wake: 0.95 });
      for (let i = 0; i < n; i += 1) if (up(i) || roll() < 0.6) b.column(x(i), y0, y0 + tall * (up(i) ? 1 : roll.of(0.2, 0.7)), r, {
        z: 170, order, broken: !up(i), colour: tone(b.stone, 0.84), flutes: 7 });
      for (const s of [-1, 1]) b.box(...(s < 0 ? [vx - half - 34, vx - 236] : [vx + 236, vx + half + 34]), 0, y0, -6, 60, tone(b.stone, 0.94));
      for (const s of [-1, 1]) b.carve(...(s < 0 ? [vx - half - 20, vx - 250] : [vx + 250, vx + half + 20]), y0 * 0.36, 34, -6, kind, b.stone, 0.85);
      b.stair(vx - 236, vx + 236, steps, rise, 26, { z: -steps * 26, line: 3 });
      for (const s of [-1, 1]) {
        const [a, c] = [vx + s * 262 - 30, vx + s * 262 + 30];
        b.box(a, c, 0, rise * 3.2, -steps * 26 - 10, 0, b.stone);
        if (whole || roll() < 0.75) bowl(b, vx + s * 262, rise * 3.2, -steps * 26 + 24, 26);
      }
      for (let i = 0; i < n; i += 1) b.column(x(i), y0, y0 + tall * (up(i) ? 1 : plan.stump[i]), r, { z: 24, order, broken: !up(i) });
      crown(b, plan, whole, { x, r, y: y0 + tall, half });
      if (whole) for (const s of [-1, 1]) banner(b, vx + s * 368, y0 * 0.98 + tall * 0.86, 20, 62, tall * 0.62, CLOTH[plan.steps % 4]);
      else { grown(b, vx - half, vx + half, y0, 10, 1.1); grown(b, vx - half, vx + half, y0, -4, 0.7, 1); }
    },
  };
  //: What the front row still carries: a run of columns that stand has its lintel; the gable needs the whole of its side.
  function crown(b, plan, whole, { x, r, y, half }) {
    const { n, stands, kind } = plan;
    const high = 74;
    let from = 0;
    while (from < n) {
      if (!whole && !stands[from]) { from += 1; continue; }
      let to = from;
      while (to + 1 < n && (whole || stands[to + 1])) to += 1;
      if (to > from || whole) b.lintel(from ? x(from) - r * 1.2 : b.vx - half + 14, to < n - 1 ? x(to) + r * 1.2 : b.vx + half - 14, y, high, {
        z: 16, kind, jag: [from > 0, to < n - 1] });
      if (from === 0 && (to >= n / 2 || whole)) b.gable(b.vx - half + 6, b.vx + half - 6, y + high * 1.13, 118, {
        z: 10, kept: whole || to === n - 1 ? Math.max(plan.kept, whole ? 1 : 0) : Math.min(plan.kept, (to + 0.6) / n) });
      if (!whole) grown(b, b.vx - half, x(to), y, 10, 0.5, 1);
      from = to + 1;
    }
  }
  //: A bronze bowl for a fire; what burns in it wakes.
  function bowl(b, x, y, z, r) {
    const [px, py] = b.at(x, y, z);
    const R = r * b.size(z);
    b.form((c) => { c.moveTo(px - R * 0.42, py); c.lineTo(px + R * 0.42, py); c.lineTo(px + R * 0.14, py - R * 0.6);
      c.lineTo(px - R * 0.14, py - R * 0.6); }, tone(BRONZE, 0.6));
    b.form((c) => { c.moveTo(px - R, py - R * 1.3); c.quadraticCurveTo(px - R * 0.7, py - R * 0.5, px, py - R * 0.5); c.quadraticCurveTo(px + R * 0.7,
      py - R * 0.5, px + R, py - R * 1.3); }, b.across(px - R, px + R, [[0, tone(BRONZE, 0.7)], [0.35, tone(BRONZE, 1.3)], [1, tone(BRONZE, 0.42)]]), 0.3);
    b.form((c) => c.ellipse(px, py - R * 1.3, R, R * 0.2, 0, 0, TAU), tone(BRONZE, 0.36), 0);
    b.lamp(x, y + r * 1.4, z, R * 1.7);
  }

  // --- a round hall under a dome ---------------------------------------------------------
  const rotunda = {
    size: [900, 860], foot: 70, gap: 480,
    plan: (roll) => ({ r: roll.of(230, 290), wall: roll.of(170, 250), cols: roll.pick([8, 10, 12]), hole: roll.of(0.2, 0.42),
      order: roll.pick(["leaf", "scroll"]), tall: roll.of(0.8, 1.06), steps: roll.pick([3, 4, 5]), gone: list(12, () => roll() < 0.3), metal: roll() < 0.5
        ? BRONZE : null, attic: roll.of(44, 90) }),
    raise(b, plan, whole) {
      const { r, wall, cols, order, steps } = plan;
      const x = b.vx + 26;
      const y0 = steps * 20;
      for (let i = 0; i < steps; i += 1) round(b, x, r + 130 - i * 22, i * 20, 20);
      b.drum(x, r * 0.82, y0, y0 + wall, { z: 0, windows: 7, colour: tone(b.stone, 0.8) });
      const around = (n) => { const s = -Math.cos((n + 0.5) / cols * Math.PI); return [x + s * (r + 60), (1 - Math.sqrt(1 - s * s)) * 200 - 30]; };
      const order2 = list(cols, (i) => i).sort((p, q) => around(q)[1] - around(p)[1]);
      for (const i of order2) { const [cx, z] = around(i); const falls = !whole && plan.gone[i];
        b.column(cx, y0, y0 + wall * (falls ? 0.24 + 0.4 * ((i * 0.37) % 1) : 1), 20, { z, order, broken: falls, flutes: 7 }); }
      const y1 = y0 + wall;
      b.drum(x, r + 84, y1, y1 + 38, { colour: b.stone, course: 19 });
      b.carve(x - r * 0.96, x + r * 0.96, y1 + 6, 26, -2, plan.steps % 2 ? "wave" : "key");
      b.drum(x, r * 0.94, y1 + 38, y1 + 38 + plan.attic, { windows: 9, colour: tone(b.stone, 0.96) });
      b.dome(x, y1 + 38 + plan.attic, r * 0.98, { colour: whole && plan.metal ? GOLD : plan.metal || b.stone, hole: whole ? 0 : plan.hole, ribs: 11,
        tall: plan.tall });
      if (whole) return;
      grown(b, x - r, x + r, y1 + 38, -6, 0.9);
      grown(b, x - r, x + r, y1, -6, 0.9, 1);
    },
  };
  //: One round step: its upper face and its front.
  function round(b, x, r, y, high) {
    const [[cx, top], [, low]] = [b.at(x, y + high, 0), b.at(x, y, 0)];
    const flat = 0.16;
    b.form((c) => { c.ellipse(cx, low, r, r * flat, 0, 0, Math.PI); c.lineTo(cx - r, top); c.lineTo(cx + r, top); },
      b.across(cx - r, cx + r, [[0, tone(b.stone, 0.5)], [0.35, tone(b.stone, 0.92)], [1, tone(b.stone, 0.42)]]), 0.14);
    b.form((c) => c.ellipse(cx, top, r, r * flat, 0, 0, TAU), tone(b.stone, 1.26), 1);
    P.line(b.ctx, list(25, (i) => { const a = i / 24 * Math.PI; return [cx + Math.cos(a) * r, top + Math.sin(a) * r * flat]; }), 1.6,
      css(tone(b.stone, 1.5), 0.7));
  }

  // --- a gate for somebody who won -------------------------------------------------------
  const gate = {
    size: [820, 780], foot: 60, gap: 420,
    plan: (roll) => ({ wide: roll.of(560, 660), tall: roll.of(500, 590), big: roll.of(170, 220), small: roll() < 0.6, order: roll.pick(["leaf", "scroll", "plain"]),
      line: broken(roll, 700, 1, 0.66), kind: roll.pick(["wave", "key", "leaf"]) }),
    raise(b, plan, whole) {
      const { wide, tall, big, small } = plan;
      const [x0, x1] = [b.vx - wide / 2 - 20, b.vx + wide / 2 - 20];
      const x = (x0 + x1) / 2;
      b.box(x0 - 26, x1 + 26, 0, 26, -34, 130, tone(b.stone, 0.95));
      b.wall(x0, x1, whole ? () => tall : (at) => tall * plan.line(at - x0), { y0: 26, thick: 130, course: 34, block: 84 });
      const high = tall * 0.62;
      b.opening({ x, y: 26, w: big, h: high }, { thick: 130, through: true });
      if (small) for (const s of [-1, 1]) b.opening({ x: x + s * (big / 2 + (wide - big) / 4), y: 26, w: big * 0.46, h: high * 0.56 }, {
        thick: 130, through: true });
      for (const s of [-1, 1]) for (const d of [big / 2 + 30, wide / 2 - 26]) b.column(x + s * d, 40, high + 60, 17, { z: -22, order: plan.order, flutes: 7 });
      const cut = whole ? 1 : clamp(plan.line(wide * 0.96) * 1.2 - 0.2, 0.5, 1);
      b.lintel(x0 - 10, x0 + (wide + 20) * cut, high + 60, 54, { z: -30, thick: 40, kind: plan.kind, jag: [false, cut < 1] });
      if (whole) { b.box(x0, x1, high + 116, tall, -6, 120, b.stone); for (const s of [-1, 1]) banner(b, x + s * (wide / 2 - 92), high + 40, -30, 50,
        230, CLOTH[2]); }
      if (cut > 0.9) b.carve(x0 + 20, x1 - 20, high + 122, 34, -4, plan.kind === "key" ? "wave" : "key");
      if (!whole) { grown(b, x0, x1, high + 122, -34, 1); grown(b, x - big / 2, x + big / 2, 26 + high, 60, 1.6, 1.8); }
    },
  };

  // --- water on arches, under the water --------------------------------------------------
  const aqueduct = {
    size: [1500, 720], foot: 50, gap: 700,
    plan: (roll) => ({ span: roll.of(170, 215), low: roll.of(250, 320), high: roll.of(150, 190), line: broken(roll, 1420, 1, 0.3),
      line2: broken(roll, 1420, 1, 0.55) }),
    raise(b, plan, whole) {
      const { span, low, high } = plan;
      const [x0, x1] = [40, b.w - 40];
      const n = Math.floor((x1 - x0) / span);
      const upper = (at) => (whole ? low + high + 44 : low + (high + 44) * clamp(plan.line(at - x0) * 1.5 - 0.5, -0.12, 1));
      const whole1 = (at) => (whole ? low : Math.min(low, low * clamp(plan.line2(at - x0) * 2.4, 0.3, 1)));
      b.wall(x0, x1, whole1, { thick: 84, course: 34, block: 84 });
      const bridged = (x, line, top) => line(x - span * 0.42) >= top * 0.97 && line(x + span * 0.42) >= top * 0.97 && line(x) >= top * 0.97;
      for (let i = 0; i < n; i += 1) { const x = x0 + (i + 0.5) * span; const on = bridged(x, whole1, low);
        b.opening({ x, y: 0, w: span * 0.68, h: low - 44, round: on }, { thick: 84, through: true, ringed: on, roofed: on }); }
      b.wall(x0, x1, upper, { y0: low, z: 8, thick: 66, course: 26, block: 62 });
      for (let i = 0; i < n * 2; i += 1) { const x = x0 + (i + 0.5) * span / 2; const on = bridged(x, upper, low + high);
        if (on || upper(x) > low + 60) b.opening({ x, y: low + 12, w: span * 0.33, h: high - 30, round: on }, { z: 8, thick: 66, through: true,
          ringed: on, roofed: on }); }
      for (let i = 0; i <= n; i += 1) if (whole || whole1(x0 + i * span) > low * 0.9) b.box(Math.max(x0, x0 + i * span - 26),
        Math.min(x1, x0 + i * span + 26), low - 58 - span * 0.34, low - 44 - span * 0.34, -10, 0);
      if (whole) return;
      grown(b, x0, x1, low, 0, 0.8); grown(b, x0, x1, low - 10, -4, 0.9, 1.6);
    },
  };

  // --- where people lived ----------------------------------------------------------------
  const houses = {
    size: [980, 700], foot: 50, gap: 480,
    plan: (roll) => ({ all: list(3, (i) => ({ wide: roll.of(230, 330), floors: roll.pick([2, 2, 3]), floor: roll.of(138, 160),
      line: broken(roll, 330, 1, roll.of(0.3, 0.7)), tint: roll.pick([[206, 176, 138], [190, 164, 156], [188, 186, 160], [170, 182, 178],
        [202, 156, 128]]), door: roll() < 0.5, z: [70, 0, 40][i], balcony: roll() < 0.6, gaps: list(12, () => roll()) })) }),
    raise(b, plan, whole) {
      let x = 40;
      const placed = plan.all.map((one) => { const at = x; x += one.wide - 6; return { ...one, x: at }; });
      for (const one of placed.sort((p, q) => q.z - p.z)) house(b, one, whole);
    },
  };
  function house(b, one, whole) {
    const { wide, floors, floor, z, x } = one;
    const [x1, tall, colour] = [x + wide, floors * floor + 26, mix(b.stone, one.tint, 0.65)];
    const top = whole ? () => tall : (at) => tall * one.line(at - x);
    b.wall(x, x1, top, { z, thick: 90, course: 24, block: 58, colour });
    const many = Math.max(2, Math.round(wide / 92));
    for (let f = 0; f < floors; f += 1) for (let i = 0; i < many; i += 1) {
      const cx = x + (i + 0.5) * wide / many;
      const door = f === 0 && i === (one.door ? 0 : many - 1);
      const [y, high] = [f * floor + (door ? 0 : 38), door ? 112 : 78];
      if (top(cx) < y + high + 22) continue;
      b.opening({ x: cx, y, w: door ? 56 : 42, h: high, round: door || one.gaps[f] < 0.6 }, { z, thick: 26, colour, wake: one.gaps[f * 3 + i] > 0.16
        || whole ? 0.95 : 0.25 });
      if (!door) b.box(cx - 30, cx + 30, y - 9, y, z - 9, z, tone(colour, 1.12));
      if (whole && f === 0 && !door) awning(b, cx, y + high + 12, z, 78, CLOTH[(i + Math.floor(wide)) % 4]);
    }
    for (let f = 1; f <= floors; f += 1) { const y = f * floor + 6; for (let at = x; at < x1 - 5; at += 44) if (top(at + 22) > y + 14) b.box(at,
      Math.min(x1, at + 45), y, y + 14, z - 12, z, tone(colour, 1.1)); }
    if (one.balcony && top(x + wide * 0.5) > floor + 60) { const y = floor + 24; b.box(x + wide * 0.24, x + wide * 0.76, y - 12, y, z - 46, z,
      colour); for (let i = 0; i <= 9; i += 1) { const px = x + wide * (0.25 + 0.5 * i / 9); b.box(px - 4, px + 4, y, y + 34, z - 44, z - 38,
        tone(colour, 1.05)); } b.box(x + wide * 0.23, x + wide * 0.77, y + 34, y + 42, z - 48, z - 36, tone(colour, 1.1)); }
    if (whole) { b.box(x - 10, x1 + 10, tall, tall + 16, z - 16, z + 60, [172, 98, 72]); return; }
    grown(b, x, x1, floor + 6, z - 12, 0.8, 1.2);
    grown(b, x, x1, (at) => Math.floor((top(at) + 11) / 24) * 24, z, 0.6);
  }
  function awning(b, x, y, z, wide, colour) {
    const [p, q, r, s] = [b.at(x - wide / 2, y, z), b.at(x + wide / 2, y, z), b.at(x + wide / 2, y - 26, z - 46), b.at(x - wide / 2, y - 26, z - 46)];
    for (let i = 0; i < 6; i += 1) { const k = (a, c, t) => [mix(a[0], c[0], t), mix(a[1], c[1], t)];
      b.face([k(p, q, i / 6), k(p, q, (i + 1) / 6), k(s, r, (i + 1) / 6), k(s, r, i / 6)], i % 2 ? [236, 226, 204] : colour, 0.8); }
  }

  // --- the light that called the ships in ------------------------------------------------
  const pharos = {
    size: [560, 1000], foot: 60, gap: 320,
    plan: (roll) => ({ low: roll.of(280, 340), mid: roll.of(200, 260), high: roll.of(120, 170), wide: roll.of(130, 160), lean: roll.near(0.05),
      lost: roll.of(0.1, 0.9), kind: roll.pick(["wave", "key"]) }),
    raise(b, plan, whole) {
      const { low, mid, high, wide } = plan;
      const x = b.vx + 10;
      for (let i = 0; i < 4; i += 1) b.box(x - wide - 62 + i * 16, x + wide + 62 - i * 16, i * 16, i * 16 + 16, -40 + i * 10, 200, tone(b.stone, 0.96));
      b.wall(x - wide, x + wide, () => 64 + low, { y0: 64, thick: 180, course: 34, block: 80 });
      b.opening({ x, y: 64, w: 66, h: 128 }, { thick: 40, wake: 1 });
      for (const [i, y] of [0.5, 0.74].entries()) for (const s of [-1, 0, 1]) b.opening({ x: x + s * wide * 0.58, y: 64 + low * y, w: 30, h: 52,
        round: i === 1 }, { thick: 30, wake: 0.95 });
      b.lintel(x - wide - 12, x + wide + 12, 64 + low, 34, { z: -12, thick: 210, kind: plan.kind });
      const y1 = 64 + low + 38;
      b.drum(x, wide * 0.72, y1, y1 + mid, { z: 60, top: wide * 0.6, windows: 5, course: 24 });
      if (!whole && plan.lost < 0.3) { b.drum(x, wide * 0.6, y1 + mid, y1 + mid + 14, { z: 60, top: wide * 0.64 }); return void grown(b, x - 60,
        x + 60, y1 + mid + 14, 50, 3); }
      b.drum(x, wide * 0.7, y1 + mid, y1 + mid + 16, { z: 60, colour: tone(b.stone, 1.08) });
      const y2 = y1 + mid + 16;
      for (const s of [-0.9, -0.36, 0.36, 0.9]) b.column(x + s * wide * 0.42, y2, y2 + high, 9, { z: 60 + Math.abs(s) * 26, order: "plain", flutes: 5,
        plinth: false });
      b.lamp(x, y2 + high * 0.46, 60, high * 0.8);
      b.drum(x, wide * 0.54, y2 + high, y2 + high + 16, { z: 60 });
      b.dome(x, y2 + high + 16, wide * 0.5, { z: 60, colour: whole ? GOLD : BRONZE, ribs: 7, hole: whole ? 0 : 0.3 });
      if (!whole) { grown(b, x - wide, x + wide, y1 - 4, -12, 1.4); grown(b, x - wide, x + wide, y1 - 38, -12, 1, 1.4); }
    },
  };

  // --- two needles, written all over -----------------------------------------------------
  const needles = {
    size: [520, 880], foot: 60, gap: 300,
    plan: (roll) => ({ all: [[150, 0], [380, 120]].map(([x, z], i) => ({ x, z, tall: roll.of(560, 720), wide: roll.of(44, 54), lean: roll.near(0.05),
      snapped: i === Math.floor(roll() * 3) ? roll.of(0.34, 0.6) : 1, signs: list(40, () => Math.floor(roll() * 6)) })) }),
    raise(b, plan, whole) {
      for (const one of [...plan.all].reverse()) {
        const { x, z, wide } = one;
        b.box(x - wide * 1.7, x + wide * 1.7, 0, 44, z - 30, z + 90);
        b.box(x - wide * 1.25, x + wide * 1.25, 44, 78, z - 14, z + 70);
        const [px, py] = b.at(x, 78, z);
        b.turned(px, py, whole ? 0 : one.lean, () => needle(b, one, whole ? 1 : one.snapped), b.size(z));
        if (!whole) grown(b, x - 70, x + 70, 44, z - 30, 2);
      }
    },
  };
  function needle(b, { tall, wide, signs }, kept) {
    const { roll } = b;
    const at = (y) => wide * mix(1, 0.66, y / tall);
    const y1 = tall * kept;
    const top = kept < 1 ? [[-at(y1), -y1 + 20], [-at(y1) * 0.3, -y1 - 14], [at(y1) * 0.3, -y1 + 12], [at(y1), -y1 - 10]] : [[-at(tall), -tall],
      [0, -tall - 62], [at(tall), -tall]];
    b.face([[-wide, 0], ...top, [wide, 0]], b.across(-wide, wide, [[0, tone(b.stone, 0.92)], [0.62, tone(b.stone, 1.06)], [0.64, tone(b.stone, 0.62)],
      [1, tone(b.stone, 0.44)]]), 0.3);
    if (kept === 1) b.face([[-at(tall), -tall], [0, -tall - 62], [at(tall) * 0.28, -tall]], tone(GOLD, 1.1), 0.9);
    const each = (c, style, thick, dx) => signs.forEach((kind, i) => {
      const y = 40 + i * 34;
      if (y > y1 - 60) return;
      const [cx, s] = [-at(y) * 0.2 + dx, at(y) * 0.32];
      c.beginPath();
      if (kind === 0) c.arc(cx, -y, s * 0.6, 0, TAU);
      else if (kind === 1) for (let k = 0; k <= 16; k += 1) c.lineTo(cx - s + k / 8 * s, -y + Math.sin(k * 0.78) * s * 0.4);
      else if (kind === 2) { c.moveTo(cx, -y - s * 0.7); c.lineTo(cx, -y + s * 0.7); c.moveTo(cx - s * 0.7, -y - s * 0.6);
        c.quadraticCurveTo(cx - s * 0.6, -y + s * 0.2, cx, -y + s * 0.1); c.quadraticCurveTo(cx + s * 0.6, -y + s * 0.2, cx + s * 0.7, -y - s * 0.6); }
      else if (kind === 3) { c.ellipse(cx, -y, s * 0.9, s * 0.42, 0, 0, TAU); c.moveTo(cx + s * 0.2, -y); c.arc(cx, -y, s * 0.2, 0, TAU); }
      else if (kind === 4) { c.moveTo(cx - s, -y + s * 0.5); c.lineTo(cx, -y - s * 0.6); c.lineTo(cx + s, -y + s * 0.5); c.closePath(); } else {
        c.moveTo(cx - s * 0.9, -y); c.quadraticCurveTo(cx, -y - s, cx + s * 0.6, -y); c.quadraticCurveTo(cx, -y + s, cx - s * 0.9, -y);
          c.moveTo(cx + s * 0.6, -y); c.lineTo(cx + s, -y - s * 0.5); c.lineTo(cx + s, -y + s * 0.5); c.closePath(); }
      c.lineWidth = thick; c.strokeStyle = style; c.stroke();
    });
    each(b.ctx, css(tone(b.stone, 1.4), 0.6), 3, 1.5); each(b.ctx, css(tone(b.stone, 0.36), 0.95), 2.6, 0); each(b.m, "rgb(255,0,0)", 3, 0);
    for (let i = 0; i < 5; i += 1) { const y = roll() * y1; P.line(b.ctx, [[-at(y), -y], [roll.near(wide), -y - 9]], 1.2, css(tone(b.stone, 0.4), 0.6)); }
  }

  P.city = { list, GOLD, BRONZE, CLOTH, broken, banner, grown, bowl, round, buildings: { temple, rotunda, gate, aqueduct, houses, pharos, needles } };
})();
