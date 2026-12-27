// screensaver-night.js: Night hill (L-general-4650). It is meant to feel like staying up late to see if anything falls:
// a hill above a sleeping valley, a fire, a tent with its lamp on, far too many stars, and now and then a slow aurora.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, ease, box } = P;
  const LINE = 640;
  const HILL = 842; // where the hill's crest runs, before it rises or falls
  const [PIECE, VALLEY, RIDGE] = [1800, 2240, 1640]; // one painted piece of each

  //: Curtains of light: each hangs from a slow fold, its rays run along it, and most of the sky has none.
  const AURORA_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float time, power, turn, wide;
void main(){ vec3 c = vec3(0.0);
  for (int i = 0; i < 3; i++) { float s = float(i) * 1.7 + turn; float x = uv.x * 1.5 * wide + s;
    float fold = texture(noise, vec2(x * 0.1 + time * 0.0021, s * 0.37 + time * 0.0012)).r;
    float foot = 0.4 + (fold - 0.5) * 0.8 + float(i) * 0.06; float up = foot - uv.y;
    //: Most of it is dark, and costs nothing more.
    float there = smoothstep(0.4, 0.68, texture(noise, vec2(x * 0.06 - time * 0.0019, s * 0.7 + 0.3)).r);
    if (there < 0.01 || up < -0.01 || uv.y > 0.72) continue;
    //: Rays lean, and have no hard side: a broad light with a soft edge and fine streaks in it, spaced evenly whatever the fold.
    float along = x * 0.8 + up * sin(s * 2.7 + time * 0.006) * 0.3 + time * 0.004, broad = 0.0;
    for (int j = -1; j < 2; j++) broad += texture(noise, vec2(along + float(j) * 0.045, s + time * 0.003)).g / 3.0;
    float fine = texture(noise, vec2(along * 2.3, s + 0.4 + time * 0.005)).g;
    float ray = smoothstep(0.3, 0.72, broad) * (0.5 + 0.6 * smoothstep(0.25, 0.75, fine));
    float b = smoothstep(-0.01, 0.075, up) * exp(-max(up, 0.0) * mix(8.5, 3.4, ray)) * (0.3 + ray) * there;
    c += b * mix(vec3(0.16, 0.72, 0.42), vec3(0.46, 0.2, 0.44), smoothstep(0.08, 0.42, up)); }
  c *= power * smoothstep(0.72, 0.5, uv.y); o = vec4(c, 0.0); }`;

  // --- what is painted ----------------------------------------------------------
  //: The river of stars: dust along a slant, dark lanes through it.
  function* milky(ctx, roll, w, h) {
    ctx.translate(w / 2, h / 2);
    ctx.rotate(-0.62);
    const line = P.wave(roll, 0.006, 4);
    for (let i = 0; i < 340; i += 1) {
      const x = roll.near(w * 0.75);
      const k = Math.exp(-((x / (w * 0.42)) ** 2));
      P.glow(ctx, x, line(x) * 30 + roll.near(46) * roll(), roll.of(24, 96), roll.pick([[150, 164, 210], [196, 178, 186], [122, 142, 196]]), 0.055 * k);
    }
    yield;
    for (let i = 0; i < 5200; i += 1) {
      const x = roll.near(w * 0.8);
      const y = line(x) * 30 + roll.near(130) * roll() ** 1.7;
      P.disc(ctx, x, y, roll.of(0.3, roll() < 0.05 ? 1.5 : 0.9), css(roll.pick([[255, 255, 255], [206, 220, 255], [255, 232, 206]]), roll.of(0.15, 0.75)));
    }
    yield;
    ctx.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 420; i += 1) { const x = roll.near(w * 0.55); P.glow(ctx, x, line(x + 300) * 34 + 8 + roll.near(12), roll.of(8, 24), [0, 0, 0], 0.13); }
  }
  function range(ctx, roll, w, h, colour, high, bumps) {
    const line = P.wave(roll, bumps, 6);
    P.land(ctx, w, h, (x) => h - high * (0.3 + 0.7 * P.inner(x, w, 160, 700) * (0.6 + 0.4 * line(x))), { colour, foot: tone(colour, 0.8), roll, strokes: 1, step: 3 });
    P.feather(ctx, w, h);
  }
  //: The valley: fields, a river, a village about a church (`houses`) or a lake, woods.
  const valley = (houses, lake) => function* (ctx, roll, w, h) {
    P.land(ctx, w, h, (x) => 40 + P.inner(x, w) * Math.sin(x * 0.0016 + (lake ? 2 : 0)) * 14, { colour: [86, 104, 92], foot: [58, 74, 66], roll, strokes: 1.6 });
    yield;
    for (let i = 0; i < 46; i += 1) {
      const [x, y] = [roll() * w, roll.of(62, h - 10)];
      const colour = roll.pick([[96, 112, 84], [112, 116, 84], [78, 98, 86]]);
      P.shape(ctx, css(colour, 0.35), () => { const r = roll.of(60, 190); ctx.moveTo(x, y); ctx.lineTo(x + r, y - 5); ctx.lineTo(x + r * 1.2, y + r * 0.09); ctx.lineTo(x + r * 0.1, y + r * 0.11); });
    }
    ctx.beginPath();
    ctx.moveTo(-10, 120);
    ctx.bezierCurveTo(500, 120, 900, roll.of(150, 190), 1300, roll.of(90, 150));
    ctx.bezierCurveTo(1700, 72, 1800, 120, w + 10, 120);
    ctx.lineWidth = 13;
    ctx.strokeStyle = css([150, 176, 204], 0.9);
    ctx.stroke();
    if (lake) P.disc(ctx, lake, 134, 330, css([146, 172, 200]), 21);
    P.wood(ctx, w, (x) => 60 + P.inner(x, w) * Math.sin(x * 0.0016) * 14 + 12, { colour: [60, 78, 74], roll, tall: 22, gap: 11 });
    yield;
    if (lake) for (let i = 0; i < 90; i += 1) { const x = lake + roll.near(520); P.pine(ctx, x, 160 + roll.of(0, 26), roll.of(14, 26), { roll, colour: [54, 74, 68] }); }
    for (const { x, y, s } of houses) {
      P.shape(ctx, css([74, 76, 88]), () => { ctx.rect(x - s, y - s * 0.9, s * 2, s * 0.95); });
      P.shape(ctx, css([50, 50, 62]), () => { ctx.moveTo(x - s * 1.25, y - s * 0.85); ctx.lineTo(x, y - s * 1.8); ctx.lineTo(x + s * 1.25, y - s * 0.85); });
    }
    const church = houses.length > 20 && houses[0].x;
    if (church) P.shape(ctx, css([66, 68, 80]), () => { ctx.rect(church - 6, 76, 13, 44); ctx.moveTo(church - 9, 78); ctx.lineTo(church + 0.5, 46); ctx.lineTo(church + 10, 78); });
    P.feather(ctx, w, h);
  };
  //: The nearer ridge, wooded as `trees` says.
  const ridge = (trees) => function* (ctx, roll, w, h) {
    const line = P.wave(roll, 0.0017, 4);
    const top = (x) => h - 62 - P.inner(x, w) * (30 + 60 * line(x));
    const many = { pines: 1, mixed: 0.55, bare: 0.13 }[trees];
    let planted = 0;
    for (let x = 100; x < w - 100; x += roll.of(9, 24)) if (roll() < many) {
      if (trees === "mixed" && roll() < 0.6) P.broadleaf(ctx, x, top(x) + 8, roll.of(60, 120), { roll, colour: [58, 76, 62], many: 0.7 });
      else P.pine(ctx, x, top(x) + 10, roll.of(58, 156), { roll, colour: [46, 66, 64] });
      if (++planted % 5 === 0) yield;
    }
    P.land(ctx, w, h, top, { colour: [54, 70, 60], roll, strokes: 1.2 });
    if (trees === "bare") for (let i = 0; i < 9; i += 1) { const x = roll.of(180, w - 180); P.stone(ctx, x, top(x) + 12, roll.of(40, 110), roll.of(24, 60), { roll, colour: [96, 100, 106], moss: 0.3 }); }
    P.feather(ctx, w, h);
  };
  const hill = (rise, grass, flowers, thick) => function* (ctx, roll, w, h) {
    const top = (x) => HILL - 760 + rise(x);
    P.land(ctx, w, h, top, { colour: tone(grass, 1.07), foot: [58, 60, 48], roll, strokes: 2.4 });
    yield;
    P.blades(ctx, w, (x) => top(x) + 3, { colour: grass, roll, tall: 17, many: 1.8 });
    yield;
    P.blades(ctx, w, (x) => top(x) + roll.of(26, 120), { colour: tone(grass, 0.92), roll, tall: 25, many: 2.4, heads: thick, head: P.bloom(flowers, 3) });
    P.feather(ctx, w, h);
  };
  //: The trodden ring about the fire and its stones: those behind the flames, then those before them.
  const ring = (front) => (ctx, roll) => {
    if (!front) P.disc(ctx, 160, 34, 150, css([96, 80, 62], 0.75), 20);
    for (let a = 0.3; a < 6.4; a += 0.62) if (Math.sin(a) > 0.25 === front) P.stone(ctx, 160 + Math.cos(a) * 50, 39 + Math.sin(a) * 9, roll.of(20, 30), roll.of(12, 18), { roll, moss: 0 });
  };
  function log(ctx, roll) {
    P.boards(ctx, 6, 6, 148, 30, { colour: [112, 86, 64], roll, wide: 8, across: true });
    P.disc(ctx, 154, 21, 8, css([184, 150, 110]), 15);
    P.disc(ctx, 154, 21, 4.6, css([146, 112, 80]), 9);
  }
  // Things on the hill between one camp and the next.
  function pines(ctx, roll, w, h) {
    for (const [x, tall] of [[0.24, 0.72], [0.74, 0.8], [0.5, 0.97]]) P.pine(ctx, w * x + roll.near(16), h - 8, h * tall * roll.of(0.86, 1), { roll, colour: [52, 78, 66] });
  }
  function birches(ctx, roll, w, h) {
    for (const x of [0.36, 0.64]) P.broadleaf(ctx, w * x + roll.near(14), h - 8, h * roll.of(0.72, 0.9), { roll, colour: [104, 124, 74], bark: [188, 184, 176], many: 0.55, lean: roll.near(0.07) });
  }
  function menhirs(ctx, roll, w, h) {
    for (const [x, tall] of [[70, 150], [196, 214], [330, 172], [440, 96]]) {
      const [t, c] = [tall * roll.of(0.86, 1.1), tone([128, 130, 136], roll.of(0.85, 1.05))];
      const lean = roll.near(12);
      const g = ctx.createLinearGradient(x - 30, 0, x + 34, 0);
      g.addColorStop(0, css(tone(c, 1.2)));
      g.addColorStop(1, css(tone(c, 0.55)));
      P.shape(ctx, g, () => { ctx.moveTo(x - 32, h - 4); ctx.quadraticCurveTo(x - 36 + lean, h - t * 0.6, x - 22 + lean, h - t + 10); ctx.quadraticCurveTo(x + lean, h - t - 12, x + 20 + lean, h - t + 16); ctx.quadraticCurveTo(x + 34 + lean * 0.6, h - t * 0.5, x + 33, h - 4); });
      for (let i = 0; i < 90; i += 1) P.disc(ctx, x + lean * 0.5 + roll.near(28), h - 8 - roll() * (t - 26), roll.of(0.8, 4), css(roll() < 0.4 ? [150, 156, 112] : tone(c, roll.of(0.6, 1.4)), 0.35), roll.of(0.8, 2.4));
    }
    P.fade(ctx, w, h, 10);
  }
  function wall(ctx, roll, w, h) {
    for (let row = 0; row < 4; row += 1) for (let x = 14; x < w - 20;) {
      const long = roll.of(24, 50);
      if (row < 3 || roll() < 0.86) P.stone(ctx, x + long / 2, h - 4 - row * 19, long + 5, 22, { roll, colour: tone([124, 124, 126], roll.of(0.78, 1.1)), moss: 0.5 });
      x += long;
    }
    P.fade(ctx, w, h, 8);
  }
  function bench(ctx, roll) {
    for (const x of [22, 150]) P.line(ctx, [[x, 74], [x, 36]], 9, css([84, 66, 52]));
    P.boards(ctx, 6, 30, 164, 10, { colour: [124, 96, 70], roll, wide: 5, across: true });
    P.boards(ctx, 6, 2, 164, 13, { colour: [118, 92, 68], roll, wide: 7, across: true });
    for (const x of [22, 150]) P.line(ctx, [[x, 34], [x, 4]], 6, css([84, 66, 52]));
  }
  function cairn(ctx, roll) {
    let y = 146;
    for (const wide of [104, 84, 70, 54, 40, 26]) { P.stone(ctx, 60 + roll.near(5), y, wide, wide * 0.32 + 8, { roll, colour: tone([134, 130, 126], roll.of(0.82, 1.1)), moss: 0.3 }); y -= wide * 0.26 + 6; }
  }
  function gorse(ctx, roll, w, h) {
    for (const [x, r] of [[60, 40], [130, 54], [196, 36]]) P.leaves(ctx, x, h - r * 0.7, r, { colour: [84, 104, 62], roll, dab: 3, many: 0.9 });
    for (let i = 0; i < 130; i += 1) { const x = roll.of(26, 226); P.disc(ctx, x, h - roll.of(10, 86 - Math.abs(x - 130) * 0.4), 2.2, css([232, 196, 84], 0.9), 1.7); }
    P.fade(ctx, w, h, 8);
  }
  function tent(ctx, roll) {
    const cloth = roll.pick([[206, 152, 98], [150, 160, 110], [196, 120, 92], [126, 150, 168]]);
    const g = ctx.createLinearGradient(40, 0, 330, 0);
    g.addColorStop(0, css(tone(cloth, 0.84)));
    g.addColorStop(0.45, css(cloth));
    g.addColorStop(1, css(tone(cloth, 0.58)));
    P.shape(ctx, g, () => { ctx.moveTo(8, 206); ctx.quadraticCurveTo(90, 120, 126, 12); ctx.lineTo(236, 28); ctx.quadraticCurveTo(290, 130, 348, 204); });
    P.shape(ctx, css(tone(cloth, 1.12)), () => { ctx.moveTo(8, 206); ctx.quadraticCurveTo(90, 120, 126, 12); ctx.quadraticCurveTo(170, 120, 216, 208); });
    P.shape(ctx, css([98, 60, 44]), () => { ctx.moveTo(88, 207); ctx.quadraticCurveTo(116, 130, 126, 44); ctx.quadraticCurveTo(144, 140, 160, 207); });
    P.shape(ctx, css(tone(cloth, 1.24)), () => { ctx.moveTo(126, 44); ctx.quadraticCurveTo(144, 140, 160, 207); ctx.lineTo(178, 207); ctx.quadraticCurveTo(150, 130, 126, 44); });
    P.line(ctx, [[126, 14], [236, 30]], 3, css([150, 104, 70]));
    for (const line of [[[126, 14], [-2, 210]], [[236, 30], [372, 208]]]) P.line(ctx, line, 1.4, css([200, 190, 168], 0.8));
    for (let i = 0; i < 26; i += 1) { const x = roll.of(170, 320); P.line(ctx, [[x, 60 + (x - 170) * 0.8], [x + 10, 200]], roll.of(1, 4), css([255, 220, 170], 0.05)); }
  }
  function scope(ctx, roll) {
    for (const x of [14, 62, 104]) P.line(ctx, [[62, 78], [x, 176]], 4.4, css([124, 96, 70]));
    ctx.translate(62, 72);
    ctx.rotate(-0.62);
    const g = ctx.createLinearGradient(0, -13, 0, 13);
    g.addColorStop(0, css([214, 190, 140]));
    g.addColorStop(0.5, css([160, 128, 80]));
    g.addColorStop(1, css([84, 64, 44]));
    ctx.fillStyle = g;
    ctx.fillRect(-52, -8, 60, 16);
    ctx.fillRect(4, -11, 62, 22);
    ctx.fillStyle = css([70, 56, 48]);
    for (const [x, y, w, h] of [[-62, -5, 12, 10], [2, -12, 5, 24], [62, -13, 8, 26]]) ctx.fillRect(x, y, w, h);
    void roll;
  }
  function oak(ctx, roll) {
    ctx.translate(40, 0); // room for the crown on every start
    P.broadleaf(ctx, 230, 580, 560, { colour: [74, 96, 62], roll });
    P.line(ctx, [[228, 404], [126, 386], [40, 392]], 9, css([86, 72, 60]));
  }
  function owl(ctx) {
    const c = [142, 120, 98];
    //: The tail behind the branch, the body tapering to it, two folded wings, and streaks down a pale breast.
    P.shape(ctx, css(tone(c, 0.6)), () => { ctx.moveTo(18, 48); ctx.lineTo(20, 62); ctx.lineTo(28, 62); ctx.lineTo(30, 48); });
    P.shape(ctx, css([196, 176, 146]), () => { ctx.moveTo(24, 14); ctx.bezierCurveTo(48, 20, 40, 50, 27, 56); ctx.lineTo(21, 56); ctx.bezierCurveTo(8, 50, 0, 20, 24, 14); });
    for (const [x, y] of [[24, 30], [19, 33], [29, 33], [22, 39], [27, 40], [18, 43], [30, 43], [24, 47]]) P.line(ctx, [[x, y], [x, y + 4.5]], 1.5, css(tone(c, 0.55)));
    for (const k of [-1, 1]) {
      P.shape(ctx, css(tone(c, k < 0 ? 0.95 : 0.76)), () => { ctx.moveTo(24 + k * 11, 21); ctx.bezierCurveTo(24 + k * 22, 28, 24 + k * 18, 48, 24 + k * 6, 57); ctx.bezierCurveTo(24 + k * 10, 44, 24 + k * 8, 32, 24 + k * 11, 21); });
      for (let i = 0; i < 3; i += 1) P.line(ctx, [[24 + k * (12 + i), 31 + i * 6], [24 + k * (15 - i * 1.4), 36 + i * 6]], 1.1, css(tone(c, 1.35), 0.8));
      P.line(ctx, [[24 + k * 4, 54], [24 + k * 4.4, 58]], 3, css([176, 134, 78]));
    }
    //: The head: broad, two tufts swept out, and the pale dish round each eye.
    P.shape(ctx, css(tone(c, 1.05)), () => { ctx.moveTo(8, 3); ctx.quadraticCurveTo(15, 8, 24, 7); ctx.quadraticCurveTo(33, 8, 40, 3); ctx.bezierCurveTo(43, 14, 39, 27, 24, 28); ctx.bezierCurveTo(9, 27, 5, 14, 8, 3); });
    for (const k of [-1, 1]) { P.disc(ctx, 24 + k * 7, 16, 8.4, css(tone(c, 0.7))); P.disc(ctx, 24 + k * 7, 16, 7.3, css([222, 206, 180])); }
    P.line(ctx, [[17, 7], [24, 13], [31, 7]], 2, css([226, 212, 186]));
    P.shape(ctx, css([206, 156, 84]), () => { ctx.moveTo(21.6, 17); ctx.lineTo(26.4, 17); ctx.lineTo(24, 24); });
  }
  //: The fox, twice: the two halves of its walk.
  const fox = (step) => (ctx) => {
    const c = [204, 112, 58];
    for (const [x, k] of [[40, 1], [48, -1], [88, -1], [96, 1]]) P.line(ctx, [[x, 38], [x + k * step * 7, 52], [x + k * step * 9, 66]], 5, css(k * step > 0 ? tone(c, 0.55) : [66, 44, 40]));
    P.disc(ctx, 68, 34, 36, css(c), 13);
    P.disc(ctx, 72, 41, 27, css([226, 196, 166]), 5);
    P.shape(ctx, css(c), () => { ctx.moveTo(36, 28); ctx.bezierCurveTo(10, 18, -4, 44, 4, 58); ctx.bezierCurveTo(16, 60, 30, 50, 42, 40); });
    P.disc(ctx, 7, 54, 6, css([240, 226, 206]), 7, 0.4);
    P.disc(ctx, 106, 22, 13, css(c), 10.5);
    P.shape(ctx, css(c), () => { ctx.moveTo(112, 16); ctx.lineTo(131, 27); ctx.lineTo(110, 31); });
    P.shape(ctx, css([240, 226, 206]), () => { ctx.moveTo(108, 27); ctx.lineTo(128, 28); ctx.lineTo(108, 32); });
    for (const x of [98, 109]) P.shape(ctx, css([92, 54, 40]), () => { ctx.moveTo(x - 5, 14); ctx.lineTo(x - 1, 0); ctx.lineTo(x + 5, 13); });
    P.disc(ctx, 113, 21, 1.8, "#171012");
    P.disc(ctx, 130, 27, 2.2, "#171012");
  };

  // --- the place ----------------------------------------------------------------
  //: What stands on the hill: its picture's size, where its foot is in it, and how far down the slope it may stand.
  const THINGS = { oak: [540, 590, 584], pines0: [420, 460, 450], pines1: [420, 460, 450], birches: [560, 430, 420], menhirs: [510, 236, 228], wall: [640, 92, 82], bench: [176, 80, 74], cairn: [120, 156, 148], gorse0: [260, 110, 104], gorse1: [260, 110, 104], tent: [376, 214, 206], scope: [132, 178, 168], log: [170, 40, 34] };
  const BEHIND = new Set(["oak", "pines", "birches"]);
  const SCATTER = {
    camp: [["gorse", 0.5]], pines: [["pines", 2.1], ["gorse", 0.3]], birches: [["birches", 1.7], ["pines", 0.3]], stones: [["gorse", 0.7]],
    wall: [["wall", 0.9], ["pines", 0.25]], oaks: [["oak", 0.9], ["gorse", 0.4]], heath: [["gorse", 1.7], ["pines", 0.12]], lookout: [["gorse", 0.4], ["birches", 0.2]],
  };
  const LANDMARK = { stones: "menhirs", lookout: "bench", heath: "cairn", wall: "cairn", pines: "log", oaks: "log" };

  //: The hill along the way, from its seed: a camp, then country between, then another camp.
  function hillside(kit) {
    const T = P.travel(kit, { kinds: ["pines", "stones", "wall", "oaks", "heath", "birches", "lookout"], long: [1500, 2300], home: ["camp", 3] });
    const low = [0, 1, 2].map((i) => P.wave(T.rolls("hill", i), 0.0009, 3));
    const rise = (kind, u) => P.inner(u, PIECE) * 40 * low[+kind.slice(4)](u);
    const ground = T.land("hill", { wide: PIECE, rise, kinds: ["hill0", "hill1", "hill2"], pick: (roll, at) => (at.kind === "heath" ? "hill2" : "") });
    const hillAt = (x) => HILL + ground.at(x);
    const pictured = (roll, name) => (name === "pines" || name === "gorse" ? name + (roll() < 0.5 ? 0 : 1) : name);
    const thing = (roll, name, x, s = 1, more = {}) => ({ pic: pictured(roll, name), x, s, y: BEHIND.has(name) ? 5 : roll.of(14, 60), flip: roll() < 0.5, behind: BEHIND.has(name), p: roll() * 9, ...more });
    //: One camp: the fire, and about it the tent, the telescope and a tree, never twice in the same places.
    const camp = (roll, at) => {
      const face = roll() < 0.5 ? 1 : -1;
      const fire = at.mid + roll.near(200);
      const [tent, scope, tree] = [fire - face * roll.of(540, 720), fire + face * roll.of(420, 560), fire + face * roll.of(820, 960)];
      const spot = (id, x, more) => ({ id: `${id} ${at.i}`, x, ...more });
      const one = { x: fire, fire: true, spots: [
        spot("log", fire - 190, { y: () => hillAt(fire - 190) - 4, pose: "sit", secs: [30, 80], acts: ["tea", "rest", "daydream"], when: () => 1.6 }),
        spot("lie", fire + face * 270, { secs: [50, 120], acts: ["lie"], when: () => 1.6 + kit.place.power() * 2 }),
        spot("feed", fire + 96, { face: -1, secs: [6, 10], acts: ["crouch"], when: () => 3 - kit.place.S.fed * 3, on: () => { kit.place.S.fed = Math.min(1.6, kit.place.S.fed + 0.8); kit.place.S.burst = kit.t; } }),
        spot("scope", scope - 62, { face: 1, secs: [24, 60], acts: ["stars", "look"], when: () => 1.4 }),
        spot("tent", tent + 60, { face: -1, secs: [16, 34], acts: ["yawn", "nap", "read"], when: () => 0.8 }),
        spot("dance", fire + face * 130, { secs: [10, 18], acts: ["dance"], when: () => kit.place.power() * 0.9 }),
      ] };
      return [one, thing(roll, "log", fire - 190, 1, { y: 22, flip: false }), thing(roll, "tent", tent, 1, { y: 26, flip: false, tent: true }),
        thing(roll, "scope", scope, 1, { y: 26, flip: false }), roll() < 0.75 && thing(roll, roll.pick(["oak", "oak", "pines", "birches"]), tree, roll.of(0.9, 1.05), { owl: roll() < 0.7 })];
    };
    const marks = T.marks("mark", (roll, at) => {
      if (at.kind === "camp") return camp(roll, at);
      const name = LANDMARK[at.kind];
      if (!name) return [];
      const main = thing(roll, name, at.mid + roll.near(150), 1, { y: 24, flip: name === "menhirs" && roll() < 0.5 });
      main.spots = [name === "bench" ? { id: `bench ${at.i}`, x: main.x, y: () => hillAt(main.x) - 18, pose: "sit", secs: [30, 80], acts: ["rest", "daydream", "read"], when: () => 1.4 } : { id: `look ${at.i}`, x: main.x - THINGS[main.pic][0] / 2 - 40, face: 1, secs: [16, 34], acts: ["look", "stars"], when: () => 1.1 }];
      return [main];
    });
    const things = T.row("things", { step: 480, reach: 700, make: (roll, x, at) => SCATTER[at.kind]
      .flatMap(([name, many]) => L.list(Math.floor(many + roll()), () => thing(roll, name, x + roll() * 480, name === "wall" ? 1 : roll.of(0.7, 1.15), name === "oak" ? { owl: roll() < 0.35 } : {})))
      .filter((one) => Math.abs(one.x - at.mid) > (at.kind === "camp" ? 1000 : 420)).sort((a, b) => a.y - b.y) });
    const rests = T.row("rests", { step: 900, reach: 0, make: (roll, x, at, i) => [{ x: x + 450, spots: [{ id: `rest ${i}`, x: x + roll.of(100, 800), ...roll.pick([{ secs: [14, 34], acts: ["look", "stars", "stretch"], when: () => 0.9 }, { secs: [50, 120], acts: ["lie"], when: () => 0.8 + kit.place.power() * 2 }]) }] }] });
    const village = ["valley0", "valley1"].map((name, i) => {
      const roll = T.rolls(name);
      const mid = roll.of(700, 1500);
      return L.list(i ? 12 : 34, () => ({ x: mid + roll.near(330) * roll(), y: 122 + roll.near(24), s: roll.of(7, 12), p: roll() * 900, on: roll.of(120, 520) }));
    });
    return {
      T, ground, hillAt, rise, marks, things, rests, village,
      far: T.land("far", { far: 0.08, wide: 1900, kinds: ["far"] }), mid: T.land("mid", { far: 0.14, wide: 2050, kinds: ["mid"] }),
      valley: T.land("valley", { far: 0.32, wide: VALLEY, kinds: ["valley0", "valley1", "valley2"], pick: (roll, at, i) => `valley${((i + T.rolls("valleys").of(0, 3) | 0) % 3 + 3) % 3}` }),
      ridge: T.land("ridge", { far: 0.62, wide: RIDGE, kinds: ["ridge0", "ridge1", "ridge2"], pick: (roll, at) => ({ pines: "ridge0", birches: "ridge1", oaks: "ridge1", heath: "ridge2", stones: "ridge2" })[at.kind] }),
      fore: T.land("fore", { far: 1.36, wide: 1700, kinds: ["fore0", "fore1"] }),
    };
  }

  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const way = hillside(kit);
    const S = {
      stars: L.stars(kit, 520, { line: LINE }),
      meteors: L.meteors(kit, { gap: [7, 46], line: 430, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      mist: L.mist(kit, 8, { y: [650, 730], tall: 80, far: 0.34 }), flies: L.fireflies(kit, 16, { x: [0, 1900], y: [760, 900], wrap: true }),
      train: way.T.passer({ far: 0.32, gap: [70, 240], speed: [34, 50], room: 260, start: () => ({ cars: 5 + Math.floor(roll() * 5) }) }),
      fox: way.T.passer({ gap: [200, 700], speed: [44, 60], room: 100 }),
      comet: L.sometimes(kit, { gap: [700, 2600], lasts: [240, 420], start: () => ({ x: roll.of(0.2, 0.7), y: roll.of(110, 260), a: roll.of(-0.5, 0.2) }) }),
      satellite: L.sometimes(kit, { gap: [50, 160], lasts: [38, 60], start: () => ({ y: roll.of(60, 300), a: roll.of(-0.2, 0.2), way: roll() < 0.5 ? 1 : -1 }) }),
      bats: L.flock(kit, { n: 4, gap: [50, 150], size: 15, tint: [0.05, 0.05, 0.08] }),
      sparks: [], fed: 1, spin: roll.of(-0.6, 1.2),
    };
    const beat = () => (0.84 + 0.1 * Math.sin(kit.t * 7.7) * Math.sin(kit.t * 3.1) + 0.05 * Math.sin(kit.t * 17)) * (0.75 + S.fed * 0.35);
    //: The aurora comes for a few minutes at a time, in a sky that is clear enough.
    const power = () => ease(0.12, 0.62, 0.5 + 0.5 * Math.sin(kit.t * 0.0135 + S.spin) + 0.18 * Math.sin(kit.t * 0.005)) * (1 - kit.world.cloud);
    const tentOn = () => ease(-0.5, 0.1, Math.sin(kit.t * 0.011 + 2 + S.spin));
    const near = (what) => way.marks.near(kit.cam.x - 500, kit.cam.x + kit.size[0] + 500).filter((one) => one[what]);
    const green = [0.05, 0.16, 0.1];
    return { S, way, beat, power, tentOn, near, green };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, way, beat, power, tentOn, near, green } = me;
    const place = {
      endless: true, line: LINE, S, power,
      world: { sky: ["clear", "fair", "mist"], hour: "night" },
      start: () => ({ x: way.marks.near(-900, 4000).find((one) => one.fire).x + (roll() < 0.5 ? -roll.of(180, 280) : roll.of(180, 260)) }), // clear of the fire
      ground: (x) => ({ y: way.hillAt(x) + 26, size: 0.9 }),
      lamps: ({ cam }) => [
        ...near("fire").slice(0, 2).map((one) => ({ x: one.x - cam.x, y: 800, reach: 480, power: beat(), colour: [1.5, 0.72, 0.28] })),
        ...near("tent").slice(0, 2).map((one) => ({ x: one.x - cam.x, y: 780, reach: 300, power: tentOn(), colour: [0.8, 0.5, 0.24] })),
      ],
      lightOn: (guest) => {
        const by = (what, reach) => Math.max(0, ...way.marks.near(guest.x - reach, guest.x + reach).filter((one) => one[what]).map((one) => 1 - Math.abs(guest.x - one.x) / reach)) ** 1.3;
        const [fire, tent, sky] = [by("fire", 520) * beat(), by("tent", 320) * tentOn(), power()];
        return [0.36, 0.42, 0.58].map((v, i) => v + fire * [0.78, 0.42, 0.18][i] + tent * [0.4, 0.26, 0.12][i] + sky * green[i]);
      },
    };
    return way.T.spots(place, (from, to) => [...way.marks.near(from - 700, to + 700), ...way.rests.near(from, to)].flatMap((one) => one.spots || []).filter((spot) => spot.x > from && spot.x < to));
  }

  function pictures(kit, me) {
    const { way } = me;
    const rise = (kind) => (x) => way.rise(kind, x);
    const pale = [[222, 222, 236], [186, 176, 214], [230, 214, 170]];
    const fore = [1700, 190, (c, r, w, h) => { P.blades(c, w, () => h, { colour: [58, 74, 54], roll: r, tall: 165, many: 1.1, lean: 0.3, wide: 2.9, heads: 0.05, head: P.seeds }); P.feather(c, w, h); }, { front: true }];
    return [
      ["milky", 1500, 760, milky],
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ["far", 1900, 260, (c, r, w, h) => range(c, r, w, h, [92, 106, 142], 190, 0.0026), { share: 0.7 }],
      ["mid", 2050, 220, (c, r, w, h) => range(c, r, w, h, [76, 92, 120], 130, 0.0032), { share: 0.7 }],
      ["valley0", VALLEY, 230, valley(way.village[0], 0)], ["valley1", VALLEY, 230, valley(way.village[1], 0)], ["valley2", VALLEY, 230, valley([], way.T.rolls("lake").of(800, 1500))],
      ["ridge0", RIDGE, 270, ridge("pines")], ["ridge1", RIDGE, 270, ridge("mixed")], ["ridge2", RIDGE, 270, ridge("bare")],
      ["hill0", PIECE, 250, hill(rise("hill0"), [96, 118, 70], pale, 0.04)], ["hill1", PIECE, 250, hill(rise("hill1"), [104, 114, 74], pale, 0.015)], ["hill2", PIECE, 250, hill(rise("hill2"), [104, 104, 84], [[176, 140, 190], [196, 160, 200], [150, 120, 170]], 0.3)],
      ["ring", 320, 62, ring(false)], ["ringNear", 320, 62, ring(true)], ["log", 170, 40, log],
      ["tent", 376, 214, tent], ["scope", 132, 178, scope], ["oak", 540, 590, oak], ["owl", 48, 62, owl, { share: 1.4 }],
      ["pines0", 420, 460, pines], ["pines1", 420, 460, pines], ["birches", 560, 430, birches], ["menhirs", 510, 236, menhirs], ["wall", 640, 92, wall], ["bench", 176, 80, bench], ["cairn", 120, 156, cairn], ["gorse0", 260, 110, gorse], ["gorse1", 260, 110, gorse],
      ["fox0", 136, 70, fox(1), { share: 1.3 }], ["fox1", 136, 70, fox(-1), { share: 1.3 }],
      ["fore0", ...fore], ["fore1", ...fore],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, way, beat, tentOn } = me;
    //: Windows go out as people go to bed, and one or two come on again.
    function windows(stage, one, sx, t) {
      for (const at of way.village[one.kind.slice(6)] || []) {
        const on = ease(0, 0.03, Math.sin((t + at.p) / at.on)) * (0.92 + 0.08 * Math.sin(t * 1.3 + at.p));
        const x = sx + (one.flip ? VALLEY - at.x : at.x);
        if (on < 0.02 || x < -20 || x > kit.size[0] + 20) continue;
        stage.sprite(kit.sheet, cells.glow, x, 596 + at.y - at.s * 0.4, 24, 20, 0, [1, 0.66, 0.3], 0.5 * on, 1);
        stage.sprite(kit.sheet, cells.disc, x, 596 + at.y - at.s * 0.4, 3.4, 3.4, 0, [1, 0.86, 0.56], on, 0.6);
      }
    }
    function land(stage, k, t) {
      const { cam, pictures: pic, sheet } = k;
      const all = [];
      way.valley.each((one, sx) => { stage.layer(pic[one.kind], box(one.flip, sx, 596, VALLEY, 230), { fog: [0.2, 0.25, 1.4] }); all.push([one, sx]); });
      for (const [one, sx] of all) windows(stage, one, sx, t);
      S.train.draw((head, one) => {
        for (let i = 0; i < one.cars * 3; i += 1) {
          const x = head - one.way * (i * 7 - 200);
          stage.sprite(sheet, cells.glow, x, 684 + Math.sin((x + cam.x * 0.32) * 0.0022) * 12, i ? 7 : 26, i ? 6 : 18, 0, i ? [1, 0.8, 0.5] : [1, 0.95, 0.8], i % 3 === 2 ? 0 : 0.85, 1);
        }
      });
    }
    //: `x` is where it sits on the oak's long branch.
    function bird(stage, pic, t, x, y) {
      const way2 = Math.sin(t * 0.13) > 0 ? 1 : -1;
      stage.layer(pic.owl, [x + (way2 < 0 ? 44 : 0), y, 44 * way2, 57], { rim: 1, own: 0.12, season: false });
      const open = Math.sin(t * 0.9) > -0.96 && (t % 7.3) > 0.16 ? 1 : 0;
      for (const dx of [15.5, 28.5]) {
        stage.sprite(kit.sheet, cells.disc, x + dx, y + 15, 8.4, 8.4 * open, 0, [0.85, 0.62, 0.16], open);
        stage.sprite(kit.sheet, cells.disc, x + dx + way2, y + 15, 4.2, 4.2, 0, [0.02, 0.02, 0.03], open);
      }
    }
    function standing(stage, k, t, one, sx) {
      const { pictures: pic, world } = k;
      if (one.fire) return;
      const [w, h, foot] = THINGS[one.pic];
      const [left, top] = [sx - w * one.s / 2, way.hillAt(one.x) + one.y - foot * one.s];
      const bends = one.behind ? [3 + world.gust * 5, 0.008, 0.9, 1.4] : one.tent ? [1.4 + world.gust * 3, 0.02, 1.2, 1] : null;
      if (!one.behind) stage.sprite(k.sheet, cells.glow, sx, top + foot * one.s, w * one.s * 1.1, 26, 0, [0.02, 0.03, 0.05], 0.45);
      stage.layer(pic[one.pic], box(one.flip, left, top, w * one.s, h * one.s), { rim: 0.8, ...(bends && { sway: bends }), ...(one.tent && { own: tentOn() * 0.3 }) });
      if (one.tent) stage.sprite(k.sheet, cells.glow, sx - 40, top + 150, 260, 220, 0, [1, 0.62, 0.28], 0.4 * tentOn(), 1);
      if (one.owl && one.pic === "oak") bird(stage, pic, t, one.flip ? left + (w - 120) * one.s - 44 : left + 120 * one.s, top + 392 * one.s - 58);
    }
    function fire(stage, k, t, one, x) {
      const y = way.hillAt(one.x) + 26;
      const burst = S.burst && t - S.burst < 3 ? 1 : 0;
      stage.layer(k.pictures.ring, [x - 160, y - 29, 320, 62], { rim: 0.4 });
      for (const [dx, a] of [[-14, 0.32], [12, -0.36], [0, 0.05]]) stage.sprite(k.sheet, cells.disc, x + dx, y + 2, 78, 11, a, [0.13, 0.08, 0.06], 1);
      L.flame(k, stage, x, y, 0.8 + S.fed * 0.38 + burst * 0.2);
      for (let i = 0; i < 8; i += 1) stage.sprite(k.sheet, cells.disc, x - 34 + i * 10, y + 7 - (i % 2) * 3, 11, 6, i, [1, 0.36 + 0.16 * Math.sin(t * 1.9 + i * 2), 0.1], 0.55 + 0.3 * Math.sin(t * 1.3 + i * 1.9), 0.8);
      stage.layer(k.pictures.ringNear, [x - 160, y - 29, 320, 62], { rim: 0.4 });
      stage.sprite(k.sheet, cells.glow, x, y - 26, 900, 460, 0, [1, 0.45, 0.15], 0.1 * beat(), 1);
      L.smoke(k, stage, x, y - 110, { n: 8, tall: 330, size: 60, alpha: 0.12, tint: [0.9, 0.9, 1] });
      if (roll() < k.dt * (1.6 + burst * 26)) S.sparks.push({ x: one.x + roll.near(20), y, at: t, v: roll.of(60, 150), p: roll() * 9 });
    }
    return { land, standing, fire };
  }

  //: The sky and what is in it: far too many stars, a slow aurora, and now and then something that falls.
  function heavens(kit, { S, power }) {
    const { cells } = kit;
    return (stage, k, t) => {
      const { world, size, pictures: pic, sheet } = k;
      stage.sky(world.sky, LINE, true);
      stage.copy(pic.milky, [size[0] * 0.5 - 760 - 200 * Math.sin(t * 0.0006 + S.spin), -70, 1500, 760], { tone: [1, 1, 1, 0.85 * world.stars], add: 1 });
      S.stars(stage, world.stars * 1.5);
      const p = power();
      if (p > 0.02) stage.low("aurora", [420, 260], () => stage.draw("aurora", AURORA_FS, { power: p * 0.95, turn: S.spin, wide: size[0] / 1600 }, undefined, {}, (ctx) => {
        const g = ctx.createLinearGradient(0, 100, 0, 420);
        g.addColorStop(0, "rgba(90,50,90,0)");
        g.addColorStop(0.8, `rgba(60,170,110,${0.28 * p})`);
        g.addColorStop(1, "rgba(40,170,110,0)");
        ctx.fillStyle = g;
        ctx.fillRect(0, 100, size[0], 320);
      }), { add: 1 });
      S.comet.draw((q, one) => {
        const there = Math.min(1, q * 8, (1 - q) * 8) * world.stars;
        const [x, y] = [one.x * size[0] + q * 90, one.y + q * 30];
        stage.sprite(sheet, cells.tail, x, y, 330, 40, one.a, [0.72, 0.84, 1], 0.6 * there, 1);
        stage.sprite(sheet, cells.tail, x, y, 230, 22, one.a + 0.12, [1, 0.92, 0.78], 0.6 * there, 1);
        stage.sprite(sheet, cells.glow, x, y, 34, 34, 0, [0.9, 0.96, 1], there, 1);
      });
      if (world.moon.up > 0) {
        stage.sprite(sheet, cells.glow, world.moon.x, world.moon.y, 340, 340, 0, [0.5, 0.58, 0.8], 0.22, 1);
        stage.copy(pic.moon, [world.moon.x - 27, world.moon.y - 27, 54, 54]);
      }
    };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, way } = me;
    const { land, standing, fire } = living(kit, me);
    const sky = heavens(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, world, pictures: pic } = k;
        S.fed = Math.max(0.15, S.fed - dt * 0.006);
        const range = (row, y, w, h, look) => row.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, y, w, h), look));
        stage.held("valley", k.cam.x, () => {
          sky(stage, k, t);
          range(way.far, 430, 1900, 260, { fog: [0.5, 0.45, 1.6], rim: 0.7 });
          range(way.mid, 500, 2050, 220, { fog: [0.32, 0.5, 1.4], rim: 0.6 });
        }, k.run.quiet ? 1 : 3);
        S.satellite.draw((q, one) => stage.sprite(k.sheet, cells.glow, one.way > 0 ? q * k.size[0] : (1 - q) * k.size[0], one.y + one.a * q * 500, 4.5, 4.5, 0, [1, 1, 1], 0.8 * world.stars, 1));
        S.meteors(stage);
        S.bats(stage);
        land(stage, k, t);
        S.mist(stage, 0.12 + world.mist * 0.6);
        range(way.ridge, 600, RIDGE, 270, { fog: [0.06, 0.4, 2], rim: 0.6 });
        const all = [];
        for (const row of [way.marks, way.things]) row.each((one, sx) => all.push([one, sx]));
        for (const [one, sx] of all) if (one.behind) standing(stage, k, t, one, sx);
        range(way.ground, 760, PIECE, 250, { rim: 0.5 });
        for (const [one, sx] of all) if (!one.behind) standing(stage, k, t, one, sx);
        S.fox.draw((x, one) => {
          const at = x + k.cam.x;
          const by = way.marks.near(at - 240, at + 240).some((near) => near.fire);
          stage.layer(pic[!by && Math.sin(t * 7) > 0 ? "fox0" : "fox1"], [x - 52 * one.way, way.hillAt(at) - 48, 104 * one.way, 54], { rim: 1 });
        });
        for (const [one, sx] of all) if (one.fire) fire(stage, k, t, one, sx);
        S.sparks = S.sparks.filter((one) => t - one.at < 2.6).slice(-40);
        k.guest?.shadow(stage);
      },
      fore(k, t) {
        const { front: stage, cam, pictures: pic, frontSheet: sheet, world } = k;
        S.flies.draw(stage, 0.75, sheet);
        for (const one of S.sparks) {
          const age = t - one.at;
          stage.sprite(sheet, cells.glow, one.x - cam.x + Math.sin(age * 4 + one.p) * 12 + age * age * 9 * world.gust, one.y - 26 - age * one.v, 6, 6, 0, [1, 0.6, 0.22], (1 - age / 2.6) * 0.9, 1);
        }
        way.fore.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 850, 1700, 190), { sway: [7 + world.gust * 17, 0.013, 1.3, 1.5], dim: 0.55 }));
      },
    };
  }

  screensaverPlaces.night = (kit) => {
    const me = state(kit);
    return Object.assign(ways(kit, me), { paint: () => pictures(kit, me) }, moving(kit, me));
  };
})();
