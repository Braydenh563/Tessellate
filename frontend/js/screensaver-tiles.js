// screensaver-tiles.js: Folding tiles (L-general-4650), for what the app is named after. It is meant to feel like a
// courtyard that cannot decide on its floor: warm walls, a fountain, orange trees, and tiles that every so often turn
// over one after another, out from where the companion stands, into another way of covering the ground.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const WIDE = 2500;
  const LINE = 640; // where the wall meets the floor
  const EYE = 560; // the height the floor runs away to
  const [WELL, FEET] = [1250, 838];
  const TREES = [[700, 772], [1810, 772], [260, 800], [2260, 800]];
  const KINDS = 6;
  //: Glazes: four of a tile and the joint between, each set one a potter could fire.
  const GLAZES = [
    [[222, 206, 176], [62, 96, 118], [178, 92, 62], [228, 178, 92]], [[230, 220, 198], [96, 124, 104], [198, 142, 74], [70, 74, 86]],
    [[214, 190, 160], [148, 70, 56], [86, 110, 122], [236, 214, 168]], [[226, 216, 196], [58, 84, 104], [120, 150, 148], [204, 116, 74]],
    [[218, 200, 168], [112, 92, 78], [164, 128, 84], [76, 104, 96]],
  ];

  const FLOOR_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise; uniform float time, shift, wave, wet; uniform int from, to; uniform vec2 origin, mid;
