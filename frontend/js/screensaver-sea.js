// screensaver-sea.js: what grows and swims in the screensaver's two seas, Deep water and Atlantis: weed, coral, a jellyfish,
// fish, a turtle and a whale, painted once, and how the jellyfish and the turtle move.
(() => {
  const P = screensaverPaint;
  const { css, tone, mix } = P;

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
  //: A jellyfish at its beat (-1 to 1): the bell, what it trails, its own light, more of it the darker it is.
  function jelly(kit, stage, pic, [x, y, s, beat], fog, dark, tint = [0.9, 0.5, 0.45]) {
    const [w, h] = [120 * s * (1 - beat * 0.13), 82 * s * (1 + beat * 0.12)];
    const own = 0.25 + 0.5 * dark;
    stage.layer(pic.trails, [x - 52 * s, y + h * 0.72, 104 * s, 180 * s * (1 + beat * 0.08)], { flip: 1, alpha: 0.8, own, fog, sway: [26 * s, 0.012, 0.9, 1] });
    stage.layer(pic.bell, [x - w / 2, y, w, h], { own, fog, alpha: 0.92 });
    stage.sprite(kit.sheet, kit.cells.glow, x, y + h * 0.5, 210 * s, 190 * s, 0, tint, 0.05 + 0.22 * dark, 1);
  }
  //: The turtle rowing: two flippers beside it, one behind.
  function paddle(stage, pic, t, x, y, way) {
    const beat = Math.sin(t * 1.4);
    const fin = (dx, dy, w, up) => stage.layer(pic.flipper, [x + dx * way, y + dy + (up < 0 ? up * 34 : 0), -w * way, 40 * (0.35 + Math.abs(up))],
      { flip: up < 0 ? 1 : 0, rim: 0.5 });
    fin(46, 12, 96, beat);
    stage.layer(pic.turtle, [x - 96 * way, y - 60, 192 * way, 104], { rim: 0.8 });
    fin(30, 20, 90, -beat * 0.9);
    fin(-60, 14, 48, beat * 0.6);
  }

  //: A school is one path and many who follow it; it opens around the companion.
  const school = (kit, look, stage, { far, go, fish: all }, t) => go.draw((cx, one, age) => {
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
      stage.sprite(kit.sheet, kit.cells.fish, x, y, f.s * wag * 1.7 * one.way, f.s, turn * one.way, tint, 0.95);
    }
  });

  P.sea = { kelp, coral, bell, trails, fish, turtle, flipper, whale, jelly, paddle, school };
})();
