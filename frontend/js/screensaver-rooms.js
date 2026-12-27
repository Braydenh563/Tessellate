// screensaver-rooms.js: the rooms of Companion home, painted (L-general-5601). One long old house, its rooms open into each
// other between timber posts. Every room is a wall picture with what stands against it; what stands out on the floor is a
// picture of its own, so it can stand in front. Which rooms a house has, their papers and their colours are the seed's.
(() => {
  const P = screensaverPaint;
  const { css, tone } = P;
  const FLOOR = 720; // where the wall meets the floor
  //: Each room: how wide it is, its windows (left, top, wide, high), what it stands on, whether it has a window seat.
  const ROOMS = {
    living: { wide: 2000, floor: "wood", glass: [[560, 170, 470, 420]], seat: true },
    kitchen: { wide: 1800, floor: "stone", glass: [[600, 190, 330, 260]] },
    study: { wide: 1620, floor: "wood", glass: [[770, 160, 360, 270]] },
    bedroom: { wide: 1700, floor: "wood", glass: [[420, 170, 400, 400]] },
    sunroom: { wide: 1600, floor: "stone", glass: [[90, 112, 400, 540], [600, 112, 400, 540], [1110, 112, 400, 540]], bare: true },
    hall: { wide: 1340, floor: "stone", glass: [[176, 176, 128, 70]], bare: true },
  };
  const PAPERS = [[176, 158, 134], [150, 164, 148], [178, 150, 140], [146, 156, 170], [186, 172, 138], [164, 150, 164]];
  const SPINES = [[122, 58, 48], [66, 84, 96], [86, 102, 72], [168, 126, 74], [104, 78, 100], [186, 170, 140], [58, 66, 80], [146, 92, 60]];


  // --- the walls ----------------------------------------------------------------
  const PRINTS = {
    sprig(ctx, colour, w) {
      for (let y = 92; y < 530; y += 46) for (let x = (y / 46 % 2) * 26; x < w; x += 52) for (const a of [-0.7, 0, 0.7]) P.disc(ctx, x + Math.sin(a) * 6, y - Math.cos(a) * 6, 1.7, css(tone(colour, 0.8), 0.42), 5, a);
    },
    stripe(ctx, colour, w) {
      for (let x = 0; x < w; x += 48) { ctx.fillStyle = css(tone(colour, 0.88), 0.4); ctx.fillRect(x, 34, 22, 500); ctx.fillStyle = css(tone(colour, 1.16), 0.4); ctx.fillRect(x + 28, 34, 2, 500); }
    },
    trellis(ctx, colour, w) {
      for (let x = -500; x < w; x += 58) for (const k of [1, -1]) P.line(ctx, [[x + (k < 0 ? 500 : 0), 34], [x + (k < 0 ? 0 : 500), 534]], 1.3, css(tone(colour, 0.8), 0.32));
      for (let y = 63; y < 530; y += 58) for (let x = (Math.round(y / 58) % 2) * 29; x < w; x += 58) P.disc(ctx, x, y, 3, css(tone(colour, 1.22), 0.5));
    },
    plain() {},
  };
  //: Painted a part to a turn, like the sky's clouds: a wall's 504 ms at 4x stood in one frame (L-general-10150).
  function* wall(ctx, roll, w, name) {
    const colour = tone(roll.pick(PAPERS), roll.of(0.92, 1.06));
    ctx.fillStyle = css(colour);
    ctx.fillRect(0, 0, w, FLOOR);
    //: Plaster: soft patches, and a fine print a shade off the wall.
    for (let i = 0; i < w / 10; i += 1) {
      P.glow(ctx, roll() * w, roll() * FLOOR, roll.of(40, 190), tone(colour, roll() < 0.5 ? 1.09 : 0.88), 0.2);
      if (i % 40 === 39) yield P.raster(ctx);
    }
    PRINTS[name === "kitchen" || name === "sunroom" ? "plain" : roll.pick(["sprig", "stripe", "trellis", "plain"])](ctx, colour, w);
    yield P.raster(ctx);
    const wood = tone([134, 108, 84], roll.of(0.85, 1.15));
    P.boards(ctx, 0, 540, w, FLOOR - 540, { colour: wood, roll, wide: roll.pick([30, 44, 60]) });
    for (const [y, tall, shade] of [[532, 13, 1.2], [545, 4, 0.6], [FLOOR - 22, 22, 0.95]]) { ctx.fillStyle = css(tone(wood, shade)); ctx.fillRect(0, y, w, tall); }
    P.boards(ctx, 0, 0, w, 34, { colour: [112, 88, 68], roll, wide: 34, across: true });
    for (let x = 140; x < w - 80; x += 330) {
      P.boards(ctx, x, 0, 40, 74, { colour: [118, 92, 70], roll, wide: 13 });
      ctx.fillStyle = css([50, 38, 30], 0.35);
      ctx.fillRect(x + 40, 34, 14, 40);
    }
    yield P.raster(ctx);
    FITTED[name](ctx, roll, w);
    yield P.raster(ctx);
    for (const glass of ROOMS[name].glass) windowFrame(ctx, roll, glass, ROOMS[name]);
  }
  function windowFrame(ctx, roll, [x, y, w, h], { seat, bare }) {
    ctx.fillStyle = css([60, 46, 36], 0.4);
    ctx.fillRect(x - 20, y - 14, w + 46, h + 40);
    P.boards(ctx, x - 26, y - 26, w + 52, h + 46, { colour: [206, 192, 166], roll, wide: 26 });
    if (!bare) P.boards(ctx, x - 110, y - 44, w + 220, 9, { colour: [96, 74, 56], roll, wide: 9, across: true });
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
    const panes = w > 380 ? 3 : 2;
    for (let k = 1; k < panes; k += 1) bar(x + w * k / panes - 5, y, 10, h);
    if (h > 120) bar(x, y + h * 0.36, w, 9);
    if (!seat) return;
    P.boards(ctx, x - 40, 676, w + 80, FLOOR - 676, { colour: [146, 118, 90], roll, wide: 74 });
    P.boards(ctx, x - 48, 664, w + 96, 14, { colour: [176, 144, 110], roll, wide: 14, across: true });
    for (const [cx, turn] of [[x + 14, -0.24], [x + 74, 0.12], [x + w - 26, 0.3]]) cushion(ctx, roll, cx, 634, roll.pick([[158, 92, 72], [112, 126, 104], [186, 152, 96], [96, 112, 132]]), turn);
  }
  //: Framed pictures: `at` is where each hangs and how large it is.
  function pictures(ctx, roll, at) {
    for (const [x, y, w, h] of at) {
      const [sky, hill] = [roll.pick([[196, 176, 142], [166, 182, 186], [206, 170, 128], [150, 160, 182]]), roll.pick([[92, 104, 92], [112, 96, 78], [84, 92, 108]])];
      P.line(ctx, [[x + w * 0.3, y], [x + w / 2, y - 20], [x + w * 0.7, y]], 1.2, css([70, 56, 44], 0.8));
      ctx.fillStyle = css([44, 34, 28], 0.35);
      ctx.fillRect(x + 5, y + 7, w, h);
      P.boards(ctx, x, y, w, h, { colour: roll.pick([[104, 78, 54], [60, 52, 48], [168, 138, 88]]), roll, wide: 9 });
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
      P.disc(ctx, x + w * roll.of(0.3, 0.7), y + h * 0.3, Math.min(8, h * 0.08), css([240, 224, 186]));
      ctx.restore();
    }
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

  // --- what stands against them ---------------------------------------------------
  //: The grandfather clock: a hood with its face, a waist with a glass in it where the pendulum goes, a foot on the floor.
  function clockCase(ctx, roll, x) {
    const c = roll.pick([[104, 72, 50], [84, 56, 44], [128, 94, 62]]);
    ctx.fillStyle = css([40, 30, 26], 0.35);
    ctx.fillRect(x + 44, 262, 14, FLOOR - 262);
    P.boards(ctx, x - 42, 396, 84, 230, { colour: c, roll, wide: 28 });
    P.boards(ctx, x - 52, 612, 104, FLOOR - 612, { colour: tone(c, 0.95), roll, wide: 26 });
    P.boards(ctx, x - 58, 606, 116, 12, { colour: tone(c, 1.2), roll, wide: 12, across: true });
    P.boards(ctx, x - 58, FLOOR - 14, 116, 14, { colour: tone(c, 0.8), roll, wide: 14, across: true });
    P.boards(ctx, x - 50, 262, 100, 136, { colour: tone(c, 1.08), roll, wide: 25 });
    P.shape(ctx, css(tone(c, 0.86)), () => { ctx.moveTo(x - 60, 264); ctx.quadraticCurveTo(x - 30, 252, x, 226); ctx.quadraticCurveTo(x + 30, 252, x + 60, 264); });
    P.disc(ctx, x, 226, 6, css([212, 176, 108]));
    P.boards(ctx, x - 58, 390, 116, 10, { colour: tone(c, 1.25), roll, wide: 10, across: true });
    ctx.fillStyle = css([30, 22, 20]);
    ctx.fillRect(x - 32, 408, 64, 188);
    ctx.strokeStyle = css([190, 156, 98], 0.8);
    ctx.lineWidth = 2;
    ctx.strokeRect(x - 32, 408, 64, 188);
    P.disc(ctx, x, 328, 41, css([196, 164, 104]));
    P.disc(ctx, x, 328, 37, css([236, 228, 206]));
    for (let i = 0; i < 12; i += 1) { const a = i * Math.PI / 6; P.line(ctx, [[x + Math.sin(a) * (i % 3 ? 31 : 28), 328 - Math.cos(a) * (i % 3 ? 31 : 28)], [x + Math.sin(a) * 34, 328 - Math.cos(a) * 34]], i % 3 ? 1.6 : 2.6, css([70, 56, 46])); }
  }
  //: The chimney breast, its fire a place of its own above the floor: the back of it, the logs, and a stone kerb.
  function hearth(ctx, roll, [l, r], mid) {
    ctx.fillStyle = css([112, 104, 98]);
    ctx.fillRect(l, 60, r - l, FLOOR - 60);
    const base = roll.pick([[136, 128, 120], [150, 112, 92], [146, 132, 116]]);
    for (let y = 60; y < FLOOR;) {
      const tall = Math.min(FLOOR - y, roll.of(22, 38));
      for (let x = l + (roll() - 0.5) * 30; x < r;) {
        const wide = roll.of(38, 84);
        const colour = tone(base, roll.of(0.8, 1.12));
        const [a, b] = [Math.max(l, x) + 1.5, Math.min(r, x + wide) - 1.5];
        if (b > a + 3 && tall > 4) {
          P.shape(ctx, css(colour), () => ctx.roundRect(a, y + 1.5, b - a, tall - 3, 6));
          P.shape(ctx, css(tone(colour, 1.25), 0.5), () => ctx.roundRect(a + 2, y + 2.5, b - a - 4, 5, 3));
          for (let i = 0; i < 9; i += 1) P.disc(ctx, roll.of(a, b), roll.of(y + 3, y + tall - 3), roll.of(0.6, 2), css(tone(colour, roll.of(0.7, 1.3)), 0.6));
        }
        x += wide;
      }
      y += tall;
    }
    const mouth = (wide, top, foot) => () => { ctx.moveTo(mid - wide, foot); ctx.lineTo(mid - wide, top + 62); ctx.quadraticCurveTo(mid, top - 26, mid + wide, top + 62); ctx.lineTo(mid + wide, foot); };
    P.shape(ctx, css(tone(base, 0.62)), mouth(134, 496, FLOOR));
    P.shape(ctx, css([26, 20, 20]), mouth(118, 512, FLOOR - 14));
    //: The fire-back and the floor of it, further in than the wall.
    P.shape(ctx, css([44, 34, 32]), () => { ctx.moveTo(mid - 86, FLOOR - 42); ctx.lineTo(mid - 86, 590); ctx.quadraticCurveTo(mid, 530, mid + 86, 590); ctx.lineTo(mid + 86, FLOOR - 42); });
    P.shape(ctx, css([62, 50, 46]), () => { ctx.moveTo(mid - 118, FLOOR - 14); ctx.lineTo(mid - 86, FLOOR - 42); ctx.lineTo(mid + 86, FLOOR - 42); ctx.lineTo(mid + 118, FLOOR - 14); });
    P.boards(ctx, l - 28, 452, r - l + 56, 22, { colour: [122, 88, 62], roll, wide: 22, across: true });
    ctx.fillStyle = css([30, 24, 22], 0.4);
    ctx.fillRect(l, 474, r - l, 12);
    //: On the mantel: a jar of dried stems, a small ship, candles.
    P.stone(ctx, l + 40, 452, 34, 46, { roll, colour: [112, 134, 130], moss: 0 });
    for (let i = 0; i < 9; i += 1) P.line(ctx, [[l + 40 + roll.near(5), 408], [l + 40 + roll.near(26), 354 + roll() * 26]], 1.4, css([150, 126, 84]));
    const x = r - 75;
    P.shape(ctx, css([120, 82, 58]), () => { ctx.moveTo(x - 35, 438); ctx.lineTo(x + 37, 438); ctx.lineTo(x + 23, 452); ctx.lineTo(x - 23, 452); });
    P.line(ctx, [[x, 438], [x, 378]], 2, css([96, 72, 54]));
    P.shape(ctx, css([222, 210, 186]), () => { ctx.moveTo(x + 2, 382); ctx.quadraticCurveTo(x + 37, 404, x + 31, 430); ctx.lineTo(x + 2, 432); });
    P.shape(ctx, css([206, 192, 166]), () => { ctx.moveTo(x - 2, 390); ctx.quadraticCurveTo(x - 25, 410, x - 25, 430); ctx.lineTo(x - 2, 432); });
    for (const [cx, tall] of [[mid - 95, 32], [mid - 67, 22]]) P.boards(ctx, cx, 452 - tall, 10, tall, { colour: [232, 222, 198], roll, wide: 5 });
  }
  const HEARTH = { mid: 1475, foot: FLOOR - 30 };
  //: Before the flames: the ends of the logs and the bars of the basket that holds them.
  function grate(ctx, roll) {
    for (const [x, y, a] of [[78, 30, 0.1], [128, 28, -0.12], [104, 40, 0.03]]) {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(a);
      P.boards(ctx, -46, -8, 92, 15, { colour: [84, 58, 42], roll, wide: 6, across: true });
      P.disc(ctx, 46, -0.5, 5, css([170, 132, 92]), 7.5);
      ctx.restore();
    }
    for (const y of [26, 46]) P.line(ctx, [[20, y], [184, y]], 4, css([44, 40, 42]));
    for (let x = 22; x < 190; x += 20) P.line(ctx, [[x, 20], [x, 50]], 3, css([52, 47, 48]));
    for (const x of [22, 182]) { P.line(ctx, [[x, 8], [x, 60]], 5, css([44, 40, 42])); P.disc(ctx, x, 8, 5, css([80, 72, 70])); }
  }
  function kerb(ctx, roll) {
    P.boards(ctx, 0, 0, 330, 36, { colour: [118, 110, 104], roll, wide: 62 });
    ctx.fillStyle = css([190, 180, 168], 0.45);
    ctx.fillRect(0, 0, 330, 3);
    ctx.fillStyle = css([40, 34, 32], 0.5);
    ctx.fillRect(0, 29, 330, 7);
  }
  const jars = (ctx, roll, x, foot, n, gap = 40) => { for (let i = 0; i < n; i += 1) P.stone(ctx, x + i * gap, foot, roll.of(22, 30), roll.of(26, 42), { roll, colour: roll.pick([[176, 128, 92], [104, 132, 128], [188, 176, 156], [126, 106, 92]]), moss: 0 }); };
  function cupboards(ctx, roll, x, y, w, colour) {
    P.boards(ctx, x, y, w, FLOOR - y, { colour, roll, wide: 90 });
    for (let k = x + 8; k < x + w - 60; k += 96) {
      ctx.strokeStyle = css(tone(colour, 0.6), 0.8);
      ctx.lineWidth = 2.5;
      ctx.strokeRect(k, y + 16, 82, FLOOR - y - 42);
      P.disc(ctx, k + 72, y + 56, 4, css([206, 186, 140]));
    }
    ctx.fillStyle = css([40, 32, 28]);
    ctx.fillRect(x, FLOOR - 12, w, 12);
  }
  function range(ctx, roll, x) {
    ctx.fillStyle = css([96, 78, 68]);
    ctx.fillRect(x - 40, 34, 350, FLOOR - 34);
    for (let y = 36, k = 0; y < FLOOR; y += 24, k += 1) for (let b = x - 40 - (k % 2) * 27; b < x + 310; b += 54) { const from = Math.max(b, x - 40); ctx.fillStyle = css(tone([158, 112, 90], roll.of(0.82, 1.12))); ctx.fillRect(from + 1, y, Math.min(b + 52, x + 310) - from - 1, 21); }
    ctx.fillStyle = css([60, 46, 42]);
    ctx.fillRect(x - 10, 420, 290, FLOOR - 420);
    P.boards(ctx, x - 56, 396, 382, 22, { colour: [112, 82, 60], roll, wide: 22, across: true });
    P.boards(ctx, x, 540, 270, FLOOR - 540, { colour: [54, 54, 58], roll, wide: 90 });
    P.boards(ctx, x - 8, 530, 286, 13, { colour: [78, 78, 84], roll, wide: 13, across: true });
    for (const [a, b, w, h] of [[14, 562, 112, 118], [144, 562, 112, 52], [144, 628, 112, 52]]) { P.shape(ctx, css([38, 38, 42]), () => ctx.roundRect(x + a, b, w, h, 6)); P.line(ctx, [[x + a + 14, b + 12], [x + a + w - 14, b + 12]], 4, css([190, 170, 124])); }
    P.shape(ctx, css([250, 150, 60]), () => ctx.roundRect(x + 160, 580, 80, 24, 4));
    for (let k = 168; k < 240; k += 12) P.line(ctx, [[x + k, 578], [x + k, 606]], 3, css([38, 38, 42]));
    P.shape(ctx, css([96, 116, 122]), () => { ctx.moveTo(x + 40, 530); ctx.lineTo(x + 34, 494); ctx.quadraticCurveTo(x + 70, 470, x + 106, 494); ctx.lineTo(x + 100, 530); });
    P.line(ctx, [[x + 102, 520], [x + 124, 492]], 8, css([96, 116, 122]));
    ctx.beginPath(); ctx.arc(x + 70, 484, 26, Math.PI, 0); ctx.lineWidth = 4; ctx.strokeStyle = css([60, 54, 52]); ctx.stroke();
    P.shape(ctx, css([170, 96, 66]), () => ctx.roundRect(x + 160, 498, 84, 32, 5));
    //: The rail the pans hang from.
    P.line(ctx, [[x - 6, 232], [x + 276, 232]], 5, css([84, 74, 66]));
  }
  function dresser(ctx, roll, x) {
    const c = roll.pick([[122, 140, 136], [150, 122, 92], [176, 168, 148]]);
    P.boards(ctx, x, 190, 320, 350, { colour: tone(c, 0.7), roll, wide: 40 });
    for (const y of [290, 390]) {
      for (let k = 0; k < 5; k += 1) { const p = roll.pick([[222, 214, 196], [122, 146, 168], [196, 150, 118]]); P.disc(ctx, x + 40 + k * 60, y - 31, 27, css(p)); P.disc(ctx, x + 40 + k * 60, y - 31, 18, css(tone(p, 0.88))); }
      P.boards(ctx, x, y, 320, 9, { colour: c, roll, wide: 9, across: true });
    }
    jars(ctx, roll, x + 34, 538, 7, 42);
    P.boards(ctx, x - 8, 178, 336, 15, { colour: tone(c, 1.12), roll, wide: 15, across: true });
    P.boards(ctx, x - 10, 538, 340, 14, { colour: tone(c, 1.12), roll, wide: 14, across: true });
    cupboards(ctx, roll, x, 552, 320, c);
  }
  function bookcase(ctx, roll, x, wide) { shelf(ctx, roll, x, 150, wide, FLOOR - 150); }
  function desk(ctx, roll, x) {
    const c = [112, 78, 54];
    for (const dx of [0, 330]) {
      P.boards(ctx, x + dx, 590, 110, FLOOR - 590, { colour: c, roll, wide: 55 });
      for (let k = 0; k < 3; k += 1) { ctx.strokeStyle = css([60, 40, 30]); ctx.lineWidth = 2; ctx.strokeRect(x + dx + 10, 598 + k * 38, 90, 32); P.disc(ctx, x + dx + 55, 614 + k * 38, 3.6, css([206, 176, 116])); }
    }
    ctx.fillStyle = css([40, 28, 24], 0.55);
    ctx.fillRect(x + 110, 590, 220, FLOOR - 590);
    P.boards(ctx, x - 12, 574, 464, 17, { colour: tone(c, 1.25), roll, wide: 17, across: true });
    for (let k = 0; k < 4; k += 1) P.boards(ctx, x + 26 + k * 2, 566 - k * 8, 66 - k * 6, 8, { colour: roll.pick(SPINES), roll, wide: 8, across: true });
    P.shape(ctx, css([232, 224, 204]), () => { ctx.moveTo(x + 170, 573); ctx.lineTo(x + 184, 566); ctx.lineTo(x + 262, 566); ctx.lineTo(x + 268, 573); });
    //: The green lamp, and a globe.
    P.line(ctx, [[x + 330, 573], [x + 330, 520]], 5, css([190, 156, 92]));
    P.disc(ctx, x + 330, 572, 22, css([170, 136, 80]), 4);
    P.shape(ctx, css([70, 122, 92]), () => { ctx.moveTo(x + 296, 524); ctx.quadraticCurveTo(x + 330, 486, x + 364, 524); });
    P.line(ctx, [[x + 414, 573], [x + 414, 560]], 6, css([120, 88, 60]));
    P.disc(ctx, x + 414, 536, 26, css([112, 146, 160]));
    for (const [a, b, r] of [[-8, -6, 10], [9, 4, 8], [-3, 13, 6]]) P.disc(ctx, x + 414 + a, 536 + b, r, css([150, 160, 104]), r * 0.7, 0.5);
  }
  function wardrobe(ctx, roll, x) {
    const c = roll.pick([[132, 98, 70], [108, 122, 118], [96, 70, 54]]);
    P.boards(ctx, x, 190, 250, FLOOR - 190, { colour: c, roll, wide: 62 });
    P.boards(ctx, x - 12, 176, 274, 18, { colour: tone(c, 1.2), roll, wide: 18, across: true });
    for (const dx of [14, 131]) { ctx.strokeStyle = css(tone(c, 0.6)); ctx.lineWidth = 3; ctx.strokeRect(x + dx, 212, 104, 400); }
    for (const dx of [112, 138]) P.disc(ctx, x + dx, 420, 5, css([212, 184, 120]));
    ctx.strokeRect(x + 14, 630, 221, 60);
  }
  function bedside(ctx, roll, x) {
    P.boards(ctx, x - 48, 604, 96, FLOOR - 604, { colour: [124, 92, 66], roll, wide: 32 });
    P.boards(ctx, x - 54, 596, 108, 10, { colour: [150, 114, 82], roll, wide: 10, across: true });
    P.line(ctx, [[x, 596], [x, 548]], 6, css([186, 170, 140]));
    P.shape(ctx, css([232, 210, 176]), () => { ctx.moveTo(x - 20, 500); ctx.lineTo(x + 20, 500); ctx.lineTo(x + 36, 552); ctx.lineTo(x - 36, 552); });
    for (let k = 0; k < 2; k += 1) P.boards(ctx, x + 14, 588 - k * 8, 36, 8, { colour: SPINES[2 + k], roll, wide: 8, across: true });
  }
  function frontDoor(ctx, roll) {
    P.boards(ctx, 142, 150, 196, FLOOR - 150, { colour: [206, 192, 166], roll, wide: 24 });
    const c = roll.pick([[86, 116, 108], [146, 74, 58], [74, 92, 120]]);
    P.boards(ctx, 160, 262, 160, FLOOR - 262, { colour: c, roll, wide: 40 });
    for (const [x, y, w, h] of [[176, 282, 56, 170], [248, 282, 56, 170], [176, 480, 56, 200], [248, 480, 56, 200]]) { ctx.strokeStyle = css(tone(c, 0.65)); ctx.lineWidth = 3; ctx.strokeRect(x, y, w, h); }
    P.disc(ctx, 306, 466, 7, css([212, 180, 108]));
    P.boards(ctx, 214, 700, 60, 0.1, { colour: c, roll });
  }
  function coats(ctx, roll, x) {
    P.boards(ctx, x, 270, 250, 18, { colour: [124, 94, 68], roll, wide: 18, across: true });
    for (let k = 0; k < 4; k += 1) {
      const [cx, c, long] = [x + 34 + k * 62, roll.pick([[96, 112, 84], [150, 92, 66], [74, 88, 112], [176, 150, 96]]), roll.of(150, 250)];
      P.disc(ctx, cx, 282, 5, css([200, 170, 110]));
      if (roll() < 0.8) P.shape(ctx, css(c), () => { ctx.moveTo(cx - 7, 284); ctx.quadraticCurveTo(cx - 34, 310, cx - 27, 290 + long); ctx.lineTo(cx + 27, 288 + long); ctx.quadraticCurveTo(cx + 32, 310, cx + 7, 284); });
    }
    for (let k = 0; k < 3; k += 1) P.shape(ctx, css(roll.pick([[72, 92, 68], [96, 66, 52], [60, 62, 72]])), () => { const b = x + 24 + k * 74; ctx.roundRect(b, 650, 22, 66, 4); ctx.roundRect(b, 698, 42, 20, 7); ctx.roundRect(b + 26, 654, 20, 62, 4); });
  }
  function stairs(ctx, roll, x, w) {
    const n = 11;
    const [dx, dy] = [(w - x) / n, 560 / n];
    for (let k = 0; k < n; k += 1) {
      const y = FLOOR - (k + 1) * dy;
      P.boards(ctx, x + k * dx, y, w - x - k * dx, dy + 1, { colour: tone([150, 120, 92], 0.86 + (k % 2) * 0.05), roll, wide: 80 });
      P.boards(ctx, x + k * dx - 7, y - 3, dx + 14, 9, { colour: [176, 142, 108], roll, wide: 9, across: true });
      P.line(ctx, [[x + k * dx + 16, y], [x + k * dx + 16, y - 116]], 5, css([214, 202, 178]));
    }
    P.line(ctx, [[x + 10, FLOOR - 160], [w, FLOOR - 160 - (w - x - 10) * dy / dx]], 12, css([112, 78, 54]));
    P.boards(ctx, x - 6, FLOOR - 186, 20, 186, { colour: [112, 78, 54], roll, wide: 10 });
    P.disc(ctx, x + 4, FLOOR - 192, 14, css([128, 90, 62]));
  }
  const FITTED = {
    living(ctx, roll) {
      shelf(ctx, roll, 70, 160, 318, FLOOR - 160);
      pictures(ctx, roll, [[412, 330, 58, 74]]);
      clockCase(ctx, roll, 1172);
      hearth(ctx, roll, [1270, 1680], HEARTH.mid);
      pictures(ctx, roll, [[1406, 196, 140, 108], [1770, 214, 150, 104]]);
    },
    kitchen(ctx, roll) {
      for (let y = 470; y < 560; y += 30) for (let x = 440 + (y % 60 ? 15 : 0); x < 1080; x += 30) { ctx.fillStyle = css(tone([206, 204, 190], roll.of(0.9, 1.05))); ctx.fillRect(x + 1, y + 1, 28, 28); }
      dresser(ctx, roll, 80);
      cupboards(ctx, roll, 440, 572, 640, roll.pick([[122, 140, 136], [176, 160, 132], [142, 116, 92]]));
      P.boards(ctx, 430, 558, 660, 15, { colour: [172, 136, 98], roll, wide: 15, across: true });
      P.shape(ctx, css([226, 220, 206]), () => ctx.roundRect(690, 562, 150, 60, 6));
      ctx.beginPath(); ctx.moveTo(765, 558); ctx.lineTo(765, 510); ctx.arc(778, 510, 13, Math.PI, 0); ctx.lineWidth = 6; ctx.strokeStyle = css([196, 184, 160]); ctx.stroke();
      jars(ctx, roll, 470, 558, 4, 42);
      jars(ctx, roll, 980, 558, 2, 46);
      range(ctx, roll, 1170);
    },
    study(ctx, roll) {
      bookcase(ctx, roll, 70, 290);
      bookcase(ctx, roll, 368, 290);
      desk(ctx, roll, 730);
      pictures(ctx, roll, [[1270, 190, 230, 160], [1300, 390, 90, 110], [1420, 392, 74, 94]]);
    },
    bedroom(ctx, roll) {
      wardrobe(ctx, roll, 80);
      pictures(ctx, roll, [[1090, 210, 190, 130], [1330, 236, 84, 104]]);
      bedside(ctx, roll, 1610);
    },
    sunroom(ctx, roll, w) {
      P.boards(ctx, 0, 92, w, FLOOR - 92, { colour: [190, 182, 160], roll, wide: 50 });
      ctx.fillStyle = css([120, 104, 84], 0.6);
      ctx.fillRect(0, FLOOR - 16, w, 16);
    },
    hall(ctx, roll, w) {
      frontDoor(ctx, roll);
      coats(ctx, roll, 500);
      pictures(ctx, roll, [[560, 130, 130, 96]]);
      //: A lamp on the wall by the door.
      P.boards(ctx, 412, 292, 16, 40, { colour: [92, 72, 54], roll, wide: 8 });
      P.line(ctx, [[420, 300], [420, 268]], 4, css([190, 156, 92]));
      P.shape(ctx, css([238, 214, 172]), () => { ctx.moveTo(404, 232); ctx.lineTo(436, 232); ctx.lineTo(448, 278); ctx.lineTo(392, 278); });
      stairs(ctx, roll, 830, w);
    },
  };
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

  // --- the floors, and what stands out on them ----------------------------------------
  //: Boards or flags laid along the house, narrow at the wall and wide at the front, so they pass by as one floor.
  const rows = (h) => { const n = 11; return Array.from({ length: n }, (_, k) => [h * (k / n) ** 1.45, h * ((k + 1) / n) ** 1.45]); };
  const floor = (kind) => (ctx, roll, w, h) => {
    const wood = tone(roll.pick([[150, 112, 80], [128, 92, 68], [168, 132, 96]]), roll.of(0.92, 1.06));
    const stone = roll.pick([[146, 138, 126], [158, 122, 100], [128, 130, 132]]);
    ctx.fillStyle = css(tone(kind === "wood" ? wood : stone, 0.5));
    ctx.fillRect(0, 0, w, h);
    for (const [a, b] of rows(h)) {
      const deep = b - a;
      for (let x = -roll.of(0, 160); x < w;) {
        const long = kind === "wood" ? roll.of(220, 620) : deep * roll.of(2.6, 4.4) + 22;
        const colour = tone(kind === "wood" ? wood : stone, roll.of(0.82, 1.14));
        if (kind === "wood") {
          ctx.fillStyle = css(colour);
          ctx.fillRect(x, a, long - 1.6, deep - 1.2);
          for (let i = 0; i < 9; i += 1) { const [gx, gy] = [x + roll() * long, a + roll() * deep]; P.line(ctx, [[gx, gy], [Math.min(x + long, gx + roll.of(30, 200)), gy + roll.near(1)]], roll.of(0.5, 1.6), css(tone(colour, roll.of(0.68, 1.2)), 0.4)); }
        } else {
          P.shape(ctx, css(colour), () => ctx.roundRect(x + 1, a + 0.8, long - 3, deep - 2, 4));
          for (let i = 0; i < 12; i += 1) P.disc(ctx, x + roll() * long, a + roll() * deep, roll.of(1, 5), css(tone(colour, roll.of(0.8, 1.2)), 0.3), roll.of(0.6, 2));
        }
        x += long;
      }
    }
    const g = ctx.createLinearGradient(0, 0, 0, 40);
    g.addColorStop(0, "rgba(20,12,8,0.6)");
    g.addColorStop(1, "rgba(20,12,8,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, 40);
  };
  //: The post between two rooms, its braces up to the beam, and the board across the floor under it.
  function post(ctx, roll, w) {
    const c = [104, 78, 58];
    P.boards(ctx, 0, 30, w, 40, { colour: c, roll, wide: 20, across: true });
    for (const k of [-1, 1]) P.shape(ctx, css(tone(c, k < 0 ? 0.9 : 0.75)), () => { ctx.moveTo(w / 2 + k * 28, 236); ctx.quadraticCurveTo(w / 2 + k * 34, 130, w / 2 + k * 118, 68); ctx.lineTo(w / 2 + k * 84, 68); ctx.quadraticCurveTo(w / 2 + k * 30, 96, w / 2 + k * 26, 170); });
    P.boards(ctx, w / 2 - 31, 0, 62, FLOOR + 6, { colour: tone(c, 1.1), roll, wide: 21 });
    ctx.fillStyle = css([40, 28, 22], 0.35);
    ctx.fillRect(w / 2 + 20, 0, 11, FLOOR + 6);
    P.boards(ctx, w / 2 - 38, FLOOR - 26, 76, 32, { colour: tone(c, 0.9), roll, wide: 32, across: true });
  }
  const board = (ctx, roll, w, h) => P.boards(ctx, 0, 0, w, h, { colour: [104, 78, 58], roll, wide: 26 });
  const rug = (ctx, roll, w, h) => weave(ctx, roll, w / 2, h / 2, w / 2 - 12, h / 2 - 6);
  function weave(ctx, roll, x, y, rx, ry) {
    const [one, two, pale] = roll.pick([[[132, 58, 50], [78, 88, 100], [206, 178, 136]], [[74, 96, 112], [158, 104, 70], [214, 200, 170]], [[104, 116, 82], [150, 84, 62], [220, 200, 156]]]);
    const rings = [one, pale, two, pale, tone(one, 1.1), tone(pale, 0.86), tone(two, 0.8)];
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
    const g = ctx.createLinearGradient(186, 0, 294, 0); // about the stems
    g.addColorStop(0, css([196, 118, 82]));
    g.addColorStop(1, css([108, 60, 44]));
    P.shape(ctx, g, () => { ctx.moveTo(188, 322); ctx.lineTo(292, 322); ctx.lineTo(276, 410); ctx.lineTo(204, 410); });
    P.shape(ctx, css([188, 112, 78]), () => ctx.rect(183, 314, 114, 17));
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

  function kitchenTable(ctx, roll) {
    for (const x of [22, 330]) P.boards(ctx, x, 92, 16, 122, { colour: [120, 90, 64], roll, wide: 8 });
    for (const x of [62, 292]) P.boards(ctx, x, 92, 12, 106, { colour: [92, 68, 50], roll, wide: 6 });
    P.boards(ctx, 22, 92, 324, 22, { colour: [132, 100, 72], roll, wide: 22, across: true });
    P.boards(ctx, 0, 76, 368, 17, { colour: [172, 134, 96], roll, wide: 17, across: true });
    P.disc(ctx, 96, 62, 40, css([196, 142, 84]), 16);
    for (const x of [78, 96, 114]) P.line(ctx, [[x - 5, 50], [x + 5, 58]], 2.4, css([232, 196, 140]));
    P.shape(ctx, css([150, 170, 176]), () => { ctx.moveTo(196, 48); ctx.lineTo(278, 48); ctx.quadraticCurveTo(268, 76, 237, 76); ctx.quadraticCurveTo(206, 76, 196, 48); });
    for (const [x, y, c] of [[212, 42, [196, 84, 62]], [236, 36, [212, 164, 76]], [260, 42, [140, 164, 84]], [226, 46, [206, 110, 66]], [248, 47, [196, 84, 62]]]) P.disc(ctx, x, y, 12, css(c));
    P.shape(ctx, css([206, 196, 176]), () => ctx.roundRect(306, 50, 24, 26, 4));
  }
  function bed(ctx, roll) {
    const [c, quilt] = [[118, 86, 62], roll.pick([[[158, 92, 72], [112, 126, 104], [206, 188, 152]], [[96, 112, 140], [206, 200, 186], [150, 130, 150]], [[176, 138, 84], [122, 90, 76], [214, 200, 168]]])];
    P.boards(ctx, 574, 0, 26, 300, { colour: c, roll, wide: 13 });
    P.boards(ctx, 0, 110, 22, 190, { colour: c, roll, wide: 11 });
    P.boards(ctx, 10, 206, 580, 44, { colour: tone(c, 0.9), roll, wide: 22, across: true });
    P.shape(ctx, css([226, 218, 200]), () => ctx.roundRect(24, 150, 552, 62, 12));
    P.shape(ctx, css([238, 232, 216]), () => ctx.roundRect(446, 98, 122, 62, 26));
    P.shape(ctx, css([220, 212, 196]), () => ctx.roundRect(424, 118, 110, 48, 22));
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(18, 146); ctx.quadraticCurveTo(200, 116, 404, 140); ctx.lineTo(414, 226); ctx.quadraticCurveTo(210, 246, 14, 232);
    ctx.clip();
    for (let y = 112; y < 250; y += 30) for (let x = 10; x < 420; x += 34) {
      const p = roll.pick(quilt);
      ctx.fillStyle = css(tone(p, y > 170 ? 0.8 : 1.05));
      ctx.fillRect(x, y, 33, 29);
      P.disc(ctx, x + 17, y + 15, 6, css(tone(p, 1.25), 0.5));
    }
    ctx.restore();
  }
  function wicker(ctx, roll) {
    const c = [186, 150, 102];
    for (const x of [44, 206]) P.boards(ctx, x, 236, 11, 66, { colour: tone(c, 0.7), roll, wide: 6 });
    P.shape(ctx, css(tone(c, 0.8)), () => { ctx.moveTo(34, 238); ctx.bezierCurveTo(4, 120, 30, 6, 130, 6); ctx.bezierCurveTo(230, 6, 256, 120, 226, 238); });
    ctx.save();
    ctx.clip();
    for (let y = 8; y < 240; y += 9) for (let x = (y % 2) * 8; x < 260; x += 16) P.line(ctx, [[x, y], [x + 9, y + 5]], 3.4, css(tone(c, roll.of(0.85, 1.25))));
    ctx.restore();
    P.shape(ctx, css([112, 134, 112]), () => ctx.roundRect(48, 176, 164, 38, 16));
    P.shape(ctx, css(c), () => ctx.roundRect(28, 206, 204, 38, 14));
    for (let x = 34; x < 226; x += 12) P.line(ctx, [[x, 212], [x + 7, 240]], 3, css(tone(c, 0.76)));
  }
  //: What hangs: each from the middle of its top.
  const HUNG = {
    bob: [30, 172, (c) => { P.line(c, [[15, 0], [15, 150]], 3, css([188, 156, 98])); P.disc(c, 15, 154, 14, css([212, 176, 108])); P.disc(c, 11, 150, 5, css([246, 226, 176])); }],
    pan0: [56, 104, (c) => { P.line(c, [[28, 0], [28, 54]], 6, css([72, 62, 58])); P.disc(c, 28, 76, 27, css([176, 104, 70])); P.disc(c, 28, 76, 20, css([206, 136, 94])); }],
    pan1: [44, 88, (c) => { P.line(c, [[22, 0], [22, 46]], 5, css([72, 62, 58])); P.disc(c, 22, 66, 21, css([92, 92, 98])); P.disc(c, 22, 66, 15, css([120, 122, 128])); }],
    pendant: [120, 330, (c) => { P.line(c, [[60, 0], [60, 270]], 2.4, css([52, 44, 40])); P.shape(c, css([178, 96, 66]), () => { c.moveTo(48, 262); c.lineTo(72, 262); c.quadraticCurveTo(108, 284, 116, 316); c.lineTo(4, 316); c.quadraticCurveTo(12, 284, 48, 262); }); P.disc(c, 60, 316, 17, css([252, 232, 184]), 11); }],
    basket: [220, 330, (c, r) => { for (const k of [-44, 0, 44]) P.line(c, [[110, 0], [110 + k, 196]], 1.6, css([110, 96, 78])); P.shape(c, css([150, 112, 78]), () => { c.moveTo(60, 194); c.lineTo(160, 194); c.quadraticCurveTo(150, 246, 110, 248); c.quadraticCurveTo(70, 246, 60, 194); }); P.leaves(c, 110, 190, 58, { colour: [92, 128, 74], roll: r, dab: 5, many: 0.8 }); for (let i = 0; i < 13; i += 1) { const x = 52 + i * 9.6; const l = r.of(40, 118); for (let y = 0; y < l; y += 9) P.disc(c, x + Math.sin(y * 0.08 + i) * 4, 206 + y, 4.6, css(tone([92, 132, 78], r.of(0.8, 1.25))), 6, y); } }],
    birds: [260, 250, (c, r) => { P.line(c, [[130, 0], [130, 54]], 1.4, css([90, 74, 60])); P.line(c, [[30, 60], [130, 52], [230, 60]], 4, css([150, 116, 82])); for (const [x, y] of [[34, 150], [84, 210], [132, 128], [182, 196], [226, 140]]) { P.line(c, [[x, 56], [x, y]], 1, css([120, 104, 88])); const p = css(r.pick([[214, 120, 92], [226, 196, 128], [128, 156, 176], [206, 200, 186]])); P.shape(c, p, () => { c.moveTo(x - 22, y + 8); c.lineTo(x, y); c.lineTo(x + 24, y + 4); c.lineTo(x + 4, y + 16); }); P.shape(c, p, () => { c.moveTo(x - 4, y + 4); c.lineTo(x - 14, y - 14); c.lineTo(x + 10, y + 5); }); } }],
  };
  //: Nearer than the companion, past them as the view goes by: a low table, the back of a chair, a chest, leaves.
  const NEAR = {
    lowtable: [620, 190, (c, r) => { P.boards(c, 0, 92, 620, 26, { colour: [138, 104, 74], roll: r, wide: 26, across: true }); for (const x of [26, 564]) P.boards(c, x, 118, 30, 72, { colour: [104, 78, 58], roll: r, wide: 15 }); P.shape(c, css([206, 196, 176]), () => c.roundRect(130, 34, 62, 58, 10)); c.beginPath(); c.arc(196, 60, 15, -1.3, 1.3); c.lineWidth = 7; c.strokeStyle = css([190, 180, 160]); c.stroke(); P.disc(c, 161, 36, 29, css([84, 54, 38]), 5); for (const [y, w] of [[76, 178], [58, 150], [42, 160]]) P.boards(c, 330 + (178 - w) / 2, y, w, 17, { colour: r.pick(SPINES), roll: r, wide: 17, across: true }); }],
    chairback: [230, 260, (c, r) => { const k = [120, 88, 62]; c.beginPath(); c.moveTo(24, 260); c.bezierCurveTo(4, 60, 50, 12, 115, 12); c.bezierCurveTo(180, 12, 226, 60, 206, 260); c.lineWidth = 17; c.strokeStyle = css(k); c.stroke(); for (let i = 0; i < 6; i += 1) P.line(c, [[52 + i * 25, 260], [60 + i * 22, 30 + Math.abs(i - 2.5) * 7]], 8, css(tone(k, r.of(0.8, 1.05)))); }],
    chest: [520, 170, (c, r) => { P.boards(c, 0, 54, 520, 116, { colour: [116, 86, 62], roll: r, wide: 38, across: true }); P.boards(c, 0, 46, 520, 14, { colour: [150, 114, 82], roll: r, wide: 14, across: true }); for (let i = 0; i < 3; i += 1) P.shape(c, css(r.pick([[158, 92, 72], [112, 126, 104], [206, 188, 152], [96, 112, 140]])), () => c.roundRect(120 + i * 6, 30 - i * 14, 240 - i * 10, 18, 8)); }],
    fore: [480, 412, (c, r) => monstera(c, r, { stems: 15, pot: false, size: 1.05 })],
  };
  const curtain = (c, r, w) => {
    const colour = r.pick([[150, 92, 70], [104, 122, 108], [170, 140, 92], [104, 112, 140]]);
    for (let i = 0; i < 11; i += 1) {
      const g = c.createLinearGradient(i * 13, 0, i * 13 + 15, 0);
      for (const [at, k] of [[0, 0.62], [0.45, 1.16], [1, 0.6]]) g.addColorStop(at, css(tone(colour, k)));
      P.shape(c, g, () => { c.moveTo(i * 13, 0); c.lineTo(i * 13 + 14, 0); c.quadraticCurveTo(i * 12 + 20, 330, i * 13 + 16, 548 + r.near(3)); c.lineTo(i * 13, 548); });
    }
    void w;
  };
  //: The garden behind the house, in pieces that run on; its fence keeps its step from one to the next, turned over or not.
  const garden = (kind) => function* (ctx, roll, w, h) {
    const line = P.wave(roll, 0.002, 4);
    const top = (x) => h - 152 + P.inner(x, w) * line(x) * 24;
    P.wood(ctx, w, (x) => top(x) + 2, { colour: [84, 106, 84], roll, tall: 46, gap: 7 });
    yield P.raster(ctx);
    P.land(ctx, w, h, top, { colour: [104, 126, 78], roll, strokes: 2 });
    yield P.raster(ctx);
    for (let x = 7.5; x < w; x += 34) P.boards(ctx, x, h - 92, 9, 60, { colour: [150, 130, 104], roll, wide: 9 });
    for (const y of [h - 80, h - 56]) P.boards(ctx, 0, y, w, 7, { colour: [142, 122, 98], roll, wide: 7, across: true });
    yield P.raster(ctx);
    if (kind === 0) P.broadleaf(ctx, w * roll.of(0.4, 0.65), h - 40, 360, { roll, colour: [98, 124, 62] });
    if (kind === 1) for (const x of [0.3, 0.42, 0.74]) P.pine(ctx, w * x, h - 60, roll.of(190, 320), { roll });
    if (kind === 2) { P.boards(ctx, w * 0.5, h - 170, 150, 110, { colour: [150, 116, 86], roll, wide: 18 }); P.shape(ctx, css([112, 72, 60]), () => { ctx.moveTo(w * 0.5 - 16, h - 166); ctx.lineTo(w * 0.5 + 75, h - 232); ctx.lineTo(w * 0.5 + 166, h - 166); }); P.broadleaf(ctx, w * 0.28, h - 40, 250, { roll, colour: [112, 130, 66] }); }
    P.feather(ctx, w, h);
  };

  screensaverPaint.rooms = {
    FLOOR, ROOMS, HEARTH, HUNG, NEAR, CLOCK: 1172, GARDEN: 1520,
    wall: (name) => (ctx, roll, w) => wall(ctx, roll, w, name),
    floor, post, board, rug, curtain, garden, grate, kerb, chair, lampStand, table, kitchenTable, bed, wicker, monstera, cat, beam,
  };
})();
