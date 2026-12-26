// screensaver-pond.js: two light scenes out of the animated backgrounds (owner, 2026-12-22). Koi pond is meant to feel like
// leaning over a rail at noon: the water is the background's own wave equation, and everything that touches it leaves its
// ring. Pen strokes is meant to feel like a good pen on good paper, with nothing that has to be written. Marbled paper
// (owner, 2026-12-26: "some of all types") is meant to feel like bending over the tray while somebody else combs the ink.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { art, css, ease, tone } = P;
  const DAY = { amb: [1, 1, 1], key: [0, 0, 0], air: [1, 1, 1], rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] };
  const flat = (kit, more) => ({ world: false, line: 700, wide: 0, ink: "dark", camera: () => {}, light: () => DAY, ...more });

  // --- koi pond -----------------------------------------------------------------------------------------------------
  const COATS = [[[250, 246, 236], [226, 92, 48]], [[238, 138, 58], [252, 240, 222]], [[250, 246, 238], [52, 52, 62]], [[232, 186, 88], [246, 224, 164]]];
  const BENDS = 8;
  //: Every coat at every bend of a stroke, seen from above, nose to the right, on one sheet.
  function koi(ctx, roll) {
    COATS.forEach(([base, patch], row) => {
      const spots = Array.from({ length: 7 }, () => [roll.of(0.08, 0.8), roll.near(0.5), roll.of(5, 12)]);
      for (let bend = 0; bend < BENDS; bend += 1) {
        ctx.save();
        ctx.beginPath();
        ctx.rect(bend * 128, row * 64, 128, 64);
        ctx.clip();
        ctx.translate(bend * 128 + 118, row * 64 + 32);
        const a = bend / BENDS * P.TAU;
        const spine = (u) => [-u * 104, Math.sin(a - u * 3.4) * 15 * u * u];
        const half = (u) => 11.5 * Math.sin(Math.min(1, u * 1.18 + 0.14) * Math.PI) ** 0.62 * (1 - u * 0.35);
        const [tx, ty] = spine(0.84);
        const lean = Math.sin(a - 3.6) * 9;
        P.shape(ctx, css(P.tone(base, 0.97), 0.72), () => { ctx.moveTo(tx, ty); ctx.quadraticCurveTo(tx - 14, ty - 9 + lean, tx - 21, ty - 13 + lean * 1.6); ctx.quadraticCurveTo(tx - 13, ty + lean, tx - 21, ty + 13 + lean * 1.6); ctx.quadraticCurveTo(tx - 14, ty + 9 + lean, tx, ty); });
        const flap = Math.sin(a) * 4;
        for (const side of [-1, 1]) { const [fx, fy] = spine(0.24); P.shape(ctx, css(base, 0.66), () => { ctx.moveTo(fx, fy + side * 9); ctx.quadraticCurveTo(fx - 9, fy + side * (22 + flap), fx - 20, fy + side * (21 + flap)); ctx.quadraticCurveTo(fx - 16, fy + side * 12, fx - 10, fy + side * 8); }); }
        ctx.beginPath();
        for (const side of [-1, 1]) for (let i = 0; i <= 18; i += 1) { const u = side < 0 ? i / 18 * 0.9 : (1 - i / 18) * 0.9; const [x, y] = spine(u); ctx.lineTo(x, y + side * half(u)); }
        ctx.closePath();
        const g = ctx.createLinearGradient(0, -12, 0, 12);
        [[0, 0.8], [0.5, 1.06], [1, 0.74]].forEach(([at, by]) => g.addColorStop(at, css(P.tone(base, by))));
        ctx.fillStyle = g;
        ctx.fill();
        ctx.clip();
        for (const [u, off, r] of spots) { const [x, y] = spine(u); P.disc(ctx, x, y + off * half(u), r, css(patch, 0.94), r * 0.72); }
        P.line(ctx, Array.from({ length: 9 }, (_, i) => spine(0.16 + i * 0.07)), 1.4, css(P.tone(base, 0.72), 0.7));
        for (const side of [-1, 1]) P.disc(ctx, -7, side * 6, 1.7, "#1c1a1c");
        ctx.restore();
      }
    });
  }
  //: Lily pads from above, four of them, and two flowers.
  function leaves(ctx, roll) {
    for (let n = 0; n < 4; n += 1) {
      const [x, y, r, green] = [n * 128 + 64, 64, 58, roll.pick([[104, 158, 92], [124, 170, 88], [92, 146, 98]])];
      const edge = (a) => r * (1 + 0.018 * Math.sin(a * 5 + n) + 0.012 * Math.sin(a * 11 + n * 2));
      const [from, to] = [0.14, P.TAU - 0.16];
      const g = ctx.createRadialGradient(x - 12, y - 14, 4, x, y, r);
      [[0, 1.2], [0.7, 1], [0.94, 0.86], [1, 0.74]].forEach(([at, by]) => g.addColorStop(at, css(P.tone(green, by))));
      P.shape(ctx, g, () => { ctx.moveTo(x + 5, y); for (let a = from; a < to; a += 0.05) ctx.lineTo(x + Math.cos(a) * edge(a), y + Math.sin(a) * edge(a)); });
      for (let i = 1; i < 16; i += 1) { const a = from + (to - from) * (i / 16) + roll.near(0.04); const d = r * roll.of(0.82, 0.93); P.line(ctx, [[x, y], [x + Math.cos(a) * d * 0.5, y + Math.sin(a) * d * 0.5], [x + Math.cos(a + 0.05) * d, y + Math.sin(a + 0.05) * d]], 1, css(P.tone(green, 1.28), 0.7)); }
      for (let i = 0; i < 14; i += 1) { const a = roll() * P.TAU; const d = roll() * r * 0.9; P.disc(ctx, x + Math.cos(a) * d, y + Math.sin(a) * d, roll.of(1, 3), css(roll() < 0.5 ? [150, 150, 84] : [240, 250, 244], 0.5)); }
    }
    for (let n = 0; n < 2; n += 1) {
      const [x, y, tint] = [n * 128 + 64, 192, n ? [255, 250, 238] : [250, 196, 208]];
      for (const [many, long, wide, by] of [[11, 56, 15, 0.86], [10, 46, 14, 0.95], [8, 33, 11, 1.03]]) for (let i = 0; i < many; i += 1) {
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(i / many * P.TAU + many + roll.near(0.06));
        const g = ctx.createLinearGradient(0, 0, long, 0);
        [[0, 1.06], [0.6, 1], [1, 0.84]].forEach(([at, k]) => g.addColorStop(at, css(P.tone(tint, k * by))));
        P.shape(ctx, g, () => { ctx.moveTo(4, 0); ctx.quadraticCurveTo(long * 0.6, -wide, long, 0); ctx.quadraticCurveTo(long * 0.6, wide, 4, 0); });
        P.line(ctx, [[8, 0], [long * 0.84, 0]], 0.8, css(P.tone(tint, 0.8), 0.6));
        ctx.restore();
      }
      for (let i = 0; i < 40; i += 1) { const a = roll() * P.TAU; const d = roll() * 11; P.disc(ctx, x + Math.cos(a) * d, y + Math.sin(a) * d, 1.7, css(roll.pick([[244, 196, 70], [226, 164, 44]]))); }
    }
  }
  const pad = (n) => [n / 4, 0, (n + 1) / 4, 0.5];
  const flower = (n) => [n / 4, 0.5, (n + 1) / 4, 1];
  function bed(ctx, roll, w, h) {
    const g = ctx.createRadialGradient(w * 0.45, h * 0.4, 80, w * 0.5, h * 0.5, w * 0.72);
    [[0, [172, 204, 184]], [0.6, [130, 178, 168]], [1, [88, 142, 142]]].forEach(([at, c]) => g.addColorStop(at, css(c)));
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
    for (let i = 0; i < 900; i += 1) { const r = roll.of(3, 15); P.disc(ctx, roll() * w, roll() * h, r, css(roll.pick([[128, 150, 134], [170, 180, 156], [104, 136, 130], [190, 190, 166]]), roll.of(0.18, 0.5)), r * roll.of(0.6, 0.9)); }
    //: The shade of the bank, and the light the water throws on the bottom.
    for (let i = 0; i < 90; i += 1) P.disc(ctx, roll() * w, roll() < 0.5 ? roll.near(120) : h + roll.near(120), roll.of(40, 120), css([52, 96, 92], 0.07), roll.of(30, 70));
  }

  screensaverPlaces.pond = (kit) => {
    const { roll, cells } = kit;
    const water = art(kit, "ripples", { hue: kit.rec.colours === "theme" ? hueOf(kit.tint([90, 150, 150])) : 172, dark: false, density: 0.35, fine: 0.24 });
    const wide = () => kit.size[0];
    const fish = L.list(9, (i) => ({ x: roll() * 1.6, y: roll.of(0.1, 0.9), a: roll() * P.TAU, v: roll.of(26, 52), s: roll.of(1.15, 2), coat: i % COATS.length, beat: roll() * 9, up: roll() * 9, turn: 0, want: 0, wait: 0 }));
    const pads = L.list(11, (i) => { const [side, r] = [i % 2, roll.of(90, 190)]; return { x: side ? roll.of(0.72, 1.02) : roll.of(-0.02, 0.24), y: side ? 0.32 + 0.68 * (i + roll()) / 11 : (i + roll()) / 11, r, turn: roll() * P.TAU, bloom: r > 100 && roll() < 0.7, p: roll() * 9, n: i % 4 }; });
    const S = {
      fish, pads, petals: L.list(9, () => ({ x: roll(), y: roll(), at: -roll.of(0, 90), p: roll() * 9 })),
      heron: L.sometimes(kit, { gap: [120, 420], lasts: [7, 10], start: () => ({ way: roll() < 0.5 ? 1 : -1, y: roll.of(0.2, 0.8) }) }), crumbs: { next: roll.of(30, 90), at: -99, x: 0.5, y: 0.5 },
      dragon: { x: 0.5, y: 0.4, to: [0.6, 0.5], next: 0 },
    };
    const touch = (x, y, r = 2.4, deep = 0.5) => { const { p, share, style } = water; void p; style.press(x * share, y * share, r, deep); };
    //: Where a leaf is now: it rocks on the water, and in some minutes it has gone a little way.
    const lies = (one, t) => [(one.x + 0.045 * Math.sin(t * 0.0093 + one.p * 3)) * wide() + Math.sin(t * 0.11 + one.p) * 5, (one.y + 0.05 * Math.sin(t * 0.0071 + one.p * 5)) * 1000 + Math.cos(t * 0.09 + one.p) * 5];
    const turned = (one, t) => one.turn + Math.sin(t * 0.05 + one.p) * 0.08 + Math.sin(t * 0.0057 + one.p) * 0.6;
    const inCorner = (x, y, w) => x > w - 560 && y < 300; // the corner is the time's
    //: Where a fish is off to: of a dozen places, one clear of the others and of where they are going, and not far off, as
    //: every long way across goes through the middle. A pull to the middle, as it was, kept two thirds of them in the
    //: middle sixth of the pond (owner, 2026-12-24).
    function bound(one, w) {
      const taken = fish.filter((other) => other !== one).flatMap((other) => [[other.x * 1000, other.y * 1000], ...(other.to ? [other.to] : [])]);
      let best = -Infinity;
      for (let i = 0; i < 12; i += 1) {
        const at = [roll.of(70, w - 70), roll.of(70, 930)];
        const clear = Math.min(...taken.map(([x, y]) => Math.hypot(x - at[0], y - at[1]))) - Math.hypot(one.x * 1000 - at[0], one.y * 1000 - at[1]) * 0.3 - (inCorner(...at, w) ? 9000 : 0);
        if (clear > best) [best, one.to] = [clear, at];
      }
      one.stay = roll.of(20, 50);
    }
    function swim(one, t, dt) {
      const [w, x, y] = [wide(), one.x * 1000, one.y * 1000];
      const fed = t - S.crumbs.at < 24;
      if ((one.wait -= dt) < 0) Object.assign(one, { wait: roll.of(1.5, 6), want: roll.near(0.5) });
      if (!one.to || one.to[0] > w || (one.stay -= dt) < 0 || Math.hypot(one.to[0] - x, one.to[1] - y) < 90) bound(one, w);
      const towards = ([gx, gy]) => Math.sin(Math.atan2(gy - y, gx - x) - one.a);
      let goal = one.want + towards(one.to) * 0.45;
      if (fed) goal = towards([S.crumbs.x * w, S.crumbs.y * 1000]) * 1.3;
      else if (x < 60 || x > w - 60 || y < 60 || y > 940 || inCorner(x, y, w)) goal = towards(one.to) * 1.3;
      //: They keep off one another, and never turn in a jerk.
      for (const other of fish) if (other !== one && Math.hypot(other.x - one.x, other.y - one.y) < 0.09) goal += Math.sin(one.a - Math.atan2(other.y - one.y, other.x - one.x)) * 0.8;
      one.turn += (goal - one.turn) * Math.min(1, dt * 1.6);
      one.a += one.turn * dt;
      const pace = one.v * (fed ? 1.7 : 1) * (0.75 + 0.25 * Math.sin(t * 0.4 + one.up));
      one.x += Math.cos(one.a) * pace * dt / 1000;
      one.y += Math.sin(one.a) * pace * dt / 1000;
      one.beat += dt * (0.9 + pace * 0.045);
      one.high = 0.5 + 0.5 * Math.sin(t * 0.09 + one.up * 3);
      if (one.high > 0.82 && roll() < dt * 0.9) touch(one.x * 1000 + Math.cos(one.a) * 6, one.y * 1000 + Math.sin(one.a) * 6, 2.6, 0.55);
    }
    function dragonfly(stage, t, dt) {
      const d = S.dragon;
      if (t > d.next) { const on = roll() < 0.6 ? lies(roll.pick(pads), t) : [roll.of(0.3, 0.7) * wide(), roll.of(200, 800)]; Object.assign(d, { to: [on[0] / wide(), on[1] / 1000], next: t + roll.of(4, 11) }); if (roll() < 0.4) touch(d.x * wide(), d.y * 1000, 2, 0.4); }
      const [dx, dy] = [d.to[0] - d.x, d.to[1] - d.y];
      const far = Math.hypot(dx * wide() / 1000, dy);
      const go = Math.min(1, dt * (far > 0.02 ? 2.4 : 0));
      d.x += dx * go; d.y += dy * go;
      if (far > 0.02) d.a = Math.atan2(dy, dx * wide() / 1000);
      const [x, y] = [d.x * wide(), d.y * 1000];
      stage.sprite(kit.sheet, cells.dragon, x + 22, y + 34, 58, 58, d.a || 0, [0.1, 0.2, 0.2], 0.2);
      stage.sprite(kit.sheet, cells.dragon, x, y, 58, 58, d.a || 0, [1, 1, 1], 0.95);
    }
    return flat(kit, {
      S,
      paint: () => {
        water.again();
        return [["bed", 1800, 1000, bed], ["koi", 128 * BENDS, 64 * COATS.length, koi, { share: 1.7 }], ["pads", 512, 256, leaves, { share: 1.8 }]];
      },
      frame(k, t, dt) {
        const { back: stage, pictures: pic, sheet } = k;
        const w = wide();
        stage.copy(pic.bed, [0, 0, Math.max(w, 1200), 1000]);
        const school = (S.school ??= { name: "koi" });
        school.picture = pic.koi;
        const green = (S.green ??= { name: "pads" });
        green.picture = pic.pads;
        const cell = (one) => { const at = ((Math.floor(one.beat * BENDS / 2) % BENDS) + BENDS) % BENDS; return [at / BENDS, one.coat / COATS.length, (at + 1) / BENDS, (one.coat + 1) / COATS.length]; };
        for (const one of fish) swim(one, t, dt);
        for (const one of fish) stage.sprite(school, cell(one), one.x * 1000 + 26 + (1 - one.high) * 6, one.y * 1000 + 40, 132 * one.s, 66 * one.s, one.a, [0.05, 0.14, 0.14], 0.17);
        for (const one of pads) { const [x, y] = lies(one, t); stage.sprite(green, pad(one.n), x + 26, y + 40, one.r, one.r, turned(one, t), [0.02, 0.1, 0.1], 0.3); }
        for (const one of [...fish].sort((a, b) => a.high - b.high)) stage.sprite(school, cell(one), one.x * 1000, one.y * 1000, 128 * one.s, 64 * one.s, one.a, P.mix([0.74, 0.9, 0.88], [1, 1, 1], one.high), 0.78 + 0.22 * one.high);
        if (t > S.crumbs.next) Object.assign(S.crumbs, { next: t + roll.of(80, 220), at: t, x: roll.of(0.1, 0.9), y: roll.of(0.36, 0.9) });
        water.step(dt);
        water.draw(stage, undefined, { tone: [1, 1, 1, 0.5] });
        const since = t - S.crumbs.at;
        if (since < 24) for (let i = 0; i < 9; i += 1) if (since < 24 - i * 1.6) { const [x, y] = [S.crumbs.x * w + Math.cos(i * 2.4) * i * 6, S.crumbs.y * 1000 + Math.sin(i * 2.4) * i * 6]; stage.sprite(sheet, cells.disc, x, y, 5, 5, 0, [0.72, 0.52, 0.3], 0.9); if (since < dt * 2) touch(x, y, 2, 0.7); }
        for (const one of pads) {
          const [x, y, r] = [...lies(one, t), one.r];
          stage.sprite(green, pad(one.n), x, y, r, r, turned(one, t));
          if (one.bloom) for (const [dx, tint, there] of [[9, [0.05, 0.14, 0.1], 0.24], [0, [1, 1, 1], 1]]) { const open = r * 0.62 * (0.88 + 0.12 * Math.sin(t * 0.021 + one.p)); stage.sprite(green, flower(one.n % 2), x + r * 0.2 + dx, y - r * 0.14 + dx * 1.3, open, open, one.p, tint, there); };
        }
        for (const one of S.petals) {
          const age = t - one.at;
          if (age > 80 || age < 0 && !k.run.quiet) { Object.assign(one, { x: roll(), y: roll(), at: t + (age > 80 ? roll.of(0, 12) : 0) }); }
          const fall = ease(0, 5, Math.max(0, age));
          if (fall < 1 && age > 4.9 - dt) touch(one.x * w, one.y * 1000, 2, 0.35);
          stage.sprite(sheet, cells.petal, one.x * w + Math.sin(age * 0.8 + one.p) * 26 * (1 - fall) + age * 0.7, one.y * 1000 - (1 - fall) * 60, 26 - fall * 8, 22 - fall * 7, one.p + age * 0.05, [1, 0.8, 0.84], Math.min(1, age * 0.6, (80 - age) * 0.2));
        }
        dragonfly(stage, t, dt);
        //: Cloud over the sun, and once in a while the shade of a heron.
        for (let i = 0; i < 3; i += 1) stage.sprite(sheet, cells.glow, ((t * (9 + i * 3) + i * 900) % (w + 1800)) - 900, 240 + i * 260, 1500, 700, 0.3, [0.16, 0.26, 0.3], 0.13);
        S.heron.draw((q, one) => stage.sprite(sheet, cells[Math.sin(t * 5) > 0 ? "bird0" : "bird1"], (one.way > 0 ? q : 1 - q) * (w + 700) - 350, one.y * 1000, 380 * one.way, 300, 0.2, [0.1, 0.18, 0.2], 0.16));
      },
    });
  };

  // --- pen strokes --------------------------------------------------------------------------------------------------
  const hueOf = ([r, g, b]) => {
    const [high, low] = [Math.max(r, g, b), Math.min(r, g, b)];
    if (high === low) return 0;
    const d = high - low;
    return 60 * (high === r ? ((g - b) / d + 6) % 6 : high === g ? (b - r) / d + 2 : (r - g) / d + 4);
  };
  const INKS = [214, 164, 18, 338, 252]; // blue-black, green, sepia, madder, indigo
  const SHEET_S = 260;
  function page(ctx, roll, w, h, paper = [249, 244, 232]) {
    ctx.fillStyle = css(paper);
    ctx.fillRect(0, 0, w, h);
    for (let i = 0; i < 2600; i += 1) { const [x, y, a, d] = [roll() * w, roll() * h, roll() * P.TAU, roll.of(3, 20)]; P.line(ctx, [[x, y], [x + Math.cos(a) * d, y + Math.sin(a) * d]], roll.of(0.4, 1.2), css(tone(paper, roll() < 0.6 ? 0.8 : 1.05), roll.of(0.1, 0.34))); }
  }
  //: A branch by the window, painted a tenth of its size: drawn up, its edge is as soft as a shadow's.
  function bough(ctx, roll) {
    const leaf = (x, y, a, d) => { ctx.save(); ctx.translate(x, y); ctx.rotate(a); P.shape(ctx, css([60, 66, 80], 0.8), () => { ctx.moveTo(0, 0); ctx.quadraticCurveTo(d * 0.5, -d * 0.36, d, 0); ctx.quadraticCurveTo(d * 0.5, d * 0.36, 0, 0); }); ctx.restore(); };
    const twig = (x, y, a, long, thick) => {
      const steps = 9;
      for (let i = 0; i < steps; i += 1) {
        const [nx, ny] = [x + Math.cos(a) * long / steps, y + Math.sin(a) * long / steps];
        P.line(ctx, [[x, y], [nx, ny]], thick * (1 - i / steps * 0.7), css([60, 66, 80], 0.8));
        [x, y, a] = [nx, ny, a + 0.06 + roll.near(0.09)];
        if (thick > 2 && i > 0 && i % 2) twig(x, y, a + (i % 4 === 1 ? -0.8 : 0.75), long * roll.of(0.3, 0.46), thick * 0.45);
        else if (thick < 2 || i > 5) for (const side of [-1, 1]) leaf(x, y, a + side * roll.of(0.5, 0.95), roll.of(11, 17));
      }
      leaf(x, y, a, 15);
    };
    twig(-4, 74, 0.12, 190, 3.4);
  }
  screensaverPlaces.pen = (kit) => {
    const { roll } = kit;
    const S = { from: 0, ink: Math.floor(roll() * INKS.length), turn: 0 };
    const sheet = () => art(kit, "wander", { hue: kit.rec.colours === "theme" ? hueOf(kit.tint([60, 80, 130])) + S.ink * 9 : INKS[S.ink], dark: false, density: 1, fine: 0.9, turn: S.turn });
    let nib = sheet();
    return flat(kit, {
      S,
      paint: () => {
        nib.again();
        return [["page", 1800, 1000, page], ["bough", 290, 250, bough, { share: 0.6 }]];
      },
      frame(k, t, dt) {
        const { back: stage, pictures: pic } = k;
        const w = Math.max(k.size[0], 1200);
        const age = t - S.from;
        if (age > SHEET_S) {
          S.ink = (S.ink + 1 + Math.floor(roll() * (INKS.length - 1))) % INKS.length;
          S.from = t;
          S.turn += 1; // another page, not the same one in another ink
          nib = sheet();
          nib.again();
        }
        nib.step(dt);
        stage.copy(pic.page, [0, 0, w, 1000]);
        nib.draw(stage, undefined, { tone: [1, 1, 1, ease(0, 6, t < SHEET_S ? 6 : age) * (1 - ease(SHEET_S - 9, SHEET_S - 1, age))] });
        //: Paper light under the time, so no stroke is ever as dark as its figures.
        stage.sprite(k.sheet, k.cells.glow, k.size[0] - 250, 200, 760, 420, 0, [0.985, 0.965, 0.915], 0.8);
        //: The light of the day going over the desk, and the branch in it.
        stage.sprite(k.sheet, k.cells.glow, w * (0.5 + 0.34 * Math.sin(t * 0.009)), 380, 1900, 1500, 0, [1, 0.86, 0.6], 0.13, 1);
        const sway = Math.sin(t * 0.43) * 9 + Math.sin(t * 0.17) * 16;
        stage.copy(pic.bough, [-60 + sway, -430 + Math.sin(t * 0.23) * 8, w * 1.044, 1500], { tone: [1, 1, 1, 0.13 + 0.05 * Math.sin(t * 0.027)], skew: sway * 1.4 });
        stage.copy(pic.bough, [w + 90 - sway, -2, -w * 0.87, 1385], { tone: [1, 1, 1, 0.08 + 0.04 * Math.sin(t * 0.019 + 2)], skew: -sway });
      },
    });
  };

  // --- marbled paper ------------------------------------------------------------------------------------------------
  const TRAY_S = 280;
  //: By the app's theme, as the background of the same name is: white paper in a dark room was a lamp left on.
  //: The inks are indigo, ochre, verdigris, madder, violet and saffron; ochre and saffron go to mud in the dark.
  const TRAY = {
    light: { inks: [214, 28, 166, 338, 262, 44], paper: [249, 244, 232], ink: "dark", window: 1, glow: [0.985, 0.965, 0.915, 0.82] },
    dark: { inks: [214, 190, 166, 322, 262, 236], paper: [30, 32, 40], ink: "light", window: 0.35, glow: [0.05, 0.055, 0.08, 0.7] },
  };
  screensaverPlaces.marble = (kit) => {
    const { roll } = kit;
    const dark = document.documentElement.dataset.mode === "dark";
    const look = TRAY[dark ? "dark" : "light"];
    const S = { from: 0, ink: Math.floor(roll() * look.inks.length), turn: 0 };
    const lay = () => art(kit, "marble", { hue: kit.rec.colours === "theme" ? hueOf(kit.tint([60, 80, 130])) + S.ink * 7 : look.inks[S.ink], dark, density: 1, fine: 0.8, turn: S.turn });
    let sheet = lay();
    return flat(kit, {
      S, ink: look.ink,
      paint: () => {
        sheet.again();
        return [["page", 1800, 1000, (ctx, own, w, h) => page(ctx, own, w, h, look.paper)]];
      },
      frame(k, t, dt) {
        const { back: stage, pictures: pic } = k;
        const [wide, w] = [k.size[0], Math.max(k.size[0], 1200)];
        const age = t - S.from;
        if (age > TRAY_S) {
          S.ink = (S.ink + 1 + Math.floor(roll() * (look.inks.length - 1))) % look.inks.length;
          S.from = t;
          S.turn += 1;
          sheet = lay();
          sheet.again();
        }
        sheet.step(dt);
        stage.copy(pic.page, [0, 0, w, 1000]);
        //: A sheet is finished, taken off the water, and the next one is floated on.
        const here = ease(0, 5, t < TRAY_S ? 5 : age) * (1 - ease(TRAY_S - 7, TRAY_S - 1, age));
        sheet.draw(stage, [0, 0, wide, 1000], { tone: [1, 1, 1, 0.94 * here] });
        //: The window on the water: two bands of light that slide over it and swell as the tray is touched.
        const lap = 1 + 0.07 * Math.sin(t * 0.9) + 0.04 * Math.sin(t * 1.7);
        stage.sprite(k.sheet, k.cells.glow, wide * (0.3 + 0.1 * Math.sin(t * 0.05)), 260, 900 * lap, 1700, 0.5, [1, 0.98, 0.92], 0.13 * look.window, 1);
        stage.sprite(k.sheet, k.cells.glow, wide * (0.78 + 0.08 * Math.sin(t * 0.037 + 2)), 780, 620 / lap, 1500, 0.5, [0.94, 0.97, 1], 0.1 * look.window, 1);
        //: The paper's own light under the time, as over the pen's page.
        stage.sprite(k.sheet, k.cells.glow, wide - 250, 200, 820, 460, 0, look.glow.slice(0, 3), look.glow[3]);
      },
    });
  };
})();
