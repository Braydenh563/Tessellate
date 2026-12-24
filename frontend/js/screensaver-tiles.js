// screensaver-tiles.js: Folding tiles (L-general-4650), for what the app is named after. It is meant to feel like a
// courtyard that cannot decide on its floor: warm walls, a fountain, orange trees, and tiles that every so often turn
// over one after another, out from where the companion stands, into another way of covering the ground. Court opens on court
// without an end (L-general-5600); how far a thing goes with the camera is how near its foot is on the floor (`share`).
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const LINE = 640; // where the wall meets the floor
  const EYE = 442; // the height the floor runs away to
  const FEET = 838;
  const share = (y) => (y - EYE) / (FEET - EYE);
  const [NEAR, DEEP] = [52, 19]; // the floor's measure: how wide and how deep a tile is
  const BAY = 270; // one arch of the wall; three make a piece, with half a pillar at each end
  const FRONT = 1012; // the foot of what stands between us and the court
  const KINDS = 6;
  //: Glazes: four of a tile and the joint between, each set one a potter could fire.
  const GLAZES = [
    [[222, 206, 176], [62, 96, 118], [178, 92, 62], [228, 178, 92]], [[230, 220, 198], [96, 124, 104], [198, 142, 74], [70, 74, 86]],
    [[214, 190, 160], [148, 70, 56], [86, 110, 122], [236, 214, 168]], [[226, 216, 196], [58, 84, 104], [120, 150, 148], [204, 116, 74]],
    [[218, 200, 168], [112, 92, 78], [164, 128, 84], [76, 104, 96]],
  ];

  const FLOOR_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise; uniform float time, shift, wave, wet; uniform int from, to; uniform vec2 origin, mid;
