// screensaver-home.js: Companion home (L-general-4650; its first room was L-documents-312). It is meant to feel like
// coming in from the cold to a room somebody kept warm: a window with the real hour in it, a fire, a chair, things that
// have been put down and not put away. The companion lives here, and the plant remembers being watered.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, clamp, ease, mix } = P;
  const WIDE = 2420;
  const FLOOR = 720; // where the wall meets the floor
  const FEET = 872;
  const GLASS = [650, 170, 530, 420]; // the window: left, top, wide, high
  const FIRE = [1735, 742];
  const LAMP = [2300, 372];

  // --- what is painted ----------------------------------------------------------
  function wall(ctx, roll, w, h) {
    ctx.fillStyle = css([176, 158, 134]);
    ctx.fillRect(0, 0, w, h);
    //: Plaster: soft patches and a fine print of small sprigs, a shade off the wall.
    for (let i = 0; i < 260; i += 1) P.glow(ctx, roll() * w, roll() * h, roll.of(40, 190), roll() < 0.5 ? [190, 172, 146] : [156, 138, 116], 0.2);
    for (let y = 92; y < 530; y += 46) for (let x = (y / 46 % 2) * 26; x < w; x += 52) {
      for (const a of [-0.7, 0, 0.7]) P.disc(ctx, x + Math.sin(a) * 6, y - Math.cos(a) * 6, 1.7, css([140, 122, 100], 0.42), 5, a);
    }
    P.boards(ctx, 0, 540, w, FLOOR - 540, { colour: [134, 108, 84], roll, wide: 44 });
    for (const [y, tall, shade] of [[532, 13, 1.2], [545, 4, 0.6], [FLOOR - 22, 22, 0.95]]) {
      ctx.fillStyle = css(tone([140, 112, 86], shade));
      ctx.fillRect(0, y, w, tall);
    }
    P.boards(ctx, 0, 0, w, 34, { colour: [112, 88, 68], roll, wide: 34, across: true });
    for (let x = 140; x < w; x += 330) {
      P.boards(ctx, x, 0, 40, 74, { colour: [118, 92, 70], roll, wide: 13 });
      ctx.fillStyle = css([50, 38, 30], 0.35);
      ctx.fillRect(x + 40, 34, 14, 40);
    }
    shelf(ctx, roll, 116, 176, 318, 584);
    pictures(ctx, roll);
    clockCase(ctx, roll, 1390, 150);
    hearth(ctx, roll);
    windowFrame(ctx, roll);
    door(ctx, roll, 2350);
  }
  function shelf(ctx, roll, x, y, w, h) {
    P.boards(ctx, x, y, w, h, { colour: [92, 68, 50], roll, wide: 60 });
    const row = (h - 26) / 5;
    for (let r = 0; r < 5; r += 1) {
      const [top, foot] = [y + 16 + r * row, y + 16 + (r + 1) * row - 10];
      ctx.fillStyle = css([52, 38, 30]);
      ctx.fillRect(x + 12, top, w - 24, foot - top);
      let at = x + 15;
      while (at < x + w - 30) {
        const kind = roll();
        if (kind < 0.09) {
          P.stone(ctx, at + 18, foot, 30, roll.of(22, 34), { roll, colour: roll.pick([[176, 128, 92], [104, 132, 128], [188, 176, 156]]), moss: 0 });
          at += 40;
        } else if (kind < 0.17) {
          for (let k = 0; k < 3; k += 1) P.boards(ctx, at, foot - 9 - k * 9, 46 - k * 5, 8, { colour: roll.pick(SPINES), roll, wide: 9, across: true });
          at += 52;
        } else {
          const [wide, tall] = [roll.of(8, 19), (foot - top) * roll.of(0.6, 0.9)];
          const colour = roll.pick(SPINES);
          const g = ctx.createLinearGradient(at, 0, at + wide, 0);
          g.addColorStop(0, css(tone(colour, 0.7)));
          g.addColorStop(0.35, css(tone(colour, 1.15)));
          g.addColorStop(1, css(tone(colour, 0.6)));
          ctx.fillStyle = g;
          ctx.fillRect(at, foot - tall, wide, tall);
          ctx.fillStyle = css([222, 200, 150], 0.65);
          for (const k of [0.14, 0.2, 0.82]) ctx.fillRect(at + 1, foot - tall * (1 - k), wide - 2, 1.3);
          at += wide + (roll() < 0.12 ? 10 : 1);
        }
      }
      P.boards(ctx, x + 6, foot, w - 12, 10, { colour: [120, 90, 66], roll, wide: 10, across: true });
    }
  }
  const SPINES = [[122, 58, 48], [66, 84, 96], [86, 102, 72], [168, 126, 74], [104, 78, 100], [186, 170, 140], [58, 66, 80], [146, 92, 60]];
  function pictures(ctx, roll) {
    for (const [x, y, w, h, sky, hill] of [[470, 230, 118, 92, [196, 176, 142], [92, 104, 92]], [1236, 226, 92, 116, [166, 182, 186], [112, 96, 78]], [2010, 214, 150, 104, [206, 170, 128], [84, 92, 108]]]) {
      ctx.fillStyle = css([44, 34, 28], 0.35);
      ctx.fillRect(x + 5, y + 7, w, h);
      P.boards(ctx, x, y, w, h, { colour: [104, 78, 54], roll, wide: 9 });
      ctx.fillStyle = css(sky);
      ctx.fillRect(x + 9, y + 9, w - 18, h - 18);
      ctx.save();
      ctx.beginPath();
      ctx.rect(x + 9, y + 9, w - 18, h - 18);
      ctx.clip();
      const line = P.wave(roll, 0.011, 3);
      for (let k = 0; k < 3; k += 1) P.shape(ctx, css(tone(hill, 1.4 - k * 0.32)), () => {
        ctx.moveTo(x, y + h);
        for (let i = 0; i <= w; i += 4) ctx.lineTo(x + i, y + h * (0.52 + k * 0.14) + line(i + k * 90) * 12);
        ctx.lineTo(x + w, y + h);
      });
      P.disc(ctx, x + w * 0.68, y + h * 0.3, 8, css([240, 224, 186]));
      ctx.restore();
    }
  }
  function clockCase(ctx, roll, x, y) {
    P.boards(ctx, x - 34, y, 68, 200, { colour: [104, 72, 50], roll, wide: 23 });
    P.shape(ctx, css([88, 60, 42]), () => { ctx.moveTo(x - 42, y + 2); ctx.lineTo(x, y - 26); ctx.lineTo(x + 42, y + 2); });
    ctx.fillStyle = css([34, 26, 24]);
    ctx.fillRect(x - 24, y + 78, 48, 108);
    P.disc(ctx, x, y + 40, 28, css([196, 164, 104]));
    P.disc(ctx, x, y + 40, 25, css([236, 228, 206]));
    for (let i = 0; i < 12; i += 1) P.line(ctx, [[x + Math.sin(i * Math.PI / 6) * 20, y + 40 - Math.cos(i * Math.PI / 6) * 20], [x + Math.sin(i * Math.PI / 6) * 23, y + 40 - Math.cos(i * Math.PI / 6) * 23]], 1.6, css([70, 56, 46]));
  }
  function hearth(ctx, roll) {
    const [l, r] = [1520, 1950];
    ctx.fillStyle = css([112, 104, 98]);
    ctx.fillRect(l, 60, r - l, FLOOR - 40);
    for (let y = 60; y < FLOOR + 14;) {
      const tall = roll.of(22, 38);
      for (let x = l + (roll() - 0.5) * 30; x < r;) {
        const wide = roll.of(38, 84);
        const colour = tone(roll.pick([[136, 128, 120], [122, 112, 104], [146, 132, 116], [116, 112, 112]]), roll.of(0.9, 1.1));
        const [a, b] = [Math.max(l, x) + 1.5, Math.min(r, x + wide) - 1.5];
        if (b > a + 3) {
          P.shape(ctx, css(colour), () => ctx.roundRect(a, y + 1.5, b - a, tall - 3, 6));
          P.shape(ctx, css(tone(colour, 1.25), 0.5), () => ctx.roundRect(a + 2, y + 2.5, b - a - 4, 5, 3));
          for (let i = 0; i < 9; i += 1) P.disc(ctx, roll.of(a, b), roll.of(y + 3, y + tall - 3), roll.of(0.6, 2), css(tone(colour, roll.of(0.7, 1.3)), 0.6));
        }
        x += wide;
      }
      y += tall;
    }
    P.shape(ctx, css([26, 20, 20]), () => { ctx.moveTo(1628, FLOOR + 24); ctx.lineTo(1628, 590); ctx.quadraticCurveTo(1735, 520, 1842, 590); ctx.lineTo(1842, FLOOR + 24); });
    P.boards(ctx, 1492, 478, 486, 22, { colour: [122, 88, 62], roll, wide: 22, across: true });
    ctx.fillStyle = css([30, 24, 22], 0.4);
    ctx.fillRect(1520, 500, 430, 12);
    P.boards(ctx, 1590, FLOOR + 12, 290, 20, { colour: [118, 110, 104], roll, wide: 60 });
    for (const [x, y, a] of [[1700, 738, 0.12], [1752, 736, -0.1], [1726, 722, 0.04]]) {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(a);
      P.boards(ctx, -48, -8, 96, 15, { colour: [84, 58, 42], roll, wide: 6, across: true });
      P.disc(ctx, 48, -0.5, 5, css([170, 132, 92]), 7.5);
      ctx.restore();
    }
    //: On the mantel: a jar of dried stems, a small ship, candles.
    P.stone(ctx, 1560, 478, 34, 46, { roll, colour: [112, 134, 130], moss: 0 });
    for (let i = 0; i < 9; i += 1) P.line(ctx, [[1560 + roll.near(5), 434], [1560 + roll.near(26), 380 + roll() * 26]], 1.4, css([150, 126, 84]));
    P.shape(ctx, css([120, 82, 58]), () => { ctx.moveTo(1840, 464); ctx.lineTo(1912, 464); ctx.lineTo(1898, 478); ctx.lineTo(1852, 478); });
    P.line(ctx, [[1875, 464], [1875, 404]], 2, css([96, 72, 54]));
    P.shape(ctx, css([222, 210, 186]), () => { ctx.moveTo(1877, 408); ctx.quadraticCurveTo(1912, 430, 1906, 456); ctx.lineTo(1877, 458); });
    P.shape(ctx, css([206, 192, 166]), () => { ctx.moveTo(1873, 416); ctx.quadraticCurveTo(1850, 436, 1850, 456); ctx.lineTo(1873, 458); });
    for (const x of [1640, 1668]) P.boards(ctx, x, x === 1640 ? 446 : 456, 10, x === 1640 ? 32 : 22, { colour: [232, 222, 198], roll, wide: 5 });
  }
  function windowFrame(ctx, roll) {
    const [x, y, w, h] = GLASS;
    ctx.fillStyle = css([60, 46, 36], 0.4);
    ctx.fillRect(x - 20, y - 14, w + 46, h + 40);
    P.boards(ctx, x - 26, y - 26, w + 52, h + 46, { colour: [206, 192, 166], roll, wide: 26 });
    P.boards(ctx, x - 40, y + h + 14, w + 80, 16, { colour: [186, 166, 134], roll, wide: 16, across: true });
    ctx.globalCompositeOperation = "destination-out";
    ctx.fillStyle = "#000";
    ctx.fillRect(x, y, w, h);
    ctx.globalCompositeOperation = "source-over";
    const bar = (a, b, c, d) => {
      ctx.fillStyle = css([198, 184, 158]);
      ctx.fillRect(a, b, c, d);
      ctx.fillStyle = css([120, 104, 84], 0.7);
      ctx.fillRect(a + (c > d ? 0 : c - 2.5), b + (c > d ? d - 2.5 : 0), c > d ? c : 2.5, c > d ? 2.5 : d);
    };
    for (const k of [1 / 3, 2 / 3]) bar(x + w * k - 5, y, 10, h);
    bar(x, y + h * 0.36, w, 9);
    //: The seat under it, its cushions.
    P.boards(ctx, x - 40, 676, w + 80, FLOOR + 40 - 676, { colour: [146, 118, 90], roll, wide: 74 });
    P.boards(ctx, x - 48, 664, w + 96, 14, { colour: [176, 144, 110], roll, wide: 14, across: true });
    for (const [cx, colour, a] of [[x + 14, [158, 92, 72], -0.24], [x + 74, [112, 126, 104], 0.12], [x + w - 26, [186, 152, 96], 0.3]]) cushion(ctx, roll, cx, 634, colour, a);
  }
  function cushion(ctx, roll, x, y, colour, turn) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(turn);
    P.shape(ctx, css(colour), () => { ctx.moveTo(-34, -28); ctx.quadraticCurveTo(0, -21, 34, -28); ctx.quadraticCurveTo(27, 2, 34, 30); ctx.quadraticCurveTo(0, 23, -34, 30); ctx.quadraticCurveTo(-27, 2, -34, -28); });
    P.glow(ctx, -8, -10, 30, tone(colour, 1.4), 0.5);
    for (let i = -2; i < 3; i += 1) P.line(ctx, [[i * 12, -23], [i * 12 + 2, 25]], 1.4, css(tone(colour, 0.7), 0.5));
    void roll;
    ctx.restore();
  }
  function door(ctx, roll, x) {
    P.boards(ctx, x - 16, 200, 100, FLOOR - 194, { colour: [108, 82, 62], roll, wide: 24 });
    P.disc(ctx, x + 6, 480, 6, css([198, 166, 104]));
  }
  function floor(ctx, roll, w, h) {
    //: Boards that come towards the eye: narrow at the wall, wide at the front.
    const from = w / 2;
    for (let i = -46; i < 46; i += 1) {
      const colour = tone([150, 112, 80], roll.of(0.82, 1.14));
      const [a, b] = [i * 38, (i + 1) * 38];
      P.shape(ctx, css(colour), () => { ctx.moveTo(from + a, 0); ctx.lineTo(from + b + 1, 0); ctx.lineTo(from + b * 1.75 + 1, h); ctx.lineTo(from + a * 1.75, h); });
      for (let k = 0; k < 11; k += 1) {
        const [u, y] = [roll.of(a, b), roll() * h];
        const long = roll.of(20, 110);
        const at = (yy) => from + u * (1 + 0.75 * yy / h);
        P.line(ctx, [[at(y), y], [at(y + long), y + long]], roll.of(0.6, 1.8), css(tone(colour, roll.of(0.66, 1.2)), 0.4));
      }
      P.line(ctx, [[from + a, 0], [from + a * 1.75, h]], 1.6, css([66, 46, 34], 0.75));
      if (roll() < 0.8) { const y = roll.of(20, h); P.line(ctx, [[from + a * (1 + 0.75 * y / h), y], [from + b * (1 + 0.75 * y / h), y]], 1.6, css([66, 46, 34], 0.7)); }
    }
    const g = ctx.createLinearGradient(0, 0, 0, 40);
    g.addColorStop(0, "rgba(20,12,8,0.6)");
    g.addColorStop(1, "rgba(20,12,8,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, 40);
    rug(ctx, roll, 1500, 150, 400, 74);
    rug(ctx, roll, 540, 176, 210, 40);
  }
  function rug(ctx, roll, x, y, rx, ry) {
    const rings = [[132, 58, 50], [206, 178, 136], [78, 88, 100], [206, 178, 136], [146, 72, 56], [190, 150, 92], [92, 60, 56]];
    for (let i = 0; i < rings.length; i += 1) P.disc(ctx, x, y, rx * (1 - i * 0.13), css(rings[i]), ry * (1 - i * 0.13));
    for (let i = 0; i < rx * 7; i += 1) {
      const [a, d] = [roll() * P.TAU, Math.sqrt(roll())];
      const [px, py] = [x + Math.cos(a) * d * rx, y + Math.sin(a) * d * ry];
      P.line(ctx, [[px, py], [px + roll.near(5), py + roll.near(1.6)]], 1.2, roll() < 0.5 ? "rgba(255,240,210,0.2)" : "rgba(30,16,12,0.22)");
    }
    for (let a = 0; a < P.TAU; a += 0.022) P.line(ctx, [[x + Math.cos(a) * rx, y + Math.sin(a) * ry], [x + Math.cos(a) * (rx + 9), y + Math.sin(a) * (ry + 4)]], 1.3, css([214, 192, 154], 0.8));
  }
  function chair(ctx, roll) {
    const body = [116, 74, 60];
    const soft = (draw, colour, light) => {
      const g = ctx.createLinearGradient(0, 0, 270, 300);
      g.addColorStop(0, css(tone(colour, light * 1.28)));
      g.addColorStop(1, css(tone(colour, light * 0.62)));
      P.shape(ctx, g, draw);
    };
    for (const x of [40, 222]) P.boards(ctx, x, 280, 13, 30, { colour: [84, 60, 44], roll, wide: 7 });
    soft(() => { ctx.moveTo(34, 210); ctx.bezierCurveTo(16, 90, 40, 6, 136, 6); ctx.bezierCurveTo(232, 6, 256, 90, 238, 210); }, body, 1);
    soft(() => { ctx.moveTo(56, 206); ctx.bezierCurveTo(46, 104, 62, 30, 136, 30); ctx.bezierCurveTo(210, 30, 226, 104, 216, 206); }, body, 0.82);
    for (let r = 0; r < 3; r += 1) for (let i = 0; i < 4 - (r % 2); i += 1) { const [x, y] = [88 + i * 32 + (r % 2) * 16, 70 + r * 36]; P.disc(ctx, x, y, 3.4, css(tone(body, 0.5))); P.glow(ctx, x, y + 10, 18, tone(body, 1.5), 0.3); }
    soft(() => ctx.roundRect(48, 186, 176, 52, 20), [150, 100, 76], 1.05);
    for (const x of [8, 206]) { soft(() => ctx.roundRect(x, 150, 58, 142, 26), body, 1.1); P.glow(ctx, x + 24, 164, 28, tone(body, 1.7), 0.45); }
    soft(() => ctx.roundRect(40, 232, 192, 56, 12), body, 0.78);
    //: A blanket over one arm.
    P.shape(ctx, css([206, 188, 152]), () => { ctx.moveTo(204, 156); ctx.quadraticCurveTo(236, 138, 266, 158); ctx.lineTo(262, 250); ctx.quadraticCurveTo(236, 260, 212, 246); });
    for (let i = 0; i < 6; i += 1) P.line(ctx, [[208, 172 + i * 13], [264, 172 + i * 13]], 3, css(i % 2 ? [152, 86, 66] : [108, 122, 110], 0.8));
    for (let i = 0; i < 900; i += 1) P.disc(ctx, roll() * 272, 10 + roll() * 280, 0.8, "rgba(255,240,220,0.05)");
  }
  function lampStand(ctx, roll) {
    P.disc(ctx, 60, 418, 34, css([92, 78, 62]), 9);
    P.line(ctx, [[60, 416], [60, 90]], 6, css([112, 94, 72]));
    P.line(ctx, [[58, 416], [58, 90]], 1.6, css([190, 166, 126]));
    const g = ctx.createLinearGradient(4, 0, 116, 0);
    g.addColorStop(0, css([186, 160, 118]));
    g.addColorStop(0.45, css([236, 216, 178]));
    g.addColorStop(1, css([162, 134, 98]));
    P.shape(ctx, g, () => { ctx.moveTo(34, 6); ctx.lineTo(86, 6); ctx.lineTo(116, 92); ctx.quadraticCurveTo(60, 102, 4, 92); });
    for (let i = 0; i < 11; i += 1) P.line(ctx, [[36 + i * 4.8, 7], [6 + i * 10.8, 93]], 0.8, css([150, 126, 92], 0.5));
    void roll;
  }
  function table(ctx, roll) {
    for (const x of [14, 146]) P.boards(ctx, x, 128, 11, 112, { colour: [96, 72, 54], roll, wide: 6 });
    P.boards(ctx, 0, 112, 172, 17, { colour: [148, 112, 80], roll, wide: 17, across: true });
    //: A bowl with water in it; its fish are drawn as they swim.
    P.shape(ctx, "rgba(160,196,204,0.42)", () => ctx.ellipse(86, 66, 52, 47, 0, 0, P.TAU));
    P.shape(ctx, "rgba(96,140,150,0.5)", () => { ctx.ellipse(86, 66, 50, 45, 0, -0.25, Math.PI + 0.25); });
    for (let i = 0; i < 30; i += 1) P.disc(ctx, 86 + roll.near(32), 105 - roll() * 6, roll.of(2, 4), css(roll.pick([[196, 176, 140], [150, 132, 110], [214, 204, 184]])));
    for (const [x, t] of [[62, 40], [68, 30], [112, 36]]) P.line(ctx, [[x, 104], [x + 5, 104 - t * 0.5], [x - 1, 104 - t]], 2.4, css([92, 126, 78]));
    P.disc(ctx, 86, 22, 32, "rgba(226,240,240,0.5)", 4.5);
    P.disc(ctx, 60, 48, 5, "rgba(255,255,255,0.55)", 13, 0.5);
  }
  function monstera(ctx, roll, { stems = 13, pot = true, size = 1 } = {}) {
    const [x, y] = [240, 330];
    for (let i = 0; i < stems; i += 1) {
      const a = -Math.PI / 2 + (i / (stems - 1) - 0.5) * 2.5 + roll.near(0.2);
      const long = roll.of(120, 235) * (1 - Math.abs(a + Math.PI / 2) * 0.2) * size;
      const [ex, ey] = [x + Math.cos(a) * long, y + Math.sin(a) * long];
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.quadraticCurveTo(x + Math.cos(a) * long * 0.3, y - long * 0.7, ex, ey);
      ctx.lineWidth = 3.4;
      ctx.strokeStyle = css([86, 108, 62]);
      ctx.stroke();
      const r = roll.of(26, 46) * size;
      const colour = tone([74, 112, 66], roll.of(0.75, 1.3));
      ctx.save();
      ctx.translate(ex, ey);
      ctx.rotate(a + Math.PI / 2 + roll.near(0.5));
      P.shape(ctx, css(colour), () => {
        ctx.moveTo(0, r * 0.5);
        for (const side of [1, -1]) for (let k = 0; k <= 5; k += 1) {
          const u = side > 0 ? k / 5 : 1 - k / 5;
          const wide = Math.sin((0.12 + u * 0.88) * Math.PI) ** 0.6 * r * 0.9;
          const yy = r * (0.5 - u * 1.6);
          ctx.lineTo(side * wide, yy);
          if (k < 5) ctx.lineTo(side * wide * 0.45, yy - side * r * 0.14);
        }
      });
      P.line(ctx, [[0, r * 0.5], [0, -r * 1.05]], 1.8, css(tone(colour, 1.5)));
      for (let k = 0; k < 4; k += 1) for (const s of [-1, 1]) P.line(ctx, [[0, r * (0.25 - k * 0.32)], [s * r * 0.6, r * (0.02 - k * 0.32)]], 0.9, css(tone(colour, 1.35), 0.7));
      ctx.restore();
    }
    if (!pot) return;
    const g = ctx.createLinearGradient(96, 0, 204, 0);
    g.addColorStop(0, css([196, 118, 82]));
    g.addColorStop(1, css([108, 60, 44]));
    P.shape(ctx, g, () => { ctx.moveTo(98, 322); ctx.lineTo(202, 322); ctx.lineTo(186, 410); ctx.lineTo(114, 410); });
    P.shape(ctx, css([188, 112, 78]), () => ctx.rect(93, 314, 114, 17));
  }
  function cat(ctx) {
    const c = [92, 80, 76];
    P.disc(ctx, 66, 46, 52, css(c), 25);
    P.disc(ctx, 62, 40, 44, css(tone(c, 1.14)), 17);
    P.disc(ctx, 108, 44, 19, css(tone(c, 1.05)), 16);
    for (const x of [97, 116]) P.shape(ctx, css(c), () => { ctx.moveTo(x - 6, 33); ctx.lineTo(x + 1, 19); ctx.lineTo(x + 8, 33); });
    ctx.beginPath();
    ctx.moveTo(18, 52);
    ctx.bezierCurveTo(24, 78, 80, 74, 104, 64);
    ctx.lineWidth = 11;
    ctx.strokeStyle = css(tone(c, 0.82));
    ctx.stroke();
    for (const x of [102, 113]) { ctx.beginPath(); ctx.arc(x, 43, 3.4, 0.2, Math.PI - 0.2); ctx.lineWidth = 1.5; ctx.strokeStyle = css([40, 32, 32]); ctx.stroke(); }
    for (let i = 0; i < 5; i += 1) P.line(ctx, [[34 + i * 13, 27 - Math.sin(i) * 3], [30 + i * 13, 41]], 4, css(tone(c, 0.72), 0.55));
  }
  //: Light through the window, as it lies on the floor.
  function beam(ctx, roll, w, h) {
    ctx.filter = "blur(7px)";
    for (let c = 0; c < 3; c += 1) for (const [a, b] of [[0, 0.33], [0.38, 1]]) {
      ctx.fillStyle = "rgba(255,255,255,0.9)";
      ctx.fillRect(14 + c * (w - 28) / 3 + 5, 10 + a * (h - 20), (w - 28) / 3 - 11, (b - a) * (h - 20));
    }
    ctx.filter = "none";
    void roll;
  }
  function garden(ctx, roll, w, h) {
    const line = P.wave(roll, 0.002, 4);
    P.wood(ctx, w, (x) => h - 150 + line(x) * 24, { colour: [84, 106, 84], roll, tall: 46, gap: 7 });
    P.land(ctx, w, h, (x) => h - 152 + line(x) * 24, { colour: [104, 126, 78], roll, strokes: 2 });
    for (let x = 20; x < w; x += 34) { P.boards(ctx, x, h - 92, 9, 60, { colour: [150, 130, 104], roll, wide: 9 }); }
    for (const y of [h - 80, h - 56]) P.boards(ctx, 0, y, w, 7, { colour: [142, 122, 98], roll, wide: 7, across: true });
    P.broadleaf(ctx, w * 0.62, h - 40, 360, { roll, colour: [98, 124, 62] });
  }

  // --- the place ----------------------------------------------------------------
  //: What it keeps while it is up.
  function state(kit) {
    const { roll } = kit;
    const S = {
      fall: L.fall(kit, 150), stars: L.stars(kit, 130, { line: 620 }),
      motes: L.fireflies(kit, 46, { x: [560, 1500], y: [380, 860], tint: [1, 0.9, 0.7] }),
      mouse: L.sometimes(kit, { gap: [80, 260], lasts: [9, 14], when: () => kit.world.dark > 0.3, start: () => ({ way: roll() < 0.5 ? 1 : -1 }) }),
      robin: L.sometimes(kit, { gap: [40, 150], lasts: [14, 34], when: () => kit.world.night < 0.3, start: () => ({ x: GLASS[0] + roll.of(80, 430), way: roll() < 0.5 ? 1 : -1 }) }),
      sparks: [], plant: { grown: 0.3, wet: 0 }, stir: 0,
    };
    //: The room's own light: some of the day's, and warmth where a lamp or the fire gives it.
    const inside = { amb: [0, 0, 0], key: [0, 0, 0], air: [0.1, 0.08, 0.08], rim: [0.7, 1, 0], rimC: [1, 0.8, 0.6], season: [0, 0, 0, 0] };
    const lampOn = () => ease(0.12, 0.32, kit.world.dark);
    const beat = () => 0.86 + 0.09 * Math.sin(kit.t * 7.1) * Math.sin(kit.t * 3.3) + 0.05 * Math.sin(kit.t * 13.7);
    const day = () => 1 - kit.world.dark;
    return { S, inside, lampOn, beat, day };
  }

  //: Where the companion can go in it and what there is to do there, and the light.
  function ways(kit, me) {
    const { roll } = kit;
    const { S, inside, lampOn, beat, day } = me;
    return {
      wide: WIDE, line: 640, S,
      //: A narrow view holds one thing at a time: it opens on the fire.
      start: () => ({ x: kit.size[0] < 900 ? roll.of(1540, 1640) : roll.of(900, 1700) }),
      ground: () => ({ y: FEET, size: 0.94 }),
      light: ({ world }) => {
        const d = world.light.amb.map((v, i) => v * 0.62 + world.light.key[i] * 0.2);
        inside.amb = d.map((v, i) => v * (0.5 + 0.5 * day()) + [0.075, 0.05, 0.04][i]);
        inside.key = d.map((v, i) => v * 0.42 + [0.04, 0.02, 0.01][i]);
        return inside;
      },
      lamps: ({ cam, world }) => [
        { x: GLASS[0] + 265 - cam.x, y: 420, reach: 520, power: 0.8, colour: world.light.key.map((v, i) => v * 0.9 + world.light.amb[i] * 0.55) },
        { x: FIRE[0] - cam.x, y: FIRE[1] - 14, reach: 560, power: beat(), colour: mix([1.25, 0.6, 0.24], [0.6, 0.3, 0.14], day()) },
        { x: LAMP[0] - cam.x, y: LAMP[1] + 40, reach: 520, power: lampOn(), colour: [1.35, 0.92, 0.5] },
        { x: 1655 - cam.x, y: 432, reach: 200, power: lampOn() * (0.9 + 0.1 * Math.sin(kit.t * 11)), colour: [0.8, 0.5, 0.24] },
      ],
      lightOn: (guest) => {
        const by = (x, reach) => Math.max(0, 1 - Math.abs(guest.x - x) / reach) ** 1.4;
        const [fire, lamp, glass] = [by(FIRE[0], 620) * beat(), by(LAMP[0], 520) * lampOn(), by(GLASS[0] + 265, 560) * day()];
        return inside.amb.map((v, i) => v + inside.key[i] + fire * [0.62, 0.34, 0.16][i] + lamp * [0.6, 0.45, 0.28][i] + glass * 0.34);
      },
      spots: [
        { id: "sill", x: 900, y: 672, pose: "sit", secs: [26, 60], acts: (w) => (w.night > 0.6 ? ["stars", "look"] : w.rain > 0.2 ? ["tea", "look"] : ["look", "daydream"]), when: (w) => 1.2 + w.rain + w.snow * 2 + w.stars },
        { id: "chair", x: 2150, y: 726, pose: "sit", secs: [36, 80], acts: (w) => (w.night > 0.7 ? ["read", "nap"] : ["read", "knit"]), when: (w) => 1 + lampOn() },
        { id: "fire", x: 1560, secs: [30, 80], acts: (w) => (w.night > 0.5 ? ["lie", "nap"] : ["lounge", "rest", "lie"]), when: (w) => 1 + w.night + w.cold, on: () => { S.stir = 1; } },
        { id: "poke", x: 1640, secs: [6, 10], face: 1, acts: ["crouch"], when: () => 0.8, on: () => { S.stir = 2.2; } },
        { id: "plant", x: 600, secs: [8, 13], face: -1, acts: ["plant", "crouch"], when: () => 1.6 - S.plant.grown, on: () => { S.plant.wet = 1; } },
        { id: "books", x: 330, secs: [10, 18], face: -1, acts: ["look", "read"], when: () => 1 },
        { id: "bowl", x: 1290, secs: [10, 18], face: 1, acts: ["crouch", "look"], when: () => 1, on: () => { S.fed = kit.t; } },
        { id: "cat", x: 1950, secs: [8, 14], face: 1, acts: ["crouch", "groom"], when: () => 0.9, on: () => { S.purr = kit.t; } },
        { id: "rug", x: 1330, secs: [16, 40], acts: ["dance", "juggle", "puzzle", "stretch", "sketch"], when: (w) => 1 - w.night * 0.6 },
        { id: "stand", x: 1130, secs: [12, 24], acts: ["stretch", "yawn", "look"], when: (w) => (w.hour < 9 ? 1.5 : 0.5) },
      ],
    };
  }

  function painted(kit, me) {
    return [
      ["garden", 1500, 480, garden],
      ["moon", 144, 144, (c) => c.drawImage(kit.world.moonPicture(), 0, 0, 144, 144)],
      ["wall", WIDE, FLOOR + 34, wall],
      ["floor", WIDE, 1000 - FLOOR, floor],
      ["curtain", 150, 560, (c, r) => {
        for (let i = 0; i < 11; i += 1) {
          const g = c.createLinearGradient(i * 13, 0, i * 13 + 15, 0);
          for (const [at, k] of [[0, 0.62], [0.45, 1.16], [1, 0.6]]) g.addColorStop(at, css(tone([150, 92, 70], k)));
          P.shape(c, g, () => { c.moveTo(i * 13, 0); c.lineTo(i * 13 + 14, 0); c.quadraticCurveTo(i * 12 + 20, 330, i * 13 + 16, 548 + r.near(3)); c.lineTo(i * 13, 548); });
        }
      }],
      ["chair", 276, 312, chair], ["lamp", 120, 430, lampStand], ["table", 172, 242, table],
      ["plant", 480, 412, (c, r) => monstera(c, r)], ["young", 480, 412, (c, r) => monstera(c, r, { stems: 6, pot: false, size: 1.16 })],
      ["cat", 134, 78, cat, { share: 1.3 }], ["beam", 420, 150, beam, { share: 0.6 }],
      ["bob", 30, 100, (c) => { P.line(c, [[15, 0], [15, 82]], 2.4, css([188, 156, 98])); P.disc(c, 15, 84, 12, css([212, 176, 108])); P.disc(c, 12, 81, 5, css([246, 226, 176])); }],
      ["robin", 60, 50, (c) => { P.disc(c, 28, 28, 15, css([124, 104, 84]), 12.5); P.disc(c, 35, 30, 9, css([206, 104, 58]), 10); P.disc(c, 38, 16, 9, css([124, 104, 84])); P.disc(c, 42, 19, 5.4, css([206, 104, 58])); P.shape(c, css([70, 58, 48]), () => { c.moveTo(47, 15); c.lineTo(54, 17); c.lineTo(47, 19); }); P.disc(c, 41, 14, 1.7, "#111"); P.line(c, [[14, 27], [2, 32]], 6, css([98, 82, 68])); for (const x of [25, 31]) P.line(c, [[x, 39], [x, 47]], 1.6, css([90, 70, 56])); }, { share: 1.4 }],
      ["mouse", 60, 34, (c) => { P.disc(c, 26, 22, 17, css([148, 134, 124]), 10); P.disc(c, 43, 20, 9, css([156, 142, 132]), 7.5, 0.2); P.disc(c, 38, 11, 5.5, css([184, 156, 146])); P.disc(c, 47, 18, 1.5, "#161214"); P.disc(c, 52, 22, 1.7, css([206, 140, 134])); c.beginPath(); c.moveTo(10, 24); c.quadraticCurveTo(-2, 30, 4, 16); c.lineWidth = 1.8; c.strokeStyle = css([176, 140, 130]); c.stroke(); }, { share: 1.4 }],
      ["fore", 480, 412, (c, r) => monstera(c, r, { stems: 15, pot: false, size: 1.05 }), { front: true, share: 1.2 }],
      ["shelf", 700, 190, (c, r) => {
        P.boards(c, 0, 120, 700, 70, { colour: [122, 90, 64], roll: r, wide: 34, across: true });
        P.shape(c, css([206, 196, 176]), () => c.roundRect(120, 62, 62, 58, 10));
        c.beginPath(); c.arc(186, 88, 15, -1.3, 1.3); c.lineWidth = 7; c.strokeStyle = css([190, 180, 160]); c.stroke();
        P.disc(c, 151, 64, 29, css([84, 54, 38]), 5);
        for (const [y, w, colour] of [[104, 178, SPINES[1]], [86, 150, SPINES[3]], [70, 160, SPINES[0]]]) P.boards(c, 330 + (178 - w) / 2, y, w, 17, { colour, roll: r, wide: 17, across: true });
      }, { front: true }],
    ];
  }

  //: The things in it that move by themselves.
  function living(kit, me) {
    const { roll, cells } = kit;
    const { S, inside, lampOn } = me;
    function light(stage, pic, world) {
      //: Where the sun (or the moon) puts the window on the floor: it walks across the room through the day.
      const one = world.night > 0.6 ? world.moon : world.sun;
      const strong = clamp(world.sky.sun[2] * 1.2) * ease(0, 0.14, one.up);
      if (strong < 0.02) return;
      const side = clamp((kit.size[0] / 2 - one.x) / (kit.size[0] * 0.4), -1, 1);
      const long = 120 + (1 - clamp(one.up)) * 90;
      const x = GLASS[0] + 60 + side * 240 - kit.cam.x;
      const tint = world.night > 0.6 ? [0.3, 0.38, 0.56] : mix(world.light.key, [1, 0.92, 0.76], 0.4);
      stage.copy(pic.beam, [x - side * 60, 744, 460, long], { tone: [...tint, 0.5 * strong], add: 1, skew: side * 210 });
      stage.sprite(kit.sheet, cells.glow, x + 230 + side * 80, 800, 900, 420, 0, tint, 0.1 * strong, 1);
    }
    function fire(stage, t, dt) {
      const [x, y] = [FIRE[0] - kit.cam.x, FIRE[1] - 8];
      S.stir = Math.max(0, S.stir - dt * 0.12);
      const size = 1.15 + S.stir * 0.35;
      L.flame(kit, stage, x - 34, y + 2, size * 0.62);
      L.flame(kit, stage, x + 36, y + 2, size * 0.7);
      const b = L.flame(kit, stage, x, y, size);
      stage.sprite(kit.sheet, cells.glow, x, y - 40, 1100, 700, 0, [1, 0.46, 0.16], 0.07 * b * (1 + kit.world.dark), 1);
      for (let i = 0; i < 9; i += 1) stage.sprite(kit.sheet, cells.disc, x - 60 + i * 15, y + 6 - (i % 3) * 3, 12, 7, i, [1, 0.36 + 0.18 * Math.sin(t * 2 + i * 1.7), 0.1], 0.5 + 0.3 * Math.sin(t * 1.4 + i * 2.1), 0.8);
      if (S.sparks.length < 6 + S.stir * 12 && roll() < dt * (1.2 + S.stir * 6)) S.sparks.push({ x: roll.near(40), at: t, v: roll.of(40, 95), p: roll() * 9 });
      S.sparks = S.sparks.filter((one) => t - one.at < 1.8);
      for (const one of S.sparks) {
        const age = t - one.at;
        stage.sprite(kit.sheet, cells.glow, x + one.x + Math.sin(age * 5 + one.p) * 9, y - 20 - age * one.v, 7, 7, 0, [1, 0.62, 0.24], 1 - age / 1.8, 1);
      }
    }
    function candles(stage, t) {
      const on = lampOn();
      if (on < 0.02) return;
      for (const [x, y] of [[1645, 440], [1673, 450]]) {
        const f = 1 + 0.12 * Math.sin(t * 9 + x) + 0.06 * Math.sin(t * 23 + x);
        stage.sprite(kit.sheet, cells.glow, x - kit.cam.x, y, 110, 110, 0, [1, 0.62, 0.28], 0.4 * on * f, 1);
        stage.sprite(kit.sheet, cells.glow, x - kit.cam.x + Math.sin(t * 3 + x), y - 3, 9, 22 * f, 0, [1, 0.88, 0.6], on, 0.9);
      }
    }
    function fishes(stage, t) {
      const fed = S.fed && t - S.fed < 10 ? 1 : 0;
      for (let i = 0; i < 2; i += 1) {
        const a = t * (0.42 + i * 0.13 + fed * 0.5) + i * 2.6;
        const way = Math.cos(a) > 0 ? 1 : -1;
        stage.sprite(kit.sheet, cells.fish, 1366 - kit.cam.x + Math.sin(a) * 30, 640 + Math.sin(a * 1.7 + i) * (fed ? 6 : 15) - fed * 16 + i * 7, 21 * way * Math.max(0.4, Math.abs(Math.cos(a))), 15, 0, i ? [0.94, 0.86, 0.7] : [0.96, 0.5, 0.2], 0.95);
      }
      const up = (t * 0.32) % 1;
      stage.sprite(kit.sheet, cells.bubble, 1384 - kit.cam.x + Math.sin(t * 3) * 2, 672 - up * 62, 5, 5, 0, [1, 1, 1], 0.6);
    }
    function plant(stage, pic, t, dt) {
      const it = S.plant;
      it.wet = Math.max(0, it.wet - dt * 0.05);
      it.grown = clamp(it.grown + it.wet * dt * 0.008 + dt * 0.00006, 0.2, 1);
      const x = 500 - kit.cam.x;
      const sway = 2 + Math.sin(t * 0.3);
      stage.sprite(kit.sheet, cells.glow, x, 806, 200, 26, 0, [0.03, 0.02, 0.02], 0.6);
      const s = 0.55 + it.grown * 0.55;
      stage.layer(pic.young, [x - 240 * s, 720 - 330 * s, 480 * s, 412 * s], { sway: [sway * 1.6, 0.02, 0.7, 1], season: false });
      stage.layer(pic.plant, [x - 205, 806 - 351, 410, 351], { sway: [sway, 0.012, 0.6, 2], season: false });
      const n = Math.floor((it.grown - 0.45) * 14);
      for (let i = 0; i < n; i += 1) {
        const [fx, fy] = [x + Math.sin(i * 2.4) * 74, 560 - (i * 37) % 110];
        for (let q = 0; q < 5; q += 1) stage.sprite(kit.sheet, cells.petal, fx + Math.cos(q * 1.257) * 8, fy + Math.sin(q * 1.257) * 7, 11, 14, q * 1.257 + 1.57, inside.amb.map((v, c) => (v + inside.key[c]) * 1.2 * [1.2, 1.12, 0.96][c]), 1);
      }
    }
    return { light, fire, candles, fishes, plant };
  }

  function moving(kit, me) {
    const { cells } = kit;
    const { S, lampOn, day } = me;
    const { light, fire, candles, fishes, plant } = living(kit, me);
    return {
      frame(k, t, dt) {
        const { back: stage, world, cam, pictures: pic } = k;
        const at = (x) => x - cam.x;
        //: Outside, seen through the glass: it moves less than the room.
        const [gx, gy, gw, gh] = GLASS;
        const room = stage.light;
        if (at(gx) < k.size[0] && at(gx + gw) > 0) {
          stage.light = world.light;
          const lamps = stage.lamps;
          stage.lamps = [];
          stage.sky(world.sky, 640, !(k.n = ((k.n || 0) + 1) % 3) || k.run.quiet);
          S.stars(stage, world.stars);
          const one = world.night > 0.5 ? world.moon : world.sun;
          const x = at(gx) + (one.x / k.size[0]) * gw;
          const y = gy + 30 + (one.y / 640) * (gh - 120);
          if (one.up > -0.1) {
            if (world.night > 0.5) stage.copy(pic.moon, [x - 26, y - 26, 52, 52], { tone: [1, 1, 1, clamp(1 - world.cloud * 0.8)] });
            else stage.sprite(k.sheet, cells.glow, x, y, 200, 200, 0, [1, 0.9, 0.7], 0.7 * (1 - world.cloud * 0.7), 1);
          }
          stage.layer(pic.garden, [at(gx) - 380 - cam.x * -0.55, gy + gh - 410, 1500, 480], { fog: [0.1 + world.fog * 0.6, 0, 1], sway: [1.5 + world.gust * 4, 0.007, 1, 3], rim: 0.6 });
          S.fall(stage);
          stage.lamps = lamps;
        }
        stage.light = room;
        stage.layer(pic.wall, [at(0), 0, WIDE, FLOOR + 34], { season: false });
        S.robin.draw((q, one) => {
          const there = Math.min(1, q * 14, (1 - q) * 14);
          stage.layer(pic.robin, [at(one.x) + (one.way < 0 ? 44 : 0), gy + gh - 34 - Math.abs(Math.sin(t * 2.2)) ** 14 * 7 - (1 - there) * 60, 44 * one.way, 37], { alpha: there, season: false });
        });
        //: Rain on the panes: drops that gather and run.
        if (world.rain > 0.05) for (let i = 0; i < 46 * world.rain; i += 1) {
          const run = (t * (0.05 + (i % 7) * 0.012) + i * 0.37) % 1;
          stage.sprite(k.sheet, cells.bubble, at(gx + ((i * 97.3) % gw)), gy + (run ** 2.4 * 0.9 + 0.05 * (i % 3)) * gh, 5, 7 + run * 7, 0, world.lit([1, 1.05, 1.1]), 0.55);
        }
        for (const [cx, flip] of [[gx - 74, 1], [gx + gw + 74, -1]]) stage.layer(pic.curtain, [at(cx) - (flip < 0 ? -30 : 30), 128, 128 * flip, 540], { sway: [2.4 + world.gust * 2.2, 0.02, 0.6, 0.4], season: false });
        const now = new Date();
        const hour = [now.getHours() / 6 * Math.PI + now.getMinutes() / 360 * Math.PI, now.getMinutes() / 30 * Math.PI];
        hour.forEach((a, i) => stage.sprite(k.sheet, cells.disc, at(1390) + Math.sin(a) * (6 + i * 3), 190 - Math.cos(a) * (6 + i * 3), 3, 13 + i * 6, a, [0.16, 0.11, 0.09], 1));
        stage.layer(pic.bob, [at(1375), 228, 30, 100], { sway: [-Math.sin(t * 3.14) * 16, 0, 0, 1], season: false });
        stage.layer(pic.floor, [at(0), FLOOR, WIDE, 1000 - FLOOR], { season: false });
        light(stage, pic, world);
        fire(stage, t, dt);
        candles(stage, t);
        stage.sprite(k.sheet, cells.glow, at(1366), 812, 210, 26, 0, [0.03, 0.02, 0.02], 0.5);
        stage.layer(pic.table, [at(1280), 572, 172, 242], { season: false });
        fishes(stage, t);
        plant(stage, pic, t, dt);
        stage.sprite(k.sheet, cells.glow, at(2150), 836, 380, 40, 0, [0.03, 0.02, 0.02], 0.6);
        stage.layer(pic.lamp, [at(LAMP[0] - 60), LAMP[1] + 36, 120, 430], { own: lampOn() * 0.25, season: false });
        if (lampOn() > 0.02) {
          stage.sprite(k.sheet, cells.glow, at(LAMP[0]), LAMP[1] + 90, 520, 420, 0, [1, 0.74, 0.4], 0.32 * lampOn(), 1);
          stage.sprite(k.sheet, cells.glow, at(LAMP[0]), LAMP[1] + 84, 124, 104, 0, [1, 0.86, 0.6], 0.62 * lampOn(), 1);
        }
        stage.layer(pic.chair, [at(2010), 536, 276, 312], { season: false });
        const purr = S.purr && t - S.purr < 14 ? 0.025 * Math.sin(t * 9) : 0;
        const breath = 1 + Math.sin(t * 1.5) * 0.022 + purr;
        stage.sprite(k.sheet, cells.glow, at(2012), 884, 150, 24, 0, [0.02, 0.01, 0.01], 0.6);
        stage.layer(pic.cat, [at(1944), 884 - 78 * breath, 134, 78 * breath], { season: false });
        S.mouse.draw((q, one) => {
          const x = one.way > 0 ? 440 + q * 520 : 960 - q * 520;
          const stop = Math.sin(q * 25) > 0.2 ? 0 : 1;
          stage.layer(pic.mouse, [at(x) + (one.way < 0 ? 38 : 0), 752 - stop * Math.abs(Math.sin(t * 18)) * 2, 38 * one.way, 21], { season: false });
        });
        k.guest?.shadow(stage, { alpha: 0.5, lean: false });
      },
      fore(k, t) {
        const { front: stage, world, cam, pictures: pic, size, frontSheet: sheet } = k;
        const lit = day() * (1 - world.cloud * 0.6);
        S.motes.draw(stage, lit * 0.6, sheet);
        if (lampOn() > 0.3) {
          const a = t * 2.3;
          stage.sprite(sheet, cells.moth, LAMP[0] - cam.x + Math.cos(a) * 74 + Math.sin(t * 5) * 13, LAMP[1] + 74 + Math.sin(a * 1.3) * 40, 17 * (0.5 + 0.5 * Math.abs(Math.sin(t * 19))), 17, Math.sin(a), [1, 0.86, 0.64], lampOn());
        }
        stage.layer(pic.fore, [-169 - cam.x * 0.25, 640, 528, 450], { sway: [3, 0.01, 0.5, 0.8], dim: 0.55, season: false });
        stage.layer(pic.shelf, [size[0] - 420 - (cam.x - (WIDE - size[0]) / 2) * 0.3, 868, 700, 190], { dim: 0.5, season: false });
        const mug = size[0] - 420 + 151 - (cam.x - (WIDE - size[0]) / 2) * 0.3;
        L.smoke(k, stage, mug, 926, { n: 7, tall: 120, size: 26, alpha: 0.16, tint: [1.3, 1.25, 1.2], sheet });
      },
    };
  }

  screensaverPlaces.home = (kit) => {
    const me = state(kit);
    return { ...ways(kit, me), paint: () => painted(kit, me), ...moving(kit, me) };
  };
})();
