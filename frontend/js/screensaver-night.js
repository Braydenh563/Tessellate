// screensaver-night.js: Night hill (L-general-4650). It is meant to feel like staying up late to see if anything falls:
// a hill above a sleeping valley, a fire, a tent with its lamp on, far too many stars, and now and then a slow aurora.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, ease } = P;
  const WIDE = 2700;
  const LINE = 640;
  const [TENT, FIRE, SCOPE, OAK] = [560, 1290, 1800, 2380];
  const hillAt = (x) => 842 - 34 * Math.sin((x - 300) * 0.0013) - 10 * Math.sin(x * 0.0051 + 1) + ease(2200, 2700, x) * 14;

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
  function milky(ctx, roll, w, h) {
    ctx.translate(w / 2, h / 2);
    ctx.rotate(-0.62);
    const line = P.wave(roll, 0.006, 4);
    for (let i = 0; i < 340; i += 1) {
      const x = roll.near(w * 0.75);
      const k = Math.exp(-((x / (w * 0.42)) ** 2));
      P.glow(ctx, x, line(x) * 30 + roll.near(46) * roll(), roll.of(24, 96), roll.pick([[150, 164, 210], [196, 178, 186], [122, 142, 196]]), 0.055 * k);
    }
    for (let i = 0; i < 5200; i += 1) {
      const x = roll.near(w * 0.8);
      const y = line(x) * 30 + roll.near(130) * roll() ** 1.7;
      P.disc(ctx, x, y, roll.of(0.3, roll() < 0.05 ? 1.5 : 0.9), css(roll.pick([[255, 255, 255], [206, 220, 255], [255, 232, 206]]), roll.of(0.15, 0.75)));
    }
    ctx.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 420; i += 1) { const x = roll.near(w * 0.55); P.glow(ctx, x, line(x + 300) * 34 + 8 + roll.near(12), roll.of(8, 24), [0, 0, 0], 0.13); }
  }
  function range(ctx, roll, w, h, colour, high, bumps) {
    const line = P.wave(roll, bumps, 6);
    P.land(ctx, w, h, (x) => h - high * (0.6 + 0.4 * line(x)), { colour, foot: tone(colour, 0.8), roll, strokes: 1, step: 3 });
  }
  //: The valley: fields, a river, a village about a church, one road.
  function valley(ctx, roll, w, h) {
    P.land(ctx, w, h, (x) => 40 + Math.sin(x * 0.0016) * 14, { colour: [86, 104, 92], foot: [58, 74, 66], roll, strokes: 1.6 });
    for (let i = 0; i < 46; i += 1) {
      const [x, y] = [roll() * w, roll.of(62, h - 10)];
      const colour = roll.pick([[96, 112, 84], [112, 116, 84], [78, 98, 86]]);
      P.shape(ctx, css(colour, 0.35), () => { const r = roll.of(60, 190); ctx.moveTo(x, y); ctx.lineTo(x + r, y - 5); ctx.lineTo(x + r * 1.2, y + r * 0.09); ctx.lineTo(x + r * 0.1, y + r * 0.11); });
    }
    ctx.beginPath();
    ctx.moveTo(-10, 150);
    ctx.bezierCurveTo(500, 60, 900, 190, 1500, 118);
    ctx.bezierCurveTo(1900, 72, 2200, 150, w + 10, 92);
    ctx.lineWidth = 13;
    ctx.strokeStyle = css([150, 176, 204], 0.9);
    ctx.stroke();
    P.wood(ctx, w, (x) => 60 + Math.sin(x * 0.0016) * 14 + 12, { colour: [60, 78, 74], roll, tall: 22, gap: 11 });
    for (const [x, y, s] of S_HOUSES) {
      P.shape(ctx, css([74, 76, 88]), () => { ctx.rect(x - s, y - s * 0.9, s * 2, s * 0.95); });
      P.shape(ctx, css([50, 50, 62]), () => { ctx.moveTo(x - s * 1.25, y - s * 0.85); ctx.lineTo(x, y - s * 1.8); ctx.lineTo(x + s * 1.25, y - s * 0.85); });
    }
    P.shape(ctx, css([66, 68, 80]), () => { ctx.rect(1186, 76, 13, 44); ctx.moveTo(1183, 78); ctx.lineTo(1192.5, 46); ctx.lineTo(1202, 78); });
  }
  const dots = P.dice(77);
  const S_HOUSES = L.list(34, () => [1190 + dots.near(330) * dots(), 122 + dots.near(24), dots.of(7, 12)]);
  function ridge(ctx, roll, w, h) {
    const line = P.wave(roll, 0.0017, 4);
    const top = (x) => h - 70 - 60 * line(x) - Math.abs(x - w / 2) * 0.07;
    for (let x = 0; x < w; x += roll.of(9, 24)) P.pine(ctx, x, top(x) + 10, roll.of(58, 156) * (0.75 + 0.4 * Math.abs(x / w - 0.5) * 2), { roll, colour: [46, 66, 64] });
    P.land(ctx, w, h, top, { colour: [54, 70, 60], roll, strokes: 1.2 });
  }
  function hill(ctx, roll, w, h) {
    const top = (x) => hillAt(x) - 760;
    P.land(ctx, w, h, top, { colour: [104, 118, 78], foot: [58, 60, 48], roll, strokes: 2.4 });
    P.blades(ctx, w, (x) => top(x) + 3, { colour: [96, 118, 70], roll, tall: 17, many: 1.8 });
    P.blades(ctx, w, (x) => top(x) + roll.of(26, 120), { colour: [88, 106, 66], roll, tall: 25, many: 2.4, heads: 0.04, head: P.bloom([[222, 222, 236], [186, 176, 214], [230, 214, 170]], 3) });
    //: The trodden ring about the fire, its stones, the log.
    P.disc(ctx, FIRE, top(FIRE) + 26, 150, css([96, 80, 62], 0.75), 20);
    for (let a = 0.3; a < 6.4; a += 0.62) P.stone(ctx, FIRE + Math.cos(a) * 50, top(FIRE) + 31 + Math.sin(a) * 9, roll.of(20, 30), roll.of(12, 18), { roll, moss: 0 });
    P.boards(ctx, FIRE - 262, top(FIRE) - 14, 148, 30, { colour: [112, 86, 64], roll, wide: 8, across: true });
    P.disc(ctx, FIRE - 114, top(FIRE) + 1, 8, css([184, 150, 110]), 15);
    P.disc(ctx, FIRE - 114, top(FIRE) + 1, 4.6, css([146, 112, 80]), 9);
    for (const [x, s] of [[150, 90], [1010, 40], [2010, 66], [2070, 38]]) P.stone(ctx, x, top(x) + 18, s, s * 0.45, { roll });
  }
  function tent(ctx, roll) {
    const g = ctx.createLinearGradient(40, 0, 330, 0);
    g.addColorStop(0, css([176, 122, 78]));
    g.addColorStop(0.45, css([206, 152, 98]));
    g.addColorStop(1, css([122, 82, 62]));
    P.shape(ctx, g, () => { ctx.moveTo(8, 206); ctx.quadraticCurveTo(90, 120, 126, 12); ctx.lineTo(236, 28); ctx.quadraticCurveTo(290, 130, 348, 204); });
    P.shape(ctx, css([226, 176, 120]), () => { ctx.moveTo(8, 206); ctx.quadraticCurveTo(90, 120, 126, 12); ctx.quadraticCurveTo(170, 120, 216, 208); });
    P.shape(ctx, css([98, 60, 44]), () => { ctx.moveTo(88, 207); ctx.quadraticCurveTo(116, 130, 126, 44); ctx.quadraticCurveTo(144, 140, 160, 207); });
    P.shape(ctx, css([236, 196, 146]), () => { ctx.moveTo(126, 44); ctx.quadraticCurveTo(144, 140, 160, 207); ctx.lineTo(178, 207); ctx.quadraticCurveTo(150, 130, 126, 44); });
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
  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const S = {
      stars: L.stars(kit, 520, { line: LINE }),
      meteors: L.meteors(kit, { gap: [7, 46], line: 430, onstart: (one) => kit.guest?.look(one.x + kit.cam.x, one.y) }),
      mist: L.mist(kit, 8, { y: [650, 730], tall: 80, far: 0.34 }), flies: L.fireflies(kit, 24, { x: [0, WIDE], y: [760, 900] }),
      train: L.sometimes(kit, { gap: [90, 300], lasts: [44, 60], start: () => ({ way: roll() < 0.5 ? 1 : -1, cars: 5 + Math.floor(roll() * 5) }) }),
      fox: L.sometimes(kit, { gap: [240, 800], lasts: [38, 52], start: () => ({ way: roll() < 0.5 ? 1 : -1 }) }),
      comet: L.sometimes(kit, { gap: [700, 2600], lasts: [240, 420], start: () => ({ x: roll.of(0.2, 0.7), y: roll.of(110, 260), a: roll.of(-0.5, 0.2) }) }),
      satellite: L.sometimes(kit, { gap: [50, 160], lasts: [38, 60], start: () => ({ y: roll.of(60, 300), a: roll.of(-0.2, 0.2), way: roll() < 0.5 ? 1 : -1 }) }),
      bats: L.flock(kit, { n: 4, gap: [50, 150], size: 15, tint: [0.05, 0.05, 0.08] }),
      windows: S_HOUSES.map(([x, y, s]) => ({ x, y, s, p: roll() * 900, on: roll.of(120, 520) })),
      sparks: [], fed: 1, look: 1, spin: roll.of(-0.6, 1.2),
    };
    const beat = () => (0.84 + 0.1 * Math.sin(kit.t * 7.7) * Math.sin(kit.t * 3.1) + 0.05 * Math.sin(kit.t * 17)) * (0.75 + S.fed * 0.35);
    //: The aurora comes for a few minutes at a time, in a sky that is clear enough.
    const power = () => ease(0.12, 0.62, 0.5 + 0.5 * Math.sin(kit.t * 0.0135 + S.spin) + 0.18 * Math.sin(kit.t * 0.005)) * (1 - kit.world.cloud);
    const tentOn = () => ease(-0.5, 0.1, Math.sin(kit.t * 0.011 + 2 + S.spin));
    const green = [0.05, 0.16, 0.1];
    return { S, beat, power, tentOn, green };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, beat, power, tentOn, green } = me;
    return {
      wide: WIDE, line: LINE, S,
      world: { sky: ["clear", "fair", "mist"], hour: "night" },
      start: () => ({ x: FIRE + (roll() < 0.5 ? -roll.of(180, 280) : roll.of(180, 260)) }), // clear of the fire
      ground: (x) => ({ y: hillAt(x) + 26, size: 0.9 }),
      lamps: ({ cam }) => [
        { x: FIRE - cam.x, y: 800, reach: 480, power: beat(), colour: [1.5, 0.72, 0.28] },
        { x: TENT - cam.x, y: 780, reach: 300, power: tentOn(), colour: [0.8, 0.5, 0.24] },
      ],
      lightOn: (guest) => {
        const by = (x, reach) => Math.max(0, 1 - Math.abs(guest.x - x) / reach) ** 1.3;
        const [fire, tent, sky] = [by(FIRE, 520) * beat(), by(TENT, 320) * tentOn(), power()];
        return [0.36, 0.42, 0.58].map((v, i) => v + fire * [0.78, 0.42, 0.18][i] + tent * [0.4, 0.26, 0.12][i] + sky * green[i]);
      },
      spots: [
        { id: "log", x: FIRE - 190, y: hillAt(FIRE - 190) - 10, pose: "sit", secs: [30, 80], acts: ["tea", "rest", "daydream"], when: () => 1.6 },
        { id: "lie", x: 1540, secs: [50, 120], acts: ["lie"], when: () => 2 + power() * 2 },
        { id: "feed", x: FIRE + 96, face: -1, secs: [6, 10], acts: ["crouch"], when: () => 3 - S.fed * 3, on: () => { S.fed = Math.min(1.6, S.fed + 0.8); S.burst = kit.t; } },
        { id: "scope", x: SCOPE - 62, face: 1, secs: [24, 60], acts: ["stars", "look"], when: () => 1.4, on: () => { S.look = kit.t; } },
        { id: "oak", x: OAK - 130, secs: [18, 40], acts: ["nap", "read"], when: () => 0.8 },
        { id: "tent", x: TENT + 60, face: -1, secs: [16, 34], acts: ["yawn", "nap", "read"], when: () => 0.8 },
        { id: "edge", x: 960, secs: [14, 34], acts: ["look", "stars", "stretch"], when: () => 1.1 },
        { id: "dance", x: 1420, secs: [10, 18], acts: ["dance"], when: () => power() * 0.9 },
      ],
    };
  }

  function pictures(kit, me) {
    return [
      ["milky", 1500, 760, milky],
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ["far", 1900, 260, (c, r, w, h) => range(c, r, w, h, [92, 106, 142], 190, 0.0026)],
      ["mid", 2050, 220, (c, r, w, h) => range(c, r, w, h, [76, 92, 120], 130, 0.0032)],
      ["valley", 2240, 230, valley], ["ridge", 2460, 270, ridge], ["hill", WIDE, 250, hill],
      ["tent", 376, 214, tent], ["scope", 132, 178, scope], ["oak", 540, 590, oak], ["owl", 48, 62, owl, { share: 1.4 }],
      ["fox0", 136, 70, fox(1), { share: 1.3 }], ["fox1", 136, 70, fox(-1), { share: 1.3 }],
      ["fore", 1900, 190, (c, r, w, h) => P.blades(c, w, () => h, { colour: [58, 74, 54], roll: r, tall: 165, many: 1.1, lean: 0.3, wide: 2.9, heads: 0.05, head: P.seeds }), { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, beat } = me;
    function land(stage, k, t) {
      const { cam, pictures: pic, sheet, world } = k;
      const x = -80 - cam.x * 0.32;
      stage.layer(pic.valley, [x, 596, 2240, 230], { fog: [0.2, 0.25, 1.4] });
      //: Windows go out as people go to bed, and one or two come on again.
      for (const one of S.windows) {
        const on = ease(0, 0.03, Math.sin((t + one.p) / one.on)) * (0.92 + 0.08 * Math.sin(t * 1.3 + one.p));
        if (on < 0.02) continue;
        stage.sprite(sheet, cells.glow, x + one.x, 596 + one.y - one.s * 0.4, 24, 20, 0, [1, 0.66, 0.3], 0.5 * on, 1);
        stage.sprite(sheet, cells.disc, x + one.x - 2, 596 + one.y - one.s * 0.4, 3.4, 3.4, 0, [1, 0.86, 0.56], on, 0.6);
      }
      S.train.draw((q, one) => {
        const head = one.way > 0 ? -160 + q * 2500 : 2340 - q * 2500;
        for (let i = 0; i < one.cars * 3; i += 1) {
          const cx = head - one.way * i * 7;
          const cy = 596 + 88 + Math.sin(cx * 0.0022) * 12;
          stage.sprite(sheet, cells.glow, x + cx, cy, i ? 7 : 26, i ? 6 : 18, 0, i ? [1, 0.8, 0.5] : [1, 0.95, 0.8], i % 3 === 2 ? 0 : 0.85, 1);
        }
      });
      void world;
    }
    function bird(stage, pic, t) {
      const x = OAK - 150 - kit.cam.x;
      const y = hillAt(OAK) - 542 + 334;
      const way = Math.sin(t * 0.13) > 0 ? 1 : -1;
      stage.layer(pic.owl, [x + (way < 0 ? 44 : 0), y, 44 * way, 57], { rim: 1, own: 0.12, season: false });
      const open = Math.sin(t * 0.9) > -0.96 && (t % 7.3) > 0.16 ? 1 : 0;
      for (const dx of [15.5, 28.5]) {
        stage.sprite(kit.sheet, cells.disc, x + dx, y + 15, 8.4, 8.4 * open, 0, [0.85, 0.62, 0.16], open);
        stage.sprite(kit.sheet, cells.disc, x + dx + way, y + 15, 4.2, 4.2, 0, [0.02, 0.02, 0.03], open);
      }
    }
    function fire(stage, k, t, dt) {
      S.fed = Math.max(0.15, S.fed - dt * 0.006);
      const [x, y] = [FIRE - k.cam.x, hillAt(FIRE) + 26];
      const burst = S.burst && t - S.burst < 3 ? 1 : 0;
      for (const [dx, a] of [[-14, 0.32], [12, -0.36], [0, 0.05]]) stage.sprite(k.sheet, cells.disc, x + dx, y + 2, 78, 11, a, [0.13, 0.08, 0.06], 1);
      L.flame(k, stage, x, y, 0.8 + S.fed * 0.38 + burst * 0.2);
      for (let i = 0; i < 8; i += 1) stage.sprite(k.sheet, cells.disc, x - 34 + i * 10, y + 7 - (i % 2) * 3, 11, 6, i, [1, 0.36 + 0.16 * Math.sin(t * 1.9 + i * 2), 0.1], 0.55 + 0.3 * Math.sin(t * 1.3 + i * 1.9), 0.8);
      stage.sprite(k.sheet, cells.glow, x, y - 26, 900, 460, 0, [1, 0.45, 0.15], 0.1 * beat(), 1);
      L.smoke(k, stage, x, y - 110, { n: 8, tall: 330, size: 60, alpha: 0.12, tint: [0.9, 0.9, 1] });
      if (roll() < dt * (1.6 + burst * 26)) S.sparks.push({ x: roll.near(20), at: t, v: roll.of(60, 150), p: roll() * 9 });
      S.sparks = S.sparks.filter((one) => t - one.at < 2.6).slice(-40);
    }
    return { land, bird, fire };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, power, tentOn } = me;
    const { land, bird, fire } = living(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, world, cam, size, pictures: pic, sheet } = k;
        const at = (x, depth = 1) => x - cam.x * depth;
        stage.sky(world.sky, LINE, !(k.n = ((k.n || 0) + 1) % 4) || k.run.quiet);
        stage.copy(pic.milky, [size[0] * 0.5 - 760 - t * 0.12 % 240 - cam.x * 0.02, -70, 1500, 760], { tone: [1, 1, 1, 0.85 * world.stars], add: 1 });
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
        S.satellite.draw((q, one) => stage.sprite(sheet, cells.glow, one.way > 0 ? q * size[0] : (1 - q) * size[0], one.y + one.a * q * 500, 4.5, 4.5, 0, [1, 1, 1], 0.8 * world.stars, 1));
        S.meteors(stage);
        stage.layer(pic.far, [-100 - cam.x * 0.08, 430, 1900, 260], { fog: [0.5, 0.45, 1.6], rim: 0.7 });
        stage.layer(pic.mid, [-60 - cam.x * 0.14, 500, 2050, 220], { fog: [0.32, 0.5, 1.4], rim: 0.6 });
        land(stage, k, t);
        S.bats(stage);
        stage.layer(pic.ridge, [-40 - cam.x * 0.62, 600, 2460, 270], { fog: [0.06, 0.4, 2], rim: 0.6 });
        S.mist(stage, 0.12 + world.mist * 0.6);
        stage.layer(pic.oak, [at(OAK - 270), hillAt(OAK) - 542, 540, 590], { sway: [3 + world.gust * 5, 0.008, 0.9, 1.4], rim: 0.8 });
        bird(stage, pic, t);
        stage.layer(pic.hill, [at(0), 760, WIDE, 250], { rim: 0.5 });
        stage.layer(pic.tent, [at(TENT - 190), hillAt(TENT) - 180, 376, 214], { own: tentOn() * 0.3, sway: [1.4 + world.gust * 3, 0.02, 1.2, 1], rim: 0.6 });
        stage.sprite(sheet, cells.glow, at(TENT - 40), hillAt(TENT) - 50, 260, 220, 0, [1, 0.62, 0.28], 0.4 * tentOn(), 1);
        stage.layer(pic.scope, [at(SCOPE - 60), hillAt(SCOPE) - 142, 132, 178], { rim: 1 });
        S.fox.draw((q, one) => {
          const x = one.way > 0 ? cam.x - 160 + q * (size[0] + 320) : cam.x + size[0] + 160 - q * (size[0] + 320);
          const y = hillAt(x) + 4;
          const near = Math.abs(x - FIRE) < 240;
          stage.layer(pic[!near && Math.sin(t * 7) > 0 ? "fox0" : "fox1"], [at(x) - 52 * one.way, y - 52, 104 * one.way, 54], { rim: 1 });
        });
        fire(stage, k, t, dt);
        k.guest?.shadow(stage);
      },
      fore(k, t) {
        const { front: stage, cam, pictures: pic, frontSheet: sheet, world } = k;
        S.flies.draw(stage, 0.75, sheet);
        for (const one of S.sparks) {
          const age = t - one.at;
          stage.sprite(sheet, cells.glow, FIRE - cam.x + one.x + Math.sin(age * 4 + one.p) * 12 + age * age * 9 * world.gust, hillAt(FIRE) - age * one.v, 6, 6, 0, [1, 0.6, 0.22], (1 - age / 2.6) * 0.9, 1);
        }
        stage.layer(pic.fore, [-90 - cam.x * 0.14 - 60, 850, 1900, 190], { sway: [7 + world.gust * 17, 0.013, 1.3, 1.5], dim: 0.55 });
      },
    };
  }

  screensaverPlaces.night = (kit) => {
    const me = state(kit);
    return { ...ways(kit, me), paint: () => pictures(kit, me), ...moving(kit, me) };
  };
})();
