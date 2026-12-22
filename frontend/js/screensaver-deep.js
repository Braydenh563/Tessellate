// screensaver-deep.js: Deep water (L-general-4650). It is meant to feel like holding your breath and not needing to let
// it go: a sea floor with the light coming down in bands, weed that leans all together, things going by on their own
// business. By night the light is the moon's and the water makes its own.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const WIDE = 2800;
  const floorAt = (x) => 858 + 14 * Math.sin(x * 0.0021 + 0.6) + 6 * Math.sin(x * 0.0083);
  const [ARCH, CORAL, CHEST, VENT] = [700, 1340, 1900, 2380];

  const WATER_FS = `in vec2 uv; out vec4 o; uniform sampler2D noise; uniform float time, shift, strong; uniform vec3 top, low, ray;
void main(){ vec3 c = mix(top, low, pow(uv.y, 0.62)); vec2 s = uv - vec2(0.58, -0.5); float a = s.x / s.y + shift;
  float r = smoothstep(0.42, 0.72, texture(noise, vec2(a * 0.5 + time * 0.0032, 0.3 + time * 0.002)).r) * (0.45 + 0.9 * texture(noise, vec2(a * 1.4 - time * 0.004, 0.7)).g);
  c += ray * r * strong * exp(-uv.y * 2.1);
  float shine = smoothstep(0.55, 0.8, texture(noise, vec2(uv.x * 0.7 + time * 0.01, uv.y * 3.0 - time * 0.02)).r) * smoothstep(0.13, 0.0, uv.y);
  o = vec4(c + ray * shine * 0.6 * strong, 1.0); }`;
  //: The net of light on the sand: where two slow patterns meet.
  const NET_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise; uniform float time, shift; uniform vec3 ray;
