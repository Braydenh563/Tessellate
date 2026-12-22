// screensaver-nature.js: the animated backgrounds that are places, grown into scenes (owner, 2026-12-22): dusk hills, a
// firefly meadow and rain on a window, the companion in each. The hills,
// the grass and the drops are the background's own (screensaver-art.js); what is before and behind them is drawn here.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { art, clamp, css, ease } = P;

  const moonOn = (kit, stage) => {
    const { moon } = kit.world;
    if (moon.up > -0.1) stage.copy(kit.pictures.moon, [moon.x - 36, moon.y - 36, 72, 72], { tone: [1, 1, 1, clamp(1 - kit.world.cloud * 0.8) * clamp(kit.world.night + 0.35)] });
  };
  const MOON = (kit) => ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)];

  // --- a knoll to look out from: the dusk's, with a wall, and the meadow's, with a log ----------------------------------
  const WIDE = 2200;
  const riseAt = (x) => 838 - 34 * Math.exp(-(((x - 1080) / 620) ** 2)) + 7 * Math.sin(x * 0.0061 + 1) + 3 * Math.sin(x * 0.017);
  function knoll(ctx, roll, w, h, colour, dressed) {
    const top = (x) => riseAt(x) - 700;
    dressed?.(ctx, roll, top);
    P.land(ctx, w, h, top, { colour, foot: P.tone(colour, 0.5), roll, strokes: 2 });
    P.blades(ctx, w, (x) => top(x) + 3, { colour, roll, tall: 20, many: 1.8 });
    P.blades(ctx, w, (x) => top(x) + roll.of(24, 130), { colour: P.tone(colour, 0.92), roll, tall: 32, many: 2.2, heads: 0.05, head: P.bloom([[226, 222, 206], [196, 176, 190], [226, 196, 140]], 3) });
  }
  const WALL = [1330, 1830];
  function wall(ctx, roll, top) {
    //: Dry stone: flat blocks in courses, dark in the joints, a row of slabs set on edge along the top.
    const course = 13;
    const [a, b] = WALL;
    P.shape(ctx, css([46, 42, 42]), () => { ctx.moveTo(a + 4, top(a) + 8); ctx.lineTo(a + 8, top(a) - 36); for (let x = a + 8; x <= b - 8; x += 20) ctx.lineTo(x, top(x) - 36); ctx.lineTo(b - 4, top(b) + 8); });
    const block = (x, w, low, tall) => {
      const [y0, y1, up] = [top(x), top(x + w), () => roll.near(1.3)];
      const c = P.tone(roll.pick([[138, 130, 122], [124, 120, 118], [150, 138, 122], [116, 108, 104]]), roll.of(0.86, 1.12));
      const g = ctx.createLinearGradient(0, y0 - low - tall, 0, y0 - low);
      [[0, 1.28], [0.3, 1], [1, 0.62]].forEach(([at, k]) => g.addColorStop(at, css(P.tone(c, k))));
      P.shape(ctx, g, () => { ctx.moveTo(x + 1, y0 - low - 0.6); ctx.lineTo(x + 1.6 + up(), y0 - low - tall + 1 + up() * 0.5); ctx.lineTo(x + w * 0.5, (y0 + y1) / 2 - low - tall + up() * 0.6); ctx.lineTo(x + w - 1.6 + up(), y1 - low - tall + 1 + up() * 0.5); ctx.lineTo(x + w - 1, y1 - low - 0.6); });
      for (let i = 0; i < w / 5; i += 1) P.disc(ctx, x + roll.of(4, w - 4), y0 - low - roll.of(3, tall - 3), roll.of(0.6, 2), css(roll() < 0.4 ? [156, 160, 110] : P.tone(c, 0.7), 0.4));
    };
    for (let row = 0; row < 3; row += 1) for (let x = a + row * 2 + (row % 2) * 7; x < b - 14;) { const w = Math.min(roll.of(24, 58), b - row * 2 - x); block(x, w, row * course - 6, course); x += w; }
    for (let x = a + 6; x < b - 16;) { const w = roll.of(10, 17); block(x, w, 3 * course - 6, roll.of(10, 15)); x += w; }
  }
  function lantern(ctx) {
    ctx.fillStyle = css([52, 44, 40]);
    ctx.fillRect(8, 16, 24, 4);
    ctx.fillRect(8, 48, 24, 5);
    for (const x of [9, 19, 29]) ctx.fillRect(x, 18, 2, 32);
    P.line(ctx, [[11, 16], [14, 5], [26, 5], [29, 16]], 2, css([52, 44, 40]));
    P.shape(ctx, css([255, 214, 138]), () => { ctx.moveTo(20, 24); ctx.quadraticCurveTo(29, 40, 20, 47); ctx.quadraticCurveTo(11, 40, 20, 24); });
  }
  const FORE = (colour) => ["fore", 1900, 190, (c, r, w, h) => P.blades(c, w, () => h, { colour, roll: r, tall: 160, many: 1.1, lean: 0.3, wide: 2.9, heads: 0.06, head: P.seeds }), { front: true }];
  const near = (stage, k) => { for (const x of [0, 1860]) stage.layer(k.pictures.fore, [x - k.cam.x * 1.25, 858, 1900, 190], { sway: [8 + k.world.gust * 20, 0.008, 1.1, 1.6], dim: 0.5, rim: 0.4 }); };

  // --- dusk hills ---------------------------------------------------------------------------------------------------
  //: The farms of the valley: whose window it is, and how long it stays up.
  const FARMS = [[130, 716], [168, 722], [430, 758], [690, 742], [712, 747], [980, 770], [1240, 752], [1268, 756], [1500, 728]];
  screensaverPlaces.dusk = (kit) => {
    const { roll, cells } = kit;
    const hills = art(kit, "dusk", { hue: 222, fine: 0.7 });
    const lamp = () => 0.92 + 0.08 * Math.sin(kit.t * 7) * Math.sin(kit.t * 2.3);
    const at = 1600; // the lantern on the wall
    const S = {
      meteors: L.meteors(kit, { gap: [30, 120], line: 380, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      bats: L.flock(kit, { n: 5, gap: [40, 120], size: 14, tint: [0.05, 0.05, 0.08] }), flies: L.fireflies(kit, 12, { x: [0, WIDE], y: [790, 900] }), moths: L.fireflies(kit, 4, { x: [at - 50, at + 60], y: [720, 790], tint: [1, 0.9, 0.7] }),
      balloon: L.sometimes(kit, { gap: [90, 420], lasts: [150, 210], start: () => ({ y: roll.of(170, 300), way: roll() < 0.5 ? 1 : -1 }) }),
      train: L.sometimes(kit, { gap: [50, 200], lasts: [40, 56], start: () => ({ way: roll() < 0.5 ? 1 : -1, cars: 5 + Math.floor(roll() * 4) }) }),
      windows: FARMS.map(([x, y]) => ({ x, y, p: roll() * 900, on: roll.of(140, 420) })),
    };
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [20, 56], acts, when: () => weight, ...more });
    return {
      wide: WIDE, line: 560, S, world: { sky: ["clear", "fair"], hour: "dusk" },
      start: () => ({ x: roll.of(960, 1320) }),
      ground: (x) => ({ y: riseAt(x) + 22, size: 0.94 }),
      lamps: ({ cam }) => [{ x: at - cam.x, y: 752, reach: 420, power: lamp(), colour: [1.5, 0.86, 0.38] }],
      lightOn: (guest) => { const by = Math.max(0, 1 - Math.abs(guest.x - at) / 460) ** 1.4 * lamp(); return [0.5, 0.5, 0.62].map((v, i) => v + by * [0.62, 0.36, 0.14][i]); },
      spots: [
        spot("wall", 1470, ["dangle", "tea", "daydream"], 2, { y: riseAt(1470) - 30, pose: "sit" }), spot("far", 1730, ["look", "sketch"], 1.2, { y: riseAt(1730) - 30, pose: "sit" }),
        spot("tree", 610, ["lounge", "read", "nap"], 1), spot("edge", 1080, ["look", "stretch"], 1.4), spot("lie", 860, ["lie", "stars"], 1.2),
        spot("dance", 1220, ["dance", "juggle"], 0.7, { secs: [10, 18] }), spot("lights", 340, ["firefly", "look"], 0.8, { secs: [12, 24] }),
      ],
      paint: () => {
        hills.again();
        return [
          MOON(kit), ["knoll", WIDE, 300, (c, r, w, h) => knoll(c, r, w, h, [112, 116, 78], wall)], ["lantern", 40, 56, lantern, { share: 1.4 }], FORE([72, 78, 56]),
          ["tree", 460, 440, (c, r) => P.broadleaf(c, 220, 432, 390, { colour: [98, 104, 64], roll: r, many: 1.1, lean: 0.1 })],
          ["balloon", 60, 76, (c, r) => { for (let i = 0; i < 6; i += 1) { c.fillStyle = css(r.pick([[196, 96, 70], [222, 170, 96]])); c.beginPath(); c.ellipse(30, 28, 27 - i * 5, 27, 0, 0, P.TAU); c.fill(); } P.line(c, [[14, 50], [24, 66]], 1, css([120, 90, 70])); P.line(c, [[46, 50], [36, 66]], 1, css([120, 90, 70])); c.fillStyle = css([110, 76, 52]); c.fillRect(24, 66, 12, 8); }],
        ];
      },
      frame(k, t, dt) {
        const { back: stage, cam, pictures: pic, sheet, size } = k;
        hills.step(dt);
        const wide = size[0] + 90;
        const x0 = -30 - cam.x * 0.04;
        hills.draw(stage, [x0, 0, wide, 1000]);
        //: The last of the light, lower and redder as the evening goes; it never quite goes out.
        const left = 0.72 + 0.28 * Math.sin(t * 0.008 + 1);
        stage.sprite(sheet, cells.glow, size[0] * 0.44 + x0, 590, 2700, 420, 0, [1, 0.42, 0.2], 0.42 * left, 1);
        stage.sprite(sheet, cells.glow, size[0] * 0.44 + x0, 596, 1700, 170, 0, [1, 0.62, 0.34], 0.34 * left, 1);
        moonOn(k, stage);
        S.meteors(stage);
        S.balloon.draw((q, one) => { const x = one.way > 0 ? -80 + q * (size[0] + 160) : size[0] + 80 - q * (size[0] + 160); stage.layer(pic.balloon, [x - 30, one.y + Math.sin(t * 0.13) * 14, 54, 68], { fog: [0.2, 0, 1], season: false }); if (Math.sin(t * 0.7) > 0.55) stage.sprite(sheet, cells.glow, x - 3, one.y + 40, 60, 70, 0, [1, 0.7, 0.36], 0.5, 1); });
        for (const one of S.windows) {
          const on = ease(-0.1, 0.05, Math.sin((t + one.p) / one.on * 6)) * (0.9 + 0.1 * Math.sin(t * 1.7 + one.p));
          const x = one.x / 1600 * wide + x0;
          stage.sprite(sheet, cells.glow, x, one.y, 30, 22, 0, [1, 0.62, 0.28], 0.6 * on, 1);
          stage.sprite(sheet, cells.disc, x, one.y, 3.6, 3.6, 0, [1, 0.86, 0.56], on, 0.6);
        }
        S.train.draw((q, one) => { for (let i = 0; i < one.cars; i += 1) { const x = (one.way > 0 ? q : 1 - q) * (size[0] + 400) - 200 - i * 15 * one.way; stage.sprite(sheet, cells.disc, x, 692 + Math.sin(x * 0.006) * 9, 8, 3.4, 0, [1, 0.84, 0.52], 0.85, 0.7); } });
        S.bats(stage);
        stage.layer(pic.tree, [300 - cam.x, riseAt(520) - 424, 460, 440], { sway: [3 + k.world.gust * 7, 0.01, 0.8, 1.4], rim: 0.9, dim: 0.1 });
        stage.layer(pic.knoll, [-cam.x, 700, WIDE, 300], { rim: 0.8 });
        stage.layer(pic.lantern, [at - 18 - cam.x, riseAt(at) - 82, 36, 50], { own: 0.85, season: false });
        stage.sprite(sheet, cells.glow, at - cam.x, riseAt(at) - 54, 330, 300, 0, [1, 0.64, 0.28], 0.55 * lamp(), 1);
        S.moths.draw(stage, 0.5);
        S.flies.draw(stage, 0.7);
        k.guest?.shadow(stage);
      },
      fore: (k) => near(k.front, k),
    };
  };

  // --- a firefly meadow ---------------------------------------------------------------------------------------------
  const JAR = 1290;
  screensaverPlaces.meadow = (kit) => {
    const { roll, cells } = kit;
    const field = art(kit, "fireflies", { hue: 76, density: 1, fine: 0.7 });
    //: The companion's jar: each light it catches goes in, and at five the lid comes off.
    const S = {
      caught: 1, freed: -99, stars: L.stars(kit, 420, { line: 560 }), meteors: L.meteors(kit, { gap: [24, 90], line: 400, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      mist: L.mist(kit, 7, { y: [640, 740], tall: 90, far: 0.3 }), bats: L.flock(kit, { n: 3, gap: [60, 170], size: 13, tint: [0.05, 0.05, 0.08] }), near: L.fireflies(kit, 16, { x: [0, WIDE], y: [720, 930], tint: [0.86, 1, 0.42] }),
      owl: L.sometimes(kit, { gap: [90, 300], lasts: [9, 13], start: () => ({ y: roll.of(300, 430), way: roll() < 0.5 ? 1 : -1 }) }), hedgehog: L.sometimes(kit, { gap: [60, 240], lasts: [44, 60], start: () => ({ way: roll() < 0.5 ? 1 : -1 }) }),
    };
    const glow = () => Math.min(1, S.caught / 5) * (0.8 + 0.2 * Math.sin(kit.t * 1.9) * Math.sin(kit.t * 0.7));
    const catches = () => { S.caught += 1; if (S.caught > 5) Object.assign(S, { caught: 0, freed: kit.t }); };
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [18, 46], acts, when: () => weight, ...more });
    return {
      wide: WIDE, line: 600, S, world: { sky: ["clear", "fair", "mist"], hour: "night", moonlit: 1.5 },
      start: () => ({ x: roll.of(980, 1220) }),
      ground: (x) => ({ y: riseAt(x) + 34, size: 0.96 }),
      lamps: ({ cam }) => [{ x: JAR - cam.x, y: 800, reach: 330, power: glow(), colour: [0.86, 1.05, 0.36] }],
      lightOn: (guest) => { const by = Math.max(0, 1 - Math.abs(guest.x - JAR) / 380) ** 1.4 * glow(); return [0.44, 0.5, 0.6].map((v, i) => v + by * [0.4, 0.5, 0.14][i]); },
      spots: [
        spot("catch", 900, ["firefly"], 2, { secs: [9, 15], on: catches }), spot("chase", 1660, ["firefly"], 1.6, { secs: [9, 15], on: catches }),
        spot("log", 1130, ["rest", "daydream", "tea"], 1.6, { y: riseAt(1130) - 14, pose: "sit" }), spot("jar", JAR - 74, ["crouch", "look"], 1.5, { face: 1 }),
        spot("lie", 720, ["lie", "stars"], 1.5), spot("dance", 1480, ["dance", "stretch"], 0.7, { secs: [10, 18] }), spot("nap", 1900, ["nap", "yawn"], 0.6),
      ],
      paint: () => {
        field.again();
        return [
          MOON(kit), ["wood", 2000, 260, (c, r, w, h) => { P.wood(c, w, (x) => 150 + 16 * Math.sin(x * 0.004) + 8 * Math.sin(x * 0.011), { colour: [58, 74, 74], roll: r, tall: 120, gap: 9, pines: 0.55 }); P.land(c, w, h, (x) => 150 + 16 * Math.sin(x * 0.004) + 8 * Math.sin(x * 0.011), { colour: [74, 92, 76], roll: r }); }],
          ["knoll", WIDE, 300, (c, r, w, h) => knoll(c, r, w, h, [92, 112, 70], (ctx, dice, top) => { P.boards(ctx, 1030, top(1130) + 2, 176, 34, { colour: [120, 94, 70], roll: dice, wide: 9, across: true }); P.disc(ctx, 1206, top(1130) + 19, 9, css([186, 152, 112]), 17); })],
          ["jar", 44, 60, (c) => { c.fillStyle = css([190, 214, 214], 0.28); c.beginPath(); c.roundRect(5, 14, 34, 42, 8); c.fill(); c.strokeStyle = css([226, 240, 238], 0.7); c.lineWidth = 1.6; c.stroke(); c.fillStyle = css([150, 116, 78]); c.fillRect(9, 6, 26, 9); P.line(c, [[11, 22], [11, 48]], 2, css([255, 255, 255], 0.5)); }, { share: 1.5 }],
          ["hedgehog", 62, 32, (c, r) => { c.translate(6, 0); P.disc(c, 27, 22, 20, css([92, 74, 60]), 12); for (let i = 0; i < 90; i += 1) { const a = Math.PI * (1.02 + 0.8 * r()); const d = r.of(8, 21); P.line(c, [[24 + Math.cos(a) * d, 24 + Math.sin(a) * d * 0.8], [22 + Math.cos(a) * (d + 5), 23 + Math.sin(a) * (d + 5) * 0.8]], 1, css(r() < 0.5 ? [70, 56, 46] : [166, 144, 118])); } P.shape(c, css([164, 132, 104]), () => { c.moveTo(40, 15); c.lineTo(54, 25); c.lineTo(38, 30); }); P.disc(c, 53, 25, 1.6, "#171012"); P.disc(c, 44, 21, 1.4, "#171012"); }, { share: 1.4 }],
          FORE([54, 72, 48]),
        ];
      },
      frame(k, t, dt) {
        const { back: stage, cam, pictures: pic, sheet, world, size } = k;
        field.step(dt);
        stage.sky(world.sky, 600, !(k.n = ((k.n || 0) + 1) % 4) || k.run.quiet);
        S.stars(stage, world.stars * 1.3);
        moonOn(k, stage);
        S.meteors(stage);
        S.owl.draw((q, one) => { const x = (one.way > 0 ? q : 1 - q) * (size[0] + 200) - 100; stage.sprite(sheet, cells[Math.sin(t * 4) > 0 ? "bird0" : "bird1"], x, one.y - Math.sin(q * Math.PI) * 60, 54 * one.way, 54, 0, [0.1, 0.1, 0.14], 0.9); });
        S.bats(stage);
        stage.layer(pic.wood, [-60 - cam.x * 0.24, 510, 2300, 300], { fog: [0.3, 0.3, 1.5], rim: 0.4 });
        S.mist(stage, 0.4 + world.mist * 0.6);
        field.draw(stage, [-20 - cam.x * 0.02, -150, size[0] + 60, 1000]);
        stage.layer(pic.knoll, [-cam.x, 700, WIDE, 300], { rim: 0.7 });
        S.hedgehog.draw((q, one) => { const x = 200 + (one.way > 0 ? q : 1 - q) * 1800; stage.layer(pic.hedgehog, [x - cam.x, riseAt(x) + 12 + Math.abs(Math.sin(t * 6)) * 1.5, 57 * one.way, 30], { season: false }); });
        const [x, y] = [JAR - cam.x, riseAt(JAR) - 16];
        stage.layer(pic.jar, [x - 21, y - 16, 42, 58], { rim: 0.8, season: false });
        for (let i = 0; i < S.caught; i += 1) stage.sprite(sheet, cells.glow, x + Math.sin(t * 0.9 + i * 2.4) * 10, y + 18 + Math.cos(t * 1.1 + i * 1.7) * 13, 16, 16, 0, [0.86, 1, 0.44], 0.65 + 0.35 * Math.sin(t * 2.1 + i * 2), 1);
        stage.sprite(sheet, cells.glow, x, y + 14, 260, 220, 0, [0.62, 0.8, 0.24], 0.5 * glow(), 1);
        //: The lid off: five lights up and away, each its own road.
        const since = t - S.freed;
        if (since < 14) for (let i = 0; i < 5; i += 1) stage.sprite(sheet, cells.glow, x + Math.sin(since * (0.5 + i * 0.13) + i) * since * 16, y - since * (22 + i * 7), 20, 20, 0, [0.86, 1, 0.44], (1 - since / 14) * (0.6 + 0.4 * Math.sin(t * 5 + i)), 1);
        S.near.draw(stage, 0.8);
        k.guest?.shadow(stage);
      },
      fore: (k) => near(k.front, k),
    };
  };

  // --- rain on the window -------------------------------------------------------------------------------------------
  const PANE = 520;
  const LAMP = 1540;
  function casement(ctx, roll, w) {
    const wood = [128, 100, 76];
    for (let x = 0; x < w; x += PANE) P.boards(ctx, x - 17, 0, 34, 822, { colour: wood, roll, wide: 17 });
    P.boards(ctx, 0, 0, w, 40, { colour: wood, roll, wide: 40, across: true });
    P.boards(ctx, 0, 330, w, 15, { colour: P.tone(wood, 0.94), roll, wide: 15, across: true });
    P.boards(ctx, 0, 806, w, 26, { colour: P.tone(wood, 1.12), roll, wide: 26, across: true });
    P.boards(ctx, 0, 832, w, 168, { colour: P.tone(wood, 0.74), roll, wide: 84 });
    //: A cushion, books, a cup and a pot of ivy on the sill.
    P.shape(ctx, css([134, 72, 66]), () => ctx.roundRect(860, 786, 250, 30, 14));
    P.shape(ctx, css([168, 96, 82]), () => ctx.roundRect(866, 787, 238, 12, 6));
    let y = 808;
    for (const [wide, colour] of [[110, [72, 92, 104]], [94, [176, 136, 84]], [102, [122, 62, 58]]]) { y -= 17; P.boards(ctx, 1250 + (110 - wide) / 2, y, wide, 16, { colour, roll, wide: 16, across: true }); }
    P.shape(ctx, css([214, 200, 178]), () => ctx.roundRect(1286, y - 27, 28, 27, 4));
    P.line(ctx, [[1313, y - 22], [1323, y - 18], [1321, y - 9], [1312, y - 6]], 3, css([200, 186, 164]));
    P.shape(ctx, css([170, 100, 74]), () => { ctx.moveTo(312, 756); ctx.lineTo(388, 756); ctx.lineTo(378, 810); ctx.lineTo(322, 810); });
    for (let i = 0; i < 9; i += 1) {
      const [x, a] = [roll.of(320, 380), roll.of(-1, 1)];
      const points = Array.from({ length: 6 }, (_, n) => [x + a * n * 13, 756 - Math.sin(n * 0.9) * 34 * (1 - n * 0.09) + n * n * 2.2]);
      P.line(ctx, points, 2, css([66, 92, 56]));
      for (const [lx, ly] of points) P.leaves(ctx, lx, ly, 13, { colour: [84, 118, 70], roll, dab: 6 });
    }
    P.shape(ctx, css([92, 78, 66]), () => ctx.roundRect(LAMP - 24, 800, 48, 9, 3));
    P.boards(ctx, LAMP - 3, 712, 6, 90, { colour: [140, 118, 88], roll, wide: 6 });
  }
  function street(ctx, roll, w, h) {
    for (const [low, tall, colour] of [[14, 24, [40, 46, 66]], [26, 20, [28, 32, 48]]]) for (let x = -4; x < w;) {
      const [wide, top] = [roll.of(11, 24), h - low - 8 - roll() * tall + (low > 20 ? 14 : -8)];
      P.shape(ctx, css(P.tone(colour, roll.of(0.85, 1.15))), () => { ctx.moveTo(x, h); ctx.lineTo(x, top + 4); ctx.lineTo(x + wide * (roll() < 0.5 ? 0.5 : 0.02), top); ctx.lineTo(x + wide, top + 4); ctx.lineTo(x + wide, h); });
      if (roll() < 0.4) P.boards(ctx, x + wide * 0.7, top - 1, 2, 5, { colour, roll, wide: 2 });
      x += wide * roll.of(0.9, 1.05);
    }
  }
  screensaverPlaces.rain = (kit) => {
    const { roll, cells } = kit;
    const glass = art(kit, "rain", { hue: 208, density: 0.9 });
    //: The street through wet glass is only its lights: lamps, shop fronts, windows, and what goes by.
    const TINTS = [[1, 0.7, 0.36], [1, 0.8, 0.52], [1, 0.52, 0.3], [0.62, 0.86, 0.86], [0.96, 0.4, 0.34]];
    const S = {
      lights: L.list(46, (i) => ({ x: roll.of(-100, 1900), y: i < 14 ? roll.of(600, 730) : roll.of(330, 690), r: i < 14 ? roll.of(54, 96) : roll.of(20, 48), c: i < 14 ? TINTS[i % 5] : TINTS[roll() < 0.8 ? 1 : 3], p: roll() * 900, on: roll.of(160, 700) })),
      cars: L.sometimes(kit, { gap: [4, 18], lasts: [9, 16], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(738, 768) }) }),
      tram: L.sometimes(kit, { gap: [50, 180], lasts: [18, 26], start: () => ({ way: roll() < 0.5 ? 1 : -1 }) }), mark: { at: -999, x: 700 },
    };
    const lamp = () => 0.95 + 0.05 * Math.sin(kit.t * 0.9);
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [30, 80], acts, when: () => weight, ...more });
    const light = { amb: [0.34, 0.3, 0.32], key: [0.12, 0.1, 0.09], air: [0.1, 0.12, 0.18], rim: [0.3, 1, 0.5], rimC: [0.4, 0.5, 0.66], season: [0, 0, 0, 0] };
    return {
      wide: 2000, line: 700, S, world: { sky: ["wet"], hour: "night" }, light: () => light,
      start: () => ({ x: kit.size[0] < 900 ? roll.of(1380, 1430) : roll.of(960, 1180) }),
      ground: () => ({ y: 822, size: 1.02 }),
      lamps: ({ cam }) => [{ x: LAMP - cam.x, y: 690, reach: 900, power: lamp(), colour: [1.25, 0.8, 0.44] }],
      lightOn: (guest) => { const by = Math.max(0, 1 - Math.abs(guest.x - LAMP) / 1100) * lamp(); return [0.42, 0.42, 0.5].map((v, i) => v + by * [0.62, 0.42, 0.22][i]); },
      spots: [
        spot("cushion", 985, ["read", "knit", "tea", "daydream"], 2.4, { y: 800, pose: "sit" }), spot("doze", 960, ["nap", "yawn"], 1, { y: 800 }), spot("lamp", 1450, ["journal", "sketch", "puzzle"], 1.5, { pose: "sit" }),
        spot("draw", 700, ["look", "stretch"], 1.7, { secs: [12, 20], on: () => { S.mark = { at: kit.t, x: 690 }; } }), spot("water", 420, ["plant", "look"], 0.9, { secs: [9, 14], face: -1 }), spot("watch", 1180, ["look", "rest"], 1.2),
      ],
      paint: () => {
        glass.again();
        return [["casement", 2000, 1000, casement], ["street", 260, 60, street, { share: 0.6 }], ["shade", 150, 100, (c) => { const g = c.createLinearGradient(0, 0, 0, 92); g.addColorStop(0, css([214, 158, 92])); g.addColorStop(1, css([255, 226, 168])); P.shape(c, g, () => { c.moveTo(42, 4); c.lineTo(108, 4); c.lineTo(144, 92); c.lineTo(6, 92); }); }]];
      },
      frame(k, t, dt) {
        const { back: stage, cam, pictures: pic, sheet, world, size } = k;
        glass.step(dt);
        stage.sky(world.sky, 700, !(k.n = ((k.n || 0) + 1) % 6) || k.run.quiet);
        const far = cam.x * 0.3;
        stage.sprite(sheet, cells.glow, size[0] / 2, 700, size[0] * 1.5, 420, 0, [0.5, 0.32, 0.2], 0.5, 1);
        //: Roofs, drawn so small that the wet glass has already blurred them.
        stage.copy(pic.street, [-160 - far, 330, 2300, 480], { tone: [1, 1, 1, 0.9] });
        for (const one of S.lights) {
          const on = (one.r > 50 ? 1 : ease(-0.2, 0, Math.sin((t + one.p) / one.on * 6))) * (0.88 + 0.12 * Math.sin(t * 0.7 + one.p));
          stage.sprite(sheet, cells.disc, one.x - far, one.y, one.r, one.r, 0, one.c, 0.2 * on, 1);
          stage.sprite(sheet, cells.ring, one.x - far, one.y, one.r, one.r, 0, one.c, 0.16 * on, 1);
          //: And long in the wet street under it.
          if (one.r > 50) stage.sprite(sheet, cells.glow, one.x - far + Math.sin(t * 1.1 + one.p) * 3, 790, one.r * 0.8, 210, 0, one.c, 0.2 * on, 1);
        }
        S.cars.draw((q, one) => { const x = (one.way > 0 ? q : 1 - q) * (size[0] + 500) - 250; for (const [dx, c, r] of [[0, one.way > 0 ? [1, 0.94, 0.8] : [1, 0.24, 0.18], 62], [58, one.way > 0 ? [1, 0.94, 0.8] : [1, 0.24, 0.18], 54]]) { stage.sprite(sheet, cells.disc, x + dx, one.y, r, r, 0, c, 0.34, 1); stage.sprite(sheet, cells.glow, x + dx, one.y + 60, r, 170, 0, c, 0.24, 1); } });
        S.tram.draw((q, one) => { const x = (one.way > 0 ? q : 1 - q) * (size[0] + 1300) - 950; for (let i = 0; i < 9; i += 1) { stage.sprite(sheet, cells.disc, x + i * 66, 668, 58, 58, 0, [1, 0.88, 0.62], 0.34, 1); stage.sprite(sheet, cells.glow, x + i * 66, 780, 60, 160, 0, [1, 0.8, 0.5], 0.14, 1); } });
        glass.draw(stage, undefined, { tone: [0.9, 0.95, 1, 0.8] });
        //: The breath on the pane and the three tiles drawn in it, going again from the edges in.
        const since = t - S.mark.at;
        if (since < 90) {
          const [x, there] = [S.mark.x - cam.x, ease(0, 6, since) * (1 - ease(40, 90, since))];
          stage.sprite(sheet, cells.puff, x, 610, 250, 210, 0, [0.7, 0.78, 0.86], 0.42 * there);
          for (const [hx, hy] of [[-21, 14], [21, 14], [0, -22]]) for (let i = 0; i < 24; i += 1) { const a = Math.floor(i / 4) * Math.PI / 3 + Math.PI / 6; const b = a + Math.PI / 3; const u = i % 4 / 4; if (since > 2 + i * 0.16) stage.sprite(sheet, cells.disc, x + hx + 22 * (Math.cos(a) * (1 - u) + Math.cos(b) * u), 610 + hy + 22 * (Math.sin(a) * (1 - u) + Math.sin(b) * u), 5, 5, 0, [0.08, 0.1, 0.16], 0.7 * there); }
        }
        stage.layer(pic.casement, [-cam.x, 0, 2000, 1000], { season: false, rim: 0.5 });
        stage.layer(pic.shade, [LAMP - 75 - cam.x, 622, 150, 100], { own: 0.9, season: false });
        stage.sprite(sheet, cells.glow, LAMP - cam.x, 700, 760, 620, 0, [1, 0.62, 0.3], 0.34 * lamp(), 1);
        L.smoke(k, stage, 1300 - cam.x, 730, { n: 6, tall: 74, size: 17, alpha: 0.2 });
        k.guest?.shadow(stage, { alpha: 0.62, lean: false });
      },
    };
  };
})();