uniform vec3 a0, a1, a2, a3, b0, b1, b2, b3, light, air, shine; uniform vec4 lamp; uniform vec3 lampC;
${screensaverTilings}
vec3 pick(bool b, float k){ if (b) return k < 0.5 ? b0 : k < 1.5 ? b1 : k < 2.5 ? b2 : b3; return k < 0.5 ? a0 : k < 1.5 ? a1 : k < 2.5 ? a2 : a3; }
void main(){ float z = 300.0 / (at.y - ${EYE}.0), down = at.y - 560.0; vec2 p = vec2((at.x - mid.x) * z / ${NEAR}.0 + shift, z * ${DEEP}.0);
  float blur = max(length(vec2(dFdx(p.x), dFdy(p.x))), length(vec2(dFdx(p.y), dFdy(p.y))));
  vec2 id = floor(p * 0.5), c = (id + 0.5) * 2.0, q = p - c; float turn = clamp((wave - length((c - origin) * vec2(1.0, 0.8)) + hash(id) * 1.6) / 2.6, 0.0, 1.0);
  turn = turn * turn * (3.0 - 2.0 * turn); float s = cos(turn * 3.14159265); bool other = turn > 0.5; bool way = hash(id + 3.0) > 0.5; float side = way ? q.x : q.y;
  float gap = smoothstep(abs(s) - blur, abs(s) + blur, abs(side)); float tilt = sin(turn * 3.14159265);
  vec2 r = way ? vec2(q.x / max(abs(s), 0.02), q.y) : vec2(q.x, q.y / max(abs(s), 0.02));
  vec3 tile = tiling(other ? to : from, c + r); vec3 col = pick(other, tile.y) * (0.86 + 0.24 * tile.z);
  col *= 0.9 + 0.22 * (texture(noise, p * 0.11).r + texture(noise, p * 0.9).g * 0.5 - 0.5);
  float joint = smoothstep(0.018 - blur * 0.5, 0.034 + blur, tile.x); float bevel = smoothstep(0.03, 0.085, tile.x);
  col = mix(col * vec3(0.5, 0.47, 0.45), col * (0.93 + 0.07 * bevel), mix(1.0, joint, exp(-blur * 3.0)));
  col *= 1.0 - tilt * 0.42 * (side * s > 0.0 ? 1.0 : 0.25); col = mix(col, (a0 + a2 + b0 + b2) * 0.115 + vec3(0.05, 0.04, 0.03), gap * tilt);
  float n = texture(noise, p * 0.05 + 0.3).r; float puddle = wet * smoothstep(0.42, 0.62, n);
  vec3 lit = light; float by = mod(at.x - lamp.x + ${BAY * 1.5}.0, ${BAY * 3}.0) - ${BAY * 1.5}.0; for (int i = -1; i < 2; i++) { vec2 d = vec2(by + float(i) * ${BAY * 3}.0, at.y - lamp.y) / vec2(lamp.z, lamp.z * 0.42); lit += lampC * lamp.w * exp(-dot(d, d) * 2.2); }
  col *= lit; float gloss = pow(1.0 - clamp(down / 460.0, 0.0, 1.0), 2.0);
  col = mix(col, shine, clamp(gloss * 0.2 + puddle * (0.32 + gloss * 0.5) + wet * 0.12, 0.0, 0.85) * (1.0 - gap));
  col = mix(col, air, 0.3 * gloss); col += (texture(noise, at * 0.013).b - 0.5) * 0.014; o = vec4(col, 1.0); }`;

  // --- what is painted ----------------------------------------------------------
  function town(ctx, roll, w, h) {
    const line = P.wave(roll, 0.002, 4);
    P.land(ctx, w, h, (x) => h - 150 - 46 * line(x) * P.inner(x, w), { colour: [132, 140, 122], roll, strokes: 1 });
    for (let x = 170; x < w - 250; x += roll.of(34, 92)) {
      const [y, tall, wide] = [h - 60, roll.of(60, 168), roll.of(44, 88)];
      const c = tone(roll.pick([[214, 188, 154], [198, 166, 134], [224, 206, 176]]), roll.of(0.9, 1.05));
      ctx.fillStyle = css(c);
      ctx.fillRect(x, y - tall, wide, tall + 60);
      ctx.fillStyle = css(tone(c, 0.7), 0.5);
      ctx.fillRect(x + wide * 0.72, y - tall, wide * 0.28, tall + 60);
      if (roll() < 0.24) { P.disc(ctx, x + wide / 2, y - tall, wide * 0.42, css([112, 142, 138]), wide * 0.42); P.line(ctx, [[x + wide / 2, y - tall - wide * 0.4], [x + wide / 2, y - tall - wide * 0.66]], 2, css([176, 150, 92])); } else {
        ctx.fillStyle = css([176, 108, 80]);
        ctx.fillRect(x - 3, y - tall - 5, wide + 6, 7);
      }
      for (let k = 0; k < 4; k += 1) { ctx.fillStyle = css([92, 80, 78], 0.75); ctx.fillRect(x + roll.of(6, wide - 14), y - tall + roll.of(12, tall - 10), 7, 12); }
    }
    for (let i = 0; i < 16; i += 1) { const x = roll.of(180, w - 180); P.shape(ctx, css(tone([62, 84, 66], roll.of(0.8, 1.2))), () => { const t = roll.of(90, 190); ctx.moveTo(x - 9, h); ctx.quadraticCurveTo(x - 13, h - t * 0.5, x, h - 50 - t); ctx.quadraticCurveTo(x + 13, h - t * 0.5, x + 9, h); }); }
    P.feather(ctx, w, h);
  }
  //: What an arch may hold: a door, a window over a bench, jars; and what may climb over it.
  const wall = (c) => (ctx, roll, w, h) => {
    const holds = [0, 1, 2].map(() => Math.floor(roll() * 3));
    ctx.fillStyle = css(c);
    ctx.fillRect(0, 60, w, h);
    for (let i = 0; i < 230; i += 1) P.glow(ctx, roll() * w, 60 + roll() * h, roll.of(20, 120), roll() < 0.5 ? tone(c, 1.12) : tone(c, 0.8), 0.13);
    for (let i = 0; i < 5; i += 1) { const [x, y] = [roll.of(50, w - 60), roll.of(90, 200)]; for (let k = 0; k < 7; k += 1) P.boards(ctx, x + roll.near(40), y + k * 8, roll.of(14, 26), 7, { colour: [186, 122, 90], roll, wide: 26, across: true, alpha: 0.75 }); }
    //: Roof tiles along the top.
    for (let x = 0; x < w; x += w / 39) for (let r = 0; r < 2; r += 1) { const cc = tone([188, 108, 76], roll.of(0.78, 1.16)); P.shape(ctx, css(cc), () => { ctx.moveTo(x + r * 10, 34 + r * 18); ctx.quadraticCurveTo(x + r * 10 + 10, 24 + r * 18, x + r * 10 + 20, 34 + r * 18); ctx.lineTo(x + r * 10 + 19, 58 + r * 16); ctx.quadraticCurveTo(x + r * 10 + 10, 50 + r * 16, x + r * 10 + 1, 58 + r * 16); }); }
    ctx.fillStyle = css([90, 62, 50], 0.4);
    ctx.fillRect(0, 74, w, 14);
    for (const [i, kind] of holds.entries()) arch(ctx, roll, BAY * (i + 0.5), h, kind, c);
    //: A band of small tiles at the foot, the arches' steps, and what climbs.
    for (let x = 0; x < w; x += 23) if (Math.abs((x % BAY) - BAY / 2) >= 92) for (let r = 0; r < 3; r += 1) { ctx.fillStyle = css(tone(GLAZES[0][(Math.floor(x / 23) + r) % 4], roll.of(0.85, 1.1))); ctx.fillRect(x, h - 72 + r * 23, 21.5, 21.5); }
    if (roll() < 0.7) for (const [x, wide, colour] of [[roll.of(230, w - 230), roll.of(110, 200), roll.pick([[206, 78, 118], [228, 148, 88], [232, 224, 214], [150, 110, 180]])]]) {
      for (let i = 0; i < 26; i += 1) { const [px, py] = [x + roll.near(wide), 66 + roll() ** 1.5 * 180]; P.line(ctx, [[px, 60], [px + roll.near(20), py]], 2, css([92, 78, 58], 0.8)); P.leaves(ctx, px, py, roll.of(20, 44), { colour: [92, 122, 72], roll, dab: 4.4, many: 0.7 }); P.leaves(ctx, px + roll.near(18), py + 6, roll.of(16, 36), { colour, roll, dab: 4.6, many: 0.9 }); }
    }
    //: Half a pillar at each end, so the next piece of wall goes on from it.
    for (const x of [0, w]) { P.boards(ctx, x - 24, 76, 48, h - 76, { colour: tone(c, 1.08), roll: P.dice(5), wide: 48 }); for (const [y, wide] of [[74, 32], [h - 30, 31]]) P.boards(ctx, x - wide, y, wide * 2, y < 100 ? 18 : 30, { colour: tone(c, 0.96), roll: P.dice(6), wide: 80, across: true }); }
  };
  function arch(ctx, roll, x, h, kind, c) {
    const [r, top] = [78, 250];
    const hole = (grow) => { ctx.moveTo(x - r - grow, h + 4); ctx.lineTo(x - r - grow, top); ctx.arc(x, top, r + grow, Math.PI, 0); ctx.lineTo(x + r + grow, h + 4); };
    P.shape(ctx, css(tone(c, 1.12)), () => hole(15));
    for (let k = 0; k <= 12; k += 1) { const a = Math.PI + k / 12 * Math.PI; P.line(ctx, [[x + Math.cos(a) * r, top + Math.sin(a) * r], [x + Math.cos(a) * (r + 15), top + Math.sin(a) * (r + 15)]], 1.4, css(tone(c, 0.7), 0.7)); }
    ctx.save();
    ctx.beginPath();
    hole(0);
    ctx.clip();
    const g = ctx.createLinearGradient(x - r, 0, x + r, 0);
    g.addColorStop(0, css([92, 68, 58]));
    g.addColorStop(0.4, css([148, 114, 90]));
    g.addColorStop(1, css([166, 130, 102]));
    ctx.fillStyle = g;
    ctx.fillRect(x - r, 100, r * 2, h);
    if (kind === 1) {
      P.boards(ctx, x - 44, 262, 88, h - 262, { colour: roll.pick([[72, 108, 116], [118, 84, 60], [96, 116, 88]]), roll, wide: 15 });
      for (const y of [300, 420]) P.boards(ctx, x - 44, y, 88, 8, { colour: [70, 60, 56], roll, wide: 50, across: true });
      P.disc(ctx, x + 32, 366, 5, css([206, 170, 100]));
    } else if (kind === 0) {
      ctx.fillStyle = css([70, 58, 60]);
      ctx.fillRect(x - 36, 250, 72, 96);
      P.boards(ctx, x - 40, 294, 80, 6, { colour: [140, 104, 74], roll, wide: 40, across: true });
      P.boards(ctx, x - 3, 250, 6, 96, { colour: [140, 104, 74], roll, wide: 6 });
      P.boards(ctx, x - 62, h - 48, 124, 12, { colour: [150, 114, 82], roll, wide: 12, across: true });
      for (const dx of [-54, 44]) P.boards(ctx, x + dx, h - 38, 10, 40, { colour: [120, 90, 66], roll, wide: 10 });
    } else {
      P.stone(ctx, x - 24, h - 4, 44, 82, { roll, colour: [186, 116, 82], moss: 0 });
      P.leaves(ctx, x - 24, h - 104, 42, { colour: [98, 128, 78], roll, dab: 5 });
      P.stone(ctx, x + 32, h - 2, 34, 46, { roll, colour: [92, 124, 126], moss: 0 });
    }
    const shade = ctx.createLinearGradient(0, top - r, 0, top + 90);
    shade.addColorStop(0, "rgba(30,18,16,0.62)");
    shade.addColorStop(1, "rgba(30,18,16,0)");
    ctx.fillStyle = shade;
    ctx.fillRect(x - r, 100, r * 2, 300);
    ctx.restore();
  }
  function fountain(ctx, roll) {
    const c = [214, 202, 180];
    const bowl = (y, r, deep, k) => {
      const g = ctx.createLinearGradient(230 - r, 0, 230 + r, 0);
      for (const [at, s] of [[0, 0.9], [0.3, 1.12], [1, 0.62]]) g.addColorStop(at, css(tone(c, s * k)));
      P.shape(ctx, g, () => { ctx.ellipse(230, y, r, r * 0.17, 0, 0, Math.PI); ctx.bezierCurveTo(230 - r, y + deep * 0.7, 230 - r * 0.5, y + deep, 230, y + deep); ctx.bezierCurveTo(230 + r * 0.5, y + deep, 230 + r, y + deep * 0.7, 230 + r, y); });
      P.disc(ctx, 230, y, r, css(tone(c, 1.14)), r * 0.17);
      P.disc(ctx, 230, y + 1, r - 9, css([92, 134, 142]), (r - 9) * 0.16);
    };
    P.boards(ctx, 214, 116, 32, 140, { colour: c, roll, wide: 16 });
    bowl(236, 218, 70, 1);
    P.boards(ctx, 216, 132, 28, 96, { colour: tone(c, 1.04), roll, wide: 14 });
    bowl(112, 96, 44, 1.04);
    P.boards(ctx, 222, 58, 16, 52, { colour: c, roll, wide: 8 });
    P.disc(ctx, 230, 56, 13, css(tone(c, 1.1)));
    for (let k = 0; k < 17; k += 1) { const a = Math.PI * (0.06 + 0.88 * k / 16); const x = 230 + Math.cos(a) * 206; P.boards(ctx, x - 9, 262 + Math.sin(a) * 28, 18, 18, { colour: GLAZES[0][k % 4], roll, wide: 18 }); }
  }
  //: A tree in a pot, by its leaf and its fruit.
  const potted = (leaf, fruit, many = 26) => (ctx, roll) => {
    P.broadleaf(ctx, 150, 330, 330, { colour: leaf, roll, many: 1.2 });
    for (let i = 0; i < many; i += 1) { const [a, d] = [roll() * P.TAU, Math.sqrt(roll()) * 92]; const [x, y] = [150 + Math.cos(a) * d, 104 + Math.sin(a) * d * 0.8]; P.disc(ctx, x, y, 7, css(fruit)); P.disc(ctx, x - 2, y - 2, 2.6, css(mix(fruit, [255, 240, 200], 0.6))); }
    pot(ctx, roll, 150, 398, 100);
  };
  function pot(ctx, roll, x, foot, wide) {
    const [half, tall] = [wide / 2, wide * 0.92];
    const g = ctx.createLinearGradient(x - half, 0, x + half, 0);
    g.addColorStop(0, css([206, 124, 86]));
    g.addColorStop(1, css([124, 68, 48]));
    P.shape(ctx, g, () => { ctx.moveTo(x - half, foot - tall); ctx.lineTo(x + half, foot - tall); ctx.lineTo(x + half * 0.68, foot); ctx.lineTo(x - half * 0.68, foot); });
    P.shape(ctx, css([214, 136, 96]), () => ctx.rect(x - half * 1.12, foot - tall, wide * 1.12, wide * 0.16));
    for (let i = 0; i < 5; i += 1) P.disc(ctx, x - half * 0.76 + i * half * 0.38, foot - tall * 0.52, wide * 0.05, css(GLAZES[3][i % 4]));
  }
  function cypress(ctx, roll, w, h) {
    pot(ctx, roll, w / 2, h - 4, 74);
    for (let i = 0; i < 260; i += 1) { const v = roll(); const half = 34 * Math.sin(Math.PI * Math.min(1, v * 0.86 + 0.14)) ** 0.7; P.leaves(ctx, w / 2 + roll.near(half), 10 + v * (h - 92), 12, { colour: tone([72, 98, 70], roll.of(0.75, 1.2)), roll, dab: 5, many: 0.5 }); }
  }
  function jars(ctx, roll, w, h) {
    for (const [x, tall, c] of [[52, 150, [186, 116, 82]], [128, 104, [92, 124, 126]], [178, 70, [206, 170, 110]]]) { P.stone(ctx, x, h - 4, tall * 0.62, tall, { roll, colour: c, moss: 0 }); P.disc(ctx, x, h - 4 - tall, tall * 0.17, css(tone(c, 0.5)), tall * 0.05); }
  }
  function bench(ctx, roll, w, h) {
    for (const x of [20, w - 46]) P.boards(ctx, x, h - 46, 26, 44, { colour: [206, 190, 164], roll, wide: 26 });
    P.boards(ctx, 6, h - 60, w - 12, 16, { colour: [222, 206, 180], roll, wide: 60, across: true });
    for (let x = 10; x < w - 24; x += 22) { ctx.fillStyle = css(roll.pick(GLAZES[0])); ctx.fillRect(x, h - 57, 19, 10); }
  }
  //: A fruit stall under a striped cloth.
  function stall(ctx, roll, w, h) {
    const stripe = roll.pick([[196, 92, 72], [72, 118, 128], [214, 158, 76]]);
    for (const x of [22, w - 30]) P.boards(ctx, x, 60, 8, h - 64, { colour: [132, 98, 70], roll, wide: 8 });
    P.boards(ctx, 14, h - 92, w - 28, 14, { colour: [160, 120, 84], roll, wide: 60, across: true });
    P.boards(ctx, 24, h - 78, w - 48, 72, { colour: [120, 88, 62], roll, wide: 26 });
    for (let i = 0; i < 4; i += 1) {
      const x = 22 + i * (w - 44) / 4;
      const c = [[232, 142, 52], [226, 196, 80], [178, 62, 56], [122, 150, 74]][i];
      for (let k = 0; k < 26; k += 1) P.disc(ctx, x + roll.of(9, 58), h - 98 - roll() * 18, 7.5, css(tone(c, roll.of(0.82, 1.12))));
      P.boards(ctx, x + 2, h - 104, 64, 16, { colour: [178, 140, 98], roll, wide: 8, across: true });
    }
    for (let i = 0; i < 10; i += 1) { const [a, z] = [6 + i * (w - 12) / 10, 6 + (i + 1) * (w - 12) / 10]; P.shape(ctx, css(i % 2 ? [240, 226, 200] : stripe), () => { ctx.moveTo(w / 2 + (a - w / 2) * 0.86, 24); ctx.lineTo(w / 2 + (z - w / 2) * 0.86, 24); ctx.lineTo(z, 78); ctx.quadraticCurveTo((a + z) / 2, 96, a, 78); }); }
  }
  //: A pool let into the floor, tiled about its edge, with lilies.
  function pool(ctx, roll, w, h) {
    const [x, y, rx, ry] = [w / 2, h / 2, w / 2 - 6, h / 2 - 5];
    P.disc(ctx, x, y, rx, css([204, 188, 160]), ry);
    for (let k = 0; k < 46; k += 1) { const a = k / 46 * P.TAU; P.shape(ctx, css(GLAZES[1][k % 4]), () => { for (const [u, d] of [[0.012, 0.98], [0.124, 0.98], [0.124, 0.89], [0.012, 0.89]]) ctx.lineTo(x + Math.cos(a + u) * rx * d, y + Math.sin(a + u) * ry * d); }); }
    P.disc(ctx, x, y, rx * 0.87, css([46, 74, 82]), ry * 0.85);
    P.disc(ctx, x, y + 5, rx * 0.86, css([84, 132, 142]), ry * 0.8);
    for (let i = 0; i < 9; i += 1) { const [a, d] = [roll() * P.TAU, roll.of(0.3, 0.72)]; const [lx, ly, s] = [x + Math.cos(a) * rx * d, y + Math.sin(a) * ry * d, roll.of(14, 26)]; P.disc(ctx, lx, ly, s, css(tone([92, 132, 82], roll.of(0.85, 1.15))), s * 0.3); if (i % 3 === 0) for (let k = -2; k < 3; k += 1) P.disc(ctx, lx + k * 4, ly - 6 + Math.abs(k), 4, css([246, 206, 214]), 7, k * 0.4); }
  }
  //: What is between us and the court: a pot of lavender, and an orange bough that comes down over the view.
  function lavender(ctx, roll, w, h) {
    pot(ctx, roll, w / 2, h - 2, 130);
    for (let i = 0; i < 90; i += 1) { const a = roll.near(0.75); const long = roll.of(110, 210); const [x, y] = [w / 2 + Math.sin(a) * long, h - 116 - Math.cos(a) * long]; P.line(ctx, [[w / 2 + a * 50, h - 118], [(w / 2 + x) / 2 + a * 14, (h - 118 + y) / 2], [x, y]], 2.2, css(tone([104, 122, 92], roll.of(0.8, 1.2)))); for (let k = 0; k < 6; k += 1) P.disc(ctx, x - Math.sin(a) * k * 6, y + Math.cos(a) * k * 6, 4.6 - k * 0.3, css(tone([142, 112, 178], roll.of(0.8, 1.2)))); }
  }
  function bough(ctx, roll, w) {
    const tips = [[0.86, 330, 20], [0.66, 240, 13], [0.42, 230, 13], [0.16, 330, 18]].map(([turn, long, thick]) => P.limb(ctx, w / 2 + roll.near(30), -14, Math.PI * turn, long, thick, [96, 80, 66], roll, 0.25));
    for (const [x, y] of tips) for (let i = 0; i < 15; i += 1) { const u = roll.of(0.35, 1.1); P.leaves(ctx, P.mix(w / 2, x, u) + roll.near(74), P.mix(-14, y, u) + roll.near(34), roll.of(34, 62), { colour: [84, 120, 68], roll, dab: 8, many: 0.8 }); }
    for (let i = 0; i < 10; i += 1) { const [x, y] = roll.pick(tips); const [ox, oy] = [x + roll.near(110), y + roll.near(46) + 16]; P.disc(ctx, ox, oy, 15, css([232, 142, 52])); P.glow(ctx, ox - 5, oy - 5, 12, [255, 214, 140], 0.8); }
  }
  function lamp(ctx) {
    P.line(ctx, [[20, 0], [20, 12]], 2, css([70, 60, 54]));
    P.shape(ctx, css([92, 74, 58]), () => { ctx.moveTo(8, 20); ctx.lineTo(20, 9); ctx.lineTo(32, 20); });
    P.shape(ctx, css([242, 200, 130]), () => { ctx.moveTo(6, 21); ctx.lineTo(34, 21); ctx.lineTo(29, 47); ctx.lineTo(11, 47); });
    for (const [a, b] of [[6, 11], [20, 20], [34, 29]]) P.line(ctx, [[a, 21], [b, 47]], 2, css([92, 74, 58]));
    P.line(ctx, [[8, 33], [32, 33]], 1.4, css([92, 74, 58]));
    P.disc(ctx, 20, 49, 10, css([92, 74, 58]), 3);
  }
  function gecko(ctx) {
    const c = [122, 142, 96];
    ctx.beginPath(); ctx.moveTo(30, 12); ctx.bezierCurveTo(44, 14, 52, 24, 64, 14); ctx.lineWidth = 4; ctx.lineCap = "round"; ctx.strokeStyle = css(c); ctx.stroke();
    for (const [x, y] of [[14, 3], [15, 21], [30, 4], [31, 21]]) P.line(ctx, [[x + 5, 12], [x, y]], 2.4, css(c));
    P.disc(ctx, 22, 12, 13, css(c), 4.6); P.disc(ctx, 7, 12, 6.5, css(tone(c, 1.1)), 4.4); P.disc(ctx, 5, 9, 1.4, "#111");
  }
  //: The arcade's shadow on the floor when the sun is behind it.
  function shade(ctx, roll, w, h) {
    ctx.filter = "blur(5px)";
    ctx.fillStyle = "#fff";
    ctx.fillRect(-20, 0, w + 40, h * 0.3);
    for (let x = 0; x < w; x += w / 21) ctx.fillRect(x, h * 0.3, 21, 9);
    ctx.filter = "none";
    void roll;
  }


  // --- the courts ---------------------------------------------------------------
  //: Things that stand about: the picture's size, and its foot in it.
  const THINGS = {
    orange: [300, 404, 398], lemon: [300, 404, 398], olive: [300, 404, 398], cypress: [110, 330, 326], jars: [220, 170, 166], bench: [230, 66, 64], stall: [330, 300, 294], fountain: [460, 312, 294], pool: [560, 110, 55],
  };
  const COURTS = {
    fountain: { mark: "fountain", y: 842, trees: ["orange", "cypress"], small: ["bench", "jars"] }, pool: { mark: "pool", y: 772, trees: ["olive", "cypress"], small: ["bench", "jars", "cypress"] },
    market: { mark: "stall", y: 786, trees: ["lemon"], small: ["stall", "jars", "bench", "cypress"] }, grove: { mark: "olive", y: 800, trees: ["orange", "lemon", "olive"], small: ["bench", "cypress"] }, garden: { mark: "cypress", y: 790, trees: ["cypress", "lemon"], small: ["cypress", "bench", "cypress"] },
  };
  function courts(kit, turn) {
    const T = P.travel(kit, { kinds: ["pool", "market", "grove", "garden"], long: [1900, 2500], home: ["fountain", 3] });
    const [BACK, MIDDLE] = [690, 786];
    const thing = (name, x, y, s, flip = false) => ({ name, x, y, s: s * (0.36 + 0.64 * share(y)), flip });
    const spot = (id, x, acts, weight, more) => ({ id, x, secs: [24, 60], acts, when: () => weight, ...more });
    const small = T.row("small", { far: share(BACK), step: 330, reach: 200, make: (roll, x, at) => roll() < 0.6 && [thing(roll.pick(COURTS[at.kind].small), x + roll.of(80, 250), BACK, roll.of(0.95, 1.1), roll() < 0.5)] });
    const trees = T.row("trees", { far: share(MIDDLE), step: 640, reach: 220, make: (roll, x, at) => {
      const own = x + roll.of(140, 500);
      const mid = (at.mid - 800) * share(MIDDLE) + 800;
      return Math.abs(own - mid) > 400 && roll() < 0.85 && [thing(roll.pick(COURTS[at.kind].trees), own, MIDDLE, roll.of(0.95, 1.12), roll() < 0.5)];
    } });
    const about = { // by the middle of each court
      fountain: (x, i) => [spot(`rim ${i}`, x - 150, ["look", "tea", "daydream"], 1.8, { y: 822, pose: "sit" }), spot(`splash ${i}`, x + 330, ["dance", "juggle"], 1, { secs: [12, 20], when: (w) => 1.2 - w.rain * 2, on: () => turn(x + 330) })],
      pool: (x, i) => [spot(`pool ${i}`, x - 60, ["look", "sketch", "rest"], 1.5, { pose: "sit" })], market: (x, i) => [spot(`stall ${i}`, x - 230, ["look", "stretch"], 1.4, { secs: [14, 30], face: 1 })],
      grove: (x, i) => [spot(`tree ${i}`, x - 190, ["read", "nap"], 1.5, { secs: [30, 70], acts: (w) => (w.night > 0.6 ? ["nap", "stars"] : ["read", "nap"]) })], garden: (x, i) => [spot(`water ${i}`, x + 110, ["plant", "crouch"], 1.2, { secs: [8, 13], face: -1, when: (w) => 1.2 - w.rain })],
    };
    const marks = T.marks("mark", (roll, at) => {
      const { mark, y } = COURTS[at.kind];
      const far = mark === "fountain" ? 1 : share(y);
      return [{ ...thing(mark, at.mid, y, mark === "fountain" ? 1 : 1.12), far, id: at.i, spots: about[at.kind](at.mid, at.i) }];
    });
    const rests = T.row("rests", { step: 560, reach: 0, make: (roll, x, at, i) => {
      const own = x + roll.of(60, 500);
      return [{ x: x + 280, spots: [spot(`rest ${i}`, own, ...roll.pick([[["puzzle", "crouch", "sketch"], 1, { secs: [16, 30], when: (w) => 1.3 - w.rain * 2, on: () => turn(own) }], [["lie"], 1, { when: (w) => (w.rain > 0.1 ? 0 : 0.6 + w.stars) }], [["look", "rest"], 1, { y: 716, dry: true, when: (w) => 0.3 + w.rain * 4 }]]))] }];
    } });
    return {
      T, small, trees, marks, rests,
      wall: T.land("wall", { far: share(LINE), wide: BAY * 3, lap: 0, turned: false, kinds: ["wall0", "wall1", "wall2", "wall3", "wall4"] }), town: T.land("town", { far: 0.16, wide: 1900, kinds: ["town0", "town1"] }),
      fore: T.row("fore", { far: share(FRONT), step: 1700, reach: 200, make: (roll, x) => roll() < 0.75 && [{ x: x + roll.of(200, 1500), s: roll.of(0.85, 1.1), flip: roll() < 0.5 }] }),
      boughs: T.row("boughs", { far: 1.5, step: 2300, reach: 420, make: (roll, x) => roll() < 0.75 && [{ x: x + roll.of(400, 1900), y: roll.of(-70, -20), flip: roll() < 0.5 }] }),
    };
  }

  // --- the place ----------------------------------------------------------------
  screensaverPlaces.tiles = (kit) => {
    const { roll, cells } = kit;
    const glaze = () => { const one = roll.pick(GLAZES); return [one[0], kit.tint(one[1]), one[2], one[3]]; };
    const way = courts(kit, turn);
    const { T } = way;
    const plaster = T.rolls("plaster").pick([[226, 196, 156], [222, 172, 138], [230, 214, 190], [214, 184, 132], [196, 204, 196]]);
    const flowers = () => [...way.trees.near(kit.cam.x * way.trees.far - 300, kit.cam.x * way.trees.far + kit.size[0] + 300)].map((one) => [one.x + kit.cam.x * (1 - way.trees.far), 520]);
    const S = {
      fall: L.fall(kit, 220), stars: L.stars(kit, 300, { line: 420 }),
      swallows: L.flock(kit, { n: 9, high: [60, 240], gap: [24, 90], size: 15, when: () => kit.world.night < 0.6 }),
      petals: L.falling(kit, 26, { x: () => [kit.cam.x - 200, kit.cam.x + kit.size[0] + 200], y: [180, 460], ground: 900, tints: [[1, 0.5, 0.66], [1, 0.62, 0.72], [1, 0.74, 0.5]], cell: "petal", size: [8, 13] }),
      flies: L.butterflies(kit, flowers, 5), moths: L.fireflies(kit, 16, { x: [0, 1900], y: [420, 700], wrap: true }), rings: L.rings(kit, share),
      lizard: L.sometimes(kit, { gap: [40, 140], lasts: [16, 26], when: () => kit.world.night < 0.5, start: () => ({ x: (Math.floor((kit.cam.x * way.wall.far + roll.of(0.2, 0.8) * kit.size[0]) / BAY) + 0.02) * BAY + 34, way: 1 }) }),
      drops: L.list(64, () => ({ a: roll() * P.TAU, p: roll(), v: roll.of(0.85, 1.15) })), high: 1,
      from: Math.floor(roll() * KINDS), to: 0, wave: -4, next: roll.of(9, 18), origin: [0, 9], glazeA: glaze(), glazeB: glaze(),
    };
    S.to = (S.from + 1 + Math.floor(roll() * (KINDS - 1))) % KINDS;
    const lampOn = () => ease(0.14, 0.36, kit.world.dark);
    //: A point of the floor in tiles, as the picture's own sum has it.
    const tileAt = (x, y) => { const z = 300 / (y - EYE); return [(x - kit.cam.x - kit.size[0] / 2) * z / NEAR + shift(), z * DEEP]; };
    const shift = () => kit.cam.x * 300 / (FEET - EYE) / NEAR;
    //: The lanterns: one to a piece of wall, between its first two arches.
    const lamps = () => { const out = []; way.wall.each((_, sx) => out.push(sx + BAY)); return out; };

    const place = {
      endless: true, line: LINE, S,
      start: () => ({ x: way.marks.near(-3000, 5000).find((one) => one.name === "fountain").x - roll.of(200, 460) }),
      ground: () => ({ y: FEET, size: 0.88 }),
      lamps: () => lamps().slice(0, 4).map((x) => ({ x, y: 400, reach: 430, power: lampOn(), colour: [1.25, 0.8, 0.4] })),
      lightOn: (guest) => { const near = Math.max(0, 1 - Math.min(...lamps().map((x) => Math.abs(x - guest.x + kit.cam.x))) / 520); return kit.world.lit([1, 1, 1], 0.72).map((v, i) => v + near * lampOn() * [0.5, 0.33, 0.17][i]); },
      paint: () => [
        ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)], ["town0", 1900, 420, town, { share: 0.8 }], ["town1", 1900, 420, town, { share: 0.8 }],
        ...[0, 1, 2, 3, 4].map((i) => [`wall${i}`, BAY * 3, 480, wall(plaster)]), ["fountain", 460, 312, fountain], ["orange", 300, 404, potted([86, 122, 70], [232, 142, 52])], ["lemon", 300, 404, potted([104, 132, 74], [242, 212, 84], 20)],
        ["olive", 300, 404, potted([126, 138, 108], [84, 78, 66], 12)], ...Object.entries({ cypress, jars, bench, stall, pool }).map(([name, draw]) => [name, ...THINGS[name].slice(0, 2), draw]),
        ["lamp", 40, 54, lamp, { share: 1.3 }], ["gecko", 68, 26, gecko, { share: 1.4 }], ["shade", 900, 160, shade, { share: 0.6 }], ["lavender", 420, 330, lavender, { front: true }], ["bough", 860, 380, bough, { front: true }],
      ],
      frame(k, t, dt) {
        const { back: stage, world, cam, pictures: pic, sheet } = k;
        stage.held("town", cam.x, () => {
          stage.sky(world.sky, 520, true);
          S.stars(stage, world.stars);
          if (world.moon.up > 0 && world.night > 0.3) stage.copy(pic.moon, [world.moon.x - 27, world.moon.y - 27, 54, 54], { tone: [1, 1, 1, clamp(1 - world.cloud * 0.7)] });
          way.town.each((one, sx) => stage.layer(pic[one.kind], P.box(one.flip, sx, -118, 1900, 420), { fog: [0.34 + world.fog * 0.4, 0.2, 1], rim: 0.6 }));
        }, k.run.quiet ? 1 : 3);
        S.swallows(stage);
        floor(stage, k, t, dt);
        way.wall.each((one, sx) => stage.layer(pic[one.kind], [sx, LINE - 474, BAY * 3, 480], { fog: [world.fog * 0.2, 0, 1], season: false }));
        S.lizard.draw((q, one) => { const go = ease(0, 0.24, q) * 60 + ease(0.6, 1, q) * 110; stage.layer(pic.gecko, [one.x - cam.x * way.wall.far + 13, 330 - go * 0.9, 13, 34], { alpha: Math.min(1, q * 20, (1 - q) * 20), season: false }); });
        for (const x of lamps()) lantern(stage, k, x, t);
        shadows(stage, k);
        //: From the wall to the front: a pool half way out lies behind the tree before it.
        const all = [];
        for (const row of [way.small, way.trees]) row.each((one, sx) => all.push([row.far, one, sx]));
        way.marks.each((one) => all.push([one.far, one, one.x - cam.x - (cam.x - one.x + k.size[0] / 2) * (one.far - 1)]));
        for (const [, one, sx] of all.sort((a, b) => a[0] - b[0])) stand(stage, k, one, sx, t);
        S.flies(stage, (1 - world.dark) * (1 - world.rain * 2));
        S.moths.draw(stage, lampOn() * 0.6);
        if (world.rain > 0.1) S.rings.rain(stage, world.rain * 0.7, 690, 990);
        k.guest?.shadow(stage);
      },
      fore(k, t, dt) {
        const { front: stage, world, pictures: pic, frontSheet: sheet } = k;
        way.fore.each((one, sx) => stage.layer(pic.lavender, P.box(one.flip, sx - 210 * one.s, FRONT - 330 * one.s, 420 * one.s, 330 * one.s), { sway: [5 + world.gust * 9, 0.01, 1, 2.2], dim: 0.55 }));
        S.petals(stage, 0.35 + world.gust * 0.6, sheet, dt);
        S.fall(stage, sheet);
        way.boughs.each((one, sx) => stage.layer(pic.bough, P.box(one.flip, sx - 430, one.y, 860, 380), { sway: [5 + world.gust * 9, 0.01, 0.8, -1.4], dim: 0.62, season: false }));
      },
    };
    return T.spots(place, (from, to) => [...way.marks.near(from - 400, to + 400), ...way.rests.near(from, to)].flatMap((one) => one.spots).filter((one) => one.x > from && one.x < to));

    //: The floor turns again from under the companion, unless it is turning already.
    function turn(x) {
      if (S.wave > -3) return;
      S.origin = tileAt(x, FEET);
      S.wave = -2.6;
    }
    function floor(stage, k, t, dt) {
      const { world, size, cam } = k;
      if (S.wave > -3) {
        S.wave += dt * 1.9;
        if (S.wave > 62) {
          Object.assign(S, { from: S.to, glazeA: S.glazeB, glazeB: glaze(), wave: -4, next: t + roll.of(26, 60) });
          S.to = (S.from + 1 + Math.floor(roll() * (KINDS - 1))) % KINDS;
        }
      } else if (t > S.next) turn(k.guest?.x ?? cam.x + roll.of(0.2, 0.8) * size[0]);
      const { amb, key, air } = world.light;
      const glazes = Object.fromEntries([["a", S.glazeA], ["b", S.glazeB]].flatMap(([n, set]) => set.map((c, i) => [`${n}${i}`, c.map((v) => (v / 255) ** 1.1)])));
      const values = { shift: shift(), wave: S.wave, wet: world.wetness || 0, from: S.from, to: S.to, origin: S.origin, mid: [size[0] / 2, 0], ...glazes, light: amb.map((v, i) => v + key[i]), air, shine: mix(air, world.sky.low || air, 0.4), lamp: [BAY - ((cam.x * way.wall.far) % (BAY * 3)), 690, 620, lampOn()], lampC: [0.86, 0.52, 0.25] };
      stage.draw("floor", FLOOR_FS, values, [0, LINE - 6, size[0], 1006 - LINE], {}, (ctx) => flatFloor(ctx, values, size));
    }
    function flatFloor(ctx, { light, shift: by }, size) {
      const row = (z) => EYE + 300 * DEEP / z;
      for (let z = 9; z < 30; z += 1) for (let i = Math.floor(by - z * 1.2) - 1; i < by + z * 1.2 + 1; i += 1) {
        const x = (n, zz) => size[0] / 2 + (n - by) * NEAR * DEEP / zz;
        const [y0, y1] = [row(z + 1), row(z)];
        P.shape(ctx, css(S.glazeA[(((i + z) % 2) + 2) % 2].map((v, c) => v * light[c])), () => { ctx.moveTo(x(i, z + 1), y0); ctx.lineTo(x(i + 1, z + 1) + 1, y0); ctx.lineTo(x(i + 1, z) + 1, y1 + 1); ctx.lineTo(x(i, z), y1 + 1); });
      }
    }
    function shadows(stage, k) {
      const { world, cam, pictures: pic } = k;
      const strong = clamp(world.sky.sun[2]) * ease(0, 0.12, world.sun.up) * (1 - world.night);
      if (strong < 0.03) return;
      const side = clamp((k.size[0] / 2 - world.sun.x) / (k.size[0] * 0.4), -1, 1);
      for (let x = -900 - (((cam.x * way.wall.far) % 900) + 900) % 900; x < k.size[0] + 200; x += 900) stage.copy(pic.shade, [x, LINE + 2, 900, 110 + (1 - clamp(world.sun.up)) * 170], { tone: [0, 0, 0, 0.3 * strong], skew: side * 170 });
    }
    //: A lantern on its chain: the hook stays where it is.
    function lantern(stage, k, x, t) {
      const { pictures: pic, sheet, world } = k;
      const a = Math.sin(t * 1.9 + x * 0.001) * (0.012 + world.gust * 0.07);
      const [gx, gy] = [x - Math.sin(a) * 44, 348 + Math.cos(a) * 44];
      const on = lampOn();
      P.hang(stage, pic.lamp, "lamp", x, 348, 52, 70, a, world.lit([1, 1, 1], 0.8).map((v, i) => v + on * [1, 0.72, 0.4][i]));
      stage.sprite(sheet, cells.glow, gx, gy, 380, 340, 0, [1, 0.7, 0.36], 0.34 * on, 1);
      stage.sprite(sheet, cells.glow, gx, gy, 80, 80, 0, [1, 0.86, 0.6], 0.7 * on, 1);
    }
    function stand(stage, k, one, x, t) {
      const { world, sheet, pictures: pic } = k;
      const [w, h, foot] = THINGS[one.name];
      const { s, y } = one;
      if (x < -w * s || x > k.size[0] + w * s) return;
      if (one.name === "fountain") return well(stage, k, t, x, y - 294);
      const tree = h > 320;
      if (one.name !== "pool") stage.sprite(sheet, cells.glow, x, y + 2, w * s * (tree ? 0.64 : 1.05), 28 * s, 0, [0.04, 0.03, 0.04], 0.6);
      stage.layer(pic[one.name], P.box(one.flip, x - w * s / 2, y - foot * s, w * s, h * s), { sway: tree ? [3 + world.gust * 6, 0.012, 1, 1.8] : undefined, rim: 0.7, season: false });
      if (one.name === "pool") for (let i = 0; i < 4; i += 1) { const beat = (t * 0.16 + i / 4) % 1; const n = Math.floor(t * 0.16 + i / 4) + i * 7; stage.sprite(sheet, cells.ring, x + Math.sin(n * 2.4) * 130 * s, y + Math.cos(n * 1.7) * 14 * s, (14 + beat * 70) * s, (4 + beat * 15) * s, 0, world.lit([1.1, 1.2, 1.24], 0.6), 0.4 * (1 - beat)); }
    }
    //: The water's height comes and goes; each drop leaves the top, falls to the bowl or past it, and rings.
    function well(stage, k, t, x, y) {
      const { world, sheet } = k;
      S.high = 0.75 + 0.3 * Math.sin(t * 0.17) + 0.1 * Math.sin(t * 0.61);
      stage.sprite(sheet, cells.glow, x, y + 296, 560, 60, 0, [0.04, 0.03, 0.05], 0.6);
      stage.layer(k.pictures.fountain, [x - 230, y, 460, 312], { rim: 0.6, season: false });
      const bright = world.lit([1.2, 1.3, 1.36], 0.6).map((v) => v + 0.1);
      for (const one of S.drops) {
        const go = (t * 0.62 * one.v + one.p) % 1;
        const out = Math.cos(one.a) * (26 + 62 * one.v) * go;
        const h = -52 * S.high * 4 * go * (1 - go) + go * 58;
        stage.sprite(sheet, cells.disc, x + out, y + 48 + h + Math.sin(one.a) * 9 * go, 4.4, 7 + go * 4, 0, bright, 0.75 * (1 - go * 0.4));
        const fall = (t * 0.9 * one.v + one.p * 1.7) % 1;
        stage.sprite(sheet, cells.disc, x + Math.cos(one.a) * (92 + 20 * fall), y + 114 + Math.sin(one.a) * 14 + fall * fall * 116, 3.2, 13, 0, bright, 0.55);
      }
      for (let i = 0; i < 7; i += 1) {
        const beat = (t * 0.5 + i / 7) % 1;
        stage.sprite(sheet, cells.ring, x + Math.cos(i * 2.4) * 120, y + 238 + Math.sin(i * 2.4) * 14, 20 + beat * 90, 5 + beat * 16, 0, bright, 0.5 * (1 - beat));
      }
    }
  };
})();
