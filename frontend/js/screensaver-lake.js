// screensaver-lake.js: Lake (L-general-4650). It is meant to feel like the last quiet place on a long walk: a jetty, still
// water that gives everything back, hills going blue one behind another. The companion has the bank to itself.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const box = P.box;
  const LINE = 545; // the far shore's waterline
  const [BANK, DECK] = [802, 772]; // where the near bank runs before it rises or falls, and the height of a boardwalk
  const PIECE = 1700; // one painted piece of the bank
  const WALK = [200, 1500]; // where in its piece a cove is crossed
  //: The water is one flat plane, so what is on it goes by the more the nearer it is: as much as the bank by the bank.
  const afloat = (y) => (y - LINE + 37) / 322;
  const SHARE = { peaks: 0.03, ridge: 0.06, hills: 0.1, shore: 0.14, isle: 0.26 };

  // --- what is painted ----------------------------------------------------------
  function mountains(ctx, roll, w, h, { colour, high, jag, snow = 0.4 }) {
    const line = P.wave(roll, 0.0011, 7);
    const top = (x) => h - high * (0.34 + P.inner(x, w, 160, 500) * (0.21 + 0.45 * line(x) + Math.abs(Math.sin(x * jag)) * 0.22));
    P.land(ctx, w, h, top, { colour, foot: tone(colour, 0.88), roll, strokes: 0.8, grain: 0.7, step: 3 });
    ctx.globalCompositeOperation = "source-atop";
    //: Faces turned from the light, and the old snow in the gullies.
    for (let x = 0; x < w; x += 5) {
      const y = top(x);
      const slope = top(x + 9) - y;
      if (slope > 1) P.line(ctx, [[x, y], [x + 26, y + 46 + roll() * 60]], 7, css(tone(colour, 0.5), 0.22));
      if (y < h - high * (1 - snow * 0.55) && roll() < 0.8) P.line(ctx, [[x, y + 1], [x + slope * 1.4 + roll.near(5), y + roll.of(8, 46)]], roll.of(1, 4), css([232, 236, 242], 0.5));
    }
    P.feather(ctx, w, h);
  }
  function hills(ctx, roll, w, h, { colour, bumps, high, tall, gap }) {
    const line = P.wave(roll, bumps, 4);
    const top = (x) => h - high * (0.5 + P.inner(x, w) * (0.12 + 0.38 * line(x)));
    P.wood(ctx, w, top, { colour: tone(colour, 0.9), roll, tall, gap });
    P.land(ctx, w, h, top, { colour, roll, foot: tone(colour, 0.7), strokes: 1.3 });
    for (let i = 0; i < w / 9; i += 1) {
      const x = roll() * w;
      const y = top(x) + roll() ** 1.4 * (h - top(x));
      for (let k = 0; k < 4; k += 1) P.disc(ctx, x + roll.near(tall * 0.5), y + roll.near(4), tall * roll.of(0.12, 0.26), css(tone(colour, roll.of(0.66, 1.12)), 0.8), tall * roll.of(0.16, 0.34));
    }
    P.feather(ctx, w, h);
  }
  //: The far shore, three ways: a dark wood with a cabin and its landing, a village with its church, fields and a barn.
  const LIT = { shore0: [[879, 33], [933, 33]], shore1: [[560, 40], [640, 36], [742, 44], [838, 38], [930, 36], [1012, 42]], shore2: [[1210, 34]] };
  const shore = (kind) => (ctx, roll, w, h) => {
    const line = P.wave(roll, 0.0016, 4);
    const top = (x) => h - 34 - 26 * P.inner(x, w, 160, 200) * (0.5 + 0.5 * line(x));
    const [thick, open] = [[0.9, [[905, 84]]], [0.5, [[790, 330]]], [0.34, [[1210, 120], [560, 240]]]][kind];
    for (let x = 0; x < w; x += roll.of(9, 26)) {
      if (open.some(([at, room]) => Math.abs(x - at) < room) || roll() > thick) continue;
      const tall = roll.of(52, 128) * (0.8 + 0.4 * line(x * 1.7));
      if (roll() < (kind ? 0.3 : 0.62)) P.pine(ctx, x, top(x) + 14, tall, { roll, colour: tone([58, 86, 66], roll.of(0.75, 1.1)) });
      else P.broadleaf(ctx, x, top(x) + 14, tall * 0.86, { roll, colour: roll.pick([[92, 122, 62], [112, 128, 60], [84, 110, 66]]) });
    }
    P.land(ctx, w, h, (x) => top(x) + 10, { colour: kind === 2 ? [142, 138, 78] : [98, 112, 66], foot: [92, 88, 72], roll, strokes: 2 });
    for (let x = 0; x < w; x += roll.of(8, 30)) P.stone(ctx, x, h - roll.of(0, 5), roll.of(6, 22), roll.of(3, 9), { roll, moss: 0.1 });
    if (!kind) cabin(ctx, roll, 905, h - 22);
    if (kind === 1) for (const [x, y] of LIT.shore1) house(ctx, roll, x, h - y + 17, roll.of(0.8, 1.05), x === 742);
    if (kind === 2) house(ctx, roll, 1210, h - 17, 1.5, false);
    P.feather(ctx, w, h);
  };
  function house(ctx, roll, x, y, s, church) {
    const [wall, roof] = [roll.pick([[214, 204, 184], [186, 168, 142], [198, 184, 170]]), roll.pick([[132, 78, 62], [92, 84, 86], [118, 92, 74]])];
    if (church) { ctx.fillStyle = css(tone(wall, 0.9)); ctx.fillRect(x - 34, y - 62, 17, 62); P.shape(ctx, css(roof), () => { ctx.moveTo(x - 37, y - 61); ctx.lineTo(x - 25.5, y - 100); ctx.lineTo(x - 14, y - 61); }); }
    ctx.fillStyle = css(wall);
    ctx.fillRect(x - 21 * s, y - 24 * s, 42 * s, 24 * s);
    P.shape(ctx, css(roof), () => { ctx.moveTo(x - 25 * s, y - 23 * s); ctx.lineTo(x - 16 * s, y - 40 * s); ctx.lineTo(x + 16 * s, y - 40 * s); ctx.lineTo(x + 25 * s, y - 23 * s); });
    ctx.fillStyle = css([62, 54, 56]);
    for (const dx of [-13, -3, 7]) ctx.fillRect(x + dx * s, y - 20 * s, 6 * s, 7 * s);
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
  //: The near bank: a path along it, stones by the water, flowers. A cove (`dips`) has its water where the bank falls away.
  const bank = (rise, { heads, tint, path }) => (ctx, roll, w, h) => {
    const top = (x) => 42 + rise(x);
    P.land(ctx, w, h, top, { colour: tint, foot: [74, 66, 50], roll, strokes: 2.4 });
    if (path) for (let x = 0; x < w; x += 3) P.disc(ctx, x, top(x) + 17 + Math.sin(x * 0.02) * 3, roll.of(8, 17), css(tone([158, 140, 106], roll.of(0.82, 1.14)), 0.3), roll.of(2, 4));
    P.blades(ctx, w, (x) => top(x) + 3, { colour: tone(tint, 0.94), roll, tall: 19, many: 1.7 });
    P.blades(ctx, w, (x) => top(x) + roll.of(24, 130), { colour: tone(tint, 0.86), roll, tall: 26, many: 2.6, heads: heads.length ? 0.07 : 0, head: P.bloom(heads, 3) });
    for (let i = 0; i < 9; i += 1) { const x = roll.of(180, w - 180); const s = roll.of(22, 60); P.stone(ctx, x, top(x) + roll.of(16, 40), s, s * 0.42, { roll }); }
    P.feather(ctx, w, h);
  };
  //: Broad stones across a shallow, each with the dark of itself under it.
  function ford(ctx, roll, w) {
    for (let x = 40; x < w - 30; x += roll.of(82, 104)) {
      P.disc(ctx, x + 4, 48, 48, css([20, 28, 32], 0.4), 11);
      P.stone(ctx, x, 50, roll.of(78, 92), roll.of(30, 36), { roll, colour: tone([142, 138, 130], roll.of(0.85, 1.08)), moss: 0.3 });
    }
  }
  function isle(ctx, roll, w, h) {
    const kind = roll();
    for (let i = 0; i < 7; i += 1) {
      const x = w * roll.of(0.24, 0.76);
      if (kind < 0.6) P.pine(ctx, x, h - 16, h * roll.of(0.42, 0.84), { roll, colour: tone([56, 86, 66], roll.of(0.8, 1.1)) });
      else P.broadleaf(ctx, x, h - 14, h * roll.of(0.4, 0.72), { roll, colour: [104, 126, 64] });
    }
    P.shape(ctx, css([92, 104, 64]), () => { ctx.moveTo(20, h); ctx.quadraticCurveTo(w * 0.3, h - 30, w * 0.55, h - 24); ctx.quadraticCurveTo(w * 0.86, h - 20, w - 20, h); });
    for (let x = 24; x < w - 22; x += roll.of(8, 20)) P.stone(ctx, x, h - 1, roll.of(10, 26), roll.of(5, 12), { roll, moss: 0.2 });
  }
  function hut(ctx, roll, w, h) {
    const y = h - 12;
    P.boards(ctx, 46, y - 116, 190, 116, { colour: roll.pick([[126, 78, 64], [104, 118, 110], [142, 118, 86]]), roll, wide: 15 });
    P.shape(ctx, css([74, 66, 66]), () => { ctx.moveTo(26, y - 110); ctx.lineTo(66, y - 176); ctx.lineTo(216, y - 176); ctx.lineTo(256, y - 110); });
    for (let i = 0; i < 8; i += 1) P.line(ctx, [[29 + i * 5, y - 114 - i * 8], [253 - i * 5, y - 114 - i * 8]], 1.4, css([46, 40, 42], 0.7));
    P.boards(ctx, 64, y - 86, 44, 86, { colour: [98, 74, 56], roll, wide: 11 });
    P.disc(ctx, 100, y - 42, 3, css([206, 176, 108]));
    P.boards(ctx, 138, y - 88, 68, 50, { colour: [222, 212, 190], roll, wide: 40 });
    ctx.fillStyle = css([64, 74, 84]);
    for (const x of [143, 174]) ctx.fillRect(x, y - 83, 27, 40);
    P.boards(ctx, 34, y - 6, 214, 9, { colour: [146, 122, 94], roll, wide: 30 });
    //: An oar and a net against its end.
    P.line(ctx, [[226, y - 2], [246, y - 104]], 4, css([176, 146, 106]));
    P.disc(ctx, 247, y - 112, 6, css([176, 146, 106]), 15, 0.18);
  }
  const OWN = {
    reeds: [420, 170, 146, (c, r, w, h) => { P.blades(c, w - 40, () => h - 6, { colour: [112, 128, 66], roll: r, tall: 146, many: 0.8, lean: 0.12, wide: 2.2, heads: 0.13, head: P.mace }); P.fade(c, w, h, 26); }, 2, true],
    hut: [280, 200, 190, hut, 1, false], skiff: [144, 70, 60, boat, 1, false],
  };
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
    //: The post the lantern hangs from.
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
  const sail = (cloth) => (ctx) => {
    P.line(ctx, [[38, 84], [38, 4]], 2.4, css([128, 104, 80]));
    P.shape(ctx, css(cloth), () => { ctx.moveTo(41, 8); ctx.quadraticCurveTo(76, 48, 72, 74); ctx.lineTo(41, 76); });
    P.shape(ctx, css(tone(cloth, 0.82)), () => { ctx.moveTo(35, 14); ctx.quadraticCurveTo(14, 50, 10, 74); ctx.lineTo(35, 75); });
    P.shape(ctx, css([112, 74, 56]), () => { ctx.moveTo(4, 82); ctx.lineTo(78, 82); ctx.quadraticCurveTo(70, 98, 58, 99); ctx.lineTo(18, 99); ctx.quadraticCurveTo(8, 96, 4, 82); });
  };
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
  const TABLE = {
    meadow: [["bush", 0.4], ["fence", 0.18], ["slab", 0.2]], birches: [["birches", 1.5], ["ferns", 0.5], ["log", 0.12]], oaks: [["oak", 0.75], ["bush", 0.5], ["stump", 0.2]],
    pines: [["pines", 1.3], ["spruce", 0.7], ["ferns", 0.7]], reeds: [["reeds", 2.4], ["willow", 0.2]], rocks: [["rocks", 1.3], ["spruce", 0.25], ["bush", 0.3]], willows: [["willow", 0.7], ["reeds", 0.9]],
  };
  const LANDMARK = { meadow: "bench", birches: "log", oaks: "oak", pines: "hut", reeds: "skiff", rocks: "cairn", willows: "bench" };

  //: The shore along the way, from its seed: stretches of bank, a cove in every third piece with a boardwalk or stones over.
  function shoreline(kit) {
    const T = P.travel(kit, { kinds: Object.keys(TABLE), long: [1300, 2300] });
    const low = [0, 1, 2].map((i) => P.wave(T.rolls("bank", i), 0.004, 3));
    const falls = (u) => P.inner(u, PIECE, 160, 380 + 60 * Math.sin(u * 0.004)) * (250 + 14 * Math.sin(u * 0.03) + 9 * Math.sin(u * 0.071));
    const rise = (kind, u) => (kind === "cove" || kind === "ford" ? falls(u) : P.inner(u, PIECE) * 15 * low[+kind.slice(4)](u));
    const pick = (roll, at, i) => { const g = Math.floor(i / 3); const own = T.rolls("coves", g); return i - g * 3 === Math.floor(own() * 3) ? (own() < 0.62 ? "cove" : "ford") : ""; };
    const ground = T.land("bank", { wide: PIECE, rise, kinds: ["bank0", "bank1", "bank2"], pick });
    const step = PIECE - 160;
    const piece = (x) => ground.piece(Math.floor(x / step));
    const crossed = (one) => one.kind === "cove" || one.kind === "ford";
    const earth = (x) => BANK + ground.at(x);
    const walkAt = (x) => {
      const one = piece(x);
      const u = x - one.x;
      const on = crossed(one) ? ease(WALK[0] - 80, WALK[0], u) * ease(WALK[1] + 80, WALK[1], u) : 0;
      return mix(earth(x) + 14, one.kind === "cove" ? DECK + 8 : BANK + 6, on);
    };
    const C = P.country(kit, T, { own: OWN, table: TABLE, high: earth, scale: 0.92, clear: (x, at, [w]) => earth(x) < BANK + 24 && earth(x + w / 2) < BANK + 60 && earth(x - w / 2) < BANK + 60 && Math.abs(x - at.mid) > 330 });
    const spot = (id, x, more) => ({ id, x, ...more });
    const marks = T.marks("mark", (roll, at) => {
      let x = at.mid + roll.near(120);
      while (earth(x) > BANK + 20 || earth(x + 300) > BANK + 20 || earth(x - 300) > BANK + 20) x += 160; // on firm ground
      const name = LANDMARK[at.kind];
      const main = C.thing(roll, name, x, 1, { flip: false, ...(!["oak"].includes(name) && { y: 26 }), ...(at.kind === "meadow" && { tuft: true }) });
      const dry = { dry: true, secs: [24, 50], acts: (w) => (w.night > 0.7 ? ["nap"] : ["lounge", "rest", "knit", "sketch"]), when: (w) => 0.9 + w.rain * 6 };
      main.spots = {
        bench: () => [spot(`bench ${at.i}`, x, { y: () => earth(x) - 14, pose: "sit", secs: [30, 60], acts: (w) => (w.night > 0.5 ? ["journal", "read"] : ["read", "tea", "snack"]), when: () => 1.3 })],
        log: () => [spot(`log ${at.i}`, x, { y: () => earth(x) + 2, pose: "sit", secs: [30, 60], acts: ["rest", "sketch", "tea"], when: () => 1.2 })],
        oak: () => [spot(`tree ${at.i}`, x + 70, dry), spot(`under ${at.i}`, x - 80, { dry: true, secs: [14, 30], acts: ["look", "meditate", "stretch"], when: (w) => 0.5 + w.rain * 5 })],
        hut: () => [spot(`hut ${at.i}`, x + 20, { ...dry, acts: ["look", "tea", "rest"] })],
      }[name]?.() || [spot(`look ${at.i}`, x - 130, { face: 1, secs: [16, 34], acts: ["look", "stretch"], when: () => 1 })];
      if (main.tuft) main.spots.push(spot(`water ${at.i}`, x - 250, { secs: [8, 12], face: 1, acts: ["plant", "crouch"], when: (w) => (w.night > 0.6 || w.rain > 0.1 ? 0.05 : 1.7 - kit.place.plant.grown), on: () => { kit.place.plant.wet = 1; } }));
      return [main];
    });
    //: What there is to do on a boardwalk, and here and there along the bank.
    const onDeck = (one) => {
      const rings = (x, more) => kit.place.S.rings.add(x, 862, ...more);
      const [mid, i] = [one.x + PIECE / 2, one.i];
      return [
        spot(`end ${i}`, mid + 240, { y: DECK + 11, pose: "sit", secs: [24, 60], acts: ["dangle", "kick"], when: (w) => (w.rain > 0.2 ? 0 : 1.6), on: () => rings(mid + 240, [0.7, 120]), live: (k, g, t) => { if (t - (g.dip || 0) > 5) { g.dip = t; rings(mid + 234 + kit.roll.near(20), [0.6, 110]); } } }),
        spot(`fish ${i}`, mid - 60, { y: DECK + 11, pose: "sit", secs: [30, 60], fish: true, acts: ["fish", "dangle"], when: (w) => (w.rain > 0.5 ? 0 : 1.1) }),
        spot(`stars ${i}`, mid - 330, { secs: [30, 70], acts: ["lie", "stars", "look"], when: (w) => w.stars * 2.4 }),
        spot(`duck ${i}`, mid + 60, { secs: [10, 18], acts: ["crouch", "look"], when: (w) => (w.night > 0.6 ? 0.2 : 1.1) }),
      ];
    };
    const rests = T.row("rests", { step: 760, reach: 0, make: (roll, x, at, i) => {
      const own = x + roll.of(80, 680);
      return [{ x: own, spots: [spot(`rest ${i}`, own, roll.pick([{ secs: [14, 30], acts: ["look", "stretch"], when: () => 0.8 }, { secs: [26, 60], acts: (w) => (w.night > 0.5 ? ["lie", "stars"] : ["meditate", "lie"]), when: (w) => 0.7 + w.stars }, { secs: [12, 24], acts: ["firefly", "look"], when: (w) => (w.night > 0.5 && w.season !== "winter" ? 1.8 : 0.2) }]))] }];
    } });
    const pads = [700, 762, 838].map((y) => T.row(`pads ${y}`, { far: afloat(y), step: 620, reach: 80, make: (roll, x) => (roll() < 0.4 ? L.list(Math.floor(roll.of(3, 9)), () => ({ x: x + roll() * 420, t: roll.of(-0.2, 0.2), f: roll() < 0.24 })) : []) }));
    const shallows = T.row("shallows", { far: afloat(622), step: 1300, reach: 60, make: (roll, x) => [roll() < 0.5 && { x: x + roll() * 1300, flip: roll() < 0.5 }] });
    const isles = T.row("isles", { far: SHARE.isle, step: 1500, reach: 400, make: (roll, x) => [roll() < 0.5 && { x: x + roll() * 900, pic: `isle${Math.floor(roll() * 2)}`, s: roll.of(0.7, 1.15), flip: roll() < 0.5 }] });
    const boughs = T.row("boughs", { far: 1.42, step: 2600, reach: 700, make: (roll, x, at) => [["oaks", "birches", "willows"].includes(at.kind) && roll() < 0.8 && { x: x + roll() * 1700, flip: roll() < 0.5 }] });
    return {
      T, C, ground, earth, walkAt, crossed, marks, rests, onDeck, rise, pads, shallows, isles, boughs, step,
      peaks: T.land("peaks", { far: SHARE.peaks, wide: 2000, kinds: ["peaks"] }), ridge: T.land("ridge", { far: SHARE.ridge, wide: 2100, kinds: ["ridge"] }),
      hills: T.land("hills", { far: SHARE.hills, wide: 1900, kinds: ["hills0", "hills1"] }), shore: T.land("shore", { far: SHARE.shore, wide: 1900, kinds: ["shore0", "shore1", "shore2"], pick: (roll, at, i) => `shore${((i + Math.floor(T.rolls("shores").of(0, 3))) % 3 + 3) % 3}` }),
      fore: T.land("fore", { far: 1.28, wide: 1700, kinds: ["fore0", "fore1"] }),
    };
  }

  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const way = shoreline(kit);
    const { T } = way;
    const flowers = () => way.rests.near(kit.cam.x - 200, kit.cam.x + kit.size[0] + 200).map((one) => [one.x, way.earth(one.x) + 40]).filter(([, y]) => y < 900);
    const under = () => { const trees = way.C.row.near(kit.cam.x - 200, kit.cam.x + kit.size[0] + 200).filter((one) => ["oak", "birches", "willow"].includes(one.name)); const one = trees.length && roll.pick(trees); return one ? [one.x - 190, one.x + 190] : null; };
    const S = {
      stars: L.stars(kit, 380, { line: LINE }), meteors: L.meteors(kit, { onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      rings: L.rings(kit, afloat), fall: L.fall(kit), mist: L.mist(kit, 9, { y: [LINE - 12, LINE + 90], far: SHARE.shore }), near: L.mist(kit, 4, { y: [800, 960], tall: 200, far: 1.1 }),
      flies: L.fireflies(kit, 26, { x: [0, 1900], y: [650, 930], wrap: true }),
      leaves: L.falling(kit, 26, { x: under, y: [330, 520], ground: 880, tints: [[0.82, 0.46, 0.18], [0.86, 0.62, 0.22], [0.68, 0.3, 0.16]] }),
      petals: L.falling(kit, 22, { x: under, y: [330, 520], ground: 880, cell: "petal", size: [5, 9], tints: [[1.1, 0.92, 0.95], [1.12, 1.04, 1.04]] }),
      flutter: L.butterflies(kit, flowers, 5),
    };
    S.flock = L.flock(kit, { when: () => kit.world.night < 0.5 && kit.world.rain < 0.2 });
    S.skein = L.flock(kit, { n: 11, skein: true, size: 20, high: [90, 220], gap: [120, 380], when: () => kit.world.season === "autumn" || kit.world.season === "spring" });
    const day = () => kit.world.night < 0.35 && kit.world.cloud < 0.7;
    const goers = {
      ducks: T.passer({ far: afloat(716), gap: [4, 60], speed: [12, 26], room: 220, when: () => kit.world.night < 0.8, start: () => ({ n: 2 + Math.floor(roll() * 5), p: roll() * 9 }) }),
      rower: T.passer({ far: afloat(646), gap: [30, 160], speed: [9, 15], room: 160 }),
      sail: T.passer({ far: SHARE.isle, gap: [20, 140], speed: [6, 12], room: 120, when: day, start: () => ({ tint: Math.floor(roll() * 2) }) }),
      balloon: T.passer({ far: 0.08, gap: [100, 420], speed: [8, 13], room: 120, when: day, start: () => ({ y: roll.of(150, 250) }) }),
      deer: T.passer({ far: SHARE.shore, gap: [60, 260], speed: [7, 11], room: 60, when: () => kit.world.dark > 0.1 }),
    };
    const jump = L.sometimes(kit, { gap: [9, 34], lasts: [0.9, 1.2], when: () => kit.world.lying < 0.3, start: () => ({ x: roll.of(0.1, 0.9) * kit.size[0], cam: kit.cam.x, y: roll.of(640, 770), s: roll.of(0.7, 1.2), way: roll() < 0.5 ? 1 : -1 }) });
    const plant = { grown: 0.25, wet: 0 };
    const lampLit = () => ease(0.2, 0.42, kit.world.dark);
    //: The lanterns of the boardwalks and the windows of the huts that are in the view, on the ground's measure.
    const lights = () => {
      const [from, to] = [kit.cam.x - 500, kit.cam.x + kit.size[0] + 500];
      const out = way.marks.near(from, to).filter((one) => one.name === "hut").map((one) => ({ x: one.x + 30, y: way.earth(one.x) - 40, reach: 260 }));
      way.ground.each((one, sx) => { if (one.kind === "cove") out.push({ x: sx + kit.cam.x + (one.flip ? PIECE - WALK[1] + 61 : WALK[1] - 61), y: DECK - 52, reach: 330, lantern: true }); });
      return out.slice(0, 4);
    };
    return { S, way, goers, jump, plant, lampLit, lights };
  }

  //: Four tufts by the water that a watering can brings on: a flower more each time.
  function tuft(kit, plant, stage, x0, y0) {
    const { cells } = kit;
    const n = 3 + Math.round(plant.grown * 9);
    for (let i = 0; i < n; i += 1) {
      const tall = (22 + (i * 37) % 30) * (0.5 + plant.grown * 0.8);
      const x = x0 + ((i * 53) % 84) - 42;
      const lean = Math.sin(kit.t * 1.2 + i) * 0.06 * (0.5 + kit.world.gust);
      stage.sprite(kit.sheet, cells.leaf, x, y0 - tall / 2, 6, tall, lean, kit.world.lit([0.42, 0.56, 0.26]));
      if (i / 12 >= plant.grown) continue;
      const tint = kit.world.lit([[0.94, 0.62, 0.42], [0.96, 0.88, 0.6], [0.78, 0.6, 0.86]][i % 3]);
      for (let k = 0; k < 5; k += 1) stage.sprite(kit.sheet, cells.petal, x + lean * 40 + Math.cos(k * 1.257) * 5, y0 - tall + Math.sin(k * 1.257) * 5, 7, 9, k * 1.257 + 1.57, tint);
      stage.sprite(kit.sheet, cells.disc, x + lean * 40, y0 - tall, 4, 4, 0, kit.world.lit([0.96, 0.78, 0.3]));
    }
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, way, plant, lampLit, lights } = me;
    const place = {
      endless: true, line: LINE + 14, mirror: true, S, plant,
      world: { moonlit: 1.75 },
      start: () => ({ x: 800 + roll.near(300) }),
      ground: (x) => ({ y: way.walkAt(x), size: 0.74 }),
      lamps: () => {
        const lit = lampLit();
        return lit > 0.03 ? lights().map((one) => ({ x: one.x - kit.cam.x, y: one.y, reach: one.reach, power: lit * (0.95 + 0.05 * Math.sin(kit.t * 7 + one.x)), colour: [1.5, 0.95, 0.42] })) : [];
      },
      lightOn: (guest) => {
        const near = Math.max(0, ...lights().map((one) => 1 - Math.abs(guest.x - one.x) / one.reach)) ** 1.5 * lampLit();
        return kit.world.lit([1, 1, 1], 0.72).map((v, i) => v + near * [0.62, 0.38, 0.12][i]);
      },
    };
    return way.T.spots(place, (from, to) => {
      const out = [...way.marks.near(from - 400, to + 400), ...way.rests.near(from, to)].flatMap((one) => one.spots);
      for (let i = Math.floor(from / way.step) - 1; i <= Math.floor(to / way.step); i += 1) { const one = way.ground.piece(i); if (one.kind === "cove") out.push(...way.onDeck(one)); }
      return out.filter((one) => one.x > from && one.x < to);
    });
  }

  function pictures(kit, me) {
    const { way } = me;
    const rise = (kind) => (x) => way.rise(kind, x);
    const looks = [
      { tint: [118, 132, 74], heads: [[236, 226, 196], [222, 176, 92], [196, 172, 214]], path: true }, { tint: [126, 130, 78], heads: [[226, 120, 92], [240, 214, 120]], path: true }, { tint: [104, 122, 72], heads: [[176, 186, 226], [240, 236, 226]], path: false },
    ];
    const fore = [1700, 210, (c, r, w, h) => { P.blades(c, w, () => h, { colour: [84, 108, 52], roll: r, tall: 150, many: 0.85, lean: 0.3, wide: 2.8, heads: 0.09, head: (ctx, x, y, q) => (q() < 0.5 ? P.seeds(ctx, x, y, q) : P.bloom([[232, 214, 176], [206, 140, 92], [172, 150, 206]], 6)(ctx, x, y, q)) }); P.feather(c, w, h); }, { front: true }];
    return [
      ["peaks", 2000, 300, (c, r, w, h) => mountains(c, r, w, h, { colour: [112, 122, 146], high: 280, jag: 0.0061 }), { share: 0.7 }],
      ["ridge", 2100, 240, (c, r, w, h) => mountains(c, r, w, h, { colour: [104, 116, 116], high: 200, jag: 0.0043, snow: 0 }), { share: 0.8 }],
      ...[0, 1].map((i) => [`hills${i}`, 1900, 190, (c, r, w, h) => hills(c, r, w, h, { colour: [[92, 114, 82], [104, 114, 76]][i], bumps: 0.0013, high: 150, tall: 17, gap: 5 })]),
      ...[0, 1, 2].map((i) => [`shore${i}`, 1900, 170, shore(i)]), ["isle0", 420, 190, isle], ["isle1", 420, 190, isle],
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ...looks.map((look, i) => [`bank${i}`, PIECE, 250, bank(rise(`bank${i}`), look)]), ["cove", PIECE, 250, bank(rise("cove"), { ...looks[0], path: false })],
      ["jetty", WALK[1] - WALK[0], 140, jetty], ["ford", WALK[1] - WALK[0], 70, ford], ["lantern", 40, 100, lantern],
      ...way.C.pictures(["bench", "cairn"]),
      ["boat", 144, 70, boat], ["sail0", 80, 100, sail([232, 222, 204])], ["sail1", 80, 100, sail([196, 92, 70])], ["balloon", 120, 152, balloon, { share: 1.4 }], ["deer", 90, 80, (c) => { c.translate(4, 12); deer(c); }, { share: 1.4 }], ["heron", 70, 88, heron, { share: 1.4 }],
      ["fore0", ...fore], ["fore1", ...fore],
      ["bough", 760, 280, (c, r) => { const tips = [P.limb(c, 380, -10, Math.PI * 0.86, 300, 18, [84, 70, 62], r, 0.25), P.limb(c, 390, -10, Math.PI * 0.16, 290, 16, [84, 70, 62], r, 0.25), P.limb(c, 384, -10, Math.PI * 0.6, 150, 10, [84, 70, 62], r, 0.3)]; for (const [x, y] of [...tips, [250, 50], [510, 56], [380, 60], [170, 70], [590, 60]]) P.leaves(c, x, y + 14, 62, { colour: [88, 116, 58], roll: r, dab: 7, many: 0.5 }); }, { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { cells } = kit;
    const { S, goers, jump, way } = me;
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
    //: A thing on the water and itself upside down under it.
    function floats(stage, pic, x, y, w, h, { flip = false, alpha = 0.35, season = false, look = {} } = {}) {
      stage.layer(pic, box(flip, x - w / 2, y, w, h * 0.8), { flip: 1, alpha, ripple: [0.05, 0, 0.05], dim: 0.6, season });
      stage.layer(pic, box(flip, x - w / 2, y - h, w, h), { rim: 0.6, season, ...look });
    }
    function swim(stage, t) {
      goers.ducks.draw((head, one) => {
        for (let i = 0; i < one.n; i += 1) {
          const s = i ? 0.58 : 1;
          const x = head - one.way * (i ? 34 + i * 25 : 0);
          const y = 716 + Math.sin((x + kit.cam.x * afloat(716)) * 0.006 + one.p) * 16;
          const big = 44 * s;
          stage.sprite(kit.sheet, cells.duck, x, y + 15 * s, big * one.way, -big * 0.8, 0, kit.world.lit([0.55, 0.6, 0.62]), 0.34);
          stage.sprite(kit.sheet, cells.duck, x, y + Math.sin(t * 1.4 + i) * 1.2, big * one.way, big, 0, kit.world.lit(i ? [1.12, 1, 0.8] : [1, 1, 1]), 1);
          stage.sprite(kit.sheet, cells.streak, x - one.way * 26 * s, y + 8 * s, 4, 44 * s, one.way * 1.52, kit.world.lit([1, 1.05, 1.1]), 0.2);
        }
      });
      jump.draw((q, one) => {
        const x = one.x - (kit.cam.x - one.cam) * afloat(one.y);
        stage.sprite(kit.sheet, cells.fish, x + one.way * q * 70, one.y - Math.sin(q * Math.PI) * 54, 34 * one.s * one.way, 22 * one.s, one.way * (q - 0.5) * 2.1, kit.world.lit([0.62, 0.68, 0.72]));
        if (!one.up) S.rings.add(x + kit.cam.x, one.y, 0.9, 140), (one.up = true);
        if (q > 0.93 && !one.down) S.rings.add(x + kit.cam.x + one.way * 70, one.y, 1.2, 190), (one.down = true);
      });
    }
    //: What is out on the water, the furthest first.
    function water(stage, k, t) {
      const { pictures: pic, world } = k;
      way.isles.each((one, sx) => floats(stage, pic[one.pic], sx, 594, 420 * one.s, 190 * one.s, { flip: one.flip, alpha: 0.45, season: true, look: { fog: [0.06 + world.fog * 0.3, 0, 1] } }));
      goers.sail.draw((x, one) => floats(stage, pic[`sail${one.tint}`], x, 596 + Math.sin(t * 0.7) * 1.2, 62, 78, { flip: one.way < 0 }));
      way.shallows.each((one, sx) => { stage.sprite(k.sheet, cells.disc, sx, 624, 46, 12, 0, world.lit([0.36, 0.38, 0.36]), 1); floats(stage, pic.heron, sx, 624, 42, 53, { flip: one.flip, alpha: 0.3 }); });
      goers.rower.draw((x, one) => floats(stage, pic.boat, x, 650 + Math.sin(t * 0.8) * 1.5, 112, 54, { flip: one.way < 0 }));
      swim(stage, t);
      way.pads.forEach((row, n) => row.each((pad, sx) => {
        const y = [700, 762, 838][n] + Math.sin(t * 0.7 + pad.x) * 1.4;
        const s = 0.4 + (y - 640) / 420;
        stage.sprite(k.sheet, cells.lily, sx, y, 96 * s, 96 * s, pad.t, world.lit([0.36, 0.5, 0.28]), 1 - world.lying);
        if (pad.f && world.season !== "winter") stage.sprite(k.sheet, cells.lotus, sx + 8, y - 15 * s, 46 * s, 46 * s * (1 - world.night * 0.35), 0, world.lit([1, 1, 1]), 1);
      }));
    }
    return { rainbow, water };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, way, goers, plant, lampLit, lights } = me;
    const { rainbow, water } = living(kit, me);
    //: All that stands over the far water, which the water then gives back.
    function above(k, t) {
      const { back: stage, world, pictures: pic } = k;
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
      const range = (row, y, w, h, look) => row.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, y, w, h), look));
      range(way.peaks, LINE - 286, 2000, 300, { fog: [air + 0.36, 0.34, 1.3], rim: 0.35 });
      range(way.ridge, LINE - 224, 2100, 240, { fog: [air + 0.2, 0.36, 1.6], rim: 0.4 });
      goers.balloon.draw((x, one) => stage.layer(pic.balloon, [x - 39, one.y + Math.sin(t * 0.13) * 16, 78, 99], { fog: [0.18, 0, 1], season: false }));
      range(way.hills, LINE - 172, 1900, 190, { fog: [air * 0.75, 0.42, 1.8], rim: 0.5 });
      range(way.shore, LINE - 158, 1900, 170, { fog: [air * 0.42, 0.14, 2], rim: 0.7 });
      goers.deer.draw((x, one) => stage.layer(pic.deer, box(one.way < 0, x - 27, LINE - 52 + Math.abs(Math.sin(t * 2.4)) * -1.6, 54, 48), { fog: [air * 0.4, 0, 1], season: false }));
      const lit = lampLit();
      way.shore.each((one, sx) => {
        const at = (x) => sx + (one.flip ? 1900 - x : x);
        if (lit > 0.02) for (const [x, y] of LIT[one.kind]) {
          stage.sprite(k.sheet, cells.disc, at(x), LINE + 12 - y, 12, 11, 0, [1, 0.78, 0.42], lit);
          stage.sprite(k.sheet, cells.glow, at(x), LINE + 12 - y, 100, 76, 0, [1, 0.66, 0.3], lit * 0.4, 1);
        }
        if (one.kind === "shore0") L.smoke(k, stage, at(924), LINE - 112, { alpha: 0.24 + world.dark * 0.12, tall: 110, size: 26 });
      });
      S.mist(stage, world.mist * 0.9 + world.fog * 0.2 + (world.hour > 4.5 && world.hour < 8 ? 0.35 : 0.05));
    }
    //: The bank, with what stands behind its crest first; then what crosses the coves; then what stands on this side.
    function near(k, t, dt) {
      const { back: stage, world, cam, pictures: pic } = k;
      const coves = [];
      way.ground.each((one, sx) => { if (way.crossed(one)) coves.push([one, sx + (one.flip ? PIECE - WALK[1] : WALK[0])]); });
      const wide = WALK[1] - WALK[0];
      for (const [one, x] of coves) if (one.kind === "cove") stage.layer(pic.jetty, box(one.flip, x, DECK + 38, wide, 140), { flip: 1, alpha: 0.5, ripple: [0.012, 0, 0.05], dim: 0.5, season: false });
      if (k.guest && way.walkAt(k.guest.x) < DECK + 10) k.guest.reflect(stage, { drop: 98, alpha: 0.55 });
      const all = [];
      for (const row of [way.marks, way.C.row]) row.each((one, sx) => all.push([one, sx]));
      for (const [one, sx] of all) if (one.behind) way.C.stand(stage, k, one, sx);
      way.ground.each((one, sx) => stage.layer(pic[one.kind === "ford" ? "cove" : one.kind], box(one.flip, sx, 760, PIECE, 250), { rim: 0.5 }));
      for (const [one, x] of coves) {
        if (one.kind === "ford") stage.layer(pic.ford, box(one.flip, x, BANK - 18, wide, 70), { rim: 0.8, season: false });
        else stage.layer(pic.jetty, box(one.flip, x, DECK - 14, wide, 140), { rim: 0.8, season: false });
      }
      const lit = lampLit();
      for (const one of lights()) {
        const x = one.x - cam.x;
        if (one.lantern) stage.layer(pic.lantern, [x - 9, DECK - 84, 40, 100], { own: lit * 0.7, season: false });
        if (lit < 0.02) continue;
        stage.sprite(k.sheet, cells.glow, x, one.y, one.reach * 0.9, one.reach * 0.9, 0, [1, 0.68, 0.3], 0.55 * lit * (0.94 + 0.06 * Math.sin(t * 6.3 + one.x)), 1);
        //: And in the water beside it, drawn long.
        if (one.lantern) for (const [dy, w, a] of [[70, 120, 0.4], [130, 80, 0.26], [180, 60, 0.16]]) stage.sprite(k.sheet, cells.glow, x + 21 + Math.sin(t * 1.3 + dy) * 5, DECK + dy, w, 26, 0, [1, 0.62, 0.26], a * lit, 1);
      }
      plant.wet = Math.max(0, plant.wet - dt * 0.08);
      plant.grown = clamp(plant.grown + plant.wet * dt * 0.012 + world.rain * dt * 0.0012 - (world.season === "winter" ? dt * 0.002 : 0), 0.12, 1);
      for (const [one, sx] of all) if (!one.behind) {
        way.C.stand(stage, k, one, sx, { look: one.name === "hut" ? { own: lit * 0.12, season: false } : {} });
        if (one.name === "hut" && lit > 0.02) for (const dx of [3, 34]) stage.sprite(k.sheet, cells.disc, sx + (dx + 14 - 7) * 0.92, way.earth(one.x) + 26 - 74 * 0.92, 24, 34, 0, [1, 0.76, 0.4], lit * 0.8);
        if (one.tuft) tuft(kit, plant, stage, sx - 200, way.earth(one.x - 200) + 8);
      }
      k.guest?.shadow(stage);
      if (k.guest?.spot?.fish && t - (me.fish || 0) > 18) {
        me.fish = t;
        S.rings.add(k.guest.x - 70, 880, 0.8, 130);
      }
    }
    return {
      frame(k, t, dt) {
        const { back: stage, world, cam } = k;
        stage.over(() => above(k, t));
        const { sky, light } = world;
        const lampAt = world.night > 0.6 ? world.moon : world.sun;
        stage.water({ line: LINE + 8, go: cam.x * 0.00139, deep: sky.top.map((v, i) => v * 0.45 + light.amb[i] * 0.07), near: mix([0.03, 0.07, 0.08], sky.mid.map((v) => v * 0.34), 0.55), glint: world.night > 0.6 ? [0.86, 0.94, 1.08] : mix(sky.glow, [1, 0.96, 0.88], 0.5), sun: [lampAt.x, lampAt.y, sky.sun[2] * ease(-0.05, 0.08, lampAt.up), 0], rough: 0.5 + world.gust * 0.55 + world.rain * 0.4, rings: S.rings.now(), ice: ease(0.55, 0.9, world.lying) * 0.8 });
        S.rings.rain(stage, world.rain, LINE + 40, 990);
        water(stage, k, t);
        near(k, t, dt);
      },
      fore(k, t, dt) {
        const { front: stage, world, pictures: pic, frontSheet: sheet } = k;
        S.flutter(stage, (1 - world.night) * (1 - clamp(world.rain * 3)) * (world.season === "winter" ? 0 : 1), sheet);
        S.leaves(stage, world.light.season[0], sheet, dt);
        S.petals(stage, world.season === "spring" ? 0.8 * (1 - world.rain) : 0, sheet, dt);
        S.flies.draw(stage, world.night * (world.season === "winter" ? 0 : 1) * (1 - world.rain), sheet);
        S.near(stage, world.fog * 0.55, sheet);
        way.fore.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 838, 1700, 210), { sway: [8 + world.gust * 20, 0.008, 1.1, 1.6], rim: 0.5, dim: 0.62 }));
        way.boughs.each((one, sx) => stage.layer(pic.bough, box(one.flip, sx - 380, -30, 760, 280), { sway: [5 + world.gust * 10, 0.01, 0.8, -0.8], dim: 0.55, rim: 0.4 }));
        S.fall(stage, sheet);
      },
    };
  }

  screensaverPlaces.lake = (kit) => {
    const me = state(kit);
    return Object.assign(ways(kit, me), { paint: () => pictures(kit, me) }, moving(kit, me));
  };
})();