void main(){ float d = 0.35 + uv.y; vec2 q = vec2((at.x + shift - 800.0) / (300.0 + 620.0 * uv.y), 1.0 / d) * 0.42;
  float a = texture(noise, q + time * vec2(0.0042, 0.003)).r, b = texture(noise, q * 1.13 + 0.4 - time * vec2(0.0036, -0.0026)).g;
  float n = pow(1.0 - clamp(abs(a - b) * 5.5, 0.0, 1.0), 3.0);
  o = vec4(ray * n * smoothstep(0.0, 0.25, uv.y), 0.0); }`;

  // --- what is painted ----------------------------------------------------------
  function sand(ctx, roll, w, h) {
    const top = (x) => floorAt(x) - 800;
    P.land(ctx, w, h, top, { colour: [206, 192, 156], foot: [150, 138, 118], roll, strokes: 1.6, grain: 0.5 });
    for (let r = 0; r < 26; r += 1) {
      const line = P.wave(roll, 0.009, 3);
      const y = 12 + r * 7.5;
      for (let x = 0; x < w; x += 26) if (roll() < 0.75) P.line(ctx, [[x, top(x) + y + line(x) * 5], [x + 30, top(x + 30) + y + line(x + 30) * 5]], 1.2 + r * 0.09, css(r % 2 ? [236, 224, 190] : [128, 114, 96], 0.3));
    }
    for (let i = 0; i < 260; i += 1) { const x = roll() * w; P.disc(ctx, x, top(x) + roll.of(14, 180), roll.of(1.5, 5), css(roll.pick([[240, 232, 214], [178, 150, 130], [120, 112, 108], [222, 178, 160]]), 0.9), roll.of(1, 3)); }
  }
  function rocks(ctx, roll, w, h, colour, high) {
    const line = P.wave(roll, 0.003, 5);
    const top = (x) => h - high * clamp(0.36 + 0.9 * Math.max(-0.2, line(x)), 0.1, 1);
    P.land(ctx, w, h, top, { colour, foot: tone(colour, 0.7), roll, strokes: 1.3 });
    for (let x = 0; x < w; x += roll.of(5, 17)) if (roll() < 0.6) {
      const y = top(x);
      const c = tone(roll.pick([[140, 92, 104], [92, 128, 116], [156, 122, 84], [98, 98, 138]]), roll.of(0.8, 1.2));
      if (roll() < 0.5) for (let k = 0; k < 5; k += 1) P.line(ctx, [[x, y + 6], [x + roll.near(14), y - roll.of(8, 26)]], roll.of(1.5, 4), css(c));
      else P.disc(ctx, x, y + 3, roll.of(5, 15), css(c), roll.of(4, 10));
    }
  }
  //: Kelp: a stem, and blades off it that all want to go the same way.
  const kelp = (n, colour) => (ctx, roll, w, h) => {
    for (let i = 0; i < n; i += 1) {
      const x = 40 + (w - 80) * (i + roll.of(0.2, 0.8)) / n;
      const tall = h * roll.of(0.55, 0.98);
      const bend = P.wave(roll, 0.007, 3);
      const at = (y) => x + bend(y) * 17;
      for (let y = 0; y < tall; y += 15) {
        const side = (y / 15) % 2 ? 1 : -1;
        const long = roll.of(34, 62) * (1 - 0.4 * y / tall);
        const c = tone(colour, roll.of(0.75, 1.3));
        const [px, py] = [at(y), h - y];
        P.shape(ctx, css(c), () => { ctx.moveTo(px, py); ctx.bezierCurveTo(px + side * long * 0.3, py - 20, px + side * long * 0.8, py - 17, px + side * long, py - roll.of(20, 44)); ctx.bezierCurveTo(px + side * long * 0.7, py - 4, px + side * long * 0.3, py + 3, px, py + 3); });
        P.disc(ctx, px + side * 5, py - 4, 3.4, css(tone(c, 1.4)), 4.6);
      }
      const points = [];
      for (let y = 0; y < tall; y += 12) points.push([at(y), h - y]);
      P.line(ctx, points, 3.4, css(tone(colour, 0.8)));
    }
  };
  function coral(ctx, roll) {
    const base = 250;
    const fan = (x, y, turn, long, thick, colour) => {
      const [nx, ny, a] = P.limb(ctx, x, y, turn, long, thick, colour, roll, 0.3);
      if (thick < 2.2) return void P.disc(ctx, nx, ny, 2.4, css(tone(colour, 1.4)));
      for (const d of [-0.5, 0.45]) fan(nx, ny, a + d + roll.near(0.16), long * roll.of(0.66, 0.86), thick * 0.66, colour);
    };
    fan(120, base, -1.7, 58, 13, [214, 112, 98]);
    fan(240, base + 4, -1.35, 48, 11, [226, 158, 96]);
    fan(420, base, -1.6, 44, 9, [186, 104, 142]);
    for (const [x, r, c] of [[330, 46, [176, 148, 92]], [50, 34, [132, 150, 112]], [480, 30, [196, 122, 110]]]) {
      P.disc(ctx, x, base + 4, r, css(c), r * 0.76);
      P.glow(ctx, x - r * 0.3, base - r * 0.3, r * 0.8, tone(c, 1.5), 0.5);
      for (let i = 0; i < r * 5; i += 1) { const [a, d] = [roll() * P.TAU, Math.sqrt(roll()) * r * 0.9]; ctx.beginPath(); ctx.arc(x + Math.cos(a) * d, base + 4 + Math.sin(a) * d * 0.74, 3, a, a + 2.2); ctx.lineWidth = 1.2; ctx.strokeStyle = css(tone(c, 0.62), 0.6); ctx.stroke(); }
    }
    for (const x of [180, 286, 390]) for (let k = 0; k < 3; k += 1) { const xx = x + k * 13; const t = roll.of(34, 74); P.boards(ctx, xx, base - t, 11, t, { colour: [150, 108, 156], roll, wide: 11 }); P.disc(ctx, xx + 5.5, base - t, 5.5, css([72, 44, 82]), 3); }
  }
  //: What is left of somewhere: an arch, a fallen drum of a column, a jar.
  function ruin(ctx, roll) {
    const stone = [168, 166, 152];
    for (const [x, tall] of [[30, 200], [270, 200]]) {
      for (let y = 0; y < tall; y += 46) P.boards(ctx, x + roll.near(2), 360 - y - 45, 62, 44, { colour: tone(stone, roll.of(0.85, 1.08)), roll, wide: 62 });
      P.boards(ctx, x - 8, 360 - tall - 12, 78, 15, { colour: tone(stone, 1.1), roll, wide: 40, across: true });
    }
    for (let i = 0; i < 9; i += 1) {
      if (i === 6) continue; // the one that fell
      const [a, b] = [Math.PI + (i / 9) * Math.PI, Math.PI + ((i + 0.96) / 9) * Math.PI];
      //: It springs from the two capitals: as wide outside as the pillars stand apart.
      P.shape(ctx, css(tone(stone, roll.of(0.84, 1.1))), () => { ctx.arc(181, 156, 146, a, b); ctx.arc(181, 156, 92, b, a, true); });
    }
    for (let i = 0; i < 500; i += 1) { const y = roll() * 360; P.disc(ctx, roll() < 0.5 ? roll.of(28, 94) : roll.of(268, 334), y, roll.of(1, 5), css(roll.pick([[96, 116, 88], [120, 138, 104], [104, 92, 96]]), 0.3)); }
    for (const x of [48, 296, 84]) for (let k = 0; k < 6; k += 1) P.line(ctx, [[x + roll.near(26), 60 + roll() * 200], [x + roll.near(30), 110 + roll() * 200]], 2, css([86, 120, 84], 0.7));
    P.stone(ctx, 400, 358, 84, 44, { roll, colour: stone, moss: 0.5 });
  }
  function chest(ctx, roll) {
    const jar = (x, y, turn, colour) => {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(turn);
      const g = ctx.createLinearGradient(-30, 0, 30, 0);
      g.addColorStop(0, css(tone(colour, 1.2)));
      g.addColorStop(1, css(tone(colour, 0.55)));
      P.shape(ctx, g, () => { ctx.moveTo(-10, -58); ctx.quadraticCurveTo(-12, -40, -30, -22); ctx.quadraticCurveTo(-36, 20, -8, 46); ctx.lineTo(8, 46); ctx.quadraticCurveTo(36, 20, 30, -22); ctx.quadraticCurveTo(12, -40, 10, -58); });
      P.disc(ctx, 0, -58, 13, css(tone(colour, 0.9)), 4);
      P.disc(ctx, 0, -58, 8, css([40, 32, 32]), 2.4);
      for (const s of [-1, 1]) { ctx.beginPath(); ctx.arc(s * 17, -36, 13, s > 0 ? -1.9 : -1.2 + Math.PI / 2 + 0.6, s > 0 ? 1.1 : 5); ctx.lineWidth = 4; ctx.strokeStyle = css(tone(colour, 0.8)); ctx.stroke(); }
      ctx.restore();
    };
    jar(60, 82, 1.2, [178, 118, 84]);
    jar(160, 78, -0.12, [166, 126, 92]);
    P.stone(ctx, 220, 128, 60, 26, { roll, moss: 0.6 });
  }
  function bell(ctx) {
    const g = ctx.createRadialGradient(60, 56, 4, 60, 60, 58);
    g.addColorStop(0, "rgba(255,226,214,0.5)");
    g.addColorStop(0.6, "rgba(238,186,190,0.42)");
    g.addColorStop(1, "rgba(255,236,226,0.85)");
    P.shape(ctx, g, () => { ctx.moveTo(3, 70); ctx.bezierCurveTo(2, -14, 118, -14, 117, 70); for (let i = 0; i < 9; i += 1) ctx.quadraticCurveTo(110.7 - i * 12.7, 80, 104.4 - i * 12.7, 70); });
    for (let i = -3; i < 4; i += 1) { ctx.beginPath(); ctx.moveTo(60, 12); ctx.quadraticCurveTo(60 + i * 17, 30, 60 + i * 15.5, 70); ctx.lineWidth = 1.3; ctx.strokeStyle = "rgba(255,240,232,0.4)"; ctx.stroke(); }
    for (const [x, y] of [[46, 40], [74, 40], [52, 52], [68, 52]]) P.disc(ctx, x, y, 8, "rgba(248,170,150,0.5)", 5.5);
  }
  //: Painted hanging up, so what holds still when it sways is where it joins the bell.
  function trails(ctx, roll, w, h) {
    for (let i = 0; i < 16; i += 1) {
      const x = 16 + i * (w - 32) / 15;
      const wave = P.wave(roll, 0.02, 2);
      const long = h * (i % 4 === 1 ? 0.96 : roll.of(0.4, 0.75));
      for (let y = 0; y < long; y += 4) P.disc(ctx, w / 2 + (x - w / 2) * (1 - y / h * 0.3) + wave(y) * 6, h - y, (i % 4 === 1 ? 3.6 : 1.1) * (1 - y / long * 0.8), `rgba(255,226,216,${0.6 * (1 - y / long)})`);
    }
  }
  const fish = (c, stripe, tall) => (ctx) => {
    P.shape(ctx, css(tone(c, 0.8)), () => { ctx.moveTo(22, 40); ctx.quadraticCurveTo(6, 22, 0, 18); ctx.quadraticCurveTo(8, 40, 0, 62); ctx.quadraticCurveTo(8, 58, 22, 40); });
    P.shape(ctx, css(tone(c, 0.7)), () => { ctx.moveTo(36, 40 - tall * 0.8); ctx.quadraticCurveTo(60, 40 - tall * 1.7, 84, 40 - tall * 0.6); ctx.lineTo(70, 40); });
    const g = ctx.createLinearGradient(0, 40 - tall, 0, 40 + tall);
    g.addColorStop(0, css(tone(c, 0.78)));
    g.addColorStop(0.4, css(c));
    g.addColorStop(1, css(mix(c, [250, 246, 232], 0.7)));
    P.shape(ctx, g, () => { ctx.moveTo(18, 40); ctx.bezierCurveTo(40, 40 - tall * 1.3, 84, 40 - tall * 1.2, 108, 42); ctx.bezierCurveTo(84, 40 + tall * 1.2, 40, 40 + tall * 1.2, 18, 40); });
    ctx.globalCompositeOperation = "source-atop";
    for (const x of [44, 74]) P.line(ctx, [[x, 0], [x - 4, 80]], 7, css(stripe, 0.75));
    ctx.globalCompositeOperation = "source-over";
    P.disc(ctx, 95, 38, 4, "#f4f0e6");
    P.disc(ctx, 96, 38, 2.4, "#14181c");
    P.shape(ctx, css(tone(c, 0.85)), () => { ctx.moveTo(74, 46); ctx.quadraticCurveTo(60, 58, 56, 50); });
  };
  function turtle(ctx, roll) {
    const g = ctx.createRadialGradient(96, 46, 6, 96, 60, 78);
    g.addColorStop(0, css([150, 142, 92]));
    g.addColorStop(1, css([70, 78, 58]));
    P.disc(ctx, 166, 62, 20, css([134, 142, 104]), 14);
    P.disc(ctx, 172, 57, 2.6, "#101412");
    P.shape(ctx, g, () => { ctx.moveTo(22, 72); ctx.bezierCurveTo(40, 6, 138, 6, 154, 66); ctx.bezierCurveTo(120, 86, 60, 88, 22, 72); });
    P.shape(ctx, css([196, 186, 142]), () => { ctx.moveTo(26, 74); ctx.bezierCurveTo(60, 90, 120, 88, 152, 68); ctx.bezierCurveTo(120, 98, 60, 100, 26, 74); });
    for (const [x, y] of [[62, 46], [92, 36], [122, 46], [78, 66], [108, 66]]) { ctx.beginPath(); for (let i = 0; i < 6; i += 1) ctx.lineTo(x + Math.cos(i * 1.047) * 15, y + Math.sin(i * 1.047) * 11); ctx.closePath(); ctx.lineWidth = 1.6; ctx.strokeStyle = css([52, 58, 44], 0.8); ctx.stroke(); }
    void roll;
  }
  function flipper(ctx) {
    P.shape(ctx, css([126, 134, 96]), () => { ctx.moveTo(4, 14); ctx.quadraticCurveTo(46, -4, 92, 30); ctx.quadraticCurveTo(44, 34, 6, 26); });
    for (let i = 0; i < 12; i += 1) P.disc(ctx, 14 + i * 6, 15 + (i % 3) * 5, 3, css([84, 92, 66], 0.6));
  }
  function whale(ctx) {
    const c = [92, 112, 126];
    P.shape(ctx, css(c), () => { ctx.moveTo(6, 92); ctx.bezierCurveTo(60, 20, 260, 6, 430, 60); ctx.bezierCurveTo(520, 88, 590, 92, 640, 78); ctx.quadraticCurveTo(676, 40, 716, 32); ctx.quadraticCurveTo(700, 70, 676, 88); ctx.quadraticCurveTo(700, 104, 712, 136); ctx.quadraticCurveTo(666, 124, 636, 100); ctx.bezierCurveTo(520, 124, 420, 150, 300, 158); ctx.bezierCurveTo(150, 168, 40, 140, 6, 92); });
    P.shape(ctx, css(tone(c, 0.8)), () => { ctx.moveTo(196, 140); ctx.quadraticCurveTo(240, 210, 306, 226); ctx.quadraticCurveTo(290, 170, 262, 142); });
    for (let i = 0; i < 9; i += 1) { ctx.beginPath(); ctx.moveTo(16 + i * 3, 104 + i * 5); ctx.quadraticCurveTo(120, 142 + i * 3, 250, 146 + i); ctx.lineWidth = 1.6; ctx.strokeStyle = css(tone(c, 1.35), 0.6); ctx.stroke(); }
    P.disc(ctx, 78, 92, 4, "#0f151a");
  }
  function crab(ctx) {
    const c = [214, 112, 76];
    for (const s of [-1, 1]) for (let i = 0; i < 3; i += 1) P.line(ctx, [[32 + s * 12, 24], [32 + s * (22 + i * 3), 18 + i * 5], [32 + s * (25 + i * 3), 34]], 2.6, css(tone(c, 0.8)));
    for (const s of [-1, 1]) { P.line(ctx, [[32 + s * 13, 20], [32 + s * 21, 10]], 3, css(c)); P.disc(ctx, 32 + s * 23, 7, 6, css(c), 5); P.line(ctx, [[32 + s * 5, 14], [32 + s * 6, 6]], 1.4, css(c)); P.disc(ctx, 32 + s * 6, 5, 2.1, "#141210"); }
    P.disc(ctx, 32, 22, 15, css(c), 10);
    P.glow(ctx, 28, 18, 9, tone(c, 1.5), 0.6);
  }

  // --- the place ----------------------------------------------------------------
  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const S = {
      jellies: L.list(7, (i) => ({ x: roll() * WIDE, y: roll.of(140, 620), s: roll.of(0.4, 1.05), v: roll.of(3, 9), p: roll() * 9, w: roll.of(0.7, 1.2), far: i < 4 ? 0.55 : 0.85 })),
      schools: L.list(2, (i) => ({ p: roll() * 90, v: roll.of(0.05, 0.075), y: 300 + i * 190, tint: i ? [1.1, 0.72, 0.4] : [0.86, 1, 1.12], push: 0, fish: L.list(46, () => ({ x: roll.near(150) * roll(), y: roll.near(70) * roll(), d: roll() * 1.4, p: roll() * 9, s: roll.of(12, 21) })) })),
      lone: L.list(6, (i) => ({ kind: i % 3, x: roll() * WIDE, y: roll.of(470, 780), way: roll() < 0.5 ? 1 : -1, v: roll.of(16, 34), p: roll() * 9, s: roll.of(0.55, 0.9) })),
      motes: L.fireflies(kit, 70, { x: [0, WIDE], y: [120, 900], tint: [0.4, 0.9, 0.9] }),
      snow: L.list(80, () => ({ x: roll(), y: roll(), z: roll.of(0.3, 1), p: roll() * 9 })),
      turtle: L.sometimes(kit, { gap: [40, 150], lasts: [60, 86], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(260, 520) }) }),
      whale: L.sometimes(kit, { gap: [260, 900], lasts: [90, 130], start: () => ({ y: roll.of(150, 300) }) }),
      crab: { x: 1560, to: 1700, wait: 3 }, bubbles: [], open: 0,
    };
    const look = { amb: [0, 0, 0], key: [0, 0, 0], air: [0, 0, 0], rim: [0, 1, 0.7], rimC: [0.7, 1, 1], season: [0, 0, 0, 0] };
    const day = () => 1 - kit.world.dark;
    const ray = () => mix([0.14, 0.2, 0.34], [0.52, 0.66, 0.56], day());
    const puff = (x, y, n, wide = 12) => { for (let i = 0; i < n && S.bubbles.length < 90; i += 1) S.bubbles.push({ x: x + roll.near(wide), y: y + roll.near(8), s: roll.of(4, 13), at: kit.t + i * 0.13, p: roll() * 9, v: roll.of(46, 90) }); };
    const step = () => kit.guest?.walking ? Math.abs(Math.sin(kit.t * 2.1)) * 15 : 0;
    return { S, look, day, ray, puff, step };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, look, day, step } = me;
    return {
      wide: WIDE, line: 700, S,
      start: () => ({ x: roll.of(1000, 1700) }),
      ground: (x) => ({ y: floorAt(x) + 24 - step(), size: 0.9, tilt: Math.sin(kit.t * 0.7) * 0.02 }),
      light: () => {
        look.amb = mix([0.12, 0.2, 0.36], [0.3, 0.5, 0.52], day());
        look.key = mix([0.06, 0.1, 0.16], [0.26, 0.34, 0.28], day());
        look.air = mix([0.022, 0.06, 0.13], [0.07, 0.3, 0.38], day());
        return look;
      },
      lamps: ({ cam }) => [{ x: CHEST + 60 - cam.x, y: 800, reach: 260, power: 0.7 * (1 - day()), colour: [0.3, 0.8, 0.75] }],
      lightOn: () => { const n = 0.09 * Math.sin(kit.t * 1.1) + 0.05 * Math.sin(kit.t * 1.9); return mix([0.34, 0.5, 0.74], [0.62, 0.86, 0.86], day()).map((v) => v + n * (0.4 + day())); },
      spots: [
        { id: "arch", x: ARCH + 20, secs: [16, 40], acts: ["look", "daydream"], when: () => 1.1 },
        { id: "coral", x: CORAL - 60, secs: [12, 26], face: 1, acts: ["crouch", "look"], when: () => 1.2 },
        { id: "chest", x: CHEST - 40, face: 1, secs: [10, 18], acts: ["crouch"], when: () => 0.9, on: () => { S.open = kit.t; } },
        { id: "vent", x: VENT - 130, secs: [18, 40], acts: ["dance", "juggle", "look"], when: () => 0.8 },
        { id: "sand", x: 1120, secs: [30, 80], acts: ["lie", "nap"], when: () => 1 + kit.world.night },
        { id: "sit", x: 1620, pose: "sit", secs: [24, 60], acts: ["rest", "look"], when: () => 1.3 },
        { id: "far", x: 2140, secs: [12, 30], acts: ["stretch", "sketch"], when: () => 0.8 },
      ],
    };
  }

  function pictures(kit, me) {
    return [
      ["rocksFar", 1900, 330, (c, r, w, h) => rocks(c, r, w, h, [116, 128, 132], 300)],
      ["rocksMid", 2200, 300, (c, r, w, h) => rocks(c, r, w, h, [122, 118, 112], 210)],
      ["kelpFar", 900, 640, kelp(9, [96, 116, 74])], ["kelpMid", 560, 560, kelp(5, [122, 122, 60])],
      ["sand", WIDE, 200, sand], ["coral", 570, 290, (c, r) => { c.translate(32, 0); coral(c, r, 530, 290); }], ["ruin", 450, 364, ruin], ["chest", 260, 136, chest],
      ["bell", 120, 82, bell], ["trails", 110, 190, trails],
      ["fish0", 112, 80, fish([232, 146, 62], [250, 240, 222], 19)], ["fish1", 112, 80, fish([82, 132, 176], [236, 212, 110], 25)], ["fish2", 112, 80, fish([196, 200, 188], [92, 104, 116], 14)],
      ["turtle", 192, 104, turtle], ["flipper", 96, 40, flipper], ["whale", 720, 230, whale], ["crab", 64, 38, crab, { share: 1.4 }],
      ["grass", 700, 130, (c, r, w, h) => { P.blades(c, w, (x) => h - 26 + 12 * Math.sin(x * 0.009), { colour: [96, 132, 84], roll: r, tall: 96, many: 0.8, lean: 0.2, wide: 3.4 }); }],
      ["kelpNear", 520, 900, kelp(3, [84, 92, 48]), { front: true }],
      ["rockNear", 640, 210, (c, r, w, h) => { P.stone(c, 180, h + 20, 380, 170, { roll: r, colour: [96, 100, 104], moss: 0.6 }); P.stone(c, 470, h + 26, 260, 110, { roll: r, colour: [88, 92, 98], moss: 0.5 }); }, { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, look, day } = me;
    function jellies(stage, pic, t, far) {
      for (const one of S.jellies) {
        if (one.far !== far) continue;
        const beat = Math.sin(t * one.w + one.p);
        const span = kit.size[0] + 500;
        const x = ((((one.x + t * one.v - kit.cam.x * far) % span) + span) % span) - 250;
        const y = one.y + Math.sin(t * 0.06 + one.p) * 90 - beat * 9;
        const [w, h] = [120 * one.s * (1 - beat * 0.13), 82 * one.s * (1 + beat * 0.12)];
        const own = 0.25 + 0.5 * (1 - day());
        const fog = [far < 0.7 ? 0.35 : 0.1, 0, 1];
        stage.layer(pic.trails, [x - 52 * one.s, y + h * 0.72, 104 * one.s, 180 * one.s * (1 + beat * 0.08)], { flip: 1, alpha: 0.8, own, fog, sway: [26 * one.s, 0.012, 0.9, 1] });
        stage.layer(pic.bell, [x - w / 2, y, w, h], { own, fog, alpha: 0.92 });
        stage.sprite(kit.sheet, cells.glow, x, y + h * 0.5, 210 * one.s, 190 * one.s, 0, [0.9, 0.5, 0.45], 0.05 + 0.22 * (1 - day()), 1);
      }
    }
    //: A school is one path and many who follow it; it opens around the companion.
    function school(stage, one, t, dt, far) {
      const path = (s) => [WIDE * (0.5 + 0.46 * Math.sin(s * 0.9)) * (far < 1 ? 0.8 : 1), one.y + 130 * Math.sin(s * 1.7) + 40 * Math.sin(s * 3.1)];
      const g = kit.guest;
      for (const f of one.fish) {
        const s = one.p + t * one.v - f.d * 0.16;
        let [x, y] = path(s);
        const [nx, ny] = path(s + 0.02);
        const turn = Math.atan2(ny - y, nx - x);
        x += f.x + Math.sin(t * 0.6 + f.p) * 16;
        y += f.y + Math.cos(t * 0.8 + f.p) * 10;
        if (g && far === 1) {
          const [dx, dy] = [x - g.x, y - (g.y - 110)];
          const d = Math.hypot(dx, dy) || 1;
          if (d < 190) { x += dx / d * (190 - d); y += dy / d * (190 - d) * 0.7; }
        }
        const wag = 1 - 0.14 * Math.abs(Math.sin(t * 9 + f.p));
        const way = Math.cos(turn) < 0 ? -1 : 1;
        const tint = mix(look.air, one.tint.map((v, i) => v * (look.amb[i] + look.key[i]) * 1.25), far < 1 ? 0.55 : 0.94);
        stage.sprite(kit.sheet, cells.fish, x - kit.cam.x * far, y, f.s * wag * 1.7 * way, f.s, way < 0 ? turn - Math.PI : turn, tint, 0.95);
      }
      void dt;
    }
    function swimmers(stage, pic, t, dt) {
      for (const one of S.lone) {
        one.x += one.way * one.v * dt * (0.6 + 0.4 * Math.sin(t * 0.7 + one.p));
        if (one.x < -80 || one.x > WIDE + 80) one.way *= -1;
        const g = kit.guest;
        if (g && Math.abs(g.x - one.x) < 90 && Math.abs(g.y - 110 - one.y) < 90 && (g.x - one.x) * one.way > 0 && roll() < dt) one.way *= -1;
        const y = one.y + Math.sin(t * 0.4 + one.p) * 26;
        const w = 112 * one.s * (1 - 0.05 * Math.abs(Math.sin(t * 5 + one.p)));
        stage.layer(pic[`fish${one.kind}`], [one.x - kit.cam.x - w / 2 * one.way, y - 40 * one.s, w * one.way, 80 * one.s], { rim: 0.5, fog: [0.05, 0, 1] });
      }
    }
    function paddle(stage, pic, q, one, t) {
      const x = one.way > 0 ? -200 + q * (kit.size[0] + 400) : kit.size[0] + 200 - q * (kit.size[0] + 400);
      const y = one.y + Math.sin(t * 0.5) * 18;
      const beat = Math.sin(t * 1.4);
      const fin = (dx, dy, w, up) => stage.layer(pic.flipper, [x + dx * one.way + (one.way < 0 ? 0 : 0), y + dy + (up < 0 ? up * 34 : 0), -w * one.way, 40 * (0.35 + Math.abs(up))], { flip: up < 0 ? 1 : 0, rim: 0.5 });
      fin(46, 12, 96, beat);
      stage.layer(pic.turtle, [x - 96 * one.way, y - 60, 192 * one.way, 104], { rim: 0.8 });
      fin(30, 20, 90, -beat * 0.9);
      fin(-60, 14, 48, beat * 0.6);
    }
    function chestAt(stage, pic, t) {
      stage.layer(pic.chest, [at2(CHEST - 20), floorAt(CHEST + 80) - 102, 260, 136], { rim: 0.6 });
      //: Somebody lives in the tall jar: two eyes, and an arm that comes to see.
      const up = S.open && t - S.open < 22 ? ease(0, 2, t - S.open) * ease(22, 19, t - S.open) : 0.24 * ease(0.2, 0.6, Math.sin(t * 0.13));
      if (up < 0.02) return;
      const [x, y] = [at2(CHEST + 133), floorAt(CHEST + 80) - 86];
      const tint = [0.78, 0.36, 0.3].map((v, i) => v * (look.amb[i] + look.key[i]) * 1.5);
      stage.sprite(kit.sheet, cells.disc, x, y - 5 - up * 11, 20, 20 * up + 6, 0, tint, 1);
      for (const s of [-1, 1]) { stage.sprite(kit.sheet, cells.disc, x + s * 5.5, y - 12 - up * 12, 6, 6 * clamp(up * 2), 0, [0.94, 0.9, 0.7], 1); stage.sprite(kit.sheet, cells.disc, x + s * 5.5, y - 12 - up * 12, 3.6, 1.6, 0, [0.04, 0.04, 0.05], 1); }
      for (let i = 0; i < 11 * up; i += 1) stage.sprite(kit.sheet, cells.disc, x + 13 + i * 4.4, y + 4 + Math.sin(i * 0.5 - t * 1.6) * i * 1.3 - i * 1.6, 9 - i * 0.6, 9 - i * 0.6, 0, tint, 1);
    }
    function at2(x) { return x - kit.cam.x; }
    function crabbing(stage, pic, dt, t) {
      const one = S.crab;
      one.wait -= dt;
      if (one.wait < 0 && Math.abs(one.to - one.x) < 3) [one.to, one.wait] = [roll.of(1100, 1880), roll.of(4, 24)];
      const go = one.wait < 0 ? Math.sign(one.to - one.x) : 0;
      one.x += go * dt * 34;
      stage.layer(pic.crab, [at2(one.x) - 26, floorAt(one.x) + 58 - Math.abs(Math.sin(t * 13)) * 2.4 * Math.abs(go), 52, 31], { rim: 0.6 });
    }
    return { jellies, school, swimmers, paddle, chestAt, at2, crabbing };
  }

  function moving(kit, me) {
    const { roll, cells } = kit;
    const { S, day, ray, puff, step } = me;
    const { jellies, school, swimmers, paddle, chestAt, crabbing } = living(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, cam, size, pictures: pic } = k;
        const at = (x, d = 1) => x - cam.x * d;
        const strong = 0.35 + 0.65 * day();
        const [top, low] = [mix([0.04, 0.1, 0.2], [0.2, 0.62, 0.66], day()), mix([0.008, 0.022, 0.062], [0.024, 0.16, 0.24], day())];
        stage.low("deep", [420, 260], () => stage.draw("deep", WATER_FS, { shift: cam.x * 0.0003, strong, top, low, ray: ray() }, undefined, {}, (ctx) => {
          const g = ctx.createLinearGradient(0, 0, 0, 1000);
          g.addColorStop(0, css(top.map((v) => v * 255)));
          g.addColorStop(1, css(low.map((v) => v * 255)));
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, size[0], 1000);
        }));
        S.whale.draw((q, one) => {
          const x = size[0] + 100 - q * (size[0] + 1000);
          stage.layer(pic.whale, [x, one.y + Math.sin(t * 0.25) * 22, 720, 230], { fog: [0.72, 0, 1], sway: [7, 0.004, 0.5, 0.2] });
        });
        const lean = (far, d) => ({ sway: [far * (0.7 + 0.3 * Math.sin(t * 0.09)), 0.004, 0.42 + d * 0.1, 1.4] });
        stage.layer(pic.rocksFar, [-60 - cam.x * 0.2, 566, 1900, 330], { fog: [0.62, 0.12, 1] });
        for (const x of [120, 1240]) stage.layer(pic.kelpFar, [x - cam.x * 0.3, 262, 900, 640], { fog: [0.56, 0, 1], ...lean(44, 0) });
        jellies(stage, pic, t, 0.55);
        stage.layer(pic.rocksMid, [-80 - cam.x * 0.5, 596, 2200, 300], { fog: [0.34, 0.12, 1] });
        school(stage, S.schools[0], t, dt, 0.6);
        for (const x of [60, 980, 1780]) stage.layer(pic.kelpMid, [x - cam.x * 0.66, 338, 560, 560], { fog: [0.26, 0, 1], ...lean(50, 1) });
        stage.layer(pic.ruin, [at(ARCH - 190), floorAt(ARCH) - 344, 450, 364], { fog: [0.1, 0, 1], rim: 0.8 });
        stage.layer(pic.sand, [at(0), 800, WIDE, 200], { fog: [0.03, -0.0, 1] });
        stage.draw("net", NET_FS, { shift: cam.x, ray: ray().map((v) => v * (0.32 + 0.35 * day())) }, [0, 846, size[0], 154]);
        stage.layer(pic.grass, [at(1500), floorAt(1700) - 100, 700, 130], { fog: [0.08, 0, 1], ...lean(24, 3) });
        stage.layer(pic.grass, [at(160), floorAt(400) - 96, 700, 130], { fog: [0.08, 0, 1], ...lean(24, 3) });
        stage.layer(pic.coral, [at(CORAL - 52), floorAt(CORAL + 200) - 232, 570, 290], { rim: 0.7 });
        chestAt(stage, pic, t);
        swimmers(stage, pic, t, dt);
        school(stage, S.schools[1], t, dt, 1);
        crabbing(stage, pic, dt, t);
        S.turtle.draw((q, one) => paddle(stage, pic, q, one, t));
        jellies(stage, pic, t, 0.85);
        if (kit.guest) k.guest.shadow(stage, { alpha: 0.4 * (1 - step() / 30), lean: false });
        if (roll() < dt * 1.3) puff(VENT, floorAt(VENT) + 16, 1, 26);
        if (Math.sin(t * 0.21) > 0.93) puff(VENT, floorAt(VENT) + 16, 1, 34);
        if (k.guest && roll() < dt * 0.55) puff(k.guest.x + 12, k.guest.y - 176 * k.guest.size, 1 + Math.floor(roll() * 3), 5);
      },
      fore(k, t) {
        const { front: stage, cam, size, pictures: pic, frontSheet: sheet } = k;
        for (const one of S.bubbles) {
          const age = t - one.at;
          if (age < 0) continue;
          const y = one.y - age * one.v;
          const s = one.s * (1 + age * 0.04);
          stage.sprite(sheet, cells.bubble, one.x - cam.x + Math.sin(age * 3.2 + one.p) * 7, y, s, s, 0, mix([0.4, 0.6, 0.8], [0.85, 1.05, 1.05], day()), 0.8);
        }
        S.bubbles = S.bubbles.filter((one) => one.y - (t - one.at) * one.v > -20);
        for (const one of S.snow) {
          const y = ((one.y + t * 0.007 * one.z) % 1) * 1040 - 20;
          const x = ((((one.x * size[0] + Math.sin(t * 0.3 + one.p) * 26 - cam.x * one.z) % size[0]) + size[0]) % size[0]);
          stage.sprite(sheet, cells.glow, x, y, 4.6 * one.z, 4.6 * one.z, 0, mix([0.3, 0.5, 0.6], [0.8, 1, 0.95], day()), 0.4 * one.z);
        }
        S.motes.draw(stage, (1 - day()) * 0.8, sheet);
        const near = { sway: [64, 0.003, 0.4, 1.4], dim: 0.42, fog: [0.12, 0, 1] };
        //: On a phone they would meet in the middle, over the companion: there they stand half out of it.
        const tight = clamp((1000 - size[0]) / 540) * 190;
        stage.layer(pic.kelpNear, [-150 - tight - cam.x * 0.12, 190, 520, 900], near);
        stage.layer(pic.kelpNear, [size[0] - 270 + tight * 0.5 - (cam.x - (WIDE - size[0])) * 0.12, 330, 520, 900], near);
        stage.layer(pic.rockNear, [size[0] * 0.44 - (cam.x - 600) * 0.5, 850, 640, 210], { dim: 0.42, fog: [0.1, 0, 1] });
      },
    };
  }

  screensaverPlaces.deep = (kit) => {
    const me = state(kit);
    return { ...ways(kit, me), paint: () => pictures(kit, me), ...moving(kit, me) };
  };
})();
