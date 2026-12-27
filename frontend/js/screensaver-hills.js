// screensaver-hills.js: Dusk hills (owner, 2026-12-22; the road that goes on, 2026-12-23, L-general-5600): over the downs
// after the sun has gone, past hay and sheep and orchards, with the farms of the valley putting their lamps on, and a dry
// stone wall to sit on, a lantern on it, every little while.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, ease } = P;

  const FLOOR = 838; // where the crest of the near hill runs, before it rises or falls
  const [PIECE, SLOPE, VALLEY] = [1800, 1700, 2000]; // one painted piece of each
  const LOW = { downs: 0.1, valley: 0.22, slope: 0.5 };
  //: A field that lies along a hill: its own green or gold, furrows down it, and a hedge about it.
  function field(ctx, roll, x, y, wide, deep, colour) {
    const skew = roll.near(wide * 0.2);
    const edge = [[x, y + roll.near(4)], [x + wide, y + roll.near(5)], [x + wide + skew, y + deep], [x + skew * 0.7 - wide * 0.05, y + deep + roll.near(5)]];
    P.shape(ctx, css(colour, 0.7), () => { ctx.moveTo(...edge[0]); for (const p of edge.slice(1)) ctx.lineTo(...p); });
    for (let i = 1; i < 9; i += 1) P.line(ctx, [[x + wide * i / 9, y], [x + wide * i / 9 + skew, y + deep]], 1, css(P.tone(colour, 0.8), 0.5));
    for (const [a, b] of [[0, 1], [1, 2]]) { const n = 26; for (let i = 0; i < n; i += 1) P.disc(ctx, P.mix(edge[a][0], edge[b][0], i / n), P.mix(edge[a][1], edge[b][1], i / n) - 1, roll.of(1.4, 4), css(P.tone([58, 68, 50], roll.of(0.8, 1.2)))); }
  }
  const FIELDS = [[132, 134, 78], [156, 142, 84], [104, 118, 76], [120, 104, 78], [138, 122, 74]];
  function downs(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0019, 4);
    const top = (x) => h - 70 - 120 * P.inner(x, w, 160, 600) * (0.55 + 0.45 * line(x));
    P.land(ctx, w, h, top, { colour: [104, 108, 110], roll, strokes: 1.4 });
    for (let i = 0; i < 26; i += 1) { const x = roll.of(180, w - 320); field(ctx, roll, x, top(x + 50) + roll.of(14, 70), roll.of(60, 150), roll.of(10, 24), P.mix(roll.pick(FIELDS), [104, 108, 110], 0.55)); }
    for (let i = 0; i < 5; i += 1) { const x = roll.of(180, w - 420); ctx.save(); ctx.translate(x, 0); P.wood(ctx, roll.of(90, 260), (u) => top(x + u), { colour: [74, 84, 86], roll, tall: 18, gap: 5 }); ctx.restore(); }
    P.feather(ctx, w, h);
  }
  //: The farm country: fields, lanes, and houses whose lamps come on (`farms`, the same list the lights are drawn from).
  const valley = (farms, high) => function* (ctx, roll, w, h) {
    P.land(ctx, w, h, high, { colour: [98, 104, 78], roll, strokes: 1.6 });
    for (let i = 0; i < 40; i += 1) { const x = roll.of(170, w - 420); field(ctx, roll, x, high(x + 80) + roll.of(16, 130), roll.of(90, 240), roll.of(16, 40), roll.pick(FIELDS)); }
    for (let i = 0; i < 46; i += 1) {
      const x = roll.of(170, w - 170);
      if (i % 10 === 0) yield;
      P.broadleaf(ctx, x, high(x) + roll.of(8, 110), roll.of(18, 40), { colour: [72, 84, 56], roll, many: 0.5 });
    }
    yield;
    for (const { x, y, s } of farms) {
      for (const [dx, k] of [[s * 2.3, 0.8], [0, 1]]) {
        P.shape(ctx, css([126, 112, 104]), () => ctx.rect(x + dx - s * k, y - s * 0.9 * k, s * 2 * k, s * 0.95 * k));
        P.shape(ctx, css([74, 62, 64]), () => { ctx.moveTo(x + dx - s * 1.25 * k, y - s * 0.85 * k); ctx.lineTo(x + dx - s * 0.7 * k, y - s * 1.6 * k); ctx.lineTo(x + dx + s * 0.7 * k, y - s * 1.6 * k); ctx.lineTo(x + dx + s * 1.25 * k, y - s * 0.85 * k); });
      }
      P.broadleaf(ctx, x - s * 2.2, y + 2, s * 3, { colour: [66, 78, 54], roll, many: 0.6 });
    }
    P.feather(ctx, w, h);
  };
  //: The next hill over: hedges, trees that stand alone or in a row, and its own shape.
  const slope = (kind) => function* (ctx, roll, w, h) {
    const line = P.wave(roll, 0.0015, 3);
    const top = (x) => h - 110 - P.inner(x, w) * (16 + 60 * line(x));
    const n = { trees: 13, open: 4 }[kind];
    for (let i = 0; i < n; i += 1) {
      const x = roll.of(200, w - 200);
      yield;
      if (roll() < 0.76) P.broadleaf(ctx, x, top(x) + 8, roll.of(110, 230), { roll, colour: [80, 88, 54], many: 0.8, lean: 0.06 });
      else P.pine(ctx, x, top(x) + 8, roll.of(140, 240), { roll, colour: [62, 78, 60] });
    }
    P.land(ctx, w, h, top, { colour: [100, 104, 66], roll, strokes: 1.6 });
    for (let k = 0; k < (kind === "open" ? 3 : 1); k += 1) for (let x = 170; x < w - 170; x += 7) P.disc(ctx, x, top(x) + 34 + k * 34 + 14 * Math.sin(x * 0.005 + k), roll.of(4, 11), css(P.tone([66, 76, 48], roll.of(0.8, 1.25))));
    P.feather(ctx, w, h);
  };
  const HILLS = { grass: { colour: [112, 116, 78], tall: 32, heads: 0.05 }, stubble: { colour: [150, 130, 82], tall: 15, heads: 0 }, heath: { colour: [112, 104, 78], tall: 24, heads: 0.16 } };
  const hill = (kind, rise) => function* (ctx, roll, w, h) {
    const { colour, tall, heads } = HILLS[kind];
    const top = (x) => FLOOR - 700 + rise(x);
    P.land(ctx, w, h, top, { colour, foot: P.tone(colour, 0.5), roll, strokes: 2 });
    yield;
    P.blades(ctx, w, (x) => top(x) + 3, { colour, roll, tall: tall * 0.62, many: 1.8 });
    yield;
    P.blades(ctx, w, (x) => top(x) + roll.of(24, 130), { colour: P.tone(colour, 0.92), roll, tall, many: 2.2, heads, head: P.bloom(kind === "heath" ? [[176, 122, 168], [150, 104, 150]] : [[226, 222, 206], [196, 176, 190], [226, 196, 140]], 3) });
    P.feather(ctx, w, h);
  };
  function wall(ctx, roll, w, h) {
    //: Dry stone: flat blocks in courses, dark in the joints, a row of slabs set on edge along the top.
    const course = 13;
    const foot = h - 12;
    P.shape(ctx, css([46, 42, 42]), () => { ctx.moveTo(4, h - 4); ctx.lineTo(8, foot - 36); ctx.lineTo(w - 8, foot - 36); ctx.lineTo(w - 4, h - 4); });
    const block = (x, wide, low, tall) => {
      const [y, up] = [foot - low, () => roll.near(1.3)];
      const c = P.tone(roll.pick([[138, 130, 122], [124, 120, 118], [150, 138, 122], [116, 108, 104]]), roll.of(0.86, 1.12));
      const g = ctx.createLinearGradient(0, y - tall, 0, y);
      [[0, 1.28], [0.3, 1], [1, 0.62]].forEach(([at, k]) => g.addColorStop(at, css(P.tone(c, k))));
      P.shape(ctx, g, () => { ctx.moveTo(x + 1, y - 0.6); ctx.lineTo(x + 1.6 + up(), y - tall + 1 + up() * 0.5); ctx.lineTo(x + wide * 0.5, y - tall + up() * 0.6); ctx.lineTo(x + wide - 1.6 + up(), y - tall + 1 + up() * 0.5); ctx.lineTo(x + wide - 1, y - 0.6); });
      for (let i = 0; i < wide / 5; i += 1) P.disc(ctx, x + roll.of(4, wide - 4), y - roll.of(3, tall - 3), roll.of(0.6, 2), css(roll() < 0.4 ? [156, 160, 110] : P.tone(c, 0.7), 0.4));
    };
    for (let row = 0; row < 3; row += 1) for (let x = row * 2 + (row % 2) * 7; x < w - 14;) { const wide = Math.min(roll.of(24, 58), w - row * 2 - x); block(x, wide, row * course - 6, course); x += wide; }
    for (let x = 6; x < w - 16;) { const wide = roll.of(10, 17); block(x, wide, 3 * course - 6, roll.of(10, 15)); x += wide; }
  }
  function lantern(ctx) {
    ctx.fillStyle = css([52, 44, 40]);
    ctx.fillRect(8, 16, 24, 4);
    ctx.fillRect(8, 48, 24, 5);
    for (const x of [9, 19, 29]) ctx.fillRect(x, 18, 2, 32);
    P.line(ctx, [[11, 16], [14, 5], [26, 5], [29, 16]], 2, css([52, 44, 40]));
    P.shape(ctx, css([255, 214, 138]), () => { ctx.moveTo(20, 24); ctx.quadraticCurveTo(29, 40, 20, 47); ctx.quadraticCurveTo(11, 40, 20, 24); });
  }
  function bales(ctx, roll, w, h) {
    const straw = [186, 152, 88];
    for (const x of [58, 176]) {
      const r = 46;
      P.shape(ctx, css(P.tone(straw, 0.72)), () => { ctx.ellipse(x + 34, h - 8 - r, r * 0.6, r, 0, 0, P.TAU); });
      P.shape(ctx, css(P.tone(straw, 0.86)), () => ctx.rect(x, h - 8 - r * 2, 34, r * 2));
      P.shape(ctx, css(straw), () => { ctx.ellipse(x, h - 8 - r, r * 0.62, r, 0, 0, P.TAU); });
      for (let k = 1; k < 6; k += 1) { ctx.beginPath(); ctx.ellipse(x, h - 8 - r, r * 0.62 * k / 6, r * k / 6, 0, 0, P.TAU); ctx.lineWidth = 1.6; ctx.strokeStyle = css(P.tone(straw, 0.68), 0.7); ctx.stroke(); }
      for (let i = 0; i < 120; i += 1) { const a = roll() * P.TAU; const d = r * roll.of(0.7, 1.04); P.line(ctx, [[x + Math.cos(a) * d * 0.62, h - 8 - r + Math.sin(a) * d], [x + Math.cos(a + 0.2) * d * 0.62, h - 8 - r + Math.sin(a + 0.2) * d]], 1, css(P.tone(straw, roll.of(0.7, 1.3)), 0.7)); }
    }
  }
  function sheep(ctx, roll, w, h) {
    for (const [x, s, way] of [[56, 1, 1], [150, 0.9, -1], [226, 0.7, 1]]) {
      const y = h - 6;
      for (const dx of [-17, -9, 10, 17]) P.line(ctx, [[x + dx * s, y - 18 * s], [x + dx * s, y]], 4 * s, css([58, 50, 48]));
      for (let i = 0; i < 46; i += 1) { const a = roll() * P.TAU; const d = roll() ** 0.6; P.disc(ctx, x + Math.cos(a) * 25 * s * d, y - 28 * s + Math.sin(a) * 14 * s * d, roll.of(4, 7.5) * s, css(P.tone([216, 208, 192], roll.of(0.84, 1.08) - Math.sin(a) * d * 0.14))); }
      P.disc(ctx, x + way * 31 * s, y - 31 * s, 8.5 * s, css([66, 56, 54]), 6 * s, way * 0.6);
      P.line(ctx, [[x + way * 25 * s, y - 36 * s], [x + way * 20 * s, y - 33 * s]], 3.4 * s, css([66, 56, 54]));
    }
  }
  function balloon(ctx, roll) {
    for (let i = 0; i < 6; i += 1) { ctx.fillStyle = css(roll.pick([[196, 96, 70], [222, 170, 96]])); ctx.beginPath(); ctx.ellipse(30, 28, 27 - i * 5, 27, 0, 0, P.TAU); ctx.fill(); }
    for (const [a, b] of [[14, 24], [46, 36]]) P.line(ctx, [[a, 50], [b, 66]], 1, css([120, 90, 70]));
    ctx.fillStyle = css([110, 76, 52]);
    ctx.fillRect(24, 66, 12, 8);
  }
  const OWN = { drystone: [500, 74, 62, wall, 2, false], bales: [260, 110, 102, bales, 1, false], sheep: [270, 70, 64, sheep, 2, false] };
  const TABLE = {
    wall: [["bush", 0.3]], pasture: [["sheep", 0.7], ["fence", 0.5], ["oak", 0.14]], hay: [["bales", 1.1], ["bush", 0.2]], copse: [["birches", 0.9], ["oak", 0.5], ["ferns", 0.7]],
    heath: [["bush", 0.8], ["rocks", 0.5], ["pines", 0.14]], lane: [["drystone", 0.6], ["oak", 0.24], ["bush", 0.4]], orchard: [["apple", 1.7]],
  };
  OWN.apple = [250, 250, 242, (ctx, roll, w, h) => { P.broadleaf(ctx, w / 2, h - 8, h * 0.9, { roll, colour: [104, 116, 62], many: 1, lean: roll.near(0.08) }); for (let i = 0; i < 34; i += 1) { const a = roll() * P.TAU; const d = roll() ** 0.5 * w * 0.33; P.disc(ctx, w / 2 + Math.cos(a) * d, h * 0.36 + Math.sin(a) * d * 0.7, 3.6, css(roll.pick([[206, 84, 62], [214, 150, 78]]))); } }, 2, true];
  const LANDMARK = { pasture: "bench", hay: "bales", copse: "log", heath: "cairn", lane: "post", orchard: "stump" };
  const FLOORS = { hay: "stubble", heath: "heath" };

  //: The hill road, from its seed.
  function road(kit) {
    const T = P.travel(kit, { kinds: ["pasture", "hay", "copse", "heath", "lane", "orchard"], long: [1300, 2100], home: ["wall", 3] });
    const low = Object.fromEntries(Object.keys(HILLS).map((kind) => [kind, P.wave(T.rolls(kind), 0.0011, 3)]));
    const rise = (kind, u) => P.inner(u, PIECE) * 42 * low[kind](u);
    const floor = T.land("floor", { wide: PIECE, rise, kinds: Object.keys(HILLS), pick: (roll, at) => FLOORS[at.kind] || "grass" });
    const high = (x) => FLOOR + floor.at(x);
    const C = P.country(kit, T, { own: OWN, table: TABLE, high, scale: 1.05, clear: (x, at) => Math.abs(x - at.mid) > (at.kind === "wall" ? 620 : 380) });
    const marks = T.marks("mark", (roll, at) => {
      const x = at.mid + roll.near(100);
      const spot = (id, dx, acts, weight, more) => ({ id: `${id} ${at.i}`, x: x + dx, secs: [20, 56], acts, when: () => weight, ...more });
      if (at.kind !== "wall") {
        const name = LANDMARK[at.kind];
        const sits = { bench: -16, log: -2 }[name];
        return [{ ...C.thing(roll, name, x, 1, { flip: false, y: 26 }), spots: [sits !== undefined ? spot("sit", 0, ["tea", "daydream", "rest"], 1.4, { y: () => high(x) + sits, pose: "sit" }) : spot("by", -170, ["look", "sketch", "stretch"], 1.1, { face: 1 })] }];
      }
      const side = roll() < 0.5 ? 1 : -1;
      const own = C.thing(roll, "drystone", x, 1, { y: 14, flip: false });
      own.lamp = x + roll.near(130);
      own.spots = [spot("wall", (own.lamp - x) - 120, ["dangle", "tea", "daydream"], 2, { y: () => high(x - 120) - 30, pose: "sit" }), spot("far", (own.lamp - x) + 90, ["look", "sketch"], 1.2, { y: () => high(x) - 30, pose: "sit" }), spot("lights", side * -420, ["firefly", "look"], 0.8, { secs: [12, 24] }), spot("dance", side * -350, ["dance", "juggle"], 0.7, { secs: [10, 18] })];
      return [own, roll() < 0.8 && { ...C.thing(roll, "oak", x + side * roll.of(640, 760), roll.of(0.85, 1)), spots: [spot("tree", side * 610, ["lounge", "read", "nap"], 1)] }];
    });
    const rests = T.row("rests", { step: 800, reach: 0, make: (roll, x, at, i) => [{ x: x + 400, spots: [{ id: `rest ${i}`, x: x + roll.of(80, 720), ...roll.pick([{ secs: [14, 30], acts: ["look", "stretch"], when: () => 1 }, { secs: [30, 70], acts: ["lie", "stars"], when: () => 1.2 }]) }] }] });
    const country = [0, 1, 2].map((i) => {
      const roll = T.rolls("farms", i);
      const line = P.wave(T.rolls("valley", i), 0.0021, 3);
      const top = (x) => 70 - 34 * P.inner(x, VALLEY) * line(x);
      return { top, farms: L.list([7, 12, 9][i], () => { const x = roll.of(260, VALLEY - 260); return { x, y: top(x) + roll.of(24, 120), s: roll.of(8, 14), p: roll() * 900, on: roll.of(140, 420) }; }).sort((a, b) => a.y - b.y) };
    });
    return {
      T, C, floor, rise, high, marks, rests, country,
      downs: T.land("downs", { far: LOW.downs, wide: 1900, kinds: ["downs0", "downs1"] }),
      valley: T.land("valley", { far: LOW.valley, wide: VALLEY, kinds: ["valley0", "valley1", "valley2"], pick: (roll, at, i) => `valley${((i + Math.floor(T.rolls("valleys").of(0, 3))) % 3 + 3) % 3}` }),
      slope: T.land("slope", { far: LOW.slope, wide: SLOPE, kinds: ["slope trees", "slope open"], pick: (roll, at) => (at.kind === "copse" || at.kind === "orchard" ? "slope trees" : at.kind === "heath" ? "slope open" : "") }),
      fore: T.land("fore", { far: 1.28, wide: 1700, kinds: ["fore0", "fore1"] }),
    };
  }

  screensaverPlaces.dusk = (kit) => {
    const { roll, cells } = kit;
    const way = road(kit);
    const { T } = way;
    const lamp = () => 0.92 + 0.08 * Math.sin(kit.t * 7) * Math.sin(kit.t * 2.3);
    const lamps = (from = kit.cam.x - 460, to = kit.cam.x + kit.size[0] + 460) => way.marks.near(from, to).filter((one) => one.lamp).map((one) => one.lamp);
    const S = {
      stars: L.stars(kit, 220, { line: 480 }), meteors: L.meteors(kit, { gap: [30, 120], line: 380, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      bats: L.flock(kit, { n: 5, gap: [40, 120], size: 14, tint: [0.05, 0.05, 0.08] }), skein: L.flock(kit, { n: 11, skein: true, size: 19, high: [120, 260], gap: [60, 240] }),
      flies: L.fireflies(kit, 14, { x: [0, 1900], y: [790, 900], wrap: true }), mist: L.mist(kit, 5, { y: [660, 740], tall: 70, far: LOW.slope }),
      balloon: T.passer({ far: 0.05, gap: [90, 420], speed: [7, 12], room: 80, start: () => ({ y: roll.of(170, 300) }) }), train: T.passer({ far: LOW.valley, gap: [50, 200], speed: [30, 46], room: 160, start: () => ({ cars: 5 + Math.floor(roll() * 4) }) }),
    };
    const fore = [1700, 190, (c, r, w, h) => { P.blades(c, w, () => h, { colour: [72, 78, 56], roll: r, tall: 160, many: 1.1, lean: 0.3, wide: 2.9, heads: 0.06, head: P.seeds }); P.feather(c, w, h); }, { front: true }];
    const place = {
      endless: true, line: 560, S, world: { sky: ["clear", "fair"], hour: "dusk" },
      start: () => ({ x: way.marks.near(-900, 4000).find((one) => one.lamp).lamp - roll.of(280, 480) }),
      ground: (x) => ({ y: way.high(x) + 30, size: 0.94 }),
      lamps: ({ cam }) => lamps().slice(0, 2).map((x) => ({ x: x - cam.x, y: 752, reach: 420, power: lamp(), colour: [1.5, 0.86, 0.38] })),
      lightOn: (guest) => { const by = Math.max(0, ...lamps(guest.x - 460, guest.x + 460).map((x) => 1 - Math.abs(guest.x - x) / 460)) ** 1.4 * lamp(); return [0.5, 0.5, 0.62].map((v, i) => v + by * [0.62, 0.36, 0.14][i]); },
      paint: () => [
        L.moonly(kit), ...[0, 1].map((i) => [`downs${i}`, 1900, 240, downs, { share: 0.7 }]), ...way.country.map(({ farms, top }, i) => [`valley${i}`, VALLEY, 270, valley(farms, top), { share: 0.9 }]),
        ["slope trees", SLOPE, 400, slope("trees"), { share: 0.9 }], ["slope open", SLOPE, 400, slope("open"), { share: 0.9 }], ...Object.keys(HILLS).map((kind) => [kind, PIECE, 300, hill(kind, (x) => way.rise(kind, x))]),
        ["lantern", 40, 56, lantern, { share: 1.4 }], ["fore0", ...fore], ["fore1", ...fore], ["balloon", 60, 76, balloon], ...way.C.pictures(["bench", "bales", "log", "cairn", "post", "stump", "drystone", "oak"]),
      ],
      frame(k, t) {
        const { back: stage } = k;
        stage.held("dusk", k.cam.x, () => distance(stage, k, t), k.run.quiet ? 1 : 5);
        S.meteors(stage);
        S.skein(stage);
        S.balloon.draw((x, one) => { stage.layer(k.pictures.balloon, [x - 27, one.y + Math.sin(t * 0.13) * 14, 54, 68], { fog: [0.2, 0, 1], season: false }); if (Math.sin(t * 0.7) > 0.55) stage.sprite(k.sheet, cells.glow, x, one.y + 40, 60, 70, 0, [1, 0.7, 0.36], 0.5, 1); });
        S.bats(stage);
        S.mist(stage, 0.3);
        hillside(stage, k);
      },
      fore: (k) => way.fore.each((one, sx) => k.front.layer(k.pictures[one.kind], P.box(one.flip, sx, 858, 1700, 190), { sway: [8 + k.world.gust * 20, 0.008, 1.1, 1.6], dim: 0.5, rim: 0.4 })),
    };
    //: The sky, the valley and the next hill.
    function distance(stage, k, t) {
      const { pictures: pic, sheet, size, world } = k;
      stage.sky(world.sky, 560, true);
      S.stars(stage, world.stars);
      //: The last of the light, lower and redder as the evening goes; it never quite goes out.
      const left = 0.72 + 0.28 * Math.sin(t * 0.008 + 1);
      stage.sprite(sheet, cells.glow, size[0] * 0.44, 590, 2700, 420, 0, [1, 0.42, 0.2], 0.42 * left, 1);
      stage.sprite(sheet, cells.glow, size[0] * 0.44, 596, 1700, 170, 0, [1, 0.62, 0.34], 0.34 * left, 1);
      L.moon(k, stage, world.night + 0.35);
      way.downs.each((one, sx) => stage.layer(pic[one.kind], P.box(one.flip, sx, 470, 1900, 240), { fog: [0.42, 0.3, 1.2], rim: 0.6 }));
      way.valley.each((one, sx) => {
        stage.layer(pic[one.kind], P.box(one.flip, sx, 590, VALLEY, 270), { fog: [0.2, 0.3, 1.4], rim: 0.5 });
        for (const farm of way.country[+one.kind.slice(6)].farms) {
          const on = ease(-0.1, 0.05, Math.sin((t + farm.p) / farm.on * 6)) * (0.9 + 0.1 * Math.sin(t * 1.7 + farm.p));
          const [x, y] = [sx + (one.flip ? VALLEY - farm.x : farm.x), 590 + farm.y - farm.s * 0.4];
          if (x < -40 || x > size[0] + 40) continue;
          stage.sprite(sheet, cells.glow, x, y, 44, 32, 0, [1, 0.62, 0.28], 0.6 * on, 1);
          stage.sprite(sheet, cells.disc, x, y, 4.4, 4.4, 0, [1, 0.86, 0.56], on, 0.6);
        }
      });
      S.train.draw((x, one) => { for (let i = 0; i < one.cars; i += 1) stage.sprite(sheet, cells.disc, x - i * 15 * one.way, 706 + Math.sin((x + k.cam.x * LOW.valley - i * 15 * one.way) * 0.006) * 9, 8, 3.4, 0, [1, 0.84, 0.52], 0.85, 0.7); });
      way.slope.each((one, sx) => stage.layer(pic[one.kind], P.box(one.flip, sx, 474, SLOPE, 400), { fog: [0.06, 0.2, 1.6], rim: 0.8 }));
    }
    //: The hill underfoot and all that stands on it.
    function hillside(stage, k) {
      const { pictures: pic, sheet } = k;
      const all = [];
      for (const row of [way.C.row, way.marks]) row.each((one, sx) => all.push([one, sx]));
      for (const [one, sx] of all) if (one.behind) way.C.stand(stage, k, one, sx);
      way.floor.each((one, sx) => stage.layer(pic[one.kind], P.box(one.flip, sx, 700, PIECE, 300), { rim: 0.8 }));
      for (const [one, sx] of all) if (!one.behind) way.C.stand(stage, k, one, sx);
      for (const x of lamps()) {
        const [sx, y] = [x - k.cam.x, way.high(way.marks.near(x - 200, x + 200).find((one) => one.lamp === x).x) - 37];
        stage.layer(pic.lantern, [sx - 18, y - 50, 36, 50], { own: 0.85, season: false });
        stage.sprite(sheet, cells.glow, sx, y - 22, 330, 300, 0, [1, 0.64, 0.28], 0.55 * lamp(), 1);
      }
      S.flies.draw(stage, 0.7);
      k.guest?.shadow(stage);
    }
    return T.spots(place, (from, to) => [...way.marks.near(from - 700, to + 700), ...way.rests.near(from, to)].flatMap((one) => one.spots || []).filter((one) => one.x > from && one.x < to));
  };
})();
