// screensaver-paper.js: Paper hills (L-general-4650), a light scene. It is meant to feel like a pop-up book left open by
// the window: cut paper, each sheet's shadow on the next, a toy-theatre sea sliding to and fro, and a day that goes from
// apricot to white to honey and never gets dark. What is on it folds up out of the page.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const WIDE = 2300;
  const DAY = 780; // seconds from one morning to the next
  //: Morning, noon, afternoon, evening: the light on the paper, then the outer and the inner sheet of the sky.
  const HOURS = [
    [[1.02, 0.94, 0.88], [246, 204, 180], [255, 240, 216]], [[1.02, 1.02, 1.01], [170, 206, 218], [246, 246, 236]],
    [[1.03, 0.98, 0.9], [186, 208, 200], [255, 242, 208]], [[1, 0.89, 0.86], [214, 168, 178], [255, 222, 186]],
  ];
  const HILLS = [ // y of the crest, how high it rolls, colour, how much it passes with the view
    [470, 120, [186, 200, 204], 0.18], [560, 90, [174, 198, 180], 0.34], [628, 60, [206, 206, 154], 0.52],
  ];
  const front = (x) => 846 + 13 * Math.sin(x * 0.0026 + 1) + 7 * Math.sin(x * 0.0071);

  //: The sky is sheets with a round hole in each, one over another, all about the sun.
  const SKY_FS = `in vec2 at; out vec4 o; uniform sampler2D noise; uniform vec2 sun; uniform vec3 outer, inner;
void main(){ vec2 d = at - sun; float a = atan(d.y, d.x); float r = length(d) * (1.0 + 0.05 * sin(a * 5.0 + 1.0) + 0.035 * sin(a * 9.0 + 4.0)) / 168.0;
  float k = floor(r), f = fract(r); vec3 c = mix(inner, outer, clamp(k / 6.0, 0.0, 1.0));
  c *= 1.0 - 0.17 * smoothstep(0.72, 1.0, f) * smoothstep(-0.8, 0.6, -d.y / (length(d) + 1.0) + 0.5); c += 0.05 * smoothstep(0.03, 0.0, f) * step(0.5, k);
  vec2 q = at * 0.0061 + k * 0.37; c *= 0.972 + 0.05 * texture(noise, q * vec2(1.0, 2.6)).b; o = vec4(c, 1.0); }`;

  // --- cut paper ----------------------------------------------------------------
  //: One piece: its shadow on what lies behind it, its colour, the fibre in it, and the light along its upper edge.
  function cut(ctx, colour, path, { drop = 9, soft = 16, dark = 0.3 } = {}) {
    ctx.save();
    ctx.shadowColor = `rgba(70, 58, 66, ${dark})`;
    ctx.shadowBlur = soft;
    ctx.shadowOffsetY = drop * 0.6;
    ctx.shadowOffsetX = drop * 0.3;
    P.shape(ctx, css(colour), path);
    ctx.restore();
    ctx.save();
    ctx.beginPath();
    path();
    ctx.lineWidth = 1.7;
    ctx.strokeStyle = css(mix(colour, [255, 255, 255], 0.55), 0.85);
    ctx.stroke();
    ctx.restore();
  }
  function fibre(ctx, roll, w, h) {
    ctx.save();
    ctx.globalCompositeOperation = "source-atop";
    for (let i = 0; i < w * h / 620; i += 1) { const [x, y, a] = [roll() * w, roll() * h, roll() * P.TAU]; const l = roll.of(3, 13); P.line(ctx, [[x, y], [x + Math.cos(a) * l, y + Math.sin(a) * l]], 0.8, roll() < 0.5 ? "rgba(255,255,255,0.16)" : "rgba(90,70,60,0.07)"); }
    ctx.restore();
  }
  const box = (ctx, x, y, w, h) => () => ctx.rect(x, y, w, h);
  const poly = (ctx, points) => () => { points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); };
  const round = (ctx, x, y, r) => () => ctx.arc(x, y, r, 0, P.TAU);

  const hill = (at) => (ctx, roll, w, h) => {
    const [, high, colour] = HILLS[at];
    const line = P.wave(roll, 0.0032, 3);
    for (const [down, k] of [[0, 1], [54, 0.93], [120, 0.86]]) {
      const top = (x) => 26 + down + high * (0.5 - 0.5 * line(x + down * 3));
      cut(ctx, tone(colour, k), () => { ctx.moveTo(-20, h + 30); for (let x = -20; x <= w + 20; x += 16) ctx.lineTo(x, top(x)); ctx.lineTo(w + 20, h + 30); });
      for (let x = 30; x < w; x += roll.of(60, 230)) if (roll() < 0.7) pine(ctx, x, top(x) + 8, roll.of(26, 58) * (0.7 + at * 0.24), tone(mix(colour, [112, 150, 128], 0.7), roll.of(0.86, 1.1)));
    }
    fibre(ctx, roll, w, h);
  };
  function pine(ctx, x, y, tall, colour) {
    for (let i = 0; i < 3; i += 1) { const [w, top] = [tall * (0.32 - i * 0.07), y - tall * (0.42 + i * 0.28)]; cut(ctx, tone(colour, 1 + i * 0.06), poly(ctx, [[x - w, top + tall * 0.42], [x, top], [x + w, top + tall * 0.42]]), { drop: 4, soft: 5, dark: 0.26 }); }
  }
  function waves(tint) {
    return (ctx, roll, w, h) => {
      cut(ctx, tint, () => { ctx.moveTo(-10, h + 20); ctx.lineTo(-10, 40); for (let x = 0; x < w + 90; x += 90) { ctx.quadraticCurveTo(x + 6, 14, x + 45, 14); ctx.quadraticCurveTo(x + 66, 18, x + 58, 32); ctx.quadraticCurveTo(x + 74, 42, x + 90, 40); } ctx.lineTo(w + 90, h + 20); });
      for (let x = 20; x < w; x += 90) { ctx.beginPath(); ctx.arc(x + 20, 62, 26, Math.PI * 1.1, Math.PI * 1.8); ctx.lineWidth = 3; ctx.strokeStyle = "rgba(255,255,255,0.4)"; ctx.stroke(); }
      fibre(ctx, roll, w, h);
    };
  }
  const house = (wall, roof) => (ctx, roll) => {
    cut(ctx, tone(wall, 0.88), box(ctx, 96, 74, 40, 112));
    cut(ctx, wall, box(ctx, 24, 74, 78, 112));
    cut(ctx, tone(roof, 0.86), poly(ctx, [[92, 78], [118, 30], [148, 78]]));
    cut(ctx, roof, poly(ctx, [[12, 80], [63, 24], [114, 80]]));
    cut(ctx, tone(roof, 0.9), box(ctx, 82, 22, 12, 32), { drop: 3, soft: 4 });
    cut(ctx, tone(roof, 1.16), box(ctx, 52, 134, 24, 52), { drop: 3, soft: 5 });
    for (const [x, y] of [[34, 96], [72, 96], [110, 100], [110, 138]]) { ctx.fillStyle = css([255, 226, 150]); ctx.fillRect(x, y, 17, 20); ctx.strokeStyle = css(tone(wall, 0.7)); ctx.lineWidth = 2; ctx.strokeRect(x, y, 17, 20); P.line(ctx, [[x + 8.5, y], [x + 8.5, y + 20]], 1.4, css(tone(wall, 0.7))); }
    fibre(ctx, roll, 160, 190);
  };
  function mill(ctx, roll) {
    cut(ctx, [238, 226, 206], poly(ctx, [[36, 220], [52, 70], [98, 70], [114, 220]]));
    cut(ctx, [186, 96, 80], () => { ctx.moveTo(46, 74); ctx.quadraticCurveTo(75, 10, 104, 74); });
    cut(ctx, [122, 100, 92], () => { ctx.moveTo(62, 220); ctx.lineTo(62, 186); ctx.arc(75, 186, 13, Math.PI, 0); ctx.lineTo(88, 220); }, { drop: 3, soft: 5 });
    for (const y of [104, 142]) { ctx.fillStyle = css([255, 222, 146]); ctx.fillRect(67, y, 16, 18); }
    fibre(ctx, roll, 150, 226);
  }
  function sails(ctx) {
    ctx.translate(100, 100);
    for (let i = 0; i < 4; i += 1) { ctx.save(); ctx.rotate(i * Math.PI / 2); cut(ctx, [252, 246, 232], poly(ctx, [[4, -14], [26, -20], [24, -92], [4, -92]]), { drop: 4, soft: 6 }); for (let y = -84; y < -20; y += 13) P.line(ctx, [[4, y], [25, y]], 1.2, css([190, 170, 150])); P.line(ctx, [[2, 0], [2, -94]], 3.4, css([150, 112, 92])); ctx.restore(); }
    cut(ctx, [186, 96, 80], round(ctx, 0, 0, 8), { drop: 2, soft: 3 });
  }
  function balloon(ctx, roll) {
    const stripes = [[214, 108, 92], [248, 232, 206], [232, 172, 92], [248, 232, 206], [104, 150, 156]];
    cut(ctx, stripes[0], () => { ctx.moveTo(56, 132); ctx.bezierCurveTo(-24, 74, 6, 4, 70, 4); ctx.bezierCurveTo(134, 4, 164, 74, 84, 132); });
    stripes.slice(1).forEach((c, i) => { const s = 0.8 - i * 0.2; P.shape(ctx, css(c), () => { ctx.moveTo(70 - 14 * s, 132); ctx.bezierCurveTo(70 - 94 * s, 74, 70 - 64 * s, 4, 70, 4); ctx.bezierCurveTo(70 + 64 * s, 4, 70 + 94 * s, 74, 70 + 14 * s, 132); }); });
    for (const x of [58, 82]) P.line(ctx, [[x, 130], [x + (70 - x) * 0.3, 160]], 1.4, css([120, 96, 84]));
    cut(ctx, [176, 128, 92], poly(ctx, [[58, 158], [82, 158], [79, 178], [61, 178]]), { drop: 3, soft: 4 });
    fibre(ctx, roll, 140, 180);
  }
  function cloud(ctx, roll) {
    P.line(ctx, [[120, 0], [120, 330]], 1.4, "rgba(120,104,104,0.42)");
    for (const [y, c, s] of [[336, [238, 236, 232], 1], [350, [255, 253, 248], 0.78]]) cut(ctx, c, () => { ctx.moveTo(120 - 104 * s, y + 40); ctx.arc(120 - 74 * s, y + 16, 26 * s, 2, 4.6); ctx.arc(120 - 28 * s, y - 6, 40 * s, 3.4, 5.8); ctx.arc(120 + 36 * s, y + 2, 34 * s, 4, 6.2); ctx.arc(120 + 80 * s, y + 20, 23 * s, 4.7, 7.6); });
    fibre(ctx, roll, 240, 420);
  }
  function disc(ctx) {
    P.line(ctx, [[90, 0], [90, 440]], 1.4, "rgba(150,110,90,0.4)");
    for (let i = 0; i < 16; i += 1) { const a = i / 16 * P.TAU; const r = i % 2 ? 78 : 66; cut(ctx, [250, 196, 104], poly(ctx, [[90 + Math.cos(a - 0.15) * 46, 500 + Math.sin(a - 0.15) * 46], [90 + Math.cos(a) * r, 500 + Math.sin(a) * r], [90 + Math.cos(a + 0.15) * 46, 500 + Math.sin(a + 0.15) * 46]]), { drop: 3, soft: 5, dark: 0.18 }); }
    cut(ctx, [255, 220, 138], round(ctx, 90, 500, 48), { drop: 4, soft: 9, dark: 0.22 });
  }
  function ship(ctx, roll) {
    P.line(ctx, [[74, 12], [74, 92]], 3, css([140, 104, 84]));
    cut(ctx, [252, 246, 234], () => { ctx.moveTo(78, 18); ctx.quadraticCurveTo(128, 50, 116, 84); ctx.lineTo(78, 84); }, { drop: 4, soft: 6 });
    cut(ctx, [226, 140, 104], () => { ctx.moveTo(70, 28); ctx.quadraticCurveTo(36, 56, 34, 84); ctx.lineTo(70, 84); }, { drop: 4, soft: 6 });
    cut(ctx, [178, 84, 74], () => { ctx.moveTo(10, 92); ctx.lineTo(138, 92); ctx.quadraticCurveTo(128, 124, 108, 126); ctx.lineTo(38, 126); ctx.quadraticCurveTo(18, 120, 10, 92); });
    fibre(ctx, roll, 150, 130);
  }
  function whale(ctx, roll) {
    cut(ctx, [96, 128, 148], () => { ctx.moveTo(8, 118); ctx.bezierCurveTo(10, 34, 130, 32, 158, 88); ctx.quadraticCurveTo(176, 84, 180, 56); ctx.quadraticCurveTo(160, 52, 158, 34); ctx.quadraticCurveTo(178, 34, 188, 46); ctx.quadraticCurveTo(200, 32, 218, 36); ctx.quadraticCurveTo(212, 56, 194, 58); ctx.quadraticCurveTo(196, 104, 160, 118); });
    P.disc(ctx, 38, 88, 4, "#24303a");
    ctx.beginPath(); ctx.arc(24, 92, 26, 0.3, 1.2); ctx.lineWidth = 2; ctx.strokeStyle = css([226, 236, 236]); ctx.stroke();
    for (const s of [-1, 1]) { ctx.beginPath(); ctx.arc(74 + s * 13, 42, 13, s < 0 ? Math.PI * 1.1 : Math.PI, s < 0 ? 0 : Math.PI * 1.9); ctx.lineWidth = 4; ctx.strokeStyle = css([182, 212, 220]); ctx.stroke(); }
    fibre(ctx, roll, 220, 124);
  }
  const wagon = (colour, engine) => (ctx, roll) => {
    if (engine) { cut(ctx, colour, box(ctx, 30, 22, 44, 26)); cut(ctx, tone(colour, 0.85), box(ctx, 4, 6, 30, 42)); cut(ctx, [84, 78, 86], poly(ctx, [[58, 22], [54, 4], [72, 4], [68, 22]]), { drop: 2, soft: 3 }); ctx.fillStyle = css([255, 226, 150]); ctx.fillRect(11, 14, 15, 14); } else { cut(ctx, colour, box(ctx, 4, 14, 68, 34)); for (const x of [12, 32, 52]) { ctx.fillStyle = css([255, 232, 176]); ctx.fillRect(x, 21, 13, 13); } }
    for (const x of engine ? [16, 42, 64] : [20, 56]) cut(ctx, [92, 80, 84], round(ctx, x, 50, 8), { drop: 1, soft: 3 });
    fibre(ctx, roll, 80, 60);
  };
  function tree(ctx, roll) {
    cut(ctx, [150, 112, 88], poly(ctx, [[66, 200], [70, 110], [80, 110], [84, 200]]));
    const c = roll.pick([[128, 168, 120], [222, 164, 98], [206, 128, 112], [158, 180, 112]]);
    for (const [x, y, r, k] of [[75, 74, 62, 0.9], [66, 66, 44, 1.03], [58, 56, 26, 1.14]]) cut(ctx, tone(c, k), () => { for (let i = 0; i <= 18; i += 1) { const a = i / 18 * P.TAU; const rr = r * (i % 2 ? 1 : 0.9); ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr * 0.96); } }, { drop: 5, soft: 8, dark: 0.22 });
    fibre(ctx, roll, 150, 206);
  }
  function sheep(ctx) {
    for (const x of [22, 30, 46, 54]) P.line(ctx, [[x, 38], [x, 52]], 4, css([92, 82, 84]));
    cut(ctx, [252, 250, 242], () => { for (let i = 0; i < 12; i += 1) { const a = i / 12 * P.TAU; ctx.lineTo(39 + Math.cos(a) * 27, 27 + Math.sin(a) * 16); ctx.arc(39 + Math.cos(a + 0.26) * 26, 27 + Math.sin(a + 0.26) * 15, 7, a - 1, a + 1.5); } }, { drop: 3, soft: 5 });
    cut(ctx, [92, 82, 84], () => ctx.ellipse(66, 22, 9, 11, 0.4, 0, P.TAU), { drop: 2, soft: 3 });
    P.disc(ctx, 69, 19, 1.6, "#fff");
  }
  const flower = (c) => (ctx) => {
    P.line(ctx, [[40, 150], [40, 44]], 4, css([128, 160, 112]));
    for (const s of [-1, 1]) cut(ctx, [142, 176, 120], () => { ctx.moveTo(40, 122); ctx.quadraticCurveTo(40 + s * 16, 88, 40 + s * 36, 92); ctx.quadraticCurveTo(40 + s * 26, 120, 40, 126); }, { drop: 3, soft: 4 });
    for (const [n, r, k] of [[7, 32, 1], [7, 21, 1.14]]) cut(ctx, tone(c, k), () => { for (let i = 0; i <= n * 6; i += 1) { const a = i / (n * 6) * P.TAU; const rr = r * (0.76 + 0.24 * Math.cos(a * n)); ctx.lineTo(40 + Math.cos(a) * rr, 40 + Math.sin(a) * rr); } }, { drop: 3, soft: 5 });
    cut(ctx, [250, 214, 128], round(ctx, 40, 40, 8), { drop: 2, soft: 3 });
  };
  function star(ctx) {
    P.line(ctx, [[30, 0], [30, 262]], 1.2, "rgba(130,110,110,0.4)");
    cut(ctx, [255, 234, 170], () => { for (let i = 0; i < 10; i += 1) { const a = -Math.PI / 2 + i / 10 * P.TAU; const r = i % 2 ? 11 : 25; ctx.lineTo(30 + Math.cos(a) * r, 286 + Math.sin(a) * r); } ctx.closePath(); }, { drop: 4, soft: 6, dark: 0.24 });
  }
  function bow(ctx, roll) {
    [[220, 128, 118], [240, 184, 120], [250, 226, 150], [156, 192, 150], [140, 178, 200], [178, 152, 188]].forEach((c, i) => cut(ctx, c, () => { ctx.arc(330, 340, 320 - i * 22, Math.PI, 0); ctx.arc(330, 340, 298 - i * 22, 0, Math.PI, true); }, { drop: 3, soft: 5, dark: 0.18 }));
    fibre(ctx, roll, 660, 344);
  }
  function ground(ctx, roll, w, h) {
    for (const [down, c] of [[0, [170, 194, 134]], [46, [158, 184, 126]], [104, [146, 172, 118]]]) {
      cut(ctx, c, () => { ctx.moveTo(-20, h + 30); for (let x = -20; x <= w + 20; x += 15) ctx.lineTo(x, front(x) - 780 + down * (1 + 0.12 * Math.sin(x * 0.006)) + (Math.floor(x / 15) % 2 ? 0 : 5)); ctx.lineTo(w + 20, h + 30); }, { drop: 12, soft: 20 });
    }
    fibre(ctx, roll, w, h);
    //: The fold of the book.
    const g = ctx.createLinearGradient(w / 2 - 50, 0, w / 2 + 50, 0);
    for (const [at, a] of [[0, 0], [0.49, 0.16], [0.51, 0], [1, 0]]) g.addColorStop(at, `rgba(70,60,50,${a})`);
    ctx.globalCompositeOperation = "source-atop";
    ctx.fillStyle = g;
    ctx.fillRect(w / 2 - 50, 0, 100, h);
  }

  // --- the place ----------------------------------------------------------------
  screensaverPlaces.paper = (kit) => {
    const { roll } = kit;
    const start = roll.of(0.05, 0.7) * DAY;
    //: What stands on the hills folds down and up again, each in its own time.
    const fold = (x, name, far, y, s) => ({ x, name, far, y, s, up: 1, to: 1, next: roll.of(30, 200) });
    const HOUSES = [["house0", 0.52, 700], ["house1", 0.52, 720], ["house2", 0.34, 640], ["tree0", 0.52, 720], ["tree1", 0.34, 636], ["mill", 0.52, 706]];
    const S = {
      folds: HOUSES.map(([name, far, y], i) => fold(220 + i * 250 + roll.near(60), name, far, y, name === "mill" ? 1.05 : roll.of(0.66, 0.92))),
      trees: L.list(4, (i) => fold([170, 760, 1460, 2100][i] + roll.near(50), `tree${i % 3}`, 1, 0, roll.of(1.1, 1.45))),
      clouds: L.list(5, (i) => ({ x: i * 460 + roll.near(120), y: roll.of(-250, -90), s: roll.of(0.7, 1.15), v: roll.of(3, 7), p: roll() * 9 })),
      sheep: L.list(4, () => ({ x: roll.of(300, 2000), way: 1, go: 0, wait: roll.of(2, 20) })),
      flowers: L.list(11, (i) => ({ x: 60 + i * 212 + roll.near(70), k: i % 3, p: roll() * 9, s: roll.of(0.6, 0.95), y: roll.of(905, 965) })),
      stars: L.list(9, (i) => ({ x: (i + roll.of(0.2, 0.8)) / 9, y: roll.of(20, 210), p: roll() * 9 })),
      train: L.sometimes(kit, { gap: [30, 90], lasts: [44, 58], start: () => ({ way: 1 }) }),
      balloon: L.sometimes(kit, { gap: [20, 120], lasts: [110, 160], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(190, 330), s: roll.of(0.8, 1.2) }) }),
      whale: L.sometimes(kit, { gap: [40, 160], lasts: [15, 21], start: () => ({ x: roll.of(0.2, 0.7) }) }),
      bow: L.sometimes(kit, { gap: [240, 800], lasts: [60, 90], start: () => ({ x: roll.of(0.1, 0.4) }) }),
      birds: L.flock(kit, { n: 7, high: [130, 330], gap: [20, 80], tint: [0.98, 0.97, 0.95], size: 24 }), puffs: [],
    };
    const look = { amb: [1, 1, 1], key: [0, 0, 0], air: [0.96, 0.95, 0.92], rim: [0, 1, 0.5], rimC: [0, 0, 0], season: [0, 0, 0, 0] };
    const day = () => ((kit.t + start) % DAY) / DAY;
    const hue = (n) => { const q = day() * 4; const i = Math.floor(q); return mix(HOURS[i][n], HOURS[(i + 1) % 4][n], ease(0.35, 1, q - i)); };
    const plain = { season: false };
    const spin = {};

    return {
      wide: WIDE, line: 700, S, ink: "dark",
      world: { sky: ["clear"], hour: "day" },
      start: () => ({ x: roll.of(700, 1500) }),
      ground: (x) => ({ y: front(x) + 12, size: 0.92, tilt: Math.cos(x * 0.0026 + 1) * 0.034 }),
      light: () => Object.assign(look, { amb: hue(0) }),
      lightOn: () => hue(0),
      spots: [
        { id: "flowers", x: 540, secs: [10, 18], acts: ["plant", "crouch"], when: () => 1.3 }, { id: "tree", x: 860, secs: [30, 70], acts: ["read", "nap"], when: () => 1.3 },
        { id: "sheep", x: 1160, pose: "sit", secs: [20, 50], acts: ["look", "daydream"], when: () => 1.2 }, { id: "kite", x: 1360, secs: [14, 28], acts: ["dance", "juggle", "stretch"], when: () => 1 },
        { id: "sea", x: 1640, secs: [16, 40], acts: ["look", "sketch"], when: () => 1.1 }, { id: "picnic", x: 1900, pose: "sit", secs: [24, 60], acts: ["tea", "rest"], when: () => 1.1 }, { id: "lie", x: 330, secs: [26, 60], acts: ["lie"], when: () => 0.8 },
      ],
      paint: () => [
        ["hill0", 1900, 460, hill(0)], ["hill1", 2000, 420, hill(1)], ["hill2", 2200, 360, hill(2)], ["disc", 180, 590, disc], ["cloud", 240, 420, cloud], ["star", 60, 320, star], ["bow", 660, 344, bow],
        ["sea0", 1980, 130, waves([150, 190, 200])], ["sea1", 1980, 130, waves([126, 172, 188])], ["sea2", 1980, 130, waves([104, 154, 174])],
        ["house0", 160, 190, house([244, 226, 200], [198, 104, 86])], ["house1", 160, 190, house([232, 214, 214], [110, 140, 150])], ["house2", 160, 190, house([246, 234, 206], [212, 156, 92])],
        ["mill", 150, 226, mill], ["sails", 200, 200, sails], ["tree0", 150, 206, tree], ["tree1", 150, 206, tree], ["tree2", 150, 206, tree],
        ["ship", 150, 132, ship], ["whale", 224, 124, whale], ["balloon", 146, 184, balloon], ["engine", 82, 62, wagon([190, 92, 80], true)], ["wagon0", 80, 62, wagon([112, 150, 152])], ["wagon1", 80, 62, wagon([226, 172, 104])], ["sheep", 84, 56, sheep, { share: 1.3 }],
        ["ground", WIDE, 230, ground],
        ...[0, 1, 2].map((i) => [`flower${i}`, 80, 152, flower([[224, 122, 104], [236, 176, 92], [150, 142, 190]][i]), { front: true }]),
      ],
      frame(k, t, dt) {
        const { back: stage, cam, size, pictures: pic, sheet } = k;
        const [w] = size;
        const q = day();
        const sun = [w * (0.08 + q * 0.84), 640 - Math.sin(clamp(q * 1.08) * Math.PI) * 470];
        const [outer, inner] = [hue(1), hue(2)];
        stage.draw("rings", SKY_FS, { sun, outer: outer.map((v) => v / 255), inner: inner.map((v) => v / 255) }, undefined, {}, (ctx) => {
          for (let r = 6; r >= 0; r -= 1) P.disc(ctx, sun[0], sun[1], r === 6 ? 3000 : (r + 1) * 168, css(mix(inner, outer, r / 6)));
        });
        const evening = ease(0.8, 0.88, q) * ease(1, 0.95, q);
        for (const one of S.stars) stage.layer(pic.star, [one.x * w - 30 + Math.sin(t * 0.5 + one.p) * 4, one.y - 540 + 330 * evening, 60, 320], plain);
        stage.layer(pic.disc, [sun[0] - 90, sun[1] - 500, 180, 590], plain);
        S.bow.draw((g, one) => { const up = ease(0, 0.1, g) * ease(1, 0.9, g); stage.layer(pic.bow, [one.x * w, 640 - 344 * up, 660, 344], plain); });
        hang(stage, pic, t, [0, 1, 2], 0.8);
        S.balloon.draw((g, one) => stage.layer(pic.balloon, [(one.way > 0 ? -180 + g * (w + 360) : w + 180 - g * (w + 360)) - 73, one.y + Math.sin(t * 0.4) * 16, 146 * one.s, 184 * one.s], plain));
        S.birds(stage);
        for (const [i, [y, , , far]] of HILLS.entries()) {
          stage.layer(pic[`hill${i}`], [-40 - cam.x * far, y - 60, pic[`hill${i}`].w, pic[`hill${i}`].h], plain);
          if (i === 1) S.train.draw((g) => rail(stage, pic, g, w, t, dt));
          for (const one of S.folds) if (one.far === far) pop(stage, pic, one, t, dt);
        }
        hang(stage, pic, t, [3, 4], 1);
        //: The sea between the hills and the meadow: three strips, each going the other way.
        for (let i = 0; i < 3; i += 1) {
          const go = Math.sin(t * (0.5 + i * 0.07) + i * 2) * 26 * (i % 2 ? -1 : 1);
          const y = 716 + i * 26 + Math.sin(t * 0.7 + i) * 4;
          if (i === 1) stage.layer(pic.ship, [((t * 9 + 300) % (w + 400)) - 200, y - 104 + Math.sin(t * 0.9) * 5, 150, 132], { ...plain, sway: [Math.sin(t * 0.9) * 6, 0, 0, 1] });
          if (i === 2) S.whale.draw((g, one) => { const up = ease(0, 0.2, g) * ease(1, 0.8, g); stage.layer(pic.whale, [one.x * w, y + 34 - 116 * up, 224, 124], plain); });
          stage.layer(pic[`sea${i}`], [-60 - ((cam.x * (0.6 + i * 0.1)) % 90) + go, y, 1980, 130], plain);
          if (w > 1800) stage.layer(pic[`sea${i}`], [1920 - ((cam.x * (0.6 + i * 0.1)) % 90) + go, y, 1980, 130], plain);
        }
        for (const one of S.trees) pop(stage, pic, one, t, dt);
        stage.layer(pic.ground, [-cam.x, 780, WIDE, 230], plain);
        flock(stage, pic, t, dt);
        for (const one of S.puffs) { const age = t - one.at; stage.sprite(sheet, k.cells.disc, one.x + age * 5, one.y - age * 15, 10 + age * 7, 10 + age * 7, 0, [1, 0.99, 0.97], clamp(1 - age / 4)); }
        S.puffs = S.puffs.filter((one) => t - one.at < 4);
        k.guest?.shadow(stage, { alpha: 0.5 });
      },
      fore(k, t) {
        const { front: stage, cam, pictures: pic } = k;
        for (const one of S.flowers) {
          const g = k.guest;
          const near = g ? clamp(1 - Math.abs(g.x - one.x) / 130) : 0;
          const h = 152 * one.s * (1 + near * 0.16 + 0.03 * Math.sin(t * 1.4 + one.p));
          stage.layer(pic[`flower${one.k}`], [one.x - cam.x - 40 * one.s, one.y + 60 - h, 80 * one.s, h], { ...plain, sway: [6 + near * 7, 0.01, 1.2, 1.4] });
        }
      },
    };

    function hang(stage, pic, t, which, far) {
      for (const i of which) {
        const one = S.clouds[i];
        const span = kit.size[0] + 700;
        const x = ((((one.x + t * one.v - kit.cam.x * 0.2 * far) % span) + span) % span) - 350;
        stage.layer(pic.cloud, [x, one.y + Math.sin(t * 0.3 + one.p) * 9, 240 * one.s, 420 * one.s], { ...plain, sway: [Math.sin(t * 0.4 + one.p) * 5, 0, 0, 1], flip: 0 });
      }
    }
    //: Up out of the page and flat into it again; the foot stays where it is.
    function pop(stage, pic, one, t, dt) {
      if (t > one.next) [one.to, one.next] = [1 - one.to, t + (one.to ? roll.of(6, 16) : roll.of(90, 300))];
      one.v = (one.v || 0) + ((one.to - one.up) * 26 - (one.v || 0) * 5) * Math.min(dt, 0.04);
      one.up = clamp(one.up + one.v * Math.min(dt, 0.04), 0, 1.12);
      if (one.up < 0.02) return;
      const picture = pic[one.name];
      const [w, h] = [picture.w * one.s, picture.h * one.s];
      const x = one.x * (one.far < 1 ? 1.1 : 1) - kit.cam.x * one.far;
      const foot = one.far === 1 ? front(one.x) + 22 : one.y;
      stage.layer(picture, [x - w / 2, foot - h * one.up, w, h * one.up], plain);
      if (one.name === "mill") stage.sprite((spin.picture = pic.sails, spin), [0, 0, 1, 1], x, foot - h * one.up + 72 * one.s * one.up, 200 * one.s, 200 * one.s * one.up, t * 0.5, hue(0), 1);
    }
    function rail(stage, pic, g, w, t, dt) {
      const head = -120 + g * (w + 620);
      const y = (x) => 634 + Math.sin(x * 0.006 + 2) * 12;
      ["engine", "wagon0", "wagon1", "wagon0", "wagon1"].forEach((name, i) => { const x = head - i * 78; stage.layer(pic[name], [x, y(x) - 56 + Math.abs(Math.sin(t * 9 + i)) * 1.2, 80, 62], plain); });
      if (roll() < dt * 2.4) S.puffs.push({ x: head + 62, y: y(head) - 58, at: t });
    }
    function flock(stage, pic, t, dt) {
      for (const one of S.sheep) {
        one.wait -= dt;
        //: They keep off one another and off whoever is sitting there.
        const by = [kit.guest, ...S.sheep].find((other) => other && other !== one && Math.abs(other.x - one.x) < 96);
        if (by) Object.assign(one, { go: 1, wait: Math.max(one.wait, 1), way: by.x > one.x || (by.x === one.x && S.sheep.indexOf(by) > S.sheep.indexOf(one)) ? -1 : 1 });
        if (one.wait < 0) Object.assign(one, one.go ? { go: 0, wait: roll.of(6, 30) } : { go: 1, wait: roll.of(2, 7), way: one.x > 2000 ? -1 : one.x < 260 ? 1 : roll() < 0.5 ? 1 : -1 });
        if (one.go) one.x += one.way * dt * 20;
        const hop = one.go ? Math.abs(Math.sin(t * 5 + one.x * 0.02)) * 7 : 0;
        stage.sprite(kit.sheet, kit.cells.glow, one.x - kit.cam.x, front(one.x) + 6, 96 - hop * 3, 16, 0, [0.1, 0.12, 0.08], 0.34);
        stage.layer(pic.sheep, [one.x - kit.cam.x - 42 * one.way, front(one.x) - 44 - hop, 84 * one.way, 56], plain);
      }
    }
  };
})();
