// screensaver-atlantis-life.js: what lives in Atlantis and what happens there now and then: a shoal that goes round the towers,
// rays, a turtle, jellyfish for lanterns, sparks that light where something swims by; a whale over the roofs, a roof that
// lets go of its dust, and the city as it was, for a few seconds, with its people in the street.
(() => {
  const P = screensaverPaint;
  const { life: L, css, clamp, ease, mix, TAU } = P;
  const SPARKS = 110;

  // --- painted ---------------------------------------------------------------------------
  //: A ray from the side and a little above: its body, and one wing that beats (drawn twice).
  function ray(ctx) {
    const g = ctx.createLinearGradient(0, 14, 0, 74);
    for (const [at, c] of [[0, [96, 116, 132]], [0.5, [66, 84, 102]], [1, [206, 214, 212]]]) g.addColorStop(at, css(c));
    P.line(ctx, [[60, 46], [10, 40], [-4, 44]], 3, css([58, 72, 86]));
    P.shape(ctx, g, () => { ctx.moveTo(44, 46); ctx.bezierCurveTo(90, 18, 170, 20, 214, 40); ctx.bezierCurveTo(170, 66, 90, 66, 44, 46); });
    for (const y of [38, 47]) P.shape(ctx, css([72, 90, 106]), () => { ctx.moveTo(204, y); ctx.quadraticCurveTo(232, y - 4, 236, y + 8);
      ctx.quadraticCurveTo(222, y + 4, 206, y + 7); });
    P.disc(ctx, 198, 42, 2.6, "#0f151a");
    for (let i = 0; i < 5; i += 1) P.line(ctx, [[160 + i * 7, 52], [157 + i * 7, 58]], 1.6, css([50, 64, 78], 0.8));
    for (let i = 0; i < 7; i += 1) P.disc(ctx, 80 + i * 14, 32 + (i % 3) * 4, 3, css([186, 200, 206], 0.5));
  }
  function wing(ctx) {
    const g = ctx.createLinearGradient(0, 0, 0, 120);
    g.addColorStop(0, css([108, 130, 146]));
    g.addColorStop(1, css([62, 80, 98]));
    P.shape(ctx, g, () => { ctx.moveTo(8, 120); ctx.bezierCurveTo(30, 70, 34, 20, 12, 2); ctx.bezierCurveTo(66, 14, 108, 70, 122, 120); });
    for (let i = 0; i < 9; i += 1) P.disc(ctx, 40 + i * 7, 62 + (i % 4) * 13, 2.6, css([186, 200, 206], 0.45));
  }
  //: Somebody who lived here: a cloak, a head, something carried on it.
  const folk = (kind) => (ctx) => {
    const c = [[196, 84, 66], [70, 118, 158], [222, 196, 132]][kind];
    P.shape(ctx, css(P.tone(c, 0.8)), () => { ctx.moveTo(22, 44); ctx.quadraticCurveTo(34, 36, 46, 44); ctx.quadraticCurveTo(54, 90, 60, 146);
      ctx.lineTo(10, 146); ctx.quadraticCurveTo(16, 90, 22, 44); });
    P.shape(ctx, css(P.tone(c, 1.25)), () => { ctx.moveTo(24, 44); ctx.quadraticCurveTo(48, 70, 50, 100); ctx.quadraticCurveTo(30, 90, 20, 70); });
    P.disc(ctx, 35, 28, 10, css([186, 132, 98]), 12);
    P.disc(ctx, 33, 22, 11, css([58, 42, 36]), 8);
    if (kind === 2) { P.disc(ctx, 34, 8, 14, css([178, 116, 78]), 8); P.line(ctx, [[46, 50], [54, 26], [45, 8]], 5, css([186, 132, 98])); }
  };
  //: A shaft of light: soft at its sides, gone before it reaches the ground.
  function shaft(ctx, roll, w, h) {
    for (let i = 0; i < 26; i += 1) {
      const u = (i + 0.5) / 26 * 2 - 1;
      const g = ctx.createLinearGradient(0, 0, 0, h);
      const a = (1 - u * u) ** 1.6 * roll.of(0.45, 1);
      g.addColorStop(0, `rgba(255,255,255,${0.5 * a})`); g.addColorStop(0.55, `rgba(255,255,255,${0.22 * a})`); g.addColorStop(1, "rgba(255,255,255,0)");
      P.shape(ctx, g, () => { ctx.moveTo(w / 2 + (u - 0.05) * w * 0.26, 0); ctx.lineTo(w / 2 + (u + 0.05) * w * 0.26, 0);
        ctx.lineTo(w / 2 + (u + 0.05) * w * 0.48, h); ctx.lineTo(w / 2 + (u - 0.05) * w * 0.48, h); });
    }
  }
  const pictures = () => [
    ["bell", 120, 82, P.sea.bell], ["trails", 110, 190, P.sea.trails], ["turtle", 192, 104, P.sea.turtle], ["flipper", 96, 40, P.sea.flipper], ["whale", 720, 230, P.sea.whale, {
      share: 0.9 }],
    ["ray", 240, 86, ray], ["wing", 130, 122, wing], ["shaft", 240, 1000, shaft, { share: 0.3 }], ...[0, 1, 2].map((i) => [`folk${i}`, 70, 150, folk(i)]),
  ];

  // --- alive -----------------------------------------------------------------------------
  //: Who is stirring the water in this frame: x, y, reach, for up to four.
  const stirring = () => {
    const stir = new Float32Array(12);
    const water = { stir, stirred: 0, stirs(x, y, reach) {
      if (water.stirred > 3) return;
      const at = water.stirred * 3;
      stir[at] = x; stir[at + 1] = y; stir[at + 2] = reach;
      water.stirred += 1;
    } };
    return water;
  };
  const SILVER = [0.95, 1, 0.92];
  function shoals(kit, me, water) {
    const { roll, cells } = kit;
    const { look, S } = me;
    const tint = [0, 0, 0];
    const place = { x: 900, v: 0, on: null };
    const shoal = L.list(110, (i) => ({ a: i / 110 * TAU + roll.near(0.34), r: roll.of(0.78, 1.2), y: roll.near(1), p: roll() * 9, s: roll.of(12, 22),
      w: roll.of(0.94, 1.06) }));
    //: The shoal's place goes from one tower to the next, never by a jump; half of it is behind the tower, half before.
    function gather(dt) {
      const at = kit.cam.x * 0.58;
      const tower = me.tower();
      const to = (tower === null ? kit.size[0] / 2 : tower) + at;
      if (place.on === null) place.x = to;
      place.on = to;
      place.v += (clamp((to - place.x) * 0.25, -70, 70) - place.v) * clamp(dt * 0.8);
      place.x += place.v * dt;
    }
    function shoaling(stage, t, front) {
      const x = place.x - kit.cam.x * 0.58;
      const high = 300 + 70 * Math.sin(t * 0.043 + S.p);
      const wide = 330 + 60 * Math.sin(t * 0.061);
      if (front) water.stirs(x + wide * Math.cos(t * 0.17), high, 260);
      for (let i = 0; i < 3; i += 1) tint[i] = mix(SILVER[i] * (look.amb[i] + look.key[i]) * 1.25, look.air[i], front ? 0.1 : 0.4);
      for (const f of shoal) {
        const a = f.a + t * 0.17 * f.w + 0.4 * Math.sin(t * 0.11 + f.p * 0.2);
        const deep = Math.sin(a);
        if (deep > 0 !== front) continue;
        const near = 1 + deep * 0.26;
        const c = Math.cos(a);
        const flash = 1 - Math.abs(c) * 0.75; // it shows its side as it comes round
        const way2 = -deep;
        const wide2 = clamp(Math.abs(way2) * 1.5, 0.3, 1) * Math.sign(way2 || 1);
        stage.sprite(kit.sheet, cells.fish, x + c * wide * f.r, high + f.y * 74 + deep * 40 + 34 * Math.sin(a * 2 + t * 0.09), f.s * 1.8 * near
          * wide2 * (1 - 0.12 * Math.abs(Math.sin(t * 8 + f.p))), f.s * near, 0, tint, 0.62 + 0.36 * flash);
      }
    }
    return { gather, shoaling };
  }
  function sparking(kit, look, water) {
    const { roll, cells } = kit;
    const sparks = { x: new Float32Array(SPARKS), y: new Float32Array(SPARKS), p: new Float32Array(SPARKS), lit: new Float32Array(SPARKS),
      s: new Float32Array(SPARKS) };
    for (let i = 0; i < SPARKS; i += 1) { sparks.x[i] = roll(); sparks.y[i] = roll.of(200, 930); sparks.p[i] = roll() * 40; sparks.s[i] = roll.of(5, 12); }
    //: Every spark sleeps until something swims by; it is bright at once and slow to go out.
    return function sparkle(stage, sheet, t, dt) {
      const [w, dark, shift] = [kit.size[0] + 60, look.dark, kit.cam.x];
      if (dark < 0.05) return;
      for (let i = 0; i < SPARKS; i += 1) {
        const p = sparks.p[i];
        const x = ((((sparks.x[i] * w + Math.sin(t * 0.11 + p) * 40 - shift * 0.9) % w) + w) % w) - 30;
        const y = sparks.y[i] + Math.sin(t * 0.17 + p * 2) * 24;
        let by = 0;
        for (let k = 0; k < water.stirred; k += 1) { const [dx, dy] = [x - water.stir[k * 3], y - water.stir[k * 3 + 1]];
          by = Math.max(by, 1 - (dx * dx + dy * dy) / (water.stir[k * 3 + 2] * water.stir[k * 3 + 2])); }
        sparks.lit[i] = Math.max(sparks.lit[i] * (1 - dt * 0.55), clamp(by * 1.6));
        const on = sparks.lit[i] + 0.1 * Math.max(0, Math.sin(t * 0.4 + p * 3)) ** 6;
        if (on > 0.02) stage.sprite(sheet, cells.glow, x, y, sparks.s[i] * (1 + on), sparks.s[i] * (1 + on), 0, SPARK, on * dark * 0.95, 1);
      }
      water.stirred = 0;
    };
  }

  //: `look` is the hour's light, `me.tower()` where on the screen the great buildings are.
  P.city.life = (kit, me) => {
    const { roll, cells } = kit;
    const { look, way } = me;
    const passing = [0.6, 1].map((far, i) => ({
      far,
      go: way.T.passer({ far, gap: [10, 46], speed: [50, 82], room: 460,
        start: () => ({ y: roll.of(230, 520), tint: roll.pick([[1.2, 0.72, 0.36], [0.86, 1, 1.12], [1.1, 0.92, 0.5], [0.8, 1.1, 0.95]]) }) }),
      fish: L.list(40, () => ({ x: roll.near(230) * roll(), y: roll.near(74) * roll(), p: roll() * 9, s: roll.of(11, 20) - 3 * (1 - i) })),
    }));
    const rays = way.T.passer({ far: 0.72, gap: [26, 90], speed: [46, 66], room: 420, start: () => ({ y: roll.of(200, 420), n: roll.pick([1, 2, 3]) }) });
    const turtle = way.T.passer({ gap: [34, 120], speed: [32, 48], room: 220, start: () => ({ y: roll.of(300, 540) }) });
    const water = stirring();
    const { stirs } = water;
    const { gather, shoaling } = shoals(kit, me, water);
    const WINGS = [0.7, 1.05].map((dim) => ({ fog: FOG.ray, flip: 0, dim, rim: 0.4 }));
    const at = [0, 0, 0, 0];
    const flap = (stage, pic, x, y, dx, s, up, look1) => {
      const way1 = Math.sign(at[2]);
      at[0] = x + (dx - 65 * way1) * s; at[1] = up > 0 ? y - up : y; at[2] = 130 * way1 * s; at[3] = Math.max(5, Math.abs(up));
      look1.flip = up > 0 ? 0 : 1;
      stage.layer(pic.wing, at, look1);
    };
    function flying(stage, pic) {
      rays.draw((x, one, age) => {
        for (let i = 0; i < one.n; i += 1) {
          const s = 1 - i * 0.16;
          const [rx, ry] = [x - one.way * i * 170, one.y + i * 62 + 44 * Math.sin(age * 0.19 - i * 0.7)];
          const beat = Math.sin(age * 1.25 - i * 0.9);
          const up = beat * 86 * s;
          at[2] = one.way;
          flap(stage, pic, rx, ry, 24 * one.way, s, up * 0.8, WINGS[0]);
          stage.layer(pic.ray, [rx - 120 * one.way * s, ry - 44 * s, 240 * one.way * s, 86 * s], { fog: FOG.ray, rim: 0.6 });
          flap(stage, pic, rx, ry, 0, s * 1, up, WINGS[1]);
          if (!i) stirs(rx, ry, 250);
        }
      });
    }
    const lanterns = [[0.44, 0.24], [0.8, 0.06]].map(([far, fog]) => ({ far, fog: [fog, 0, 1], row: way.T.row(`jellies ${far}`, {
      far, step: 560, reach: 500, make: (r, x) => r() < 0.72 && [{ x: x + r() * 560, y: r.of(120, 520), s: r.of(0.4, 0.95) * (far > 0.6 ? 1 : 0.7),
        p: r() * 9, w: r.of(0.7, 1.2), tint: r.pick([[0.95, 0.62, 0.34], [0.95, 0.5, 0.5], [0.4, 0.8, 0.95]]) }] }) }));
    //: Their light falls on the stone: up to three of them are the scene's lamps.
    const lamps = L.list(3, () => ({ x: 0, y: 0, reach: 330, power: 0, colour: [1, 1, 1] }));
    const alight = [];
    function lantern(stage, pic, t, { row, fog }) {
      row.each((one, sx) => {
        const x = sx + 130 * Math.sin(t * 0.02 * one.w + one.p);
        if (x < -120 || x > kit.size[0] + 120) return;
        at[0] = x; at[3] = Math.sin(t * one.w + one.p);
        at[1] = one.y + Math.sin(t * 0.06 + one.p) * 70 - at[3] * 9; at[2] = one.s;
        P.sea.jelly(kit, stage, pic, at, fog, look.dark, one.tint);
        if (look.dark > 0.1) stage.sprite(kit.sheet, cells.glow, x, at[1] + 20 * one.s, 520 * one.s, 460 * one.s, 0, one.tint, 0.26 * look.dark
          * (0.8 + 0.2 * at[3]), 1);
      });
    }
    function lampsNow() {
      const t = kit.t;
      let n = 0;
      alight.length = 0;
      lanterns[1].row.each((one, sx) => {
        const x = sx + 130 * Math.sin(t * 0.02 * one.w + one.p);
        if (n >= 3 || x < -300 || x > kit.size[0] + 300) return;
        const own = lamps[n];
        own.x = x; own.y = one.y + Math.sin(t * 0.06 + one.p) * 70 + 30;
        own.power = look.dark * 1.5 * one.s * ease(-300, 0, x) * ease(kit.size[0] + 300, kit.size[0], x);
        own.colour = one.tint;
        alight.push(own);
        n += 1;
      });
      return alight;
    }
    return {
      passing, rays, turtle, lanterns, gather, shoaling, flying, lantern, lampsNow, stirs, sparkle: sparking(kit, look, water),
      rowing(stage, pic, t) { turtle.draw((x, one) => { const y = one.y + Math.sin(t * 0.5) * 18; P.sea.paddle(stage, pic, t, x, y, one.way);
        stirs(x, y, 210); }); },
    };
  };
  const FOG = { ray: [0.13, 0, 1], whale: [0.62, 0, 1], none: [0, 0, 1] };
  const SPARK = [0.42, 0.95, 0.9];

  // --- now and then ----------------------------------------------------------------------
  P.city.events = (kit, me) => {
    const { roll, cells } = kit;
    const { look, way, S } = me;
    const whale = way.T.passer({ far: 0.34, gap: [120, 420], speed: [44, 60], room: 980, start: () => ({ y: roll.of(40, 120) }) });
    const falls = L.sometimes(kit, { gap: [50, 170], lasts: [19, 27], start: () => { const { x, foot, h, w } = me.roof(); return {
      x, top: foot - h * 0.62, wide: w * 0.3, bits: L.list(34, (i) => ({ x: roll.near(1), at: roll.of(0, 0.55), p: roll() * 9, s: roll.of(4, 13),
        v: roll.of(0.7, 1.3), stone: i % 4 === 0 })) }; } });
    const ghost = L.sometimes(kit, { gap: [90, 260], lasts: [17, 22], start: () => { S.then = { way: roll() < 0.5 ? 1 : -1 }; return {}; } });
    const DARK = [0.004, 0.016, 0.03];
    const people = L.list(9, (i) => ({ x: roll(), far: 0.62 + (i % 3) * 0.05, v: roll.of(16, 30) * (roll() < 0.5 ? 1 : -1), p: roll() * 9, kind: i % 3 }));
    people.sort((a, b) => a.far - b.far);
    const box = [0, 0, 0, 0];
    const cloak = { own: 0.7, alpha: 0, fog: FOG.none };
    return {
      whale, falls, ghost,
      //: Over the roofs: the whale against the light, and what it takes from the city as it goes.
      above(stage, pic, t) {
        whale.draw((x, one) => {
          const y = one.y + Math.sin(t * 0.25) * 16;
          stage.layer(pic.whale, [x + 620 * one.way, y - 60, -1240 * one.way, 396], { fog: FOG.whale, dim: 0.4 });
        });
      },
      shade(stage) {
        whale.draw((x) => {
          const on = 0.62 * ease(-900, 100, x) * ease(kit.size[0] + 900, kit.size[0] - 100, x);
          stage.sprite(kit.sheet, cells.glow, x - 60, 640, 2300, 900, 0.03, DARK, on);
          stage.sprite(kit.sheet, cells.glow, x - 60, 860, 1500, 300, 0, DARK, on * 0.8);
        });
      },
      //: A curtain of air goes up from a roof, and what it held comes down past it, slowly.
      falling(stage, t) {
        falls.draw((k, own) => {
          const x = own.x - kit.cam.x * 0.58;
          if (x < -300 || x > kit.size[0] + 300) return;
          const [come, go] = [ease(0, 0.12, k), ease(1, 0.7, k)];
          for (let i = 0; i < 64; i += 1) {
            const u = ((i * 0.618 + t * (0.1 + (i % 7) * 0.012)) % 1);
            const y = own.top + 20 - u * (own.top + 80);
            const s = 5 + (i % 5) * 3 + u * 9;
            stage.sprite(kit.sheet, cells.bubble, x + (((Math.sin(i * 91.7) * 4375.5) % 1) * 0.5) * own.wide * 2 + Math.sin(t * 2.4 + i) * 9
              * (0.4 + u), y, s, s, 0, look.pearl, 0.75 * come * go * Math.min(1, u * 6));
          }
          for (const bit of own.bits) {
            const age = (k - bit.at) * 2.1 * bit.v;
            if (age <= 0 || age > 1) continue;
            const y = mix(own.top - 10, 745, age ** 1.15);
            const px = x + bit.x * own.wide + Math.sin(age * 9 + bit.p) * 16;
            const a = Math.min(1, age * 8, (1 - age) * 5);
            if (bit.stone) stage.sprite(kit.sheet, cells.disc, px, y, bit.s * 1.4, bit.s, age * 7 + bit.p, look.stone, a);
            stage.sprite(kit.sheet, cells.puff || cells.glow, px, y - 14, 190 + 260 * age, 130 + 150 * age, bit.p, look.dust, 0.6 * a);
          }
        });
      },
      //: How far the city of then has come over the one of now: two edges on the screen, in units.
      then(size) {
        S.was[2] = 0;
        ghost.draw((k) => {
          const wide = size[0] + 900;
          const [on, off] = [ease(0, 0.3, k) * wide, ease(0.68, 1, k) * wide];
          const right = S.then.way > 0;
          S.was[0] = right ? on - 450 : size[0] + 450 - on;
          S.was[1] = right ? off - 450 : size[0] + 450 - off;
          S.was[2] = S.then.way;
          S.was[3] = ease(0, 0.3, k) * ease(1, 0.7, k);
        });
        if (!S.was[2]) S.was[3] = 0;
      },
      //: They walk where they walked.
      walking(stage, pic, t) {
        if (!S.was[2]) return;
        const w = kit.size[0] + 300;
        for (const one of people) {
          const x = ((((one.x * w + one.v * t - kit.cam.x * one.far) % w) + w) % w) - 150;
          const on = me.wasAt(x);
          if (on < 0.02) continue;
          const s = one.far * 1.02;
          cloak.alpha = 0.85 * on;
          box[0] = x - 35 * s * Math.sign(one.v); box[2] = 70 * s * Math.sign(one.v);
          box[1] = 560 + one.far * 325 - 146 * s - Math.abs(Math.sin(t * 3.1 + one.p)) * 4; box[3] = 150 * s;
          stage.layer(pic[`folk${one.kind}`], box, cloak);
        }
      },
    };
  };
  P.city.living = pictures;
})();
