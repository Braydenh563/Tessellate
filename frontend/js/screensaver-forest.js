// screensaver-forest.js: Firefly meadow (owner, 2026-12-22; the wood that goes on, 2026-12-23, L-general-5600): a wood on a
// summer night, walked through. Glades with grass to the knee and a log to sit on, and between them pines, birches, old
// oaks, a dell of ferns, mossy rocks, and a brook with a plank over it. The companion has a jar with holes in the lid.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, ease, box } = P;
  const LINE = 600;
  const FLOOR = 838; // where the ground's crest runs, before it rises or falls
  const [PIECE, MID, WOOD] = [1800, 1700, 1900]; // one painted piece of each
  const SHARE = { hills: 0.07, wood: 0.26, mid: 0.56 };
  const BROOK = [760, 1040]; // where a brook's piece is crossed

  // --- what is painted ----------------------------------------------------------
  function hills(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0022, 5);
    const top = (x) => h - 60 - 110 * P.inner(x, w, 160, 600) * (0.55 + 0.45 * line(x));
    P.wood(ctx, w, top, { colour: [66, 84, 92], roll, tall: 24, gap: 6 });
    P.land(ctx, w, h, top, { colour: [70, 88, 96], roll });
    P.feather(ctx, w, h);
  }
  //: The wood behind: firs close together, leafy trees with sky between, or young birches with their pale stems.
  const wood = (kind) => function* (ctx, roll, w, h) {
    const top = (x) => h - 154 + P.inner(x, w) * (12 * Math.sin(x * 0.004) + 7 * Math.sin(x * 0.013));
    const [colour, tall] = { firs: [[44, 62, 62], 340], leafy: [[56, 72, 62], 290], young: [[66, 82, 68], 240] }[kind];
    for (const [k, gap] of [[0.72, 22], [1, 34]]) for (let x = 84; x < w - 84; x += roll.of(gap * 0.5, gap * 1.6)) {
      const [y, high] = [top(x) + 6, tall * k * roll.of(0.62, 1.05)];
      const c = tone(colour, (k < 1 ? 0.8 : 1) * roll.of(0.86, 1.14));
      if (kind === "firs" || roll() < 0.12) P.pine(ctx, x, y, high, { roll, colour: c });
      else P.broadleaf(ctx, x, y, high, { roll, colour: c, many: 0.42, bark: kind === "young" ? [132, 134, 130] : [58, 56, 54] });
      yield;
      if (kind !== "leafy") continue;
      if (roll() < 0.05) x += roll.of(120, 260); // a way through, with the sky in it
    }
    P.land(ctx, w, h, top, { colour: [58, 76, 62], roll });
    P.feather(ctx, w, h);
  };
  //: The nearer slope: whole trees with room between them, and what grows at their feet.
  const slope = (kind) => function* (ctx, roll, w, h) {
    const line = P.wave(roll, 0.0019, 3);
    const top = (x) => h - 96 - P.inner(x, w) * (18 + 40 * line(x));
    const gap = { firs: 76, leafy: 160, open: 460 }[kind];
    for (let x = 200; x < w - 200; x += gap * roll.of(0.5, 1.6)) {
      const c = tone([58, 78, 62], roll.of(0.86, 1.12));
      if (kind === "firs" || (kind === "open" && roll() < 0.5)) P.pine(ctx, x, top(x) + 10, roll.of(260, 500), { roll, colour: tone([46, 68, 60], roll.of(0.9, 1.1)) });
      else P.broadleaf(ctx, x, top(x) + 10, roll.of(270, 450), { roll, colour: c, many: 0.7, bark: roll() < 0.3 ? [150, 150, 146] : [70, 62, 56] });
      yield;
    }
    P.land(ctx, w, h, top, { colour: [70, 92, 68], roll, strokes: 1.4 });
    P.blades(ctx, w, (x) => top(x) + 3, { colour: [78, 100, 66], roll, tall: 13, many: 1.2 });
    P.feather(ctx, w, h);
  };
  const LOOKS = {
    grass0: { colour: [92, 112, 70], tall: 30, heads: [[226, 222, 206], [196, 176, 190], [226, 196, 140]], thick: 0.05 },
    grass1: { colour: [98, 114, 66], tall: 36, heads: [[232, 226, 210], [150, 160, 214]], thick: 0.08 },
    moss: { colour: [84, 104, 62], tall: 14, heads: [[216, 214, 198]], thick: 0.02 },
    needles: { colour: [96, 92, 66], tall: 12, heads: [[208, 196, 170]], thick: 0.01 },
    brook: { colour: [88, 110, 70], tall: 26, heads: [[232, 206, 110], [226, 222, 206]], thick: 0.06 },
  };
  const ground = (kind, rise) => (ctx, roll, w, h) => {
    const look = LOOKS[kind];
    const top = (x) => FLOOR - 700 + rise(x);
    P.land(ctx, w, h, top, { colour: look.colour, foot: tone(look.colour, 0.5), roll, strokes: 2 });
    if (kind === "needles" || kind === "moss") for (let i = 0; i < 260; i += 1) { const x = roll.of(0, w); P.line(ctx, [[x, top(x) + roll.of(12, 140)], [x + roll.near(9), top(x) + roll.of(12, 140)]].map(([a, b], n, all) => [a, n ? all[0][1] + roll.near(3) : b]), 1.2, css(roll() < 0.5 ? [146, 118, 76] : [70, 66, 48], 0.6)); }
    P.blades(ctx, w, (x) => top(x) + 3, { colour: look.colour, roll, tall: look.tall * 0.62, many: 1.6 });
    P.blades(ctx, w, (x) => top(x) + roll.of(24, 130), { colour: tone(look.colour, 0.92), roll, tall: look.tall, many: 2, heads: look.thick, head: P.bloom(look.heads, 3) });
    if (kind === "brook") brook(ctx, roll, h, top);
    P.feather(ctx, w, h);
  };
  //: The water comes down out of the wood and goes by, wider as it is nearer; stones and rushes keep its sides.
  const bed = (u) => [890 + 60 * Math.sin(u * 5) - 30 * u, 26 + 150 * u ** 1.4];
  function brook(ctx, roll, h, top) {
    const y0 = top(890) - 2;
    const deep = h - y0;
    const side = (k) => L.list(13, (i) => { const [x, half] = bed(i / 12); return [x + half * k, y0 + deep * i / 12]; });
    const run = (k) => { const [a, b] = [side(-k), side(k).reverse()]; ctx.moveTo(...a[0]); for (const p of [...a.slice(1), ...b]) ctx.lineTo(...p); };
    P.shape(ctx, css([44, 42, 38]), () => run(1.16));
    const g = ctx.createLinearGradient(0, y0, 0, h);
    g.addColorStop(0, css([128, 148, 170]));
    g.addColorStop(1, css([44, 58, 74]));
    P.shape(ctx, g, () => run(1));
    for (let i = 0; i < 60; i += 1) { const u = roll(); const [x, half] = bed(u); P.disc(ctx, x + roll.near(half * 0.8), y0 + deep * u, roll.of(4, 22), css(roll() < 0.6 ? [170, 188, 206] : [30, 40, 54], 0.3), 1.3); }
    for (let i = 0; i < 26; i += 1) { const u = i / 26 + roll.near(0.02); const [x, half] = bed(Math.max(0, u)); const s = 12 + 34 * u; P.stone(ctx, x + (i % 2 ? 1 : -1) * half * roll.of(0.98, 1.16), y0 + deep * u + s * 0.3, s * roll.of(0.7, 1.4), s * roll.of(0.4, 0.7), { roll, moss: 0.6 }); }
  }
  //: Two split trunks laid over it, a rail on the far side.
  function plank(ctx, roll) {
    for (const x of [20, 144, 268]) P.boards(ctx, x, 4, 8, 52, { colour: [104, 84, 64], roll, wide: 8 });
    P.boards(ctx, 6, 8, 284, 7, { colour: [128, 104, 78], roll, wide: 7, across: true });
    P.boards(ctx, 0, 50, 300, 12, { colour: [140, 114, 84], roll, wide: 12, across: true });
    P.boards(ctx, 2, 63, 296, 13, { colour: [120, 96, 70], roll, wide: 13, across: true });
    for (let i = 0; i < 40; i += 1) P.disc(ctx, roll.of(4, 296), roll.of(52, 74), roll.of(1.5, 4), css([104, 126, 66], 0.6), 2);
  }
  //: A trunk that goes up out of the view, its first boughs high up.
  function tall(ctx, roll, w, h) {
    const bark = roll() < 0.5 ? [110, 96, 82] : [96, 92, 84];
    const [x, r] = [w / 2, w * 0.085];
    const g = ctx.createLinearGradient(x - r * 1.3, 0, x + r * 1.3, 0);
    [[0, 0.6], [0.3, 1.16], [0.62, 0.86], [1, 0.42]].forEach(([at, k]) => g.addColorStop(at, css(tone(bark, k))));
    P.shape(ctx, g, () => { ctx.moveTo(x - r * 2.1, h - 6); ctx.quadraticCurveTo(x - r * 1.05, h - 40, x - r, h - 130); ctx.lineTo(x - r * 0.8, 0); ctx.lineTo(x + r * 0.8, 0); ctx.lineTo(x + r, h - 130); ctx.quadraticCurveTo(x + r * 1.1, h - 40, x + r * 2.2, h - 6); });
    for (let i = 0; i < 150; i += 1) { const [bx, y] = [x + roll.near(r * 0.86), roll.of(0, h - 30)]; P.line(ctx, [[bx, y], [bx + roll.near(2.4), y + roll.of(14, 54)]], roll.of(1, 2.6), css(tone(bark, roll() < 0.6 ? 0.5 : 1.3), 0.5)); }
    for (const [y, side] of [[roll.of(160, 260), -1], [roll.of(300, 400), 1], [roll.of(440, 560), roll() < 0.5 ? 1 : -1]]) {
      const [tx, ty] = P.limb(ctx, x + side * r * 0.7, y, side > 0 ? -0.35 : Math.PI + 0.35, w * 0.3, 12, bark, roll, 0.3);
      P.leaves(ctx, tx, ty, w * 0.15, { colour: [84, 108, 62], roll, dab: 5 });
      P.leaves(ctx, tx - side * 40, ty + 14, w * 0.1, { colour: [76, 100, 58], roll, dab: 5 });
    }
    for (let i = 0; i < 90; i += 1) P.disc(ctx, x + roll.near(r * 1.5), h - 8 - roll() ** 2 * 120, roll.of(2, 7), css(tone([100, 124, 64], roll.of(0.6, 1.2)), 0.7), 4);
    P.fade(ctx, w, h, 8);
  }
  function foxgloves(ctx, roll, w, h) {
    for (let i = 0; i < 6; i += 1) {
      const [x, high, lean] = [roll.of(24, w - 24), h * roll.of(0.55, 0.97), roll.near(8)];
      P.line(ctx, [[x, h - 4], [x + lean, h - high]], 2.4, css([96, 124, 66]));
      P.leaves(ctx, x, h - 14, 14, { colour: [88, 116, 62], roll, dab: 4 });
      const c = roll.pick([[204, 120, 180], [222, 170, 208], [232, 222, 230]]);
      for (let k = 0; k < 13; k += 1) { const u = 0.42 + k * 0.045; const s = 4.6 * (1.2 - u); P.disc(ctx, x + lean * u + (k % 2 ? 1 : -1) * s * 0.7, h - 4 - (high - 4) * u, s, css(tone(c, roll.of(0.82, 1.1))), s * 1.35, k % 2 ? -0.5 : 0.5); }
    }
    P.fade(ctx, w, h, 6);
  }
  function toadstools(ctx, roll, _, tall) {
    ctx.scale(0.7, 0.7);
    const h = tall / 0.7;
    const cap = roll.pick([[196, 74, 56], [204, 160, 104], [224, 214, 196]]);
    for (const x of [22, 44, 60, 82, 98]) {
      const [y, high] = [h - 4 + roll.near(2), roll.of(14, 34)];
      P.line(ctx, [[x, y], [x + roll.near(3), y - high]], roll.of(4, 7), css([226, 214, 192]));
      const r = roll.of(9, 17);
      P.shape(ctx, css(tone(cap, roll.of(0.85, 1.1))), () => { ctx.moveTo(x - r, y - high + 3); ctx.quadraticCurveTo(x, y - high - r * 1.5, x + r, y - high + 3); ctx.quadraticCurveTo(x, y - high + 6, x - r, y - high + 3); });
      if (cap[0] < 200) for (let i = 0; i < 5; i += 1) P.disc(ctx, x + roll.near(r * 0.6), y - high - roll.of(0, r * 0.42), 1.6, css([240, 232, 218]));
    }
  }
  //: A tree that came down years ago: its roots in the air, ferns and moss along its back.
  function fallen(ctx, roll, w, h) {
    const bark = [104, 88, 72];
    for (let i = 0; i < 12; i += 1) P.limb(ctx, 74, h - 52, Math.PI * (0.62 + i * 0.075), roll.of(26, 58), 7, bark, roll, 0.5);
    P.limb(ctx, 66, h - 44, -0.05, w - 130, 62, bark, roll, 0.05);
    for (let i = 0; i < 150; i += 1) { const x = roll.of(60, w - 90); P.disc(ctx, x, h - 72 + (x / w) * 16 + roll.near(9), roll.of(2, 7), css(tone([106, 130, 68], roll.of(0.7, 1.2)), 0.8), 3.4); }
    for (let i = 0; i < 7; i += 1) { const x = roll.of(100, w - 120); P.leaves(ctx, x, h - 82, 14, { colour: [96, 126, 64], roll, dab: 4 }); }
    P.fade(ctx, w, h, 6);
  }
  function jar(ctx) {
    ctx.fillStyle = css([190, 214, 214], 0.28);
    ctx.beginPath();
    ctx.roundRect(5, 14, 34, 42, 8);
    ctx.fill();
    ctx.strokeStyle = css([226, 240, 238], 0.7);
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.fillStyle = css([150, 116, 78]);
    ctx.fillRect(9, 6, 26, 9);
    P.line(ctx, [[11, 22], [11, 48]], 2, css([255, 255, 255], 0.5));
  }
  function hedgehog(ctx, roll) {
    ctx.translate(6, 0);
    P.disc(ctx, 27, 22, 20, css([92, 74, 60]), 12);
    for (let i = 0; i < 90; i += 1) {
      const a = Math.PI * (1.02 + 0.8 * roll());
      const d = roll.of(8, 21);
      P.line(ctx, [[24 + Math.cos(a) * d, 24 + Math.sin(a) * d * 0.8], [22 + Math.cos(a) * (d + 5), 23 + Math.sin(a) * (d + 5) * 0.8]], 1, css(roll() < 0.5 ? [70, 56, 46] : [166, 144, 118]));
    }
    P.shape(ctx, css([164, 132, 104]), () => { ctx.moveTo(40, 15); ctx.lineTo(54, 25); ctx.lineTo(38, 30); });
    P.disc(ctx, 53, 25, 1.6, "#171012");
    P.disc(ctx, 44, 21, 1.4, "#171012");
  }
  //: A trunk close to the eye, with ivy up one side.
  function near(ctx, roll, w, h) {
    const bark = [64, 58, 54];
    const wave = P.wave(roll, 0.006, 3);
    const side = (k, y) => w / 2 + k * (w * 0.32 + 8 * wave(y + k * 300) + w * 0.12 * (y / h) ** 5);
    const g = ctx.createLinearGradient(w * 0.15, 0, w * 0.85, 0);
    [[0, 1.3], [0.2, 0.9], [1, 0.5]].forEach(([at, k]) => g.addColorStop(at, css(tone(bark, k))));
    P.shape(ctx, g, () => { ctx.moveTo(side(-1, 0), 0); for (let y = 20; y <= h; y += 20) ctx.lineTo(side(-1, y), y); for (let y = h; y >= 0; y -= 20) ctx.lineTo(side(1, y), y); });
    for (let i = 0; i < 160; i += 1) { const [x, y] = [w / 2 + roll.near(w * 0.29), roll() * h]; P.line(ctx, [[x, y], [x + roll.near(5), y + roll.of(20, 70)]], roll.of(1.5, 4), css(tone(bark, roll() < 0.6 ? 0.55 : 1.35), 0.5)); }
    for (let i = 0; i < 26; i += 1) P.leaves(ctx, side(1, i / 26 * h) - roll.of(-8, 34), i / 26 * h, roll.of(14, 26), { colour: [62, 82, 52], roll, dab: 8, many: 0.8 });
  }

  // --- the place ----------------------------------------------------------------
  const OWN = {
    tall: [330, 1120, 1110, tall, 3, true], foxgloves: [180, 130, 126, foxgloves, 2, false], toadstools: [84, 42, 39, toadstools, 3, false], fallen: [470, 150, 142, fallen, 1, false],
  };
  const TABLE = {
    glade: [["foxgloves", 0.3]], pines: [["pines", 1.1], ["spruce", 0.9], ["tall", 0.35], ["toadstools", 0.4]], birches: [["birches", 1.5], ["ferns", 0.6], ["toadstools", 0.5]], oaks: [["oak", 0.6], ["tall", 0.5], ["ferns", 0.5], ["stump", 0.15]],
    dell: [["ferns", 2.4], ["tall", 0.5], ["fallen", 0.16]], rocks: [["rocks", 1.2], ["pines", 0.4], ["ferns", 0.5]], beeches: [["tall", 1.5], ["bush", 0.2], ["toadstools", 0.4]], bloom: [["foxgloves", 1.7], ["bush", 0.6], ["birches", 0.3]],
  };
  const LANDMARK = { glade: "log", pines: "stump", birches: "log", oaks: "oak", dell: "fallen", rocks: "slab", beeches: "fallen", bloom: "stump" };
  const FLOORS = { glade: ["grass0", "grass1"], bloom: ["grass1"], pines: ["needles"], beeches: ["needles", "moss"], dell: ["moss"], rocks: ["moss", "grass0"], birches: ["grass0", "moss"], oaks: ["grass0", "moss"] };
  const BEHIND = { pines: "firs", rocks: "firs", birches: "young", bloom: "young", glade: "young", oaks: "leafy", dell: "leafy", beeches: "leafy" };

  //: The way through the wood, from its seed.
  function woodland(kit) {
    const T = P.travel(kit, { kinds: ["pines", "birches", "oaks", "dell", "rocks", "beeches", "bloom"], long: [1300, 2200], home: ["glade", 3] });
    const low = Object.fromEntries(Object.keys(LOOKS).map((kind) => [kind, P.wave(T.rolls("floor", kind.length + kind.charCodeAt(0)), 0.0016, 3)]));
    const rise = (kind, u) => P.inner(u, PIECE) * (kind === "brook" ? 26 * Math.exp(-(((u - 890) / 420) ** 2)) : 46 * low[kind](u));
    const step = PIECE - 160;
    //: One piece in every four has a brook in it.
    const wet = (i) => { const g = Math.floor(i / 4); return i - g * 4 === Math.floor(T.rolls("brooks", g)() * 4); };
    const floor = T.land("floor", { wide: PIECE, rise, kinds: Object.keys(LOOKS), pick: (roll, at, i) => (wet(i) ? "brook" : roll.pick(FLOORS[at.kind])) });
    const piece = (x) => floor.piece(Math.floor(x / step));
    const along = (one, x) => (one.flip ? PIECE - (x - one.x) : x - one.x);
    const high = (x) => FLOOR + floor.at(x);
    const crossing = (x) => { const one = piece(x); if (one.kind !== "brook") return 0; const u = along(one, x); return ease(BROOK[0] - 60, BROOK[0], u) * ease(BROOK[1] + 60, BROOK[1], u); };
    const damp = (x) => { const one = piece(x); return one.kind === "brook" && Math.abs(along(one, x) - 890) < 330; };
    const C = P.country(kit, T, { own: OWN, table: TABLE, high, scale: 1.3, deep: [14, 60], clear: (x, at, [w]) => !damp(x) && !damp(x - w / 2) && !damp(x + w / 2) && Math.abs(x - at.mid) > (at.kind === "glade" ? 560 : 330) });
    const marks = T.marks("mark", (roll, at) => {
      let x = at.mid + roll.near(100);
      while ([-300, 0, 300].some((d) => damp(x + d))) x += 120;
      const spot = (id, dx, acts, weight, more) => ({ id: `${id} ${at.i}`, x: x + dx, secs: [18, 46], acts, when: () => weight, ...more });
      const name = LANDMARK[at.kind];
      const main = C.thing(roll, name, x, 1, { flip: false, ...(name !== "oak" && { y: 24 }) });
      const catching = (dx, weight) => spot(`catch ${dx}`, dx, ["firefly"], weight, { secs: [9, 15], on: () => kit.place.S.catches() });
      main.spots = [catching(-330, 1.6)];
      if (name === "log") main.spots.push(spot("log", 0, ["rest", "daydream", "tea"], 1.6, { y: () => high(x) - 4, pose: "sit" }));
      else if (name === "slab") main.spots.push(spot("slab", 0, ["lie", "stars"], 1.4, { y: () => high(x) - 8 }));
      else main.spots.push(spot("by", main.name === "oak" ? 90 : 190, ["nap", "lounge", "read"], 1, { secs: [24, 60] }));
      if (at.kind !== "glade") return [main];
      const glass = { x: x + 170, name: "jar", jar: true, y: 0, s: 1, spots: [spot("jar", 96, ["crouch", "look"], 1.5, { face: 1 }), catching(430, 2), spot("lie", -230, ["lie", "stars"], 1.5), spot("dance", 330, ["dance", "stretch"], 0.7, { secs: [10, 18] })] };
      return [main, glass];
    });
    const rests = T.row("rests", { step: 800, reach: 0, make: (roll, x, at, i) => [{ x: x + 400, spots: [{ id: `rest ${i}`, x: x + roll.of(80, 720), ...roll.pick([{ secs: [12, 28], acts: ["look", "stretch"], when: () => 0.8 }, { secs: [9, 15], acts: ["firefly"], when: () => 1.2, on: () => kit.place.S.catches() }, { secs: [10, 20], acts: ["crouch", "look"], when: () => 0.7 }]) }] }] });
    const trunks = T.row("trunks", { far: 1.42, step: 2300, reach: 300, make: (roll, x, at) => [at.kind !== "glade" && at.kind !== "bloom" && roll() < 0.62 && { x: x + roll() * 1800, pic: `near${roll() < 0.5 ? 0 : 1}`, w: roll.of(120, 190), flip: roll() < 0.5 }] });
    return {
      T, C, floor, rise, high, crossing, marks, rests, trunks,
      hills: T.land("hills", { far: SHARE.hills, wide: 2000, kinds: ["hills"] }),
      wood: T.land("wood", { far: SHARE.wood, wide: WOOD, kinds: ["wood firs", "wood leafy", "wood young"], pick: (roll, at) => roll() < 0.8 && `wood ${BEHIND[at.kind]}` }),
      mid: T.land("mid", { far: SHARE.mid, wide: MID, kinds: ["mid firs", "mid leafy", "mid open"], pick: (roll, at) => (at.kind === "glade" || at.kind === "bloom" ? "mid open" : `mid ${{ firs: "firs", leafy: "leafy", young: "leafy" }[BEHIND[at.kind]]}`) }),
      fore: T.land("fore", { far: 1.28, wide: 1700, kinds: ["fore0", "fore1"] }),
    };
  }

  function pictures(kit, way) {
    const fore = [1700, 200, (c, r, w, h) => { P.blades(c, w, () => h, { colour: [54, 72, 48], roll: r, tall: 165, many: 1.05, lean: 0.3, wide: 2.9, heads: 0.06, head: P.seeds }); P.feather(c, w, h); }, { front: true }];
    return [
      L.moonly(kit), ["hills", 2000, 220, hills, { share: 0.7 }],
      ...["firs", "leafy", "young"].map((kind) => [`wood ${kind}`, WOOD, 500, wood(kind), { share: 0.8 }]), ...["firs", "leafy", "open"].map((kind) => [`mid ${kind}`, MID, 640, slope(kind), { share: 0.9 }]),
      ...Object.keys(LOOKS).map((kind) => [kind, PIECE, 300, ground(kind, (x) => way.rise(kind, x))]), ["plank", 300, 80, plank],
      ...way.C.pictures(["log", "stump", "slab", "oak"]), ["jar", 44, 60, jar, { share: 1.5 }], ["hedgehog", 62, 32, hedgehog, { share: 1.4 }], ["deer", 90, 80, (c) => { c.translate(4, 12); P.deer(c); }, { share: 1.6 }],
      ["fore0", ...fore], ["fore1", ...fore], ["near0", 200, 1060, near, { front: true, share: 0.7 }], ["near1", 200, 1060, near, { front: true, share: 0.7 }],
    ];
  }

  screensaverPlaces.meadow = (kit) => {
    const { roll, cells } = kit;
    const way = woodland(kit);
    const { T } = way;
    //: The companion's jar: each light it catches goes in, and at five the lid comes off.
    const S = {
      caught: 1, freed: -99, stars: L.stars(kit, 380, { line: 560 }), meteors: L.meteors(kit, { gap: [24, 90], line: 400, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      mist: L.mist(kit, 5, { y: [660, 760], tall: 90, far: SHARE.mid }), bats: L.flock(kit, { n: 3, gap: [60, 170], size: 13, tint: [0.05, 0.05, 0.08] }),
      far: L.fireflies(kit, 46, { x: [0, 1900], y: [600, 800], tint: [0.8, 1, 0.4], wrap: true }), near: L.fireflies(kit, 30, { x: [0, 1900], y: [720, 930], tint: [0.86, 1, 0.42], wrap: true }),
      owl: T.passer({ far: 0.6, gap: [90, 300], speed: [120, 190], room: 100, start: () => ({ y: roll.of(300, 430) }) }), hedgehog: T.passer({ gap: [60, 240], speed: [26, 34], room: 60 }), deer: T.passer({ far: SHARE.mid, gap: [40, 200], speed: [9, 14], room: 70 }),
      catches() { S.caught += 1; if (S.caught > 5) Object.assign(S, { caught: 0, freed: kit.t }); },
    };
    const glow = () => Math.min(1, S.caught / 5) * (0.8 + 0.2 * Math.sin(kit.t * 1.9) * Math.sin(kit.t * 0.7));
    const jars = () => way.marks.near(kit.cam.x - 400, kit.cam.x + kit.size[0] + 400).filter((one) => one.jar);
    const place = {
      endless: true, line: LINE, S, world: { sky: ["clear", "fair", "mist"], hour: "night", moonlit: 1.5 },
      start: () => ({ x: way.marks.near(-900, 4000).find((one) => one.jar).x - roll.of(90, 330) }),
      ground: (x) => ({ y: P.mix(way.high(x) + 34, way.high(x) + 30, way.crossing(x)), size: 0.96 }),
      lamps: ({ cam }) => jars().slice(0, 2).map((one) => ({ x: one.x - cam.x, y: 800, reach: 330, power: glow(), colour: [0.86, 1.05, 0.36] })),
      lightOn: (guest) => { const by = Math.max(0, ...jars().map((one) => 1 - Math.abs(guest.x - one.x) / 380)) ** 1.4 * glow(); return [0.44, 0.5, 0.6].map((v, i) => v + by * [0.4, 0.5, 0.14][i]); },
      paint: () => pictures(kit, way),
      frame: (k, t) => { behind(k, t); floor(k, t); },
      fore(k) {
        const { front: stage, pictures: pic, world } = k;
        way.trunks.each((one, sx) => stage.layer(pic[one.pic], box(one.flip, sx - one.w / 2, -30, one.w, 1060), { dim: 0.42, rim: 0.7 }));
        way.fore.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 850, 1700, 200), { sway: [8 + world.gust * 20, 0.008, 1.1, 1.6], dim: 0.5, rim: 0.4 }));
      },
    };
    function behind(k, t) {
      const { back: stage, pictures: pic, sheet, world } = k;
      stage.held("wood", k.cam.x, () => {
        stage.sky(world.sky, LINE, true);
        S.stars(stage, world.stars * 1.3);
        L.moon(k, stage, world.night + 0.35);
        way.hills.each((one, sx) => stage.layer(pic.hills, box(one.flip, sx, 440, 2000, 220), { fog: [0.5, 0.2, 1], rim: 0.3 }));
        way.wood.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 332, WOOD, 500), { fog: [0.3, 0.3, 1.5], rim: 0.4 }));
        way.mid.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 226, MID, 640), { fog: [0.12, 0.16, 1.5], rim: 0.6 }));
      }, k.run.quiet ? 1 : 3);
      S.meteors(stage);
      S.bats(stage);
      S.owl.draw((x, one, age) => stage.sprite(sheet, cells[Math.sin(t * 4) > 0 ? "bird0" : "bird1"], x, one.y - Math.sin(age * 0.2) * 60, 54 * one.way, 54, 0, [0.1, 0.1, 0.14], 0.9));
      S.deer.draw((x, one, age) => stage.layer(pic.deer, box(one.way < 0, x - 34, 716 + Math.abs(Math.sin(age * 2.4)) * 1.5, 68, 60), { fog: [0.12, 0, 1], season: false }));
      S.mist(stage, 0.3 + world.mist * 0.6);
      S.far.draw(stage, 0.8, sheet, SHARE.mid);
    }
    function floor(k, t) {
      const { back: stage, pictures: pic, sheet } = k;
      const stood = [];
      const stand = (one, sx) => way.C.stand(stage, k, one, sx);
      way.C.row.each((one, sx) => (one.behind ? stand(one, sx) : stood.push([one, sx])));
      way.marks.each((one, sx) => (one.behind ? stand(one, sx) : stood.push([one, sx])));
      way.floor.each((one, sx) => {
        stage.layer(pic[one.kind], box(one.flip, sx, 700, PIECE, 300), { rim: 0.7 });
        if (one.kind === "brook") crossed(k, t, one, sx);
      });
      for (const [one, sx] of stood) if (!one.jar) stand(one, sx);
      S.hedgehog.draw((x, one) => stage.layer(pic.hedgehog, box(one.way < 0, x - 28, way.high(x + k.cam.x) + 16 + Math.abs(Math.sin(t * 6)) * 1.5, 57, 30), { season: false }));
      for (const [one, sx] of stood) if (one.jar) lit(stage, k, t, sx, way.high(one.x) - 16);
      S.near.draw(stage, 0.8);
      k.guest?.shadow(stage);
    }
    //: The light that runs down a brook, and the plank over it.
    function crossed(k, t, one, sx) {
      const { back: stage, sheet, world } = k;
      const y0 = way.high(one.x + 890) - 2;
      const at = (u) => sx + (one.flip ? PIECE - u : u);
      for (let i = 0; i < 16; i += 1) {
        const u = (t * 0.05 * (1 + (i % 3) * 0.2) + i * 0.618) % 1;
        const [x, half] = bed(u);
        stage.sprite(sheet, cells.glow, at(x + Math.sin(i * 2.4 + u * 5) * half * 0.6), y0 + (1000 - y0) * u, 16 + 60 * u, 3 + 5 * u, 0, world.lit([1.3, 1.36, 1.5]), 0.5 * Math.sin(u * Math.PI), 0.6);
      }
      stage.layer(k.pictures.plank, box(one.flip, at(890) - 150, way.high(one.x + 890) - 36, 300, 80), { rim: 0.8 });
    }
    function lit(stage, k, t, x, y) {
      stage.layer(k.pictures.jar, [x - 21, y - 16, 42, 58], { rim: 0.8, season: false });
      for (let i = 0; i < S.caught; i += 1) stage.sprite(k.sheet, cells.glow, x + Math.sin(t * 0.9 + i * 2.4) * 10, y + 18 + Math.cos(t * 1.1 + i * 1.7) * 13, 16, 16, 0, [0.86, 1, 0.44], 0.65 + 0.35 * Math.sin(t * 2.1 + i * 2), 1);
      stage.sprite(k.sheet, cells.glow, x, y + 14, 260, 220, 0, [0.62, 0.8, 0.24], 0.5 * glow(), 1);
      //: The lid off: five lights up and away, each its own road.
      const since = t - S.freed;
      if (since < 14) for (let i = 0; i < 5; i += 1) stage.sprite(k.sheet, cells.glow, x + Math.sin(since * (0.5 + i * 0.13) + i) * since * 16, y - since * (22 + i * 7), 20, 20, 0, [0.86, 1, 0.44], (1 - since / 14) * (0.6 + 0.4 * Math.sin(t * 5 + i)), 1);
    }
    return T.spots(place, (from, to) => [...way.marks.near(from - 500, to + 500), ...way.rests.near(from, to)].flatMap((one) => one.spots || []).filter((one) => one.x > from && one.x < to));
  };
})();
