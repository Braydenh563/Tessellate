// screensaver-library-things.js: what the old library is furnished with. Every piece is painted from the front in the room's
// own timber and cloth, so a room is of one house; which of them are there, and where, is another evening each time.
(() => {
  const P = screensaverPaint;
  const { css, tone } = P;
  const BINDINGS = [[132, 62, 54], [66, 98, 104], [196, 150, 84], [86, 104, 74], [206, 190, 158], [104, 78, 112]];
  const BRASS = [196, 152, 86];

  //: What stands in the room, each painted from the front, and how tall it is in metres.
  const round = (ctx, x, y, w, h, r, colour) => { const g = ctx.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, css(tone(colour, 1.16))); g.addColorStop(1, css(tone(colour, 0.72))); P.shape(ctx, g, () => ctx.roundRect(x, y, w, h, r)); };
  const seat = (cloth, throwOn, buttons) => (ctx, roll) => {
    const seam = css(tone(cloth, 0.5), 0.8);
    for (const x of [46, 186]) P.shape(ctx, css([66, 42, 30]), () => { ctx.moveTo(x, 214); ctx.lineTo(x + 14, 214); ctx.lineTo(x + 10, 238); ctx.lineTo(x + 4, 238); });
    //: The back, with its wings; the hollow of it; then the seat, the arms, and what was left on them.
    const back = ctx.createLinearGradient(40, 0, 206, 60);
    back.addColorStop(0, css(tone(cloth, 1.12))); back.addColorStop(1, css(tone(cloth, 0.72)));
    P.shape(ctx, back, () => { ctx.moveTo(34, 130); ctx.bezierCurveTo(28, 80, 26, 40, 46, 30); ctx.bezierCurveTo(70, 6, 176, 6, 198, 30); ctx.bezierCurveTo(218, 40, 216, 80, 210, 130); ctx.lineTo(204, 190); ctx.lineTo(40, 190); });
    const hollow = ctx.createRadialGradient(116, 74, 10, 122, 90, 92);
    hollow.addColorStop(0, css(tone(cloth, 1.08))); hollow.addColorStop(1, css(tone(cloth, 0.62)));
    P.shape(ctx, hollow, () => { ctx.moveTo(56, 150); ctx.bezierCurveTo(50, 90, 48, 46, 72, 36); ctx.bezierCurveTo(100, 24, 146, 24, 172, 36); ctx.bezierCurveTo(196, 46, 194, 90, 188, 150); });
    if (buttons) for (const [x, y] of [[88, 58], [122, 54], [156, 58], [104, 86], [140, 86], [88, 114], [122, 112], [156, 114]]) {
      P.line(ctx, [[x, y], [x - 17, y + 28]], 1.2, seam); P.line(ctx, [[x, y], [x + 17, y + 28]], 1.2, seam);
      P.disc(ctx, x, y, 3.4, css(tone(cloth, 0.5))); P.disc(ctx, x - 0.8, y - 0.8, 1.4, css(tone(cloth, 1.3)));
    }
    round(ctx, 48, 134, 148, 50, 18, tone(cloth, 1.1));
    P.line(ctx, [[56, 172], [122, 177], [188, 172]], 1.6, seam);
    round(ctx, 42, 180, 160, 42, 8, tone(cloth, 0.84));
    for (let i = 0; i < 20; i += 1) P.disc(ctx, 50 + i * 7.6, 216, 1.5, css([206, 160, 92]));
    for (const x of [14, 184]) {
      round(ctx, x, 104, 46, 120, 20, tone(cloth, 0.96));
      const curl = ctx.createRadialGradient(x + 18, 118, 2, x + 23, 124, 25);
      curl.addColorStop(0, css(tone(cloth, 1.35))); curl.addColorStop(1, css(tone(cloth, 0.72)));
      P.disc(ctx, x + 23, 124, 22, curl);
      P.line(ctx, [[x + 23, 146], [x + 23, 216]], 1.4, seam);
    }
    ctx.save(); ctx.translate(126, 120); ctx.rotate(0.2);
    round(ctx, -31, -29, 62, 56, 14, throwOn);
    for (let i = -2; i < 3; i += 1) P.line(ctx, [[i * 12, -25], [i * 12, 23]], 2, css(tone(throwOn, 0.8), 0.8));
    ctx.restore();
    //: A blanket over one arm, with its fringe.
    if (roll() < 0.6) { round(ctx, 176, 100, 56, 78, 10, tone(throwOn, 0.94)); for (let i = 0; i < 9; i += 1) { P.line(ctx, [[180 + i * 6, 176], [179 + i * 6, 188]], 1.6, css(tone(throwOn, 0.8))); if (i % 3 === 0) P.line(ctx, [[178, 112 + i * 7], [230, 112 + i * 7]], 3, css(tone(cloth, 0.7), 0.55)); } }
  };
  //: A desk somebody has only just got up from: a green lamp, a book left open, a cup, letters in a heap.
  const desk = (timber) => (ctx, roll) => {
    for (const x of [22, 312]) { round(ctx, x, 122, 26, 112, 3, tone(timber, 0.8)); P.disc(ctx, x + 13, 232, 9, css(tone(timber, 0.7))); }
    round(ctx, 14, 112, 332, 34, 3, timber);
    for (const x of [50, 142, 234]) { ctx.strokeStyle = css(tone(timber, 0.55)); ctx.lineWidth = 1.6; ctx.strokeRect(x, 118, 78, 22); P.disc(ctx, x + 39, 129, 3.4, css([216, 168, 92])); }
    round(ctx, 4, 100, 352, 14, 4, tone(timber, 1.3));
    let y = 100;
    for (let i = 0; i < 4 + Math.floor(roll() * 3); i += 1) { const wide = roll.of(50, 72); y -= 11; round(ctx, 24 + roll.near(5), y, wide, 10, 2, roll.pick([[132, 62, 54], [66, 98, 104], [196, 150, 84], [86, 104, 74]])); }
    P.shape(ctx, css([244, 234, 210]), () => { ctx.moveTo(122, 98); ctx.quadraticCurveTo(144, 80, 166, 92); ctx.quadraticCurveTo(190, 80, 212, 98); });
    for (let i = 0; i < 4; i += 1) for (const s of [-1, 1]) P.line(ctx, [[166 + s * 6, 93 - i * 0.6 + i], [166 + s * (32 - i), 88 + i * 2.6]], 0.8, css([120, 104, 90], 0.7));
    P.line(ctx, [[166, 92], [166, 99]], 1.6, css([150, 120, 96]));
    round(ctx, 224, 82, 17, 18, 4, [226, 220, 206]); ctx.strokeStyle = css([210, 202, 188]); ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(242, 90, 5, -1.4, 1.4); ctx.stroke();
    P.shape(ctx, css([196, 150, 78]), () => ctx.ellipse(294, 98, 23, 5, 0, 0, P.TAU));
    P.line(ctx, [[294, 98], [294, 52]], 4, css([204, 160, 86]));
    const g = ctx.createLinearGradient(0, 30, 0, 56); g.addColorStop(0, "#4d9a72"); g.addColorStop(1, "#a9e0ae");
    P.shape(ctx, g, () => { ctx.moveTo(258, 56); ctx.quadraticCurveTo(262, 30, 294, 30); ctx.quadraticCurveTo(326, 30, 330, 56); });
    P.line(ctx, [[262, 57], [326, 57]], 3, "#fff3c8");
  };
  //: A ring of lights on a chain.
  const chandelier = (ctx) => {
    const brass = css([176, 132, 70]);
    P.line(ctx, [[130, 0], [130, 86]], 3, css([112, 84, 52]));
    for (const s of [-1, 1]) for (const x of [38, 104]) P.line(ctx, [[130, 40], [130 + s * x * 0.5, 92], [130 + s * x, 128]], 2.4, brass);
    ctx.strokeStyle = brass; ctx.lineWidth = 6; ctx.beginPath(); ctx.ellipse(130, 130, 108, 17, 0, 0, P.TAU); ctx.stroke();
    ctx.strokeStyle = css([232, 192, 118]); ctx.lineWidth = 1.6; ctx.beginPath(); ctx.ellipse(130, 128, 108, 17, 0, 0, Math.PI); ctx.stroke();
    for (let i = 0; i < 10; i += 1) {
      const a = (i + 0.5) / 10 * P.TAU;
      const [x, y] = [130 + Math.cos(a) * 108, 128 + Math.sin(a) * 17];
      round(ctx, x - 3, y - 21, 6, 20, 1, [246, 234, 208]);
      const g = ctx.createRadialGradient(x, y - 29, 0, x, y - 28, 11); g.addColorStop(0, "#fffbe8"); g.addColorStop(0.5, "rgba(255,206,120,0.9)"); g.addColorStop(1, "rgba(255,170,80,0)");
      ctx.fillStyle = g; ctx.fillRect(x - 12, y - 42, 24, 26);
    }
    P.disc(ctx, 130, 152, 7, brass);
  };
  const plant = (ctx, roll) => {
    const [n, tall, fat] = [Math.floor(roll.of(12, 20)), roll.of(0.75, 1.1), roll.of(0.6, 1.2)];
    for (let i = 0; i < n; i += 1) {
      const a = -Math.PI / 2 + roll.near(1.5);
      const long = roll.of(80, 150) * tall;
      const [x, y] = [100 + Math.cos(a) * long * 0.66, 190 + Math.sin(a) * long];
      P.line(ctx, [[100, 196], [100 + (x - 100) * 0.4, 190 + (y - 190) * 0.62], [x, y]], 2.4, css([70, 96, 58]));
      ctx.save(); ctx.translate(x, y); ctx.rotate(a);
      P.shape(ctx, css(tone([92, 138, 80], roll.of(0.7, 1.25))), () => ctx.ellipse(0, 0, roll.of(20, 34), roll.of(9, 15) * fat, 0, 0, P.TAU));
      ctx.restore();
    }
    const pot = roll.pick([[188, 108, 78], [92, 118, 132], [206, 196, 178]]);
    P.shape(ctx, css(pot), () => { ctx.moveTo(66, 188); ctx.lineTo(134, 188); ctx.lineTo(124, 238); ctx.lineTo(76, 238); });
    P.shape(ctx, css(tone(pot, 1.12)), () => ctx.roundRect(61, 180, 78, 14, 4));
  };
  const table = (timber) => (ctx, roll) => {
    P.line(ctx, [[80, 140], [80, 226]], 9, css(tone(timber, 0.8)));
    P.line(ctx, [[48, 236], [80, 220], [112, 236]], 8, css(tone(timber, 0.8)));
    P.shape(ctx, css(tone(timber, 1.1)), () => ctx.ellipse(80, 138, 62, 10, 0, 0, P.TAU));
    for (let i = 0; i < 3; i += 1) P.shape(ctx, css(roll.pick([[132, 62, 54], [66, 98, 104], [196, 150, 84]])), () => ctx.roundRect(88 - i * 2, 122 - i * 11, 42, 10, 2));
    P.line(ctx, [[54, 134], [54, 88]], 5, css([170, 128, 70]));
    const g = ctx.createLinearGradient(0, 40, 0, 92); g.addColorStop(0, "#ffe9b8"); g.addColorStop(1, "#ffc878");
    P.shape(ctx, g, () => { ctx.moveTo(38, 42); ctx.lineTo(70, 42); ctx.lineTo(88, 92); ctx.lineTo(20, 92); });
  };
  const globe = (timber) => (ctx, roll) => {
    for (const x of [40, 120]) P.line(ctx, [[80, 170], [x, 236]], 8, css(tone(timber, 0.76)));
    P.line(ctx, [[80, 160], [80, 214]], 9, css(tone(timber, 0.92)));
    const g = ctx.createRadialGradient(62, 70, 6, 80, 92, 66); g.addColorStop(0, "#bcd3cc"); g.addColorStop(1, "#4c7580");
    P.disc(ctx, 80, 92, 58, g);
    ctx.save(); ctx.beginPath(); ctx.arc(80, 92, 58, 0, P.TAU); ctx.clip();
    for (let i = 0; i < 8; i += 1) P.shape(ctx, css([206, 178, 118], 0.9), () => ctx.ellipse(roll.of(26, 134), roll.of(44, 140), roll.of(8, 24), roll.of(6, 16), roll() * 3, 0, P.TAU));
    ctx.restore();
    ctx.strokeStyle = css([190, 146, 80]); ctx.lineWidth = 6; ctx.beginPath(); ctx.arc(80, 92, 65, -1.2, 1.9); ctx.stroke();
  };
  const pile = (ctx, roll) => {
    let y = 118;
    for (let i = 0; i < 7; i += 1) {
      const [wide, thick] = [roll.of(84, 124), roll.of(11, 17)];
      y -= thick;
      round(ctx, 80 - wide / 2 + roll.near(9), y, wide, thick - 1, 3, tone(roll.pick([[132, 62, 54], [66, 98, 104], [196, 150, 84], [86, 104, 74], [206, 190, 158]]), roll.of(0.8, 1.15)));
    }
  };
  const clock = (timber) => (ctx) => {
    round(ctx, 20, 60, 80, 330, 4, tone(timber, 0.95));
    round(ctx, 10, 380, 100, 34, 4, tone(timber, 0.85));
    P.shape(ctx, css(tone(timber, 1.05)), () => { ctx.moveTo(8, 96); ctx.lineTo(8, 44); ctx.quadraticCurveTo(60, -12, 112, 44); ctx.lineTo(112, 96); });
    P.disc(ctx, 60, 58, 36, css([196, 152, 86]));
    P.disc(ctx, 60, 58, 31, css([246, 236, 212]));
    for (let i = 0; i < 12; i += 1) P.disc(ctx, 60 + Math.sin(i * P.TAU / 12) * 25, 58 - Math.cos(i * P.TAU / 12) * 25, i % 3 ? 1.4 : 2.6, css([70, 50, 40]));
    P.shape(ctx, css([44, 28, 22]), () => ctx.roundRect(36, 124, 48, 210, 6));
  };
  const cat = (fur) => (ctx) => {
    const dark = css(tone(fur, 0.72));
    P.shape(ctx, css(fur), () => ctx.ellipse(84, 66, 62, 32, 0, 0, P.TAU));
    P.line(ctx, [[142, 76], [122, 95], [70, 96], [48, 88]], 13, dark);
    P.disc(ctx, 40, 68, 23, css(tone(fur, 1.08)));
    for (const x of [24, 46]) P.shape(ctx, css(tone(fur, 0.9)), () => { ctx.moveTo(x - 6, 52); ctx.lineTo(x + 2, 36); ctx.lineTo(x + 11, 50); });
    for (const x of [30, 48]) P.line(ctx, [[x - 5, 68], [x, 71], [x + 5, 68]], 1.8, css([50, 38, 36]));
    P.disc(ctx, 39, 75, 2.2, css([206, 130, 120]));
    for (const x of [78, 96, 114]) P.line(ctx, [[x, 36], [x + 5, 50]], 5, css(tone(fur, 0.78), 0.8));
  };
  //: A row of books standing on a board, from `x` to `to`.
  function row(ctx, roll, x, to, foot, high) {
    while (x < to - 6) {
      const [thick, tall] = [Math.min(roll.of(7, 15), to - x), high * roll.of(0.7, 1)];
      round(ctx, x, foot - tall, thick - 0.8, tall, 1, tone(roll.pick(BINDINGS), roll.of(0.75, 1.15)));
      if (roll() < 0.6) P.line(ctx, [[x + 1.4, foot - tall * 0.78], [x + thick - 2.2, foot - tall * 0.78]], 1.4, css([226, 190, 120], 0.8));
      x += thick;
    }
  }
  //: Long enough to lie down on, buttoned, with a cushion at each end.
  const sofa = (cloth, throwOn, timber) => (ctx) => {
    const seam = css(tone(cloth, 0.5), 0.8);
    for (const x of [46, 398]) P.shape(ctx, css(tone(timber, 0.7)), () => { ctx.moveTo(x, 196); ctx.lineTo(x + 16, 196); ctx.lineTo(x + 11, 216); ctx.lineTo(x + 5, 216); });
    round(ctx, 34, 34, 392, 120, 20, tone(cloth, 0.86));
    for (let r = 0; r < 2; r += 1) for (let i = 0; i < 11 - r; i += 1) {
      const [x, y] = [62 + (i + r / 2) * 33.6, 72 + r * 28];
      for (const s of [-1, 1]) P.line(ctx, [[x, y], [x + s * 16.8, y + 28]], 1.2, seam);
      P.disc(ctx, x, y, 3.2, css(tone(cloth, 0.5))); P.disc(ctx, x - 0.8, y - 0.8, 1.3, css(tone(cloth, 1.3)));
    }
    round(ctx, 26, 20, 408, 32, 16, tone(cloth, 1.16));
    for (let i = 0; i < 3; i += 1) round(ctx, 58 + i * 116, 120, 113, 40, 12, tone(cloth, 1.08));
    round(ctx, 50, 154, 360, 46, 8, tone(cloth, 0.86));
    for (let i = 0; i < 44; i += 1) P.disc(ctx, 60 + i * 7.9, 194, 1.5, css([206, 160, 92]));
    for (const x of [8, 402]) {
      round(ctx, x, 66, 50, 138, 22, tone(cloth, 0.96));
      const curl = ctx.createRadialGradient(x + 20, 82, 2, x + 25, 88, 28);
      curl.addColorStop(0, css(tone(cloth, 1.36))); curl.addColorStop(1, css(tone(cloth, 0.7)));
      P.disc(ctx, x + 25, 90, 25, curl);
    }
    for (const [x, turn, by] of [[86, -0.22, 1], [372, 0.26, 0.86]]) { ctx.save(); ctx.translate(x, 104); ctx.rotate(turn); round(ctx, -28, -28, 56, 54, 13, tone(throwOn, by)); P.line(ctx, [[-22, 0], [22, 0]], 2, css(tone(throwOn, 0.72), 0.7)); P.line(ctx, [[0, -22], [0, 20]], 2, css(tone(throwOn, 0.72), 0.7)); ctx.restore(); }
  };
  //: The one somebody's grandfather made. It has not quite stopped.
  const rocker = (timber, cloth) => (ctx) => {
    const [wood, pale] = [css(tone(timber, 0.95)), css(tone(timber, 1.3))];
    for (const x of [52, 166]) { ctx.strokeStyle = css(tone(timber, 0.78)); ctx.lineWidth = 8; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(x - 20, 242); ctx.quadraticCurveTo(x, 256, x + 20, 242); ctx.stroke(); P.line(ctx, [[x, 166], [x, 246]], 8, wood); }
    P.line(ctx, [[52, 214], [166, 214]], 5, wood);
    for (const x of [46, 172]) P.line(ctx, [[x + (x < 100 ? 6 : -6), 166], [x, 26]], 9, wood);
    for (let i = 0; i < 7; i += 1) P.line(ctx, [[64 + i * 15, 150], [62 + i * 15.6, 52]], 3.6, pale);
    P.shape(ctx, css(tone(timber, 1.12)), () => { ctx.moveTo(38, 56); ctx.quadraticCurveTo(38, 20, 60, 22); ctx.quadraticCurveTo(109, 2, 158, 22); ctx.quadraticCurveTo(180, 20, 180, 56); ctx.quadraticCurveTo(109, 40, 38, 56); });
    round(ctx, 64, 84, 90, 62, 14, cloth);
    round(ctx, 40, 142, 138, 20, 10, tone(cloth, 1.12)); round(ctx, 38, 160, 142, 12, 4, tone(timber, 1.1));
    for (const x of [22, 156]) { round(ctx, x, 106, 40, 11, 5, tone(timber, 1.2)); P.line(ctx, [[x + 20, 116], [x + 20, 162]], 6, wood); }
  };
  //: An upright piano with its lid up, and the piece somebody is still learning.
  const piano = (timber) => (ctx, roll) => {
    round(ctx, 14, 26, 312, 248, 4, tone(timber, 0.86));
    round(ctx, 4, 14, 332, 16, 4, tone(timber, 1.25));
    for (const x of [30, 224]) { ctx.strokeStyle = css(tone(timber, 0.5)); ctx.lineWidth = 2; ctx.strokeRect(x, 46, 86, 74); ctx.strokeStyle = css(BRASS, 0.6); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.ellipse(x + 43, 83, 26, 22, 0, 0, P.TAU); ctx.moveTo(x + 17, 83); ctx.quadraticCurveTo(x + 43, 60, x + 69, 83); ctx.quadraticCurveTo(x + 43, 106, x + 17, 83); ctx.stroke(); }
    round(ctx, 120, 118, 100, 8, 2, tone(timber, 1.3));
    for (const s of [0, 1]) { P.shape(ctx, css([246, 238, 220]), () => ctx.rect(127 + s * 44, 58, 42, 60)); for (let i = 0; i < 4; i += 1) { for (let k = 0; k < 3; k += 1) P.line(ctx, [[131 + s * 44, 66 + i * 13 + k * 2.4], [165 + s * 44, 66 + i * 13 + k * 2.4]], 0.6, "rgba(70,56,50,0.7)"); for (let n = 0; n < 5; n += 1) P.disc(ctx, 134 + s * 44 + n * 7, 65 + i * 13 + roll.of(0, 6), 1.5, css([50, 40, 40])); } }
    round(ctx, 2, 150, 336, 12, 3, tone(timber, 1.15));
    P.shape(ctx, css([248, 243, 230]), () => ctx.rect(22, 134, 296, 17));
    for (let i = 0; i <= 42; i += 1) P.line(ctx, [[22 + i * 7.05, 134], [22 + i * 7.05, 151]], 0.7, "rgba(90,76,66,0.6)");
    for (let i = 0; i < 42; i += 1) if (![2, 6].includes(i % 7)) P.shape(ctx, css([38, 30, 32]), () => ctx.rect(27 + i * 7.05, 134, 4.2, 10));
    round(ctx, 10, 162, 320, 14, 3, tone(timber, 0.7));
    for (const x of [10, 304]) { round(ctx, x, 172, 26, 108, 4, tone(timber, 1.02)); round(ctx, x - 4, 276, 34, 14, 3, tone(timber, 0.8)); }
    ctx.strokeStyle = css(tone(timber, 0.55)); ctx.lineWidth = 2; ctx.strokeRect(54, 190, 232, 66);
    for (const x of [152, 170, 188]) round(ctx, x - 5, 272, 10, 8, 3, BRASS);
    //: On the lid: two candles, a pot of pencils and a metronome.
    P.shape(ctx, css(tone(timber, 1.4)), () => { ctx.moveTo(60, 14); ctx.lineTo(66, -14); ctx.lineTo(78, -14); ctx.lineTo(84, 14); });
    //: The stool, a little to one side, as it was left.
    P.shape(ctx, css(tone([124, 54, 52], 1)), () => ctx.ellipse(196, 226, 44, 11, 0, 0, P.TAU));
    P.shape(ctx, css(tone([124, 54, 52], 1.3)), () => ctx.ellipse(196, 222, 42, 9, 0, 0, P.TAU));
    P.line(ctx, [[196, 236], [196, 270]], 8, css(tone(timber, 0.9)));
    for (const x of [166, 196, 226]) P.line(ctx, [[196, 266], [x, 294]], 6, css(tone(timber, 0.8)));
  };
  const telescope = (timber) => (ctx) => {
    for (const x of [48, 112, 172]) P.line(ctx, [[112, 150], [x, 294]], 7, css(tone(timber, x === 112 ? 0.7 : 1.05)));
    P.line(ctx, [[82, 226], [140, 226]], 3, css(BRASS));
    P.line(ctx, [[112, 118], [112, 156]], 12, css(tone(BRASS, 0.9)));
    ctx.save(); ctx.translate(112, 112); ctx.rotate(-0.62);
    round(ctx, -92, -10, 60, 20, 4, tone(BRASS, 1.06)); round(ctx, -104, -7, 14, 14, 3, [58, 46, 44]);
    round(ctx, -36, -15, 128, 30, 4, tone(timber, 0.9)); round(ctx, 88, -18, 18, 36, 4, BRASS); for (const x of [-34, 20, 62]) round(ctx, x, -16, 7, 32, 2, BRASS);
    round(ctx, -30, -25, 62, 8, 3, BRASS);
    ctx.restore();
    P.disc(ctx, 112, 118, 9, css(tone(BRASS, 1.2)));
  };
  //: A game that is somebody's turn.
  const chess = (timber) => (ctx, roll) => {
    P.line(ctx, [[120, 92], [120, 176]], 16, css(tone(timber, 0.9))); round(ctx, 104, 120, 32, 22, 10, tone(timber, 1.05));
    for (const x of [62, 120, 178]) P.line(ctx, [[120, 170], [x, 196]], 9, css(tone(timber, 0.8)));
    round(ctx, 18, 84, 204, 12, 4, tone(timber, 0.95));
    P.shape(ctx, css(tone(timber, 1.25)), () => { ctx.moveTo(44, 56); ctx.lineTo(196, 56); ctx.lineTo(224, 86); ctx.lineTo(16, 86); });
    const at = (u, v) => [120 + (u - 0.5) * (128 + v * 38), 59 + v * 23];
    for (let r = 0; r < 8; r += 1) for (let c = 0; c < 8; c += 1) P.shape(ctx, css((r + c) % 2 ? [84, 58, 46] : [234, 216, 180]), () => [[c, r], [c + 1, r], [c + 1, r + 1], [c, r + 1]].forEach(([x, y]) => ctx.lineTo(...at(x / 8, y / 8))));
    for (let r = 0; r < 8; r += 1) for (let c = 0; c < 8; c += 1) {
      if (roll() > ([0.8, 0.6, 0.2, 0.16, 0.16, 0.2, 0.6, 0.8])[r]) continue;
      const [[x, y], tall, colour] = [at((c + 0.5) / 8, (r + 0.6) / 8), roll.of(11, r % 7 ? 14 : 24) * (0.8 + r * 0.035), r < 4 ? [66, 46, 42] : [246, 234, 208]];
      P.shape(ctx, css(colour), () => { ctx.moveTo(x - 4.4, y); ctx.lineTo(x - 1.6, y - tall * 0.7); ctx.lineTo(x + 1.6, y - tall * 0.7); ctx.lineTo(x + 4.4, y); });
      P.disc(ctx, x, y - tall * 0.8, 2.9, css(tone(colour, 1.1)));
    }
  };
  const gramophone = (timber) => (ctx) => {
    round(ctx, 26, 150, 118, 130, 4, tone(timber, 0.96)); round(ctx, 20, 142, 130, 12, 3, tone(timber, 1.25)); round(ctx, 22, 276, 126, 12, 3, tone(timber, 0.8));
    for (const x of [34, 88]) { ctx.strokeStyle = css(tone(timber, 0.55)); ctx.lineWidth = 2; ctx.strokeRect(x, 166, 48, 96); } for (const x of [78, 92]) P.disc(ctx, x, 214, 3, css(BRASS));
    round(ctx, 40, 116, 92, 28, 3, tone(timber, 1.1));
    P.shape(ctx, css([36, 30, 34]), () => ctx.ellipse(86, 114, 42, 7, 0, 0, P.TAU)); P.shape(ctx, css([176, 84, 60]), () => ctx.ellipse(86, 113, 13, 2.4, 0, 0, P.TAU));
    ctx.strokeStyle = css(tone(BRASS, 0.9)); ctx.lineWidth = 9; ctx.beginPath(); ctx.moveTo(130, 118); ctx.bezierCurveTo(156, 108, 140, 78, 112, 72); ctx.stroke();
    for (let i = 0; i < 10; i += 1) { const a = i / 10 * P.TAU; const p = (k, r) => [78 + Math.cos(a + k * P.TAU / 10) * r * 1.02, 56 + Math.sin(a + k * P.TAU / 10) * r * 0.92];
      P.shape(ctx, css(tone(BRASS, 0.82 + 0.4 * Math.abs(Math.cos(a - 0.7)))), () => { ctx.moveTo(84, 60); ctx.lineTo(...p(0, 50)); ctx.quadraticCurveTo(...p(0.5, 66), ...p(1, 50)); }); }
    const deep = ctx.createRadialGradient(84, 60, 2, 80, 58, 36); deep.addColorStop(0, "rgba(40,20,14,0.95)"); deep.addColorStop(1, "rgba(40,20,14,0)");
    P.disc(ctx, 80, 58, 38, deep);
  };
  const trolley = (timber) => (ctx, roll) => {
    for (const x of [24, 206]) { round(ctx, x, 24, 11, 176, 3, tone(timber, 1.05)); P.disc(ctx, x + 5, 206, 9, css([58, 50, 50])); P.disc(ctx, x + 5, 206, 3.4, css(BRASS)); }
    for (const y of [92, 180]) { row(ctx, roll, 38, roll.of(150, 204), y, 56); round(ctx, 20, y, 201, 9, 3, tone(timber, 1.2)); }
    round(ctx, 16, 20, 209, 9, 4, BRASS);
  };
  //: An atlas too big for any shelf, open at somewhere far away.
  const lectern = (timber) => (ctx, roll) => {
    P.line(ctx, [[85, 84], [85, 236]], 15, css(tone(timber, 0.95))); for (const y of [120, 206]) round(ctx, 72, y, 26, 11, 5, tone(timber, 1.2));
    round(ctx, 40, 232, 90, 12, 4, tone(timber, 0.85)); for (const x of [36, 114]) round(ctx, x, 242, 20, 9, 4, tone(timber, 0.7));
    P.shape(ctx, css(tone(timber, 1.12)), () => { ctx.moveTo(22, 34); ctx.lineTo(148, 34); ctx.lineTo(164, 90); ctx.lineTo(6, 90); });
    for (const s of [-1, 1]) {
      P.shape(ctx, css(s < 0 ? [244, 234, 208] : [234, 220, 190]), () => { ctx.moveTo(85, 30); ctx.quadraticCurveTo(85 + s * 32, 16, 85 + s * 60, 28); ctx.lineTo(85 + s * 70, 78); ctx.quadraticCurveTo(85 + s * 38, 66, 85, 80); });
      for (let i = 0; i < 4; i += 1) P.shape(ctx, css(roll.pick([[150, 178, 150], [214, 172, 112], [172, 196, 206]]), 0.95), () => ctx.ellipse(85 + s * roll.of(18, 52), roll.of(34, 62), roll.of(6, 14), roll.of(4, 9), roll() * 3, 0, P.TAU));
    }
    P.line(ctx, [[85, 30], [85, 80]], 1.6, css([150, 120, 96])); P.line(ctx, [[92, 28], [100, 78], [98, 104]], 3, css([164, 62, 54]));
  };
  //: The sky as they thought it was: rings in rings, and the world in the middle of them.
  const armillary = (timber) => (ctx) => {
    P.line(ctx, [[85, 156], [85, 226]], 10, css(tone(timber, 0.95))); round(ctx, 50, 224, 70, 14, 5, tone(timber, 0.85));
    P.line(ctx, [[30, 34], [140, 136]], 2.4, css(tone(BRASS, 0.8)));
    P.disc(ctx, 85, 85, 15, css([98, 140, 150])); P.disc(ctx, 81, 80, 6, css([206, 186, 126]));
    for (const [rx, ry, turn, wide, by] of [[70, 70, 0, 5, 1.05], [70, 20, 0.74, 7, 1.2], [58, 14, -0.24, 4, 0.85], [22, 66, 0.74, 4, 0.95], [48, 48, 0, 2.4, 0.8]]) { ctx.strokeStyle = css(tone(BRASS, by)); ctx.lineWidth = wide; ctx.beginPath(); ctx.ellipse(85, 85, rx, ry, turn, 0, P.TAU); ctx.stroke(); }
  };
  //: Nobody remembers who it is of. Somebody has given them a scarf.
  const bust = (timber, cloth) => (ctx) => {
    round(ctx, 34, 150, 62, 150, 3, [206, 198, 184]); round(ctx, 24, 138, 82, 15, 3, [226, 218, 204]); round(ctx, 22, 298, 86, 18, 3, [190, 182, 168]);
    for (let i = 0; i < 5; i += 1) P.line(ctx, [[43 + i * 11, 160], [43 + i * 11, 290]], 3, "rgba(120,108,100,0.35)");
    const plaster = ctx.createLinearGradient(20, 0, 110, 30); plaster.addColorStop(0, css([246, 240, 228])); plaster.addColorStop(1, css([176, 166, 156]));
    P.shape(ctx, plaster, () => { ctx.moveTo(50, 138); ctx.lineTo(46, 126); ctx.bezierCurveTo(14, 122, 12, 104, 20, 96); ctx.lineTo(48, 84); ctx.lineTo(82, 84); ctx.lineTo(110, 96); ctx.bezierCurveTo(118, 104, 116, 122, 84, 126); ctx.lineTo(80, 138); });
    P.shape(ctx, plaster, () => { ctx.rect(51, 66, 28, 26); ctx.ellipse(65, 46, 25, 32, 0, 0, P.TAU); });
    for (let i = 0; i < 13; i += 1) { const a = Math.PI * (0.94 + i / 12 * 1.12); P.disc(ctx, 65 + Math.cos(a) * 26, 38 + Math.sin(a) * 26, 8, css(tone([224, 216, 202], 0.86 + (i % 3) * 0.08))); }
    P.shape(ctx, "rgba(110,96,92,0.5)", () => { ctx.ellipse(55, 45, 5, 2.4, 0, 0, P.TAU); ctx.ellipse(75, 45, 5, 2.4, 0, 0, P.TAU); }); P.line(ctx, [[66, 44], [70, 56], [63, 58]], 2, "rgba(110,96,92,0.6)"); P.line(ctx, [[57, 66], [65, 68], [73, 66]], 2, "rgba(110,96,92,0.6)");
    round(ctx, 40, 78, 50, 15, 7, cloth); round(ctx, 74, 86, 15, 44, 5, tone(cloth, 0.9)); for (let i = 0; i < 4; i += 1) P.line(ctx, [[76 + i * 4, 129], [76 + i * 4, 136]], 1.6, css(tone(cloth, 0.8)));
  };
  const standing = (timber, cloth) => (ctx) => {
    P.line(ctx, [[65, 86], [65, 322]], 6, css(tone(BRASS, 0.86))); P.disc(ctx, 65, 206, 6, css(BRASS)); P.shape(ctx, css(tone(BRASS, 0.8)), () => ctx.ellipse(65, 326, 34, 8, 0, 0, P.TAU));
    const g = ctx.createLinearGradient(0, 10, 0, 92); g.addColorStop(0, "#ffe2a6"); g.addColorStop(1, "#ffd08a");
    P.shape(ctx, g, () => { ctx.moveTo(38, 12); ctx.quadraticCurveTo(34, 56, 6, 88); ctx.lineTo(124, 88); ctx.quadraticCurveTo(96, 56, 92, 12); });
    for (let i = 0; i < 7; i += 1) P.line(ctx, [[40 + i * 8.3, 13], [36 + i * 9.7, 52], [8 + i * 19, 87]], 1.2, "rgba(160,96,50,0.4)");
    P.line(ctx, [[7, 88], [123, 88]], 4, css(cloth)); for (let i = 0; i < 20; i += 1) P.line(ctx, [[9 + i * 6, 90], [9 + i * 6, 98]], 1.6, css(tone(cloth, 1.1)));
  };
  //: A palm that has been in the family longer than the chairs.
  const palm = (ctx, roll) => {
    P.line(ctx, [[120, 250], [117, 200], [122, 160]], 10, css([122, 96, 68]));
    for (let i = 0; i < 13; i += 1) {
      const s = i % 2 ? 1 : -1;
      const [out, up, drop] = [roll.of(50, 108) * s, roll.of(40, 140), roll.of(20, 90)];
      const [tip, bend] = [[120 + out, 160 - up + drop], [120 + out * 0.5, 160 - up * 1.15]];
      const green = tone([86, 134, 78], roll.of(0.66, 1.24));
      const at = (t) => [0, 1].map((k) => (1 - t) ** 2 * [120, 162][k] + 2 * t * (1 - t) * bend[k] + t * t * tip[k]);
      P.line(ctx, Array.from({ length: 12 }, (_, n) => at(n / 11)), 2.4, css(tone(green, 0.8)));
      for (let n = 3; n < 24; n += 1) { const [x, y] = at(n / 24); const long = 24 * Math.sin(n / 24 * Math.PI) ** 0.6; for (const d of [-1, 1]) P.line(ctx, [[x, y], [x + s * long * 0.55, y + d * long * 0.55 + long * 0.42]], 2.2, css(green)); }
    }
    round(ctx, 84, 244, 72, 66, 10, [104, 124, 138]); round(ctx, 78, 238, 84, 14, 5, [126, 146, 158]); for (let i = 0; i < 5; i += 1) P.disc(ctx, 94 + i * 13, 278, 4, css([214, 196, 150], 0.8));
  };
  const harp = (ctx) => {
    const gold = css(tone(BRASS, 1.12));
    round(ctx, 58, 296, 92, 26, 6, tone(BRASS, 0.8));
    for (let i = 0; i < 17; i += 1) { const u = i / 16; const x = 60 + u * 84; P.line(ctx, [[x, 48 + Math.sin(u * 5.2) * 14 + u * 14], [x, 290 - u * 178]], 1.1, i % 7 ? "rgba(240,226,196,0.85)" : "rgba(200,80,64,0.9)"); }
    P.line(ctx, [[52, 52], [56, 300]], 11, gold);
    ctx.strokeStyle = gold; ctx.lineWidth = 11; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(50, 46); ctx.bezierCurveTo(74, 14, 96, 84, 130, 62); ctx.quadraticCurveTo(152, 52, 156, 84); ctx.stroke();
    P.shape(ctx, css(tone(BRASS, 0.92)), () => { ctx.moveTo(150, 80); ctx.lineTo(166, 86); ctx.lineTo(116, 300); ctx.lineTo(72, 300); });
    P.disc(ctx, 50, 42, 13, gold); P.disc(ctx, 50, 42, 6, css(tone(BRASS, 0.7)));
  };
  //: The way up to the gallery: a winding stair in iron, its treads and its rail drawn from the back round to the front.
  const stair = (timber) => (ctx) => {
    const [mid, foot, metre, reach, steps] = [165, 708, 190, 138, 16];
    const at = (a, r, up) => [mid + Math.cos(a) * r, foot - up * metre + Math.sin(a) * r * 0.2];
    const parts = [];
    for (let i = 0; i < steps; i += 1) {
      const [a, up] = [2.2 + i / steps * P.TAU * 1.15, (i + 1) / steps * 2.76];
      const b = a + P.TAU * 1.15 / steps;
      parts.push([Math.sin((a + b) / 2), () => {
        const lit = 0.8 + 0.25 * Math.sin((a + b) / 2);
        P.shape(ctx, css(tone(timber, lit * 0.6)), () => [at(a, 8, up - 0.05), at(a, reach, up - 0.05), at(b, reach, up - 0.05), at(b, 8, up - 0.05)].forEach((p) => ctx.lineTo(...p)));
        P.shape(ctx, css(tone(timber, lit * 1.3)), () => [at(a, 8, up), at(a, reach, up), at(b, reach, up), at(b, 8, up)].forEach((p) => ctx.lineTo(...p)));
        for (const c of [a, (a + b) / 2]) P.line(ctx, [at(c, reach - 4, up), at(c, reach - 4, up + 0.88)], 2.6, css([58, 50, 52]));
        P.line(ctx, [at(a, reach - 4, up + 0.8), at((a + b) / 2, reach - 4, up + 0.88), at(b, reach - 4, up + 0.97)], 7, css(tone(timber, lit * 1.5)));
      }]);
    }
    parts.push([0, () => { P.line(ctx, [[mid, foot], [mid, foot - metre * 3.62]], 13, css([64, 56, 58])); P.line(ctx, [[mid - 3, foot], [mid - 3, foot - metre * 3.62]], 3, css([128, 116, 112])); P.disc(ctx, mid, foot - metre * 3.64, 11, css(BRASS)); }]);
    parts.sort((a, b) => a[0] - b[0]).forEach(([, draw]) => draw());
  };
  const dog = (fur) => (ctx) => {
    P.shape(ctx, css(fur), () => ctx.ellipse(126, 74, 72, 34, 0, 0, P.TAU));
    P.line(ctx, [[190, 84], [214, 96], [226, 92]], 12, css(tone(fur, 0.86)));
    P.shape(ctx, css(tone(fur, 0.86)), () => ctx.ellipse(166, 88, 32, 22, 0, 0, P.TAU));
    for (const y of [98, 104]) P.line(ctx, [[84, y - 4], [22, y]], 13, css(tone(fur, y > 100 ? 1.06 : 0.84)));
    P.shape(ctx, css(tone(fur, 1.08)), () => ctx.ellipse(58, 72, 33, 26, 0, 0, P.TAU)); round(ctx, 14, 72, 48, 25, 12, tone(fur, 1.16));
    P.disc(ctx, 18, 80, 6, css([44, 34, 34])); P.line(ctx, [[36, 64], [42, 67], [49, 65]], 2.4, css([50, 38, 36]));
    P.shape(ctx, css(tone(fur, 0.66)), () => ctx.ellipse(78, 74, 13, 26, -0.3, 0, P.TAU));
  };

  //: How wide and tall each picture is, and how tall the thing is in metres.
  const SIZES = {
    seat: [244, 240, 1.25], desk: [360, 242, 1.28], plant: [200, 240, 1.5], table: [160, 240, 0.98], globe: [160, 240, 1.1], pile: [160, 120, 0.5], clock: [120, 416, 2.1], cat: [160, 104, 0.3],
    sofa: [460, 220, 1.02], rocker: [220, 256, 1.2], piano: [340, 300, 1.4], telescope: [224, 300, 1.7], chess: [240, 200, 0.86], gramophone: [170, 290, 1.5], trolley: [240, 218, 1], lectern: [170, 252, 1.3],
    armillary: [170, 240, 1.3], bust: [130, 318, 1.75], standing: [130, 336, 1.75], palm: [240, 314, 2.1], harp: [190, 324, 1.7], stair: [330, 730, 3.84], dog: [240, 114, 0.44],
  };
  const CLOTHS = [[164, 78, 62], [92, 124, 108], [186, 138, 74], [98, 112, 150], [132, 92, 118], [150, 104, 76], [72, 98, 102], [176, 104, 96]];
  const THROWS = [[226, 190, 120], [214, 214, 200], [150, 178, 168], [204, 130, 104], [168, 132, 160]];
  const FURS = [[222, 158, 96], [128, 122, 122], [232, 222, 206], [92, 78, 72], [178, 128, 86]];
  const TIMBERS = [[122, 78, 50], [146, 98, 62], [96, 62, 48], [134, 74, 54]];
  const painters = ({ cloth, throwOn, fur, buttons, timber }) => ({
    seat: seat(cloth, throwOn, buttons), sofa: sofa(cloth, throwOn, timber), rocker: rocker(timber, throwOn), plant, palm, pile, harp, cat: cat(fur), dog: dog(fur), desk: desk(timber), table: table(timber), globe: globe(timber), clock: clock(timber),
    piano: piano(timber), telescope: telescope(timber), chess: chess(timber), gramophone: gramophone(timber), trolley: trolley(timber), lectern: lectern(timber), armillary: armillary(timber), bust: bust(timber, throwOn), standing: standing(timber, cloth), stair: stair(timber),
  });

  //: Who sits where by the fire, and on what: a room for two, for one, for a crowd, or for somebody's grandfather.
  const HEARTHS = [["seat", "seat"], ["seat", "rocker"], ["seat", null], ["rocker", "seat"], ["seat", "seat"], ["sofa", "rocker"]];
  const NEAR = ["desk", "piano", "sofa", "chess", "desk", "seat"];
  const ROUND = ["plant", "palm", "globe", "pile", "clock", "telescope", "gramophone", "trolley", "lectern", "armillary", "bust", "standing", "harp"];
  //: Another room every time: [what, how far across, how deep in, how far off the floor, which way round].
  function furnished(roll, wide, walk) {
    const flip = roll() < 0.5 ? 1 : -1;
    const edge = wide - walk - 0.45; // as far out as the columns let a thing stand
    const turned = () => (roll() < 0.5 ? 1 : -1);
    const [one, other] = roll.pick(HEARTHS);
    const chair = [one, (one === "sofa" ? 1.35 : 1.5) * flip, 9 + roll.near(0.3), 0, 1];
    const things = [chair];
    if (one !== "sofa") things.push(["table", (edge + 0.35) * flip, 9.4, 0, 1]);
    if (other) things.push([other, -1.5 * flip, 9.1 + roll.near(0.4), 0, -1]);
    //: One big thing near by, and what stands between it and the fire. No two alike but the chairs and the plants.
    const big = roll.pick(NEAR.filter((name) => name !== one || name === "seat"));
    const near = [big, -(edge - (big === "sofa" ? 0.3 : 0.15)) * flip, 5.4 + roll.near(0.3), 0, turned()];
    things.push(near);
    if (roll() < 0.62) things.push(["stair", (roll() < 0.5 ? 1 : -1) * (edge - 0.1), 10.7, 0, turned()]);
    const stock = ROUND.map((name) => [roll(), name]).sort((a, b) => a[0] - b[0]).map(([, name]) => name);
    const spots = [[1, 5.1], [1, 7], [-1, 7.3], [1, 4.3]].concat(things.some(([name]) => name === "stair") ? [] : [[-1, 10.6]]);
    spots.filter(() => roll() < 0.86).forEach(([side, z], i) => things.push([stock[i], side * flip * (edge + 0.2), z + roll.near(0.25), 0, stock[i] === "clock" ? 1 : turned()]));
    //: The cat is on the best seat there is, or on the piano, or on the rug; now and then the rug is the dog's.
    const seats = [chair, near].filter(([name]) => ["seat", "sofa", "piano"].includes(name));
    const best = seats.length && roll() < 0.55 ? roll.pick(seats) : null;
    if (best) things.push(["cat", best[1], best[2] - 0.05, { seat: 0.52, sofa: 0.46, piano: 1.32 }[best[0]], turned()]);
    if (!best || roll() < 0.4) things.push([best || roll() < 0.3 ? "dog" : "cat", roll.near(0.7), roll.of(6.6, 8.2), 0, turned()]);
    return things.sort((a, b) => b[2] - a[2]);
  }
  const looked = (roll) => ({ cloth: roll.pick(CLOTHS), throwOn: roll.pick(THROWS), fur: roll.pick(FURS), timber: roll.pick(TIMBERS), buttons: roll() < 0.6 });
  screensaverPaint.library = { SIZES, chandelier, furnished, looked, painters };
})();
