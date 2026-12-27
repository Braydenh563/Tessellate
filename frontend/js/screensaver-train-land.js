// screensaver-train-land.js: what goes by outside the train's window (owner, 2026-12-26: not the same every time). A run
// has one line, picked by its seed: farmland, a coast, mountains, a desert or the edge of a city. Each gives the same rows,
// from the far one in, so the train draws them all alike and one costs what another does.
(() => {
  const P = screensaverPaint;
  const { css, tone, mix } = P;
  const LAP = 80; // how much of a piece runs into the next one
  const LONG = { downs: 1900, farms: 1900, wood: 1500, bank: 1200 };
  const each = (n, make) => { for (let i = 0; i < n; i += 1) make(i); };
  const poly = (ctx, fill, points) => P.shape(ctx, fill, () => points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))));
  //: A ground line that starts and ends level, `low` from the foot and `rise` high.
  const ground = (roll, w, h, [bumps, folds], low, rise) => { const line = P.wave(roll, bumps, folds); return (x) => h - low - rise * P.inner(x, w, LAP) * line(x); };

  // --- the far row -------------------------------------------------------------
  function downs(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0022, 4);
    P.land(ctx, w, h, (x) => h - 60 - 150 * P.inner(x, w, LAP, 500) * (0.4 + 0.6 * line(x)), { colour: [112, 122, 126], roll, strokes: 1.2 });
  }
  //: Capes one behind another, standing in the sea; a sail or two.
  function capes(ctx, roll, w, h) {
    const sea = h - 96;
    const water = ctx.createLinearGradient(0, sea, 0, h);
    for (const [at, c] of [[0, [128, 156, 172]], [0.25, [92, 134, 156]], [1, [62, 108, 130]]]) water.addColorStop(at, css(c));
    P.shape(ctx, water, () => ctx.rect(0, sea, w, 96));
    each(420, () => { const y = sea + 96 * roll() ** 1.6; const long = 6 + (y - sea) * 0.7; const x = roll() * w; P.line(ctx, [[x, y], [x + long, y]], 0.8 + (y - sea) * 0.012, css(roll() < 0.5 ? [196, 214, 220] : [54, 94, 118], 0.32)); });
    for (const [far, colour] of [[0.5, [134, 148, 158]], [1, [110, 124, 122]]]) {
      const [from, long, tall] = [roll.of(220, w * 0.5), roll.of(420, 760), 110 * far * roll.of(0.7, 1.1)];
      const line = P.wave(roll, 0.006, 4);
      const top = (x) => { const u = (x - from) / long; return u < 0 || u > 1 ? sea + 40 : sea - tall * Math.min(1, u * 7, (1 - u) * 2.2) * (0.78 + 0.22 * line(x)); };
      ctx.save(); ctx.beginPath(); ctx.rect(0, 0, w, sea + 2); ctx.clip();
      P.land(ctx, w, h, top, { colour, roll, strokes: 1.1 });
      ctx.restore();
      P.line(ctx, [[from, sea + 1], [from + long, sea + 1]], 2, css([226, 234, 234], 0.5));
    }
    each(3, () => { const [x, s] = [roll.of(120, w - 120), roll.of(9, 17)]; const y = sea + s * 0.7; poly(ctx, css([238, 234, 224]), [[x, y - s * 2.1], [x, y - 3], [x + s, y - 3]]); poly(ctx, css([220, 214, 204]), [[x - 2, y - s * 1.7], [x - 2, y - 3], [x - s * 0.6, y - 3]]); P.line(ctx, [[x - s * 0.8, y], [x + s * 1.1, y]], 3, css([86, 66, 56])); });
  }
  //: Peaks: a ridge of straight pieces, a lit side and a shaded one, and the snow lying where it is high.
  function peaks(ctx, roll, w, h) {
    for (const [scale, colour, tall] of [[1, [150, 162, 176], 330], [0.72, [112, 124, 138], 236]]) {
      const tips = [[0, h - 70]];
      for (let x = 150; x < w - 120; x += roll.of(120, 250) * scale) tips.push([x, h - 70 - tall * roll.of(tips.length % 2 ? 0.6 : 0.24, tips.length % 2 ? 1 : 0.5)]);
      tips.push([w, h - 70]);
      const rough = P.wave(roll, 0.02, 4);
      const top = (x) => { const i = Math.max(1, tips.findIndex(([tx]) => tx >= x)); const [[ax, ay], [bx, by]] = [tips[i - 1], tips[i]]; return mix(ay, by, Math.min(1, Math.max(0, (x - ax) / (bx - ax)))) + rough(x) * 11 * P.inner(x, w, LAP); };
      P.land(ctx, w, h, top, { colour, roll, strokes: 0.7 });
      const snow = h - 70 - tall * 0.42;
      for (let x = 2; x < w; x += 3) {
        const [y, down] = [top(x), top(x + 9) > top(x - 9)];
        P.line(ctx, [[x, y], [x + (down ? 26 : -26), y + 150]], 3.2, css(down ? tone(colour, 0.66) : tone(colour, 1.1), 0.34));
        if (y < snow) P.line(ctx, [[x, y], [x + (down ? 7 : -7), y + (snow - y) * roll.of(0.3, 0.95)]], 3.6, css(down ? [176, 190, 212] : [240, 243, 247], 0.95));
      }
    }
    P.wood(ctx, w, () => h - 62, { colour: [66, 88, 82], roll, tall: 28, gap: 7 });
    P.land(ctx, w, h, () => h - 60, { colour: [84, 104, 88], roll, strokes: 1 });
  }
  //: Tables of rock: a flat top, a cliff in bands, a slope of what fell off it.
  function mesas(ctx, roll, w, h) {
    P.land(ctx, w, h, () => h - 78, { colour: [190, 132, 92], roll, strokes: 1 });
    for (let x = roll.of(110, 260); x < w - 420; x += roll.of(300, 620)) {
      const [wide, tall] = [roll.of(60, 330), roll.of(70, 172)];
      const [y, base, skirt] = [h - 74 - tall, h - 74, tall * 0.8];
      const c = tone([178, 98, 66], roll.of(0.86, 1.12));
      poly(ctx, css(tone(c, 0.9)), [[x - skirt * 0.6, base + 3], [x, base - tall * 0.42], [x + wide, base - tall * 0.42], [x + wide + skirt * 0.7, base + 3]]);
      const edge = Array.from({ length: 15 }, (_, i) => [x + wide * i / 14, y + roll.of(0, 5)]);
      poly(ctx, css(c), [...edge, [x + wide + 5, base - tall * 0.38], [x - 5, base - tall * 0.38]]);
      each(5, (i) => P.line(ctx, [[x - 2, y + 9 + i * tall * 0.11], [x + wide + 2, y + 10 + i * tall * 0.11]], roll.of(1.5, 5), css(tone(c, i % 2 ? 0.8 : 1.2), 0.6)));
      each(Math.round(wide / 7), () => { const lx = x + roll() * wide; P.line(ctx, [[lx, y + 4], [lx + roll.near(3), base - tall * roll.of(0.36, 0.6)]], roll.of(1, 3), css(tone(c, 0.62), 0.42)); });
      P.shape(ctx, css(tone(c, 0.55), 0.34), () => ctx.rect(x + wide * 0.7, y + 3, wide * 0.3 + 4, tall * 0.6));
    }
  }
  function skyline(ctx, roll, w, h) {
    for (const [colour, tall, gap] of [[[142, 152, 166], 150, 0.8], [[116, 126, 142], 104, 1.1]]) {
      for (let x = LAP; x < w - LAP - 60; x += roll.of(24, 66) * gap) {
        const middle = Math.sin(Math.PI * x / w) ** 2;
        const [wide, high] = [roll.of(26, 62), 34 + tall * roll.of(0.15, 1) * (0.3 + 0.7 * middle)];
        const [c, y] = [tone(colour, roll.of(0.9, 1.1)), h - 60 - high];
        P.shape(ctx, css(c), () => ctx.rect(x, y, wide, high + 6));
        P.shape(ctx, css(tone(c, 0.8)), () => ctx.rect(x + wide * 0.72, y, wide * 0.28, high + 6));
        if (roll() < 0.2) poly(ctx, css(c), [[x, y + 1], [x + wide / 2, y - wide * 0.7], [x + wide, y + 1]]);
        else if (roll() < 0.3) P.line(ctx, [[x + wide / 2, y], [x + wide / 2, y - 26]], 2, css(c));
        for (let wy = y + 9; wy < h - 66; wy += 10) for (let wx = x + 5; wx < x + wide - 4; wx += 8) if (roll() < 0.7) P.shape(ctx, css(tone(c, 0.7), 0.7), () => ctx.rect(wx, wy, 4, 5));
      }
    }
    P.wood(ctx, w, () => h - 58, { colour: [92, 106, 98], roll, tall: 18, gap: 8, pines: 0 });
    P.land(ctx, w, h, () => h - 58, { colour: [112, 118, 108], roll, strokes: 1 });
  }

  // --- the middle row, where people live ----------------------------------------
  function house(ctx, { x, y, s, church }, { wall, roof, flat }) {
    P.shape(ctx, css(wall), () => ctx.rect(x - s, y - s, s * 2, s));
    if (flat) P.shape(ctx, css(tone(wall, 0.74)), () => ctx.rect(x - s * 1.08, y - s * 1.12, s * 2.16, s * 0.18));
    else poly(ctx, css(roof), [[x - s * 1.2, y - s], [x - s * 0.8, y - s * 1.7], [x + s * 0.8, y - s * 1.7], [x + s * 1.2, y - s]]);
    for (const dx of [-0.5, 0.4]) P.shape(ctx, css([92, 82, 78]), () => ctx.rect(x + s * dx, y - s * 0.7, s * 0.28, s * 0.34));
    if (!church) return;
    P.shape(ctx, css(tone(wall, 0.92)), () => ctx.rect(x + s, y - s * 2.6, s * 0.9, s * 2.6));
    poly(ctx, css(tone(roof, 0.8)), [[x + s * 0.9, y - s * 2.6], [x + s * 1.45, y - s * 4.6], [x + s * 2, y - s * 2.6]]);
  }
  function lighthouse(ctx, x, y) {
    poly(ctx, css([236, 230, 220]), [[x - 11, y], [x - 7, y - 78], [x + 7, y - 78], [x + 11, y]]);
    for (const at of [16, 44]) poly(ctx, css([186, 72, 62]), [[x - 11 + at * 0.05, y - at], [x - 10 + at * 0.05, y - at - 14], [x + 10 - at * 0.05, y - at - 14], [x + 11 - at * 0.05, y - at]]);
    P.shape(ctx, css([84, 92, 100]), () => ctx.rect(x - 9, y - 82, 18, 5));
    P.shape(ctx, css([224, 226, 206]), () => ctx.rect(x - 5, y - 94, 10, 12));
    poly(ctx, css([150, 60, 54]), [[x - 7, y - 94], [x, y - 103], [x + 7, y - 94]]);
  }
  const FIELDS = { green: [[138, 144, 80], [170, 152, 86], [108, 126, 76], [150, 128, 78], [96, 116, 72]], high: [[122, 146, 84], [104, 132, 78], [138, 154, 92]] };
  const farms = (look) => (houses) => (ctx, roll, w, h) => {
    const top = ground(roll, w, h, [0.002, 3], look.low ?? 150, look.rise ?? 56);
    if (look.hedge !== false) P.wood(ctx, w, (x) => top(x) + 3, { colour: [82, 98, 74], roll, tall: 22, gap: 9, pines: look.pines ?? 0.6 });
    P.land(ctx, w, h, top, { colour: look.colour, roll, strokes: 1.3 });
    if (look.fields) each(34, () => {
      const x = roll.of(110, w - 380);
      const [at, wide, deep, skew, c] = [top(x + 90) + 14 + (h - top(x + 90) - 50) * roll(), roll.of(110, 270), roll.of(12, 34), roll.near(50), roll.pick(look.fields)];
      poly(ctx, css(c, 0.75), [[x, at], [x + wide, at + roll.near(4)], [x + wide + skew, at + deep], [x + skew, at + deep]]);
      for (let n = 1; n < 8; n += 1) P.line(ctx, [[x + wide * n / 8, at], [x + wide * n / 8 + skew, at + deep]], 1, css(tone(c, 0.78), 0.5));
    });
    each(look.trees ?? 34, () => {
      const x = roll.of(120, w - 120);
      const y = top(x) + roll.of(14, 110);
      if (look.scrub) P.leaves(ctx, x, y, roll.of(5, 13), { colour: [128, 124, 78], roll, dab: 2, many: 0.6 });
      else if (roll() < (look.pines ?? 0)) P.pine(ctx, x, y, roll.of(30, 62), { roll });
      else P.broadleaf(ctx, x, y, roll.of(20, 46), { colour: [80, 100, 58], roll, many: 0.5 });
    });
    for (const one of houses) one.lamp ? lighthouse(ctx, one.x, one.y) : house(ctx, one, look);
  };
  //: Streets of roofs, one behind another, with their chimneys.
  const streets = () => (ctx, roll, w, h) => {
    P.land(ctx, w, h, () => h - 150, { colour: [116, 112, 106], roll, strokes: 1 });
    each(4, (row) => {
      const [y, s] = [h - 148 + row * 34, 24 + row * 7];
      for (let x = LAP + roll.of(0, 30); x < w - LAP - s; x += s * roll.of(0.98, 1.06)) {
        const [brick, slate] = [tone(roll.pick([[150, 92, 74], [168, 118, 92], [134, 104, 92], [186, 168, 146]]), roll.of(0.9, 1.08)), tone([104, 100, 110], roll.of(0.86, 1.14))];
        P.shape(ctx, css(brick), () => ctx.rect(x, y - s * 0.7, s, s * 1.3));
        poly(ctx, css(slate), [[x - 1, y - s * 0.68], [x + 2, y - s * 1.25], [x + s - 2, y - s * 1.25], [x + s + 1, y - s * 0.68]]);
        P.shape(ctx, css(tone(brick, 0.8)), () => ctx.rect(x + s * 0.72, y - s * 1.55, s * 0.17, s * 0.42));
        for (const dx of [0.2, 0.62]) P.shape(ctx, css([74, 76, 86]), () => ctx.rect(x + s * dx, y - s * 0.48, s * 0.2, s * 0.27));
      }
      each(4, () => P.broadleaf(ctx, roll.of(120, w - 120), y + 16, roll.of(30, 54), { colour: [92, 110, 70], roll, many: 0.5 }));
    });
  };

  // --- the near row -------------------------------------------------------------
  const leafy = (kind) => (ctx, roll, w, h) => {
    const top = ground(roll, w, h, [0.0024, 3], 96, 34);
    each({ trees: 15, open: 3, pines: 17 }[kind], () => {
      const x = roll.of(150, w - 150);
      if (kind === "pines" || roll() < 0.2) P.pine(ctx, x, top(x) + 8, roll.of(130, 236), { roll });
      else P.broadleaf(ctx, x, top(x) + 8, roll.of(110, 220), { roll, colour: mix([96, 122, 62], [122, 128, 64], roll()), many: 0.8, lean: 0.05 });
    });
    P.land(ctx, w, h, top, { colour: [120, 134, 78], roll, strokes: 1.5 });
    for (let x = LAP; x < w - LAP; x += 8) P.disc(ctx, x, top(x) + 40, roll.of(5, 12), css(tone([78, 96, 56], roll.of(0.8, 1.25))));
  };
  const dunes = (kind) => (ctx, roll, w, h) => {
    const top = ground(roll, w, h, [0.003, 3], kind === "huts" ? 84 : 92, 36);
    if (kind === "bent") each(3, () => { const x = roll.of(200, w - 300); P.broadleaf(ctx, x, top(x) + 8, roll.of(90, 140), { roll, colour: [92, 110, 76], many: 0.8, lean: 0.42 }); });
    P.land(ctx, w, h, top, { colour: [206, 188, 146], roll, strokes: 1 });
    if (kind === "huts") {
      const from = roll.of(180, 700);
      each(8, (i) => {
        const [x, c] = [from + i * 56, roll.pick([[196, 96, 82], [92, 138, 158], [222, 196, 120], [118, 152, 122], [232, 226, 214]])];
        const y = top(x + 20) + 12;
        P.boards(ctx, x, y - 44, 40, 44, { colour: c, roll, wide: 6 });
        poly(ctx, css(tone(c, 0.6)), [[x - 4, y - 42], [x + 20, y - 64], [x + 44, y - 42]]);
        P.shape(ctx, css(tone(c, 0.7)), () => ctx.rect(x + 13, y - 32, 14, 32));
      });
    }
    P.blades(ctx, w, (x) => top(x) + 12, { colour: [146, 152, 98], roll, tall: 34, many: 0.7, lean: 0.6, wide: 1.8 });
  };
  function cactus(ctx, roll, x, y, tall) {
    const c = [92, 116, 78];
    const limb = (points, thick) => { P.line(ctx, points, thick, css(c)); P.line(ctx, points.map(([px, py]) => [px - thick * 0.2, py]), thick * 0.2, css(tone(c, 1.3), 0.7)); P.line(ctx, points.map(([px, py]) => [px + thick * 0.3, py]), thick * 0.24, css(tone(c, 0.6), 0.6)); };
    limb([[x, y], [x, y - tall]], tall * 0.13);
    for (const side of [-1, 1]) if (roll() < 0.8) { const [at, out] = [y - tall * roll.of(0.35, 0.6), side * tall * 0.2]; limb([[x, at], [x + out * 0.8, at - 2], [x + out, at - tall * 0.1], [x + out, at - tall * roll.of(0.24, 0.38)]], tall * 0.09); }
  }
  const dry = (kind) => (ctx, roll, w, h) => {
    const top = ground(roll, w, h, [0.0024, 3], 92, 26);
    P.land(ctx, w, h, top, { colour: [204, 152, 108], roll, strokes: 1 });
    if (kind === "rocks") each(4, () => { const x = roll.of(200, w - 260); each(4, (i) => P.stone(ctx, x + roll.near(60), top(x) + 24 - i * 9, roll.of(60, 150) * (1 - i * 0.16), roll.of(36, 78), { roll, colour: tone([176, 104, 74], roll.of(0.84, 1.12)), moss: 0 })); });
    else each(kind === "cacti" ? 8 : 3, () => { const x = roll.of(150, w - 150); cactus(ctx, roll, x, top(x) + roll.of(8, 40), roll.of(70, 168)); });
    each(30, () => { const x = roll.of(110, w - 110); P.leaves(ctx, x, top(x) + roll.of(8, 60), roll.of(8, 20), { colour: roll.pick([[136, 132, 84], [158, 138, 88], [116, 122, 86]]), roll, dab: 2.4, many: 0.6 }); });
  };
  const yards = (kind) => (ctx, roll, w, h) => {
    const top = () => h - 92;
    each(kind === "trees" ? 9 : 3, () => P.broadleaf(ctx, roll.of(150, w - 150), h - 84, roll.of(100, 190), { roll, colour: [100, 120, 68], many: 0.8 }));
    if (kind === "works") {
      const x = roll.of(260, w - 640);
      P.boards(ctx, x + 300, h - 330, 34, 246, { colour: [146, 88, 70], roll, wide: 9, across: true });
      each(4, (i) => { P.boards(ctx, x + i * 72, h - 172, 72, 88, { colour: [152, 98, 78], roll, wide: 8, across: true }); poly(ctx, css([92, 96, 108]), [[x + i * 72, h - 170], [x + i * 72, h - 206], [x + 72 + i * 72, h - 170]]); P.shape(ctx, css([70, 78, 92]), () => ctx.rect(x + 14 + i * 72, h - 148, 44, 30)); });
    }
    P.land(ctx, w, h, top, { colour: [110, 118, 84], roll, strokes: 1 });
    P.boards(ctx, LAP, h - 116, w - LAP * 2, 40, { colour: [148, 104, 84], roll, wide: 9, across: true });
    P.boards(ctx, LAP, h - 121, w - LAP * 2, 7, { colour: [172, 160, 146], roll, wide: 7, across: true });
    if (kind === "sheds") each(5, () => { const x = roll.of(150, w - 260); P.boards(ctx, x, h - 156, 84, 44, { colour: roll.pick([[132, 112, 86], [98, 122, 112], [150, 126, 92]]), roll, wide: 8 }); poly(ctx, css([84, 82, 88]), [[x - 6, h - 154], [x + 10, h - 176], [x + 80, h - 170], [x + 90, h - 154]]); });
  };

  //: The bank of the line itself: grass and what flowers in it, or sand and dry stalks, always half a blur.
  const bank = (soil, grass, heads, many = 1.2) => (ctx, roll, w, h) => {
    P.land(ctx, w, h, () => 60, { colour: soil, roll, strokes: 1 });
    P.blades(ctx, w, () => 74, { colour: grass, roll, tall: 58, many, lean: 0.5, wide: 3, heads: 0.05, head: P.bloom(heads) });
  };
  const poppies = bank([104, 114, 70], [118, 130, 76], [[214, 92, 70], [232, 226, 206]]);

  //: `tall` is how high the far row's picture is, `homes` how many places a piece of the middle row has a light in, `at` how
  //: far down that piece they stand.
  const LINES = {
    farmland: { downs, farms: farms({ colour: [112, 126, 78], fields: FIELDS.green, wall: [214, 198, 172], roof: [148, 86, 66] }), wood: ["trees", "open", "pines"].map(leafy), bank: poppies },
    coast: { sea: true, downs: capes, farms: farms({ low: 74, rise: 24, colour: [142, 146, 98], hedge: false, trees: 8, wall: [234, 230, 220], roof: [104, 116, 128] }), wood: ["bent", "huts", "open"].map(dunes), bank: bank([190, 172, 130], [150, 154, 100], [[226, 158, 178], [236, 230, 210]]), homes: 6, at: [190, 226] },
    mountains: { tall: 420, downs: peaks, farms: farms({ colour: [106, 130, 80], fields: FIELDS.high, pines: 0.85, wall: [196, 160, 118], roof: [104, 78, 64] }), wood: ["pines", "open", "pines"].map(leafy), bank: bank([98, 116, 72], [112, 132, 78], [[108, 124, 196], [236, 232, 214]]) },
    desert: { downs: mesas, farms: farms({ low: 128, rise: 22, colour: [206, 156, 112], hedge: false, scrub: true, trees: 90, wall: [214, 170, 128], roof: [170, 110, 80], flat: true }), wood: ["cacti", "rocks", "open"].map(dry), bank: bank([198, 148, 104], [176, 156, 98], [[232, 190, 92], [226, 120, 96]], 0.5), homes: 4, at: [140, 200] },
    city: { downs: skyline, farms: streets, wood: ["works", "trees", "sheds"].map(yards), bank: bank([112, 112, 84], [124, 130, 84], [[196, 120, 176], [236, 226, 150]]), homes: 24 },
  };
  const feathered = (paint) => (ctx, roll, w, h) => { paint(ctx, roll, w, h); P.feather(ctx, w, h, LAP); };
  //: The line of this run: its rows, the lights in it, and its pictures.
  screensaverPaint.trainLine = (kit, lay) => {
    const name = lay.pick(Object.keys(LINES));
    const line = LINES[name];
    const tall = line.tall || 260;
    const [low, high] = line.at || [110, 214];
    const homes = screensaverPaint.life.list(3, (piece) => screensaverPaint.life.list(line.homes || 7, (i) => ({ x: lay.of(200, LONG.farms - 200), y: lay.of(low, high), s: lay.of(9, 16), church: i === 0 && !["desert", "coast"].includes(name), lamp: !piece && !i && name === "coast", p: lay() * 90, on: lay.of(120, 400) })));
    return {
      name, LONG, LAP, tall, homes, sea: !!line.sea,
      pictures: [
        ...[0, 1].map((i) => [`downs${i}`, LONG.downs, tall, feathered(line.downs), { share: 0.6 }]),
        ...homes.map((some, i) => [`farms${i}`, LONG.farms, 250, feathered(line.farms(some)), { share: 0.8 }]),
        ...line.wood.map((paint, i) => [`wood${i}`, LONG.wood, 340, feathered(paint), { share: 0.8 }]),
        ["bank0", LONG.bank, 220, feathered(line.bank), { share: 0.5 }],
      ],
    };
  };
})();
