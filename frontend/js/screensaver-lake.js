// screensaver-lake.js: Lake (L-general-4650). It is meant to feel like the last quiet place on a long walk: a jetty, still
// water that gives everything back, hills going blue one behind another. The companion has the bank to itself.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const WIDE = 2900;
  const LINE = 545; // the far shore's waterline
  const DECK = [1130, 1880, 772]; // the jetty: from, to, its height
  const TREE = 470;

  const bankAt = (x) => {
    const left = 802 + Math.sin(x * 0.006) * 9 + Math.sin(x * 0.017 + 1) * 4;
    const away = ease(1080, 1420, x) * 270;
    const back = ease(2280, 2760, x) * 250;
    return left + away - back;
  };

  // --- what is painted ----------------------------------------------------------
  function mountains(ctx, roll, w, h, { colour, high, jag, snow = 0.4 }) {
    const line = P.wave(roll, 0.0011, 7);
    const top = (x) => h - high * (0.55 + 0.45 * line(x)) - Math.abs(Math.sin(x * jag)) * high * 0.22;
    P.land(ctx, w, h, top, { colour, foot: tone(colour, 0.88), roll, strokes: 0.8, grain: 0.7, step: 3 });
    ctx.globalCompositeOperation = "source-atop";
    //: Faces turned from the light, and the old snow in the gullies.
    for (let x = 0; x < w; x += 5) {
      const y = top(x);
      const slope = top(x + 9) - y;
      if (slope > 1) P.line(ctx, [[x, y], [x + 26, y + 46 + roll() * 60]], 7, css(tone(colour, 0.5), 0.22));
      if (y < h - high * (1 - snow * 0.55) && roll() < 0.8) P.line(ctx, [[x, y + 1], [x + slope * 1.4 + roll.near(5), y + roll.of(8, 46)]], roll.of(1, 4), css([232, 236, 242], 0.5));
    }
    ctx.globalCompositeOperation = "source-over";
  }
  function hills(ctx, roll, w, h, { colour, bumps, high, tall, gap }) {
    const line = P.wave(roll, bumps, 4);
    const top = (x) => h - high * (0.62 + 0.38 * line(x));
    P.wood(ctx, w, top, { colour: tone(colour, 0.9), roll, tall, gap });
    P.land(ctx, w, h, top, { colour, roll, foot: tone(colour, 0.7), strokes: 1.3 });
    for (let i = 0; i < w / 9; i += 1) {
      const x = roll() * w;
      const y = top(x) + roll() ** 1.4 * (h - top(x));
      for (let k = 0; k < 4; k += 1) P.disc(ctx, x + roll.near(tall * 0.5), y + roll.near(4), tall * roll.of(0.12, 0.26), css(tone(colour, roll.of(0.66, 1.12)), 0.8), tall * roll.of(0.16, 0.34));
    }
  }
  //: The far shore: a dark wood down to the water, a strip of stones, and a cabin with its landing.
  function shore(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0016, 4);
    const top = (x) => h - 34 - 26 * (0.5 + 0.5 * line(x));
    for (let x = 0; x < w; x += roll.of(9, 26)) {
      if (Math.abs(x - 905) < 74) continue;
      const tall = roll.of(52, 128) * (0.8 + 0.4 * line(x * 1.7));
      if (roll() < 0.62) P.pine(ctx, x, top(x) + 14, tall, { roll, colour: tone([58, 86, 66], roll.of(0.75, 1.1)) });
      else P.broadleaf(ctx, x, top(x) + 14, tall * 0.86, { roll, colour: roll.pick([[92, 122, 62], [112, 128, 60], [84, 110, 66]]) });
    }
    P.land(ctx, w, h, (x) => top(x) + 10, { colour: [98, 112, 66], foot: [92, 88, 72], roll, strokes: 2 });
    for (let x = 0; x < w; x += roll.of(8, 30)) P.stone(ctx, x, h - roll.of(0, 5), roll.of(6, 22), roll.of(3, 9), { roll, moss: 0.1 });
    cabin(ctx, roll, 905, h - 22);
  }
  function cabin(ctx, roll, x, y) {
    P.boards(ctx, x - 46, y - 42, 92, 42, { colour: [122, 92, 68], roll, wide: 6, across: true });
    P.shape(ctx, css([70, 62, 62]), () => { ctx.moveTo(x - 58, y - 40); ctx.lineTo(x - 34, y - 76); ctx.lineTo(x + 34, y - 76); ctx.lineTo(x + 58, y - 40); });
    for (let i = 0; i < 6; i += 1) P.line(ctx, [[x - 56 + i * 4, y - 43 - i * 6], [x + 56 - i * 4, y - 43 - i * 6]], 1, css([46, 40, 42], 0.7));
    P.boards(ctx, x + 14, y - 92, 11, 22, { colour: [120, 100, 92], roll, wide: 4, across: true });
    ctx.fillStyle = css([66, 48, 38]);
    ctx.fillRect(x - 6, y - 28, 14, 28);
    for (const wx of [x - 34, x + 20]) {
      ctx.fillStyle = css([54, 48, 48]);
      ctx.fillRect(wx, y - 30, 16, 14);
    }
    P.boards(ctx, x - 62, y - 1, 124, 5, { colour: [128, 108, 84], roll, wide: 9 });
  }
  function bank(ctx, roll, w, h) {
    const top = (x) => bankAt(x) - 560;
    P.land(ctx, w, h, top, { colour: [118, 132, 74], foot: [74, 66, 50], roll, strokes: 2.4 });
    //: The path, worn along the top, and the stones by the water.
    for (let x = 0; x < 1240; x += 3) P.disc(ctx, x, top(x) + 17 + Math.sin(x * 0.02) * 3, roll.of(8, 17), css(tone([158, 140, 106], roll.of(0.82, 1.14)), 0.3), roll.of(2, 4));
    P.blades(ctx, w, (x) => top(x) + 3, { colour: [104, 132, 62], roll, tall: 19, many: 1.7 });
    P.blades(ctx, w, (x) => top(x) + roll.of(24, 130), { colour: [96, 118, 58], roll, tall: 26, many: 2.6, heads: 0.05, head: P.bloom([[236, 226, 196], [222, 176, 92], [196, 172, 214]], 3) });
    for (const [x, s] of [[1048, 74], [1100, 46], [1170, 60], [1236, 40], [2390, 66], [2470, 104], [2590, 52], [180, 66]]) P.stone(ctx, x, top(x) + 20, s, s * 0.42, { roll });
    bench(ctx, roll, 850, top(850) + 8);
    P.stone(ctx, 245, top(245) + 12, 168, 34, { roll, colour: [138, 134, 126], moss: 0.8 });
  }
  function bench(ctx, roll, x, y) {
    for (const dx of [-52, 44]) P.boards(ctx, x + dx, y - 30, 9, 32, { colour: [96, 76, 58], roll, wide: 9 });
    P.boards(ctx, x - 66, y - 38, 132, 9, { colour: [150, 118, 84], roll, wide: 5, across: true });
  }
  function jetty(ctx, roll, w, h) {
    for (let x = 34; x < w - 60; x += 142) {
      for (const [dx, k] of [[0, 1], [26, 0.75]]) {
        P.boards(ctx, x + dx, 30 - (1 - k) * 8, 12 * k, 66 * k, { colour: tone([104, 86, 68], k), roll, wide: 13 });
        ctx.fillStyle = css([40, 44, 38], 0.4);
        ctx.fillRect(x + dx, 74 * k + 4, 12 * k, 20 * k);
      }
    }
    //: The deck from a little above: boards across, its near edge lit, the dark under it.
    ctx.save();
    ctx.transform(1, 0, -0.5, 1, 12, 0);
    P.boards(ctx, 0, 14, w - 26, 18, { colour: [164, 138, 106], roll, wide: 17 });
    ctx.restore();
    P.boards(ctx, 0, 31, w - 22, 8, { colour: [122, 98, 74], roll, wide: 90 });
    ctx.fillStyle = css([24, 22, 24], 0.55);
    ctx.fillRect(0, 39, w - 24, 5);
    //: The last post stands up, with a hook for the lantern.
    P.boards(ctx, w - 58, -0, 11, 40, { colour: [112, 90, 70], roll, wide: 11 });
  }
  function lantern(ctx) {
    P.line(ctx, [[22, 96], [22, 8], [8, 8], [8, 18]], 4, css([64, 58, 56]));
    P.shape(ctx, css([58, 54, 54]), () => { ctx.moveTo(-1 + 1, 24); ctx.lineTo(8, 15); ctx.lineTo(17, 24); });
    ctx.fillStyle = css([246, 214, 146]);
    ctx.fillRect(3, 24, 11, 15);
    ctx.fillStyle = css([58, 54, 54]);
    for (const [x, y, w, h] of [[1, 39, 15, 3], [2, 24, 1.6, 15], [13.6, 24, 1.6, 15]]) ctx.fillRect(x, y, w, h);
  }
  function boat(ctx, roll) {
    P.shape(ctx, css([126, 78, 58]), () => { ctx.moveTo(4, 34); ctx.quadraticCurveTo(70, 46, 138, 30); ctx.quadraticCurveTo(128, 58, 104, 60); ctx.lineTo(34, 60); ctx.quadraticCurveTo(12, 56, 4, 34); });
    P.shape(ctx, css([88, 60, 48]), () => { ctx.moveTo(4, 34); ctx.quadraticCurveTo(70, 46, 138, 30); ctx.quadraticCurveTo(70, 38, 4, 34); });
    for (let i = 0; i < 3; i += 1) P.line(ctx, [[12 + i * 3, 42 + i * 5], [130 - i * 7, 39 + i * 6]], 1.2, css([82, 50, 38], 0.7));
    P.line(ctx, [[60, 38], [104, 20]], 3, css([168, 142, 106]));
    P.line(ctx, [[70, 38], [70, 34]], 4, css([200, 176, 140]));
    void roll;
  }
  function balloon(ctx) {
    const bands = [[186, 84, 62], [232, 214, 182], [206, 142, 74], [232, 214, 182], [96, 122, 132]];
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(60, 4);
    ctx.bezierCurveTo(122, 4, 122, 78, 72, 116);
    ctx.lineTo(48, 116);
    ctx.bezierCurveTo(-2, 78, -2, 4, 60, 4);
    ctx.clip();
    for (let i = 0; i < 9; i += 1) P.disc(ctx, 60, 58, 60 * Math.cos(i / 9 * Math.PI / 2), css(bands[i % 5]), 66);
    const g = ctx.createLinearGradient(8, 0, 112, 40);
    g.addColorStop(0, "rgba(255,255,255,0.3)");
    g.addColorStop(1, "rgba(20,20,40,0.42)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 120, 120);
    ctx.restore();
    for (const [a, b] of [[50, 54], [60, 60], [70, 66]]) P.line(ctx, [[a, 116], [b, 136]], 0.9, css([70, 60, 54]));
    P.shape(ctx, css([132, 98, 66]), () => { ctx.moveTo(52, 136); ctx.lineTo(68, 136); ctx.lineTo(66, 149); ctx.lineTo(54, 149); });
  }
  function deer(ctx) {
    const c = css([126, 92, 66]);
    P.disc(ctx, 40, 36, 20, c, 9.5, -0.04);
    P.line(ctx, [[56, 32], [66, 12]], 7.5, c);
    P.disc(ctx, 70, 9, 7.5, c, 4, 0.35);
    P.line(ctx, [[65, 6], [60, 1]], 2.6, c);
    for (const [x, b] of [[26, 24], [31, 32], [51, 50], [56, 58]]) P.line(ctx, [[x, 40], [b, 52], [b, 66]], 3, c);
    P.line(ctx, [[21, 32], [18, 37]], 4, css([224, 212, 196]));
    for (const [a, b] of [[62, -7], [72, -8]]) P.line(ctx, [[67, 4], [a, b + 4], [a + 3, b]], 1.4, css([108, 84, 62]));
  }
  function heron(ctx) {
    const c = css([128, 138, 150]);
    P.disc(ctx, 26, 44, 17, c, 8, -0.35);
    P.line(ctx, [[37, 38], [44, 26], [38, 16], [43, 8]], 4, css([196, 200, 206]));
    P.disc(ctx, 45, 8, 4.6, css([206, 210, 214]), 3.4);
    P.line(ctx, [[42, 5], [34, 7]], 1.8, css([46, 50, 60]));
    P.line(ctx, [[48, 9], [63, 12]], 2, css([206, 164, 88]));
    for (const x of [26, 32]) P.line(ctx, [[x, 50], [x + 1, 84]], 1.8, css([124, 104, 76]));
  }

  // --- the place ----------------------------------------------------------------
  //: What it keeps while it is up.
  function state(kit) {
    const { roll, cells } = kit;
    const S = {
      stars: L.stars(kit, 380, { line: LINE }), meteors: L.meteors(kit, { onstart: (one) => kit.guest?.look(one.x, one.y) }),
      flock: null, rings: L.rings(kit), fall: L.fall(kit), mist: L.mist(kit, 9, { y: [LINE - 12, LINE + 90] }), near: L.mist(kit, 4, { y: [800, 960], tall: 200, far: 1.1 }),
      flies: L.fireflies(kit, 34, { x: [0, WIDE], y: [650, 930] }),
      leaves: L.falling(kit, 26, { x: [TREE - 260, TREE + 330], y: [330, 520], ground: 880, tints: [[0.82, 0.46, 0.18], [0.86, 0.62, 0.22], [0.68, 0.3, 0.16]] }),
      petals: L.falling(kit, 22, { x: [TREE - 260, TREE + 330], y: [330, 520], ground: 880, cell: "petal", size: [5, 9], tints: [[1.1, 0.92, 0.95], [1.12, 1.04, 1.04]] }),
      flutter: L.butterflies(kit, L.list(14, () => [roll.of(60, 1100), roll.of(790, 900)]), 5),
    };
    S.flock = L.flock(kit, { when: () => kit.world.night < 0.5 && kit.world.rain < 0.2 });
    S.skein = L.flock(kit, { n: 11, skein: true, size: 20, high: [90, 220], gap: [120, 380], when: () => kit.world.season === "autumn" || kit.world.season === "spring" });
    const ducks = L.list(5, (i) => ({ lag: i ? 26 + i * 27 : 0, s: i ? 0.58 : 1, p: roll() * 9 }));
    const pads = L.list(26, () => ({ x: roll.of(1880, 2640), y: roll.of(690, 960), t: roll.of(-0.2, 0.2), f: roll() < 0.24 })).sort((a, b) => a.y - b.y);
    const jump = L.sometimes(kit, { gap: [9, 34], lasts: [0.9, 1.2], when: () => kit.world.lying < 0.3, start: () => ({ x: roll.of(1250, 2300), y: roll.of(640, 850), s: roll.of(0.7, 1.2), way: roll() < 0.5 ? 1 : -1 }) });
    const float = L.sometimes(kit, { gap: [140, 420], lasts: [150, 210], when: () => kit.world.night < 0.35 && kit.world.cloud < 0.7, start: () => ({ y: roll.of(150, 250), way: roll() < 0.5 ? 1 : -1 }) });
    const visitor = L.sometimes(kit, { gap: [90, 300], lasts: [60, 110], start: () => ({ x: roll.of(1200, 1900), kind: roll() < 0.6 ? "deer" : "heron", way: roll() < 0.5 ? 1 : -1 }) });
    const plant = { grown: 0.25, wet: 0 };

    //: Four tufts by the water that a watering can brings on: a flower more each time.
    const tuft = (stage) => {
      const x0 = 640 - kit.cam.x;
      const y0 = bankAt(640) + 8;
      const n = 3 + Math.round(plant.grown * 9);
      for (let i = 0; i < n; i += 1) {
        const tall = (22 + (i * 37) % 30) * (0.5 + plant.grown * 0.8);
        const x = x0 + ((i * 53) % 84) - 42;
        const lean = Math.sin(kit.t * 1.2 + i) * 0.06 * (0.5 + kit.world.gust);
        stage.sprite(kit.sheet, cells.leaf, x, y0 - tall / 2, 6, tall, lean, kit.world.lit([0.42, 0.56, 0.26]));
        if (i / 12 < plant.grown) {
          const tint = kit.world.lit([[0.94, 0.62, 0.42], [0.96, 0.88, 0.6], [0.78, 0.6, 0.86]][i % 3]);
          for (let k = 0; k < 5; k += 1) stage.sprite(kit.sheet, cells.petal, x + lean * 40 + Math.cos(k * 1.257) * 5, y0 - tall + Math.sin(k * 1.257) * 5, 7, 9, k * 1.257 + 1.57, tint);
          stage.sprite(kit.sheet, cells.disc, x + lean * 40, y0 - tall, 4, 4, 0, kit.world.lit([0.96, 0.78, 0.3]));
        }
      }
    };
    const lampLit = () => ease(0.2, 0.42, kit.world.dark);
    return { S, ducks, pads, jump, float, visitor, plant, tuft, lampLit };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, plant, lampLit } = me;
    return {
      wide: WIDE, line: LINE + 14, mirror: true, S, plant,
      world: { moonlit: 1.75 },
      start: () => ({ x: roll.of(700, 1500) }),
      ground: (x) => {
        const on = x > DECK[0] - 60 && x < DECK[1];
        const y = on ? mix(bankAt(DECK[0] - 60) + 12, DECK[2] + 8, ease(DECK[0] - 60, DECK[0] + 40, x)) : bankAt(x) + 14;
        return { y, size: 0.74 };
      },
      spots: [
        { id: "end", x: 1790, y: DECK[2] + 11, pose: "sit", secs: [24, 60], acts: ["dangle", "kick"], when: (w) => (w.rain > 0.2 ? 0 : 1.6), on: (k) => S.rings.add(1790, 850, 0.7, 120), live: (k, g, t) => { if (t - (g.dip || 0) > 5) { g.dip = t; S.rings.add(1784 + roll.near(20), 850, 0.6, 110); } } },
        { id: "fish", x: 1720, y: DECK[2] + 11, pose: "sit", secs: [30, 60], acts: ["fish", "dangle"], when: (w) => (w.rain > 0.5 ? 0 : 1.1), on: (k) => { me.fish = k.t; } },
        { id: "stars", x: 1500, secs: [30, 70], acts: ["lie", "stars", "look"], when: (w) => w.stars * 2.4 },
        { id: "duck", x: 1290, secs: [10, 18], acts: ["crouch", "look"], when: (w) => (w.night > 0.6 ? 0.2 : 1.1) },
        { id: "bench", x: 850, y: bankAt(850) - 26, pose: "sit", secs: [30, 60], acts: (w) => (w.night > 0.5 ? ["journal", "read"] : ["read", "tea", "snack"]), when: () => 1.3 },
        { id: "water", x: 585, secs: [8, 12], face: 1, acts: ["plant", "crouch"], when: (w) => (w.night > 0.6 || w.rain > 0.1 ? 0.05 : 1.7 - plant.grown), on: () => { plant.wet = 1; } },
        { id: "tree", x: TREE + 70, dry: true, secs: [24, 50], acts: (w) => (w.night > 0.7 ? ["nap"] : ["lounge", "rest", "knit", "sketch"]), when: (w) => 0.8 + w.rain * 6 },
        { id: "under", x: TREE - 70, dry: true, secs: [14, 30], acts: ["look", "meditate", "stretch"], when: (w) => 0.5 + w.rain * 5 },
        { id: "rock", x: 245, y: bankAt(245) - 14, secs: [26, 60], acts: (w) => (w.night > 0.5 ? ["lie", "nap"] : ["meditate", "stretch", "lie"]), when: () => 0.9 },
        { id: "lights", x: 1010, secs: [12, 24], acts: ["firefly", "look"], when: (w) => (w.night > 0.5 && w.season !== "winter" ? 1.8 : 0) },
      ],
      lamps: () => {
        const lit = lampLit();
        return lit > 0.03 ? [{ x: DECK[1] - 48 - kit.cam.x, y: DECK[2] - 50, reach: 330, power: lit * (0.95 + 0.05 * Math.sin(kit.t * 7)), colour: [1.5, 0.95, 0.42] }] : [];
      },
      lightOn: (guest) => {
        const near = Math.max(0, 1 - Math.abs(guest.x - DECK[1] + 48) / 330) ** 1.5 * lampLit();
        return kit.world.lit([1, 1, 1], 0.72).map((v, i) => v + near * [0.62, 0.38, 0.12][i]);
      },
    };
  }

  function pictures(kit, me) {
    return [
      ["peaks", 2200, 300, (c, r, w, h) => mountains(c, r, w, h, { colour: [112, 122, 146], high: 280, jag: 0.0061 }), { share: 0.7 }],
      ["ridge", 2300, 240, (c, r, w, h) => mountains(c, r, w, h, { colour: [104, 116, 116], high: 200, jag: 0.0043, snow: 0 }), { share: 0.8 }],
      ["hills", 2500, 190, (c, r, w, h) => hills(c, r, w, h, { colour: [92, 114, 82], bumps: 0.0013, high: 150, tall: 17, gap: 5 })],
      ["shore", 2700, 170, shore],
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ["bank", WIDE, 440, bank],
      ["jetty", DECK[1] - DECK[0], 140, jetty],
      ["lantern", 40, 100, lantern],
      ["tree", 760, 640, (c, r) => P.broadleaf(c, 380, 632, 600, { roll: r, colour: [98, 128, 62], bark: [96, 80, 68], many: 0.9 })],
      ["reeds", 900, 190, (c, r, w, h) => {
        P.blades(c, w, () => h, { colour: [112, 128, 66], roll: r, tall: 150, many: 0.55, lean: 0.12, wide: 2.2, heads: 0.13, head: P.mace });
        P.fade(c, w, h, 26);
      }],
      ["boat", 144, 70, boat], ["balloon", 120, 152, balloon, { share: 1.4 }], ["deer", 90, 80, (c) => { c.translate(4, 12); deer(c); }, { share: 1.4 }], ["heron", 70, 88, heron, { share: 1.4 }],
      ["fore", 2000, 210, (c, r, w, h) => P.blades(c, w, () => h, { colour: [84, 108, 52], roll: r, tall: 150, many: 0.85, lean: 0.3, wide: 2.8, heads: 0.09, head: (ctx, x, y, q) => (q() < 0.5 ? P.seeds(ctx, x, y, q) : P.bloom([[232, 214, 176], [206, 140, 92], [172, 150, 206]], 6)(ctx, x, y, q)) }), { front: true }],
      ["branch", 620, 260, (c, r) => { c.translate(620, 0); c.scale(-1, 1); const tips = [P.limb(c, 640, 20, Math.PI * 0.94, 420, 20, [84, 70, 62], r, 0.25), P.limb(c, 560, 30, Math.PI * 0.8, 260, 11, [84, 70, 62], r, 0.3)]; for (const [x, y] of [...tips, [470, 60], [360, 70], [560, 90], [290, 50]]) P.leaves(c, x, y + 14, 66, { colour: [88, 116, 58], roll: r, dab: 7, many: 0.5 }); }, { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { cells } = kit;
    const { ducks } = me;
    function rainbow(stage) {
      const k = kit.world.rainbow;
      if (k < 0.02) return;
      const cx = kit.size[0] * 0.44;
      for (let i = 0; i < 46; i += 1) {
        const a = Math.PI * (1.08 + i / 46 * 0.84);
        [[1, 0.42, 0.34], [1, 0.78, 0.4], [0.5, 0.86, 0.5], [0.42, 0.62, 1], [0.66, 0.48, 0.92]].forEach((tint, b) => {
          const r = 560 - b * 11;
          stage.sprite(kit.sheet, cells.glow, cx + Math.cos(a) * r, LINE + 90 + Math.sin(a) * r * 0.86, 62, 20, a + Math.PI / 2, tint, 0.1 * k, 1);
        });
      }
    }
    function swim(stage, t) {
      const asleep = ease(0.6, 0.9, kit.world.night);
      const path = (s) => [1700 + Math.sin(s * 0.021) * 560 + Math.sin(s * 0.047) * 90, 700 + Math.sin(s * 0.034 + 1) * 52];
      ducks.forEach((one, i) => {
        const s = t * (1 - asleep * 0.8) * 1.6 - one.lag * 0.09;
        const [[x, y], [x2]] = [path(s), path(s + 1)];
        const way = x2 > x ? 1 : -1;
        const px = x - kit.cam.x * 0.9 + i * -way * 12;
        const big = 44 * one.s;
        stage.sprite(kit.sheet, cells.duck, px, y + 15 * one.s, big * way, -big * 0.8, 0, kit.world.lit([0.55, 0.6, 0.62]), 0.34);
        stage.sprite(kit.sheet, cells.duck, px, y + Math.sin(t * 1.4 + one.p) * 1.2, big * way, big, 0, kit.world.lit(i ? [1.12, 1, 0.8] : [1, 1, 1]), 1);
        stage.sprite(kit.sheet, cells.streak, px - way * 26 * one.s, y + 8 * one.s, 4, 44 * one.s, way * 1.52, kit.world.lit([1, 1.05, 1.1]), 0.2 * (1 - asleep));
      });
    }
    return { rainbow, swim };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, pads, jump, float, visitor, plant, tuft, lampLit } = me;
    const { rainbow, swim } = living(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, world, cam, pictures: pic, size } = k;
        const far = (d) => -cam.x * d;
        const wind = world.gust;
        stage.over(() => {
          stage.sky(world.sky, LINE + 30, !(k.n = ((k.n || 0) + 1) % 2) || k.run.quiet);
          S.stars(stage, world.stars);
          S.meteors(stage);
          for (const [one, name] of [[world.moon, "moon"], [world.sun, "sun"]]) {
            if (one.up < -0.12) continue;
            const veil = clamp(1 - world.cloud * 0.8);
            if (name === "moon") stage.copy(pic.moon, [one.x - 36, one.y - 36, 72, 72], { tone: [1, 1, 1, world.night * veil] });
            else if (world.night < 0.9) {
              stage.sprite(k.sheet, cells.glow, one.x, one.y, 150, 150, 0, [1, 0.9, 0.7], 0.5 * veil * (1 - world.night), 1);
              stage.sprite(k.sheet, cells.disc, one.x, one.y, 50, 50, 0, [1, 0.97, 0.88], veil * (1 - world.night));
            }
          }
          rainbow(stage);
          S.flock(stage);
          S.skein(stage);
          const air = 0.16 + world.fog * 0.6;
          stage.layer(pic.peaks, [far(0.08) - 100, LINE - 286, 2200, 300], { fog: [air + 0.36, 0.34, 1.3], rim: 0.35 });
          stage.layer(pic.ridge, [far(0.14) - 60, LINE - 224, 2300, 240], { fog: [air + 0.2, 0.36, 1.6], rim: 0.4 });
          float.draw((q, one) => stage.layer(pic.balloon, [(one.way > 0 ? -160 + q * (size[0] + 320) : size[0] + 160 - q * (size[0] + 320)) - 45, one.y + Math.sin(t * 0.13) * 16, 78, 99], { fog: [0.18, 0, 1], season: false }));
          stage.layer(pic.hills, [far(0.22) - 40, LINE - 172, 2500, 190], { fog: [air * 0.75, 0.42, 1.8], rim: 0.5 });
          stage.layer(pic.shore, [far(0.34), LINE - 158, 2700, 170], { fog: [air * 0.42, 0.14, 2], rim: 0.7 });
          visitor.draw((q, one) => {
            const there = Math.min(1, q * 9, (1 - q) * 9);
            stage.layer(pic[one.kind], [one.x + far(0.34), LINE - (one.kind === "deer" ? 52 : 38) + Math.sin(t * 0.6) * 0.6, one.kind === "deer" ? 54 : 30, one.kind === "deer" ? 48 : 38], { fog: [air * 0.4, 0, 1], alpha: there, season: false });
          });
          const lit = lampLit();
          if (lit > 0.02) for (const wx of [879, 933]) {
            stage.sprite(k.sheet, cells.disc, wx + far(0.34), LINE - 33, 15, 13, 0, [1, 0.78, 0.42], lit);
            stage.sprite(k.sheet, cells.glow, wx + far(0.34), LINE - 33, 120, 90, 0, [1, 0.66, 0.3], lit * 0.4, 1);
          }
          L.smoke(k, stage, 924 + far(0.34), LINE - 112, { alpha: 0.24 + world.dark * 0.12, tall: 110, size: 26 });
          S.mist(stage, world.mist * 0.9 + world.fog * 0.2 + (world.hour > 4.5 && world.hour < 8 ? 0.35 : 0.05));
        });
        const { sky, light } = world;
        const lampAt = world.night > 0.6 ? world.moon : world.sun;
        const rings = S.rings.now();
        stage.water({ line: LINE + 8, deep: sky.top.map((v, i) => v * 0.45 + light.amb[i] * 0.07), near: mix([0.03, 0.07, 0.08], sky.mid.map((v) => v * 0.34), 0.55), glint: world.night > 0.6 ? [0.86, 0.94, 1.08] : mix(sky.glow, [1, 0.96, 0.88], 0.5), sun: [lampAt.x, lampAt.y, sky.sun[2] * ease(-0.05, 0.08, lampAt.up), 0], rough: 0.5 + wind * 0.55 + world.rain * 0.4, rings, ice: ease(0.55, 0.9, world.lying) * 0.8 });
        S.rings.rain(stage, world.rain, LINE + 40, 990);
        const row = ((t * 5.2 + 300) % 3600) - 300;
        stage.layer(pic.boat, [row + far(0.6), LINE + 62 + Math.sin(t * 0.8) * 1.5, 112, 54], { rim: 0.6, season: false });
        stage.layer(pic.boat, [row + far(0.6), LINE + 106 + Math.sin(t * 0.8) * 1.5, 112, 44], { flip: 1, alpha: 0.35, ripple: [0.05, 0, 0.05], dim: 0.6, season: false });
        swim(stage, t);
        jump.draw((q, one) => {
          const x = one.x - cam.x + one.way * q * 70;
          stage.sprite(k.sheet, cells.fish, x, one.y - Math.sin(q * Math.PI) * 54, 34 * one.s * one.way, 22 * one.s, one.way * (q - 0.5) * 2.1, world.lit([0.62, 0.68, 0.72]));
          if (!one.up) S.rings.add(one.x, one.y, 0.9, 140), (one.up = true);
          if (q > 0.93 && !one.down) S.rings.add(one.x + one.way * 70, one.y, 1.2, 190), (one.down = true);
        });
        for (const pad of pads) {
          const s = 0.4 + (pad.y - 640) / 420;
          const y = pad.y + Math.sin(t * 0.7 + pad.x) * 1.4;
          stage.sprite(k.sheet, cells.lily, pad.x - cam.x, y, 96 * s, 96 * s, pad.t, world.lit([0.36, 0.5, 0.28]), 1 - world.lying);
          if (pad.f && world.season !== "winter") stage.sprite(k.sheet, cells.lotus, pad.x - cam.x + 8, y - 15 * s, 46 * s, 46 * s * (1 - world.night * 0.35), 0, world.lit([1, 1, 1]), 1);
        }
        const deck = [DECK[0] - cam.x, DECK[2] - 14, DECK[1] - DECK[0], 140];
        stage.layer(pic.jetty, [deck[0], deck[1] + 52, deck[2], 140], { flip: 1, alpha: 0.5, ripple: [0.012, 0, 0.05], dim: 0.5, season: false });
        if (k.guest && k.guest.x > DECK[0]) k.guest.reflect(stage, { drop: 98, alpha: 0.55 });
        stage.layer(pic.reeds, [2310 - cam.x, 706, 700, 150], { sway: [5 + wind * 13, 0.011, 1.3, 1.6], rim: 0.6 });
        stage.layer(pic.bank, [-cam.x, 560, WIDE, 440], { rim: 0.5 });
        stage.layer(pic.jetty, deck, { rim: 0.8, season: false });
        stage.layer(pic.lantern, [DECK[1] - 70 - cam.x, DECK[2] - 84, 40, 100], { own: lampLit() * 0.7, season: false });
        if (lampLit() > 0.02) stage.sprite(k.sheet, cells.glow, DECK[1] - 61 - cam.x, DECK[2] - 52, 300, 300, 0, [1, 0.68, 0.3], 0.55 * lampLit() * (0.94 + 0.06 * Math.sin(t * 6.3)), 1);
        //: And in the water beside it, drawn long.
        if (lampLit() > 0.02) for (const [dy, wide, a] of [[70, 120, 0.4], [130, 80, 0.26], [180, 60, 0.16]]) stage.sprite(k.sheet, cells.glow, DECK[1] - 40 - cam.x + Math.sin(t * 1.3 + dy) * 5, DECK[2] + dy, wide, 26, 0, [1, 0.62, 0.26], a * lampLit(), 1);
        stage.layer(pic.tree, [TREE - 380 - cam.x, bankAt(TREE) - 618, 760, 640], { sway: [3 + wind * 7, 0.006, 0.9, 2.2], rim: 0.7 });
        plant.wet = Math.max(0, plant.wet - dt * 0.08);
        plant.grown = clamp(plant.grown + plant.wet * dt * 0.012 + world.rain * dt * 0.0012 - (world.season === "winter" ? dt * 0.002 : 0), 0.12, 1);
        tuft(stage);
        k.guest?.shadow(stage);
        if (me.fish && t - me.fish > 18 && k.guest?.spot?.id === "fish") {
          me.fish = t;
          S.rings.add(1650, 880, 0.8, 130);
        }
      },
      fore(k, t, dt) {
        const { front: stage, world, cam, pictures: pic, size, frontSheet: sheet } = k;
        const day = (1 - world.night) * (1 - clamp(world.rain * 3)) * (world.season === "winter" ? 0 : 1);
        S.flutter(stage, day, sheet);
        S.leaves(stage, world.light.season[0], sheet, dt);
        S.petals(stage, world.season === "spring" ? 0.8 * (1 - world.rain) : 0, sheet, dt);
        S.flies.draw(stage, world.night * (world.season === "winter" ? 0 : 1) * (1 - world.rain), sheet);
        S.near(stage, world.fog * 0.55, sheet);
        const w = Math.max(2000, size[0] * 1.2);
        for (const x of [0, w - 30]) stage.layer(pic.fore, [x - cam.x * 1.28, 838, w, 210], { sway: [8 + world.gust * 20, 0.008, 1.1, 1.6], rim: 0.5, dim: 0.62 });
        stage.layer(pic.branch, [Math.min(-90, size[0] * 0.3 - 530) - cam.x * 0.02, -36, 620, 260], { sway: [4 + world.gust * 9, 0.01, 0.8, 0.8], dim: 0.55, rim: 0.4 });
        S.fall(stage, sheet);
      },
    };
  }

  screensaverPlaces.lake = (kit) => {
    const me = state(kit);
    return { ...ways(kit, me), paint: () => pictures(kit, me), ...moving(kit, me) };
  };
})();
