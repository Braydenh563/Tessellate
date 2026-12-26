// screensaver-lanterns.js: Lantern river. The one night of the year a river town lets its lanterns go: some up, some down
// the water, each with a wish in it nobody else will read. Depth is all it is made of: every lantern has its own distance,
// and its size, its pace, its light on the water and how it slides past as the view moves all come from that one number.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const LINE = 610;
  const [BANK, ROOFS] = [1700, 260];
  //: Four papers on one sheet, so that a sky of them is drawn in one go: a tall one for the air, a round one, a box, a
  //: flower for the water. White, shaded as lit from inside; each lantern is given its colour as it is drawn.
  const SHAPES = ["tall", "round", "box", "bloom"];
  const cut = Object.fromEntries(SHAPES.map((name, i) => [name, [i / 4 + 0.002, 0.004, (i + 1) / 4 - 0.002, 0.996]]));
  function outline(ctx, name) {
    ctx.beginPath();
    if (name === "tall") { ctx.moveTo(-30, 50); ctx.bezierCurveTo(-48, 10, -48, -50, -22, -56); ctx.lineTo(22, -56); ctx.bezierCurveTo(48, -50, 48, 10, 30, 50); }
    if (name === "round") ctx.ellipse(0, 0, 50, 42, 0, 0, P.TAU);
    if (name === "box") { ctx.moveTo(-34, -44); ctx.lineTo(34, -44); ctx.lineTo(28, 40); ctx.lineTo(-28, 40); }
    ctx.closePath();
  }
  function bloom(ctx) {
    for (const [n, wide, tall, shade] of [[7, 52, 40, 0.62], [6, 38, 44, 0.8], [4, 20, 40, 1]]) {
      for (let i = 0; i < n; i += 1) {
        const a = (i / (n - 1) - 0.5) * 2;
        P.shape(ctx, css([255 * shade, 250 * shade, 240 * shade]), () => { ctx.moveTo(a * wide * 0.3 - 8, 22); ctx.quadraticCurveTo(a * wide - 12, 0, a * wide, 22 - tall * (1 - 0.35 * a * a)); ctx.quadraticCurveTo(a * wide + 14, 4, a * wide * 0.3 + 8, 22); });
      }
    }
    P.glow(ctx, 0, 4, 34, [255, 255, 255], 0.9, 0.1);
    P.shape(ctx, css([150, 150, 150]), () => ctx.ellipse(0, 24, 34, 6, 0, 0, P.TAU));
  }
  function papers(ctx, roll) {
    SHAPES.forEach((name, i) => {
      ctx.save();
      ctx.translate(i * 128 + 64, 64);
      if (name === "bloom") { bloom(ctx); return void ctx.restore(); }
      outline(ctx, name);
      const lit = ctx.createRadialGradient(0, 26, 4, 0, 8, 74);
      for (const [at, v] of [[0, 255], [0.3, 236], [0.7, 176], [1, 108]]) lit.addColorStop(at, css([v, v, v]));
      ctx.fillStyle = lit;
      ctx.fill();
      ctx.save();
      ctx.clip();
      //: The ribs under the paper, and the paper's own creases.
      const ribs = name === "round" ? [-28, -14, 0, 14, 28] : name === "box" ? [-44, 0, 40] : [-30, 0, 30];
      for (const y of ribs) { ctx.beginPath(); ctx.ellipse(0, y - 6, 56, 9, 0, 0, Math.PI); ctx.lineWidth = 1.6; ctx.strokeStyle = "rgba(0,0,0,0.26)"; ctx.stroke(); }
      for (let n = 0; n < 9; n += 1) P.line(ctx, [[roll.near(46), -56], [roll.near(40), 52]], 1, "rgba(255,255,255,0.14)");
      ctx.restore();
      if (name !== "tall") for (const y of [name === "box" ? -46 : -42, 41]) { ctx.fillStyle = "rgba(60,60,60,1)"; ctx.fillRect(-20, y - 3, 40, 6); }
      if (name !== "tall") P.line(ctx, [[0, 42], [0, 62]], 2, "rgba(130,130,130,0.9)");
      ctx.restore();
    });
  }

  //: The town over the water, built another way each time: tiled roofs that turn up, stepped gables, or domes and flat tops.
  const TOWNS = {
    tiled(ctx, x, y, w, colour) { P.shape(ctx, css(colour), () => { ctx.moveTo(x - 14, y + 4); ctx.quadraticCurveTo(x + w * 0.16, y - 2, x + w * 0.3, y - w * 0.28); ctx.lineTo(x + w * 0.7, y - w * 0.28); ctx.quadraticCurveTo(x + w * 0.84, y - 2, x + w + 14, y + 4); }); },
    gables(ctx, x, y, w, colour) { P.shape(ctx, css(colour), () => { ctx.moveTo(x, y + 2); for (let i = 0; i < 4; i += 1) { ctx.lineTo(x + w * i * 0.11, y - w * i * 0.2); ctx.lineTo(x + w * (i + 1) * 0.11, y - w * i * 0.2); } for (let i = 3; i >= 0; i -= 1) { ctx.lineTo(x + w * (1 - (i + 1) * 0.11), y - w * i * 0.2); ctx.lineTo(x + w * (1 - i * 0.11), y - w * i * 0.2); } ctx.lineTo(x + w, y + 2); }); },
    domes(ctx, x, y, w, colour, roll) { if (roll() < 0.45) return P.shape(ctx, css(colour), () => { ctx.moveTo(x + w * 0.1, y + 2); ctx.bezierCurveTo(x - w * 0.02, y - w * 0.4, x + w * 0.44, y - w * 0.46, x + w * 0.5, y - w * 0.72); ctx.bezierCurveTo(x + w * 0.56, y - w * 0.46, x + w * 1.02, y - w * 0.4, x + w * 0.9, y + 2); }); ctx.fillStyle = css(colour); for (let i = 0; i < 5; i += 1) ctx.fillRect(x + i * w / 5, y - 7, w / 8, 9); return undefined; },
  };
  //: One bank of houses, and apart from it what is lit in them: the windows keep their own light when the walls are in the dark.
  function bank(kind, small) {
    const plan = (roll, w) => {
      const all = [];
      for (let x = 150; x < w - 230;) { const wide = roll.of(54, 118) * small; all.push({ x, wide, tall: roll.of(56, 178) * small * (0.6 + 0.4 * P.inner(x, w, 120, 300)), shade: roll.of(0.7, 1.15), seed: roll() * 1e6 }); x += wide * roll.of(0.82, 1.2); }
      return all;
    };
    const wall = (ctx, roll, w, h) => {
      P.land(ctx, w, h, (x) => h - 26 - 12 * P.inner(x, w), { colour: [70, 72, 80], roll, strokes: 0.5 });
      for (const one of plan(P.dice(roll.seeded), w)) {
        const own = P.dice(one.seed);
        const colour = tone(own.pick([[150, 132, 122], [128, 126, 138], [164, 146, 120], [120, 108, 112]]), one.shade);
        const y = h - 24 - one.tall;
        ctx.fillStyle = css(colour);
        ctx.fillRect(one.x, y, one.wide, one.tall + 14);
        ctx.fillStyle = "rgba(20,20,34,0.22)";
        ctx.fillRect(one.x + one.wide * 0.7, y, one.wide * 0.3, one.tall + 14);
        TOWNS[kind](ctx, one.x, y, one.wide, tone(own.pick([[92, 76, 84], [78, 80, 98], [108, 74, 66]]), one.shade), own);
      }
      P.feather(ctx, w, h);
    };
    const lit = (ctx, roll, w, h) => {
      for (const one of plan(P.dice(roll.seeded), w)) {
        const own = P.dice(one.seed + 5);
        const [across, down] = [Math.max(2, Math.round(one.wide / (20 * small))), Math.max(1, Math.floor(one.tall / (30 * small)))];
        for (let i = 0; i < across; i += 1) for (let k = 0; k < down; k += 1) {
          if (own() > 0.46) continue;
          const [x, y] = [one.x + (i + 0.5) * one.wide / across, h - 16 - one.tall + k * 30 * small + 10 * small];
          P.glow(ctx, x, y, 15 * small, [255, 170, 80], 0.5);
          ctx.fillStyle = css(own.pick([[255, 214, 140], [255, 190, 104], [255, 232, 180]]), own.of(0.7, 1));
          ctx.fillRect(x - 3.6 * small, y - 6 * small, 7.2 * small, 12 * small);
        }
      }
    };
    return { wall, lit };
  }

  const COLOURS = [
    { air: [[1, 0.62, 0.26], [1, 0.72, 0.38], [1, 0.5, 0.2]], water: [[1, 0.6, 0.66], [1, 0.82, 0.56], [0.92, 0.66, 1]] },
    { air: [[1, 0.42, 0.26], [1, 0.58, 0.3], [1, 0.78, 0.42]], water: [[1, 0.74, 0.4], [1, 0.46, 0.4], [1, 0.9, 0.7]] },
    { air: [[1, 0.8, 0.5], [0.98, 0.66, 0.62], [0.72, 0.8, 1]], water: [[0.6, 0.92, 0.9], [0.8, 0.76, 1], [1, 0.84, 0.6]] },
  ];

  const strung = [0.08, 0.24, 0.41, 0.58, 0.76, 0.92];
  const hang = (u) => 24 + 150 * 4 * u * (1 - u);
  function string(c) {
    c.beginPath();
    for (let i = 0; i <= 60; i += 1) c.lineTo(i * 25, hang(i / 60));
    c.lineWidth = 2.6;
    c.strokeStyle = css([60, 52, 58]);
    c.stroke();
  }
  const wrap = (x, span) => ((x % span) + span) % span;
  function people(kit, colour) {
    const { roll } = kit;
    //: They are let go in crowds, so the sky is never evenly dotted: a lantern's turn is that of its crowd, give or take.
    const crowds = L.list(4, () => [roll(), roll()]);
    const most = kit.run.small ? 26 : kit.run.behind ? 44 : 78;
    const air = L.list(most, (i) => {
      const [when, where] = crowds[i % crowds.length];
      const z = 0.1 + 1.05 * roll() ** 2.3;
      return { z, x: where + roll.near(0.34), at: when + roll.near(0.2), v: roll.of(0.8, 1.2), p: roll() * 9, tint: roll.pick(colour.air), cell: roll() < 0.72 ? cut.tall : roll() < 0.5 ? cut.round : cut.box };
    }).sort((a, b) => a.z - b.z);
    const floats = L.list(kit.run.behind ? 16 : 28, () => { const z = 0.16 + 0.9 * roll() ** 1.5; return { z, x: roll(), v: roll.of(4, 9), p: roll() * 9, tint: roll.pick(colour.water), cell: roll() < 0.6 ? cut.bloom : cut.box }; }).sort((a, b) => a.z - b.z);
    return { air, floats };
  }
  //: What is drawn of lanterns: one, the dragon made of them, and a boat with some hung up in it.
  function lit(kit, colour) {
    const { cells } = kit;
    const beat = (one, t) => 0.86 + 0.14 * Math.sin(t * 5.1 + one.p * 7) * Math.sin(t * 2.7 + one.p);
    const lantern = (stage, k, one, x, y, size, alpha, lean = 0) => {
      const glow = beat(one, k.t) * alpha;
      stage.sprite(k.sheet, cells.glow, x, y + size * 0.1, size * 3.4, size * 3.4, 0, one.tint, 0.3 * glow, 1);
      stage.sprite(k.papers, one.cell, x, y, size, size, lean, mix(one.tint, [1, 0.96, 0.84], 0.32), alpha);
      stage.sprite(k.sheet, cells.glow, x, y + size * 0.2, size * 0.9, size * 0.9, 0, [1, 0.86, 0.6], 0.5 * glow, 1);
    };
    function dragon(stage, k, one, go) {
      const n = 22;
      const x0 = one.way > 0 ? -160 + go * (k.size[0] + 1300) : k.size[0] + 160 - go * (k.size[0] + 1300);
      for (let i = n; i >= 0; i -= 1) {
        const x = x0 - one.way * i * 40;
        const y = one.y + Math.sin(k.t * 0.9 - i * 0.34 + one.p) * 58 + Math.sin(k.t * 0.37 + i * 0.12) * 22;
        const size = i ? 62 * (1 - 0.6 * (i / n) ** 2) : 88;
        lantern(stage, k, { p: i, tint: i % 2 ? [1, 0.36, 0.2] : [1, 0.68, 0.24], cell: cut.round }, x, y, size, 1);
        if (i) continue;
        for (const dy of [-1, 1]) stage.sprite(k.sheet, cells.streak, x + one.way * 34, y + dy * 40, 8, 54, one.way * (1.1 + dy * 0.7), [1, 0.8, 0.4], 0.9);
        stage.sprite(k.sheet, cells.disc, x + one.way * 20, y - 12, 13, 13, 0, [1, 1, 0.9], 1);
        stage.sprite(k.sheet, cells.disc, x + one.way * 23, y - 12, 6, 6, 0, [0.1, 0.05, 0.05], 1);
      }
    }
    function boat(stage, k, x, one) {
      const y = LINE + 96;
      stage.layer(k.pictures.boat, P.box(one.way < 0, x - 120, y - 64 + Math.sin(k.t * 0.8) * 2, 240, 84), { rim: 1, season: false });
      for (let i = 0; i < one.n; i += 1) lantern(stage, k, { p: i * 2.1, tint: colour.air[i % 3], cell: cut.round }, x - 70 + 140 * i / Math.max(1, one.n - 1), y - 62 + Math.sin(k.t * 0.8) * 2, 25, 1);
      stage.sprite(k.sheet, cells.glow, x, y + 44, 210, 70, 0, [1, 0.56, 0.24], 0.34, 1);
    }
    return { beat, lantern, dragon, boat };
  }
  function pictures(kit, far, near) {
    const seeded = (made, i) => (ctx, r, w, h) => { r.seeded = kit.seed + i * 977; made(ctx, r, w, h); };
    return [
        L.moonly(kit), ["papers", 512, 128, papers, { share: 1.5 }], ["papersNear", 512, 128, papers, { front: true }], ["string", 1500, 210, string, { front: true }],
        ["hills", 1900, 240, (c, r, w, h) => { const line = P.wave(r, 0.0024, 4); const top = (x) => h - 60 - 130 * P.inner(x, w) * (0.5 + 0.5 * line(x)); P.land(c, w, h, top, { colour: [92, 104, 124], roll: r, strokes: 0.6 }); P.wood(c, w, top, { colour: [70, 84, 100], roll: r, tall: 15, gap: 8 }); P.feather(c, w, h); }, { share: 0.7 }],
        ...[0, 1].flatMap((i) => [[`far${i}`, BANK, 166, seeded(far.wall, i), { share: 0.8 }], [`far${i} lit`, BANK, 166, seeded(far.lit, i), { share: 0.8 }], [`near${i}`, BANK, ROOFS, seeded(near.wall, i + 4)], [`near${i} lit`, BANK, ROOFS, seeded(near.lit, i + 4)]]),
        ["boat", 240, 84, (c) => { P.shape(c, css([92, 66, 54]), () => { c.moveTo(4, 44); c.quadraticCurveTo(120, 74, 236, 38); c.quadraticCurveTo(206, 82, 120, 82); c.quadraticCurveTo(34, 82, 4, 44); }); P.line(c, [[44, 60], [44, 8], [196, 8], [196, 58]], 3, css([70, 50, 44])); P.shape(c, css([54, 44, 52]), () => { c.moveTo(146, 60); c.quadraticCurveTo(150, 26, 162, 26); c.quadraticCurveTo(176, 28, 176, 60); }); P.disc(c, 162, 22, 8, css([54, 44, 52])); }],
      ];
  }

  screensaverPlaces.lanterns = (kit) => {
    const { roll, cells } = kit;
    const T = P.travel(kit);
    const dark = P.darkly(kit);
    const kind = roll.pick(Object.keys(TOWNS));
    const colour = roll.pick(COLOURS);
    const [far, near] = [bank(kind, 0.62), bank(kind, 1)];
    const { air, floats } = people(kit, colour);
    const { beat, lantern, dragon, boat } = lit(kit, colour);
    const sheet = (k) => ({ picture: k.pictures.papers, name: "papers" });
    const S = {
      kind, stars: L.stars(kit, 260, { line: 520 }), mist: L.mist(kit, 6, { y: [LINE - 40, LINE + 20], far: 0.3 }),
      boat: T.passer({ far: 0.5, gap: [14, 70], speed: [10, 18], room: 190, start: () => ({ n: 3 + Math.floor(roll() * 4) }) }),
      //: Not every night: a dragon made of lanterns, swimming through the others.
      dragon: L.sometimes(kit, { gap: [50, 170], lasts: [40, 52], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(230, 330), p: roll() * 9 }) }),
      row: { far: T.land("far", { far: 0.16, wide: BANK, kinds: ["far0", "far1"], turned: false }), near: T.land("near", { far: 0.34, wide: BANK, kinds: ["near0", "near1"], turned: false }), hills: T.land("hills", { far: 0.07, wide: 1900, kinds: ["hills"] }) },
      strings: T.land("strings", { far: 1.3, wide: 1500, lap: 0, kinds: ["string"], turned: false }),
    };
    const wide = (k) => k.size[0] + 500;
    //: All that is over the water, which the water then gives back.
    function above(stage, k, t) {
      const { pictures: pic, world } = k;
      stage.sky(world.sky, LINE);
      S.stars(stage, world.stars);
      L.moon(k, stage, 1);
      S.row.hills.each((one, sx) => stage.layer(pic.hills, P.box(one.flip, sx, LINE - 230, 1900, 240), { fog: [0.42, 0.3, 1], rim: 0.4 }));
      for (const [name, y, h, fog] of [["far", LINE - 158, 166, 0.34], ["near", LINE - ROOFS + 8, ROOFS, 0.08]]) {
        S.row[name].each((one, sx) => {
          stage.layer(pic[one.kind], [sx, y, BANK, h], { fog: [fog, 0.3, 1.4], rim: 0.6, season: false });
          stage.layer(pic[`${one.kind} lit`], [sx, y, BANK, h], { own: 1, alpha: (name === "far" ? 0.7 : 0.95) * ease(0.1, 0.4, world.dark), season: false });
        });
        if (name === "far") S.mist(stage, 0.24);
      }
      const span = wide(k);
      for (const one of air) {
        const go = (one.at + t * one.v * (0.005 + 0.012 * one.z)) % 1;
        const y = LINE - 14 + one.z * 90 - go * (LINE + 220);
        const x = wrap(one.x * span + go * 170 * one.z + Math.sin(t * 0.3 + one.p) * 14 * one.z - k.cam.x * one.z * 0.8, span) - 250;
        lantern(stage, k, one, x, y, 13 + 88 * one.z, ease(0, 0.05, go) * (1 - ease(0.9, 1, go)) * (0.55 + 0.45 * ease(0.1, 0.5, one.z)), Math.sin(t * 0.7 + one.p) * 0.09);
      }
      S.dragon.draw((go, one) => dragon(stage, k, one, go));
    }
    function afloat(stage, k, t) {
      const span = wide(k);
      let sailed = false;
      const sail = () => { sailed = true; S.boat.draw((x, one) => boat(stage, k, x, one)); };
      for (const one of floats) {
        if (!sailed && one.z > 0.5) sail();
        const y = LINE + 14 + one.z ** 1.35 * 330 + Math.sin(t * 0.9 + one.p) * 2.4 * one.z;
        const x = wrap(one.x * span + t * one.v * one.z - k.cam.x * (0.34 + one.z * 0.75), span) - 250;
        const size = 16 + 74 * one.z;
        stage.sprite(k.sheet, cells.glow, x + Math.sin(t * 1.4 + one.p) * 3, y + size * 0.95, size * 1.1, size * 2.5, 0, one.tint, 0.4 * beat(one, t), 1);
        lantern(stage, k, one, x, y, size, 1, Math.sin(t * 0.8 + one.p) * 0.05);
      }
      if (!sailed) sail();
    }
    return {
      endless: true, line: LINE, S, going: 13,
      world: { sky: ["clear", "fair"], hour: dark ? "night" : "dusk", moonlit: 1.5 },
      paint: () => pictures(kit, far, near),
      frame(k, t) {
        const { back: stage, world, cam } = k;
        k.papers = sheet(k);
        stage.over(() => above(stage, k, t));
        stage.water({ line: LINE + 4, go: cam.x * 0.00045, deep: tone(world.sky.top, 0.5), near: mix([0.03, 0.05, 0.09], world.sky.mid, 0.3), glint: [1, 0.66, 0.36], sun: [world.moon.x, 0, 0.5, 0], rough: 1.1 });
        afloat(stage, k, t);
      },
      //: A string of them over the near bank, close enough to be out of the light.
      fore(k, t) {
        S.strings.each((one, sx) => {
          k.front.layer(k.pictures.string, [sx, -34, 1500, 210], { own: 0.1, season: false });
          strung.forEach((u, i) => {
            const [x, y] = [sx + u * 1500, -34 + hang(u) + 34];
            const tint = colour.air[(i + (one.i & 7)) % 3];
            const turn = Math.sin(t * 0.8 + i) * 0.07; // from its hook
            k.front.sprite(k.frontSheet, cells.glow, x, y, 260, 260, 0, tint, 0.24 * beat({ p: i }, t), 1);
            k.front.sprite({ picture: k.pictures.papersNear, name: "papersNear" }, cut.round, x - Math.sin(turn) * 42, y - 42 + Math.cos(turn) * 42, 84, 84, turn, mix(tint, [1, 0.9, 0.7], 0.2), 1);
          });
        });
      },
    };
  };
})();
