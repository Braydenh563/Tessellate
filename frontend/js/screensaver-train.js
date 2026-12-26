// screensaver-train.js: Train window (owner, 2026-12-26: more scenes, of a kind that was missing: here the land goes by and
// you stay). A seat in an old carriage, a lamp and a glass of tea; hills, farms, woods and telegraph wires outside, a
// tunnel now and then, and another train.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, ease } = P;

  const [PANE, PANES, SEAT] = [900, 4, 822];
  const WOOD = [134, 88, 58];
  const PLUSH = [58, 88, 80];
  const BRASS = [198, 160, 92];
  const GLASS = [46, 92, PANE - 92, 596]; // one window: left, top, wide, high
  //: How far off each row outside is: 1 is the wires beside the line.
  const FAR = { downs: 0.025, farms: 0.1, wood: 0.36, bank: 1.25 };

  // --- the carriage: one light of it, from its rack to the floor ---
  function pane(ctx, roll, w) {
    const [x, y, wide, high] = GLASS;
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, w, 1000);
    ctx.roundRect(x, y, wide, high, 34);
    ctx.clip("evenodd");
    P.boards(ctx, 0, 0, w, 700, { colour: WOOD, roll, wide: 46, across: true });
    P.boards(ctx, -23, 0, 46, 700, { colour: P.tone(WOOD, 0.86), roll, wide: 46 });
    P.boards(ctx, w - 23, 0, 46, 700, { colour: P.tone(WOOD, 0.86), roll, wide: 46 });
    P.glow(ctx, w / 2, 80, w * 0.6, [30, 18, 12], 0.3);
    ctx.restore();
    const trim = (grow, thick, colour) => { ctx.beginPath(); ctx.roundRect(x - grow, y - grow, wide + grow * 2, high + grow * 2, 34 + grow); ctx.lineWidth = thick; ctx.strokeStyle = css(colour); ctx.stroke(); };
    trim(3, 9, P.tone(WOOD, 0.62));
    trim(9, 3, P.tone(BRASS, 0.9));
    //: The light over the sash slides back, so there is a bar across, and a catch on it.
    P.boards(ctx, x, 236, wide, 13, { colour: P.tone(WOOD, 0.8), roll, wide: 13, across: true });
    P.line(ctx, [[x, 236], [x + wide, 236]], 1.6, css(P.tone(BRASS, 1.05), 0.7));
    for (const cx of [w / 2 - 30, w / 2 + 30]) P.shape(ctx, css(BRASS), () => ctx.roundRect(cx - 9, 232, 18, 21, 5));
    //: The rack: a brass rail on two brackets, and its net.
    for (let i = 0; i < 44; i += 1) for (const lean of [-13, 13]) P.line(ctx, [[60 + i * 18, 34], [60 + i * 18 + lean, 62]], 1.1, css([216, 200, 168], 0.5));
    for (const [ry, thick] of [[34, 3], [64, 5]]) { P.line(ctx, [[44, ry], [w - 44, ry]], thick, css(P.tone(BRASS, 0.75))); P.line(ctx, [[44, ry - 1], [w - 44, ry - 1]], 1.2, css(P.tone(BRASS, 1.2), 0.8)); }
    for (const bx of [48, w - 48]) P.line(ctx, [[bx, 20], [bx, 74]], 6, css(P.tone(BRASS, 0.8)));
    //: Under it a rail, and the seat: a buttoned back and a cushion.
    P.boards(ctx, 0, 694, w, 22, { colour: P.tone(WOOD, 1.16), roll, wide: 22, across: true });
    for (let i = 0; i < 10; i += 1) {
      const [sx, sw] = [i * w / 10, w / 10];
      const g = ctx.createLinearGradient(sx, 0, sx + sw, 0);
      for (const [at, by] of [[0, 0.6], [0.3, 1.08], [0.6, 1], [1, 0.6]]) g.addColorStop(at, css(P.tone(PLUSH, by)));
      P.shape(ctx, g, () => ctx.rect(sx, 716, sw + 1, 96));
      P.disc(ctx, sx, 762, 4.5, css(P.tone(PLUSH, 0.45)));
      P.disc(ctx, sx - 1, 760, 2.4, css(P.tone(PLUSH, 1.3)));
    }
    const seat = ctx.createLinearGradient(0, 806, 0, 884);
    for (const [at, by] of [[0, 1.3], [0.22, 1.12], [1, 0.58]]) seat.addColorStop(at, css(P.tone(PLUSH, by)));
    P.shape(ctx, seat, () => ctx.rect(0, 806, w, 78));
    for (let i = 0; i < 900; i += 1) { const [nx, ny] = [roll() * w, roll.of(808, 880)]; P.line(ctx, [[nx, ny], [nx + roll.near(3), ny + roll.of(3, 8)]], 0.9, css(P.tone(PLUSH, roll.of(0.6, 1.5)), 0.35)); }
    P.line(ctx, [[0, 884], [w, 884]], 4, css(P.tone(BRASS, 0.6)));
    P.boards(ctx, 0, 886, w, 114, { colour: P.tone(WOOD, 0.56), roll, wide: 57, across: true });
  }
  //: A curtain drawn back to the post, tied.
  function curtain(ctx, roll, w, h) {
    const wide = (y) => (y < h * 0.62 ? P.mix(w * 0.98, w * 0.42, ease(0, h * 0.62, y)) : P.mix(w * 0.42, w * 0.7, ease(h * 0.62, h, y)));
    for (let i = 0; i < 9; i += 1) {
      const points = L.list(22, (n) => { const y = n / 21 * h; return [wide(y) * (i + 0.5) / 9 + Math.sin(y * 0.012 + i) * 2, y]; });
      P.line(ctx, points, w / 8.2, css(P.tone([150, 66, 56], i % 2 ? 1.12 : 0.74)));
      P.line(ctx, points.map(([x, y]) => [x + 3, y]), 2, css(P.tone([150, 66, 56], 0.5), 0.5));
    }
    P.shape(ctx, css(BRASS), () => ctx.roundRect(-4, h * 0.62 - 7, w * 0.46 + 6, 14, 6));
  }
  // --- what is on the little table, and on the seat: each one's foot is the foot of its picture ---
  function table(ctx, roll, w, h) {
    P.boards(ctx, w / 2 - 9, 14, 18, h - 14, { colour: P.tone(WOOD, 0.7), roll, wide: 18 });
    P.boards(ctx, 0, 0, w, 16, { colour: P.tone(WOOD, 1.28), roll, wide: 16, across: true });
    P.line(ctx, [[1, 15], [w - 1, 15]], 3, css(P.tone(BRASS, 0.85)));
  }
  function lampstand(ctx, _, w, h) {
    P.shape(ctx, css(P.tone(BRASS, 0.8)), () => ctx.ellipse(w / 2, h - 6, 24, 7, 0, 0, P.TAU));
    P.line(ctx, [[w / 2, h - 8], [w / 2, 44]], 6, css(BRASS));
    P.disc(ctx, w / 2, h - 40, 8, css(P.tone(BRASS, 1.1)));
  }
  function shade(ctx, _, w, h) {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, css([206, 124, 70]));
    g.addColorStop(1, css([255, 222, 160]));
    P.shape(ctx, g, () => { ctx.moveTo(w * 0.3, 0); ctx.lineTo(w * 0.7, 0); ctx.quadraticCurveTo(w * 0.8, h * 0.6, w, h); ctx.lineTo(0, h); ctx.quadraticCurveTo(w * 0.2, h * 0.6, w * 0.3, 0); });
    for (let i = 1; i < 12; i += 1) P.line(ctx, [[w * i / 12, h - 2], [w * i / 12, h + 6]], 1.6, css([190, 130, 70]));
  }
  //: Tea in a glass, in a metal holder.
  function tea(ctx, _, w, h) {
    P.shape(ctx, css([226, 232, 232], 0.4), () => ctx.roundRect(8, h - 50, 30, 48, 4));
    P.shape(ctx, css([172, 88, 34], 0.92), () => ctx.roundRect(10, h - 40, 26, 36, 3));
    P.shape(ctx, css([176, 176, 180]), () => ctx.roundRect(6, h - 26, 34, 24, 4));
    for (let i = 0; i < 4; i += 1) P.disc(ctx, 11 + i * 8, h - 14, 2.6, css([112, 112, 120]));
    P.line(ctx, [[39, h - 24], [50, h - 20], [48, h - 9], [38, h - 6]], 3.4, css([176, 176, 180]));
    P.shape(ctx, css([214, 214, 216]), () => ctx.ellipse(w / 2 - 2, h - 2, 26, 3, 0, 0, P.TAU));
  }
  function suitcase(ctx, roll, w, h) {
    P.shape(ctx, css([146, 98, 58]), () => ctx.roundRect(4, 20, w - 8, h - 20, 9));
    P.line(ctx, [[4, 20 + (h - 20) * 0.42], [w - 4, 20 + (h - 20) * 0.42]], 2.5, css([92, 58, 34]));
    for (const x of [w * 0.2, w * 0.8]) { P.shape(ctx, css([98, 62, 38]), () => ctx.rect(x - 7, 20, 14, h - 20)); P.shape(ctx, css(BRASS), () => ctx.rect(x - 8, 20 + (h - 20) * 0.36, 16, 12)); }
    P.line(ctx, [[w * 0.4, 20], [w * 0.42, 7], [w * 0.58, 7], [w * 0.6, 20]], 6, css([92, 58, 36]));
    for (const [x, y, c] of [[w * 0.36, h * 0.72, [92, 136, 150]], [w * 0.55, h * 0.46, [204, 172, 96]], [w * 0.62, h * 0.78, [178, 84, 72]]]) { ctx.save(); ctx.translate(x, y); ctx.rotate(roll.near(0.3)); P.shape(ctx, css(c), () => ctx.roundRect(-17, -10, 34, 20, 3)); P.shape(ctx, css([238, 230, 210], 0.8), () => ctx.rect(-12, -3, 24, 3)); ctx.restore(); }
  }
  function books(ctx, roll, w, h) {
    let y = h;
    for (const c of [[82, 96, 122], [168, 126, 74], [118, 60, 60]]) { const wide = roll.of(76, 98); y -= 15; P.boards(ctx, (w - wide) / 2 + roll.near(5), y, wide, 14, { colour: c, roll, wide: 14, across: true }); }
  }
  function basket(ctx, roll, w, h) {
    for (const [x, y, c] of [[40, h - 46, [186, 66, 52]], [66, h - 52, [202, 150, 58]], [92, h - 46, [178, 60, 50]]]) { P.disc(ctx, x, y, 17, css(c)); P.disc(ctx, x - 5, y - 6, 5, css(P.tone(c, 1.4), 0.7)); }
    P.shape(ctx, css([164, 120, 70]), () => { ctx.moveTo(8, h - 42); ctx.lineTo(w - 8, h - 42); ctx.lineTo(w - 22, h); ctx.lineTo(22, h); });
    for (let r = 0; r < 4; r += 1) for (let x = 12 + r * 4; x < w - 14 - r * 4; x += 12) P.line(ctx, [[x, h - 37 + r * 10], [x + 8, h - 37 + r * 10]], 4, css(P.tone([164, 120, 70], (r + Math.round(x / 12)) % 2 ? 1.25 : 0.72)));
    P.line(ctx, L.list(17, (n) => { const a = Math.PI * n / 16; return [w / 2 - Math.cos(a) * (w / 2 - 14), h - 42 - Math.sin(a) * 56]; }), 5, css([140, 98, 56]));
  }
  const THINGS = { suitcase: [170, 118, suitcase], books: [110, 48, books], basket: [132, 104, basket] };

  // --- the country, in pieces that run into each other ---
  const LONG = { downs: 1900, farms: 1900, wood: 1500, bank: 1200 };
  const LAP = 80;
  function downs(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0022, 4);
    P.land(ctx, w, h, (x) => h - 60 - 150 * P.inner(x, w, LAP, 500) * (0.4 + 0.6 * line(x)), { colour: [112, 122, 126], roll, strokes: 1.2 });
    P.feather(ctx, w, h, LAP);
  }
  const FIELDS = [[138, 144, 80], [170, 152, 86], [108, 126, 76], [150, 128, 78], [96, 116, 72]];
  const farms = (houses) => (ctx, roll, w, h) => {
    const line = P.wave(roll, 0.002, 3);
    const top = (x) => h - 150 - 56 * P.inner(x, w, LAP) * line(x);
    P.wood(ctx, w, (x) => top(x) + 3, { colour: [82, 98, 74], roll, tall: 22, gap: 9 });
    P.land(ctx, w, h, top, { colour: [112, 126, 78], roll, strokes: 1.3 });
    for (let i = 0; i < 34; i += 1) {
      const [x, y] = [roll.of(110, w - 380), 0];
      const [at, wide, deep, skew] = [top(x + 90) + 14 + (h - top(x + 90) - 50) * roll() + y, roll.of(110, 270), roll.of(12, 34), roll.near(50)];
      const c = roll.pick(FIELDS);
      P.shape(ctx, css(c, 0.75), () => { ctx.moveTo(x, at); ctx.lineTo(x + wide, at + roll.near(4)); ctx.lineTo(x + wide + skew, at + deep); ctx.lineTo(x + skew, at + deep); });
      for (let n = 1; n < 8; n += 1) P.line(ctx, [[x + wide * n / 8, at], [x + wide * n / 8 + skew, at + deep]], 1, css(P.tone(c, 0.78), 0.5));
    }
    for (let i = 0; i < 34; i += 1) { const x = roll.of(120, w - 120); P.broadleaf(ctx, x, top(x) + roll.of(14, 110), roll.of(20, 46), { colour: [80, 100, 58], roll, many: 0.5 }); }
    for (const { x, y, s, church } of houses) {
      P.shape(ctx, css([214, 198, 172]), () => ctx.rect(x - s, y - s, s * 2, s));
      P.shape(ctx, css([148, 86, 66]), () => { ctx.moveTo(x - s * 1.2, y - s); ctx.lineTo(x - s * 0.8, y - s * 1.7); ctx.lineTo(x + s * 0.8, y - s * 1.7); ctx.lineTo(x + s * 1.2, y - s); });
      for (const dx of [-0.5, 0.4]) P.shape(ctx, css([92, 82, 78]), () => ctx.rect(x + s * dx, y - s * 0.7, s * 0.28, s * 0.34));
      if (church) { P.shape(ctx, css([196, 184, 164]), () => ctx.rect(x + s, y - s * 2.6, s * 0.9, s * 2.6)); P.shape(ctx, css([96, 100, 108]), () => { ctx.moveTo(x + s * 0.9, y - s * 2.6); ctx.lineTo(x + s * 1.45, y - s * 4.6); ctx.lineTo(x + s * 2, y - s * 2.6); }); }
    }
    P.feather(ctx, w, h, LAP);
  };
  const wood = (kind) => (ctx, roll, w, h) => {
    const line = P.wave(roll, 0.0024, 3);
    const top = (x) => h - 96 - 34 * P.inner(x, w, LAP) * line(x);
    for (let i = 0; i < { trees: 15, open: 3, pines: 17 }[kind]; i += 1) {
      const x = roll.of(150, w - 150);
      if (kind === "pines" || roll() < 0.2) P.pine(ctx, x, top(x) + 8, roll.of(130, 236), { roll });
      else P.broadleaf(ctx, x, top(x) + 8, roll.of(110, 220), { roll, colour: P.mix([96, 122, 62], [122, 128, 64], roll()), many: 0.8, lean: 0.05 });
    }
    P.land(ctx, w, h, top, { colour: [120, 134, 78], roll, strokes: 1.5 });
    for (let x = LAP; x < w - LAP; x += 8) P.disc(ctx, x, top(x) + 40, roll.of(5, 12), css(P.tone([78, 96, 56], roll.of(0.8, 1.25))));
    P.feather(ctx, w, h, LAP);
  };
  //: The bank of the line itself, long grass and poppies, always half a blur.
  function bank(ctx, roll, w, h) {
    P.land(ctx, w, h, () => 60, { colour: [104, 114, 70], roll, strokes: 1 });
    P.blades(ctx, w, () => 74, { colour: [118, 130, 76], roll, tall: 58, many: 1.2, lean: 0.5, wide: 3, heads: 0.05, head: P.bloom([[214, 92, 70], [232, 226, 206]]) });
    P.feather(ctx, w, h, LAP);
  }
  //: One pole and the wires to the next: they are lowest half way, as they are.
  const SPAN = 860;
  function pole(ctx, roll, w, h) {
    const arm = [[70, 64], [104, 52]];
    for (const [y, reach] of arm) for (const side of [-1, 1]) {
      const at = (n) => [w * n / 30, y - 8 + 88 * (1 - (2 * n / 30 - 1) ** 2) + side * 5];
      P.line(ctx, L.list(31, at), 1.5, css([58, 56, 58], 0.85));
      P.disc(ctx, 30 + side * reach * 0.36, y - 9, 4, css([196, 206, 200]));
    }
    P.boards(ctx, 24, 40, 12, h - 40, { colour: [104, 86, 70], roll, wide: 12 });
    for (const [y, reach] of arm) P.boards(ctx, 30 - reach / 2, y, reach, 7, { colour: [92, 76, 62], roll, wide: 7, across: true });
  }
  const panes = (ctx, w, fill) => { for (let i = 0; i < 7; i += 1) P.shape(ctx, css(fill), () => ctx.roundRect(30 + i * (w - 70) / 7, 62, (w - 70) / 7 - 24, 62, 8)); };
  //: Its windows with the light on, and who sits in them: a picture of their own, so they can shine and the coach not.
  function windows(ctx, roll, w) {
    const g = ctx.createLinearGradient(0, 62, 0, 124);
    g.addColorStop(0, css([255, 232, 176]));
    g.addColorStop(1, css([224, 160, 92]));
    ctx.save();
    ctx.beginPath();
    for (let i = 0; i < 7; i += 1) ctx.roundRect(30 + i * (w - 70) / 7, 62, (w - 70) / 7 - 24, 62, 8);
    ctx.clip();
    P.shape(ctx, g, () => ctx.rect(0, 62, w, 62));
    for (let i = 0; i < 7; i += 1) if (roll() < 0.6) { const x = 30 + (i + roll.of(0.25, 0.5)) * (w - 70) / 7; P.disc(ctx, x, 98, 8, css([96, 62, 50])); P.shape(ctx, css([96, 62, 50]), () => ctx.roundRect(x - 13, 108, 26, 30, 9)); }
    ctx.restore();
  }
  //: A carriage of the other train.
  function coach(ctx, roll, w, h) {
    P.boards(ctx, 0, 14, w - 10, h - 40, { colour: [116, 52, 48], roll, wide: 40, across: true });
    P.shape(ctx, css([74, 72, 76]), () => ctx.roundRect(0, 0, w - 10, 22, [12, 12, 0, 0]));
    P.shape(ctx, css([226, 204, 160]), () => ctx.rect(0, 44, w - 10, 6));
    panes(ctx, w, [70, 76, 86]);
    P.shape(ctx, css([38, 36, 40]), () => ctx.rect(8, h - 28, w - 26, 12));
    for (const x of [60, 120, w - 130, w - 70]) P.disc(ctx, x, h - 14, 15, css([48, 46, 50]));
  }

  //: What is this side of the glass, and what the glass gives back in a tunnel.
  function inside({ cells }, S, tables, left, lamp) {
    //: In the tunnel there is the dark, a lamp on its wall every so often, and the carriage in the glass.
    function tunnel(stage, k) {
      const { sheet, size, cam } = k;
      stage.sprite(sheet, cells.disc, size[0] / 2, 420, size[0] * 1.5, 1500, 0, [0.02, 0.018, 0.022], S.dark);
      const from = S.way * 1.6 + cam.x * 0.3;
      for (let n = Math.floor(from / 1300); n * 1300 - from < size[0] + 300; n += 1) stage.sprite(sheet, cells.glow, n * 1300 - from, 330, 620, 120, 0, [1, 0.72, 0.42], 0.5 * S.dark, 1);
      for (const { x } of tables) stage.sprite(sheet, cells.glow, x - cam.x + 60, 560, 300, 260, 0, [1, 0.62, 0.32], 0.26 * S.dark, 1);
    }
    function carriage(stage, k, t) {
      const { cam, pictures: pic, sheet } = k;
      //: What is loose in the carriage answers the rails: two beats, and a rest.
      const beat = Math.max(0, Math.sin(t * 2.4)) ** 14 + Math.max(0, Math.sin(t * 2.4 - 0.5)) ** 14;
      const still = k.run.quiet ? 0 : 1;
      //: Two bands of light lie across the glass.
      for (let i = 0; i < PANES; i += 1) for (const [dx, wide] of [[250, 120], [400, 46]]) stage.sprite(sheet, cells.glow, i * PANE + dx - cam.x, 390, wide, 760, 0.42, [0.9, 0.95, 1], 0.05, 1);
      for (let i = 0; i < PANES; i += 1) {
        const x = i * PANE - cam.x;
        stage.layer(pic.pane, [x, 0, PANE, 1000], { season: false, rim: 0.3 });
        for (const flip of [false, true]) stage.layer(pic.curtain, P.box(flip, flip ? x + PANE - 150 : x + 32, 84, 118, 620), { season: false, sway: [still * 3, 0.01, 1.7, 1.5] });
      }
      for (const one of left) { const [w, h] = THINGS[one.name]; const x = one.x - cam.x; stage.sprite(sheet, cells.glow, x, SEAT - 4, w * 1.1, 20, 0, [0.02, 0.02, 0.03], 0.45); stage.layer(pic[one.name], P.box(one.flip, x - w / 2, SEAT - h, w, h), { season: false }); }
      for (const one of tables) {
        const x = one.x - cam.x;
        stage.layer(pic.table, [x - 118, 736, 236, 76], { season: false });
        stage.layer(pic.lampstand, [x - 30, 622, 60, 116], { season: false });
        stage.layer(pic.shade, [x - 59 + still * beat * 0.8, 588, 118, 66], { own: 0.45 + 0.5 * lamp(k), season: false });
        stage.sprite(sheet, cells.glow, x, 650, 560, 460, 0, [1, 0.62, 0.3], 0.34 * lamp(k), 1);
        if (one.books) stage.layer(pic.books, [x + 32, 689, 88, 48], { season: false });
        if (!one.tea) continue;
        stage.layer(pic.tea, [x + 52, 677 - still * beat * 0.9, 56, 60], { season: false });
        L.smoke(k, stage, x + 76, 686, { n: 6, tall: 70, size: 15, alpha: 0.2 });
      }
    }
    return { tunnel, carriage };
  }

  screensaverPlaces.train = (kit) => {
    const { roll, cells } = kit;
    const { rolls } = P.travel(kit);
    const lay = rolls("carriage");
    const wide = PANE * PANES;
    //: A table under every second post with a lamp on it, the tea at one of them, and somebody's things along the seat.
    const tables = [PANE, PANE * 3].map((x, i) => ({ x, tea: i === 0, books: i === 1 }));
    const kinds = Object.keys(THINGS).filter((name) => name !== "books");
    const left = kinds.map((name, i) => ({ name, x: PANE * (i ? 3.45 : 1.72) + lay.near(60), flip: lay() < 0.5 }));
    const country = L.list(3, () => L.list(7, (i) => ({ x: lay.of(200, LONG.farms - 200), y: lay.of(110, 214), s: lay.of(9, 16), church: i === 0, p: lay() * 90, on: lay.of(120, 400) })));
    const S = {
      way: lay() * 90000, speed: 0, dark: 0, tunnel: L.sometimes(kit, { gap: [120, 300], lasts: [9, 18] }), stars: L.stars(kit, 160, { line: 460 }), other: { at: kit.t + roll.of(30, 90), way: 1 }, turn: roll() * 60,
    };
    //: Which piece stands at a number along a row: always the same one, so the land behind you is the land you passed.
    const pick = (n, of, salt) => { const v = Math.sin(n * 127.1 + salt * 311.7) * 43758.5453; return Math.floor((v - Math.floor(v)) * of); };
    const row = (stage, k, kind, of, y, high, salt, opts, each) => {
      const [long, step] = [LONG[kind], LONG[kind] - LAP];
      const from = S.way * FAR[kind] + k.cam.x * 0.3;
      for (let n = Math.floor((from - long) / step); n * step - from < k.size[0]; n += 1) {
        const [one, flip, x] = [pick(n, of, salt), pick(n, 2, salt + 9) === 1, n * step - from];
        if (x + long < 0) continue;
        stage.layer(k.pictures[`${kind}${one}`], P.box(flip, x, y, long, high), opts);
        each?.(one, flip, x, long);
      }
    };
    const lamp = (k) => (0.45 + 0.55 * Math.max(k.world.night, S.dark)) * (0.97 + 0.03 * Math.sin(k.t * 9) * Math.sin(k.t * 2.1));
    const { tunnel, carriage } = inside(kit, S, tables, left, lamp);
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [30, 90], acts, when: () => weight, y: 800, ...more });
    return {
      wide, line: 560, S, strolls: true, going: 6, world: { sky: ["clear", "fair", "mist"] }, from: Math.max(0, PANE * 1.4 - kit.size[0] / 2),
      start: () => ({ x: PANE + (kit.size[0] < 900 ? 190 : 240) + roll.near(20) }),
      ground: () => ({ y: SEAT, size: 1.02 }),
      lamps: (k) => tables.map(({ x }) => ({ x: x - k.cam.x, y: 640, reach: 760, power: lamp(k), colour: [1.2, 0.78, 0.42] })),
      lightOn: (guest) => { const by = Math.max(0, ...tables.map(({ x }) => 1 - Math.abs(guest.x - x) / 760)) * lamp(kit); const day = 1 - 0.55 * Math.max(kit.world.night, S.dark); return [0.62, 0.62, 0.68].map((v, i) => v * day + by * [0.5, 0.33, 0.17][i]); },
      spots: [
        spot("tea", PANE + 210, ["tea", "daydream", "read"], 2.4, { pose: "sit" }), spot("read", PANE * 3 - 220, ["read", "journal", "puzzle"], 1.8, { pose: "sit" }), spot("watch", PANE * 2 + 60, ["look", "daydream"], 2, { pose: "sit" }),
        spot("doze", PANE * 2.4, ["nap", "yawn"], 1.1), spot("sketch", PANE * 0.5, ["sketch", "knit"], 1.1, { pose: "sit" }),
      ],
      paint: () => [
        L.moonly(kit), ["pane", PANE, 1000, pane], ["curtain", 118, 620, curtain], ["table", 236, 76, table], ["lampstand", 60, 116, lampstand], ["shade", 118, 66, shade], ["tea", 56, 60, tea],
        ...Object.entries(THINGS).map(([name, how]) => [name, ...how]),
        ...[0, 1].map((i) => [`downs${i}`, LONG.downs, 260, downs, { share: 0.6 }]), ...country.map((houses, i) => [`farms${i}`, LONG.farms, 250, farms(houses), { share: 0.8 }]),
        ...["trees", "open", "pines"].map((kind, i) => [`wood${i}`, LONG.wood, 340, wood(kind), { share: 0.8 }]), ["bank0", LONG.bank, 220, bank, { share: 0.5 }], ["pole", SPAN, 460, pole], ["coach", 620, 190, coach, { share: 0.7 }], ["windows", 620, 190, windows, { share: 0.7 }],
      ],
      frame(k, t, dt) {
        const { back: stage } = k;
        //: It takes a hill a little slower, and gets its way back.
        S.speed = 190 + 46 * Math.sin(t * 0.021 + S.turn);
        S.way += S.speed * dt;
        S.tunnel.draw(() => {});
        S.dark += (Number(S.tunnel.on) - S.dark) * Math.min(1, dt * 2.6);
        const lamps = stage.lamps;
        stage.lamps = []; // the lamp is in here, and the hills are not
        outside(stage, k, t);
        stage.lamps = lamps;
        carriage(stage, k, t);
        k.guest?.shadow(stage, { alpha: 0.5, lean: false });
      },
    };
    function outside(stage, k, t) {
      const { pictures: pic, sheet, size, world } = k;
      stage.sky(world.sky, 560, !(k.n = ((k.n || 0) + 1) % 6) || k.run.quiet);
      if (S.dark > 0.985) return void tunnel(stage, k);
      S.stars(stage, world.stars);
      L.moon(k, stage, world.night + 0.2);
      row(stage, k, "downs", 2, 396, 260, 3, { fog: [0.4, 0.3, 1.2], rim: 0.5 });
      row(stage, k, "farms", 3, 476, 250, 5, { fog: [0.14, 0.3, 1.5], rim: 0.5 }, (one, flip, x, long) => {
        if (world.night < 0.15) return;
        for (const house of country[one]) {
          const [hx, hy] = [x + (flip ? long - house.x : house.x), 476 + house.y - house.s * 0.55];
          const on = ease(-0.2, 0, Math.sin((t + house.p) / house.on * 6)) * world.night;
          if (on < 0.02 || hx < -40 || hx > size[0] + 40) continue;
          stage.sprite(sheet, cells.glow, hx, hy, 46, 34, 0, [1, 0.64, 0.3], 0.6 * on, 1);
          stage.sprite(sheet, cells.disc, hx, hy, 4.2, 4.2, 0, [1, 0.86, 0.56], on, 0.6);
        }
      });
      row(stage, k, "wood", 3, 408, 340, 7, { fog: [0.03, 0.2, 1.6], rim: 0.8 });
      passing(stage, k, t);
      row(stage, k, "bank", 1, 616, 220, 1, { dim: 0.9, rim: 0.4 });
      const from = S.way + k.cam.x * 0.3;
      for (let n = Math.floor(from / SPAN) - 1; n * SPAN - from < size[0]; n += 1) stage.layer(pic.pole, [n * SPAN - from, 226, SPAN, 460], { rim: 0.6, season: false });
      if (S.dark > 0.01) tunnel(stage, k);
    }
    //: The other train: a rush of lit windows, and gone.
    function passing(stage, k, t) {
      const [age, many] = [t - S.other.at, 6];
      if (age < 0 || S.dark > 0.2) return;
      const x = k.size[0] + 80 - age * 1050;
      if (x < -many * 616) { S.other = { at: t + roll.of(100, 320) }; return; }
      for (let i = 0; i < many; i += 1) {
        const box = [x + i * 612, 470 + Math.sin(t * 11 + i) * 1.2, 620, 190];
        stage.layer(k.pictures.coach, box, { season: false, rim: 0.5 });
        stage.layer(k.pictures.windows, box, { own: 1, alpha: 0.25 + 0.7 * k.world.night, season: false });
      }
    }
  };
})();