uniform vec3 a0, a1, a2, a3, b0, b1, b2, b3, light, air, shine; uniform vec4 lampA, lampB; uniform vec3 lampC;
${screensaverTilings}
vec3 pick(bool b, float k){ if (b) return k < 0.5 ? b0 : k < 1.5 ? b1 : k < 2.5 ? b2 : b3; return k < 0.5 ? a0 : k < 1.5 ? a1 : k < 2.5 ? a2 : a3; }
void main(){ float down = at.y - ${EYE}.0; float z = 300.0 / down; vec2 p = vec2((at.x - mid.x) * z / 74.0 + shift, z * 9.4);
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
  vec3 lit = light; for (int i = 0; i < 2; i++) { vec4 l = i == 0 ? lampA : lampB; vec2 d = (at - l.xy) / vec2(l.z, l.z * 0.42); lit += lampC * l.w * exp(-dot(d, d) * 2.2); }
  col *= lit; float gloss = pow(1.0 - clamp(down / 460.0, 0.0, 1.0), 2.0);
  col = mix(col, shine, clamp(gloss * 0.2 + puddle * (0.32 + gloss * 0.5) + wet * 0.12, 0.0, 0.85) * (1.0 - gap));
  col = mix(col, air, 0.3 * gloss); col += (texture(noise, at * 0.013).b - 0.5) * 0.014; o = vec4(col, 1.0); }`;

  // --- what is painted ----------------------------------------------------------
  function town(ctx, roll, w, h) {
    const line = P.wave(roll, 0.002, 4);
    P.land(ctx, w, h, (x) => h - 150 - 46 * line(x), { colour: [132, 140, 122], roll, strokes: 1 });
    for (let x = 40; x < w; x += roll.of(34, 92)) {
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
    for (let i = 0; i < 16; i += 1) { const x = roll() * w; P.shape(ctx, css(tone([62, 84, 66], roll.of(0.8, 1.2))), () => { const t = roll.of(90, 190); ctx.moveTo(x - 9, h); ctx.quadraticCurveTo(x - 13, h - t * 0.5, x, h - 50 - t); ctx.quadraticCurveTo(x + 13, h - t * 0.5, x + 9, h); }); }
  }
  const ARCHES = L.list(9, (i) => 170 + i * 270);
  function wall(ctx, roll, w, h) {
    const c = [226, 196, 156];
    ctx.fillStyle = css(c);
    ctx.fillRect(0, 60, w, h);
    for (let i = 0; i < 700; i += 1) P.glow(ctx, roll() * w, 60 + roll() * h, roll.of(20, 120), roll() < 0.5 ? tone(c, 1.12) : tone(c, 0.8), 0.13);
    for (let i = 0; i < 14; i += 1) { const [x, y] = [roll() * w, roll.of(90, 200)]; for (let k = 0; k < 7; k += 1) P.boards(ctx, x + roll.near(40), y + k * 8, roll.of(14, 26), 7, { colour: [186, 122, 90], roll, wide: 26, across: true, alpha: 0.75 }); }
    //: Roof tiles along the top.
    for (let x = -8; x < w; x += 21) for (let r = 0; r < 2; r += 1) { const cc = tone([188, 108, 76], roll.of(0.78, 1.16)); P.shape(ctx, css(cc), () => { ctx.moveTo(x + r * 10, 34 + r * 18); ctx.quadraticCurveTo(x + r * 10 + 10, 24 + r * 18, x + r * 10 + 20, 34 + r * 18); ctx.lineTo(x + r * 10 + 19, 58 + r * 16); ctx.quadraticCurveTo(x + r * 10 + 10, 50 + r * 16, x + r * 10 + 1, 58 + r * 16); }); }
    ctx.fillStyle = css([90, 62, 50], 0.4);
    ctx.fillRect(0, 74, w, 14);
    for (const [i, x] of ARCHES.entries()) arch(ctx, roll, x, h, i, c);
    //: A band of small tiles at the foot, the arches' steps, and what climbs.
    for (let x = 0; x < w; x += 23) if (!ARCHES.some((a) => Math.abs(a - x) < 92)) for (let r = 0; r < 3; r += 1) { ctx.fillStyle = css(tone(GLAZES[0][(Math.floor(x / 23) + r) % 4], roll.of(0.85, 1.1))); ctx.fillRect(x, h - 72 + r * 23, 21.5, 21.5); }
    for (const [x, wide, colour] of [[330, 250, [206, 78, 118]], [1520, 330, [214, 92, 128]], [2230, 220, [228, 148, 88]]]) {
      for (let i = 0; i < 26; i += 1) { const [px, py] = [x + roll.near(wide), 66 + roll() ** 1.5 * 180]; P.line(ctx, [[px, 60], [px + roll.near(20), py]], 2, css([92, 78, 58], 0.8)); P.leaves(ctx, px, py, roll.of(20, 44), { colour: [92, 122, 72], roll, dab: 4.4, many: 0.7 }); P.leaves(ctx, px + roll.near(18), py + 6, roll.of(16, 36), { colour, roll, dab: 4.6, many: 0.9 }); }
    }
  }
  function arch(ctx, roll, x, h, i, c) {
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
    if (i % 3 === 1) {
      P.boards(ctx, x - 44, 262, 88, h - 262, { colour: i === 4 ? [72, 108, 116] : [118, 84, 60], roll, wide: 15 });
      for (const y of [300, 420]) P.boards(ctx, x - 44, y, 88, 8, { colour: [70, 60, 56], roll, wide: 50, across: true });
      P.disc(ctx, x + 32, 366, 5, css([206, 170, 100]));
    } else if (i % 3 === 0) {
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
  function orange(ctx, roll) {
    P.broadleaf(ctx, 150, 330, 330, { colour: [86, 122, 70], roll, many: 1.2 });
    for (let i = 0; i < 26; i += 1) { const [a, d] = [roll() * P.TAU, Math.sqrt(roll()) * 92]; const [x, y] = [150 + Math.cos(a) * d, 104 + Math.sin(a) * d * 0.8]; P.disc(ctx, x, y, 7, css([232, 142, 52])); P.disc(ctx, x - 2, y - 2, 2.6, css([252, 204, 130])); }
    const g = ctx.createLinearGradient(100, 0, 200, 0);
    g.addColorStop(0, css([206, 124, 86]));
    g.addColorStop(1, css([124, 68, 48]));
    P.shape(ctx, g, () => { ctx.moveTo(100, 316); ctx.lineTo(200, 316); ctx.lineTo(184, 398); ctx.lineTo(116, 398); });
    P.shape(ctx, css([214, 136, 96]), () => ctx.rect(94, 306, 112, 16));
    for (let i = 0; i < 5; i += 1) P.disc(ctx, 112 + i * 19, 350, 5, css(GLAZES[3][i % 4]));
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
    ctx.fillRect(0, 0, w, h * 0.3);
    for (let x = 0; x < w; x += 42) ctx.fillRect(x, h * 0.3, 21, 9);
    ctx.filter = "none";
    void roll;
  }

  // --- the place ----------------------------------------------------------------
  screensaverPlaces.tiles = (kit) => {
    const { roll, cells } = kit;
    const glaze = () => { const one = roll.pick(GLAZES); return [one[0], kit.tint(one[1]), one[2], one[3]]; };
    const S = {
      fall: L.fall(kit, 220), stars: L.stars(kit, 300, { line: 420 }),
      swallows: L.flock(kit, { n: 9, high: [60, 240], gap: [24, 90], size: 15, when: () => kit.world.night < 0.6 }),
      petals: L.falling(kit, 26, { x: [100, 2300], y: [250, 460], ground: 900, tints: [[1, 0.5, 0.66], [1, 0.62, 0.72], [1, 0.74, 0.5]], cell: "petal", size: [8, 13] }),
      flies: L.butterflies(kit, [[340, 330], [1500, 320], [1660, 350], [2240, 330], [700, 520], [1810, 520], [1250, 640]], 5),
      moths: L.fireflies(kit, 16, { x: [100, 2400], y: [420, 700] }), rings: L.rings(kit),
      lizard: L.sometimes(kit, { gap: [40, 140], lasts: [16, 26], when: () => kit.world.night < 0.5, start: () => ({ x: roll.pick([305, 575, 845, 1115, 1925]), way: roll() < 0.5 ? 1 : -1 }) }),
      drops: L.list(64, () => ({ a: roll() * P.TAU, p: roll(), v: roll.of(0.85, 1.15) })), high: 1,
      from: Math.floor(roll() * KINDS), to: 0, wave: -4, next: roll.of(9, 18), origin: [0, 9], glazeA: glaze(), glazeB: glaze(),
    };
    S.to = (S.from + 1 + Math.floor(roll() * (KINDS - 1))) % KINDS;
    const lampOn = () => ease(0.14, 0.36, kit.world.dark);
    //: A point of the floor in tiles, as the picture's own sum has it.
    const tileAt = (x, y) => { const z = 300 / (y - EYE); return [(x - kit.cam.x - kit.size[0] / 2) * z / 74 + shift(), z * 9.4]; };
    const shift = () => kit.cam.x / 128;
    const LAMPS = [ARCHES[2] + 135, ARCHES[5] + 135];

    return {
      wide: WIDE, line: LINE, S,
      start: () => ({ x: roll.of(800, 1100) }),
      ground: () => ({ y: FEET, size: 0.88 }),
      lamps: ({ cam }) => LAMPS.map((x) => ({ x: x - cam.x, y: 400, reach: 430, power: lampOn(), colour: [1.25, 0.8, 0.4] })),
      lightOn: (guest) => { const near = Math.max(0, 1 - Math.min(...LAMPS.map((x) => Math.abs(x - guest.x))) / 520); return kit.world.lit([1, 1, 1], 0.72).map((v, i) => v + near * lampOn() * [0.5, 0.33, 0.17][i]); },
      spots: [
        { id: "rim", x: WELL - 150, y: 822, pose: "sit", secs: [24, 60], acts: ["look", "tea", "daydream"], when: () => 1.6 },
        { id: "hop", x: 1560, secs: [12, 20], acts: ["dance", "juggle"], when: (w) => 1.4 - w.rain * 2, on: () => turn(1560) },
        { id: "study", x: 940, secs: [16, 30], acts: ["puzzle", "crouch", "sketch"], when: (w) => 1.5 - w.rain * 2, on: () => turn(940) },
        { id: "tree", x: 760, secs: [30, 70], acts: (w) => (w.night > 0.6 ? ["nap", "stars"] : ["read", "nap"]), when: () => 1.2 },
        { id: "water", x: 1880, secs: [8, 13], face: -1, acts: ["plant", "crouch"], when: (w) => 1 - w.rain },
        { id: "arch", x: ARCHES[7], y: 716, dry: true, secs: [22, 60], acts: ["look", "rest"], when: (w) => 0.4 + w.rain * 4 },
        { id: "lie", x: 2080, secs: [30, 60], acts: ["lie"], when: (w) => (w.rain > 0.1 ? 0 : 0.6 + w.stars) },
      ],
      paint: () => [
        ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
        ["town", 1900, 420, town], ["wall", WIDE, 480, wall], ["fountain", 460, 312, fountain], ["orange", 300, 404, orange], ["lamp", 40, 54, lamp, { share: 1.3 }], ["gecko", 68, 26, gecko, { share: 1.4 }],
        ["shade", 900, 160, shade, { share: 0.6 }],
        ["bough", 760, 330, (c, r) => { const tips = [P.limb(c, 780, 30, Math.PI * 0.93, 430, 20, [96, 80, 66], r, 0.25), P.limb(c, 690, 40, Math.PI * 0.8, 260, 11, [96, 80, 66], r, 0.3), P.limb(c, 780, 90, Math.PI * 0.98, 300, 10, [96, 80, 66], r, 0.3)]; for (const [x, y] of tips) for (let i = 0; i < 6; i += 1) P.leaves(c, x + r.near(110), y + r.near(44), r.of(30, 54), { colour: [84, 120, 68], roll: r, dab: 8, many: 0.8 }); for (let i = 0; i < 9; i += 1) { const [x, y] = r.pick(tips); const [ox, oy] = [x + r.near(130), y + r.near(56) + 16]; P.disc(c, ox, oy, 15, css([232, 142, 52])); P.glow(c, ox - 5, oy - 5, 12, [255, 214, 140], 0.8); } }, { front: true }],
      ],
      frame(k, t, dt) {
        const { back: stage, world, cam, pictures: pic, sheet } = k;
        const at = (x) => x - cam.x;
        stage.sky(world.sky, 520, !(k.n = ((k.n || 0) + 1) % 3) || k.run.quiet);
        S.stars(stage, world.stars);
        if (world.moon.up > 0 && world.night > 0.3) stage.copy(pic.moon, [world.moon.x - 27, world.moon.y - 27, 54, 54], { tone: [1, 1, 1, clamp(1 - world.cloud * 0.7)] });
        stage.layer(pic.town, [-120 - cam.x * 0.25, 40, 1900, 420], { fog: [0.34 + world.fog * 0.4, 0.2, 1], rim: 0.6 });
        S.swallows(stage);
        floor(stage, k, t, dt);
        stage.layer(pic.wall, [at(0), LINE - 474, WIDE, 480], { fog: [world.fog * 0.2, 0, 1], season: false });
        S.lizard.draw((q, one) => { const go = ease(0, 0.24, q) * 60 + ease(0.6, 1, q) * 110; stage.layer(pic.gecko, [at(one.x) + go * one.way, 330 - go * 0.55, -34 * one.way, 13], { alpha: Math.min(1, q * 20, (1 - q) * 20), season: false }); });
        for (const x of LAMPS) {
          const swing = Math.sin(t * 0.9 + x) * (1 + world.gust * 6);
          stage.layer(pic.lamp, [at(x) - 26 + swing, 348, 52, 70], { own: lampOn() * 0.8, season: false });
          stage.sprite(sheet, cells.glow, at(x) + swing, 392, 380, 340, 0, [1, 0.7, 0.36], 0.34 * lampOn(), 1);
          stage.sprite(sheet, cells.glow, at(x) + swing, 392, 80, 80, 0, [1, 0.86, 0.6], 0.7 * lampOn(), 1);
        }
        for (const [i, x] of ARCHES.entries()) if (i % 3 === 0) stage.sprite(sheet, cells.glow, at(x), LINE - 474 + 298, 150, 170, 0, [1, 0.68, 0.34], 0.5 * lampOn() * ease(-0.7, -0.4, Math.sin(t * 0.01 + i * 2)), 1);
        shadows(stage, k);
        for (const [x, y] of TREES.slice(2)) tree(stage, x, y, 0.9);
        well(stage, k, t);
        for (const [x, y] of TREES.slice(0, 2)) tree(stage, x, y, 1);
        S.flies(stage, (1 - world.dark) * (1 - world.rain * 2));
        S.moths.draw(stage, lampOn() * 0.6);
        k.guest?.shadow(stage);
      },
      fore(k, t, dt) {
        const { front: stage, world, cam, pictures: pic, frontSheet: sheet } = k;
        void t;
        S.petals(stage, 0.35 + world.gust * 0.6, sheet, dt);
        S.fall(stage, sheet);
        stage.layer(pic.bough, [560 - cam.x * 0.12, -60, -760, 330], { sway: [5 + world.gust * 9, 0.01, 0.8, 0.3], dim: 0.62 });
      },
    };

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
      const lamp = LAMPS.map((x) => [x - cam.x, 690, 620, lampOn()]);
      const values = { shift: shift(), wave: S.wave, wet: world.wetness || 0, from: S.from, to: S.to, origin: S.origin, mid: [size[0] / 2, 0], ...glazes, light: amb.map((v, i) => v + key[i]), air, shine: mix(air, world.sky.low || air, 0.4), lampA: lamp[0], lampB: lamp[1], lampC: [0.86, 0.52, 0.25] };
      stage.draw("floor", FLOOR_FS, values, [0, LINE - 6, size[0], 1006 - LINE], {}, (ctx) => flatFloor(ctx, values, size));
    }
    function flatFloor(ctx, { light, shift: by }, size) {
      const row = (z) => EYE + 300 * 9.4 / z;
      for (let z = 6; z < 40; z += 1) for (let i = Math.floor(by - z * 1.4) - 1; i < by + z * 1.4 + 1; i += 1) {
        const x = (n, zz) => size[0] / 2 + (n - by) * 74 * 9.4 / zz;
        const [y0, y1] = [row(z + 1), row(z)];
        P.shape(ctx, css(S.glazeA[(((i + z) % 2) + 2) % 2].map((v, c) => v * light[c])), () => { ctx.moveTo(x(i, z + 1), y0); ctx.lineTo(x(i + 1, z + 1) + 1, y0); ctx.lineTo(x(i + 1, z) + 1, y1 + 1); ctx.lineTo(x(i, z), y1 + 1); });
      }
    }
    function shadows(stage, k) {
      const { world, cam, pictures: pic } = k;
      const strong = clamp(world.sky.sun[2]) * ease(0, 0.12, world.sun.up) * (1 - world.night);
      if (strong < 0.03) return;
      const side = clamp((k.size[0] / 2 - world.sun.x) / (k.size[0] * 0.4), -1, 1);
      for (let x = -900; x < WIDE + 900; x += 890) stage.copy(pic.shade, [x - cam.x, LINE + 2, 900, 110 + (1 - clamp(world.sun.up)) * 170], { tone: [0, 0, 0, 0.3 * strong], skew: side * 170 });
    }
    function tree(stage, x, y, s) {
      const px = x - kit.cam.x;
      stage.sprite(kit.sheet, cells.glow, px, y + 4, 190 * s, 28 * s, 0, [0.04, 0.03, 0.04], 0.6);
      stage.layer(kit.pictures.orange, [px - 150 * s, y - 396 * s, 300 * s, 404 * s], { sway: [3 + kit.world.gust * 6, 0.012, 1, 1.8], rim: 0.7 });
    }
    //: The water's height comes and goes; each drop leaves the top, falls to the bowl or past it, and rings.
    function well(stage, k, t) {
      const { world, sheet } = k;
      const x = WELL - k.cam.x;
      const y = 548;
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
      if (world.rain > 0.1) S.rings.rain(stage, world.rain * 0.7, 690, 990);
    }
  };
})();
