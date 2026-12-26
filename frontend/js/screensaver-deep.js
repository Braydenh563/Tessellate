// screensaver-deep.js: Deep water (L-general-4650). It is meant to feel like holding your breath and not needing to let
// it go: a sea floor with the light coming down in bands, weed that leans all together, things going by on their own
// business. By night the light is the moon's and the water makes its own.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix, box } = P;
  const FLOOR = 858; // where the sand starts, before it rises or falls
  const PIECE = 1700; // one painted piece of the bottom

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
  const sand = (rise, tint) => (ctx, roll, w, h) => {
    const top = (x) => FLOOR - 800 + rise(x);
    P.land(ctx, w, h, top, { colour: tint, foot: tone(tint, 0.73), roll, strokes: 1.6, grain: 0.5 });
    for (let r = 0; r < 26; r += 1) {
      const line = P.wave(roll, 0.009, 3);
      const y = 12 + r * 7.5;
      for (let x = 0; x < w; x += 26) if (roll() < 0.75) P.line(ctx, [[x, top(x) + y + line(x) * 5], [x + 30, top(x + 30) + y + line(x + 30) * 5]], 1.2 + r * 0.09, css(tone(tint, r % 2 ? 1.15 : 0.62), 0.3));
    }
    for (let i = 0; i < 170; i += 1) { const x = roll() * w; P.disc(ctx, x, top(x) + roll.of(14, 180), roll.of(1.5, 5), css(roll.pick([[240, 232, 214], [178, 150, 130], [120, 112, 108], [222, 178, 160]]), 0.9), roll.of(1, 3)); }
    P.feather(ctx, w, h);
  };
  function rocks(ctx, roll, w, h, colour, high) {
    const line = P.wave(roll, 0.003, 5);
    const top = (x) => h - high * (0.12 + P.inner(x, w) * clamp(0.24 + 0.9 * Math.max(-0.2, line(x)), 0, 0.88));
    P.land(ctx, w, h, top, { colour, foot: tone(colour, 0.7), roll, strokes: 1.3 });
    for (let x = 0; x < w; x += roll.of(5, 17)) if (roll() < 0.6) {
      const y = top(x);
      const c = tone(roll.pick([[140, 92, 104], [92, 128, 116], [156, 122, 84], [98, 98, 138]]), roll.of(0.8, 1.2));
      if (roll() < 0.5) for (let k = 0; k < 5; k += 1) P.line(ctx, [[x, y + 6], [x + roll.near(14), y - roll.of(8, 26)]], roll.of(1.5, 4), css(c));
      else P.disc(ctx, x, y + 3, roll.of(5, 15), css(c), roll.of(4, 10));
    }
    P.feather(ctx, w, h);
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
    const colours = [[214, 112, 98], [226, 158, 96], [186, 104, 142], [216, 134, 150], [150, 112, 178], [206, 190, 120]];
    const [one, two, three] = [roll.pick(colours), roll.pick(colours), roll.pick(colours)];
    fan(roll.of(100, 150), base, -1.7, roll.of(46, 60), 13, one);
    fan(240, base + 4, -1.35, roll.of(38, 52), 11, two);
    fan(roll.of(390, 430), base, -1.6, roll.of(38, 52), 9, three);
    for (const [x, r, c] of [[330, roll.of(34, 50), [176, 148, 92]], [50, roll.of(26, 38), [132, 150, 112]], [480, 30, [196, 122, 110]]]) {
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
  //: What is left standing of a row of columns, and one that lies.
  function columns(ctx, roll) {
    const stone = [164, 164, 152];
    for (const [i, tall] of [250, 120, 190].entries()) {
      const x = 40 + i * 130 + roll.near(12);
      P.boards(ctx, x - 9, 300 - 16, 66, 18, { colour: tone(stone, 0.9), roll, wide: 40, across: true });
      const high = tall * roll.of(0.8, 1.1);
      for (let k = 0; k < 6; k += 1) P.boards(ctx, x + k * 8, 284 - high + (k % 3) * roll.of(2, 8), 9, high, { colour: tone(stone, 1.12 - k * 0.09), roll, wide: 9 });
      if (i === 0) P.boards(ctx, x - 10, 284 - high - 14, 68, 18, { colour: tone(stone, 1.1), roll, wide: 40, across: true });
    }
    for (let k = 0; k < 4; k += 1) { const x = 452 + k * 44; P.disc(ctx, x, 280, 12, css(tone(stone, 0.7)), 22); P.boards(ctx, x, 258, 38, 44, { colour: tone(stone, roll.of(0.8, 1.05)), roll, wide: 9, across: true }); }
    ctx.globalCompositeOperation = "source-atop";
    for (let i = 0; i < 900; i += 1) P.disc(ctx, roll.of(24, 640), roll.of(20, 306), roll.of(1, 4.5), css(roll.pick([[96, 116, 88], [120, 138, 104], [104, 92, 96]]), 0.5), 1.4);
    ctx.globalCompositeOperation = "source-over";
    P.fade(ctx, 650, 312, 14);
  }
  //: A ship that came down long ago: her ribs, what planks she kept, a broken mast.
  function wreck(ctx, roll, w, h) {
    const wood = [104, 86, 70];
    const keel = (x) => h - 26 - 40 * ((x - 420) / 420) ** 2 * (x < 420 ? 0.7 : 1.5);
    const rail = (x) => h - 210 - 70 * Math.abs((x - 400) / 400) ** 2.2;
    P.limb(ctx, 390, h - 90, -1.95, 300, 26, tone(wood, 0.8), roll, 0.03);
    P.line(ctx, [[196, h - 316], [402, h - 268]], 9, css(tone(wood, 0.7)));
    for (let i = 0; i < 5; i += 1) P.line(ctx, [[300 + i * 20, h - 292 + i * 4], [290 + i * 26 + roll.near(9), h - 292 + roll.of(50, 110)]], 1.6, css([92, 100, 78], 0.7));
    //: The far side, seen between the ribs.
    P.shape(ctx, css(tone(wood, 0.42)), () => { ctx.moveTo(60, rail(60) + 26); for (let x = 60; x <= 770; x += 20) ctx.lineTo(x, rail(x) + 26); for (let x = 770; x >= 90; x -= 20) ctx.lineTo(x, keel(x)); });
    for (let row = 0; row < 9; row += 1) {
      const y = (x) => mix(rail(x), keel(x), row / 9);
      for (let x = 40; x < 800;) {
        const long = Math.min(roll.of(70, 190), 822 - x);
        const gone = Math.abs(x + long / 2 - 470) < 150 ? 0.72 : 0.16;
        if (roll() > gone) {
          const c = tone(wood, roll.of(0.75, 1.2));
          const deep = (keel(x) - rail(x)) / 9 - 2;
          P.shape(ctx, css(c), () => { ctx.moveTo(x, y(x)); ctx.lineTo(x + long, y(x + long)); ctx.lineTo(x + long + roll.near(9), y(x + long) + deep); ctx.lineTo(x + roll.near(6), y(x) + deep); });
          P.line(ctx, [[x + 6, y(x) + deep * 0.5], [x + long - 6, y(x + long) + deep * 0.5]], 1.2, css(tone(c, 0.7), 0.6));
        }
        x += long + 3;
      }
    }
    for (let x = 90; x < 780; x += 62) P.line(ctx, [[x, rail(x) - roll.of(4, 34)], [x + 9, mix(rail(x), keel(x), 0.5)], [x + 2, keel(x) + 6]], 10, css(tone(wood, roll.of(0.6, 0.9))));
    P.line(ctx, [[42, rail(42)], [9, rail(42) - 60]], 15, css(tone(wood, 0.9)));
    for (let i = 0; i < 700; i += 1) { const x = roll.of(50, 790); P.disc(ctx, x, mix(rail(x), keel(x), roll()), roll.of(1, 5), css(roll.pick([[96, 118, 88], [126, 142, 104], [150, 104, 96], [84, 104, 100]]), 0.35), roll.of(1, 4)); }
    for (let i = 0; i < 16; i += 1) { const x = roll.of(60, 770); P.line(ctx, [[x, rail(x) + 8], [x + roll.near(8), rail(x) + roll.of(40, 110)]], 2.4, css([86, 120, 84], 0.75)); }
  }
  //: Chimneys the warm water comes out of.
  function chimney(ctx, roll, w, h) {
    for (const [x, tall, wide] of [[120, 214, 58], [190, 150, 46], [62, 112, 40], [236, 92, 40]]) {
      const c = roll.pick([[104, 88, 84], [116, 100, 88], [92, 86, 92]]);
      for (let k = 0; k < 15; k += 1) { const t = k / 15; P.disc(ctx, x + roll.near(5), h - 8 - tall * t, wide * (0.62 - 0.36 * t) * roll.of(0.9, 1.15), css(tone(c, 0.7 + 0.5 * t + roll.near(0.1))), tall / 13); }
      P.disc(ctx, x, h - tall - 2, wide * 0.24, css([34, 28, 32]), 5);
      for (let k = 0; k < 40; k += 1) { const t = roll(); P.disc(ctx, x + roll.near(wide * (0.6 - 0.36 * t)), h - 8 - tall * t, roll.of(1.5, 5), css(roll.pick([[214, 176, 96], [196, 120, 82], [220, 214, 196]]), 0.5), roll.of(1, 3)); }
    }
  }
  function anchor(ctx, roll) {
    const c = [112, 100, 92];
    ctx.save();
    ctx.translate(110, 176);
    ctx.rotate(0.42);
    P.line(ctx, [[0, 0], [0, -138]], 13, css(c));
    P.line(ctx, [[-40, -116], [40, -116]], 11, css(tone(c, 0.85)));
    ctx.beginPath(); ctx.arc(0, -154, 14, 0, P.TAU); ctx.lineWidth = 7; ctx.strokeStyle = css(c); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, -52, 66, 0.35, Math.PI - 0.35); ctx.lineWidth = 14; ctx.strokeStyle = css(tone(c, 1.1)); ctx.stroke();
    for (const s of [-1, 1]) P.shape(ctx, css(c), () => { ctx.moveTo(s * 74, -58); ctx.lineTo(s * 42, -34); ctx.lineTo(s * 70, -14); });
    ctx.restore();
    P.stone(ctx, 60, 196, 96, 30, { roll, colour: [150, 140, 118], moss: 0.4 });
  }
  const boulders = (colour) => (ctx, roll, w, h) => {
    P.stone(ctx, w * 0.36, h - 4, w * roll.of(0.46, 0.62), h * roll.of(0.6, 0.9), { roll, colour, moss: 0.6 });
    P.stone(ctx, w * 0.72, h - 2, w * roll.of(0.3, 0.46), h * roll.of(0.3, 0.55), { roll, colour: tone(colour, 0.9), moss: 0.7 });
    for (let i = 0; i < 5; i += 1) { const x = w * roll.of(0.2, 0.84); for (let k = 0; k < 4; k += 1) P.line(ctx, [[x, h - 6], [x + roll.near(20), h - roll.of(22, 50)]], roll.of(2, 4), css(roll.pick([[190, 110, 96], [122, 142, 104], [176, 146, 92]]))); }
    P.fade(ctx, w, h, 12);
  };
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
  //: What stands on the bottom: its picture's size, and where in it the ground is.
  const THINGS = {
    coral0: [570, 290, 252], coral1: [570, 290, 252], ruin: [450, 364, 348], columns: [650, 312, 296], wreck: [840, 420, 384], chimney: [300, 240, 226],
    anchor: [220, 206, 188], chest: [260, 136, 116], grass: [700, 130, 106], kelpMid0: [330, 560, 548], kelpMid1: [330, 560, 548], boulders0: [320, 170, 158], boulders1: [320, 170, 158],
  };
  const KINDS = ["kelp", "reef", "sand", "ruin", "wreck", "vents", "drop", "grass"];
  //: What each stretch has scattered over it: [picture, how likely, how big].
  const SCATTER = {
    kelp: [["kelpMid", 1.5, [0.8, 1.35]], ["boulders", 0.5, [0.6, 1]], ["grass", 0.5, [0.7, 1]]],
    reef: [["coral", 1.1, [0.62, 1.1]], ["coral", 0.7, [0.4, 0.7]], ["boulders", 0.6, [0.7, 1.2]]],
    sand: [["boulders", 0.22, [0.5, 0.8]], ["coral", 0.14, [0.35, 0.5]]],
    ruin: [["boulders", 0.5, [0.5, 1]], ["grass", 0.6, [0.6, 0.9]], ["coral", 0.25, [0.4, 0.6]]],
    wreck: [["grass", 0.4, [0.6, 0.9]], ["boulders", 0.3, [0.5, 0.9]], ["coral", 0.35, [0.4, 0.7]]],
    vents: [["boulders", 1, [0.7, 1.2]], ["chimney", 0.4, [0.4, 0.7]]],
    drop: [["boulders", 0.7, [0.8, 1.5]], ["kelpMid", 0.2, [0.5, 0.8]]],
    grass: [["grass", 1.8, [0.8, 1.2]], ["grass", 0.9, [0.6, 1]], ["boulders", 0.2, [0.5, 0.8]]],
  };
  const LANDMARK = { reef: ["coral", "boulders"], ruin: ["ruin", "columns"], wreck: ["wreck"], vents: ["chimney"], sand: ["chest", "anchor"], drop: ["anchor", "chest"], grass: ["chest"], kelp: ["columns", "ruin"] };
  const TWO = new Set(["coral", "boulders", "kelpMid"]);

  //: The bottom of the sea along the way, from its seed.
  function bottom(kit) {
    const T = P.travel(kit, { kinds: KINDS, long: [1500, 2500], first: kit.run.small ? kit.roll.pick(["reef", "ruin", "wreck", "kelp"]) : "" });
    const low = Object.fromEntries(["sand0", "sand1", "ledge"].map((kind) => [kind, P.wave(T.rolls(`floor ${kind}`), 0.0011, 3)]));
    const rise = (kind, u) => P.inner(u, PIECE) * (kind === "ledge" ? 62 + 18 * low.ledge(u) : 24 * low[kind](u));
    const floor = T.land("sand", { wide: PIECE, rise, kinds: ["sand0", "sand1"], pick: (roll, at) => (at.kind === "drop" ? "ledge" : "") });
    const floorAt = (x) => FLOOR + floor.at(x);
    const pictured = (roll, name) => (TWO.has(name) ? name + (roll() < 0.5 ? 0 : 1) : name);
    const thing = (roll, name, x, s, y) => ({ pic: pictured(roll, name), x, s, y, flip: roll() < 0.5, p: roll() * 9 });
    const things = T.row("things", { step: 520, reach: 700, make: (roll, x, at) => SCATTER[at.kind]
      .flatMap(([name, many, size]) => L.list(Math.floor(many + roll()), () => thing(roll, name, x + roll() * 520, roll.of(...size), roll.of(6, 46))))
      .filter((one) => Math.abs(one.x - at.mid) > 480)
      .sort((a, b) => a.y - b.y) });
    const marks = T.marks("landmark", (roll, at) => {
      const name = roll.pick(LANDMARK[at.kind]);
      const main = thing(roll, name, at.mid, roll.of(0.92, 1.12), 16);
      const face = roll() < 0.5 ? 1 : -1;
      main.spot = { id: `mark ${at.i}`, x: at.mid - face * THINGS[main.pic][0] * main.s * 0.38, face, secs: [14, 36], acts: name === "chest" || name === "coral" ? ["crouch", "look"] : name === "chimney" ? ["dance", "juggle", "look"] : ["look", "daydream"], when: () => 1.3 };
      if (name === "chest") Object.assign(main, { flip: false, home: true, open: 0 }).spot.on = () => { main.open = kit.t; };
      return [main];
    });
    const rests = T.row("rests", { step: 800, reach: 0, make: (roll, x, at, i) => {
      const [one, spot] = [x + roll.of(80, 720), roll.pick([{ secs: [30, 80], acts: ["lie", "nap"], when: () => 0.8 + kit.world.night }, { pose: "sit", secs: [24, 60], acts: ["rest", "look"], when: () => 1.2 }, { secs: [12, 30], acts: ["stretch", "sketch"], when: () => 0.8 }])];
      return [{ x: one, spot: { ...spot, id: `rest ${i}`, x: one } }];
    } });
    const wild = (at) => ({ kelp: 1, reef: 0.35, ruin: 0.45, wreck: 0.3, grass: 0.4, sand: 0.12, vents: 0.05, drop: 0 })[at.kind];
    return {
      T, floor, floorAt, rise, things, marks, rests,
      rocksFar: T.land("rocks far", { far: 0.2, wide: 1500, kinds: ["rocksFar0", "rocksFar1"], pick: (roll, at) => (at.kind === "drop" || at.kind === "sand" ? "rocksLow" : "") }),
      rocksMid: T.land("rocks mid", { far: 0.5, wide: 1500, kinds: ["rocksMid0", "rocksMid1"], pick: (roll, at) => (at.kind === "drop" ? "rocksLow" : "") }),
      kelpFar: T.row("kelp far", { far: 0.3, step: 380, reach: 480, make: (roll, x, at) => roll() < wild(at) * 1.3 && [{ x: x + roll() * 200, s: roll.of(0.7, 1.05), flip: roll() < 0.5, pic: `kelpFar${roll() < 0.5 ? 0 : 1}` }] }),
      kelpMid: T.row("kelp mid", { far: 0.66, step: 330, reach: 400, make: (roll, x, at) => roll() < wild(at) && [{ x: x + roll() * 200, s: roll.of(0.75, 1.1), flip: roll() < 0.5, pic: `kelpMid${roll() < 0.5 ? 0 : 1}` }] }),
      near: T.row("near", { far: 1.36, step: 1150, reach: 700, make: (roll, x, at) => roll() < 0.75 && [{ x: x + roll() * 500, s: roll.of(0.8, 1.1), flip: roll() < 0.5, pic: roll() < wild(at) + 0.2 ? "kelpNear" : "rockNear", y: roll.of(20, 150) }] }),
      jellies: Object.fromEntries([0.55, 0.85].map((far) => [far, T.row(`jellies ${far}`, { far, step: 620, reach: 500, make: (roll, x, at) => roll() < (at.kind === "drop" ? 1 : 0.6) && [{ x: x + roll() * 600, y: roll.of(140, 600), s: roll.of(0.4, 1.05), p: roll() * 9, w: roll.of(0.7, 1.2) }] })])),
      lone: T.row("lone fish", { step: 560, reach: 400, make: (roll, x, at) => L.list(roll() < 0.3 ? 0 : at.kind === "reef" ? 3 : 1, () => ({ x: x + roll() * 560, y: roll.of(470, 780), go: roll.of(120, 300), w: roll.of(0.08, 0.16), p: roll() * 9, s: roll.of(0.5, 0.9), kind: Math.floor(roll() * 3) })) }),
      crabs: T.row("crabs", { step: 1000, reach: 300, make: (roll, x) => roll() < 0.6 && [{ x: x + roll() * 1000, go: roll.of(60, 190), w: roll.of(0.07, 0.14), p: roll() * 9, y: roll.of(40, 90) }] }),
    };
  }

  //: The sea it is this time: what its water does to the light at the top, further down and in the distance, and its sand.
  const SEAS = {
    lagoon: { top: [1, 1, 1], low: [1, 1, 1], air: [1, 1, 1], sand: [206, 192, 156] },
    blue: { top: [0.5, 0.78, 1.32], low: [0.6, 0.8, 1.7], air: [0.6, 0.76, 1.5], sand: [186, 188, 178] },
    green: { top: [1.5, 1.04, 0.62], low: [2.4, 1.2, 0.6], air: [1.9, 1.08, 0.56], sand: [178, 164, 122] },
    violet: { top: [1.9, 0.74, 1.2], low: [3, 0.72, 1.5], air: [2.6, 0.74, 1.3], sand: [196, 176, 170] },
    gold: { top: [3.7, 0.92, 0.5], low: [6.4, 0.92, 0.5], air: [4.6, 0.86, 0.46], sand: [222, 190, 138] },
  };
  const through = (c, by) => c.map((v, i) => v * by[i]);

  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const way = bottom(kit);
    const name = P.travel(kit).rolls("sea").pick(Object.keys(SEAS));
    const sea = SEAS[name];
    const S = {
      sea: name, sun: roll.of(0, 40), // where in the pattern of the light it is
      begins: way.marks.near(-200, 5200)[0],
      schools: [0.6, 1].map((far, i) => ({ far, go: way.T.passer({ far, gap: [6, 34], speed: [52, 84], room: 460, start: () => ({ y: roll.of(220, 560), tint: roll.pick([[1.1, 0.72, 0.4], [0.86, 1, 1.12], [1.05, 0.95, 0.5], [0.8, 1.1, 0.95]]) }) }), fish: L.list(46, () => ({ x: roll.near(230) * roll(), y: roll.near(80) * roll(), p: roll() * 9, s: roll.of(12, 21) - 3 * (1 - i) })) })),
      motes: L.fireflies(kit, 40, { x: [0, 2200], y: [120, 900], tint: [0.4, 0.9, 0.9], wrap: true }),
      snow: L.list(80, () => ({ x: roll(), y: roll(), z: roll.of(0.3, 1), p: roll() * 9 })),
      turtle: way.T.passer({ gap: [40, 150], speed: [34, 52], room: 220, start: () => ({ y: roll.of(260, 520) }) }),
      whale: way.T.passer({ far: 0.3, gap: [200, 700], speed: [16, 26], room: 760, start: () => ({ y: roll.of(150, 300) }) }),
      bubbles: [],
    };
    const look = { amb: [0, 0, 0], key: [0, 0, 0], air: [0, 0, 0], rim: [0, 1, 0.7], rimC: [0.7, 1, 1], season: [0, 0, 0, 0] };
    const day = () => 1 - kit.world.dark;
    const ray = () => mix([0.14, 0.2, 0.34], [0.52, 0.66, 0.56], day());
    const puff = (x, y, n, wide = 12) => { for (let i = 0; i < n && S.bubbles.length < 90; i += 1) S.bubbles.push({ x: x + roll.near(wide), y: y + roll.near(8), s: roll.of(4, 13), at: kit.t + i * 0.13, p: roll() * 9, v: roll.of(46, 90) }); };
    const step = () => kit.guest?.walking ? Math.abs(Math.sin(kit.t * 2.1)) * 15 : 0;
    return { S, sea, way, look, day, ray, puff, step };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { S, way, sea, look, day, step } = me;
    const place = {
      endless: true, line: 700,
      from: S.begins.x - kit.size[0] / 2,
      start: () => ({ x: S.begins.spot.x - S.begins.spot.face * 40 }), // beside the first thing worth looking at
      ground: (x) => ({ y: way.floorAt(x) + 24 - step(), size: 0.9, tilt: Math.sin(kit.t * 0.7) * 0.02 }),
      light: () => {
        look.amb = mix([0.12, 0.2, 0.36], [0.3, 0.5, 0.52], day());
        look.key = mix([0.06, 0.1, 0.16], [0.26, 0.34, 0.28], day());
        look.air = through(mix([0.022, 0.06, 0.13], [0.07, 0.3, 0.38], day()), sea.air);
        return look;
      },
      lamps: ({ cam, size }) => way.marks.near(cam.x - 400, cam.x + size[0] + 400).filter((one) => one.home).slice(0, 4).map((one) => ({ x: one.x + 60 - cam.x, y: 800, reach: 260, power: 0.7 * (1 - day()), colour: [0.3, 0.8, 0.75] })),
      lightOn: () => { const n = 0.09 * Math.sin(kit.t * 1.1) + 0.05 * Math.sin(kit.t * 1.9); return mix([0.34, 0.5, 0.74], [0.62, 0.86, 0.86], day()).map((v) => v + n * (0.4 + day())); },
    };
    return way.T.spots(place, (from, to) => [...way.marks.near(from, to), ...way.rests.near(from, to)].map((one) => one.spot));
  }

  function pictures(kit, me) {
    const { way, sea } = me;
    const floor = (kind) => (x) => way.rise(kind, x);
    const far = (c, r, w, h) => rocks(c, r, w, h, [116, 128, 132], 300);
    const mid = (c, r, w, h) => rocks(c, r, w, h, [122, 118, 112], 210);
    const [weed, brown] = [[96, 116, 74], [122, 122, 60]];
    const reef = (c, r) => { c.translate(54, 0); c.scale(0.9, 1); coral(c, r); };
    return [
      ["rocksFar0", 1500, 330, far, { share: 0.7 }], ["rocksFar1", 1500, 330, far, { share: 0.7 }], ["rocksLow", 1500, 330, (c, r, w, h) => rocks(c, r, w, h, [116, 126, 128], 120), { share: 0.7 }],
      ["rocksMid0", 1500, 300, mid, { share: 0.8 }], ["rocksMid1", 1500, 300, mid, { share: 0.8 }],
      ["kelpFar0", 420, 640, kelp(4, weed), { share: 0.7 }], ["kelpFar1", 420, 640, kelp(5, tone(weed, 0.92)), { share: 0.7 }], ["kelpMid0", 330, 560, kelp(3, brown)], ["kelpMid1", 330, 560, kelp(4, [104, 124, 66])],
      ["sand0", PIECE, 200, sand(floor("sand0"), sea.sand)], ["sand1", PIECE, 200, sand(floor("sand1"), tone(sea.sand, 0.97))], ["ledge", PIECE, 200, sand(floor("ledge"), tone(sea.sand, 0.9))],
      ["coral0", 570, 290, reef], ["coral1", 570, 290, reef], ["ruin", 450, 364, ruin], ["columns", 650, 312, columns], ["wreck", 840, 420, wreck], ["chimney", 300, 240, chimney], ["anchor", 220, 206, anchor], ["chest", 260, 136, chest],
      ["boulders0", 320, 170, boulders([128, 126, 122])], ["boulders1", 320, 170, boulders([112, 116, 126])],
      ["bell", 120, 82, bell], ["trails", 110, 190, trails],
      ["fish0", 112, 80, fish([232, 146, 62], [250, 240, 222], 19)], ["fish1", 112, 80, fish([82, 132, 176], [236, 212, 110], 25)], ["fish2", 112, 80, fish([196, 200, 188], [92, 104, 116], 14)],
      ["turtle", 192, 104, turtle], ["flipper", 96, 40, flipper], ["whale", 720, 230, whale], ["crab", 64, 38, crab, { share: 1.4 }],
      ["grass", 700, 130, (c, r, w, h) => { P.blades(c, w, (x) => h - 26 + 12 * Math.sin(x * 0.009) + 90 * (1 - P.inner(x, w, 0, 90)), { colour: [96, 132, 84], roll: r, tall: 96, many: 0.8, lean: 0.2, wide: 3.4 }); P.fade(c, w, h, 30); }],
      ["kelpNear", 520, 900, kelp(3, [84, 92, 48]), { front: true, share: 0.7 }],
      ["rockNear", 640, 210, (c, r, w, h) => { P.stone(c, 220, h + 20, 380, 170, { roll: r, colour: [96, 100, 104], moss: 0.6 }); P.stone(c, 470, h + 26, 260, 110, { roll: r, colour: [88, 92, 98], moss: 0.5 }); }, { front: true, share: 0.7 }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { cells } = kit;
    const { S, way, look, day } = me;
    const { floorAt } = way;
    function jellies(stage, pic, t, far) {
      way.jellies[far].each((one, sx) => {
        const beat = Math.sin(t * one.w + one.p);
        const x = sx + 170 * Math.sin(t * 0.02 * one.w + one.p);
        const y = one.y + Math.sin(t * 0.06 + one.p) * 90 - beat * 9;
        const [w, h] = [120 * one.s * (1 - beat * 0.13), 82 * one.s * (1 + beat * 0.12)];
        const own = 0.25 + 0.5 * (1 - day());
        const fog = [far < 0.7 ? 0.35 : 0.1, 0, 1];
        stage.layer(pic.trails, [x - 52 * one.s, y + h * 0.72, 104 * one.s, 180 * one.s * (1 + beat * 0.08)], { flip: 1, alpha: 0.8, own, fog, sway: [26 * one.s, 0.012, 0.9, 1] });
        stage.layer(pic.bell, [x - w / 2, y, w, h], { own, fog, alpha: 0.92 });
        stage.sprite(kit.sheet, cells.glow, x, y + h * 0.5, 210 * one.s, 190 * one.s, 0, [0.9, 0.5, 0.45], 0.05 + 0.22 * (1 - day()), 1);
      });
    }
    //: A school is one path and many who follow it; it opens around the companion.
    const school = (stage, { far, go, fish: all }, t) => go.draw((cx, one, age) => {
      const path = (d) => one.y + 90 * Math.sin((age - d) * 0.21) + 30 * Math.sin((age - d) * 0.47);
      const g = kit.guest;
      const tint = mix(look.air, one.tint.map((v, i) => v * (look.amb[i] + look.key[i]) * 1.25), far < 1 ? 0.55 : 0.94);
      for (const f of all) {
        let x = cx + (f.x + Math.sin(t * 0.6 + f.p) * 16) * one.way;
        const behind = (230 - f.x) / 60;
        let y = path(behind) + f.y + Math.cos(t * 0.8 + f.p) * 10;
        const turn = Math.atan2(path(behind - 0.4) - path(behind), 26);
        if (g && far === 1) {
          const [dx, dy] = [x + kit.cam.x - g.x, y - (g.y - 110)];
          const d = Math.hypot(dx, dy) || 1;
          if (d < 190) { x += dx / d * (190 - d); y += dy / d * (190 - d) * 0.7; }
        }
        const wag = 1 - 0.14 * Math.abs(Math.sin(t * 9 + f.p));
        stage.sprite(kit.sheet, cells.fish, x, y, f.s * wag * 1.7 * one.way, f.s, turn * one.way, tint, 0.95);
      }
    });
    //: One fish and its own stretch of water: up and down it, turning at the ends.
    function swimmers(stage, pic, t) {
      way.lone.each((one, sx) => {
        const turn = Math.cos(t * one.w + one.p);
        const [x, y] = [sx + Math.sin(t * one.w + one.p) * one.go, one.y + Math.sin(t * 0.4 + one.p) * 26];
        const wide = clamp(Math.abs(turn) * 5, 0.12, 1) * (turn < 0 ? -1 : 1);
        const w = 112 * one.s * (1 - 0.05 * Math.abs(Math.sin(t * 5 + one.p))) * wide;
        stage.layer(pic[`fish${one.kind}`], [x - w / 2, y - 40 * one.s, w, 80 * one.s], { rim: 0.5, fog: [0.05, 0, 1] });
      });
    }
    const paddle = (stage, pic, t) => S.turtle.draw((x, one) => {
      const y = one.y + Math.sin(t * 0.5) * 18;
      const beat = Math.sin(t * 1.4);
      const fin = (dx, dy, w, up) => stage.layer(pic.flipper, [x + dx * one.way, y + dy + (up < 0 ? up * 34 : 0), -w * one.way, 40 * (0.35 + Math.abs(up))], { flip: up < 0 ? 1 : 0, rim: 0.5 });
      fin(46, 12, 96, beat);
      stage.layer(pic.turtle, [x - 96 * one.way, y - 60, 192 * one.way, 104], { rim: 0.8 });
      fin(30, 20, 90, -beat * 0.9);
      fin(-60, 14, 48, beat * 0.6);
    });
    //: Somebody lives in the tall jar: two eyes, and an arm that comes to see.
    function lodger(stage, one, x, y, t) {
      const up = one.open && t - one.open < 22 ? ease(0, 2, t - one.open) * ease(22, 19, t - one.open) : 0.24 * ease(0.2, 0.6, Math.sin(t * 0.13));
      if (up < 0.02) return;
      const tint = [0.78, 0.36, 0.3].map((v, i) => v * (look.amb[i] + look.key[i]) * 1.5);
      const k = one.s;
      const dab = (dx, dy, w, h, c) => stage.sprite(kit.sheet, cells.disc, x + dx * k, y + dy * k, w * k, h * k, 0, c, 1);
      dab(0, -5 - up * 11, 20, 20 * up + 6, tint);
      for (const s of [-1, 1]) { dab(s * 5.5, -12 - up * 12, 6, 6 * clamp(up * 2), [0.94, 0.9, 0.7]); dab(s * 5.5, -12 - up * 12, 3.6, 1.6, [0.04, 0.04, 0.05]); }
      for (let i = 0; i < 11 * up; i += 1) dab(13 + i * 4.4, 4 + Math.sin(i * 0.5 - t * 1.6) * i * 1.3 - i * 1.6, 9 - i * 0.6, 9 - i * 0.6, tint);
    }
    //: What stands on the bottom, at the bottom's own pace.
    function standing(stage, pic, t, one, sx) {
      const [w, h, foot] = THINGS[one.pic];
      const [left, top] = [sx - w * one.s / 2, floorAt(one.x) + one.y - foot * one.s];
      const bends = one.pic === "grass" ? 24 : one.pic.startsWith("kelp") ? 46 : 0;
      stage.layer(pic[one.pic], box(one.flip, left, top, w * one.s, h * one.s), { rim: 0.6, fog: [bends ? 0.08 : 0.04, 0, 1], ...(bends && { sway: [bends * (0.7 + 0.3 * Math.sin(t * 0.09)), 0.004, 0.62, 1.4] }) });
      if (one.home) lodger(stage, one, left + 153 * one.s, top + 14 * one.s, t);
    }
    function crabbing(stage, pic, t) {
      way.crabs.each((one, sx) => {
        const s = Math.sin(t * one.w + one.p) * 1.9; // it stands a while at either end
        const x = clamp(s, -1, 1) * one.go;
        stage.layer(pic.crab, [sx + x - 26, floorAt(one.x + x) + one.y - 31 - Math.abs(Math.sin(t * 13)) * (Math.abs(s) < 1 ? 2.4 : 0), 52, 31], { rim: 0.6 });
      });
    }
    return { jellies, school, swimmers, paddle, standing, crabbing };
  }

  function moving(kit, me) {
    const { roll, cells } = kit;
    const { S, sea, way, day, ray, puff, step } = me;
    const { jellies, school, swimmers, paddle, standing, crabbing } = living(kit, me);
    //: The water comes out of every chimney that is near the view, a little at a time.
    function vents(dt) {
      const { cam, size } = kit;
      const all = [...way.marks.near(cam.x - 300, cam.x + size[0] + 300), ...way.things.near(cam.x - 300, cam.x + size[0] + 300)].filter((one) => one.pic === "chimney");
      for (const one of all) if (roll() < dt * (1.6 + 1.4 * Math.sin(kit.t * 0.21 + one.p))) puff(one.x + (one.flip ? 30 : -30) * one.s, way.floorAt(one.x) - 196 * one.s, 1, 14);
    }
    return {
      frame(k, t, dt) {
        const { back: stage, cam, size, pictures: pic } = k;
        const strong = 0.35 + 0.65 * day();
        const [top, low] = [through(mix([0.04, 0.1, 0.2], [0.2, 0.62, 0.66], day()), sea.top), through(mix([0.008, 0.022, 0.062], [0.024, 0.16, 0.24], day()), sea.low)];
        stage.low("deep", [420, 260], () => stage.draw("deep", WATER_FS, { shift: (S.sun + cam.x * 0.0003) % 256, strong, top, low, ray: ray() }, undefined, {}, (ctx) => {
          const g = ctx.createLinearGradient(0, 0, 0, 1000);
          g.addColorStop(0, css(top.map((v) => v * 255)));
          g.addColorStop(1, css(low.map((v) => v * 255)));
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, size[0], 1000);
        }));
        const lean = (by, quick) => ({ sway: [by * (0.7 + 0.3 * Math.sin(t * 0.09)), 0.004, quick, 1.4] });
        const weed = (row, foot, [w, h], by, quick, fog) => row.each((one, sx) => stage.layer(pic[one.pic], box(one.flip, sx, foot - h * one.s, w * one.s, h * one.s), { fog, ...lean(by, quick) }));
        way.rocksFar.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 566, 1500, 330), { fog: [0.62, 0.12, 1] }));
        S.whale.draw((x, one) => stage.layer(pic.whale, [x + 360 * one.way, one.y + Math.sin(t * 0.25) * 22, -720 * one.way, 230], { fog: [0.72, 0, 1] }));
        weed(way.kelpFar, 904, [420, 640], 44, 0.42, [0.56, 0, 1]);
        way.rocksMid.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 596, 1500, 300), { fog: [0.34, 0.12, 1] }));
        jellies(stage, pic, t, 0.55);
        school(stage, S.schools[0], t);
        weed(way.kelpMid, 902, [330, 560], 50, 0.52, [0.26, 0, 1]);
        jellies(stage, pic, t, 0.85);
        way.floor.each((one, sx) => stage.layer(pic[one.kind], box(one.flip, sx, 800, PIECE, 200), { fog: [0.03, 0, 1] }));
        stage.draw("net", NET_FS, { shift: cam.x + S.sun * 97, ray: ray().map((v) => v * (0.32 + 0.35 * day())) }, [0, 846, size[0], 154]);
        way.marks.each((one, sx) => standing(stage, pic, t, one, sx));
        way.things.each((one, sx) => standing(stage, pic, t, one, sx));
        swimmers(stage, pic, t);
        school(stage, S.schools[1], t);
        crabbing(stage, pic, t);
        paddle(stage, pic, t);
        if (kit.guest) k.guest.shadow(stage, { alpha: 0.4 * (1 - step() / 30), lean: false });
        vents(dt);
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
          const across = size[0] + 40; // it comes round out of sight: at the edge itself half a flake went out
          const x = ((((one.x * across + Math.sin(t * 0.3 + one.p) * 26 - cam.x * one.z) % across) + across) % across) - 20;
          stage.sprite(sheet, cells.glow, x, y, 4.6 * one.z, 4.6 * one.z, 0, mix([0.3, 0.5, 0.6], [0.8, 1, 0.95], day()), 0.4 * one.z);
        }
        S.motes.draw(stage, (1 - day()) * 0.8, sheet);
        //: Nearer than the companion, so it goes by quicker than the ground.
        way.near.each((one, sx) => (one.pic === "kelpNear"
          ? stage.layer(pic.kelpNear, box(one.flip, sx, 1040 + one.y - 900 * one.s, 520 * one.s, 900 * one.s), { sway: [64, 0.003, 0.4, 1.4], dim: 0.42, fog: [0.12, 0, 1] })
          : stage.layer(pic.rockNear, box(one.flip, sx, 850 + one.y * 0.5, 640, 210), { dim: 0.42, fog: [0.1, 0, 1] })));
      },
    };
  }

  screensaverPlaces.deep = (kit) => {
    const me = state(kit);
    return Object.assign(ways(kit, me), { S: me.S, paint: () => pictures(kit, me) }, moving(kit, me));
  };
})();
