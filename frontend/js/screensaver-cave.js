// screensaver-cave.js: Glow cave. A long way in, where the lamp was put out to see, and it was not dark: crystals with a
// light of their own, threads of glow worms, and a pool that keeps a copy of it all. Four walls of rock stand one behind
// another with air between them, and now and then one crystal rings and the light goes from it to all the others.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const [LINE, PIECE] = [742, 1700];
  const FARS = [0.1, 0.24, 0.48];
  //: What the light in it is: its own colours each time, and what there is most of.
  const LIGHTS = [
    { gems: [[0.62, 0.42, 1], [0.92, 0.44, 0.96], [0.42, 0.62, 1]], worms: [0.42, 0.86, 1], deep: [0.13, 0.08, 0.27], open: [0.36, 0.28, 0.66], many: 1.2, threads: 0.7 },
    { gems: [[0.26, 0.94, 0.8], [0.34, 0.76, 1], [0.66, 1, 0.72]], worms: [0.5, 1, 0.84], deep: [0.03, 0.14, 0.18], open: [0.14, 0.5, 0.52], many: 0.8, threads: 1.4 },
    { gems: [[1, 0.66, 0.3], [1, 0.46, 0.42], [1, 0.86, 0.52]], worms: [0.6, 0.86, 1], deep: [0.15, 0.08, 0.1], open: [0.56, 0.34, 0.28], many: 1, threads: 0.9 },
    { gems: [[0.52, 0.8, 1], [0.86, 0.94, 1], [0.6, 0.6, 1]], worms: [0.66, 0.92, 1], deep: [0.05, 0.1, 0.22], open: [0.26, 0.42, 0.66], many: 1.3, threads: 1 },
  ];
  //: How the rock has been worn: a hall with its roof lost in the dark, a wood of pillars, a low place by the water, a comb.
  const WORN = [
    { roof: [120, 96, 50], pillars: [0, 1, 1], teeth: 1 }, { roof: [30, 14, -20], pillars: [1, 0, 0], teeth: 0.5 },
    { roof: [150, 110, 60], pillars: [3, 2, 1], teeth: 0.8 }, { roof: [230, 170, 90], pillars: [1, 1, 0], teeth: 0.7 }, { roof: [90, 70, 40], pillars: [0, 0, 0], teeth: 1.9 },
  ];
  //: The edge of a wall of rock: slow swells, and teeth on it, a few long.
  function edge(roll, w, teeth) {
    const swell = P.wave(roll, 0.0034, 4);
    const all = L.list(teeth, () => ({ x: roll.of(190, w - 190), wide: roll.of(16, 46), long: roll.of(30, 90) + 170 * roll() ** 4 }));
    return (x) => all.reduce((most, one) => { const d = Math.abs(x - one.x) / one.wide; return d < 1 ? Math.max(most, one.long * (1 - d) ** 1.7) : most; }, 0) * P.inner(x, w, 120, 120) + 34 * (1 + swell(x)) * P.inner(x, w);
  }
  //: One wall: a roof with what hangs from it, a floor with what stands on it, and at times a pillar where the two have met.
  function wall({ roof, floor, colour, pillars, teeth, stood = {} }) {
    return (ctx, roll, w, h) => {
      const [down, up] = [edge(roll, w, teeth), edge(roll, w, teeth >> 1)];
      //: Where a crystal can grow: the floor under it and the roof over it.
      Object.assign(stood, { floor: (x) => h - floor - up(x), roof: (x) => roof + down(x) });
      const half = (sign, base, high) => {
        P.shape(ctx, css(colour), () => {
          ctx.moveTo(0, sign > 0 ? 0 : h);
          for (let x = 0; x <= w; x += 5) ctx.lineTo(x, base + sign * high(x));
          ctx.lineTo(w, sign > 0 ? 0 : h);
        });
        ctx.globalCompositeOperation = "source-atop";
        //: Folds down the rock, as water left them, and its edge in the light from further in.
        for (let i = 0; i < w / 7; i += 1) {
          const x = roll() * w;
          const from = base + sign * high(x);
          const long = roll.of(40, 260);
          P.line(ctx, [[x, from], [x + roll.near(10), from - sign * long * 0.5], [x + roll.near(20), from - sign * long]], roll.of(1, 5), css(tone(colour, roll() < 0.4 ? 1.5 : 0.62), roll.of(0.1, 0.4)));
        }
        ctx.beginPath();
        for (let x = 0; x <= w; x += 5) ctx.lineTo(x, base + sign * high(x) - sign * 2);
        ctx.lineWidth = 5;
        //: Gone by the ends, where the rock is flat and it was a ruled line.
        const rim = ctx.createLinearGradient(0, 0, w, 0);
        for (const [at, a] of [[0.2, 0], [0.36, 0.32], [0.64, 0.32], [0.8, 0]]) rim.addColorStop(at, css(tone(colour, 1.5), a));
        ctx.strokeStyle = rim;
        ctx.stroke();
        ctx.globalCompositeOperation = "source-over";
      };
      half(1, roof, down);
      half(-1, h - floor, up);
      for (let i = 0; i < pillars; i += 1) pillar(ctx, roll, w * (0.28 + 0.44 * (i + roll()) / pillars), roof, h - floor, roll.of(34, 70), colour);
      P.feather(ctx, w, h, 100);
    };
  }
  function pillar(ctx, roll, x, top, foot, wide, colour) {
    const waist = roll.of(0.3, 0.6);
    const side = (s) => { const mid = (top + foot) / 2 + roll.near(60); return [[x + s * wide * 1.9, top - 20], [x + s * wide * waist, mid], [x + s * wide * 2.1, foot + 30]]; };
    const [l, r] = [side(-1), side(1)];
    P.shape(ctx, css(colour), () => { ctx.moveTo(...l[0]); ctx.bezierCurveTo(l[1][0], l[0][1] + 120, l[1][0], l[2][1] - 130, ...l[2]); ctx.lineTo(...r[2]); ctx.bezierCurveTo(r[1][0], r[2][1] - 130, r[1][0], r[0][1] + 120, ...r[0]); });
    ctx.globalCompositeOperation = "source-atop";
    for (let i = 0; i < 26; i += 1) { const u = roll.near(1); P.line(ctx, [[x + u * wide * 1.6, top - 10], [x + u * wide * waist, (top + foot) / 2], [x + u * wide * 1.8, foot + 20]], roll.of(2, 7), css(tone(colour, u < -0.2 ? 1.5 : 0.66), 0.3)); }
    ctx.globalCompositeOperation = "source-over";
  }
  //: Four clusters of crystals side by side, white: long faces, the lit side and the dark one, a bright edge between them.
  const gems = (caps) => (ctx, roll) => {
    for (let n = 0; n < 4; n += 1) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(n * 160, 0, 160, 160);
      ctx.clip();
      ctx.translate(n * 160 + 80, 152);
      if (n < caps) { mushrooms(ctx, roll); ctx.restore(); continue; }
      const all = L.list(5 + Math.floor(roll() * 5), (i) => ({ a: roll.near(0.85), long: roll.of(46, 130) * (i ? 0.8 : 1.1), wide: roll.of(9, 19) })).sort((a, b) => Math.abs(b.a) - Math.abs(a.a));
      for (const { a, long, wide } of all) {
        ctx.save();
        ctx.rotate(a * 0.8);
        const tip = long * (1 - Math.abs(a) * 0.25);
        const face = (from, to, v) => P.shape(ctx, css([v, v, v]), () => { ctx.moveTo(from, 6); ctx.lineTo(from * 0.92, -tip + wide * 0.9); ctx.lineTo(0, -tip); ctx.lineTo(to * 0.92, -tip + wide * 0.9); ctx.lineTo(to, 6); });
        face(-wide, wide, 120);
        face(-wide * 0.2, wide, 196);
        const g = ctx.createLinearGradient(0, 0, 0, -tip);
        g.addColorStop(0, "rgba(255,255,255,0.75)"); g.addColorStop(1, "rgba(255,255,255,0)");
        ctx.fillStyle = g;
        ctx.fillRect(-wide, -tip * 0.7, wide * 2, tip * 0.7);
        P.line(ctx, [[-wide * 0.2, 4], [-wide * 0.18, -tip + wide * 0.7], [0, -tip]], 1.6, "rgba(255,255,255,0.95)");
        ctx.restore();
      }
      ctx.restore();
    }
  };
  //: What grows there instead, at times: a family of mushrooms, their caps lit from under.
  function mushrooms(ctx, roll) {
    const all = L.list(3 + Math.floor(roll() * 4), (i) => ({ x: roll.near(i ? 52 : 10), high: roll.of(30, 70) * (i ? 1 : 1.6), wide: roll.of(14, 24) * (i ? 1 : 1.6) })).sort((a, b) => b.high - a.high);
    for (const { x, high, wide } of all) {
      const lean = x * 0.12;
      P.line(ctx, [[x, 6], [x + lean * 0.3, -high * 0.5], [x + lean, -high]], wide * 0.28, css([206, 206, 206]));
      const cap = ctx.createLinearGradient(0, -high - wide * 0.8, 0, -high + 4);
      cap.addColorStop(0, css([112, 112, 112])); cap.addColorStop(1, css([236, 236, 236]));
      P.shape(ctx, cap, () => { ctx.moveTo(x + lean - wide, -high + 3); ctx.bezierCurveTo(x + lean - wide * 0.9, -high - wide * 1.1, x + lean + wide * 0.9, -high - wide * 1.1, x + lean + wide, -high + 3); ctx.quadraticCurveTo(x + lean, -high - wide * 0.16, x + lean - wide, -high + 3); });
      for (let i = 0; i < 4; i += 1) P.disc(ctx, x + lean + roll.near(wide * 0.5), -high - wide * roll.of(0.2, 0.55), wide * roll.of(0.05, 0.11), "rgba(255,255,255,0.95)");
    }
  }
  const GEM = (n) => [n / 4 + 0.001, 0.002, (n + 1) / 4 - 0.001, 0.998];

  screensaverPlaces.cave = (kit) => {
    const { roll, cells } = kit;
    const T = P.travel(kit);
    const own = roll.pick(LIGHTS);
    const worn = roll.pick(WORN);
    //: Of the four things that grow, how many are mushrooms: they stand, and never hang.
    const caps = roll.pick([0, 0, 1, 2, 4]);
    const rock = own.deep.map((v) => 74 + v * 230);
    const walls = FARS.map((far, i) => ({
      far, land: T.land(`wall${i}`, { far, wide: PIECE, lap: 200, kinds: [`wall${i} 0`, `wall${i} 1`], turned: false }),
      //: The further in, the paler: there is light there, and air before it.
      fog: [0.62, 0.36, 0.1][i], foot: [44, 62, 92][i], stood: [{}, {}], size: [0.42, 0.7, 1.1][i],
      roof: worn.roof[i],
      gems: T.row(`gems${i}`, { far, step: 420, reach: 200, make: (r, x) => L.list(Math.round(r.of(1, 3.4) * own.many), () => { const n = Math.floor(r() * 4); return { x: x + r() * 420, y: r() ** 2, s: r.of(0.6, 1.3), n, up: n >= caps && r() < 0.24, a: r.near(0.16), p: r() * 9, tint: r.pick(own.gems) }; }) }),
      worms: T.row(`worms${i}`, { far, step: 300, reach: 60, make: (r, x) => L.list(Math.round(r.of(2, 8) * own.threads), () => ({ x: x + r() * 300, y: r.of(0, 60), long: r.of(60, 300), n: 5 + Math.floor(r() * 9), p: r() * 9 })) }),
    }));
    const S = {
      own, rings: L.rings(kit, () => 0.3), mist: L.mist(kit, 5, { y: [LINE - 70, LINE + 10], tall: 120, far: 0.3 }),
      mouth: T.land("mouth", { far: 1.35, wide: 1900, lap: 200, kinds: ["mouth0", "mouth1"], turned: false }),
      ring: L.sometimes(kit, { gap: [9, 34], lasts: [7, 9], start: () => ({ x: roll.of(0.1, 0.9) * kit.size[0] }) }),
      drip: { at: roll.of(1, 5), x: 0, from: 0 }, wave: null,
      dust: L.list(kit.run.behind ? 24 : 60, () => ({ z: roll.of(0.2, 1.2), x: roll(), y: roll(), v: roll.of(2, 9), p: roll() * 9 })),
    };
    //: How bright a crystal is now: it breathes, and flares as the ringing gets to it.
    const shine = (x, p, t) => {
      const wave = S.wave ? Math.exp(-(((Math.abs(x - S.wave.x) - S.wave.r) / 120) ** 2)) * S.wave.k : 0;
      return 0.62 + 0.22 * Math.sin(t * 0.4 + p) + 1.1 * wave;
    };
    const light = { amb: mix(own.deep, [0.3, 0.32, 0.4], 0.45), key: tone(own.open, 0.5), air: own.open, rim: [0, -1, 0.9], rimC: own.gems[0], season: [0, 0, 0, 0] };
    const sky = { top: tone(own.deep, 0.7), mid: mix(own.deep, own.open, 0.5), low: tone(own.open, 1.15), glow: own.open, cloudL: own.open, cloudD: own.deep, cloud: [0.35, 0.3, 0.0006, 0.35], aurora: [0, 0, 0, 0], river: [0, 0, 0, 0] };
    function inside(stage, k, t) {
      const [w] = k.size;
      stage.sky({ ...sky, sun: [w * (0.5 + 0.18 * Math.sin(k.seed)) - w * 0.15 * Math.sin(k.cam.x * 0.0001), 470, 0.9, 0], time: t }, 640);
      walls.forEach((one, i) => {
        one.land.each((piece, sx) => stage.layer(k.pictures[piece.kind], [sx, 0, PIECE, 1000], { fog: [one.fog, 0, 1], rim: 0.7, season: false }));
        one.worms.each((thread, sx) => threads(stage, k, one, thread, sx, t));
        one.gems.each((gem, sx) => crystal(stage, k, one, gem, sx, t));
        if (i < 2) S.mist(stage, 0.34 - 0.1 * i);
      });
    }
    function threads(stage, k, one, thread, sx, t) {
      const lit = 0.55 + 0.3 * Math.sin(t * 0.5 + thread.p);
      const y0 = one.roof + 20 + thread.y;
      for (let i = 0; i < thread.n; i += 1) {
        const u = (i + 0.6) / thread.n;
        const x = sx + Math.sin(t * 0.6 + thread.p + u * 1.4) * 5 * u * one.size;
        const size = (4 + 5 * Math.sin(u * 2.9)) * (0.6 + one.size * 0.6);
        stage.sprite(k.sheet, cells.glow, x, y0 + u * thread.long * (0.5 + one.size * 0.6), size * 2.6, size * 2.6, 0, own.worms, lit * (0.5 + 0.5 * Math.sin(t * 1.3 - u * 5 + thread.p)) * 0.9, 1);
      }
      stage.sprite(k.sheet, cells.glow, sx, y0, 90 * one.size, 60 * one.size, 0, own.worms, lit * 0.26, 1);
    }
    function crystal(stage, k, one, gem, sx, t) {
      const size = 150 * gem.s * one.size;
      //: On the rock of the piece it stands in: a crystal in the air was a lamp hung there.
      const [at, step] = [sx + k.cam.x * one.far, PIECE - 200];
      const piece = one.land.piece(Math.floor(at / step));
      const rock = one.stood[+piece.kind.slice(-1)];
      const u = clamp(at - piece.x, 0, PIECE);
      //: Set in as deep as the lowest rock under the whole of it, so that none stands on a point.
      gem.foot ??= Math.max(...[-0.3, 0, 0.3].map((d) => rock.floor(clamp(u + size * d, 0, PIECE))));
      gem.head ??= Math.min(...[-0.3, 0, 0.3].map((d) => rock.roof(clamp(u + size * d, 0, PIECE))));
      const y = gem.up ? gem.head - 26 : Math.min(LINE + 2, gem.foot + 12 + gem.y * one.foot * 0.6);
      const lit = shine(sx, gem.p, t);
      const mid = y + (gem.up ? 1 : -1) * size * 0.4;
      stage.sprite(k.sheet, cells.glow, sx, mid, size * 2.5, size * 2.1, 0, gem.tint, 0.42 * lit, 1);
      stage.sprite({ picture: k.pictures.gems, name: "gems" }, GEM(gem.n), sx, mid, size, size, (gem.up ? Math.PI : 0) + gem.a, gem.tint.map((v) => Math.min(1.25, v * (0.55 + 0.5 * lit))), 1);
      stage.sprite(k.sheet, cells.glow, sx, y, size * 1.1, size * 0.8, 0, mix(gem.tint, [1, 1, 1], 0.4), 0.34 * lit, 1);
    }
    //: A drop from the roof, and the ring it makes.
    function drip(stage, k, t) {
      const one = S.drip;
      if (t < one.at) return;
      if (!one.from) Object.assign(one, { from: t, x: roll.of(0.08, 0.92) * k.size[0] + k.cam.x, foot: roll.of(LINE + 40, 930) });
      const y = 90 + 420 * (t - one.from) ** 2;
      if (y < one.foot) stage.sprite(k.sheet, cells.disc, one.x - k.cam.x, y, 3, 14, 0, own.worms, 0.8);
      else { S.rings.add(one.x, one.foot, 0.9, 150); Object.assign(one, { from: 0, at: t + roll.of(1.4, 7) }); }
    }
    return {
      endless: true, line: LINE, S, going: 11, world: { sky: ["clear"], hour: "night" }, light: () => light,
      paint: () => [
        ["gems", 640, 160, gems(caps), { share: 1.4 }],
        ...walls.flatMap((one, i) => [0, 1].map((n) => [`wall${i} ${n}`, PIECE, 1000, wall({ roof: one.roof, floor: one.foot + 1000 - LINE - 40, colour: tone(rock, [1.1, 0.95, 0.8][i]), pillars: Math.max(0, worn.pillars[i] + [n, n, -n][i]), teeth: Math.round([26, 20, 14][i] * worn.teeth), stood: one.stood[n] }), { share: [0.45, 0.55, 0.7][i] }])),
        ...[0, 1].map((n) => [`mouth${n}`, 1900, 1000, wall({ roof: 6, floor: 26, colour: tone(rock, 0.34), pillars: 0, teeth: 9 }), { front: true, share: 0.4 }]),
      ],
      frame(k, t) {
        const { back: stage, cam, size } = k;
        S.wave = null;
        S.ring.draw((go, one) => { S.wave = { x: one.x, r: go * size[0] * 1.15, k: ease(0, 0.06, go) * (1 - go) }; });
        stage.over(() => inside(stage, k, t));
        stage.water({ line: LINE, go: cam.x * 0.00065, deep: tone(own.deep, 0.5), near: tone(own.deep, 0.28), glint: own.worms, sun: [size[0] * 0.5, 0, 0.35, 0], rough: 0.34, rings: S.rings.now() });
        drip(stage, k, t);
        for (const one of S.dust) {
          const x = ((one.x * (size[0] + 100) + t * one.v - cam.x * one.z) % (size[0] + 100) + size[0] + 100) % (size[0] + 100) - 50;
          stage.sprite(k.sheet, cells.glow, x, 960 * one.y + Math.sin(t * 0.3 + one.p) * 20, 9 * one.z, 9 * one.z, 0, own.worms, 0.5 * clamp(Math.sin(t * 0.5 + one.p * 3)), 1);
        }
      },
      //: The rock at your shoulder, nearly black, and the first of the way out.
      fore: (k) => S.mouth.each((one, sx) => k.front.layer(k.pictures[one.kind], [sx, 0, 1900, 1000], { season: false, dim: 0.5 })),
    };
  };
})();
