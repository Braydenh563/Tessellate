// screensaver-land.js: what stands in open country (L-general-5602): trees, stones, a bench, a wall. The lake, the dusk
// hills and the forest are planted from it, each with its own list of what grows where.
(() => {
  const P = screensaverPaint;
  const { css, tone, box } = P;
  const list = (n, make) => Array.from({ length: n }, (_, i) => make(i));

  // --- what is painted ----------------------------------------------------------
  const oak = (colour, bark = [92, 78, 66]) => (ctx, roll, w, h) => P.broadleaf(ctx, w / 2, h - 8, h * 0.93, { roll, colour, bark, many: 0.9, lean: roll.near(0.04) });
  function pines(ctx, roll, w, h) {
    for (const [x, tall] of [[0.24, 0.72], [0.74, 0.8], [0.5, 0.97]]) P.pine(ctx, w * x + roll.near(16), h - 8, h * tall * roll.of(0.86, 1), { roll, colour: [54, 84, 66] });
  }
  const spruce = (ctx, roll, w, h) => P.pine(ctx, w / 2, h - 8, h * 0.95, { roll, colour: [48, 78, 64] });
  function birches(ctx, roll, w, h) {
    for (const x of [0.35, 0.64]) {
      const [at, tall] = [w * x + roll.near(14), h * roll.of(0.74, 0.92)];
      P.broadleaf(ctx, at, h - 8, tall, { roll, colour: [122, 142, 74], bark: [196, 192, 184], many: 0.55, lean: roll.near(0.06) });
      for (let i = 0; i < 12; i += 1) { const y = h - 14 - roll() * tall * 0.36; P.line(ctx, [[at - 4, y], [at + roll.of(-1, 4), y + 1]], 2, css([58, 52, 50], 0.8)); }
    }
  }
  //: Its long hair hangs almost to the ground on every side.
  function willow(ctx, roll, w, h) {
    const bark = [104, 88, 70];
    const [tx, ty] = P.limb(ctx, w / 2, h - 8, -Math.PI / 2 + roll.near(0.1), h * 0.4, h * 0.075, bark, roll, 0.2);
    const tips = list(7, (i) => P.limb(ctx, tx, ty + roll.of(0, 40), -Math.PI / 2 + (i - 3) * 0.42, h * roll.of(0.24, 0.36), h * 0.03, bark, roll, 0.3));
    for (const [x, y] of tips) P.leaves(ctx, x, y, h * 0.12, { colour: [128, 144, 74], roll, dab: h * 0.011, many: 0.6 });
    for (let i = 0; i < 230; i += 1) {
      const k = roll.of(-1, 1);
      const x = w / 2 + k * w * 0.43;
      const from = h * (0.12 + 0.2 * k * k) + roll.near(20);
      const long = h * roll.of(0.24, 0.5);
      const c = tone([134, 150, 80], roll.of(0.6, 1.25) * (k > 0.2 ? 0.8 : 1));
      P.line(ctx, [[x, from], [x + k * 14, from + long * 0.5], [x + k * 18 + roll.near(5), from + long]], 1.6, css(c, 0.85));
      for (let j = 0; j < 9; j += 1) { const u = (j + roll()) / 9; P.disc(ctx, x + k * 18 * Math.min(1, u * 1.6) + roll.near(3), from + long * u, 1.8, css(tone(c, roll.of(0.85, 1.2)), 0.9), 5.2, roll.near(0.5)); }
    }
  }
  function bush(ctx, roll, w, h) {
    for (const [x, r] of [[60, 38], [130, 52], [196, 34]]) P.leaves(ctx, x + roll.near(8), h - r * 0.7, r, { colour: [88, 112, 60], roll, dab: 3, many: 0.9 });
    const berry = roll.pick([[196, 74, 62], [232, 206, 140], [232, 222, 230]]);
    for (let i = 0; i < 60; i += 1) { const x = roll.of(30, 222); P.disc(ctx, x, h - roll.of(10, 82 - Math.abs(x - 130) * 0.4), 2, css(berry, 0.9)); }
    P.fade(ctx, w, h, 8);
  }
  function rocks(ctx, roll, w, h) {
    for (const [x, y, wide] of [[0.7, 10, 0.34], [0.36, 6, 0.5], [0.16, 2, 0.24], [0.84, 0, 0.18]]) P.stone(ctx, w * x, h - 8 - y, w * wide, w * wide * roll.of(0.42, 0.58), { roll, colour: tone([132, 130, 126], roll.of(0.85, 1.08)), moss: 0.45 });
    P.fade(ctx, w, h, 6);
  }
  //: One broad stone with a top that is flat enough to lie on.
  const slab = (ctx, roll, w, h) => { P.stone(ctx, w / 2, h - 6, w * 0.92, h * 0.86, { roll, colour: [140, 136, 128], moss: 0.8 }); P.fade(ctx, w, h, 5); };
  function log(ctx, roll) {
    P.boards(ctx, 6, 8, 166, 32, { colour: [112, 88, 66], roll, wide: 8, across: true });
    P.disc(ctx, 172, 24, 9, css([190, 158, 116]), 16);
    P.disc(ctx, 172, 24, 5, css([150, 116, 82]), 9);
    for (let i = 0; i < 50; i += 1) P.disc(ctx, roll.of(8, 150), 10 + roll() ** 2 * 14, roll.of(2, 6), css(tone([104, 126, 66], roll.of(0.7, 1.2)), 0.8), 3);
  }
  function ferns(ctx, roll, w, h) {
    for (let i = 0; i < 26; i += 1) {
      const x = roll.of(112, w - 112);
      const a = roll.near(1.1);
      const long = roll.of(46, h - 14);
      const c = tone([94, 126, 62], roll.of(0.6, 1.2));
      const at = (u) => [x + Math.sin(a) * long * u + a * 14 * u * u, h - 4 - Math.cos(a) * long * (u - 0.24 * u * u)];
      P.line(ctx, [at(0), at(0.35), at(0.7), at(1)], 1.5, css(tone(c, 0.7)));
      for (let k = 2; k < 17; k += 1) { const [px, py] = at(k / 17); const s = (1 - Math.abs(k / 17 - 0.35)) * 15; for (const side of [-1, 1]) P.line(ctx, [[px, py], [px + side * s * Math.cos(a) + 3 * Math.sin(a), py + side * s * Math.sin(a) + 3]], 2.4, css(tone(c, side < 0 ? 1.15 : 0.82))); }
    }
    P.fade(ctx, w, h, 8);
  }
  function wall(ctx, roll, w, h) {
    for (let row = 0; row < 4; row += 1) for (let x = 14; x < w - 20;) {
      const long = roll.of(24, 50);
      if (row < 3 || roll() < 0.86) P.stone(ctx, x + long / 2, h - 4 - row * 17, long + 5, 20, { roll, colour: tone([134, 130, 124], roll.of(0.78, 1.1)), moss: 0.5 });
      x += long;
    }
    P.fade(ctx, w, h, 8);
  }
  function fence(ctx, roll, w, h) {
    for (const y of [30, 52]) P.boards(ctx, 6, y, w - 12, 7, { colour: [142, 120, 94], roll, wide: 7, across: true });
    for (let x = 14; x < w - 8; x += 84) P.boards(ctx, x, 14 + roll.near(3), 11, h - 20, { colour: [120, 100, 80], roll, wide: 11 });
  }
  function bench(ctx, roll) {
    for (const x of [22, 150]) P.line(ctx, [[x, 74], [x, 36]], 9, css([84, 66, 52]));
    P.boards(ctx, 6, 30, 164, 10, { colour: [142, 110, 80], roll, wide: 5, across: true });
    P.boards(ctx, 6, 2, 164, 13, { colour: [134, 104, 76], roll, wide: 7, across: true });
    for (const x of [22, 150]) P.line(ctx, [[x, 34], [x, 4]], 6, css([84, 66, 52]));
  }
  function cairn(ctx, roll) {
    let y = 146;
    for (const wide of [104, 84, 70, 54, 40, 26]) { P.stone(ctx, 60 + roll.near(5), y, wide, wide * 0.32 + 8, { roll, colour: tone([138, 134, 128], roll.of(0.82, 1.1)), moss: 0.3 }); y -= wide * 0.26 + 6; }
  }
  function post(ctx, roll) {
    P.boards(ctx, 54, 16, 12, 146, { colour: [116, 94, 72], roll, wide: 12 });
    for (const [y, way] of [[26, 1], [56, -1]]) {
      const [a, b] = way > 0 ? [46, 118] : [74, 4];
      P.shape(ctx, css(tone([158, 128, 92], roll.of(0.9, 1.1))), () => { ctx.moveTo(a, y); ctx.lineTo(b - way * 14, y); ctx.lineTo(b, y + 11); ctx.lineTo(b - way * 14, y + 22); ctx.lineTo(a, y + 22); });
      P.line(ctx, [[Math.min(a, b) + 18, y + 11], [Math.max(a, b) - 22, y + 11]], 2, css([84, 62, 46], 0.7));
    }
  }
  function stump(ctx, roll) {
    P.shape(ctx, css([104, 84, 64]), () => { ctx.moveTo(8, 74); ctx.quadraticCurveTo(26, 60, 28, 22); ctx.lineTo(94, 22); ctx.quadraticCurveTo(96, 60, 116, 74); });
    for (let i = 0; i < 16; i += 1) { const x = roll.of(30, 92); P.line(ctx, [[x, 26], [x + (x - 61) * 0.3, 72]], roll.of(1, 3), css([66, 52, 42], 0.5)); }
    P.disc(ctx, 61, 22, 33, css([186, 154, 112]), 10);
    for (const r of [24, 16, 8]) { ctx.beginPath(); ctx.ellipse(61, 22, r, r * 0.3, 0, 0, 7); ctx.lineWidth = 1.2; ctx.strokeStyle = css([140, 106, 74], 0.8); ctx.stroke(); }
    for (let i = 0; i < 24; i += 1) P.disc(ctx, roll.of(12, 60), roll.of(50, 72), roll.of(2, 5), css(tone([104, 126, 66], roll.of(0.7, 1.2)), 0.8), 3);
  }
  screensaverPaint.deer = (ctx) => {
    const c = css([126, 92, 66]);
    P.disc(ctx, 40, 36, 20, c, 9.5, -0.04);
    P.line(ctx, [[56, 32], [66, 12]], 7.5, c);
    P.disc(ctx, 70, 9, 7.5, c, 4, 0.35);
    P.line(ctx, [[65, 6], [60, 1]], 2.6, c);
    for (const [x, b] of [[26, 24], [31, 32], [51, 50], [56, 58]]) P.line(ctx, [[x, 40], [b, 52], [b, 66]], 3, c);
    P.line(ctx, [[21, 32], [18, 37]], 4, css([224, 212, 196]));
    for (const [a, b] of [[62, -7], [72, -8]]) P.line(ctx, [[67, 4], [a, b + 4], [a + 3, b]], 1.4, css([108, 84, 62]));
  };
  //: Each: width, height, where its foot is in the picture, its painter, how many of it there are, and whether it stands
  //: behind the ground's crest (a tree) or on this side of it.
  const THINGS = {
    oak: [620, 600, 592, oak([98, 126, 62]), 2, true], pines: [420, 460, 450, pines, 2, true], spruce: [260, 560, 552, spruce, 2, true], birches: [560, 440, 432, birches, 2, true],
    willow: [560, 480, 472, willow, 1, true], bush: [260, 110, 104, bush, 2, false], rocks: [280, 120, 110, rocks, 2, false], slab: [190, 52, 46, slab, 1, false],
    log: [186, 46, 40, log, 1, false], ferns: [440, 110, 104, ferns, 2, false], wall: [640, 84, 76, wall, 1, false], fence: [530, 84, 78, fence, 1, false], bench: [176, 80, 74, bench, 1, false],
    cairn: [120, 156, 148, cairn, 1, false], post: [122, 164, 158, post, 1, false], stump: [122, 80, 72, stump, 1, false],
  };

  //: Country for a scene: `own` are its things over these ones, `table` what grows in each kind of stretch (`[name, how many
  //: to a step]`), `high(x)` how high its ground is, `clear(x, stretch)` is false where nothing may stand.
  screensaverPaint.country = (kit, T, { own = {}, table, high, step = 460, clear = () => true, scale = 1, deep = [12, 54] }) => {
    const things = { ...THINGS, ...own };
    const thing = (roll, name, x, s = 1, more = {}) => {
      const [, , , , many, behind] = things[name];
      return { pic: many > 1 ? name + Math.floor(roll() * many) : name, name, x, s: s * scale, y: behind ? 5 : roll.of(...deep), flip: roll() < 0.5, behind, p: roll() * 9, ...more };
    };
    const row = T.row("things", { step, reach: 700, make: (roll, x, at) => (table[at.kind] || [])
      .flatMap(([name, many]) => list(Math.floor(many + roll()), () => thing(roll, name, x + roll() * step, ["wall", "fence"].includes(name) ? 1 : roll.of(0.72, 1.12))))
      .filter((one) => clear(one.x, at, things[one.name])).sort((a, b) => a.y - b.y) });
    const names = [...new Set([...Object.values(table).flat().map(([name]) => name), ...Object.keys(own)])];
    return {
      thing, row,
      sized: (one) => [things[one.name][0] * one.s, things[one.name][1] * one.s, things[one.name][2] * one.s],
      pictures: (more = []) => [...new Set([...names, ...more])].flatMap((name) => { const [w, h, , paint, many] = things[name]; return many > 1 ? list(many, (i) => [name + i, w, h, paint]) : [[name, w, h, paint]]; }),
      stand(stage, k, one, sx, { look = {}, bend = 1 } = {}) {
        const [w, h, foot] = things[one.name];
        const s = one.s;
        const top = high(one.x) + one.y - foot * s;
        const gust = k.world.gust;
        const bends = one.behind ? [(3 + gust * 7) * bend, 0.007, 0.9, 1.8] : ["ferns", "bush", "reeds"].includes(one.name) ? [(3 + gust * 9) * bend, 0.012, 1.2, 1.5] : null;
        if (!one.behind && !one.wet) stage.sprite(k.sheet, k.cells.glow, sx, top + foot * s, w * s * 1.1, 24, 0, [0.02, 0.03, 0.04], 0.34);
        stage.layer(k.pictures[one.pic], box(one.flip, sx - w * s / 2, top, w * s, h * s), { rim: 0.7, ...(bends && { sway: bends }), ...look });
      },
    };
  };
})();
