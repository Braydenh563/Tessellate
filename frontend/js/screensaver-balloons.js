// screensaver-balloons.js: Balloon morning. A canyon before breakfast, and everybody who got up for it: balloons at every
// height and distance, the near ones close enough to hear, the far ones only dots of colour down where the river turns.
// No two are sewn alike. In the dark they are lit from inside, one burner and then another, like a slow conversation.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const [W, H] = [200, 280]; // one balloon's picture
  const SETS = [
    [[214, 84, 62], [240, 186, 92], [246, 236, 214], [64, 108, 142]], [[226, 122, 70], [92, 142, 132], [246, 224, 180], [142, 66, 84]],
    [[84, 104, 168], [236, 196, 108], [240, 236, 228], [206, 90, 92]], [[176, 82, 116], [244, 176, 128], [250, 236, 222], [82, 122, 116]],
  ];
  //: What the river has cut, or not: red rock, white rock, a valley with fields in it, or mountains with the snow still on.
  const LANDS = [
    { beds: [[186, 112, 80], [208, 142, 98], [164, 92, 72], [222, 170, 124], [178, 104, 76], [198, 128, 90], [150, 84, 70]], bush: [104, 112, 70], shape: "mesas" },
    { beds: [[222, 206, 184], [204, 178, 160], [236, 224, 204], [190, 160, 150], [226, 200, 170], [212, 194, 184], [176, 150, 148]], bush: [122, 126, 92], shape: "mesas" },
    { beds: [[122, 148, 82], [150, 168, 92], [202, 186, 108], [104, 134, 78], [176, 176, 100], [136, 122, 78], [92, 122, 76]], bush: [84, 112, 62], shape: "hills" },
    { beds: [[112, 120, 138], [92, 104, 124], [82, 108, 96], [132, 138, 152], [74, 100, 88], [100, 112, 128], [88, 110, 100]], bush: [58, 86, 74], shape: "peaks" },
  ];
  //: How a balloon is sewn: which of its colours is at gore `g` of twelve and `v` of the way down.
  const SEWN = {
    gores: (g) => g % 4,
    halves: (g) => (g >> 1) % 2 ? 0 : 2,
    bands: (g, v) => Math.floor(v * 7) % 4,
    checks: (g, v) => (g + Math.floor(v * 8)) % 2 ? 0 : 1 + ((g >> 1) % 3),
    zigzag: (g, v) => Math.floor(v * 9 + (g % 2) * 0.9) % 3,
    swirl: (g, v) => Math.floor((g + v * 9) / 2) % 4,
    cat: (g, v) => (v < 0.2 ? 0 : v > 0.74 ? 2 : 1),
    crown: (g, v) => (v < 0.24 ? 0 : v > 0.7 ? 3 : v > 0.42 && v < 0.54 ? 1 : 2),
  };
  //: Half its width, `v` of the way from its crown to its mouth.
  const girth = (v) => (v < 0.42 ? Math.sqrt(Math.max(0, 1 - ((0.42 - v) / 0.42) ** 2)) : 1 - 0.83 * ((v - 0.42) / 0.58) ** 1.7);
  function balloon(kind, colours) {
    return (ctx, roll) => {
      const turn = roll() * 0.9;
      const [mid, top, deep, wide] = [W / 2, 6, 204, 92];
      const rows = 40;
      for (let r = 0; r < rows; r += 1) {
        const [v, w] = [r / rows, (r + 1) / rows];
        for (let g = -1; g < 13; g += 1) {
          const [a, b] = [g, g + 1].map((n) => clamp((n + turn - 6) / 6, -1, 1) * Math.PI / 2);
          if (a === b) continue;
          const colour = tone(colours[SEWN[kind]((g + 12) % 12, v)], 0.9);
          const [x0, x1, x2, x3] = [Math.sin(a) * girth(v), Math.sin(b) * girth(v), Math.sin(b) * girth(w), Math.sin(a) * girth(w)].map((x) => mid + x * wide);
          ctx.fillStyle = css(colour);
          ctx.beginPath();
          ctx.moveTo(x0 - 0.3, top + v * deep); ctx.lineTo(x1 + 0.3, top + v * deep); ctx.lineTo(x2 + 0.3, top + w * deep + 0.5); ctx.lineTo(x3 - 0.3, top + w * deep + 0.5);
          ctx.fill();
        }
      }
      ctx.globalCompositeOperation = "source-atop";
      for (let g = 0; g < 13; g += 1) {
        const a = clamp((g + turn - 6) / 6, -1, 1) * Math.PI / 2;
        P.line(ctx, L.list(24, (i) => [mid + Math.sin(a) * girth(i / 23) * wide, top + i / 23 * deep]), 1, "rgba(40,26,30,0.3)");
      }
      if (kind === "cat") face(ctx, mid, colours);
      //: Round, and lit from the upper left.
      const round = ctx.createRadialGradient(mid - 34, 58, 8, mid, 88, 118);
      round.addColorStop(0, "rgba(255,250,236,0.42)"); round.addColorStop(0.42, "rgba(255,250,236,0)"); round.addColorStop(0.72, "rgba(40,24,50,0.16)"); round.addColorStop(1, "rgba(40,24,50,0.52)");
      ctx.fillStyle = round;
      ctx.fillRect(0, 0, W, 214);
      ctx.globalCompositeOperation = "source-over";
      for (const [from, to] of [[-15, -11], [15, 11], [-5, -4], [5, 4]]) P.line(ctx, [[mid + from, 208], [mid + to, 250]], 1, css([70, 58, 56]));
      P.shape(ctx, css([128, 88, 58]), () => { ctx.moveTo(mid - 13, 250); ctx.lineTo(mid + 13, 250); ctx.lineTo(mid + 11, 270); ctx.lineTo(mid - 11, 270); });
      P.line(ctx, [[mid - 14, 250], [mid + 14, 250]], 4, css([92, 60, 44]));
      for (let y = 256; y < 270; y += 4) P.line(ctx, [[mid - 11, y], [mid + 11, y]], 0.8, css([84, 56, 40], 0.7));
      for (const dx of L.list(1 + Math.floor(roll() * 3), (i) => i * 8 - 7)) { P.disc(ctx, mid + dx, 242, 3, css([70, 54, 56])); P.shape(ctx, css(roll.pick(colours)), () => ctx.rect(mid + dx - 3.4, 244, 6.8, 6)); }
    };
  }

  //: Somebody had one made with a face on it.
  function face(ctx, mid, colours) {
    const ink = css([62, 44, 46]);
    ctx.globalCompositeOperation = "source-over";
    for (const s of [-1, 1]) {
      P.shape(ctx, css(tone(colours[0], 0.9)), () => { ctx.moveTo(mid + s * 78, 48); ctx.lineTo(mid + s * 74, 0); ctx.lineTo(mid + s * 34, 16); });
      P.shape(ctx, css(colours[2]), () => ctx.ellipse(mid + s * 32, 84, 13, 16, 0, 0, P.TAU));
      P.shape(ctx, ink, () => ctx.ellipse(mid + s * 30, 86, 6, 12, 0, 0, P.TAU));
      for (const dy of [-5, 4, 13]) P.line(ctx, [[mid + s * 30, 116 + dy * 0.4], [mid + s * 70, 112 + dy * 1.4]], 1.8, ink);
      P.line(ctx, [[mid, 112], [mid + s * 5, 121], [mid + s * 15, 119]], 2.6, ink);
    }
    P.shape(ctx, css([222, 128, 128]), () => { ctx.moveTo(mid - 8, 103); ctx.lineTo(mid + 8, 103); ctx.lineTo(mid, 113); });
    ctx.globalCompositeOperation = "source-atop";
  }

  //: Country that was never cut: hills with their fields on them, or mountains with the snow still on.
  function heights({ beds, bush, shape }, { tall, floor }) {
    const steep = shape === "peaks";
    return (ctx, roll, w, h) => {
      const [swell, rough] = [P.wave(roll, steep ? 0.0016 : 0.0009, steep ? 4 : 2), P.wave(roll, 0.05, 4)];
      const top = (x) => (floor * 0.75 + tall * (steep ? (1 - Math.abs(swell(x))) ** 1.6 * 1.25 + rough(x) * 0.09 : 0.5 + 0.42 * swell(x))) * (0.5 + 0.5 * P.inner(x, w, 60, 420));
      P.shape(ctx, css(beds[0]), () => { ctx.moveTo(0, h); for (let x = 0; x <= w; x += 4) ctx.lineTo(x, h - top(x)); ctx.lineTo(w, h); });
      ctx.globalCompositeOperation = "source-atop";
      if (steep) {
        for (let i = 0; i < w / 4; i += 1) { const x = roll() * w; const y = h - top(x); P.line(ctx, [[x, y], [x + roll.near(26), y + roll.of(40, 200)]], roll.of(3, 16), css(tone(roll.pick(beds), roll.of(0.7, 1.2)), 0.36)); }
        const snow = h - floor * 0.75 - tall * 0.52;
        for (let x = 0; x < w; x += 5) { const y = h - top(x); const down = Math.max(0, snow - y) * (0.72 + 0.4 * rough(x * 3)); if (down > 2) P.shape(ctx, css(top(x + 6) > top(x) ? [244, 247, 252] : [196, 208, 230]), () => { ctx.moveTo(x, y - 1); ctx.lineTo(x + 6, h - top(x + 6) - 1); ctx.lineTo(x + 6, y + down); ctx.lineTo(x, y + down * 0.9); }); }
      } else {
        //: Fields: strips across the slope, each its own crop, with a hedge between.
        for (let row = 0; row < 9; row += 1) for (let x = -60; x < w;) {
          const wide = roll.of(90, 260);
          const at = (px, r) => h - top(Math.min(w, Math.max(0, px))) + 8 + r ** 1.35 * 15;
          const field = () => { ctx.moveTo(x, at(x, row)); for (let i = 1; i <= 6; i += 1) ctx.lineTo(x + wide * i / 6, at(x + wide * i / 6, row)); for (let i = 6; i >= 0; i -= 1) ctx.lineTo(x + wide * i / 6 + 26, at(x + wide * i / 6 + 26, row + 1)); };
          P.shape(ctx, css(tone(roll.pick(beds), roll.of(0.88, 1.1))), field);
          for (let i = 0; i < wide / 9; i += 1) P.disc(ctx, x + i * 9, at(x + i * 9, row), roll.of(1.5, 4.5), css(tone(bush, roll.of(0.7, 1.1))));
          x += wide;
        }
      }
      const shade = ctx.createLinearGradient(0, h - floor, 0, h);
      shade.addColorStop(0, "rgba(60,60,90,0)"); shade.addColorStop(1, "rgba(60,60,90,0.4)");
      ctx.fillStyle = shade;
      ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "source-over";
      const stand = L.list(steep ? 70 : 34, () => roll.of(100, w - 100)).map((x) => [x, h - top(x) + roll.of(steep ? 90 : 10, steep ? 230 : 130)]).sort((a, b) => a[1] - b[1]);
      for (const [x, y] of stand) steep ? P.pine(ctx, x, y, roll.of(26, 60), { roll }) : P.broadleaf(ctx, x, y, roll.of(10, 24), { roll, many: 0.4, colour: bush });
      P.feather(ctx, w, h, 100);
    };
  }

  //: Rock laid down in beds and cut by a river: steps and cliffs, each bed its own colour all the way along.
  function mesas({ beds: BEDS, bush }, { tall, gap, floor }) {
    return (ctx, roll, w, h) => {
      const all = [];
      for (let x = 170; x < w - 300;) { const wide = roll.of(150, 470); if (roll() > gap) all.push({ x, wide, high: tall * roll.of(0.5, 1), steps: 2 + Math.floor(roll() * 3) }); x += wide * roll.of(0.7, 1.25); }
      const rough = P.wave(roll, 0.02, 4);
      const base = (x) => floor * (0.7 + 0.3 * rough(x * 0.16)) * (0.6 + 0.4 * P.inner(x, w));
      const top = (x) => all.reduce((most, one) => {
        const u = Math.min(x - one.x, one.x + one.wide - x) + rough(x * 1.3) * 9;
        if (u <= 0) return most;
        const step = one.wide * 0.16 / one.steps;
        const n = Math.min(one.steps, Math.floor(u / step) + 1);
        return Math.max(most, base(x) + one.high * (n - 0.22 + 0.22 * Math.min(1, (u % step) / step)) / one.steps * P.inner(x, w, 90, 60));
      }, base(x));
      P.shape(ctx, css(BEDS[0]), () => { ctx.moveTo(0, h); for (let x = 0; x <= w; x += 3) ctx.lineTo(x, h - top(x)); ctx.lineTo(w, h); });
      ctx.globalCompositeOperation = "source-atop";
      for (let y = 0, i = Math.floor(roll() * 7); y < h; i += 1) {
        const deep = roll.of(9, 34);
        ctx.fillStyle = css(tone(BEDS[i % BEDS.length], roll.of(0.9, 1.08)));
        ctx.beginPath();
        for (let x = 0; x <= w; x += 24) ctx.lineTo(x, h - y + rough(x * 0.3 + y) * 5);
        for (let x = w; x >= 0; x -= 24) ctx.lineTo(x, h - y - deep + rough(x * 0.3 + y + deep) * 5);
        ctx.fill();
        y += deep;
      }
      //: Gullies in the shade, and the side of each cliff that has the sun.
      for (let i = 0; i < w / 6; i += 1) { const x = roll() * w; const y = h - top(x); P.line(ctx, [[x, y + roll.of(2, 24)], [x + roll.near(4), Math.min(y + roll.of(40, 170), h - base(x) + 6)]], roll.of(1, 6), css(roll() < 0.62 ? [84, 48, 52] : [250, 206, 158], roll.of(0.1, 0.32))); }
      const shade = ctx.createLinearGradient(0, h - floor - tall * 0.3, 0, h);
      shade.addColorStop(0, "rgba(90,50,70,0)"); shade.addColorStop(1, "rgba(90,56,84,0.42)");
      ctx.fillStyle = shade;
      ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "source-over";
      for (let i = 0; i < 60; i += 1) { const x = roll.of(100, w - 100); P.broadleaf(ctx, x, h - base(x) + roll.of(4, 40), roll.of(6, 15), { roll, many: 0.3, colour: bush }); }
      P.feather(ctx, w, h, 100);
    };
  }

  screensaverPlaces.balloons = (kit) => {
    const { roll, cells } = kit;
    const T = P.travel(kit);
    const dark = P.darkly(kit, true);
    const asked = { dawn: "dawn", day: "day", dusk: "dusk", night: "night" }[kit.rec.hour];
    const colours = roll.pick(SETS);
    const land = roll.pick(LANDS);
    const ground = (size) => (land.shape === "mesas" ? mesas : heights)(land, size);
    const odd = roll() < 0.4;
    const names = Object.keys(SEWN).filter((name) => name !== "cat").map((name) => [roll(), name]).sort((a, b) => a[0] - b[0]).slice(0, 5).map(([, name], i) => (odd && i === 4 ? "cat" : name));
    const most = kit.run.small ? 9 : kit.run.behind ? 11 : 17;
    //: A balloon's distance is all its own; more are far than near, and only ever one or two fill the view.
    const fleet = L.list(most, (i) => {
      const z = i < 2 ? roll.of(0.72, 1.05) : 0.07 + 0.5 * roll() ** 1.6;
      return { z, x: (i + roll.near(0.4)) / most, y: roll.of(0.05, 1), n: odd ? (i === 1 ? 4 : i % 4) : Math.floor(roll() * 5), v: roll.of(3, 7), p: roll() * 60, flip: roll() < 0.5 };
    }).sort((a, b) => a.z - b.z);
    const S = {
      colours, names, stars: L.stars(kit, 240, { line: 560 }), flock: L.flock(kit, { n: 9, high: [240, 420], gap: [20, 70], size: 14 }),
      mist: [0.12, 0.26, 0.5].map((far, i) => L.mist(kit, 6, { y: [650 + i * 70, 760 + i * 80], tall: 100 + 40 * i, far })),
      rows: [["far", 0.08, 1900, 600, 430, 0.56], ["mid", 0.2, 1800, 560, 500, 0.3], ["near", 0.44, 1800, 420, 690, 0.06]].map(([name, far, wide, tall, y, fog]) => ({ y, wide, tall, fog, land: T.land(name, { far, wide, lap: 200, kinds: name === "near" ? [`${name}0`, `${name}1`] : [`${name}0`], turned: name !== "near" }) })),
    };
    function river(stage, k) {
      const { sky } = k.world;
      stage.sprite(k.sheet, cells.puff, k.size[0] * 0.5 - 150 * Math.sin(k.cam.x * 0.0008), 792, k.size[0] * 1.5, 54, -0.03, mix(sky.low, sky.mid, 0.4), 0.95);
    }
    function flown(stage, k, one, t) {
      const { world, size } = k;
      const span = size[0] + 520;
      const s = 0.14 + one.z * 1.16;
      const x = ((one.x * span + t * one.v * one.z * 2 + Math.sin(t * 0.05 + one.p) * 30 - k.cam.x * one.z) % span + span) % span - 260;
      const lift = Math.sin(t * 0.045 + one.p) * 60 + Math.sin(t * 0.021 + one.p * 2) * 40;
      const y = 90 + one.y * (420 - 120 * one.z) + lift * (0.4 + one.z * 0.6);
      const burn = ease(0.86, 0.95, Math.sin(t * 0.55 + one.p * 5)) * (0.8 + 0.2 * Math.sin(t * 23 + one.p));
      const fog = 0.62 * (1 - ease(0.05, 0.62, one.z));
      const inside = ease(0.2, 0.62, world.dark) * (0.36 + 0.64 * burn);
      const sway = Math.sin(t * 0.5 + one.p) * 3 * s;
      stage.layer(k.pictures[`balloon${one.n}`], P.box(one.flip, x - W * s / 2 + sway, y, W * s, H * s), { fog: [fog, 0, 1], rim: 0.7, own: clamp(inside * 0.92), season: false });
      if (burn > 0.02 || inside > 0.02) {
        stage.sprite(k.sheet, cells.glow, x + sway, y + 120 * s, 330 * s, 370 * s, 0, [1, 0.56, 0.24], 0.5 * inside, 1);
        stage.sprite(k.sheet, cells.glow, x + sway, y + 206 * s, 60 * s, 90 * s, 0, [1, 0.7, 0.36], 0.9 * burn, 1);
        stage.sprite(k.sheet, cells.streak, x + sway, y + 214 * s, 11 * s, 44 * s, 0, [1, 0.88, 0.6], burn, 0.9);
      }
    }
    return {
      endless: true, line: 640, S, going: 14, world: { sky: ["clear", "fair"], hour: asked || (dark ? "dusk" : "dawn") },
      paint: () => [
        L.moonly(kit), ...names.map((name, i) => [`balloon${i}`, W, H, balloon(name, colours.map((c, n) => colours[(n + i) % 4])), { share: 1.5 }]),
        ["far0", 1900, 600, ground({ tall: 180, gap: 0.2, floor: 340 }), { share: 0.7 }], ["mid0", 1800, 560, ground({ tall: 230, gap: 0.42, floor: 230 }), { share: 0.8 }],
        ...[0, 1].map((n) => [`near${n}`, 1800, 420, ground({ tall: 200, gap: 0.6, floor: 120 })]),
      ],
      frame(k, t) {
        const { back: stage, world } = k;
        stage.sky(world.sky, 660);
        S.stars(stage, world.stars * 0.8);
        L.moon(k, stage);
        const flying = [...fleet];
        const upTo = (z) => { while (flying.length && flying[0].z < z) flown(stage, k, flying.shift(), t); };
        S.rows.forEach((row, i) => {
          if (i === 2) river(stage, k);
          row.land.each((one, sx) => stage.layer(k.pictures[one.kind], P.box(one.flip, sx, row.y, row.wide, row.tall), { fog: [row.fog, 0.36, 1.5], rim: 1 }));
          S.mist[i](stage, 0.62 - 0.12 * i);
          upTo([0.14, 0.34, 0.6][i]);
          if (i === 1) S.flock(stage);
        });
        upTo(9);
      },
    };
  };
})();
