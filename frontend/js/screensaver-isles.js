// screensaver-isles.js: Sky islands. Pieces of country that came loose and were never missed: a mill, a few pines, a ruin
// with a tree in it, each with its own stream that falls off the edge and never lands. Clouds lie between them at every
// distance, which is where the depth is; and something very large goes by now and then, minding its own business.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, ease, mix } = P;
  const [W, H, TOP] = [620, 620, 250]; // one island's picture, and where its grass is in it
  //: What country it is that came loose: summer, heather, autumn, blossom, red earth or snow.
  const CLIMES = [
    { rock: [138, 124, 116], grass: [112, 140, 74], leaf: [[104, 134, 68]], pines: 0.5 }, { rock: [116, 116, 128], grass: [142, 112, 142], leaf: [[96, 122, 84], [128, 96, 128]], pines: 0.8 },
    { rock: [128, 108, 98], grass: [158, 142, 76], leaf: [[206, 120, 54], [222, 164, 66], [172, 78, 54]], pines: 0.25 }, { rock: [150, 142, 146], grass: [136, 162, 96], leaf: [[238, 178, 194], [246, 208, 214], [222, 146, 172]], pines: 0.15 },
    { rock: [186, 106, 76], grass: [176, 156, 92], leaf: [[116, 134, 76], [142, 148, 82]], pines: 0.2 }, { rock: [124, 134, 154], grass: [232, 238, 246], leaf: [[196, 212, 228], [222, 232, 242]], pines: 0.85 },
  ];
  const shoulder = (u) => Math.sqrt(Math.max(0, 1 - (u * 2 - 1) ** 2));
  //: What an island carries, each drawn from the middle of its foot.
  const HOUSES = {
    mill(ctx, x, y, roll) {
      P.shape(ctx, css([206, 196, 180]), () => { ctx.moveTo(x - 27, y + 4); ctx.lineTo(x - 17, y - 82); ctx.lineTo(x + 17, y - 82); ctx.lineTo(x + 27, y + 4); });
      P.shape(ctx, css([160, 148, 138], 0.6), () => { ctx.moveTo(x + 6, y + 4); ctx.lineTo(x + 5, y - 82); ctx.lineTo(x + 17, y - 82); ctx.lineTo(x + 27, y + 4); });
      P.shape(ctx, css([142, 74, 60]), () => { ctx.moveTo(x - 22, y - 80); ctx.quadraticCurveTo(x, y - 122, x + 22, y - 80); });
      for (const [dx, dy] of [[-3, -56], [-4, -28]]) { ctx.fillStyle = css([70, 66, 72]); ctx.fillRect(x + dx, y + dy, 8, 12); }
      P.shape(ctx, css([92, 68, 56]), () => ctx.rect(x - 8, y - 14, 13, 18));
      return { sails: [x, y - 84], roll };
    },
    ruin(ctx, x, y, roll) {
      for (let i = 0; i < 5; i += 1) {
        const [at, tall] = [x - 76 + i * 38, roll.of(...(i % 2 ? [34, 62] : [70, 108]))];
        P.shape(ctx, css([196, 190, 180]), () => ctx.rect(at - 6, y - tall, 12, tall + 4));
        P.shape(ctx, css([150, 146, 144], 0.7), () => ctx.rect(at + 1, y - tall, 5, tall + 4));
        P.shape(ctx, css([210, 204, 194]), () => ctx.rect(at - 10, y - tall - 6, 20, 7));
      }
      P.shape(ctx, css([204, 198, 188]), () => ctx.rect(x - 90, y - 118, 62, 10));
      return {};
    },
    cottage(ctx, x, y) {
      P.shape(ctx, css([214, 202, 182]), () => ctx.rect(x - 34, y - 36, 68, 40));
      P.shape(ctx, css([148, 92, 70]), () => { ctx.moveTo(x - 44, y - 34); ctx.lineTo(x - 24, y - 72); ctx.lineTo(x + 24, y - 72); ctx.lineTo(x + 44, y - 34); });
      P.shape(ctx, css([120, 110, 108]), () => ctx.rect(x + 12, y - 88, 11, 24));
      for (const dx of [-22, 12]) P.shape(ctx, css([92, 100, 116]), () => ctx.rect(x + dx, y - 24, 12, 13));
      P.shape(ctx, css([98, 72, 58]), () => ctx.rect(x - 5, y - 24, 11, 28));
      return { windows: [[x - 16, y - 17], [x + 18, y - 17]], chimney: [x + 17, y - 90] };
    },
    beacon(ctx, x, y) {
      P.shape(ctx, css([224, 218, 208]), () => { ctx.moveTo(x - 17, y + 4); ctx.lineTo(x - 11, y - 110); ctx.lineTo(x + 11, y - 110); ctx.lineTo(x + 17, y + 4); });
      for (const at of [26, 66]) P.shape(ctx, css([172, 82, 70]), () => ctx.rect(x - 16 + at * 0.05, y - at - 16, 32 - at * 0.1, 16));
      P.shape(ctx, css([90, 92, 104]), () => ctx.rect(x - 9, y - 128, 18, 18));
      P.shape(ctx, css([150, 74, 62]), () => { ctx.moveTo(x - 14, y - 127); ctx.lineTo(x, y - 144); ctx.lineTo(x + 14, y - 127); });
      return { windows: [[x, y - 119]] };
    },
  };
  Object.assign(HOUSES, {
    //: Three cottages that share a wall and a chimney's worth of news.
    village(ctx, x, y, roll) {
      const windows = [];
      for (const [dx, wide, high] of [[-34, 34, 30], [30, 36, 34], [-2, 38, 46]]) {
        const [wall, roof] = [roll.pick([[232, 220, 200], [214, 196, 172], [226, 206, 190]]), roll.pick([[166, 88, 70], [104, 112, 128], [146, 112, 80]])];
        P.shape(ctx, css(wall), () => ctx.rect(x + dx - wide / 2, y - high, wide, high + 5));
        P.shape(ctx, css(roof), () => { ctx.moveTo(x + dx - wide / 2 - 5, y - high + 2); ctx.lineTo(x + dx, y - high - 25); ctx.lineTo(x + dx + wide / 2 + 5, y - high + 2); });
        ctx.fillStyle = css([84, 72, 74]);
        ctx.fillRect(x + dx - 4, y - high + 9, 8, 9);
        windows.push([x + dx, y - high + 13]);
      }
      return { windows };
    },
    //: Somebody who wanted to be nearer the stars, and is.
    dome(ctx, x, y) {
      P.shape(ctx, css([214, 208, 198]), () => ctx.rect(x - 32, y - 46, 64, 51));
      P.shape(ctx, css([176, 168, 164], 0.7), () => ctx.rect(x + 8, y - 46, 24, 51));
      P.shape(ctx, css([112, 136, 142]), () => ctx.arc(x, y - 46, 36, Math.PI, 0));
      P.shape(ctx, css([54, 60, 74]), () => { ctx.moveTo(x + 2, y - 48); ctx.lineTo(x + 12, y - 82); ctx.lineTo(x + 24, y - 74); ctx.lineTo(x + 14, y - 48); });
      P.line(ctx, [[x + 10, y - 58], [x + 32, y - 96]], 7, css([196, 168, 112]));
      P.shape(ctx, css([92, 68, 56]), () => ctx.rect(x - 24, y - 16, 13, 21));
      return { windows: [[x - 8, y - 30]] };
    },
  });
  //: An island: a hanging root of rock, its grass over the edge, trees at the back, the house, bushes before it.
  const isle = (kind, about, { rock: ROCK, grass, leaf, pines }, root) => (ctx, roll, w, h) => {
    const wide = w * roll.of(0.66, 0.84);
    const from = (w - wide) / 2;
    const [ragged, broad] = [P.wave(roll, 0.02, 4), P.wave(roll, 0.007, 2)];
    const under = (x) => { const u = (x - from) / wide; return u <= 0 || u >= 1 ? TOP : TOP + 24 + shoulder(u) ** 0.8 * (h - TOP - 60) * (0.7 + 0.2 * broad(x) + 0.13 * ragged(x)) * (0.3 + 0.7 * Math.sin(u * Math.PI) ** root); };
    P.shape(ctx, css(ROCK), () => { ctx.moveTo(from, TOP); for (let x = from; x <= from + wide; x += 4) ctx.lineTo(x, under(x)); ctx.lineTo(from + wide, TOP); });
    ctx.globalCompositeOperation = "source-atop";
    const deep = ctx.createLinearGradient(0, TOP, 0, h);
    deep.addColorStop(0, "rgba(60,50,56,0)"); deep.addColorStop(1, "rgba(60,52,70,0.62)");
    ctx.fillStyle = deep; ctx.fillRect(0, TOP, w, h);
    for (let i = 0; i < 150; i += 1) { const x = from + roll() * wide; const y = roll.of(TOP, under(x)); P.line(ctx, [[x, y], [x + roll.near(9), y + roll.of(14, 80)]], roll.of(1, 6), css(tone(ROCK, roll() < 0.42 ? 1.34 : 0.6), roll.of(0.16, 0.5))); }
    ctx.globalCompositeOperation = "source-over";
    for (let i = 0; i < 12; i += 1) { const x = from + roll.of(0.08, 0.92) * wide; P.line(ctx, [[x, TOP + 8], [x + roll.near(6), TOP + roll.of(40, 110)], [x + roll.near(12), TOP + roll.of(90, 190)]], roll.of(1, 2.6), css(tone(grass, 0.78), 0.8)); }
    const top = (x) => TOP - 20 * shoulder(Math.min(1, Math.max(0, (x - from) / wide))) * (0.7 + 0.3 * ragged(x + 900));
    const house = w / 2 + roll.near(wide * 0.16);
    for (let i = 0; i < 9; i += 1) {
      const x = from + roll.of(0.1, 0.9) * wide;
      if (Math.abs(x - house) < 60) continue;
      if (roll() < pines) P.pine(ctx, x, top(x) + 6, roll.of(60, 128), { roll });
      else P.broadleaf(ctx, x, top(x) + 6, roll.of(54, 112), { roll, many: 0.6, colour: roll.pick(leaf) });
    }
    Object.assign(about, HOUSES[kind](ctx, house, top(house) + 3, roll), { fall: roll() < 0.5 ? from + 16 : from + wide - 16 });
    P.shape(ctx, css(grass), () => { ctx.moveTo(from - 5, TOP + 6); for (let x = from - 5; x <= from + wide + 5; x += 4) ctx.lineTo(x, top(x)); for (let x = from + wide + 5; x >= from - 5; x -= 6) ctx.lineTo(x, TOP + 12 + 14 * Math.abs(ragged(x * 3)) + (x / 6 % 2 < 1 ? 7 : 0)); });
    for (let i = 0; i < 70; i += 1) { const x = from + roll() * wide; P.line(ctx, [[x, top(x) + roll.of(2, 14)], [x + roll.near(14), top(x) + roll.of(4, 16)]], 1.6, css(tone(grass, roll.of(0.8, 1.3)), 0.6)); }
    for (let i = 0; i < 7; i += 1) { const x = from + roll.of(0.06, 0.94) * wide; if (Math.abs(x - house) > 30) P.broadleaf(ctx, x, top(x) + 12, roll.of(16, 32), { roll, many: 0.4, colour: tone(roll.pick(leaf), 0.94) }); }
  };
  //: A sea of cloud, one bank of it: heaped on top and flat below, its crowns in the light and its hollows in the shade.
  function bank(kit, { n, y, tall, far }) {
    const { roll, cells } = kit;
    const span = 2600;
    const all = L.list(n, (i) => ({ x: (i + roll()) / n * span, y: roll.of(...y), r: tall * roll.of(0.8, 1.5), p: roll() * 9, puffs: L.list(5, () => [roll.near(1.5), roll.near(0.3), roll.of(0.6, 1.1)]) })).sort((a, b) => a.y - b.y);
    return (stage, strong) => {
      const { light, sky, night } = kit.world;
      const [lit, shade] = [mix(sky.cloudL, light.air, 0.25).map((v) => v * (1 + night * 0.5)), mix(sky.cloudD, light.air, 0.5)];
      for (const one of all) {
        const x = ((one.x + kit.t * 2.4 * (0.4 + far) - kit.cam.x * far) % span + span) % span - 500;
        if (x > kit.size[0] + 500) continue;
        stage.sprite(kit.sheet, cells.puff, x, one.y + one.r * 0.7, one.r * 6.4, one.r * 2.2, 0, shade, 0.8 * strong);
        for (const [dx, dy, s] of one.puffs) stage.sprite(kit.sheet, cells.puff, x + dx * one.r, one.y + dy * one.r + Math.sin(kit.t * 0.08 + one.p) * 5, one.r * 2.3 * s, one.r * 1.5 * s, 0, lit, 0.5 * strong);
      }
    };
  }
  function sail(ctx) {
    ctx.translate(80, 80);
    for (let i = 0; i < 4; i += 1) {
      P.line(ctx, [[0, 0], [0, -74]], 3, css([96, 76, 64]));
      P.shape(ctx, css([232, 224, 206], 0.94), () => ctx.rect(2, -72, 15, 54));
      for (let y = -66; y < -18; y += 9) P.line(ctx, [[2, y], [17, y]], 1, css([150, 134, 118]));
      ctx.rotate(Math.PI / 2);
    }
    P.disc(ctx, 0, 0, 6, css([96, 76, 64]));
  }
  //: A whale of the high air: a back, a pale belly with its folds; its tail and its fin are pictures of their own, so they beat.
  function whale(ctx) {
    P.shape(ctx, css([92, 112, 138]), () => { ctx.moveTo(20, 96); ctx.bezierCurveTo(40, 20, 210, 10, 330, 54); ctx.bezierCurveTo(390, 74, 440, 92, 470, 90); ctx.lineTo(470, 104); ctx.bezierCurveTo(400, 120, 330, 150, 220, 158); ctx.bezierCurveTo(100, 164, 26, 150, 20, 96); });
    ctx.globalCompositeOperation = "source-atop";
    P.shape(ctx, css([214, 220, 224]), () => { ctx.moveTo(10, 116); ctx.bezierCurveTo(120, 128, 240, 122, 330, 116); ctx.bezierCurveTo(280, 190, 40, 190, 10, 116); });
    for (let i = 0; i < 9; i += 1) P.line(ctx, [[24, 122 + i * 5], [130, 130 + i * 5], [270 - i * 12, 124 + i * 5]], 1.3, css([140, 152, 166], 0.8));
    const g = ctx.createLinearGradient(0, 16, 0, 110);
    g.addColorStop(0, "rgba(255,255,255,0.36)"); g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, 480, 110);
    ctx.globalCompositeOperation = "source-over";
    P.disc(ctx, 74, 104, 5, css([26, 30, 40]));
    P.disc(ctx, 72.5, 102.5, 1.6, "#fff");
  }
  const fluke = (ctx) => P.shape(ctx, css([84, 102, 128]), () => { ctx.moveTo(4, 50); ctx.bezierCurveTo(40, 46, 52, 14, 104, 6); ctx.bezierCurveTo(92, 34, 78, 48, 72, 52); ctx.bezierCurveTo(80, 62, 88, 72, 98, 94); ctx.bezierCurveTo(54, 86, 40, 58, 4, 58); });

  screensaverPlaces.isles = (kit) => {
    const { roll, cells } = kit;
    const T = P.travel(kit);
    const kinds = Object.keys(HOUSES).map((name) => [roll(), name]).sort((a, b) => a[0] - b[0]).slice(0, 4).map(([, name]) => name);
    const [clime, root] = [roll.pick(CLIMES), roll.of(0.7, 2.6)];
    const about = [{}, {}, {}, {}];
    const DEPTHS = [[0.07, 0.26, 380, [230, 560], 0.6], [0.17, 0.46, 640, [260, 620], 0.38], [0.36, 0.8, 1060, [330, 640], 0.16], [0.66, 1.32, 1900, [400, 660], 0]];
    const S = {
      about, flock: L.flock(kit, { n: 11, high: [160, 380], gap: [14, 60] }), stars: L.stars(kit, 300, { line: 760 }),
      whale: T.passer({ far: 0.24, gap: [30, 130], speed: [17, 24], room: 420, start: () => ({ y: roll.of(330, 560), p: roll() * 9, n: roll() < 0.35 ? 2 : 1 }) }),
      rows: DEPTHS.map(([far, size, step, high, fog], i) => ({ far, size, fog, isles: T.row(`isles${i}`, { far, step, reach: W * size, make: (r, x) => [{ x: x + r() * step * 0.4, y: r.of(...high), s: size * r.of(0.82, 1.14), n: Math.floor(r() * 4), flip: r() < 0.5, p: r() * 9 }] }) })),
      clouds: DEPTHS.map(([far], i) => bank(kit, { n: kit.run.behind ? 9 : 16, y: [700 + i * 55, 850 + i * 60], tall: 90 + 46 * i, far })),
      high: L.mist(kit, 5, { y: [90, 360], tall: 90, far: 0.12 }),
    };
    //: A stream that goes over the edge: strands that stretch as they fall, and come apart into mist.
    function fall(stage, k, x, y, s, t, faint) {
      const tint = k.world.lit([1.15, 1.2, 1.26], 0.9);
      const long = 420 * s;
      for (let i = 0; i < 9; i += 1) {
        const go = (t * 0.2 + i / 9) % 1;
        const down = go ** 1.5;
        stage.sprite(k.sheet, cells.streak, x + Math.sin(i * 2.4 + t * 0.3) * (2 + 10 * down) * s, y + down * long, (26 + 30 * down) * s, (90 + 90 * go) * s, Math.PI, tint, 0.62 * faint * (1 - go) ** 0.8);
      }
      stage.sprite(k.sheet, cells.puff, x, y + long * 0.8, 170 * s, 190 * s, 0, tint, 0.24 * faint);
    }
    function one(stage, k, row, isle1, sx, t) {
      const { pictures: pic, world } = k;
      const s = isle1.s;
      const y = isle1.y + Math.sin(t * 0.16 + isle1.p) * 9 * s;
      const at = about[isle1.n];
      const place = ([x, dy]) => [sx + (isle1.flip ? W - x : x) * s, y + (dy - TOP) * s];
      if (at.fall) fall(stage, k, ...place([at.fall, TOP + 4]), s, t, 1 - row.fog);
      stage.layer(pic[`isle${isle1.n}`], P.box(isle1.flip, sx, y - TOP * s, W * s, H * s), { fog: [row.fog, 0.24, 1.2], rim: 0.9 });
      if (at.sails) stage.sprite({ picture: pic.sail, name: "sail" }, [0, 0, 1, 1], ...place(at.sails), 160 * s, 160 * s, t * (0.24 + 0.4 * world.wind) + isle1.p, mix(world.lit([1, 1, 1]), world.light.air, row.fog), 1);
      const lit = ease(0.2, 0.5, world.dark) * (1 - row.fog * 0.5);
      if (lit > 0.02) for (const window of at.windows || []) {
        stage.sprite(k.sheet, cells.glow, ...place(window), 120 * s, 100 * s, 0, [1, 0.66, 0.3], 0.6 * lit, 1);
        stage.sprite(k.sheet, cells.disc, ...place(window), 11 * s, 12 * s, 0, [1, 0.86, 0.56], lit);
      }
      if (at.chimney && row.far > 0.1) { const [x, up] = place(at.chimney); L.smoke(k, stage, x, up, { n: 6, tall: 120 * s, size: 30 * s, alpha: 0.26 * (1 - row.fog) }); }
    }
    function swim(stage, k, t) {
      const { pictures: pic, world } = k;
      S.whale.draw((x, own) => {
        for (let i = own.n - 1; i >= 0; i -= 1) {
          const s = i ? 0.42 : 0.86;
          const beat = Math.sin(t * 0.7 + own.p + i * 1.2);
          const [cx, y] = [x - own.way * i * 330, own.y + i * 74 + Math.sin(t * 0.21 + i) * 22];
          const tint = mix(world.lit([1.05, 1.05, 1.05]), world.light.air, 0.3);
          const part = (name, dx, dy, w, h, turn) => stage.sprite({ picture: pic[name], name }, [0, 0, 1, 1], cx + own.way * dx * s, y + dy * s, -own.way * w * s, h * s, -own.way * turn, tint, 1);
          part("fluke", -266, 16 + beat * 13, 108, 100, beat * 0.34);
          part("whale", 0, 0, 480, 176, beat * 0.03);
          part("fluke", 92, 92 - beat * 9, 116, 62, 1.1 + beat * 0.3);
        }
      });
    }
    return {
      endless: true, line: 760, S, going: 16, world: { sky: ["clear", "fair"], moonlit: 2.3 },
      paint: () => [L.moonly(kit), ...kinds.map((kind, i) => [`isle${i}`, W, H, isle(kind, about[i], clime, root * [1, 0.7, 1.3, 1][i]), { share: 1.15 }]), ["sail", 160, 160, sail], ["whale", 480, 176, whale], ["fluke", 108, 100, fluke]],
      frame(k, t) {
        const { back: stage, world } = k;
        stage.sky(world.sky, 820);
        S.stars(stage, world.stars);
        L.moon(k, stage);
        S.high(stage, 0.4);
        S.rows.forEach((row, i) => {
          row.isles.each((it, sx) => one(stage, k, row, it, sx, t));
          if (i === 1) swim(stage, k, t);
          if (i === 2) S.flock(stage);
          S.clouds[i](stage, 1 - 0.1 * i);
        });
      },
      fore: (k) => S.high(k.front, 0.1, k.frontSheet),
    };
  };
})();
